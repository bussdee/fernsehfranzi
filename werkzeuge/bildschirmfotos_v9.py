"""Bildschirmfotos der Bereiche aus Version 9, aufgerufen von bildschirmfotos.py.

Jede Szene hat ihren eigenen Beispielstand mit gestellter Uhr. Filme, Hörbücher und Titelbilder sind erfunden
und werden hier gezeichnet, es kommt nichts aus dem Netz.
"""
import copy
import os
import shutil
import tempfile
import threading
import time
from datetime import datetime

from fernsehfranzi import web
from diamanten_hilfe import setze
from test_50 import open_meteo
from test_hoerbuch import BAUM, hoerbuch_app, starte_attrappe, wav
from test_v3_server import Uhr, neuer_hub

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = "482913"
MITTWOCH = datetime(2026, 11, 18, 15, 30)
MORGEN = datetime(2026, 11, 18, 6, 50)
FILME = (("Der Mondfuchs", "🦊", "#312e81", "#f59e0b"), ("Kapitän Seestern", "⛵", "#0e7490", "#fde68a"),
         ("Die Wolkenbäckerei", "🧁", "#be185d", "#fbcfe8"), ("Robo und der Regenwald", "🤖", "#14532d", "#a3e635"),
         ("Das Geheimnis im Leuchtturm", "🗼", "#1e293b", "#ef4444"), ("Schneckenpost", "🐌", "#7c2d12", "#fdba74"),
         ("Nordlicht", "🌌", "#0b1026", "#34d399"), ("Der letzte Akkord", "🎸", "#450a0a", "#fb7185"), ("Sieben Gipfel", "🏔️", "#1e3a5f", "#e2e8f0"),
         ("Das Zeitlabor", "⏳", "#312e81", "#22d3ee"), ("Wolfsommer", "🐺", "#1c1917", "#a8a29e"), ("Ein Kilometer Mut", "🚴", "#134e4a", "#fcd34d"),
         ("Planet der Stille", "🪐", "#1e1b4b", "#c084fc"), ("Die Kaktusbande", "🌵", "#78350f", "#fde047"), ("Regen in Lissabon", "🚋", "#1e40af", "#fdba74"))
SERIEN = (("Fuchs und Eule", "🦉", "#4c1d95", "#f0abfc"), ("Die Raketenklasse", "🚀", "#1e3a8a", "#67e8f9"),
          ("Spur im Schnee", "🔎", "#0f172a", "#93c5fd"), ("Farbe und Pinsel", "🎨", "#9d174d", "#fde68a"))
FOLGEN = ("Der erste Schnee", "Das verlorene Ei", "Ein Brief für alle", "Die lange Nacht")
LISTEN = {"aktiv": True, "routinen": [
    {"nr": 1, "name": "Morgen", "symbol": "☀️", "zeit": "06:45", "fertig": "07:30", "tage": [0, 1, 2, 3, 4], "wann": "schule",
     "erinnern": True, "oeffnen": False, "schritte": [{"text": "Anziehen", "symbol": "👕"}, {"text": "Frühstücken", "symbol": "🥣"},
                                                      {"text": "Zähne putzen", "symbol": "🦷", "timer": 120}]},
    {"nr": 2, "name": "Abend", "symbol": "🌙", "zeit": "19:00", "fertig": "19:45", "tage": [0, 1, 2, 3, 4, 5, 6], "oeffnen": False,
     "schritte": [{"text": "Zimmer aufräumen", "symbol": "🧹"}, {"text": "Schlafanzug an", "symbol": "🛏️"}]}],
    "ranzen": {"aktiv": True, "immer": ["Brotdose", "Trinkflasche"], "faecher": [{"fach": "Sport", "sachen": ["Turnbeutel"]}]},
    "aufgaben": [{"nr": 4, "text": "Tisch decken", "symbol": "🍽️", "tage": [0, 1, 2, 3, 4, 5, 6], "sterne": 2}],
    "lesen": {"aktiv": True, "ziel_min": 10}}


