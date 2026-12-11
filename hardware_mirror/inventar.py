# -*- coding: utf-8 -*-
"""Hardware-Inventar: was steckt im Rechner?

Ergebnis ist eine Liste von Knoten (dict mit titel, symbol, werte=[(Name, Wert)], kinder=[...]).
Bewusst NICHT erfasst werden Seriennummern, MAC-Adressen, Rechner- und Benutzernamen,
damit ein Bericht ohne Bedenken in Foren gezeigt werden kann.
"""
import os
import platform
import re
import time

from . import firmware, hilfen, kennungen, sensoren
from .sprache import tr

GEHAEUSE = {3: "Desktop", 4: "Desktop (flach)", 6: "Mini-Tower", 7: "Tower", 8: "Tragbar", 9: "Laptop",
            10: "Notebook", 13: "All-in-One", 14: "Sub-Notebook", 17: "Server (Haupt)", 23: "Rack-Server",
            30: "Tablet", 31: "Convertible", 32: "Detachable", 35: "Mini-PC", 36: "Stick-PC", 1: "Sonstiges",
            2: "Unbekannt"}

# Ratschläge, wenn kein Mainboard-Sensorchip geladen ist (Rang 54 der Wunschliste)
TREIBER_TIPPS = [
    ("ASUS", "asus-ec-sensors (neuere Boards) oder asus_wmi_sensors; sonst nct6775"),
    ("Micro-Star", "nct6775 (ältere Boards) oder der externe Treiber nct6687d (neuere MSI-Boards)"),
    ("MSI", "nct6775 (ältere Boards) oder der externe Treiber nct6687d (neuere MSI-Boards)"),
    ("Gigabyte", "gigabyte_wmi oder it87 (neuere Chips über den externen Treiber frankcrawford/it87)"),
    ("ASRock", "nct6775"),
    ("Dell", "dell_smm_hwmon"),
    ("LENOVO", "thinkpad_acpi (ThinkPads) bzw. lenovo-wmi"),
    ("HP", "hp-wmi-sensors"),
]


def knoten(titel, symbol="computer-symbolic", werte=None, kinder=None):
    return {"titel": titel, "symbol": symbol, "werte": [w for w in (werte or []) if w[1] not in (None, "")],
            "kinder": kinder or []}


def _dmi(feld):
    return hilfen.saeubern(hilfen.lies("/sys/class/dmi/id/" + feld))


# ------------------------------------------------------------------ Bereiche

def betriebssystem():
    os_rel = {}
    for zeile in (hilfen.lies("/etc/os-release", "") or hilfen.lies("/usr/lib/os-release", "") or "").splitlines():
        if "=" in zeile:
            k, v = zeile.split("=", 1)
            os_rel[k] = v.strip().strip('"')
    laufzeit = hilfen.lies("/proc/uptime")
    kernel = hilfen.lies("/proc/sys/kernel/osrelease") or platform.release()
    sitzung = os.environ.get("XDG_SESSION_TYPE") or ("wayland" if os.environ.get("WAYLAND_DISPLAY") else
                                                    ("x11" if os.environ.get("DISPLAY") else None))
    return knoten("Betriebssystem", "system-run-symbolic", [
        ("System", os_rel.get("PRETTY_NAME")),
        ("Kernel", kernel),
        ("Architektur", platform.machine()),
        ("Desktop", (os.environ.get("XDG_CURRENT_DESKTOP") or "").replace(":", ", ") or None),
        ("Sitzung", {"wayland": "Wayland", "x11": "X11", "tty": "Konsole"}.get(sitzung, sitzung)),
        ("Laufzeit seit Start", hilfen.dauer(float(laufzeit.split()[0])) if laufzeit else None),
        ("Firmware-Modus", "UEFI" if hilfen.existiert("/sys/firmware/efi") else "BIOS (Legacy)"),
        ("Secure Boot", secure_boot()),
        ("Python", platform.python_version()),
    ])


def secure_boot():
    pfad = "/sys/firmware/efi/efivars"
    for e in hilfen.eintraege(pfad):
        if e.startswith("SecureBoot-"):
            b = hilfen.lies_bytes(pfad + "/" + e)
            if b and len(b) >= 5:
                return "aktiv" if b[4] == 1 else "aus"
    return None


