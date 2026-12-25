"""8.0.227: Sticker für die neuen Spiele (Vier in einer Reihe, Schiebepuzzle, Korb-Fangen, Rallye, Memory im Dunkeln,
Wissens-Quiz) - Schwellen am Server und jedes Spiel meldet seinen Erfolg."""
import os
import re
import shutil
import tempfile
import unittest
from datetime import datetime

from test_v3_server import Uhr, neuer_hub

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class NeueSticker(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-80227-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.f = neuer_hub(ordner, Uhr(datetime(2026, 12, 14, 15, 0))).familie

    def test_schwellen(self):
        f = self.f
        self.assertEqual(f.erfolg("vier", 1), ["vier"])
        self.assertEqual(f.erfolg("vier", 5), ["drei-schwer", "vier-schwer"])             # 8.1: „drei-schwer“ = Vier auf Mittel
        self.assertEqual(f.erfolg("puzzle", 4), ["puzzle", "rallye-nacht"])           # 8.1: „rallye-nacht“ = Puzzle 4×4
        self.assertEqual(f.erfolg("puzzle", 5), ["puzzle-5"])
        self.assertEqual(f.erfolg("korb", 29), [])
        self.assertEqual(f.erfolg("korb", 120), ["korb-30", "snake-30", "korb-100"])     # 8.1: „snake-30“ = 60 Punkte
        self.assertEqual(f.erfolg("keks", 2), ["keks", "rallye"])                 # 8.1: „rallye“ = Keks-Wache Küche
        self.assertEqual(f.erfolg("memory-dunkel", 1), ["memory-dunkel"])
        self.assertEqual(f.erfolg("wissen", 1), ["wissen"])
        album = {s["id"]: s for s in f.album()}
        self.assertTrue(album["rallye"]["seit"])

    def test_spiele_melden(self):
        for datei, art in (("vier.js", "vier"), ("puzzle.js", "puzzle"), ("franzi-pflege.js", "korb"), ("keks.js", "keks"),
                           ("memory.js", "memory-dunkel")):
            text = open(os.path.join(REPO, "web", "js", "spiele", datei), encoding="utf-8").read()
            self.assertRegex(text, r'(art: "%s"|erfolg\(api, "%s")' % (re.escape(art), re.escape(art)), datei)
        # v9: Einmaleins, Uhr, Englisch und Wissen meldet der Lernort am Server (test_lernen_server)


if __name__ == "__main__":
    unittest.main()
