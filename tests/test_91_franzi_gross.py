"""9.1: gewachsene Franzi - jede Stimmung hat ihre Haltung, die Glieder hängen an den Gelenken, Teile gibt es in jeder Farbe."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "werkzeuge"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEILE = ["%s-%s" % (t, s) for t in ("oberarm", "unterarm", "hand", "oberschenkel", "unterschenkel", "fuss") for s in ("links", "rechts")]


class Farben(unittest.TestCase):
    def test_alle_teile_in_allen_farben(self):
        for teil in TEILE:
            for farbe in ("", "-orange", "-blau", "-gruen", "-lila", "-gold"):
                self.assertTrue(os.path.exists(os.path.join(REPO, "web/bilder/franzi-v2", teil + farbe + ".png")), teil + farbe)


@unittest.skipUnless(sync_playwright, "Playwright fehlt")
class Haltungen(unittest.TestCase):
    def test_haltung_je_stimmung(self):
        from bildschirmfotos_v9 import Szene
        with sync_playwright() as p:
            b = p.chromium.launch()
            with Szene(b, None) as z:
                z.name()
                z.franzi()
                s = z.tv()
                lage = s.evaluate("""async () => {
                  const { franzi } = await import('/js/gemeinsam.js');
                  document.documentElement.dataset.animation = 'aus';
                  const mitte = (k) => { const r = k.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
                  const aus = {};
                  for (const [st, h] of [['froh', ''], ['jubel', ''], ['genervt', ''], ['schlaf', ''], ['froh', 'essen'], ['froh', 'runter']]) {
                    const f = franzi(st, 'fz-figur', { groesse: '1', farbe: 'blau', haltung: h });
                    f.style.cssText = 'position:fixed;left:400px;top:100px;width:400px;z-index:99999'; document.body.append(f);
                    await Promise.all([...f.querySelectorAll('image')].map((i) => i.decode?.().catch(() => {})));
                    aus[h || st] = { hand: mitte(f.querySelector('.f2-hand-links image')), kopf: mitte(f.querySelector('.f-koerper image[href*=koerper]')),
                                     fuss: mitte(f.querySelector('.f2-fuss-links image')), blau: Boolean(f.querySelector('image[href$="hand-links-blau.png"]')) };
                    f.remove();
                  }
                  return { aus, klein: franzi('froh', 'irgendwo', { groesse: '1' }).className };
                }""")
            b.close()
        a = lage["aus"]
        self.assertNotIn("f-gross", lage["klein"], "ohne Platz bleibt es beim Kopf")
        self.assertLess(a["jubel"]["hand"][1], a["jubel"]["kopf"][1], "Jubeln: Hände oben")
        self.assertGreater(a["froh"]["hand"][1], a["froh"]["kopf"][1], "Ruhe: Hände unten")
        self.assertLess(abs(a["essen"]["hand"][0] - a["essen"]["kopf"][0]), 70, "Essen: Hand vor dem Mund")
        self.assertLess(abs(a["runter"]["fuss"][1] - a["froh"]["fuss"][1]), 15, "Hocke: Füße bleiben am Boden")
        self.assertTrue(a["froh"]["blau"], "Arme haben die Körperfarbe")


if __name__ == "__main__":
    unittest.main()
