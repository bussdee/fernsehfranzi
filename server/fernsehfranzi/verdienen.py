"""FernsehFranzi 10 - „Heute für dich“: alles, was heute geht, nach Bereichen, und was es überhaupt zum Lernen und Üben gibt.

Nur Anzeige. Gebucht wird weiterhin dort, wo etwas geschafft wird (kern.diamanten_geben, belohnungen.py); hier steht
dieselbe Regel noch einmal in Worten. Wer eine Belohnung ändert, ändert die Zeile hier mit (tests/test_904.py vergleicht).
``start`` ist das Ziel in der App (z. B. "tages" im Bass-Abenteuer), damit OK gleich an der richtigen Stelle landet.

Eintrag: {"id", "symbol", "text", "dia": n, "extra": "", "hinweis": "", "stand": "offen|wartet|geschafft|immer", "ziel": App oder ""}
„Heute verpasst“ steht nicht in der Liste: Sie soll Lust machen, nicht tadeln.
"""
from . import belohnungen, lernpaket, motivation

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
    u = hub.lernort.uebersicht()
    rest, grenze = max(0, u["diamanten"]["grenze"] - u["diamanten"]["heute"]), u["diamanten"]["grenze"] if dia else 0
    hinweis = ("heute noch %s beim Lernen" % _zahl(rest, "Diamant", "Diamanten") if rest else "beim Lernen hast du heute alle") if grenze else ""
    fertig = u["tagesrunde"]["fertig"]
    yield {"id": "tagesrunde", "symbol": "📚", "text": "Tagesrunde im Lernort gut schaffen", "dia": je["tagesrunde"] if grenze and (rest or fertig) else 0,
           "stand": "geschafft" if fertig else "offen", "ziel": LERNORT, "start": "tag", "hinweis": "" if fertig else hinweis}
    if u.get("faellig"):
        yield {"id": "wiederholen", "symbol": "🔁", "text": "%s wiederholen" % _zahl(u["faellig"], "Aufgabe", "Aufgaben"), "stand": "offen", "ziel": LERNORT, "start": "wackel",
               "hinweis": "Damit sitzt es wieder fest"}
    if grenze and rest:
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
        yield {"id": "bass_quest", "symbol": "🎯", "text": "Bass-Mission des Tages: %s" % q["titel"], "dia": je["bass_quest"], "ziel": BASS, "start": "tages",
               "stand": "geschafft" if q["geschafft"] else "offen", "hinweis": "" if q["geschafft"] else "etwas Neues" if q["neu"] else "zum Auffrischen"}
    yield {"id": "bass_tag", "symbol": "🎸", "text": "%d Minuten Bass üben" % motivation.BASS_MIN, "dia": je["bass_tag"], "ziel": BASS, "start": "weiter",
           "stand": "geschafft" if min_ >= motivation.BASS_MIN else "offen", "hinweis": "" if min_ >= motivation.BASS_MIN else "heute schon %d min" % min_}
    gelernt, geuebt = bool(hub.lernstand.kennzahlen(jetzt).get("lernrunden")), min_ >= motivation.BASS_MIN
    yield {"id": "duo", "symbol": "🤝", "text": "Duo-Bonus: lernen und Bass üben", "dia": je["duo"], "ziel": BASS if gelernt else LERNORT,
           "stand": "geschafft" if gelernt and geuebt else "offen",
           "hinweis": "" if gelernt and geuebt else "Bass fehlt noch" if gelernt else "eine Lernrunde fehlt noch" if geuebt else "beides am selben Tag"}


def _vorn(offen, n):
    """Die nächsten Gelegenheiten für die Startseite - Lernen und Bass zuerst (je eins, dann der Rest)."""
    vorn = [next((e for e in offen if e["ziel"] == z and e["id"] != "duo"), None) for z in (LERNORT, BASS)]
    vorn = [e for e in vorn if e]
    return [{k: e.get(k, "") for k in ("id", "symbol", "dia", "ziel", "start")} | {"text": e["text"].split(":")[0]} for e in (vorn + [e for e in offen if e not in vorn])[:n]]


