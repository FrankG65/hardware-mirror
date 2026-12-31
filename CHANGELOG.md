# Änderungen

## 1.0.2 – 31.12.2026

- Übersicht: Die Live-Werte stehen jetzt immer zu dritt in fester Ordnung – CPU-Temperatur, CPU-Auslastung, CPU-Takt;
  GPU-Temperatur, GPU-Auslastung, GPU-Leistung; Arbeitsspeicher, Laufwerk-Temperatur
- Kopfzeile: Programmname, Version und der Link „FrankG65“ stehen jetzt ganz links, danach folgen die Knöpfe
- Neue bebilderte Kurzanleitung als PDF auf Deutsch und Englisch (`docs/`)

## 1.0.1 – 18.12.2026

- Fehler behoben: Die Hinweise (Tooltips) beim Darüberfahren mit der Maus über die Knöpfe der Kopfleiste waren
  in den Farbschemata unleserlich (helle Schrift auf hellem Grund). Sie erscheinen jetzt in jedem Schema kontrastreich
- Neu für GNOME/Wayland: Menü → „Fensterposition merken (über XWayland)“. Wayland erlaubt Programmen nicht, ihre
  Fensterposition zu setzen; über XWayland erscheint das Hauptfenster nach dem Neustart wieder an derselben Stelle
  (gilt ab dem nächsten Start)

## 1.0.0 – 17.12.2026

- Nach einem Neustart sieht alles aus wie vorher. Gemerkt werden: Größe, Position und Maximierung des Hauptfensters,
  die zuletzt gezeigte Seite, Spaltenbreiten der Sensortabelle, die Teilung der Seite „Hardware“, offene
  Verlaufsfenster mit Größe und Position, beim HUD Position, Schriftgröße, Auswahl und Reihenfolge
- Gespeichert wird sofort nach jeder Änderung (nicht erst beim Schließen) und über eine Zwischendatei. So bleibt alles
  erhalten, auch wenn der Rechner heruntergefahren wird, während das Programm noch offen ist
- Fehler behoben: Unter GNOME/Wayland ging die HUD-Position nach dem Beenden verloren, weil das Hauptprogramm die vom
  HUD-Prozess gespeicherte Position mit seinem älteren Stand überschrieb. Jetzt meldet das HUD Änderungen ans
  Hauptprogramm, das allein die Datei schreibt
- Die Schriftgröße des HUD („Schrift größer/kleiner“) wird gespeichert
- Unter GNOME/Wayland bestimmt der Desktop, wo das Hauptfenster erscheint (Wayland erlaubt Programmen das nicht);
  Größe, Maximierung und alles andere werden auch dort wiederhergestellt
- Selbsttest um vier Prüfungen zum Speichern erweitert

## 0.4.0 – 11.12.2026

- Neuer Name: **Hardware-Mirror** (Arbeitsnamen zuvor „Hardwareblick“ und kurz „HardMon“); Befehl `hardware-mirror`,
  Paket `hardware-mirror`. Vorhandene Einstellungen werden
  beim ersten Start übernommen
- Doppelklick auf das HUD holt das Hauptfenster zurück, auch wenn es minimiert ist (unter GNOME/Wayland zuverlässig
  über ein kurzes Neu-Anzeigen des Fensters). Die Reihenfolge der HUD-Werte ändert man über Rechtsklick → „Werte
  anordnen …“ oder das Menü
- Dokumentation als PDF auf Deutsch und Englisch (`docs/`)
- Fehler behoben: Ohne Compositor (z. B. X11 ohne Effekte) war das HUD in den Farbschemata hell hinterlegt – helle Schrift
  auf hellem Grund. Der HUD-Hintergrund bleibt jetzt in jedem Schema dunkel; der Selbsttest prüft das

## 0.3.1 – 10.12.2026

- Fehler behoben: Unter GNOME/Wayland mit skalierten Monitoren wurden Kopfleisten (Hauptfenster, Dateidialog bei
  „Protokoll“) unvollständig gezeichnet. Ursache war der Start über XWayland. Das Hauptfenster läuft jetzt wieder direkt
  unter Wayland; nur das HUD läuft dort als eigener kleiner XWayland-Prozess, damit es über allen Fenstern bleibt und
  verschiebbar ist
- Fehler behoben: Beim Sprachwechsel öffnete sich das Hauptfenster an anderer Stelle – jetzt bleibt es dasselbe Fenster,
  nur der Inhalt wird neu aufgebaut
- Das Menü zeigt „☰“ als Text statt eines Symbols (das Symbol löste unter Ubuntu 26.04 Zeichenfehler aus)

## 0.3.0 – 10.12.2026

