"""10.0.0: Bildschirmschoner „Franzis Bautrupp“ - jede Minute des Tages wird richtig umgebaut, und am Bild geht nichts kaputt."""
import json
import os
import shutil
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from test_1000_heute import einrichten, oeffne_tv, sync_playwright  # noqa: E402

RECHNEN = """
import { planen, gesicht, fest, haltung, WECHSEL } from %s;
const fehler = []; let lang = 0, meiste = 0;
for (let m = 0; m < 1440; m++) {
  const n = (m + 1) %% 1440, a = gesicht(m / 60 | 0, m %% 60), b = gesicht(n / 60 | 0, n %% 60), p = planen(a, b, m * 7919 + 1);
  if (String(fest(p, p.erster)) !== String(a) || String(fest(p, WECHSEL)) !== String(b)) fehler.push("Uhr " + m);
  lang = Math.max(lang, p.ende); meiste = Math.max(meiste, p.jobs.length);
  for (let i = 0; i < p.jobs.length; i++) {
    const weg = [haltung(p, i, p.erster - 1), haltung(p, i, p.ende)];
    if (!weg.every((h) => h.weg)) fehler.push("bleibt stehen " + m);
    for (let t = p.erster; t < p.ende; t += 250) { const h = haltung(p, i, t); if (![h.x, h.fuss, h.leiter, h.last.x, h.last.y, h.winkel].every(Number.isFinite)) fehler.push("Zahl " + m); }
  }
}
console.log(JSON.stringify({ fehler: fehler.slice(0, 5), lang, meiste }));
"""


class Plan(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "ohne Node")
    def test_jede_minute_des_tages(self):
        quelle = json.dumps("file://" + os.path.join(REPO, "web", "js", "bautrupp-plan.js"))
        r = subprocess.run(["node", "--input-type=module", "-e", RECHNEN % quelle], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        d = json.loads(r.stdout)
        self.assertEqual(d["fehler"], [])
        self.assertLess(d["lang"], 30000, "vor dem Spaziergänger sind alle weg")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def test_kommt_und_geht(self):
        h = einrichten(self)
        h.einstellungen_aendern({"bildschirm": {"schoner_min": 2}})
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = oeffne_tv(self, b, h)
        s.wait_for_function("() => document.documentElement.dataset.franzi === 'an' && FernsehFranzi.zustand.bildschirm")
        s.evaluate("() => { location.hash = '#schoner'; }")
        s.wait_for_selector("#schoner.bautrupp .bt-bild")
        s.wait_for_timeout(400)
        bunt = s.evaluate("""() => { const c = document.querySelector('.bt-bild'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
          for (let i = 0; i < d.length; i += 4) if (d[i] > 200 && d[i + 2] < 190) n++; return n; }""")
        self.assertGreater(bunt, 3000, "die Uhr leuchtet")
        s.keyboard.press("ArrowRight")
        s.wait_for_selector("#schoner", state="detached")
        self.assertEqual(self.fehler, [])

    def test_gezeichnet_wird_nur_was_sich_bewegt_und_es_bleibt_kein_rest(self):
        """Nach dem Umbau sieht das Bild genauso aus wie frisch gemalt (keine Spuren von Leitern oder Antennen)."""
        h = einrichten(self)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = oeffne_tv(self, b, h)
        reste = s.evaluate("""async () => { const m = await import('/js/bautrupp.js'), x = document.createElement('div'); x.style = 'position:fixed;inset:0;z-index:999'; document.body.append(x);
          const null_ = new Date(2027, 0, 1, 20, 59, 46).getTime(), echt = performance.now(); let T = null_;
          const warte = window.setTimeout; window.setTimeout = (f, ms) => warte(f, 0);                       /* Zeitraffer: jedes Bild 50 ms weiter */
          const halt = m.bautrupp(x, { zeit: () => new Date(T += 25), saat: () => 4711 });
          while (T < null_ + 36000 && performance.now() - echt < 25000) await new Promise((r) => warte(r, 20));
          const c = x.firstElementChild, a = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; halt();
          const y = document.createElement('div'); document.body.append(y); const fest = T - T % 2000;
          const halt2 = m.bautrupp(y, { zeit: () => new Date(fest), saat: () => 1 }); await new Promise((r) => warte(r, 300));
          const e = y.firstElementChild.getContext('2d').getImageData(0, 0, c.width || 1280, c.height || 720).data; halt2(); window.setTimeout = warte;
          const B = 1280; let n = 0; for (let i = 0; i < a.length; i += 4) { const px = (i / 4) % B; if (px > 590 && px < 700) continue; if (Math.abs(a[i] - e[i]) + Math.abs(a[i + 1] - e[i + 1]) + Math.abs(a[i + 2] - e[i + 2]) > 12) n++; }
          return [n, T - null_]; }""")
        self.assertGreater(reste[1], 30000)
        self.assertEqual(reste[0], 0, "übrig gebliebene Punkte")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
