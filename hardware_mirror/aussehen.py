# -*- coding: utf-8 -*-
"""Farbschemata. Ein gewähltes Schema gilt für alle Fenster des Programms (Hauptfenster, Verlauf, HUD,
Info-Fenster, Dialoge), weil die Regeln für den ganzen Bildschirm (Gdk.Screen) eingetragen werden.

Die CSS-Regeln sind in zwei Teile getrennt: Klassen-Selektoren, die GTK 3.18 (Ubuntu 16.04) und alle neueren
Versionen verstehen, und Knotennamen (ab GTK 3.20). Der zweite Teil wird nur geladen, wenn GTK ihn akzeptiert.
"""
import collections

from gi.repository import Gdk, Gtk

# Name -> Werte. "dunkel" schaltet zusätzlich die dunkle Variante des GTK-Themas ein.
SCHEMATA = collections.OrderedDict([
    ("warm", {"titel": "Warm hell (Standard)", "dunkel": False,
              "grund": "#ece7de", "flaeche": "#f6f2ea", "kopf": "#e0d9cc", "text": "#2d2a26", "gedimmt": "#6d665c",
              "rand": "#d3cabb", "akzent": "#2f6f73", "akzent_text": "#ffffff", "hud": (0.11, 0.10, 0.09, 0.82)}),
    ("salbei", {"titel": "Salbei", "dunkel": False,
                "grund": "#e4e9e1", "flaeche": "#f1f4ee", "kopf": "#d6ddd2", "text": "#263028", "gedimmt": "#5f6b61",
                "rand": "#c5cfc1", "akzent": "#4f7a5a", "akzent_text": "#ffffff", "hud": (0.09, 0.12, 0.10, 0.82)}),
    ("blaugrau", {"titel": "Nordisch blaugrau", "dunkel": False,
                  "grund": "#e3e7ee", "flaeche": "#eef1f6", "kopf": "#d5dbe5", "text": "#2e3440", "gedimmt": "#5c6576",
                  "rand": "#c3cad8", "akzent": "#4c6f9c", "akzent_text": "#ffffff", "hud": (0.10, 0.12, 0.16, 0.82)}),
    ("graphit", {"titel": "Graphit dunkel", "dunkel": True,
                 "grund": "#262624", "flaeche": "#302f2c", "kopf": "#1f1e1c", "text": "#e8e3da", "gedimmt": "#a39d92",
                 "rand": "#46443f", "akzent": "#6fb3ad", "akzent_text": "#14201f", "hud": (0.07, 0.07, 0.06, 0.85)}),
    ("nacht", {"titel": "Nachtblau dunkel", "dunkel": True,
               "grund": "#232833", "flaeche": "#2c3240", "kopf": "#1c2029", "text": "#e5e9f0", "gedimmt": "#9aa3b5",
               "rand": "#3d4556", "akzent": "#88b4d8", "akzent_text": "#141a24", "hud": (0.06, 0.08, 0.12, 0.85)}),
    ("system", {"titel": "System (GTK-Thema)", "dunkel": None}),
])
STANDARD = "warm"

KLASSEN_CSS = """
.background {{ background-color: {grund}; color: {text}; }}
.view {{ background-color: {flaeche}; color: {text}; }}
.view:selected, .view:selected:focus {{ background-color: {akzent}; color: {akzent_text}; }}
.titlebar, .header-bar {{ background-image: none; background-color: {kopf}; color: {text};
                          border-color: {rand}; box-shadow: none; }}
.hb-kachel {{ background-color: {flaeche}; border: 1px solid {rand}; border-radius: 8px; }}
.hb-hinweis {{ border-left: 4px solid #c98a12; background-color: alpha(#c98a12, 0.14); }}
.hb-info {{ background-color: {flaeche}; border: 1px solid {rand}; border-radius: 8px; }}
.hb-gedimmt {{ color: {gedimmt}; }}
.tooltip, .tooltip.background {{ background-image: none; background-color: {text}; color: {flaeche};
                                 border-color: {text}; }}
.tooltip * {{ color: {flaeche}; }}
"""

