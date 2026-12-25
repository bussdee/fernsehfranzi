"""8.0.198: Hühner-Hof – Saite füttert das Küken im Nest, Mama-Huhn wecken kostet ein Herz."""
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
  const warte = (f, ms = 15000) => new Promise((ok, nein) => {
    const t0 = Date.now();
    const i = setInterval(() => { if (f()) { clearInterval(i); ok(); } else if (Date.now() - t0 > ms) { clearInterval(i); nein(new Error("Zeit um")); } }, 20);
  });
  const f = document.createElement("div"); document.body.append(f);
  const hinweise = [];
  const s = m.huehnerHof(f, { zufall: () => 0, info: (t) => hinweise.push(t) });        /* immer das erste freie Nest */
  const N = ["E", "A", "D", "G"];
  const erg = {};
  await warte(() => s.zustand().nester.includes("kueken"));
  const k = s.zustand().nester.indexOf("kueken");
  erg.leerNichts = s.beiTon(N[(k + 1) % 4]) && s.zustand().herzen === 3 && s.zustand().punkte === 0;   /* leeres Nest: kein Abzug */
  s.beiTon(N[k]);
  erg.satt = s.zustand().punkte;
  erg.nestLeer = s.zustand().nester[k];
  await warte(() => s.zustand().nester.includes("mama"));
  const mm = s.zustand().nester.indexOf("mama");
  erg.mamaBild = f.querySelectorAll(".bs-gast")[mm].getAttribute("src");
  s.beiTon(N[mm]);
  erg.herzen = s.zustand().herzen;
  erg.hinweis = hinweise.find((t) => t.includes("Mama"));
  erg.fremd = s.beiTon("C");
  erg.taste = s.taste("ArrowRight") && f.querySelectorAll(".bs-nest")[1].classList.contains("wahl");
  s.stopp();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class HuehnerHof(unittest.TestCase):
    def test_ablauf(self):
        ordner = tempfile.mkdtemp(prefix="ff-80198-")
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
        self.assertTrue(e["leerNichts"])
        self.assertEqual((e["satt"], e["nestLeer"]), (1, None))
        self.assertEqual(e["mamaBild"], "/bilder/spiele/bass-huhn/mama.png")
        self.assertEqual(e["herzen"], 2)
        self.assertTrue(e["hinweis"])
        self.assertFalse(e["fremd"])
        self.assertTrue(e["taste"])


class Bilder(unittest.TestCase):
    def test_bildplaetze(self):
        plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == "Bass: Hühner-Hof"]
        self.assertEqual(len(plaetze), 5)
        for p in plaetze:
            with open(os.path.join(REPO, "web", "bilder", p), "rb") as f:
                bilder.pruefe_bildplatz(p, f.read())


if __name__ == "__main__":
    unittest.main()
