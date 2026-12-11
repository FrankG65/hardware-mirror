# -*- coding: utf-8 -*-
"""Auswertung von Binärdaten: EDID (Monitore) und SMBIOS/DMI (RAM-Module, nur als root lesbar)."""
import struct

# PNP-Herstellerkennungen der häufigsten Monitorhersteller
PNP = {
    "SAM": "Samsung", "GSM": "LG", "LGD": "LG Display", "DEL": "Dell", "ACR": "Acer", "AUS": "ASUS",
    "BNQ": "BenQ", "PHL": "Philips", "AOC": "AOC", "HWP": "HP", "HPN": "HP", "LEN": "Lenovo",
    "MSI": "MSI", "VSC": "ViewSonic", "IVM": "iiyama", "SNY": "Sony", "ENC": "EIZO", "EIZ": "EIZO",
    "GBT": "Gigabyte", "BOE": "BOE", "AUO": "AU Optronics", "CMN": "Innolux", "SHP": "Sharp",
    "APP": "Apple", "NEC": "NEC", "FUS": "Fujitsu", "MEI": "Panasonic", "XMI": "Xiaomi",
    "KTC": "KTC", "SDC": "Samsung Display", "CMO": "Chi Mei", "IVO": "InfoVision", "HSD": "HannStar",
    "HKC": "HKC", "MAX": "Belinea", "TCL": "TCL", "TSB": "Toshiba", "HIQ": "Hyundai", "PNR": "Planar",
    "NCP": "Najing CEC", "RHT": "Red Hat (virtuell)", "QEM": "QEMU (virtuell)", "VBX": "VirtualBox (virtuell)",
}


def edid_auswerten(daten):
    """Gibt ein dict mit Hersteller, Name, Auflösung usw. zurück oder None."""
    if not daten or len(daten) < 128 or daten[0:8] != b"\x00\xff\xff\xff\xff\xff\xff\x00":
        return None
    w = struct.unpack(">H", daten[8:10])[0]
    kennung = "".join(chr(((w >> s) & 0x1F) + 64) for s in (10, 5, 0))
    produkt = struct.unpack("<H", daten[10:12])[0]
    woche, jahr = daten[16], daten[17] + 1990
    erg = {
        "hersteller_kennung": kennung,
        "hersteller": PNP.get(kennung, kennung),
        "produkt": "{:04X}".format(produkt),
        "jahr": jahr if daten[17] else None,
        "woche": woche if 0 < woche <= 54 else None,
        "edid_version": "{}.{}".format(daten[18], daten[19]),
        "breite_cm": daten[21] or None,
        "hoehe_cm": daten[22] or None,
        "digital": bool(daten[20] & 0x80),
    }
    for i in range(4):
        b = daten[54 + 18 * i:72 + 18 * i]
        if b[0] == 0 and b[1] == 0:
            if b[3] == 0xFC:
                erg["name"] = b[5:18].split(b"\n")[0].decode("ascii", "replace").strip()
        elif "aufloesung" not in erg:
            takt = struct.unpack("<H", b[0:2])[0] * 10000
            h = b[2] | ((b[4] >> 4) << 8)
            hb = b[3] | ((b[4] & 0x0F) << 8)
            v = b[5] | ((b[7] >> 4) << 8)
            vb = b[6] | ((b[7] & 0x0F) << 8)
            erg["aufloesung"] = (h, v)
            if takt and (h + hb) and (v + vb):
                erg["hz"] = round(float(takt) / ((h + hb) * (v + vb)), 1)
    if erg.get("breite_cm") and erg.get("hoehe_cm"):
        erg["zoll"] = round(((erg["breite_cm"] ** 2 + erg["hoehe_cm"] ** 2) ** 0.5) / 2.54, 1)
    return erg


# ---------------------------------------------------------------- SMBIOS

