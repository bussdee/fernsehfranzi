"""8.0.17: Playlisten - Eltern legen Listen an, das Kind füllt sie am Fernseher."""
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


class Playlisten(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-pl-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 11, 30, 15)))
        self.hub.einstellungen_aendern({"archiv": {"musik": {"ordner": "http://server:8080/share/AAAA\nhttp://server:8080/share/BBBB",
                                                             "freigaben": {"Künstler A": {}, "@2/Künstler B": {}}}}})

    def test_vorgabe_und_fuellen(self):
        listen = self.hub.playlisten("archiv-musik")
        self.assertEqual([l["id"] for l in listen], ["party", "schlafen", "unterwegs"])
        listen = self.hub.playlist_titel("archiv-musik", "party", "Künstler A/Album/a.mp3", True)
        listen = self.hub.playlist_titel("archiv-musik", "party", "@2/Künstler B/b.mp3", True)
        self.assertEqual(listen[0]["titel"], ["Künstler A/Album/a.mp3", "@2/Künstler B/b.mp3"])
        listen = self.hub.playlist_titel("archiv-musik", "party", "Künstler A/Album/a.mp3", False)
        self.assertEqual(listen[0]["titel"], ["@2/Künstler B/b.mp3"])

    def test_nur_freigegebenes_und_bekannte_listen(self):
        with self.assertRaises(ValueError):
            self.hub.playlist_titel("archiv-musik", "party", "Geheim/x.mp3", True)
        with self.assertRaises(ValueError):
            self.hub.playlist_titel("archiv-musik", "gibt-es-nicht", "Künstler A/x.mp3", True)

    def test_eltern_aendern_listen(self):
        self.hub.einstellungen_aendern({"playlisten": [{"id": "auto", "name": "Im Auto", "symbol": "🚗"}]})
        self.assertEqual([l["name"] for l in self.hub.playlisten("archiv-musik")], ["Im Auto"])
        for falsch in ([{"id": "A B", "name": "x"}], [{"id": "a", "name": ""}], [{"id": "a", "name": "x"}] * 2,
                       [{"id": "l%d" % i, "name": "x"} for i in range(9)]):
            with self.assertRaises(ValueError):
                self.hub.einstellungen_aendern({"playlisten": falsch})


if __name__ == "__main__":
    unittest.main()
