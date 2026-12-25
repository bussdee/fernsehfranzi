"""8.0.8: Routinen Schritt für Schritt, Zeit je Schritt, Bericht per Telegram und Verlauf für die Statistik."""
import copy
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_62 import LISTE, MORGEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Reihenfolge(unittest.TestCase):
    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-808-")
        self.addCleanup(shutil.rmtree, o, True)
        self.uhr = Uhr(MORGEN.replace(hour=6, minute=50))
        self.hub = neuer_hub(o, self.uhr)
        m = copy.deepcopy(LISTE)
        m["routinen"][0]["schritte"].append({"text": "Frühstücken", "symbol": "🥣"})
        self.hub.einstellungen_aendern({"meintag": m})
        self.gemeldet = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.gemeldet.append(text)

    def test_schritt_fuer_schritt_mit_zeiten(self):
        h = self.hub.meintag_heute()
        self.assertEqual([s["gesperrt"] for s in h["routinen"][0]["schritte"]], [False, True, True])
        with self.assertRaises(ValueError) as e:
            self.hub.meintag_abhaken(1, 1)
        self.assertIn("Anziehen", str(e.exception))
        self.hub.meintag_starten(1)                         # 06:50 am Fernseher geöffnet
        self.uhr.weiter(180)
        self.hub.meintag_abhaken(1, 0)                      # Anziehen 3:00
        self.uhr.weiter(45)
        self.hub.meintag_abhaken(1, 1)                      # Zähne putzen nur 45 s (Timer 2 min) -> Warnzeichen
        with self.assertRaises(ValueError):
            self.hub.meintag_abhaken(1, 0, False)           # nur der letzte lässt sich zurücknehmen
        self.uhr.weiter(300)
        h = self.hub.meintag_abhaken(1, 2)                  # Frühstücken 5:00
        self.assertTrue(h["routinen"][0]["geschafft"])
        text = self.gemeldet[-1]
        self.assertIn("Anziehen: 3:00", text)
        self.assertIn("Zähne putzen: 45 s ⚠️", text)
        self.assertIn("Frühstücken: 5:00", text)
        self.assertIn("8:45", text)                         # Gesamtzeit
        verlauf = self.hub.eltern_daten()["meintag_verlauf"]
        tag = verlauf[MORGEN.date().isoformat()]["1"]
        self.assertEqual([s["dauer_s"] for s in tag["schritte"]], [180, 45, 300])

    def test_ohne_reihenfolge(self):
        m = copy.deepcopy(self.hub.meintag())
        m["routinen"][0]["reihenfolge"] = False
        self.hub.einstellungen_aendern({"meintag": m})
        self.hub.meintag_abhaken(1, 2)                      # beliebige Reihenfolge erlaubt
        self.assertFalse(any(s["gesperrt"] for s in self.hub.meintag_heute()["routinen"][0]["schritte"]))


if __name__ == "__main__":
    unittest.main()
