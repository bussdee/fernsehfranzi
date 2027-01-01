"""v9 (P15): Datenseite der Eltern - was ist gespeichert, wer sieht es, was verlässt das Haus und wohin?

``stand(hub)`` liest nur: Einstellungen aller Personen und ob Dateien da sind. Kein Abruf nach außen, keine Schlüssel, Passwörter
oder Inhalte in der Antwort (aus Freigabelinks nur der Server-Name).

**Neuer Dienst oder neue Adresse im Code?** In ``DIENST_ADRESSEN`` eintragen und in ``dienste`` beschreiben -
``tests/test_v9_datenseite.py`` vergleicht die Liste mit allen Adressen im Server.
"""
import ipaddress
import os
from urllib.parse import urlsplit

from . import abzeichen, archiv, daten, design, kinderwelten, klaenge, metadaten, news, post, radar, schule, telegram, wetter

# Dienst -> Adressen, die der Server oder die Seiten dafür ansprechen
DIENST_ADRESSEN = {
    "telegram": ("api.telegram.org", "t.me"),
    "post": (),
    "wetter": ("api.open-meteo.com", "geocoding-api.open-meteo.com"),
    "youtube": ("www.youtube.com", "www.youtube-nocookie.com", "i.ytimg.com", "i9.ytimg.com", "s.ytimg.com"),
    "tmdb": ("api.themoviedb.org", "image.tmdb.org"),
    "musik": ("musicbrainz.org", "coverartarchive.org", "archive.org"),
    "retro": ("api.github.com", "raw.githubusercontent.com"),
    "abzeichen": ("retroachievements.org", "media.retroachievements.org"),      # 9.1.2
    "familienfabrik": ("familienfabrik.at", "app.familienfabrik.at", "apps.familienfabrik.at", "radar.familienfabrik.at",
                       "fernsehfranzi.familienfabrik.at"),              # 9.0.6: Demo, nur wenn Eltern den Link antippen
    "klassenkiste": ("klassenkiste.eu",),
    "news": (),
    "seiten": ("www.ultimate-guitar.com",),
    "ordner": (),
    "update": ("api.github.com", "github.com"),
}

