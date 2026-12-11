# -*- coding: utf-8 -*-
"""Liest alle Sensoren, die Linux ohne Administratorrechte bereitstellt.

Quellen: hwmon (alle Sensortreiber), thermische Zonen, /proc/stat (Auslastung),
cpufreq (Takt), /proc/meminfo, /proc/diskstats, Netzwerkstatistik, amdgpu-sysfs,
Intel-GPU-Takt, nvidia-smi, Akku (power_supply) und – falls lesbar – RAPL (CPU-Leistung).
"""
import collections
import os
import re
import time

from . import hilfen, kennungen, sprache

# Arten mit Einheit und Nachkommastellen für die Anzeige
ARTEN = collections.OrderedDict([
    ("temperatur", ("°C", 1)),
    ("spannung", ("V", 3)),
    ("luefter", ("U/min", 0)),
    ("pwm", ("%", 0)),
    ("leistung", ("W", 1)),
    ("strom", ("A", 2)),
    ("takt", ("MHz", 0)),
    ("auslastung", ("%", 1)),
    ("speicher", ("GB", 2)),
    ("vram", ("MB", 0)),
    ("durchsatz", ("MB/s", 2)),
    ("feuchte", ("%", 1)),
    ("prozent", ("%", 0)),
    ("energie", ("Wh", 2)),
])

# Reihenfolge der Gruppen in der Sensortabelle
RANG_SYSTEM, RANG_CPU, RANG_BOARD, RANG_RAM, RANG_GPU, RANG_LAUFWERK, RANG_NETZ, RANG_AKKU, RANG_SONST = \
    0, 10, 20, 30, 40, 50, 60, 70, 80

CPU_CHIPS = ("k10temp", "coretemp", "zenpower", "amd_energy", "fam15h_power", "via_cputemp",
             "cpu_thermal", "cpu-thermal", "cputemp", "x86_pkg_temp", "zenergy")
GPU_CHIPS = ("amdgpu", "radeon", "nouveau", "i915", "xe", "nvidia")
RAM_CHIPS = ("spd5118", "jc42", "ee1004")
LAUFWERK_CHIPS = ("nvme", "drivetemp")
BOARD_PRAEFIXE = ("nct", "it8", "it87", "asus", "asusec", "f71", "f75", "w83", "gigabyte", "dell",
                  "thinkpad", "applesmc", "hp", "sch5", "acpitz", "lenovo", "msi", "nzxt", "oxp",
                  "steamdeck", "framework", "cros_ec", "macsmc", "surface", "eeepc", "ideapad",
                  "acer", "toshiba", "sony", "samsung", "fujitsu", "pc87", "lm", "adt", "max",
                  "emc", "smsc", "atk0110", "aquacomputer", "corsair", "nzxt", "ec_", "legion")

UEBERSETZUNG = {
    "edge": "GPU (Rand)", "junction": "GPU-Hotspot", "mem": "Grafikspeicher",
    "ppt": "Leistung (PPT)", "vddgfx": "GPU-Kernspannung", "vddnb": "SoC-Spannung",
    "sclk": "GPU-Takt", "mclk": "Speichertakt", "fclk": "Fabric-Takt",
    "composite": "Gesamt (Composite)", "cpu": "CPU", "motherboard": "Mainboard",
    "chipset": "Chipsatz", "vrm": "Spannungswandler (VRM)", "cpu package": "CPU-Paket",
    "water_in": "Wasser Zulauf", "water_out": "Wasser Rücklauf", "t_sensor": "Externer Fühler",
    "cpu_opt": "CPU_OPT-Lüfter", "cpu_fan": "CPU-Lüfter", "chassis": "Gehäuse",
    "systin": "System (SYSTIN)", "cputin": "CPU (CPUTIN)", "auxtin": "Hilfsfühler (AUXTIN)",
    "peci agent 0": "CPU (PECI)", "pch_chip_temp": "PCH", "vcore": "CPU-Kernspannung (Vcore)",
    "pch_chip_cpu_max_temp": "PCH (CPU-Max)", "tctl": "Tctl (Steuerwert)",
    "slow ppt": "Leistung (Slow PPT)", "fast ppt": "Leistung (Fast PPT)",
}


def _uebersetze(label):
    t = label.strip()
    k = t.lower()
    if k in UEBERSETZUNG:
        return UEBERSETZUNG[k]
    m = re.match(r"^core (\d+)$", k)
    if m:
        return "Kern " + m.group(1)
    m = re.match(r"^package id (\d+)$", k)
    if m:
        return "CPU-Paket " + m.group(1)
    m = re.match(r"^tccd(\d+)$", k)
    if m:
        return "CCD {} (Tccd{})".format(m.group(1), m.group(1))
    m = re.match(r"^sensor (\d+)$", k)
    if m:
        return "Fühler " + m.group(1)
    return t


