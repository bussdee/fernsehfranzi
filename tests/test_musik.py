"""3.5 Song-Suche auf ultimate-guitar.com - seit 8.1 im „📖 Songbuch“ des Bass-Abenteuers (die Musik-Akademie mit Gitarre,
Keyboard, Singen und Aufnehmen ist entfernt)."""
import json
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
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

NACHMITTAG = datetime(2026, 11, 18, 15, 0)
FOTOS = os.path.join(REPO, ".local", "bildschirm")


class SongSuche(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-musik-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(NACHMITTAG))

    def test_suche_oeffnet_ultimate_guitar_und_zaehlt_als_lernen(self):
        ok, text = self.hub.musik_suche("  wonderwall   oasis ")
        self.assertTrue(ok)
        auftrag = self.hub.auftraege[-1]
        self.assertEqual(auftrag["url"], "https://www.ultimate-guitar.com/search.php?search_type=title&value=wonderwall+oasis")
        self.assertEqual(self.hub.aktuell, "spiel-bassabenteuer")
        self.hub.kiosk_ort("https://tabs.ultimate-guitar.com/tab/oasis/wonderwall-chords-27596")
        self.assertEqual(self.hub.aktuell, "spiel-bassabenteuer", "Akkordseite gehört zum Songbuch (Lernen)")
        with self.assertRaises(ValueError):
            self.hub.musik_suche("a")

    def test_ultimate_guitar_in_der_whitelist(self):
        self.hub.richtlinie_aktualisieren()
        with open(os.path.join(self.ordner, "whitelist-richtlinie.json")) as f:
            self.assertIn("tabs.ultimate-guitar.com", json.load(f)["domains"])

    def test_musik_akademie_entfernt(self):
        self.assertNotIn("spiel-bass", [k["id"] for k in self.hub.kacheln()])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class SongbuchImBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-musik-")
        cls.hub = neuer_hub(cls.ordner, Uhr(NACHMITTAG))
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                                   "--autoplay-policy=no-user-gesture-required"])
        os.makedirs(FOTOS, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self):
        seite = self.browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
        self.addCleanup(seite.close)
        self.fehler = []
        seite.on("pageerror", lambda e: self.fehler.append(str(e)))
        seite.goto(URL + "/#spiel-bassabenteuer/songbuch")
        seite.wait_for_selector(".ba-songbuch")
        return seite

    def test_song_suche(self):
        seite = self.seite()
        seite.keyboard.press("Enter")                                   # „Tabs & Akkorde suchen“ steht vorn
        seite.wait_for_selector(".such-tastatur")
        for taste in "abba":
            seite.keyboard.press(taste)                                 # echte Tastatur geht auch
        self.assertEqual(seite.inner_text(".such-feld"), "abba")
        for _ in range(4):
            seite.keyboard.press("ArrowDown")                           # bis zu „Suchen“
        seite.keyboard.press("Enter")
        seite.wait_for_timeout(500)
        self.assertIn("value=abba", self.hub.auftraege[-1]["url"])
        seite.screenshot(path=os.path.join(FOTOS, "musik-suche.png"))
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
