# -*- coding: utf-8 -*-
"""Sprachen: Deutsch (Original) und Englisch.

Intern arbeitet das Programm mit deutschen Texten (sie dienen teils auch als Schlüssel). Angezeigt wird über
tr(): im englischen Modus zuerst die feste Wortliste, dann Muster für zusammengesetzte Texte
(z. B. „Kern 3 Takt“ → „Core 3 clock“). Unbekannte Texte bleiben unverändert – der Test
tests/test_sprache.py stellt sicher, dass dabei keine deutschen Reste übrig bleiben.
"""
import os
import re

SPRACHEN = ("de", "en")
_aktuell = ["de"]


def standard():
    """Sprache aus der Umgebung: Deutsch bei deutschem Gebietsschema, sonst Englisch."""
    for v in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        w = os.environ.get(v, "")
        if w:
            return "de" if w.lower().startswith("de") else "en"
    return "de"


def setzen(code):
    _aktuell[0] = code if code in SPRACHEN else "de"


def aktuell():
    return _aktuell[0]


def englisch():
    return _aktuell[0] == "en"


EN = {
    # ---- Oberfläche
    "Übersicht": "Overview", "Sensoren": "Sensors", "Hardware": "Hardware", "Protokoll": "Log",
    "Menü": "Menu", "Bericht speichern …": "Save report …",
    "Administrator-Daten laden (RAM-Module, SMART) …": "Load administrator data (memory modules, SMART) …",
    "Minimum/Maximum zurücksetzen": "Reset minimum/maximum", "Sensoren neu suchen": "Rescan sensors",
    "HUD-Werte anordnen …": "Arrange HUD values …", "Farbschema": "Colour scheme",
    "Fensterposition merken (über XWayland)": "Remember window position (via XWayland)",
    "Gilt ab dem nächsten Start von Hardware-Mirror.": "Takes effect the next time Hardware-Mirror starts.",
    "Über Hardware-Mirror": "About Hardware-Mirror", "Messabstand {} s": "Interval {} s",
    "Kleines Fenster mit ausgewählten Werten über allen anderen Fenstern":
        "Small window with selected values on top of all other windows",
    "Alle Sensorwerte fortlaufend als CSV-Datei speichern": "Continuously save all sensor values to a CSV file",
    "Live-Werte": "Live values", "Dieser Rechner": "This computer",
    "CPU-Temperatur": "CPU temperature", "CPU-Auslastung": "CPU load", "CPU-Takt (höchster Kern)": "CPU clock (fastest core)",
    "GPU-Leistung": "GPU power", "Laufwerk-Temperatur": "Drive temperature",
    "Sensor suchen, z. B. „Lüfter“ oder „GPU“": "Search sensors, e.g. “fan” or “GPU”",
    "Min/Max zurücksetzen": "Reset min/max", "Sensor": "Sensor", "Aktuell": "Current", "Minimum": "Minimum",
    "Maximum": "Maximum", "Durchschnitt": "Average",
    "Doppelklick auf einen Sensor öffnet den Verlauf. Häkchen in der Spalte „HUD“ wählen die Werte für das HUD-Fenster.":
        "Double-click a sensor to open its history. Ticks in the “HUD” column choose the values for the HUD window.",
    "Verlauf anzeigen": "Show history", "Im HUD anzeigen / ausblenden": "Show / hide in HUD",
    "Sensorkennung kopieren": "Copy sensor ID", "Gerät": "Device", "Eigenschaft": "Property", "Wert": "Value",
    "{} Sensoren · Messabstand {} s · Werte seit {} · Protokoll: {}": "{} sensors · interval {} s · values since {} · log: {}",
    "aus": "off", "{} ({} Zeilen)": "{} ({} rows)", "Warte auf die Passwortabfrage …": "Waiting for the password prompt …",
    "Protokoll speichern unter": "Save log as", "Abbrechen": "Cancel", "Aufzeichnen": "Record",
    "Bericht speichern": "Save report", "Speichern": "Save", "HTML-Seite (*.html)": "HTML page (*.html)",
    "Text (*.txt)": "Text (*.txt)", "JSON (*.json)": "JSON (*.json)",
    "Protokoll angehalten: {}": "Log stopped: {}", "Protokoll konnte nicht angelegt werden: {}": "Could not create log: {}",
    "Protokoll gespeichert: {} ({} Zeilen).\nDie Datei öffnet sich direkt in LibreOffice Calc oder Excel (Trennzeichen Semikolon).":
        "Log saved: {} ({} rows).\nThe file opens directly in LibreOffice Calc or Excel.",
    "Bericht gespeichert: ": "Report saved: ", "Bericht konnte nicht gespeichert werden: {}": "Could not save report: {}",
    "Das Programm pkexec fehlt (Paket policykit-1 bzw. pkexec). Alternativ im Terminal: sudo hardware-mirror --bericht":
        "pkexec is missing (package policykit-1 or pkexec). Alternatively in a terminal: sudo hardware-mirror --bericht",
    "Keine Administrator-Daten erhalten ({}).": "No administrator data received ({}).", "abgebrochen": "cancelled",
    "Administrator-Daten geladen: RAM-Module{}.": "Administrator data loaded: memory modules{}.",
    " und SMART-Zustand der Laufwerke": " and SMART status of the drives",
    " (SMART-Zustand nur mit installiertem Paket smartmontools)": " (SMART status only with the smartmontools package)",
    "Mainboard-Sensoren nicht gefunden. ": "Motherboard sensors not found. ",
    "Verlauf der letzten {} Messungen (neueste rechts).": "History of the last {} readings (newest on the right).",
    "Aktuell {}   ·   Minimum {}   ·   Maximum {}   ·   Durchschnitt {}": "Current {}   ·   Minimum {}   ·   Maximum {}   ·   Average {}",
    "Schrift größer": "Larger font", "Schrift kleiner": "Smaller font", "Werte anordnen …": "Arrange values …",
    "Werte auswählen …": "Choose values …", "Position zurücksetzen": "Reset position", "HUD schließen": "Close HUD",
    "Keine Werte gewählt – Häkchen in der Spalte „HUD“ setzen.": "No values chosen – tick them in the “HUD” column.",
    "Sprache: Deutsch – auf Englisch umschalten": "Language: German – switch to English",
    "Sprache: Englisch – auf Deutsch umschalten": "Language: English – switch to German",
    "Keine grafische Sitzung gefunden. Ohne Oberfläche: hardware-mirror --bericht oder hardware-mirror --sensoren\n":
        "No graphical session found. Without a window: hardware-mirror --bericht or hardware-mirror --sensoren\n",
    # ---- Farbschemata
    "Warm hell (Standard)": "Warm light (default)", "Salbei": "Sage", "Nordisch blaugrau": "Nordic blue-grey",
    "Graphit dunkel": "Graphite dark", "Nachtblau dunkel": "Night blue dark", "System (GTK-Thema)": "System (GTK theme)",
    # ---- Info-Fenster und Anordnen
    "Über ": "About ", "Version {} · Hardware-Übersicht und Sensormonitor für Linux":
        "Version {} · Hardware overview and sensor monitor for Linux",
    "Projektseite": "Project page", "Schließen": "Close", "HUD-Werte anordnen": "Arrange HUD values",
    "Zeilen mit der Maus an die gewünschte Stelle ziehen oder mit ▲ ▼ verschieben. Weitere Werte wählst du auf der Seite „Sensoren“ in der Spalte „HUD“.":
        "Drag rows with the mouse to the desired position or move them with ▲ ▼. More values can be chosen on the “Sensors” page in the “HUD” column.",
    "▲ Nach oben": "▲ Up", "▼ Nach unten": "▼ Down", "Entfernen": "Remove", "Fertig": "Done",
    "Freie Software unter der MIT-Lizenz · © 2026 FrankG65": "Free software under the MIT licence · © 2026 FrankG65",
    "Wozu dient Hardware-Mirror?": "What is Hardware-Mirror for?",
    "Hardware-Mirror zeigt auf einen Blick, was in einem Linux-Rechner steckt und wie es ihm geht: alle Temperaturen, "
    "Spannungen, Lüfter, Takte, Leistungs- und Auslastungswerte mit Minimum, Maximum und Durchschnitt, dazu ein "
    "vollständiges Hardware-Inventar. Ein Bericht lässt sich in Foren zeigen, ein Protokoll zeichnet Werte für die "
    "Fehlersuche auf, und das HUD hält die wichtigsten Werte über allen Fenstern im Blick.":
        "Hardware-Mirror shows at a glance what is inside a Linux computer and how it is doing: all temperatures, voltages, "
        "fans, clocks, power and load values with minimum, maximum and average, plus a complete hardware inventory. A report "
        "can be shared in forums, a log records values for troubleshooting, and the HUD keeps the most important values in "
        "view on top of all windows.",
    "Wie ist es entstanden?": "How did it come about?",
    "Am Anfang stand eine Recherche: Welche PC-Werkzeuge vermissen Nutzer in Foren weltweit am meisten? Unter den "
    "Top 200 landete ein „HWiNFO für Linux“ auf Rang 13. Umsteiger von Windows finden unter Linux viele Einzelwerkzeuge "
    "(lm-sensors, Psensor, nvtop, btop), aber kein Programm, das alles in einer Tabelle bündelt. Vorhandene neue "
    "Ansätze brauchen aktuelle Systeme; ältere, noch weit verbreitete Versionen gehen leer aus. Hardware-Mirror schließt "
    "diese Lücke: auf Deutsch, ohne Kompilieren, lauffähig ab Ubuntu 16.04 und Debian 10. Entwickelt 2026 von FrankG65 "
    "mit Unterstützung der KI Claude.":
        "It started with research: which PC tools do users in forums worldwide miss the most? Among the top 200, an "
        "“HWiNFO for Linux” came in at rank 13. People switching from Windows find many single tools on Linux "
        "(lm-sensors, Psensor, nvtop, btop), but no program that brings everything together in one table. Newer projects "
        "need current systems; older, still widely used versions are left out. Hardware-Mirror closes this gap: in German "
        "and English, without compiling, running on Ubuntu 16.04 and Debian 10 or newer. Developed in 2026 by FrankG65 "
        "with the help of the AI Claude.",
    "Grundsätze": "Principles",
    "Hardware-Mirror liest nur – es verändert nichts am System, lädt keine Treiber und sendet keine Daten ins Internet. "
    "Berichte enthalten keine Seriennummern, MAC-Adressen, Rechner- oder Benutzernamen. Administratorrechte werden nur "
    "auf Wunsch und nur einmalig für RAM-Module und SMART-Werte angefragt.":
        "Hardware-Mirror only reads – it changes nothing on the system, loads no drivers and sends no data to the internet. "
        "Reports contain no serial numbers, MAC addresses, computer or user names. Administrator rights are only requested "
        "on demand and only once, for memory modules and SMART values.",
    "Woher kommen die Werte?": "Where do the values come from?",
    "Direkt vom Linux-Kernel (/sys und /proc): hwmon-Sensortreiber, thermische Zonen, cpufreq, amdgpu, Intel-Grafik, "
    "power_supply, EDID der Monitore; NVIDIA-Werte über nvidia-smi. Welche Sensoren erscheinen, hängt deshalb von den "
    "geladenen Treibern ab.":
        "Directly from the Linux kernel (/sys and /proc): hwmon sensor drivers, thermal zones, cpufreq, amdgpu, Intel "
        "graphics, power_supply, monitor EDID; NVIDIA values via nvidia-smi. Which sensors appear therefore depends on the "
        "loaded drivers.",
    # ---- Sensoren (Gruppen und Namen)
    "Arbeitsspeicher": "Memory", "CPU-Auslastung je Thread": "CPU load per thread",
    "Kerntakt (Durchschnitt)": "Core clock (average)", "Kerntakt (höchster Kern)": "Core clock (fastest core)",
    "CPU-Auslastung gesamt": "Total CPU load", "Belegt": "Used", "Verfügbar": "Available", "Auslastung": "Load",
    "Auslagerung belegt": "Swap used", "Thermische Zonen (ACPI/Firmware)": "Thermal zones (ACPI/firmware)",
    "CPU-Paket-Leistung": "CPU package power", "Kerne-Leistung": "Cores power", "Uncore-/iGPU-Leistung": "Uncore/iGPU power",
    "RAM-Leistung": "Memory power", "Plattform-Leistung": "Platform power",
    "GPU-Auslastung": "GPU load", "Speicher-Controller-Auslastung": "Memory controller load",
    "Grafikspeicher belegt": "Video memory used", "GPU-Takt": "GPU clock", "GPU-Temperatur": "GPU temperature",
    "Speichertakt": "Memory clock", "Lüfter": "Fan", "Leistung": "Power", "Lesen": "Read", "Schreiben": "Write",
    "Aktivität": "Activity", "Empfangen": "Received", "Senden": "Sent", "Ladestand": "Charge", "Spannung": "Voltage",
    "Lade-/Entladeleistung": "Charge/discharge power", "Restenergie": "Remaining energy", "Modultemperatur": "Module temperature",
    "GPU (Rand)": "GPU (edge)", "GPU-Hotspot": "GPU hotspot", "Grafikspeicher": "Video memory", "Leistung (PPT)": "Power (PPT)",
    "GPU-Kernspannung": "GPU core voltage", "SoC-Spannung": "SoC voltage", "Fabric-Takt": "Fabric clock",
    "Gesamt (Composite)": "Composite", "Mainboard": "Motherboard", "Chipsatz": "Chipset",
    "Spannungswandler (VRM)": "Voltage regulator (VRM)", "CPU-Paket": "CPU package", "Wasser Zulauf": "Water in",
    "Wasser Rücklauf": "Water out", "Externer Fühler": "External probe", "CPU_OPT-Lüfter": "CPU_OPT fan",
    "CPU-Lüfter": "CPU fan", "Gehäuse": "Case", "Hilfsfühler (AUXTIN)": "Auxiliary (AUXTIN)",
    "CPU-Kernspannung (Vcore)": "CPU core voltage (Vcore)", "Tctl (Steuerwert)": "Tctl (control value)",
    "Leistung (Slow PPT)": "Power (slow PPT)", "Leistung (Fast PPT)": "Power (fast PPT)", "Grafik": "Graphics",
    "Netzwerkkarte": "Network adapter", "Prozessor": "Processor", "RAM-Modul": "Memory module",
    "Die CPU-Leistungsaufnahme (RAPL) kann Linux seit 2020 nur mit Administratorrechten auslesen (Sicherheitslücke CVE-2020-8694).":
        "Since 2020 Linux only lets administrators read the CPU power draw (RAPL) (security issue CVE-2020-8694).",
    # HUD-Kurznamen
    "CPU-Last": "CPU load", "CPU-Takt": "CPU clock", "CPU-Takt max": "CPU clock max", "RAM belegt": "RAM used",
    "CPU Temp": "CPU temp", "GPU Last": "GPU load", "GPU Hotspot": "GPU hotspot", "GPU Temp": "GPU temp",
    "GPU Leistung": "GPU power", "CPU Leistung": "CPU power",
    # ---- Inventar: Bereiche und Eigenschaften
    "Betriebssystem": "Operating system", "Mainboard und BIOS": "Motherboard and BIOS", "Monitore": "Monitors",
    "Laufwerke": "Drives", "Netzwerk": "Network", "USB-Geräte": "USB devices", "Audio": "Audio", "Akku": "Battery",
    "PCI-Geräte": "PCI devices", "Sensortreiber": "Sensor drivers", "System": "System", "Kernel": "Kernel",
    "Architektur": "Architecture", "Desktop": "Desktop", "Sitzung": "Session", "Laufzeit seit Start": "Uptime",
    "Firmware-Modus": "Firmware mode", "Secure Boot": "Secure Boot", "Python": "Python", "Modell": "Model",
    "Hersteller": "Vendor", "Familie / Modell / Stepping": "Family / model / stepping", "Microcode": "Microcode",
    "Sockel": "Sockets", "Kerne / Threads": "Cores / threads", "Takt minimal": "Minimum clock", "Basistakt": "Base clock",
    "Takt maximal (Boost)": "Maximum clock (boost)", "Cache L1 Daten": "Cache L1 data", "Cache L1 Befehle": "Cache L1 instructions",
    "Cache L2": "Cache L2", "Cache L3": "Cache L3", "Befehlssätze": "Instruction sets", "Takttreiber": "Frequency driver",
    "Regler (Governor)": "Governor", "Energieprofil": "Energy profile", "Offene Sicherheitslücken": "Open vulnerabilities",
    "Mainboard-Hersteller": "Motherboard vendor", "Mainboard-Modell": "Motherboard model", "Mainboard-Version": "Motherboard version",
    "System-Hersteller": "System vendor", "System-Modell": "System model", "Produktfamilie": "Product family",
    "Gehäusetyp": "Chassis type", "BIOS-Hersteller": "BIOS vendor", "BIOS-Version": "BIOS version", "BIOS-Datum": "BIOS date",
    "Sicherheitschip": "Security chip", "Nutzbar (laut Kernel)": "Usable (per kernel)", "Auslagerung (Swap)": "Swap",
    "Steckplätze belegt": "Slots used", "Maximal möglich": "Maximum possible", "Installiert": "Installed",
    "Module mit Temperaturfühler": "Modules with temperature sensor", "Hinweis": "Note", "Steckplatz": "Slot",
    "Bank": "Bank", "Größe": "Size", "Typ": "Type", "Bauform": "Form factor", "Geschwindigkeit (max.)": "Speed (max.)",
    "Geschwindigkeit (eingestellt)": "Speed (configured)", "Teilenummer": "Part number", "Grafikchip": "Graphics chip",
    "Treiber": "Driver", "Anbindung": "Link", "PCI-Adresse": "PCI address", "VBIOS": "VBIOS", "NVIDIA-Treiber": "NVIDIA driver",
    "Grafikchips": "Graphics chips", "Produktkennung": "Product ID", "Anschluss": "Connector", "Native Auflösung": "Native resolution",
    "Bildgröße": "Screen size", "Baujahr": "Year of manufacture", "EDID-Version": "EDID version", "Angeschlossen": "Connected",
    "Auflösung": "Resolution", "Art": "Kind", "Kapazität": "Capacity", "Firmware": "Firmware", "Partitionen": "Partitions",
    "Wechseldatenträger": "Removable", "SMART-Zustand": "SMART status", "Anzahl": "Count", "Schnittstelle": "Interface",
    "Status": "Status", "Geschwindigkeit": "Speed", "Adapter": "Adapters", "Produkt": "Product", "Kennung": "ID",
    "Hub": "Hub", "Soundkarten": "Sound cards", "Karte": "Card", "Technik": "Technology", "Kapazität neu": "Design capacity",
    "Kapazität jetzt": "Full capacity now", "Verschleiß": "Wear", "Ladezyklen": "Charge cycles", "Akkus": "Batteries",
    "Geladene Sensortreiber": "Loaded sensor drivers", "Mainboard-Sensoren": "Motherboard sensors", "Vorschlag": "Suggestion",
    "Adresse": "Address", "Klasse": "Class", "Fehler": "Error", "Laufwerk": "Drive", "Monitor": "Monitor", "BIOS": "BIOS",
    # Werte
    "aktiv": "on", "verbunden": "connected", "getrennt": "disconnected", "ja": "yes", "keine": "none", "keiner": "none",
    "keine (laut Kernel)": "none (per kernel)", "Kabel (Ethernet)": "Wired (Ethernet)", "WLAN": "Wi-Fi",
    "NVMe-SSD": "NVMe SSD", "Festplatte (HDD)": "Hard disk (HDD)", "SSD (SATA)": "SSD (SATA)", "USB-Laufwerk": "USB drive",
    "Optisches Laufwerk": "Optical drive", "Speicherkarte / eMMC": "Memory card / eMMC", "Virtuelles Laufwerk": "Virtual drive",
    "kein Medium": "no medium", "lädt": "charging", "entlädt": "discharging", "voll": "full", "lädt nicht": "not charging",
    "Konsole": "Console", "ohne Desktop": "no desktop", "Netzwerkgerät": "Network device", "Desktop (flach)": "Desktop (low profile)",
    "Tragbar": "Portable", "Server (Haupt)": "Main server", "Sonstiges": "Other", "Unbekannt": "Unknown",
    "in Ordnung (SMART-Selbsttest bestanden)": "OK (SMART self-test passed)",
    "FEHLER – Laufwerk bald austauschen, Daten sichern!": "FAILING – replace the drive soon, back up your data!",
    "nicht gefunden – Spannungen und Mainboard-Lüfter fehlen deshalb": "not found – voltages and motherboard fans are therefore missing",
    "Details je Modul (Größe, Takt, Hersteller) liefert die Firmware nur mit Administratorrechten – Schaltfläche „Administrator-Daten“ oder „sudo hardware-mirror --bericht“.":
        "Per-module details (size, speed, vendor) are only provided by the firmware with administrator rights – menu “Load administrator data” or “sudo hardware-mirror --bericht”.",
    "Erkennung starten mit „sudo sensors-detect“ (Paket lm-sensors) und danach neu starten.":
        "Run detection with “sudo sensors-detect” (package lm-sensors) and reboot afterwards.",
    "Passender Treiber für {}: {}. ": "Suitable driver for {}: {}. ",
    "asus-ec-sensors (neuere Boards) oder asus_wmi_sensors; sonst nct6775": "asus-ec-sensors (newer boards) or asus_wmi_sensors; otherwise nct6775",
    "nct6775 (ältere Boards) oder der externe Treiber nct6687d (neuere MSI-Boards)": "nct6775 (older boards) or the external driver nct6687d (newer MSI boards)",
    "gigabyte_wmi oder it87 (neuere Chips über den externen Treiber frankcrawford/it87)": "gigabyte_wmi or it87 (newer chips via the external driver frankcrawford/it87)",
    "thinkpad_acpi (ThinkPads) bzw. lenovo-wmi": "thinkpad_acpi (ThinkPads) or lenovo-wmi",
    # PCI-Klassen
    "Gerät ohne Klasse": "Unclassified device", "Massenspeicher-Controller": "Mass storage controller",
    "Netzwerk-Controller": "Network controller", "Grafikkarte": "Display controller", "Multimedia-Controller": "Multimedia controller",
    "Speicher-Controller": "Memory controller", "Brücke": "Bridge", "Kommunikations-Controller": "Communication controller",
    "System-Peripherie": "System peripheral", "Eingabegerät": "Input device", "Dockingstation": "Docking station",
    "Serieller Bus (USB u. a.)": "Serial bus (USB etc.)", "Funk-Controller": "Wireless controller",
    "Intelligenter Controller": "Intelligent controller", "Satelliten-Kommunikation": "Satellite communication",
    "Verschlüsselung": "Encryption", "Signalverarbeitung": "Signal processing", "Rechenbeschleuniger": "Processing accelerator",
    "Nicht-essentielle Instrumentierung": "Non-essential instrumentation", "Koprozessor": "Coprocessor", "Nicht zugeordnet": "Unassigned",
    # ---- Bericht
    "ZUSAMMENFASSUNG": "SUMMARY", "Zusammenfassung": "Summary", "SENSOREN": "SENSORS",
    "Der Bericht enthält keine Seriennummern, MAC-Adressen, Rechner- oder Benutzernamen und kann deshalb in Foren gezeigt werden.":
        "The report contains no serial numbers, MAC addresses, computer or user names and can therefore be shared in forums.",
    "{} {} – Bericht vom {}": "{} {} – report from {}", "%d.%m.%Y, %H:%M Uhr": "%Y-%m-%d, %H:%M",
    "  (Spalten: aktuell, Minimum, Maximum, Durchschnitt)": "  (columns: current, minimum, maximum, average)",
    "Hinweis: ": "Note: ", "Erstellt mit {} – {}": "Created with {} – {}", "Erstellt mit": "Created with",
    "Datum": "Date", "Uhrzeit": "Time",
    # ---- Kommandozeile
    "Protokoll läuft: {} ({} Sensoren, alle {} s). Strg+C beendet.": "Logging: {} ({} sensors, every {} s). Ctrl+C stops.",
    "Protokoll beendet: {} Zeilen.": "Log finished: {} rows.",
    "{} {} – Sensoren (Strg+C beendet)": "{} {} – sensors (Ctrl+C stops)",
    "Hardware-Übersicht und Sensormonitor für Linux. Ohne Optionen startet die grafische Oberfläche.":
        "Hardware overview and sensor monitor for Linux. Without options the graphical window starts.",
    "Aufgaben": "Tasks", "Optionen": "Options",
    "vollständigen Bericht ausgeben (Inventar und Sensoren)": "print a full report (inventory and sensors)",
    "Sensortabelle im Terminal ausgeben": "print the sensor table in the terminal",
    "Sensorwerte fortlaufend als CSV-Datei aufzeichnen": "continuously record sensor values to a CSV file",
    "eine kurze Zeile mit ausgewählten Werten ausgeben": "print one short line with selected values",
    "HUD-Zeile fortlaufend in eine Datei schreiben (für MangoHud: exec=cat DATEI)":
        "continuously write the HUD line to a file (for MangoHud: exec=cat FILE)",
    "alle Sensorkennungen auflisten (für --auswahl)": "list all sensor IDs (for --auswahl)",
    "Format des Berichts": "report format", "Bericht in diese Datei statt auf den Bildschirm schreiben": "write the report to this file",
    "mit --sensoren: Anzeige laufend erneuern": "with --sensoren: keep refreshing",
    "Messabstand in Sekunden (Standard 1)": "interval in seconds (default 1)",
    "mit --protokoll: nach so vielen Sekunden beenden": "with --protokoll: stop after this many seconds",
    "CSV mit Komma und Dezimalpunkt statt ; und ,": "CSV with comma and decimal point (default in English)",
    "kommagetrennte Sensorkennungen für die HUD-Zeile": "comma-separated sensor IDs for the HUD line",
    "Bericht nur mit Inventar": "report with inventory only",
    "Farbschema der Oberfläche für diesen Start (dauerhaft: im Menü wählen)": "colour scheme for this start (permanently: choose in the menu)",
    "Sprache der Oberfläche und Berichte (de oder en)": "language of window and reports (de or en)",
    "Version anzeigen": "show version", "diese Hilfe anzeigen": "show this help",
    "Die Oberfläche braucht GTK 3 für Python (Pakete python3-gi, python3-gi-cairo, gir1.2-gtk-3.0).":
        "The window needs GTK 3 for Python (packages python3-gi, python3-gi-cairo, gir1.2-gtk-3.0).",
}

