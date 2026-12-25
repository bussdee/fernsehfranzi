"""8.0.182: Verdiente Bonuszeit bleibt bis Sonntagabend erhalten (vorher verfiel sie um Mitternacht)."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import zeitkonto  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MO, DI, SO, NAECHSTER_MO = (datetime(2026, 12, d, 15, 0) for d in (7, 8, 13, 14))


def konto():
    r = zeitkonto.neue_regeln()
    r["budget_min"] = {"schultag": 60, "frei": 60}
    r["gaming_min"] = {"schultag": 60, "frei": 60}
    return zeitkonto.Zeitkonto(r, {})


class BonusBisSonntag(unittest.TestCase):
    def test_rest_geht_in_den_naechsten_tag(self):
        k = konto()
        k.bonus_frei(MO, 30, "📚 Lernbonus")
        k._tag(MO)["genutzt_s"] = 70 * 60                  # 10 Minuten vom Bonus gebraucht
        self.assertEqual(k.bonus_rest_min(MO), 20)
        self.assertEqual(k.budget_s(DI), (60 + 20) * 60)
        z = k._tag(DI)
        self.assertEqual(z["bonus_quellen"], [{"quelle": "↪️ Übrig aus dieser Woche", "min": 20, "zeit": "00:00", "art": "uebertrag"}])
        self.assertEqual(z["genutzt_s"], 0)

    def test_ueber_mehrere_tage_bis_sonntag(self):
        k = konto()
        k.bonus_frei(MO, 15)
        for tag in range(8, 14):                            # Di … So nichts gebraucht
            self.assertEqual(k.budget_s(datetime(2026, 12, tag, 9)), 75 * 60, tag)
        self.assertEqual(k.budget_s(NAECHSTER_MO), 60 * 60)  # Montag: verfallen
        self.assertEqual(k._tag(NAECHSTER_MO)["bonus_quellen"], [])

    def test_ganz_verbraucht(self):
        k = konto()
        k.bonus_frei(MO, 30)
        k._tag(MO)["genutzt_s"] = 95 * 60
        self.assertEqual(k.budget_s(DI), 60 * 60)

    def test_ohne_limit_verbraucht_nichts(self):
        k = konto()
        k.bonus_frei(MO, 30)
        k.heute_ohne_limit(MO)
        k._tag(MO)["genutzt_s"] = 200 * 60
        self.assertEqual(k.budget_s(DI), 90 * 60)

    def test_gaming_ueber_dem_limit_zaehlt(self):
        k = konto()
        k.bonus_frei(MO, 30)
        z = k._tag(MO)
        z["genutzt_s"], z["gaming_s"] = 60 * 60, 80 * 60     # Bildschirm genau voll, Gaming 20 drüber
        self.assertEqual(k.budget_s(DI), (60 + 10) * 60)

    def test_bildschirm_gutschein_geht_zuerst(self):
        k = konto()
        k.bonus_frei(MO, 20)
        k.bonus_bildschirm(MO, 15)
        k._tag(MO)["genutzt_s"] = 80 * 60                  # 20 drüber: 15 Gutschein + 5 Bonus
        self.assertEqual(k._bonus_uebrig(k._tag(MO)), (15, 0))
        self.assertEqual(k.budget_s(DI), (60 + 15) * 60)
        self.assertNotIn("bildschirm_bonus_min", k._tag(DI))

    def test_sonntag_auf_montag_ohne_uebertrag(self):
        k = konto()
        k.bonus_frei(SO, 30)
        self.assertEqual(k.budget_s(NAECHSTER_MO), 60 * 60)


class MeinKonto(unittest.TestCase):
    def test_anzeige(self):
        ordner = tempfile.mkdtemp(prefix="ff-80182-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(MO)
        hub = neuer_hub(ordner, uhr)
        hub.konto.bonus_frei(hub.uhr(), 30, "🎁 Geschenk")
        h = hub.mein_konto()["heute"]
        self.assertEqual((h["bonus_min"], h["bonus_rest_min"], h["bonus_bis"]), (30, 30, "Sonntagabend"))
        js = open(os.path.join(REPO, "web", "js", "spiele", "konto.js"), encoding="utf-8").read()
        self.assertIn("Bonuszeit verfällt nicht", js)
        self.assertIn("Davon noch übrig", js)


if __name__ == "__main__":
    unittest.main()
