"""8.0.19: Leistung - YouTube auf dem Pi 3 ab Werk aus (mit 480p erlaubbar), Abrufe ruhen, während eine App läuft."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Leistung(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8019-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 11, 30, 15)))

    def youtube_kacheln(self):
        return [k["id"] for k in self.hub.kacheln() if k.get("typ") == "youtube"]

    def test_pi3_ohne_youtube(self):
        if not any(a.get("typ") == "youtube" for a in self.hub.katalog):
            self.skipTest("kein YouTube im Katalog")
        self.assertTrue(self.youtube_kacheln(), "PC: YouTube da")
        self.hub.system.leistung = lambda: "pi3"
        self.assertEqual(self.youtube_kacheln(), [])
        self.assertEqual(self.hub.status()["youtube_max"], 480)
        yt = next(a for a in self.hub.katalog if a.get("typ") == "youtube")
        ok, text = self.hub.starte(yt["id"])
        self.assertFalse(ok)
        self.assertIn("zu langsam", text)
        self.hub.einstellungen_aendern({"youtube": dict(self.hub.youtube(), auf_pi3=True)})
        self.assertTrue(self.youtube_kacheln(), "Eltern erlauben es trotzdem")

    def test_abrufe_ruhen_waehrend_app(self):
        gerufen = []
        self.hub.wetter.tick = lambda: gerufen.append("wetter")
        self.hub.aktuell = "spiel-snake"
        self.hub.tick() if hasattr(self.hub, "tick") else self.hub.takt()
        self.assertEqual(gerufen, [])
        self.hub.aktuell = None
        self.hub.tick() if hasattr(self.hub, "tick") else self.hub.takt()
        self.assertEqual(gerufen, ["wetter"])


if __name__ == "__main__":
    unittest.main()
