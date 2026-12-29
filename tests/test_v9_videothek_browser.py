"""v9: Videothek im Browser mit dem echten Server - ausleihen, ansehen, anhalten, am nächsten Tag weiterschauen, einen anderen
Film zurückgeben, freundliches Ende, Sperrzeit und die Eltern-Seite."""
import os
import threading
import unittest


import test_v9_videothek as vt
from fernsehfranzi import web
from test_hoerbuch import BAUM
from test_video import testvideo

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = "482913"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class VideothekImBrowser(vt.Basis):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        super().tearDownClass()

    def einrichten(self, **zeit):
        film = testvideo()

        def filme(baum):
            for name, wert in baum.items():
                if isinstance(wert, dict):
                    filme(wert)
                elif name.endswith((".mp4", ".mkv", ".webm")):
                    baum[name] = film
        filme(BAUM)
        super().einrichten(**zeit)

    def seite(self, klasse=web.KioskHandler, breite=1280, hoehe=720):
        server = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        kontext = self.browser.new_context(viewport={"width": breite, "height": hoehe}, bypass_csp=True)
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        s.set_default_timeout(12000)
        self.addCleanup(s.unroute_all, behavior="ignoreErrors")
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        return s

    def videothek(self):
        s = self.seite()
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        s.evaluate("() => window.FernsehFranzi.zeige('archiv-video')")
        s.click(".kachel[data-id=archiv-video]")
        s.wait_for_selector(".vt-reihe, .vt .b-leer")
        return s

    def text(self, s, was):
        s.wait_for_function("t => document.querySelector('.vt')?.innerText.includes(t)", arg=was, timeout=10000)

    def leihe_den_ersten(self, s):
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-dialog")
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")
        s.keyboard.press("Enter")                                      # doppelt gedrückt: bezahlt nur einmal
        self.text(s, "Ausgeliehen")
        s.wait_for_timeout(600)
        self.assertEqual(s.locator(".vt-dialog, .vt-video").count(), 0, "der zweite Druck löst nichts aus")

    def spielt(self, s):
        s.wait_for_function("() => { const v = document.querySelector('.vt-video'); return v && v.currentTime > 0.3 && !v.paused; }", timeout=15000)

    def test_leihen_ansehen_morgen_weiter_anderen_zurueckgeben(self):
        s = self.videothek()
        self.leihe_den_ersten(s)
        self.assertEqual(self.geld, 80)
        self.assertEqual([x["zustand"] for x in self.v.aktive()], ["offen"])
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Ansehen')")
        s.keyboard.press("Enter")
        self.spielt(s)
        s.evaluate("() => { document.querySelector('.vt-video').currentTime = 7; }")
        s.wait_for_timeout(300)
        s.keyboard.press("Enter")                                      # Pause
        s.wait_for_selector(".vt-pause:has-text('angehalten')")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Weiterschauen')")
        teil = self.v.aktive()[0]["teile"][0]
        self.assertGreaterEqual(teil["s"], 6)
        self.weiter(86400)                                             # am nächsten Tag, Fernseher frisch gestartet
        self.neustart()
        s = self.videothek()
        self.assertEqual(s.inner_text(".vt-reihe h2 >> nth=0"), "Weiterschauen")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Weiterschauen')")
        s.keyboard.press("Enter")
        self.spielt(s)
        self.assertGreaterEqual(s.evaluate("() => document.querySelector('.vt-video').currentTime"), 5)
        self.assertEqual(self.geld, 80)
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-buehne", state="detached")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-reihe")
        s.keyboard.press("ArrowDown")                                  # heute einen anderen ausleihen und zurückgeben
        self.leihe_den_ersten(s)
        self.assertEqual(self.geld, 60)
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-dialog:has-text('zurückgeben')")
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Ausleihen')")
        self.assertEqual(self.geld, 80)
        self.assertEqual(self.fehler, [])

    def test_nach_dem_film_ist_schluss(self):
        s = self.videothek()
        self.leihe_den_ersten(s)
        s.keyboard.press("Enter")
        self.spielt(s)
        self.v.aktive()[0]["teile"][0]["geschaut"] = 5000              # der Testfilm ist nur 14 s lang
        s.evaluate("() => { const v = document.querySelector('.vt-video'); v.currentTime = v.duration - 0.5; }")
        s.wait_for_selector(".vt-schluss .vt-idee")
        self.assertIn("Das war", s.inner_text(".vt-schluss h1"))
        self.assertEqual(s.locator(".vt-schluss .b-knopf").all_inner_texts(), ["Zur Videothek"])
        self.assertEqual(self.v.aktive(), [])
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-detail")
        self.assertEqual(self.fehler, [])

    def test_kurz_vor_der_sperrzeit_wird_gewarnt(self):
        self.uhr.jetzt = self.uhr.jetzt.replace(hour=18, minute=20)
        s = self.videothek()
        self.leihe_den_ersten(s)
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-dialog:has-text('Du schaffst heute')")
        self.assertEqual(s.locator(".vt-video").count(), 0)
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")
        self.spielt(s)
        self.assertEqual(self.fehler, [])

    def test_suche_mit_bildschirmtasten_und_nichts_freigegeben(self):
        s = self.videothek()
        s.keyboard.press("ArrowUp")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-suche")
        self.assertEqual(s.locator(".vt-raster .vt-karte").count(), len(self.v.titel()))
        s.keyboard.type("xyz")
        s.wait_for_selector("text=Nichts gefunden")
        s.keyboard.press("Backspace")
        s.keyboard.press("Backspace")
        s.keyboard.press("Backspace")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-reihe")
        self.hub.einstellungen_aendern({"archiv": {"video": {"ordner": self.link, "freigaben": {}}}})
        s.evaluate("() => fetch('/api/videothek').then((r) => r.json()).then((d) => { window.leer = d; })")
        s.wait_for_function("() => window.leer && !window.leer.titel.length && !window.leer.paket.length")
        self.assertEqual(self.fehler, [])

    def test_eltern_schalten_archiv_und_preis(self):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        s = self.seite(web.LanHandler, 390, 844)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.evaluate("() => { location.hash = '#medien/videothek'; }")
        s.wait_for_selector(".eh-vt-tage", state="attached")
        if s.locator("text=Verstanden").count():
            s.click("text=Verstanden")
        s.get_by_label("Freies Archiv").click()
        s.wait_for_selector("text=Tagesgrenze an Schultagen")
        self.assertTrue(self.v.e()["archiv"])
        s.click(".eh-tabs [data-tab=regeln]")
        with s.expect_response("**/api/eltern/videothek"):
            s.get_by_label("Preis für einen Film").fill("25")
        self.assertEqual(self.v.e()["preis"], 25)
        self.assertLessEqual(s.evaluate("() => document.documentElement.scrollWidth"), 390)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
