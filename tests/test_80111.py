"""8.0.111: Tricks - einmal am Tag üben, nach genug Tagen gelernt, Franzi zeigt Gelerntes von selbst."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi as fr  # noqa: E402


class Tricks(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026, 12, 7, 15, 0)
        self.z = fr._vollstaendig(fr.neu(self.t), self.t)

    def test_einmal_am_tag(self):
        z = fr.trick_geuebt(self.z, self.t, True)
        self.assertEqual(z["tricks"]["uebung"], 1)
        z = fr.trick_geuebt(z, self.t + timedelta(hours=1), True)
        self.assertEqual(z["tricks"]["uebung"], 1)
        self.assertIn("morgen", z["reaktion"]["text"])

    def test_lernen_nach_genug_tagen(self):
        z = self.z
        for tag in range(fr.TRICKS[0][3]):
            z = fr.trick_geuebt(z, self.t + timedelta(days=tag), True)
        self.assertEqual(z["tricks"]["gelernt"], ["winken"])
        self.assertEqual(z["tricks"]["uebung"], 0)
        info = fr.tricks_info(z, self.t)
        self.assertEqual(info["zeigen"], "winken")
        self.assertEqual(info["naechster"]["id"], fr.TRICKS[1][0])
        self.assertTrue(any(e["art"] == "trick" for e in z["tagebuch"]))

    def test_nicht_geschafft_zaehlt_nicht(self):
        z = fr.trick_geuebt(self.z, self.t, False)
        self.assertEqual(z["tricks"]["uebung"], 0)

    def test_tv(self):
        d = fr.fuer_tv(fr.einstellungen({}), self.z, self.t, 0)
        self.assertIsNone(d["tricks"]["zeigen"])
        self.assertEqual(d["tricks"]["naechster"]["id"], "winken")


if __name__ == "__main__":
    unittest.main()
