# -*- coding: utf-8 -*-
"""Tests mit einem künstlichen /sys- und /proc-Baum (läuft mit Python 3.5 bis 3.14).

Aufruf: python3 -m unittest discover -s tests -v
"""
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hardware_mirror import bericht, firmware, hilfen, inventar, sensoren  # noqa: E402


def schreibe(wurzel, pfad, inhalt):
    ziel = os.path.join(wurzel, pfad.lstrip("/"))
    if not os.path.isdir(os.path.dirname(ziel)):
        os.makedirs(os.path.dirname(ziel))
    with open(ziel, "wb" if isinstance(inhalt, bytes) else "w") as f:
        f.write(inhalt)


def verlinke(wurzel, link, ziel_relativ):
    l = os.path.join(wurzel, link.lstrip("/"))
    if not os.path.isdir(os.path.dirname(l)):
        os.makedirs(os.path.dirname(l))
    os.symlink(ziel_relativ, l)


def edid_beispiel():
    e = bytearray(128)
    e[0:8] = b"\x00\xff\xff\xff\xff\xff\xff\x00"
    w = ((ord("D") - 64) << 10) | ((ord("E") - 64) << 5) | (ord("L") - 64)
    e[8:10] = struct.pack(">H", w)
    e[10:12] = struct.pack("<H", 0x4321)
    e[16], e[17], e[18], e[19], e[20], e[21], e[22] = 12, 32, 1, 4, 0x80, 60, 34
    # erster Timing-Block: 3840x2160@60 (594 MHz, Gesamt 4400x2250)
    t = bytearray(18)
    t[0:2] = struct.pack("<H", 59400)
    h, hb, v, vb = 3840, 560, 2160, 90
    t[2], t[3], t[4] = h & 0xFF, hb & 0xFF, ((h >> 8) << 4) | (hb >> 8)
    t[5], t[6], t[7] = v & 0xFF, vb & 0xFF, ((v >> 8) << 4) | (vb >> 8)
    e[54:72] = t
    n = bytearray(18)
    n[3] = 0xFC
    n[5:18] = b"DELL U2723QE\n"
    e[72:90] = n
    return bytes(e)


def smbios_beispiel():
    # Typ 16: max. 128 GB, 4 Steckplätze
    t16 = bytearray(0x17)
    t16[0], t16[1] = 16, 0x17
    t16[7:11] = struct.pack("<I", 128 * 1024 * 1024)
    t16[0x0D:0x0F] = struct.pack("<H", 4)
    teile = [bytes(t16) + b"\x00\x00"]
    # Typ 17: 32 GB DDR5 6000, und ein leerer Steckplatz
    t17 = bytearray(0x28)
    t17[0], t17[1] = 17, 0x28
    t17[0x0C:0x0E] = struct.pack("<H", 0x7FFF)  # ab 32 GB steht die Größe im erweiterten Feld
    t17[0x1C:0x20] = struct.pack("<I", 32768)
    t17[0x0E] = 0x09
    t17[0x10], t17[0x11] = 1, 2
    t17[0x12] = 0x22
    t17[0x15:0x17] = struct.pack("<H", 6000)
    t17[0x17], t17[0x18], t17[0x1A] = 3, 4, 5
    t17[0x20:0x22] = struct.pack("<H", 6000)
    t17[0x26:0x28] = struct.pack("<H", 1350)
    teile.append(bytes(t17) + b"DIMM_A2\x00BANK 0\x00Kingston\x00GEHEIM-SERIE\x00KF560C36-32\x00\x00")
    leer = bytearray(0x28)
    leer[0], leer[1] = 17, 0x28
    leer[0x10] = 1
    teile.append(bytes(leer) + b"DIMM_A1\x00\x00")
    teile.append(b"\x7f\x04\x00\x00\x00\x00")
    return b"".join(teile)


