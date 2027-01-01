"""8.0.209: Bereich „Netzwerk“ (Klassenkiste, Kinderwelten, Familienradar) und das Ausflugs-Radar am Fernseher.
Das Radar liest nur die öffentliche Schnittstelle /api/locations; im Test liefert ein Platzhalter die Orte."""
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

from fernsehfranzi import katalog, radar, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 14, 15, 0)
ORTE = {"count": 3, "locations": [
    {"id": 1, "name": "Wasserspielplatz", "slug": "wasserspielplatz", "url": "https://radar.familienfabrik.at/ort/wasserspielplatz",
     "category": "Spielplatz", "icon": "🛝", "district": "Innenstadt", "tags": ["kostenlos", "Wickeltisch"], "age": "2–10 Jahre"},
    {"id": 2, "name": "Aquarium", "slug": "aquarium", "url": "https://radar.familienfabrik.at/ort/aquarium",
     "category": "Museum", "icon": "🐠", "district": "Hafen", "tags": ["regentauglich"], "age": ""},
    {"id": 3, "name": "Böse", "slug": "../x", "url": "https://anders.example/ort/x", "category": "x"},
]}


def neuer(ordner, aktiv=True):
    hub = neuer_hub(ordner, Uhr(JETZT))
    hub.einstellungen["radar"] = {"aktiv": aktiv}
    wege = []
    hub.radar._holer = lambda weg: (wege.append(weg), ORTE)[1]
    return hub, wege


class Radar(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80209-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_orte_gefiltert_und_sauber(self):
        hub, wege = neuer(self.ordner)
        orte = hub.radar.orte("alle")
        self.assertEqual([o["name"] for o in orte], ["Aquarium", "Wasserspielplatz"])   # fremde Adresse fällt weg, sortiert
        hub.radar.orte("regen")
        self.assertEqual(wege, ["/api/locations", "/api/locations?regen=1"])
        hub.radar.orte("alle")                                                          # aus dem Zwischenspeicher
        self.assertEqual(len(wege), 2)
        o = hub.radar.ort_mit_qr("aquarium")
        self.assertTrue(o["qr"].startswith("<svg"))
        with self.assertRaises(ValueError):
            hub.radar.orte("boese")
        with self.assertRaises(ValueError):
            hub.radar.ort_mit_qr("gibts-nicht")

    def test_aus_und_stadtteil(self):
        hub, wege = neuer(self.ordner, aktiv=False)
        with self.assertRaises(ValueError):
            hub.radar.orte()
        hub.einstellungen["radar"] = {"aktiv": True, "stadtteil": "St. Lorenz"}
        hub.radar.orte("kostenlos")
        self.assertEqual(wege, ["/api/locations?kostenlos=1&stadtteil=St.%20Lorenz"])
        with self.assertRaises(ValueError):
            radar.pruefe({"aktiv": "ja"})
        with self.assertRaises(ValueError):
            radar.pruefe({"aktiv": True, "fremd": 1})

    def test_netz_fehler_freundlich(self):
        hub, _ = neuer(self.ordner)

        def kaputt(weg):
            raise OSError("weg")
        hub.radar._holer = kaputt
        with self.assertRaisesRegex(ValueError, "nicht erreichbar"):
            hub.radar.orte()
        self.assertIn("nicht erreichbar", hub.radar.zusammenfassung()["fehler"])

    def test_bereich_netzwerk(self):
        self.assertEqual(katalog.bereich({"id": "klassenkiste", "typ": "web", "start": "https://klassenkiste.eu/"}), "netzwerk")
        self.assertEqual(katalog.bereich({"id": "x", "typ": "web", "start": "https://seite.example/"}), "internet")
        hub, _ = neuer(self.ordner)
        ids = [k["id"] for k in hub.kacheln()]
        self.assertIn("spiel-radar", ids)
        hub.einstellungen["radar"] = {"aktiv": False}
        self.assertNotIn("spiel-radar", [k["id"] for k in hub.kacheln()])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def test_radar_seite_und_netzwerk_bereich(self):
        ordner = tempfile.mkdtemp(prefix="ff-80209-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, _ = neuer(ordner)
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto("http://127.0.0.1:%d/" % srv.server_address[1])
            s.wait_for_selector(".kachel[data-id=ordner-netzwerk]")
            self.assertEqual(s.locator(".kachel[data-id=ordner-retro]").count(), 0)     # 8.0.208: Retro gibt es nicht mehr
            for ordner, app in (("netzwerk", "kinderwelten"), ("netzwerk", "spiel-radar")):      # 9.3.2
                s.evaluate("(id) => { FernsehFranzi.zuhause(); document.querySelector(`.kachel[data-id=ordner-${id}]`).click(); }", ordner)
                s.wait_for_selector(".kachel[data-id=%s]" % app)
            s.evaluate("document.querySelector('.kachel[data-id=spiel-radar]').click()")
            s.wait_for_selector(".seite-eintrag")
            self.assertIn("Aquarium", s.inner_text(".seite-liste"))
            s.keyboard.press("Enter")
            s.wait_for_selector(".radar-karte svg")
            self.assertIn("Aquarium", s.inner_text(".radar-name"))
            s.keyboard.press("Escape")
            s.wait_for_selector(".seite-liste")
            for _ in range(3):
                s.keyboard.press("ArrowRight")
            s.keyboard.press("Enter")                                                    # Überrasch mich
            s.wait_for_selector(".radar-karte")
            self.assertEqual(fehler, [])
            b.close()


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Eltern(unittest.TestCase):
    def test_hauptschalter_je_projekt(self):
        ordner = tempfile.mkdtemp(prefix="ff-80209-el-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, _ = neuer(ordner, aktiv=False)
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            q = b.new_page(viewport={"width": 390, "height": 844})
            fehler = []
            q.on("pageerror", lambda e: fehler.append(str(e)))
            q.goto("http://127.0.0.1:%d/" % server.server_address[1])
            q.fill(".eh-pin", "482913")
            q.click("text=Anmelden")
            q.wait_for_selector(".eh-leiste, .eh-menue")
            schalter = lambda: q.locator(".eh-app-leiste-zeile").first.locator(".eh-schalter, [role=switch], input[type=checkbox]").first
            q.evaluate("location.hash='#online'")
            q.wait_for_selector("text=Andere Projekte, eigene Webseiten")
            q.evaluate("location.hash='#online/radar'")
            q.wait_for_selector("text=Was ist das Familienradar")
            schalter().click()
            q.wait_for_timeout(800)
            self.assertTrue(hub.einstellungen["radar"]["aktiv"])
            q.evaluate("location.hash='#online/schule'")
            q.wait_for_selector("text=Was ist die Klassenkiste")
            self.assertEqual(q.get_attribute("a:has-text('Kostenlos registrieren')", "href"), "https://klassenkiste.eu/registrieren?rolle=eltern")
            schalter().click()
            q.wait_for_timeout(800)
            q.evaluate("location.hash='#mehr/danke'")
            q.wait_for_selector("text=Mit PayPal spenden")
            q.click("text=Link kopieren")
            q.wait_for_selector("text=Link kopiert")
            self.assertFalse(next(a for a in hub.katalog if a["id"] == "klassenkiste").get("aktiv", True))
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