- Englische Version: Knopf „English“/„Deutsch“ in der Kopfzeile wechselt die Sprache sofort – ohne Neustart; Messwerte,
  Minimum/Maximum, HUD und laufendes Protokoll bleiben erhalten. Die Wahl wird gespeichert
- Übersetzt sind Oberfläche, Info-Fenster, HUD, Sensor- und Gerätenamen, Hardware-Inventar, Berichte (Text, HTML,
  JSON) und das CSV-Protokoll (englisch mit Komma und Dezimalpunkt); englische Zahlen (1,234.5) und Einheiten (RPM)
- Kommandozeile: `--sprache en` bzw. `--language en` und englische Optionsnamen (`--report`, `--sensors`, `--log`,
  `--hud-line`, `--file`, `--interval`, `--duration` …); die deutschen bleiben gültig
- Ohne gespeicherte Wahl richtet sich die Sprache nach dem System (deutsches Gebietsschema → Deutsch, sonst Englisch)

## 0.2.0 – 10.12.2026

- Kopfzeile zeigt Version und „FrankG65“ als Link auf https://github.com/FrankG65; Version auch im Fenstertitel
- HUD-Werte lassen sich frei anordnen: Fenster „HUD-Werte anordnen“ (Zeilen mit der Maus ziehen oder ▲ ▼,
  Entfernen), erreichbar per Doppelklick oder Rechtsklick auf das HUD und über das Menü
- Farbschemata: Warm hell (Standard), Salbei, Nordisch blaugrau, Graphit dunkel, Nachtblau dunkel, System.
  Das gewählte Schema gilt sofort für alle Fenster (Hauptfenster, Verlauf, HUD, Info, Dialoge) und wird gespeichert
- Neues Fenster „Über Hardware-Mirror“ mit Zweck, Entstehung und Grundsätzen (ersetzt den bisherigen Dialog, nach dessen
  Aufruf sich das Programm bei einem Nutzer schloss)
- Unerwartete Fehler und Abstürze werden in `~/.cache/hardware-mirror/fehler.log` bzw. `absturz.log` festgehalten
- Fehler behoben: Bei schmalem Fenster schnitt die Kopfleiste HUD-Knopf, Menü und Fensterknöpfe ab – das Fenster
  wird jetzt nie schmaler als die Kopfleiste
- Neue Option `--farbschema`; interner Selbsttest der Oberfläche für automatische Tests

## 0.1.1 – 10.12.2026

- HUD lässt sich mit gedrückter linker Maustaste verschieben (auch ohne Fenstermanager-Unterstützung und mit gtk-layer-shell); Position wird gespeichert
- GNOME unter Wayland: Oberfläche läuft über XWayland, damit das HUD im Vordergrund bleibt und verschiebbar ist;
  ist XWayland nicht erreichbar, startet das Programm automatisch direkt unter Wayland
- Fehler behoben: Das HUD konnte außerhalb aller Monitore erscheinen (gespeicherte Position 0,0). Die Position wird
  jetzt gegen die Monitore geprüft; das HUD zeichnet einen eigenen dunklen Hintergrund; neu im Rechtsklick-Menü:
  „Position zurücksetzen“

## 0.1.0 – 10.12.2026

Erste Fassung.

- Sensortabelle mit Aktuell, Minimum, Maximum und Durchschnitt (hwmon, thermische Zonen, CPU-Takt und
  -Auslastung, Arbeitsspeicher, AMD-/Intel-GPU über sysfs, NVIDIA über nvidia-smi, Laufwerke, Netzwerk,
  Akku, CPU-Leistung über RAPL für root)
- Verlaufsdiagramm je Sensor (Doppelklick)
- Hardware-Inventar: Betriebssystem, Prozessor, Mainboard/BIOS, Arbeitsspeicher (Module mit
  Administratorrechten), Grafik, Monitore (EDID), Laufwerke, Netzwerk, Audio, Akku, USB, PCI, Sensortreiber
- Hinweis auf passende Sensortreiber, wenn keine Mainboard-Sensoren gefunden werden
- Bericht als HTML, Text oder JSON – ohne Seriennummern, MAC-Adressen und Rechnernamen
- CSV-Protokoll (deutsches Format, wahlweise international)
- HUD-Fenster über allen Fenstern (X11; unter Wayland mit gtk-layer-shell auf KDE, Sway, Hyprland)
- Datei für MangoHud (`exec=cat …`)
- Kommandozeile: `--bericht`, `--sensoren`, `--protokoll`, `--hud-zeile`, `--hud-datei`
- Läuft ab Ubuntu 16.04 und Debian 10 (Python 3.5, GTK 3.18)
