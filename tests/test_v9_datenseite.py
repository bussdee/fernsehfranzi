"""v9 P15: Datenseite - die Angaben folgen den Einstellungen, verraten nichts Geheimes und kennen jede Adresse im Server."""
import glob
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import datenseite, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
KEINE_DIENSTE = {"paypal.me", "wa.me", "github.com",    # 9.3.2: nur Links auf „Unterstützen & Weitersagen“, kein Abruf
                 "link.amazon",       # nur ein Link zum Buch auf der Eltern-Seite (9.0.8)
                 "www.w3.org",                        # Namensraum für SVG, kein Abruf
                 "search.yahoo.com"}                  # 10.0: Namensraum für Bilder im RSS-Feed, kein Abruf


class Stand(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.mkdtemp(prefix="ff-ds-")
        self.addCleanup(shutil.rmtree, self.o, True)
        self.hub = neuer_hub(self.o, Uhr(MITTWOCH))

    def dienst(self, kennung):
        return next(d for d in datenseite.stand(self.hub)["dienste"] if d["id"] == kennung)

    def test_jeder_dienst_ist_beschrieben(self):
        dienste = datenseite.stand(self.hub)["dienste"]
        self.assertEqual({d["id"] for d in dienste}, set(datenseite.DIENST_ADRESSEN))
        for d in dienste:
            self.assertTrue(all(d[f] for f in ("name", "wohin", "was", "wann", "seite")), d)

    def test_jede_adresse_im_code_ist_bekannt(self):
        bekannt = {a for adressen in datenseite.DIENST_ADRESSEN.values() for a in adressen} | KEINE_DIENSTE
        for pfad in glob.glob(os.path.join(REPO, "server", "fernsehfranzi", "*.py")) + glob.glob(os.path.join(REPO, "web", "js", "**", "*.js"), recursive=True):
            with open(pfad, encoding="utf-8") as f:
                fremd = set(re.findall(r"https?://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,})", f.read())) - bekannt
            self.assertEqual({h for h in fremd if not re.search(r"(^|\.)(example|beispiel)\.|\.(local|box|lan)$", h)}, set(), pfad)

    def test_schalter_wirken(self):
        self.assertFalse(self.dienst("telegram")["an"])
        self.assertFalse(self.dienst("wetter")["an"])
        self.hub.einstellungen["telegram"] = {"aktiv": True, "token": "123:geheimer-schluessel", "eltern_token": "456:auch-geheim"}
        self.hub.einstellungen["wetter"] = {"aktiv": True, "ort": {"name": "Musterstadt", "lat": 50.0, "lon": 8.0}}
        self.hub.einstellungen["update"] = {"aktiv": False}
        self.assertTrue(self.dienst("telegram")["an"])
        self.assertTrue(self.dienst("wetter")["an"])
        self.assertFalse(self.dienst("update")["an"])
        self.hub.einstellungen["telegram"]["aktiv"] = False
        self.assertFalse(self.dienst("telegram")["an"])

    def test_nichts_geheimes_in_der_antwort(self):
        self.hub.einstellungen["telegram"] = {"aktiv": True, "token": "123:geheimer-schluessel", "eltern_token": "456:auch-geheim"}
        self.hub.einstellungen["metadaten"] = {"tmdb": "0123456789abcdef0123456789abcdef"}
        self.hub.einstellungen["archiv"] = {"video": {"ordner": "https://nas.fritz.box/share/GeheimerLink"}}
        with open(os.path.join(self.o, "post-konto.json"), "w", encoding="utf-8") as f:
            json.dump({"aktiv": True, "imap_host": "imap.example.org", "smtp_host": "smtp.example.org", "benutzer": "mia-post", "passwort": "streng-geheim"}, f)
        text = json.dumps(datenseite.stand(self.hub), ensure_ascii=False)
        for geheim in ("geheimer-schluessel", "auch-geheim", "0123456789abcdef", "GeheimerLink", "streng-geheim", "mia-post"):
            self.assertNotIn(geheim, text)
        self.assertTrue(self.dienst("tmdb")["an"])
        self.assertIn("imap.example.org", self.dienst("post")["wohin"])
        self.assertIn("nas.fritz.box (im Heimnetz)", self.dienst("ordner")["wohin"])

    def test_heimnetz_erkennen(self):
        for host in ("nas", "nas" + ".local", "nas.fritz.box", "127.0.0.1", "::1"):
            self.assertTrue(datenseite.im_haus(host), host)
        for host in ("", "example.org", "8.8.8.8", "fritz.box.example.org"):
            self.assertFalse(datenseite.im_haus(host), host)

    def test_gespeichert_folgt_den_dateien(self):
        def da():
            return next(g["da"] for g in datenseite.stand(self.hub)["gespeichert"] if g["titel"] == "Kalender")
        pfad = os.path.join(self.o, "kalender.json")
        if os.path.exists(pfad):
            os.remove(pfad)
        self.assertFalse(da())
        with open(pfad, "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertTrue(da())


class Seite(unittest.TestCase):
    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-dsb-")
        self.addCleanup(shutil.rmtree, o, True)
        self.hub = neuer_hub(o, Uhr(MITTWOCH))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        s = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(o, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.basis = "http://127.0.0.1:%d" % s.server_address[1]

    def test_nur_mit_anmeldung(self):
        with self.assertRaises(urllib.error.HTTPError) as f:
            urllib.request.urlopen(self.basis + "/api/eltern/datenseite", timeout=5)
        self.assertIn(f.exception.code, (401, 403))
        f.exception.close()
        with urllib.request.urlopen(self.basis + "/lizenzen.json", timeout=5) as a:
            self.assertIn("keine Rechtsberatung", json.load(a)["hinweis"])

    @unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
    def test_beide_seiten_im_browser(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s, fehler, fremd = b.new_page(viewport={"width": 390, "height": 844}), [], []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.on("console", lambda m: fehler.append(m.text) if m.type in ("error", "warning") else None)
            s.on("request", lambda r: fremd.append(r.url) if not r.url.startswith((self.basis, "data:", "blob:")) else None)
            s.goto(self.basis + "/")
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.evaluate("location.hash = '#mehr/daten'")
            s.wait_for_selector("text=Was gespeichert ist")
            s.click("text=Sicherung laden oder einspielen")          # 9.3.2: nur noch an einem Ort, von hier ein Tipp entfernt
            s.wait_for_selector("text=Sicherung herunterladen")
            s.evaluate("location.hash = '#mehr/daten'")
            s.wait_for_selector("text=Was gespeichert ist")
            self.assertNotIn("Alles löschen", s.inner_text("main"))
            self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth"), 390)
            s.evaluate("location.hash = '#mehr/ueber'")
            s.wait_for_selector("text=Danke und Quellen")
            text = s.inner_text("main")
            for muss in ("not endorsed, certified, or otherwise approved by TMDB", "Open-Meteo.com", "Bakhturina", "keine Rechtsberatung"):
                self.assertIn(muss, text)
            self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth"), 390)
            for ziel in s.evaluate("[...document.querySelectorAll('main a[href^=\"/\"]')].map((a) => a.getAttribute('href'))"):
                self.assertEqual(s.request.get(self.basis + ziel).status, 200, ziel)
            b.close()
            self.assertEqual((fehler, fremd), ([], []))


if __name__ == "__main__":
    unittest.main()
