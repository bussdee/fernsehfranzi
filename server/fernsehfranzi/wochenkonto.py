"""FernsehFranzi 9 (P11) - Wochenkonto: Bildschirmzeit für die ganze Woche, die sich Jugendliche selbst einteilen.

Die Eltern legen Minuten für die Woche (Montag bis Sonntag) und einen Höchstwert je Tag fest. Sperrzeiten (Bettzeit, Schule), App-Limits
und Zusatzzeit gelten weiter wie immer. Ab Werk aus, wirkt nur in der Stufe „jugend“; sonst gelten die Tagesregeln unverändert.

So wird gerechnet: Das Zeitkonto (zeitkonto.py) bleibt die eine Stelle, die zählt und sperrt. Nur die Grundzeit des Tages kommt bei
einem Wochenkonto von hier: das Kleinere aus Höchstwert des Tages und Rest der Woche. Verbraucht ist, was an den übrigen Tagen
derselben Woche abging, ohne geschenkte und verdiente Zeit. Das Buch dafür steht als ``wochen_s`` {Tag: Sekunden} im Zustand des
Zeitkontos und überlebt so Neustart, Mitternacht und eine Uhr, die kurz falsch ging. Gerechnet wird mit Kalendertagen, deshalb
ändert die Zeitumstellung nichts.

Einstellung ``wochenkonto`` der Person (nicht in ``zeit``: unbekannte Zeitregeln nimmt 8.x nach einem Rückweg nicht an):
{"aktiv": bool, "woche_min": Minuten, "tag_max_min": {"schultag": Minuten, "frei": Minuten}, "teile": bool}
``teile``: eigene Tagesgrenzen für Spiele, Internet und Filme gelten weiter.
"""
from datetime import date, timedelta

FELD = "wochenkonto"
BUCH = "wochen_s"
STUFEN = ("jugend",)
VORGABE = {"aktiv": False, "woche_min": 840, "tag_max_min": {"schultag": 120, "frei": 240}, "teile": True}
BUCH_TAGE = 70                      # so viele Tage bleiben stehen (zehn Wochen Verlauf)
WOCHEN_ZEIGEN = 5


def _minuten(wert, hoechstens):
    return isinstance(wert, int) and not isinstance(wert, bool) and 0 <= wert <= hoechstens


def pruefe(wert):
    """Angaben der Eltern -> vollständige Einstellung; ValueError mit verständlichem Text."""
    if not isinstance(wert, dict) or set(wert) - set(VORGABE):
        raise ValueError("Wochenkonto: unbekannte Angaben.")
    neu = dict(VORGABE, tag_max_min=dict(VORGABE["tag_max_min"]), **{k: v for k, v in wert.items() if k != "tag_max_min"})
    tag = wert.get("tag_max_min", {})
    if not isinstance(tag, dict) or set(tag) - {"schultag", "frei"}:
        raise ValueError("Wochenkonto: Höchstwert je Tag fehlt.")
    neu["tag_max_min"].update(tag)
    if not isinstance(neu["aktiv"], bool) or not isinstance(neu["teile"], bool):
        raise ValueError("Wochenkonto: an oder aus.")
    if not _minuten(neu["woche_min"], 7 * 1440):
        raise ValueError("Wochenkonto: 0 bis 10080 Minuten in der Woche.")
    if not all(_minuten(m, 1440) for m in neu["tag_max_min"].values()):
        raise ValueError("Höchstwert je Tag: 0 bis 1440 Minuten.")
    return neu


def einstellungen(wert):
    """Gespeichertes lesen. Unbrauchbares heißt: kein Wochenkonto, es gelten die Tagesregeln."""
    try:
        return pruefe(wert if wert is not None else {})
    except ValueError:
        return pruefe({})


def gilt(stufe, wert):
    """Die Einstellung, wenn das Wochenkonto für diese Person wirkt, sonst None."""
    if stufe not in STUFEN or not wert:
        return None
    e = einstellungen(wert)
    return e if e["aktiv"] else None


# ---------------------------------------------------------------- Kalender und Buch
def montag(tag):
    return tag - timedelta(days=tag.weekday())


def tage(tag):
    return [montag(tag) + timedelta(days=i) for i in range(7)]


def buch(zustand):
    """{Tag: Sekunden} - Unbrauchbares fällt heraus."""
    roh = zustand.get(BUCH)
    aus = {}
    for t, s in (roh.items() if isinstance(roh, dict) else ()):
        try:
            date.fromisoformat(t)
            aus[t] = max(0, int(s))
        except (TypeError, ValueError):
            continue
    return aus


