"""8.0.73: Spiele und Player werden erst beim Öffnen geladen; Lieblinge im Leerlauf vorladen."""
import os
import re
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
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JS = os.path.join(REPO, "web", "js")


def lies(pfad):
    with open(pfad, encoding="utf-8") as f:
        return f.read()


class Tabelle(unittest.TestCase):
    def test_symbole_wie_in_den_modulen(self):
        start = lies(os.path.join(JS, "start.js"))
        tabelle = start[start.index("const SPIEL_INFO = {"):start.index("};", start.index("const SPIEL_INFO = {"))]
        eintraege = re.findall(r'"(spiel-[a-z]+)": \["([^"]+)", "([a-z]+)"\]', tabelle)
        self.assertGreaterEqual(len(eintraege), 25)                   # 8.1: weniger, dafür ausgereifte Spiele
        for app_id, symbol, modul in eintraege:
            text = lies(os.path.join(JS, "spiele", modul + ".js"))
            nach = text[text.index("export default {"):]
            self.assertIn('symbol: "%s"' % symbol, nach[:300], "%s (%s)" % (app_id, modul))

    def test_keine_statischen_spielimporte(self):
        start = lies(os.path.join(JS, "start.js"))
        statisch = re.findall(r'^import .* from "\./spiele/([a-z-]+)\.js";', start, re.M)
        self.assertEqual(sorted(statisch), ["gestalten", "kern"])
        for player in ("hoerbuch", "musik", "youtube", "video"):
            self.assertNotRegex(start, r'^import .* from "\./%s\.js";' % player)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class ImBrowser(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-8073-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15, 0)))        # Samstag, keine Sperrzeit
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_laedt_erst_beim_oeffnen(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            fehler, geholt = [], []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.on("request", lambda r: geholt.append(r.url))
            seite.goto(URL + "/")
            seite.wait_for_selector(".kachel")
            seite.wait_for_timeout(500)
            self.assertFalse([u for u in geholt if "/js/spiele/keks.js" in u or "/js/video.js" in u])
            self.assertTrue(any("/js/spiele/kern.js" in u for u in geholt))
            self.assertGreater(seite.evaluate("window.FernsehFranzi.startMs"), 0)
            seite.evaluate("location.hash = '#spiel-keks'")
            seite.wait_for_selector(".overlay .knopfreihe .knopf")             # Keks-Wache: Karte wählen
            self.assertTrue(any("/js/spiele/keks.js" in u for u in geholt))
            seite.keyboard.press("Escape")
            seite.wait_for_function("() => !document.querySelector('#overlay-wurzel .overlay')")
            self.assertEqual(fehler, [])
            b.close()

    def test_stop_waehrend_des_ladens(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.route("**/js/spiele/memory.js", lambda route: (seite.wait_for_timeout(800), route.continue_()))
            seite.goto(URL + "/")
            seite.wait_for_selector(".kachel")
            seite.evaluate("location.hash = '#spiel-memory'")
            seite.wait_for_selector(".overlay-inhalt.laedt")
            seite.keyboard.press("Escape")
            seite.wait_for_timeout(1500)
            self.assertEqual(seite.evaluate("document.querySelectorAll('#overlay-wurzel .overlay').length"), 0)
            self.assertIsNone(seite.evaluate("window.FernsehFranzi.zustand.overlay"))
            self.assertEqual(fehler, [])
            b.close()

    def test_lieblinge_werden_vorgeladen(self):
        self.hub.einstellungen["startseite"] = {"lieblinge": ["spiel-puzzle"], "thema": "huegel"}
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            geholt = []
            seite.on("request", lambda r: geholt.append(r.url))
            seite.clock.install()
            seite.goto(URL + "/")
            seite.wait_for_selector(".kachel")
            seite.clock.run_for(12000)
            seite.wait_for_timeout(800)
            self.assertTrue(any("/js/spiele/puzzle.js" in u for u in geholt))
            b.close()


if __name__ == "__main__":
    unittest.main()