def _cache_groesse(t):
    m = re.match(r"^(\d+)K$", t or "")
    if not m:
        return t or "?"
    kb = int(m.group(1))
    return "{} MB".format(hilfen.zahl(kb / 1024.0, 0 if kb % 1024 == 0 else 1)) if kb >= 1024 else "{} KB".format(kb)


def prozessor():
    text = hilfen.lies("/proc/cpuinfo", "") or ""
    erster = text.split("\n\n")[0]

    def feld(name):
        m = re.search(r"^" + re.escape(name) + r"\s*:\s*(.*)$", erster, re.M)
        return m.group(1).strip() if m else None
    cpus = [c for c in hilfen.eintraege("/sys/devices/system/cpu") if re.match(r"^cpu\d+$", c)]
    kerne = set()
    pakete = set()
    for c in cpus:
        b = "/sys/devices/system/cpu/{}/topology/".format(c)
        p = hilfen.lies(b + "physical_package_id", "0")
        pakete.add(p)
        kerne.add((p, hilfen.lies(b + "core_id", c)))
    fmin = hilfen.lies_zahl("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq")
    fmax = max([hilfen.lies_zahl("/sys/devices/system/cpu/{}/cpufreq/cpuinfo_max_freq".format(c), 0) or 0
                for c in cpus] or [0])
    basis = hilfen.lies_zahl("/sys/devices/system/cpu/cpu0/cpufreq/base_frequency")
    flags = set((feld("flags") or feld("Features") or "").split())
    satz = [n for f, n in (("sse4_2", "SSE4.2"), ("avx", "AVX"), ("avx2", "AVX2"), ("avx512f", "AVX-512"),
                           ("avx_vnni", "AVX-VNNI"), ("fma", "FMA3"), ("aes", "AES"), ("sha_ni", "SHA"),
                           ("bmi2", "BMI2"), ("vmx", "VT-x"), ("svm", "AMD-V"), ("neon", "NEON"),
                           ("asimd", "ASIMD")) if f in flags]
    luecken = []
    for v in hilfen.eintraege("/sys/devices/system/cpu/vulnerabilities"):
        t = hilfen.lies("/sys/devices/system/cpu/vulnerabilities/" + v, "")
        if t.startswith("Vulnerable"):
            luecken.append(v)
    caches = []
    gesehen = {}
    for c in cpus:
        for idx in hilfen.eintraege("/sys/devices/system/cpu/{}/cache".format(c)):
            d = "/sys/devices/system/cpu/{}/cache/{}".format(c, idx)
            if not idx.startswith("index"):
                continue
            stufe, typ, groesse = hilfen.lies(d + "/level"), hilfen.lies(d + "/type"), hilfen.lies(d + "/size")
            geteilt = hilfen.lies(d + "/shared_cpu_list", c)
            schluessel = (stufe, typ)
            gesehen.setdefault(schluessel, {"groesse": groesse, "gruppen": set()})["gruppen"].add(geteilt)
    for (stufe, typ), info in sorted(gesehen.items()):
        name = "L{}{}".format(stufe, {"Data": " Daten", "Instruction": " Befehle"}.get(typ, ""))
        caches.append(("Cache " + name, "{} × {}".format(len(info["gruppen"]), _cache_groesse(info["groesse"]))))
    werte = [
        ("Modell", sensoren.cpu_modell()),
        ("Hersteller", {"AuthenticAMD": "AMD", "GenuineIntel": "Intel"}.get(feld("vendor_id"), feld("vendor_id"))),
        ("Familie / Modell / Stepping", "{} / {} / {}".format(feld("cpu family"), feld("model"), feld("stepping"))
         if feld("cpu family") else None),
        ("Microcode", feld("microcode")),
        ("Sockel", str(len(pakete)) if len(pakete) > 1 else None),
        ("Kerne / Threads", "{} Kerne, {} Threads".format(len(kerne), len(cpus))),
        ("Takt minimal", "{} MHz".format(hilfen.zahl(fmin / 1000.0)) if fmin else None),
        ("Basistakt", "{} MHz".format(hilfen.zahl(basis / 1000.0)) if basis else None),
        ("Takt maximal (Boost)", "{} MHz".format(hilfen.zahl(fmax / 1000.0)) if fmax else None),
    ] + caches + [
        ("Befehlssätze", ", ".join(satz) if satz else None),
        ("Takttreiber", hilfen.lies("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver")),
        ("Regler (Governor)", hilfen.lies("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")),
        ("Energieprofil", hilfen.lies("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference")),
        ("Offene Sicherheitslücken", ", ".join(luecken) if luecken else "keine (laut Kernel)"),
    ]
    return knoten("Prozessor", "computer-symbolic", werte)


