# -*- coding: utf-8 -*-
"""Grafische Oberfläche (GTK 3.18 und neuer)."""
import html
import json
import os
import subprocess
import sys
import threading
import time

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from . import NAME, PROJEKTSEITE, VERSION, aussehen, bericht, fenster, hilfen, inventar, sensoren, sprache  # noqa: E402
from .sprache import tr  # noqa: E402

CSS = b"""
.hb-kachel { border-radius: 8px; border: 1px solid alpha(currentColor, 0.15);
             background-color: alpha(currentColor, 0.04); }
.hb-hinweis { border-left: 4px solid #e0a000; background-color: alpha(#e0a000, 0.12); }
.hb-hud { background-color: rgba(12, 14, 18, 0.72); border-radius: 8px; }
.hb-hud-name { color: #b9c2cf; }
.hb-hud-wert { color: #ffffff; font-weight: bold; }
.hb-hud-warn { color: #ffcc44; }
.hb-hud-krit { color: #ff5a4f; }
"""

FARBE_WARN = "#c77700"
FARBE_KRIT = "#d42a1f"


def einstellungen_datei():
    basis = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(basis, "hardware-mirror", "einstellungen.json")


def einstellungen_laden():
    basis = os.path.dirname(os.path.dirname(einstellungen_datei()))
    if not os.path.exists(einstellungen_datei()):
        # Einstellungen aus der Zeit vor der Umbenennung übernehmen (frühere Namen „HardMon“, „Hardwareblick“)
        for frueher in ("hardmon", "hardwareblick"):
            alt = os.path.join(basis, frueher, "einstellungen.json")
            if os.path.exists(alt):
                try:
                    os.makedirs(os.path.dirname(einstellungen_datei()), exist_ok=True)
                    with open(alt, "r", encoding="utf-8") as q, open(einstellungen_datei(), "w", encoding="utf-8") as z:
                        z.write(q.read())
                except (OSError, IOError):
                    pass
                break
    try:
        with open(einstellungen_datei(), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, IOError, ValueError):
        return {}


def einstellungen_speichern(daten):
    """Schreibt über eine Zwischendatei: Wird der Rechner mitten im Schreiben ausgeschaltet, bleibt die alte
    Datei vollständig erhalten statt halb leer."""
    try:
        os.makedirs(os.path.dirname(einstellungen_datei()), exist_ok=True)
        zwischen = einstellungen_datei() + ".tmp"
        with open(zwischen, "w", encoding="utf-8") as f:
            json.dump(daten, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(zwischen, einstellungen_datei())
    except (OSError, IOError):
        pass


def wayland_sitzung():
    """Läuft die Sitzung unter Wayland (egal, ob dieser Prozess selbst über XWayland läuft)?"""
    return bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "wayland"


def ist_wayland():
    """Läuft dieses Programm (dieser Prozess) als Wayland-Fenster? Dann darf es seine Fensterposition weder
    abfragen noch setzen – das entscheidet allein der Compositor (GNOME, KDE …)."""
    anzeige = Gdk.Display.get_default()
    return anzeige is not None and "Wayland" in type(anzeige).__name__


# Schriftstile als Pango-Markup, weil GTK 3.18 (Ubuntu 16.04) die CSS-Eigenschaft font-size nicht kennt
STILE = {
    "hb-kachel-titel": '<span alpha="75%">{}</span>',
    "hb-kachel-wert": '<span size="xx-large" weight="bold">{}</span>',
    "hb-kachel-klein": '<span size="small" alpha="70%">{}</span>',
    "hb-abschnitt": '<span size="large" weight="bold">{}</span>',
}


def _esc(text):
    return html.escape(str(text), quote=False)


def setze_text(label, text, stil=None):
    vorlage = STILE.get(stil or getattr(label, "_hb_stil", None))
    if vorlage:
        label.set_markup(vorlage.format(_esc(text)))
    else:
        label.set_text(text)


def _label(text="", klasse=None, xalign=0.0, auswahl=False, umbruch=False):
    l = Gtk.Label()
    l._hb_stil = klasse
    setze_text(l, text, klasse)
    l.set_xalign(xalign)
    if klasse and klasse not in STILE:
        l.get_style_context().add_class(klasse)
    if auswahl:
        l.set_selectable(True)
    if umbruch:
        l.set_line_wrap(True)
        l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if klasse == "hb-hinweis":
        l.set_padding(10, 6)
    return l


# ------------------------------------------------------------------ Verlaufsdiagramm

AKZENT = [(0.18, 0.44, 0.47)]


def zeichne_verlauf(cr, breite, hoehe, werte, farbe=None, achsen=False, art=None):
    farbe = farbe or AKZENT[0]
    werte = [w for w in werte]
    gueltig = [w for w in werte if w is not None]
    if len(gueltig) < 2:
        return
    lo, hi = min(gueltig), max(gueltig)
    if art in ("auslastung", "prozent", "pwm"):
        lo, hi = 0.0, max(100.0, hi)
    if hi - lo < 1e-9:
        hi = lo + 1.0
    rand_l = 70 if achsen else 0
    rand_u = 20 if achsen else 2
    b, h = breite - rand_l - 6, hoehe - rand_u - 6
    if b <= 0 or h <= 0:
        return
    if achsen:
        cr.set_source_rgba(0.5, 0.5, 0.5, 0.35)
        cr.set_line_width(1)
        for i in range(5):
            y = 6 + h * i / 4.0
            cr.move_to(rand_l, y)
            cr.line_to(rand_l + b, y)
            cr.stroke()
            cr.set_source_rgba(0.5, 0.5, 0.5, 0.9)
            cr.move_to(4, y + 4)
            cr.show_text(sensoren.formatiere(hi - (hi - lo) * i / 4.0, art) if art else "{:.1f}".format(hi - (hi - lo) * i / 4.0))
            cr.set_source_rgba(0.5, 0.5, 0.5, 0.35)
    n = len(werte)
    schritt = b / float(max(1, n - 1))
    cr.set_source_rgba(farbe[0], farbe[1], farbe[2], 0.95)
    cr.set_line_width(2 if achsen else 1.5)
    begonnen = False
    for i, w in enumerate(werte):
        if w is None:
            begonnen = False
            continue
        x = rand_l + i * schritt
        y = 6 + h - (w - lo) / (hi - lo) * h
        if begonnen:
            cr.line_to(x, y)
        else:
            cr.move_to(x, y)
            begonnen = True
    cr.stroke()


class Diagrammfenster(Gtk.Window):
    def __init__(self, app, sensor, zustand=None):
        Gtk.Window.__init__(self, title="{} – {}".format(tr(sensor.name), tr(sensor.gruppe.name)))
        self.app = app
        self.sensor = sensor
        self.geschlossen = False
        zustand = zustand or {}
        groesse = zustand.get("groesse") or [720, 360]
        self.set_default_size(max(300, int(groesse[0])), max(200, int(groesse[1])))
        self.set_transient_for(app.fenster)
        pos = zustand.get("position")
        if pos and not ist_wayland():
            self.move(*hilfen.position_pruefen(pos, groesse, monitore(self.get_screen())))
        # Größe und Stelle merken, damit das Verlaufsfenster nach einem Neustart wieder so dasteht
        self.connect("configure-event", lambda *a: self.app.verlaeufe_merken() and False)
        self.connect("delete-event", self._schliessen)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(10)
        self.kopf = _label(tr(""), "hb-abschnitt")
        box.pack_start(self.kopf, False, False, 0)
        self.flaeche = Gtk.DrawingArea()
        self.flaeche.connect("draw", self._zeichnen)
        box.pack_start(self.flaeche, True, True, 0)
        box.pack_start(_label(tr("Verlauf der letzten {} Messungen (neueste rechts).").format(
            app.statistik.laenge), "hb-kachel-klein"), False, False, 0)
        self.add(box)
        self.aktualisieren()
        self.show_all()

    def _schliessen(self, *a):
        self.geschlossen = True
        self.app.verlaeufe_merken()
        return False

    def zustand(self):
        z = {"kennung": self.sensor.kennung, "groesse": list(self.get_size())}
        if not ist_wayland():
            z["position"] = list(self.get_position())
        return z

    def aktualisieren(self):
        s = self.sensor
        mi, ma, mw = self.app.statistik.werte(s.kennung)
        setze_text(self.kopf, tr("Aktuell {}   ·   Minimum {}   ·   Maximum {}   ·   Durchschnitt {}").format(
            s.anzeige(), s.anzeige(mi) if mi is not None else "–", s.anzeige(ma) if ma is not None else "–",
            s.anzeige(mw) if mw is not None else "–"))
        self.flaeche.queue_draw()

    def _zeichnen(self, widget, cr):
        a = widget.get_allocation()
        cr.set_font_size(11)
        zeichne_verlauf(cr, a.width, a.height, self.app.statistik.verlauf(self.sensor.kennung),
                        achsen=True, art=self.sensor.art)
        return False


# ------------------------------------------------------------------ HUD

def monitore(bildschirm):
    """Rechtecke (x, y, b, h) aller Monitore; erster Eintrag = Hauptmonitor."""
    erg = []
    try:
        anzahl = bildschirm.get_n_monitors()
        haupt = bildschirm.get_primary_monitor()
        for i in [haupt] + [j for j in range(anzahl) if j != haupt]:
            g = bildschirm.get_monitor_geometry(i)
            erg.append((g.x, g.y, g.width, g.height))
    except Exception:  # noqa
        pass
    return erg or [(0, 0, bildschirm.get_width(), bildschirm.get_height())]


def hud_startposition(bildschirm, pos, groesse):
    return hilfen.position_pruefen(pos, groesse, monitore(bildschirm))


class Hud(Gtk.Window):
    """Kleines, randloses Fenster mit ausgewählten Werten, das über anderen Fenstern liegt."""

    def __init__(self, app):
        Gtk.Window.__init__(self, title=tr("Hardware-Mirror HUD"))
        self.app = app
        try:
            self.schrift = max(0.7, min(2.5, float(app.einstellungen.get("hud_schrift", 1.0))))
        except (TypeError, ValueError):
            self.schrift = 1.0
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.stick()
        self.layer_shell = False
        bildschirm = self.get_screen()
        visual = bildschirm.get_rgba_visual()
        self.transparent = visual is not None and bildschirm.is_composited()
        if self.transparent:
            self.set_visual(visual)
            self.set_app_paintable(True)
            # Hintergrund selbst zeichnen – sonst bliebe das Fenster ganz durchsichtig
            self.connect("draw", self._hintergrund)
        self._layer_shell_versuchen()
        self.get_style_context().add_class("hb-hud")
        self.raster = Gtk.Grid(column_spacing=14, row_spacing=1)
        self.raster.set_border_width(10)
        ereignis = Gtk.EventBox()
        ereignis.set_visible_window(False)
        ereignis.add(self.raster)
        ereignis.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                            Gdk.EventMask.POINTER_MOTION_MASK)
        ereignis.connect("button-press-event", self._klick)
        ereignis.connect("motion-notify-event", self._ziehen)
        ereignis.connect("button-release-event", self._loslassen)
        self._zug = None
        self.add(ereignis)
        self.zeilen = {}
        self.neu_aufbauen()
        if not self.layer_shell:
            x, y = hud_startposition(self.get_screen(), app.einstellungen.get("hud_position"), self._groesse())
            self.move(x, y)

    def _hintergrund(self, widget, cr):
        a = widget.get_allocation()
        r = 8.0
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.new_sub_path()
        cr.arc(a.width - r, r, r, -1.5708, 0)
        cr.arc(a.width - r, a.height - r, r, 0, 1.5708)
        cr.arc(r, a.height - r, r, 1.5708, 3.14159)
        cr.arc(r, r, r, 3.14159, 4.71239)
        cr.close_path()
        cr.set_source_rgba(*aussehen.hud_farbe(self.app.farbschema))
        cr.fill()
        return False

    def _layer_shell_versuchen(self):
        if os.environ.get("XDG_SESSION_TYPE") != "wayland" and not os.environ.get("WAYLAND_DISPLAY"):
            return
        try:
            gi.require_version("GtkLayerShell", "0.1")
            from gi.repository import GtkLayerShell
            if hasattr(GtkLayerShell, "is_supported") and not GtkLayerShell.is_supported():
                return
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
            rand = self.app.einstellungen.get("hud_rand") or [40, 20]
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, rand[0])
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, rand[1])
            self.layer_shell = True
        except (ValueError, ImportError, AttributeError):
            self.layer_shell = False

    def _klick(self, widget, ereignis):
        if ereignis.button == 1 and ereignis.type == Gdk.EventType._2BUTTON_PRESS:
            self._zug = None
            self.doppelklick()
            return True
        if ereignis.button == 1:
            # Verschieben selbst steuern: funktioniert unter X11 mit und ohne Fenstermanager
            # und mit gtk-layer-shell (dort werden die Abstände zum Bildschirmrand geändert)
            if self.layer_shell:
                from gi.repository import GtkLayerShell
                start = (GtkLayerShell.get_margin(self, GtkLayerShell.Edge.TOP),
                         GtkLayerShell.get_margin(self, GtkLayerShell.Edge.RIGHT))
            else:
                start = self.get_position()
            self._zug = (ereignis.x_root, ereignis.y_root, start)
            hand = Gdk.Cursor.new_for_display(self.get_display(), Gdk.CursorType.FLEUR)
            if self.get_window():
                self.get_window().set_cursor(hand)
        elif ereignis.button == 3:
            menue = Gtk.Menu()
            for text, f in (("Schrift größer", lambda *a: self._schrift(0.1)),
                            ("Schrift kleiner", lambda *a: self._schrift(-0.1)),
                            ("Werte anordnen …", lambda *a: self.app.hud_ordnen()),
                            ("Werte auswählen …", lambda *a: self.app.zeige_seite("sensoren")),
                            ("Position zurücksetzen", lambda *a: self.position_zuruecksetzen()),
                            ("HUD schließen", lambda *a: self.app.hud_umschalten(False))):
                eintrag = Gtk.MenuItem(label=tr(text))
                eintrag.connect("activate", f)
                menue.append(eintrag)
            menue.show_all()
            menue.popup(None, None, None, None, ereignis.button, ereignis.time)
        return True

    def _groesse(self):
        natuerlich = self.get_preferred_size()[1]
        return (natuerlich.width, natuerlich.height)

    def position_zuruecksetzen(self):
        if self.layer_shell:
            from gi.repository import GtkLayerShell
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 20)
        else:
            self.move(*hud_startposition(self.get_screen(), None, self._groesse()))
        self.app.einstellung_setzen({"hud_position": None, "hud_rand": None})

    def _ziehen(self, widget, ereignis):
        if not self._zug:
            return False
        x0, y0, start = self._zug
        dx, dy = int(ereignis.x_root - x0), int(ereignis.y_root - y0)
        if self.layer_shell:
            from gi.repository import GtkLayerShell
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, max(0, start[0] + dy))
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, max(0, start[1] - dx))
            self._neue_stelle = {"hud_rand": [max(0, start[0] + dy), max(0, start[1] - dx)]}
        else:
            self.move(start[0] + dx, start[1] + dy)
            self._neue_stelle = {"hud_position": [start[0] + dx, start[1] + dy]}
        return True

    def _loslassen(self, widget, ereignis):
        if ereignis.button == 1 and self._zug:
            self._zug = None
            if getattr(self, "_neue_stelle", None):
                self.app.einstellung_setzen(self._neue_stelle)
                self._neue_stelle = None
            if self.get_window():
                self.get_window().set_cursor(None)
        return True

    def doppelklick(self):
        """Doppelklick aufs HUD: Hauptfenster wieder anzeigen (z. B. wenn es minimiert ist)."""
        self.app.hauptfenster_zeigen()

    def test_aendern(self, schrift, dx, dy):
        """Für den Selbsttest: wie „Schrift größer/kleiner“ im Menü und Verschieben mit der Maus."""
        if schrift:
            self._schrift(schrift)
        if (dx or dy) and not self.layer_shell:
            x, y = self.get_position()
            self.move(x + dx, y + dy)
            self.app.einstellung_setzen({"hud_position": [x + dx, y + dy]})

    def ist_sichtbar(self):
        w = self.get_window()
        return bool(w and w.is_viewable())

    def zeilennamen(self):
        return [self.raster.get_child_at(0, i).get_text() for i in range(len(self.zeilen))
                if self.raster.get_child_at(0, i) is not None]

    def _schrift(self, d):
        self.schrift = round(max(0.7, min(2.5, self.schrift + d)), 2)
        self.app.einstellung_setzen({"hud_schrift": self.schrift})
        self.neu_aufbauen()

    def neu_aufbauen(self):
        for k in self.raster.get_children():
            self.raster.remove(k)
        self.zeilen = {}
        auswahl = self.app.hud_auswahl()
        nach = dict((s.kennung, s) for s in self.app.sammler.alle_sensoren())
        zeile = 0
        for k in auswahl:
            s = nach.get(k)
            if not s:
                continue
            n = _label(tr(""), "hb-hud-name")
            n.set_markup('<span size="{}">{}</span>'.format(int(10 * self.schrift * 1024),
                                                             _esc(tr(bericht.hud_name(s)))))
            w = _label(tr(""), "hb-hud-wert", xalign=1.0)
            self.raster.attach(n, 0, zeile, 1, 1)
            self.raster.attach(w, 1, zeile, 1, 1)
            self.zeilen[k] = (s, w)
            zeile += 1
        if not zeile:
            self.raster.attach(_label(tr("Keine Werte gewählt – Häkchen in der Spalte „HUD“ setzen."), "hb-hud-name"), 0, 0, 2, 1)
        self.raster.show_all()
        self.resize(1, 1)
        self.aktualisieren()

    def aktualisieren(self):
        for k, (s, w) in self.zeilen.items():
            w.set_markup('<span size="{}">{}</span>'.format(int(10.5 * self.schrift * 1024),
                                                             _esc(s.anzeige())))
            ctx = w.get_style_context()
            ctx.remove_class("hb-hud-warn")
            ctx.remove_class("hb-hud-krit")
            if s.zustand:
                ctx.add_class("hb-hud-" + s.zustand)


