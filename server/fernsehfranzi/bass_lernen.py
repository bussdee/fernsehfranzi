"""8.0.173: Bass-Abenteuer - Lernstand, Missionen und Fähigkeiten (Datei ``bass_lernen.json`` im Datenordner).

Die Missionen stehen nur hier (eine Quelle). Die Seite bekommt sie mit ``stand()`` und spielt sie ab; das Ergebnis
prüft der Server selbst: nur bekannte, freigeschaltete Missionen, nur deren Fähigkeiten, Zahlen in festen Grenzen.
Übungszeit und Sticker bleiben in ``familie.py`` (Bass-Tagebuch); hier steht, *was* schon gelernt ist.

Schema (Version 1):
    {"version": 1,
     "faehigkeiten": {"saite_e": {"versuche": 12, "treffer": 10, "runden": 3, "zuletzt": "2026-12-11"}, ...},
     "missionen": {"saite-e": {"abschluesse": 1, "zuletzt": "2026-12-11", "beste": 1.0, "punkte_tag": "2026-12-11"}},
     "punkte": 20,
     "mikro": {"grund": 0.004, "anschlag": 0.08, "zeit": "2026-12-11T17:00"}}
"""
import logging
import math
import os

from . import daten

log = logging.getLogger("fernsehfranzi.bass")

DATEI = "bass_lernen.json"
VERSION = 2                     # 2 (8.0.179): Lernstand aus dem Test am Fernseher einmal zurückgesetzt

# Eine Fähigkeit gilt als gelernt: genug Treffer, aus mindestens zwei Runden, und meistens richtig (Doc 9.5, vorläufig)
REGEL = {"treffer": 5, "runden": 2, "quote": 0.6}
GRUND_MIN = 0.00002                    # Einmessen: darunter liefert das Mikro nur Nullen (läuft noch an)

REGIONEN = [
    {"id": "instrument", "name": "Der Instrumenten-Start", "symbol": "🎸"},
    {"id": "saiten", "name": "Die Saiten-Werkstatt", "symbol": "🧰"},
    {"id": "rhythmus", "name": "Das Rhythmus-Studio", "symbol": "🥁"},
    {"id": "griffbrett", "name": "Der Griffbrett-Dschungel", "symbol": "🌴"},                  # 8.0.178
    {"id": "basslinien", "name": "Die Basslinien-Arena", "symbol": "🏟️"},                    # 8.0.183
    {"id": "buehne", "name": "Die Rockband-Bühne", "symbol": "🎤", "bald": True},
]

FAEHIGKEITEN = {
    "instrument": "Den Bass kennen",
    "saite_e": "Leere E-Saite", "saite_a": "Leere A-Saite", "saite_d": "Leere D-Saite", "saite_g": "Leere G-Saite",
    "saiten_erkennen": "Alle Saiten erkennen",
    "gleichmaessig": "Gleichmäßig anschlagen", "pausen": "Pausen", "viertel": "Viertelnoten", "rhythmus_folge": "Rhythmus-Folgen",
    "griff_e": "Greifen auf der E-Saite", "griff_a": "Greifen auf der A-Saite", "tonleiter": "Erste Ton-Treppe",   # 8.0.178
    "linie_lernen": "Basslinien lernen", "linie_takt": "Basslinien im Takt",                                      # 8.0.183
    "griff_d": "Greifen auf der D-Saite", "saiten_wechsel": "Saiten wechseln", "tempo": "Schneller spielen",    # 8.0.256
}

# typ: kennenlernen (irgendein Ton) · ton (Saiten der Reihe nach) · mix (zufällige Reihenfolge) · rhythmus (Muster zum Metronom)
#      · griff (8.0.178: gegriffene Töne der Reihe nach; "griffe" sagt je Ton Saite und Bund).
# Die Erkennung vergleicht nur den Tonnamen (die Oktave ist über das Mikro unsicher). Gegriffene Ziele heißen deshalb
# nie wie eine leere Saite (F, H, C) - sonst zählte die leere Saite als richtig gegriffen.
GRIFFE = {"E": ["E", 0], "A": ["A", 0], "D": ["D", 0], "G": ["G", 0],          # leere Saiten (Bund 0)
          "F": ["E", 1], "F#": ["E", 2], "H": ["A", 2], "C": ["A", 3],
          "A#": ["A", 1], "D#": ["D", 1]}                                  # 8.0.256
