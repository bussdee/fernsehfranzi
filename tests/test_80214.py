"""8.0.214: Franzis Laune (von den Eltern vorgegeben) hat Folgen am Fernseher.

müde: Spiele zu · traurig: Spiele erst nach dem Streicheln · gelangweilt: doppelte Sterne für Lernen und Bewegung ·
aufgedreht: Spielrunde höchstens 10 Minuten · krank: Tageszeiten halb so lang · stolz: sofort 10 Minuten Bonus."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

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

    def test_jede_laune_zu_jeder_zeit_ohne_fehler(self):
        """26.12.2026: Bei der Laune „krank“ kam statt Franzis Zimmer „Interner Fehler“."""
        for art, _, _ in fm.LAUNEN:
            self.hub.franzi_laune_setzen(art, 24 * 60)
            for minuten in range(0, 23 * 60, 7):
                self.uhr.jetzt = JETZT + timedelta(minutes=minuten)
                with self.subTest(art=art, minuten=minuten):
                    self.assertTrue(self.hub.franzi_stand(besuch=minuten % 2 == 0)["satz"])
            self.uhr.jetzt = JETZT

    def test_krank_doktor_hilft_die_laune_bleibt(self):
        self.hub.franzi_laune_setzen("krank", 120)
        d = self.hub.franzi_stand(besuch=True)
        self.assertEqual((d["stimmung"], d["krank"]), ("krank", "schnupfen"))
        self.assertIn("Doktor", d["satz"])
        for was in ("fuettern", "streicheln", "waschen"):
            self.hub.franzi_tun(was)
        self.hub.franzi_zustand = fm.doktor(self.hub.franzi_zustand, self.uhr())
        d = self.hub.franzi_stand()
        self.assertEqual((d["stimmung"], d["krank"]), ("krank", None))
        self.assertEqual(self.hub.franzi_laune()["art"], "krank", "halbe Zeit gilt weiter, das entscheiden die Eltern")
        self.uhr.jetzt += timedelta(minutes=121)
        self.assertNotEqual(self.hub.franzi_stand()["stimmung"], "krank")

    def test_trost_hilft_auch_wenn_alles_voll_ist(self):
        """9.0.10: Ging es Franzi rundum gut oder wollte sie kurz Ruhe, zählte das Streicheln nicht - die Spiele blieben zu."""
        for lage in ({"werte": 100.0}, {"genervt": True}):
            with self.subTest(lage=lage):
                self.hub.franzi_laune_setzen("", 0)
                self.hub.franzi_laune_setzen("traurig", 60)
                z = self.hub.franzi_zustand
                if lage.get("werte"):
                    z["werte"] = {k: 100.0 for k in z["werte"]}
                else:
                    z["genervt_bis"] = (JETZT + timedelta(minutes=3)).isoformat()
                self.hub.franzi_tun("streicheln")
                self.assertTrue(self.hub.starte("spiel-memory")[0])
                d = self.hub.franzi_stand()
                self.assertEqual((d["stimmung"], d["laune"]), ("anhaenglich", "anhaenglich"), "getröstet schaut sie nicht mehr traurig")

    def test_traurig_sperrt_nur_wenn_trost_moeglich_ist(self):
        self.hub.franzi_laune_setzen("traurig", 60)
        self.hub.franzi_zustand["abenteuer"] = {"ort": "ans Meer", "seit": JETZT.isoformat(), "postkarte": None}
        self.assertTrue(self.hub.starte("spiel-memory")[0], "Franzi ist verreist, niemand kann sie trösten")

    def test_krank_und_traurig_keine_schule(self):
        self.uhr.jetzt = datetime(2026, 12, 14, 10, 0)
        for art in ("krank", "traurig"):
            self.hub.franzi_laune_setzen(art, 60)
            self.assertTrue(self.hub.franzi_welt._bleibt_daheim(self.hub.franzi_zustand, self.uhr()))

    def test_kind_erfaehrt_die_laune_einmal(self):
        texte = []
        self.hub.postfaecher.zustellen = lambda text, *a, **k: texte.append(text)
        self.hub.franzi_laune_setzen("krank", 60)
        self.hub.franzi_laune_setzen("krank", 120)
        self.assertEqual(texte, [fm.LAUNE_KIND["krank"]])
        self.hub.franzi_laune_setzen("froehlich", 60)
        self.assertEqual(len(texte), 1)

    def test_stolz_gibt_diamanten_nur_einmal(self):
        self.hub.franzi_laune_setzen("stolz", 60)
        stand = self.hub.diamanten.verdient
        self.uhr.jetzt += timedelta(minutes=3)
        self.hub.franzi_laune_setzen("stolz", 60)
        self.assertEqual(self.hub.diamanten.verdient, stand, "nochmal antippen verlängert nur")

    def test_aufgedreht_zaehlt_erst_ab_der_laune(self):
        self.hub._runde = {"app": "spiel-keks", "s": 1500, "gewarnt": False}
        self.hub.franzi_laune_setzen("aufgedreht", 60)
        self.assertEqual(self.hub._runde["s"], 0)

    def test_mit_laune_kein_ereignis_satz(self):
        self.hub.franzi_laune_setzen("bockig", 60)
        self.uhr.jetzt += timedelta(hours=0, minutes=10)
        satz = self.hub.franzi_stand(besuch=True)["satz"]
        self.assertIn(satz, (fm.SAETZE["bockig"],) + fm.MEHR_SAETZE["bockig"])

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
            self.assertIn("text: x.folge", f.read(), "die Wirkung steht auf dem Knopf der Laune")
        for art, _, _ in fm.LAUNEN:
            self.assertTrue(fm.LAUNE_FOLGEN.get(art), art)
        with open(os.path.join(REPO, "web", "js", "startseite.js"), encoding="utf-8") as f:       # v9: Kacheln baut startseite.js
            js = f.read()
        self.assertIn('laune: "🐾"', js)
        self.assertIn("SPERR_SYMBOL[a.sperre]", js, "die Kachel zeigt das Symbol zum Sperrgrund")


if __name__ == "__main__":
    unittest.main()