def mainboard():
    typ = hilfen.lies_zahl("/sys/class/dmi/id/chassis_type")
    tpm = None
    if hilfen.existiert("/sys/class/tpm/tpm0"):
        v = hilfen.lies("/sys/class/tpm/tpm0/tpm_version_major")
        tpm = "TPM {}".format("2.0" if v == "2" else (v or "vorhanden"))
    return knoten("Mainboard und BIOS", "applications-system-symbolic", [
        ("Mainboard-Hersteller", _dmi("board_vendor")),
        ("Mainboard-Modell", _dmi("board_name")),
        ("Mainboard-Version", _dmi("board_version")),
        ("System-Hersteller", _dmi("sys_vendor")),
        ("System-Modell", _dmi("product_name")),
        ("Produktfamilie", _dmi("product_family")),
        ("Gehäusetyp", GEHAEUSE.get(typ) if typ else None),
        ("BIOS-Hersteller", _dmi("bios_vendor")),
        ("BIOS-Version", _dmi("bios_version")),
        ("BIOS-Datum", _dmi("bios_date")),
        ("Sicherheitschip", tpm),
    ])


def arbeitsspeicher(root_daten=None):
    t = hilfen.lies("/proc/meminfo", "") or ""
    m = re.search(r"^MemTotal:\s+(\d+)", t, re.M)
    gesamt = int(m.group(1)) * 1024 if m else None
    s = re.search(r"^SwapTotal:\s+(\d+)", t, re.M)
    werte = [("Nutzbar (laut Kernel)", hilfen.groesse(gesamt)),
             ("Auslagerung (Swap)", hilfen.groesse(int(s.group(1)) * 1024) if s and int(s.group(1)) else "keine")]
    kinder = []
    smbios = None
    if root_daten and root_daten.get("dmi"):
        smbios = firmware.speichermodule(_aus_hex(root_daten["dmi"]))
    elif hilfen.lesbar("/sys/firmware/dmi/tables/DMI"):
        smbios = firmware.speichermodule(hilfen.lies_bytes("/sys/firmware/dmi/tables/DMI") or b"")
    if smbios:
        bestueckt = [x for x in smbios["module"] if not x.get("leer")]
        werte.append(("Steckplätze belegt", "{} von {}".format(len(bestueckt), len(smbios["module"]))))
        if smbios.get("max_kapazitaet"):
            werte.append(("Maximal möglich", hilfen.groesse(smbios["max_kapazitaet"], 0)))
        if bestueckt:
            werte.append(("Installiert", hilfen.groesse(sum(x["groesse"] or 0 for x in bestueckt), 0)))
        for x in smbios["module"]:
            if x.get("leer"):
                kinder.append(knoten("{} – leer".format(x.get("steckplatz") or "Steckplatz"), "list-remove-symbolic"))
                continue
            kinder.append(knoten("{} – {} {}".format(x.get("steckplatz") or "Modul", hilfen.groesse(x["groesse"], 0),
                                                     x["typ"]), "media-flash-symbolic", [
                ("Steckplatz", x.get("steckplatz")), ("Bank", x.get("bank")),
                ("Größe", hilfen.groesse(x["groesse"], 0)), ("Typ", x["typ"]), ("Bauform", x.get("bauform")),
                ("Geschwindigkeit (max.)", "{} MT/s".format(x["mts"]) if x.get("mts") else None),
                ("Geschwindigkeit (eingestellt)",
                 "{} MT/s".format(x["mts_konfiguriert"]) if x.get("mts_konfiguriert") else None),
                ("Spannung", "{} V".format(hilfen.zahl(x["spannung_mv"] / 1000.0, 3)) if x.get("spannung_mv") else None),
                ("Hersteller", hilfen.saeubern(x.get("hersteller"))),
                ("Teilenummer", hilfen.saeubern(x.get("teilenummer"))),
            ]))
    else:
        spd = [h for h in hilfen.eintraege("/sys/class/hwmon")
               if hilfen.lies("/sys/class/hwmon/{}/name".format(h)) in ("spd5118", "jc42")]
        if spd:
            werte.append(("Module mit Temperaturfühler", str(len(spd))))
        werte.append(("Hinweis", "Details je Modul (Größe, Takt, Hersteller) liefert die Firmware nur mit "
                                 "Administratorrechten – Schaltfläche „Administrator-Daten“ oder "
                                 "„sudo hardware-mirror --bericht“."))
    return knoten("Arbeitsspeicher", "media-flash-symbolic", werte, kinder)


