"""FernsehFranzi 9.0.4 - „Verdienen“ (Mein Konto): wo es heute noch Diamanten gibt.

Nur Anzeige. Gebucht wird weiterhin dort, wo etwas geschafft wird (kern.diamanten_geben, belohnungen.py); hier steht
dieselbe Regel noch einmal in Worten. Wer eine Belohnung ändert, ändert die Zeile hier mit (tests/test_904.py vergleicht).

Eintrag: {"id", "symbol", "text", "dia": n, "extra": "", "hinweis": "", "stand": "offen|wartet|geschafft|immer", "ziel": App oder ""}
„Heute verpasst“ steht nicht in der Liste: Sie soll Lust machen, nicht tadeln.
"""
from . import belohnungen, motivation

LERNORT, MEINTAG, STUDIO, FRANZI, BASS = "spiel-lernen", "spiel-meintag", "spiel-musikstudio", "spiel-franzi", "spiel-bassabenteuer"
AUFGABE_ZIEL = {"lernen": LERNORT, "lernen2": LERNORT, "lesen": LERNORT, "liste": MEINTAG, "ranzen": MEINTAG, "franzi": FRANZI,
                "bass": "spiel-bassabenteuer"}
DOPPELT = ("lernen", "lernen2", "lesen", "bass")        # zählt doppelt, wenn Franzi gelangweilt ist (wie kern._motivation_buchen)


def _zahl(n, eins, viele):
    return "%d %s" % (n, eins if n == 1 else viele)


def _mein_tag(h, je, dia):
    for r in h.get("routinen") or []:
        if r["geschafft"]:
            if r["puenktlich"]:
                yield {"id": "liste-%d" % r["nr"], "symbol": r["symbol"] or "📋", "text": "Liste „%s“ pünktlich schaffen" % r["name"],
                       "dia": je["liste"] * dia, "stand": "geschafft", "ziel": MEINTAG}
        elif not r["vorbei"]:
            yield {"id": "liste-%d" % r["nr"], "symbol": r["symbol"] or "📋", "text": "Liste „%s“ pünktlich schaffen" % r["name"],
                   "dia": je["liste"] * dia, "stand": "offen", "ziel": MEINTAG,
                   "hinweis": "bis %s Uhr · %d von %d geschafft" % (r["fertig"], r["erledigt"], r["anzahl"])}
    ranzen = h.get("ranzen")
    if ranzen and ranzen["sachen"]:
        fertig = ranzen["erledigt"] == len(ranzen["sachen"])
        yield {"id": "ranzen", "symbol": "🎒", "text": "Ranzen für morgen packen", "dia": je["ranzen"] * dia, "stand": "geschafft" if fertig else "offen",
               "ziel": MEINTAG, "hinweis": "" if fertig else "%d von %d eingepackt" % (ranzen["erledigt"], len(ranzen["sachen"]))}
    for a in h.get("aufgaben") or []:
        stand = {"ja": "geschafft", "wartet": "wartet"}.get(a.get("stand"), "offen")
        yield {"id": "aufgabe-%d" % a["nr"], "symbol": a.get("symbol") or "✅", "text": a["text"], "dia": int(a.get("sterne", 1)) * dia, "stand": stand,
               "ziel": MEINTAG, "hinweis": "Mama oder Papa schauen noch nach" if stand == "wartet" else ""}
    lesen = h.get("lesen")
    if lesen:
        yield {"id": "lesen", "symbol": "📖", "text": "%d Minuten im Buch lesen (Lesepass)" % lesen["ziel_min"], "dia": je["lesen"] * dia,
               "stand": "geschafft" if lesen["stempel_heute"] else "offen", "ziel": MEINTAG,
               "hinweis": "" if lesen["stempel_heute"] else "heute schon %d min" % lesen["heute_min"]}


