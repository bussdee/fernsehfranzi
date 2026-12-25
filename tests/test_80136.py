"""8.0.136: Texturen für alle Teile eines Levels (Hintergrund, Ziel, Tür, Gegenstände, Gegner, Wege), Untergruppen,
Vorlagen-ZIP, Spiel zeichnet eigene Bilder nur, wenn es sie gibt."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import bilder  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class Texturen(unittest.TestCase):
    def test_alle_teile_da(self):
        for n in ("hintergrund", "ziel", "tuer", "faehnchen", "stern", "muenze", "schluessel", "schnecke", "biene", "frosch",
                  "leiter", "schwimmwasser", "wind", "tor", "schalter", "ausgang", "portal-blau", "eis", "feder", "plattform"):
            self.assertIn("spiele/huepfen/%s.png" % n, bilder.BILDPLAETZE, n)

    def test_vorgaben_passen_zu_den_regeln(self):
        for n, *_ in bilder.HUEPFEN_NEU:
            with open(os.path.join(REPO, "web", "bilder", "spiele", "huepfen", n + ".png"), "rb") as f:
                bilder.pruefe_bildplatz("spiele/huepfen/%s.png" % n, f.read())

    def test_jeder_platz_hat_untergruppe(self):
        teile = {t for t, _ in bilder.HUEPFEN_TEILE}
        for p in bilder.BILDPLAETZE:
            if p.startswith("spiele/huepfen/"):
                self.assertIn(bilder.HUEPFEN_TEIL.get(p), teile, p)

    def test_spiel_und_eltern(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        for teil in ("texLaden(d.texturen)", "TEX_ZEICHEN", 'tex("hintergrund")', 'tx("schnecke")'):
            self.assertIn(teil, js)
        self.assertIn("texturen=s._huepfen_texturen_eigen()", lies("server", "fernsehfranzi", "web.py"))
        e = eltern_seite()
        self.assertIn("function karteHuepfenTexturen()", e)
        self.assertIn("/api/eltern/huepfen-vorlagen.zip", e)



class OhneFremdeBilder(unittest.TestCase):
    """8.0.137: Vorgaben selbst gezeichnet - kein Rendern aus fremden Schriften/Grafiken (Lizenz), nur Uploads der Eltern."""
    def test_werkzeug_ohne_schrift(self):
        w = lies("werkzeuge", "huepfen_vorgaben.py")
        self.assertNotIn("ImageFont", w)
        self.assertNotIn("NotoColorEmoji", w)


if __name__ == "__main__":
    unittest.main()
