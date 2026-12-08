"""8.0.131: Handyspiele - Ergebnis geht nach 12 s von selbst zur Auswahl, Handy verbindet nach der Bildschirm-Sperre neu,
neue Optik je Spiel."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import raum  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class Ergebnis(unittest.TestCase):
    def setUp(self):
        self.t = [100.0]
        self.r = raum.Raum(monoton=lambda: self.t[0])
        self.r.beitreten("Ada")

    def test_ergebnis_dann_auswahl(self):
        r = self.r
        r.starte("quiz")
        r.beenden()
        self.assertTrue(r.letztes)
        self.assertEqual(r.tv_zustand()["ergebnis"]["rest"], raum.ERGEBNIS_S)
        self.t[0] += 5
        r.tick()
        self.assertTrue(r.letztes)
        self.assertEqual(r.tv_zustand()["ergebnis"]["rest"], raum.ERGEBNIS_S - 5)
        handy = next(s["id"] for s in r.handys())
        self.assertEqual(r.zustand_fuer(handy)["ansicht"], "ergebnis")
        self.t[0] += raum.ERGEBNIS_S
        r.tick()
        self.assertIsNone(r.letztes)
        self.assertNotIn("ergebnis", r.tv_zustand())
        self.assertEqual(r.zustand_fuer(handy)["ansicht"], "warten")

    def test_spiel_kennung_fuer_handy(self):
        r = self.r
        r.starte("quiz")
        handy = next(s["id"] for s in r.handys())
        self.assertEqual(r.zustand_fuer(handy)["spiel_id"], "quiz")


class Handy(unittest.TestCase):
    def test_wiederverbinden(self):
        js = lies("web", "js", "mitspielen.js")
        for teil in ("visibilitychange", "localStorage", "wakeLock", "dataset.verbindung", "dataset.spiel"):
            self.assertIn(teil, js)

    def test_optik(self):
        css = lies("web", "css", "mitspielen.css")
        self.assertIn('body[data-spiel="buzzer"]', css)
        self.assertIn("#punkt", css)
        self.assertIn('id="punkt"', lies("web", "mitspielen.html"))


if __name__ == "__main__":
    unittest.main()
