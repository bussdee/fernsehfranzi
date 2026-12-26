"""8.0.306: Demo für Besucher (werkzeuge/demo_bauen.py) - baut sie in einen temporären Ordner, liefert sie mit einem
schlichten statischen Webserver aus (wie ein Webhoster, ohne FernsehFranzi-Server) und klickt sie durch.

Historie: entstanden mit 8.0.306.
"""
import functools
import http.server
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
sys.path.insert(0, os.path.join(REPO, "tests"))
import demo_bauen  # noqa: E402
import pruefe_privat  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from testport import PORT  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Umschreiben(unittest.TestCase):
    def test_feste_pfade_bekommen_die_basis(self):
        text = '<script src="/js/start.js"></script> url(/bilder/a.png) fetch(`/api/x`) "/icons/b.png" https://x.de/js/a.js'
        neu = demo_bauen.umschreiben(text, "/demo-ff/")
        self.assertIn('src="/demo-ff/js/start.js"', neu)
        self.assertIn("url(/demo-ff/bilder/a.png)", neu)
        self.assertIn("`/demo-ff/api/x`", neu)
        self.assertIn('"/demo-ff/symbole/b.png"', neu)
        self.assertIn("https://x.de/js/a.js", neu)                      # fremde Adressen bleiben
        self.assertEqual(demo_bauen.umschreiben(text, "/"), text.replace("/icons/", "/symbole/"))   # /icons/ belegt Apache oft selbst

    def test_private_bilder_bleiben_draussen(self):
        with tempfile.TemporaryDirectory() as t:
            for datei in ("bilder/privat/memory/1.jpg", "bilder/start/a.png", "icons/app/b.png"):
                os.makedirs(os.path.dirname(os.path.join(t, "web", datei)), exist_ok=True)
                open(os.path.join(t, "web", datei), "w").close()
            with mock.patch.object(demo_bauen, "REPO", t):
                demo_bauen.kopieren(os.path.join(t, "ziel"), "/")
            da = sorted(os.path.relpath(os.path.join(w, n), os.path.join(t, "ziel")) for w, _, ns in os.walk(os.path.join(t, "ziel")) for n in ns)
        self.assertEqual(da, ["bilder/start/a.png", "symbole/app/b.png"])

    def test_schluessel_wie_im_browser(self):
        self.assertEqual(demo_bauen.schluessel("GET", "http://h/api/franzi?t=123&besuch=1"), "GET /api/franzi?besuch=1")
        self.assertEqual(demo_bauen.schluessel("POST", "http://h/api/start"), "POST /api/start")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class DemoImBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wurzel = tempfile.mkdtemp(prefix="ff-demo-test-")
        cls.ziel = os.path.join(cls.wurzel, "demo")
        cls.ergebnis = demo_bauen.bauen(cls.ziel, "/")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=cls.ziel)
        handler.func.log_message = lambda *a: None
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.wurzel, True)

    def test_gebaut_ohne_fehler_und_ohne_private_daten(self):
        self.assertEqual(self.ergebnis["fehler"], [])
        self.assertGreater(self.ergebnis["antworten"], 40)
        self.assertLess(self.ergebnis["groesse_mb"], 40)
        for datei in ("index.html", "tv.html", "eltern.html", "demo/demo-shim.js", "demo/demo-daten.json", "demo/LIESMICH.md"):
            self.assertTrue(os.path.isfile(os.path.join(self.ziel, datei)), datei)
        self.assertFalse(os.path.exists(os.path.join(self.ziel, "handbuch.pdf")))
        dateien = [os.path.relpath(os.path.join(w, n), self.ziel) for w, _, ns in os.walk(self.ziel) for n in ns]
        self.assertEqual([d for d in dateien if d.startswith(("icons/", "bilder/privat"))], [])
        funde = pruefe_privat.pruefe(dateien, pruefe_privat.private_werte(), basis=self.ziel)
        self.assertEqual(funde, [])
        with open(os.path.join(self.ziel, "demo", "demo-daten.json"), encoding="utf-8") as f:
            daten = f.read()
        self.assertNotIn("482913", daten)                               # die PIN der Aufnahme
        self.assertTrue(all(k.split(" ", 1)[1].startswith("/api/") for k in __import__("json").loads(daten)))

    def test_fernseher_mein_tag_und_eltern(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1500, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.on("console", lambda m: fehler.append(m.text) if m.type == "error" and "AudioContext" not in m.text else None)
            s.goto(self.url)
            tv = s.frame_locator("#tv")
            tv.locator(".kachel").first.wait_for(timeout=15000)
            s.wait_for_timeout(3000)                                       # die laufende Routine öffnet sich nicht von selbst
            self.assertEqual(tv.locator(".overlay").count(), 0, "die Demo beginnt mit der Startseite")
            vorher = tv.locator(".kachel").count()
            self.assertGreaterEqual(vorher, 6)
            rahmen = s.frame(url=lambda u: u.endswith("tv.html"))
            self.assertIn("mia", rahmen.inner_text("#gruss").lower())          # „Bühne“ schreibt groß
            # 9.0.13: Schau-Kacheln zeigen Bild und Erklärung, darunter steht die Übersicht mit GitHub- und Spendenlink
            ids = rahmen.evaluate("() => FernsehFranzi.zustand.alle.map((a) => a.id)")
            self.assertEqual([i for i in demo_bauen.SCHAU_IDS if i not in ids], [])
            self.assertTrue(rahmen.evaluate("() => FernsehFranziDemo.schau('archiv-video')"))
            rahmen.wait_for_selector(".demo-schau img")
            erstes = rahmen.get_attribute(".demo-schau img", "src")
            s.wait_for_timeout(100)
            s.click("[data-taste=ArrowRight]")
            self.assertNotEqual(rahmen.get_attribute(".demo-schau img", "src"), erstes)
            s.click("[data-taste=Escape]")
            self.assertEqual(rahmen.locator(".demo-schau").count(), 0)
            self.assertEqual(s.locator(".gitter button").count(), len(demo_bauen.SCHAU))
            for link in ("https://github.com/bussdee/fernsehfranzi", "https://paypal.me/bussdee"):
                self.assertEqual(s.locator("a[href='%s']" % link).count(), 1)
            # Mein Tag: abhaken bleibt nach dem Neuladen
            rahmen.evaluate("() => { location.hash = '#spiel-meintag'; location.reload(); }")
            s.wait_for_timeout(2500)
            rahmen = s.frame(url=lambda u: u.endswith("tv.html"))
            rahmen.wait_for_selector(".overlay")
            s.click("[data-taste=Enter]")                                 # Fernbedienung der Rahmenseite: OK
            s.wait_for_timeout(800)
            self.assertIn("1 von 3", rahmen.inner_text(".overlay"))
            rahmen.evaluate("location.reload()")
            s.wait_for_timeout(2500)
            rahmen = s.frame(url=lambda u: u.endswith("tv.html"))
            rahmen.evaluate("() => { location.hash = '#spiel-meintag'; location.reload(); }")
            s.wait_for_timeout(2500)
            rahmen = s.frame(url=lambda u: u.endswith("tv.html"))
            rahmen.wait_for_selector(".overlay")
            self.assertIn("1 von 3", rahmen.inner_text(".overlay"))
            s.click("[data-taste=Escape]")
            # Elternbereich: anmelden (jede PIN), Speichern sonst abgelehnt
            s.click("#eltern")
            s.wait_for_timeout(1500)
            e = s.frame(url=lambda u: "eltern.html" in u)
            e.click("button:has-text('Anmelden')")
            e.wait_for_selector(".eh-leiste", timeout=10000)
            abgelehnt = e.evaluate("() => fetch('/api/eltern/einstellungen', {method: 'POST', body: JSON.stringify({einstellungen: {name: 'X'}})}).then((a) => a.status)")
            self.assertEqual(abgelehnt, 403)
            # Kachel ausblenden (wie der Schalter der App-Liste) -> der Fernseher lädt neu und zeigt eine weniger
            e.evaluate("() => fetch('/api/eltern/einstellungen', {method: 'POST', body: JSON.stringify({einstellungen: {spielzimmer: {'spiel-konto': {aktiv: false}}}})})")
            s.wait_for_timeout(3000)
            tv.locator(".kachel").first.wait_for(timeout=15000)
            ids = s.frame(url=lambda u: u.endswith("tv.html")).evaluate("() => FernsehFranzi.zustand.alle.map((a) => a.id)")
            self.assertNotIn("spiel-konto", ids)
            s.click("#zurueck")                                            # Demo zurücksetzen: wieder da
            s.wait_for_timeout(3000)
            tv.locator(".kachel").first.wait_for(timeout=15000)
            ids = s.frame(url=lambda u: u.endswith("tv.html")).evaluate("() => FernsehFranzi.zustand.alle.map((a) => a.id)")
            self.assertIn("spiel-konto", ids)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
