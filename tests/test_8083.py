"""8.0.83: „Erst nach dem Lernen“ und „Bewegungspause“ direkt in der App-Liste der Eltern-Seite."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
FOTOS = os.path.join(REPO, ".local", "bildschirm", "8083")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AppListe(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8083-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 5, 15)))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = "http://127.0.0.1:%d/" % server.server_address[1]

    def spiel(self, app_id):
        return next(a for a in self.hub.spielzimmer() if a["id"] == app_id)

    def test_schalter_in_der_liste(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            for name, groesse in (("handy", {"width": 390, "height": 844}), ("pc", {"width": 1366, "height": 800})):
                seite = b.new_page(viewport=groesse)
                fehler = []
                seite.on("pageerror", lambda e: fehler.append(str(e)))
                seite.goto(self.url)
                seite.fill(".eh-pin", PIN)
                seite.click("text=Anmelden")
                seite.wait_for_selector(".eh-leiste, .eh-menue", timeout=10000)
                seite.evaluate("location.hash = '#apps/bereich-spiele'")
                zeile = seite.locator('.eh-app-zeile[data-app="spiel-snake"]')
                zeile.wait_for()
                lernen = zeile.locator(".eh-app-chip", has_text="erst lernen")
                pause = zeile.locator(".eh-app-chip", has_text="Pause")
                self.assertEqual(lernen.count(), 1)
                self.assertEqual(pause.count(), 1)
                os.makedirs(FOTOS, exist_ok=True)
                seite.screenshot(path=os.path.join(FOTOS, "apps-spiele-%s.png" % name), full_page=False)
                if name == "handy":
                    vorher = lernen.get_attribute("aria-pressed")
                    lernen.click()
                    seite.wait_for_timeout(800)
                    self.assertNotEqual(lernen.get_attribute("aria-pressed"), vorher)
                    self.assertEqual(self.spiel("spiel-snake").get("erst_lernen"), vorher != "true")
                    pause.click()
                    seite.wait_for_timeout(800)
                    self.assertEqual(self.spiel("spiel-snake").get("bewegung"), pause.get_attribute("aria-pressed") == "true")
                    self.assertTrue(seite.evaluate("location.hash").startswith("#apps"))      # kein Sprung auf die Detailseite
                    breite = seite.evaluate("document.documentElement.scrollWidth")
                    self.assertLessEqual(breite, 390, "nichts ragt seitlich heraus")
                self.assertEqual(fehler, [])
                seite.close()
            b.close()


if __name__ == "__main__":
    unittest.main()