def _aus_hex(text):
    import binascii
    try:
        return binascii.unhexlify(text)
    except (TypeError, ValueError, binascii.Error):
        return b""


def pci_geraete():
    erg = []
    basis = "/sys/bus/pci/devices"
    for a in hilfen.eintraege(basis):
        d = basis + "/" + a
        hersteller, geraet = kennungen.pci_geraet(d) or ("?", "?")
        klasse, unter = kennungen.pci_klasse(hilfen.lies(d + "/class"))
        treiber = os.path.basename(hilfen.echter_pfad(d + "/driver")) if hilfen.existiert(d + "/driver") else None
        erg.append({"adresse": a, "pfad": d, "hersteller": hersteller, "geraet": geraet, "klasse": klasse,
                    "unterklasse": unter, "treiber": treiber, "klasse_hex": (hilfen.lies(d + "/class") or "")[2:]})
    return erg


def _pcie_link(d):
    cs, cw = hilfen.lies(d + "/current_link_speed"), hilfen.lies(d + "/current_link_width")
    ms, mw = hilfen.lies(d + "/max_link_speed"), hilfen.lies(d + "/max_link_width")
    if not cs or not cw or cs.startswith("Unknown"):
        return None
    gen = {"2.5": 1, "5.0": 2, "8.0": 3, "16.0": 4, "32.0": 5, "64.0": 6}

    def text(s, w):
        g = gen.get(s.split()[0])
        return "PCIe {}.0 x{}".format(g, w) if g else "{} x{}".format(s, w)
    t = text(cs, cw)
    if ms and mw and (ms, mw) != (cs, cw):
        t += " (möglich: {}; Energiesparen senkt oft die Stufe im Leerlauf)".format(text(ms, mw))
    return t


def grafik(pci):
    kinder = []
    nv = {}
    if hilfen.programm_vorhanden("nvidia-smi"):
        out = hilfen.befehl(["nvidia-smi", "--query-gpu=pci.bus_id,name,driver_version,memory.total,vbios_version",
                             "--format=csv,noheader,nounits"]) or ""
        for zeile in out.strip().splitlines():
            t = [x.strip() for x in zeile.split(",")]
            if len(t) == 5:
                nv[t[0].lower()[-12:]] = t
    for p in pci:
        if not p["klasse_hex"].startswith("03"):
            continue
        d = p["pfad"]
        vram = hilfen.lies_zahl(d + "/mem_info_vram_total")
        werte = [("Hersteller", p["hersteller"]), ("Grafikchip", p["geraet"]), ("Treiber", p["treiber"]),
                 ("Grafikspeicher", hilfen.groesse(vram, 0) if vram else None),
                 ("Anbindung", _pcie_link(d)), ("PCI-Adresse", p["adresse"]),
                 ("VBIOS", hilfen.lies(d + "/vbios_version"))]
        n = nv.get(p["adresse"].lower()[-12:])
        if n:
            werte += [("NVIDIA-Treiber", n[2]), ("Grafikspeicher", "{} MB".format(n[3])), ("VBIOS", n[4])]
        kinder.append(knoten(kennungen.kurzer_gpu_name(p["hersteller"], p["geraet"]), "video-display-symbolic", werte))
    return knoten("Grafik", "video-display-symbolic", [("Grafikchips", str(len(kinder)))], kinder)


