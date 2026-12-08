"""8.0.64: Erst-dann je App einstellbar (eigener Schalter, sonst Gaming-Zeit; Lern-Apps nie gesperrt)."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kern  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class ErstDannJeApp(unittest.TestCase):
    def test_regel(self):
        self.assertTrue(kern.erst_lernen({"zeit": "gaming"}))
        self.assertFalse(kern.erst_lernen({"zeit": "zaehlt"}))
        self.assertTrue(kern.erst_lernen({"zeit": "zaehlt", "erst_lernen": True}))
        self.assertFalse(kern.erst_lernen({"zeit": "gaming", "erst_lernen": False}))
        self.assertFalse(kern.erst_lernen({"zeit": "gaming", "lernen": True, "erst_lernen": True}))

    def test_im_hub(self):
        ordner = tempfile.mkdtemp(prefix="ff-8064-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        hub.einstellungen_aendern({"erst_dann": {"aktiv": True, "lernen_min": 5, "liste": False},
                                   "spielzimmer": {"spiel-franzi": {"erst_lernen": True}, "spiel-steine": {"erst_lernen": False}}})
        hub.einstellungen["franzi"] = {"aktiv": True}
        k = {x["id"]: x for x in hub.kacheln()}
        self.assertEqual(k["spiel-franzi"]["sperre"], "lernen")
        self.assertTrue(k["spiel-steine"]["frei"])
        self.assertEqual(k["spiel-labyrinth"]["sperre"], "lernen", "ohne eigene Wahl: Gaming-Zeit")
        with self.assertRaises(ValueError):
            hub.einstellungen_aendern({"spielzimmer": {"spiel-snake": {"erst_lernen": "ja"}}})


if __name__ == "__main__":
    unittest.main()
