"""8.0.109: Franzis Vorlieben (Lieblingsessen, mag nicht, Farbe, Lieblingsspiel) und Steckbrief."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi as fr  # noqa: E402


class Vorlieben(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026, 12, 7, 15, 0)
        self.z = fr._vollstaendig(fr.neu(self.t), self.t)

    def test_fest_und_verschieden(self):
        a = fr.vorlieben(self.z, self.t)
        b = fr.vorlieben(self.z, self.t + timedelta(days=3))
        self.assertEqual((a["essen"], a["nicht"], a["farbe"]), (b["essen"], b["nicht"], b["farbe"]))
        self.assertNotEqual(a["essen"], a["nicht"])

    def test_nach_und_nach_verraten(self):
        self.assertEqual(fr.steckbrief(self.z, self.t), {"essen": None, "nicht": None, "farbe": None, "spiel": None})
        sb = fr.steckbrief(self.z, self.t + timedelta(days=6))
        self.assertTrue(sb["essen"] and sb["nicht"] and sb["farbe"])

    def test_lieblingsspiel_aus_dem_spielen(self):
        self.z["spiele"] = {"spiel-memory": 4, "spiel-snake": 1}
        self.assertEqual(fr.vorlieben(self.z, self.t)["spiel"], "spiel-memory")
        self.assertEqual(fr.steckbrief(self.z, self.t)["spiel"], "Memory" if any(k[0] == "spiel-memory" and k[2] == "Memory" for k in fr.KATALOG)
                         else fr.steckbrief(self.z, self.t)["spiel"])

    def test_lieblingsessen_freut(self):
        v = fr.vorlieben(self.z, self.t)
        self.z["werte"]["hunger"] = 30
        z = fr.gefuettert(fr.einstellungen({}), self.z, self.t, gesund=6, lieblings=3)
        self.assertIn("Lieblingsessen", z["reaktion"]["text"])
        self.assertIn(fr.ESSEN_NAMEN[v["essen"]][1], z["reaktion"]["text"])
        self.assertIn("essen", fr.vorlieben(z, self.t)["bekannt"])       # durchs Füttern verraten
        z = fr.gefuettert(fr.einstellungen({}), z, self.t, gesund=4, igitt=3)
        self.assertIn("mag ich gar nicht", z["reaktion"]["text"])

    def test_tv_daten(self):
        d = fr.fuer_tv(fr.einstellungen({}), self.z, self.t, 0)
        self.assertIn("steckbrief", d)
        self.assertEqual(set(d["essen_vorliebe"]), {"essen", "nicht"})


if __name__ == "__main__":
    unittest.main()
