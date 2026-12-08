"""8.0.7: Füttern-Minispiel (gesund macht satt, ungesund/nicht essbar nicht), neue Postkarten und Gegenstände."""
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi  # noqa: E402

TAG = datetime(2026, 11, 30, 15)
EIN = franzi.einstellungen({"aktiv": True})


class Fuettern(unittest.TestCase):
    def test_gesund_und_ungesund(self):
        z, _ = franzi.besuch(EIN, {}, TAG)
        z["werte"]["hunger"] = 40.0
        z = franzi.gefuettert(EIN, z, TAG, gesund=6, ungesund=0, falsch=0)
        self.assertEqual(z["werte"]["hunger"], 64.0)
        self.assertEqual(z["reaktion"]["gesicht"], "jubel")
        z = franzi.gefuettert(EIN, z, TAG, gesund=0, ungesund=3, falsch=1)
        self.assertEqual(z["werte"]["hunger"], 37.0)
        self.assertEqual(z["reaktion"]["gesicht"], "grummelig")
        z = franzi.gefuettert(EIN, z, TAG, gesund="viel", ungesund=True, falsch=-5)   # Unsinn zählt nicht
        self.assertEqual(z["werte"]["hunger"], 37.0)
        for n in ("hintergrund.jpg", "korb.png", "banane.png", "donut.png", "pizza.png", "eis.png"):
            self.assertTrue(os.path.exists(os.path.join(REPO, "web/bilder/spiele/fuettern", n)), n)


class Neu(unittest.TestCase):
    def test_postkarten_und_dinge(self):
        for karte, *_ in franzi.ABENTEUER:
            self.assertTrue(os.path.exists(os.path.join(REPO, "web/bilder/postkarten/%s.jpg" % karte)), karte)
        for item in ("moebel-gitarrenwand", "moebel-tvbild", "spielzeug-geschenk", "moebel-napf"):
            self.assertIn(item, franzi.KATALOG_IDS)
            self.assertTrue(os.path.exists(os.path.join(REPO, "web/bilder/dinge/%s.png" % item)), item)


if __name__ == "__main__":
    unittest.main()