MISSIONEN = [
    {"id": "willkommen", "titel": "Willkommen am Bass", "region": "instrument", "typ": "kennenlernen", "voraus": [],
     "faehigkeiten": ["instrument"], "ziele": ["*"], "punkte": 10, "sticker": "bass-erste-saite",
     "franzi": "Hallo! Heute lernen wir deinen Bass kennen."},
    {"id": "saite-e", "titel": "Die E-Saite", "region": "saiten", "typ": "ton", "voraus": ["willkommen"],
     "faehigkeiten": [], "ziele": ["E", "E", "E"], "punkte": 20,
     "franzi": "Die dickste Saite ist die E-Saite. Sie klingt ganz tief!"},
    {"id": "saite-a", "titel": "Die A-Saite", "region": "saiten", "typ": "ton", "voraus": ["saite-e"],
     "faehigkeiten": [], "ziele": ["A", "A", "A"], "punkte": 20,
     "franzi": "Gleich neben der E-Saite wohnt die A-Saite."},
    {"id": "saite-dg", "titel": "Die D- und G-Saite", "region": "saiten", "typ": "ton", "voraus": ["saite-a"],
     "faehigkeiten": [], "ziele": ["D", "D", "G", "G"], "punkte": 20,
     "franzi": "Jetzt die zwei dünnen Saiten: D und G. Sie klingen heller."},
    {"id": "saiten-mix", "titel": "Saiten-Mix", "region": "saiten", "typ": "mix", "voraus": ["saite-dg"],
     "faehigkeiten": ["saiten_erkennen"], "ziele": ["E", "A", "D", "G", "E", "A", "D", "G"], "punkte": 30,
     "sticker": "bass-saiten", "franzi": "Jetzt mische ich! Ich sage dir die Saite, du spielst sie."},
    {"id": "takt-1", "titel": "Im Takt", "region": "rhythmus", "typ": "rhythmus", "voraus": ["saiten-mix"],
     "faehigkeiten": ["gleichmaessig"], "tempo": 60, "muster": "xxxx" * 2, "ziel": "*", "punkte": 20, "sticker": "bass-im-takt",
     "franzi": "Hör auf den Klick: Bei jedem Klick zupfst du eine Saite."},
    {"id": "takt-2", "titel": "Jeder zweite Schlag", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-1"],
     "faehigkeiten": ["pausen"], "tempo": 60, "muster": "x.x." * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt nur bei 1 und 3 zupfen. Bei 2 und 4 machst du Pause."},
    {"id": "takt-3", "titel": "Viertel auf der E-Saite", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-2"],
     "faehigkeiten": ["viertel", "saite_e"], "tempo": 70, "muster": "xxxx" * 2, "ziel": "E", "punkte": 20,
     "franzi": "Jetzt im Takt – und immer die E-Saite!"},
    {"id": "takt-4", "titel": "Kleine Rhythmus-Folge", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-3"],
     "faehigkeiten": ["rhythmus_folge"], "tempo": 70, "muster": "xx.x" * 2, "ziel": "*", "punkte": 30, "sticker": "bass-rhythmus-profi",
     "franzi": "Ein richtiges Muster: zupf, zupf, Pause, zupf!"},
]
MISSIONEN += [                                                                   # 8.0.178: Griffbrett-Dschungel
    {"id": "bund-f", "titel": "Der erste Bund", "region": "griffbrett", "typ": "griff", "voraus": ["saiten-mix"],
     "faehigkeiten": ["griff_e"], "ziele": ["F", "F", "F"], "punkte": 20,
     "franzi": "Jetzt drückst du eine Saite mit dem Finger herunter. Dann klingt sie ein bisschen höher!"},
    {"id": "bund-h", "titel": "Zwei Bünde auf der A-Saite", "region": "griffbrett", "typ": "griff", "voraus": ["bund-f"],
     "faehigkeiten": ["griff_a"], "ziele": ["H", "H", "H"], "punkte": 20,
     "franzi": "Auf der A-Saite rutschen wir zum zweiten Bund."},
    {"id": "bund-c", "titel": "Der dritte Bund", "region": "griffbrett", "typ": "griff", "voraus": ["bund-h"],
     "faehigkeiten": ["griff_a"], "ziele": ["C", "C", "C"], "punkte": 20,
     "franzi": "Noch einen Bund weiter – dann klingt ein C!"},
    {"id": "treppe-a", "titel": "Die Ton-Treppe", "region": "griffbrett", "typ": "griff", "voraus": ["bund-c"],
     "faehigkeiten": ["tonleiter"], "ziele": ["A", "H", "C", "H", "A"], "punkte": 30, "sticker": "bass-griffbrett",
     "franzi": "Hoch und wieder runter: A, H, C, H, A – deine erste Ton-Treppe!"},
]
MISSIONEN += [                                                                   # 8.0.183: Basslinien-Arena
    # Erst die Linie langsam Ton für Ton („griff“), dann dieselbe Linie zum Metronom („rhythmus“ mit einem Ton je Schlag:
    # toene steht Zeichen für Zeichen unter muster, "-" in den Pausen). Eigene kurze Muster, keine fremden Lieder.
    {"id": "linie-1", "titel": "Die Hüpf-Linie", "region": "basslinien", "typ": "griff", "voraus": ["treppe-a", "takt-3"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["E", "E", "A", "A"], "punkte": 20,
     "franzi": "Eine Basslinie ist wie ein kleines Lied für den Bass. Erst lernen wir die Töne!"},
    {"id": "linie-1-takt", "titel": "Die Hüpf-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-1"],
     "faehigkeiten": ["linie_takt"], "tempo": 60, "muster": "xxxx" * 2, "toene": ["E", "E", "A", "A"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt spielen wir die Hüpf-Linie mit dem Metronom – wie in einer richtigen Band!"},
    {"id": "linie-2", "titel": "Die Treppen-Linie", "region": "basslinien", "typ": "griff", "voraus": ["linie-1-takt"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["A", "H", "C", "H"], "punkte": 20,
     "franzi": "Rauf und runter auf der A-Saite – das kennst du schon von der Ton-Treppe!"},
    {"id": "linie-2-takt", "titel": "Die Treppen-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-2"],
     "faehigkeiten": ["linie_takt"], "tempo": 60, "muster": "xxxx" * 2, "toene": ["A", "H", "C", "H"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Die Treppen-Linie im Takt. Hör auf den Klick!"},
    {"id": "linie-3", "titel": "Die Band-Linie", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-2-takt"],
     "faehigkeiten": ["linie_takt"], "tempo": 66, "muster": "xx.x" * 2, "toene": ["E", "F#", "-", "A", "E", "F#", "-", "H"],
     "ziel": "*", "punkte": 30, "sticker": "bass-basslinie",
     "franzi": "Deine erste Band-Linie: zwei Töne, Pause, ein Ton. Das klingt schon richtig nach Rock!"},
]
MISSIONEN += [                                                                   # 8.0.256: mehr Inhalte (Wunsch Sebastian 17.12.)
    # Rhythmus-Studio: schneller, Pausen-Rätsel, andere Saite
    {"id": "takt-5", "titel": "Pausen-Rätsel", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-4"],
     "faehigkeiten": ["pausen"], "tempo": 66, "muster": "x..x" + "x.x." + "x..x" + "xxx.", "ziel": "*", "punkte": 20,
     "franzi": "Jetzt wird's knifflig: Wo ist die Pause? Hör genau auf den Klick!"},
    {"id": "takt-6", "titel": "A-Saite im Takt", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-4"],
     "faehigkeiten": ["viertel", "saite_a"], "tempo": 70, "muster": "xxxx" * 2, "ziel": "A", "punkte": 20,
     "franzi": "Diesmal spielst du die A-Saite – bei jedem Klick einmal."},
    {"id": "takt-7", "titel": "Ein bisschen schneller", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-5", "takt-6"],
     "faehigkeiten": ["tempo"], "tempo": 84, "muster": "xxxx" * 2, "ziel": "*", "punkte": 30, "sticker": "bass-tempo",
     "franzi": "Jetzt drehen wir das Tempo hoch! Bleib locker, nicht hetzen."},
    # Griffbrett-Dschungel: E-Saiten-Treppe, D-Saite, Saiten springen
    {"id": "treppe-e", "titel": "Die E-Treppe", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_e", "tonleiter"], "ziele": ["E", "F", "F#", "F", "E"], "punkte": 20,
     "franzi": "Auf der dicken E-Saite: leer, erster Bund, zweiter Bund – und wieder zurück!"},
    {"id": "bund-dis", "titel": "Die D-Saite greifen", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_d"], "ziele": ["D#", "D#", "D#"], "punkte": 20,
     "franzi": "Jetzt die D-Saite: erster Bund. Das klingt D#, ein kleines bisschen höher als D."},
    {"id": "bund-ais", "titel": "Ganz nah am Kopf", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_a"], "ziele": ["A#", "A#", "H", "C"], "punkte": 20,
     "franzi": "Auf der A-Saite: erster Bund, dann zweiter, dann dritter. Ein Finger für jeden Bund!"},
    {"id": "springer", "titel": "Saiten-Springer", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-e", "bund-ais"],
     "faehigkeiten": ["saiten_wechsel"], "ziele": ["E", "A", "F", "H", "F#", "C"], "punkte": 30, "sticker": "bass-springer",
     "franzi": "Jetzt hüpfen wir hin und her: E-Saite, A-Saite, E-Saite … wie ein Frosch!"},
    # Basslinien-Arena: zwei neue Linien
    {"id": "linie-4", "titel": "Die Wellen-Linie", "region": "basslinien", "typ": "griff", "voraus": ["linie-3"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["E", "F#", "A", "F#"], "punkte": 20,
     "franzi": "Die Wellen-Linie geht rauf und runter wie das Meer. Erst die Töne!"},
    {"id": "linie-4-takt", "titel": "Die Wellen-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-4"],
     "faehigkeiten": ["linie_takt"], "tempo": 66, "muster": "xxxx" * 2, "toene": ["E", "F#", "A", "F#"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt surfen wir im Takt über die Wellen!"},
    {"id": "linie-5", "titel": "Die Rock-Linie", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-4-takt"],
     "faehigkeiten": ["linie_takt"], "tempo": 72, "muster": "x.xx" * 2, "toene": ["E", "-", "E", "H", "A", "-", "A", "C"],
     "ziel": "*", "punkte": 30, "sticker": "bass-rock",
     "franzi": "Jetzt wird's laut: die Rock-Linie! Ton, Pause, zwei Töne – Haare schütteln erlaubt!"},
]
for _m in MISSIONEN:
    if _m["typ"] == "rhythmus" and "toene" in _m:
        assert len(_m["toene"]) == len(_m["muster"]) and all((t == "-") == (z == ".") for t, z in zip(_m["toene"], _m["muster"]))
        _m["griffe"] = {z: GRIFFE.get(z, [z, 0]) for z in _m["toene"] if z != "-"}
for _m in MISSIONEN:
    if _m["typ"] == "griff":
        _m["griffe"] = {z: GRIFFE[z] for z in _m["ziele"]}

MISSION = {m["id"]: m for m in MISSIONEN}
ZIEL_FAEHIGKEIT = {"E": "saite_e", "A": "saite_a", "D": "saite_d", "G": "saite_g"}


def aufgaben(m):
    """Wie viele Treffer eine Mission höchstens kennt (Ton: Ziele, Rhythmus: Schläge im Muster)."""
    return m["muster"].count("x") if m["typ"] == "rhythmus" else len(m["ziele"])


def bestehen(m):
    """Ton-Missionen enden erst, wenn jedes Ziel getroffen ist; beim Rhythmus reichen drei Viertel der Schläge."""
    return math.ceil(aufgaben(m) * 0.75) if m["typ"] == "rhythmus" else aufgaben(m)


def _leer():
    return {"version": VERSION, "faehigkeiten": {}, "missionen": {}, "punkte": 0, "mikro": None}


def _migriere(d):
    """Fehlende Felder ergänzen, Fremdes verwerfen (idempotent). Spätere Versionen hängen hier ihre Schritte an."""
    if not isinstance(d, dict):
        return _leer()
    neu = _leer()
    neu["punkte"] = d["punkte"] if isinstance(d.get("punkte"), int) and d["punkte"] >= 0 else 0
    for k, v in (d.get("faehigkeiten") or {}).items() if isinstance(d.get("faehigkeiten"), dict) else []:
        if k in FAEHIGKEITEN and isinstance(v, dict):
            neu["faehigkeiten"][k] = {f: v[f] for f in ("versuche", "treffer", "runden") if isinstance(v.get(f), int) and v[f] >= 0}
            if isinstance(v.get("zuletzt"), str):
                neu["faehigkeiten"][k]["zuletzt"] = v["zuletzt"]
    for k, v in (d.get("missionen") or {}).items() if isinstance(d.get("missionen"), dict) else []:
        if k in MISSION and isinstance(v, dict) and isinstance(v.get("abschluesse"), int):
            neu["missionen"][k] = {f: v[f] for f in ("abschluesse", "zuletzt", "beste", "punkte_tag") if f in v}
    m = d.get("mikro")
    if isinstance(m, dict) and all(isinstance(m.get(f), (int, float)) for f in ("grund", "anschlag")):
        neu["mikro"] = {f: m[f] for f in ("grund", "anschlag", "zeit") if f in m}
    q = d.get("tagesmission")                              # 9.0.6
    if isinstance(q, dict) and q.get("id") in MISSION and isinstance(q.get("tag"), str):
        neu["tagesmission"] = {f: q[f] for f in ("tag", "id", "neu", "geschafft") if f in q}
    return neu


def einmal_zuruecksetzen(ordner):
    """8.0.179: Der erste Deploy war ein Test (Sebastian hat am Fernseher durchgespielt). Ein Lernstand der Version 1
    wird genau einmal geleert: Missionen, Fähigkeiten, Punkte weg, die Mikro-Einstellung bleibt.
    Rückgabe: die Sticker-IDs, die der Hub danach aus dem Album nimmt (nur Missions-Sticker), sonst ()."""
    roh = daten.lies_json(os.path.join(ordner, DATEI), None)
    if not isinstance(roh, dict) or roh.get("version", 1) >= 2:
        return ()
    neu = _leer()
    neu["mikro"] = _migriere(roh)["mikro"]
    _speichere(ordner, neu)
    log.info("Bass-Abenteuer: Lernstand einmal zurückgesetzt (Version 1 → 2), Mikro-Einstellung behalten")
    return tuple(m["sticker"] for m in MISSIONEN if m.get("sticker"))


def lade(ordner):
    roh = daten.lies_json(os.path.join(ordner, DATEI), None)
    return _migriere(roh) if roh is not None else _leer()


def _speichere(ordner, d):
    daten.schreibe_json(os.path.join(ordner, DATEI), d)


def status(f):
    """offen · in_uebung · gelernt"""
    if not f or not f.get("versuche"):
        return "offen"
    ok = (f.get("treffer", 0) >= REGEL["treffer"] and f.get("runden", 0) >= REGEL["runden"]
          and f["treffer"] / f["versuche"] >= REGEL["quote"])
    return "gelernt" if ok else "in_uebung"


def frei(d, m):
    return all(v in d["missionen"] for v in m["voraus"])


def naechste(d):
    """Weiterlernen: die erste offene, freigeschaltete Mission; sonst eine Wiederholung für eine noch unsichere
    Fähigkeit; sonst die letzte. Rückgabe {id, grund}."""
    for m in MISSIONEN:
        if frei(d, m) and m["id"] not in d["missionen"]:
            return {"id": m["id"], "grund": "neu"}
    unsicher = [k for k, f in d["faehigkeiten"].items() if status(f) == "in_uebung"]
    for m in MISSIONEN:
        betroffen = set(m["faehigkeiten"]) | {ZIEL_FAEHIGKEIT[z] for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT}
        if betroffen & set(unsicher):
            return {"id": m["id"], "grund": "wiederholen"}
    return {"id": MISSIONEN[-1]["id"], "grund": "alles"}


def _faehigkeit_region():
    """8.0.181: zu welchem Bereich eine Fähigkeit gehört (der erste, in dem sie geübt wird) - für „Meine Erfolge“."""
    aus = {}
    for m in MISSIONEN:
        for k in m["faehigkeiten"] + [ZIEL_FAEHIGKEIT[z] for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT and m["typ"] in ("ton", "mix")]:
            aus.setdefault(k, m["region"])
    return aus


FAEHIGKEIT_REGION = _faehigkeit_region()


def stand(ordner):
    d = lade(ordner)
    return {
        "regionen": REGIONEN,
        "missionen": [dict(m, frei=frei(d, m), geschafft=m["id"] in d["missionen"], bestehen=bestehen(m),
                           abschluesse=d["missionen"].get(m["id"], {}).get("abschluesse", 0)) for m in MISSIONEN],
        "faehigkeiten": [{"id": k, "name": n, "status": status(d["faehigkeiten"].get(k)), "region": FAEHIGKEIT_REGION.get(k),
                          **{f: d["faehigkeiten"].get(k, {}).get(f, 0) for f in ("versuche", "treffer", "runden")}}
                         for k, n in FAEHIGKEITEN.items()],
        "punkte": d["punkte"], "mikro": d["mikro"], "naechste": naechste(d), "regel": REGEL,     # 8.0.181: regel für Balken
        "zuletzt": max([x["zuletzt"] for x in list(d["faehigkeiten"].values()) + list(d["missionen"].values()) if isinstance(x.get("zuletzt"), str)],
                       default=None),                                    # 8.0.176: letzte Übung (Elternbereich)
    }


def _zahl(x, hoechst):
    if not isinstance(x, int) or isinstance(x, bool) or not 0 <= x <= hoechst:
        raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
    return x


def tagesmission(ordner, tag):
    """9.0.6: die Mission des Tages. An geraden Tagen die nächste neue, sonst eine geschaffte zum Auffrischen (aus dem Datum
    berechnet, kein Zufall). Einmal festgelegt, bleibt sie den ganzen Tag; ``ergebnis`` merkt, wenn sie geschafft ist."""
    d = lade(ordner)
    q = d.get("tagesmission") or {}
    if q.get("tag") != tag.isoformat() or q.get("id") not in MISSION:
        fertig = [m for m in MISSIONEN if m["id"] in d["missionen"]]
        neu = next((m for m in MISSIONEN if m["id"] not in d["missionen"] and frei(d, m)), None)
        n = tag.toordinal()
        m = neu if neu and (n % 2 == 0 or not fertig) else fertig[n % len(fertig)]
        q = d["tagesmission"] = {"tag": tag.isoformat(), "id": m["id"], "neu": m is neu, "geschafft": False}
        try:
            _speichere(ordner, d)
        except OSError as fehler:                      # Karte voll: Anzeigen geht trotzdem
            log.warning("Bass-Mission des Tages nicht gemerkt: %s", fehler)
    return {"id": q["id"], "titel": MISSION[q["id"]]["titel"], "neu": bool(q.get("neu")), "geschafft": bool(q.get("geschafft"))}


def ergebnis(ordner, mission_id, treffer, versuche, je_ziel, heute):
    """Eine gespielte Runde eintragen. je_ziel = {"E": [treffer, versuche], ...} (nur Ton-Missionen).
    Rückgabe (geschafft, erstes_mal, punkte_neu, sticker_id oder None)."""
    m = MISSION.get(mission_id) if isinstance(mission_id, str) else None
    if not m:
        raise ValueError("Diese Mission gibt es nicht.")
    d = lade(ordner)
    if not frei(d, m):
        raise ValueError("Diese Mission ist noch nicht freigeschaltet.")
    hoechst = aufgaben(m) * 6                          # Fehlversuche sind erlaubt, aber nicht beliebig viele
    versuche = _zahl(versuche, hoechst)
    treffer = _zahl(treffer, min(versuche, aufgaben(m)))
    ziele = {z for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT}
    if m["typ"] == "rhythmus" and m.get("ziel") in ZIEL_FAEHIGKEIT:
        ziele = set()                                  # Rhythmus: die Saite steckt in den Fähigkeiten der Mission
    je = {}
    if not isinstance(je_ziel, dict) or set(je_ziel) - ziele:
        raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
    for z, paar in je_ziel.items():
        if not isinstance(paar, list) or len(paar) != 2:
            raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
        v = _zahl(paar[1], versuche)
        je[z] = (_zahl(paar[0], min(v, m["ziele"].count(z))), v)
    tag = heute.isoformat()

    def zaehle(k, t, v):
        f = d["faehigkeiten"].setdefault(k, {"versuche": 0, "treffer": 0, "runden": 0})
        f["versuche"] = min(10 ** 6, f.get("versuche", 0) + v)
        f["treffer"] = min(10 ** 6, f.get("treffer", 0) + t)
        if t > 0:
            f["runden"] = f.get("runden", 0) + 1
        f["zuletzt"] = tag

    for k in m["faehigkeiten"]:
        zaehle(k, treffer, versuche)
    for z, (t, v) in je.items():
        zaehle(ZIEL_FAEHIGKEIT[z], t, v)

    geschafft = treffer >= bestehen(m)
    erstes, punkte_neu, sticker = False, 0, None
    if geschafft:
        e = d["missionen"].get(m["id"])
        erstes = e is None
        e = d["missionen"].setdefault(m["id"], {"abschluesse": 0})
        e["abschluesse"] += 1
        e["zuletzt"] = tag
        e["beste"] = round(max(e.get("beste", 0), treffer / max(1, versuche)), 2)
        if erstes:
            punkte_neu = m["punkte"]
        elif e.get("punkte_tag") != tag:
            punkte_neu = 2                             # Wiederholen lohnt sich ein bisschen - einmal am Tag
        if punkte_neu:
            e["punkte_tag"] = tag
            d["punkte"] += punkte_neu
        sticker = m.get("sticker")
        q = d.get("tagesmission") or {}
        if q.get("tag") == tag and q.get("id") == m["id"]:
            q["geschafft"] = True
    _speichere(ordner, d)
    log.info("Bass-Abenteuer: %s %d/%d%s", m["id"], treffer, versuche, " geschafft" if geschafft else "")
    return geschafft, erstes, punkte_neu, sticker


def mikro_einmessen(ordner, grund, anschlag, jetzt):
    zahl = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not zahl(grund) or not zahl(anschlag) or not 0 <= grund < 1 or not 0 < anschlag <= 4:
        raise ValueError("Mikro: Messwerte ungültig.")
    if grund <= GRUND_MIN:                             # nach dem Bass-Filter (unter 1 kHz) ist ein ruhiges Zimmer sehr leise
        raise ValueError("In der Stille kam vom Mikro gar nichts an – kurz warten und nochmal.")
    if anschlag < grund * 2 + 0.003:
        raise ValueError("Der Bass war kaum lauter als die Stille. Stell das Mikro näher an den Bass und probier es nochmal.")
    d = lade(ordner)
    d["mikro"] = {"grund": round(float(grund), 5), "anschlag": round(float(anschlag), 5), "zeit": jetzt.isoformat(timespec="minutes")}
    _speichere(ordner, d)
    return d["mikro"]
