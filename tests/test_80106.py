"""8.0.106: Franzi hüpft - 21 Farben (Eis, Steg, Feder, Bröckel, Plattform, Herz, Schlüssel/Tür, Münze, Biene, Frosch)."""
import io
import itertools
import math
import os
import sys
import unittest

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import huepfen_level as hl  # noqa: E402
from fernsehfranzi import bilder  # noqa: E402

try:
    from PIL import Image
except ImportError:                                   # pragma: no cover
    Image = None


def png(zeilen):
    farbe = {c: rgb for rgb, c, *_ in hl.FARBEN}
    im = Image.new("RGB", (len(zeilen[0]), len(zeilen)))
    for y, z in enumerate(zeilen):
        for x, c in enumerate(z):
            im.putpixel((x, y), farbe[c])
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class Farben(unittest.TestCase):
    def test_farben_eindeutig_und_weit_auseinander(self):
        zeichen = [c for _, c, *_ in hl.FARBEN]
        self.assertEqual(len(hl.FARBEN), 23)
        for c in "IJxmhkDMBg-":
            self.assertIn(c, zeichen)
        kleinster = min(math.dist(a[0], b[0]) for a, b in itertools.combinations(hl.FARBEN, 2))
        self.assertGreater(kleinster, 85)

    @unittest.skipIf(Image is None, "Pillow fehlt")
    def test_alle_elemente_im_beispiel(self):
        with open(os.path.join(REPO, "web", "bilder", "huepfen-vorlage-alles.png"), "rb") as f:
            p = hl.pruefe(f.read())
        self.assertEqual(p["fehler"], [])
        alles = "".join(p["karte"])
        for c in "IJxmhkDMBg-":
            self.assertIn(c, alles)

    @unittest.skipIf(Image is None, "Pillow fehlt")
    def test_tuer_ohne_schluessel_hinweis(self):
        z = [" " * 30] * 9 + ["S" + " " * 20 + "D" + " " * 7 + "Z", "#" * 30, "#" * 30]
        p = hl.pruefe(png(z))
        self.assertTrue(any("Schlüssel" in h for h in p["hinweise"]))
        z[8] = " " * 21 + "D" + " " * 8                 # zwei Felder übereinander = eine Tür
        z[9] = "S" + " " * 5 + "k" + " " * 14 + "D" + " " * 7 + "Z"
        p = hl.pruefe(png(z))
        self.assertFalse(any("Schlüssel" in h for h in p["hinweise"]))

    @unittest.skipIf(Image is None, "Pillow fehlt")
    def test_steg_zaehlt_als_boden_unter_start(self):
        z = [" " * 30] * 8 + ["S" + " " * 28 + "Z", "-" * 30, " " * 30, "#" * 30]
        p = hl.pruefe(png(z))
        self.assertFalse(any("Unter dem Start" in h for h in p["hinweise"]))


class Spiel(unittest.TestCase):
    def test_spiel_kennt_alle_elemente(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8") as f:
            s = f.read()
        for stueck in ('c === "J"', 'c === "x"', 'c === "I"', 'c === "-"', 'c === "D"', 'c === "M"', 'c === "h"', 'c === "k"',
                       'c === "B"', 'c === "g"', 'c === "m"', "getroffen()", '"gras-links"', '"steg-rechts"'):
            self.assertIn(stueck, s)

    def test_neue_bildplaetze_mit_beispiel(self):
        for n in ("gras-links", "gras-rechts", "steg", "steg-links", "steg-rechts"):
            self.assertIn("spiele/huepfen/%s.png" % n, bilder.BILDPLAETZE)
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", "spiele", "huepfen", n + ".png")))


if __name__ == "__main__":
    unittest.main()
