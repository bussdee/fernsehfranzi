"""8.0.221: Schiebepuzzle - lösbar gemischt, Schieben, Bildwahl mit eingebauten Bildern, Spiel mit Tasten."""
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
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Schiebepuzzle(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-80221-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 14, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.browser = self.pw.chromium.launch()
        self.addCleanup(self.browser.close)
        self.seite = self.browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
        self.fehler = []
        self.seite.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.seite.goto(URL + "/")
        self.seite.wait_for_selector(".kachel")

    def test_regeln(self):
        e = self.seite.evaluate("""async () => {
          const p = await import('/js/spiele/puzzle.js');
          const fertig = [0,1,2,3,4,5,6,7,8];
          const r = p.schiebe(fertig, 3, 'ArrowDown');           // Teil über der Lücke (5) rutscht runter
          const rand = p.schiebe(fertig, 3, 'ArrowLeft');        // rechts von der Lücke ist nichts
          const gemischt = [3, 4, 5].map((n) => p.mische(n));
          const loesbar = gemischt.map((f) => { const n = Math.sqrt(f.length); let inv = 0; const t = f.filter((x) => x !== n * n - 1);
            for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) if (t[i] > t[j]) inv++;
            const zeile = n - Math.floor(f.indexOf(n * n - 1) / n);
            return n % 2 ? inv % 2 === 0 : (inv + zeile) % 2 === 1; });
          return { r, rand, loesbar, geloest: gemischt.map(p.geloest), alle: gemischt.map((f) => [...f].sort((a, b) => a - b).every((x, i) => x === i)) };
        }""")
        self.assertEqual(e["r"], [0, 1, 2, 3, 4, 8, 6, 7, 5])
        self.assertIsNone(e["rand"])
        self.assertEqual(e["loesbar"], [True, True, True])
        self.assertEqual(e["geloest"], [False, False, False])
        self.assertEqual(e["alle"], [True, True, True])

    def test_spielen_mit_tasten(self):
        s = self.seite
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-puzzle')")
        s.click("[data-id=spiel-puzzle]")
        s.wait_for_selector(".puzzle-bild")
        bilder = s.evaluate("[...document.querySelectorAll('.puzzle-bild')].map((b) => b.style.backgroundImage.slice(5, 15))")
        self.assertEqual(bilder[-3:], ["/bilder/sp"] * 3)              # die drei eingebauten stehen immer hinten (davor eigene Fotos)
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".knopfreihe .knopf")
        s.keyboard.press("Enter")                                         # Leicht 3×3
        s.wait_for_selector(".puzzle-brett .puzzle-teil")
        self.assertEqual(s.locator(".puzzle-teil").count(), 9)
        for t in ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"):
            s.keyboard.press(t)
        self.assertRegex(s.locator("#punkte, .punkte").first.inner_text(), r"\d+ Züge")
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
