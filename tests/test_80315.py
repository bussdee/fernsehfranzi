"""8.0.315: Sonntags erinnert Franzi, dass die übrige Extra-Zeit der Woche am Abend verfällt.
(Die Wahl „Meine Belohnung“ gibt es seit 9.0.6 nicht mehr: Zeit schenken nur die Eltern.)
"""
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

MITTWOCH = datetime(2026, 12, 23, 16, 0)
SONNTAG = datetime(2026, 12, 27, 14, 5)


class Verfall(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80315-v-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(SONNTAG)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.texte = []
        alt = self.hub.familie.nachricht
        self.hub.familie.nachricht = lambda text, **k: (self.texte.append(text), alt(text, **k))

    def test_sonntag_einmal_je_zeitpunkt(self):
        self.hub.konto.bonus_frei(self.uhr(), 20, "Geschenk", topf="gaming")
        self.hub._verfall_takt(SONNTAG)
        self.hub._verfall_takt(SONNTAG.replace(minute=30))
        self.assertEqual(len(self.texte), 1)
        self.assertIn("20 Minuten", self.texte[0])
        self.assertIn("verfällt", self.texte[0])
        self.hub._verfall_takt(SONNTAG.replace(hour=17))
        self.assertEqual(len(self.texte), 2)

    def test_nichts_uebrig_oder_kein_sonntag(self):
        self.hub._verfall_takt(SONNTAG)
        self.assertEqual(self.texte, [])
        self.hub.konto.bonus_frei(self.uhr(), 20, "Geschenk", topf="gaming")
        self.hub._verfall_takt(MITTWOCH.replace(hour=14))
        self.hub._verfall_takt(SONNTAG.replace(hour=12))
        self.assertEqual(self.texte, [])


if __name__ == "__main__":
    unittest.main()