class Gruppe(object):
    __slots__ = ("kennung", "name", "rang", "sensoren", "hinweis")

    def __init__(self, kennung, name, rang, hinweis=None):
        self.kennung = kennung
        self.name = name
        self.rang = rang
        self.sensoren = []
        self.hinweis = hinweis


class Sensor(object):
    __slots__ = ("kennung", "name", "art", "wert", "warn", "krit", "gruppe", "_lesen")

    def __init__(self, gruppe, kanal, name, art, lesen, warn=None, krit=None):
        self.gruppe = gruppe
        self.kennung = gruppe.kennung + "/" + kanal
        self.name = name
        self.art = art
        self._lesen = lesen
        self.wert = None
        self.warn = warn
        self.krit = krit

    @property
    def einheit(self):
        return einheit(self.art)

    def anzeige(self, wert=None):
        return formatiere(self.wert if wert is None else wert, self.art)

    @property
    def zustand(self):
        """'krit', 'warn' oder None."""
        if self.wert is None:
            return None
        if self.krit is not None and self.wert >= self.krit:
            return "krit"
        if self.warn is not None and self.wert >= self.warn:
            return "warn"
        return None


def einheit(art):
    e = ARTEN[art][0]
    return "RPM" if e == "U/min" and sprache.englisch() else e


def formatiere(wert, art):
    if wert is None:
        return "–"
    stellen = ARTEN[art][1]
    if art == "durchsatz" and wert < 1:
        return "{} kB/s".format(hilfen.zahl(wert * 1000, 0))
    if art == "leistung" and wert < 10:
        stellen = 2
    return "{} {}".format(hilfen.zahl(wert, stellen), einheit(art))


# ------------------------------------------------------------------ Hilfen

def cpu_modell():
    text = hilfen.lies("/proc/cpuinfo", "") or ""
    for schluessel in ("model name", "Model", "Hardware", "cpu model", "Processor"):
        m = re.search(r"^" + schluessel + r"\s*:\s*(.+)$", text, re.M)
        if m:
            return bereinige_cpu_name(m.group(1))
    return "Prozessor"


def bereinige_cpu_name(name):
    n = re.sub(r"\((R|TM|tm|r)\)", "", name)
    n = re.sub(r"\s+(\d+|Twelve|Sixteen|Eight|Six|Four|Quad|Dual|Twenty|Thirty)[- ]Core Processor\s*$", "", n)
    n = n.replace(" CPU ", " ").replace(" Processor", "")
    return " ".join(n.split())