class Basis(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="hardware-mirror-test-")
        w = self.w
        schreibe(w, "/proc/cpuinfo", "processor\t: 0\nvendor_id\t: AuthenticAMD\ncpu family\t: 25\nmodel\t\t: 33\n"
                 "model name\t: AMD Ryzen 7 5800X 8-Core Processor\nstepping\t: 0\nmicrocode\t: 0xa201205\n"
                 "cpu MHz\t\t: 3800.000\nflags\t\t: fpu sse4_2 avx avx2 aes svm\n\nprocessor\t: 1\n")
        schreibe(w, "/proc/stat", "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 50 0 50 400 0 0 0 0 0 0\ncpu1 50 0 50 400 0 0 0 0 0 0\n")
        schreibe(w, "/proc/meminfo", "MemTotal:       16000000 kB\nMemAvailable:    8000000 kB\nSwapTotal:             0 kB\n")
        schreibe(w, "/proc/diskstats", "")
        for c in ("cpu0", "cpu1"):
            d = "/sys/devices/system/cpu/" + c
            schreibe(w, d + "/topology/physical_package_id", "0\n")
            schreibe(w, d + "/topology/core_id", c[-1] + "\n")
            schreibe(w, d + "/cpufreq/scaling_cur_freq", "4500000\n" if c == "cpu0" else "3500000\n")
            schreibe(w, d + "/cpufreq/cpuinfo_max_freq", "4850000\n")
        # Mainboard-DMI
        schreibe(w, "/sys/class/dmi/id/board_vendor", "Micro-Star International Co., Ltd.\n")
        schreibe(w, "/sys/class/dmi/id/board_name", "MAG B550 TOMAHAWK (MS-7C91)\n")
        schreibe(w, "/sys/class/dmi/id/bios_version", "A.G0\n")
        schreibe(w, "/sys/class/dmi/id/chassis_type", "3\n")
        # hwmon: k10temp und nct6775
        pci_cpu = "/sys/devices/pci0000:00/0000:00:18.3"
        schreibe(w, pci_cpu + "/class", "0x060000\n")
        schreibe(w, pci_cpu + "/hwmon/hwmon1/name", "k10temp\n")
        schreibe(w, pci_cpu + "/hwmon/hwmon1/temp1_input", "61250\n")
        schreibe(w, pci_cpu + "/hwmon/hwmon1/temp1_label", "Tctl\n")
        verlinke(w, pci_cpu + "/hwmon/hwmon1/device", "../..")
        verlinke(w, "/sys/class/hwmon/hwmon1", "../../devices/pci0000:00/0000:00:18.3/hwmon/hwmon1")
        isa = "/sys/devices/platform/nct6775.656"
        schreibe(w, isa + "/hwmon/hwmon2/name", "nct6798\n")
        schreibe(w, isa + "/hwmon/hwmon2/in0_input", "1224\n")
        schreibe(w, isa + "/hwmon/hwmon2/in0_label", "Vcore\n")
        schreibe(w, isa + "/hwmon/hwmon2/fan2_input", "1043\n")
        schreibe(w, isa + "/hwmon/hwmon2/pwm2", "128\n")
        schreibe(w, isa + "/hwmon/hwmon2/temp1_input", "95000\n")
        schreibe(w, isa + "/hwmon/hwmon2/temp1_max", "90000\n")
        schreibe(w, isa + "/hwmon/hwmon2/temp1_crit", "100000\n")
        schreibe(w, isa + "/hwmon/hwmon2/temp7_input", "-273150\n")  # ungültiger Fühler
        verlinke(w, isa + "/hwmon/hwmon2/device", "../..")
        verlinke(w, "/sys/class/hwmon/hwmon2", "../../devices/platform/nct6775.656/hwmon/hwmon2")
        # Monitor
        schreibe(w, "/sys/class/drm/card0-DP-1/status", "connected\n")
        schreibe(w, "/sys/class/drm/card0-DP-1/edid", edid_beispiel())
        schreibe(w, "/sys/class/drm/card0-HDMI-A-1/status", "disconnected\n")
        schreibe(w, "/etc/os-release", 'PRETTY_NAME="Testsystem 1.0"\n')
        hilfen.setze_wurzel(w)

    def tearDown(self):
        hilfen.setze_wurzel("")
        shutil.rmtree(self.w)


