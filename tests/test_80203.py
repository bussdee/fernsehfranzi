"""8.0.203: eigene Songs mit Bund 5-12 - das Griffbrett zeigt so viele Bünde, wie der Song greift, der Fingerpunkt sitzt
auf dem Brett; der Griff kommt aus dem Schritt selbst (gleicher Ton an zwei Stellen)."""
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

RIFF = [["D", 7], None, None, ["D", 7], None, None, ["A", 7], ["D", 6], ["A", 0], None, ["E", 5], None]


class HoheBuende(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.ordner = tempfile.TemporaryDirectory()
        cls.hub = neuer_hub(cls.ordner.name, Uhr(MITTWOCH))
        cls.hub.bass_linie_speichern({"linie": {"titel": "Hoch oben", "tempo": 60, "teilung": 2, "schritte": RIFF}})
        cls.srv = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"), cls.ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.srv.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close(); cls.ordner.cleanup()

    def test_griffbrett_bis_bund_7(self):
        kontext = self.browser.new_context(viewport={"width": 1920, "height": 1080})
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(self.url.rstrip("/") + "/#spiel-bassabenteuer")          # 8.1: im Musikstudio - Deep-Link
        for text in ("Meine Songs", "Hoch oben", "Anhören"):
            s.wait_for_function("t => [...document.querySelectorAll('.ba-seite .knopfreihe .knopf')].some(k => k.textContent.includes(t))", arg=text)
            s.locator(".ba-seite .knopfreihe .knopf", has_text=text).first.click()
        s.wait_for_selector(".ba-punkt:not([hidden])")
        d = s.evaluate("""(() => { const p = document.querySelector('.ba-punkt'), b = document.querySelector('.ba-saiten');
            const r = p.getBoundingClientRect(), q = b.getBoundingClientRect();
            return { nr: document.querySelectorAll('.ba-bundnr').length, bund: p.style.getPropertyValue('--b'),
                     drin: r.left >= q.left && r.right <= q.right,
                     noten: [...document.querySelectorAll('.nb-note')].map(n => n.textContent) }; })()""")
        self.assertEqual(d["nr"], 7)                        # Bünde 1..7 beschriftet
        self.assertEqual(d["bund"], "7")                    # erster Ton D-Saite 7. Bund
        self.assertTrue(d["drin"])                          # Punkt auf dem Brett, nicht daneben
        self.assertIn("A·7", d["noten"])                    # A auf der D-Saite …
        self.assertIn("A", d["noten"])                      # … und als leere A-Saite (eigener Griff je Schritt)
        self.assertEqual(fehler, [])



class TeilungRunden(unittest.TestCase):
    """Sechzehntel → Achtel geht jetzt auch mit Tönen dazwischen: sie rücken auf den nächsten Schritt."""

    def test_runden(self):
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node fehlt")
        quelle = open(os.path.join(REPO, "web", "js", "eltern-basslinien.js"), encoding="utf-8").read()
        anfang = quelle.index("export function rundenAuf")
        code = quelle[anfang:quelle.index("\n}\n", anfang) + 3]
        with tempfile.TemporaryDirectory() as tmp:
            datei = os.path.join(tmp, "r.mjs")
            open(datei, "w", encoding="utf-8").write(code)
            js = ("const m = await import(process.argv[1]); const E = ['E', 0], A = ['A', 2];"
                  "console.log(JSON.stringify([m.rundenAuf([E, null, null, A, null, null, null, null], 4, 2),"
                  " m.rundenAuf([null, E, A, null], 4, 2)]))")
            r = json.loads(subprocess.run(["node", "--input-type=module", "-e", js, "file://" + datei],
                                          capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r[0], {"schritte": [["E", 0], None, ["A", 2], None], "verschoben": 1, "weg": 0})
        self.assertEqual(r[1]["weg"], 1)                    # zwei Töne auf demselben Platz → einer fällt weg



class TabOhneRaster(unittest.TestCase):
    """Ein breiter Kasten mit ungleichen Abständen (eigenes Beispiel) wird geschätzt, „x2“ dahinter ist kein Ton."""

    def test_reihenfolge_und_hinweis(self):
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node fehlt")
        tab = "\n".join(["G|------------------------------|", "D|-----3-----------------3------|",
                         "A|-5--5---5--3--2--5--5------0--| x2", "E|------------------------------|"])
        js = "const m = await import(process.argv[1]); console.log(JSON.stringify(m.tabLesen(process.argv[2])))"
        r = json.loads(subprocess.run(["node", "--input-type=module", "-e", js,
                                       "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-tab.js"), tab],
                                      capture_output=True, text=True, check=True).stdout)
        toene = ["%s%d" % tuple(x) for x in r["schritte"] if x]
        self.assertEqual(toene, ["A5", "A5", "D3", "A5", "A3", "A2", "A5", "A5", "D3", "A0"])
        self.assertIn("nicht im Takt-Raster", " ".join(r["hinweise"]))


if __name__ == "__main__":
    unittest.main()
