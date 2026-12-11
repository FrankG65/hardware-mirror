# -*- coding: utf-8 -*-
"""Kleine Hilfsfunktionen: Dateien aus /sys und /proc lesen, Zahlen deutsch formatieren.

Der Quelltext muss mit Python 3.5 (Ubuntu 16.04) laufen: keine f-Strings,
keine Variablen-Annotationen, keine Abhängigkeit von der Reihenfolge in dict.
"""
import os
import re
import subprocess

from . import sprache

# Für Tests kann ein anderer Wurzelordner gesetzt werden (Abbild eines anderen Rechners).
_WURZEL = os.environ.get("HARDWARE_MIRROR_WURZEL", "").rstrip("/")


def setze_wurzel(pfad):
    global _WURZEL
    _WURZEL = (pfad or "").rstrip("/")


def wurzel():
    return _WURZEL


def pfad(p):
    """Wandelt einen Systempfad (/sys/...) in den tatsächlichen Pfad um."""
    return _WURZEL + p if _WURZEL else p


def lies(p, standard=None):
    try:
        with open(pfad(p), "r", encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except (OSError, IOError, ValueError):
        return standard


def lies_bytes(p, standard=None):
    try:
        with open(pfad(p), "rb") as f:
            return f.read()
    except (OSError, IOError):
        return standard


def lies_zahl(p, standard=None):
    t = lies(p)
    if t is None:
        return standard
    try:
        return int(t.split()[0])
    except (ValueError, IndexError):
        try:
            return float(t.split()[0])
        except (ValueError, IndexError):
            return standard


def lesbar(p):
    return os.access(pfad(p), os.R_OK)


def existiert(p):
    return os.path.exists(pfad(p))


def eintraege(p):
    try:
        return sorted(os.listdir(pfad(p)), key=natuerlich)
    except OSError:
        return []


def echter_pfad(p):
    """realpath innerhalb der (Test-)Wurzel, wieder als Systempfad."""
    r = os.path.realpath(pfad(p))
    if _WURZEL and r.startswith(_WURZEL):
        r = r[len(_WURZEL):] or "/"
    return r


def natuerlich(s):
    """Sortierschlüssel: hwmon2 vor hwmon10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def befehl(argumente, zeit=5):
    """Führt ein Hilfsprogramm aus; gibt die Ausgabe oder None zurück."""
    try:
        p = subprocess.Popen(argumente, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             universal_newlines=True)
    except OSError:
        return None
    try:
        out, _ = p.communicate(timeout=zeit)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return None
    if p.returncode != 0:
        return None
    return out


def programm_vorhanden(name):
    for d in os.environ.get("PATH", "/usr/bin:/bin").split(":") + ["/usr/sbin", "/sbin"]:
        if d and os.access(os.path.join(d, name), os.X_OK):
            return True
    return False


def ist_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


# ---------------------------------------------------------------- Formatierung

def zahl(wert, stellen=0):
    """Deutsche Zahl: 1.234,5"""
    if wert is None:
        return "–"
    t = "{:,.{}f}".format(wert, stellen)
    if sprache.englisch():
        return t
    return t.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def groesse(bytes_, stellen=1):
    """Speichergröße mit Binärpräfix (GiB usw. wie bei Laufwerken üblich als GB angezeigt)."""
    if bytes_ is None:
        return "–"
    einheiten = ["B", "KB", "MB", "GB", "TB", "PB"]
    w = float(bytes_)
    i = 0
    while w >= 1024 and i < len(einheiten) - 1:
        w /= 1024.0
        i += 1
    return "{} {}".format(zahl(w, 0 if i == 0 else stellen), einheiten[i])


def groesse_dezimal(bytes_, stellen=1):
    """Laufwerksgröße wie auf dem Etikett (1 TB = 10^12 Byte)."""
    if bytes_ is None:
        return "–"
    einheiten = ["B", "kB", "MB", "GB", "TB", "PB"]
    w = float(bytes_)
    i = 0
    while w >= 1000 and i < len(einheiten) - 1:
        w /= 1000.0
        i += 1
    return "{} {}".format(zahl(w, 0 if i == 0 else stellen), einheiten[i])


def dauer(sekunden):
    s = int(sekunden)
    t, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    teile = []
    en = sprache.englisch()
    if t:
        teile.append("{} day{}".format(t, "s" if t != 1 else "") if en else "{} Tag{}".format(t, "e" if t != 1 else ""))
    if h or t:
        teile.append("{} h".format(h) if en else "{} Std.".format(h))
    teile.append("{} min".format(m) if en else "{} Min.".format(m))
    return ", ".join(teile)


def saeubern(text):
    if text is None:
        return None
    t = " ".join(str(text).replace("\x00", " ").split())
    if t.lower() in ("", "to be filled by o.e.m.", "default string", "system product name",
                     "not specified", "not applicable", "none", "unknown", "0x0000", "n/a",
                     "to be filled by oem", "system version", "base board version"):
        return None
    return t


# ---------------------------------------------------------------- Fensterposition

def position_pruefen(pos, groesse, monitorliste, rand=20):
    """Gibt pos zurück, wenn das HUD damit zu großen Teilen auf einem Monitor liegt,
    sonst die Ecke oben rechts des Hauptmonitors."""
    b, h = max(groesse[0], 60), max(groesse[1], 30)
    if pos:
        x, y = int(pos[0]), int(pos[1])
        for mx, my, mb, mh in monitorliste:
            if mx <= x + b // 2 < mx + mb and my <= y + h // 2 < my + mh:
                return x, y
    mx, my, mb, mh = monitorliste[0]
    return mx + mb - b - rand, my + rand + 40
