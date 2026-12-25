"""8.0.65: Franzis Tagesaufgaben, Serie, Schatztruhe der Woche, frühere Erinnerung, Lern-Sticker."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import meintag, motivation  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MONTAG = datetime(2026, 11, 30, 15, 0)
EIN = {"aktiv": True, "ziel": 10, "belohnung_sterne": 6, "belohnung_geschenk": False, "belohnung_text": "", "serie_tage": 0, "serie_sterne": 3}


def ctx(**k):
    c = {"lernrunden": 0, "lesen": 0, "liste": None, "ranzen": None, "franzi": None, "runden_gesamt": 0, "lesen_gesamt": 0,
         "lerntage_folge": 0, "themen_stern": 0, "themen_drei": 0}
    c.update(k)
    return c


class Logik(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8065-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.m = motivation.Motivation(os.path.join(self.ordner, "motivation.json"))

    def test_aus_macht_nichts(self):
        self.assertEqual(self.m.takt(dict(EIN, aktiv=False), ctx(lernrunden=3), MONTAG), [])

    def test_aufgaben_serie_truhe(self):
        e = self.m.takt(EIN, ctx(ranzen=False, liste=False), MONTAG)
        self.assertEqual(self.m.z["aufgaben"][0], "lernen")
        self.assertEqual(len(self.m.z["aufgaben"]), 3)
        e = self.m.takt(EIN, ctx(lernrunden=2, lesen=1, ranzen=True, liste=True, runden_gesamt=1), MONTAG.replace(hour=16))
        arten = [x[0] for x in e]
        self.assertIn("erledigt", arten)
        self.assertIn(("alle", 1, 0), e)
        self.assertIn(("sticker", "lern-1", 0), e)
        if "ranzen" in self.m.z["aufgaben"]:
            self.assertIn(("erledigt", "ranzen", 2), e, "vor 18 Uhr: Extra-Stern")
        # Truhe: Punkte über das Ziel, am Sonntag ab 9 Uhr offen
        e = self.m.takt(EIN, ctx(lernrunden=5, ranzen=True, liste=True), MONTAG.replace(hour=17))
        self.assertTrue(self.m.z["woche"]["bereit"])
        sonntag = MONTAG + timedelta(days=6)
        e = self.m.takt(EIN, ctx(), sonntag.replace(hour=8))
        self.assertNotIn("truhe_offen", [x[0] for x in e])
        e = self.m.takt(EIN, ctx(), sonntag.replace(hour=10))
        self.assertIn(("truhe_offen", 6, 0), e)
        self.assertEqual(self.m.takt(EIN, ctx(), sonntag.replace(hour=11)).count(("truhe_offen", 6, 0)), 0, "nur einmal")

    def test_serie_bricht_ab(self):
        self.m.takt(EIN, ctx(lernrunden=2, lesen=1, ranzen=True, liste=True), MONTAG)
        if len(self.m.z["erledigt"]) == len(self.m.z["aufgaben"]):
            self.assertEqual(self.m.z["serie"], 1)
        self.m.takt(EIN, ctx(), MONTAG + timedelta(days=3))
        self.assertEqual(self.m.z["serie"], 0)

    def test_ein_freier_tag_in_der_woche(self):
        """9.0.6: Fehlt ein Tag, bleibt die Serie stehen - einmal je Woche."""
        voll = ctx(lernrunden=2, lesen=1, ranzen=True, liste=True, franzi=True)
        tag = lambda n: MONTAG + timedelta(days=n)                    # noqa: E731
        self.m.takt(EIN, voll, tag(0))
        self.assertEqual(self.m.z["serie"], 1)
        self.assertTrue(self.m.fuer_tv(EIN, tag(0))["joker"])
        self.m.takt(EIN, voll, tag(2))                                # Dienstag fehlt
        self.assertEqual(self.m.z["serie"], 2)
        self.assertFalse(self.m.fuer_tv(EIN, tag(2))["joker"])
        self.m.takt(EIN, voll, tag(4))                                # Donnerstag auch: von vorn
        self.assertEqual(self.m.z["serie"], 1)

    def test_erinnerung_einmal(self):
        e = self.m.takt(EIN, ctx(), MONTAG.replace(hour=16, minute=5))
        self.assertIn(("erinnern", "lernen", 0), e)
        e = self.m.takt(EIN, ctx(), MONTAG.replace(hour=16, minute=6))
        self.assertNotIn(("erinnern", "lernen", 0), e)

    def test_pruefen(self):
        for falsch in ({"ziel": 2}, {"belohnung_sterne": -1}, {"aktiv": "ja"}, {"x": 1}):
            with self.assertRaises(ValueError):
                motivation.pruefe(falsch)


class ImHub(unittest.TestCase):
    def test_sterne_und_tv(self):
        ordner = tempfile.mkdtemp(prefix="ff-8065h-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MONTAG))
        hub.einstellungen_aendern({"motivation": EIN})
        self.assertIn("spiel-aufgaben", [k["id"] for k in hub.kacheln()])
        hub.lernstand.runde("1x1:7", "7er-Reihe", 8, 10, MONTAG)
        hub.motivation_takt(MONTAG)
        self.assertGreaterEqual(meintag.zustand_fuer(hub.meintag_zustand, MONTAG.date())["sterne"], 1)
        tv = hub.motivation_fuer_tv()
        self.assertEqual(tv["aufgaben"][0]["id"], "lernen")
        self.assertTrue(tv["aufgaben"][0]["erledigt"])
        self.assertTrue(any(s["id"] == "lern-1" and s["hat"] for s in tv["sticker"]))
        k = next(x for x in hub.kacheln() if x["id"] == "spiel-aufgaben")
        self.assertIn("geschafft", k["zusatz"])


if __name__ == "__main__":
    unittest.main()
