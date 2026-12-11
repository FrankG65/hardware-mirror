# -*- coding: utf-8 -*-
"""Berichte (Text, HTML, JSON) und CSV-Protokoll der Sensorwerte."""
import csv
import html
import io
import json
import time

from . import NAME, PROJEKTSEITE, VERSION, hilfen, inventar, sprache
from .sprache import tr

HINWEIS_DATENSCHUTZ = ("Der Bericht enthält keine Seriennummern, MAC-Adressen, Rechner- oder Benutzernamen "
                       "und kann deshalb in Foren gezeigt werden.")


def _kopf():
    return tr("{} {} – Bericht vom {}").format(NAME, VERSION, time.strftime(tr("%d.%m.%Y, %H:%M Uhr")))


def _sensorzeilen(gruppen, statistik=None):
    for g in gruppen:
        zeilen = []
        for s in g.sensoren:
            mi = ma = mw = None
            if statistik:
                mi, ma, mw = statistik.werte(s.kennung)
            zeilen.append((tr(s.name), s.anzeige(), s.anzeige(mi) if mi is not None else "",
                           s.anzeige(ma) if ma is not None else "", s.anzeige(mw) if mw is not None else ""))
        yield g, zeilen


def text(inv, gruppen=None, statistik=None, hinweise=None):
    aus = io.StringIO()
    aus.write(_kopf() + "\n" + "=" * len(_kopf()) + "\n" + tr(HINWEIS_DATENSCHUTZ) + "\n\n")
    aus.write(tr("ZUSAMMENFASSUNG") + "\n")
    for k, v in inventar.zusammenfassung(inv):
        aus.write("  {:<18} {}\n".format(tr(k) + ":", tr(v)))

    def baum(k, ebene):
        einzug = "  " * ebene
        aus.write("\n{}{}\n".format(einzug, tr(k["titel"]).upper() if ebene == 0 else "– " + tr(k["titel"])))
        breite = max([len(tr(a)) for a, _ in k["werte"]] + [10])
        for a, b in k["werte"]:
            aus.write("{}  {:<{}}  {}\n".format(einzug, tr(a) + ":", breite + 1, tr(b)))
        for c in k["kinder"]:
            baum(c, ebene + 1)
    for k in inv:
        baum(k, 0)
    if gruppen:
        aus.write("\n" + tr("SENSOREN") + "\n")
        for g, zeilen in _sensorzeilen(gruppen, statistik):
            aus.write("\n  {}\n".format(tr(g.name)))
            for z in zeilen:
                aus.write("    {:<38} {:>14} {:>14} {:>14} {:>14}\n".format(z[0][:38], *z[1:]))
        if statistik:
            aus.write("\n" + tr("  (Spalten: aktuell, Minimum, Maximum, Durchschnitt)") + "\n")
    for h in hinweise or []:
        aus.write("\n" + tr("Hinweis: ") + tr(h) + "\n")
    aus.write("\n" + tr("Erstellt mit {} – {}").format(NAME, PROJEKTSEITE) + "\n")
    return aus.getvalue()


