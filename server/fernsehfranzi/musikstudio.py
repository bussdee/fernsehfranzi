"""FernsehFranzi 8.1 - Mein Musikstudio: ein Ort für alles Musikalische.

Eine Kachel („🎵 Mein Musikstudio“) statt vieler: Von der Startseite des Studios geht es ins Bass-Abenteuer (mit dem
Songbuch), zum Singen (Karaoke), zum Takte-Bauen (Tonstudio), ins Liederbuch und zu den Auftritten. Die Teile bleiben
eigene Apps im Katalog - Zeitkonto, Sperrzeiten, Erst-dann und Statistik zählen weiter je Teil, Sprachbefehle und
Deep-Links (#spiel-…) öffnen sie direkt. Auf der Startseite stehen sie nicht mehr (Kachel-Feld ``im_studio``).

„Meine Musik“ sammelt, was das Kind selbst gemacht hat: Auftritte, eigene Lieder (Liederbuch), gespeicherte Takte, große
Lieder und Mikro-Aufnahmen aus dem Tonstudio. Das Kind kann alles anhören; löschen darf es hier nicht selbst, es bittet
die Eltern darum (Telegram mit Knöpfen ``x:<nr>:j|n`` und Elternbereich → „Meine Musik“).
Datei: <daten>/musik-bitten.json {"naechste": n, "bitten": [{"nr", "art", "id", "titel", "zeit"}]}
"""
import os
import re

from . import daten as daten_mod

STUDIO_ID = "spiel-musikstudio"
STUDIO_SPRACHNAMEN = ("musik studio", "musikstudio", "tonstudio", "ton studio")       # dazu der Kachelname „Mein Musikstudio“
# (App-ID, Teil, Sprechnamen) - Reihenfolge = Reihenfolge auf der Studio-Startseite
TEILE = (
    ("spiel-bassabenteuer", "bass", ("bass",)),                 # Kachelnamen (Bass-Abenteuer, Karaoke, Takte bauen) gelten auch
    ("spiel-karaoke", "singen", ("singen",)),
    ("spiel-lieder", "takte", ("takte bauen",)),
)
TEIL_IDS = tuple(t[0] for t in TEILE)
ARTEN = ("auftritt", "lied", "takt", "song", "aufnahme")
DATEI = "musik-bitten.json"
BITTEN_MAX = 40
KENNUNG = {"auftritt": re.compile(r"t[0-9a-f]{10}"), "lied": re.compile(r"l[0-9a-f]{10}"),
           "takt": re.compile(r"l[0-9]{1,4}"), "song": re.compile(r"s[0-9]{1,4}"), "aufnahme": re.compile(r"a[0-9]{1,4}"),
           "projekt": re.compile(r"p[0-9]{1,6}")}
ART_NAME = {"auftritt": "Auftritt", "lied": "eigenes Lied", "takt": "Takt", "song": "Lied aus Takten", "aufnahme": "Geräusch", "projekt": "ganzes Lied"}


def sprachnamen(app_id):
    if app_id == STUDIO_ID:
        return list(STUDIO_SPRACHNAMEN)
    return next((list(t[2]) for t in TEILE if t[0] == app_id), [])


def pruefe(art, kennung):
    """(art, kennung) oder ValueError - nur Kennungen in der Form der jeweiligen Ablage."""
    art, kennung = str(art or ""), str(kennung or "")
    if art not in KENNUNG or not KENNUNG[art].fullmatch(kennung):
        raise ValueError("Das gibt es in deiner Musik nicht.")
    return art, kennung


def _pfad(wurzel):
    return os.path.join(wurzel, DATEI)


def _lade(wurzel):
    roh = daten_mod.lies_json(_pfad(wurzel), None)
    if not isinstance(roh, dict):
        return {"naechste": 1, "bitten": []}
    bitten = [b for b in roh.get("bitten") or [] if isinstance(b, dict) and isinstance(b.get("nr"), int)
              and b.get("art") in KENNUNG and KENNUNG[b["art"]].fullmatch(str(b.get("id", "")))]
    naechste = roh.get("naechste") if isinstance(roh.get("naechste"), int) else 1
    return {"naechste": max([naechste] + [b["nr"] + 1 for b in bitten]), "bitten": bitten}


