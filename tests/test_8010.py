"""8.0.10: Internet-Zeit und Multimedia-Zeit als Teile der Bildschirmzeit (ab Werk ohne eigenes Limit)."""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from fernsehfranzi import zeitkonto  # noqa: E402

MITTAG = datetime(2026, 11, 28, 15, 0)          # Samstag (frei)


class Teile(unittest.TestCase):
    def konto(self, **regeln):
        r = zeitkonto.neue_regeln(dict(sperrzeiten=[], **regeln))
        zeitkonto.pruefe_regeln(r)
        return zeitkonto.Zeitkonto(r, {})

    def test_ohne_limit_wie_bildschirmzeit(self):
        k = self.konto()
        film = {"id": "plex", "name": "Plex", "zeit": "multimedia"}
        self.assertEqual(k.rest_s(MITTAG, film), 150 * 60)
        k.tick(MITTAG, film, 60)
        self.assertEqual(k.zustand["genutzt_s"], 60)
        self.assertEqual(k.zustand["multimedia_s"], 60)

    def test_eigenes_limit(self):
        k = self.konto(multimedia_min={"schultag": 30, "frei": 20}, internet_min={"schultag": None, "frei": 10})
        film = {"id": "plex", "name": "Plex", "zeit": "multimedia"}
        web = {"id": "internet", "name": "Internet", "zeit": "internet"}
        self.assertEqual(k.rest_s(MITTAG, film), 20 * 60)
        for _ in range(20):
            k.tick(MITTAG, film, 60)
        ok, grund, _ = k.darf_starten(film, MITTAG)
        self.assertFalse(ok)
        self.assertIn("Filme und Videos", grund)
        self.assertTrue(k.darf_starten(web, MITTAG)[0], "Internet hat noch Zeit")
        self.assertTrue(k.darf_starten({"id": "x", "name": "X", "zeit": "zaehlt"}, MITTAG)[0])
        with self.assertRaises(ValueError):
            zeitkonto.pruefe_regeln(zeitkonto.neue_regeln({"internet_min": {"schultag": -1, "frei": None}}))


if __name__ == "__main__":
    unittest.main()
