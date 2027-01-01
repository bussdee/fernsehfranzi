"""10.0.0: Franzis Player läuft nach dem Schließen weiter und macht von selbst Pause, wenn etwas anderes den Ton braucht."""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
import wave

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import klaenge, web  # noqa: E402
from test_6948 import TAG, starte_attrappe  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def stille(s=60):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(8000)
        w.writeframes(b"\x80" * 8000 * s)
    return b.getvalue()


class Einstellung(unittest.TestCase):
    def test_ab_werk_an(self):
        self.assertTrue(klaenge.fuer_tv({})["weiter"])
        self.assertFalse(klaenge.fuer_tv({"weiter": False})["weiter"])
        with self.assertRaises(ValueError):
            klaenge.pruefe_einstellungen({"weiter": "ja"}, lambda x: "")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        att, link = starte_attrappe()
        self.addCleanup(att.shutdown)
        ordner = tempfile.mkdtemp(prefix="ff-player-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = hub = neuer_hub(ordner, Uhr(TAG))
        hub.einstellungen_aendern({"archiv": {"musik": {"ordner": link, "freigaben": {"Bibi Blocksberg": {}}}}, "franzi": {"aktiv": True}})
        hub.familie.offene_meldungen = lambda: []
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        self.addCleanup(b.close)
        self.s = s = b.new_page(viewport={"width": 1280, "height": 720}, bypass_csp=True)
        s.set_default_timeout(8000)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        ton = stille()
        s.route("**/api/hoerbuch/datei*", lambda r: r.fulfill(body=ton, content_type="audio/wav"))
        s.route("**/api/stimme*", lambda r: r.fulfill(body=stille(2), content_type="audio/wav"))
        s.goto("http://127.0.0.1:%d/" % srv.server_address[1])
        s.wait_for_selector(".kachel")
        s.evaluate("FernsehFranzi.zeige('archiv-musik')")
        s.keyboard.press("Enter")
        s.click('.musik .rg-karte[data-id="Bibi Blocksberg"]')
        s.click(".mb-knoepfe [data-id=alles]")
        self.warte(True)

    def warte(self, laeuft):
        self.s.wait_for_function("(an) => FernsehFranzi.zustand.player.spieler.audio.paused !== an", arg=laeuft)

    def raus(self):
        for _ in range(4):
            if not self.s.evaluate("() => Boolean(FernsehFranzi.zustand.overlay)"):
                return
            self.s.keyboard.press("Escape")
            self.s.wait_for_timeout(300)

    def oeffne(self, app):
        self.s.evaluate("(a) => { location.hash = '#' + a; }", app)
        self.s.wait_for_function("(a) => FernsehFranzi.zustand.overlay?.id === a && !FernsehFranzi.zustand.overlay.laedt", arg=app)

    def test_laeuft_weiter_und_weicht_aus(self):
        s = self.s
        self.raus()
        self.warte(True)
        self.assertIn("Folge 1", s.inner_text("#musik-marke"))
        if os.environ.get("FF_FOTOS"):
            s.wait_for_timeout(500)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "player-start.png"))
        self.oeffne("spiel-malen")
        s.wait_for_timeout(600)
        self.warte(True)
        self.assertLess(s.evaluate("FernsehFranzi.zustand.player.spieler.audio.volume"), .7, "im Spiel leiser")
        s.keyboard.press("MediaTrackNext")
        s.wait_for_function("FernsehFranzi.zustand.player.aktuell().name.includes('Folge 2')")
        s.keyboard.press("MediaPlayPause")
        self.warte(False)
        s.keyboard.press("MediaPlayPause")
        self.warte(True)
        s.evaluate("async () => { window.strom = await navigator.mediaDevices.getUserMedia({ audio: true }); }")      # Mikrofon auf: Pause
        self.warte(False)
        s.evaluate("() => window.strom.getTracks().forEach((t) => t.stop())")
        self.warte(True)
        s.evaluate("() => { window.stimme = new Audio('/api/stimme?text=x'); window.stimme.play(); }")                   # Franzi spricht: nur leiser
        s.wait_for_function("FernsehFranzi.zustand.player.spieler.audio.volume < .25")
        self.warte(True)
        s.wait_for_function("FernsehFranzi.zustand.player.spieler.audio.volume > .5")
        self.raus()
        self.oeffne("spiel-bassabenteuer")                                                                               # Bass braucht Ruhe
        self.warte(False)
        self.raus()
        self.warte(True)
        self.assertEqual(self.fehler, [])

    def test_ende(self):
        s = self.s
        s.keyboard.press("MediaPlayPause")
        self.warte(False)
        self.raus()
        self.assertTrue(s.locator("#musik-marke").is_hidden(), "angehalten und geschlossen: aus")
        s.evaluate("FernsehFranzi.zeige('archiv-musik')")
        s.keyboard.press("Enter")
        s.click('.musik .rg-karte[data-id="Bibi Blocksberg"]')
        s.click(".mb-knoepfe [data-id=alles]")
        self.warte(True)
        self.raus()
        s.click("#musik-marke")                                            # die Musik-Seite übernimmt den laufenden Spieler
        s.wait_for_selector(".mb-buehne .mb-rund[data-id=spielen]")
        self.warte(True)
        s.evaluate("FernsehFranzi.zustand.player.erlauben(false)")           # Eltern haben es ausgeschaltet
        self.raus()
        self.assertIsNone(s.evaluate("FernsehFranzi.zustand.player.aktuell()"))
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
