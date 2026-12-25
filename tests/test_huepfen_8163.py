"""8.0.163: Franzi hüpft - Kind ändert nur eigene Level, Level getrennt nach Eltern/Kind sortiert, Kachel-Set im Level-Editor."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_v3_server import Uhr, neuer_hub  # noqa: E402


def karte(extra=""):
    k = [" " * 30 for _ in range(12)]
    k[8] = "S*" + extra + " " * (27 - len(extra)) + "Z"
    k[9] = k[10] = k[11] = "#" * 30
    return k


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Level(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8163-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.h = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))

    def test_kind_aendert_und_loescht_nur_eigene_level(self):
        eltern = self.h.huepfen_level_editor_speichern("", "Papas Level", karte())["datei"]
        with self.assertRaisesRegex(ValueError, "nicht ändern"):
            self.h.huepfen_kind_speichern(eltern, "Gehackt", karte())
        with self.assertRaisesRegex(ValueError, "nicht löschen"):
            self.h.huepfen_kind_loeschen(eltern)
        self.assertEqual([l["datei"] for l in self.h.huepfen_kind_level()["level"]], [])   # „Meine Level“ zeigt nur eigene
        self.assertEqual(self.h.huepfen_level_editor_laden(eltern)["name"], "Papas Level")

    def test_fernseher_erst_eltern_dann_kind_und_verschieben_in_der_gruppe(self):
        a = self.h.huepfen_level_editor_speichern("", "Eins", karte())["datei"]
        k = self.h.huepfen_kind_speichern("", "Kind", karte())["datei"]
        b = self.h.huepfen_level_editor_speichern("", "Zwei", karte())["datei"]
        tv = self.h.huepfen_level_tv()
        self.assertEqual([l["name"] for l in tv], ["Eins", "Zwei", "Kind"])
        self.assertEqual([l["kind"] for l in tv], [False, False, True])
        self.h.huepfen_level_verschieben(b, -1)                       # springt über das Kinder-Level hinweg vor „Eins“
        self.assertEqual([l["name"] for l in self.h.huepfen_level_tv()], ["Zwei", "Eins", "Kind"])
        namen = {l["name"]: l["datei"] for l in self.h.huepfen_level_liste()}
        self.h.huepfen_level_verschieben(namen["Kind"], -1)            # einziges Kinder-Level: bleibt
        self.assertTrue(any(l["kind"] for l in self.h.huepfen_level_liste() if l["name"] == "Kind"))
        del a, k

    def test_set_im_editor_speichern_und_laden(self):
        sid = self.h.huepfen_set_leer("Papas Welt")["id"]
        d = self.h.huepfen_level_editor_speichern("", "Mit Set", karte(), set_id=sid)["datei"]
        self.assertEqual(self.h.huepfen_level_editor_laden(d)["set"], sid)
        self.h.huepfen_level_editor_speichern(d, "Mit Set", karte())       # ohne Angabe: bleibt
        self.assertEqual(self.h.huepfen_level_info()[d]["set"], sid)
        d2 = self.h.huepfen_level_editor_speichern(d, "Umbenannt", karte(), set_id="")["datei"]   # leer: Vorgaben
        self.assertNotIn("set", self.h.huepfen_level_info().get(d2, {}))
        with self.assertRaisesRegex(ValueError, "Kachel-Set"):
            self.h.huepfen_level_editor_speichern(d2, "Umbenannt", karte(), set_id="gibt-es-nicht")

    def test_gegner_groesse(self):
        self.assertEqual(self.h.huepfen_gegner_groessen()["frosch"], 1)
        self.h.huepfen_gegner_groesse("frosch", 1.6)
        self.h.huepfen_gegner_groesse("igel", 9)                       # wird auf 200 % begrenzt
        g = self.h.huepfen_sets_tv()["gegner_groessen"]
        self.assertEqual((g["frosch"], g["igel"], g["biene"]), (1.6, 2.0, 1))
        with self.assertRaises(ValueError):
            self.h.huepfen_gegner_groesse("franzi", 1.2)
        with self.assertRaises(ValueError):
            self.h.huepfen_gegner_groesse("frosch", "riesig")
        spiel = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('gegnerBild(fb, f.x - 6, f.y + 24 - T, f.v > 0, "frosch")', spiel)
        self.assertIn("karteHuepfenGegner()", lies("web", "js", "eltern-handy.js"))

    def test_oberflaechen(self):
        editor = lies("web", "js", "eltern-level-editor.js")
        self.assertIn("🎨 Aussehen: ", editor)
        self.assertIn("set: setId", editor)
        inhalte = lies("web", "js", "eltern-inhalte.js")
        self.assertIn("🧒 Vom Kind gebaut", inhalte)
        self.assertIn('set: l.set || ""', inhalte)
        spiel = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('["kind", "🧒 Meine Level"]', spiel)
        self.assertIn("sets.find((s) => s.id === test.set)", spiel)


if __name__ == "__main__":
    unittest.main()
