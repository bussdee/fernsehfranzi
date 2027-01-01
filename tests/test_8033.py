"""8.0.33: Erweiterte Einstellungen - technische Bereiche (Bild-Plätze …) nur nach Einschalten sichtbar."""
import os
import re
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (Eltern-Seite in Modulen)


class Erweitert(unittest.TestCase):
    def test_schalter_wird_gespeichert_und_geprueft(self):
        hub = neuer_hub(tempfile.mkdtemp(), Uhr(MITTWOCH))
        hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": True}})
        self.assertTrue(hub.eltern_daten()["einstellungen"]["eltern_ansicht"]["erweitert"])
        for falsch in ({"erweitert": "ja"}, {"anders": True}):
            with self.assertRaises(ValueError):
                hub.einstellungen_aendern({"eltern_ansicht": falsch})

    def test_bild_plaetze_nur_erweitert(self):
        js = eltern_seite()
        erweitert = re.search(r"const ERWEITERT = new Set\(\[([^\]]*)\]\)", js).group(1)
        self.assertIn('"bildplaetze"', erweitert)                        # v9 P13: eigene Grafiken nur für Bastler
        for bereich in ("testen", "franzitest"):                         # 8.0.168/8.0.212: für alle sichtbar
            self.assertNotIn('"%s"' % bereich, erweitert)
        self.assertIn("karteScraper()] }", js)                           # 9.3.2: nur noch bei den Retro-Spielen, nicht doppelt beim Gerät
        self.assertIn("klaengeEigen: karteEigeneKlaenge()", js)          # 8.0.60: Klang-Ordner wieder für alle sichtbar
        self.assertIn("karteErweitert()", js)
        self.assertNotIn("REITER[r].bereiche.map(", js)


if __name__ == "__main__":
    unittest.main()
