"""8.0.120: Handyspiele zurück zur Auswahl, Sterne gegen Bildschirmzeit, Franzi hüpft als eigener Eltern-Reiter."""
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import meintag  # noqa: E402
from fernsehfranzi import raum as raum_mod  # noqa: E402


def lies(*teile):
    with open(os.path.join(REPO, "web", "js", *teile), encoding="utf-8") as f:
        return f.read()


class Raum(unittest.TestCase):
    def test_zur_lobby_leert_ergebnis(self):
        import inspect
        quelle = inspect.getsource(raum_mod.Raum.zur_lobby)
        self.assertIn("self.letztes = None", quelle)

    def test_client_springt_sofort_zur_auswahl(self):
        self.assertIn("z = { ...z, ergebnis: null }", lies("spiele", "handys.js"))


class Tausch(unittest.TestCase):
    def setUp(self):
        self.m = meintag.einstellungen({"aktiv": True, "tausch": {"aktiv": True, "minuten": 5, "max_tag": 10}})
        self.jetzt = datetime(2026, 12, 8, 15, 0)
        self.z = meintag.zustand_fuer({}, self.jetzt.date())
        self.z["sterne"] = 5

    def test_vorgabe_an(self):
        self.assertTrue(self.m["tausch"]["bildschirm"])

    def test_bildschirm_teilt_tageslimit(self):
        z, n = meintag.tauschen(self.m, self.jetzt, self.z, "bildschirm")
        self.assertEqual(n, 5)
        z, _ = meintag.tauschen(self.m, self.jetzt, z, "spiel")
        with self.assertRaises(ValueError):
            meintag.tauschen(self.m, self.jetzt, z, "bildschirm")

    def test_aus_und_unbekannt(self):
        self.m["tausch"]["bildschirm"] = False
        with self.assertRaises(ValueError):
            meintag.tauschen(self.m, self.jetzt, self.z, "bildschirm")
        with self.assertRaises(ValueError):
            meintag.tauschen(self.m, self.jetzt, self.z, "gold")


class Eltern(unittest.TestCase):
    def test_reiter_und_testknopf(self):
        s = lies("eltern-handy.js")
        self.assertIn('["huepfen", "🦘", "Franzi hüpft"]', s)
        self.assertIn("levelTesten(null)", s)
        self.assertIn("auch gegen Bildschirmzeit", s)


if __name__ == "__main__":
    unittest.main()
