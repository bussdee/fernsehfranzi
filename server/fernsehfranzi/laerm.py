"""8.0.123: Lärm, während Franzi schläft.

Der Fernseher misst nachts sparsam am USB-Mikro (5 Werte je Sekunde, keine Aufnahme) und meldet einmal je Minute:
`pegel` (mittlere Lautstärke 0..1) und `anteil` (Anteil der Messwerte über der eingemessenen Sprech-Schwelle, 0..1).

- **Laute Minute**: anteil ≥ Schwelle der Empfindlichkeit (niedrig 0,5 · mittel 0,3 · hoch 0,15).
- **Störung**: mindestens 5 laute Minuten innerhalb von 15 Minuten (Sebastian 07.12.2026). Ein Krankenwagen, eine Tür,
  ein Husten sind höchstens 1–2 laute Minuten und zählen nie. Nach einer Störung zählt die nächste erst wieder, wenn
  15 Minuten seit ihr vergangen sind.
- Folgen (kern.py): je Störung sinkt Franzis Ruhe; ab 2 Störungen in einer Nacht bekommt sie Schnupfen (harmlos, 24 h,
  höchstens alle 7 Tage - Regeln aus franzi.krank_werden).

Ablage `franzi-laerm.json`: {"naechte": {"JJJJ-MM-TT": {"minuten": {"HH:MM": [pegel, anteil]}, "stoerungen": ["HH:MM"]}}}.
Nacht = Datum des Abends (vor 12 Uhr zählt zum Vortag). Es bleiben die letzten 30 Nächte.
"""
from datetime import datetime, timedelta

STUFEN = {"niedrig": 0.5, "mittel": 0.3, "hoch": 0.15}
FENSTER_MIN = 15
LAUTE_MIN = 5
NAECHTE_MAX = 30
KRANK_AB = 2


def nacht_von(jetzt):
    return (jetzt.date() - timedelta(days=1) if jetzt.hour < 12 else jetzt.date()).isoformat()


def _zeit(nacht, hhmm):
    """Minute als datetime (nach Mitternacht = Folgetag)."""
    tag = datetime.fromisoformat(nacht)
    h, m = (int(x) for x in hhmm.split(":"))
    t = tag.replace(hour=h, minute=m)
    return t + timedelta(days=1) if h < 12 else t


def laut(eintrag, stufe):
    return eintrag[1] >= STUFEN.get(stufe, STUFEN["mittel"])


def minute_melden(daten, jetzt, pegel, anteil, stufe="mittel"):
    """Rückgabe (daten, neue_stoerung). Wirft ValueError bei falschen Werten."""
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1 for x in (pegel, anteil)):
        raise ValueError("Lärm: pegel und anteil 0 bis 1.")
    daten = daten if isinstance(daten, dict) else {}
    naechte = daten.setdefault("naechte", {})
    nacht = nacht_von(jetzt)
    n = naechte.setdefault(nacht, {"minuten": {}, "stoerungen": []})
    hhmm = jetzt.strftime("%H:%M")
    n["minuten"][hhmm] = [round(float(pegel), 3), round(float(anteil), 3)]
    for alt in sorted(naechte)[:-NAECHTE_MAX]:
        del naechte[alt]
    neu = False
    if laut(n["minuten"][hhmm], stufe):
        ab = jetzt - timedelta(minutes=FENSTER_MIN - 1)
        anzahl = sum(1 for k, e in n["minuten"].items() if laut(e, stufe) and ab.replace(second=0, microsecond=0) <= _zeit(nacht, k) <= jetzt)
        letzte = n["stoerungen"][-1] if n["stoerungen"] else None
        frei = letzte is None or jetzt - _zeit(nacht, letzte) >= timedelta(minutes=FENSTER_MIN)
        if anzahl >= LAUTE_MIN and frei:
            n["stoerungen"].append(hhmm)
            neu = True
    return daten, neu


def uebersicht(daten, stufe="mittel"):
    """Für die Eltern: je Nacht (neueste zuerst) gemessene/laute Minuten, Störungen und laute Minuten je Stunde."""
    aus = []
    for nacht, n in sorted(((daten or {}).get("naechte") or {}).items(), reverse=True):
        stunden = {}
        for k, e in n["minuten"].items():
            h = k[:2]
            stunden.setdefault(h, [0, 0])
            stunden[h][0] += 1
            stunden[h][1] += 1 if laut(e, stufe) else 0
        reihenfolge = sorted(stunden, key=lambda h: (int(h) < 12, int(h)))
        aus.append({"nacht": nacht, "gemessen": len(n["minuten"]), "laut": sum(v[1] for v in stunden.values()),
                    "stoerungen": list(n["stoerungen"]),
                    "stunden": [{"stunde": h, "gemessen": stunden[h][0], "laut": stunden[h][1]} for h in reihenfolge]})
    return aus
