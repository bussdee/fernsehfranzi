"""9.3: Franzis Jahrbuch - was in einem Jahr am Fernseher entstanden ist. Gezeichnet wird es am Fernseher (web/js/spiele/jahrbuch.js), hier stehen nur die Angaben.

Das Buch des laufenden Jahres ist immer frisch. Beim Tageswechsel legt der Hub den Stand in jahrbuch.json ab; so bleibt das Buch vom letzten Jahr, wie es war."""
import logging
import os
from datetime import datetime

from . import bass_lernen, daten, tournee as tournee_mod

log = logging.getLogger("fernsehfranzi.jahrbuch")
DATEI = "jahrbuch.json"
BILDER, JAHRE = 24, 8


def _zahl(wert):
    return int(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) else 0


def zahlen(hub):
    """[(Zeichen, Wert, Text)] - alles, was größer als null ist"""
    a, t = hub.abenteuer._lies(), hub.tournee.stand()
    stand = {s: v if isinstance(v, dict) else {} for s, v in a["stand"].items()}
    von = lambda spiel, feld: stand.get(spiel, {}).get(feld)
    liste = lambda x: len(x) if isinstance(x, (list, dict)) else 0
    sterne = von("zauberstift", "sterne")
    bass = bass_lernen.lade(hub._pfad(""))
    aus = [("💎", hub.diamanten.verdient, "Diamanten verdient"), ("🎸", t["konzerte"], "Konzerte gespielt"), ("👏", t["gesamt"], "Fans auf der Tournee"),
           ("🎯", liste(bass.get("missionen")), "Bass-Missionen geschafft"), ("🎓", hub.lernstand.kennzahlen(hub.uhr())["runden_gesamt"], "Lernrunden"),
           ("⭐", sum(_zahl(n) for n in sterne.values()) if isinstance(sterne, dict) else 0, "Sterne mit dem Zauberstift"), ("🏝️", max(0, liste(von("insel", "entdeckt")) - 1), "Inseln entdeckt"),
           ("🦊", _zahl(von("tierrettung", "gerettet")), "Tiere gerettet"), ("👗", _zahl(von("atelier", "kunden")), "Kunden glücklich gemacht"),
           ("🏅", sum(1 for s in hub.familie.album() if s.get("seit")), "Sticker gesammelt"), ("🎁", hub.abenteuer.sammlung(alles=True)["da"], "Ziele in Spielen geschafft"),
           ("👟", hub.fit._lies()["trainingstage"], "Trainingstage mit Franzi"), ("🌈", liste(hub.fit._lies()["probiert"]), "Obst- und Gemüsesorten")]
    return [{"zeichen": z, "wert": w, "text": text} for z, w, text in aus if w > 0]


class Jahrbuch:
    def __init__(self, hub):
        self.hub = hub

    def _bilder(self, ordner, jahr):
        """Gemalte Bilder des Jahres, das neueste zuerst"""
        try:
            alle = [(os.path.getmtime(os.path.join(ordner, n)), n) for n in os.listdir(ordner) if n.endswith(".png") and not n.startswith(".")]
        except OSError:
            return []
        return [n for zeit, n in sorted(alle, reverse=True) if datetime.fromtimestamp(zeit).year == jahr][:BILDER]

    def _frisch(self, jahr, ordner):
        h = self.hub
        t = h.tournee.stand()
        namen = {k["id"]: k for s in h.abenteuer.sammlung(alles=True)["spiele"] for z in s["ziele"] if z["da"] and z["ding"] for k in (z["ding"],)}
        kiste = h.schatzkiste.stand()["post"]
        with h.lernort.lock:
            abzeichen = dict(h.lernort.stand().d["abzeichen"])
        urkunden = []
        for sid, tag in abzeichen.items():
            if str(tag).startswith(str(jahr)):
                s = h.lernort.quelle().station_kurz(sid)
                if s:
                    urkunden.append({"name": s["name"], "zeichen": s["symbol"], "tag": tag})
        return {"jahr": jahr, "name": h.einstellungen.get("name") or "", "zahlen": zahlen(h), "bilder": self._bilder(ordner, jahr),
                "tournee": {"orte": [o["name"] for o in t["orte"] if o["da"]], "von": len(tournee_mod.ORTE), "fans": t["gesamt"], "konzerte": t["konzerte"]},
                "andenken": [{"id": i, "name": k["name"]} for i, k in namen.items()][:40],
                "funde": [{"zeichen": f["zeichen"], "name": f["fund"]} for f in kiste["funde"] if f["tag"].startswith(str(jahr))],
                "werke": [{"id": w["id"], "name": w["name"]} for w in h.abenteuer.atelier()["werke"] if w["art"] != "stoff"][-6:],
                "urkunden": sorted(urkunden, key=lambda u: u["tag"])[:12]}

    def buch(self, jahr=None, ordner=None):
        ordner, jetzt = ordner or self.hub._pfad("zeichnungen"), self.hub.uhr().year
        alt = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        jahre = sorted({int(j) for j in alt if str(j).isdigit() and int(j) < jetzt} | {jetzt}, reverse=True)[:JAHRE]
        jahr = jahr if jahr in jahre else jetzt
        d = self._frisch(jahr, ordner) if jahr == jetzt else alt[str(jahr)]
        da = set(os.listdir(ordner)) if os.path.isdir(ordner) else set()
        return dict(d, bilder=[b for b in d.get("bilder") or [] if b in da], jahre=jahre)

    def sichern(self, jahr):
        """Beim Tageswechsel: Stand des Jahres von gestern festhalten"""
        with self.hub.lock:
            alt = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
            alt[str(jahr)] = self._frisch(jahr, self.hub._pfad("zeichnungen"))
            for j in sorted(alt)[:-JAHRE]:
                del alt[j]
            daten.schreibe_json(self.hub._pfad(DATEI), alt)
