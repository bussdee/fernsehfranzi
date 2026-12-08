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


class Erweitert(unittest.TestCase):
    def test_schalter_wird_gespeichert_und_geprueft(self):
        hub = neuer_hub(tempfile.mkdtemp(), Uhr(MITTWOCH))
        hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": True}})
        self.assertTrue(hub.eltern_daten()["einstellungen"]["eltern_ansicht"]["erweitert"])
        for falsch in ({"erweitert": "ja"}, {"anders": True}):
            with self.assertRaises(ValueError):
                hub.einstellungen_aendern({"eltern_ansicht": falsch})

    def test_bild_plaetze_nur_erweitert(self):
        with open(os.path.join(REPO, "web/js/eltern-handy.js"), encoding="utf-8") as f:
            js = f.read()
        erweitert = re.search(r"const ERWEITERT = new Set\(\[([^\]]*)\]\)", js).group(1)
        for bereich in ("bildplaetze", "testen", "franzitest"):          # 8.0.42/8.0.43: Test-Seite, Franzi testen
            self.assertIn('"%s"' % bereich, erweitert)
        self.assertIn("nurErweitert(x.scraper)", js)
        self.assertIn("karteEigeneKlaenge(), karteMusik()", js)          # 8.0.60: Klang-Ordner wieder für alle sichtbar
        self.assertIn("karteErweitert()", js)
        self.assertNotIn("REITER[r].bereiche.map(", js)


if __name__ == "__main__":
    unittest.main()
