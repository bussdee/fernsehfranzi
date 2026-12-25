"""8.0.196: Bass-Zauberin – passender Zauber vertreibt den Schleimi, falscher gibt einen Hinweis."""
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

from fernsehfranzi import bilder, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                 # pragma: no cover
    sync_playwright = None

ABLAUF = r"""
async () => {
  const m = await import("/js/spiele/bass-spiele.js?t=" + Date.now());
  const warte = (f, ms = 8000) => new Promise((ok, nein) => {
    const t0 = Date.now();
    const i = setInterval(() => { if (f()) { clearInterval(i); ok(); } else if (Date.now() - t0 > ms) { clearInterval(i); nein(new Error("Zeit um")); } }, 20);
  });
  const f = document.createElement("div"); document.body.append(f);
  const hinweise = [];
  const s = m.bassZauberin(f, { zufall: () => 0, info: (t) => hinweise.push(t) });      /* immer ein roter Schleimi (E) */
  const erg = {};
  await warte(() => s.zustand().gegner.length === 1);
  erg.farben = s.zustand().gegner[0].farben;
  erg.bild = f.querySelector(".bs-schleimi").getAttribute("src");
  s.beiTon("A");                                                   /* falscher Zauber */
  await warte(() => hinweise.length > 0);
  erg.hinweis = hinweise[0];
  erg.nachFalsch = s.zustand().punkte;
  s.beiTon("E");
  await warte(() => s.zustand().punkte === 1);
  erg.punkte = s.zustand().punkte;
  erg.fremd = s.beiTon("C");
  s.taste("Enter");                                                /* ohne Mikro: OK zaubert die gewählte Saite (E) */
  erg.zauberFliegt = f.querySelectorAll(".bs-zauber").length;
  s.stopp();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Zauberin(unittest.TestCase):
    def test_ablauf(self):
        ordner = tempfile.mkdtemp(prefix="ff-80196-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 11, 15, 0)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            e = seite.evaluate(ABLAUF)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["farben"], ["E"])
        self.assertEqual(e["bild"], "/bilder/spiele/bass-zauber/schleimi-e.png")
        self.assertIn("Feuer (E)", e["hinweis"])
        self.assertEqual((e["nachFalsch"], e["punkte"]), (0, 1))
        self.assertFalse(e["fremd"])
        self.assertEqual(e["zauberFliegt"], 1)


class Bilder(unittest.TestCase):
    def test_bildplaetze(self):
        plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == "Bass: Zauberin"]
        self.assertEqual(len(plaetze), 10)
        for p in plaetze:
            with open(os.path.join(REPO, "web", "bilder", p), "rb") as f:
                bilder.pruefe_bildplatz(p, f.read())


if __name__ == "__main__":
    unittest.main()
