"""Bildschirmfotos der Bereiche aus Version 9, aufgerufen von bildschirmfotos.py.

Jede Szene hat ihren eigenen Beispielstand mit gestellter Uhr. Filme, Hörbücher und Titelbilder sind erfunden
und werden hier gezeichnet, es kommt nichts aus dem Netz.
"""
import copy
import os
import shutil
import tempfile
import threading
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
         ("Das Geheimnis im Leuchtturm", "🗼", "#1e293b", "#ef4444"), ("Schneckenpost", "🐌", "#7c2d12", "#fdba74"))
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


def videothek(browser, foto, attrappe_link):
    with Szene(browser, foto) as z:
        h = z.hub
        z.name()
        BAUM["Kino"] = {n + ".mp4": b"\x00" * 4000 for n, *_ in FILME}
        h.einstellungen_aendern({"archiv": {"video": {"ordner": attrappe_link, "freigaben": {"Kino": {}}}}, "videothek": {}})
        h.videothek.scannen(warten=True)
        for nr, (n, *bild) in enumerate(FILME):
            pfad = "Kino/%s.mp4" % n
            h.videothek.laengen()[pfad] = (78 + 4 * nr) * 60
            h.medienarchiv.medien_cover("filme", pfad, titelbild(browser, n, *bild))
        setze(h, 65)
        if h.videothek.d["vorschlag"] is None:
            h.videothek.wochenwechsel(z.uhr())
        h.videothek.paket_aendern({"aktion": "ja", "titel": ["Kino/%s.mp4" % n for n, *_ in FILME[:5]]})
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
        s.keyboard.press("Escape")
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
        s.wait_for_selector(".kt-karte")
        for schritte, name in ((1, "wochenkonto"), (3, "vereinbarung"), (1, "einblick")):
            for _ in range(schritte):
                s.keyboard.press("ArrowRight")
                s.wait_for_timeout(300)
            s.wait_for_timeout(900)
            foto(s, "jugend-%s.png" % name)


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
    for szene in (lernen, mein_tag, welt, franzi, diamanten, jugend, eltern_seite):
        szene(browser, foto)
