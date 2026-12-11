# -*- coding: utf-8 -*-
"""Englische Ausgabe: keine deutschen Reste in Berichten, Sensornamen und Inventar."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hardware_mirror import bericht, hilfen, inventar, sensoren, sprache  # noqa: E402
from hardware_mirror.sprache import tr  # noqa: E402
from test_hardware_mirror import Basis  # noqa: E402


class TestEnglisch(Basis):
    def setUp(self):
        Basis.setUp(self)
        sprache.setzen("en")

    def tearDown(self):
        sprache.setzen("de")
        Basis.tearDown(self)

    def test_zahlen_und_einheiten(self):
        self.assertEqual(hilfen.zahl(1234.5, 1), "1,234.5")
        self.assertEqual(sensoren.formatiere(1043, "luefter"), "1,043 RPM")
        self.assertEqual(hilfen.dauer(90061), "1 day, 1 h, 1 min")

    def test_muster(self):
        self.assertEqual(tr("Kern 3 Takt"), "Core 3 clock")
        self.assertEqual(tr("Lüfter 2"), "Fan 2")
        self.assertEqual(tr("CPU: AMD Ryzen 7 – Takt und Auslastung"), "CPU: AMD Ryzen 7 – clocks and load")
        self.assertEqual(tr("RAM-Modul 2 (SPD-Adresse 0x51)"), "Memory module 2 (SPD address 0x51)")
        self.assertEqual(tr("LG – 3840 × 2160 bei 60 Hz"), "LG – 3840 × 2160 at 60 Hz")
        # ältere pci.ids kennen neue Geräte nicht – auch dann kein deutscher Rest
        self.assertEqual(tr("Netzwerk: Gerät 8126 (enp12s0)"), "Network: Device 8126 (enp12s0)")

    def test_bericht_ohne_deutsche_reste(self):
        sammler = sensoren.Sammler()
        sammler.lesen()
        inv = inventar.sammeln()
        texte = bericht.text(inv, sammler.gruppen, None, sammler.hinweise).splitlines()
        texte += bericht.html_bericht(inv, sammler.gruppen).splitlines()
        reste = sprache.deutsche_reste(texte)
        self.assertEqual(reste, [], "\n".join(reste[:20]))

    def test_alle_woerterbucheintraege_englisch(self):
        reste = sprache.deutsche_reste(sprache.EN.values())
        self.assertEqual(reste, [], "\n".join(reste[:20]))


def pruefen_auf_diesem_rechner():
    """Aufruf: python3 tests/test_sprache.py --echt  (prüft die echten Daten dieses Rechners)"""
    from hardware_mirror.__main__ import utf8_ausgabe
    utf8_ausgabe()
    sprache.setzen("en")
    sammler = sensoren.Sammler()
    sammler.lesen()
    inv = inventar.sammeln()
    reste = sprache.deutsche_reste(bericht.text(inv, sammler.gruppen, None, sammler.hinweise).splitlines())
    for r in reste:
        print("DEUTSCHER REST: " + r)
    print("Reste: {}".format(len(reste)))
    return 1 if reste else 0


if __name__ == "__main__":
    if "--echt" in sys.argv:
        sys.exit(pruefen_auf_diesem_rechner())
    unittest.main()
