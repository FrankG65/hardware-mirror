# -*- coding: utf-8 -*-
"""Zusätzliche Fenster: Info über das Programm und Reihenfolge der HUD-Werte."""
import html

from gi.repository import GLib, Gtk, Pango

from . import NAME, PROJEKTSEITE, VERSION, bericht
from .sprache import tr

AUTOR_SEITE = "https://github.com/FrankG65"

INFO_TEXT = [
    ("Wozu dient Hardware-Mirror?",
     "Hardware-Mirror zeigt auf einen Blick, was in einem Linux-Rechner steckt und wie es ihm geht: alle Temperaturen, "
     "Spannungen, Lüfter, Takte, Leistungs- und Auslastungswerte mit Minimum, Maximum und Durchschnitt, dazu ein "
     "vollständiges Hardware-Inventar. Ein Bericht lässt sich in Foren zeigen, ein Protokoll zeichnet Werte für die "
     "Fehlersuche auf, und das HUD hält die wichtigsten Werte über allen Fenstern im Blick."),
    ("Wie ist es entstanden?",
     "Am Anfang stand eine Recherche: Welche PC-Werkzeuge vermissen Nutzer in Foren weltweit am meisten? Unter den "
     "Top 200 landete ein „HWiNFO für Linux“ auf Rang 13. Umsteiger von Windows finden unter Linux viele Einzelwerkzeuge "
     "(lm-sensors, Psensor, nvtop, btop), aber kein Programm, das alles in einer Tabelle bündelt. Vorhandene neue "
     "Ansätze brauchen aktuelle Systeme; ältere, noch weit verbreitete Versionen gehen leer aus. Hardware-Mirror schließt "
     "diese Lücke: auf Deutsch, ohne Kompilieren, lauffähig ab Ubuntu 16.04 und Debian 10. Entwickelt 2026 von FrankG65 "
     "mit Unterstützung der KI Claude."),
    ("Grundsätze",
     "Hardware-Mirror liest nur – es verändert nichts am System, lädt keine Treiber und sendet keine Daten ins Internet. "
     "Berichte enthalten keine Seriennummern, MAC-Adressen, Rechner- oder Benutzernamen. Administratorrechte werden nur "
     "auf Wunsch und nur einmalig für RAM-Module und SMART-Werte angefragt."),
    ("Woher kommen die Werte?",
     "Direkt vom Linux-Kernel (/sys und /proc): hwmon-Sensortreiber, thermische Zonen, cpufreq, amdgpu, Intel-Grafik, "
     "power_supply, EDID der Monitore; NVIDIA-Werte über nvidia-smi. Welche Sensoren erscheinen, hängt deshalb von den "
     "geladenen Treibern ab."),
]


def zeichne_logo(cr, groesse):
    """Programmsymbol mit cairo zeichnen (ohne Bilddatei – funktioniert auf jedem System)."""
    s = groesse / 128.0
    cr.scale(s, s)

    def rund(x, y, b, h, r):
        cr.new_sub_path()
        cr.arc(x + b - r, y + r, r, -1.5708, 0)
        cr.arc(x + b - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.14159)
        cr.arc(x + r, y + r, r, 3.14159, 4.71239)
        cr.close_path()
    rund(8, 8, 112, 112, 24)
    cr.set_source_rgb(0.18, 0.44, 0.47)
    cr.fill()
    cr.set_source_rgb(0.86, 0.92, 0.91)
    cr.set_line_width(5)
    for p in (44, 64, 84):
        for a, b, c, d in ((p, 22, p, 32), (p, 96, p, 106), (22, p, 32, p), (96, p, 106, p)):
            cr.move_to(a, b)
            cr.line_to(c, d)
            cr.stroke()
    rund(32, 32, 64, 64, 10)
    cr.set_source_rgb(0.08, 0.10, 0.12)
    cr.fill_preserve()
    cr.set_source_rgb(0.86, 0.92, 0.91)
    cr.set_line_width(4)
    cr.stroke()
    cr.set_source_rgb(0.95, 0.72, 0.30)
    cr.set_line_width(5)
    punkte = [(38, 70), (50, 70), (56, 52), (64, 84), (72, 60), (78, 70), (90, 70)]
    cr.move_to(*punkte[0])
    for p in punkte[1:]:
        cr.line_to(*p)
    cr.stroke()