def titelbild(browser, name, symbol, unten, oben):
    s = browser.new_page(viewport={"width": 400, "height": 600})
    s.set_content("<body style='margin:0;height:100vh;box-sizing:border-box;padding:34px 24px;display:flex;flex-direction:column;align-items:center;"
                  "justify-content:space-between;background:linear-gradient(0deg,%s,%s);font-family:sans-serif'><b style='font-size:44px;line-height:1.1;color:#fff;text-align:center;hyphens:auto' lang='de'>%s</b>"
                  "<div style='font-size:210px;margin-bottom:90px'>%s</div></body>" % (unten, oben, name, symbol))
    roh = s.screenshot(type="png")
    s.close()
    return roh


class Szene:
    """Ein frischer Server mit eigenem Datenordner; schließt sich am Ende selbst."""

    def __init__(self, browser, foto, jetzt=MITTWOCH):
        self.browser, self.foto, self.jetzt = browser, foto, jetzt
        self.ordner = tempfile.mkdtemp(prefix="ff-szene-")
        self.uhr = Uhr(jetzt)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen.pop("zeit_pruefen", None)
        with open(os.path.join(REPO, "VERSION")) as f:
            self.hub.version = f.read().strip()
        self.server, self.kontexte = [], []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for k in self.kontexte:
            k.close()
        for s in self.server:
            s.shutdown()
            s.server_close()
        shutil.rmtree(self.ordner, True)

    def _adresse(self, klasse):
        s = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.server.append(s)
        return "http://127.0.0.1:%d/" % s.server_address[1]

    def tv(self, ziel="", schaerfe=1):
        k = self.browser.new_context(viewport={"width": 1600, "height": 900}, bypass_csp=True, device_scale_factor=schaerfe)
        self.kontexte.append(k)
        s = k.new_page()
        s.clock.set_fixed_time(self.uhr())
        s.goto(self._adresse(web.KioskHandler) + ziel)
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        s.evaluate("""async () => { await document.fonts.load('16px "FF Emoji"', '🎬'); await document.fonts.ready; }""")
        s.wait_for_timeout(900)
        return s

    def eltern(self, breite=390):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        k = self.browser.new_context(viewport={"width": breite, "height": 844}, device_scale_factor=2)
        self.kontexte.append(k)
        s = k.new_page()
        s.goto(self._adresse(web.LanHandler))
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        return s

    def name(self, stufe="kind", **mehr):
        self.hub.profile.aendern(dict({"id": "p1", "name": "Mia", "stufe": stufe}, **mehr))

    def franzi(self):
        self.hub.einstellungen_aendern({"franzi": {"aktiv": True}})


def geh(seite, ziel):
    seite.evaluate("(z) => { location.hash = '#' + z; }", ziel)
    seite.wait_for_timeout(900)
    seite.evaluate("() => scrollTo(0, 0)")