# ------------------------------------------------------------------ Hauptfenster

def hud_extern_noetig():
    """GNOME unter Wayland: Wayland-Fenster dürfen sich weder in den Vordergrund legen noch ihre Position setzen.
    Gibt es keine Overlay-Ebene (gtk-layer-shell) und XWayland ist da, läuft das HUD als eigener X11-Prozess."""
    if os.environ.get("HARDWARE_MIRROR_HUD_INTERN"):
        return False
    if os.environ.get("HARDWARE_MIRROR_HUD_EXTERN"):     # Testhilfe: HUD-Prozess auch unter X11 prüfen
        return True
    anzeige = Gdk.Display.get_default()
    if anzeige is None or "Wayland" not in type(anzeige).__name__ or not os.environ.get("DISPLAY"):
        return False
    try:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell
        if not hasattr(GtkLayerShell, "is_supported") or GtkLayerShell.is_supported():
            return False
    except (ValueError, ImportError):
        pass
    return True


class ExternesHud(object):
    """Stellvertreter im Hauptprogramm für das HUD im eigenen XWayland-Prozess.

    Austausch über Textzeilen: Hauptprogramm → HUD: NEU, VORN, FOTO <Datei>, ENDE;
    HUD → Hauptprogramm: ZEILEN <json>, SETZEN <json>, ORDNEN, SEITE <name>, SCHLIESSEN.
    """

    def __init__(self, app):
        self.app = app
        self.sichtbar = False
        self.namen = []
        umgebung = dict(os.environ, GDK_BACKEND="x11")
        befehl = [sys.executable, "-B", os.path.realpath(sys.argv[0]), "--hud-prozess", "--sprache", sprache.aktuell()]
        app.jetzt_speichern()
        self.p = subprocess.Popen(befehl, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=umgebung,
                                  universal_newlines=True, bufsize=1)
        GLib.io_add_watch(self.p.stdout.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self._lesen)

    def _senden(self, text):
        try:
            self.p.stdin.write(text + "\n")
            self.p.stdin.flush()
        except (OSError, IOError, ValueError):
            pass

    def _lesen(self, quelle, bedingung):
        zeile = self.p.stdout.readline()
        if not zeile:
            self.sichtbar = False
            return False
        befehl, _, rest = zeile.strip().partition(" ")
        if befehl == "ZEILEN":
            self.namen = json.loads(rest)
            self.sichtbar = True
        elif befehl == "SETZEN":
            try:
                self.app.einstellung_setzen(json.loads(rest))
            except ValueError:
                pass
        elif befehl == "ORDNEN":
            self.app.hud_ordnen()
        elif befehl == "ZEIGEN":
            self.app.hauptfenster_zeigen()
        elif befehl == "SEITE":
            self.app.zeige_seite(rest)
        elif befehl == "SCHLIESSEN":
            GLib.idle_add(lambda: (self.app.hud_umschalten(False), False)[1])
        return True

    def neu_aufbauen(self):
        self.app.jetzt_speichern()
        self._senden("NEU")

    def aktualisieren(self):
        pass

    def show_all(self):
        pass

    def present(self):
        self._senden("VORN")

    def foto(self, datei):
        self._senden("FOTO " + datei)

    def doppelklick(self):
        self._senden("TESTDOPPELKLICK")

    def test_aendern(self, schrift, dx, dy):
        self._senden("TESTAENDERN {} {} {}".format(schrift, dx, dy))

    def ist_sichtbar(self):
        return self.sichtbar and self.p.poll() is None

    def zeilennamen(self):
        return list(self.namen)

    def get_visible(self):
        return self.ist_sichtbar()

    def destroy(self):
        self._senden("ENDE")
        try:
            self.p.wait(timeout=2)
        except Exception:  # noqa
            self.p.kill()
        self.sichtbar = False