# (Titel, was, Dateien/Ordner im Datenordner, gehört der Person?, wer sieht es)
GESPEICHERT = (
    ("Einstellungen", "Namen, Zeitregeln, Freigaben, Ordner-Adressen, Zugangsschlüssel für Telegram und TMDB", ("einstellungen.json", "apps.json"), True,
     "Eltern. Schlüssel zeigt die Seite nach dem Eintragen nicht mehr an."),
    ("Zeit und Nutzung", "Zeitkonto, Wochenübersicht, genutzte Apps (62 Tage), Einschlafzeiten", ("zeitkonto.json", "woche.json", "nutzung.json", "schlaf.json", "zuletzt.json"), True,
     "Eltern in der Statistik, das Kind sein eigenes Konto."),
    ("Mein Tag und Belohnungen", "Aufgaben, Diamanten, Gutscheine, Sticker, Franzi", ("meintag.json", "diamanten.json", "gutscheine.json", "motivation.json", "franzi.json", "abenteuer.json", "tournee.json", "fit.json", "familie.json"), True,
     "Eltern und die Person selbst."),
    ("Lernen und Üben", "Ergebnisse, Lernstand, Bass-Fortschritt", ("lernen.json", "lernstand.json", "bass_lernen.json", "uebung.json", "schule.json"), True,
     "Eltern und die Person selbst."),
    ("Nachrichten", "Telegram-Verlauf (30 Tage), Fotos und Sprachnachrichten daraus (7 Tage), Eingang und Entwürfe", ("telegram-verlauf.json", "medien", "eingang.json", "postfach.json", "postfach"), True,
     "Die Person selbst. Eltern sehen Verläufe mit Freunden nur, wenn beim Kontakt „Mitlesen“ an ist."),
    ("Klassenkiste der Eltern", "Eure Anmeldung bei der Klassenkiste (nur die Sitzung, nie das Passwort), euer Name dort und welches Kind gemeint ist",
     ("klassenkiste-konto.json",), False, "Nur ihr auf der Eltern-Seite. Persönliche Nachrichten von dort werden nicht gespeichert und nie am Fernseher gezeigt. Öffnet ihr sie im Telegram-Chat, liegen sie auch bei Telegram."),
    ("E-Mails", "Kontakte, bis zu 400 Mails mit Bildern und das Passwort des Postfachs", ("post.json", "post", "post-konto.json"), False,
     "Eltern das ganze Postfach, das Kind nur Mails freigegebener Kontakte."),
    ("Eigene Werke", "Zeichnungen, Fotoalbum, Lieder, Aufnahmen, Auftritte, Musik-Projekte", ("zeichnungen", "atelier", "album", "lieder", "liederbuch.json", "auftritte", "projekte"), True,
     "Die Person selbst und die Eltern."),
    ("Schatzkiste", "Geöffnete Überraschungspost, eure Briefe, Zeitkapseln mit Antworten, Bildern und Sprachnachricht, Jahrbücher", ("schatzkiste.json", "zeitkapsel", "jahrbuch.json"), True,
     "Die Person selbst. Eltern sehen von einer Zeitkapsel nur Name und Datum, nicht den Inhalt."),
    ("Blätter zum Drucken", "Bilder, die auf euer Ja warten. Ist das Blatt gedruckt oder abgelehnt, wird das Bild gelöscht; Titel und Datum der letzten 20 bleiben",
     ("drucken",), False, "Eltern. Das Kind sieht, was aus seinen Bitten geworden ist."),
    ("Kalender", "Termine und Geburtstage, laufende Timer", ("kalender.json", "kurzzeit.json"), False, "Alle am Fernseher."),
    ("Filme, Musik und Spiele", "Weiterschauen, Ausleihen, Cover und Beschreibungen, Spielzeiten", ("videothek.json", "hoerbuch.json", "youtube-stand.json", "retro.json", "retro-bekannt.json", "retro-abzeichen.json", "retro-abzeichen-liste.json", "retro-abzeichen", "fabrikspiele-stand.json", "fabrikspiele", "metadaten", "metadaten.json"), True,
     "Alle am Fernseher, soweit freigegeben."),
    ("Eure Bilder und Klänge", "Hochgeladene Hintergründe, Grafiken, Ausmalbilder, Band-Songs", ("bilder", "band-songs", "sticker-bilder", "klang-cache", "begleitung-cache"), False,
     "Alle am Fernseher."),
    ("Technik", "Besuchte Internet-Adressen (nur Servernamen), Protokolle, Sicherungen des Geräts, PIN als Prüfwert", ("domains.json", "logs", "sicherungen", "pin.json"), False,
     "Eltern sehen die Servernamen. Protokolle und Sicherungen nur, wer direkten Zugang zum Gerät hat."),
)


def _host(adresse):
    try:
        return (urlsplit(str(adresse or "")).hostname or "").lower()
    except ValueError:
        return ""


def im_haus(host):
    """Sicher im Heimnetz? Ein bloßer Name ohne Punkt, .local, .fritz.box und private IP-Adressen."""
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback
    except ValueError:
        return "." not in host or host.endswith((".local", ".fritz.box", ".lan", ".home.arpa", ".localhost"))


def _personen(hub):
    """[(Name, Einstellungen, Katalog, Ordner)] aller Personen, die aktive aus dem Speicher."""
    ablage, aus = hub.profile.ablage, []
    for p in ablage.v["profile"]:
        pid, aktiv = p["id"], p["id"] == ablage.aktiv_id
        ordner = ablage.ordner_von(pid)
        einst = hub.einstellungen if aktiv else ablage.zusammen(pid)
        katalog = hub.katalog if aktiv else daten.lies_json(os.path.join(ordner, "apps.json")) or []
        aus.append((str(einst.get("name") or "Kind"), einst, [a for a in katalog if isinstance(a, dict)], ordner))
    return aus


def _freigaben(einst):
    """Server-Namen aller eingetragenen Freigabe-Ordner (Filme, Musik, Bilder, Klänge)."""
    links = [a["ordner"] for a in archiv.einstellungen(einst.get("archiv")).values()] + [o["link"] for o in archiv.serien_ordner(einst.get("serien_ordner"))["liste"]]
    links.append(design.einstellungen(einst.get("design")).get("hintergrund_ordner"))
    kl = klaenge.einstellungen(einst.get("klaenge"))
    return [_host(z) for link in links + [kl["ordner"]] + list(kl["ordner_arten"].values()) for z in str(link or "").split()]


