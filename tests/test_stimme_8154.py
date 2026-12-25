"""8.0.154: Stimm-Spiele reifer - Tonhöhe per YIN mit Glättung, größere Lautstärke-Spanne, Pst-Spiel nur durch Schleichen.

Anlass: Im „Pst – Franzi schläft“ gewann man durch schnelles Klicken; die Tonhöhe sprang, die Skala war schnell voll.

Historie: entstanden mit 8.0.154.
"""
import json
import os
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))

import test_68  # noqa: E402
from test_68 import KEIN_MIKRO, sync_playwright  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


YIN = r"""
const fs = require("fs");
const s = fs.readFileSync(process.argv[1], "utf8");
const stimmHz = new Function(s.slice(s.indexOf("export function stimmHz"), s.indexOf("export function stimmSpur")).replace(/export /g, "") + "; return stimmHz;")();
const m = fs.readFileSync(process.argv[2], "utf8");
const tonGlaetter = new Function(m.slice(m.indexOf("export function tonGlaetter"), m.indexOf("/** Einmessen")).replace(/export /g, "") + "; return tonGlaetter;")();
const rate = 48000, erg = { falsch: 0, gesamt: 0 };
function stimme(f0, schwach1) {            // Stimme mit Obertönen, Grundton teils schwach (typisch für Oktavfehler)
  const b = new Float32Array(2048);
  for (let i = 0; i < b.length; i++) { const t = i / rate; let v = 0;
    for (let h = 1; h <= 10; h++) v += (h === 1 && schwach1 ? 0.15 : 1) / h * Math.sin(2 * Math.PI * f0 * h * t);
    b[i] = 0.25 * v + 0.02 * (Math.random() * 2 - 1); }
  return b;
}
for (const f0 of [110, 196, 262, 330, 440, 523, 660, 880]) for (const schwach of [false, true]) {
  const hz = stimmHz(stimme(f0, schwach), rate); erg.gesamt++;
  if (!hz || Math.abs(1200 * Math.log2(hz / f0)) > 30) erg.falsch++;
}
erg.klarheit = (stimmHz(stimme(330, false), rate), stimmHz.klarheit);
erg.rauschen = stimmHz(new Float32Array(2048).map(() => 0.1 * (Math.random() * 2 - 1)), rate);
const bereich = { tief: 200, hoch: 420 }, g = tonGlaetter(bereich);
const folge = [300, 301, 600, 299, 300, 150, 302];             // einzelne Oktavsprünge
erg.geglaettet = folge.map((f) => g.neu(f, 0.9));
erg.unklar = g.neu(300, 0.2);
for (let i = 0; i < 40; i++) g.neu(250 + (i % 5), 0.9);         // 20 s um 250 Hz: Bereich mind. 8 Halbtöne
erg.bereich = bereich;
console.log(JSON.stringify(erg));
"""


class Tonhoehe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "-e", YIN, os.path.join(REPO, "web", "js", "spiele", "stimme.js"),
                              os.path.join(REPO, "web", "js", "spiele", "mikro.js")],
                             capture_output=True, text=True, timeout=60, check=True).stdout
        cls.e = json.loads(out)

    def test_yin_trifft_auch_bei_schwachem_grundton(self):
        self.assertEqual(self.e["falsch"], 0, self.e)
        self.assertGreater(self.e["klarheit"], 0.8)
        self.assertIsNone(self.e["rauschen"])

    def test_glaetter_holt_oktavspruenge_zurueck(self):
        for hz in self.e["geglaettet"]:
            self.assertTrue(280 < hz < 320, self.e["geglaettet"])
        self.assertIsNone(self.e["unklar"])

    def test_bereich_mindestens_acht_halbtoene(self):
        import math
        b = self.e["bereich"]
        self.assertGreaterEqual(12 * math.log2(b["hoch"] / b["tief"]), 7.9)
        self.assertTrue(b["tief"] < 250 < b["hoch"])


class Quelltext(unittest.TestCase):
    def test_mehr_spanne_und_spiele(self):
        m = lies("web", "js", "spiele", "mikro.js")
        self.assertIn("LUFT_DB = 8", m)
        self.assertIn("spanne: sprechSpanne + LUFT_DB", m)
        s = lies("web", "js", "spiele", "stimmspiele.js")
        self.assertNotIn("HALTE_ZIELE", s)                    # 8.0.213: Ton halten und Leise-Spiel aussortiert
        self.assertIn("z.band = 0.13", s)                     # Lauter-Leiser: Band wird enger
        f = lies("web", "js", "spiele", "franzi-mini.js")
        self.assertIn("PST_RUHE_MS = 900", f)
        self.assertIn("Knarz! Langsamer", f)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class PstSchleichen(test_68.StimmSpiele):
    def test_schnelles_klicken_weckt_franzi(self):
        with sync_playwright() as pw:
            browser, seite = self.oeffnen(pw, KEIN_MIKRO)
            seite.keyboard.press("ArrowRight")
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pst-balken")
            seite.evaluate("() => { Math.random = () => 0.99; }")
            seite.wait_for_selector(".pst-tapse.bereit")
            for _ in range(30):                               # Dauerklicken
                seite.keyboard.press("ArrowRight")
                seite.wait_for_timeout(60)
            text = seite.inner_text(".pst-satz")
            self.assertTrue("aufgemacht" in text or "Knarz" in text, text)
            self.assertLessEqual(seite.locator(".pst-tapse.da").count(), 1)   # kein Vorankommen
            self.assertEqual(seite.locator(".pst-abgelegt span").count(), 0)
            self.assertEqual(self.fehler, [])
            browser.close()

    # die geerbten Tests laufen schon in test_68
    test_drache_ohne_mikro_mit_tasten = test_moewe_steigt_mit_hohem_ton = None
    test_stimmen_erkennung_hohe_toene = test_klatsch_laeufer_und_ton_kanone_mit_tasten = None


if __name__ == "__main__":
    unittest.main()
