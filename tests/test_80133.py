"""8.0.133: Franzi hüpft - Leiter (H), Schwimm-Wasser (A), Wind nach oben (V)."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import huepfen_level as hl  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class NeueKacheln(unittest.TestCase):
    def test_zeichen_erlaubt(self):
        for z in "HAV":
            self.assertIn(z, hl.ZEICHEN)
            self.assertNotIn(z, hl.FEST)

    def test_wasser_hat_grund(self):
        self.assertIn("z.imWasser && z.y + z.h + 4 > H", lies("web", "js", "spiele", "huepfen.js"))   # 8.0.152: Höhe der Figur (klein/groß)

    def test_spiel_und_editor(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        for teil in ("packeLeiter", "z.imWasser", "Wind trägt nach oben"):
            self.assertIn(teil, js)
        self.assertIn('"XoOHAVd"', lies("web", "js", "eltern-level-editor.js"))


if __name__ == "__main__":
    unittest.main()