def monitore():
    kinder = []
    for k in hilfen.eintraege("/sys/class/drm"):
        if not re.match(r"^card\d+-", k):
            continue
        d = "/sys/class/drm/" + k
        if hilfen.lies(d + "/status") != "connected":
            continue
        e = firmware.edid_auswerten(hilfen.lies_bytes(d + "/edid"))
        anschluss = k.split("-", 1)[1]
        modus = (hilfen.lies(d + "/modes", "") or "").split("\n")[0] or None
        if not e:
            kinder.append(knoten("Monitor an " + anschluss, "video-display-symbolic",
                                 [("Anschluss", anschluss), ("Auflösung", modus)]))
            continue
        name = e.get("name") or "{} {}".format(e["hersteller"], e["produkt"])
        aufl = e.get("aufloesung")
        werte = [("Hersteller", e["hersteller"]), ("Modell", e.get("name")), ("Produktkennung", e["hersteller_kennung"] + e["produkt"]),
                 ("Anschluss", anschluss),
                 ("Native Auflösung", "{} × {}{}".format(aufl[0], aufl[1], " bei {} Hz".format(
                     hilfen.zahl(e["hz"], 0 if e["hz"] == int(e["hz"]) else 1)) if e.get("hz") else "") if aufl else None),
                 ("Bildgröße", "{} × {} cm ({} Zoll)".format(e["breite_cm"], e["hoehe_cm"], hilfen.zahl(e["zoll"], 1))
                  if e.get("zoll") else None),
                 ("Baujahr", "{}{}".format(e["jahr"], " (Woche {})".format(e["woche"]) if e.get("woche") else "")
                  if e.get("jahr") else None),
                 ("EDID-Version", e["edid_version"])]
        kinder.append(knoten(name, "video-display-symbolic", werte))
    return knoten("Monitore", "video-display-symbolic", [("Angeschlossen", str(len(kinder)))], kinder)


def laufwerke(root_daten=None):
    kinder = []
    smart = (root_daten or {}).get("smart", {})
    for b in hilfen.eintraege("/sys/block"):
        if b.startswith(("loop", "ram", "zram", "dm-", "md", "fd", "nbd")):
            continue
        d = "/sys/block/" + b
        if not hilfen.existiert(d + "/device"):
            continue
        real = hilfen.echter_pfad(d + "/device")
        groesse = (hilfen.lies_zahl(d + "/size") or 0) * 512
        if b.startswith("sr"):
            art = "Optisches Laufwerk"
        elif b.startswith("nvme"):
            art = "NVMe-SSD"
        elif "/usb" in real:
            art = "USB-Laufwerk"
        elif b.startswith("mmcblk"):
            art = "Speicherkarte / eMMC"
        elif hilfen.lies(d + "/queue/rotational") == "1":
            art = "Festplatte (HDD)"
        elif b.startswith("vd"):
            art = "Virtuelles Laufwerk"
        else:
            art = "SSD (SATA)"
        modell = hilfen.saeubern(hilfen.lies(d + "/device/model")) or \
            hilfen.saeubern(hilfen.lies(d + "/device/name")) or b
        partitionen = [p for p in hilfen.eintraege(d) if p.startswith(b)]
        nvme_ctrl = real if b.startswith("nvme") else None
        werte = [("Gerät", "/dev/" + b), ("Art", art), ("Modell", modell),
                 ("Hersteller", hilfen.saeubern(hilfen.lies(d + "/device/vendor"))),
                 ("Kapazität", "{} ({})".format(hilfen.groesse_dezimal(groesse), hilfen.groesse(groesse))
                  if groesse else "kein Medium"),
                 ("Firmware", hilfen.saeubern(hilfen.lies(d + "/device/firmware_rev") or hilfen.lies(d + "/device/rev"))),
                 ("Partitionen", str(len(partitionen))),
                 ("Wechseldatenträger", "ja" if hilfen.lies(d + "/removable") == "1" else None),
                 ("Anbindung", _pcie_link(sensoren.pci_vorfahr(nvme_ctrl)) if nvme_ctrl and sensoren.pci_vorfahr(nvme_ctrl) else None)]
        if b in smart:
            werte.append(("SMART-Zustand", smart[b]))
        kinder.append(knoten("{} ({})".format(modell, hilfen.groesse_dezimal(groesse) if groesse else b),
                             "drive-harddisk-symbolic", werte))
    return knoten("Laufwerke", "drive-harddisk-symbolic", [("Anzahl", str(len(kinder)))], kinder)