class InfoFenster(Gtk.Window):
    """Eigenes, nicht-modales Fenster statt Gtk.AboutDialog."""

    def __init__(self, eltern):
        Gtk.Window.__init__(self, title=tr("Über ") + NAME)
        self.set_transient_for(eltern)
        self.set_default_size(620, 560)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        aussen.set_border_width(18)
        kopf = Gtk.Box(spacing=16)
        logo = Gtk.DrawingArea()
        logo.set_size_request(72, 72)
        logo.connect("draw", lambda w, cr: zeichne_logo(cr, 72) or False)
        kopf.pack_start(logo, False, False, 0)
        titel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t = Gtk.Label()
        t.set_markup('<span size="xx-large" weight="bold">{}</span>'.format(NAME))
        t.set_xalign(0)
        titel.pack_start(t, False, False, 0)
        v = Gtk.Label()
        v.set_markup(tr('Version {} · Hardware-Übersicht und Sensormonitor für Linux').format(VERSION))
        v.set_xalign(0)
        titel.pack_start(v, False, False, 0)
        links = Gtk.Box(spacing=4)
        links.pack_start(Gtk.LinkButton.new_with_label(AUTOR_SEITE, "FrankG65"), False, False, 0)
        links.pack_start(Gtk.LinkButton.new_with_label(PROJEKTSEITE, tr("Projektseite")), False, False, 0)
        titel.pack_start(links, False, False, 0)
        kopf.pack_start(titel, True, True, 0)
        aussen.pack_start(kopf, False, False, 0)
        inhalt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        inhalt.set_border_width(4)
        for ueberschrift, text in INFO_TEXT:
            u = Gtk.Label()
            u.set_markup("<b>{}</b>".format(html.escape(tr(ueberschrift))))
            u.set_xalign(0)
            inhalt.pack_start(u, False, False, 0)
            l = Gtk.Label(label=tr(text))
            l.set_xalign(0)
            l.set_line_wrap(True)
            l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            l.set_max_width_chars(80)
            l.set_selectable(True)
            inhalt.pack_start(l, False, False, 0)
        lizenz = Gtk.Label()
        lizenz.set_markup('<small>{}</small>'.format(tr('Freie Software unter der MIT-Lizenz · © 2026 FrankG65')))
        lizenz.set_xalign(0)
        inhalt.pack_start(lizenz, False, False, 4)
        rollen = Gtk.ScrolledWindow()
        rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        rollen.add(inhalt)
        aussen.pack_start(rollen, True, True, 0)
        knopf = Gtk.Button(label=tr("Schließen"))
        knopf.connect("clicked", lambda *a: self.destroy())
        unten = Gtk.Box()
        unten.pack_end(knopf, False, False, 0)
        aussen.pack_start(unten, False, False, 0)
        self.add(aussen)
        self.show_all()


class HudOrdnen(Gtk.Window):
    """Reihenfolge der HUD-Werte ändern: Ziehen mit der Maus oder Knöpfe ▲ ▼, Entfernen."""

    def __init__(self, app):
        Gtk.Window.__init__(self, title=tr("HUD-Werte anordnen"))
        self.app = app
        self.set_transient_for(app.fenster)
        self.set_default_size(460, 420)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(12)
        hinweis = Gtk.Label(label=tr("Zeilen mit der Maus an die gewünschte Stelle ziehen oder mit ▲ ▼ verschieben. "
                                     "Weitere Werte wählst du auf der Seite „Sensoren“ in der Spalte „HUD“."))
        hinweis.set_line_wrap(True)
        hinweis.set_xalign(0)
        box.pack_start(hinweis, False, False, 0)
        self.liste = Gtk.ListStore(str, str)
        self.baum = Gtk.TreeView(model=self.liste)
        self.baum.set_reorderable(True)
        self.baum.set_headers_visible(False)
        self.baum.append_column(Gtk.TreeViewColumn(tr("Wert"), Gtk.CellRendererText(), text=1))
        self.liste.connect("row-deleted", lambda *a: GLib.idle_add(self._uebernehmen))
        rollen = Gtk.ScrolledWindow()
        rollen.add(self.baum)
        box.pack_start(rollen, True, True, 0)
        leiste = Gtk.Box(spacing=6)
        for text, f in (("▲ Nach oben", lambda *a: self.verschieben(-1)), ("▼ Nach unten", lambda *a: self.verschieben(1)),
                        ("Entfernen", lambda *a: self.entfernen())):
            k = Gtk.Button(label=tr(text))
            k.connect("clicked", f)
            leiste.pack_start(k, False, False, 0)
        fertig = Gtk.Button(label=tr("Fertig"))
        fertig.connect("clicked", lambda *a: self.destroy())
        leiste.pack_end(fertig, False, False, 0)
        box.pack_start(leiste, False, False, 0)
        self.add(box)
        self.fuellen()
        self.show_all()

    def fuellen(self):
        self._sperre = True
        self.liste.clear()
        nach = dict((s.kennung, s) for s in self.app.sammler.alle_sensoren())
        for k in self.app.hud_auswahl():
            s = nach.get(k)
            if s:
                self.liste.append([k, "{}   ({})".format(tr(bericht.hud_name(s)), tr(s.gruppe.name))])
        self._sperre = False

    def reihenfolge(self):
        return [zeile[0] for zeile in self.liste]

    def _uebernehmen(self):
        if getattr(self, "_sperre", False):
            return False
        self.app.hud_reihenfolge_setzen(self.reihenfolge())
        return False

    def _gewaehlt(self):
        modell, it = self.baum.get_selection().get_selected()
        return modell.get_path(it)[0] if it is not None else None

    def verschieben(self, richtung, index=None):
        i = self._gewaehlt() if index is None else index
        if i is None:
            return
        j = i + richtung
        if j < 0 or j >= len(self.liste):
            return
        a = self.liste.get_iter(Gtk.TreePath(i))
        b = self.liste.get_iter(Gtk.TreePath(j))
        self.liste.swap(a, b)
        self.baum.get_selection().select_path(Gtk.TreePath(j))
        self.app.hud_reihenfolge_setzen(self.reihenfolge())

    def entfernen(self, index=None):
        i = self._gewaehlt() if index is None else index
        if i is None:
            return
        self._sperre = True
        self.liste.remove(self.liste.get_iter(Gtk.TreePath(i)))
        self._sperre = False
        self.app.hud_reihenfolge_setzen(self.reihenfolge())
