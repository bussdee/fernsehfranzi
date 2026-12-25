"""8.0.152: „Franzi hüpft“ - feste Sprungmaße, Pilz (2 Felder groß, doppelt so hoch/weit), Flügel bis zum Zurück,
schiebbare Sprungfeder, Igel und Spuckblume, Rutschen am Hang, Kinder-Level mit eigenem Namen.

Historie: entstanden mit 8.0.152.
"""
import math
import os
import re
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder, huepfen_level  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

T = 40


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


def konstante(js, name):
    return float(re.search(r"\b%s = ([0-9.]+)" % name, js).group(1))


def sprung(sprung, schwere, lauf, kappe=14.0):
    """Wie logik() in huepfen.js: erst Schwerkraft, dann bewegen. → (Höhe der Füße in px, Weite bis zurück auf Starthöhe)."""
    vy, y, x, hoechst, takte = -sprung, 0.0, 0.0, 0.0, 0
    while True:
        vy = min(kappe, vy + schwere)
        y += vy
        x += lauf
        takte += 1
        hoechst = min(hoechst, y)
        if y >= 0:
            return -hoechst, x


class Sprungmasse(unittest.TestCase):
    def setUp(self):
        self.js = lies("web", "js", "spiele", "huepfen.js")
        self.g, self.s, self.l = (konstante(self.js, n) for n in ("SCHWERE", "SPRUNG", "LAUF"))

    def test_klein_zwei_bloecke_hoch_drei_felder_weit(self):
        hoehe, weite = sprung(self.s, self.g, self.l)
        self.assertGreater(hoehe, 2 * T + 6)          # auf 2 Blöcke (mit etwas Luft)
        self.assertLess(hoehe, 3 * T)                  # nicht auf 3
        # Lücke von n Feldern: Füße (x+4 … x+26) müssen n*T - 22 px weit; beim Landen fängt die Kante bis ~12 px tiefer noch auf
        self.assertGreater(weite, 3 * T - 22 + 12)     # über 3 Felder sicher
        self.assertLess(weite + 3 * self.l, 4 * T - 22)   # über 4 Felder nicht (auch mit Landen etwas tiefer)

    def test_pilz_doppelt_so_hoch_und_weit(self):
        h1, w1 = sprung(self.s, self.g, self.l)
        h2, w2 = sprung(self.s * math.sqrt(2), self.g, self.l * math.sqrt(2), 14 * math.sqrt(2))
        self.assertAlmostEqual(h2 / h1, 2, delta=0.15)
        self.assertAlmostEqual(w2 / w1, 2, delta=0.15)
        self.assertIn("kraft = () => (z.riese ? Math.SQRT2 : 1)", self.js)
        self.assertEqual((konstante(self.js, "KLEIN"), konstante(self.js, "GROSS")), (36, 76))   # 1 Feld / 2 Felder

    def test_pilz_bis_zum_treffer_und_nicht_durch_enge_gaenge(self):
        js = self.js
        self.assertIn("if (z.riese) { schrumpfen(); return; }", js)
        self.assertIn("const mitteFrei = z.h <= T || !fest(vorn, z.y + z.h / 2);", js)
        self.assertNotIn("z.riese = 300", js)
        self.assertNotIn("--z.riese", js)