def netzwerk():
    kinder = []
    for n in hilfen.eintraege("/sys/class/net"):
        d = "/sys/class/net/" + n
        if n == "lo" or not hilfen.existiert(d + "/device"):
            continue
        real = hilfen.echter_pfad(d + "/device")
        pci = sensoren.pci_vorfahr(real)
        modell = None
        if "/usb" in real:
            modell = usb_produkt(real)
        elif pci:
            p = kennungen.pci_geraet(pci)
            modell = p[1] if p else None
        wlan = hilfen.existiert(d + "/wireless") or hilfen.existiert(d + "/phy80211")
        tempo = hilfen.lies_zahl(d + "/speed")
        treiber = os.path.basename(hilfen.echter_pfad(d + "/device/driver")) if hilfen.existiert(d + "/device/driver") else None
        kinder.append(knoten("{} – {}".format(n, modell or treiber or "Netzwerkgerät"),
                             "network-wireless-symbolic" if wlan else "network-wired-symbolic", [
            ("Schnittstelle", n), ("Art", "WLAN" if wlan else "Kabel (Ethernet)"), ("Modell", modell),
            ("Treiber", treiber), ("Status", {"up": "verbunden", "down": "getrennt"}.get(hilfen.lies(d + "/operstate"),
                                                                                       hilfen.lies(d + "/operstate"))),
            ("Geschwindigkeit", "{} Mbit/s".format(hilfen.zahl(tempo)) if tempo and tempo > 0 else None)]))
    return knoten("Netzwerk", "network-workgroup-symbolic", [("Adapter", str(len(kinder)))], kinder)


def usb_produkt(realpfad):
    teile = realpfad.split("/")
    for i in range(len(teile), 0, -1):
        d = "/".join(teile[:i])
        if hilfen.existiert(d + "/idVendor"):
            name = hilfen.saeubern(hilfen.lies(d + "/product"))
            if name:
                return name
            v, p = kennungen.usb_name(hilfen.lies(d + "/idVendor"), hilfen.lies(d + "/idProduct"))
            return p or v
    return None


def usb_geraete():
    kinder = []
    basis = "/sys/bus/usb/devices"
    for u in hilfen.eintraege(basis):
        d = basis + "/" + u
        if ":" in u or not hilfen.existiert(d + "/idVendor"):
            continue
        v, p = hilfen.lies(d + "/idVendor"), hilfen.lies(d + "/idProduct")
        hv, hp = kennungen.usb_name(v, p)
        hersteller = hilfen.saeubern(hilfen.lies(d + "/manufacturer")) or hv
        produkt = hilfen.saeubern(hilfen.lies(d + "/product")) or hp or "Gerät {}:{}".format(v, p)
        if u.startswith("usb"):
            continue  # Root-Hubs des Controllers
        tempo = hilfen.lies(d + "/speed")
        version = {"1.5": "USB 1.0 (Low Speed)", "12": "USB 1.1 (Full Speed)", "480": "USB 2.0 (High Speed)",
                   "5000": "USB 3.2 Gen 1 (5 Gbit/s)", "10000": "USB 3.2 Gen 2 (10 Gbit/s)",
                   "20000": "USB 3.2 Gen 2×2 (20 Gbit/s)", "40000": "USB4 (40 Gbit/s)"}.get(tempo, tempo)
        klasse = hilfen.lies(d + "/bDeviceClass")
        kinder.append(knoten(produkt, "input-keyboard-symbolic" if klasse == "03" else "drive-removable-media-symbolic", [
            ("Hersteller", hersteller), ("Produkt", produkt), ("Kennung", "{}:{}".format(v, p)),
            ("Geschwindigkeit", version), ("Anschluss", u),
            ("Hub", "ja ({} Ports)".format(hilfen.lies(d + "/maxchild")) if klasse == "09" else None)]))
    return knoten("USB-Geräte", "drive-removable-media-symbolic", [("Anzahl", str(len(kinder)))], kinder)


def audio():
    kinder = []
    text = hilfen.lies("/proc/asound/cards", "") or ""
    for m in re.finditer(r"^\s*(\d+)\s+\[[^\]]*\]:\s*(.+?)\s+-\s+(.+)$", text, re.M):
        kinder.append(knoten(m.group(3).strip(), "audio-card-symbolic",
                             [("Karte", m.group(1)), ("Treiber", m.group(2).strip())]))
    return knoten("Audio", "audio-card-symbolic", [("Soundkarten", str(len(kinder)))], kinder)