def _aufgaben(hub, jetzt, einst, dia):
    m = hub.motivation.fuer_tv(einst, jetzt)
    for a in m["aufgaben"]:
        yield {"id": "tag-" + a["id"], "symbol": a["symbol"], "text": a["text"], "stand": "geschafft" if a["erledigt"] else "offen",
               "dia": hub.belohnungen()["tagesaufgabe"] * dia * (hub.laune_sterne(1) if a["id"] in DOPPELT and not a["erledigt"] else 1), "ziel": AUFGABE_ZIEL[a["id"]],
               "hinweis": "" if a["erledigt"] else "Aufgabe des Tages · füllt auch die Schatztruhe"}
    t = m["truhe"]
    if not t["offen"] and (einst["belohnung_sterne"] or t["inhalt"]):
        rest = max(0, t["ziel"] - t["punkte"])
        yield {"id": "truhe", "symbol": "🧰", "text": "Schatztruhe der Woche", "dia": einst["belohnung_sterne"] * dia,
               "extra": einst["belohnung_text"], "stand": "wartet" if t["bereit"] else "immer", "ziel": "spiel-aufgaben",
               "hinweis": "Sie ist voll! Am Sonntag geht sie auf" if t["bereit"] else "noch %s" % _zahl(rest, "Punkt", "Punkte")}
    if m["serie_ziel"]:
        rest = m["serie_ziel"] - m["serie"] % m["serie_ziel"]
        yield {"id": "serie", "symbol": "🔥", "text": "%d Tage am Stück alle Aufgaben" % m["serie_ziel"], "dia": einst["serie_sterne"] * dia,
               "stand": "immer", "ziel": "spiel-aufgaben", "hinweis": "noch %s" % _zahl(rest, "Tag", "Tage")}


def _lernen(hub, dia):
    je = hub.belohnungen()
    if dia:
        u = hub.lernort.uebersicht()
        rest = max(0, u["diamanten"]["grenze"] - u["diamanten"]["heute"])
        if u["diamanten"]["grenze"]:
            hinweis = "heute noch %s beim Lernen" % _zahl(rest, "Diamant", "Diamanten") if rest else "beim Lernen hast du heute alle"
            fertig = u["tagesrunde"]["fertig"]
            if fertig or rest:
                yield {"id": "tagesrunde", "symbol": "🎓", "text": "Tagesrunde im Lernort gut schaffen", "dia": je["tagesrunde"], "stand": "geschafft" if fertig else "offen",
                       "ziel": LERNORT, "hinweis": "" if fertig else hinweis}
            if rest:
                yield {"id": "station", "symbol": "🏅", "text": "Eine Station sitzt oder ist gekonnt", "dia": max(je["sitzt"], je["gekonnt"]), "stand": "immer", "ziel": LERNORT, "hinweis": hinweis}
    lb = hub.familie.einstellungen()["lernbonus"]
    if dia and lb.get("aktiv"):
        s = hub.familie.lernstand()
        rest = max(0, int(lb["max_diamanten"]) - s["diamanten"])
        yield {"id": "lernzeit", "symbol": "📚", "text": "Je %d Minuten lernen" % int(lb["lernen_min"]), "dia": int(lb["diamanten"]),
               "stand": "immer" if rest else "geschafft", "ziel": LERNORT,
               "hinweis": "heute gelernt: %d min · noch bis zu %s" % (s["bestaetigt_min"], belohnungen.text(rest)) if rest else "heute hast du hier alle geholt"}


def _bass(hub, jetzt):
    je, min_ = hub.belohnungen(), hub.bass_heute_min(jetzt)
    q = hub.bass_quest()
    if q:
        yield {"id": "bass_quest", "symbol": "🎯", "text": "Bass-Mission des Tages: %s" % q["titel"], "dia": je["bass_quest"], "ziel": BASS,
               "stand": "geschafft" if q["geschafft"] else "offen", "hinweis": "" if q["geschafft"] else "etwas Neues" if q["neu"] else "zum Auffrischen"}
    yield {"id": "bass_tag", "symbol": "🎸", "text": "%d Minuten Bass üben" % motivation.BASS_MIN, "dia": je["bass_tag"], "ziel": BASS,
           "stand": "geschafft" if min_ >= motivation.BASS_MIN else "offen", "hinweis": "" if min_ >= motivation.BASS_MIN else "heute schon %d min" % min_}
    gelernt, geuebt = bool(hub.lernstand.kennzahlen(jetzt).get("lernrunden")), min_ >= motivation.BASS_MIN
    yield {"id": "duo", "symbol": "🤝", "text": "Duo-Bonus: lernen und Bass üben", "dia": je["duo"], "ziel": BASS if gelernt else LERNORT,
           "stand": "geschafft" if gelernt and geuebt else "offen",
           "hinweis": "" if gelernt and geuebt else "Bass fehlt noch" if gelernt else "eine Lernrunde fehlt noch" if geuebt else "beides am selben Tag"}


