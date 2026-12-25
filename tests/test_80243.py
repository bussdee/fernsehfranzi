"""8.0.243: Englisch vorsprechen - jedes Wort hat eine Tondatei (Piper), Nachsprechen hört erst nach dem Vorsprechen zu."""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
import englisch_ton  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                          # pragma: no cover
    sync_playwright = None

TON = os.path.join(REPO, "web", "klang", "englisch")


class Tondateien(unittest.TestCase):
    def test_jedes_wort_hat_einen_ton(self):
        with open(os.path.join(TON, "liste.json"), encoding="utf-8") as f:
            liste = json.load(f)
        woerter = englisch_ton.texte()
        self.assertGreater(len(woerter), 150)
        fehlen = [w for w in woerter if w not in liste or not os.path.isfile(os.path.join(TON, liste[w] + ".ogg"))]
        self.assertEqual(fehlen, [], "werkzeuge/englisch_ton.py ausführen")
        for name in liste.values():
            self.assertRegex(name, r"\A[a-z0-9]+(-[a-z0-9]+)*\Z")
            self.assertLess(os.path.getsize(os.path.join(TON, name + ".ogg")), 20000, name)

    def test_name_wie_im_browser(self):
        js = open(os.path.join(REPO, "web/js/spiele/englisch.js"), encoding="utf-8").read()
        self.assertIn('replace(/[^a-z0-9]+/g, "-")', js)
        self.assertEqual(englisch_ton.name_fuer("Ice cream!"), "ice-cream")
        self.assertTrue(re.search(r"Nachsprechen", open(os.path.join(REPO, "web/js/spiele/lern-sprechen.js"), encoding="utf-8").read()))


MIKRO = """
navigator.mediaDevices.getUserMedia = async () => {
  const ac = new AudioContext(); const o = ac.createOscillator(); const g = ac.createGain(); g.gain.value = 0.6;
  const d = ac.createMediaStreamDestination(); o.connect(g).connect(d); o.start(); return d.stream;   // spricht dauernd
};
window.__gespielt = [];
const play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () { window.__gespielt.push(this.src.split('/').pop()); return play.call(this); };
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Nachsprechen(unittest.TestCase):
    def test_erst_vorsprechen_dann_zuhoeren(self):
        ordner = tempfile.mkdtemp(prefix="ff-80243-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 16, 15, 0)))
        hub.einstellungen_aendern({"inhalte": {"klasse": 3}})
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:%d" % srv.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            s = b.new_page(viewport={"width": 1600, "height": 900})
            s.add_init_script(MIKRO)
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url + "/")
            s.wait_for_selector(".kachel")
            s.click(".kachel[data-id=ordner-lernen]")
            s.click(".lo-fachkarte[data-fach=englisch]")
            s.click(".lp-station:has-text('Körper')")
            s.click(".b-knopf:has-text('Nachsprechen')")
            s.wait_for_selector(".ls-balken")
            wort = s.inner_text(".lo-sprechen h1")
            s.wait_for_function("() => window.__gespielt.length > 0")
            self.assertTrue(s.evaluate("window.__gespielt[0]").endswith(".ogg"))
            self.assertIn("zu", s.inner_text(".ls-satz"), "erst zuhören")
            self.assertEqual(s.evaluate("document.querySelector('.ls-balken i').style.transform"), "scaleX(0)", "Mikro wartet")
            s.wait_for_function("() => document.querySelector('.ls-satz').textContent.includes('Super')", timeout=8000)
            self.assertIn(wort.lower().replace(" ", "-")[:3], s.evaluate("window.__gespielt[0]"))
            s.keyboard.press("Escape")
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
