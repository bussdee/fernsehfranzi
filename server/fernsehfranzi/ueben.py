"""FernsehFranzi 9 - Üben: Tagesplan über 10 Minuten, Wochenziel und Statistik.

Datei ``uebung.json`` im Ordner der Person:

    {"schema": 1, "ziel": 3, "tempo": 70, "tage": {"2026-12-22": {"sek": {"stimmen": 60, …}, "plan": [Schritt …], "fertig": ["stimmen"]}},
     "songs": {"<Schlüssel>": {"titel", "zuletzt", "sek", "mal", "sterne": {"voll": 2}}}}

Gemessen wird nur die Zeit in den Übungen, nie Tastendrücke. Eine Woche ohne Üben bricht die Serie nicht: Sie macht Pause.
Die Übungstage von 8.x (``familie.json``, ``bass_tage``) zählen mit, hier liegt davon keine Kopie.
"""
import os
import re
from datetime import timedelta

from . import daten as daten_mod

DATEI = "uebung.json"
SCHEMA = 1
ARTEN = ("stimmen", "aufwaermen", "neues", "song", "frei")
SOLL = {"stimmen": 60, "aufwaermen": 180, "neues": 180, "song": 180}          # zusammen 10 Minuten
GENUG = 0.8                                  # ab 80 % der Zeit ist ein Schritt geschafft
TAG_AB_S = 300                               # ab 5 Minuten zählt ein Übungstag (wie das Tagebuch von 8.x)
MELDUNG_MAX_S = 1800
TAG_MAX_S = 4 * 3600
TAGE_MAX = 400
SONGS_MAX = 200
SONG = re.compile(r"[A-Za-z0-9:_.-]{1,60}")
STUFE = re.compile(r"[a-z0-9-]{1,16}")


def _leer():
    return {"schema": SCHEMA, "ziel": 3, "tempo": 70, "tage": {}, "songs": {}}


def lade(wurzel):
    d = daten_mod.lies_json(os.path.join(wurzel, DATEI))
    if not isinstance(d, dict) or not isinstance(d.get("tage"), dict) or not isinstance(d.get("songs"), dict):
        return _leer()
    return dict(_leer(), **d)


def _schreibe(wurzel, d):
    if len(d["tage"]) > TAGE_MAX:
        d["tage"] = {t: d["tage"][t] for t in sorted(d["tage"])[-TAGE_MAX:]}
    if len(d["songs"]) > SONGS_MAX:
        behalten = sorted(d["songs"], key=lambda k: d["songs"][k].get("zuletzt", ""))[-SONGS_MAX:]
        d["songs"] = {k: d["songs"][k] for k in behalten}
    daten_mod.schreibe_json(os.path.join(wurzel, DATEI), d)


def _tag(d, heute):
    return d["tage"].setdefault(heute.isoformat(), {"sek": {}, "fertig": []})


def plan(d, heute, mission=None, songs=()):
    """Der Plan für heute: vier Schritte. Einmal gemacht, bleibt er den Tag über gleich. ``mission``: nächste Aufgabe im
    Bass-Abenteuer {"id", "titel"} oder None. ``songs``: spielbare Songs der Bühne [{"id", "titel"}]."""
    tag = _tag(d, heute)
    if tag.get("plan"):
        return tag["plan"]
    offen = sorted(songs, key=lambda s: (max((d["songs"].get(s["id"], {}).get("sterne") or {"": 0}).values()) >= 3,
                                         -int((d["songs"].get(s["id"], {}).get("zuletzt") or "0000-00-00").replace("-", ""))))
    song = offen[0] if offen else None
    tag["plan"] = [
        {"was": "stimmen", "titel": "Bass stimmen", "text": "Alle vier Saiten auf den richtigen Ton"},
        {"was": "aufwaermen", "titel": "Aufwärmen", "text": "Leere Saiten zum Klick, ab Tempo %d" % d["tempo"], "tempo": d["tempo"]},
        {"was": "neues", "titel": mission["titel"], "text": "Der nächste Schritt im Bass-Abenteuer", "mission": mission["id"]} if mission else
        {"was": "neues", "titel": "Griffe wiederholen", "text": "Spiel im Bass-Abenteuer, was dir Spaß macht"},
        {"was": "song", "titel": song["titel"], "text": "Auf der Bass-Bühne mitspielen", "song": song["id"]} if song else
        {"was": "song", "titel": "Frei spielen", "text": "Spiel etwas, das dir gefällt"}]
    return tag["plan"]


def melde(wurzel, d, angaben, heute):
    """Geübte Zeit eintragen. Rückgabe: (gerade fertig gewordene Schritte, Tagesplan gerade geschafft?)."""
    was, sek = angaben.get("was"), angaben.get("sekunden")
    if was not in ARTEN or not isinstance(sek, (int, float)) or isinstance(sek, bool) or not 0 <= sek <= 86400:
        raise ValueError("Üben: falsche Angabe.")
    tag = _tag(d, heute)
    sek = int(min(sek, MELDUNG_MAX_S, max(0, TAG_MAX_S - sum(tag["sek"].values()))))
    tag["sek"][was] = tag["sek"].get(was, 0) + sek
    tempo = angaben.get("tempo")
    if isinstance(tempo, int) and not isinstance(tempo, bool) and 40 <= tempo <= 220:
        d["tempo"] = tempo
    if angaben.get("song") is not None:
        _song(d, angaben["song"], angaben.get("titel"), angaben.get("stufe"), angaben.get("sterne"), heute, sek)
    fertig = []
    if tag.get("plan") and was in SOLL and was not in tag["fertig"] and tag["sek"][was] >= SOLL[was] * GENUG:
        tag["fertig"].append(was)
        fertig.append(was)
    _schreibe(wurzel, d)
    return fertig, bool(fertig) and len(tag["fertig"]) == len(SOLL)


