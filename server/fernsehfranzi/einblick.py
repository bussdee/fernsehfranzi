"""FernsehFranzi 9 (P11) - „Was sehen meine Eltern?“: ehrlich und vollständig, was von einer jugendlichen Person sichtbar ist.

Nichts davon ist fester Text ohne Grund: Jeder Punkt wird bei jedem Öffnen aus den echten Einstellungen und denselben Funktionen
abgeleitet, die auch die Eltern-Seite füllen. Bekommt die Eltern-Seite etwas Neues (eine Route unter /api/eltern/ oder ein Feld in
``eltern_daten``), muss es in tests/test_v9_einblick.py eingeordnet werden, sonst schlägt der Test fehl.

``stand``: "sehen" = Eltern sehen es, "teils" = nur einen Teil, "nicht" = sie sehen es nicht (auf der Eltern-Seite).
"""
from . import franzi as franzi_mod, laerm, meintag, nutzung, rechte, telegram, videothek, wochenkonto

AKTION = "einblick"


def _aufzaehlen(namen):
    namen = list(dict.fromkeys(namen))
    return namen[0] if len(namen) == 1 else "%s und %s" % (", ".join(namen[:-1]), namen[-1]) if namen else ""


def _karte(kennung, symbol, titel, stand, *punkte):
    return {"id": kennung, "symbol": symbol, "titel": titel, "stand": stand, "punkte": [p for p in punkte if p]}


def _nachrichten(hub, pid):
    b, tg = hub.briefkasten, hub.telegram
    aus = []
    if tg.aktiv():
        gruppen = {"lesen": [], "absender": []}
        with hub.lock:
            for f in b._telegramme(pid, eltern=True):                    # dieselbe Quelle wie das Postfach der Eltern
                if f["einsicht"] in gruppen:
                    gruppen[f["einsicht"]].append(f["name"])
        with tg.fuer(pid):
            kopien = [c["name"] for c in tg.kontakte() if tg.mitlesen(c)]
        lesen, absender = gruppen["lesen"], gruppen["absender"]
        aus.append(_karte(
            "telegram", "💬", "Telegram", "teils" if absender else "sehen",
            lesen and "Deine Eltern können mitlesen bei: %s." % _aufzaehlen(lesen),
            kopien and "Diese Nachrichten bekommen sie auch aufs Handy: %s." % _aufzaehlen(kopien),
            absender and "Nur wann und wie viel ihr schreibt, nicht was: %s." % _aufzaehlen(absender),
            not lesen and not absender and "Du hast noch keine Kontakte außer deinen Eltern.",
            "Der Verlauf bleibt %d Tage gespeichert." % telegram.VERLAUF_TAGE))
    if b._mail_an(pid):
        r = b.regeln(pid)
        alles = r["einsicht"] == "alles"
        aus.append(_karte(
            "mail", "✉️", "E-Mail", "sehen" if alles else "teils",
            "Deine Eltern können deine E-Mails lesen." if alles else "Sie sehen, mit wem du schreibst und wann, aber nicht Betreff und Text.",
            "Jede E-Mail von dir wartet auf ihre Freigabe. Dafür lesen sie sie." if r["freigabe"] == "jede"
            else "E-Mails an neue Adressen warten auf ihre Freigabe. Diese lesen sie dafür.",
            "E-Mails von unbekannten Absendern sehen sie ganz."))
    aus.append(_karte("familie", "🏠", "Nachrichten der Familie", "sehen", "Was du deinen Eltern schreibst, und deine Antworten auf Umfragen.",
                      "Ob du ihre Nachrichten gelesen hast.", "Welche Meldungen der Fernseher dir gezeigt hat.", "Eure Vereinbarung mit allen Vorschlägen."))
    return aus


def _meins(hub, pid):
    """Der Reiter „Meins“ in Mein Tag: Was davon sichtbar ist, legt die Person dort selbst fest."""
    plan = getattr(hub, "mein_plan", None)
    if plan is None:
        return None
    teilen = next((p["teilen"] for p in plan.fuer_eltern()["personen"] if p["person"] == pid), {})
    namen = {"listen": "eigene Listen und Gewohnheiten", "pruefungen": "Prüfungen", "lernen": "Lernzeit"}
    ja, nein = [n for k, n in namen.items() if teilen.get(k)], [n for k, n in namen.items() if not teilen.get(k)]
    return _karte("meins", "🗒️", "Meins", "nicht" if not ja else "teils" if nein else "sehen",
                  ja and "Du hast freigegeben: %s." % _aufzaehlen(ja), nein and "Nicht freigegeben: %s." % _aufzaehlen(nein),
                  "Das stellst du in Mein Tag unter „Meins“ selbst ein.")


def _handy(hub):
    tg = hub.telegram
    if not tg.aktiv():
        return _karte("handy", "📱", "Meldungen aufs Handy", "nicht", "Telegram ist aus. Der Fernseher schickt deinen Eltern nichts aufs Handy.")
    eltern = [c for c in tg.einstellungen()["chats"] if c["eltern"]]
    an = [text for art, text in telegram.MELDUNG_ARTEN.items() if any((c.get("meldungen") or {}).get(art, True) for c in eltern)]
    if not eltern:
        return _karte("handy", "📱", "Meldungen aufs Handy", "nicht", "Es ist kein Eltern-Kontakt eingetragen, der Meldungen bekommt.")
    return _karte("handy", "📱", "Meldungen aufs Handy", "sehen", "An: %s." % _aufzaehlen([c["name"] for c in eltern]),
                  "Eingeschaltet sind: %s." % "; ".join(t.split(" (mit /")[0].split(" (wichtig")[0] for t in an) if an else "Alle Arten sind abgeschaltet.",
                  "Wichtige Meldungen zum Gerät kommen immer.",
                  "Sie können jederzeit abfragen, was gerade läuft und wie viel Zeit du noch hast.")


