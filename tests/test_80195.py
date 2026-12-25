"""8.0.195: Enten-Ampel – Saite schaltet die Ampel grün, Enten kommen rüber, Autos stehen nie auf einem Streifen mit Ente."""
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
  let n = 0; const zufall = () => [0.1, 0.3, 0.6, 0.9][n++ % 4];        /* Enten und Autos verteilt */
  let ende = null;
  const s = m.entenAmpel(f, { zufall, dauer_s: 60, ende: (x) => { ende = x; } });
  const erg = { unfall: 0 };
  const X = [20, 40, 60, 80];
  const wache = setInterval(() => {                                 /* kein Auto auf einem Streifen, solange eine Ente drauf ist */
    const z = s.zustand();
    for (const e of z.enten.filter((x) => x.phase === "geht" && x.y > 38 && x.y < 68)) {
      const i = "EADG".indexOf(e.saite);
      if (z.autos.some((a) => Math.abs(a.x - X[i]) < 6)) erg.unfall++;
    }
  }, 30);
  await warte(() => s.zustand().enten.some((e) => e.phase === "wartet"));
  erg.rotAmAnfang = s.zustand().gruen;
  const welche = s.zustand().enten.find((e) => e.phase === "wartet").saite;
  erg.angenommen = s.beiTon(welche);
  await new Promise((ok) => setTimeout(ok, 120));                  /* die Ampel schaltet im nächsten Takt */
  erg.gruen = s.zustand().gruen["EADG".indexOf(welche)];
  erg.fremd = s.beiTon("C");
  await warte(() => s.zustand().punkte >= 1);
  for (let r = 0; r < 6; r++) { for (const t of "EADG") s.beiTon(t); await new Promise((ok) => setTimeout(ok, 900)); }
  erg.punkte = s.zustand().punkte;
  erg.ampelBild = f.querySelector(".bs-ampel").getAttribute("src");
  s.taste("ArrowRight"); s.taste("Enter");
  await new Promise((ok) => setTimeout(ok, 120));
  erg.perTaste = s.zustand().gruen[1];
  clearInterval(wache); s.stopp();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class EntenAmpel(unittest.TestCase):
    def test_ablauf(self):
        ordner = tempfile.mkdtemp(prefix="ff-80195-")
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
        self.assertEqual(e["rotAmAnfang"], [False] * 4)
        self.assertTrue(e["angenommen"] and e["gruen"])
        self.assertFalse(e["fremd"])
        self.assertGreaterEqual(e["punkte"], 3)
        self.assertEqual(e["unfall"], 0)
        self.assertTrue(e["ampelBild"].startswith("/bilder/spiele/bass-ampel/ampel-"))
        self.assertTrue(e["perTaste"])


class Bilder(unittest.TestCase):
    def test_bildplaetze(self):
        plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == "Bass: Enten-Ampel"]
        self.assertEqual(len(plaetze), 5)
        for p in plaetze:
            with open(os.path.join(REPO, "web", "bilder", p), "rb") as f:
                bilder.pruefe_bildplatz(p, f.read())


if __name__ == "__main__":
    unittest.main()