# Muster für zusammengesetzte Texte (Reihenfolge zählt)
_WORTE = {"Temperatur": "Temperature", "Spannung": "Voltage", "Lüfter": "Fan", "Leistung": "Power", "Strom": "Current",
          "Luftfeuchte": "Humidity", "Takt": "Clock", "Fühler": "Sensor", "Kern": "Core", "CPU-Paket": "CPU package"}
MUSTER = [
    (r"^CPU: (.+) – Takt und Auslastung$", r"CPU: \1 – clocks and load"),
    (r"^Kern (\d+) Takt$", r"Core \1 clock"),
    (r"^CPU (\d+) Kern (\d+) Takt$", r"CPU \1 core \2 clock"),
    (r"^Thread (\d+) Auslastung$", r"Thread \1 load"),
    (r"^(Temperatur|Spannung|Lüfter|Leistung|Strom|Luftfeuchte|Takt|Fühler|Kern|CPU-Paket) (\d+)$",
     lambda m: "{} {}".format(_WORTE[m.group(1)], m.group(2))),
    (r"^Lüftersteuerung (\d+) \(PWM\)$", r"Fan control \1 (PWM)"),
    (r"^RAM-Modul (\d+) \(SPD-Adresse (0x[0-9a-f]+)\)$", r"Memory module \1 (SPD address \2)"),
    (r"^RAM-Modul \(SPD-Adresse (0x[0-9a-f]+)\)$", r"Memory module (SPD address \1)"),
    (r"^Mainboard: (.+)$", r"Motherboard: \1"), (r"^Sensor-Chip: (.+)$", r"Sensor chip: \1"),
    (r"^Laufwerk: (.+)$", r"Drive: \1"), (r"^Netzwerk: (.+)$", r"Network: \1"), (r"^Akku: (.+)$", r"Battery: \1"),
    (r"^(Empfangen|Senden) \((.+)\)$", lambda m: "{} ({})".format(EN[m.group(1)], m.group(2))),
    (r"^(\d+) von (\d+)$", r"\1 of \2"),
    (r"^(.+) – leer$", r"\1 – empty"),
    (r"^ja \((\d+) Ports\)$", r"yes (\1 ports)"),
    (r"^vorhanden \((.+)\)$", r"present (\1)"),
    (r"^Gerät ([0-9a-f]{4}):([0-9a-f]{4})$", r"Device \1:\2"), (r"^Gerät ([0-9a-f]{4})$", r"Device \1"),
    (r"^Hersteller ([0-9a-f]{4})$", r"Vendor \1"),
    (r"^Monitor an (.+)$", r"Monitor on \1"),
    (r"^Steckplatz$", "Slot"), (r"^Modul$", "Module"),
    (r"^(.+) \(Kernel (.+), Konsole\)$", r"\1 (kernel \2, console)"),
    (r"^(.+) \(Kernel (.+), ohne Desktop\)$", r"\1 (kernel \2, no desktop)"),
    (r"^(.+) \(Kernel (.+)\)$", r"\1 (kernel \2)"),
    # „Teil – Teil“ (z. B. PCI-Klasse „Brücke – PCI bridge“, Monitor „LG – 3840 × 2160 bei 60 Hz“)
    (r"^([^–]+?) – (.+)$", lambda m: "{} – {}".format(EN.get(m.group(1), m.group(1)), tr(m.group(2)))),
]
# Teilersetzungen, die in längeren Texten vorkommen dürfen
TEILE = [
    (r"\bGerät ([0-9a-f]{4}(?::[0-9a-f]{4})?)\b", r"Device \1"), (r"\bHersteller ([0-9a-f]{4})\b", r"Vendor \1"),
    (r"(\d+) Kerne, (\d+) Threads", r"\1 cores, \2 threads"),
    (r" bei ([\d.,]+) Hz", r" at \1 Hz"), (r" \(Woche (\d+)\)", r" (week \1)"), (r" Zoll\)", r" in)"),
    (r" \(möglich: (.+); Energiesparen senkt oft die Stufe im Leerlauf\)",
     r" (possible: \1; power saving often lowers the link when idle)"),
    (r" % \(Restkapazität ([\d.,]+) %\)", r" % (remaining capacity \1 %)"),
    (r" – (\d+) Module$", r" – \1 modules"), (r" vom ", r", "),
]
_kompiliert = [(re.compile(m), e) for m, e in MUSTER]
_teile = [(re.compile(m), e) for m, e in TEILE]


