"""8.0.70: Sterne-Liste für die Eltern - jede Sternen-Bewegung mit Grund; verdiente Sterne lassen sich zurücknehmen."""
import copy
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import diamanten, meintag  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JETZT = datetime(2026, 11, 18, 17, 20)


class Protokoll(unittest.TestCase):
    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-8070k-")
        self.addCleanup(shutil.rmtree, o, True)
        self.k = diamanten.Konto(os.path.join(o, "diamanten.json"))

    def test_geben_ausgeben_zuruecknehmen(self):
        k = self.k
        k.geben(JETZT, 2, "📋 Liste „Abend“ pünktlich geschafft", "meintag")
        k.geben(JETZT, 1, "🎒 Ranzen gepackt", "meintag")
        k.ausgeben(JETZT, 2, "🛍️ Sterne-Shop: Ball", "shop")
        self.assertEqual([e["anzahl"] for e in k.spiegeln({})["protokoll"]], [2, 1, -2])
        self.assertEqual((k.stand, k.verdient), (1, 3))
        k.zuruecknehmen(JETZT, 1)
        self.assertEqual((k.stand, k.verdient, k.tage[JETZT.date().isoformat()]), (0, 1, 1), "Konto nie unter 0")
        for nr in (1, 3, 99):                                      # schon zurück · Ausgabe · unbekannt
            with self.assertRaises(ValueError):
                k.zuruecknehmen(JETZT, nr)

    def test_ueberlebt_tageswechsel_und_altes_faellt_weg(self):
        self.k.geben(JETZT - timedelta(days=70), 1, "alt", "test")
        self.k.geben(JETZT, 1, "neu", "test")
        self.assertEqual([b["grund"] for b in self.k.buchungen()], ["neu"], "älter als 60 Tage fällt weg")
        self.assertEqual(self.k.stand, 2, "der Stand bleibt")
        z2 = meintag.zustand_fuer(self.k.spiegeln({"datum": JETZT.date().isoformat()}), (JETZT + timedelta(days=1)).date())
        self.assertEqual(len(z2["protokoll"]), 1)


class ImHub(unittest.TestCase):
    def test_liste_zuruecknehmen_meldet_am_tv(self):
        o = tempfile.mkdtemp(prefix="ff-8070-")
        self.addCleanup(shutil.rmtree, o, True)
        hub = neuer_hub(o, Uhr(JETZT))
        liste = copy.deepcopy(LISTE)
        liste["routinen"][1].update(zeit="17:00", fertig="17:45")
        hub.einstellungen_aendern({"meintag": liste})
        hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: None
        hub.meintag_abhaken(2, 0)
        gezeigt = []
        hub.familie.nachricht = lambda text, **k: gezeigt.append(text)
        st = hub.sterne_liste()
        self.assertEqual(st["sterne"], 2)
        self.assertIn("Abend", st["eintraege"][0]["grund"])
        neu = hub.sterne_zuruecknehmen(st["eintraege"][0]["nr"])
        self.assertEqual((neu["sterne"], neu["verdient"]), (0, 0))
        self.assertIn("2 Diamanten zurückgenommen", gezeigt[-1])
        with self.assertRaises(ValueError):
            hub.sterne_zuruecknehmen("1")


if __name__ == "__main__":
    unittest.main()
