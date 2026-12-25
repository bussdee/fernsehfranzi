"""8.0.151: „Franzi hüpft“ - Highscore je Level (Zeit + gesammelte Sachen, Name vom Kind) und Controller-Steuerung.

Historie: entstanden mit 8.0.151.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class Highscores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_eintragen_sortieren_top10(self):
        h = self.hub
        r = h.huepfen_highscore_eintragen("eingebaut-0", "  Mia  ", 300, 40, 12, 1)
        self.assertEqual(r["platz"], 1)
        self.assertEqual(r["liste"][0]["name"], "Mia")
        self.assertEqual(r["liste"][0]["datum"], MITTWOCH.strftime("%Y-%m-%d"))
        self.assertEqual(h.huepfen_highscore_eintragen("eingebaut-0", "Ben", 500, 60)["platz"], 1)
        self.assertEqual(h.huepfen_highscore_eintragen("eingebaut-0", "Oma", 300, 30)["platz"], 2)   # gleich viel, schneller
        for i in range(10):
            h.huepfen_highscore_eintragen("eingebaut-0", "X%d" % i, 1000 + i, 50)
        liste = h.huepfen_highscores()["eingebaut-0"]
        self.assertEqual(len(liste), 10)
        self.assertEqual(liste[0]["punkte"], 1009)
        self.assertEqual(h.huepfen_highscore_eintragen("eingebaut-0", "Zu", 1, 99)["platz"], 0)      # nicht mehr drin
        self.assertEqual(h.huepfen_highscores().get("eingebaut-1"), None)                          # je Level getrennt

    def test_pruefungen(self):
        h = self.hub
        for level, name, punkte in (("../x", "Mia", 1), ("eingebaut-0", "   ", 1), ("eingebaut-0", "Mia", "viel"),
                                    ("eingebaut-0", "Mia", True), ("eingebaut-0", "Mia", float("nan"))):
            with self.assertRaises(ValueError):
                h.huepfen_highscore_eintragen(level, name, punkte, 10)
        r = h.huepfen_highscore_eintragen("01-mein-level.json", "Ein sehr sehr langer Name", 10 ** 9, -5)
        e = r["liste"][0]
        self.assertEqual((len(e["name"]), e["punkte"], e["zeit"]), (16, 1_000_000, 0))

    def test_loeschen(self):
        h = self.hub
        h.huepfen_highscore_eintragen("eingebaut-0", "Mia", 3, 1)
        h.huepfen_highscore_eintragen("eingebaut-1", "Mia", 3, 1)
        h.huepfen_highscores_loeschen("eingebaut-0")
        self.assertEqual(list(h.huepfen_highscores()), ["eingebaut-1"])
        h.huepfen_highscores_loeschen()
        self.assertEqual(h.huepfen_highscores(), {})

    def test_routen(self):
        web = lies("server", "fernsehfranzi", "web.py")
        for r in ('"/api/huepfen/highscores"', '"/api/huepfen/highscore"', '"/api/eltern/huepfen-highscores-loeschen"'):
            self.assertIn(r, web)


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class Rechnung(unittest.TestCase):
    def rechne(self, **werte):
        """punkteRechnen aus huepfen-highscore.js (Modul braucht document - nur die reine Funktion herausnehmen)."""
        quelle = lies("web", "js", "spiele", "huepfen-highscore.js")
        teil = quelle[quelle.index("export function punkteRechnen"):quelle.index("export const zeitText")]
        tmp = tempfile.mkdtemp(prefix="ff-hs-")
        try:
            pfad = os.path.join(tmp, "r.mjs")
            with open(pfad, "w", encoding="utf-8") as f:
                f.write(teil)
            skript = "import('file://%s').then(m => console.log(JSON.stringify(m.punkteRechnen(%s))))" % (pfad, json.dumps(werte))
            return json.loads(subprocess.run(["node", "-e", skript], capture_output=True, text=True, timeout=30, check=True).stdout)
        finally:
            shutil.rmtree(tmp, True)

    def test_zeit_und_sachen(self):
        r = self.rechne(sterne=7, extras=1, sek=7.5, laenge=40)
        self.assertEqual((r["richtzeit"], r["sternPunkte"], r["extraPunkte"], r["bonus"], r["punkte"]), (36, 70, 25, 280, 375))
        langsam = self.rechne(sterne=7, extras=1, sek=500, laenge=40)
        self.assertEqual((langsam["bonus"], langsam["punkte"]), (0, 95))       # zu langsam: nur die Sachen zählen


class Steuerung(unittest.TestCase):
    def test_controller_laeuft_nur_solange_gedrueckt(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('t === "F16"', js)
        self.assertIn('t === "F15"', js)
        self.assertIn("pad.zeit > 650", js)                        # Loslassen verpasst → stehen
        start = lies("web", "js", "start.js")
        self.assertIn("/^F1[5-9]$/.test(event.code)", start)

    def test_highscore_im_spiel(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn("highscoreAblauf(", js)
        self.assertIn("if (ende) return ende.taste(t);", js)
        self.assertIn("zeitText(z.takt / 30)", js)


if __name__ == "__main__":
    unittest.main()
