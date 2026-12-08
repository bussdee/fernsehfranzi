"""8.0.15: Waschen-Minispiel - Schmutzflecken wegschrubben (Logik und im Browser)."""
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

from fernsehfranzi import franzi, meintag, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

# 8.0.37: Die Geschichte des Tages öffnet sich als Karte und fängt Tasten ab - diese älteren Tests prüfen anderes.
from unittest import mock as _mock  # noqa: E402
from fernsehfranzi import franzi as _franzi_8037  # noqa: E402
from testport import PORT, URL  # noqa: E402
_OHNE_GESCHICHTE = _mock.patch.object(_franzi_8037, "geschichte_heute", lambda z, jetzt: False)


def setUpModule():
    _OHNE_GESCHICHTE.start()


def tearDownModule():
    _OHNE_GESCHICHTE.stop()


try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TAG = datetime(2026, 11, 30, 15)
EIN = franzi.einstellungen({"aktiv": True})
FOTOS = os.path.join(REPO, ".local", "bildschirm")


class Logik(unittest.TestCase):
    def test_anteil_macht_sauber(self):
        z, _ = franzi.besuch(EIN, {}, TAG)
        z["werte"]["sauber"] = 20.0
        z = franzi.gewaschen(EIN, z, TAG, anteil=100)
        self.assertAlmostEqual(z["werte"]["sauber"], 65.0)
        self.assertEqual(z["reaktion"]["gesicht"], "jubel")
        z["werte"]["sauber"] = 20.0
        z = franzi.gewaschen(EIN, z, TAG, anteil=0)
        self.assertAlmostEqual(z["werte"]["sauber"], 28.0)
        z = franzi.gewaschen(EIN, z, TAG, anteil="alles")       # Unsinn zählt wie 0
        self.assertAlmostEqual(z["werte"]["sauber"], 36.0)

    def test_im_bad_staerker(self):
        z, _ = franzi.besuch(EIN, {}, TAG)
        z["werte"]["sauber"] = 10.0
        z["raum"] = "raum-bad"
        z = franzi.gewaschen(EIN, z, TAG, anteil=100)
        self.assertAlmostEqual(z["werte"]["sauber"], 75.0)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImBrowser(unittest.TestCase):
    def test_schrubben(self):
        ordner = tempfile.mkdtemp(prefix="ff-waschen-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(datetime(2026, 11, 28, 15, 0))
        hub = neuer_hub(ordner, uhr)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 4, "preise": {}, "angebote": []}
        z, _ = franzi.besuch(franzi.einstellungen({"aktiv": True}), {}, uhr())
        z["werte"]["sauber"] = 15.0
        hub.franzi_zustand = z
        hub.meintag_zustand = meintag.zustand_fuer(hub.meintag_zustand, uhr().date())
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#spiel-franzi")
            seite.wait_for_selector(".fz-raum .fz-figur")
            seite.wait_for_timeout(600)
            seite.keyboard.press("ArrowDown")                    # Waschen
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".fz-spiel canvas.spielfeld")
            seite.wait_for_function("() => document.querySelector('.fz-spiel .punkte').textContent.includes('Flecken')")
            for t in ["ArrowRight"] * 6 + ["ArrowDown"] * 3 + ["Enter"] * 4 + ["ArrowRight"] * 3 + ["Enter"] * 4:
                seite.keyboard.press(t)
                seite.wait_for_timeout(40)
            os.makedirs(FOTOS, exist_ok=True)
            seite.screenshot(path=os.path.join(FOTOS, "franzi-waschen.png"))
            seite.keyboard.press("Escape")
            seite.wait_for_function("() => !document.querySelector('.fz-spiel canvas')")
            seite.wait_for_timeout(800)
            self.assertGreater(hub.franzi_zustand["werte"]["sauber"], 15.0)
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