def pci_vorfahr(realpfad):
    """Nächster PCI-Geräteordner oberhalb eines sysfs-Pfads (oder None)."""
    teile = realpfad.split("/")
    for i in range(len(teile), 0, -1):
        if re.match(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$", teile[i - 1]):
            return "/".join(teile[:i])
    return None


def board_name():
    v = hilfen.saeubern(hilfen.lies("/sys/class/dmi/id/board_vendor"))
    n = hilfen.saeubern(hilfen.lies("/sys/class/dmi/id/board_name"))
    if v and n:
        v = v.replace("ASUSTeK COMPUTER INC.", "ASUS").replace("Micro-Star International Co., Ltd.", "MSI") \
             .replace("Gigabyte Technology Co., Ltd.", "Gigabyte").replace("ASRock", "ASRock")
        return "{} {}".format(v, n)
    p = hilfen.saeubern(hilfen.lies("/sys/class/dmi/id/product_name"))
    return p or "Mainboard"


def _datei_leser(pfad, faktor=1.0, plausibel=None):
    def lesen():
        w = hilfen.lies_zahl(pfad)
        if w is None:
            return None
        w = w * faktor
        if plausibel and not plausibel(w):
            return None
        return w
    return lesen


def _temp_plausibel(w):
    return -60 < w < 250


# ------------------------------------------------------------------ Sammler

class Sammler(object):
    """Findet alle Sensoren und liest sie auf Anforderung neu ein."""

    def __init__(self):
        self.gruppen = []
        self._nach_schluessel = {}
        self._zaehler = {}          # für Raten: name -> (zeit, wert)
        self._nvidia = None
        self._nvidia_daten = None
        self._cache_stat = None
        self._cache_disk = None
        self._jetzt = time.time()
        self.hinweise = []
        self.entdecken()

    # --- Verwaltung
    def _gruppe(self, schluessel, name, rang, hinweis=None):
        g = self._nach_schluessel.get(schluessel)
        if g is None:
            g = Gruppe(schluessel, name, rang, hinweis)
            self._nach_schluessel[schluessel] = g
            self.gruppen.append(g)
        return g

    def alle_sensoren(self):
        for g in self.gruppen:
            for s in g.sensoren:
                yield s

    def sensor(self, kennung):
        for s in self.alle_sensoren():
            if s.kennung == kennung:
                return s
        return None

    def _rate(self, name, wert, jetzt):
        """Änderung pro Sekunde eines Zählers (None beim ersten Aufruf oder Zählerüberlauf)."""
        alt = self._zaehler.get(name)
        self._zaehler[name] = (jetzt, wert)
        if alt is None or wert is None or alt[1] is None:
            return None
        dt = jetzt - alt[0]
        if dt <= 0 or wert < alt[1]:
            return None
        return (wert - alt[1]) / dt

    # --- Entdeckung
    def entdecken(self):
        self.gruppen = []
        self._nach_schluessel = {}
        self.hinweise = []
        self._system()
        self._hwmon()
        self._thermalzonen()
        self._rapl()
        self._gpu_sysfs()
        self._nvidia_smi()
        self._laufwerke()
        self._netzwerk()
        self._akkus()
        # leere Gruppen entfernen, sortieren
        self.gruppen = [g for g in self.gruppen if g.sensoren]
        self.gruppen.sort(key=lambda g: (g.rang, hilfen.natuerlich(g.name)))

    def lesen(self):
        """Liest alle Sensoren neu. Gibt die Gruppenliste zurück."""
        jetzt = time.time()
        self._jetzt = jetzt
        self._cache_stat = None
        self._cache_disk = None
        self._nvidia_daten = None
        for g in self.gruppen:
            for s in g.sensoren:
                try:
                    s.wert = s._lesen()
                except Exception:  # ein defekter Sensor darf nie das Programm stoppen
                    s.wert = None
        return self.gruppen

    # --- System: CPU-Auslastung, Takt, Arbeitsspeicher
    def _proc_stat(self):
        if self._cache_stat is None:
            werte = {}
            for zeile in (hilfen.lies("/proc/stat", "") or "").splitlines():
                if zeile.startswith("cpu"):
                    t = zeile.split()
                    zahlen = [int(x) for x in t[1:]]
                    leerlauf = zahlen[3] + (zahlen[4] if len(zahlen) > 4 else 0)
                    werte[t[0]] = (sum(zahlen[:8]), leerlauf)
            self._cache_stat = werte
        return self._cache_stat

    def _auslastung_leser(self, name):
        def lesen():
            w = self._proc_stat().get(name)
            if w is None:
                return None
            alt = self._zaehler.get("stat-" + name)
            self._zaehler["stat-" + name] = w
            if alt is None:
                return None
            gesamt = w[0] - alt[0]
            if gesamt <= 0:
                return None
            return max(0.0, min(100.0, 100.0 * (gesamt - (w[1] - alt[1])) / gesamt))
        return lesen

    def _system(self):
        modell = cpu_modell()
        g = self._gruppe("system:cpu", "CPU: {} – Takt und Auslastung".format(modell), RANG_SYSTEM)
        cpus = [c for c in hilfen.eintraege("/sys/devices/system/cpu") if re.match(r"^cpu\d+$", c)]
        # erster Thread je physischem Kern
        kerne = collections.OrderedDict()
        for c in cpus:
            basis = "/sys/devices/system/cpu/" + c
            if hilfen.lies(basis + "/online", "1") == "0":
                continue
            paket = hilfen.lies(basis + "/topology/physical_package_id", "0")
            kern = hilfen.lies(basis + "/topology/core_id", c)
            kerne.setdefault((paket, kern), c)
        takt_dateien = []
        for (paket, kern), c in kerne.items():
            p = "/sys/devices/system/cpu/{}/cpufreq/scaling_cur_freq".format(c)
            if hilfen.existiert(p):
                takt_dateien.append((paket, kern, c, p))

        if takt_dateien:
            def mittel():
                w = [hilfen.lies_zahl(t[3]) for t in takt_dateien]
                w = [x for x in w if x]
                return sum(w) / len(w) / 1000.0 if w else None

            def hoechster():
                w = [hilfen.lies_zahl(t[3]) for t in takt_dateien]
                w = [x for x in w if x]
                return max(w) / 1000.0 if w else None
            g.sensoren.append(Sensor(g, "takt-mittel", "Kerntakt (Durchschnitt)", "takt", mittel))
            g.sensoren.append(Sensor(g, "takt-max", "Kerntakt (höchster Kern)", "takt", hoechster))
        else:
            # ältere VMs ohne cpufreq: Wert aus /proc/cpuinfo
            def cpuinfo_takt():
                w = re.findall(r"^cpu MHz\s*:\s*([\d.]+)", hilfen.lies("/proc/cpuinfo", "") or "", re.M)
                return sum(float(x) for x in w) / len(w) if w else None
            g.sensoren.append(Sensor(g, "takt-mittel", "Kerntakt (Durchschnitt)", "takt", cpuinfo_takt))
        g.sensoren.append(Sensor(g, "last", "CPU-Auslastung gesamt", "auslastung", self._auslastung_leser("cpu")))
        mehrere_pakete = len(set(k[0] for k in kerne)) > 1
        for paket, kern, c, p in takt_dateien:
            name = "Kern {} Takt".format(kern) if not mehrere_pakete else "CPU {} Kern {} Takt".format(paket, kern)
            g.sensoren.append(Sensor(g, "takt-" + c, name, "takt", _datei_leser(p, 0.001)))
        t = self._gruppe("system:threads", "CPU-Auslastung je Thread", RANG_SYSTEM + 1)
        for c in cpus:
            if hilfen.lies("/sys/devices/system/cpu/{}/online".format(c), "1") == "0":
                continue
            t.sensoren.append(Sensor(t, "last-" + c, "Thread {} Auslastung".format(c[3:]), "auslastung",
                                     self._auslastung_leser(c)))

        m = self._gruppe("system:ram", "Arbeitsspeicher", RANG_SYSTEM + 2)

        def meminfo(feld):
            t = hilfen.lies("/proc/meminfo", "") or ""
            r = re.search(r"^" + feld + r":\s+(\d+)", t, re.M)
            return int(r.group(1)) * 1024 if r else None

        def belegt():
            gesamt, frei = meminfo("MemTotal"), meminfo("MemAvailable")
            if gesamt is None or frei is None:
                return None
            return (gesamt - frei) / 1e9

        def verfuegbar():
            frei = meminfo("MemAvailable")
            return frei / 1e9 if frei is not None else None

        def last():
            gesamt, frei = meminfo("MemTotal"), meminfo("MemAvailable")
            if not gesamt or frei is None:
                return None
            return 100.0 * (gesamt - frei) / gesamt

        def swap():
            g_, f_ = meminfo("SwapTotal"), meminfo("SwapFree")
            if not g_:
                return None
            return (g_ - f_) / 1e9
        m.sensoren.append(Sensor(m, "belegt", "Belegt", "speicher", belegt))
        m.sensoren.append(Sensor(m, "frei", "Verfügbar", "speicher", verfuegbar))
        m.sensoren.append(Sensor(m, "last", "Auslastung", "auslastung", last))
        if meminfo("SwapTotal"):
            m.sensoren.append(Sensor(m, "swap", "Auslagerung belegt", "speicher", swap))

    # --- hwmon
    def _hwmon_gruppe(self, chip, geraet_real):
        pci = pci_vorfahr(geraet_real) if geraet_real else None
        pci_klasse = (hilfen.lies(pci + "/class", "") or "")[2:4] if pci else ""
        if chip in CPU_CHIPS:
            return self._gruppe("cpu", "CPU: " + cpu_modell(), RANG_CPU)
        if chip in GPU_CHIPS or pci_klasse == "03":
            return self._gpu_gruppe(pci, chip)
        if chip in RAM_CHIPS:
            m = re.search(r"/(\d+)-00([0-9a-f]{2})$", geraet_real or "")
            name = "RAM-Modul (SPD-Adresse 0x{})".format(m.group(2)) if m else "RAM-Modul"
            if m:
                name = "RAM-Modul {} (SPD-Adresse 0x{})".format(int(m.group(2), 16) - 0x50 + 1, m.group(2)) \
                    if 0x50 <= int(m.group(2), 16) <= 0x57 else name
            return self._gruppe("ram:" + (geraet_real or chip), name, RANG_RAM)
        if chip in LAUFWERK_CHIPS:
            return self._laufwerk_gruppe(geraet_real)
        if pci_klasse == "02" or chip.startswith(("r8169", "iwlwifi", "mt79", "ath", "igc", "ixgbe", "e1000", "bnxt")):
            return self._netz_gruppe_pci(pci)
        if "/power_supply/" in (geraet_real or ""):
            return None  # Akkus werden separat gelesen
        if chip.startswith(BOARD_PRAEFIXE) or chip in ("asus", "acpitz", "pch_cannonlake", "pch_skylake"):
            name = "Mainboard: {} ({})".format(board_name(), chip)
            return self._gruppe("board:" + chip + ":" + (geraet_real or ""), name, RANG_BOARD)
        return self._gruppe("hwmon:" + chip + ":" + (geraet_real or ""), "Sensor-Chip: " + chip, RANG_SONST)

    def _gpu_gruppe(self, pci, chip=None):
        name = "Grafik"
        if pci:
            n = kennungen.pci_geraet(pci)
            if n:
                name = kennungen.kurzer_gpu_name(*n)
        return self._gruppe("gpu:" + (pci or chip or "?"), "GPU: " + name, RANG_GPU)

    def _netz_gruppe_pci(self, pci):
        name = "Netzwerkkarte"
        ifs = []
        if pci:
            n = kennungen.pci_geraet(pci)
            if n:
                name = n[1]
            ifs = hilfen.eintraege(pci + "/net")
        titel = "Netzwerk: {}".format(name) + (" ({})".format(", ".join(ifs)) if ifs else "")
        return self._gruppe("netz:" + (pci or "?"), titel, RANG_NETZ)

    def _laufwerk_gruppe(self, geraet_real):
        modell = hilfen.saeubern(hilfen.lies((geraet_real or "") + "/model")) or "Laufwerk"
        return self._gruppe("disk:" + (geraet_real or "?"), "Laufwerk: " + modell, RANG_LAUFWERK)

    def _hwmon(self):
        basis = "/sys/class/hwmon"
        muster = re.compile(r"^(temp|in|fan|power|curr|humidity|freq|pwm)(\d+)(?:_(input|average))?$")
        for h in hilfen.eintraege(basis):
            d = basis + "/" + h
            chip = hilfen.lies(d + "/name", h) or h
            geraet_real = hilfen.echter_pfad(d + "/device") if hilfen.existiert(d + "/device") else None
            try:
                g = self._hwmon_gruppe(chip, geraet_real)
            except Exception:
                g = self._gruppe("hwmon:" + h, "Sensor-Chip: " + chip, RANG_SONST)
            if g is None:
                continue
            dateien = set(hilfen.eintraege(d))
            kanaele = []
            for f in sorted(dateien, key=hilfen.natuerlich):
                m = muster.match(f)
                if not m:
                    continue
                typ, nr, suffix = m.group(1), m.group(2), m.group(3)
                if typ == "pwm" and suffix:
                    continue
                if typ != "pwm" and not suffix:
                    continue
                if typ == "power" and suffix == "average" and "power{}_input".format(nr) in dateien:
                    continue
                kanaele.append((typ, nr, f))
            for typ, nr, f in kanaele:
                p = d + "/" + f
                label = hilfen.lies("{}/{}{}_label".format(d, typ, nr))
                warn = krit = None
                if typ == "temp":
                    art, faktor, std = "temperatur", 0.001, "Temperatur {}".format(nr)
                    mx = hilfen.lies_zahl("{}/temp{}_max".format(d, nr))
                    cr = hilfen.lies_zahl("{}/temp{}_crit".format(d, nr))
                    warn = mx / 1000.0 if mx and 0 < mx / 1000.0 < 150 else None
                    krit = cr / 1000.0 if cr and 0 < cr / 1000.0 < 200 else None
                    if chip in RAM_CHIPS and not label:
                        std = "Modultemperatur"
                    leser = _datei_leser(p, faktor, _temp_plausibel)
                elif typ == "in":
                    art, std = "spannung", "Spannung {}".format(nr)
                    leser = _datei_leser(p, 0.001)
                elif typ == "fan":
                    art, std = "luefter", "Lüfter {}".format(nr)
                    leser = _datei_leser(p, 1.0, lambda w: w < 30000)
                elif typ == "pwm":
                    art, std = "pwm", "Lüftersteuerung {} (PWM)".format(nr)
                    leser = _datei_leser(p, 100.0 / 255.0)
                elif typ == "power":
                    art, std = "leistung", "Leistung {}".format(nr)
                    leser = _datei_leser(p, 1e-6, lambda w: w < 5000)
                elif typ == "curr":
                    art, std = "strom", "Strom {}".format(nr)
                    leser = _datei_leser(p, 0.001)
                elif typ == "humidity":
                    art, std = "feuchte", "Luftfeuchte {}".format(nr)
                    leser = _datei_leser(p, 0.001)
                else:  # freq
                    art, std = "takt", "Takt {}".format(nr)
                    leser = _datei_leser(p, 1e-6)
                name = _uebersetze(label) if label else std
                # Laufwerke und RAM: Kanal eindeutig benennen
                s = Sensor(g, "{}:{}{}".format(chip, typ, nr), name, art, leser, warn, krit)
                # ungültige Kanäle (Lesefehler beim Start) trotzdem zeigen, aber keine Dubletten
                if any(x.kennung == s.kennung for x in g.sensoren):
                    s.kennung += "-" + h
                g.sensoren.append(s)

    # --- thermische Zonen, die nicht schon als hwmon erscheinen
    def _thermalzonen(self):
        hwmon_namen = set(hilfen.lies("/sys/class/hwmon/{}/name".format(h), "")
                          for h in hilfen.eintraege("/sys/class/hwmon"))
        zonen = [z for z in hilfen.eintraege("/sys/class/thermal") if z.startswith("thermal_zone")]
        for z in zonen:
            d = "/sys/class/thermal/" + z
            typ = hilfen.lies(d + "/type", z)
            if typ in hwmon_namen or typ.replace("-", "_") in hwmon_namen:
                continue
            if hilfen.existiert(d + "/hwmon0") or any(e.startswith("hwmon") for e in hilfen.eintraege(d)):
                continue
            g = self._gruppe("thermal", "Thermische Zonen (ACPI/Firmware)", RANG_BOARD + 5)
            g.sensoren.append(Sensor(g, z, "{} ({})".format(typ, z), "temperatur",
                                     _datei_leser(d + "/temp", 0.001, _temp_plausibel)))

    # --- RAPL: CPU-Leistung (seit 2020 nur für root lesbar)
    def _rapl(self):
        basis = "/sys/class/powercap"
        zonen = [z for z in hilfen.eintraege(basis) if re.match(r"^intel-rapl:\d+(:\d+)?$", z)]
        if not zonen:
            return
        if not hilfen.lesbar(basis + "/" + zonen[0] + "/energy_uj"):
            self.hinweise.append("Die CPU-Leistungsaufnahme (RAPL) kann Linux seit 2020 nur mit "
                                 "Administratorrechten auslesen (Sicherheitslücke CVE-2020-8694).")
            return
        g = self._gruppe("cpu", "CPU: " + cpu_modell(), RANG_CPU)
        namen = {"package": "CPU-Paket-Leistung", "core": "Kerne-Leistung", "uncore": "Uncore-/iGPU-Leistung",
                 "dram": "RAM-Leistung", "psys": "Plattform-Leistung"}
        for z in zonen:
            d = basis + "/" + z
            roh = (hilfen.lies(d + "/name", z) or z)
            name = namen.get(roh.split("-")[0], roh)
            if roh.startswith("package") and len([x for x in zonen if x.count(":") == 1]) > 1:
                name += " " + roh.split("-")[-1]
            maximum = hilfen.lies_zahl(d + "/max_energy_range_uj")

            def leser(d=d, z=z, maximum=maximum):
                e = hilfen.lies_zahl(d + "/energy_uj")
                if e is None:
                    return None
                alt = self._zaehler.get("rapl-" + z)
                self._zaehler["rapl-" + z] = (self._jetzt, e)
                if alt is None:
                    return None
                de = e - alt[1]
                if de < 0 and maximum:
                    de += maximum
                dt = self._jetzt - alt[0]
                return de / dt / 1e6 if dt > 0 and de >= 0 else None
            g.sensoren.append(Sensor(g, "rapl-" + z, name, "leistung", leser))

    # --- GPU-Werte aus sysfs (amdgpu, Intel)
    def _gpu_sysfs(self):
        for k in hilfen.eintraege("/sys/class/drm"):
            if not re.match(r"^card\d+$", k):
                continue
            d = "/sys/class/drm/" + k
            dev = d + "/device"
            if not hilfen.existiert(dev):
                continue
            pci = pci_vorfahr(hilfen.echter_pfad(dev))
            if not pci:
                continue
            eintraege = []
            if hilfen.existiert(dev + "/gpu_busy_percent"):
                eintraege.append(("last", "GPU-Auslastung", "auslastung", _datei_leser(dev + "/gpu_busy_percent")))
            if hilfen.existiert(dev + "/mem_busy_percent"):
                eintraege.append(("speicherlast", "Speicher-Controller-Auslastung", "auslastung",
                                  _datei_leser(dev + "/mem_busy_percent")))
            if hilfen.existiert(dev + "/mem_info_vram_used"):
                eintraege.append(("vram", "Grafikspeicher belegt", "vram",
                                  _datei_leser(dev + "/mem_info_vram_used", 1.0 / 1048576)))
            for datei in ("gt_act_freq_mhz", "gt_cur_freq_mhz"):
                if hilfen.existiert(d + "/" + datei):
                    eintraege.append(("gt-takt", "GPU-Takt", "takt", _datei_leser(d + "/" + datei)))
                    break
            if hilfen.existiert(dev + "/tile0/gt0/freq0/act_freq"):
                eintraege.append(("gt-takt", "GPU-Takt", "takt", _datei_leser(dev + "/tile0/gt0/freq0/act_freq")))
            if not eintraege:
                continue
            g = self._gpu_gruppe(pci)
            # Auslastung vor die hwmon-Werte stellen
            neu = [Sensor(g, "sysfs:" + e[0], e[1], e[2], e[3]) for e in eintraege]
            g.sensoren[0:0] = neu

    # --- NVIDIA (proprietärer Treiber) über nvidia-smi
    def _nvidia_smi(self):
        if not hilfen.programm_vorhanden("nvidia-smi"):
            return
        felder = ["index", "pci.bus_id", "name", "temperature.gpu", "utilization.gpu", "utilization.memory",
                  "memory.used", "power.draw", "clocks.gr", "clocks.mem", "fan.speed"]
        self._nv_felder = felder

        def abfragen():
            if self._nvidia_daten is None:
                out = hilfen.befehl(["nvidia-smi", "--query-gpu=" + ",".join(felder),
                                     "--format=csv,noheader,nounits"], zeit=4) or ""
                daten = {}
                for zeile in out.strip().splitlines():
                    t = [x.strip() for x in zeile.split(",")]
                    if len(t) == len(felder):
                        daten[t[0]] = dict(zip(felder, t))
                self._nvidia_daten = daten
            return self._nvidia_daten

        self._nvidia_daten = None
        erste = abfragen()
        for idx, werte in sorted(erste.items()):
            bus = werte["pci.bus_id"].lower()
            m = re.search(r"([0-9a-f]{4}):([0-9a-f]{2}:[0-9a-f]{2}\.[0-7])$", bus)
            pci = None
            if m:
                kandidat = "/sys/bus/pci/devices/{}:{}".format(m.group(1)[-4:], m.group(2))
                pci = pci_vorfahr(hilfen.echter_pfad(kandidat)) if hilfen.existiert(kandidat) else None
            g = self._gpu_gruppe(pci, "nvidia" + idx)
            if not pci:
                g.name = "GPU: " + werte["name"]

            def leser(feld, idx=idx):
                def lesen():
                    w = abfragen().get(idx, {}).get(feld)
                    try:
                        return float(w)
                    except (TypeError, ValueError):
                        return None
                return lesen
            for feld, name, art in (("temperature.gpu", "GPU-Temperatur", "temperatur"),
                                    ("utilization.gpu", "GPU-Auslastung", "auslastung"),
                                    ("utilization.memory", "Speicher-Controller-Auslastung", "auslastung"),
                                    ("memory.used", "Grafikspeicher belegt", "vram"),
                                    ("power.draw", "Leistung", "leistung"),
                                    ("clocks.gr", "GPU-Takt", "takt"),
                                    ("clocks.mem", "Speichertakt", "takt"),
                                    ("fan.speed", "Lüfter", "prozent")):
                g.sensoren.append(Sensor(g, "nvsmi:" + feld, name, art, leser(feld)))

    # --- Laufwerke: Durchsatz und Aktivität aus /proc/diskstats
    def _diskstats(self):
        if self._cache_disk is None:
            werte = {}
            for zeile in (hilfen.lies("/proc/diskstats", "") or "").splitlines():
                t = zeile.split()
                if len(t) >= 14:
                    werte[t[2]] = (int(t[5]), int(t[9]), int(t[12]))
            self._cache_disk = werte
        return self._cache_disk

    def _laufwerke(self):
        for b in hilfen.eintraege("/sys/block"):
            if b.startswith(("loop", "ram", "zram", "dm-", "md", "sr", "fd", "nbd")):
                continue
            d = "/sys/block/" + b
            if not hilfen.existiert(d + "/device"):
                continue
            real = hilfen.echter_pfad(d + "/device")
            g = self._laufwerk_gruppe(real)
            if g.name == "Laufwerk: Laufwerk":
                g.name = "Laufwerk: " + b
            if "(" not in g.name:
                g.name += " ({})".format(b)

            def rate(index, faktor, b=b):
                def lesen():
                    w = self._diskstats().get(b)
                    r = self._rate("disk-{}-{}".format(b, index), w[index] if w else None, self._jetzt)
                    return None if r is None else r * faktor
                return lesen
            g.sensoren.append(Sensor(g, "lesen", "Lesen", "durchsatz", rate(0, 512 / 1e6)))
            g.sensoren.append(Sensor(g, "schreiben", "Schreiben", "durchsatz", rate(1, 512 / 1e6)))
            def aktiv(r=rate(2, 0.1)):
                w = r()  # Millisekunden Ein/Ausgabe je Sekunde → Prozent
                return None if w is None else min(100.0, w)
            g.sensoren.append(Sensor(g, "aktiv", "Aktivität", "auslastung", aktiv))

    # --- Netzwerk
    def _netzwerk(self):
        for n in hilfen.eintraege("/sys/class/net"):
            d = "/sys/class/net/" + n
            if n == "lo" or not hilfen.existiert(d + "/device"):
                continue  # nur echte Geräte (keine Brücken, Tunnel, Container-Netze)
            real = hilfen.echter_pfad(d + "/device")
            pci = pci_vorfahr(real)
            if "/usb" in real:
                from .inventar import usb_produkt
                g = self._gruppe("netz:" + n, "Netzwerk: {} ({}, USB)".format(usb_produkt(real) or n, n), RANG_NETZ)
                pci = None
            elif pci:
                g = self._netz_gruppe_pci(pci)
            else:
                g = self._gruppe("netz:" + n, "Netzwerk: " + n, RANG_NETZ)

            def rate(datei, n=n):
                p = "/sys/class/net/{}/statistics/{}".format(n, datei)

                def lesen():
                    r = self._rate("netz-{}-{}".format(n, datei), hilfen.lies_zahl(p), self._jetzt)
                    return None if r is None else r / 1e6
                return lesen
            zusatz = " ({})".format(n) if len(hilfen.eintraege((pci or "") + "/net")) > 1 else ""
            g.sensoren.append(Sensor(g, n + ":rx", "Empfangen" + zusatz, "durchsatz", rate("rx_bytes")))
            g.sensoren.append(Sensor(g, n + ":tx", "Senden" + zusatz, "durchsatz", rate("tx_bytes")))

    # --- Akkus
    def _akkus(self):
        for a in hilfen.eintraege("/sys/class/power_supply"):
            d = "/sys/class/power_supply/" + a
            if hilfen.lies(d + "/type") != "Battery" or hilfen.lies(d + "/scope") == "Device":
                continue
            modell = hilfen.saeubern(hilfen.lies(d + "/model_name")) or a
            g = self._gruppe("akku:" + a, "Akku: {} ({})".format(modell, a), RANG_AKKU)
            g.sensoren.append(Sensor(g, "stand", "Ladestand", "prozent", _datei_leser(d + "/capacity")))
            if hilfen.existiert(d + "/voltage_now"):
                g.sensoren.append(Sensor(g, "spannung", "Spannung", "spannung", _datei_leser(d + "/voltage_now", 1e-6)))

            def leistung(d=d):
                p = hilfen.lies_zahl(d + "/power_now")
                if p is None:
                    i, u = hilfen.lies_zahl(d + "/current_now"), hilfen.lies_zahl(d + "/voltage_now")
                    if i is None or u is None:
                        return None
                    p = i * u / 1e6
                return abs(p) / 1e6
            g.sensoren.append(Sensor(g, "leistung", "Lade-/Entladeleistung", "leistung", leistung))
            if hilfen.existiert(d + "/energy_now"):
                g.sensoren.append(Sensor(g, "energie", "Restenergie", "energie", _datei_leser(d + "/energy_now", 1e-6)))


# ------------------------------------------------------------------ Statistik

class Statistik(object):
    """Minimum, Maximum, Durchschnitt und Verlauf je Sensor (wie die Spalten bei HWiNFO)."""

    def __init__(self, verlauf_laenge=900):
        self.laenge = verlauf_laenge
        self.daten = {}
        self.start = time.time()

    def erfassen(self, gruppen):
        for g in gruppen:
            for s in g.sensoren:
                e = self.daten.get(s.kennung)
                if e is None:
                    e = self.daten[s.kennung] = {"min": None, "max": None, "summe": 0.0, "anzahl": 0,
                                                 "verlauf": collections.deque(maxlen=self.laenge)}
                e["verlauf"].append(s.wert)
                if s.wert is None:
                    continue
                if e["min"] is None or s.wert < e["min"]:
                    e["min"] = s.wert
                if e["max"] is None or s.wert > e["max"]:
                    e["max"] = s.wert
                e["summe"] += s.wert
                e["anzahl"] += 1

    def werte(self, kennung):
        e = self.daten.get(kennung)
        if not e or not e["anzahl"]:
            return None, None, None
        return e["min"], e["max"], e["summe"] / e["anzahl"]

    def verlauf(self, kennung):
        e = self.daten.get(kennung)
        return list(e["verlauf"]) if e else []

    def zuruecksetzen(self):
        self.daten = {}
        self.start = time.time()