def uebersicht(hub):
    """Karten in der Reihenfolge der Seite. Nur für die aktive Person."""
    pid, jetzt = hub.profile.ablage.aktiv_id, hub.uhr()
    f = franzi_mod.einstellungen(hub.einstellungen.get("franzi"))
    lauscht = bool(f["aktiv"] and f["laerm"] and hub.franzi_zustand)
    wk, diamanten = hub.konto.woche(), hub.diamanten.erlaubt()
    aus = [
        _karte("nutzung", "📊", "Zeit und Nutzung", "sehen",
               "Welche App du wann und wie lange benutzt hast, je Stunde. Das bleibt %d Tage gespeichert." % nutzung.TAGE,
               "Deine genutzte und übrige Zeit, Zusatzzeit und Bitten um mehr Zeit.",
               wk and "Dein Wochenkonto mit bis zu %d Tagen Verlauf." % wochenkonto.BUCH_TAGE,
               "Welche Retro-Spiele du wie lange gespielt hast."),
        _karte("bild", "📷", "Bild vom Fernseher", "sehen",
               "Deine Eltern können ein Foto vom Fernsehbild abrufen. Du bekommst dann jedes Mal eine Meldung.",
               "Bei Retro-Spielen geht das nicht."),
        _karte("filme", "🎬", "Filme und Videos", "teils",
               "Titel und Dauer aus der Videothek und dem Archiv, %d Tage lang, dazu deine Ausleihen." % videothek.TAGE_MAX,
               "Bei YouTube und Plex nur, wie lange du dort warst, nicht welche Videos."),
        _karte("internet", "🌐", "Internet", "teils",
               "Welche Internetadressen der Fernseher geladen oder gesperrt hat und wann zuletzt, zum Beispiel „wikipedia.org“. Nicht die einzelnen Seiten.",
               "Seiten, die du anfragst."),
        *_nachrichten(hub, pid),
        _handy(hub),
        _karte("lernen", "✏️", "Lernen", "sehen", "Deine Lernzeit, wie viele Aufgaben richtig waren, was gut klappt und wo es noch hakt.",
               hub.klassenkiste.kind(pid) and "Deine Hausaufgaben aus der Klassenkiste und ob du sie abgehakt hast."),
        _karte("meintag", "📋", "Mein Tag und Kalender", "sehen", "Welche Listen und Aufgaben du abgehakt hast, %d Tage lang." % meintag.VERLAUF_TAGE,
               "Alle Termine im Kalender, auch die von dir.", "Deinen Wecker."),
        _meins(hub, pid),
        _karte("kreativ", "🎨", "Bilder und Musik", "sehen", "Gemalte Bilder, eigene Lieder, Aufnahmen und Level.", "Blätter, die du ausdrucken möchtest, und was daraus wurde.", "Fotos, die du aus Nachrichten ins Album übernommen hast."),
        _karte("belohnung", "🎟️", "Gutscheine" + (" und Diamanten" if diamanten else ""), "sehen", "Welche Gutscheine du wann eingelöst hast.",
               "Welche Ziele und Andenken du in den Spielen geschafft hast, auch die Abzeichen aus Retro-Spielen.",
               "Von deinen Zeitkapseln nur den Namen und den Tag. Was darin liegt, bleibt dein Geheimnis.",
               diamanten and "Deine Diamanten: Stand und jede Buchung.", (hub.musikshop.an() or hub.hoerbuchshop.an()) and "Deine Sammlung und deinen Wunschzettel aus dem Musik-Shop, auch bei Hörbüchern.", hub.retroshop.an() and "Welche Retro-Spiele dir gehören und was auf deinem Wunschzettel steht.", f["aktiv"] and "Wie es Franzi geht und was du für sie gekauft hast."),
        _karte("nacht", "🌙", "Nacht", "sehen",
               "Beim Einschlaf-Hörbuch: Titel und wann es aufgehört hat.",
               ("Das Mikrofon misst nachts die Lautstärke, %d Nächte lang. Es nimmt nichts auf." % laerm.NAECHTE_MAX) if lauscht
               else "Das Mikrofon misst nachts nicht."),
        _karte("nicht", "🔒", "Das sehen sie nicht", "nicht", "Entwürfe, die du noch nicht abgeschickt hast.",
               "Was du über die Sprechtaste sagst. Das wird nicht gespeichert.",
               "Diese Liste gilt für die Eltern-Seite und die Meldungen."),
        _karte("geraet", "🔧", "Gut zu wissen", "teils",
               "Wer das Gerät verwaltet, kommt auch an die gespeicherten Dateien. In einer Sicherung stehen zum Beispiel E-Mails und Entwürfe.",
               "Wie oft am Tag eine falsche Eltern-PIN eingegeben wurde.",
               "Ändern deine Eltern die Regeln für deine Post oder dein Wochenkonto, bekommst du eine Meldung."),
    ]
    return {"karten": [k for k in aus if k], "stand": jetzt.isoformat(timespec="minutes")}


def erlaubt(hub):
    return rechte.pruefe(hub.profile.recht(), AKTION).erlaubt
