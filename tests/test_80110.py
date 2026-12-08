"""8.0.110: harmlose Wehwehchen (Schnupfen, Bauchweh) und Doktor spielen."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi as fr  # noqa: E402


class Wehwehchen(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026, 12, 7, 15, 0)
        self.einst = fr.einstellungen({})
        self.z = fr._vollstaendig(fr.neu(self.t - timedelta(days=10)), self.t)
        self.z["letzter_besuch"] = (self.t - timedelta(hours=1)).isoformat()
        self.z["stand"] = self.t.isoformat()

    def test_schnupfen_wenn_lange_ungepflegt(self):
        self.z["werte"].update(sauber=5, energie=20)
        z, satz = fr.besuch(self.einst, self.z, self.t)
        self.assertEqual(fr.krank(z, self.t), "schnupfen")
        self.assertEqual(fr.stimmung(z, self.t), "krank")
        self.assertIn("Schnupfen", satz)
        d = fr.fuer_tv(self.einst, z, self.t, 0)
        self.assertEqual(d["krank"], "schnupfen")

    def test_nicht_zu_oft(self):
        self.assertTrue(fr.krank_werden(self.z, self.t, "schnupfen"))
        self.z.pop("krank")
        self.assertFalse(fr.krank_werden(self.z, self.t + timedelta(days=3), "bauchweh"))
        self.assertTrue(fr.krank_werden(self.z, self.t + timedelta(days=8), "bauchweh"))

    def test_von_selbst_vorbei(self):
        fr.krank_werden(self.z, self.t, "schnupfen")
        self.assertIsNone(fr.krank(self.z, self.t + timedelta(hours=25)))

    def test_bauchweh_von_suessem(self):
        z = fr.gefuettert(self.einst, self.z, self.t, gesund=1, ungesund=5)
        self.assertEqual(fr.krank(z, self.t), "bauchweh")

    def test_doktor_macht_gesund(self):
        fr.krank_werden(self.z, self.t, "bauchweh")
        z = fr.doktor(self.z, self.t, True)
        self.assertIsNone(fr.krank(z, self.t))
        self.assertIn("Ärztin", z["reaktion"]["text"])

    def test_js(self):
        s = open(os.path.join(REPO, "web", "js", "spiele", "franzi.js"), encoding="utf-8").read()
        self.assertIn('id: "doktor"', s)
        self.assertIn("doktorSpielen(", s)


if __name__ == "__main__":
    unittest.main()
