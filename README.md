# Hardware-Mirror

**English** · [Deutsch](#deutsch)

Hardware overview and sensor monitor for Linux – in the style of HWiNFO, in English and German, running without
compiling on **Ubuntu 16.04 to 26.04** and **Debian 10 to 13**.

* All sensors (temperatures, voltages, fans, power, clocks, load, drives, network, battery) in one table with
  **current, minimum, maximum and average**; history chart per sensor by double-click
* Hardware inventory: processor, motherboard/BIOS, memory modules, graphics, monitors, drives, network, audio,
  battery, USB and PCI devices, sensor drivers with tips when motherboard sensors are missing
* Report as HTML, text or JSON – without serial numbers, MAC addresses and computer names
* CSV log, HUD window on top of all windows (movable, arrangeable values), file for MangoHud
* English and German – one button switches without restart; six colour schemes
* Looks the same after a restart: window size and position, open history charts, last page, column widths,
  HUD position, font size and order are remembered (on Wayland via the menu option “Remember window position (via XWayland)”)
* Only reads, changes nothing. Licence: MIT

**Quick guide (PDF, 7 pages with pictures):** [English](docs/Hardware-Mirror-Quick-Guide.pdf) · [Deutsch](docs/Hardware-Mirror-Kurzanleitung.pdf)  
Full documentation (PDF): [English](docs/Hardware-Mirror-Documentation.pdf) · [Deutsch](docs/Hardware-Mirror-Dokumentation.pdf)

### Installation

```bash
sudo apt install ./hardware-mirror_1.0.2_all.deb
hardware-mirror
```

Without installation (needs `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`, usually preinstalled on desktops):

```bash
./hardware-mirror-starten
```

### Command line

```bash
hardware-mirror --language en --report                    # text report
hardware-mirror --language en --report --format html --file report.html
sudo hardware-mirror --language en --report               # with memory modules and SMART status
hardware-mirror --language en --sensors --continuous      # sensors in the terminal
hardware-mirror --language en --log values.csv --interval 2 --duration 600
hardware-mirror --hud-file "$XDG_RUNTIME_DIR/hardware-mirror-hud.txt"   # for MangoHud: exec=cat …
hardware-mirror --language en --help
```

### Development

```bash
python3 -m unittest discover -s tests -v          # unit tests (Python 3.5 to 3.14)
./hardware-mirror-starten --selbsttest                    # self-test: operates the whole window
paket/deb-bauen.sh                                # Debian package in dist/
```

Tested on Ubuntu 16.04, 18.04, 20.04, 22.04, 24.04, 26.04 and Debian 10, 11, 12, 13 – in virtual machines and on
real hardware. Changes: [CHANGELOG.en.md](CHANGELOG.en.md).

---

## Deutsch

Hardware-Übersicht und Sensormonitor für Linux – im Stil von HWiNFO, auf Deutsch und Englisch, ohne Kompilieren
lauffähig auf **Ubuntu 16.04 bis 26.04** und **Debian 10 bis 13**.

* Alle Sensoren (Temperaturen, Spannungen, Lüfter, Leistung, Takt, Auslastung, Laufwerke, Netzwerk, Akku) in einer
  Tabelle mit **Aktuell, Minimum, Maximum und Durchschnitt**; Verlauf je Sensor per Doppelklick
* Hardware-Inventar: Prozessor, Mainboard/BIOS, RAM-Module, Grafik, Monitore, Laufwerke, Netzwerk, Audio, Akku,
  USB- und PCI-Geräte, Sensortreiber mit Tipps, wenn Mainboard-Sensoren fehlen
* Bericht als HTML, Text oder JSON – ohne Seriennummern, MAC-Adressen und Rechnernamen
* CSV-Protokoll, HUD-Fenster über allen Fenstern (verschiebbar, Werte frei anordnen), Datei für MangoHud
* Deutsch und Englisch – ein Knopf schaltet ohne Neustart um; sechs Farbschemata
* Nach einem Neustart sieht alles aus wie vorher: Fenstergröße und -position, offene Verlaufsfenster, zuletzt
  gezeigte Seite, Spaltenbreiten, HUD-Position, -Schriftgröße und -Reihenfolge werden gemerkt (unter Wayland über
  die Menü-Option „Fensterposition merken (über XWayland)“)
* Liest nur, verändert nichts. Lizenz: MIT

**Kurzanleitung (PDF, 7 Seiten mit Bildern):** [Deutsch](docs/Hardware-Mirror-Kurzanleitung.pdf) · [English](docs/Hardware-Mirror-Quick-Guide.pdf)  
Ausführliche Dokumentation (PDF): [Deutsch](docs/Hardware-Mirror-Dokumentation.pdf) · [English](docs/Hardware-Mirror-Documentation.pdf)

### Installation

```bash
sudo apt install ./hardware-mirror_1.0.2_all.deb
hardware-mirror
```

Ohne Installation (benötigt `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`, auf Desktops meist vorhanden):

```bash
./hardware-mirror-starten
```

### Kommandozeile

```bash
hardware-mirror --bericht                                 # Textbericht
hardware-mirror --bericht --format html --datei bericht.html
sudo hardware-mirror --bericht                            # mit RAM-Modulen und SMART-Zustand
hardware-mirror --sensoren --fortlaufend                  # Sensoren im Terminal
hardware-mirror --protokoll werte.csv --intervall 2 --dauer 600
hardware-mirror --hud-datei "$XDG_RUNTIME_DIR/hardware-mirror-hud.txt"  # für MangoHud: exec=cat …
hardware-mirror --hilfe
```

### Entwicklung

```bash
python3 -m unittest discover -s tests -v          # Modultests (Python 3.5 bis 3.14)
./hardware-mirror-starten --selbsttest                    # Selbsttest: bedient die ganze Oberfläche
paket/deb-bauen.sh                                # Debian-Paket nach dist/
```

Getestet auf Ubuntu 16.04, 18.04, 20.04, 22.04, 24.04, 26.04 und Debian 10, 11, 12, 13 – in virtuellen Maschinen und
auf echter Hardware. Änderungen: [CHANGELOG.md](CHANGELOG.md).
