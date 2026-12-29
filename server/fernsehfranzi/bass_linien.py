"""8.0.192: Eigene Bass-Linien der Eltern (Elternbereich → Bass-Abenteuer → 🎼 Eigene Linien).

Die Eltern setzen Töne in einem Raster (vier Saiten × Schritte) oder fügen eine Bass-Tabulatur als Text ein. Am
Fernseher spielt Franzi die Linie mit Metronom und Noten-Bahn. Gespeichert in ``bass_linien.json`` im Datenordner –
nie im Repository: Lieder, die die Familie hier einträgt, bleiben privat auf dem Gerät.

Linie: {"id": "l1", "titel": str ≤ 40, "tempo": 40–160 (Schläge je Minute), "teilung": 1 | 2 | 4 (Schritte je Schlag),
        "schritte": [[saite, bund] | null, …] (1–128), "zeit": ISO}
8.0.200: ``teilung`` - Achtel (2) und Sechzehntel (4) aus der Tabulatur; ohne Angabe 1 (wie bisher: ein Schritt je Schlag).
"""
import os
import re

from . import daten

DATEI = "bass_linien.json"
LINIEN_MAX = 40
SCHRITTE_MAX = 128                                      # 8.0.200: 8 Takte in Sechzehnteln
TEILUNGEN = (1, 2, 4)
BUND_MAX = 12
SAITEN = ("E", "A", "D", "G")
TEMPO = (40, 160)
TOENE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "H"]
LEER = {"E": 4, "A": 9, "D": 2, "G": 7}                 # Tonnummer der leeren Saite (C = 0)


def ton(saite, bund):
    """Name des Tons auf Saite + Bund (H statt B, wie in der Schule)."""
    return TOENE[(LEER[saite] + bund) % 12]


# 8.0.229: eingebaute Kinderlieder (gemeinfreie Volkslieder, nur die Melodie) - immer in „Meine Songs“, nicht änderbar.
# C-Dur auf A-, D- und G-Saite: tiefes G = E3, C = A3, D = D0, E = D2, F = D3, G = G0, A = G2, H = G4. Ein Zeichen je Schritt,
# "." = Pause (bei Teilung 1 eine Viertel, bei Teilung 2 eine Achtel).
_GRIFF = {"g": ["E", 3], "a": ["A", 0], "h": ["A", 2], "c": ["G", 5], "C": ["A", 3], "D": ["D", 0], "E": ["D", 2], "F": ["D", 3], "G": ["G", 0], "A": ["G", 2], "H": ["G", 4]}
_LIEDER = [
    ("k1", "Alle meine Entchen", 90, 1, "CDEF G.G. AAAA G... AAAA G... FFFF E.E. DDDD C..."),
    ("k2", "Hänschen klein", 100, 1, "GEE. FDD. CDEF GGG. GEE. FDD. CEGG C..."),
    ("k3", "Morgen kommt der Weihnachtsmann", 90, 1, "CCGG AAG. FFEE DDC. GGFF EED. GGFF EED. CCGG AAG. FFEE DDC."),
    ("k4", "Bruder Jakob", 80, 2, "C.D.E.C. C.D.E.C. E.F.G... E.F.G... GAGFE.C. GAGFE.C. C.g.C... C.g.C..."),
    # 9.1: mehr zum Mitspielen (alle gemeinfrei: Volkslieder, Beethoven, Pierpont 1857)
    ("k5", "Mary hat ein kleines Lamm", 90, 1, "EDCD EEE. DDD. EGG. EDCD EEEE DDED C..."),
    ("k6", "Summ, summ, summ", 76, 2, "G.F.E... DEFDC... EFGEDEFD EFGEDEFD G.F.E... DEFDC..."),
    ("k7", "Old MacDonald", 100, 1, "GGGD EED. HHAA G..D GGGD EED. HHAA G..."),
    ("k8", "Kuckuck, Kuckuck", 96, 1, "GE. GE. DCD C.. DDE FD. EEF GE. GE. GE. FED C..", 3),
    ("k9", "Au clair de la lune", 90, 1, "CCCD E.D. CEDD C... CCCD E.D. CEDD C... DDDD a.a. DCha g... CCCD E.D. CEDD C..."),
    ("k10", "London Bridge", 96, 1, "GAGF EFG. DEF. EFG. GAGF EFG. D.G. EC.."),
    ("k11", "Oh When the Saints", 110, 1, ".CEF G... .CEF G... .CEF G.E. C.E. D... .EED C..C E.GG F... ..EF G.E. C.D. C..."),
    ("k12", "Ode an die Freude", 90, 2, "E.E.F.G. G.F.E.D. C.C.D.E. E..DD... E.E.F.G. G.F.E.D. C.C.D.E. D..CC... D.D.E.C. D.EFE.C. D.EFE.D. C.D.g... E.E.F.G. G.F.E.D. C.C.D.E. D..CC..."),
    ("k13", "Jingle Bells", 96, 2, "E.E.E... E.E.E... E.G.C..D E....... F.F.F..F F.E.E.EE E.D.D.E. D...G... E.E.E... E.E.E... E.G.C..D E....... F.F.F..F F.E.E.EE G.G.F.D. C......."),
]
LIEDER = [{**({"takt": mehr[0]} if mehr else {}), "id": lid, "titel": titel, "tempo": tempo, "teilung": teilung,
           "schritte": [_GRIFF[z] if z != "." else None for z in noten.replace(" ", "").rstrip(".")]} for lid, titel, tempo, teilung, noten, *mehr in _LIEDER]


