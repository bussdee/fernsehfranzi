"""8.0.197: Hüpf-Frosch – Anschlag springt, zweiter Anschlag in der Luft springt doppelt, Stamm kostet ein Herz."""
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
  const s = m.huepfFrosch(f, { zufall: () => 0.5, info: (t) => hinweise.push(t) });        /* nur Baumstämme */
  const erg = {};
  erg.amBoden = s.zustand().y;
  s.beiAnschlag();
  await new Promise((ok) => setTimeout(ok, 120));
  erg.inDerLuft = s.zustand().y < 78 && s.zustand().sprung === 1;
  s.beiAnschlag();
  erg.doppelt = s.zustand().sprung;
  s.beiAnschlag();                                                 /* dritter in der Luft zählt nicht */
  erg.nichtDreifach = s.zustand().sprung;
  erg.tonEgal = s.beiTon("C");
  await warte(() => s.zustand().y >= 80);
  await warte(() => s.zustand().herzen === 2);                     /* stehen bleiben → Stamm trifft */
  erg.hinweis = hinweise.find((t) => t.includes("früher"));
  erg.bild = f.querySelector(".bs-stamm").getAttribute("src");
  erg.taste = s.taste("ArrowUp");
  s.stopp();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class HuepfFrosch(unittest.TestCase):
    def test_ablauf(self):
        ordner = tempfile.mkdtemp(prefix="ff-80197-")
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
        self.assertEqual(e["amBoden"], 80)
        self.assertTrue(e["inDerLuft"])
        self.assertEqual((e["doppelt"], e["nichtDreifach"]), (2, 2))
        self.assertTrue(e["tonEgal"])
        self.assertTrue(e["hinweis"])
        self.assertEqual(e["bild"], "/bilder/spiele/bass-frosch/stamm.png")
        self.assertTrue(e["taste"])


class Bilder(unittest.TestCase):
    def test_bildplaetze(self):
        plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == "Bass: Hüpf-Frosch"]
        self.assertEqual(len(plaetze), 5)
        for p in plaetze:
            with open(os.path.join(REPO, "web", "bilder", p), "rb") as f:
                bilder.pruefe_bildplatz(p, f.read())


if __name__ == "__main__":
    unittest.main()
