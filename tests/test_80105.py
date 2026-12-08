"""8.0.105: Uploads senden den Kiosk-Token mit (Sprachnachricht „Token fehlt“), Level-Karte unter Aussehen mit Testen."""
import os
import re
import unittest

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
        self.assertIn("anfrageKopf(false)", lies("spiele", "nachrichten.js"))


class LevelKarte(unittest.TestCase):
    def test_unter_aussehen_nicht_bei_bildern(self):
        s = lies("eltern-handy.js")
        self.assertIn('huepfen: { titel: "Franzi hüpft", bereiche: ["huepfen_level", "huepfen_sets", "huepfen"] }', s)   # 8.0.120: eigener Reiter (8.0.125 Sets)
        self.assertNotIn("karteAusmalbilder(), karteHuepfenLevel()", s)
        self.assertIn("levelTesten(l)", s)

    def test_spiel_testmodus(self):
        s = lies("spiele", "huepfen.js")
        self.assertIn("api.testLevel", s)
        self.assertIn("if (test) starte(0)", s)


if __name__ == "__main__":
    unittest.main()
