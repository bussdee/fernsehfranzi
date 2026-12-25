"""v9: Tagesplan, Wochenziel, Serie ohne Druck, Fortschritt je Song und der Anschluss an das Diamanten-Konto."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import daten, ueben  # noqa: E402
from test_81_musikstudio import studio_hub  # noqa: E402

HEUTE = date(2026, 12, 23)                                    # ein Mittwoch


class Serie(unittest.TestCase):
    def tage(self, *wochen):
        """wochen[0] = diese Woche: Zahl der Übungstage ab Montag."""
        montag = HEUTE - timedelta(days=2)
        return {(montag - timedelta(days=7 * w) + timedelta(days=i)).isoformat(): 600 for w, n in enumerate(wochen) for i in range(n)}

    def test_eine_pause_bricht_nichts(self):
        for wochen, soll in (((0,), 0), ((3,), 1), ((0, 3, 3), 2), ((1, 0, 3, 3), 2), ((3, 0, 3, 0, 3), 3), ((0, 0, 0, 3, 3), 0), ((3, 0, 0, 3), 1)):
            self.assertEqual(ueben.serie(self.tage(*wochen), 3, HEUTE), soll, wochen)

    def test_kurze_tage_zaehlen_nicht(self):
        self.assertEqual(ueben.serie({(HEUTE - timedelta(days=i)).isoformat(): 299 for i in range(3)}, 1, HEUTE), 0)


class AmHub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9-ueben-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, _ = studio_hub(self.ordner)
        self.ts = self.hub.tonstudio
        self.konto = []
        self.stufe = "kind"
        self.ts._stufe = lambda: self.stufe
        self.hub.diamanten_geben = lambda *a: self.konto.append(a) or True

    def alles(self):
        return [self.ts.geuebt({"was": s["was"], "sekunden": s["soll"]}) for s in self.ts.ueben()["heute"]["schritte"]]

    def test_plan_bleibt_den_tag_ueber(self):
        u = self.ts.ueben()
        self.assertEqual([s["was"] for s in u["heute"]["schritte"]], ["stimmen", "aufwaermen", "neues", "song"])
        self.assertEqual(sum(s["soll"] for s in u["heute"]["schritte"]), 600, "zehn Minuten")
        self.assertTrue(u["heute"]["schritte"][3]["song"])
        self.ts.geuebt({"was": "song", "sekunden": 5, "song": "k1", "titel": "Hänschen klein", "stufe": "leicht", "sterne": 3})
        self.assertEqual([s["titel"] for s in self.ts.ueben()["heute"]["schritte"]], [s["titel"] for s in u["heute"]["schritte"]])

    def test_plan_geschafft_gibt_einmal_einen_diamanten(self):
        antworten = self.alles()
        self.assertEqual([a["plan_geschafft"] for a in antworten], [False, False, False, True])
        self.assertEqual(self.konto, [(1, "Übungsplan geschafft", "musik", "uebungsplan:2026-12-22")])
        self.alles()
        self.assertEqual(len(self.konto), 1)
        u = self.ts.ueben()
        self.assertEqual((u["tage_geuebt"], u["heute"]["geschafft"]), (1, True))

    def test_jugend_und_erwachsene_ohne_diamanten(self):
        for self.stufe in ("jugend", "erwachsen"):
            os.remove(os.path.join(self.ordner, "uebung.json")) if os.path.exists(os.path.join(self.ordner, "uebung.json")) else None
            self.assertFalse(self.alles()[-1]["diamant"])
            self.assertFalse(self.ts.ueben()["belohnung"])
        self.assertEqual(self.konto, [])

    def test_ohne_konto_und_bei_fehler_laeuft_es_weiter(self):
        self.hub.diamanten_geben = mock.Mock(side_effect=OSError("voll"))
        self.assertEqual((self.alles()[-1]["plan_geschafft"], self.alles()[-1]["diamant"]), (True, False))
        with mock.patch.object(self.ts, "hub", mock.Mock(spec=["profile"], wraps=None)), mock.patch.object(self.ts, "_stufe", return_value="kind"):
            self.assertFalse(self.ts._mit_belohnung())                      # ein Hub ohne Konto

    def test_fortschritt_je_song(self):
        for sterne in (2, 1):
            self.ts.geuebt({"was": "song", "sekunden": 90, "song": "k1", "titel": "Hänschen", "stufe": "leicht", "sterne": sterne})
        s = self.ts.ueben()["songs"][0]
        self.assertEqual((s["titel"], s["mal"], s["minuten"], s["sterne"]), ("Hänschen", 2, 3, {"leicht": 2}))
        self.ts.ueben_bestwerte({"songs": [{"song": "k1", "stufe": "leicht", "sterne": 1}, {"song": "k1", "stufe": "profi", "sterne": 3}]})
        self.assertEqual(self.ts.ueben()["songs"][0]["sterne"], {"leicht": 2, "profi": 3}, "übernommen, nie schlechter")

    def test_alte_uebungstage_zaehlen_mit(self):
        self.hub.familie.zustand["bass_tage"] = {"2026-12-21": 900}
        u = self.ts.ueben()
        self.assertEqual((u["woche"][0]["minuten"], u["tage_geuebt"], u["gesamt_min"]), (15, 1, 15))

    def test_unsinn(self):
        for d in ({}, {"was": "x", "sekunden": 5}, {"was": "song", "sekunden": "5"}, {"was": "song", "sekunden": -1}, {"was": "song", "sekunden": True},
                  {"was": "song", "sekunden": 5, "song": "../x"}):
            with self.assertRaises(ValueError):
                self.ts.geuebt(d)
        self.ts.geuebt({"was": "frei", "sekunden": 80000})
        self.assertEqual(self.ts.ueben()["gesamt_min"], ueben.MELDUNG_MAX_S // 60)
        for z in (0, 8, True, "3"):
            with self.assertRaises(ValueError):
                self.ts.ueben_ziel({"tage": z})
        self.assertEqual(self.ts.ueben_ziel({"tage": 5})["ziel"], 5)

    def test_volle_karte_zeigt_den_plan_trotzdem(self):
        with mock.patch.object(daten, "schreibe_json", side_effect=OSError(28, "voll")):
            self.assertEqual(len(self.ts.ueben()["heute"]["schritte"]), 4)


if __name__ == "__main__":
    unittest.main()
