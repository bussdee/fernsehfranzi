"""8.0.77: Eine Neuinstallation zeigt kein „Neu in 3.4 … Zeitregeln übernommen“."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_v3_server import Uhr, neuer_hub  # noqa: E402

UHR = Uhr(datetime(2026, 12, 2, 10, 58))


class Neuinstallation(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8077-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_frisch_ohne_hinweis_mit_vorgaben(self):
        hub = neuer_hub(self.ordner, UHR)
        self.assertTrue(hub.neu_installiert)
        self.assertNotIn("zeit_pruefen", hub.einstellungen)
        self.assertFalse(hub.eltern_daten()["zeit_pruefen"])
        namen = [s["name"] for s in hub.einstellungen["zeit"]["sperrzeiten"]]
        self.assertEqual(namen, ["Nacht", "Schule"])
        hub2 = neuer_hub(self.ordner, UHR)                       # zweiter Start: nichts ändert sich
        self.assertFalse(hub2.neu_installiert)
        self.assertNotIn("zeit_pruefen", hub2.einstellungen)

    def test_alte_33_daten_bekommen_den_hinweis(self):
        with open(os.path.join(self.ordner, "einstellungen.json"), "w") as f:
            json.dump({"schema": 1, "zeit": {"fenster": {"schultag": ["14:00", "19:30"], "frei": ["08:00", "20:00"]}},
                       "whitelist": {"zusatz": []}}, f)
        hub = neuer_hub(self.ordner, UHR)
        self.assertFalse(hub.neu_installiert)
        self.assertTrue(hub.einstellungen.get("zeit_pruefen"))


if __name__ == "__main__":
    unittest.main()
