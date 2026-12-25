"""8.0.192: Eigene Bass-Linien (Server) und Tab-Leser (Node)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import bass_linien as bl  # noqa: E402

JETZT = datetime(2026, 12, 11, 18, 0)


class Linien(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.o)

    def test_speichern_aendern_loeschen(self):
        i = bl.speichern(self.o, {"titel": " Mein  Lied ", "tempo": 90, "schritte": [["E", 0], None, ["A", 2], ["G", 5], None]}, JETZT)
        self.assertEqual(i, "l1")
        self.assertEqual(bl.lade(self.o)[0]["schritte"], [["E", 0], None, ["A", 2], ["G", 5]])      # Pause am Ende weg
        self.assertEqual(bl.lade(self.o)[0]["titel"], "Mein Lied")
        bl.speichern(self.o, {"id": "l1", "titel": "Neu", "tempo": 60, "schritte": [["D", 0]]}, JETZT)
        self.assertEqual([x["titel"] for x in bl.lade(self.o)], ["Neu"])
        tv = bl.fuer_tv(self.o)[0]
        self.assertEqual((tv["muster"], tv["toene"], tv["griffe"]), ("x", ["D"], {"D": ["D", 0]}))
        bl.loeschen(self.o, "l1")
        self.assertEqual(bl.lade(self.o), [])
        with self.assertRaises(ValueError):
            bl.loeschen(self.o, "l1")

    def test_toene(self):
        self.assertEqual([bl.ton("E", b) for b in (0, 3, 5, 7, 12)], ["E", "G", "A", "H", "E"])
        self.assertEqual(bl.ton("A", 2), "H")
        self.assertEqual(bl.ton("G", 5), "C")

    def test_pruefung(self):
        gut = {"titel": "x", "tempo": 80, "schritte": [["E", 0]]}
        for kaputt in ({**gut, "titel": "  "}, {**gut, "tempo": 300}, {**gut, "tempo": True}, {**gut, "schritte": []},
                       {**gut, "schritte": [None]}, {**gut, "schritte": [["B", 0]]}, {**gut, "schritte": [["E", 13]]},
                       {**gut, "schritte": [["E", 0]] * 129}, {**gut, "teilung": 3}, {**gut, "id": "../x"}, "text"):
            with self.assertRaises(ValueError, msg=kaputt):
                bl.speichern(self.o, kaputt, JETZT)
        with self.assertRaises(ValueError):
            bl.speichern(self.o, {**gut, "id": "l9"}, JETZT)                 # gibt es nicht
        self.assertFalse(os.path.exists(os.path.join(self.o, bl.DATEI)))

    def test_hoechstzahl(self):
        for _ in range(bl.LINIEN_MAX):
            bl.speichern(self.o, {"titel": "x", "tempo": 80, "schritte": [["E", 0]]}, JETZT)
        with self.assertRaises(ValueError):
            bl.speichern(self.o, {"titel": "x", "tempo": 80, "schritte": [["E", 0]]}, JETZT)

    def test_nie_im_repo(self):
        self.assertFalse(os.path.exists(os.path.join(REPO, "server", bl.DATEI)))
        self.assertFalse(os.path.exists(os.path.join(REPO, "web", bl.DATEI)))


NODE = r"""
const m = await import(process.argv[1]);
const r = {};
r.einfach = m.tabLesen("G|--------|\nD|--------|\nA|-----5--|\nE|-0-3----|");
r.akkord = m.tabLesen("G|---|\nD|-2-|\nA|-2-|\nE|-0-|");
r.zwei = m.tabLesen("e|---|\nB|---|\nG|---|\nD|---|\nA|---|\nE|-10-12-14-|");
r.bloecke = m.tabLesen("G|---|\nD|---|\nA|---|\nE|-0-|\n\nG|---|\nD|---|\nA|-2-|\nE|---|");
r.nichts = m.tabLesen("Hallo, das ist kein Tab");
r.lang = m.tabLesen("A|--|\nE|" + "-0".repeat(140) + "|");
console.log(JSON.stringify(r));
"""


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class TabLesen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datei = "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-tab.js")
        cls.r = json.loads(subprocess.run(["node", "--input-type=module", "-e", NODE, datei], capture_output=True, text=True, check=True).stdout)

    def test_einfach(self):
        # 8.0.200: Rhythmus aus dem Takt - 8 Zeichen = 8 Achtel, die Töne liegen auf den Zwischenschlägen
        self.assertEqual(self.r["einfach"]["schritte"], [None, ["E", 0], None, ["E", 3], None, ["A", 5], None, None])
        self.assertEqual(self.r["einfach"]["teilung"], 2)

    def test_akkord_nimmt_tiefsten(self):
        self.assertEqual(self.r["akkord"]["schritte"], [["E", 0]])

    def test_zweistellig_und_zu_hoch(self):
        self.assertEqual(self.r["zwei"]["schritte"], [["E", 10], ["E", 12]])
        self.assertTrue(any("12. Bund" in h for h in self.r["zwei"]["hinweise"]))

    def test_bloecke_aneinander(self):
        self.assertEqual([s for s in self.r["bloecke"]["schritte"] if s], [["E", 0], ["A", 2]])

    def test_kein_tab(self):
        self.assertEqual(self.r["nichts"]["schritte"], [])
        self.assertTrue(self.r["nichts"]["hinweise"])

    def test_gekuerzt(self):
        self.assertEqual(len(self.r["lang"]["schritte"]), 128)                 # 8.0.200: 8 Takte in Sechzehnteln


if __name__ == "__main__":
    unittest.main()