def akkus():
    kinder = []
    for a in hilfen.eintraege("/sys/class/power_supply"):
        d = "/sys/class/power_supply/" + a
        if hilfen.lies(d + "/type") != "Battery" or hilfen.lies(d + "/scope") == "Device":
            continue
        neu = hilfen.lies_zahl(d + "/energy_full_design") or hilfen.lies_zahl(d + "/charge_full_design")
        jetzt = hilfen.lies_zahl(d + "/energy_full") or hilfen.lies_zahl(d + "/charge_full")
        einheit = "Wh" if hilfen.existiert(d + "/energy_full_design") else "Ah"
        verschleiss = None
        if neu and jetzt:
            verschleiss = "{} % (Restkapazität {} %)".format(hilfen.zahl(max(0, 100.0 - 100.0 * jetzt / neu), 1),
                                                             hilfen.zahl(100.0 * jetzt / neu, 1))
        status = {"Charging": "lädt", "Discharging": "entlädt", "Full": "voll", "Not charging": "lädt nicht"}
        kinder.append(knoten("{} ({})".format(hilfen.saeubern(hilfen.lies(d + "/model_name")) or "Akku", a),
                             "battery-symbolic", [
            ("Hersteller", hilfen.saeubern(hilfen.lies(d + "/manufacturer"))),
            ("Technik", hilfen.lies(d + "/technology")),
            ("Kapazität neu", "{} {}".format(hilfen.zahl(neu / 1e6, 1), einheit) if neu else None),
            ("Kapazität jetzt", "{} {}".format(hilfen.zahl(jetzt / 1e6, 1), einheit) if jetzt else None),
            ("Verschleiß", verschleiss), ("Ladezyklen", hilfen.lies(d + "/cycle_count")),
            ("Ladestand", "{} %".format(hilfen.lies(d + "/capacity")) if hilfen.lies(d + "/capacity") else None),
            ("Status", status.get(hilfen.lies(d + "/status"), hilfen.lies(d + "/status")))]))
    return knoten("Akku", "battery-symbolic", [("Akkus", str(len(kinder)) if kinder else "keiner")], kinder)


def sensortreiber():
    chips = []
    for h in hilfen.eintraege("/sys/class/hwmon"):
        chips.append(hilfen.lies("/sys/class/hwmon/{}/name".format(h), h))
    board = [c for c in chips if c.startswith(sensoren.BOARD_PRAEFIXE) and c != "acpitz"]
    werte = [("Geladene Sensortreiber", ", ".join(sorted(set(chips))) or "keine")]
    if board:
        werte.append(("Mainboard-Sensoren", "vorhanden ({})".format(", ".join(sorted(set(board))))))
    else:
        hersteller = _dmi("board_vendor") or _dmi("sys_vendor") or ""
        tipp = None
        for name, t in TREIBER_TIPPS:
            if name.lower() in hersteller.lower():
                tipp = t
                break
        werte.append(("Mainboard-Sensoren", "nicht gefunden – Spannungen und Mainboard-Lüfter fehlen deshalb"))
        werte.append(("Vorschlag", ((tr("Passender Treiber für {}: {}. ").format(hersteller, tr(tipp))) if tipp else "") +
                      tr("Erkennung starten mit „sudo sensors-detect“ (Paket lm-sensors) und danach neu starten.")))
    return knoten("Sensortreiber", "dialog-information-symbolic", werte)


def pci_knoten(pci):
    kinder = []
    for p in pci:
        kinder.append(knoten("{} {}".format(p["hersteller"], p["geraet"]), "application-x-firmware-symbolic", [
            ("Adresse", p["adresse"]), ("Klasse", p["klasse"] + (" – " + p["unterklasse"] if p["unterklasse"] else "")),
            ("Hersteller", p["hersteller"]), ("Gerät", p["geraet"]), ("Treiber", p["treiber"]),
            ("Anbindung", _pcie_link(p["pfad"]))]))
    return knoten("PCI-Geräte", "application-x-firmware-symbolic", [("Anzahl", str(len(kinder)))], kinder)


# ------------------------------------------------------------------ Gesamt

def sammeln(root_daten=None):
    """Erfasst alles. Einzelne Bereiche dürfen scheitern, ohne das Ganze zu verhindern."""
    pci = []
    try:
        pci = pci_geraete()
    except Exception:
        pass
    bereiche = [
        ("Betriebssystem", betriebssystem), ("Prozessor", prozessor), ("Mainboard", mainboard),
        ("Arbeitsspeicher", lambda: arbeitsspeicher(root_daten)), ("Grafik", lambda: grafik(pci)),
        ("Monitore", monitore), ("Laufwerke", lambda: laufwerke(root_daten)), ("Netzwerk", netzwerk),
        ("Audio", audio), ("Akku", akkus), ("USB", usb_geraete), ("PCI", lambda: pci_knoten(pci)),
        ("Sensortreiber", sensortreiber),
    ]
    erg = []
    for name, f in bereiche:
        try:
            erg.append(f())
        except Exception as fehler:  # pragma: no cover - Schutz vor exotischer Hardware
            erg.append(knoten(name, "dialog-warning-symbolic", [("Fehler", "{}: {}".format(type(fehler).__name__, fehler))]))
    return erg


