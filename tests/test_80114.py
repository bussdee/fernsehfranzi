"""8.0.114: Franzi hüpft - Flügel (W, Himmelblau) erlaubt danach Doppelsprung."""
import os
import sys
import unittest

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import huepfen_level as hl  # noqa: E402


class Fluegel(unittest.TestCase):
    def test_farbe(self):
        self.assertIn(((64, 128, 255), "W"), [(f[0], f[1]) for f in hl.FARBEN])

    def test_spiel(self):
        s = open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8").read()
        self.assertIn('c === "W"', s)
        self.assertIn("z.doppel && !z.zweiter", s)
        self.assertIn("z.zweiter = false", s)


if __name__ == "__main__":
    unittest.main()
