"""9.0: Maus und Touchpad (web/js/zeiger.js) und die Tasten des Joypads auf den eigenen Seiten.

Kein Weg endet mit dem Zeiger in einer Sackgasse: hinein per Klick, zurück mit dem Knopf am Rand, „STOP“ in der Hilfezeile oder der
rechten Maustaste. Listen aus 8.x, die nur Pfeile kennen, lassen sich anklicken. Fernbedienung und Joypad sehen vom Knopf nichts.

Historie: entstanden mit 9.0.
"""
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
from fernsehfranzi import web  # noqa: E402
import bildschirmfotos  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

OFFEN = "() => FernsehFranzi.zustand.overlay ? FernsehFranzi.zustand.overlay.id : (FernsehFranzi.zustand.ordner || '')"


@unittest.skipUnless(sync_playwright, "Playwright fehlt")
class Zeiger(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9-zeiger-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = bildschirmfotos.beispiel_hub(self.ordner)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.browser = self.pw.chromium.launch()
        self.addCleanup(self.browser.close)
        self.p = self.browser.new_context(viewport={"width": 1280, "height": 720}, bypass_csp=True).new_page()
        self.fehler = []
        self.p.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.p.goto(URL)
        self.p.wait_for_function("window.FernsehFranzi?.startMs")
        self.p.wait_for_timeout(700)

    def tearDown(self):
        self.assertEqual(self.fehler, [])

    def warte(self, was):
        self.p.wait_for_function("(w) => (%s)() === w" % OFFEN, arg=was, timeout=5000)

    def hinein(self, bereich, app):
        self.p.click('[data-id="ordner-%s"]' % bereich)
        self.warte(bereich)
        self.p.click('[data-id="%s"]' % app)
        self.warte(app)
        self.p.wait_for_timeout(300)

    def test_hinein_und_wieder_heraus_nur_mit_dem_zeiger(self):
        self.assertFalse(self.p.is_visible("#zeiger-zurueck"))
        self.p.mouse.move(200, 200)
        self.p.mouse.move(400, 300)
        self.assertFalse(self.p.is_visible("#zeiger-zurueck"), "auf der Startseite gibt es kein Zurück")
        self.hinein("tag", "spiel-kalender")
        self.p.mouse.move(500, 400)
        self.p.click("#zeiger-zurueck")
        self.warte("tag")
        self.p.click('[data-id="spiel-konto"]')                                   # rechte Maustaste
        self.warte("spiel-konto")
        self.p.mouse.click(640, 600, button="right")
        self.warte("tag")
        self.p.click('[data-id="spiel-wecker"]')                                  # „STOP“ in der Hilfezeile
        self.warte("spiel-wecker")
        self.p.wait_for_selector('#overlay-wurzel .hilfe')
        x, y = self.p.evaluate("""() => { const h = document.querySelector('#overlay-wurzel .hilfe'), l = document.createTreeWalker(h, 4);
          for (let n; (n = l.nextNode());) { const i = n.data.indexOf('STOP'); if (i < 0) continue;
            const g = document.createRange(); g.setStart(n, i); g.setEnd(n, i + 4); const r = g.getBoundingClientRect();
            return [r.left + r.width / 2, r.top + r.height / 2]; } }""")
        self.p.mouse.click(x, y)
        self.warte("tag")
        self.p.mouse.move(300, 300)
        self.p.click("#zeiger-zurueck")
        self.warte("")

    def test_klick_waehlt_in_listen_die_nur_pfeile_kennen(self):
        self.hinein("tag", "spiel-konto")
        self.p.click(".ue-karte >> nth=2")
        self.p.wait_for_selector(".kt-pfad:not(:empty)")
        self.p.keyboard.press("Escape")                                           # 9.1: zurück zur Übersicht
        self.p.wait_for_selector(".ue-karte")
        self.p.keyboard.press("Escape")
        self.warte("tag")
        self.p.keyboard.press("Escape")
        self.warte("")
        self.hinein("kreativ", "spiel-gestalten")                                 # 9.1: wohnt jetzt bei „Kreativ“
        vorher = self.p.inner_text(".gestalten-zeile >> nth=0")
        self.p.click(".gestalten-zeile >> nth=0")                                 # „◀ Hügel ▶“ schaltet weiter
        self.p.wait_for_function("(t) => document.querySelector('.gestalten-zeile').innerText !== t", arg=vorher)
        ziel = self.p.locator(".gestalten-zeile:not(.thema)").nth(1)
        name = ziel.inner_text()
        ziel.click()
        self.p.wait_for_function("(t) => document.querySelector('.gestalten-zeile.gewaehlt')?.innerText.split('\\n')[0] === t.split('\\n')[0]", arg=name)

    def test_joypad_und_tastatur_sehen_keinen_knopf_und_kommen_ueberall_heraus(self):
        self.p.mouse.move(200, 200)
        self.p.mouse.move(400, 300)
        self.hinein("tag", "spiel-kalender")
        self.p.mouse.move(420, 320)
        self.assertTrue(self.p.is_visible("#zeiger-zurueck"))
        for taste in ("ArrowRight", "PageDown", "PageUp", "p"):                     # so meldet eingabe.py Steuerkreuz, LT/RT, Start
            self.p.keyboard.press(taste)
        self.assertFalse(self.p.is_visible("#zeiger-zurueck"))
        self.p.keyboard.press("F9")                                               # BACK + Y: Benachrichtigungen, und wieder zu
        self.p.wait_for_function("Boolean(FernsehFranzi.zustand.center)")
        self.p.keyboard.press("Escape")
        self.p.wait_for_function("!FernsehFranzi.zustand.center")
        for _ in range(4):
            if not self.p.evaluate(OFFEN):
                break
            self.p.keyboard.press("Escape")                                       # B
            self.p.wait_for_timeout(300)
        self.assertEqual(self.p.evaluate(OFFEN), "")


if __name__ == "__main__":
    unittest.main()