def videothek_stand(z, browser, attrappe_link):
    """Beispielstand der Videothek: Film-Archiv in drei Kategorien, zwei Serien, ein Wochenpaket."""
    h = z.hub
    z.name()
    wo = lambda nr: ("Abenteuer", "Tiere", "Zum Lachen")[nr % 3]  # noqa: E731
    pfade = ["%s/%s.mp4" % (wo(nr), n) for nr, (n, *_) in enumerate(FILME)]
    for p in pfade:
        BAUM.setdefault(p.split("/")[0], {})[p.split("/")[1]] = b"\x00" * 4000
    ordner = ("TV-Serien", "YouTube-Serien")
    for nr, (name, *_) in enumerate(SERIEN):
        BAUM.setdefault(ordner[nr % 2], {})[name] = {"Staffel %d" % st: {"%d - %s.mp4" % (n + 1, t): b"\x00" * 4000 for n, t in enumerate(FOLGEN)} for st in (1, 2)}
    frei = {k: {} for k in ("Abenteuer", "Tiere", "Zum Lachen")}
    h.einstellungen_aendern({"archiv": {"video": {"ordner": attrappe_link, "freigaben": frei}}, "videothek": {
        "film_archiv": {"an": True}}})
    for name in ordner:
        h.videothek.ordner_aendern({"name": name, "link": "%s/%s" % (attrappe_link, name)})
        while h.videothek._scan["laeuft"]:
            time.sleep(.05)
    h.metadaten.daten["katalog"]["filme"]["zeit"] = "2000-01-01T00:00:00"
    h.videothek._scan["ab"] = -1e9
    h.videothek.einstellen({"serien": {"@s1": {"an": True}, "@s2": {"an": True}}})
    h.videothek.scannen(warten=True)
    for nr, (n, *bild) in enumerate(FILME):
        h.videothek.laengen()[pfade[nr]] = (78 + 4 * nr) * 60
        h.medienarchiv.medien_cover("filme", pfade[nr], titelbild(browser, n, *bild))
    for nr, (n, *bild) in enumerate(SERIEN):
        n = "@s%d/%s" % (nr % 2 + 1, n)
        h.medienarchiv.medien_cover("filme", n, titelbild(browser, n.split("/")[1], *bild))
        for st in (1, 2):
            for i, t in enumerate(FOLGEN):
                h.videothek.laengen()["%s/Staffel %d/%d - %s.mp4" % (n, st, i + 1, t)] = (18 + 5 * i) * 60
    setze(h, 65)
    if h.videothek.d["vorschlag"] is None:
        h.videothek.wochenwechsel(z.uhr())
    h.videothek.paket_aendern({"aktion": "ja", "titel": pfade[:10], "aktiv": True})
    return pfade


def videothek(browser, foto, attrappe_link):
    with Szene(browser, foto) as z:
        videothek_stand(z, browser, attrappe_link)
        s = z.eltern()
        geh(s, "medien/serien")
        s.click(".eh-serien .eh-liste .eh-vt-serie >> nth=0 >> css=summary > span")
        s.wait_for_timeout(500)
        s.evaluate("() => { const k = [...document.querySelectorAll('.eh-serien .eh-karte')].find((x) => x.querySelector('h3')?.textContent === '📺 TV-Serien'); window.scrollTo(0, k.getBoundingClientRect().top + scrollY - 70); }")
        s.wait_for_timeout(500)
        foto(s, "eltern-serien.png")
        s = z.tv()
        s.evaluate("() => window.FernsehFranzi.zeige('archiv-video')")
        s.click(".kachel[data-id=archiv-video]")
        s.wait_for_selector(".vt-reihe")
        s.wait_for_timeout(1200)
        foto(s, "videothek.png")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail")
        s.wait_for_timeout(800)
        foto(s, "videothek-film.png")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-reihe")
        for bereich, datei in (("Filme", "videothek-filme.png"), ("Serien", "videothek-serien.png")):
            s.click(".vt-bereich:has-text('%s')" % bereich)
            s.wait_for_timeout(700)
            foto(s, datei)
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail.serie")
        s.wait_for_timeout(800)
        foto(s, "videothek-serie.png")
        for _ in range(3):
            s.keyboard.press("Escape")
            s.wait_for_timeout(300)
        s.wait_for_timeout(900)
        foto(s, "bereich-filme.png")


def lernen(browser, foto):
    with Szene(browser, foto) as z:
        z.name()
        z.franzi()
        z.hub.einstellungen_aendern({"inhalte": {"klasse": 3}})
        s = z.tv()
        s.evaluate("() => document.querySelector('.kachel[data-id=ordner-lernen]').click()")
        s.wait_for_selector(".lo-start .lo-held")
        s.wait_for_timeout(900)
        foto(s, "lernen.png")
        s.locator(".lernort [data-f]", has_text="Mathe").first.click()
        s.wait_for_timeout(1200)
        foto(s, "lernpfad.png")