def naechstes(hub, jetzt, n=2):
    """9.0.6: Die nächsten Gelegenheiten für die Startseite - offen, anwählbar, Lernen und Bass zuerst (je eins, dann der Rest)."""
    offen = [e for e in uebersicht(hub, jetzt) if e["stand"] == "offen" and e["dia"] and e["ziel"]]
    vorn = [next((e for e in offen if e["ziel"] == z and e["id"] != "duo"), None) for z in (LERNORT, BASS)]
    vorn = [e for e in vorn if e]
    return [{"symbol": e["symbol"], "text": e["text"].split(":")[0], "dia": e["dia"]} for e in (vorn + [e for e in offen if e not in vorn])[:n]]


def uebersicht(hub, jetzt):
    """Alle Wege, die gerade eingeschaltet sind - erst heute offen, dann wartet, immer wieder, geschafft."""
    dia, je = 1 if hub.diamanten.erlaubt() else 0, hub.belohnungen()
    kacheln = {k["id"]: k for k in hub.kacheln()}
    einst = hub.motivation_einst()
    liste = list(_mein_tag(hub.meintag_heute(jetzt), je, dia)) if MEINTAG in kacheln and hub.meintag_bereit() else []
    if einst["aktiv"]:
        liste += _aufgaben(hub, jetzt, einst, dia)
    if LERNORT in kacheln:
        liste += _lernen(hub, dia)
    if dia and STUDIO in kacheln:
        plan = hub.tonstudio.ueben()
        if plan["belohnung"]:
            fertig = bool((plan.get("heute") or {}).get("geschafft"))
            liste.append({"id": "ueben", "symbol": "🎸", "text": "Übungsplan im Musikstudio schaffen", "dia": je["ueben"],
                          "stand": "geschafft" if fertig else "offen", "ziel": STUDIO})
    if dia and BASS in kacheln:
        liste += _bass(hub, jetzt)
    if dia and FRANZI in kacheln:
        fertig = bool(hub.diamanten.finde("zaehne:%s" % jetzt.date().isoformat()))
        liste.append({"id": "zaehne", "symbol": "🦷", "text": "Mit Franzi gründlich Zähne putzen", "dia": je["zaehne"], "stand": "geschafft" if fertig else "offen",
                      "ziel": FRANZI, "hinweis": "" if fertig else "bei Franzi → Pflegen"})
    if dia and hub.familie.einstellungen()["bewegungspause"].get("aktiv"):
        doppelt = hub.laune_jetzt() == "gelangweilt"
        liste.append({"id": "bewegung", "symbol": "🤸", "text": "Bewegungspause mitmachen", "dia": je["bewegung"] * (2 if doppelt else 1), "stand": "immer",
                      "ziel": "", "hinweis": "Franzi ist langweilig – gerade gibt es doppelt so viel" if doppelt else "bis zu %d-mal am Tag" % belohnungen.BEWEGUNG_TAG})
    ordnung = ("offen", "wartet", "immer", "geschafft")
    aus = []
    for e in sorted(liste, key=lambda e: ordnung.index(e["stand"])):
        e = dict({"dia": 0, "extra": "", "hinweis": ""}, **e)
        if e["dia"] or e["extra"]:
            k = kacheln.get(e["ziel"])
            aus.append(dict(e, ziel=e["ziel"] if k and k["frei"] else ""))
    return aus
