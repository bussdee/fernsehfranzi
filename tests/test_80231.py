"""8.0.231: Elternbereich-Aussehen – App-Listen nicht mehr in schmale Kachelspalten gezwängt, Anmeldung mittig,
Übersichten weiter als Kacheln, „Heute“ mit Abständen."""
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

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Aussehen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-80231-")
        hub = neuer_hub(cls.ordner, Uhr(datetime(2026, 12, 15, 15)))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        cls.server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self, pw, breite, hoehe=900):
        b = pw.chromium.launch()
        q = b.new_page(viewport={"width": breite, "height": hoehe})
        q.goto(self.url)
        q.wait_for_selector(".eh-anmelden")
        return q

    def anmelden(self, q):
        q.fill(".eh-pin", PIN)
        q.click("text=Anmelden")
        q.wait_for_selector(".eh-leiste")

    def test_pc(self):
        with sync_playwright() as pw:
            q = self.seite(pw, 1440)
            r = q.evaluate("(() => { const r = document.querySelector('.eh-anmelden').getBoundingClientRect(); return [r.left, r.right, r.width]; })()")
            self.assertAlmostEqual((r[0] + r[1]) / 2, 720, delta=4, msg="Anmeldekarte mittig")
            self.assertGreater(r[2], 300)
            self.anmelden(q)
            # App-Gruppen: jede Zeile breit, Text waagerecht (Fehler 8.0.230: Gruppe als Kachelraster)
            q.evaluate("location.hash='#apps'")
            q.wait_for_selector(".eh-bereich-karte")
            self.assertGreater(q.locator(".eh-bereich-raster").bounding_box()["width"], 700, "Bereichskarten über die ganze Breite")
            n = q.locator(".eh-bereich-karte").count()
            for i in range(n):
                q.evaluate("location.hash='#apps'")
                q.wait_for_selector(".eh-bereich-karte")
                q.locator(".eh-bereich-karte").nth(i).click()
                q.wait_for_timeout(300)
                breiten = q.evaluate("[...document.querySelectorAll('.eh-app-zeile')].map(z => z.getBoundingClientRect().width)")
                for w in breiten:
                    self.assertGreater(w, 500, "App-Zeile zu schmal (Bereich %d)" % i)
                namen = q.evaluate("[...document.querySelectorAll('.eh-app-name b')].map(b => [b.getBoundingClientRect().width, b.getBoundingClientRect().height])")
                for w, h in namen:
                    self.assertLess(h, 3 * w + 40, "App-Name senkrecht umgebrochen")
            # Übersicht bleibt Kachelraster
            q.evaluate("location.hash='#regeln'")
            q.wait_for_selector(".eh-uebersicht")
            self.assertEqual(q.evaluate("getComputedStyle(document.querySelector('.eh-uebersicht')).display"), "grid")
            # Heute: Abstand zwischen den Blöcken
            q.evaluate("location.hash='#heute'")
            q.wait_for_selector(".seite-heute .eh-stand")
            self.assertEqual(q.evaluate("getComputedStyle(document.querySelector('.seite-heute')).rowGap"), "14px")

    def test_handy(self):
        with sync_playwright() as pw:
            q = self.seite(pw, 390, 844)
            box = q.locator(".eh-anmelden").bounding_box()
            self.assertLessEqual(box["x"] + box["width"], 390)
            self.anmelden(q)
            q.evaluate("location.hash='#apps'")
            q.locator(".eh-bereich-karte").first.click()
            q.wait_for_selector(".eh-app-zeile")
            for w in q.evaluate("[...document.querySelectorAll('.eh-app-zeile')].map(z => z.getBoundingClientRect().width)"):
                self.assertGreater(w, 300)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class NachtwacheAufSchlafseite(unittest.TestCase):
    """Zur Nachtruhe wechselt der Fernseher auf schlaf.html. Die Lärm-Wache lief nur auf der Startseite und hörte dort auf
    (TV-Log 14.12.2026: Messung bis 21:10, Schlafseite 21:11, erst 00:05 wieder). Jetzt misst sie auch auf der Schlafseite."""

    def test_schlafseite_misst_und_meldet(self):
        from fernsehfranzi import franzi
        ordner = tempfile.mkdtemp(prefix="ff-80231n-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(datetime(2026, 12, 14, 23, 0))
        hub = neuer_hub(ordner, uhr)
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "laerm": True}})
        hub.franzi_zustand = franzi.neu(uhr.jetzt)
        self.assertTrue(hub.franzi_laerm_an())
        self.assertTrue(hub.nachts_aus("Test"))         # Fernseher aus: die Schlafseite bleibt stehen
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        meldungen, fehler = [], []
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                         "--autoplay-policy=no-user-gesture-required"])
            q = b.new_page()
            q.on("pageerror", lambda e: fehler.append(str(e)))
            q.on("request", lambda r: meldungen.append(r.method) if r.url.endswith("/api/franzi/laerm") else None)
            q.clock.install()
            q.goto("http://127.0.0.1:%d/schlaf.html" % server.server_address[1])
            q.wait_for_timeout(500)
            q.clock.run_for(21000)                       # erste Frage nach 20 s
            q.wait_for_timeout(2500)                     # Mikro öffnen (echte Zeit)
            for _ in range(70):                          # eine Minute messen
                q.clock.run_for(1000)
                q.wait_for_timeout(20)
            q.wait_for_timeout(800)
            self.assertTrue(q.url.endswith("/schlaf.html"), "Schlafseite verlassen: " + q.url)
            b.close()
        self.assertEqual(fehler, [])
        self.assertIn("GET", meldungen, "Schlafseite fragt nicht nach der Lärm-Wache")
        self.assertIn("POST", meldungen, "Schlafseite meldet keine Minute")


class KlassenkisteAusfall(unittest.TestCase):
    """15./16.12.2026: Um 00:01 kam „Morgen fällt die 2. Stunde aus · Morgen fällt die 3. Stunde aus …“ - gemeint war
    Donnerstag 17.12., gelesen wurde Mittwoch. Jetzt: Wochentag, Datum, Stunden zusammengefasst, Fächer."""

    def test_ein_satz_mit_datum_und_faechern(self):
        sys.path.insert(0, os.path.join(REPO, "server"))
        from fernsehfranzi import schule
        stunden = {"2026-12-17": [{"nr": n, "fach": f} for n, f in ((2, "Kunst"), (3, "Musik"), (4, "Deutsch"), (5, "Sachunterricht"))]}
        texte = [t for _, t in schule.ausfall_texte(["2026-12-17:%d:aus" % n for n in (2, 3, 4, 5)] + ["2026-12-17:6:anders"], stunden)]
        self.assertEqual(texte[0], "Donnerstag, 17.12.: 2.–5. Stunde fallen aus (Kunst, Musik, Deutsch, Sachunterricht)")
        self.assertEqual(texte[1], "Donnerstag, 17.12.: 6. Stunde ändert sich (Vertretung oder anderer Raum)")
        self.assertNotIn("orgen", " ".join(texte))
        self.assertEqual(schule.ausfall_texte(["2026-12-18:3:aus", "2026-12-18:5:aus"], {}),
                         [("ausfall", "Freitag, 18.12.: 3. und 5. Stunde fallen aus")])