def dienste(hub):
    leute, geraet = _personen(hub), hub.einstellungen
    viele = len(leute) > 1

    def wer(test):
        """(an?, für wen) - Namen nur, wenn es mehrere Personen gibt."""
        namen = [n for n, e, k, _ in leute if test(e, k)]
        return bool(namen), ", ".join(namen) if viele else ""

    def app(kennung):
        return lambda e, k: any(a.get("id") == kennung and a.get("aktiv", True) and a.get("start") for a in k)
    aus = []

    def dazu(kennung, name, an, wohin, was, wann, seite, fuer=""):
        aus.append({"id": kennung, "name": name, "an": bool(an), "wohin": wohin, "was": was, "wann": wann, "seite": seite, "fuer": fuer})

    tg = telegram.einstellungen(geraet.get("telegram"))
    dazu("telegram", "Telegram", tg["aktiv"] and tg["token"], "Telegram (api.telegram.org) und die Kontakte, die ihr eingetragen habt",
         "Nachrichten, Bilder und Sprachnachrichten in beide Richtungen, dazu Meldungen und Berichte an euch. Nachrichten mit Bots sind "
         "nicht Ende-zu-Ende-verschlüsselt, Telegram kann sie also technisch lesen.", "laufend, solange es eingeschaltet ist", "familie/telegram")
    konto = post.konto_lade(hub.ordner)
    dazu("post", "E-Mail", konto["aktiv"] and post.bereit(konto),
         "Euer Mail-Anbieter (%s)" % ", ".join(dict.fromkeys(h for h in (konto["imap_host"], konto["smtp_host"]) if h)) if konto["imap_host"] or konto["smtp_host"]
         else "Euer Mail-Anbieter", "Mails und Bilder an freigegebene Kontakte, dazu die Anmeldung am Postfach", "beim Abrufen und Senden", "familie/post")
    w = wetter.einstellungen(geraet.get("wetter"))
    dazu("wetter", "Wetter", w["aktiv"] and w["ort"], "Open-Meteo (api.open-meteo.com)", "Koordinaten des eingetragenen Orts. Bei der Ortssuche der Ortsname.",
         "höchstens alle 30 Minuten", "medien/extras")
    an, fuer = wer(lambda e, k: any(x.get("eintraege") for x in (e.get("youtube") or {}).get("kategorien") or [])
                   and any(a.get("id") == "youtube" and a.get("aktiv", True) for a in k))
    dazu("youtube", "YouTube", an, "Google (youtube.com, youtube-nocookie.com, ytimg.com)",
         "Welches Video läuft, dazu Internet-Adresse und Gerätedaten wie bei jeder Internetseite. Google kann auch im erweiterten "
         "Datenschutzmodus Daten verarbeiten.", "beim Öffnen des Bereichs, beim Abspielen und wenn ihr Videos eintragt", "medien/youtube", fuer)
    dazu("tmdb", "Filmposter und Beschreibungen", metadaten.SCHLUESSEL.fullmatch(str((geraet.get("metadaten") or {}).get("tmdb") or "")),
         "TMDB (themoviedb.org)", "Titel und Jahr eurer Filme und euer TMDB-Schlüssel", "wenn ihr „Infos holen“ drückt, einen Film sucht oder neue Filme dazukommen", "medien/filme_musik")
    an, fuer = wer(lambda e, k: archiv.einstellungen(e.get("archiv"))["musik"]["ordner"])
    dazu("musik", "Album-Cover und Titellisten", an, "MusicBrainz und Cover Art Archive (musicbrainz.org, coverartarchive.org, archive.org)",
         "Namen von Künstlern und Alben", "nur wenn ihr „Infos holen“ drückt", "medien/filme_musik", fuer)
    dazu("retro", "Bilder für Retro-Spiele", os.path.exists(os.path.join(hub.ordner, "scraper.json")), "GitHub (libretro-thumbnails)",
         "Welche Konsolen ihr habt und zu welchen Spielen ein Bild fehlt", "nur wenn ihr den Bilder-Abruf startet", "mehr/geraet")
    dazu("abzeichen", "Abzeichen in Retro-Spielen", abzeichen.Abzeichen(hub.ordner).wahl()["aktiv"], "RetroAchievements (retroachievements.org)",
         "Euer Konto-Name dort, welches Retro-Spiel gerade läuft und welche Abzeichen es gab. Das Passwort nur einmal beim Anmelden, es wird "
         "nicht gespeichert.", "während ein Retro-Spiel läuft und beim Öffnen von „Meine Abzeichen“", "lernen/retro")
    kw, ra = kinderwelten.einstellungen(geraet.get("kinderwelten")), radar.einstellungen(geraet.get("radar"))
    an, fuer = wer(app("kinderwelten"))
    dazu("familienfabrik", "Kinderwelten und Familienradar", kw["aktiv"] or ra["aktiv"] or an, "Familienfabrik (familienfabrik.at)",
         "Welche Geschichte, welches Rätsel oder welcher Ort geöffnet wird", "beim Öffnen", "lernen/kinderwelten", "" if kw["aktiv"] or ra["aktiv"] else fuer)
    an, fuer = wer(lambda e, k: app("klassenkiste")(e, k) or schule.einstellungen(e.get("schule"))["aktiv"])
    eltern = hub.klassenkiste.verbunden()                              # 9.0.2: Eltern-Konto
    hosts = sorted({_host(a["start"]) for _, _, k, _ in leute for a in k if a.get("id") == "klassenkiste" and a.get("start")} - {""})
    dazu("klassenkiste", "Klassenkiste und Schule", an or eltern, "Klassenkiste (%s)" % ", ".join(hosts or ["klassenkiste.eu"]),
         "Die Anmeldung eures Kindes und was es dort bearbeitet" + (". Mit eurem Eltern-Konto auch eure Anmeldung und was ihr von hier aus "
         "bestätigt, beantwortet oder schreibt" if eltern else ""), "beim Öffnen, mit Schul-Seite oder Eltern-Konto auch regelmäßig im Hintergrund", "lernen/schule", fuer)
    feeds = sorted({_host(f) for f in news.einstellungen(geraet.get("news"))["feeds"]} - {""})
    dazu("news", "Kinder-News", feeds, ", ".join(feeds) or "Die Nachrichtenseiten, die ihr eintragt", "Nur der Abruf der Schlagzeilen", "höchstens einmal je Stunde", "medien/extras")
    apps = {(str(a.get("name") or a["id"]), _host(a["start"])) for _, _, k, _ in leute for a in k
            if a.get("typ") == "web" and a.get("aktiv", True) and a.get("start") and a["id"] not in ("klassenkiste", "kinderwelten")}
    ziele = ["%s (%s%s)" % (n, h, ", im Heimnetz" if im_haus(h) else "") for n, h in sorted(apps) if h]
    browser = bool((geraet.get("browser") or {}).get("aktiv"))
    dazu("seiten", "Internetseiten und Web-Apps", browser or ziele,
         ", ".join(ziele + (["freigegebene Internetseiten"] if browser else [])) or "Die Seiten, die ihr freigebt",
         "Was die Seite beim Aufruf erhält: Internet-Adresse, Gerätedaten und alles, was euer Kind dort eingibt. Die Akkordsuche im "
         "Bass-Bereich öffnet ultimate-guitar.com mit dem Suchwort.", "beim Öffnen", "medien/internet")
    ordner = sorted({h for _, e, _, _ in leute for h in _freigaben(e)} - {""})
    draussen = [h for h in ordner if not im_haus(h)]
    dazu("ordner", "Eure eigenen Ordner für Filme, Musik und Bilder", ordner,
         ", ".join("%s%s" % (h, " (im Heimnetz)" if im_haus(h) else "") for h in ordner) or "Euer eigener Server",
         "Welche Datei abgespielt wird" + (". Ob dieser Server bei euch zu Hause steht, kann FernsehFranzi am Namen nicht erkennen." if draussen else ""),
         "beim Öffnen und Abspielen", "medien/filme_musik")
    dazu("update", "Suche nach neuen Versionen", hub.update_aktiv(), "GitHub (api.github.com)", "Nur die Frage nach der neuesten Version, nichts über euch",
         "einmal am Tag", "mehr/geraet")
    return aus


def gespeichert(hub):
    ordner = [hub.ordner] + [o for *_, o in _personen(hub)]
    return [{"titel": titel, "was": was, "wer": wer, "je_person": person,
             "da": any(os.path.exists(os.path.join(o, n)) for o in (ordner if person else ordner[:1]) for n in namen)}
            for titel, was, namen, person, wer in GESPEICHERT]


def stand(hub):
    with hub.lock:
        return {"ordner": os.path.basename(os.path.normpath(hub.ordner)), "personen": len(hub.profile.ablage.v["profile"]),
                "gespeichert": gespeichert(hub), "dienste": dienste(hub)}
