"""FernsehFranzi 9 - Mein Tag, Reiter „Meins“: eigene Listen, Gewohnheiten, Prüfungen und Lernzeit ab der Stufe „Jugend“.

Die Einträge gehören der Person (``mein-plan.json`` in ihrem Ordner). Was Mama und Papa davon sehen, legt sie selbst am Fernseher
fest (``teilen``); ohne diese Freigabe sehen sie nur, dass es den Reiter gibt. Das setzt der Server durch, nicht die Eltern-Seite.
Eigene Haken bringen keine Diamanten: Sonst könnte man sich beliebig viele selbst geben.

Jede Änderung liest die Datei und schreibt sie sofort. So gibt es beim Profilwechsel keinen Stand, der zur falschen Person gehört.
"""
import logging
import os
import re
import secrets
from datetime import date, timedelta

from . import daten, rechte

log = logging.getLogger("fernsehfranzi.meintag")

DATEI = "mein-plan.json"
AKTION = "mein_plan"
SCHEMA = 1
TEILEN = ("listen", "pruefungen", "lernen")
PUNKTE_MAX, PRUEFUNGEN_MAX, TEXT_MAX = 20, 10, 40
TAGE_MERKEN = 100                     # so lange zählen Gewohnheiten und Lernzeit zurück
VORAUS_MAX = 366
MELDUNG_MAX_S = 3600                  # eine Lernrunde
TAG_MAX_S = 12 * 3600
_ID = re.compile(r"[0-9a-f]{8}\Z")


def _tag(wert):
    try:
        return date.fromisoformat(wert) if isinstance(wert, str) else None
    except ValueError:
        return None


def _text(roh):
    text = " ".join(str(roh if isinstance(roh, str) else "").split())
    if not text:
        raise ValueError("Bitte einen Namen eintippen.")
    if len(text) > TEXT_MAX:
        raise ValueError("Bitte höchstens %d Zeichen." % TEXT_MAX)
    return text


def sauber(roh, heute):
    """Nur, was stimmt. Erledigte Aufgaben verschwinden am nächsten Tag, geschriebene Prüfungen auch."""
    roh = roh if isinstance(roh, dict) else {}
    ab = (heute - timedelta(days=TAGE_MERKEN)).isoformat()

    def liste(name):
        return [e for e in (roh.get(name) if isinstance(roh.get(name), list) else [])
                if isinstance(e, dict) and _ID.match(str(e.get("id"))) and isinstance(e.get("text"), str) and e["text"]]
    punkte = []
    for e in liste("punkte"):
        tage = sorted({t for t in (e.get("tage") if isinstance(e.get("tage"), list) else []) if _tag(t) and t >= ab})
        if e.get("art") == "gewohnheit" or (e.get("art") == "aufgabe" and not (tage and tage[-1] < heute.isoformat())):
            punkte.append({"id": e["id"], "art": e["art"], "text": e["text"][:TEXT_MAX], "tage": tage})
    pruefungen = [{"id": e["id"], "text": e["text"][:TEXT_MAX], "datum": e["datum"]} for e in liste("pruefungen")
                  if _tag(e.get("datum")) and e["datum"] >= heute.isoformat()]
    lernen = {t: int(s) for t, s in (roh.get("lernen") if isinstance(roh.get("lernen"), dict) else {}).items()
              if _tag(t) and t >= ab and isinstance(s, (int, float)) and not isinstance(s, bool) and 0 < s <= TAG_MAX_S}
    teilen = roh.get("teilen") if isinstance(roh.get("teilen"), dict) else {}
    return {"schema": SCHEMA, "punkte": punkte, "pruefungen": sorted(pruefungen, key=lambda e: (e["datum"], e["text"])), "lernen": lernen,
            "teilen": {k: teilen.get(k) is True for k in TEILEN}}


def serie(tage, heute):
    """Tage am Stück bis heute. Ist heute noch offen, zählt die Reihe bis gestern."""
    da = set(tage)
    tag = heute if heute.isoformat() in da else heute - timedelta(days=1)
    n = 0
    while tag.isoformat() in da:
        n, tag = n + 1, tag - timedelta(days=1)
    return n


