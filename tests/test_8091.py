"""8.0.91: Bei 720p ordnet Chromium wie bei 1920x1080 an (Faktor 2/3) - keine „hineingezoomten“ Seiten."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import kiosk  # noqa: E402


class Schalter(unittest.TestCase):
    def setUp(self):
        self.daten = tempfile.mkdtemp(prefix="ff-8091-")
        self.addCleanup(shutil.rmtree, self.daten, True)

    def test_720p_mit_faktor(self):
        self.assertIn("--force-device-scale-factor=0.6667", kiosk.Kiosk(self.daten).zusatz_schalter())

    def test_1080p_ohne_faktor(self):
        with open(os.path.join(self.daten, "einstellungen.json"), "w") as f:
            json.dump({"chromium": {"aufloesung": "1080p"}}, f)
        self.assertNotIn("--force-device-scale-factor=0.6667", kiosk.Kiosk(self.daten).zusatz_schalter())


class EchterChromium(unittest.TestCase):
    def test_seite_sieht_1920_breite(self):
        from test_kiosk_py import CHROMIUM, TestKiosk
        if not (CHROMIUM and os.path.exists(CHROMIUM)):
            self.skipTest("Chromium aus Playwright fehlt")
        daten = tempfile.mkdtemp(prefix="ff-8091k-")
        self.addCleanup(shutil.rmtree, daten, True)

        class Fenster720(TestKiosk):
            def chromium_befehl(self):
                b = super().chromium_befehl()
                return b[:-1] + ["--window-size=1280,720"] + b[-1:]
        k = Fenster720(daten)
        k.starte_chromium()
        self.addCleanup(k.chromium.kill)
        k.oeffne("data:text/html,<p>x</p>")
        time.sleep(1)
        # am Gerät ist der Bildschirm 1280 Pixel breit; mit Faktor 2/3 sieht die Seite 1920 CSS-Pixel (headless zeigt nur den Faktor)
        faktor = k.pipe.senden("Runtime.evaluate", {"expression": "devicePixelRatio", "returnByValue": True}, sitzung=k.sitzung)["result"]["value"]
        self.assertAlmostEqual(faktor, 0.6667, places=3)


if __name__ == "__main__":
    unittest.main()
