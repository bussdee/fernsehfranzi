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

8.0.215: Minuten, in denen das Mikro kein Signal hatte, stehen unter "stumm" (zählen nicht als ruhig). Die Übersicht hat je
Nacht eine Zeitleiste 21–7 Uhr in 10-Minuten-Stücken und eine Zusammenfassung in klaren Worten.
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


def minute_stumm(daten, jetzt):
    """8.0.215: Das Mikro hatte in dieser Minute kein Signal - als „nicht gemessen“ merken."""
    daten = daten if isinstance(daten, dict) else {}
    naechte = daten.setdefault("naechte", {})
    n = naechte.setdefault(nacht_von(jetzt), {"minuten": {}, "stoerungen": []})
    hhmm = jetzt.strftime("%H:%M")
    stumm = n.setdefault("stumm", [])
    if hhmm not in stumm and hhmm not in n["minuten"]:
        stumm.append(hhmm)
    for alt in sorted(naechte)[:-NAECHTE_MAX]:
        del naechte[alt]
    return daten


STUMM_FENSTER_MIN, STUMM_AB = 60, 20     # 8.0.233: 20 stumme Meldungen in einer Stunde (Mikro meldet sich alle 2 min neu)


def stumm_warnung_faellig(daten, jetzt):
    """8.0.233: Liefert das Mikro seit einer Stunde nur Stille (z. B. Regler ganz zugedreht, 15./16.12.2026), einmal je Nacht
    die Eltern warnen. Gibt True zurück und merkt sich die Uhrzeit in der Nacht ("mikro_warnung")."""
    n = (daten.get("naechte") or {}).get(nacht_von(jetzt)) if isinstance(daten, dict) else None
    if not isinstance(n, dict) or n.get("mikro_warnung"):
        return False
    nacht = nacht_von(jetzt)
    ab = jetzt - timedelta(minutes=STUMM_FENSTER_MIN)
    im_fenster = lambda hhmm: ab <= _zeit(nacht, hhmm) <= jetzt   # noqa: E731
    stumm = sum(1 for x in n.get("stumm", []) if im_fenster(x))
    gemessen = any(im_fenster(x) for x in n.get("minuten", {}))
    if stumm >= STUMM_AB and not gemessen:
        n["mikro_warnung"] = jetzt.strftime("%H:%M")
        return True
    return False


LEISTE_AB, LEISTE_BIS, STUECK_MIN = 21, 7, 10          # Zeitleiste 21:00–07:00 in 10-Minuten-Stücken


def tot(eintrag):
    """Pegel genau 0: das Mikro hatte kein Signal (echte Stille misst nie exakt 0) - ältere Nächte bis 8.0.214."""
    return eintrag[0] == 0 and eintrag[1] == 0


def in_nacht(hhmm):
    return int(hhmm[:2]) >= LEISTE_AB or int(hhmm[:2]) < LEISTE_BIS


def _dauer(minuten):
    h, m = divmod(int(minuten), 60)
    return ("%d Std. %d Min." % (h, m) if m else "%d Std." % h) if h else "%d Min." % m


def zeitleiste(n, stufe="mittel"):
    """Je 10 Minuten von 21 bis 7 Uhr: leer (nicht gemessen) · stumm (Mikro ohne Signal) · ruhig · laut · stoerung."""
    stoer = set()
    for s in n.get("stoerungen") or []:
        h, m = (int(x) for x in s.split(":"))
        stoer.add((h, m // STUECK_MIN))
    stumm = set(n.get("stumm") or [])
    aus = []
    for i in range((24 - LEISTE_AB + LEISTE_BIS) * 60 // STUECK_MIN):
        h = (LEISTE_AB + i * STUECK_MIN // 60) % 24
        m0 = (i * STUECK_MIN) % 60
        keys = ["%02d:%02d" % (h, m0 + k) for k in range(STUECK_MIN)]
        gem = [n["minuten"][k] for k in keys if k in n["minuten"] and not tot(n["minuten"][k])]
        if (h, m0 // STUECK_MIN) in stoer:
            art = "stoerung"
        elif any(laut(e, stufe) for e in gem):
            art = "laut"
        elif gem:
            art = "ruhig"
        elif any(k in stumm or (k in n["minuten"] and tot(n["minuten"][k])) for k in keys):
            art = "stumm"
        else:
            art = "leer"
        aus.append({"zeit": "%02d:%02d" % (h, m0), "art": art})
    return aus


def satz(eintrag):
    """Eine Nacht in klaren Worten (für die Eltern)."""
    gemessen, s = eintrag["gemessen"], eintrag["stoerungen"]
    tag = " Dazu %s beim Nickerchen am Tag." % _dauer(eintrag["tag_min"]) if eintrag.get("tag_min") else ""
    if not gemessen:
        if eintrag["stumm"]:
            return "Diese Nacht konnte nicht gemessen werden – das Mikro hatte kein Signal (Regler am Mikro zugedreht oder Stecker locker?)." + tag
        return ("Nachts nicht gemessen." + tag) if tag else "Nichts gemessen."
    teile = []
    if s:
        teile.append("%s lange laut (um %s Uhr) – Franzi hat schlecht geschlafen." % ("Einmal" if len(s) == 1 else "%d-mal" % len(s), ", ".join(s)))
    elif eintrag["laut"]:
        teile.append("Meist ruhig – nur kurz laut (%s), das stört Franzi nicht." % _dauer(eintrag["laut"]))
    else:
        teile.append("Ganz ruhige Nacht.")
    teile.append("Gemessen: %s (%s–%s Uhr)." % (_dauer(gemessen), eintrag["von"], eintrag["bis"]))
    if eintrag["stumm"]:
        teile.append("%s lang hatte das Mikro kein Signal." % _dauer(eintrag["stumm"]))
    if eintrag["abdeckung"] < 60:
        teile.append("⚠️ Nur ein Teil der Nacht ist gemessen – die Zahlen sind unsicher.")
    return " ".join(teile) + tag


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
        echt = {k: e for k, e in n["minuten"].items() if not tot(e)}
        nachts = sorted((k for k in echt if in_nacht(k)), key=lambda k: (int(k[:2]) < 12, k))
        zeiten = nachts
        leiste = zeitleiste(n, stufe)
        nacht_min = len(nachts)
        stumm_min = len(n.get("stumm") or []) + sum(1 for e in n["minuten"].values() if tot(e))
        e = {"nacht": nacht, "gemessen": nacht_min, "laut": sum(1 for k in nachts if laut(echt[k], stufe)),
             "tag_min": len(echt) - nacht_min,
             "stoerungen": [x for x in n["stoerungen"] if in_nacht(x)], "stoerungen_tag": [x for x in n["stoerungen"] if not in_nacht(x)],
             "stumm": stumm_min,
             "von": zeiten[0] if zeiten else None, "bis": zeiten[-1] if zeiten else None,
             "abdeckung": round(100 * nacht_min / ((24 - LEISTE_AB + LEISTE_BIS) * 60)),
             "zeitleiste": leiste,
             "stunden": [{"stunde": h, "gemessen": stunden[h][0], "laut": stunden[h][1]} for h in reihenfolge]}
        e["satz"] = satz(e)
        aus.append(e)
    return aus
