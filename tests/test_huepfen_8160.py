"""8.0.160: Franzi hüpft - immer nur ein Werkzeug (das zuletzt aufgesammelte)."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SPIEL = r"""
async () => {
  const m = await import("/js/spiele/huepfen.js?t=" + Date.now());
  document.body.innerHTML = '<div id="box" class="overlay"></div>';
  window.SP = m.default.oeffne(document.getElementById("box"), { hole: (u) => fetch(u).then(r => r.json()), testZustand: (x) => { window.Z = x; } });
  await new Promise(r => setTimeout(r, 500));
  const k = (t) => window.SP.taste(t), w = (ms) => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 4; i++) k("ArrowRight");   // 8.0.163: ↓ springt im Menü in die nächste Gruppe
  k("Enter"); await w(600);
  const stand = () => ({ kanone: Z.z.kanone, blitz: Z.z.blitz, doppel: Z.z.doppel, magnet: Z.z.magnet > 0 });
  const nimm = async (c) => {                                  // Gegenstand genau auf Franzi legen
    const kx = Math.floor((Z.z.x + 15) / 40), ky = Math.floor((Z.z.y + Z.z.h / 2) / 40);
    Z.karte[ky][kx] = c; await w(300); return stand();
  };
  const erg = {};
  erg.kanone = await nimm("G");
  erg.batterie = await nimm("C");
  k("ArrowDown"); await w(60); erg.nachUnten = { blitze: Z.blitze.length };
  erg.fluegel = await nimm("W");
  erg.magnet = await nimm("U");
  erg.wieder = await nimm("G");
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class EinWerkzeug(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8160-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_zuletzt_aufgesammeltes_gilt(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/level-anleitung.html")
            e = seite.evaluate(SPIEL)
            browser.close()
        self.assertEqual(fehler, [])
        nur = lambda art: {a: a == art for a in ("kanone", "blitz", "doppel", "magnet")}   # noqa: E731
        self.assertEqual(e["kanone"], nur("kanone"))
        self.assertEqual(e["batterie"], nur("blitz"))           # Portalkanone ist weg
        self.assertEqual(e["nachUnten"]["blitze"], 1)            # ↓ blitzt jetzt (kein Portal mehr)
        self.assertEqual(e["fluegel"], nur("doppel"))
        self.assertEqual(e["magnet"], nur("magnet"))
        self.assertEqual(e["wieder"], nur("kanone"))


if __name__ == "__main__":
    unittest.main()
