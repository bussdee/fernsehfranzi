"""10.0.0: Kinder-News im Elternbereich (Quelle eintragen, prüfen, filtern, Bilder erlauben) und am Fernseher (Reiter je Quelle, Bilder, lesen)."""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
from datetime import datetime

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from test_v3_server import Uhr, neuer_hub  # noqa: E402

from fernsehfranzi import news, web  # noqa: E402

try:
    from PIL import Image
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HIER = os.path.dirname(os.path.abspath(__file__))
PASSFORM = open(os.path.join(HIER, "passform.js"), encoding="utf-8").read().split("*/", 1)[1].strip()
KONTRAST = open(os.path.join(HIER, "kontrast.js"), encoding="utf-8").read().split("*/", 1)[1].strip()
PIN = "482913"
MITTWOCH = datetime(2026, 11, 25, 15, 30)


def feed(name, *titel, bild=""):
    return ('<rss version="2.0"><channel><title>%s</title>%s</channel></rss>' % (name, "".join(
        "<item><title>%s</title><description>%s Hier steht ein kurzer Text dazu, damit man weiß, worum es geht.</description><pubDate>Sun, 22 Nov 2026 1%d:00:00 +0100</pubDate></item>"
        % (t, '&lt;img src="%s"&gt;' % bild if bild else "", 9 - i) for i, t in enumerate(titel)))).encode()


SEITEN = {"https://www.tierpost.example": b'<html><head><link rel="alternate" type="application/rss+xml" href="/feed"></head></html>',
          "https://www.tierpost.example/feed": feed("Tierpost", "Kleiner Otter lernt schwimmen", "Warum Igel im Winter schlafen", "Neue Bienenwiese am Stadtrand eröffnet", bild="/otter.png"),
          "https://bassblatt.example/rss": feed("Bassblatt", "So stimmst du deinen Bass", "Die schönsten Gitarren der Welt")}


@unittest.skipIf(sync_playwright is None, "playwright oder PIL fehlt")
class News(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="ff-1000n-")
        self.addCleanup(shutil.rmtree, self.w, True)
        self.hub = neuer_hub(os.path.join(self.w), Uhr(MITTWOCH))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        puffer = io.BytesIO()
        Image.new("RGB", (1600, 900), "#3a8f6a").save(puffer, "PNG")

        def holer(url):
            if url not in SEITEN:
                raise urllib.error.HTTPError(url, 404, "weg", {}, None)
            return SEITEN[url]
        self.hub.news = news.News(self.hub, holer=holer, bildholer=lambda u: puffer.getvalue())
        self.fehler = []

    def seite(self, handler, pfad, breite, hoehe):
        server = web.baue_server(handler, self.hub, os.path.join(REPO, "web"), os.path.join(self.w, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        s = self.browser.new_page(viewport={"width": breite, "height": hoehe}, bypass_csp=True)
        self.addCleanup(s.close)
        s.on("pageerror", lambda f: self.fehler.append(str(f)))
        s.goto("http://127.0.0.1:%d/%s" % (server.server_address[1], pfad))
        return s

    def foto(self, s, name):
        if os.environ.get("FF_FOTOS"):
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "news-%s.png" % name))

    def test_eltern_tragen_eine_quelle_ein(self):
        for breite, hoehe in ((390, 1100), (1280, 900)):
            self.hub.einstellungen_aendern({"news": {"feeds": []}})
            s = self.seite(web.LanHandler, "eltern.html", breite, hoehe)
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.evaluate("location.hash = '#lernen/news'")
            feld = s.locator("input[placeholder='z. B. www.beispiel.de']")
            feld.fill("gibtsnicht.example")
            s.click("text=Hinzufügen")
            s.wait_for_selector(".eh-news-ergebnis >> text=Diese Adresse gibt es dort nicht")
            self.assertEqual(self.hub.news.einstellungen()["feeds"], [], "Kaputtes wird nicht gespeichert")
            feld.fill("www.tierpost.example")
            feld.press("Enter")
            s.wait_for_selector(".eh-news >> text=3 Meldungen")
            self.assertEqual(self.hub.news.einstellungen()["feeds"], ["https://www.tierpost.example/feed"])
            self.assertIn("Kleiner Otter lernt schwimmen", s.inner_text(".eh-news-titel"))
            s.click(".eh-news .eh-zeile:has-text('Bilder zeigen') input")
            s.fill(".eh-news input[placeholder^='alles zeigen']", "otter, biene")
            s.press(".eh-news input[placeholder^='alles zeigen']", "Tab")
            s.wait_for_selector(".eh-news >> text=2 Meldungen")
            self.assertEqual(self.hub.news.einstellungen()["optionen"], {"https://www.tierpost.example/feed": {"bilder": True, "filter": "otter, biene"}})
            s.wait_for_timeout(200)
            self.assertEqual((s.evaluate(PASSFORM, ".eh-inhalt"), s.evaluate(KONTRAST)), ([], []))
            self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth - innerWidth"), 1)
            self.foto(s, "eltern-%d" % breite)
        self.assertEqual(self.fehler, [])

    def test_fernseher_zeigt_quellen_und_bilder(self):
        tier, bass = "https://www.tierpost.example/feed", "https://bassblatt.example/rss"
        self.hub.einstellungen_aendern({"news": {"feeds": [tier, bass], "optionen": {tier: {"bilder": True}}}})
        s = self.seite(web.KioskHandler, "", 1280, 720)
        s.wait_for_function("window.FernsehFranzi?.zustand?.alle?.length")
        s.evaluate("window.FernsehFranzi.oeffneApp ? window.FernsehFranzi.oeffneApp('spiel-news') : 0")
        if not s.locator(".seite-liste").count():
            s.evaluate("location.hash = '#spiel-news'")
        s.wait_for_selector(".seite-liste")
        self.assertEqual(s.locator(".seite-reiter-knopf").all_inner_texts(), ["Alle", "Tierpost", "Bassblatt"])
        s.wait_for_function("[...document.querySelectorAll('.seite-bild')].length >= 2 && [...document.querySelectorAll('.seite-bild')].every((b) => b.naturalWidth === 800)")
        self.foto(s, "tv")
        s.keyboard.press("ArrowRight")
        s.keyboard.press("ArrowRight")
        self.assertEqual(s.locator(".seite-eintrag").count(), 2)
        self.assertEqual(s.locator(".seite-bild").count(), 0, "Bilder nur aus der erlaubten Quelle")
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_selector(".lesen-bild")
        self.foto(s, "tv-lesen")
        s.keyboard.press("Escape")
        s.wait_for_selector(".seite-liste")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
