"""10.0.0: „Gute Nacht“ zeigt Franzis abgedunkeltes Zimmer; ohne Franzi bleibt der Sternenhimmel."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import franzi  # noqa: E402
from test_1000_heute import einrichten, oeffne_tv, sync_playwright  # noqa: E402

ZEIGE = """async () => { const m = await import('/js/nachtzimmer.js'); document.getElementById('probe')?.remove();
  const x = document.createElement('div'); x.id = 'probe'; x.style = 'position:fixed;inset:0;z-index:999;background:#000'; document.body.append(x); window.halt = m.nachtBild(x); }"""
HELL = """() => { let max = 0, summe = 0, n = 0; for (const c of document.querySelectorAll('#probe canvas')) {
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  for (let i = 0; i < d.length; i += 4) { const h = (d[i] + d[i + 1] + d[i + 2]) / 3 * d[i + 3] / 255; max = Math.max(max, h); summe += h; n++; } } return [max, summe / n]; }"""


class Server(unittest.TestCase):
    def test_zimmer_nur_mit_franzi(self):
        h = einrichten(self)
        h.franzi_stand()
        d = h.nachtzimmer()
        self.assertEqual((d["aktiv"], d["da"], d["raum"]), (True, True, "raum-zimmer"))
        self.assertIn("moebel-bett", [x[0] for x in d["dinge"]])
        h.franzi_zustand["raum"] = "raum-kueche"
        self.assertEqual(h.nachtzimmer()["raum"], "raum-zimmer", "geschlafen wird im Kinderzimmer")
        h.franzi = lambda: {"aktiv": False}
        self.assertEqual(h.nachtzimmer(), {"aktiv": False})

    def test_bilder_sind_da(self):
        for r in franzi.NACHT_RAEUME:
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", "raeume", "nacht", r + ".webp")), r)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def test_dunkel_und_raeumt_auf(self):
        h = einrichten(self)
        h.franzi_stand()
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = oeffne_tv(self, b, h)
        s.evaluate(ZEIGE)
        s.wait_for_selector("#probe .nacht-zimmer", timeout=8000)
        hell, mittel = s.evaluate(HELL)
        self.assertLess(hell, 125, "auch der Mond blendet nicht")
        self.assertTrue(1 < mittel < 16, mittel)
        vorher = s.evaluate("() => document.querySelector('#probe .nacht-fenster').toDataURL()")
        s.wait_for_timeout(1300)
        self.assertNotEqual(vorher, s.evaluate("() => document.querySelector('#probe .nacht-fenster').toDataURL()"), "Sterne funkeln")
        s.evaluate("() => window.halt()")
        self.assertEqual(s.locator("#probe canvas").count(), 0)
        echt, h.franzi = h.franzi, lambda: dict(echt(), aktiv=False)
        s.evaluate(ZEIGE)
        s.wait_for_selector("#probe .nacht-himmel:not(.nacht-zimmer)", timeout=8000)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
