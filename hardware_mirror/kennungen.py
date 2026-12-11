# -*- coding: utf-8 -*-
"""Herstellernamen und Gerätenamen aus pci.ids und usb.ids (Pakete pciutils/usbutils/hwdata)."""
from . import hilfen

PCI_DATEIEN = ["/usr/share/misc/pci.ids", "/usr/share/hwdata/pci.ids", "/usr/share/pci.ids",
               "/var/lib/pciutils/pci.ids"]
USB_DATEIEN = ["/usr/share/misc/usb.ids", "/usr/share/hwdata/usb.ids", "/var/lib/usbutils/usb.ids",
               "/usr/share/usb.ids"]

_cache = {}

PCI_KLASSEN_DE = {
    "00": "Gerät ohne Klasse", "01": "Massenspeicher-Controller", "02": "Netzwerk-Controller",
    "03": "Grafikkarte", "04": "Multimedia-Controller", "05": "Speicher-Controller",
    "06": "Brücke", "07": "Kommunikations-Controller", "08": "System-Peripherie",
    "09": "Eingabegerät", "0a": "Dockingstation", "0b": "Prozessor", "0c": "Serieller Bus (USB u. a.)",
    "0d": "Funk-Controller", "0e": "Intelligenter Controller", "0f": "Satelliten-Kommunikation",
    "10": "Verschlüsselung", "11": "Signalverarbeitung", "12": "Rechenbeschleuniger",
    "13": "Nicht-essentielle Instrumentierung", "40": "Koprozessor", "ff": "Nicht zugeordnet",
}


def _laden(dateien, mit_klassen):
    """Liest eine *.ids-Datei: {vendor: (name, {device: name})}, {klasse: (name, {sub: name})}."""
    hersteller = {}
    klassen = {}
    datei = None
    for d in dateien:
        if hilfen.existiert(d):
            datei = d
            break
    if datei is None:
        return hersteller, klassen
    try:
        f = open(hilfen.pfad(datei), "r", encoding="utf-8", errors="replace")
    except (OSError, IOError):
        return hersteller, klassen
    aktuell = None
    modus = "v"
    with f:
        for zeile in f:
            if not zeile.strip() or zeile.startswith("#"):
                continue
            if zeile.startswith("C "):
                modus = "c"
                teile = zeile[2:].rstrip("\n").split("  ", 1)
                aktuell = (teile[0].strip().lower(), {})
                klassen[aktuell[0]] = (teile[1].strip() if len(teile) > 1 else "", aktuell[1])
                continue
            if zeile[0] != "\t":
                # neue Hersteller-Zeile oder eine andere Tabelle (AT, HID, ...)
                kopf = zeile.split(" ", 1)[0]
                if len(kopf) == 4 and all(c in "0123456789abcdefABCDEF" for c in kopf):
                    modus = "v"
                    teile = zeile.rstrip("\n").split("  ", 1)
                    aktuell = (teile[0].strip().lower(), {})
                    hersteller[aktuell[0]] = (teile[1].strip() if len(teile) > 1 else "", aktuell[1])
                else:
                    modus = "x"
                    aktuell = None
                continue
            if aktuell is None or zeile.startswith("\t\t"):
                continue
            teile = zeile.strip().split("  ", 1)
            if len(teile) == 2:
                aktuell[1][teile[0].strip().lower()] = teile[1].strip()
    return hersteller, klassen


def _pci():
    if "pci" not in _cache:
        _cache["pci"] = _laden(PCI_DATEIEN, True)
    return _cache["pci"]


def _usb():
    if "usb" not in _cache:
        _cache["usb"] = _laden(USB_DATEIEN, False)
    return _cache["usb"]


def _hex(w):
    if w is None:
        return None
    w = w.lower()
    if w.startswith("0x"):
        w = w[2:]
    return w.zfill(4)


def pci_name(vendor, device):
    """Gibt (Herstellername, Gerätename) zurück; unbekannte Teile als Hex-Kennung."""
    v, d = _hex(vendor), _hex(device)
    hersteller, _ = _pci()
    eintrag = hersteller.get(v)
    if not eintrag:
        return ("Hersteller {}".format(v), "Gerät {}".format(d))
    return (eintrag[0], eintrag[1].get(d, "Gerät {}".format(d)))


def pci_klasse(klasse_hex):
    """klasse_hex wie '0x030000' → deutscher Klassenname, englischer Unterklassenname."""
    k = (klasse_hex or "").lower().replace("0x", "").zfill(6)
    haupt, unter = k[0:2], k[2:4]
    _, klassen = _pci()
    eng = klassen.get(haupt)
    unter_name = eng[1].get(unter) if eng else None
    return PCI_KLASSEN_DE.get(haupt, eng[0] if eng else "Klasse " + haupt), unter_name


def usb_name(vendor, product):
    v, p = _hex(vendor), _hex(product)
    hersteller, _ = _usb()
    eintrag = hersteller.get(v)
    if not eintrag:
        return (None, None)
    return (eintrag[0], eintrag[1].get(p))


def pci_geraet(sysfs_geraet):
    """Name eines PCI-Geräts aus seinem sysfs-Ordner (z. B. /sys/bus/pci/devices/0000:03:00.0)."""
    v = hilfen.lies(sysfs_geraet + "/vendor")
    d = hilfen.lies(sysfs_geraet + "/device")
    if not v or not d:
        return None
    return pci_name(v, d)


def kurzer_gpu_name(hersteller, geraet):
    """'Navi 48 [Radeon RX 9070/9070 XT/9070 GRE]' → 'Radeon RX 9070/9070 XT/9070 GRE'."""
    if "[" in geraet and "]" in geraet:
        innen = geraet[geraet.rfind("[") + 1:geraet.rfind("]")]
        if innen:
            geraet = innen
    h = hersteller.replace("Advanced Micro Devices, Inc. [AMD/ATI]", "AMD") \
                  .replace("NVIDIA Corporation", "NVIDIA").replace("Intel Corporation", "Intel")
    return "{} {}".format(h, geraet)