def alles(hub, jetzt):
    """Alle Wege, die gerade eingeschaltet sind, mit und ohne Diamanten - erst heute offen, dann wartet, immer wieder, geschafft."""
    dia, je = 1 if hub.diamanten.erlaubt() else 0, hub.belohnungen()
    kacheln = {k["id"]: k for k in hub.kacheln()}
    einst = hub.motivation_einst()
    liste = list(_mein_tag(hub.meintag_heute(jetzt), je, dia)) if MEINTAG in kacheln and hub.meintag_bereit() else []
    if einst["aktiv"]:
        liste += _aufgaben(hub, jetzt, einst, dia)
    if LERNORT in kacheln:
        liste += _lernen(hub, dia)
    if STUDIO in kacheln:
        plan = hub.tonstudio.ueben()
        if plan["belohnung"]:
            fertig = bool((plan.get("heute") or {}).get("geschafft"))
            liste.append({"id": "ueben", "symbol": "📝", "text": "Übungsplan im Musikstudio schaffen", "dia": je["ueben"],
                          "stand": "geschafft" if fertig else "offen", "ziel": STUDIO, "start": "ueben"})
    if BASS in kacheln:
        liste += _bass(hub, jetzt)
    if FRANZI in kacheln:
        fertig = bool(hub.diamanten.finde("zaehne:%s" % jetzt.date().isoformat()))
        if dia or not fertig:
            liste.append({"id": "zaehne", "symbol": "🦷", "text": "Mit Franzi gründlich Zähne putzen", "dia": je["zaehne"], "stand": "geschafft" if fertig else "offen",
                          "ziel": FRANZI, "hinweis": "" if fertig else "bei Franzi → Pflegen"})
    if hub.familie.einstellungen()["bewegungspause"].get("aktiv"):
        doppelt = dia and hub.laune_jetzt() == "gelangweilt"
        liste.append({"id": "bewegung", "symbol": "🤸", "text": "Bewegungspause mitmachen", "dia": je["bewegung"] * (2 if doppelt else 1), "stand": "immer",
                      "ziel": "", "hinweis": "Franzi ist langweilig – gerade gibt es doppelt so viel" if doppelt else "bis zu %d-mal am Tag" % belohnungen.BEWEGUNG_TAG})
    ordnung, aus = ("offen", "wartet", "immer", "geschafft"), []
    for e in sorted(_ohne_doppelte(liste), key=lambda e: ordnung.index(e["stand"])):
        k = kacheln.get(e["ziel"])
        aus.append(dict({"extra": "", "hinweis": "", "start": ""}, **dict(e, dia=e.get("dia", 0) if dia else 0, ziel=e["ziel"] if k and k["frei"] else "")))
    return aus


def uebersicht(hub, jetzt):
    """Nur die Wege, auf denen es etwas gibt"""
    return [e for e in alles(hub, jetzt) if e["dia"] or e["extra"]]


# Aufgabe des Tages -> dieselbe Sache in der Liste ihres Bereichs: steht dann nur einmal da, mit beiden Belohnungen
GLEICH = {"tag-bass": "bass_tag", "tag-lesen": "lesen", "tag-ranzen": "ranzen"}


def _ohne_doppelte(liste):
    nach = {e["id"]: e for e in liste}
    for tag, sonst in GLEICH.items():
        a, b = nach.get(tag), nach.get(sonst)
        if a and b and a["stand"] == b["stand"]:
            b.update(dia=b.get("dia", 0) + a.get("dia", 0), hinweis=b.get("hinweis") or a.get("hinweis", ""))
            liste = [e for e in liste if e is not a]
    return liste


