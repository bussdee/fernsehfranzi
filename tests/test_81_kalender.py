"""8.1: Kalender - Geburtstag des Kindes von selbst (aus den Franzi-Einstellungen), Geschenk-Erinnerung an die Eltern
7 Tage und 1 Tag vor jedem Geburtstag (einmal, auch über einen Neustart), abschaltbar.

Historie: entstanden mit 8.1.
"""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import kalender  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MORGENS = datetime(2026, 12, 1, 9, 30)


class Kalender(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-kal-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(MORGENS)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"franzi": {"aktiv": True, "geburtstag": "20.01."}})
        self.hub.kalender_eltern_speichern({"titel": "Oma", "datum": "1956-12-08", "art": "geburtstag"})
        self.hub.kalender_eltern_speichern({"titel": "Opa", "datum": "1954-12-02", "art": "geburtstag"})
        self.gemeldet = []
        self.hub.telegram.melde_eltern = lambda art, text, **_: self.gemeldet.append((art, text))

    def test_geburtstag_des_kindes_steht_drin_ohne_alter(self):
        k = self.hub.kalender_tv("2027-01")
        x = k["tage"]["2027-01-20"][0]
        self.assertEqual((x["titel"], x["art"]), ("Mein Geburtstag", "geburtstag"))
        self.assertNotIn("alter", x)
        self.assertIn("Mein Geburtstag", [c["titel"] for c in kalender.countdowns(
            kalender.tage(self.hub._kalender_eintraege(), MORGENS.date(), datetime(2027, 3, 1).date()), MORGENS.date(), 10)])
        self.assertEqual(kalender.faellig(self.hub._kalender_eintraege(), datetime(2027, 1, 20, 9)), [])   # Franzi gratuliert

    def test_geschenk_erinnerung_einmal_und_ueber_neustart(self):
        self.hub._kalender_takt(MORGENS)                                  # Oma in 7 Tagen, Opa morgen
        texte = sorted(t for _, t in self.gemeldet)
        self.assertEqual(len(texte), 2)
        self.assertIn("Oma hat in 7 Tagen (08.12.) Geburtstag (wird 70)", texte[0])
        self.assertIn("Opa hat morgen Geburtstag (wird 72)", texte[1])
        self.assertTrue(all(a == "kalender" for a, _ in self.gemeldet))
        self.hub._kalender_takt(MORGENS)
        hub2 = neuer_hub(self.ordner, self.uhr)                          # Neustart: nicht noch einmal
        hub2.telegram.melde_eltern = lambda art, text, **_: self.gemeldet.append((art, text))
        hub2._kalender_takt(MORGENS)
        self.assertEqual(len(self.gemeldet), 2)

    def test_vor_neun_uhr_und_abgeschaltet_nichts(self):
        self.hub._kalender_takt(datetime(2026, 12, 1, 8, 0))
        self.assertEqual(self.gemeldet, [])
        self.hub.einstellungen_aendern({"kalender": {"geschenk": False}})
        self.hub._kalender_takt(MORGENS)
        self.assertEqual(self.gemeldet, [])


if __name__ == "__main__":
    unittest.main()
