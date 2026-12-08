"""8.0.67: Statistik ausgebaut - Bereiche je App, 62 Tage (Vergleich mit dem Zeitraum davor), Lernen und Sterne je Tag."""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class Statistik(unittest.TestCase):
    def test_bereiche_lernen_sterne(self):
        ordner = tempfile.mkdtemp(prefix="ff-8067-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.lernstand.runde("1x1:7", "7er-Reihe", 8, 10, MITTWOCH)
        hub.lernstand.runde("lesen:a", "Text", 3, 3, MITTWOCH)
        s = hub.statistik()
        b = {k: v["bereich"] for k, v in s["apps"].items()}
        self.assertEqual(b["spiel-lernen"], "lernen")
        self.assertEqual(b["spiel-snake"], "spiele")
        self.assertEqual(b["spiel-malen"], "kreativ")
        self.assertEqual(b["gute-nacht"], "gutenacht")
        self.assertEqual(b["internet"], "internet")
        self.assertEqual(b["games"], "spiele")
        self.assertEqual(s["lernen"]["tage"][MITTWOCH.date().isoformat()], {"runden": 1, "aufgaben": 10, "richtig": 8, "lesen": 1})
        self.assertIn("konto", s["sterne"])
        for _ in range(70):
            hub.nutzung.daten["2026-%02d-%02d" % (9 + _ // 28, 1 + _ % 28)] = {}
        self.assertEqual(len(hub.statistik()["tage"]), 62)


if __name__ == "__main__":
    unittest.main()
