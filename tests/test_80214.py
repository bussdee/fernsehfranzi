"""8.0.214: Franzis Laune (von den Eltern vorgegeben) hat Folgen am Fernseher.

müde: Spiele zu · traurig: Spiele erst nach dem Streicheln · gelangweilt: doppelte Sterne für Lernen und Bewegung ·
aufgedreht: Spielrunde höchstens 10 Minuten · krank: Tageszeiten halb so lang · stolz: sofort 10 Minuten Bonus."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi as fm, meintag as meintag_mod  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JETZT = datetime(2026, 12, 14, 15, 0)        # Montag, Nachmittag (keine Sperrzeit)


class Folgen(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80214-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(JETZT)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.hub.franzi_stand(besuch=True)

    def test_muede_spiele_zu_ruhiges_geht(self):
        self.assertTrue(self.hub.starte("spiel-keks")[0])
        self.hub.franzi_laune_setzen("muede", 60)
        ok, grund = self.hub.starte("spiel-keks")
        self.assertFalse(ok)
        self.assertIn("müde", grund)
        self.assertTrue(self.hub.starte("spiel-malen")[0], "Malen ist kein Spiel mit Spielzeit")
        self.hub.franzi_laune_setzen("", 0)
        self.assertTrue(self.hub.starte("spiel-keks")[0])

    def test_traurig_erst_troesten(self):
        self.hub.franzi_laune_setzen("traurig", 60)
        ok, grund = self.hub.starte("spiel-memory")
        self.assertFalse(ok)
        self.assertIn("Tröste", grund)
        self.assertFalse(self.hub.franzi_laune()["getroestet"])
        self.hub.franzi_tun("streicheln")
        self.assertTrue(self.hub.franzi_laune()["getroestet"])
        self.assertTrue(self.hub.starte("spiel-memory")[0])

    def test_krank_halbe_zeit(self):
        voll = self.hub.konto.budget_s(JETZT)
        self.hub.franzi_laune_setzen("krank", 120)
        self.assertEqual(self.hub.konto.budget_s(JETZT), voll // 2)
        self.assertIn("krank", [l["id"] for l in self.hub.franzi_laune()["launen"]])

    def test_kachel_nennt_die_laune_als_grund(self):
        self.hub.franzi_laune_setzen("muede", 60)
        k = next(k for k in self.hub.kacheln() if k["id"] == "spiel-keks")
        self.assertEqual((k["frei"], k["sperre"]), (False, "laune"))

    def test_ohne_franzi_keine_folgen(self):
        self.hub.franzi_laune_setzen("muede", 60)
        self.hub.einstellungen_aendern({"franzi": {"aktiv": False}})
        self.assertTrue(self.hub.starte("spiel-keks")[0])

    def test_stolz_bonus(self):
        vorher, zeit = self.hub.diamanten.stand, self.hub.konto._tag(JETZT)["bonus_min"]
        self.hub.franzi_laune_setzen("stolz", 30)
        self.assertEqual(self.hub.diamanten.stand, vorher + 3)
        self.assertEqual(self.hub.konto._tag(JETZT)["bonus_min"], zeit, "9.0.6: keine Zeit als Belohnung")

    def test_gelangweilt_doppelte_sterne(self):
        self.assertEqual(self.hub.laune_sterne(1, True), 1)
        self.hub.franzi_laune_setzen("gelangweilt", 60)
        self.assertEqual(self.hub.laune_sterne(1, True), 2)
        self.assertEqual(self.hub.laune_sterne(1, False), 1)
        mz = meintag_mod.zustand_fuer(self.hub.meintag_zustand, JETZT.date())
        vorher = int(mz["sterne"])
        self.hub.franzi_erlebnis("pause")
        self.assertEqual(int(self.hub.meintag_zustand["sterne"]), vorher + 2)

    def test_aufgedreht_runde_zehn_minuten(self):
        self.hub.franzi_laune_setzen("aufgedreht", 120)
        self.assertTrue(self.hub.starte("spiel-keks")[0])
        for _ in range(9 * 6):                      # 9 Minuten spielen (Takt 10 s, mit Eingabe)
            self.uhr.weiter(10)
            self.hub.letzte_eingabe = self.hub.monoton()
            self.hub.tick(10)
        self.assertEqual(self.hub.aktuell, "spiel-keks")
        for _ in range(7):
            self.uhr.weiter(10)
            self.hub.letzte_eingabe = self.hub.monoton()
            self.hub.tick(10)
        self.assertIsNone(self.hub.aktuell, "nach 10 Minuten Pause")


class Texte(unittest.TestCase):
    def test_folgen_fuer_die_eltern(self):
        for art in ("muede", "traurig", "gelangweilt", "aufgedreht", "krank", "stolz"):
            self.assertTrue(fm.LAUNE_FOLGEN.get(art), art)
        with open(os.path.join(REPO, "web", "js", "eltern-meintag.js"), encoding="utf-8") as f:
            self.assertIn("Am Fernseher: ", f.read())
        with open(os.path.join(REPO, "web", "js", "startseite.js"), encoding="utf-8") as f:       # v9: Kacheln baut startseite.js
            js = f.read()
        self.assertIn('laune: "🐾"', js)
        self.assertIn("SPERR_SYMBOL[a.sperre]", js, "die Kachel zeigt das Symbol zum Sperrgrund")


if __name__ == "__main__":
    unittest.main()
