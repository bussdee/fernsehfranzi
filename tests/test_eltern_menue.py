"""8.0.271 (finale Runde): Menüstruktur des Elternbereichs.

Jede App/Funktion mit eigenen Inhalten hat einen eigenen Menüeintrag; die App-Liste zeigt nur die gemeinsamen Schalter
und verlinkt mit „Einstellungen ›“ dorthin. Symbole sind im Menü eindeutig. Die Suche findet Einträge und Apps.
"""
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest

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


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Quelltext(unittest.TestCase):
    def test_keine_inhalte_mehr_auf_app_seiten(self):
        js = lies("web", "js", "eltern-apps.js")
        self.assertNotIn("function appInhalt", js)                     # keine versteckten Detailseiten mehr
        self.assertNotIn("function verweis(", js)
        self.assertIn("Einstellungen ›", js)

    def test_alte_lesezeichen(self):
        js = lies("web", "js", "eltern-handy.js")
        for alt in ("abend:", "bilder:", "huepfen:", "filme:", "musik:"):
            self.assertIn(alt, js[js.index("const ALTE_SEITEN"):js.index("const ERWEITERT")])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Menue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-menue-")
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        cls.server = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "zeichnungen"), ("127.0.0.1", 0))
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

    def anmelden(self, breite=1600, hoehe=900, handy=False):
        s = self.browser.new_page(viewport={"width": breite, "height": hoehe}, is_mobile=handy, has_touch=handy)
        self.addCleanup(s.close)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.on("console", lambda m: m.type == "error" and self.fehler.append(m.text))
        s.goto(self.url)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        return s

    def menue(self, s):
        """Alle Menüeinträge aus dem Menü (#menue): [(href, symbol, titel)]"""
        s.evaluate("location.hash='#menue'")
        s.wait_for_selector(".eh-menue-gruppe")
        s.evaluate("document.querySelectorAll('details.eh-menue-gruppe').forEach(d => d.open = true)")
        return s.evaluate("""[...document.querySelectorAll('.eh-menue-gruppe > summary, .eh-menue-kopf, .eh-menue-gruppe a.eh-menue-punkt')]
          .map(a => [a.getAttribute('href') || '', a.querySelector('span')?.textContent || '', a.querySelector('b')?.textContent || ''])""")

    def test_symbole_eindeutig_und_jeder_eintrag_ohne_fehler(self):
        s = self.anmelden()
        eintraege = self.menue(s)
        symbole = [e[1] for e in eintraege]
        doppelt = sorted({x for x in symbole if symbole.count(x) > 1})
        self.assertEqual(doppelt, [], "doppelte Symbole im Menü")
        for href, _, titel in eintraege:
            if "/" not in href:
                continue
            s.evaluate("h => { location.hash = h; }", href)
            s.wait_for_selector(".eh-abschnitt.offen .eh-abschnitt-inhalt")
            self.assertEqual(s.inner_text(".eh-seitenkopf h2"), titel)
            text = s.inner_text("main")
            self.assertIsNone(re.search(r"\b(null|undefined|NaN)\b|\[object", text), href)
        self.assertEqual(self.fehler, [])

    def test_jede_app_mit_inhalten_hat_einen_menueeintrag(self):
        """Die Apps, die früher Inhalte auf ihrer Detailseite hatten, verlinken jetzt auf ihren Menüeintrag."""
        s = self.anmelden()
        erwartet = {"youtube": "youtube", "spiel-musikstudio": "kreativ", "spiel-lernen": "lernquiz", "spiel-konto": "belohnungen",
                    "spiel-handys": "handyspiele",
                    "spiel-wetter": "wetter", "spiel-schule": "schule", "spiel-kinderwelten": "kinderwelten", "spiel-radar": "radar",
                    "spiel-news": "news", "spiel-fotoalbum": "fotoalbum", "spiel-malen": "malen", "gute-nacht": "hoerbuecher",
                    "spiel-wecker": "wecker", "spiel-hilfe": "telegram", "spiel-bassabenteuer": "bass_fortschritt", "spiel-lieder": "lieder",
                    "spiel-meintag": "meintag", "spiel-franzi": "franzi", "spiel-nachrichten": "post", "spiel-gestalten": "design",
                    "archiv-video": "videothek", "archiv-musik": "musik", "spiel-huepfen": "huepfen_level", "spiel-insel": "grosse_spiele", "spiel-fit": "grosse_spiele", "spiel-schatzkiste": "schatzkiste"}
        geprueft = 0
        for app, bereich in erwartet.items():
            s.evaluate("id => { location.hash = '#apps/' + id; }", app)
            s.wait_for_timeout(200)
            if not s.locator(".eh-detail-kopf").count():       # Kachel gibt es in diesem Stand nicht
                continue
            geprueft += 1
            knopf = s.locator(".eh-zum-menue")
            self.assertEqual(knopf.count(), 1, app)
            knopf.click()
            s.wait_for_selector(".eh-abschnitt.offen[data-bereich=%s]" % bereich)
            # oben im Menüeintrag: die Kachel mit Schalter und Weg zurück zu „Zeit & Regeln“
            self.assertTrue(s.locator(".eh-app-leiste .eh-app-link", has_text="Zeit & Regeln").count(), app)
        self.assertGreaterEqual(geprueft, 20)
        self.assertEqual(self.fehler, [])

    def test_app_liste_nur_gemeinsame_schalter_mit_link(self):
        s = self.anmelden(390, 844, handy=True)
        s.evaluate("location.hash = '#apps/bereich-lernen'")
        s.wait_for_selector(".eh-app-zeile")
        zeile = s.locator(".eh-app-zeile[data-app=spiel-lernen]")
        link = zeile.locator(".eh-app-link", has_text="Einstellungen")
        self.assertEqual(link.count(), 1)
        link.click()
        s.wait_for_selector(".eh-abschnitt.offen[data-bereich=lernquiz]")
        self.assertIn("#lernen/lernquiz", s.evaluate("location.hash"))
        s.evaluate("location.hash = '#apps/bereich-spiele'")
        s.wait_for_selector(".eh-app-zeile")
        self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(self.fehler, [])

    def test_suche_findet_eintraege_und_apps(self):
        for handy in (False, True):
            s = self.anmelden(390 if handy else 1600, 844 if handy else 900, handy)
            if handy:
                s.evaluate("location.hash = '#menue'")
                s.wait_for_selector(".eh-inhalt .eh-menue-suche")
                feld = s.locator(".eh-inhalt .eh-menue-suche")
            else:
                feld = s.locator(".eh-leiste .eh-menue-suche")
            feld.fill("englisch")
            s.wait_for_selector(".eh-such-treffer:not([hidden]) .eh-menue-punkt")
            s.locator(".eh-such-treffer .eh-menue-punkt", has_text="Lernort").first.click()
            s.wait_for_selector(".eh-abschnitt.offen[data-bereich=lernquiz]")
            if not handy:
                s.locator(".eh-leiste .eh-menue-suche").fill("Keks")
                s.wait_for_selector(".eh-such-treffer:not([hidden]) .eh-menue-punkt")
                s.locator(".eh-such-treffer .eh-menue-punkt", has_text="Keks-Wache").first.click()
                s.wait_for_selector(".eh-detail-kopf")
                s.locator(".eh-leiste .eh-menue-suche").fill("xyzq")
                s.wait_for_selector(".eh-such-leer")
        self.assertEqual(self.fehler, [])

    def test_alte_adressen_fuehren_weiter(self):
        s = self.anmelden()
        for alt, bereich in (("#regeln/abend", "wecker"), ("#familie/bilder", "fotoalbum"), ("#huepfen", "huepfen_level"),
                             ("#youtube", "youtube"), ("#lernen/retro", "retro"), ("#franzi/belohnungen/andenken", "andenken"), ("#franzi/belohnungen/schatzkiste", "schatzkiste"), ("#regeln/internet", "internet"), ("#mehr/extras/news", "news"), ("#lernen/schule", "schule"), ("#lernen/witze", "witze")):
            s.evaluate("h => { location.hash = h; }", alt)
            s.wait_for_selector(".eh-abschnitt.offen[data-bereich=%s]" % bereich)


if __name__ == "__main__":
    unittest.main()
