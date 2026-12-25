"""8.0.313: Vor Karaoke mit Band bittet der Fernseher um Kopfhörer (sonst hört das Mikro die Musik - es pfeift).
8.0.314: Karaoke startet nur, wenn der Ton über Kopfhörer oder Klinke läuft - dann von selbst. (Liedtext-Zuordnung der
YuE-Songs: tests/test_81_yue_bass.py, Klasse Liedtext.)
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TEXT = "Alle meine Entchen\nschwimmen auf dem See\n\nKöpfchen in das Wasser\nSchwänzchen in die Höh"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Kopfhoerer(unittest.TestCase):
    def test_karaoke_nur_mit_kopfhoerern(self):
        ordner = tempfile.mkdtemp(prefix="ff-80313-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 23, 16)))
        ogg = os.path.join(ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=8", "-c:a", "libopus", ogg], check=True)
        hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 200, "start": 0.2, "einsaetze": "0, 1", "text": TEXT}, ogg)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-karaoke")
            s.wait_for_selector(".ka-eintrag")
            s.keyboard.press("Enter")
            s.wait_for_selector(".kh-bitte")
            self.assertIn("Kopfhörer", s.inner_text(".kh-bitte"))
            self.assertEqual(s.locator(".ka-text").count(), 0, "über die Fernseher-Lautsprecher startet nichts")
            s.keyboard.press("Enter")                                           # 8.0.314: OK allein reicht nicht
            s.wait_for_timeout(600)
            self.assertEqual(s.locator(".ka-text").count(), 0)
            s.keyboard.press("Escape")                                          # STOP: zurück zur Liste
            s.wait_for_selector(".ka-eintrag")
            s.keyboard.press("Enter")
            s.wait_for_selector(".kh-bitte")
            hub.ton = {"ziel": "klinke", "nr": 2}                               # GRÜN: Ton über die Klinke
            s.wait_for_selector(".ka-text", timeout=6000)                       # startet von selbst
            s.keyboard.press("Escape")
            s.wait_for_selector(".ka-eintrag")
            s.keyboard.press("Enter")                                           # Ton bleibt auf der Klinke: sofort
            s.wait_for_selector(".ka-text")
            self.assertEqual(s.locator(".kh-bitte").count(), 0)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