def html_bericht(inv, gruppen=None, statistik=None, hinweise=None):
    e = html.escape
    t = ["<!DOCTYPE html><html lang='{}'>".format(sprache.aktuell()) + "<head><meta charset='utf-8'><title>{}</title>".format(e(_kopf())),
         "<meta name='viewport' content='width=device-width, initial-scale=1'><style>",
         "body{font:15px/1.45 system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 16px;color:#1d2430;background:#f6f7f9}",
         "h1{font-size:1.5em}h2{margin-top:1.6em;border-bottom:2px solid #2f6fdf;padding-bottom:.2em}h3{margin:1.2em 0 .3em}",
         "table{border-collapse:collapse;width:100%;background:#fff;margin:.3em 0}td,th{padding:.3em .6em;border-bottom:1px solid #e3e6ea;text-align:left;vertical-align:top}",
         "th{background:#eef2f8}td.z{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}td:first-child{width:34%;color:#4a5566}",
         ".hinweis{background:#fff7e0;border-left:4px solid #e0a000;padding:.5em .8em}",
         "@media (prefers-color-scheme:dark){body{background:#15181d;color:#e3e7ee}table{background:#1d2128}th{background:#252b35}td,th{border-color:#2c323c}td:first-child{color:#a9b3c2}.hinweis{background:#2e2716}}",
         "</style></head><body>",
         "<h1>{}</h1><p class='hinweis'>{}</p>".format(e(_kopf()), e(tr(HINWEIS_DATENSCHUTZ))),
         "<h2>{}</h2><table>".format(e(tr("Zusammenfassung")))]
    for k, v in inventar.zusammenfassung(inv):
        t.append("<tr><td>{}</td><td>{}</td></tr>".format(e(tr(k)), e(tr(v))))
    t.append("</table>")

    def baum(k, ebene):
        t.append("<h{0}>{1}</h{0}>".format(2 if ebene == 0 else 3, e(tr(k["titel"]))))
        if k["werte"]:
            t.append("<table>" + "".join("<tr><td>{}</td><td>{}</td></tr>".format(e(tr(a)), e(tr(b))) for a, b in k["werte"]) + "</table>")
        for c in k["kinder"]:
            baum(c, ebene + 1)
    for k in inv:
        baum(k, 0)
    if gruppen:
        t.append("<h2>{}</h2>".format(e(tr("Sensoren"))))
        for g, zeilen in _sensorzeilen(gruppen, statistik):
            t.append("<h3>{}</h3><table><tr>".format(e(tr(g.name))) + "".join(
                "<th>{}</th>".format(e(tr(x))) for x in ("Sensor", "Aktuell", "Minimum", "Maximum", "Durchschnitt")) + "</tr>")
            for z in zeilen:
                t.append("<tr><td>{}</td>{}</tr>".format(e(z[0]), "".join("<td class='z'>{}</td>".format(e(x)) for x in z[1:])))
            t.append("</table>")
    for h in hinweise or []:
        t.append("<p class='hinweis'>{}</p>".format(e(tr(h))))
    t.append("<p>{3} <a href='{0}'>{1} {2}</a>.</p></body></html>".format(PROJEKTSEITE, NAME, VERSION, e(tr("Erstellt mit"))))
    return "\n".join(t)


def uebersetzen(inv):
    """Inventar mit übersetzten Titeln, Eigenschaften und Werten (für Berichte)."""
    return [{"titel": tr(k["titel"]), "symbol": k.get("symbol"), "werte": [(tr(a), tr(b)) for a, b in k["werte"]],
             "kinder": uebersetzen(k["kinder"])} for k in inv]


