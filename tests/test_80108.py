"""8.0.108: Franzi zeigt Bedürfnisse (Zeichen) und schläft sichtbar - nachts, nach dem Schlafenlegen, nicht nach dem Wecken."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi as fr  # noqa: E402


def zustand(jetzt, **werte):
    z = fr._vollstaendig(fr.neu(jetzt), jetzt)
    z["werte"].update(werte)
    return z


class Zeichen(unittest.TestCase):
    def test_beduerfnisse_sichtbar(self):
        t = datetime(2026, 12, 7, 15, 0)
        z = zustand(t, hunger=20, sauber=10, energie=20, ruhe=10, glueck=50)
        self.assertEqual(fr.zeichen(z, t), ["hunger", "schmutz", "muede", "unruhig"])

    def test_herzen_nur_wenn_sonst_alles_gut(self):
        t = datetime(2026, 12, 7, 15, 0)
        self.assertEqual(fr.zeichen(zustand(t, hunger=90, sauber=90, energie=90, ruhe=90, glueck=95), t), ["herzen"])
        self.assertNotIn("herzen", fr.zeichen(zustand(t, hunger=10, glueck=95), t))


class Schlafen(unittest.TestCase):
    def test_nachts_schlaeft_sie(self):
        nacht = datetime(2026, 12, 7, 23, 0)
        z = zustand(nacht)
        self.assertTrue(fr.schlaeft(z, nacht))
        d = fr.fuer_tv(fr.einstellungen({}), z, nacht, 0)
        self.assertTrue(d["schlaeft"])
        self.assertEqual(d["zeichen"], [])
        self.assertIn("💤", d["satz"])

    def test_geweckt_dann_wach(self):
        nacht = datetime(2026, 12, 7, 23, 0)
        z = zustand(nacht)
        z["grummelig_bis"] = (nacht + timedelta(minutes=10)).isoformat()
        self.assertFalse(fr.schlaeft(z, nacht))

    def test_mittagsschlaf_nach_schlafen_legen(self):
        t = datetime(2026, 12, 7, 14, 0)
        z = zustand(t)
        self.assertFalse(fr.schlaeft(z, t))
        z["schlaeft_seit"] = (t - timedelta(minutes=5)).isoformat()
        self.assertTrue(fr.schlaeft(z, t))
        self.assertFalse(fr.schlaeft(z, t + timedelta(minutes=30)))

    def test_js_zeichnet(self):
        s = open(os.path.join(REPO, "web", "js", "spiele", "franzi.js"), encoding="utf-8").read()
        self.assertIn('"data-schlaf"', s)
        self.assertIn("zeichenKnoten(", s)


if __name__ == "__main__":
    unittest.main()
