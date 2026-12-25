"""8.0.40: Eltern-Seite „📺 TV an“."""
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (Eltern-Seite in Modulen)


class TvAn(unittest.TestCase):
    def test_an_und_aufwachen(self):
        ordner = tempfile.mkdtemp(prefix="ff-8040-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        befehle = []
        hub.cec_befehl = befehle.append
        hub.schlafen = True
        hub.fernseher_an()
        self.assertEqual(befehle, ["an"])
        self.assertFalse(hub.schlafen)
        self.assertEqual(hub.auftraege[-1]["art"], "startseite")
        self.assertIn("/api/eltern/fernseher-an", eltern_seite())


if __name__ == "__main__":
    unittest.main()
