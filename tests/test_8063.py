"""8.0.63: Standby - Erinnerungen, Eltern-Nachrichten und Routine-Start schalten den Fernseher ein; Freunde nur mit Klang."""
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


class Standby(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8063-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 16, 0)))
        self.cec, self.klaenge = [], []
        self.hub.cec_befehl = self.cec.append
        self.hub.klang_spielen = lambda k, warten=False: self.klaenge.append(k)

    def test_eltern_nachricht_weckt(self):
        self.hub.schlafen = True
        self.hub.eltern_nachricht("Essen ist fertig!")
        self.assertEqual(self.cec, ["an"])
        self.assertFalse(self.hub.schlafen)
        self.assertEqual(len(self.klaenge), 1)

    def test_ohne_standby_kein_cec(self):
        self.hub.eltern_nachricht("Hallo")
        self.assertEqual(self.cec, [])

    def test_nachtruhe_weckt_nicht(self):
        self.hub.schlafen = True
        self.hub.nachtruhe = True
        self.hub.eltern_nachricht("Gute Nacht")
        self.assertEqual(self.cec, [], "nachts bleibt er aus (Erinnerungen warten bis morgen)")

    def test_freund_nur_klang(self):
        self.hub.schlafen = True
        self.hub.telegram._zeigen({"id": 13, "name": "Lena", "symbol": "🧒", "eltern": False, "klang": "harfe"}, "Hi")
        self.assertEqual(self.cec, [])
        self.assertEqual(self.klaenge, ["harfe"], "der eingestellte Klang des Freundes")


if __name__ == "__main__":
    unittest.main()