def mein_tag(browser, foto):
    def richte(z):
        h = z.hub
        z.name()
        z.franzi()
        h.einstellungen_aendern({"meintag": copy.deepcopy(LISTEN)})
        h.kalender_eltern_speichern({"titel": "Schwimmen", "datum": "2026-11-18", "zeit": "16:00", "symbol": "🏊"})
        h.kalender_eltern_speichern({"titel": "Oma kommt", "datum": "2026-11-19", "zeit": "15:30", "symbol": "👵"})
        ort = {"name": "Musterstadt", "lat": 50.1, "lon": 8.6}
        h.einstellungen_aendern({"wetter": {"aktiv": True, "ort": ort}})
        import time
        h.wetter.roh, h.wetter._ort, h.wetter.geholt = open_meteo(h.uhr()), dict(ort), time.time()
        h.wetter.tick = lambda *a, **k: None
        stunden = lambda *f: [{"fach": x, "faellt_aus": False} for x in f]  # noqa: E731
        h.schule.bereit = lambda: True
        h.schule.fuer_tv = lambda: {"aktiv": True, "stand": {"heute": "2026-11-18", "stunden": stunden("Deutsch", "Sport"), "frei": [], "termine": [],
                                    "morgen": {"datum": "2026-11-19", "name": "morgen", "stunden": stunden("Kunst", "Mathe"), "frei": []}}}
    with Szene(browser, foto, MORGEN) as z:
        richte(z)
        s = z.tv("#spiel-meintag")
        s.wait_for_selector(".mt-blick")
        s.wait_for_timeout(600)
        foto(s, "meintag-morgen.png")
        s.keyboard.press("Enter")
        s.wait_for_selector(".mt-held")
        s.wait_for_timeout(900)
        foto(s, "meintag-liste.png")
    with Szene(browser, foto, MITTWOCH.replace(hour=19, minute=5)) as z:
        richte(z)
        s = z.tv("#spiel-meintag")
        for _ in range(2):
            s.wait_for_timeout(700)
            s.keyboard.press("Enter")
        s.wait_for_selector(".mt-blick", timeout=15000)
        s.wait_for_timeout(5000)
        foto(s, "meintag-abend.png")


def gute_nacht(browser, foto, attrappe_link):
    BAUM.update({"Der Mondfuchs": {"Folge 1.wav": wav(), "Folge 2.wav": wav(), "cover.png": titelbild(browser, *FILME[0])},
                 "Schneckenpost": {"Kapitel 1.wav": wav(), "cover.png": titelbild(browser, *FILME[5])},
                 "Kapitän Seestern": {"Teil 1.wav": wav(), "cover.png": titelbild(browser, *FILME[1])}})
    for n in ("Kino", "Bibi Blocksberg", "Die drei ??? Kids", "Einzeln.wav"):
        BAUM.pop(n, None)
    with Szene(browser, foto, MITTWOCH.replace(hour=19, minute=10)) as z:
        z.hub.katalog_aendern([hoerbuch_app(attrappe_link)])
        z.hub.hoerbuch_stand("gute-nacht", "Der Mondfuchs", "Der Mondfuchs/Folge 2.wav", 754, dauer=2280)
        s = z.tv("#gute-nacht")
        s.wait_for_selector("img.hb-weiter-cover")
        s.wait_for_timeout(900)
        foto(s, "gute-nacht.png")


def welt(browser, foto):
    with Szene(browser, foto) as z:
        z.name(oberflaeche="franzis-welt", franzi="begleiterin")
        z.franzi()
        z.hub.einstellungen_aendern({"startseite": {"lieblinge": ["spiel-vier"], "thema": "huegel"}})
        z.hub.kalender_eltern_speichern({"titel": "Oma kommt", "datum": "2026-11-18", "zeit": "17:30", "symbol": "👵"})
        s = z.tv(schaerfe=1.5)                                # fürs Titelbild des Buchs: 300 dpi im Druck
        s.wait_for_selector("#welt .wege")
        s.wait_for_timeout(900)
        foto(s, "umschlag-franzis-welt.png")
        s = z.tv()
        s.wait_for_selector("#welt .wege")
        s.wait_for_timeout(900)
        foto(s, "franzis-welt.png")
        s.locator("[data-id=tuer-wohnung]").click()
        s.wait_for_selector("#welt.wohnung")
        s.wait_for_timeout(900)
        foto(s, "franzis-wohnung.png")


