"""8.0.130: selbst gebaute Lieder aus dem Lied-Bastler in Franzis Liederbox; Tanzplatz verschwindet ohne Franzi."""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class LiederboxSelbstGebaut(unittest.TestCase):
    def test_spieler_schnittstelle(self):
        js = lies("web", "js", "spiele", "liedbastler.js")
        self.assertIn("export function liedSpieler(", js)
        for teil in ("audio:", "starte(", "umschalten(", "weiter,", "aktuell:", "stopp("):
            self.assertIn(teil, js)

    def test_liederbox_kategorie(self):
        js = lies("web", "js", "spiele", "franzi.js")
        self.assertIn('"/api/lieder"', js)
        self.assertIn("🎹 Selbst gebaut", js)
        self.assertIn("liedSpieler(", js)

    def test_tanzplatz_ohne_franzi(self):
        self.assertIn('html[data-franzi="aus"] .lb-tanz', lies("web", "css", "start.css"))


if __name__ == "__main__":
    unittest.main()
