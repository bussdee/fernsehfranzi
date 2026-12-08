"""8.0.111 (Block 7 B): Freundschaft, Sammelalbum, Feste/Advent, Wochen-Bitte."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi as fr  # noqa: E402


class Ziele(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026, 12, 7, 15, 0)
        self.einst = fr.einstellungen({})
        self.z = fr._vollstaendig(fr.neu(self.t - timedelta(days=20)), self.t)
        self.z["letzter_besuch"] = (self.t - timedelta(hours=1)).isoformat()
        self.z["stand"] = self.t.isoformat()

    def test_freundschaft_aus_naehe_und_tagen(self):
        self.z["naehe"] = 10
        self.assertEqual(fr.freundschaft(self.z, self.t)["name"], "Kennenlernen")
        self.z["naehe"] = 60
        self.assertEqual(fr.freundschaft(self.z, self.t)["name"], "Beste Freunde")
        self.z["naehe"] = 95                                 # erst 20 Tage: Seelenverwandte braucht 35
        f = fr.freundschaft(self.z, self.t)
        self.assertEqual(f["name"], "Beste Freunde")
        self.assertEqual(f["naechste"]["fehlt_tage"], 15)

    def test_aufstieg_und_mitbringsel(self):
        self.z["naehe"] = 60
        satz = fr.wochen_besuch(self.z, self.t)
        self.assertIn("allerbeste", satz)
        satz = fr.wochen_besuch(self.z, self.t + timedelta(hours=1))
        self.assertIn("gefunden", satz)
        self.assertEqual(fr.album_info(self.z)["verschieden"], 1)
        self.assertIsNone(fr.wochen_besuch(self.z, self.t + timedelta(hours=2)))      # erst nach 3 Tagen wieder

    def test_advent_einmal_am_tag(self):
        z = fr.advent_oeffnen(self.z, self.t)
        self.assertIn("Türchen 7 ist offen", z["reaktion"]["text"])
        z = fr.advent_oeffnen(z, self.t + timedelta(hours=1))
        self.assertIn("schon offen", z["reaktion"]["text"])
        self.assertEqual(len(z["album"]), 1)
        with self.assertRaises(ValueError):
            fr.advent_oeffnen(z, datetime(2027, 1, 5, 12))

    def test_feste(self):
        self.assertEqual(fr.fest(datetime(2026, 12, 7))["id"], "advent")
        self.assertEqual(fr.fest(datetime(2026, 12, 24))["id"], "weihnachten")
        self.assertEqual(fr.fest(datetime(2026, 4, 5))["id"], "ostern")
        self.assertEqual(fr.fest(datetime(2026, 10, 31))["id"], "halloween")
        self.assertIsNone(fr.fest(datetime(2026, 7, 10)))

    def test_wochen_bitte_mit_ueberraschung(self):
        for bid, _, _, noetig in fr.BITTEN:
            z = fr._vollstaendig(fr.neu(self.t - timedelta(days=20)), self.t)
            fr.bitte_info(z, self.t)
            z["bitte"]["id"] = bid
            for i in range(noetig):                          # je Zählung ein neuer Tag derselben Woche (Mo 7.12. - So 13.12.)
                fr.zaehlen(z, self.t + timedelta(days=min(i, 6), minutes=i), bid)
            if bid in ("trick", "zaehne", "besuch") and noetig > 7:
                continue
            self.assertTrue(fr.bitte_info(z, self.t)["fertig"], bid)
            self.assertTrue(any(f["id"] in fr.BITTE_BELOHNUNG for f in fr.album_info(z)["funde"]), bid)

    def test_tagesbitten_zaehlen_je_tag_einmal(self):
        fr.bitte_info(self.z, self.t)
        self.z["bitte"]["id"] = "besuch"
        fr.zaehlen(self.z, self.t, "besuch")
        fr.zaehlen(self.z, self.t + timedelta(hours=2), "besuch")
        self.assertEqual(fr.bitte_info(self.z, self.t)["stand"], 1)

    def test_tv(self):
        d = fr.fuer_tv(self.einst, self.z, self.t, 0)
        for k in ("freundschaft", "album", "fest", "bitte", "advent_offen"):
            self.assertIn(k, d)
        self.assertTrue(d["advent_offen"])


if __name__ == "__main__":
    unittest.main()