def franzi(browser, foto):
    """9.0.6: Franzis Zimmer (auch fürs README) und das Zahnputz-Spiel."""
    with Szene(browser, foto) as z:
        z.name()
        z.franzi()
        z.hub.franzi_stand(besuch=True)                            # legt den Zustand an
        z.hub.franzi_zustand["besitz"] += ["spielzeug-teddy", "moebel-regal", "spielzeug-gitarre", "moebel-mikrofon", "kleid-krone"]
        for item, x, y in (("moebel-bett", 17, 20), ("spielzeug-teddy", 24, 26), ("moebel-regal", 84, 22), ("spielzeug-gitarre", 68, 8), ("moebel-mikrofon", 90, 5)):
            z.hub.franzi_tun("setzen", item=item, x=x, y=y)
        z.hub.franzi_tun("anziehen", item="kleid-krone", an=True)
        setze(z.hub, 24)
        s = z.tv("#spiel-franzi")
        s.wait_for_selector(".fz-raum .fz-figur")
        s.wait_for_timeout(1500)
        foto(s, "franzi-zimmer.png")
        shutil.copy(os.path.join(REPO, "docs", "bilder", "buch", "franzi-zimmer.png"), os.path.join(REPO, "docs", "bilder", "franzi.png"))
        for _ in range(14):
            if "Zähne putzen" in s.inner_text(".seite-eintrag.gewaehlt"):
                break
            s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")
        s.wait_for_selector(".zp-wahl.gewaehlt")
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.querySelector('.zp-schritt.jetzt')")
        r = s.locator(".zp-leinwand").bounding_box()
        for i in range(90):                                       # ein Stück putzen, damit man Schaum und saubere Zähne sieht
            s.mouse.move(r["x"] + r["width"] * (.3 + .2 * (i % 30) / 30), r["y"] + r["height"] * (.35 + .08 * (i % 3)))
            s.wait_for_timeout(30)
        foto(s, "zaehneputzen.png")


def diamanten(browser, foto):
    """9.0.6: Startseite mit Karte und der kleinen Feier."""
    from fernsehfranzi import sparziel
    with Szene(browser, foto) as z:
        z.name(oberflaeche="studio")
        z.franzi()
        z.hub.einstellungen_aendern({"motivation": {"aktiv": True}, "startseite": {"lieblinge": ["spiel-vier", "spiel-malen"], "thema": "huegel", "ansicht": "studio"}})
        setze(z.hub, 9, 40)
        sparziel.setzen(z.hub, max(sparziel.waehlbar(z.hub), key=lambda x: x["preis"])["id"])
        s = z.tv()
        s.wait_for_selector("#st-diamanten .dk-balken")
        z.hub.diamanten_geben(2, "🎸 Bass geübt", "musik", "foto:1")
        s.wait_for_selector("#dia-feier")
        s.wait_for_timeout(900)
        foto(s, "diamanten.png")


def mein_konto(browser, foto):
    """9.1.1: Übersicht mit Karten und das Sticker-Album (vorher über feste Pfeiltasten, das traf nach dem Umbau die falsche Seite)."""
    from fernsehfranzi import sparziel
    with Szene(browser, foto) as z:
        z.name()
        z.franzi()
        z.hub.einstellungen_aendern({"motivation": {"aktiv": True}, "startseite": {"thema": "huegel"}})
        setze(z.hub, 9, 36)
        sparziel.setzen(z.hub, max(sparziel.waehlbar(z.hub), key=lambda x: x["preis"])["id"])
        for nr, x in enumerate(z.hub.familie._alle_sticker()):
            if nr % 5 == 0:
                z.hub.familie.sticker(x[0])
        z.hub.familie.meldungen_gesehen([m["nr"] for m in z.hub.familie.offene_meldungen()])
        s = z.tv()
        geh(s, "spiel-konto")
        s.wait_for_timeout(1200)
        foto(s, "mein-konto.png")
        s.click(".overlay >> text=Meine Sticker")
        s.wait_for_timeout(1200)
        foto(s, "sticker.png")


