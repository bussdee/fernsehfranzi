"""8.0.162: Franzi hüpft - Bilder mit viel leerem Rand werden auf den sichtbaren Teil zugeschnitten (Gegenstände, Gegner),
Felder (Boden, Blöcke) nie; der Bröckelblock zerfällt erst beim Betreten statt ständig zu laufen."""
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

PRUEFEN = r"""
async () => {
  const { _intern: I } = await import("/js/spiele/huepfen.js?t=" + Date.now());
  // Streifen aus 4 Bildern je 48x48, darin nur ein 16x12 großer Frosch (unten mittig), dazu einzelne Glitzer-Punkte am Rand
  const c = document.createElement("canvas"); c.width = 4 * 48; c.height = 48; const g = c.getContext("2d");
  for (let i = 0; i < 4; i++) { g.fillStyle = "#3a3"; g.fillRect(i * 48 + 16, 30, 16, 12); g.fillStyle = "#fff"; g.fillRect(i * 48 + (i * 13) % 46, 2 + i * 11, 1, 1); }
  const bild = new Image(); bild.src = c.toDataURL(); await bild.decode();
  const zu = I.streifen(bild, 4, true, { zuschneiden: true });
  const ganz = I.streifen(bild, 4, true, { zuschneiden: false });
  // Bröckelblock: 3 Bilder, fest = läuft nicht von selbst
  const anz = I.ANIM.length;
  const b = I.streifen(bild, 4, true, { fest: true });
  const vorher = b.anim.nr; I.bildNr(b, 0.99); const spaet = b.anim.nr; I.bildNr(b, 0); const wieder = b.anim.nr;
  return { zu: [zu.width, zu.height], ganz: [ganz.width, ganz.height], festLaeuft: I.ANIM.length !== anz, vorher, spaet, wieder };
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class Zuschnitt(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8162-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_sichtbarer_teil_und_broeckel(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page()
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/level-anleitung.html")
            e = seite.evaluate(PRUEFEN)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["zu"], [16, 16])          # 16x12 sichtbar → quadratisch 16 (Glitzer zählt nicht)
        self.assertEqual(e["ganz"], [48, 48])
        self.assertFalse(e["festLaeuft"])
        self.assertEqual((e["vorher"], e["spaet"], e["wieder"]), (0, 3, 0))

    def test_felder_werden_nie_zugeschnitten(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8") as f:
            js = f.read()
        kacheln = js.split("const KACHEL_NAMEN = new Set([", 1)[1].split("]);", 1)[0]
        for n in ("gras", "erde", "block", "steg", "broeckel", "hang-hoch", "wasser"):
            self.assertIn('"%s"' % n, kacheln)
        self.assertIn('fest: rolle === "broeckel"', js)


if __name__ == "__main__":
    unittest.main()