class TestSensoren(Basis):
    def test_hwmon_gruppen_und_werte(self):
        s = sensoren.Sammler()
        s.lesen()
        namen = [g.name for g in s.gruppen]
        self.assertIn("CPU: AMD Ryzen 7 5800X", namen)
        board = [g for g in s.gruppen if g.name.startswith("Mainboard:")][0]
        self.assertIn("MSI MAG B550 TOMAHAWK", board.name)
        werte = dict((x.name, x) for x in board.sensoren)
        self.assertAlmostEqual(werte["CPU-Kernspannung (Vcore)"].wert, 1.224)
        self.assertEqual(werte["Lüfter 2"].wert, 1043)
        self.assertAlmostEqual(werte["Lüftersteuerung 2 (PWM)"].wert, 50.2, places=1)
        self.assertEqual(werte["Temperatur 1"].zustand, "warn")
        self.assertIsNone(werte["Temperatur 7"].wert)  # -273 °C wird verworfen
        cpu = [g for g in s.gruppen if g.kennung == "cpu"][0]
        self.assertEqual(cpu.sensoren[0].name, "Tctl (Steuerwert)")
        self.assertAlmostEqual(cpu.sensoren[0].wert, 61.25)

    def test_takt_und_auslastung(self):
        s = sensoren.Sammler()
        s.lesen()
        sys_cpu = dict((x.name, x) for x in s.gruppen[0].sensoren)
        self.assertEqual(sys_cpu["Kerntakt (Durchschnitt)"].wert, 4000.0)
        self.assertEqual(sys_cpu["Kerntakt (höchster Kern)"].wert, 4500.0)
        self.assertIsNone(sys_cpu["CPU-Auslastung gesamt"].wert)  # erst nach zwei Messungen
        schreibe(self.w, "/proc/stat", "cpu  200 0 200 900 0 0 0 0 0 0\ncpu0 100 0 100 450 0 0 0 0 0 0\ncpu1 100 0 100 450 0 0 0 0 0 0\n")
        s.lesen()
        self.assertAlmostEqual(sys_cpu["CPU-Auslastung gesamt"].wert, 200.0 / 300 * 100, places=3)

    def test_statistik(self):
        s = sensoren.Sammler()
        st = sensoren.Statistik()
        s.lesen()
        st.erfassen(s.gruppen)
        schreibe(self.w, "/sys/devices/pci0000:00/0000:00:18.3/hwmon/hwmon1/temp1_input", "71250\n")
        s.lesen()
        st.erfassen(s.gruppen)
        mi, ma, mw = st.werte("cpu/k10temp:temp1")
        self.assertEqual((mi, ma, mw), (61.25, 71.25, 66.25))
        self.assertEqual(len(st.verlauf("cpu/k10temp:temp1")), 2)

    def test_formatierung(self):
        self.assertEqual(sensoren.formatiere(61.25, "temperatur"), "61,2 °C")
        self.assertEqual(sensoren.formatiere(1043, "luefter"), "1.043 U/min")
        self.assertEqual(sensoren.formatiere(0.25, "durchsatz"), "250 kB/s")
        self.assertEqual(sensoren.formatiere(None, "spannung"), "–")
        self.assertEqual(hilfen.groesse(16 * 1024 ** 3), "16,0 GB")


