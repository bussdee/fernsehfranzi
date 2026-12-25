"""8.0.102: Mikro einmessen (gespeichert, für alle Stimm-Spiele), Nachsprechen bei Englisch."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "server"))

from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Einmessen(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-mikro-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 7, 15, 0)))

    def test_vorgabe_und_speichern(self):
        self.assertEqual(self.hub.mikro_messung()["zeit"], "")
        m = self.hub.mikro_einmessen(0.01, 0.2)
        self.assertEqual((m["grund"], m["sprechen"]), (0.01, 0.2))
        self.assertTrue(self.hub.mikro_messung()["zeit"])

    def test_zu_leise_oder_unsinn(self):
        with self.assertRaises(ValueError):
            self.hub.mikro_einmessen(0.05, 0.06)         # Sprechen kaum lauter als Stille
        for g, s in ((True, 0.2), (-1, 0.2), (0.01, "x"), (0.01, 9)):
            with self.assertRaises(ValueError):
                self.hub.mikro_einmessen(g, s)


class Quelltext(unittest.TestCase):
    def lies(self, p):
        return open(os.path.join(REPO, p), encoding="utf-8").read()

    def test_alle_stimmspiele_nutzen_das_gemeinsame_mikro(self):
        s = self.lies("web/js/spiele/stimmspiele.js")
        self.assertIn("const mikro = mikroOeffnen;", s)
        self.assertNotIn("getUserMedia", s)
        self.assertIn("einmessen(mik", s)

    def test_nachsprechen_gibt_mikro_frei(self):
        s = self.lies("web/js/spiele/lern-sprechen.js")
        self.assertIn("schliesse() { zu = true; aus(); }", s)                # v9: Mikro und Vorsprech-Stimme aus
        self.assertIn("mik.stopp(); stoppeEnglisch();", s)
        self.assertIn("en:sprechen:", s)


if __name__ == "__main__":
    unittest.main()
