"""8.0.88: Standby nur einmal, solange der Fernseher schläft; nie während einer laufenden Mein-Tag-Liste."""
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

LISTE = {"aktiv": True, "routinen": [{"nr": 1, "name": "Morgen", "symbol": "☀️", "zeit": "06:55", "fertig": "07:30",
                                      "tage": [0, 1, 2, 3, 4, 5, 6], "schritte": [{"text": "Anziehen"}, {"text": "Zähne"}]}]}


class Standby(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8088-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 3, 8, 0))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.befehle = []
        self.hub.cec_befehl = self.befehle.append
        self.hub.einstellungen_aendern({"bildschirm": {"schoner_min": 5, "standby_min": 15}})

    def bis_aus(self, ruhig=15 * 60 + 1):
        self.hub._standby_takt(False, 14 * 60 + 5)
        self.hub._standby_takt(False, ruhig)

    def test_schlafend_kein_neues_aus(self):
        self.bis_aus()
        self.assertEqual(self.befehle, ["standby"])
        self.assertTrue(self.hub.schlafen)
        self.hub.letzte_eingabe -= 1                     # irgendetwas setzt die Eingabe-Zeit (wie am Gerät beobachtet)
        for ruhig in (14 * 60 + 5, 15 * 60 + 1, 30 * 60, 45 * 60):
            self.hub._standby_takt(False, ruhig)
        self.assertEqual(self.befehle, ["standby"], "kein Standby alle 15 Minuten")

    def test_nach_dem_aufwachen_wieder(self):
        self.bis_aus()
        self.uhr.weiter(60)
        self.hub.eingabe(["ENTER"])                       # jemand drückt eine Taste
        self.hub._standby_takt(False, 10)                 # gleich danach: kurz ruhig
        self.bis_aus()
        self.assertEqual(self.befehle, ["standby", "standby"])

    def test_nicht_waehrend_routine(self):
        self.hub.einstellungen_aendern({"meintag": LISTE})
        self.uhr.jetzt = datetime(2026, 12, 3, 7, 15)
        self.bis_aus()
        self.assertEqual(self.befehle, [])
        self.uhr.jetzt = datetime(2026, 12, 3, 7, 31)     # Liste vorbei
        self.bis_aus()
        self.assertEqual(self.befehle, ["standby"])


if __name__ == "__main__":
    unittest.main()
