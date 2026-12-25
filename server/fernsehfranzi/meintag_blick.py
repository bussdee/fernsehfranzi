"""FernsehFranzi 9 - Mein Tag auf einen Blick: Termine von heute, Morgen-Blick und Abend-Blick.

Nur lesen, nichts speichern: Kalender, Wetter, Klassenkiste und der Stand von Mein Tag werden zusammengefasst. Fällt eine Quelle
aus, fehlt nur ihr Teil - die Listen selbst hängen nie daran.

Einstellung ``meintag_blick`` (je Person, eigenes Feld, damit 8.x das Feld ``meintag`` nach einem Rückweg weiter speichern kann):
    {"morgen": true, "abend": true}
- Morgen-Blick (5 bis 11 Uhr): Wetter, Termine von heute, was heute mitmuss.
- Abend-Blick (ab 18 Uhr): was heute geschafft ist, was morgen ansteht.
Gibt es nichts zu sagen, erscheint kein Blick.
"""
import logging
from datetime import timedelta

from . import kalender, meintag, zeitkonto

log = logging.getLogger("fernsehfranzi.meintag")

VORGABE = {"morgen": True, "abend": True}
MORGENS, ABENDS = range(5, 11), range(18, 24)
WOCHENTAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


def einstellungen(gespeichert):
    e = gespeichert if isinstance(gespeichert, dict) else {}
    return {k: e[k] if isinstance(e.get(k), bool) else v for k, v in VORGABE.items()}


def pruefe(e):
    if not isinstance(e, dict) or set(e) - set(VORGABE) or not all(isinstance(w, bool) for w in e.values()):
        raise ValueError("Morgen-Blick und Abend-Blick: nur an oder aus.")
    return einstellungen(e)


def _sicher(was, tun, sonst):
    """Eine Quelle, die gerade nicht will, darf Mein Tag nie aufhalten."""
    try:
        return tun()
    except Exception as fehler:            # noqa: BLE001
        log.warning("Mein Tag, %s: %s", was, fehler)
        return sonst


def _termine(hub, heute):
    q = hub._kalender_quellen()
    tage = kalender.tage(hub._kalender_eintraege(), heute, heute + timedelta(days=1), q["land"], q["ferien"], q["schultermine"])

    def von(tag):
        return sorted(({"zeit": x.get("zeit") or "", "symbol": x.get("symbol") or "", "titel": x["titel"]}
                       for x in tage.get(tag.isoformat(), []) if x.get("art") != "ferien"), key=lambda x: x["zeit"])
    return von(heute), von(heute + timedelta(days=1))


def _schultag(hub, tag):
    """Stand der Klassenkiste für genau diesen Tag im Format von ``meintag.packliste`` - oder None."""
    stand = (hub.schule.fuer_tv() or {}).get("stand") if hub.schule.bereit() else None
    if not stand:
        return None
    if stand.get("heute") == tag.isoformat():
        return {"datum": stand["heute"], "stunden": stand.get("stunden") or [], "frei": stand.get("frei") or []}
    morgen = stand.get("morgen") or {}
    return dict(morgen) if morgen.get("datum") == tag.isoformat() else None


def faecher(schultag):
    aus = []
    for s in (schultag or {}).get("stunden") or []:
        if not (schultag.get("frei") or s.get("faellt_aus")) and s.get("fach") and s["fach"] not in aus:
            aus.append(s["fach"])
    return aus


def _wetter(hub, tag):
    d = hub.wetter.fuer_tv().get("daten")
    t = next((x for x in (d or {}).get("tage") or [] if x["datum"] == tag.isoformat()), None)
    if not t:
        return None
    aus = {"symbol": t["symbol"], "text": t["text"], "max": t["max"], "min": t["min"], "regen": t["regen"]}
    if tag == hub.uhr().date():
        aus.update(symbol=d["symbol"], text=d["text"], temp=d["temp"], anziehen=d["anziehen"])
    return aus


def geschafft(h, z, tag):
    """Was heute gut war - nur Gelungenes, nie Offenes."""
    aus = [{"symbol": r["symbol"] or "📋", "text": "%s geschafft" % r["name"]} for r in h["routinen"] if r["geschafft"]]
    aus += [{"symbol": a.get("symbol") or "⭐", "text": a["text"]} for a in h["aufgaben"] if a.get("stand") in ("ja", "wartet")]
    if (h.get("lesen") or {}).get("stempel_heute"):
        aus.append({"symbol": "📖", "text": "Vorgelesen"})
    if h.get("ranzen") and h["ranzen"]["erledigt"] == len(h["ranzen"]["sachen"]) and z.get("ranzen", {}).get("fuer", "") > tag.isoformat():
        aus.append({"symbol": "🎒", "text": "Ranzen gepackt"})
    return aus


def tag(hub):
    """Alles für die Seite „Mein Tag“ außer den Listen selbst (GET /api/meintag/tag)."""
    jetzt = hub.uhr()
    heute, morgen = jetzt.date(), jetzt.date() + timedelta(days=1)
    e, m = einstellungen(hub.einstellungen.get("meintag_blick")), hub.meintag()
    h = hub.meintag_heute(jetzt)
    termine, termine_morgen = _sicher("Kalender", lambda: _termine(hub, heute), ([], []))
    aus = {"datum": heute.isoformat(), "wochentag": WOCHENTAGE[heute.weekday()], "ferien": hub._ferien_heute(jetzt), "termine": termine,
           "termine_morgen": termine_morgen, "wetter": _sicher("Wetter", lambda: _wetter(hub, heute), None), "blick": None,
           "eigenes": hub.mein_plan.erlaubt()}
    if not m["aktiv"]:
        return aus
    z = meintag.zustand_fuer(hub.meintag_zustand, heute)
    if e["morgen"] and jetzt.hour in MORGENS:
        schultag = None if aus["ferien"] else _sicher("Klassenkiste", lambda: _schultag(hub, heute), None)     # Ferien der Eltern gelten
        liste = meintag.packliste(m, schultag) if schultag else None
        gepackt = z["ranzen"].get("erledigt", []) if z["ranzen"].get("fuer") == heute.isoformat() else []
        mit = [{"text": x["text"], "gepackt": x["text"] in gepackt} for x in (liste or {}).get("sachen", [])]
        if termine or aus["wetter"] or mit:
            aus["blick"] = {"art": "morgen", "name": str(hub.einstellungen.get("name") or "")[:30], "mit": mit}
    elif e["abend"] and jetzt.hour in ABENDS:
        gut = geschafft(h, z, heute)
        regeln = _sicher("Ferien", hub._regeln, {})
        frei = _sicher("Ferien", lambda: zeitkonto.in_ferien(morgen, regeln), False)
        schule = [] if frei else faecher(_sicher("Klassenkiste", lambda: _schultag(hub, morgen), None))
        wetter = _sicher("Wetter", lambda: _wetter(hub, morgen), None)
        offen = not frei and h["ranzen"] and h["ranzen"]["fuer"] == morgen.isoformat() and h["ranzen"]["erledigt"] < len(h["ranzen"]["sachen"])
        if gut or termine_morgen or schule or wetter or offen or (frei and not aus["ferien"]):          # auch: ab morgen Ferien
            aus["blick"] = {"art": "abend", "name": str(hub.einstellungen.get("name") or "")[:30], "gut": gut, "diamanten": h["sterne_heute"],
                            "tag": WOCHENTAGE[morgen.weekday()], "ferien": frei, "faecher": schule, "wetter": wetter, "ranzen_offen": bool(offen)}
    return aus

