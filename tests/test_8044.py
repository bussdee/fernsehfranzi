"""8.0.44: Sterne-Shop - Info zu Dingen mit besonderen Eigenschaften (Eltern-Shop und Fernseher)."""
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import franzi  # noqa: E402


class Info(unittest.TestCase):
    def test_texte(self):
        self.assertEqual(franzi.ding_info("moebel-aquarium"), "beruhigt Franzi")
        self.assertIn("hilft beim Streicheln", franzi.ding_info("spielzeug-teddy"))
        self.assertIn("nur für: Garten", franzi.ding_info("moebel-gartenzwerg"))
        self.assertNotIn("Farben-Echo", franzi.ding_info("spielzeug-trommel"))      # 8.1: Farben-Echo entfernt
        self.assertEqual(franzi.ding_info("kleid-krone"), "")

    def test_alle_dinge_ohne_fehler(self):
        for k in franzi.KATALOG:
            self.assertIsInstance(franzi.ding_info(k[0]), str)
        jetzt = datetime(2026, 12, 1, 15, 0)
        tv = franzi.fuer_tv(franzi.einstellungen({"aktiv": True}), franzi._vollstaendig(None, jetzt), jetzt, 0)
        self.assertEqual(next(k for k in tv["katalog"] if k["id"] == "moebel-aquarium")["info"], "beruhigt Franzi")


if __name__ == "__main__":
    unittest.main()
