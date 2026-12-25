"""8.0.120: Handyspiele zurück zur Auswahl, Sterne gegen Bildschirmzeit, Franzi hüpft als eigener Eltern-Reiter."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import raum as raum_mod  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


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


class Eltern(unittest.TestCase):
    def test_reiter_und_testknopf(self):
        s = eltern_seite()
        self.assertIn('huepfen_level: { symbol: "🦘", titel: "Franzi hüpft"', s)   # 8.0.275: eigener Menüeintrag (8.1: alles zum Hüpfen)
        self.assertIn("levelTesten(null)", s)
        self.assertNotIn("Tauschen gegen", s)          # 9.0.6: Zeit gibt es nur noch von den Eltern


if __name__ == "__main__":
    unittest.main()
