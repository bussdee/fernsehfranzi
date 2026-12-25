"""8.0.259–8.0.261: Bass-Arcade - Sternen-Fänger, Mäuse-Flucht, Raketen-Badewanne (im Browser, mit Pfeilen statt Mikro)."""
import os
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

AUFBAU = """async (art) => {
  const m = await import("/js/spiele/bass-arcade.js");
  document.body.innerHTML = '<div class="bs-flaeche" style="width:1200px"></div>';
  const f = document.body.firstChild;
  window.__ende = null; window.__info = [];
  const o = { ende: (e) => { window.__ende = e; }, info: (t) => window.__info.push(t), zufall: () => 0.1, dauer_s: 60 };
  window.__spiel = art === "sterne" ? m.sternenFaenger(f, o) : art === "maus" ? m.maeuseFlucht(f, o) : m.raketenBadewanne(f, o);
  return Object.keys(m.ARCADE);
}"""


class BassArcade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.ordner = tempfile.TemporaryDirectory()
        cls.hub = neuer_hub(cls.ordner.name, Uhr(MITTWOCH))
        cls.srv = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"), cls.ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.srv.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close(); cls.ordner.cleanup()

    def seite(self, art):
        s = self.browser.new_page(viewport={"width": 1600, "height": 900})
        self.addCleanup(s.close)
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(fehler, []))
        s.goto(self.url + "datenschutz.html")
        s.wait_for_load_state("domcontentloaded")
        self.assertEqual(s.evaluate(AUFBAU, art), ["sterne", "maus", "rakete"])
        s.add_style_tag(url="/css/start.css")
        return s

    def foto(self, s, art):
        if os.environ.get("FOTOS"):
            s.screenshot(path=os.path.join(os.environ["FOTOS"], art + ".png"))

    def test_sterne_fangen(self):
        s = self.seite("sterne")
        s.evaluate("() => { window.__spiel._neu(); window.__spiel._setzeY(0, 80); }")
        self.assertTrue(s.evaluate("() => window.__spiel.taste('ArrowLeft')"))          # zufall 0.1 -> Spalte 0 = E
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().punkte"), 2)          # zufall 0.1 -> 💫 zählt doppelt
        s.evaluate("() => { window.__spiel._neu(); window.__spiel._setzeY(0, 30); }")
        s.evaluate("() => window.__spiel.beiTon('E')")                                  # zu früh: nichts
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().punkte"), 2)
        s.wait_for_timeout(600); self.foto(s, "sterne")

    def test_maus_flucht(self):
        s = self.seite("maus")
        s.wait_for_function("() => window.__spiel.zustand().loch >= 0")
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().loch"), 0)
        self.foto(s, "maus")
        s.evaluate("() => window.__spiel.beiTon('G')")                                  # falsches Loch: kein Punkt
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().punkte"), 0)
        s.evaluate("() => window.__spiel.beiTon('E')")
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().punkte"), 1)
        self.assertLess(s.evaluate("() => window.__spiel.zustand().dauer"), 4.5)          # Katze wird schneller

    def test_rakete(self):
        s = self.seite("rakete")
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().folge"), ["E", "E", "E"])
        self.foto(s, "rakete")
        s.evaluate("() => window.__spiel.beiTon('A')")                                  # Platsch, Stelle bleibt
        self.assertEqual(s.evaluate("() => window.__spiel.zustand().pos"), 0)
        for _ in range(3):
            s.evaluate("() => window.__spiel.beiTon('E')")
        z = s.evaluate("() => window.__spiel.zustand()")
        self.assertEqual((z["punkte"], z["startet"]), (1, True))
        s.wait_for_function("() => !window.__spiel.zustand().startet", timeout=4000)    # nächste Rakete
        s.evaluate("() => window.__spiel.stopp()")

    def test_level(self):
        """8.0.260: Level 1 = leere Saiten, ab Level 2 nur gegriffene Töne (nie E A D G), Level 5 gewürfelt."""
        s = self.seite("rakete")
        r = s.evaluate("""async () => {
          const m = await import("/js/spiele/bass-spiele.js");
          const a = await import("/js/spiele/bass-arcade.js");
          const out = m.BASS_LEVEL.map((l) => m.levelToene(m.levelBuende(l.nr)));
          const zufall = [...Array(30)].map((_, i) => m.levelToene(m.levelBuende(5, () => (i * 0.137) % 1)));
          document.body.innerHTML = '<div></div>';
          const sp = a.raketenBadewanne(document.body.firstChild, { toene: out[1], zufall: () => 0.1 });
          const label = [...document.querySelectorAll('.ba-tropfen')].map((b) => b.textContent);
          const offen = sp.beiTon("E"), gegriffen = sp.beiTon("F"); sp.stopp();
          const f = document.createElement('div'); f.innerHTML = '<b>E</b><b>A</b><b>D</b><b>G</b>';
          let gespielt = null; const w = m.mitLevel({ beiTon: (n) => { gespielt = n; return true; } }, f, out[2]);
          w.beiTon(out[2][3]);
          return { out, zufall, label, offen, gegriffen, pos: sp.zustand().pos, f: [...f.children].map((b) => b.textContent), gespielt };
        }""")
        self.assertEqual(r["out"][0], ["E", "A", "D", "G"])
        for t in r["out"][1:4] + r["zufall"]:
            self.assertEqual(len(set(t)), 4)
            self.assertFalse(set(t) & {"E", "A", "D", "G"}, t)
        self.assertEqual(r["out"][1], ["F", "A#", "D#", "G#"])
        self.assertEqual(r["label"], ["F", "F", "F"])
        self.assertEqual((r["offen"], r["gegriffen"], r["pos"]), (False, True, 1))     # leere E zählt nicht mehr
        self.assertEqual(r["f"], r["out"][2])
        self.assertEqual(r["gespielt"], "G")


if __name__ == "__main__":
    unittest.main()
