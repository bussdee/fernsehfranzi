"""8.0.161: Franzi hüpft - Schalter, Tore, Türen und Schlüssel über alle Ebenen (Schalter im Himmel öffnet das Tor unten)."""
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

from fernsehfranzi import huepfen_level, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def karte(extra="", breite=30):
    k = [" " * breite for _ in range(12)]
    k[8] = "S" + extra + " " * (breite - 2 - len(extra)) + "Z"
    k[9] = k[10] = k[11] = "#" * breite
    return k


def himmel(extra):
    k = [" " * 30 for _ in range(12)]
    k[5] = extra + " " * (30 - len(extra))
    k[6] = "#" * 30
    return k


def hinweise(haupt, ebenen):
    return huepfen_level.json_lesen(huepfen_level.json_bauen("T", haupt, [], ebenen=ebenen))["hinweise"]


class Pruefung(unittest.TestCase):
    def test_schalter_im_himmel_tor_unten_ohne_hinweis(self):
        h = hinweise(karte("*  E"), {"himmel": himmel("  L")})
        self.assertFalse([t for t in h if "Schalter" in t or "Schlüssel" in t], h)

    def test_schluessel_im_himmel_zaehlt_fuer_die_tuer_unten(self):
        h = hinweise(karte("*  D"), {"himmel": himmel("  k")})
        self.assertFalse([t for t in h if "Schlüssel" in t], h)

    def test_tuer_mit_schalter_erklaert_das_tor(self):
        h = hinweise(karte("*  D"), {"himmel": himmel("  L")})
        self.assertTrue(any("statt der Tür ein Tor" in t for t in h), h)

    def test_tor_ohne_schalter(self):
        self.assertTrue(any("keinen Schalter" in t for t in hinweise(karte("*  E"), {})))


SPIEL = r"""
async (lvl) => {
  const m = await import("/js/spiele/huepfen.js?t=" + Date.now());
  document.body.innerHTML = '<div id="box" class="overlay"></div>';
  window.SP = m.default.oeffne(document.getElementById("box"), { hole: (u) => fetch(u).then(r => r.json()), testLevel: lvl, testZustand: (x) => { window.Z = x; } });
  const w = (ms) => new Promise(r => setTimeout(r, ms));
  await w(800);
  const erg = { torVorher: Z.karte[8].join("").includes("E") };
  Z.z.y = -60; Z.z.vy = -12;                                         // oben hinaus in den Himmel
  for (let i = 0; i < 100 && Z.ebene === "haupt"; i++) await w(33);
  erg.himmel = Z.ebene; await w(300);
  Z.z.x = 2 * 40 + 5; Z.z.y = 5 * 40 + 40 - Z.z.h; Z.z.vy = 0; await w(400);   // auf den Schalter
  erg.schalter = Z.karte[5][2];
  Z.z.x = 20 * 40; Z.z.y = 13 * 40; Z.z.vy = 5;                       // unten hinaus = zurück
  for (let i = 0; i < 100 && Z.ebene === "himmel"; i++) await w(33);
  await w(300);
  erg.zurueck = Z.ebene; erg.torNachher = Z.karte[8].join("").includes("E");
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImSpiel(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8161-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_schalter_im_himmel_oeffnet_tor_unten(self):
        lvl = {"name": "Tor", "karte": karte("*      E"), "ebenen": {"himmel": himmel("  L")}}
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/level-anleitung.html")
            e = seite.evaluate(SPIEL, lvl)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertTrue(e["torVorher"], e)
        self.assertEqual(e["himmel"], "himmel", e)
        self.assertEqual(e["schalter"], "l", e)                 # Schalter umgelegt
        self.assertEqual(e["zurueck"], "haupt", e)
        self.assertFalse(e["torNachher"], e)                    # Tor in der Hauptkarte ist offen


if __name__ == "__main__":
    unittest.main()
