"""8.0.220: Vier in einer Reihe - Regeln, Fernseher gewinnt/blockt, Spiel am Fernseher mit Tasten."""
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
class VierInEinerReihe(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-80220-")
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

    def test_regeln_und_fernseher(self):
        e = self.seite.evaluate("""async () => {
          const v = await import('/js/spiele/vier.js');
          const leer = () => Array(42).fill(null);
          const setz = (f, x, w) => { f[v.freieReihe(f, x) * 7 + x] = w; };
          const waag = leer(); [0, 1, 2, 3].forEach((x) => setz(waag, x, '🟡'));
          const diag = leer(); setz(diag, 0, '🔴'); setz(diag, 1, '🟡'); setz(diag, 1, '🔴'); setz(diag, 2, '🟡'); setz(diag, 2, '🟡'); setz(diag, 2, '🔴');
          setz(diag, 3, '🟡'); setz(diag, 3, '🟡'); setz(diag, 3, '🟡'); setz(diag, 3, '🔴');
          const block = leer(); [0, 1, 2].forEach((x) => setz(block, x, '🟡'));
          const gewinn = leer(); [4, 4, 4].forEach((x) => setz(gewinn, x, '🔴')); [0, 1, 2].forEach((x) => setz(gewinn, x, '🟡'));
          const voll = leer(); for (let x = 0; x < 7; x++) for (let i = 0; i < 6; i++) setz(voll, x, 'x');
          const t0 = performance.now(); v.computerZug(leer(), 5); const dauer = performance.now() - t0;
          return { waag: v.sieger(waag)?.wer, diag: v.sieger(diag)?.wer, block: [1, 3, 5].map((t) => v.computerZug(block.slice(), t)),
                   gewinn: v.computerZug(gewinn.slice(), 3), voll: v.freieReihe(voll, 3), leer: v.sieger(leer()), dauer };
        }""")
        self.assertEqual((e["waag"], e["diag"], e["leer"], e["voll"]), ("🟡", "🔴", None, -1))
        self.assertEqual(e["block"], [3, 3, 3])          # jede Stufe blockt die offene Drei
        self.assertEqual(e["gewinn"], 4)                 # eigener Sieg geht vor Blocken
        self.assertLess(e["dauer"], 2000)                # Schwer bleibt flott

    def test_spielen_mit_tasten(self):
        s = self.seite
        namen = s.evaluate("FernsehFranzi.zustand.alle.map(a => a.id)")
        self.assertIn("spiel-vier", namen)
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-vier')")
        s.click("[data-id=spiel-vier]")
        s.wait_for_selector(".knopfreihe .knopf")
        s.keyboard.press("Enter")                                  # Fernseher · Leicht
        s.wait_for_selector(".vier-feld .zelle")
        self.assertEqual(s.locator(".vier-feld .zelle").count(), 42)
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")                                  # Spalte 3 (von links 0)
        s.wait_for_function("document.querySelectorAll('.vier-feld .zelle:not(:empty)').length === 2")   # der Fernseher zieht nach
        self.assertEqual(s.locator(".vier-feld .zelle").nth(5 * 7 + 2).inner_text(), "🟡")
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
