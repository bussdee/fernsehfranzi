"""8.0.279: Sticker-Seite im Elternbereich (Album als Raster statt in ein 48-px-Kästchen gequetscht) und eigene
Sticker mit hochgeladenem Bild (Eltern-Seite → Fernseher-Album).

Historie: entstanden mit 8.0.279.
"""
import base64
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
STICKER = [{"id": "eigen-zimmer", "name": "Zimmer-Profi", "symbol": "🧹", "bedingung": "Zimmer aufgeräumt"}]


def png(breite=4, hoehe=4):
    """Kleines rotes PNG ohne Bibliothek."""
    def block(art, daten):
        return struct.pack(">I", len(daten)) + art + daten + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
    zeilen = b"".join(b"\x00" + b"\xff\x00\x00\xff" * breite for _ in range(hoehe))
    return (b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack(">IIBBBBB", breite, hoehe, 8, 6, 0, 0, 0))
            + block(b"IDAT", zlib.compress(zeilen)) + block(b"IEND", b""))


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class StickerBild(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-st-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.einstellungen_aendern({"sticker_eigen": STICKER})
        self.f = self.hub.familie

    def eintrag(self):
        return {s["id"]: s for s in self.f.album()}["eigen-zimmer"]

    def test_speichern_zeigen_entfernen(self):
        self.assertNotIn("bild", self.eintrag())
        self.f.sticker_bild_speichern("eigen-zimmer", png())
        self.assertTrue(self.eintrag()["bild"].startswith("/api/sticker-bild?id=eigen-zimmer&v="))
        self.assertEqual(self.f.sticker_bild_datei("eigen-zimmer")[1], "image/png")
        self.assertTrue(self.f.sticker_bild_loeschen("eigen-zimmer"))
        self.assertNotIn("bild", self.eintrag())

    def test_nur_bilder_nur_eigene_nicht_zu_gross(self):
        for sid, roh in (("eigen-zimmer", b"GIF89a....."), ("eigen-zimmer", b"RIFF1234AVI "), ("maler-1", png()),
                         ("../x", png()), ("eigen-zimmer", b"\x89PNG" + b"0" * (700 * 1024))):
            with self.assertRaises(ValueError):
                self.f.sticker_bild_speichern(sid, roh)
        self.assertIsNone(self.f.sticker_bild_datei("../x"))

    def test_geloeschter_sticker_nimmt_sein_bild_mit(self):
        self.f.sticker_bild_speichern("eigen-zimmer", png())
        self.hub.einstellungen_aendern({"sticker_eigen": []})
        self.assertIsNone(self.f.sticker_bild_datei("eigen-zimmer"))
        self.assertEqual(os.listdir(os.path.join(self.ordner, "sticker-bilder")), [])


class Http(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-st-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.hub.einstellungen_aendern({"sticker_eigen": STICKER})
        self.server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"),
                                      os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.token, _ = self.hub.eltern_anmelden(PIN)

    def post(self, pfad, daten, token=True):
        kopf = {"Content-Type": "application/json", "Origin": self.url}
        if token:
            kopf["X-FF-Eltern"] = self.token
        req = urllib.request.Request(self.url + pfad, json.dumps(daten).encode(), kopf)
        with urllib.request.urlopen(req) as a:
            return json.loads(a.read())

    def test_hochladen_ausliefern_loeschen(self):
        bild = "data:image/png;base64," + base64.b64encode(png()).decode()
        with self.assertRaises(urllib.error.HTTPError):                       # ohne Anmeldung nicht
            self.post("/api/eltern/sticker-bild", {"id": "eigen-zimmer", "bild": bild}, token=False)
        self.assertTrue(self.post("/api/eltern/sticker-bild", {"id": "eigen-zimmer", "bild": bild})["ok"])
        with urllib.request.urlopen(self.url + "/api/sticker-bild?id=eigen-zimmer") as a:
            self.assertEqual((a.headers["Content-Type"], a.read()), ("image/png", png()))
        self.post("/api/eltern/sticker-bild-loeschen", {"id": "eigen-zimmer"})
        with self.assertRaises(urllib.error.HTTPError) as f:
            urllib.request.urlopen(self.url + "/api/sticker-bild?id=eigen-zimmer")
        self.assertEqual(f.exception.code, 404)


class Quelltext(unittest.TestCase):
    def test_keine_geteilte_klasse_mehr(self):
        css, js = lies("web", "css", "eltern.css"), lies("web", "js", "eltern-handy.js")
        self.assertNotIn(".eh-sticker {", css)                                  # Telegram-Bild hat eigene Klasse
        self.assertIn(".eh-tg-sticker", css)
        self.assertIn("function karteStickerAlbum()", js)
        self.assertIn("sticker-bild", lies("web", "js", "spiele", "konto.js"))          # 8.1: Album in „Mein Konto“


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Seite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-st-")
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        cls.hub.einstellungen_aendern({"sticker_eigen": STICKER})
        cls.hub.familie.sticker("maler-1")
        cls.server = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.server.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def test_album_raster_und_bild_hochladen(self):
        s = self.browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        self.addCleanup(s.close)
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(self.url)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.goto(self.url + "#belohnung/sticker")
        s.wait_for_selector(".eh-st-raster .eh-st-zelle.da")
        breite = s.evaluate("() => document.querySelector('.eh-st-raster').getBoundingClientRect().width")
        self.assertGreater(breite, 250)                                         # vorher 48 px breit
        karte = s.locator(".eh-karte", has=s.locator(".eh-st-raster"))
        unten = s.evaluate("(k) => { const r = k.getBoundingClientRect(); return [...k.querySelectorAll('*')].filter((x) => !x.closest('details:not([open]) > :not(summary)') && x.getBoundingClientRect().bottom > r.bottom + 1).map((x) => x.className + ' ' + x.tagName + ' ' + x.getBoundingClientRect().bottom + '/' + r.bottom); }",
                           karte.element_handle())
        self.assertEqual(unten, [], "nichts ragt aus der Karte")
        pfad = os.path.join(self.ordner, "sticker.png")
        with open(pfad, "wb") as f:
            f.write(png(40, 30))
        s.set_input_files(".eh-eintrag input[type=file]", pfad)
        s.wait_for_selector(".eh-st-eigen .eh-st-bild img")                     # erst nach dem Neuzeichnen aufklappen
        s.click("text=Noch offen")
        s.wait_for_selector(".eh-st-raster img")                                # Album zeigt das Bild (offen, blass)
        rechts = s.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-st-eigen *')].map((x) => x.getBoundingClientRect().right))")
        self.assertLessEqual(rechts, 390, "eigene Sticker passen aufs Handy")
        self.assertIsNotNone(self.hub.familie.sticker_bild_datei("eigen-zimmer"))
        s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "eltern-sticker-handy.png"), full_page=True)
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
