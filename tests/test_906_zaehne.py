"""9.0.6: Zahnputz-Helden - Bürste mit TouchPad/Maus, Pfeilen und OK, drei Runden (KAI), Quizfrage, neue Bürsten nach und nach."""
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import web  # noqa: E402
from test_bass_mikro import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

START = """async () => {
  const m = await import("/js/spiele/zaehneputzen.js");
  const box = document.createElement("section"); box.className = "overlay";
  const f = document.createElement("div"); f.className = "fz-spiel"; box.append(f);
  document.getElementById("overlay-wurzel").replaceChildren(box);
  await new Promise((r) => setTimeout(r, 400));
  window.erg = null;
  window.sp = m.zaehnePutzen(f, (e) => { window.erg = e; });
  FernsehFranzi.zustand.overlay = { id: "probe", taste: (t) => window.sp.taste(t), schliesse: () => window.sp.schliesse() };
}"""
MITTE = """() => { const z = window.sp.zustand, r = document.querySelector(".zp-leinwand").getBoundingClientRect(), f = r.width / 1200;
  const q = z.zaehne.flatMap((x) => x.flecken).sort((a, b) => b.rest - a.rest)[0], t = z.teufel[0], p = q.rest > 0 ? q : t || q;
  return [r.left + p.x * f, r.top + p.y * f, f]; }"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Spiel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-906z-")
        cls.hub = hub = neuer_hub(cls.ordner, Uhr(MITTWOCH.replace(hour=16)))
        hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        cls.server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self, vorher="{}"):
        s = self.browser.new_context(viewport={"width": 1920, "height": 1080}).new_page()
        self.addCleanup(s.context.close)
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(fehler, []))
        s.goto(URL + "/")
        s.wait_for_selector(".kachel")
        s.evaluate("(v) => localStorage.setItem('ff-zahnputz', v)", vorher)
        s.evaluate(START)
        s.wait_for_selector(".zp-wahl.gewaehlt")
        return s

    def bild(self, s, name):
        if os.environ.get("FF_BILDER"):
            s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "zahn-%s.png" % name))

    def test_mit_dem_touchpad_durch_alle_drei_runden(self):
        s = self.seite()
        self.bild(s, "wahl")
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")                                  # noch verschlossen: es bleibt bei der Wahl
        self.assertIn("noch 2×", s.inner_text(".zp-satz"))
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        for runde in ("K", "A", "I"):
            s.wait_for_function("(r) => document.querySelector('.zp-schritt.jetzt > b')?.textContent === r", arg=runde, timeout=8000)
            for i in range(400):
                if s.evaluate("window.sp.zustand.phase !== 'putzen'"):
                    break
                x, y, f = s.evaluate(MITTE)
                for dx, dy in ((-28, 0), (0, 22), (28, 0), (0, -22)):
                    s.mouse.move(x + dx * f, y + dy * f)
                    s.wait_for_timeout(30)
                if i == 12:
                    self.bild(s, runde)
            self.assertNotEqual(s.evaluate("window.sp.zustand.phase"), "putzen", runde)
        s.wait_for_selector(".zp-karte", timeout=8000)
        self.assertIn("Wie lange putzt man", s.inner_text(".zp-karte h3"))
        s.keyboard.press("Enter")
        s.wait_for_selector(".zp-wahl.richtig")
        self.bild(s, "quiz")
        s.wait_for_function("() => window.erg", timeout=8000)
        erg = s.evaluate("window.erg")
        self.assertTrue(erg["geputzt"])
        self.assertGreaterEqual(erg["anteil"], 95)
        self.assertEqual(s.evaluate("JSON.parse(localStorage.getItem('ff-zahnputz')).gruendlich"), 1)

    def test_bei_franzi_im_zimmer_mit_franzi_und_abbrechen(self):
        s = self.browser.new_context(viewport={"width": 1920, "height": 1080}).new_page()
        self.addCleanup(s.context.close)
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(URL + "/#spiel-franzi")
        s.wait_for_selector(".fz-raum .fz-figur")
        s.wait_for_selector("text=Zähne putzen", timeout=5000)
        for _ in range(12):
            if "Zähne putzen" in s.inner_text(".seite-eintrag.gewaehlt"):
                break
            s.keyboard.press("ArrowDown")
        s.wait_for_timeout(1500)                                     # kurz nach dem Öffnen zählt OK noch nicht (Schutz vor Doppeldruck)
        s.keyboard.press("Enter")
        s.wait_for_selector(".zp-wahl.gewaehlt", timeout=5000)
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.querySelector('.zp-schritt.jetzt')")
        s.wait_for_timeout(500)
        self.bild(s, "zimmer")
        self.assertGreater(s.locator(".zp-franzi .franzi").bounding_box()["width"], 100)
        vorher = self.hub.diamanten.verdient
        s.keyboard.press("Escape")
        s.wait_for_function("() => !document.querySelector('.zp-wurzel')", timeout=5000)
        self.assertEqual(self.hub.diamanten.verdient, vorher, "abgebrochen: kein Diamant")
        self.assertEqual(fehler, [])

    def test_mit_pfeilen_und_ok_wie_am_joystick(self):
        s = self.seite('{"gruendlich": 5}')
        self.assertEqual(s.locator(".zp-wahl:not(.zu)").count(), 3)
        s.keyboard.press("Enter")
        s.wait_for_function("() => window.sp.zustand.phase === 'putzen'")
        x0 = s.evaluate("window.sp.zustand.x")
        s.keyboard.down("ArrowLeft")
        s.wait_for_timeout(700)
        s.keyboard.up("ArrowLeft")
        x1 = s.evaluate("window.sp.zustand.x")
        self.assertLess(x1, x0 - 150)
        schmutz = "() => window.sp.zustand.zaehne.flatMap((x) => x.flecken).filter((q) => Math.hypot(q.x - window.sp.zustand.x, q.y - window.sp.zustand.y) < 90).reduce((a, q) => a + q.rest, 0)"
        vor = s.evaluate(schmutz)
        for _ in range(5):
            s.keyboard.press("Enter")
            s.wait_for_timeout(420)
        self.assertLess(s.evaluate(schmutz), vor, "OK putzt kleine Kreise")
        self.assertFalse(s.evaluate("window.sp.taste('Escape')"), "STOP gehört dem Zimmer")
        self.assertTrue(s.evaluate("window.sp.ergebnis().geputzt"))
        s.evaluate("window.sp.schliesse()")

    def test_teufelchen_machen_schmutzig_und_die_zeit_endet(self):
        s = self.seite()
        s.keyboard.press("Enter")
        s.wait_for_function("() => window.sp.zustand.phase === 'putzen'")
        s.evaluate("() => { const z = window.sp.zustand; for (const x of z.zaehne) for (const q of x.flecken) q.rest = 0; for (const t of z.teufel) t.wartet = 2; }")
        s.wait_for_function("() => window.sp.zustand.zaehne.some((x) => x.flecken.some((q) => q.rest > 0))", timeout=4000)
        s.evaluate("window.sp.zustand.zeit = 39.9")
        s.wait_for_function("() => window.sp.zustand.phase === 'pause'", timeout=4000)
        self.assertGreater(s.evaluate("window.sp.ergebnis().anteil"), 20)
        s.evaluate("window.sp.schliesse()")

    def test_alle_bilder_je_runde_im_mund(self):
        s = self.seite()
        lage = s.evaluate("""async () => { const m = await import("/js/spiele/zaehneputzen.js");
            return { zaehne: ["kau", "aussen", "innen"].map((r) => m.zaehneFuer(r).map((z) => [z.x - z.b / 2, z.x + z.b / 2, z.y - z.h / 2, z.y + z.h / 2, z.flecken.length])),
                     fragen: m.FRAGEN.map((f) => [f[1].length, new Set(f[1]).size, f[2]]), schwellen: m.BUERSTEN.map((b) => b[4]) }; }""")
        for r in lage["zaehne"]:
            self.assertEqual(len(r), 12)
            for li, re, o, u, n in r:
                self.assertTrue(250 < li < re < 1160 and 90 < o < u < 625 and n == 5, (li, re, o, u))
        for n, verschieden, text in lage["fragen"]:
            self.assertEqual((n, verschieden), (3, 3))
            self.assertGreater(len(text), 10)
        self.assertEqual(lage["schwellen"], sorted(lage["schwellen"]))
        s.evaluate("window.sp.schliesse()")


if __name__ == "__main__":
    unittest.main()
