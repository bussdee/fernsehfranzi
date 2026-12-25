"""8.0.233: Warnung, wenn das Nacht-Mikro eine Stunde lang nur Stille liefert (15./16.12.2026: Regler zugedreht,
die ganze Nacht nur „stumm“ - niemand hat es gemerkt)."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi, laerm  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Logik(unittest.TestCase):
    def test_erst_nach_einer_stunde_stille_und_nur_einmal(self):
        d, t = {}, datetime(2026, 12, 15, 21, 30)
        faellig = []
        for i in range(0, 140, 2):                       # alle 2 Minuten eine stumme Meldung
            jetzt = t + timedelta(minutes=i)
            d = laerm.minute_stumm(d, jetzt)
            if laerm.stumm_warnung_faellig(d, jetzt):
                faellig.append(i)
        self.assertEqual(len(faellig), 1, "einmal je Nacht")
        self.assertGreaterEqual(faellig[0], 38)
        self.assertLessEqual(faellig[0], 60)

    def test_gemessene_minuten_verhindern_die_warnung(self):
        d, t = {}, datetime(2026, 12, 15, 22, 0)
        for i in range(0, 60, 2):
            jetzt = t + timedelta(minutes=i)
            d = laerm.minute_stumm(d, jetzt)
            if i == 30:
                d, _ = laerm.minute_melden(d, jetzt + timedelta(minutes=1), 0.02, 0.0)
        self.assertFalse(laerm.stumm_warnung_faellig(d, t + timedelta(minutes=60)))

    def test_satz_nennt_regler(self):
        d, t = {}, datetime(2026, 12, 15, 22, 0)
        for i in range(0, 30, 2):
            d = laerm.minute_stumm(d, t + timedelta(minutes=i))
        self.assertIn("Regler", laerm.uebersicht(d)[0]["satz"])


class AmHub(unittest.TestCase):
    def test_telegram_einmal(self):
        ordner = tempfile.mkdtemp(prefix="ff-80233-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(datetime(2026, 12, 15, 21, 30))
        hub = neuer_hub(ordner, uhr)
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "laerm": True}})
        hub.franzi_zustand = franzi.neu(uhr.jetzt)
        gesendet = []
        hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: gesendet.append((art, text))
        start = uhr.jetzt
        for i in range(0, 120, 2):
            uhr.jetzt = start + timedelta(minutes=i)
            self.assertEqual(hub.franzi_laerm_melden(None, None, stumm=True)["an"], True)
        self.assertEqual(len(gesendet), 1)
        self.assertEqual(gesendet[0][0], "bericht")
        self.assertIn("Regler", gesendet[0][1])


if __name__ == "__main__":
    unittest.main()
