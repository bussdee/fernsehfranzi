"""8.0.52: Abenteuer und Detektivfälle der Kinderwelten in „Geschichten & Rätsel“ (Reiter „Spiele“, ohne neue Kachel)."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "eingabe"))

import eingabe  # noqa: E402
from fernsehfranzi import kinderwelten  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Spiele(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8052-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        self.hub.system.richtlinie = lambda: True

    def test_reiter_und_oeffnen(self):
        self.hub.einstellungen_aendern({"kinderwelten": {"aktiv": True}})
        self.assertIn("spiele", self.hub.kinderwelten.uebersicht()["teile"])
        self.assertEqual([s["adresse"] for s in self.hub.kinderwelten.spiele()], ["abenteuer", "detektiv"])
        self.hub.kinderwelten_spiel("detektiv")
        self.assertEqual(self.hub.auftraege[-1]["url"], "https://app.familienfabrik.at/detektiv.html")
        self.assertEqual(self.hub.status()["aktuell_typ"], "web", "EXIT kurz führt zurück")
        self.hub.kiosk_ort("https://app.familienfabrik.at/detektiv-fall1.html")
        self.assertEqual(self.hub.aktuell, "spiel-kinderwelten", "zählt wie Geschichten & Rätsel")
        self.hub.zurueck()
        self.assertEqual(self.hub.auftraege[-1]["anker"], "#spiel-kinderwelten")
        with self.assertRaises(ValueError):
            self.hub.kinderwelten_spiel("javascript")

    def test_whitelist_und_aus(self):
        self.hub.einstellungen_aendern({"kinderwelten": {"aktiv": True}})
        self.hub.richtlinie_aktualisieren()
        import json
        with open(os.path.join(self.ordner, "whitelist-richtlinie.json")) as f:
            self.assertIn(kinderwelten.SPIELE_HOST, json.load(f)["domains"])
        self.hub.einstellungen_aendern({"kinderwelten": {"aktiv": True, "spiele": False}})
        with self.assertRaises(Exception):
            self.hub.kinderwelten_spiel("abenteuer")

    def test_eingabe_exit_kurz(self):
        aktionen = []
        logik = eingabe.Logik(aktionen.append, uhr=lambda: 100.0)
        logik.status = {"aktuell": "spiel-kinderwelten", "aktuell_typ": "web", "running": False}
        logik.exit_kurz()
        self.assertEqual(aktionen[-1], ("server", "/api/zurueck", {}))
        logik.status = {"aktuell": "spiel-snake", "aktuell_typ": "spiel", "running": False}
        logik.exit_kurz()
        self.assertEqual(aktionen[-1], ("taste", "ESC"))


if __name__ == "__main__":
    unittest.main()