class HudProzessApp(object):
    """Das HUD als eigenständiger kleiner Prozess (unter GNOME/Wayland über XWayland gestartet)."""

    def __init__(self):
        self.einstellungen = einstellungen_laden()
        self._stand = self._dateistand()
        self.farbschema = aussehen.anwenden(self.einstellungen.get("farbschema", aussehen.STANDARD))
        self.sammler = sensoren.Sammler()
        self.sammler.lesen()
        self.hud = Hud(self)
        self.hud.show_all()
        self._melden()
        GLib.timeout_add(int(float(self.einstellungen.get("intervall", 1.0)) * 1000), self.tick)
        GLib.io_add_watch(sys.stdin.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self._eingabe)

    @staticmethod
    def _dateistand():
        try:
            return os.path.getmtime(einstellungen_datei())
        except OSError:
            return None

    def _senden(self, text):
        sys.stdout.write(text + "\n")
        sys.stdout.flush()

    def _melden(self):
        self._senden("ZEILEN " + json.dumps(self.hud.zeilennamen(), ensure_ascii=False))

    def tick(self):
        self.sammler.lesen()
        self.hud.aktualisieren()
        return True

    def _eingabe(self, quelle, bedingung):
        zeile = sys.stdin.readline()
        if not zeile or zeile.strip() == "ENDE":
            Gtk.main_quit()
            return False
        befehl, _, rest = zeile.strip().partition(" ")
        if befehl == "NEU":
            self.einstellungen = einstellungen_laden()
            self.farbschema = aussehen.anwenden(self.einstellungen.get("farbschema", aussehen.STANDARD))
            self.hud.neu_aufbauen()
            self.hud.queue_draw()
            self._melden()
        elif befehl == "VORN":
            self.hud.present()
        elif befehl == "TESTDOPPELKLICK":
            self.hud.doppelklick()
        elif befehl == "TESTAENDERN":
            a, b, c = rest.split()
            self.hud.test_aendern(float(a), int(b), int(c))
        elif befehl == "FOTO":
            GLib.timeout_add(300, lambda: (fenster_foto(self.hud, rest), False)[1])
        return True

    def hud_auswahl(self):
        a = self.einstellungen.get("hud_auswahl")
        return a if a is not None else bericht.standard_hud_auswahl(self.sammler.gruppen)

    def einstellung_setzen(self, werte):
        """Das Hauptprogramm verwaltet die Einstellungsdatei. Das HUD schickt ihm nur seine Änderungen (Position,
        Schriftgröße). Würde es die Datei selbst schreiben, überschriebe das Hauptprogramm sie beim nächsten
        Speichern mit seinem älteren Stand – die HUD-Position ginge nach einem Neustart verloren."""
        for k, v in werte.items():
            if v is None:
                self.einstellungen.pop(k, None)
            else:
                self.einstellungen[k] = v
        self._senden("SETZEN " + json.dumps(werte, ensure_ascii=False))

    def hud_ordnen(self):
        self._senden("ORDNEN")

    def hauptfenster_zeigen(self):
        self._senden("ZEIGEN")

    def zeige_seite(self, name):
        self._senden("SEITE " + name)

    def hud_umschalten(self, an):
        if not an:
            self._senden("SCHLIESSEN")
            Gtk.main_quit()


def hud_prozess_starten():
    if not Gtk.init_check(sys.argv)[0]:
        return 2
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    GLib.set_prgname("hardware-mirror-hud")
    HudProzessApp()
    Gtk.main()
    return 0


