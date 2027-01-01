"""FernsehFranzi 9.0.6 - kurze Antworten auf Fragen an die Sprachsteuerung („Wie wird das Wetter?“).

Nur, was der Fernseher ohnehin zeigt. Jede Antwort ist ein kurzer Text für die Sprechblase; Franzi liest ihn vor, wenn ihre Stimme an ist."""
import logging

log = logging.getLogger("fernsehfranzi.sprachantwort")

WOCHENTAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
MONATE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")

FRAGEN = (
    (("wie wird das wetter", "wie ist das wetter", "regnet es heute", "regnet es", "brauche ich eine jacke", "was soll ich anziehen"), "wetter"),
    (("welcher tag ist heute", "was ist heute für ein tag", "welches datum ist heute"), "tag"),
    (("was steht heute an", "was ist heute los", "was mache ich heute", "was habe ich heute vor"), "heute"),
    (("habe ich hausaufgaben", "was habe ich auf", "welche hausaufgaben habe ich"), "hausaufgaben"),
    (("wie viele diamanten habe ich", "wie viel diamanten habe ich", "wie viele diamanten", "meine diamanten"), "diamanten"),
    (("was kann ich verdienen", "wie bekomme ich diamanten", "wie verdiene ich diamanten", "was soll ich üben"), "verdienen"),
)


def _aufzaehlen(teile):
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def _wetter(hub):
    w = hub.wetter.fuer_tv()
    d = w.get("daten") if w.get("aktiv") else None
    if not d:
        return "Das Wetter weiß ich gerade nicht."
    heute = next((t for t in d["tage"] if t["name"] == "Heute"), None)
    text = "%s %s, gerade %d Grad" % (d["symbol"], d["text"], d["temp"])
    text += ", heute bis %d Grad." % heute["max"] if heute else "."
    regen = str(d["regen"].get("text") or "")
    anziehen = d.get("anziehen")
    return " ".join([text] + [x.replace(" · ", ", ").rstrip(".") + "." for x in (regen, anziehen) if isinstance(x, str) and x])


def _tag(hub):
    t = hub.uhr()
    return "Heute ist %s, der %d. %s." % (WOCHENTAGE[t.weekday()], t.day, MONATE[t.month - 1])


def _heute(hub):
    teile = []
    k = hub.kalender_tv()
    for tag in k["bald"]:
        if tag["datum"] == k["heute"]:
            teile += ["%s%s" % (e["titel"], " um %s Uhr" % e["zeit"] if e.get("zeit") else "") for e in tag["ereignisse"][:4]]
    aufgaben = [a for a in (hub.motivation_fuer_tv().get("aufgaben") or []) if not a.get("erledigt")] if hub.motivation_einst()["aktiv"] else []
    text = "Heute: %s." % _aufzaehlen(teile) if teile else "Heute steht nichts im Kalender."
    return text + (" Bei Franzi %s noch %s auf dich." % (("wartet", "eine Aufgabe") if len(aufgaben) == 1 else ("warten", "%d Aufgaben" % len(aufgaben))) if aufgaben else "")


def _hausaufgaben(hub):
    if not hub.schule.bereit():
        return "Die Hausaufgaben kann ich hier nicht sehen."
    stand = (hub.schule.fuer_tv() or {}).get("stand")
    if not stand:
        return "Die Klassenkiste antwortet gerade nicht."
    offen = stand.get("hausaufgaben") or []
    if not offen:
        return "Keine offenen Hausaufgaben. 🎉"
    teile = [" ".join(x for x in ("%s:" % h["fach"] if h.get("fach") else "", h.get("titel") or "", "(%s)" % h["faellig_text"] if h.get("faellig_text") else "") if x)
             for h in offen[:3]]
    return "Offen sind: %s%s." % (_aufzaehlen(teile), " und %d weitere" % (len(offen) - 3) if len(offen) > 3 else "")


def _diamanten(hub):
    d = hub.diamanten_status(hub.uhr())
    if not d:
        return "Hier werden keine Diamanten gesammelt."
    text = "Du hast %d %s 💎" % (d["stand"], "Diamant" if d["stand"] == 1 else "Diamanten")
    text += ", heute verdient: %d." % d["heute"] if d["heute"] else "."
    z = d["ziel"]
    if z:
        text += " Für %s reicht es!" % z["name"] if not z["fehlt"] else " Bis %s fehlen noch %d." % (z["name"], z["fehlt"])
    return text


def _verdienen(hub):
    if not hub.diamanten.erlaubt():
        return "Hier werden keine Diamanten gesammelt."
    b, teile = hub.belohnungen(), []
    if hub.motivation_einst()["aktiv"]:
        offen = [a for a in (hub.motivation_fuer_tv().get("aufgaben") or []) if not a.get("erledigt")]
        if offen and b["tagesaufgabe"]:
            teile.append("Aufgaben des Tages (noch %d)" % len(offen))
    if hub.bass_an():
        q = hub.bass_quest()
        if q and not q["geschafft"] and q.get("diamanten"):
            teile.append("die Bass-Mission „%s“" % q["titel"])
    if hub.franzi()["aktiv"] and b.get("zaehne"):
        teile.append("gründlich Zähne putzen")
    teile.append("im Lernort üben")
    return "Diamanten gibt es heute für: %s." % _aufzaehlen(teile)


ARTEN = {"wetter": _wetter, "tag": _tag, "heute": _heute, "hausaufgaben": _hausaufgaben, "diamanten": _diamanten, "verdienen": _verdienen}


def antwort(hub, art):
    try:
        return ARTEN[art](hub)
    except (KeyError, TypeError, ValueError, AttributeError):
        log.exception("Sprach-Antwort %s", art)
        return "Das weiß ich gerade nicht."
