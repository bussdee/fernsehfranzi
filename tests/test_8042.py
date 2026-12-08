"""8.0.42: Test-Seite im Elternbereich - Funktionen per Knopf am Fernseher starten (nur erlaubte Anker)."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))

import kiosk  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Testen(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8042-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        self.cec = []
        self.hub.cec_befehl = self.cec.append

    def test_alle_tests(self):
        for was, (art, wert) in self.hub.TESTS.items():
            if art == "reise":
                continue                                          # eigener Test (braucht Franzi)
            self.hub.test_starten(was)
            if art == "anker":
                self.assertIn(wert, kiosk.ANKER_TEST, "der Kiosk muss den Anker kennen")
                self.assertEqual(self.hub.auftraege[-1], dict(self.hub.auftraege[-1], art="anker", anker=wert))
        self.assertIn("an", self.cec)
        self.assertIn("standby", self.cec)

    def test_franzi_reise(self):                                  # 8.0.51
        with self.assertRaisesRegex(ValueError, "ausgeschaltet"):
            self.hub.test_starten("franzi-reise")
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.hub.test_starten("franzi-reise")
        self.assertEqual(self.hub.auftraege[-1]["anker"], "#spiel-franzi")
        stand = self.hub.franzi_stand(besuch=True)                 # Zimmer geht auf -> Reise mit Postkarte
        self.assertTrue(stand["abenteuer"]["postkarte"]["karte"])
        self.assertIn("Postkarte", stand["satz"])
        with self.assertRaisesRegex(ValueError, "schon auf Reise"):
            self.hub.test_starten("franzi-reise")
        self.assertIsNone(self.hub.franzi_stand(besuch=True)["abenteuer"], "OK/erneut öffnen holt sie heim")

    def test_unbekannt(self):
        with self.assertRaises(ValueError):
            self.hub.test_starten("rm -rf")

    def test_kiosk_nimmt_nur_erlaubte(self):
        k = kiosk.Kiosk.__new__(kiosk.Kiosk)
        geoeffnet = []
        k.zur_startseite = lambda eltern=False, pause=0, anker="": geoeffnet.append(anker)
        k.beende_desktop = lambda: None
        k.auftrag({"art": "anker", "anker": "#nacht", "nr": 1})
        k.auftrag({"art": "anker", "anker": "javascript:alert(1)", "nr": 2})
        self.assertEqual(geoeffnet, ["#nacht"])


if __name__ == "__main__":
    unittest.main()
