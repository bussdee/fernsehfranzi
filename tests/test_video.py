"""4.0 Video-Player aus einer FileBrowser-Freigabe: Ordner mit Cover, Abspielen, Weiterschauen."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import test_hoerbuch  # noqa: E402
from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def testvideo():
    """14 s Testbild (WebM/VP8 - der Test-Chromium kann kein H.264), erzeugt mit ffmpeg testsrc."""
    with open(os.path.join(REPO, "tests", "daten", "testfilm.webm"), "rb") as f:
        return f.read()


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class VideoPlayer(unittest.TestCase):
    def test_filme_abspielen_und_weiterschauen(self):
        """6.9.51: Streaming-Seite - Poster, Film öffnen, abspielen, Stelle merken, „Weiterschauen“, nächste Folge."""
        alt = dict(test_hoerbuch.BAUM)
        test_hoerbuch.BAUM.clear()
        film = testvideo()
        test_hoerbuch.BAUM.update({"Filme": {"Testfilm.webm": film, "cover.png": test_hoerbuch.PNG},
                                   "Serie": {"Folge 1.webm": film, "Folge 2.webm": film}})
        self.addCleanup(lambda: (test_hoerbuch.BAUM.clear(), test_hoerbuch.BAUM.update(alt)))
        attrappe, link = test_hoerbuch.starte_attrappe()
        self.addCleanup(attrappe.shutdown)
        ordner = tempfile.mkdtemp(prefix="ff-vid-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 18, 15, 0)))
        hub.katalog_aendern(hub.eltern_daten()["apps"] + [{"id": "filme", "name": "Filme", "typ": "video", "start": link,
            "zeit": "zaehlt", "sperr_erlaubt": [], "eingabe": "tasten", "domains": [], "aktiv": True, "symbol": "film"}])
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('filme')")
            seite.click(".kachel[data-id=filme]")
            seite.wait_for_selector(".st-reihe .st-karte img")                          # Poster mit Cover
            self.assertEqual(seite.locator(".st-reihe:has-text('Alle Filme') .st-karte").count(), 2)
            seite.keyboard.press("Enter")                                               # „Filme“ öffnen (ein Film)
            seite.wait_for_selector(".st-ordner .st-knopf.gewaehlt:has-text('Abspielen')")
            self.assertEqual(seite.locator(".st-folge").count(), 0, "ein Film: keine Folgenliste")
            seite.keyboard.press("Enter")
            seite.wait_for_function("() => { const v = document.querySelector('.vid-video'); return v && v.currentTime > 1; }", timeout=15000)
            seite.keyboard.press("ArrowRight")                                          # 10 s vor
            self.assertGreater(seite.evaluate("document.querySelector('.vid-video').currentTime"), 9)
            seite.keyboard.press("Escape")                                              # zurück, Stelle gemerkt
            seite.wait_for_selector(".vid-video", state="detached")
            seite.wait_for_timeout(500)
            self.assertGreater(hub.hoerbuch_liste("filme")["stand"]["sekunde"], 9)
            seite.keyboard.press("Escape")                                              # zur Startansicht
            seite.wait_for_selector(".st-held:has-text('Weiterschauen')")
            # nächste Folge: Folge 1 zu Ende -> Hinweis -> OK -> Folge 2
            seite.keyboard.press("ArrowDown"); seite.keyboard.press("ArrowDown")
            seite.keyboard.press("ArrowRight")                                          # „Serie“ in „Alle Filme & Serien“
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".st-folge")
            seite.keyboard.press("Enter")                                               # Abspielen: Folge 1
            seite.wait_for_function("() => { const v = document.querySelector('.vid-video'); return v && v.duration > 0; }", timeout=15000)
            seite.evaluate("(() => { const v = document.querySelector('.vid-video'); v.currentTime = v.duration - 0.5; })()")
            seite.wait_for_selector(".st-naechste:has-text('Folge 2')", timeout=15000)
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".vid-titel:has-text('Folge 2')")
            self.assertTrue(hub.hoerbuch_liste("filme", "Serie")["fortschritt"]["Serie/Folge 1.webm"]["gesehen"])
            self.assertEqual(fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
