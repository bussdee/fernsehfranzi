"""8.0.193: Bass-Spiele – Saiten-Echo, Ballon-Platzer, Bass-Steine (Logik im echten Browser) und Bild-Plätze „Bass-Spiele“."""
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
  const warte = (f, ms = 3000) => new Promise((ok, nein) => {
    const t0 = Date.now();
    const i = setInterval(() => { if (f()) { clearInterval(i); ok(); } else if (Date.now() - t0 > ms) { clearInterval(i); nein(new Error("Zeit um")); } }, 20);
  });
  const flaeche = () => { const f = document.createElement("div"); document.body.append(f); return f; };
  const erg = {};

  /* Saiten-Echo: immer A; richtig → Folge wächst; zweimal falsch → Ende */
  let ende = null; const gespielt = [];
  const e = m.saitenEcho(flaeche(), { zufall: () => 0.3, abstand_ms: 40, spiele: (n) => gespielt.push(n), ende: (x) => { ende = x; } });
  e.beiTon("A");                                                   /* während des Vorspielens: wird überhört */
  erg.echoVorher = e.zustand().pos;
  await warte(() => e.zustand().phase === "du");
  erg.echoGespielt = [...gespielt];
  e.beiTon("A");
  await warte(() => e.zustand().phase === "du" && e.zustand().folge.length === 2);
  erg.echoPunkte = e.zustand().punkte;
  e.beiTon("E");
  erg.echoLeben = e.zustand().leben;
  await warte(() => e.zustand().phase === "du");
  e.taste("ArrowRight");                                           /* → = G, falsch */
  await warte(() => ende);
  erg.echoEnde = ende;

  /* Ballon-Platzer: alles in der E-Spalte */
  let bEnde = null;
  const b = m.ballons(flaeche(), { zufall: () => 0, ende: (x) => { bEnde = x; } });
  await warte(() => b.zustand().ballons.length >= 1);
  erg.ballonBild = document.querySelector(".bs-ballon").getAttribute("src");
  b.beiTon("E");
  erg.ballonPunkte = b.zustand().punkte;
  b.beiTon("A");                                                   /* kein Ballon in der A-Spalte */
  erg.ballonA = b.zustand().punkte;
  erg.ballonFremd = b.beiTon("C");
  b.stopp();

  /* Bass-Steine: immer die Stange (G); zwei Stangen nebeneinander = eine volle Reihe */
  let sEnde = null;
  const s = m.bassSteine(flaeche(), { zufall: () => 0, ende: (x) => { sEnde = x; } });
  erg.steinStart = s.zustand().stein;
  s.beiTon("E"); s.beiTon("E"); s.beiTon("G");                      /* links, links, fallen */
  erg.steinBelegt = s.zustand().belegt;
  s.beiTon("A"); s.beiTon("A"); s.taste("ArrowDown");              /* rechts, rechts, fallen (Pfeil) */
  erg.steinReihen = s.zustand().reihen;
  erg.steinBelegt2 = s.zustand().belegt;
  s.beiTon("D");                                                   /* drehen: Stange steht senkrecht */
  const f = s.zustand().stein.felder;
  erg.steinSenkrecht = new Set(f.map(([x]) => x)).size === 1;
  for (let i = 0; i < 20 && !sEnde; i++) s.beiTon("G");            /* stapeln bis oben → Ende */
  erg.steinEnde = sEnde;
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class BassSpiele(unittest.TestCase):
    def test_spiele(self):
        ordner = tempfile.mkdtemp(prefix="ff-80193-")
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
        self.assertEqual(e["echoVorher"], 0)
        self.assertEqual(e["echoGespielt"], ["A"])
        self.assertEqual(e["echoPunkte"], 1)
        self.assertEqual(e["echoLeben"], 1)
        self.assertEqual(e["echoEnde"], {"art": "echo", "punkte": 1})
        self.assertEqual(e["ballonBild"], "/bilder/spiele/bass/ballon-e.png")
        self.assertEqual((e["ballonPunkte"], e["ballonA"], e["ballonFremd"]), (1, 1, False))
        self.assertEqual(e["steinStart"]["s"], "G")
        self.assertEqual(e["steinBelegt"], 4)
        self.assertEqual((e["steinReihen"], e["steinBelegt2"]), (1, 0))
        self.assertTrue(e["steinSenkrecht"])
        self.assertEqual(e["steinEnde"]["art"], "steine")


class Bilder(unittest.TestCase):
    def test_bildplaetze_mit_vorgabe(self):
        plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == "Bass-Spiele"]
        self.assertEqual(len(plaetze), 11)
        for p in plaetze:
            self.assertTrue(p.startswith("spiele/bass/"), p)
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", p)), p)
        self.assertIn(("🎸 Bass-Spiele", plaetze), [(n, [x for x in ps if x.startswith("spiele/bass/")]) for n, ps in bilder.nachmal_gruppen()])

    def test_vorgaben_passen_zur_pruefung(self):
        for p, (_, _, (mb, mh), verh, alpha) in bilder.BILDPLAETZE.items():
            if not p.startswith("spiele/bass/"):
                continue
            with open(os.path.join(REPO, "web", "bilder", p), "rb") as f:
                daten = f.read()
            bilder.pruefe_bildplatz(p, daten)                    # die eigene Vorgabe muss als Upload durchgehen
            self.assertEqual(bilder.durchsichtig(daten), alpha, p)


if __name__ == "__main__":
    unittest.main()