SPEICHERTYPEN = {
    0x12: "DDR", 0x13: "DDR2", 0x14: "DDR2 FB-DIMM", 0x18: "DDR3", 0x1A: "DDR4", 0x1B: "LPDDR",
    0x1C: "LPDDR2", 0x1D: "LPDDR3", 0x1E: "LPDDR4", 0x20: "HBM", 0x21: "HBM2", 0x22: "DDR5",
    0x23: "LPDDR5", 0x24: "HBM3", 0x0F: "SDRAM", 0x07: "RAM",
}
FORMFAKTOREN = {0x09: "DIMM", 0x0D: "SO-DIMM", 0x0F: "FB-DIMM", 0x10: "Die", 0x11: "CAMM"}


def smbios_strukturen(daten):
    """Zerlegt die DMI-Tabelle in (Typ, formatierter Bereich, Zeichenketten)."""
    i = 0
    n = len(daten)
    while i + 4 <= n:
        typ, laenge = daten[i], daten[i + 1]
        if laenge < 4 or i + laenge > n:
            break
        bereich = daten[i:i + laenge]
        j = i + laenge
        ende = daten.find(b"\x00\x00", j)
        if ende < 0:
            break
        texte = [t.decode("latin-1", "replace").strip() for t in daten[j:ende].split(b"\x00")] if ende > j else []
        yield typ, bereich, texte
        i = ende + 2
        if typ == 127:
            break


def _text(bereich, texte, pos):
    if pos >= len(bereich):
        return None
    idx = bereich[pos]
    if idx == 0 or idx > len(texte):
        return None
    t = texte[idx - 1].strip()
    return t or None


def _word(b, pos):
    return struct.unpack("<H", b[pos:pos + 2])[0] if pos + 2 <= len(b) else None


def _dword(b, pos):
    return struct.unpack("<I", b[pos:pos + 4])[0] if pos + 4 <= len(b) else None


def speichermodule(daten):
    """RAM-Bestückung aus SMBIOS Typ 16/17. Seriennummern werden bewusst nicht ausgegeben."""
    module = []
    felder = {"steckplaetze": 0, "max_kapazitaet": None}
    for typ, b, texte in smbios_strukturen(daten):
        if typ == 16 and len(b) >= 0x0F:
            kap = _dword(b, 0x07)
            if kap == 0x80000000 and len(b) >= 0x17:
                kap_b = struct.unpack("<Q", b[0x0F:0x17])[0]
            else:
                kap_b = kap * 1024 if kap else None
            felder["max_kapazitaet"] = (felder["max_kapazitaet"] or 0) + (kap_b or 0) or None
            felder["steckplaetze"] += _word(b, 0x0D) or 0
        elif typ == 17 and len(b) >= 0x15:
            groesse = _word(b, 0x0C)
            if groesse in (0, None):
                module.append({"steckplatz": _text(b, texte, 0x10), "leer": True})
                continue
            if groesse == 0xFFFF:
                bytes_ = None
            elif groesse == 0x7FFF and len(b) >= 0x20:
                bytes_ = (_dword(b, 0x1C) & 0x7FFFFFFF) * 1048576
            elif groesse & 0x8000:
                bytes_ = (groesse & 0x7FFF) * 1024
            else:
                bytes_ = groesse * 1048576
            tempo = _word(b, 0x15)
            if tempo == 0xFFFF and len(b) >= 0x58:
                tempo = _dword(b, 0x54)
            konf = _word(b, 0x20) if len(b) >= 0x22 else None
            if konf == 0xFFFF and len(b) >= 0x5C:
                konf = _dword(b, 0x58)
            spannung = _word(b, 0x26) if len(b) >= 0x28 else None
            module.append({
                "steckplatz": _text(b, texte, 0x10),
                "bank": _text(b, texte, 0x11),
                "groesse": bytes_,
                "typ": SPEICHERTYPEN.get(b[0x12], "Typ 0x{:02X}".format(b[0x12])),
                "bauform": FORMFAKTOREN.get(b[0x0E]),
                "mts": tempo or None,
                "mts_konfiguriert": konf or None,
                "hersteller": _text(b, texte, 0x17) if len(b) > 0x17 else None,
                "teilenummer": _text(b, texte, 0x1A) if len(b) > 0x1A else None,
                "spannung_mv": spannung or None,
                "leer": False,
            })
    felder["module"] = module
    return felder