HUD_CSS = """
.hb-hud, .background.hb-hud {{ background-color: {hud_css}; }}
"""

KNOTEN_CSS = """
window.background, dialog.background {{ background-color: {grund}; color: {text}; }}
headerbar {{ background-image: none; background-color: {kopf}; color: {text}; border-color: {rand}; box-shadow: none; }}
headerbar button, .hb-leiste button {{ background-image: none; background-color: alpha({flaeche}, 0.9); color: {text};
                     border-color: {rand}; box-shadow: none; text-shadow: none; }}
headerbar button:hover {{ background-color: {flaeche}; }}
headerbar button:checked, stackswitcher button:checked {{ background-color: {akzent}; color: {akzent_text}; }}
treeview.view header button {{ background-image: none; background-color: {kopf}; color: {gedimmt}; border-color: {rand}; }}
entry {{ background-image: none; background-color: {flaeche}; color: {text}; border-color: {rand}; }}
menu, .menu, popover {{ background-color: {flaeche}; color: {text}; }}
menuitem:hover {{ background-color: {akzent}; color: {akzent_text}; }}
scrolledwindow, paned > separator {{ border-color: {rand}; }}
tooltip, tooltip.background {{ background-image: none; background-color: {text}; color: {flaeche};
                               border-color: {text}; box-shadow: none; text-shadow: none; }}
tooltip label, tooltip * {{ color: {flaeche}; text-shadow: none; }}
*:link, *:visited, button.link label, button.link:visited label {{ color: {akzent}; }}
"""

_provider = []


def anwenden(name):
    """Setzt das Schema für alle Fenster. Gibt den tatsächlich verwendeten Namen zurück."""
    if name not in SCHEMATA:
        name = STANDARD
    bildschirm = Gdk.Screen.get_default()
    for p in _provider:
        Gtk.StyleContext.remove_provider_for_screen(bildschirm, p)
    del _provider[:]
    s = SCHEMATA[name]
    einstellungen = Gtk.Settings.get_default()
    if not hasattr(anwenden, "_dunkel_ursprung"):
        anwenden._dunkel_ursprung = einstellungen.get_property("gtk-application-prefer-dark-theme")
    if s["dunkel"] is None:
        einstellungen.set_property("gtk-application-prefer-dark-theme", anwenden._dunkel_ursprung)
        return name
    einstellungen.set_property("gtk-application-prefer-dark-theme", s["dunkel"])
    werte = dict(s)
    r, g, b, alpha = s["hud"]
    werte["hud_css"] = "rgba({}, {}, {}, {})".format(int(r * 255), int(g * 255), int(b * 255), alpha)
    for vorlage in (KLASSEN_CSS, KNOTEN_CSS):
        p = Gtk.CssProvider()
        try:
            p.load_from_data(vorlage.format(**werte).encode("utf-8"))
        except Exception:  # noqa – ältere GTK-Versionen kennen die Knotennamen nicht
            continue
        Gtk.StyleContext.add_provider_for_screen(bildschirm, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        _provider.append(p)
    # eigener, höher gewichteter Teil: der dunkle HUD-Hintergrund darf nie vom Fensterhintergrund des Schemas
    # überdeckt werden (sonst helle Schrift auf hellem Grund, wenn kein Compositor läuft)
    p = Gtk.CssProvider()
    p.load_from_data(HUD_CSS.format(**werte).encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(bildschirm, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
    _provider.append(p)
    return name


def akzent_rgb(name):
    s = SCHEMATA.get(name) or SCHEMATA[STANDARD]
    farbe = s.get("akzent") or "#2f6fdf"
    return tuple(int(farbe[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def hud_farbe(name):
    s = SCHEMATA.get(name) or {}
    return s.get("hud") or (0.05, 0.06, 0.08, 0.80)


def anzahl_provider():
    return len(_provider)
