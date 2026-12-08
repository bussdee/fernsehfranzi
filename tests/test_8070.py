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

from fernsehfranzi import meintag  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JETZT = datetime(2026, 11, 18, 17, 20)


class Protokoll(unittest.TestCase):
    def test_geben_ausgeben_zuruecknehmen(self):
        z = meintag.zustand_fuer({}, JETZT.date())
        meintag.sterne_geben(z, JETZT, 2, "📋 Liste „Abend“ pünktlich geschafft")
        meintag.sterne_geben(z, JETZT, 1, "🎒 Ranzen gepackt")
        meintag.sterne_ausgeben(z, JETZT, 2, "🛍️ Sterne-Shop: Ball")
        self.assertEqual([e["anzahl"] for e in z["protokoll"]], [2, 1, -2])
        self.assertEqual((z["sterne"], z["verdient"]), (1, 3))
        e = meintag.sterne_zuruecknehmen(z, JETZT, 1)
        self.assertTrue(e["zurueck"])
        self.assertEqual((z["sterne"], z["verdient"], z["sterne_tage"][JETZT.date().isoformat()]), (0, 1, 1), "Konto nie unter 0")
        with self.assertRaises(ValueError):
            meintag.sterne_zuruecknehmen(z, JETZT, 1)                   # schon zurück
        with self.assertRaises(ValueError):
            meintag.sterne_zuruecknehmen(z, JETZT, 3)                   # Ausgabe, keine Belohnung
        with self.assertRaises(ValueError):
            meintag.sterne_zuruecknehmen(z, JETZT, 99)

    def test_ueberlebt_tageswechsel_und_altes_faellt_weg(self):
        z = meintag.zustand_fuer({}, JETZT.date())
        meintag.sterne_geben(z, JETZT - timedelta(days=70), 1, "alt")
        meintag.sterne_geben(z, JETZT, 1, "neu")
        self.assertEqual([e["grund"] for e in z["protokoll"]], ["neu"], "älter als 60 Tage fällt weg")
        z2 = meintag.zustand_fuer(z, (JETZT + timedelta(days=1)).date())
        self.assertEqual(len(z2["protokoll"]), 1)


class ImHub(unittest.TestCase):
    def test_liste_zuruecknehmen_meldet_am_tv(self):
        o = tempfile.mkdtemp(prefix="ff-8070-")
        self.addCleanup(shutil.rmtree, o, True)
        hub = neuer_hub(o, Uhr(JETZT))
        liste = copy.deepcopy(LISTE)
        liste["routinen"][1].update(zeit="17:00", fertig="17:45")
        hub.einstellungen_aendern({"meintag": liste})
        hub.telegram.melde_eltern = lambda art, text, ausser=None: None
        hub.meintag_abhaken(2, 0)
        gezeigt = []
        hub.familie.nachricht = lambda text, **k: gezeigt.append(text)
        st = hub.sterne_liste()
        self.assertEqual(st["sterne"], 2)
        self.assertIn("Abend", st["eintraege"][0]["grund"])
        neu = hub.sterne_zuruecknehmen(st["eintraege"][0]["nr"])
        self.assertEqual((neu["sterne"], neu["verdient"]), (0, 0))
        self.assertIn("2 Sterne zurückgenommen", gezeigt[-1])
        with self.assertRaises(ValueError):
            hub.sterne_zuruecknehmen("1")


if __name__ == "__main__":
    unittest.main()