def lade(ordner):
    roh = daten.lies_json(daten_pfad(ordner), None)
    return roh.get("linien", []) if isinstance(roh, dict) else []


def daten_pfad(ordner):
    return os.path.join(ordner, DATEI)


def pruefe(linie):
    """Prüft eine Linie und gibt sie bereinigt zurück (ValueError mit verständlichem Text)."""
    if not isinstance(linie, dict):
        raise ValueError("Linie fehlt.")
    titel = " ".join(str(linie.get("titel") or "").split())[:40]
    if not titel:
        raise ValueError("Bitte einen Namen für die Linie eingeben.")
    tempo = linie.get("tempo")
    if not isinstance(tempo, int) or isinstance(tempo, bool) or not TEMPO[0] <= tempo <= TEMPO[1]:
        raise ValueError("Tempo: %d bis %d Schläge pro Minute." % TEMPO)
    teilung = linie.get("teilung", 1)
    if teilung not in TEILUNGEN or isinstance(teilung, bool):
        raise ValueError("Teilung: 1 (Viertel), 2 (Achtel) oder 4 (Sechzehntel) Schritte je Schlag.")
    schritte = linie.get("schritte")
    if not isinstance(schritte, list) or not 1 <= len(schritte) <= SCHRITTE_MAX:
        raise ValueError("Eine Linie hat 1 bis %d Schritte." % SCHRITTE_MAX)
    sauber = []
    for s in schritte:
        if s is None:
            sauber.append(None)
            continue
        if (not isinstance(s, list) or len(s) != 2 or s[0] not in SAITEN or not isinstance(s[1], int)
                or isinstance(s[1], bool) or not 0 <= s[1] <= BUND_MAX):
            raise ValueError("Jeder Schritt ist leer oder Saite E/A/D/G mit Bund 0–%d." % BUND_MAX)
        sauber.append([s[0], s[1]])
    if not any(sauber):
        raise ValueError("Die Linie hat noch keinen Ton.")
    while sauber and sauber[-1] is None:                # Pausen am Ende sind überflüssig
        sauber.pop()
    lid = linie.get("id")
    if lid is not None and (not isinstance(lid, str) or not re.fullmatch(r"l[0-9]{1,4}", lid)):
        raise ValueError("Unbekannte Linie.")
    return {"id": lid, "titel": titel, "tempo": tempo, "teilung": teilung, "schritte": sauber}


def speichern(ordner, linie, jetzt):
    neu = pruefe(linie)
    linien = lade(ordner)
    if neu["id"]:
        alt = next((x for x in linien if x["id"] == neu["id"]), None)
        if not alt:
            raise ValueError("Diese Linie gibt es nicht mehr.")
        alt.update(neu, zeit=jetzt.isoformat(timespec="seconds"))
    else:
        if len(linien) >= LINIEN_MAX:
            raise ValueError("Höchstens %d eigene Linien – bitte erst eine löschen." % LINIEN_MAX)
        nummern = [int(x["id"][1:]) for x in linien]
        neu["id"] = "l%d" % (max(nummern, default=0) + 1)
        neu["zeit"] = jetzt.isoformat(timespec="seconds")
        linien.append(neu)
    daten.schreibe_json(daten_pfad(ordner), {"linien": linien})
    return neu["id"]


def loeschen(ordner, lid):
    linien = lade(ordner)
    rest = [x for x in linien if x["id"] != lid]
    if len(rest) == len(linien):
        raise ValueError("Diese Linie gibt es nicht mehr.")
    daten.schreibe_json(daten_pfad(ordner), {"linien": rest})


def fuer_tv(ordner, dazu=()):
    """Für das Bass-Abenteuer: wie eine Rhythmus-Mission (Muster, Ton je Schritt, Griffe). 8.0.229: danach die Kinderlieder.
    8.1: dazu = weitere Linien (die Stufen der Band-Songs, mit "band": True - sie stehen nicht unter „Meine Songs“)."""
    aus = []
    for x in lade(ordner) + LIEDER + list(dazu):
        toene = [ton(*s) if s else "-" for s in x["schritte"]]
        griffe = {}
        for s in x["schritte"]:
            if s:
                griffe.setdefault(ton(*s), s)
        aus.append({"id": x["id"], "titel": x["titel"], "tempo": x["tempo"], "teilung": x.get("teilung", 1), "muster": "".join("x" if s else "." for s in x["schritte"]),
                    "toene": toene, "griffe": griffe, "schritte": x["schritte"], "eingebaut": x in LIEDER, **({"band": True} if x.get("band") else {}), **({"takt": x["takt"]} if x.get("takt") else {})})
    return aus


for _l in LIEDER:                                       # dieselben Regeln wie für die Linien der Eltern
    assert pruefe(dict(_l, id=None))["schritte"] == _l["schritte"], _l["titel"]