DEUTSCHE_WOERTER = re.compile(
    r"[äöüßÄÖÜ]|\b(und|oder|nicht|keine?|Kern|Takt|Lüfter|Auslastung|Leistung|Spannung|Temperatur|Fühler|Laufwerk|"
    r"Grafik|Hersteller|Gerät|Speicher|Nutzbar|Hinweis|Steckpl|Schnittstelle|Geschwindigkeit|Anzahl|Treiber|Modul|"
    r"Gehäuse|Arbeitsspeicher|Netzwerk|Akku|Sensoren|Übersicht|Bericht|Protokoll|Messabstand|Werte|Zeilen|Fenster|"
    r"Schließen|Entfernen|Anschluss|Auflösung|Kapazität|Std|Min\.|Tag|bei|vom|von|mit|für|aus|ein|eine|der|die|das)\b")


def deutsche_reste(texte):
    """Liefert Texte, die im englischen Modus noch deutsch aussehen (für Tests)."""
    return [t for t in texte if t and DEUTSCHE_WOERTER.search(t)]


def tr(text):
    """Übersetzt einen Anzeigetext in die aktuelle Sprache."""
    if _aktuell[0] == "de" or not text or not isinstance(text, str):
        return text
    if text in EN:
        return EN[text]
    neu = text
    for muster, ersatz in _kompiliert:
        if muster.match(text):
            neu = muster.sub(ersatz, text)
            break
    for muster, ersatz in _teile:
        neu = muster.sub(ersatz, neu)
    return neu
