"""8.0.184: Bereich „Internet“ auf der Startseite; jede App (auch eingebaute) lässt sich in einen Bereich verschieben."""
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

from fernsehfranzi import katalog, kern, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80184-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 11, 15, 0)))

    def test_bereich_internet_gueltig(self):
        self.assertIn("internet", katalog.BEREICHE)
        self.assertEqual(self.hub.app("spiel-browser")["bereich"], "internet")

    def test_eingebaute_app_verschieben(self):
        self.hub.einstellungen_aendern({"spielzimmer": {"spiel-keks": {"bereich": "lernen"}, "spiel-browser": {"bereich": "start"}}})
        self.assertEqual(self.hub.app("spiel-keks")["bereich"], "lernen")
        self.assertEqual(self.hub.app("spiel-browser")["bereich"], "start")
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"spielzimmer": {"spiel-keks": {"bereich": "keller"}}})

    def test_oberflaeche(self):
        js = open(os.path.join(REPO, "web", "js", "eltern-apps.js"), encoding="utf-8").read()
        self.assertIn('"erst_lernen", "bereich", "lernen"]', js)
        self.assertNotIn('if (!eingebaut) {\n      allgemein.push(zeile("Bereich auf der Startseite"', js)
        self.assertIn("bereich", kern.SPIELZIMMER_FELDER)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Startseite(unittest.TestCase):
    def test_internet_bereich(self):
        ordner = tempfile.mkdtemp(prefix="ff-80184s-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 11, 15, 0)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            zuordnung = s.evaluate("""async () => {
              const { bereichVon, BEREICHE } = await import('/js/gemeinsam.js');
              const z = {}; for (const a of FernsehFranzi.zustand.alle) z[a.id] = bereichVon(a);
              return { z, bereiche: BEREICHE.map((x) => x.id) };
            }""")
            b.close()
        self.assertIn("internet", zuordnung["bereiche"])
        z = zuordnung["z"]
        self.assertEqual(z.get("spiel-browser", "internet"), "internet")     # ohne Browser am Testrechner nicht in der Liste
        self.assertEqual((z["klassenkiste"], z["kinderwelten"]), ("lernen", "ruhe"))   # v9: nach dem, was man vorhat, statt „Netzwerk“
        self.assertNotEqual(z.get("plex", "filme"), "internet")
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