def ansicht(d, heute):
    montag = (heute - timedelta(days=heute.weekday())).isoformat()
    jetzt = heute.isoformat()
    return {"datum": jetzt,
            "punkte": [{"id": p["id"], "art": p["art"], "text": p["text"], "erledigt": jetzt in p["tage"],
                        "serie": serie(p["tage"], heute) if p["art"] == "gewohnheit" else 0} for p in d["punkte"]],
            "pruefungen": [dict(p, tage=(date.fromisoformat(p["datum"]) - heute).days) for p in d["pruefungen"]],
            "lernen": {"heute_min": d["lernen"].get(jetzt, 0) // 60,
                       "woche_min": sum(s for t, s in d["lernen"].items() if montag <= t <= jetzt) // 60},
            "teilen": dict(d["teilen"])}


class MeinPlan:
    def __init__(self, hub):
        self.hub = hub

    def erlaubt(self):
        return rechte.pruefe(self.hub.profile.recht(), AKTION).erlaubt

    def _lesen(self, pfad, heute):
        return sauber(daten.lies_json(pfad), heute)

    def fuer_tv(self):
        with self.hub.lock:
            heute = self.hub.uhr().date()
            return ansicht(self._lesen(self.hub._pfad(DATEI), heute), heute)

    def aendern(self, d):
        """Eine Änderung vom Fernseher: ``tun`` sagt, welche. Rückgabe ist der neue Stand."""
        d = d if isinstance(d, dict) else {}
        tun = {"neu": self._neu, "haken": self._haken, "weg": self._weg, "pruefung": self._pruefung, "lernen": self._lernen,
               "teilen": self._teilen}.get(d.get("tun"))
        if tun is None:
            raise ValueError("Das gibt es hier nicht.")
        with self.hub.lock:
            heute, pfad = self.hub.uhr().date(), self.hub._pfad(DATEI)
            stand = self._lesen(pfad, heute)
            tun(stand, d, heute)
            try:
                daten.schreibe_json(pfad, stand)
            except OSError as fehler:
                log.error("%s nicht gespeichert: %s", DATEI, fehler)
                raise ValueError("Das ließ sich nicht speichern. Vielleicht ist die Speicherkarte voll.") from None
            return ansicht(stand, heute)

    # ------------------------------------------------------------ Änderungen
    def _neu(self, stand, d, heute):
        if d.get("art") not in ("aufgabe", "gewohnheit"):
            raise ValueError("Bitte Aufgabe oder Gewohnheit wählen.")
        text = _text(d.get("text"))
        if any(p["text"].lower() == text.lower() and p["art"] == d["art"] for p in stand["punkte"]):
            raise ValueError("„%s“ steht schon auf deiner Liste." % text)
        if len(stand["punkte"]) >= PUNKTE_MAX:
            raise ValueError("Mehr als %d Einträge gehen nicht. Lösche zuerst einen." % PUNKTE_MAX)
        stand["punkte"].append({"id": secrets.token_hex(4), "art": d["art"], "text": text, "tage": []})

    def _haken(self, stand, d, heute):
        p = next((p for p in stand["punkte"] if p["id"] == d.get("id")), None)
        if p is None:
            raise ValueError("Diesen Eintrag gibt es nicht mehr.")
        tag = heute.isoformat()
        p["tage"] = [t for t in p["tage"] if t != tag] + ([tag] if d.get("an") is not False else [])

    def _weg(self, stand, d, heute):
        for name in ("punkte", "pruefungen"):
            stand[name] = [e for e in stand[name] if e["id"] != d.get("id")]

    def _pruefung(self, stand, d, heute):
        text, tag = _text(d.get("text")), _tag(d.get("datum"))
        if tag is None or not heute <= tag <= heute + timedelta(days=VORAUS_MAX):
            raise ValueError("Bitte einen Tag ab heute wählen, höchstens ein Jahr voraus.")
        if any(p["text"].lower() == text.lower() and p["datum"] == tag.isoformat() for p in stand["pruefungen"]):
            raise ValueError("Diese Prüfung steht schon da.")
        if len(stand["pruefungen"]) >= PRUEFUNGEN_MAX:
            raise ValueError("Mehr als %d Prüfungen gehen nicht. Lösche zuerst eine." % PRUEFUNGEN_MAX)
        stand["pruefungen"] = sorted(stand["pruefungen"] + [{"id": secrets.token_hex(4), "text": text, "datum": tag.isoformat()}],
                                     key=lambda e: (e["datum"], e["text"]))

    def _lernen(self, stand, d, heute):
        s = d.get("sekunden")
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s <= MELDUNG_MAX_S:
            raise ValueError("Die Lernzeit stimmt nicht.")
        tag = heute.isoformat()
        stand["lernen"][tag] = min(TAG_MAX_S, stand["lernen"].get(tag, 0) + int(s))

    def _teilen(self, stand, d, heute):
        if d.get("was") not in TEILEN or not isinstance(d.get("an"), bool):
            raise ValueError("Diese Auswahl gibt es nicht.")
        stand["teilen"][d["was"]] = d["an"]

    # ------------------------------------------------------------ Eltern
    def fuer_eltern(self):
        """Je Person mit der Stufe „Jugend“ genau das, was sie freigegeben hat - alles andere verlässt den Server nicht."""
        with self.hub.lock:
            heute, ab, aus = self.hub.uhr().date(), self.hub.profile.ablage, []
            for p in self.hub.profile._sichtbar():
                if p["stufe"] not in rechte.AKTIONEN[AKTION].stufen:
                    continue
                pfad = self.hub._pfad(DATEI) if p["id"] == ab.aktiv_id else os.path.join(ab.ordner_von(p["id"]), DATEI)
                a = ansicht(self._lesen(pfad, heute), heute)
                t = a["teilen"]
                aus.append({"person": p["id"], "name": self.hub.profile.name(p["id"]), "teilen": t,
                            "punkte": a["punkte"] if t["listen"] else None,
                            "pruefungen": a["pruefungen"] if t["pruefungen"] else None,
                            "lernen": a["lernen"] if t["lernen"] else None})
            return {"personen": aus}