def _song(d, sid, titel, stufe, sterne, heute, sek=0):
    if not isinstance(sid, str) or not SONG.fullmatch(sid):
        raise ValueError("Üben: unbekannter Song.")
    s = d["songs"].setdefault(sid, {"titel": "", "zuletzt": "", "sek": 0, "mal": 0, "sterne": {}})
    if titel:
        s["titel"] = " ".join(str(titel).split())[:60]
    if heute:
        s.update(zuletzt=heute.isoformat(), sek=s["sek"] + sek, mal=s["mal"] + 1)
    if isinstance(sterne, int) and not isinstance(sterne, bool) and 0 <= sterne <= 3 and isinstance(stufe, str) and STUFE.fullmatch(stufe):
        s["sterne"][stufe] = max(sterne, s["sterne"].get(stufe, 0))


def bestwerte(wurzel, d, liste):
    """Sterne, die bisher nur der Browser kannte, einmal übernehmen. Schlechter wird dabei nichts."""
    if not isinstance(liste, list) or len(liste) > 400:
        raise ValueError("Üben: falsche Angabe.")
    for x in liste:
        if isinstance(x, dict):
            _song(d, x.get("song"), x.get("titel"), x.get("stufe"), x.get("sterne"), None)
    _schreibe(wurzel, d)


def ziel_setzen(wurzel, d, tage):
    if not isinstance(tage, int) or isinstance(tage, bool) or not 1 <= tage <= 7:
        raise ValueError("Wochenziel: 1 bis 7 Tage.")
    d["ziel"] = tage
    _schreibe(wurzel, d)


# ------------------------------------------------------------ Auswertung
def _sekunden(d, bass_tage):
    """Geübte Sekunden je Tag. Beide Quellen messen dieselbe Zeit, deshalb gilt die größere Zahl."""
    aus = {t: s for t, s in (bass_tage or {}).items() if isinstance(s, (int, float))}
    for t, x in d["tage"].items():
        aus[t] = max(aus.get(t, 0), sum(x.get("sek", {}).values()))
    return aus


def serie(sek, ziel, heute):
    """Wochen mit erreichtem Ziel. Eine Woche Pause dazwischen bricht nichts, erst zwei leere Wochen fangen neu an."""
    def tage(montag):
        return sum(sek.get((montag + timedelta(days=i)).isoformat(), 0) >= TAG_AB_S for i in range(7))
    montag = heute - timedelta(days=heute.weekday())
    wochen, pause = int(tage(montag) >= ziel), 0
    for i in range(1, 60):
        if tage(montag - timedelta(days=7 * i)) >= ziel:
            wochen, pause = wochen + 1, 0
        else:
            pause += 1
            if pause > 1:
                break
    return wochen


def auswertung(d, heute, bass_tage=None):
    sek = _sekunden(d, bass_tage)
    montag = heute - timedelta(days=heute.weekday())
    woche = [{"datum": (montag + timedelta(days=i)).isoformat(), "minuten": int(sek.get((montag + timedelta(days=i)).isoformat(), 0)) // 60} for i in range(7)]
    arten = {a: 0 for a in ARTEN}
    ab = (heute - timedelta(days=27)).isoformat()
    for t, x in d["tage"].items():
        if t >= ab:
            for a, s in x.get("sek", {}).items():
                arten[a] = arten.get(a, 0) + s
    songs = [{"id": k, "titel": s["titel"] or k, "zuletzt": s["zuletzt"], "minuten": s["sek"] // 60, "mal": s["mal"], "sterne": s["sterne"]}
             for k, s in d["songs"].items()]
    songs.sort(key=lambda s: (s["zuletzt"], max(s["sterne"].values(), default=0)), reverse=True)
    return {"ziel": d["ziel"], "woche": woche, "tage_geuebt": sum(sek.get(x["datum"], 0) >= TAG_AB_S for x in woche), "serie": serie(sek, d["ziel"], heute),
            "wochen": [{"ab": (montag - timedelta(days=7 * i)).isoformat(),
                        "minuten": int(sum(sek.get((montag + timedelta(days=j - 7 * i)).isoformat(), 0) for j in range(7))) // 60} for i in range(7, -1, -1)],
            "arten": {a: s // 60 for a, s in arten.items()}, "gesamt_min": int(sum(sek.values())) // 60, "songs": songs[:60]}


def heute_stand(d, heute):
    tag = d["tage"].get(heute.isoformat()) or {}
    fertig = tag.get("fertig") or []
    schritte = [dict(s, soll=SOLL[s["was"]], sekunden=tag.get("sek", {}).get(s["was"], 0), fertig=s["was"] in fertig) for s in tag.get("plan") or []]
    return {"schritte": schritte, "geschafft": bool(schritte) and len(fertig) == len(SOLL)}