# ------------------------------------------------------------ v10: „Heute für dich“
BEREICHE = (("tag", "Mein Tag", "📋"), ("lernen", "Lernen", "📚"), ("bass", "Bass und Musik", "🎸"), ("franzi", "Franzi und Bewegung", "💛"))
LOHN = ("truhe", "serie")                                # stehen in der Kopfzeile, nicht in einem Bereich


def bereich(e):
    k = e["id"]
    if k.startswith(("liste-", "aufgabe-")) or k in ("ranzen", "tag-liste", "tag-ranzen"):
        return "tag"
    if k.startswith("bass") or k in ("tag-bass", "ueben", "duo"):
        return "bass"
    return "franzi" if k in ("zaehne", "bewegung", "tag-franzi") else "lernen"


def heute(hub, jetzt):
    liste = [dict(e, bereich=bereich(e)) for e in alles(hub, jetzt) if e["id"] not in LOHN]
    zaehlt = [e for e in liste if e["stand"] != "immer"]
    m = hub.motivation.fuer_tv(hub.motivation_einst(), jetzt)
    return {"bereiche": [{"id": i, "name": n, "symbol": s, "eintraege": [e for e in liste if e["bereich"] == i]} for i, n, s in BEREICHE if any(e["bereich"] == i for e in liste)],
            "geschafft": sum(e["stand"] == "geschafft" for e in zaehlt), "gesamt": len(zaehlt), "diamanten": sum(e["dia"] for e in liste if e["stand"] == "offen"),
            "naechstes": _vorn([e for e in liste if e["stand"] == "offen" and e["ziel"]], 4), "angebote": angebote(hub), "serie": m["serie"] if m["aktiv"] else 0}


BASS_ANGEBOTE = (("🗺️", "Missionen", "Schritt für Schritt Bass lernen", "missionen"), ("🎮", "Bass-Spiele", "Mit deinem Bass spielen und treffen", "spiele"),
                 ("💿", "Meine Songs", "Lieder anhören und mitspielen", "songs"), ("🤘", "Bass-Bühne", "Mit einer echten Band spielen", "buehne"),
                 ("🎷", "Jam-Keller", "Frei mit der Band spielen", "jam"), ("🚌", "Band-Tournee", "Vom Kinderzimmer ins Stadion", "tournee"), ("📖", "Songbuch", "Tabs, Akkorde und Videos", "songbuch"),
                 ("🎸", "Freies Spielen", "Sehen, welchen Ton du spielst", "frei"), ("🎚️", "Bass stimmen", "Saite für Saite", "stimmen"))


def angebote(hub):
    """Alles, was es zum Lernen, Üben und Musikmachen gibt - auch was sie noch nie geöffnet hat"""
    kacheln, aus = {k["id"]: k for k in hub.kacheln()}, []

    def gruppe(name, symbol, eintraege):
        da = [dict(zip(("symbol", "name", "text", "ziel", "start"), e)) for e in eintraege if e[3] in kacheln]
        if da:
            aus.append({"name": name, "symbol": symbol, "eintraege": [dict(e, ziel=e["ziel"] if kacheln[e["ziel"]]["frei"] else "") for e in da]})
    if LERNORT in kacheln:
        u = hub.lernort.uebersicht()
        gruppe("Lernen", "📚", [(lernpaket.FAECHER[f["id"]][1], f["name"], "%d von %d gekonnt" % (f["gekonnt"], f["stationen"]), LERNORT, "fach:" + f["id"])
                                for f in u["faecher"] if f["stationen"]] + [("📈", "Was kann ich?", "Was sitzt und was noch wackelt", LERNORT, "kann")])
    gruppe("Bass", "🎸", [(s, n, t, BASS, start) for s, n, t, start in BASS_ANGEBOTE])
    gruppe("Musik", "🎵", [("🎹", "Musikstudio", "Eigene Lieder bauen", STUDIO, ""), ("🎤", "Karaoke", "Singen mit Text auf dem Bildschirm", "spiel-karaoke", "")])
    return aus
