"""8.0.229: eingebaute Kinderlieder in „Meine Songs“ - immer da, nach den Songs der Eltern, Töne stimmen, die Eltern-Liste
bleibt davon unberührt (nicht änderbar, nicht löschbar)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
from fernsehfranzi import bass_linien  # noqa: E402
from datetime import datetime  # noqa: E402


class Kinderlieder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_immer_da_und_nach_den_eigenen(self):
        tv = bass_linien.fuer_tv(self.tmp.name)
        self.assertEqual([x["titel"] for x in tv][:4], ["Alle meine Entchen", "Hänschen klein", "Morgen kommt der Weihnachtsmann", "Bruder Jakob"])
        self.assertTrue(all(x["eingebaut"] for x in tv))
        bass_linien.speichern(self.tmp.name, {"titel": "Unser Lied", "tempo": 80, "schritte": [["E", 0], None, ["A", 0]]}, datetime(2026, 12, 14))
        tv = bass_linien.fuer_tv(self.tmp.name)
        self.assertEqual(tv[0]["titel"], "Unser Lied")
        self.assertFalse(tv[0]["eingebaut"])
        self.assertEqual(len(tv), 1 + len(bass_linien.LIEDER))
        self.assertEqual([x["titel"] for x in bass_linien.lade(self.tmp.name)], ["Unser Lied"])   # Eltern sehen nur ihre
        with self.assertRaises(ValueError):
            bass_linien.loeschen(self.tmp.name, "k1")

    def test_toene(self):
        lied = {x["id"]: x for x in bass_linien.fuer_tv(self.tmp.name)}
        entchen = [t for t in lied["k1"]["toene"] if t != "-"]
        self.assertEqual(entchen[:6], ["C", "D", "E", "F", "G", "G"])
        self.assertEqual(entchen[-1], "C")
        self.assertEqual(lied["k1"]["griffe"]["C"], ["A", 3])
        self.assertEqual(lied["k4"]["teilung"], 2)
        self.assertEqual(lied["k4"]["griffe"]["G"], ["G", 0])
        self.assertIn(["E", 3], lied["k4"]["schritte"])                    # tiefes G im Schluss von „Bruder Jakob“


if __name__ == "__main__":
    unittest.main()
