# -*- coding: utf-8 -*-
"""Startpunkt: Oberfläche oder Kommandozeile."""
import argparse
import json
import os
import sys
import time

from . import NAME, PROJEKTSEITE, VERSION, bericht, hilfen, sprache
from .sprache import tr


def _parser():
    en = sprache.englisch()
    beispiele = ("Examples:\n"
                 "  hardware-mirror                          open the window\n"
                 "  hardware-mirror --report > report.txt    save a text report\n"
                 "  hardware-mirror --report --format html --file report.html\n"
                 "  hardware-mirror --sensors --continuous   watch sensors in the terminal\n"
                 "  hardware-mirror --log values.csv --interval 2 --duration 600\n"
                 "  sudo hardware-mirror --report            with memory modules and SMART status\n"
                 "  hardware-mirror --language de            German\n\n"
                 "Project page: ") if en else (
                 "Beispiele:\n"
                 "  hardware-mirror                         Oberfläche starten\n"
                 "  hardware-mirror --bericht > bericht.txt  Textbericht speichern\n"
                 "  hardware-mirror --bericht --format html --datei bericht.html\n"
                 "  hardware-mirror --sensoren --fortlaufend Sensoren im Terminal beobachten\n"
                 "  hardware-mirror --protokoll werte.csv --intervall 2 --dauer 600\n"
                 "  sudo hardware-mirror --bericht           mit RAM-Modulen und SMART-Zustand\n"
                 "  hardware-mirror --sprache en             Englisch\n\n"
                 "Projektseite: ")
    p = argparse.ArgumentParser(
        prog="hardware-mirror", add_help=False,
        description="{} {} – {}".format(NAME, VERSION, tr("Hardware-Übersicht und Sensormonitor für Linux. Ohne Optionen "
                                                          "startet die grafische Oberfläche.")),
        epilog=beispiele + PROJEKTSEITE, formatter_class=argparse.RawDescriptionHelpFormatter)
    datei = "FILE" if en else "DATEI"
    sek = "SEC" if en else "SEK"
    g = p.add_argument_group(tr("Aufgaben"))
    g.add_argument("--bericht", "--report", dest="bericht", action="store_true",
                   help=tr("vollständigen Bericht ausgeben (Inventar und Sensoren)"))
    g.add_argument("--sensoren", "--sensors", dest="sensoren", action="store_true", help=tr("Sensortabelle im Terminal ausgeben"))
    g.add_argument("--protokoll", "--log", dest="protokoll", metavar=datei, help=tr("Sensorwerte fortlaufend als CSV-Datei aufzeichnen"))
    g.add_argument("--hud-zeile", "--hud-line", dest="hud_zeile", action="store_true",
                   help=tr("eine kurze Zeile mit ausgewählten Werten ausgeben"))
    g.add_argument("--hud-datei", "--hud-file", dest="hud_datei", metavar=datei,
                   help=tr("HUD-Zeile fortlaufend in eine Datei schreiben (für MangoHud: exec=cat DATEI)"))
    g.add_argument("--kennungen", "--ids", dest="kennungen", action="store_true",
                   help=tr("alle Sensorkennungen auflisten (für --auswahl)"))
    o = p.add_argument_group(tr("Optionen"))
    o.add_argument("--format", choices=["text", "html", "json"], default="text", help=tr("Format des Berichts"))
    o.add_argument("--datei", "--file", dest="datei", metavar=datei, help=tr("Bericht in diese Datei statt auf den Bildschirm schreiben"))
    o.add_argument("--fortlaufend", "--continuous", dest="fortlaufend", action="store_true",
                   help=tr("mit --sensoren: Anzeige laufend erneuern"))
    o.add_argument("--intervall", "--interval", dest="intervall", type=float, default=1.0, metavar=sek,
                   help=tr("Messabstand in Sekunden (Standard 1)"))
    o.add_argument("--dauer", "--duration", dest="dauer", type=float, metavar=sek,
                   help=tr("mit --protokoll: nach so vielen Sekunden beenden"))
    o.add_argument("--international", action="store_true", help=tr("CSV mit Komma und Dezimalpunkt statt ; und ,"))
    o.add_argument("--auswahl", "--selection", dest="auswahl", metavar="IDS" if en else "KENNUNGEN",
                   help=tr("kommagetrennte Sensorkennungen für die HUD-Zeile"))
    o.add_argument("--ohne-sensoren", "--inventory-only", dest="ohne_sensoren", action="store_true",
                   help=tr("Bericht nur mit Inventar"))
    o.add_argument("--farbschema", "--colour-scheme", "--color-scheme", dest="farbschema",
                   choices=["warm", "salbei", "blaugrau", "graphit", "nacht", "system"],
                   help=tr("Farbschema der Oberfläche für diesen Start (dauerhaft: im Menü wählen)"))
    o.add_argument("--sprache", "--language", dest="sprache", choices=["de", "en"],
                   help=tr("Sprache der Oberfläche und Berichte (de oder en)"))
    o.add_argument("--version", action="store_true", help=tr("Version anzeigen"))
    o.add_argument("-h", "--hilfe", "--help", action="help", help=tr("diese Hilfe anzeigen"))
    # interne bzw. Test-Optionen
    p.add_argument("--root-daten", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--wurzel", help=argparse.SUPPRESS)
    p.add_argument("--bildschirmfoto", metavar="DATEI", help=argparse.SUPPRESS)
    p.add_argument("--seite", default="uebersicht", help=argparse.SUPPRESS)
    p.add_argument("--selbsttest", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--hud-prozess", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--selbsttest-fotos", help=argparse.SUPPRESS)
    return p


def _sammeln_mit_raten(intervall=0.5):
    from . import sensoren
    sammler = sensoren.Sammler()
    sammler.lesen()
    time.sleep(intervall)
    sammler.lesen()
    return sammler


def _tabelle(gruppen, statistik=None):
    zeilen = []
    for g in gruppen:
        zeilen.append("\n\033[1m{}\033[0m".format(tr(g.name)) if sys.stdout.isatty() else "\n" + tr(g.name))
        for s in g.sensoren:
            z = "  {:<40} {:>14}".format(tr(s.name)[:40], s.anzeige())
            if statistik:
                mi, ma, mw = statistik.werte(s.kennung)
                z += " {:>14} {:>14} {:>14}".format(s.anzeige(mi) if mi is not None else "",
                                                    s.anzeige(ma) if ma is not None else "",
                                                    s.anzeige(mw) if mw is not None else "")
            zeilen.append(z)
    return "\n".join(zeilen)


def gespeicherte_sprache():
    basis = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    try:
        for name in ("hardware-mirror", "hardmon", "hardwareblick"):   # frühere Namen
            datei = os.path.join(basis, name, "einstellungen.json")
            if os.path.exists(datei):
                with open(datei, "r", encoding="utf-8") as f:
                    return json.load(f).get("sprache")
    except (OSError, IOError, ValueError):
        return None
    return None


def xwayland_auf_wunsch():
    """Menü „Fensterposition merken (über XWayland)“: Unter Wayland darf ein Programm seine Fensterposition nicht
    setzen. Auf Wunsch läuft das Hauptfenster deshalb über XWayland – dann merkt es sich seine Stelle wie unter X11.
    Muss vor dem Laden von GTK geschehen."""
    if os.environ.get("GDK_BACKEND") or not os.environ.get("WAYLAND_DISPLAY") or not os.environ.get("DISPLAY"):
        return
    basis = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    try:
        with open(os.path.join(basis, "hardware-mirror", "einstellungen.json"), "r", encoding="utf-8") as f:
            if json.load(f).get("xwayland"):
                os.environ["GDK_BACKEND"] = "x11"
    except (OSError, IOError, ValueError):
        pass


def utf8_ausgabe():
    """Ältere Python-Versionen (3.5/3.6) schreiben bei fehlendem oder C-Gebietsschema nur ASCII – dann
    bricht jede Ausgabe mit Umlaut oder Gedankenstrich ab. Deshalb Ausgabe immer als UTF-8."""
    import io
    for name in ("stdout", "stderr"):
        strom = getattr(sys, name)
        if (getattr(strom, "encoding", "") or "").lower().replace("-", "") != "utf8" and hasattr(strom, "buffer"):
            setattr(sys, name, io.TextIOWrapper(strom.buffer, encoding="utf-8", errors="replace", line_buffering=True))


def main(argv=None):
    utf8_ausgabe()
    roh = list(sys.argv[1:] if argv is None else argv)
    gewaehlt = None
    for i, a in enumerate(roh):
        if a in ("--sprache", "--language") and i + 1 < len(roh):
            gewaehlt = roh[i + 1]
        elif a.startswith(("--sprache=", "--language=")):
            gewaehlt = a.split("=", 1)[1]
    if "--selbsttest" in roh:
        gewaehlt = gewaehlt or "de"   # der Selbsttest beginnt auf Deutsch und schaltet selbst um
    sprache.setzen(gewaehlt or gespeicherte_sprache() or sprache.standard())
    args = _parser().parse_args(argv)
    if args.wurzel:
        hilfen.setze_wurzel(args.wurzel)
    if args.version:
        print("{} {}".format(NAME, VERSION))
        return 0
    if args.root_daten:
        from . import inventar
        print(json.dumps(inventar.root_daten_sammeln()))
        return 0
    if args.kennungen:
        sammler = _sammeln_mit_raten(0.2)
        for s in sammler.alle_sensoren():
            print("{:<60} {}".format(s.kennung, tr(s.gruppe.name) + " – " + tr(s.name)))
        return 0
    if args.bericht:
        from . import inventar
        inv = inventar.sammeln()
        sammler = None if args.ohne_sensoren else _sammeln_mit_raten(1.0)
        gruppen = sammler.gruppen if sammler else None
        hinweise = sammler.hinweise if sammler else []
        f = {"text": bericht.text, "html": bericht.html_bericht, "json": bericht.json_bericht}[args.format]
        inhalt = f(inv, gruppen, None, hinweise)
        if args.datei:
            with open(args.datei, "w", encoding="utf-8") as d:
                d.write(inhalt)
            print(tr("Bericht gespeichert: ") + args.datei)
        else:
            sys.stdout.write(inhalt)
        return 0
    if args.sensoren:
        from . import sensoren
        sammler = _sammeln_mit_raten(min(1.0, args.intervall))
        if not args.fortlaufend:
            print(_tabelle(sammler.gruppen))
            return 0
        statistik = sensoren.Statistik()
        try:
            while True:
                sammler.lesen()
                statistik.erfassen(sammler.gruppen)
                sys.stdout.write("\033[H\033[2J" + tr("{} {} – Sensoren (Strg+C beendet)").format(NAME, VERSION) +
                                 "\n{:<42} {:>14} {:>14} {:>14} {:>14}".format(
                                     "", tr("Aktuell"), tr("Minimum"), tr("Maximum"), tr("Durchschnitt")))
                print(_tabelle(sammler.gruppen, statistik))
                sys.stdout.flush()
                time.sleep(args.intervall)
        except KeyboardInterrupt:
            return 0
    if args.protokoll:
        sammler = _sammeln_mit_raten(min(1.0, args.intervall))
        p = bericht.Protokoll(args.protokoll, sammler.gruppen, args.international)
        anfang = time.time()
        print(tr("Protokoll läuft: {} ({} Sensoren, alle {} s). Strg+C beendet.").format(
            args.protokoll, len(p.sensoren), hilfen.zahl(args.intervall, 1)))
        try:
            while True:
                p.schreiben()
                if args.dauer and time.time() - anfang >= args.dauer:
                    break
                time.sleep(args.intervall)
                sammler.lesen()
        except KeyboardInterrupt:
            pass
        p.schliessen()
        print(tr("Protokoll beendet: {} Zeilen.").format(p.zeilen))
        return 0
    if args.hud_zeile or args.hud_datei:
        auswahl = [x.strip() for x in (args.auswahl or "").split(",") if x.strip()] or None
        sammler = _sammeln_mit_raten(0.3)
        if args.hud_zeile:
            print(bericht.hud_zeile(sammler.gruppen, auswahl or bericht.standard_hud_auswahl(sammler.gruppen)))
            return 0
        auswahl = auswahl or bericht.standard_hud_auswahl(sammler.gruppen)
        try:
            while True:
                sammler.lesen()
                tmp = args.hud_datei + ".tmp"
                with open(tmp, "w", encoding="utf-8") as d:
                    d.write(bericht.hud_zeile(sammler.gruppen, auswahl) + "\n")
                os.replace(tmp, args.hud_datei)
                time.sleep(args.intervall)
        except KeyboardInterrupt:
            return 0
    # Oberfläche
    if args.selbsttest:
        # eigene, leere Einstellungen – die des Benutzers bleiben unberührt
        import tempfile
        os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="hardware-mirror-selbsttest-")
        # zu schmale gespeicherte Fenstergröße nachstellen (Fehlermeldung: abgeschnittene Kopfleiste)
        os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"], "hardware-mirror"))
        with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "hardware-mirror", "einstellungen.json"), "w") as f:
            f.write('{"fenster": [700, 600], "sprache": "de"}')
    # Das Hauptfenster läuft unter Wayland direkt als Wayland-Programm. (Über XWayland zeichnete GTK 3 bei
    # skalierten Monitoren Symbole und Kopfleisten fehlerhaft.) Nur das HUD läuft unter GNOME/Wayland als eigener
    # kleiner XWayland-Prozess, damit es über allen Fenstern bleibt und sich verschieben lässt (siehe gui.ExternesHud).
    if args.hud_prozess:
        from . import gui
        return gui.hud_prozess_starten()
    xwayland_auf_wunsch()
    try:
        from . import gui
    except (ImportError, ValueError) as fehler:
        sys.stderr.write(tr("Die Oberfläche braucht GTK 3 für Python (Pakete python3-gi, python3-gi-cairo, gir1.2-gtk-3.0).") +
                         "\n" + ("Install with" if sprache.englisch() else "Installieren mit") +
                         ": sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0\n" +
                         ("Error" if sprache.englisch() else "Fehler") + ": {}\n".format(fehler))
        return 2
    return gui.starten(args)


if __name__ == "__main__":
    sys.exit(main())
