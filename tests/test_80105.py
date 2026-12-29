"""8.0.105: Uploads senden den Kiosk-Token mit (Sprachnachricht „Token fehlt“), Level-Karte unter Aussehen mit Testen."""
import os
import sys
import re
import unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)

WEB = os.path.join(os.path.dirname(__file__), "..", "web", "js")


def lies(*teile):
    with open(os.path.join(WEB, *teile), encoding="utf-8") as f:
        return f.read()


class TokenBeiUploads(unittest.TestCase):
    def test_jeder_post_fetch_hat_token(self):
        for wurzel, _, dateien in os.walk(WEB):
            for n in dateien:
                if not n.endswith(".js") or n == "mitspielen.js":
                    continue
                text = open(os.path.join(wurzel, n), encoding="utf-8").read()
                for m in re.finditer(r'fetch\([^;]*?method: "POST"[^;]*?;', text, re.S):
                    self.assertTrue("anfrageKopf" in m.group(0) or "kopf(true)" in m.group(0), (n, m.group(0)[:120]))

    def test_sprachnachricht(self):
        self.assertIn("anfrageKopf(false)", lies("postfach-beigaben.js"))


class LevelKarte(unittest.TestCase):
    def test_unter_aussehen_nicht_bei_bildern(self):
        s = eltern_seite()
        self.assertIn('lernen: { titel: "Lernen & Spielen", bereiche: ["lernquiz", "schule", "kinderwelten", "retro", "huepfen_level"', s)   # 8.0.275: Level im Menü „Spiele“ (8.1: nach Retro)
        self.assertIn('huepfen: "lernen/huepfen_level"', s)                        # alte Lesezeichen führen dorthin
        self.assertNotIn("karteAusmalbilder(), karteHuepfenLevel()", s)
        self.assertIn("levelTesten(l)", s)

    def test_spiel_testmodus(self):
        s = lies("spiele", "huepfen.js")
        self.assertIn("api.testLevel", s)
        self.assertIn("if (test) starte(0)", s)


if __name__ == "__main__":
    unittest.main()