def gebucht_s(zustand, tag):
    """Schon gebuchte Sekunden der Woche von ``tag`` (der laufende Tag steht erst nach Mitternacht im Buch)."""
    b = buch(zustand)
    return sum(b.get(t.isoformat(), 0) for t in tage(tag))


def grund_s(e, zustand, tag, tag_max_s):
    """Grundzeit dieses Tages in Sekunden."""
    schon = buch(zustand).get(tag.isoformat(), 0)          # nur wenn die Uhr zwischendurch auf einem anderen Tag stand
    return max(0, min(tag_max_s - schon, e["woche_min"] * 60 - gebucht_s(zustand, tag)))


def buchen(b, tag, sekunden):
    """Neues Buch mit diesem Tag. Gekürzt wird nach Anzahl, nicht nach Datum: Eine Uhr, die kurz in der Zukunft stand, löscht sonst
    die laufende Woche."""
    neu = dict(b)
    neu[tag.isoformat()] = neu.get(tag.isoformat(), 0) + max(0, int(sekunden))
    return dict(sorted(neu.items())[-BUCH_TAGE:])


def nachtragen(zustand, heute, woche):
    """Beim Einschalten mitten in der Woche zählt mit, was seit Montag schon genutzt wurde (``woche``: Inhalt von woche.json)."""
    b = buch(zustand)
    for t in tage(heute):
        if t < heute and t.isoformat() not in b and isinstance((woche or {}).get(t.isoformat()), dict):
            minuten = woche[t.isoformat()].get("genutzt_min", 0)
            b[t.isoformat()] = minuten * 60 if _minuten(minuten, 1440) else 0
    zustand[BUCH] = b


# ---------------------------------------------------------------- Anzeige
def bettzeit(regeln):
    """Die Nachtruhe aus den Sperrzeiten: {von, bis, von_frei, bis_frei} oder None."""
    s = next((s for s in regeln.get("sperrzeiten") or [] if s.get("nacht")), None)
    return s and {"von": s["von"], "bis": s["bis"], "von_frei": s.get("von_frei") or s["von"], "bis_frei": s.get("bis_frei") or s["bis"]}


def _dauer(minuten):
    h, m = divmod(minuten, 60)
    return " ".join(x for x in ("%d Std." % h if h else "", "%d Min." % m if m or not h else "") if x)


def meldung(alt, neu):
    """Was die Person über eine Änderung erfährt - "" wenn sich für sie nichts ändert."""
    if not neu["aktiv"]:
        return "Dein Wochenkonto ist aus. Es gelten wieder die Tageszeiten." if alt["aktiv"] else ""
    return "%s: %s in der Woche, höchstens %s an Schultagen und %s an freien Tagen." % (
        "Dein Wochenkonto hat neue Zeiten" if alt["aktiv"] else "Du hast jetzt ein Wochenkonto", _dauer(neu["woche_min"]),
        _dauer(neu["tag_max_min"]["schultag"]), _dauer(neu["tag_max_min"]["frei"]))


def stand(konto, jetzt):
    """Alles für Fernseher und Eltern - None, wenn kein Wochenkonto gilt."""
    e = konto.woche()
    if not e:
        return None
    z, heute = konto._tag(jetzt), jetzt.date()
    b = buch(z)
    b[heute.isoformat()] = b.get(heute.isoformat(), 0) + konto.tag_verbraucht_s(z)
    genutzt = sum(b.get(t.isoformat(), 0) for t in tage(heute))
    wochen = []
    for n in range(WOCHEN_ZEIGEN - 1, 0, -1):
        start = montag(heute) - timedelta(weeks=n)
        if any(t.isoformat() in b for t in tage(start)):
            wochen.append({"montag": start.isoformat(), "min": sum(b.get(t.isoformat(), 0) for t in tage(start)) // 60})
    grund_rest = max(0, konto._grund_s(heute, jetzt) - konto.tag_verbraucht_s(z))
    return {"woche_min": e["woche_min"], "genutzt_min": genutzt // 60, "rest_min": max(0, e["woche_min"] * 60 - genutzt) // 60,
            "tag_max_min": e["tag_max_min"], "tag_max_heute": konto.tag_max_s(heute, jetzt) // 60, "heute_min": b[heute.isoformat()] // 60,
            "heute_rest_min": grund_rest // 60, "teile": e["teile"], "ohne_limit": bool(z.get("ohne_limit")),
            "tage": [{"tag": t.isoformat(), "min": b.get(t.isoformat(), 0) // 60, "hoechstens": konto.tag_max_s(t) // 60,
                      "heute": t == heute, "kommt": t > heute} for t in tage(heute)], "wochen": wochen}
