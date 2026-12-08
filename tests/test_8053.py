"""8.0.53: Franzi - Zähneputzen-Minispiel (Wirkung, nicht zweimal in 3 Stunden) und Schlaflied (nutzt „schlafen“)."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import franzi  # noqa: E402

JETZT = datetime(2026, 12, 1, 19, 0)


class Zaehne(unittest.TestCase):
    def test_wirkung_und_pause(self):
        z = franzi._vollstaendig(None, JETZT)
        z["werte"]["sauber"] = 40.0
        z = franzi.zaehne_geputzt(z, JETZT, 100)
        self.assertGreater(z["werte"]["sauber"], 50)
        self.assertEqual(z.pop("reaktion")["gesicht"], "jubel")
        self.assertEqual(z["tagebuch"][-1]["art"], "zaehne")
        sauber = z["werte"]["sauber"]
        z = franzi.zaehne_geputzt(z, JETZT + timedelta(minutes=30), 100)
        self.assertIn("schon blitzblank", z.pop("reaktion")["text"])
        self.assertLessEqual(z["werte"]["sauber"], sauber)          # nur der normale Abbau, kein Putz-Bonus
        z = franzi.zaehne_geputzt(z, JETZT + timedelta(hours=4), "kaputt")
        self.assertIn("Ein bisschen", z.pop("reaktion")["text"])

    def test_js_eingebunden(self):
        js = "".join(open(os.path.join(REPO, "web", "js", "spiele", n), encoding="utf-8").read()
                     for n in ("franzi.js", "franzi-daten.js"))           # 8.0.107: Tabellen ausgelagert
        self.assertIn('["zaehne", "🪥", "Zähne putzen"]', js)
        self.assertIn('aktion: "geputzt"', js)
        self.assertIn('pflegen("schlafen")', js)


if __name__ == "__main__":
    unittest.main()
