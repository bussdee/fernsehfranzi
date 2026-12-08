"""8.0.54: Lern-Fortschritt - Sterne je Thema (beste Runde), Wochenbericht (Eltern-Seite, Telegram sonntags), Lesetexte."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import lernstand  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

SONNTAG = datetime(2026, 12, 6, 18, 0)


class Sterne(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8054-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.l = lernstand.Lernstand(os.path.join(self.ordner, "lernstand.json"))

    def test_beste_runde_zaehlt(self):
        self.assertEqual([lernstand.sterne(x) for x in (5, 6, 8, 10)], [0, 1, 2, 3])
        r = self.l.runde("1x1:7", "7er-Reihe", 8, 10, SONNTAG)
        self.assertEqual((r["sterne"], r["beste_sterne"], r["neu_bester"]), (2, 2, True))
        r = self.l.runde("1x1:7", "7er-Reihe", 4, 10, SONNTAG)
        self.assertEqual((r["sterne"], r["beste_sterne"], r["neu_bester"]), (0, 2, False))
        self.assertEqual(lernstand.Lernstand(self.l.pfad).sterne_alle(), {"1x1:7": 2}, "gespeichert")
        for falsch in (("", "x", 1, 10), ("a<b", "x", 1, 10), ("ok", "x", 11, 10), ("ok", "x", 1, 0), ("ok", "x", True, 10)):
            with self.assertRaises(ValueError, msg=falsch):
                self.l.runde(falsch[0], falsch[1], falsch[2], falsch[3], SONNTAG)

    def test_woche(self):
        self.l.runde("gs:2:mathe:Plus", "Plus", 9, 10, SONNTAG - timedelta(days=2))
        self.l.runde("lesen:k2-igel", "Der Igel im Laub", 1, 4, SONNTAG)
        self.l.runde("alt", "Alt", 10, 10, SONNTAG - timedelta(days=10))
        w = self.l.woche(SONNTAG)
        self.assertEqual((w["tage"], w["aufgaben"], w["richtig"]), (2, 14, 10))
        self.assertNotIn("Alt", [t["thema"] for t in w["themen"]])
        self.assertEqual(w["schwierig"], [])                  # 1/4 hat weniger als 5 Aufgaben
        self.assertIn("14 Aufgaben an 2 Tagen", self.l.wochen_text(SONNTAG))


class ImHub(unittest.TestCase):
    def test_bericht_sonntags(self):
        ordner = tempfile.mkdtemp(prefix="ff-8054h-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(SONNTAG))
        hub.lernstand.runde("en:farben", "Farben auf Englisch", 10, 10, SONNTAG)
        self.assertIn("📚 Lernwoche", hub.telegram.bericht_text())
        self.assertEqual(hub.eltern_daten()["lernwoche"]["aufgaben"], 10)
        hub.uhr.jetzt = SONNTAG - timedelta(days=1)
        self.assertNotIn("Lernwoche", hub.telegram.bericht_text(), "nur sonntags")


class Lesetexte(unittest.TestCase):
    def test_texte_gueltig(self):
        js = ("import { LESETEXTE } from './lesetexte.js';"
              "for (const k of [1,2,3,4]) { if (!LESETEXTE[k] || LESETEXTE[k].length < 2) throw new Error('Klasse ' + k);"
              " for (const t of LESETEXTE[k]) for (const [f, r, falsch] of t.fragen) { if (!f || !r || falsch.length !== 3 || falsch.includes(r)) throw new Error(t.id); } }"
              "console.log('ok')")
        r = subprocess.run(["node", "--input-type=module", "-e", js], cwd=os.path.join(REPO, "web", "js", "spiele"), capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "ok", r.stderr)


if __name__ == "__main__":
    unittest.main()
