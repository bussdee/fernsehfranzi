"""v9 P18: Benachrichtigungs-Center am Fernseher - Taste, Gruppen, gelesen, getrennte Zähler, Karten darunter, ohne Diamanten kein Shop."""
import os
import sys
import threading
import unittest
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernsehfranzi import web  # noqa: E402
from test_v9_eingang import Basis  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ZAEHLER = "() => ['post-marke', 'glocke'].map((i) => document.getElementById(i).innerText.trim())"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Center(Basis):
    def setUp(self):
        super().setUp()
        self.h.einstellungen["franzi"] = {"aktiv": True}
        self.h.system.retropie_zustand = lambda: (False, False)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.b = self.pw.chromium.launch()
        self.addCleanup(self.b.close)
        self.fehler = []

    def seite(self, ziel="/"):
        s = web.baue_server(web.KioskHandler, self.h, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        p = self.b.new_context(viewport={"width": 1280, "height": 720}, bypass_csp=True).new_page()
        p.set_default_timeout(8000)
        p.on("pageerror", lambda e: self.fehler.append(str(e)))
        p.goto("http://127.0.0.1:%d%s" % (s.server_address[1], ziel))
        p.wait_for_function("() => window.FernsehFranzi?.startMs")
        return p

    def test_zwei_orte_zwei_zaehler(self):
        self.h.familie.nachricht("Abends – los geht's!", quelle="Mein Tag")
        self.h.postfaecher.zustellen("Der Speicher ist fast voll.", "system", "Fernseher", wie="still")
        self.h.postfaecher.zustellen("Der Controller ist verbunden.", "system", "Fernseher", wie="still")
        self.h.eltern_nachricht("Essen ist fertig!")
        s = self.seite()
        s.wait_for_function("() => document.getElementById('post-marke').innerText.trim() === '1 neu'")
        self.assertEqual(s.evaluate(ZAEHLER), ["1 neu", "2"], "der kurze Hinweis stand schon auf dem Bildschirm und zählt nicht")
        s.keyboard.press("F9")                                                    # auch über der Karte: das Center liegt oben und hat die Tasten
        s.wait_for_selector("#mitteilungen .mz-eintrag")
        text = s.inner_text("#mitteilungen")
        self.assertIn("Der Speicher ist fast voll.", text)
        self.assertNotIn("Essen ist fertig!", text, "Nachrichten von Menschen stehen im Postfach")
        self.assertIn("Eine neue Nachricht", text)
        for _ in range(2):                                                        # 9.3: ganz oben steht der Timer
            s.keyboard.press("ArrowDown")
        s.wait_for_selector(".mz-knopf.gewaehlt:has-text('Alle gelesen')")
        s.keyboard.press("Enter")
        s.wait_for_function("() => !document.querySelector('.mz-eintrag.neu')")
        self.assertEqual(s.locator(".mz-eintrag").count(), 3, "gelesen heißt nicht weg")
        s.wait_for_function("() => document.getElementById('glocke').innerText.trim() === ''")
        self.assertEqual(s.evaluate(ZAEHLER)[0], "1 neu", "die Nachricht bleibt ungelesen")
        s.keyboard.press("F9")
        s.wait_for_selector("#mitteilungen", state="detached")
        self.assertEqual(self.fehler, [])

    def test_leer_und_ohne_franzi(self):
        self.franzi("aus")
        s = self.seite()
        s.click("#glocke")
        s.wait_for_selector("#mitteilungen .mz-leer:has-text('Hier ist alles ruhig.')")
        s.keyboard.press("Escape")
        self.h.familie.nachricht("Abends – los geht's!", quelle="Mein Tag")
        s.click("#glocke")
        s.wait_for_selector(".mz-gruppe:has-text('Erinnerungen')")
        self.assertNotIn("Franzi", s.inner_text("#mitteilungen"))
        self.assertEqual(self.fehler, [])

    def test_ohne_diamanten_kein_shop_und_kein_zaehler(self):
        for erlaubt in (True, False):
            with self.subTest(erlaubt=erlaubt), mock.patch.object(self.h.diamanten, "erlaubt", return_value=erlaubt):
                s = self.seite("/#spiel-franzi")
                s.wait_for_selector(".overlay :text('Kleiderschrank'), .overlay :text('Schrank')")
                text = s.inner_text(".overlay")
                self.assertEqual(["💎" in text, "Shop" in text], [erlaubt, erlaubt])
                s.context.close()
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