def json_bericht(inv, gruppen=None, statistik=None, hinweise=None):
    daten = {"programm": NAME, "version": VERSION, "sprache": sprache.aktuell(),
             "zeit": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "zusammenfassung": [(tr(k), tr(v)) for k, v in inventar.zusammenfassung(inv)],
             "inventar": uebersetzen(inv), "hinweise": [tr(h) for h in hinweise or []]}
    if gruppen:
        daten["sensoren"] = []
        for g in gruppen:
            for s in g.sensoren:
                eintrag = {"kennung": s.kennung, "gruppe": tr(g.name), "name": tr(s.name), "wert": s.wert, "einheit": s.einheit}
                if statistik:
                    eintrag["minimum"], eintrag["maximum"], eintrag["durchschnitt"] = statistik.werte(s.kennung)
                daten["sensoren"].append(eintrag)
    return json.dumps(daten, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------ CSV-Protokoll

class Protokoll(object):
    """Schreibt die Sensorwerte zeilenweise in eine CSV-Datei.

    Standard ist das deutsche Format (Semikolon, Dezimalkomma), das Excel und LibreOffice
    in deutscher Einstellung direkt öffnen. Mit international=True: Komma und Dezimalpunkt.
    """

    def __init__(self, datei, gruppen, international=False):
        self.datei = datei
        international = international or sprache.englisch()
        self.international = international
        self.sensoren = [s for g in gruppen for s in g.sensoren]
        self._f = open(datei, "w", encoding="utf-8-sig" if not international else "utf-8", newline="")
        self._w = csv.writer(self._f, delimiter="," if international else ";")
        self._w.writerow([tr("Datum"), tr("Uhrzeit")] + ["{} – {} [{}]".format(tr(s.gruppe.name), tr(s.name), s.einheit)
                                                  for s in self.sensoren])
        self._f.flush()
        self.zeilen = 0

    def schreiben(self):
        jetzt = time.localtime()
        werte = []
        for s in self.sensoren:
            if s.wert is None:
                werte.append("")
            else:
                t = "{:.3f}".format(s.wert).rstrip("0").rstrip(".")
                werte.append(t if self.international else t.replace(".", ","))
        self._w.writerow([time.strftime("%d.%m.%Y" if not self.international else "%Y-%m-%d", jetzt),
                          time.strftime("%H:%M:%S", jetzt)] + werte)
        self._f.flush()
        self.zeilen += 1

    def schliessen(self):
        try:
            self._f.close()
        except (OSError, IOError):
            pass


def hud_name(s):
    """Kurzer Name für HUD und MangoHud, z. B. 'GPU Hotspot' statt der langen Gruppenbezeichnung."""
    g = s.gruppe.kennung
    if g == "system:cpu":
        return {"CPU-Auslastung gesamt": "CPU-Last", "Kerntakt (Durchschnitt)": "CPU-Takt",
                "Kerntakt (höchster Kern)": "CPU-Takt max"}.get(s.name, "CPU " + s.name)
    if g == "system:ram":
        return {"Auslastung": "RAM", "Belegt": "RAM belegt"}.get(s.name, "RAM " + s.name)
    if g == "cpu":
        return "CPU " + s.name.replace("Tctl (Steuerwert)", "Temp").replace("CPU-Paket-Leistung", "Leistung")
    if g.startswith("gpu:"):
        return "GPU " + s.name.replace("GPU-Auslastung", "Last").replace("GPU-Hotspot", "Hotspot") \
            .replace("GPU-Temperatur", "Temp").replace("Leistung (PPT)", "Leistung").replace("GPU (Rand)", "Temp")
    return s.name


def hud_zeile(gruppen, kennungen=None, trenner="  "):
    """Kurze Textzeile, z. B. für MangoHud (exec=cat DATEI)."""
    nach = dict((s.kennung, s) for g in gruppen for s in g.sensoren)
    return trenner.join("{} {}".format(tr(hud_name(nach[k])), nach[k].anzeige()) for k in (kennungen or []) if k in nach)


def standard_hud_auswahl(gruppen):
    """Sinnvolle Vorauswahl: CPU-Last und -Temperatur, Haupt-GPU (Last, Hotspot, Leistung), RAM."""
    auswahl = ["system:cpu/last"]
    for g in gruppen:
        if g.kennung == "cpu":
            temps = [s for s in g.sensoren if s.art == "temperatur"]
            if temps:
                auswahl.append(temps[0].kennung)
    gpus = [g for g in gruppen if g.kennung.startswith("gpu:")]
    if gpus:
        haupt = max(gpus, key=lambda g: len(g.sensoren))
        for wunsch in (("GPU-Auslastung",), ("GPU-Hotspot", "GPU-Temperatur", "GPU (Rand)"), ("Leistung (PPT)", "Leistung")):
            treffer = [s for name in wunsch for s in haupt.sensoren if s.name == name]
            if treffer:
                auswahl.append(treffer[0].kennung)
    auswahl.append("system:ram/last")
    return auswahl
