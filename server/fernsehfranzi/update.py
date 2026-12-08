"""FernsehFranzi 8.0.29 - Gibt es eine neue Version? Einmal am Tag bei GitHub nachsehen (abschaltbar).

Gefragt wird nur die öffentliche Seite der neuesten Veröffentlichung (Release) - ohne Konto, ohne Daten über das Gerät.
Ein Update direkt vom Fernseher aus gibt es bewusst nicht: Aufgespielt wird vom PC (``make v3-deploy``, zweimal
bestätigen, Admin-Passwort) - so kann niemand über das Netz am Gerät etwas verändern. Die Eltern-Seite zeigt, was neu
ist, und wie man das Update startet.

Datei: update.json im Datenordner {"geprueft": ISO, "version": "8.1.0", "titel", "text", "url", "fehler"}.
"""
import json
import os
import re
import urllib.request

from . import daten

QUELLE = "https://api.github.com/repos/bussdee/fernsehfranzi/releases/latest"
SEITE = "https://github.com/bussdee/fernsehfranzi/releases/latest"
KENNUNG = "FernsehFranzi-Updatepruefung"
ABSTAND_S = 24 * 3600


def zahlen(version):
    """"v8.1.0" -> (8, 1, 0); Unsinn -> ()."""
    return tuple(int(x) for x in re.findall(r"\d+", str(version or ""))[:3])


def neuer(fremd, eigen):
    a, b = zahlen(fremd), zahlen(eigen)
    return bool(a) and a > b


def pruefen(version, oeffne=urllib.request.urlopen):
    anfrage = urllib.request.Request(QUELLE, headers={"User-Agent": KENNUNG, "Accept": "application/vnd.github+json"})
    try:
        with oeffne(anfrage, timeout=15) as a:
            d = json.loads(a.read(500_000).decode("utf-8"))
    except (OSError, ValueError) as f:
        return {"fehler": "GitHub antwortet gerade nicht (%s)." % str(f)[:80]}
    tag = str(d.get("tag_name") or "")
    return {"version": tag.lstrip("vV"), "titel": str(d.get("name") or tag)[:120], "text": str(d.get("body") or "")[:4000],
            "url": SEITE, "neu": neuer(tag, version), "fehler": ""}


class Update:
    def __init__(self, ordner):
        self.pfad = os.path.join(ordner, "update.json")
        self.stand = daten.lies_json(self.pfad, {}) or {}

    def speichern(self, stand):
        self.stand = stand
        daten.schreibe_json(self.pfad, stand)
