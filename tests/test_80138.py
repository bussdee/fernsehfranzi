"""8.0.138: Level-Editor für das Kind am Fernseher - eigene Kinder-Level speichern, ändern, löschen; Eltern-Schalter."""
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def karte():
    k = [" " * 30 for _ in range(12)]
    k[8] = " S" + " " * 26 + "Z "
    k[9] = k[10] = k[11] = "#" * 30
    k[7] = "     ***      ^       s       "
    return k


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class KindLevel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_speichern_aendern_loeschen(self):
        h = self.hub
        r = h.huepfen_kind_speichern("", "Sternenberg", karte())
        self.assertEqual(r["fehler"], [])
        stand = h.huepfen_kind_level()
        self.assertTrue(stand["darf"])
        self.assertEqual([l["name"] for l in stand["level"]], ["Sternenberg"])
        self.assertIn(r["datei"], [l["datei"] for l in h.huepfen_level_tv()])      # gleich spielbar
        r2 = h.huepfen_kind_speichern("", "Sternenberg", karte())                  # gleicher Name → Nummer
        self.assertNotEqual(r2["datei"], r["datei"])
        self.assertEqual(sorted(l["name"] for l in h.huepfen_kind_level()["level"]), ["Sternenberg", "Sternenberg 2"])
        neu = karte(); neu[6] = "    MMM" + " " * 23
        h.huepfen_kind_speichern(r["datei"], "Sternenberg", neu)
        h.huepfen_kind_loeschen(r2["datei"])
        self.assertEqual(len(h.huepfen_kind_level()["level"]), 1)
        kinder = [l for l in h.huepfen_level_liste() if l["kind"]]                  # Eltern sehen sie markiert
        self.assertEqual([l["datei"] for l in kinder], [r["datei"]])

    def test_nur_eigene_und_schalter(self):
        h = self.hub
        eltern = h.huepfen_level_editor_speichern("", "Papas Level", karte())
        with self.assertRaises(ValueError):
            h.huepfen_kind_speichern(eltern["datei"], "x", karte())
        with self.assertRaises(ValueError):
            h.huepfen_kind_loeschen(eltern["datei"])
        falsch = karte(); falsch[5] = "" + " " * 29
        with self.assertRaises(ValueError):
            h.huepfen_kind_speichern("", "x", falsch)
        h.huepfen_kind_bauen(False)
        self.assertFalse(h.huepfen_kind_level()["darf"])
        with self.assertRaises(ValueError):
            h.huepfen_kind_speichern("", "x", karte())

    def test_oberflaeche(self):
        web = lies("server", "fernsehfranzi", "web.py")
        self.assertIn('"/api/huepfen/kind-level"', web)
        self.assertIn('"kind_darf": h.huepfen_kind_darf()', web)
        bau = lies("web", "js", "spiele", "levelbau.js")
        self.assertIn("export function levelBau", bau)
        self.assertIn('api.sende("/api/huepfen/kind-level"', bau)                 # über die Fernseher-API (mit Token)
        self.assertIn("startZielSicher", bau)
        hu = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('import("./levelbau.js")', hu)
        self.assertIn("🛠 Level bauen", hu)
        self.assertIn("if (bau && !spiel) return bau.taste(t);", hu)
        self.assertIn("/api/eltern/huepfen-kind-bauen", eltern_seite())
        self.assertIn(".lb2-palette", lies("web", "css", "start.css"))


if __name__ == "__main__":
    unittest.main()
