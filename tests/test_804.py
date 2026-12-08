"""8.0.4: Gutschein „Bildschirmzeit“, Bonus im Status, Gegenstände ohne Raum gesperrt, Hochbeet wächst, Level, Franzi-Nachricht."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import franzi  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MITTAG = datetime(2026, 11, 30, 15, 0)
EIN = franzi.einstellungen({"aktiv": True})


class Gutschein(unittest.TestCase):
    def test_bildschirmzeit_nur_fuer_bildschirm(self):
        o = tempfile.mkdtemp(prefix="ff-804-")
        self.addCleanup(shutil.rmtree, o, True)
        hub = neuer_hub(o, Uhr(MITTAG))
        hub.einstellungen_aendern({"zeit": dict(hub.einstellungen["zeit"], sperrzeiten=[])})
        jetzt = hub.uhr()
        vorher_b, vorher_g = hub.konto.budget_s(jetzt), hub.konto.gaming_budget_s(jetzt)
        code = hub.gutscheine.erstellen("bildschirm", 30, 1, jetzt)[0]["code"]
        ok, text = hub.gutschein_einloesen(code)
        self.assertTrue(ok, text)
        self.assertIn("Bildschirmzeit", text)
        self.assertEqual(hub.konto.budget_s(jetzt) - vorher_b, 30 * 60)
        self.assertEqual(hub.konto.gaming_budget_s(jetzt), vorher_g, "Gaming-Zeit bleibt")
        self.assertEqual(hub.status()["bonus_min"], 30)


class FranziShop(unittest.TestCase):
    def test_ohne_raum_gesperrt(self):
        z, _ = franzi.besuch(EIN, {}, MITTAG)
        with self.assertRaises(ValueError) as e:
            franzi.kaufen(EIN, z, 99, MITTAG, "moebel-gartenzwerg")
        self.assertIn("Garten", str(e.exception))
        tv = franzi.fuer_tv(EIN, z, MITTAG, 0)
        self.assertIn("Garten", next(k for k in tv["katalog"] if k["id"] == "moebel-gartenzwerg")["raum_fehlt"])
        self.assertIsNone(next(k for k in tv["katalog"] if k["id"] == "moebel-mikrofon")["raum_fehlt"])
        z["besitz"].append("raum-garten")
        z, _ = franzi.kaufen(EIN, z, 99, MITTAG, "moebel-gartenzwerg")

    def test_hochbeet_waechst(self):
        z, _ = franzi.besuch(EIN, {}, MITTAG)
        z["besitz"].append("raum-garten")
        z, _ = franzi.kaufen(EIN, z, 99, MITTAG, "moebel-hochbeet")
        self.assertEqual(franzi.wachstum(z, MITTAG)["moebel-hochbeet"], 1)
        self.assertEqual(franzi.wachstum(z, MITTAG + timedelta(days=2))["moebel-hochbeet"], 3)
        self.assertEqual(franzi.wachstum(z, MITTAG + timedelta(days=9))["moebel-hochbeet"], 4)
        self.assertTrue(all(os.path.exists(os.path.join(REPO, "web/bilder/dinge/moebel-hochbeet-%d.png" % n)) for n in range(1, 5)))

    def test_level_gold_10_wachsen_25(self):
        stufen = dict((item, lv) for lv, item in franzi.LEVEL_BELOHNUNG)
        self.assertEqual((stufen["kleid-gold"], stufen["franzi-wachsen-1"]), (10, 25))     # 8.0.94: nur einmal
        self.assertNotIn("franzi-wachsen-2", stufen)


class Lieder(unittest.TestCase):
    def test_lied_je_liste_und_schritt(self):
        import copy
        from fernsehfranzi import meintag
        from test_62 import LISTE
        m = copy.deepcopy(LISTE)
        m["routinen"][0]["musik"] = "lied:aufraeumen"
        m["routinen"][0]["schritte"][1]["lied"] = "lied:zaehne"
        meintag.pruefe(m)
        m["routinen"][0]["schritte"][1]["lied"] = "lied:gibtsnicht"
        with self.assertRaises(ValueError):
            meintag.pruefe(m)
        js = open(os.path.join(REPO, "web/js/spiele/kern.js"), encoding="utf-8").read()
        for lied in meintag.LIEDER[:-1]:
            self.assertIn("  %s: {" % lied, js)


class FernseherAn(unittest.TestCase):
    def test_routine_schaltet_fernseher_ein(self):
        """8.0.6: Beginnt eine Liste mit „von selbst öffnen“, kommt einmal CEC „an“."""
        import copy
        from test_62 import LISTE, MORGEN
        o = tempfile.mkdtemp(prefix="ff-806-")
        self.addCleanup(shutil.rmtree, o, True)
        uhr = Uhr(MORGEN)                                       # 06:40, Liste ab 06:45
        hub = neuer_hub(o, uhr)
        m = copy.deepcopy(LISTE)
        m["routinen"][0]["erinnern"] = False                    # auch ohne Erinnerung
        hub.einstellungen_aendern({"meintag": m})
        nr = hub.cec["nr"]
        for _ in range(16):
            uhr.weiter(30)
            hub._meintag_takt(uhr())
        self.assertEqual(hub.cec, {"nr": nr + 1, "befehl": "an"})


class Nachricht(unittest.TestCase):
    def test_von_franzi(self):
        o = tempfile.mkdtemp(prefix="ff-804n-")
        self.addCleanup(shutil.rmtree, o, True)
        hub = neuer_hub(o, Uhr(MITTAG))
        hub.eltern_nachricht("Trink mal was!", "franzi")
        m = hub.familie.offene_meldungen()[-1]
        self.assertEqual((m["quelle"], m["symbol"]), ("Franzi", "📺"))


if __name__ == "__main__":
    unittest.main()