def bitten(wurzel):
    return _lade(wurzel)["bitten"]


def bitte_stellen(wurzel, art, kennung, titel, jetzt):
    """Das Kind bittet, etwas zu löschen. Rückgabe (bitte, neu?) - eine Bitte je Stück."""
    art, kennung = pruefe(art, kennung)
    d = _lade(wurzel)
    alt = next((b for b in d["bitten"] if b["art"] == art and b["id"] == kennung), None)
    if alt:
        return alt, False
    if len(d["bitten"]) >= BITTEN_MAX:
        raise ValueError("Mama oder Papa haben noch so viele Bitten offen – frag sie einfach direkt.")
    b = {"nr": d["naechste"], "art": art, "id": kennung, "titel": " ".join(str(titel or "").split())[:60] or ART_NAME[art],
         "zeit": jetzt.isoformat(timespec="seconds")}
    d["bitten"].append(b)
    d["naechste"] += 1
    daten_mod.schreibe_json(_pfad(wurzel), d)
    return b, True


def bitte_nehmen(wurzel, nr):
    """Bitte entfernen (beantwortet) - die Bitte oder None, wenn es sie nicht (mehr) gibt."""
    d = _lade(wurzel)
    b = next((x for x in d["bitten"] if x["nr"] == nr), None)
    if b:
        d["bitten"] = [x for x in d["bitten"] if x is not b]
        daten_mod.schreibe_json(_pfad(wurzel), d)
    return b


def aufraeumen(wurzel, vorhanden):
    """Bitten zu Stücken, die es nicht mehr gibt (anders gelöscht), fallen weg. vorhanden = {(art, id)}."""
    d = _lade(wurzel)
    rest = [b for b in d["bitten"] if (b["art"], b["id"]) in vorhanden]
    if len(rest) != len(d["bitten"]):
        d["bitten"] = rest
        daten_mod.schreibe_json(_pfad(wurzel), d)
    return rest


def eintraege(auftritte, liederbuch, takte, songs, aufnahmen):
    """Alles, was das Kind gemacht hat, als eine Liste (neueste zuerst). Jeder Eintrag: art, id, titel, zeit und was
    zum Anhören nötig ist (url bzw. Takte)."""
    aus = []
    for t in auftritte:
        aus.append({"art": "auftritt", "id": t["id"], "titel": t.get("titel") or "Mein Auftritt", "zeit": t.get("zeit", ""),
                    "sekunden": t.get("sekunden", 0), "url": "/api/auftritt-audio?id=" + t["id"]})
    for l in liederbuch:                                       # Einträge aus Hub.band_karaoke() mit id „lb-…“
        aus.append({"art": "lied", "id": l["id"][3:], "titel": l.get("eigen_titel") or l["titel"], "zeit": l.get("zeit", ""),
                    "url": l["url"], "text": l.get("text", ""), "marken": l.get("marken") or []})
    for l in takte:
        aus.append({"art": "takt", "id": l["id"], "titel": l.get("name") or "Mein Takt", "zeit": l.get("zeit", ""),
                    "tempo": l.get("tempo"), "spuren": l.get("spuren") or []})
    namen = {l["id"] for l in takte}
    for s in songs:
        aus.append({"art": "song", "id": s["id"], "titel": s.get("name") or "Mein großes Lied", "zeit": s.get("zeit", ""),
                    "folge": [t for t in s.get("folge") or [] if t in namen]})
    for a in aufnahmen:
        aus.append({"art": "aufnahme", "id": a["id"], "titel": a.get("name") or "Aufnahme", "zeit": a.get("zeit", ""),
                    "bild": a.get("bild") or "🎙", "sekunden": a.get("sekunden", 0), "url": "/api/lieder/aufnahme?id=" + a["id"]})
    aus.sort(key=lambda x: x["zeit"], reverse=True)
    return aus
