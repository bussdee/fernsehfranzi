"""8.0.37: Franzi - Geschichte des Tages (OK/ZURÜCK) und Kommentare zu Rekorden."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import franzi  # noqa: E402

EINST = franzi.einstellungen({"aktiv": True})
JETZT = datetime(2026, 12, 1, 15, 0)


class Geschichte(unittest.TestCase):
    def test_einmal_am_tag(self):
        z, _ = franzi.besuch(EINST, franzi._vollstaendig(None, JETZT), JETZT)
        g = franzi.fuer_tv(EINST, z, JETZT, 0)["geschichte"]
        self.assertTrue(g["text"] and g["ja"] and g["nein"])
        z = franzi.geschichte_antworten(z, JETZT, True)
        self.assertEqual(z["tagebuch"][-1]["art"], "geschichte")
        self.assertEqual(z["reaktion"]["gesicht"], "jubel")
        self.assertIsNone(franzi.fuer_tv(EINST, z, JETZT, 0)["geschichte"])
        with self.assertRaises(ValueError):
            franzi.geschichte_antworten(z, JETZT, False)
        z, _ = franzi.besuch(EINST, z, JETZT + timedelta(hours=1))
        self.assertIsNone(franzi.geschichte_info(z, JETZT + timedelta(hours=1)), "heute keine zweite")
        morgen = JETZT + timedelta(days=1)
        z, _ = franzi.besuch(EINST, z, morgen)
        self.assertIsNotNone(franzi.geschichte_info(z, morgen))

    def test_nicht_nachts_und_nicht_unterwegs(self):
        nacht = datetime(2026, 12, 1, 22, 0)
        z = franzi._vollstaendig(None, nacht)
        self.assertFalse(franzi.geschichte_heute(z, nacht))
        franzi.geschichte_heute(z, JETZT)
        z["abenteuer"] = {"ort": "am Meer"}
        self.assertIsNone(franzi.geschichte_info(z, JETZT))

    def test_alle_geschichten_gueltig(self):
        for g in franzi.GESCHICHTEN:
            self.assertEqual(len(g), 7)
            for wirkung in g[5:]:
                self.assertTrue(set(wirkung) <= set(franzi.WERTE))
            for text in g[:5]:
                self.assertLess(len(text), 140)

    def test_nein_ist_auch_gut(self):
        z = franzi._vollstaendig(None, JETZT)
        franzi.geschichte_heute(z, JETZT)
        z = franzi.geschichte_antworten(z, JETZT, False)
        self.assertEqual(z["reaktion"]["gesicht"], "froh")
        self.assertFalse(z["geschichte"]["antwort"])


class Rekord(unittest.TestCase):
    def test_rekord_und_trost(self):
        z = franzi._vollstaendig(None, JETZT)
        z["besitz"].append("spiel-memory")
        z = franzi.gespielt(z, JETZT, "spiel-memory", 20)
        self.assertNotIn("reaktion", z, "erster Lauf ist noch kein Rekord-Jubel")
        z = franzi.gespielt(z, JETZT, "spiel-memory", 25)
        self.assertIn("Rekord", z.pop("reaktion")["text"])
        self.assertEqual(z["tagebuch"][-1]["art"], "rekord")
        z = franzi.gespielt(z, JETZT, "spiel-memory", 5)
        self.assertEqual(z.pop("reaktion")["gesicht"], "verliebt")
        z = franzi.gespielt(z, JETZT, "spiel-memory", 20)
        self.assertNotIn("reaktion", z)


if __name__ == "__main__":
    unittest.main()
