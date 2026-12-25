"""8.0.218: mehrere YouTube-Kacheln - jede Kategorie gehört zu einer Kachel („kachel“), ohne Angabe zur Haupt-Kachel."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import youtube  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

V = {"art": "video", "id": "dQw4w9WgXcQ", "titel": "Lied"}


class Kacheln(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80218-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 14, 15, 0)))
        neu = {"id": "yt-musik", "name": "Musik-Videos", "typ": "youtube", "start": "", "zeit": "zaehlt", "sperr_erlaubt": [],
               "eingabe": "tasten", "domains": [], "aktiv": True, "symbol": "video", "farbe": "#c4302b", "reihenfolge": 120}
        self.hub.katalog_aendern(self.hub.katalog + [neu])
        self.hub.einstellungen_aendern({"youtube": {"kategorien": [
            {"name": "Basteln", "eintraege": [V]},
            {"name": "Lieder", "kachel": "yt-musik", "eintraege": [V]},
            {"name": "Alt", "kachel": "geloescht", "eintraege": [V]}]}})

    def test_jede_kachel_ihre_kategorien(self):
        self.assertEqual([k["name"] for k in self.hub.youtube_fuer_tv("youtube")["kategorien"]], ["Basteln", "Alt"])
        self.assertEqual([k["name"] for k in self.hub.youtube_fuer_tv("yt-musik")["kategorien"]], ["Lieder"])

    def test_pruefung(self):
        with self.assertRaises(ValueError):
            youtube.pruefe({"kategorien": [{"name": "X", "kachel": "Böse Kachel!", "eintraege": []}]})


if __name__ == "__main__":
    unittest.main()
