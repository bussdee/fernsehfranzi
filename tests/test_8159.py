"""8.0.159: Am Fernseher kein gemerkter Zoom mehr, Emoji-Schrift auch für ⏪ ⏩ ⏰ ⏳, Stimm-Spiele-Menü passt."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))

import kiosk  # noqa: E402

try:
    from fontTools.ttLib import TTFont
except ImportError:
    TTFont = None


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Zoom(unittest.TestCase):
    def setUp(self):
        self.profil = tempfile.mkdtemp(prefix="ff-profil-")
        self.addCleanup(shutil.rmtree, self.profil, True)
        os.makedirs(os.path.join(self.profil, "Default"))
        self.datei = os.path.join(self.profil, "Default", "Preferences")

    def schreibe(self, daten):
        with open(self.datei, "w", encoding="utf-8") as f:
            json.dump(daten, f)

    def test_gemerkte_zoom_stufen_werden_geloescht(self):
        # so stand es am 09.12.2026 am Fernseher (127.0.0.1 auf 150 %)
        self.schreibe({"partition": {"per_host_zoom_levels": {"x": {"127.0.0.1": {"zoom_level": 2.22}}}},
                       "profile": {"name": "Franzi"}})
        self.assertTrue(kiosk.zoom_zuruecksetzen(self.profil))
        with open(self.datei, encoding="utf-8") as f:
            daten = json.load(f)
        self.assertNotIn("per_host_zoom_levels", daten["partition"])
        self.assertEqual(daten["profile"], {"name": "Franzi"})      # der Rest bleibt
        self.assertFalse(kiosk.zoom_zuruecksetzen(self.profil))     # nichts mehr zu tun

    def test_ohne_profil_oder_kaputt_kein_fehler(self):
        self.assertFalse(kiosk.zoom_zuruecksetzen(os.path.join(self.profil, "gibt-es-nicht")))
        with open(self.datei, "w") as f:
            f.write("{kaputt")
        self.assertFalse(kiosk.zoom_zuruecksetzen(self.profil))

    def test_vor_jedem_chromium_start(self):
        start = lies("kiosk", "kiosk.py").split("def starte_chromium(self):", 1)[1].split("subprocess.Popen", 1)[0]
        self.assertIn("zoom_zuruecksetzen(", start)

    def test_erweiterung_stellt_zoom_sofort_zurueck(self):
        manifest = json.loads(lies("fernbedienung", "manifest.json"))
        self.assertEqual(manifest["background"], {"service_worker": "zoom.js"})
        skript = lies("fernbedienung", "zoom.js")
        self.assertIn("chrome.tabs.onZoomChange", skript)
        self.assertIn("chrome.tabs.setZoom(tabId, 0)", skript)


@unittest.skipIf(TTFont is None, "fonttools fehlt – make venv")
class EmojiBereich(unittest.TestCase):
    def test_jedes_emoji_der_schrift_liegt_im_unicode_bereich(self):
        """Am Fernseher standen ⏪ ⏩ als leere Kästchen: die Schrift hatte sie, aber unicode-range ließ sie aus."""
        import emoji_schrift
        cmap = TTFont(os.path.join(REPO, "web", "fonts", "emoji.ttf")).getBestCmap()
        regel = re.search(r"unicode-range:([^;]+);", lies("web", "css", "start.css")).group(1)
        bereiche = []
        for teil in regel.split(","):
            a, _, b = teil.strip()[2:].partition("-")
            bereiche.append((int(a, 16), int(b or a, 16)))
        ohne = sorted(z for z in emoji_schrift.emojis_in_web() if ord(z) in cmap and ord(z) > 0x2300
                      and not any(a <= ord(z) <= b for a, b in bereiche))
        self.assertEqual(ohne, [])


class StimmSpiele(unittest.TestCase):
    def test_menue_hat_fuenf_spalten(self):
        self.assertIn(".sp-raster { display: grid; grid-template-columns: repeat(5,", lies("web", "css", "start.css"))


if __name__ == "__main__":
    unittest.main()
