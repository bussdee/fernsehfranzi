"""Startseite 3.0 im Headless-Chromium gegen einen echten Server 3.0 (Systemaufrufe als Attrappe).

Der Server läuft auf 127.0.0.1:8765 (wie auf dem Gerät), damit die Herkunftsprüfung echt greift.
"""
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def port_frei(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class Startseite3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-ui3-")
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--enable-spatial-navigation", "--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self):
        # bypass_csp: die strenge CSP der Startseite verbietet sonst auch die Prüfskripte des Tests
        seite = self.browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
        self.addCleanup(seite.close)
        self.fehler = []
        seite.on("pageerror", lambda e: self.fehler.append(str(e)))
        seite.goto(URL + "/")
        seite.wait_for_selector(".kachel")
        return seite

    def test_kacheln_aus_dem_katalog(self):
        seite = self.seite()
        # 6.0: „Zuhause“ zeigt die Bereiche, die Apps liegen in den Bereichen
        self.assertEqual(seite.locator(".zeile-kacheln.bereiche .kachel .name").all_text_contents(),
                         ["Videothek", "Musik", "Kreativ", "Spiele", "Lernen", "Mein Tag", "Familie", "Geschichten", "Online-Welt"])   # v9: feste Orte; Internet nur mit Inhalt
        namen = seite.evaluate("FernsehFranzi.zustand.alle.map(a => a.name)")
        for name in ("Plex", "Games", "Klassenkiste", "Kinderwelten", "Memory", "Keks-Wache", "Mein Musikstudio"):   # 8.1
            self.assertIn(name, namen)
        seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('plex')")
        self.assertTrue(seite.locator("[data-id=plex] .sperr-symbol img").get_attribute("src").endswith("/2699.png"))   # ⚙️ (8.0.50: als Bild)   # 3.4: Symbol statt Text
        seite.wait_for_function("document.getElementById('restzeit').textContent.includes('Minuten')")
        self.assertEqual(self.fehler, [])

    def test_spiel_oeffnen_und_schliessen(self):
        seite = self.seite()
        for _ in range(4):                     # Reihe „Bereiche“ (darüber Lieblinge, vielleicht Weitermachen)
            if seite.locator(".zeile.aktiv .bereiche").count():
                break
            seite.keyboard.press("ArrowDown")
        for _ in range(8):
            if seite.locator(".kachel.gewaehlt[data-id=ordner-spiele]").count():
                break
            seite.keyboard.press("ArrowLeft" if seite.evaluate("FernsehFranzi.zustand.spalte") > 2 else "ArrowRight")
        seite.keyboard.press("Enter")          # Bereich öffnen: Memory steht vorne (8.1)
        seite.wait_for_selector("#pfad:has-text('Spiele')")
        # 8.1: „Games“ steht im eigenen Retro-Bereich (ohne RetroPie gar nicht) - Memory ist vorne
        seite.keyboard.press("Enter")
        seite.keyboard.press("Enter")          # gleich danach: gehört schon dem Spiel (klein, allein)
        seite.wait_for_selector(".memory-feld")
        for _ in range(100):                   # der Start-Auftrag kommt unter Last etwas später beim Server an
            if self.hub.aktuell == "spiel-memory":
                break
            seite.wait_for_timeout(100)
        self.assertEqual(self.hub.aktuell, "spiel-memory")
        seite.keyboard.press("Escape")
        seite.wait_for_selector(".overlay", state="detached")
        seite.keyboard.press("Escape")         # 6.0: STOP führt zurück nach „Zuhause“
        seite.wait_for_selector(".zeile-kacheln.bereiche")
        seite.wait_for_function("true")
        self.assertEqual(self.fehler, [])

    def test_web_app_wird_kiosk_auftrag(self):
        seite = self.seite()
        seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('klassenkiste')")
        seite.locator("[data-id=klassenkiste]").click()
        seite.wait_for_function("document.getElementById('hinweis').textContent.includes('startet')")
        auftraege, _ = self.hub.auftraege_nach(0)
        self.assertIn(("oeffne", "https://klassenkiste.eu/"), [(a["art"], a.get("url")) for a in auftraege])

    def test_elternbereich_erste_pin_und_anmelden(self):
        seite = self.seite()
        seite.evaluate("window.FernsehFranzi.oeffneEltern()")
        seite.wait_for_selector(".pinfeld")
        # erst festlegen, dann wiederholen - jeweils warten, bis die nächste Frage wirklich da ist (unter Last langsamer)
        for frage in ("festlegen", "wiederholen"):
            seite.wait_for_function("t => (document.querySelector('.overlay h2')?.textContent || '').includes(t)", arg=frage)
            for ziffer in "482913":
                seite.keyboard.press(ziffer)
            seite.keyboard.press("Enter")
        # 8.0.79: nach der ersten PIN gleich angemeldet - die Einrichtung startet; STOP = „Später“ -> Elternbereich
        seite.wait_for_function("(document.querySelector('.overlay h2')?.textContent || '').includes('Einrichtung')")
        seite.keyboard.press("Escape")
        seite.wait_for_function("document.querySelector('.overlay h2').textContent === 'Elternbereich'")
        self.assertIn("+15 Minuten", seite.locator(".overlay").text_content())
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
