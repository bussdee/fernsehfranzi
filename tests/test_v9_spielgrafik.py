"""v9 P19: mitgelieferte Spielgrafik - feste Namen und Maße je Spiel, Originale als Bildersatz, keine Lücken."""
import os
import re
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import bilder  # noqa: E402

SPIELE = os.path.join(REPO, "web", "bilder", "spiele")
SATZ = os.path.join(REPO, "web", "bilder", "saetze", "sebastian")


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


def groesse(pfad):
    with open(pfad, "rb") as f:
        return bilder.art_und_groesse(f.read())[1:]


class Spielgrafik(unittest.TestCase):
    def test_einzelbilder_mit_festen_massen(self):
        koepfe = re.findall(r"^= (\S+/\S+) (\d+)x(\d+)", lies("werkzeuge", "spielgrafik", "bilder.txt"), re.M)
        self.assertGreater(len(koepfe), 60)
        for name, b, h in koepfe:
            self.assertEqual(groesse(os.path.join(SPIELE, name)), (int(b), int(h)), name)

    def test_szenen_vorhanden(self):
        for b, h, name in re.findall(r"^= (\d+)x(\d+) (\S+)", lies("werkzeuge", "spielgrafik", "szenen.txt"), re.M):
            self.assertEqual(groesse(os.path.join(SPIELE, "gemalt", name + ".jpg")), (int(b), int(h)), name)

    def test_jeder_bildplatz_hat_eine_mitgelieferte_grafik(self):
        for platz in bilder.BILDPLAETZE:
            if platz.startswith("spiele/"):
                url = "bilder/vorgaben/" + platz if platz in bilder.SPIEL_NUR_EIGEN else "bilder/" + platz
                self.assertTrue(os.path.isfile(os.path.join(REPO, "web", url)), url)

    def test_originale_als_bildersatz(self):
        n = 0
        for ordner, _, namen in os.walk(SATZ):
            for name in namen:
                if name.endswith((".png", ".jpg")):
                    alt = os.path.join(ordner, name)
                    neu = os.path.join(REPO, "web", "bilder", os.path.relpath(alt, SATZ))
                    a, b = groesse(alt), groesse(neu)
                    self.assertLess(abs(a[0] / a[1] - b[0] / b[1]), 0.02, name)
                    n += 1
        self.assertEqual(n, 11)

    def test_kaputtes_eigenes_bild_faellt_auf_die_mitgelieferte_grafik_zurueck(self):
        ordner = tempfile.mkdtemp(prefix="ff-p19-")
        self.addCleanup(shutil.rmtree, ordner, True)
        for name in ("labyrinth/wand.jpg", "murmel/stern.png"):
            with open(os.path.join(SPIELE, name), "rb") as f:
                ganz = f.read()
            pfad = os.path.join(ordner, name.replace("/", "__"))
            for inhalt, gut in ((ganz, True), (b"", False), (ganz[:len(ganz) // 2], False), (b"kein Bild", False), (ganz, True)):
                with open(pfad, "wb") as f:
                    f.write(inhalt)
                self.assertEqual(bilder.heil(pfad), gut, (name, len(inhalt)))
        self.assertFalse(bilder.heil(os.path.join(ordner, "gibt-es-nicht.png")))

    def test_labyrinth_hat_jede_tuer(self):
        for name in ("holztuer", "raetseltuer", "tuer-rot", "tuer-blau", "tuer-gelb", "tuer-schloss", "gitter", "riss"):
            self.assertTrue(os.path.isfile(os.path.join(SPIELE, "labyrinth", name + ".jpg")), name)

    def test_erklaertext_auf_papier_ist_dunkel(self):
        """Keks-Wache: tv-final.css färbte den Text über den Karten hell, auf dem hellen Papierschild war er nicht zu lesen."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright fehlt – make venv")
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page()
            s.set_content('<section class="overlay spiel-seite gemalt gemalt-natur"><div class="overlay-inhalt"><div style="text-align:center">'
                          '<p class="punkte">Die Krabbler wollen Franzis Kekse!</p></div></div></section>')
            for css in ("start.css", "tv-final.css", "spielgrafik.css"):
                s.add_style_tag(path=os.path.join(REPO, "web", "css", css))
            stil = s.evaluate("() => { const c = getComputedStyle(document.querySelector('p')); return [c.color, c.textShadow]; }")
            b.close()
        self.assertEqual(stil, ["rgb(74, 24, 8)", "none"])


if __name__ == "__main__":
    unittest.main()
