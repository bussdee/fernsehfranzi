"""8.0.215: Nacht-Statistik (Lärm-Wache) - stummes Mikro zählt nicht als ruhig, Zeitleiste 21–7 Uhr, Sätze in klaren Worten,
Mikro läuft ohne Ton-Ausgang weiter (nachts ist der Fernseher aus)."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import laerm  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class Auswertung(unittest.TestCase):
    def test_ruhige_nacht_mit_zeitleiste(self):
        d = {}
        t = datetime(2026, 12, 14, 21, 0)
        for i in range(600):                                   # 21–7 Uhr, leise
            d, _ = laerm.minute_melden(d, t + timedelta(minutes=i), 0.02, 0.0)
        e = laerm.uebersicht(d)[0]
        self.assertEqual(e["nacht"], "2026-12-14")
        self.assertEqual(len(e["zeitleiste"]), 60)
        self.assertEqual({x["art"] for x in e["zeitleiste"]}, {"ruhig"})
        self.assertEqual(e["abdeckung"], 100)
        self.assertIn("Ganz ruhige Nacht", e["satz"])
        self.assertIn("10 Std.", e["satz"])

    def test_stoerung_in_der_leiste_und_im_satz(self):
        d = {}
        t = datetime(2026, 12, 14, 23, 0)
        for i in range(6):
            d, _ = laerm.minute_melden(d, t + timedelta(minutes=i), 0.4, 0.9)
        e = laerm.uebersicht(d)[0]
        self.assertEqual(e["stoerungen"], ["23:04"])
        self.assertIn("stoerung", [x["art"] for x in e["zeitleiste"]])
        self.assertIn("Einmal lange laut (um 23:04 Uhr)", e["satz"])
        self.assertIn("unsicher", e["satz"])                    # nur wenige Minuten gemessen

    def test_stumm_und_alte_nullen_sind_nicht_ruhig(self):
        d = {}
        t = datetime(2026, 12, 14, 22, 0)
        for i in range(30):
            d = laerm.minute_stumm(d, t + timedelta(minutes=i))
        d, _ = laerm.minute_melden(d, t + timedelta(minutes=40), 0.0, 0.0)     # bis 8.0.214: Nullen ohne Signal
        e = laerm.uebersicht(d)[0]
        self.assertEqual(e["gemessen"], 0)
        self.assertEqual(e["stumm"], 31)
        self.assertIn("kein Signal", e["satz"])
        self.assertNotIn("ruhig", [x["art"] for x in e["zeitleiste"]])

    def test_nickerchen_am_tag_getrennt(self):
        d, _ = laerm.minute_melden({}, datetime(2026, 12, 14, 14, 0), 0.02, 0.0)
        e = laerm.uebersicht(d)[0]
        self.assertEqual(e["gemessen"], 0)
        self.assertEqual(e["tag_min"], 1)
        self.assertIn("Nickerchen", e["satz"])


class Quelltext(unittest.TestCase):
    def test_mikro_ohne_ausgang_und_stumm_melden(self):
        self.assertIn('sinkId: { type: "none" }', lies("web", "js", "spiele", "mikro.js"))
        n = lies("web", "js", "nachtwache.js")
        self.assertIn("mikroOeffnen({ ohneAusgabe: true })", n)
        self.assertIn("{ stumm: true }", n)
        self.assertIn('d.get("stumm") is True', lies("server", "fernsehfranzi", "web.py"))
        self.assertIn("eh-nacht-band", lies("web", "js", "eltern-meintag.js"))


if __name__ == "__main__":
    unittest.main()