def zusammenfassung(inventar):
    """Kurzfassung für die Übersichtsseite: [(Bereich, Text)]."""
    nach = dict((k["titel"], k) for k in inventar)

    def wert(bereich, name):
        for k, v in nach.get(bereich, {}).get("werte", []):
            if k == name:
                return v
        return None
    zeilen = []
    zeilen.append(("Prozessor", "{} ({})".format(wert("Prozessor", "Modell"),
                                                                wert("Prozessor", "Kerne / Threads"))))
    board = " ".join(x for x in (wert("Mainboard und BIOS", "Mainboard-Hersteller"),
                                 wert("Mainboard und BIOS", "Mainboard-Modell")) if x)
    system = " ".join(x for x in (wert("Mainboard und BIOS", "System-Hersteller"),
                                  wert("Mainboard und BIOS", "System-Modell")) if x)
    for lang, kurz in (("ASUSTeK COMPUTER INC.", "ASUS"), ("Micro-Star International Co., Ltd.", "MSI"),
                       ("Gigabyte Technology Co., Ltd.", "Gigabyte"), ("ASRock Incorporation", "ASRock")):
        board = board.replace(lang, kurz)
    zeilen.append(("Mainboard", board or system or "–"))
    zeilen.append(("BIOS", " vom ".join(x for x in (wert("Mainboard und BIOS", "BIOS-Version"),
                                                   wert("Mainboard und BIOS", "BIOS-Datum")) if x) or "–"))
    ram = wert("Arbeitsspeicher", "Installiert") or wert("Arbeitsspeicher", "Nutzbar (laut Kernel)")
    module = [k["titel"] for k in nach.get("Arbeitsspeicher", {}).get("kinder", []) if "leer" not in k["titel"]]
    zeilen.append(("Arbeitsspeicher", ram + (" – {} Module".format(len(module)) if module else "")))
    for g in nach.get("Grafik", {}).get("kinder", []):
        zeilen.append(("Grafik", g["titel"]))
    for m in nach.get("Monitore", {}).get("kinder", []):
        w = dict(m["werte"])
        zeilen.append(("Monitor", "{} – {}".format(m["titel"], w.get("Native Auflösung") or w.get("Auflösung") or "")))
    for l in nach.get("Laufwerke", {}).get("kinder", []):
        zeilen.append(("Laufwerk", l["titel"]))
    zeilen.append(("Betriebssystem", "{} (Kernel {}, {})".format(wert("Betriebssystem", "System"),
                                                                 wert("Betriebssystem", "Kernel"),
                                                                 wert("Betriebssystem", "Sitzung") or "ohne Desktop")))
    return zeilen


def root_daten_sammeln():
    """Nur als root: Daten, die normale Benutzer nicht lesen dürfen (für pkexec)."""
    import binascii
    erg = {"zeit": time.time()}
    dmi = hilfen.lies_bytes("/sys/firmware/dmi/tables/DMI")
    if dmi:
        erg["dmi"] = binascii.hexlify(dmi).decode("ascii")
    smart = {}
    if hilfen.programm_vorhanden("smartctl"):
        for b in hilfen.eintraege("/sys/block"):
            if b.startswith(("loop", "ram", "zram", "dm-", "md", "sr", "fd", "nbd")):
                continue
            out = None
            try:
                import subprocess
                p = subprocess.Popen(["smartctl", "-H", "/dev/" + b], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, universal_newlines=True)
                out = p.communicate(timeout=15)[0]
            except Exception:
                out = None
            if not out:
                continue
            if re.search(r"PASSED|: OK", out):
                smart[b] = "in Ordnung (SMART-Selbsttest bestanden)"
            elif re.search(r"FAILED", out):
                smart[b] = "FEHLER – Laufwerk bald austauschen, Daten sichern!"
    erg["smart"] = smart
    return erg