class Neues(unittest.TestCase):
    def setUp(self):
        self.js = lies("web", "js", "spiele", "huepfen.js")

    def test_fluegel_bis_zum_zurueck(self):
        zurueck = self.js[self.js.index("function zurueck()"):]
        zurueck = zurueck[:zurueck.index("\n      }\n")]
        self.assertIn("z.doppel = false", zurueck)
        self.assertIn("z.riese = false", zurueck)
        self.assertIn("f.x = f.x0", zurueck)                     # Federn wieder an den Anfang

    def test_feder_schieben_und_gegner(self):
        js = self.js
        for teil in ("function federSchieben(nx)", "nx = federSchieben(nx)", 'c === "i"', 'c === "Y"', 'c === "J"',
                     'tx("igel")', 'tx("spuckblume")', 'tx("samen")', "if (z.rutsch) weg(ig, 32);"):
            self.assertIn(teil, js)
        self.assertIn('"sBgYiJ".includes(c)', js)                 # eigene Kachel-Bilder auch für Igel, Blume, Feder

    def test_rutschen(self):
        js = self.js
        self.assertIn('t === "ArrowDown" && z.amBoden && !z.amLeiter && hangZeichen(', js)
        self.assertIn("if (z.unverwundbar || z.rutsch) return;", js)
        self.assertIn("am Hang rutschen", js)
        self.assertIn("z.vx *= 0.97", js)                          # rollt unten noch ein Stück aus

    def test_sprung_kurz_nach_der_kante(self):
        # 2 Bilder Nachsicht an der Kante (für die Fernbedienung) - mehr nicht, sonst wäre ein 4er-Loch zu schaffen
        self.assertIn("z.kante = z.amBoden ? 3 : Math.max(0, (z.kante || 0) - 1);", self.js)
        self.assertIn("z.amBoden || (z.kante > 0 && z.vy >= 0)", self.js)

    def test_ueberall_verfuegbar(self):
        self.assertTrue({"i", "Y"} <= huepfen_level.ZEICHEN)
        self.assertNotIn("i", huepfen_level.FEST)
        self.assertEqual(huepfen_level.ARTEN["gegner-stacheln"][0], "i")
        self.assertEqual(huepfen_level.ARTEN["gegner-schiessen"][0], "Y")
        for n in ("igel", "spuckblume", "samen"):
            self.assertIn("spiele/huepfen/%s.png" % n, bilder.BILDPLAETZE)
            self.assertTrue(os.path.exists(os.path.join(REPO, "web", "bilder", "spiele", "huepfen", n + ".png")))
            self.assertIn('"%s"' % n, lies("web", "js", "eltern-inhalte.js"))
        gruppen = dict(bilder.nachmal_gruppen())
        self.assertIn("spiele/huepfen/igel.png", gruppen["🦘 Franzi hüpft"])
        bau = lies("web", "js", "spiele", "levelbau.js")
        self.assertIn('["i", "🦔", "Igel"]', bau)
        self.assertIn('["Y", "🌻", "Spuckblume"]', bau)
        ed = lies("web", "js", "eltern-level-editor.js")
        self.assertIn('["Gefahr", "^~sBgiY"]', ed)
        self.assertIn("Spuckblume", lies("web", "level-anleitung.html"))


class KinderLevelName(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def karte(self, extra=""):
        k = [" " * 30 for _ in range(12)]
        k[8] = "S" + extra + " " * (28 - len(extra)) + "Z"
        k[9] = k[10] = k[11] = "#" * 30
        return k

    def test_neue_gegner_erlaubt_und_umbenennen(self):
        h = self.hub
        r = h.huepfen_kind_speichern("", "  Mein   Igelberg ", self.karte("iY"))
        self.assertEqual(r["name"], "Mein Igelberg")
        datei = r["datei"]
        r2 = h.huepfen_kind_speichern(datei, "Blumenwiese", self.karte("Y"))
        self.assertEqual(r2["name"], "Blumenwiese")
        datei = r2["datei"]                                        # neuer Name = neuer Dateiname
        namen = [l["name"] for l in h.huepfen_kind_level()["level"]]
        self.assertEqual(namen, ["Blumenwiese"])                  # umbenannt, nicht doppelt
        kopie = h.huepfen_kind_speichern("", "Blumenwiese", self.karte())
        self.assertEqual(kopie["name"], "Blumenwiese 2")           # Kopie mit gleichem Namen bekommt eine Nummer
        self.assertEqual(h.huepfen_kind_speichern(datei, "Blumenwiese", self.karte())["name"], "Blumenwiese")   # eigener Name bleibt
        with self.assertRaises(ValueError):
            h.huepfen_kind_speichern("", "X", self.karte("t"))     # Deko bleibt für das Kind gesperrt

    def test_namens_tastatur_im_baukasten(self):
        bau = lies("web", "js", "spiele", "levelbau.js")
        self.assertIn('import { namensTastatur } from "./huepfen-highscore.js"', bau)
        self.assertIn('"✏️ Neuer Name"', bau)
        self.assertIn("speichern(n, true)", bau)
        self.assertIn('t === " ") { if (name && !name.endsWith(" ")', lies("web", "js", "spiele", "huepfen-highscore.js"))   # Leertaste = Leerzeichen
        self.assertIn("export function namensTastatur(", lies("web", "js", "spiele", "huepfen-highscore.js"))


if __name__ == "__main__":
    unittest.main()