class TestInventar(Basis):
    def test_edid(self):
        e = firmware.edid_auswerten(edid_beispiel())
        self.assertEqual(e["hersteller"], "Dell")
        self.assertEqual(e["name"], "DELL U2723QE")
        self.assertEqual(e["aufloesung"], (3840, 2160))
        self.assertEqual(e["hz"], 60.0)
        self.assertEqual(e["jahr"], 2022)
        self.assertAlmostEqual(e["zoll"], 27.15, delta=0.06)

    def test_smbios_ohne_seriennummer(self):
        erg = firmware.speichermodule(smbios_beispiel())
        self.assertEqual(erg["steckplaetze"], 4)
        self.assertEqual(erg["max_kapazitaet"], 128 * 1024 ** 3)
        modul = erg["module"][0]
        self.assertEqual(modul["groesse"], 32 * 1024 ** 3)
        self.assertEqual(modul["typ"], "DDR5")
        self.assertEqual(modul["mts"], 6000)
        self.assertEqual(modul["teilenummer"], "KF560C36-32")
        self.assertNotIn("GEHEIM-SERIE", json.dumps(erg))
        self.assertTrue(erg["module"][1]["leer"])

    def test_sammeln_und_bericht(self):
        inv = inventar.sammeln()
        titel = [k["titel"] for k in inv]
        for t in ("Betriebssystem", "Prozessor", "Mainboard und BIOS", "Arbeitsspeicher", "Monitore", "Sensortreiber"):
            self.assertIn(t, titel)
        monitore = [k for k in inv if k["titel"] == "Monitore"][0]
        self.assertEqual(len(monitore["kinder"]), 1)
        self.assertEqual(monitore["kinder"][0]["titel"], "DELL U2723QE")
        text = bericht.text(inv)
        self.assertIn("AMD Ryzen 7 5800X", text)
        self.assertIn("3840 × 2160 bei 60 Hz", text)
        html_text = bericht.html_bericht(inv)
        self.assertIn("<html", html_text)
        json.loads(bericht.json_bericht(inv))

    def test_root_daten_mit_modulen(self):
        import binascii
        inv = inventar.sammeln({"dmi": binascii.hexlify(smbios_beispiel()).decode("ascii"), "smart": {}})
        ram = [k for k in inv if k["titel"] == "Arbeitsspeicher"][0]
        self.assertEqual(dict(ram["werte"])["Steckplätze belegt"], "1 von 2")
        self.assertIn("DIMM_A2 – 32 GB DDR5", [k["titel"] for k in ram["kinder"]])

    def test_treiber_tipp(self):
        shutil.rmtree(os.path.join(self.w, "sys/devices/platform"))
        os.unlink(os.path.join(self.w, "sys/class/hwmon/hwmon2"))
        k = inventar.sensortreiber()
        self.assertIn("nct6687d", dict(k["werte"])["Vorschlag"])


class TestProtokoll(Basis):
    def test_csv_deutsch(self):
        s = sensoren.Sammler()
        s.lesen()
        ziel = os.path.join(self.w, "p.csv")
        p = bericht.Protokoll(ziel, s.gruppen)
        p.schreiben()
        p.schliessen()
        with io.open(ziel, encoding="utf-8-sig") as f:
            zeilen = f.read().splitlines()
        self.assertTrue(zeilen[0].startswith("Datum;Uhrzeit;"))
        self.assertIn("61,25", zeilen[1].split(";"))

    def test_hud_zeile(self):
        s = sensoren.Sammler()
        s.lesen()
        zeile = bericht.hud_zeile(s.gruppen, bericht.standard_hud_auswahl(s.gruppen))
        self.assertIn("CPU Temp 61,2 °C", zeile)


class TestHudPosition(unittest.TestCase):
    # drei Monitore wie auf einem echten Arbeitsplatz: links etwas tiefer, (0,0) liegt außerhalb
    MONITORE = [(6144, 0, 7680, 4320), (13824, 0, 6144, 3456), (0, 334, 6144, 3456)]

    def test_gueltige_position_bleibt(self):
        self.assertEqual(hilfen.position_pruefen([7000, 100], (200, 150), self.MONITORE), (7000, 100))
        self.assertEqual(hilfen.position_pruefen([100, 500], (200, 150), self.MONITORE), (100, 500))

    def test_position_ausserhalb_wird_korrigiert(self):
        # (0,0) liegt über dem linken Monitor – früher blieb das HUD dort unsichtbar
        self.assertEqual(hilfen.position_pruefen([0, 0], (200, 150), self.MONITORE), (6144 + 7680 - 220, 60))
        self.assertEqual(hilfen.position_pruefen([99999, 99999], (200, 150), self.MONITORE), (13604, 60))
        self.assertEqual(hilfen.position_pruefen(None, (200, 150), self.MONITORE), (13604, 60))


class TestQuelltext(unittest.TestCase):
    def test_alle_module_uebersetzbar(self):
        """Jedes Modul (auch die Oberfläche, die hier nicht gestartet wird) muss fehlerfrei übersetzbar sein."""
        import glob
        basis = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hardware_mirror")
        for datei in sorted(glob.glob(os.path.join(basis, "*.py"))):
            with open(datei, "rb") as f:
                compile(f.read(), datei, "exec")


if __name__ == "__main__":
    unittest.main()