def jugend(browser, foto):
    with Szene(browser, foto) as z:
        h = z.hub
        h.richtlinie_im_hintergrund = h.richtlinie_aktualisieren
        z.name("jugend", franzi="aus", oberflaeche="klar")
        from fernsehfranzi import daten
        daten.schreibe_json(os.path.join(z.ordner, "woche.json"), {"2026-11-16": {"genutzt_min": 95}, "2026-11-17": {"genutzt_min": 120}})
        h.wochenkonto_setzen({"aktiv": True, "woche_min": 840, "tag_max_min": {"schultag": 120, "frei": 240}, "teile": False})
        nr = lambda: h.vereinbarung_stand("eltern")["nr"]  # noqa: E731
        h.vereinbarung_handeln("eltern", {"aktion": "vorschlagen", "nr": nr(), "regeln": ["Hausaufgaben vor dem Fernseher", "Handy aus um 21 Uhr"]})
        h.vereinbarung_handeln("jugend", {"aktion": "zustimmen", "nr": nr()})
        h.vereinbarung_handeln("eltern", {"aktion": "vorschlagen", "nr": nr(), "regeln": ["Hausaufgaben vor dem Fernseher", "Handy aus um 21:30 Uhr", "Samstag ist Filmabend"]})
        s = z.tv("#spiel-konto")
        for karte, name in (("Wochenkonto", "wochenkonto"), ("Vereinbarung", "vereinbarung"), ("Was Eltern sehen", "einblick")):
            s.locator(".ue-karte", has_text=karte).first.click()
            s.wait_for_timeout(900)
            foto(s, "jugend-%s.png" % name)
            s.keyboard.press("Escape")
            s.wait_for_selector(".ue-karte")


def eltern_seite(browser, foto):
    with Szene(browser, foto) as z:
        z.name()
        s = z.eltern()
        s.click(".eh-leiste >> text=Menü")
        s.wait_for_timeout(600)
        foto(s, "eltern-alles.png")
        s.locator(".eh-menue-suche:visible").first.fill("wer schaut")
        s.wait_for_timeout(1500)
        foto(s, "eltern-suche.png")
        geh(s, "familie/profile")
        foto(s, "eltern-personen.png")
        s.click("text=+ Person hinzufügen")
        s.wait_for_timeout(500)
        s.locator(".ew-neu").scroll_into_view_if_needed()
        s.evaluate("document.querySelector('.ew-neu').scrollIntoView()")
        foto(s, "eltern-person-neu.png")


