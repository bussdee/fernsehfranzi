"""8.0.32: „Mein Konto“ - Bonuszeit mit Quelle (Gutschein, Eltern, Lernbonus …), Zahlen fürs Kind am Fernseher."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_v3_server import Uhr, neuer_hub  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


class MeinKonto(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8032-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 11, 30, 15)))

    def test_bonus_mit_quelle(self):
        code = self.hub.gutscheine.erstellen("normal", 15, 1, self.hub.uhr())[0]["code"]
        self.assertTrue(self.hub.gutschein_einloesen(code)[0])
        self.hub.bonus("30")
        self.hub.konto.bonus_frei(self.hub.uhr(), 10, "📚 Lernbonus")
        k = self.hub.mein_konto()
        self.assertEqual(k["heute"]["bonus_min"], 55)
        self.assertEqual([b["quelle"] for b in k["heute"]["bonus"]], ["🎟️ Gutschein", "👨‍👩‍👧 Geschenk von Mama/Papa", "📚 Lernbonus"])
        self.assertEqual(len(k["woche"]), 1)
        self.assertIn("rest_min", k["heute"])

    def test_kachel_im_zimmer(self):
        self.assertIsNotNone(self.hub.app("spiel-konto"))
        self.assertIn("spiel-konto", [x["id"] for x in self.hub.kacheln()])


if __name__ == "__main__":
    unittest.main()


class TimerLieder(unittest.TestCase):
    """8.0.32: jeder Timer ein eigenes Lied - und ein Timer geht weiterhin ganz ohne Lied."""

    def test_neue_lieder_ueberall_bekannt(self):
        from fernsehfranzi import meintag
        js = open(os.path.join(REPO, "web/js/spiele/kern.js"), encoding="utf-8").read()
        eltern = eltern_seite()
        self.assertGreaterEqual(len(meintag.LIEDER) - 1, 11)
        for lied in meintag.LIEDER:
            self.assertIn('"lied:%s"' % lied, eltern)
            meintag.lied_pruefen("lied:" + lied, "Test")
        for lied in meintag.LIEDER[:-1]:
            self.assertIn("  %s: { name:" % lied, js)
        meintag.lied_pruefen("stumm", "Test")
        self.assertIn('["stumm", "🔇 Ohne Lied"]', eltern)

    def test_ohne_wahl_eigenes_lied_stumm_bleibt_stumm(self):
        mt = open(os.path.join(REPO, "web/js/spiele/meintag.js"), encoding="utf-8").read()
        self.assertIn("s.lied || \"lied:\" + liedFuerSchritt(", mt)
        self.assertNotIn("Musik beim Timer", eltern_seite())
        self.assertIn('musik === "stumm") return;', mt)

    def test_alte_stumme_liste_bleibt_stumm(self):
        from fernsehfranzi import meintag
        m = meintag.einstellungen({"routinen": [{"nr": 1, "musik": "stumm", "schritte": [
            {"text": "Zähne", "timer": 120}, {"text": "Schuhe"}, {"text": "Jacke", "timer": 60, "lied": "lied:tanz"}]},
            {"nr": 2, "musik": "lied:aufraeumen", "schritte": [{"text": "Aufräumen", "timer": 300}]}]})
        a, b = m["routinen"]
        self.assertNotIn("musik", a)
        self.assertEqual([s.get("lied") for s in a["schritte"]], ["stumm", None, "lied:tanz"])
        self.assertNotIn("musik", b)
        self.assertNotIn("lied", b["schritte"][0])
