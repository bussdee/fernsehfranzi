"""8.0.60: Wecker-Test von der Eltern-Seite (Schnell-Sonnenaufgang, dann klingeln, ohne Telegram/Schlummern)."""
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


class WeckerTest(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8060-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 1, 15, 0))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.cec_befehl = lambda b: None
        self.hub.system.lautstaerke_setzen = lambda v: 30
        self.meldungen = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.meldungen.append(text)
        self.hub.einstellungen_aendern({"wecker": {"aktiv": True, "liste": [
            {"nr": 1, "zeit": "06:55", "tage": [0], "sonne": 10, "szene": "wald", "laut": 70},
            {"nr": 2, "zeit": "07:30", "tage": [0], "laut": 60}]}})

    def test_mit_sonnenaufgang(self):
        self.hub.wecker_testen(1)
        self.assertEqual((self.hub.auftraege[-1]["art"], self.hub.auftraege[-1]["minuten"], self.hub.auftraege[-1]["szene"]), ("sonne", 1, "wald"))
        self.uhr.weiter(61)
        self.hub._wecker_takt(self.uhr())
        self.assertTrue(self.hub.wecker_laeuft["test"])
        self.hub.wecker_aktion("schlummern")
        self.assertIsNone(self.hub._schlummer, "ein Test schlummert nicht nach")
        self.assertEqual(self.meldungen, [])

    def test_ohne_sonnenaufgang_sofort(self):
        self.hub.wecker_testen(2)
        self.assertEqual(self.hub.wecker_laeuft["nr"], 2)
        self.hub.wecker_aktion("aus")
        self.assertEqual(self.meldungen, [], "keine Telegram-Meldung beim Test")
        with self.assertRaises(ValueError):
            self.hub.wecker_testen(9)


if __name__ == "__main__":
    unittest.main()
