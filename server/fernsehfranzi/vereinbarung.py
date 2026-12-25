"""FernsehFranzi 9 (P11) - Vereinbarung: Regeln, die Eltern und jugendliche Person zusammen festhalten.

Beide Seiten können einen Vorschlag machen. Es gilt immer nur, was beide bestätigt haben; bis dahin bleibt die alte Fassung stehen.
Wer vorschlägt, stimmt damit zu, die andere Seite bestätigt am eigenen Platz (Eltern-Seite mit PIN, Fernseher im Profil der Person).
Die Vereinbarung ist ein Text für euch beide. Sie stellt nichts am Gerät um; Zeiten und Freigaben stehen in den Einstellungen.

Personen-Feld ``vereinbarung`` in einstellungen.json (nur Stufe „jugend“; bleibt bei anderer Stufe liegen):
    {"nr": 4, "gilt": {"regeln": ["…"], "seit": "…"} | null, "offen": {"regeln": ["…"], "von": "eltern"|"jugend", "zeit": "…"} | null,
     "verlauf": [{"regeln": ["…"], "seit": "…", "bis": "…"}]}
``nr`` zählt jede Änderung. Wer antwortet, schickt die gesehene Nummer mit: Niemand bestätigt etwas, das er nicht gelesen hat.
"""
FELD = "vereinbarung"
STUFEN = ("jugend",)
SEITEN = ("eltern", "jugend")
REGELN_MAX, TEXT_MAX, VERLAUF_MAX = 12, 120, 20
VERALTET = "Die Vereinbarung hat sich gerade geändert. Bitte noch einmal ansehen."


def _regeln(roh):
    if not isinstance(roh, list) or not all(isinstance(r, str) for r in roh):
        raise ValueError("Regeln müssen Text sein.")
    aus = list(dict.fromkeys(t for t in (" ".join("".join(z if z.isprintable() else " " for z in r).split()) for r in roh) if t))
    if len(aus) > REGELN_MAX:
        raise ValueError("Höchstens %d Regeln." % REGELN_MAX)
    if any(len(r) > TEXT_MAX for r in aus):
        raise ValueError("Eine Regel hat höchstens %d Zeichen." % TEXT_MAX)
    return aus


def lesen(roh):
    """Gespeichertes in fester Form. Kaputte Teile fallen weg, statt die Seite zu verhindern."""
    roh = roh if isinstance(roh, dict) else {}

    def fassung(f, *felder):
        try:
            return dict({k: str(f[k]) for k in felder}, regeln=_regeln(f["regeln"]))
        except (KeyError, TypeError, ValueError):
            return None
    offen = fassung(roh.get("offen"), "von", "zeit")
    nr = roh.get("nr")
    return {"nr": nr if isinstance(nr, int) and not isinstance(nr, bool) and nr >= 0 else 0, "gilt": fassung(roh.get("gilt"), "seit"),
            "offen": offen if offen and offen["von"] in SEITEN else None,
            "verlauf": [f for f in (fassung(x, "seit", "bis") for x in (roh.get("verlauf") if isinstance(roh.get("verlauf"), list) else [])) if f][-VERLAUF_MAX:]}


def fuer(roh, seite):
    """Stand für eine Seite, mit den Änderungen des Vorschlags gegenüber dem, was gilt."""
    v = lesen(roh)
    alt = v["gilt"]["regeln"] if v["gilt"] else []
    if v["offen"]:
        neu = v["offen"]["regeln"]
        v["offen"] = dict(v["offen"], meiner=v["offen"]["von"] == seite, neu=[r for r in neu if r not in alt], weg=[r for r in alt if r not in neu])
    return dict(v, grenzen={"regeln": REGELN_MAX, "zeichen": TEXT_MAX})


def handeln(roh, seite, d, jetzt):
    """Eine Aktion einer Seite. Rückgabe: (neuer Stand, Satz für die andere Seite). ``jetzt``: ISO-Zeit."""
    v = lesen(roh)
    aktion = d.get("aktion") if isinstance(d, dict) else None
    if aktion not in ("vorschlagen", "zustimmen", "ablehnen", "zurueckziehen"):
        raise ValueError("Das geht hier nicht.")
    if isinstance(d.get("nr"), bool) or d.get("nr") != v["nr"]:
        raise ValueError(VERALTET)
    wer = "Deine Eltern haben" if seite == "eltern" else "Euer Kind hat"
    gilt = v["gilt"]["regeln"] if v["gilt"] else []
    if aktion == "vorschlagen":
        regeln = _regeln(d.get("regeln"))
        if regeln == gilt:
            raise ValueError("Das ist schon so vereinbart." if gilt else "Bitte zuerst eine Regel eintragen.")
        satz = "%s einen neuen Vorschlag für die Vereinbarung gemacht." % wer
        v["offen"] = {"regeln": regeln, "von": seite, "zeit": jetzt}
    else:
        if not v["offen"]:
            raise ValueError(VERALTET)
        if (v["offen"]["von"] == seite) != (aktion == "zurueckziehen"):
            raise ValueError("Den eigenen Vorschlag bestätigt die andere Seite." if v["offen"]["von"] == seite else "Das geht nur beim eigenen Vorschlag.")
        if aktion == "zustimmen":
            if v["gilt"]:
                v["verlauf"] = (v["verlauf"] + [dict(v["gilt"], bis=jetzt)])[-VERLAUF_MAX:]
            v["gilt"] = {"regeln": v["offen"]["regeln"], "seit": jetzt} if v["offen"]["regeln"] else None
            satz = "%s zugestimmt. Die neue Vereinbarung gilt." % wer if v["gilt"] else "%s zugestimmt. Die Vereinbarung ist aufgehoben." % wer
        elif aktion == "ablehnen":
            satz = "%s dem Vorschlag zur Vereinbarung nicht zugestimmt. Sprecht am besten darüber." % wer
        else:
            satz = "%s den Vorschlag zur Vereinbarung zurückgezogen." % wer
        v["offen"] = None
    v["nr"] += 1
    return v, satz
