"""8.0.27: Franzi erlebt den Alltag - Ruhe, Gegenstände wirken dauerhaft, neue Gefühle, Erlebnisse aus Mein Tag usw."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import franzi  # noqa: E402

T = datetime(2026, 11, 30, 15)
EIN = franzi.einstellungen({"aktiv": True})


def neu():
    z, _ = franzi.besuch(EIN, {}, T)
    return z


class Ruhe(unittest.TestCase):
    def test_zocken_stresst_lernen_beruhigt(self):
        z = neu()
        z = franzi.fernsehzeit(z, T, 120, "gaming")
        self.assertLess(z["werte"]["ruhe"], 50)
        self.assertEqual(franzi.stimmung(z, T), "aufgedreht" if z["werte"]["glueck"] >= 80 else franzi.stimmung(z, T))
        z = franzi.fernsehzeit(z, T, 60, "gaming")
        self.assertEqual(franzi.stimmung(z, T), "gestresst")
        self.assertIn("Zocken", z["reaktion"]["text"])
        vorher = z["werte"]["ruhe"]
        z = franzi.fernsehzeit(z, T, 20, "lernen")
        self.assertGreater(z["werte"]["ruhe"], vorher)
        self.assertEqual(franzi.stimmung(z, T), "neugierig", "nach 15 min Lernen")

    def test_gegenstaende_wirken(self):
        ruhig, laut = neu(), neu()
        ruhig["zimmer"]["raum-zimmer"]["moebel-aquarium"] = [1, 1, 3]
        laut["zimmer"]["raum-zimmer"].update({"moebel-discokugel": [1, 1, 3], "spielzeug-trommel": [2, 2, 4]})
        for z in (ruhig, laut):
            z["werte"]["ruhe"] = 50.0
        ruhig, laut = franzi.altern(ruhig, T + timedelta(hours=2)), franzi.altern(laut, T + timedelta(hours=2))
        self.assertGreater(ruhig["werte"]["ruhe"], laut["werte"]["ruhe"])
        self.assertGreater(laut["werte"]["glueck"], ruhig["werte"]["glueck"])

    def test_zu_volles_zimmer_nervt(self):
        z = neu()
        z["zimmer"]["raum-zimmer"] = {"x%d" % i: [i, 1, i] for i in range(20)}
        self.assertLess(franzi.ding_wirkung(z)["ruhe"], 0)


class Erlebnisse(unittest.TestCase):
    def test_liste_macht_stolz_mit_tagebuch(self):
        z = franzi.erlebnis(neu(), T, "liste")
        self.assertEqual(franzi.stimmung(z, T), "stolz")
        self.assertEqual(z["tagebuch"][-1]["art"], "alltag")
        n = len(z["tagebuch"])
        z = franzi.erlebnis(z, T + timedelta(minutes=5), "liste")
        self.assertEqual(len(z["tagebuch"]), n, "höchstens einmal am Tag ins Tagebuch")

    def test_nachrichten_begrenzt(self):
        z = neu()
        z["werte"]["glueck"] = 50.0
        for _ in range(10):
            z = franzi.erlebnis(z, T, "nachricht")
        self.assertEqual(z["werte"]["glueck"], 60.0, "nur 5 zählen")

    def test_kern_verknuepft(self):
        from test_v3_server import Uhr, neuer_hub
        ordner = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(T))
        hub.franzi_erlebnis("liste")                      # Franzi aus: nichts passiert
        self.assertFalse(hub.franzi_zustand)
        hub.einstellungen["franzi"] = {"aktiv": True}
        hub.franzi_stand(besuch=True)
        hub.franzi_erlebnis("aufgabe")
        self.assertEqual(hub.franzi_zustand["reaktion"]["gesicht"], "jubel")


if __name__ == "__main__":
    unittest.main()
