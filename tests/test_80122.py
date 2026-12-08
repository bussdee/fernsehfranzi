"""8.0.122: „Pst – Franzi schläft“ statt Drache (Stimm-Spiele und Franzis Zimmer), Belohnung einmal am Tag."""
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import franzi  # noqa: E402


def lies(*teile):
    with open(os.path.join(REPO, "web", *teile), encoding="utf-8") as f:
        return f.read()


class Belohnung(unittest.TestCase):
    def test_einmal_am_tag(self):
        jetzt = datetime(2026, 12, 7, 22, 0)
        z = franzi.neu(jetzt)
        z["werte"]["ruhe"] = 40.0
        z = franzi.pst_geschafft(z, jetzt)
        self.assertGreaterEqual(z["werte"]["ruhe"], 54)
        ruhe = z["werte"]["ruhe"]
        z = franzi.pst_geschafft(z, jetzt)
        self.assertLessEqual(z["werte"]["ruhe"], ruhe + 0.01)
        self.assertEqual(z["pst_tag"], "2026-12-07")

    def test_nicht_geschafft_aendert_nichts(self):
        jetzt = datetime(2026, 12, 7, 22, 0)
        z = franzi.pst_geschafft(franzi.neu(jetzt), jetzt, False)
        self.assertNotIn("pst_tag", z)


class Oberflaeche(unittest.TestCase):
    def test_drache_ersetzt(self):
        s = lies("js", "spiele", "stimmspiele.js")
        self.assertNotIn("function drache", s)
        self.assertIn('"Pst – Franzi schläft"', s)
        self.assertIn("pstSpiel(flaeche, mik", s)

    def test_im_zimmer_wenn_sie_schlaeft(self):
        s = lies("js", "spiele", "franzi.js")
        self.assertIn('d.schlaeft ? [{ id: "pst"', s)
        self.assertIn('aktion: "pst"', s)
        self.assertIn("moebel-bett-schlaf.png", lies("js", "spiele", "franzi-mini.js"))


if __name__ == "__main__":
    unittest.main()