def musik_und_buecher(browser, foto):
    """Handbuch, Kapitel 4: die Musik-Kachel mit Reitern und die Auswahl auf der Eltern-Seite (erfundene Namen)."""
    from fernsehfranzi import medienscan
    datei, gross = b"\0" * 100, b"\0" * 5000
    BAUM["_Bücher"] = {"Die Mondbande": {"%03d-%s" % (n, t): {"01.mp3": datei, "02.mp3": datei} for n, t in enumerate(("Nachtwache", "Sternenjagd", "Der leise Dieb"), 1)},
                       "Käptn Pudding": {"%d Der Schatz.mp3" % n: gross for n in range(1, 6)}, "Waldgeschichten": {"01.mp3": datei, "02.mp3": datei},
                       "Lila und der Drache": {"01.mp3": datei, "02.mp3": datei}, "Das Haus am Fluss": {"01.mp3": datei, "02.mp3": datei}}
    BAUM["_Musik"] = {"Kinderlieder": {"01.mp3": datei, "02.mp3": datei}}
    grenze, medienscan.FOLGE_AB_BYTES = medienscan.FOLGE_AB_BYTES, 1000
    attrappe, link = starte_attrappe()
    try:
        with Szene(browser, foto) as z:
            z.name()
            z.hub.einstellungen_aendern({"archiv": {"musik": {"ordner": link + "/_Musik", "freigaben": {"Kinderlieder": {}}}}})
            z.hub.metadaten.daten["katalog"]["musik"] = {"eintraege": [{"pfad": "Kinderlieder", "name": "Kinderlieder", "typ": "album", "gruppe": "", "kuenstler": ""}],
                                                         "kategorien": [], "zeit": z.hub.uhr().isoformat()}
            apps = z.hub.eltern_daten()["apps"]
            for a in apps:
                if a["id"] == "gute-nacht":
                    a.update(start=link + "/_Bücher", aktiv=True)
            z.hub.katalog_aendern(apps)
            z.hub.medienarchiv.hoerbuecher_scannen(warten=True)
            z.hub.diamanten_geben(45, "Test", "meintag", "foto:h")
            z.hub.hoerbuchshop.eltern_aktion({"was": "stufe", "pfade": ["Waldgeschichten", "Lila und der Drache"], "stufe": "gratis"})
            z.hub.hoerbuchshop.eltern_aktion({"was": "stufe", "pfade": ["Das Haus am Fluss"], "stufe": "aus"})
            z.hub.hoerbuchshop.einstellen({"hoerbuch_an": True})
            z.hub.hoerbuchshop.kaufen("Die Mondbande/001-Nachtwache", 15)
            s = z.tv()
            s.evaluate("() => window.FernsehFranzi.zeige('archiv-musik')")
            s.click(".kachel[data-id=archiv-musik]", timeout=6000)
            s.click(".mu-reiter:has-text('Hörbücher')")
            s.wait_for_selector(".mu-karte")
            s.wait_for_timeout(700)
            foto(s, "musik-hoerbuecher.png")
            s = z.eltern()
            geh(s, "musik/hoerbuecher/auswahl")
            s.click(".eh-archiv-gruppe > summary")
            s.wait_for_timeout(500)
            s.evaluate("document.querySelector('.eh-tabs').scrollIntoView()")
            foto(s, "eltern-hoerbuecher.png")
            geh(s, "heute")
            foto(s, "eltern-menue.png")
            geh(s, "regeln/zeit/tag")
            foto(s, "eltern-zeit.png")
    finally:
        attrappe.shutdown()
        BAUM.pop("_Bücher", None)
        BAUM.pop("_Musik", None)
        medienscan.FOLGE_AB_BYTES = grenze


def neue_app(browser, foto):
    """Handbuch, Kapitel „Neue Apps“: das Formular und danach die Regeln der angelegten App (erfundene Adresse)."""
    with Szene(browser, foto) as z:
        z.name()
        s = z.eltern()
        geh(s, "apps")
        s.click(".eh-neu > summary")
        s.fill(".eh-neu input[type=text]", "Rechen-Insel")
        s.fill(".eh-neu input[type=url]", "https://lernen.example/rechnen")
        s.evaluate("document.querySelector('.eh-neu').scrollIntoView()")
        s.wait_for_timeout(400)
        foto(s, "eltern-app-neu.png")
        s.click(".eh-neu >> text=Anlegen >> nth=-1")
        s.wait_for_timeout(1500)
        geh(s, "apps/rechen-insel")
        foto(s, "eltern-app-regeln.png")


def alle(browser, foto):
    vorher = dict(BAUM)
    attrappe, link = starte_attrappe()
    try:
        videothek(browser, foto, link)
        gute_nacht(browser, foto, link)
    finally:
        attrappe.shutdown()
        attrappe.server_close()
        BAUM.clear()
        BAUM.update(vorher)
    for szene in (lernen, mein_tag, welt, franzi, diamanten, mein_konto, jugend, eltern_seite, musik_und_buecher, neue_app):
        szene(browser, foto)