class Anwendung(object):
    def __init__(self, args):
        self.args = args
        self.einstellungen = einstellungen_laden()
        self.farbschema = aussehen.anwenden(getattr(args, "farbschema", None) or
                                            self.einstellungen.get("farbschema", aussehen.STANDARD))
        AKZENT[0] = aussehen.akzent_rgb(self.farbschema)
        self.ordnen = None
        self.intervall = float(self.einstellungen.get("intervall", 1.0))
        self.sammler = sensoren.Sammler()
        self.statistik = sensoren.Statistik()
        self.root_daten = None
        self.inventar = inventar.sammeln()
        self.protokoll = None
        self.hud = None
        self.diagramme = []
        self.zeilen = {}            # kennung -> TreeIter
        self.kacheln = []
        self._timer = None
        self._speichern_id = None
        self._beendet = False
        self._pos_korrektur = (0, 0)
        self._pos_ziel = None
        gemerkte_seite = self.einstellungen.get("seite")   # vor dem Aufbau lesen: der Aufbau meldet „uebersicht“

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._fenster_bauen()
        self._timer_starten()
        # wie beim letzten Mal: zuletzt gezeigte Seite und offene Verlaufsfenster (nicht bei Tests/Fotos)
        if not getattr(args, "bildschirmfoto", None) and not getattr(args, "selbsttest", False):
            if gemerkte_seite in ("uebersicht", "sensoren", "hardware"):
                self.stapel.set_visible_child_name(gemerkte_seite)
            self._verlaeufe_oeffnen(self.einstellungen.get("verlauf_fenster") or [])
        self._signale_abfangen()
        if self.einstellungen.get("hud_aktiv"):
            self.hud_knopf.set_active(True)
        # Testhilfe: HUD-Knopf mehrmals wie mit der Maus anklicken und den Zustand ausgeben
        if os.environ.get("HARDWARE_MIRROR_TEST_ORDNEN"):
            # Testhilfe: Fenster „HUD-Werte anordnen“ öffnen und die Reihenfolge laufend ausgeben
            def oeffnen():
                d = self.hud_ordnen()
                d.move(100, 100)

                def melden():
                    if d.get_visible():
                        print("ORDNUNG " + ",".join(d.reihenfolge()))
                        sys.stdout.flush()
                    return d.get_visible()
                GLib.timeout_add(1000, melden)
                return False
            GLib.timeout_add(2500, oeffnen)
        klicks = int(os.environ.get("HARDWARE_MIRROR_TEST_HUDKLICKS", "0") or 0)
        if klicks:
            zaehler = [0]

            def klicken():
                zaehler[0] += 1
                self.hud_knopf.clicked()
                print("Testklick {}: Knopf {} – HUD {}".format(zaehler[0], "an" if self.hud_knopf.get_active() else "aus",
                                                               "offen" if self.hud else "zu"))
                sys.stdout.flush()
                if self.hud:
                    GLib.timeout_add(1500, self._hud_diagnose)
                return zaehler[0] < klicks
            GLib.timeout_add(4000, klicken)

    # --- Kopfleiste und Menü
    def _kopfleiste(self):
        # Beim Sprachwechsel bleibt die Kopfleiste (und das Fenster) erhalten – nur der Inhalt wird neu gebaut,
        # damit das Fenster an seiner Stelle bleibt.
        kopf = getattr(self, "kopf", None)
        neu = kopf is None
        if neu:
            kopf = Gtk.HeaderBar()
            kopf.set_show_close_button(True)
        else:
            kopf.set_custom_title(None)
            for k in kopf.get_children():
                kopf.remove(k)
        self.umschalter = Gtk.StackSwitcher()
        kopf.set_custom_title(self.umschalter)
        menue_knopf = Gtk.MenuButton()
        # Text statt Symbol: Das Symbol „open-menu-symbolic“ löst unter GTK 3.24 mit manchen Symbolthemen
        # (Ubuntu 26.04/Yaru) einen Zeichenfehler aus, durch den rechts in der Kopfleiste HUD-Knopf, Menü und
        # Fensterknöpfe nicht gezeichnet werden („drawing failure for widget GtkHeaderBar“).
        menue_knopf.set_label("☰")
        menue_knopf.set_tooltip_text(tr("Menü"))
        menue = Gtk.Menu()

        def eintrag(text, f):
            e = Gtk.MenuItem(label=tr(text))
            e.connect("activate", lambda *a: f())
            menue.append(e)
        eintrag(tr("Bericht speichern …"), self.bericht_speichern)
        eintrag(tr("Administrator-Daten laden (RAM-Module, SMART) …"), self.root_laden)
        eintrag(tr("Minimum/Maximum zurücksetzen"), self.statistik_zuruecksetzen)
        eintrag(tr("Sensoren neu suchen"), self.neu_suchen)
        eintrag(tr("HUD-Werte anordnen …"), self.hud_ordnen)
        menue.append(Gtk.SeparatorMenuItem())
        schema_eintrag = Gtk.MenuItem(label=tr("Farbschema"))
        schema_menue = Gtk.Menu()
        sgruppe = None
        self.schema_knoepfe = {}
        for name, werte in aussehen.SCHEMATA.items():
            r = Gtk.RadioMenuItem.new_with_label_from_widget(sgruppe, tr(werte["titel"]))
            sgruppe = sgruppe or r
            r.set_active(name == self.farbschema)
            r.connect("toggled", self._schema_gewaehlt, name)
            schema_menue.append(r)
            self.schema_knoepfe[name] = r
        schema_eintrag.set_submenu(schema_menue)
        menue.append(schema_eintrag)
        if wayland_sitzung():
            # Wayland lässt Programme ihre Fensterposition nicht setzen. Über XWayland geht es (wie beim HUD).
            xw = Gtk.CheckMenuItem(label=tr("Fensterposition merken (über XWayland)"))
            xw.set_active(bool(self.einstellungen.get("xwayland")))
            xw.connect("toggled", self._xwayland_gewaehlt)
            menue.append(xw)
        menue.append(Gtk.SeparatorMenuItem())
        gruppe = None
        for sek in (0.5, 1.0, 2.0, 5.0):
            r = Gtk.RadioMenuItem.new_with_label_from_widget(gruppe, tr("Messabstand {} s").format(hilfen.zahl(sek, 1 if sek < 1 else 0)))
            gruppe = gruppe or r
            r.set_active(abs(sek - self.intervall) < 0.01)
            r.connect("toggled", self._intervall_gewaehlt, sek)
            menue.append(r)
        menue.append(Gtk.SeparatorMenuItem())
        eintrag(tr("Über Hardware-Mirror"), self.ueber)
        menue.show_all()
        self.menue = menue
        menue_knopf.set_popup(menue)
        kopf.pack_end(menue_knopf)

        self.hud_knopf = Gtk.ToggleButton(label=tr("HUD"))
        self.hud_knopf.set_tooltip_text(tr("Kleines Fenster mit ausgewählten Werten über allen anderen Fenstern"))
        self.hud_knopf.connect("toggled", lambda b: self.hud_umschalten(b.get_active()))
        kopf.pack_end(self.hud_knopf)
        self.protokoll_knopf = Gtk.ToggleButton(label=tr("Protokoll"))
        self.protokoll_knopf.set_tooltip_text(tr("Alle Sensorwerte fortlaufend als CSV-Datei speichern"))
        self.protokoll_knopf.connect("toggled", self._protokoll_umschalten)
        marke = Gtk.Box(spacing=8)
        marke.get_style_context().add_class("hb-leiste")
        name = Gtk.Label()
        name.set_markup("<b>{}</b> {}".format(NAME, VERSION))
        name.set_margin_start(14) if hasattr(name, "set_margin_start") else None
        marke.pack_start(name, False, False, 0)
        self.autor_link = Gtk.LinkButton.new_with_label(fenster.AUTOR_SEITE, "FrankG65")
        self.autor_link.set_relief(Gtk.ReliefStyle.NONE)
        self.autor_link.set_tooltip_text(fenster.AUTOR_SEITE)
        marke.pack_start(self.autor_link, False, False, 0)
        # Reihenfolge links: Programmname und Autor (eingerückt), dann die Knöpfe
        kopf.pack_start(marke)
        kopf.pack_start(self.protokoll_knopf)
        self.sprach_knopf = Gtk.Button(label="English" if not sprache.englisch() else "Deutsch")
        self.sprach_knopf.set_tooltip_text(tr("Sprache: Deutsch – auf Englisch umschalten") if not sprache.englisch()
                                           else tr("Sprache: Englisch – auf Deutsch umschalten"))
        self.sprach_knopf.connect("clicked", lambda *a: GLib.idle_add(self.sprache_wechseln))
        kopf.pack_start(self.sprach_knopf)
        if neu:
            self.fenster.set_titlebar(kopf)
        kopf.show_all()
        self.fenster.set_title("{} {}".format(NAME, VERSION))
        self.kopf_name = name
        self.kopf = kopf

    def _fenster_bauen(self):
        """Hauptfenster aufbauen (auch nach einem Sprachwechsel)."""
        self.zeilen = {}
        self.kacheln = []
        if getattr(self, "fenster", None) is None:
            self.fenster = Gtk.Window(title=tr("{} {}").format(NAME, VERSION))
            self.fenster.set_icon_name("hardware-mirror")
            groesse = self.einstellungen.get("fenster", [1180, 760])
            self.fenster.set_default_size(groesse[0], groesse[1])
            pos = self.einstellungen.get("fenster_position")
            if pos and not ist_wayland():
                # Unter X11 an die alte Stelle (falls der Monitor noch da ist). Unter Wayland bestimmt der
                # Compositor die Stelle; Größe und Maximierung werden aber auch dort wiederhergestellt.
                ziel = hilfen.position_pruefen(pos, groesse, monitore(self.fenster.get_screen()))
                self.fenster.move(*ziel)
                self._pos_ziel = ziel
            if self.einstellungen.get("fenster_maximiert"):
                self.fenster.maximize()
            self._maximiert = bool(self.einstellungen.get("fenster_maximiert"))
            self._schliessen_id = self.fenster.connect("delete-event", self._beenden)
            self.fenster.connect("configure-event", self._fenster_veraendert)
            self.fenster.connect("window-state-event", self._fenster_zustand)
        else:
            alt = self.fenster.get_child()
            if alt is not None:
                self.fenster.remove(alt)
                alt.destroy()
        self._kopfleiste()
        haupt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stapel = Gtk.Stack()
        self.stapel.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stapel.add_titled(self._seite_uebersicht(), "uebersicht", tr("Übersicht"))
        self.stapel.add_titled(self._seite_sensoren(), "sensoren", tr("Sensoren"))
        self.stapel.add_titled(self._seite_hardware(), "hardware", tr("Hardware"))
        self.umschalter.set_stack(self.stapel)
        self.stapel.connect("notify::visible-child-name", lambda *a: self._seite_merken())
        haupt.pack_start(self.stapel, True, True, 0)
        self.status = _label(tr(""), "hb-kachel-klein")
        self.status.set_margin_start(10) if hasattr(self.status, "set_margin_start") else None
        self.status.set_margin_top(3)
        self.status.set_margin_bottom(3)
        haupt.pack_start(Gtk.Separator(), False, False, 0)
        haupt.pack_start(self.status, False, False, 0)
        self.fenster.add(haupt)
        self.tick()
        self.fenster.show_all()
        self._mindestbreite()

    def sprache_wechseln(self, ziel=None):
        """Zwischen Deutsch und Englisch wechseln – ohne Neustart; Messwerte, Min/Max, HUD und Protokoll bleiben."""
        ziel = ziel or ("de" if sprache.englisch() else "en")
        sprache.setzen(ziel)
        self.einstellungen["sprache"] = ziel
        seite = self.stapel.get_visible_child_name()
        self.jetzt_speichern()
        hud_an = self.hud is not None
        verlaeufe = [d.zustand() for d in self.diagramme if d.get_visible() and not d.geschlossen]
        for w in [self.hud, self.ordnen, getattr(self, "info", None)] + list(self.diagramme):
            if w is not None:
                w.destroy()
        self.hud, self.ordnen, self.info, self.diagramme = None, None, None, []
        self.inventar = inventar.sammeln(self.root_daten)   # Werte mit Zahlen/Zeiten in der neuen Sprache
        self._fenster_bauen()                               # gleiches Fenster, gleiche Stelle
        self.stapel.set_visible_child_name(seite)
        self._verlaeufe_oeffnen(verlaeufe)
        if self.protokoll:
            self.protokoll_knopf.set_active(True)
        if hud_an:
            self.hud_knopf.set_active(True)
        return False

    def _mindestbreite(self):
        """Das Fenster darf nicht schmaler werden als die Kopfleiste – sonst schneidet GTK rechts
        HUD-Knopf, Menü und Fensterknöpfe ab (gemeldet bei 952 Pixel Breite)."""
        breite = self.kopf.get_preferred_width()[1]
        self.fenster.set_size_request(breite, 400)
        aktuell = self.fenster.get_size()
        if aktuell[0] < breite:
            self.fenster.resize(breite, aktuell[1])

    def _xwayland_gewaehlt(self, eintrag):
        self.einstellungen["xwayland"] = eintrag.get_active()
        self.jetzt_speichern()
        GLib.idle_add(lambda: (self._meldung(tr("Gilt ab dem nächsten Start von Hardware-Mirror.")), False)[1])

    def _schema_gewaehlt(self, eintrag, name):
        if eintrag.get_active():
            self.farbschema_setzen(name)

    def farbschema_setzen(self, name):
        """Ein Schema für alle Fenster: Hauptfenster, Verlauf, HUD, Info, Dialoge."""
        self.farbschema = aussehen.anwenden(name)
        AKZENT[0] = aussehen.akzent_rgb(self.farbschema)
        self.einstellungen["farbschema"] = self.farbschema
        self.jetzt_speichern()
        GLib.idle_add(lambda: (self._mindestbreite(), False)[1])
        for w in Gtk.Window.list_toplevels():
            w.queue_draw()

    def hud_ordnen(self):
        if self.ordnen and self.ordnen.get_visible():
            self.ordnen.present()
        else:
            self.ordnen = fenster.HudOrdnen(self)
        return self.ordnen

    def hud_reihenfolge_setzen(self, liste):
        self.einstellungen["hud_auswahl"] = list(liste)
        self.jetzt_speichern()
        auswahl = set(liste)
        for k, it in self.zeilen.items():
            self.speicher.set_value(it, 8, k in auswahl)
        if self.hud:
            self.hud.neu_aufbauen()

    def _intervall_gewaehlt(self, eintrag, sek):
        if eintrag.get_active():
            self.intervall = sek
            self.einstellungen["intervall"] = sek
            self.speichern()
            self._timer_starten()

    def _timer_starten(self):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(int(self.intervall * 1000), self.tick)

    # --- Seite Übersicht
    def _seite_uebersicht(self):
        rollen = Gtk.ScrolledWindow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_border_width(16)
        box.pack_start(_label(tr("Live-Werte"), "hb-abschnitt"), False, False, 0)
        self.kachel_box = Gtk.FlowBox()
        self.kachel_box.set_selection_mode(Gtk.SelectionMode.NONE)
        # immer drei je Zeile: CPU | GPU | Arbeitsspeicher und Laufwerk
        self.kachel_box.set_max_children_per_line(3)
        self.kachel_box.set_min_children_per_line(3)
        self.kachel_box.set_column_spacing(10)
        self.kachel_box.set_row_spacing(10)
        self.kachel_box.set_homogeneous(True)
        box.pack_start(self.kachel_box, False, False, 0)
        box.pack_start(_label(tr("Dieser Rechner"), "hb-abschnitt"), False, False, 0)
        self.zusammenfassung = Gtk.Grid(column_spacing=24, row_spacing=6)
        box.pack_start(self.zusammenfassung, False, False, 0)
        self.hinweis_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(self.hinweis_box, False, False, 0)
        rollen.add(box)
        self._kacheln_bauen()
        self._zusammenfassung_fuellen()
        return rollen

    def _kacheln_bauen(self):
        for k in self.kachel_box.get_children():
            self.kachel_box.remove(k)
        self.kacheln = []
        gs = self.sammler.gruppen
        wahl = []

        def finde(gruppe_pred, namen):
            for g in gs:
                if gruppe_pred(g):
                    for n in namen:
                        for s in g.sensoren:
                            if s.name == n:
                                return s
            return None
        cpu_temp = None
        for g in gs:
            if g.kennung == "cpu":
                temps = [s for s in g.sensoren if s.art == "temperatur"]
                cpu_temp = temps[0] if temps else None
        wahl.append(("CPU-Temperatur", cpu_temp))
        wahl.append(("CPU-Auslastung", finde(lambda g: g.kennung == "system:cpu", ["CPU-Auslastung gesamt"])))
        wahl.append(("CPU-Takt (höchster Kern)", finde(lambda g: g.kennung == "system:cpu",
                                                       ["Kerntakt (höchster Kern)", "Kerntakt (Durchschnitt)"])))
        gpus = [g for g in gs if g.kennung.startswith("gpu:")]
        if gpus:
            haupt = max(gpus, key=lambda g: len(g.sensoren))
            kurz = haupt.name.replace("GPU: ", "")
            wahl.append(("GPU-Temperatur", finde(lambda g: g is haupt, ["GPU-Hotspot", "GPU-Temperatur", "GPU (Rand)"])))
            wahl.append(("GPU-Auslastung", finde(lambda g: g is haupt, ["GPU-Auslastung"])))
            wahl.append(("GPU-Leistung", finde(lambda g: g is haupt, ["Leistung (PPT)", "Leistung"])))
        wahl.append(("Arbeitsspeicher", finde(lambda g: g.kennung == "system:ram", ["Auslastung"])))
        laufwerke = [g for g in gs if g.kennung.startswith("disk:")]
        heiss = None
        for g in laufwerke:
            for s in g.sensoren:
                if s.art == "temperatur":
                    heiss = s
                    break
            if heiss:
                break
        wahl.append(("Laufwerk-Temperatur", heiss))
        for titel, s in wahl:
            if s is None:
                continue
            aussen = Gtk.Box()
            aussen.get_style_context().add_class("hb-kachel")
            rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            rahmen.set_border_width(12)
            aussen.pack_start(rahmen, True, True, 0)
            rahmen.pack_start(_label(tr(titel), "hb-kachel-titel"), False, False, 0)
            wert = _label(tr("–"), "hb-kachel-wert")
            rahmen.pack_start(wert, False, False, 0)
            herkunft = tr(s.gruppe.name.replace(" – Takt und Auslastung", ""))
            klein = _label(herkunft if len(herkunft) < 44 else herkunft[:42] + "…", "hb-kachel-klein")
            klein.set_tooltip_text(tr(s.gruppe.name) + " – " + tr(s.name))
            rahmen.pack_start(klein, False, False, 0)
            flaeche = Gtk.DrawingArea()
            flaeche.set_size_request(-1, 36)
            flaeche.connect("draw", self._kachel_zeichnen, s)
            rahmen.pack_start(flaeche, False, False, 0)
            self.kachel_box.add(aussen)
            self.kacheln.append((s, wert, flaeche))
        self.kachel_box.show_all()

    def _kachel_zeichnen(self, widget, cr, s):
        a = widget.get_allocation()
        verlauf = self.statistik.verlauf(s.kennung)[-120:]
        zeichne_verlauf(cr, a.width, a.height, verlauf, art=s.art)
        return False

    def _zusammenfassung_fuellen(self):
        for k in self.zusammenfassung.get_children():
            self.zusammenfassung.remove(k)
        for i, (k, v) in enumerate(inventar.zusammenfassung(self.inventar)):
            self.zusammenfassung.attach(_label(tr(k), "hb-kachel-titel"), 0, i, 1, 1)
            self.zusammenfassung.attach(_label(tr(v), auswahl=True), 1, i, 1, 1)
        for k in self.hinweis_box.get_children():
            self.hinweis_box.remove(k)
        hinweise = list(self.sammler.hinweise)
        for knoten in self.inventar:
            if knoten["titel"] == "Sensortreiber":
                d = dict(knoten["werte"])
                if "Vorschlag" in d:
                    hinweise.append(tr("Mainboard-Sensoren nicht gefunden. ") + d["Vorschlag"])
        for h in hinweise:
            self.hinweis_box.pack_start(_label(tr(h), "hb-hinweis", umbruch=True), False, False, 0)
        self.zusammenfassung.show_all()
        self.hinweis_box.show_all()

    # --- Seite Sensoren
    def _seite_sensoren(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(8)
        leiste = Gtk.Box(spacing=8)
        self.suche = Gtk.SearchEntry()
        self.suche.set_placeholder_text(tr("Sensor suchen, z. B. „Lüfter“ oder „GPU“"))
        self.suche.connect("search-changed", lambda *a: self.filter.refilter())
        leiste.pack_start(self.suche, True, True, 0)
        knopf = Gtk.Button(label=tr("Min/Max zurücksetzen"))
        knopf.connect("clicked", lambda *a: self.statistik_zuruecksetzen())
        leiste.pack_start(knopf, False, False, 0)
        box.pack_start(leiste, False, False, 0)
        # Spalten: 0 Name, 1 Aktuell, 2 Min, 3 Max, 4 Mittel, 5 Kennung, 6 Gruppe?, 7 Farbe, 8 HUD, 9 Gewicht
        self.speicher = Gtk.TreeStore(str, str, str, str, str, str, bool, str, bool, int)
        self.filter = self.speicher.filter_new()
        self.filter.set_visible_func(self._sichtbar)
        self.baum = Gtk.TreeView(model=self.filter)
        self.baum.set_enable_search(False)
        self.baum.set_rules_hint(True) if hasattr(self.baum, "set_rules_hint") else None
        hud = Gtk.CellRendererToggle()
        hud.connect("toggled", self._hud_toggle)
        spalte = Gtk.TreeViewColumn("HUD", hud, active=8)
        spalte.add_attribute(hud, "visible", 6)
        self.baum.append_column(spalte)
        namen = ("Sensor", "Aktuell", "Minimum", "Maximum", "Durchschnitt")
        breiten = self.einstellungen.get("spalten") or []
        for i, titel in enumerate(namen):
            zelle = Gtk.CellRendererText()
            if i > 0:
                zelle.set_property("xalign", 1.0)
            spalte = Gtk.TreeViewColumn(tr(titel), zelle, text=i, weight=9)
            if i == 1:
                spalte.add_attribute(zelle, "foreground", 7)
            spalte.set_resizable(True)
            if i == 0:
                spalte.set_expand(True)
            else:
                spalte.set_min_width(110)
            if i < len(breiten) and isinstance(breiten[i], int) and breiten[i] > 0:
                spalte.set_fixed_width(breiten[i])     # vom Benutzer gezogene Spaltenbreite
            spalte.connect("notify::fixed-width", lambda *a: self.speichern())
            self.baum.append_column(spalte)
        self.baum.connect("row-activated", self._zeile_aktiviert)
        self.baum.connect("button-press-event", self._baum_klick)
        rollen = Gtk.ScrolledWindow()
        rollen.add(self.baum)
        box.pack_start(rollen, True, True, 0)
        box.pack_start(_label(tr("Doppelklick auf einen Sensor öffnet den Verlauf. Häkchen in der Spalte „HUD“ "
                                 "wählen die Werte für das HUD-Fenster."), "hb-kachel-klein"), False, False, 0)
        self._baum_fuellen()
        return box

    def _baum_fuellen(self):
        self.speicher.clear()
        self.zeilen = {}
        auswahl = set(self.hud_auswahl())
        for g in self.sammler.gruppen:
            eltern = self.speicher.append(None, [tr(g.name), "", "", "", "", g.kennung, False, None, False, 700])
            for s in g.sensoren:
                self.zeilen[s.kennung] = self.speicher.append(
                    eltern, [tr(s.name), "–", "", "", "", s.kennung, True, None, s.kennung in auswahl, 400])
        self.baum.expand_all()
        # lange Listen (je Thread) zunächst zuklappen
        it = self.filter.get_iter_first()
        while it is not None:
            if self.filter.get_value(it, 5) == "system:threads":
                self.baum.collapse_row(self.filter.get_path(it))
            it = self.filter.iter_next(it)

    def _sichtbar(self, modell, it, daten=None):
        text = self.suche.get_text().strip().lower() if hasattr(self, "suche") else ""
        if not text:
            return True
        if modell.get_value(it, 6):
            eltern = modell.iter_parent(it)
            return text in (modell.get_value(it, 0) or "").lower() or \
                (eltern is not None and text in (modell.get_value(eltern, 0) or "").lower())
        if text in (modell.get_value(it, 0) or "").lower():
            return True
        kind = modell.iter_children(it)
        while kind is not None:
            if text in (modell.get_value(kind, 0) or "").lower():
                return True
            kind = modell.iter_next(kind)
        return False

    def _hud_toggle(self, zelle, pfad):
        it = self.filter.convert_iter_to_child_iter(self.filter.get_iter(pfad))
        neu = not self.speicher.get_value(it, 8)
        self.speicher.set_value(it, 8, neu)
        auswahl = self.hud_auswahl()
        k = self.speicher.get_value(it, 5)
        if neu and k not in auswahl:
            auswahl.append(k)
        if not neu and k in auswahl:
            auswahl.remove(k)
        self.einstellungen["hud_auswahl"] = auswahl
        self.speichern()
        if self.hud:
            self.hud.neu_aufbauen()
        if self.ordnen and self.ordnen.get_visible():
            self.ordnen.fuellen()

    def _zeile_aktiviert(self, baum, pfad, spalte):
        it = self.filter.get_iter(pfad)
        if not self.filter.get_value(it, 6):
            return
        s = self.sammler.sensor(self.filter.get_value(it, 5))
        if s:
            self.diagramme.append(Diagrammfenster(self, s))
            self.verlaeufe_merken()

    def _baum_klick(self, baum, ereignis):
        if ereignis.button != 3:
            return False
        treffer = baum.get_path_at_pos(int(ereignis.x), int(ereignis.y))
        if not treffer:
            return False
        it = self.filter.get_iter(treffer[0])
        if not self.filter.get_value(it, 6):
            return False
        kennung = self.filter.get_value(it, 5)
        menue = Gtk.Menu()
        for text, f in (("Verlauf anzeigen", lambda *a: self._zeile_aktiviert(baum, treffer[0], None)),
                        ("Im HUD anzeigen / ausblenden", lambda *a: self._hud_toggle(None, treffer[0])),
                        ("Sensorkennung kopieren", lambda *a: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(kennung, -1))):
            e = Gtk.MenuItem(label=tr(text))
            e.connect("activate", f)
            menue.append(e)
        menue.show_all()
        menue.popup(None, None, None, None, ereignis.button, ereignis.time)
        return True

    # --- Seite Hardware
    def _seite_hardware(self):
        teiler = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.hw_speicher = Gtk.TreeStore(str, str, object)
        self.hw_baum = Gtk.TreeView(model=self.hw_speicher)
        self.hw_baum.set_headers_visible(False)
        spalte = Gtk.TreeViewColumn(tr("Gerät"))
        symbol = Gtk.CellRendererPixbuf()
        text = Gtk.CellRendererText()
        text.set_property("ellipsize", Pango.EllipsizeMode.END)
        spalte.pack_start(symbol, False)
        spalte.pack_start(text, True)
        spalte.add_attribute(symbol, "icon-name", 1)
        spalte.add_attribute(text, "text", 0)
        self.hw_baum.append_column(spalte)
        self.hw_baum.get_selection().connect("changed", self._hw_gewaehlt)
        links = Gtk.ScrolledWindow()
        links.set_size_request(340, -1)
        links.add(self.hw_baum)
        self.hw_werte = Gtk.ListStore(str, str)
        tabelle = Gtk.TreeView(model=self.hw_werte)
        for i, titel in enumerate(("Eigenschaft", "Wert")):
            zelle = Gtk.CellRendererText()
            zelle.set_property("editable", True)  # nur zum Markieren und Kopieren
            zelle.set_property("wrap-mode", Pango.WrapMode.WORD_CHAR)
            zelle.set_property("wrap-width", 260 if i == 0 else 520)
            s = Gtk.TreeViewColumn(tr(titel), zelle, text=i)
            s.set_resizable(True)
            tabelle.append_column(s)
        rechts = Gtk.ScrolledWindow()
        rechts.add(tabelle)
        teiler.pack1(links, False, False)
        teiler.pack2(rechts, True, False)
        if isinstance(self.einstellungen.get("hardware_teiler"), int):
            teiler.set_position(self.einstellungen["hardware_teiler"])
        teiler.connect("notify::position", lambda *a: self.speichern())
        self.hw_teiler = teiler
        self._hw_fuellen()
        return teiler

    def _hw_fuellen(self):
        self.hw_speicher.clear()

        def einfuegen(eltern, k):
            it = self.hw_speicher.append(eltern, [tr(k["titel"]), k.get("symbol") or "computer-symbolic", k])
            for c in k["kinder"]:
                einfuegen(it, c)
            return it
        erstes = None
        for k in self.inventar:
            it = einfuegen(None, k)
            erstes = erstes or it
        if erstes is not None:
            self.hw_baum.get_selection().select_iter(erstes)

    def _hw_gewaehlt(self, auswahl):
        modell, it = auswahl.get_selected()
        self.hw_werte.clear()
        if it is None:
            return
        k = modell.get_value(it, 2)
        for a, b in k["werte"]:
            self.hw_werte.append([tr(a), tr(str(b))])
        if not k["werte"] and k["kinder"]:
            for c in k["kinder"]:
                self.hw_werte.append([tr(c["titel"]), ""])

    # --- Ablauf
    def tick(self):
        self.sammler.lesen()
        self.statistik.erfassen(self.sammler.gruppen)
        for s in self.sammler.alle_sensoren():
            it = self.zeilen.get(s.kennung)
            if it is None:
                continue
            mi, ma, mw = self.statistik.werte(s.kennung)
            farbe = {"warn": FARBE_WARN, "krit": FARBE_KRIT}.get(s.zustand)
            self.speicher.set(it, [1, 2, 3, 4, 7], [s.anzeige(), s.anzeige(mi) if mi is not None else "",
                                                     s.anzeige(ma) if ma is not None else "",
                                                     s.anzeige(mw) if mw is not None else "", farbe])
        for s, wert, flaeche in self.kacheln:
            setze_text(wert, s.anzeige())
            flaeche.queue_draw()
        if self.protokoll:
            try:
                self.protokoll.schreiben()
            except (OSError, IOError) as fehler:
                self._meldung(tr("Protokoll angehalten: {}").format(fehler))
                self.protokoll_knopf.set_active(False)
        if self.hud:
            self.hud.aktualisieren()
            self._mangohud_datei()
        for d in list(self.diagramme):
            if d.get_visible():
                d.aktualisieren()
            else:
                self.diagramme.remove(d)
        laufzeit = hilfen.dauer(time.time() - self.statistik.start)
        setze_text(self.status, tr("{} Sensoren · Messabstand {} s · Werte seit {} · Protokoll: {}").format(
            sum(len(g.sensoren) for g in self.sammler.gruppen), hilfen.zahl(self.intervall, 1 if self.intervall < 1 else 0),
            laufzeit, tr("{} ({} Zeilen)").format(os.path.basename(self.protokoll.datei), self.protokoll.zeilen)
            if self.protokoll else tr("aus")))
        return True

    def hud_auswahl(self):
        a = self.einstellungen.get("hud_auswahl")
        if a is None:
            a = bericht.standard_hud_auswahl(self.sammler.gruppen)
            self.einstellungen["hud_auswahl"] = a
        return a

    # --- Einstellungen: alles, was man einstellt oder verschiebt, wird sofort (gebündelt) gespeichert. Beim
    # Abmelden oder Herunterfahren wird das Programm oft ohne „Fenster schließen“ beendet – dann wäre sonst
    # alles seit dem Start verloren.
    def einstellung_setzen(self, werte):
        for k, v in werte.items():
            if v is None:
                self.einstellungen.pop(k, None)
            else:
                self.einstellungen[k] = v
        self.speichern()

    def speichern(self):
        """Speichert eine halbe Sekunde nach der letzten Änderung (beim Ziehen eines Fensters nicht bei jedem Pixel)."""
        if self._speichern_id is None:
            self._speichern_id = GLib.timeout_add(500, self._verzoegert_speichern)

    def _verzoegert_speichern(self):
        self._speichern_id = None
        self.jetzt_speichern()
        return False

    def jetzt_speichern(self):
        if self._speichern_id is not None:
            GLib.source_remove(self._speichern_id)
            self._speichern_id = None
        self._spalten_merken()
        self._fenster_merken()
        einstellungen_speichern(self.einstellungen)

    def _fenster_merken(self):
        # erst beim (verzögerten) Speichern gelesen: Beim Maximieren kommt die neue Größe oft vor der Meldung
        # „maximiert“ – sonst würde die Bildschirmgröße als normale Fenstergröße gespeichert
        if self._beendet or getattr(self, "fenster", None) is None or self.fenster.is_maximized():
            return
        breite, hoehe = self.fenster.get_size()
        self.einstellungen["fenster"] = [breite, hoehe]
        if not ist_wayland():
            if self._pos_ziel and self.fenster.get_mapped():
                self._korrektur_messen()
            x, y = self.fenster.get_position()
            self.einstellungen["fenster_position"] = [x - self._pos_korrektur[0], y - self._pos_korrektur[1]]

    def _korrektur_messen(self):
        """Mit Kopfleiste (GTK zeichnet den Rahmen selbst) liefert get_position() je nach Fenstermanager einige
        Pixel mehr, als move() vor dem Anzeigen bekommen hat. Ohne Ausgleich wanderte das Fenster bei jedem Start
        ein Stück. Gemessen wird einmal, beim ersten Speichern nach dem Anzeigen."""
        ziel, self._pos_ziel = self._pos_ziel, None
        x, y = self.fenster.get_position()
        dx, dy = x - ziel[0], y - ziel[1]
        if abs(dx) <= 64 and abs(dy) <= 64:
            self._pos_korrektur = (dx, dy)

    def _fenster_veraendert(self, *a):
        self.speichern()
        return False

    def _fenster_zustand(self, fenster_, ereignis):
        maximiert = bool(ereignis.new_window_state & Gdk.WindowState.MAXIMIZED)
        if maximiert != self._maximiert:
            self._maximiert = maximiert
            self.einstellungen["fenster_maximiert"] = maximiert
            self.speichern()
        return False

    def _seite_merken(self):
        seite = self.stapel.get_visible_child_name()
        if seite and seite != self.einstellungen.get("seite"):
            self.einstellungen["seite"] = seite
            self.speichern()

    def _spalten_merken(self):
        baum = getattr(self, "baum", None)
        if baum is None:
            return
        breiten = [s.get_fixed_width() for s in baum.get_columns()[1:]]
        if any(b > 0 for b in breiten):
            self.einstellungen["spalten"] = breiten
        if getattr(self, "hw_teiler", None) is not None and self.hw_teiler.get_position() > 0:
            self.einstellungen["hardware_teiler"] = self.hw_teiler.get_position()

    def verlaeufe_merken(self):
        if self._beendet:
            return False
        self.einstellungen["verlauf_fenster"] = [d.zustand() for d in self.diagramme
                                                 if d.get_visible() and not d.geschlossen]
        self.speichern()
        return False

    def _verlaeufe_oeffnen(self, liste):
        for z in liste[:12]:
            s = self.sammler.sensor(z.get("kennung")) if isinstance(z, dict) else None
            if s:
                self.diagramme.append(Diagrammfenster(self, s, z))
        self.fenster.present()

    def _signale_abfangen(self):
        """Beim Herunterfahren schickt das System SIGTERM: Einstellungen noch speichern, dann sauber beenden."""
        if not hasattr(GLib, "unix_signal_add"):
            return
        import signal

        def ende(*a):
            self._beenden()
            return False
        for nummer in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            try:
                GLib.unix_signal_add(GLib.PRIORITY_HIGH, nummer, ende)
            except Exception:  # noqa – sehr alte PyGObject-Versionen
                pass

    def hauptfenster_zeigen(self):
        """Holt das (evtl. minimierte) Hauptfenster nach vorn. Unter GNOME/Wayland verweigert der Compositor
        present() ohne Aktivierungsmarke; dann wird das Fenster kurz neu angezeigt – das holt es zuverlässig zurück."""
        self.fenster.deiconify()
        self.fenster.present()

        def nachpruefen():
            if not self.fenster.is_active() and "Wayland" in type(Gdk.Display.get_default()).__name__:
                self.fenster.hide()
                self.fenster.show()
            return False
        GLib.timeout_add(400, nachpruefen)

    def hud_umschalten(self, an):
        if an and not self.hud:
            self.hud = ExternesHud(self) if hud_extern_noetig() else Hud(self)
            self.hud.show_all()
            self.hud.present()
            if os.environ.get("HARDWARE_MIRROR_DIAGNOSE"):
                GLib.timeout_add(2000, self._hud_diagnose)
        elif an and self.hud:
            self.hud.present()
        elif not an and self.hud:
            self.hud.destroy()
            self.hud = None
        if self.hud_knopf.get_active() != an:
            self.hud_knopf.set_active(an)
        if not self._beendet:
            self.einstellungen["hud_aktiv"] = an
            self.speichern()

    def _hud_diagnose(self):
        if self.hud and isinstance(self.hud, ExternesHud):
            print("HUD-Diagnose: eigener Prozess, sichtbar={} Zeilen={}".format(self.hud.sichtbar, self.hud.namen))
        elif self.hud:
            w = self.hud.get_window()
            print("HUD-Diagnose: Anzeige={} sichtbar={} Position={} Größe={} Monitore={} Layer-Shell={}".format(
                type(Gdk.Display.get_default()).__name__, bool(w and w.is_viewable()),
                self.hud.get_position(), self.hud.get_size(), monitore(self.hud.get_screen()), self.hud.layer_shell))
            sys.stdout.flush()
        return False

    def _mangohud_datei(self):
        laufzeit = os.environ.get("XDG_RUNTIME_DIR")
        if not laufzeit or not os.path.isdir(laufzeit):
            return
        ziel = os.path.join(laufzeit, "hardware-mirror-hud.txt")
        try:
            with open(ziel + ".tmp", "w", encoding="utf-8") as f:
                f.write(bericht.hud_zeile(self.sammler.gruppen, self.hud_auswahl()) + "\n")
            os.replace(ziel + ".tmp", ziel)
        except (OSError, IOError):
            pass

    def zeige_seite(self, name):
        self.stapel.set_visible_child_name(name)
        self.fenster.present()

    def statistik_zuruecksetzen(self):
        self.statistik.zuruecksetzen()
        self.tick()

    def neu_suchen(self):
        self.sammler.entdecken()
        self.statistik.zuruecksetzen()
        self._baum_fuellen()
        self._kacheln_bauen()
        self.tick()

    def _protokoll_umschalten(self, knopf):
        if knopf.get_active() and not self.protokoll:
            dialog = Gtk.FileChooserDialog(title=tr("Protokoll speichern unter"), parent=self.fenster,
                                           action=Gtk.FileChooserAction.SAVE)
            dialog.add_buttons(tr("Abbrechen"), Gtk.ResponseType.CANCEL, tr("Aufzeichnen"), Gtk.ResponseType.OK)
            dialog.set_do_overwrite_confirmation(True)
            dialog.set_current_name(time.strftime("hardware-mirror-%Y-%m-%d-%H%M.csv"))
            dialog.set_current_folder(os.path.expanduser("~"))
            antwort = dialog.run()
            datei = dialog.get_filename()
            dialog.destroy()
            if antwort != Gtk.ResponseType.OK or not datei:
                knopf.set_active(False)
                return
            try:
                self.protokoll = bericht.Protokoll(datei, self.sammler.gruppen)
            except (OSError, IOError) as fehler:
                self._meldung(tr("Protokoll konnte nicht angelegt werden: {}").format(fehler))
                knopf.set_active(False)
        elif not knopf.get_active() and self.protokoll:
            self.protokoll.schliessen()
            self._meldung(tr("Protokoll gespeichert: {} ({} Zeilen).\nDie Datei öffnet sich direkt in LibreOffice Calc "
                             "oder Excel (Trennzeichen Semikolon).").format(self.protokoll.datei, self.protokoll.zeilen))
            self.protokoll = None

    def bericht_speichern(self):
        dialog = Gtk.FileChooserDialog(title=tr("Bericht speichern"), parent=self.fenster, action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons(tr("Abbrechen"), Gtk.ResponseType.CANCEL, tr("Speichern"), Gtk.ResponseType.OK)
        dialog.set_do_overwrite_confirmation(True)
        dialog.set_current_folder(os.path.expanduser("~"))
        dialog.set_current_name(time.strftime("hardware-mirror-bericht-%Y-%m-%d.html"))
        for name, muster in (("HTML-Seite (*.html)", "*.html"), ("Text (*.txt)", "*.txt"), ("JSON (*.json)", "*.json")):
            f = Gtk.FileFilter()
            f.set_name(tr(name))
            f.add_pattern(muster)
            dialog.add_filter(f)
        antwort = dialog.run()
        datei = dialog.get_filename()
        filter_name = dialog.get_filter().get_name() if dialog.get_filter() else ""
        dialog.destroy()
        if antwort != Gtk.ResponseType.OK or not datei:
            return
        if not os.path.splitext(datei)[1]:
            datei += ".txt" if "Text" in filter_name else (".json" if "JSON" in filter_name else ".html")
        endung = os.path.splitext(datei)[1].lower()
        f = {".txt": bericht.text, ".json": bericht.json_bericht}.get(endung, bericht.html_bericht)
        try:
            with open(datei, "w", encoding="utf-8") as d:
                d.write(f(self.inventar, self.sammler.gruppen, self.statistik, self.sammler.hinweise))
            self._meldung(tr("Bericht gespeichert: ") + datei)
        except (OSError, IOError) as fehler:
            self._meldung(tr("Bericht konnte nicht gespeichert werden: {}").format(fehler))

    def root_laden(self):
        if not hilfen.programm_vorhanden("pkexec"):
            self._meldung(tr("Das Programm pkexec fehlt (Paket policykit-1 bzw. pkexec). Alternativ im Terminal: "
                             "sudo hardware-mirror --bericht"))
            return
        start = os.path.realpath(sys.argv[0])
        befehl = ["pkexec", sys.executable, "-B", start, "--root-daten"]
        setze_text(self.status, tr("Warte auf die Passwortabfrage …"))

        def arbeiten():
            try:
                p = subprocess.Popen(befehl, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                out, err = p.communicate(timeout=180)
                daten = json.loads(out) if p.returncode == 0 else None
                fehler = None if daten else (err.strip() or tr("abgebrochen"))
            except Exception as e:  # noqa
                daten, fehler = None, str(e)
            GLib.idle_add(self._root_fertig, daten, fehler)
        t = threading.Thread(target=arbeiten)
        t.daemon = True
        t.start()

    def _root_fertig(self, daten, fehler):
        if not daten:
            self._meldung(tr("Keine Administrator-Daten erhalten ({}).").format(fehler))
            return False
        self.root_daten = daten
        self.inventar = inventar.sammeln(daten)
        self._hw_fuellen()
        self._zusammenfassung_fuellen()
        self._meldung(tr("Administrator-Daten geladen: RAM-Module{}.").format(
            tr(" und SMART-Zustand der Laufwerke") if daten.get("smart") else
            tr(" (SMART-Zustand nur mit installiertem Paket smartmontools)")))
        return False

    def _meldung(self, text):
        d = Gtk.MessageDialog(transient_for=self.fenster, modal=True, message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.OK, text=text)
        d.run()
        d.destroy()

    def ueber(self):
        if getattr(self, "info", None) and self.info.get_visible():
            self.info.present()
        else:
            self.info = fenster.InfoFenster(self.fenster)
        return self.info

    def _beenden(self, *a):
        if self._beendet:
            return False
        if self.protokoll:
            self.protokoll.schliessen()
        self.jetzt_speichern()
        self._beendet = True      # ab hier ändern schließende Fenster (HUD, Verläufe) die Einstellungen nicht mehr
        Gtk.main_quit()
        return False

    # --- Bildschirmfoto für Dokumentation und Tests (nur X11/Xvfb)
    def bildschirmfoto(self, datei, seite):
        def ausloesen():
            if seite == "hud":
                self.hud_umschalten(True)
            elif seite == "info":
                self.ueber()
            elif seite.startswith("diagramm:"):
                s = self.sammler.sensor(seite.split(":", 1)[1])
                if s:
                    self.diagramme.append(Diagrammfenster(self, s))
            else:
                self.zeige_seite(seite)
            GLib.timeout_add(1500, aufnehmen)
            return False

        def aufnehmen():
            ziel = self.fenster
            if seite == "hud" and self.hud:
                ziel = self.hud
            elif seite == "info" and getattr(self, "info", None):
                ziel = self.info
            elif seite.startswith("diagramm:") and self.diagramme:
                ziel = self.diagramme[-1]
            try:
                fenster_foto(ziel, datei)
                print("Bildschirmfoto: " + datei)
            except Exception as fehler:  # noqa
                print("Bildschirmfoto fehlgeschlagen: {}".format(fehler))
            Gtk.main_quit()
            return False
        warten = float(os.environ.get("HARDWARE_MIRROR_FOTO_WARTEN", max(3, 4 * self.intervall)))
        GLib.timeout_add(int(warten * 1000), ausloesen)


class Selbsttest(object):
    """Bedient die Oberfläche wie ein Mensch und prüft das Ergebnis (für automatische Tests).

    Aufruf: hardware-mirror --selbsttest [--selbsttest-fotos ORDNER]
    """

    def __init__(self, app, fotos=None):
        self.app = app
        self.fotos = fotos
        self.ergebnisse = []
        self.schritte = [self.kopfzeile, self.dateidialog, self.info_ueber_menue, self.info_zweimal, self.hud_an,
                         self.hud_ordnen, self.hud_knopf, self.einstellungen_merken, self.hud_doppelklick] + \
            [lambda n=n: self.schema(n) for n in aussehen.SCHEMATA] + [self.diagramm, self.schema_zurueck,
                                                                        self.sprache_en, self.sprache_en_pruefen,
                                                                        self.sprache_en_fenster, self.sprache_de, self.ende]
        GLib.timeout_add(3000, self.weiter)

    def pruefe(self, name, bedingung, info=""):
        self.ergebnisse.append(bool(bedingung))
        print("SELBSTTEST {}: {}{}".format("BESTANDEN" if bedingung else "FEHLER", name,
                                           " ({})".format(info) if info else ""))
        sys.stdout.flush()

    def weiter(self):
        if not self.schritte:
            return False
        schritt = self.schritte.pop(0)
        self.pause = 2500
        try:
            schritt()
        except Exception as fehler:  # noqa
            import traceback
            traceback.print_exc()
            self.pruefe("Schritt {}".format(getattr(schritt, "__name__", "?")), False, repr(fehler))
        GLib.timeout_add(self.pause, self.weiter)
        return False

    def foto(self, fenster_, name):
        """Foto eines Fensters – zeitversetzt, damit das Fenster sicher fertig gezeichnet ist
        (ein Foto eines noch nicht gezeichneten Fensters lässt die alte cairo-Version von Ubuntu 16.04 abstürzen)."""
        if not self.fotos:
            return

        def aufnehmen():
            try:
                if fenster_.get_window() is None or not fenster_.get_visible():
                    return False
                fenster_foto(fenster_, os.path.join(self.fotos, name + ".png"))
            except Exception as fehler:  # noqa
                print("Foto {} fehlgeschlagen: {}".format(name, fehler))
            return False
        GLib.timeout_add(500, aufnehmen)

    def kopfzeile(self):
        a = self.app
        self.pruefe("Kopfzeile zeigt Version", VERSION in (a.kopf_name.get_text() or "") and
                    VERSION in (a.fenster.get_title() or ""), a.kopf_name.get_text())
        kb = a.kopf.get_allocation().width
        abgeschnitten = []
        for k in a.kopf.get_children() + [a.umschalter]:
            al = k.get_allocation()
            if k.get_visible() and (al.width < k.get_preferred_width()[0] or al.x + al.width > kb + 1):
                abgeschnitten.append(type(k).__name__)
        self.pruefe("Kopfleiste vollständig sichtbar (Fensterbreite {} px)".format(a.fenster.get_size()[0]),
                    not abgeschnitten and a.fenster.get_size()[0] >= a.kopf.get_preferred_width()[1],
                    ", ".join(abgeschnitten))
        self.pruefe("HUD-Knopf und Menü haben Platz", a.hud_knopf.get_allocation().width >= a.hud_knopf.get_preferred_width()[0]
                    and a.hud_knopf.get_mapped())
        self.pruefe("Kopfzeile verlinkt FrankG65", a.autor_link.get_uri() == "https://github.com/FrankG65"
                    and a.autor_link.get_label() == "FrankG65")

    def _menue_eintrag(self, text):
        for e in self.app.menue.get_children():
            if isinstance(e, Gtk.MenuItem) and e.get_label() == text:
                return e
        return None

    def info_ueber_menue(self):
        e = self._menue_eintrag(tr("Über Hardware-Mirror"))
        self.pruefe("Menüeintrag „Über Hardware-Mirror“ vorhanden", e is not None)
        e.activate()
        GLib.timeout_add(700, self._info_pruefen)

    def _info_pruefen(self):
        info = getattr(self.app, "info", None)
        self.pruefe("Info-Fenster geöffnet, Programm läuft weiter", info is not None and info.get_visible()
                    and self.app.fenster.get_visible())
        if info:
            self.foto(info, "info")
            GLib.timeout_add(900, self._info_schliessen, info)
        return False

    def _info_schliessen(self, info):
        if True:
            knoepfe = [k for k in _alle_kinder(info) if isinstance(k, Gtk.Button) and k.get_label() == "Schließen"]
            knoepfe[0].clicked()
            GLib.timeout_add(500, lambda: (self.pruefe("Info-Fenster mit „Schließen“ beendet, Hauptfenster offen",
                                                       not info.get_visible() and self.app.fenster.get_visible()), False)[1])
        return False

    def dateidialog(self):
        """Wie „Protokoll“ bzw. „Bericht speichern“: Dateidialog öffnen (Zeichenfehler prüft das Testskript)."""
        d = Gtk.FileChooserDialog(title=tr("Protokoll speichern unter"), parent=self.app.fenster,
                                  action=Gtk.FileChooserAction.SAVE)
        d.add_buttons(tr("Abbrechen"), Gtk.ResponseType.CANCEL, tr("Aufzeichnen"), Gtk.ResponseType.OK)
        d.show_all()
        self.foto(d, "dateidialog")

        def zu():
            self.pruefe("Dateidialog für Protokoll/Bericht öffnet und schließt", d.get_visible())
            d.destroy()
            return False
        GLib.timeout_add(1500, zu)

    def info_zweimal(self):
        a = self.app.ueber()
        b = self.app.ueber()
        self.pruefe("Info zweimal aufrufen öffnet nur ein Fenster", a is b)
        a.destroy()

    def warte(self, bedingung, dann, zeit=6000):
        """Wartet höchstens zeit ms, bis bedingung() wahr ist (das HUD kann ein eigener Prozess sein)."""
        start = time.time()

        def pruefen():
            if bedingung() or (time.time() - start) * 1000 > zeit:
                dann()
                return False
            return True
        GLib.timeout_add(150, pruefen)

    def hud_an(self):
        self.pause = 6500
        self.app.hud_knopf.set_active(True)
        self.warte(lambda: self.app.hud is not None and self.app.hud.ist_sichtbar(),
                   lambda: self.pruefe("HUD sichtbar{}".format(" (eigener XWayland-Prozess)" if isinstance(
                       self.app.hud, ExternesHud) else ""), self.app.hud is not None and self.app.hud.ist_sichtbar()))

    def hud_kontrast(self):
        """Der HUD-Hintergrund muss in jedem Farbschema dunkel sein (helle Schrift)."""
        h = self.app.hud
        if not isinstance(h, Hud):
            return
        if h.transparent:
            hell = sum(aussehen.hud_farbe(self.app.farbschema)[:3]) / 3.0
        else:
            f = h.get_style_context().get_property("background-color", Gtk.StateFlags.NORMAL)
            hell = (f.red + f.green + f.blue) / 3.0
        self.pruefe("HUD-Hintergrund dunkel im Farbschema „{}“".format(self.app.farbschema), hell < 0.35,
                    "Helligkeit {:.2f}".format(hell))

    def hud_foto(self, name):
        if not self.fotos or not self.app.hud:
            return
        if isinstance(self.app.hud, ExternesHud):
            self.app.hud.foto(os.path.join(self.fotos, name + ".png"))
        else:
            self.foto(self.app.hud, name)

    def hud_ordnen(self):
        self.pause = 8000
        a = self.app
        vorher = list(a.hud_auswahl())
        d = a.hud_ordnen()
        self.pruefe("Fenster „HUD-Werte anordnen“ zeigt alle HUD-Werte", d.reihenfolge() == vorher,
                    "{} Werte".format(len(vorher)))
        if len(vorher) < 2:
            GLib.timeout_add(1000, lambda: (d.destroy(), False)[1])
            return
        nach = dict((s.kennung, s) for s in a.sammler.alle_sensoren())
        d.verschieben(1, index=0)
        nachher = a.hud_auswahl()
        self.pruefe("Ersten Wert nach unten verschieben ändert die Reihenfolge",
                    nachher[0] == vorher[1] and nachher[1] == vorher[0])
        soll = tr(bericht.hud_name(nach[nachher[0]]))
        self.foto(d, "hud-ordnen")

        def schritt2():
            erste = (a.hud.zeilennamen() or [""])[0] if a.hud else ""
            self.pruefe("HUD zeigt die neue Reihenfolge", erste == soll, erste)
            self.hud_foto("hud-neu-geordnet")
            d.verschieben(-1, index=1)
            self.pruefe("Zurückschieben stellt die alte Reihenfolge her", a.hud_auswahl() == vorher)
            d.entfernen(index=len(vorher) - 1)
            self.warte(lambda: a.hud is not None and len(a.hud.zeilennamen()) == len(vorher) - 1, schritt3, 3000)

        def schritt3():
            self.pruefe("Wert entfernen", a.hud_auswahl() == vorher[:-1] and len(a.hud.zeilennamen()) == len(vorher) - 1)
            a.hud_reihenfolge_setzen(vorher)
            GLib.timeout_add(600, lambda: (d.destroy(), False)[1])
        self.warte(lambda: a.hud is not None and (a.hud.zeilennamen() or [""])[0] == soll, schritt2, 3000)

    def hud_doppelklick(self):
        self.pause = 7000
        a = self.app
        a.fenster.iconify()

        def klicken():
            a.hud.doppelklick()     # wie ein Doppelklick mit der Maus (bei eigenem HUD-Prozess dort ausgelöst)
            GLib.timeout_add(2500, pruefen)
            return False

        def pruefen():
            w = a.fenster.get_window()
            zustand = w.get_state() if w else 0
            sichtbar = bool(w and w.is_viewable()) and not (zustand & Gdk.WindowState.ICONIFIED)
            self.pruefe("Doppelklick aufs HUD holt das minimierte Hauptfenster zurück", sichtbar and
                        (a.fenster.is_active() or "Wayland" not in type(Gdk.Display.get_default()).__name__),
                        "aktiv={}".format(a.fenster.is_active()))
            return False
        GLib.timeout_add(1500, klicken)

    def hud_knopf(self):
        self.pause = 6500
        k = self.app.hud_knopf
        k.clicked()
        aus = self.app.hud is None
        k.clicked()
        self.pruefe("HUD-Knopf schaltet aus und wieder an", aus and self.app.hud is not None)

    def einstellungen_merken(self):
        """Was man einstellt oder verschiebt, steht ohne Beenden in der Einstellungsdatei – auch das, was das HUD
        im eigenen Prozess ändert, und das Hauptprogramm überschreibt es beim Speichern nicht wieder."""
        self.pause = 5000
        app = self.app
        vorher = einstellungen_laden()
        schrift = float(app.einstellungen.get("hud_schrift", 1.0))
        app.hud.test_aendern(0.2, 30, 20)
        app.stapel.set_visible_child_name("hardware")
        app.fenster.resize(1250, 820)

        def pruefen():
            app.jetzt_speichern()          # wie jede spätere Änderung im Hauptprogramm
            datei = einstellungen_laden()
            self.pruefe("HUD-Schriftgröße wird sofort gespeichert", abs(float(datei.get("hud_schrift", 0)) -
                                                                       (schrift + 0.2)) < 0.01,
                        "{} → {}".format(schrift, datei.get("hud_schrift")))
            self.pruefe("HUD-Position wird gespeichert und vom Hauptprogramm nicht überschrieben",
                        datei.get("hud_position") and datei.get("hud_position") != vorher.get("hud_position"),
                        "{} → {}".format(vorher.get("hud_position"), datei.get("hud_position")))
            self.pruefe("Zuletzt gezeigte Seite wird gespeichert", datei.get("seite") == "hardware")
            self.pruefe("Fenstergröße wird ohne Beenden gespeichert", datei.get("fenster") == list(app.fenster.get_size())
                        and datei.get("fenster") != vorher.get("fenster"),
                        "{} → {}".format(vorher.get("fenster"), datei.get("fenster")))
            app.hud.test_aendern(-0.2, 0, 0)
            app.stapel.set_visible_child_name("uebersicht")
            return False
        GLib.timeout_add(3000, pruefen)

    def diagramm(self):
        s = next(iter(self.app.sammler.alle_sensoren()))
        self.app.diagramme.append(Diagrammfenster(self.app, s))
        self.pruefe("Verlaufsfenster öffnet", self.app.diagramme[-1].get_visible())

    def schema(self, name):
        self.app.farbschema_setzen(name)
        erwartet = 0 if name == "system" else 2
        self.hud_kontrast()
        self.pruefe("Farbschema „{}“ angewendet".format(aussehen.SCHEMATA[name]["titel"]),
                    self.app.farbschema == name and aussehen.anzahl_provider() >= erwartet,
                    "{} CSS-Teile geladen".format(aussehen.anzahl_provider()))
        self.foto(self.app.fenster, "schema-" + name)

    def sichtbare_texte(self):
        """Alle Texte, die gerade in den Fenstern stehen (Beschriftungen, Knöpfe, Menüs, Tabellen)."""
        texte = []
        for w in Gtk.Window.list_toplevels():
            if not w.get_visible():
                continue
            texte.append(w.get_title() or "")
            for k in _alle_kinder(w):
                if isinstance(k, Gtk.Label):
                    texte.append(k.get_text())
                elif isinstance(k, Gtk.Button) and k.get_label():
                    texte.append(k.get_label())
                elif isinstance(k, Gtk.TreeView):
                    for spalte in k.get_columns():
                        texte.append(spalte.get_title() or "")
        for e in _alle_kinder(self.app.menue) + [m for e in self.app.menue.get_children()
                                                 if isinstance(e, Gtk.MenuItem) and e.get_submenu()
                                                 for m in e.get_submenu().get_children()]:
            if isinstance(e, Gtk.MenuItem) and e.get_label():
                texte.append(e.get_label())

        def zeilen(modell, spalten, it=None):
            kind = modell.iter_children(it)
            while kind is not None:
                for sp in spalten:
                    texte.append(modell.get_value(kind, sp))
                zeilen(modell, spalten, kind)
                kind = modell.iter_next(kind)
        zeilen(self.app.speicher, [0])
        zeilen(self.app.hw_speicher, [0])
        it = self.app.hw_speicher.get_iter_first()
        auswahl = self.app.hw_baum.get_selection()
        while it is not None:   # alle Bereiche nacheinander anzeigen und die Tabelle lesen
            auswahl.select_iter(it)
            for zeile in self.app.hw_werte:
                texte.extend([zeile[0], zeile[1]])
            it = self.app.hw_speicher.iter_next(it)
        if self.app.hud is not None:
            texte.extend(self.app.hud.zeilennamen())
        return [t for t in texte if t]

    def sprache_en(self):
        self.pause = 6500
        self.vorher_messungen = sum(e["anzahl"] for e in self.app.statistik.daten.values())
        self.vorher_start = self.app.statistik.start
        self.vorher_fenster = self.app.fenster
        self.vorher_pos = self.app.fenster.get_position()
        self.vorher_groesse = self.app.fenster.get_size()
        self.app.sprach_knopf.clicked()

    def sprache_en_pruefen(self):
        a = self.app
        titel = [a.stapel.child_get_property(k, "title") for k in a.stapel.get_children()]
        self.pruefe("Umschalten auf Englisch: Seiten heißen Overview, Sensors, Hardware",
                    titel == ["Overview", "Sensors", "Hardware"], ", ".join(titel))
        self.pruefe("Sprachknopf zeigt jetzt „Deutsch“", a.sprach_knopf.get_label() == "Deutsch")
        self.pruefe("Fenster bleibt beim Sprachwechsel an seiner Stelle (gleiches Fenster, gleiche Position und Größe)",
                    a.fenster is self.vorher_fenster and a.fenster.get_position() == self.vorher_pos
                    and a.fenster.get_size() == self.vorher_groesse,
                    "{} → {}".format(self.vorher_pos, a.fenster.get_position()))
        self.pruefe("Min/Max-Werte bleiben beim Sprachwechsel erhalten", a.statistik.start == self.vorher_start and
                    sum(e["anzahl"] for e in a.statistik.daten.values()) >= self.vorher_messungen)
        self.warte(lambda: a.hud is not None and a.hud.ist_sichtbar(),
                   lambda: self.pruefe("HUD bleibt beim Sprachwechsel offen", a.hud is not None and a.hud.ist_sichtbar()))
        reste = sprache.deutsche_reste(self.sichtbare_texte())
        self.pruefe("Keine deutschen Texte in der englischen Oberfläche", not reste, "; ".join(sorted(set(reste))[:8]))
        self.foto(a.fenster, "englisch")
        GLib.timeout_add(2000, lambda: (self.hud_foto("hud-englisch"), False)[1])

    def sprache_en_fenster(self):
        a = self.app
        info = a.ueber()
        d = a.hud_ordnen()
        diag = Diagrammfenster(a, next(iter(a.sammler.alle_sensoren())))
        a.diagramme.append(diag)

        def pruefen():
            reste = sprache.deutsche_reste(self.sichtbare_texte())
            self.pruefe("Info, Anordnen und Verlauf auf Englisch", info.get_title() == "About Hardware-Mirror" and
                        d.get_title() == "Arrange HUD values" and not reste, "; ".join(sorted(set(reste))[:8]))
            self.foto(info, "info-englisch")
            GLib.timeout_add(900, lambda: ([w.destroy() for w in (info, d, diag)], False)[1])
            return False
        GLib.timeout_add(800, pruefen)

    def sprache_de(self):
        self.app.sprache_wechseln("de")
        titel = [self.app.stapel.child_get_property(k, "title") for k in self.app.stapel.get_children()]
        self.pruefe("Zurück auf Deutsch: Seiten heißen wieder Übersicht, Sensoren, Hardware",
                    titel == ["Übersicht", "Sensoren", "Hardware"] and self.app.sprach_knopf.get_label() == "English")

    def schema_zurueck(self):
        self.app.farbschema_setzen(aussehen.STANDARD)
        if self.app.diagramme:
            self.foto(self.app.diagramme[-1], "diagramm")
        self.hud_foto("hud")

    def ende(self):
        self.pruefe("Keine unerwarteten Programmfehler während des Tests", FEHLERZAHL[0] == 0,
                    "{} Fehler".format(FEHLERZAHL[0]) if FEHLERZAHL[0] else "")
        ok = sum(1 for e in self.ergebnisse if e)
        print("SELBSTTEST ENDE: {} von {} bestanden".format(ok, len(self.ergebnisse)))
        sys.stdout.flush()
        self.app.selbsttest_ok = ok == len(self.ergebnisse)
        Gtk.main_quit()


def fenster_foto(fenster_, datei):
    """Bildschirmfoto eines Fensters: Ausschnitt des Wurzelfensters statt des Fensters selbst
    (direktes Abgreifen löst bei cairo 1.14/1.16 eine Assertion aus)."""
    gw = fenster_.get_window()
    x, y = gw.get_origin()[1:3]
    b, h = gw.get_width(), gw.get_height()
    wurzel = Gdk.get_default_root_window()
    x, y = max(0, x), max(0, y)
    b = min(b, wurzel.get_width() - x)
    h = min(h, wurzel.get_height() - y)
    if b <= 0 or h <= 0:
        return
    pb = Gdk.pixbuf_get_from_window(wurzel, x, y, b, h)
    if pb is None or _ganz_schwarz(pb):
        # XWayland (GNOME/KDE unter Wayland) liefert für das Wurzelfenster nur Schwarz – dort das Fenster selbst
        pb = Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height())
    pb.savev(datei, "png", [], [])


def _ganz_schwarz(pb):
    daten = pb.get_pixels()
    schritt = max(1, len(daten) // 997)
    return not any(daten[i] for i in range(0, len(daten), schritt))


def _alle_kinder(w):
    erg = [w]
    if isinstance(w, Gtk.Container):
        for k in w.get_children():
            erg.extend(_alle_kinder(k))
    return erg


FEHLERZAHL = [0]


def fehler_protokollieren():
    """Unerwartete Fehler und Abstürze nach ~/.cache/hardware-mirror/ schreiben (für die Fehlersuche)."""
    import faulthandler
    import traceback
    basis = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache"),
                         "hardware-mirror")
    try:
        os.makedirs(basis, exist_ok=True)
        absturz = open(os.path.join(basis, "absturz.log"), "a")
        faulthandler.enable(absturz)
    except (OSError, IOError):
        return

    def haken(typ, wert, tb):
        FEHLERZAHL[0] += 1
        text = "".join(traceback.format_exception(typ, wert, tb))
        sys.stderr.write(text)
        try:
            with open(os.path.join(basis, "fehler.log"), "a", encoding="utf-8") as f:
                f.write("{} – {} {}\n{}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), NAME, VERSION, text))
        except (OSError, IOError):
            pass
    sys.excepthook = haken


def starten(args):
    if not Gtk.init_check(sys.argv)[0]:
        sys.stderr.write("Keine grafische Sitzung gefunden. Ohne Oberfläche: hardware-mirror --bericht oder "
                         "hardware-mirror --sensoren\n")
        return 2
    GLib.set_prgname("hardware-mirror")
    GLib.set_application_name(NAME)
    fehler_protokollieren()
    app = Anwendung(args)
    if getattr(args, "bildschirmfoto", None):
        app.bildschirmfoto(args.bildschirmfoto, args.seite)
    if getattr(args, "selbsttest", False):
        app.selbsttest_ok = False
        Selbsttest(app, getattr(args, "selbsttest_fotos", None))
    Gtk.main()
    if getattr(args, "selbsttest", False):
        return 0 if app.selbsttest_ok else 1
    return 0
