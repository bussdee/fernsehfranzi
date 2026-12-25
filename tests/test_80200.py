"""8.0.200: Rhythmus aus der Tabulatur (Taktstriche → Sechzehntel, Teilung 1/2/4); Bildrand-Ausgleich für Overscan."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))

from fernsehfranzi import bass_linien as bl, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

NODE = r"""
const m = await import(process.argv[1]);
const r = {};
/* Sechzehntel: E E E (Pause) E E E G E A - Takt 16 Zeichen breit */
r.sechzehntel = m.tabLesen("G|----------------|\nD|----------------|\nA|----------------|\nE|0-0-0-------0-0-|0-3-0-5---------|");
/* derselbe Takt doppelt so breit geschrieben → gleicher Rhythmus */
r.breit = m.tabLesen("G|--------------------------------|\nD|--------------------------------|\nA|--------------------------------|\nE|0---0---0---------------0---0---|");
r.viertel = m.tabLesen("G|--------|\nD|--------|\nA|----2---|\nE|0-------|");
r.sech_echt = m.tabLesen("G|----------------|\nD|----------------|\nA|----------------|\nE|0--3------------|");
r.ohne = m.tabLesen("E|-0-0-3-\nA|-------");
const e = await import(process.argv[2]);
r.hoch = e.umrechnen([["E", 0], ["A", 2]], 1, 4);
r.runter = e.umrechnen([["E", 0], null, null, null, ["A", 2], null, null, null], 4, 1);
r.geht_nicht = e.umrechnen([["E", 0], ["A", 2]], 2, 1);
console.log(JSON.stringify(r));
"""


def kurz(schritte):
    return " ".join(("%s%d" % tuple(s)) if s else "." for s in schritte)


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class TabRhythmus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tab = "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-tab.js")
        # eltern-basslinien.js importiert gemeinsam.js (Browser) - umrechnen() ist reine Rechnung: als Text herauslösen
        quelle = open(os.path.join(REPO, "web", "js", "eltern-basslinien.js"), encoding="utf-8").read()
        anfang = quelle.index("export function umrechnen")
        ende = quelle.index("\n}\n", anfang) + 3
        cls.tmp = tempfile.TemporaryDirectory()
        datei = os.path.join(cls.tmp.name, "umrechnen.mjs")
        open(datei, "w", encoding="utf-8").write(quelle[anfang:ende])
        cls.r = json.loads(subprocess.run(["node", "--input-type=module", "-e", NODE, tab, "file://" + datei],
                                          capture_output=True, text=True, check=True).stdout)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_achtel_aus_dem_takt(self):
        r = self.r["sechzehntel"]
        self.assertEqual(r["teilung"], 2)
        self.assertEqual(kurz(r["schritte"]), "E0 E0 E0 . . . E0 E0 E0 E3 E0 E5 . . . .")

    def test_breite_egal(self):
        self.assertEqual(self.r["breit"]["teilung"], 2)
        self.assertEqual(kurz(self.r["breit"]["schritte"]), "E0 E0 E0 . . . E0 E0")

    def test_viertel(self):
        self.assertEqual(self.r["viertel"]["teilung"], 1)
        self.assertEqual(kurz(self.r["viertel"]["schritte"]), "E0 . A2 .")

    def test_sechzehntel(self):
        self.assertEqual(self.r["sech_echt"]["teilung"], 4)
        self.assertEqual(kurz(self.r["sech_echt"]["schritte"][:4]), "E0 . . E3")

    def test_ohne_taktstriche_grob(self):
        self.assertEqual(self.r["ohne"]["teilung"], 1)
        self.assertTrue(any("Taktstriche" in h for h in self.r["ohne"]["hinweise"]))

    def test_raster_umrechnen(self):
        self.assertEqual(self.r["hoch"], [["E", 0], None, None, None, ["A", 2], None, None, None])
        self.assertEqual(self.r["runter"], [["E", 0], ["A", 2]])
        self.assertIsNone(self.r["geht_nicht"])


class TeilungGespeichert(unittest.TestCase):
    def test_speichern_und_fuer_tv(self):
        with tempfile.TemporaryDirectory() as o:
            bl.speichern(o, {"titel": "Achtel", "tempo": 90, "teilung": 2, "schritte": [["E", 0], None, ["E", 0]]}, datetime(2026, 12, 11))
            bl.speichern(o, {"titel": "Alt", "tempo": 90, "schritte": [["E", 0]]}, datetime(2026, 12, 11))
            tv = {x["titel"]: x for x in bl.fuer_tv(o)}
            self.assertEqual(tv["Achtel"]["teilung"], 2)
            self.assertEqual(tv["Alt"]["teilung"], 1)                         # alte Songs: wie bisher ein Schritt je Schlag
            with self.assertRaises(ValueError):
                bl.speichern(o, {"titel": "x", "tempo": 90, "teilung": 3, "schritte": [["E", 0]]}, datetime(2026, 12, 11))


class Bildrand(unittest.TestCase):
    def test_einstellung_und_kiosk_auftrag(self):
        with tempfile.TemporaryDirectory() as o:
            hub = neuer_hub(o, Uhr(MITTWOCH))
            self.assertEqual(hub.bildschirm()["rand_prozent"], 0)
            hub.einstellungen_aendern({"bildschirm": {"schoner_min": 5, "standby_min": 0, "rand_prozent": 4}})
            self.assertEqual(hub.bildschirm()["rand_prozent"], 4)
            with self.assertRaises(ValueError):
                hub.einstellungen_aendern({"bildschirm": {"schoner_min": 5, "standby_min": 0, "rand_prozent": 20}})
            self.assertIn("bildrand", hub.TESTS)

    def test_kiosk_liest_rand(self):
        import kiosk
        with tempfile.TemporaryDirectory() as o:
            k = kiosk.Kiosk.__new__(kiosk.Kiosk)
            k.daten = o
            self.assertEqual(k.rand_prozent(), 0)
            with open(os.path.join(o, "einstellungen.json"), "w") as f:
                json.dump({"bildschirm": {"rand_prozent": 3}}, f)
            self.assertEqual(k.rand_prozent(), 3)
            self.assertIn("#bildrand", kiosk.ANKER_TEST)

    def test_skript_verkleinert_mittig(self):
        """Das Skript des Kiosks im Browser: 4 % je Rand → alles bei 92 %, auch feste Ebenen, mittig."""
        import kiosk
        from playwright.sync_api import sync_playwright
        with tempfile.TemporaryDirectory() as o:
            hub = neuer_hub(o, Uhr(MITTWOCH))
            srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), o + "/z", ("127.0.0.1", 0))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as p:
                    b = p.chromium.launch()
                    s = b.new_page(viewport={"width": 1920, "height": 1080})
                    s.add_init_script(kiosk.RAND_JS.replace("__P__", "4"))
                    s.goto("http://127.0.0.1:%d/#bildrand" % srv.server_address[1])
                    s.wait_for_selector("#ff-bildrand")
                    r = s.evaluate("(() => { const b = document.getElementById('ff-bildrand').getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; })()")
                    b.close()
            finally:
                srv.shutdown(); srv.server_close()
        links, oben, breite, hoehe = r
        self.assertAlmostEqual(breite, 1920 * 0.92, delta=2)
        self.assertAlmostEqual(hoehe, 1080 * 0.92, delta=2)
        self.assertAlmostEqual(links, 1920 * 0.04, delta=2)
        self.assertAlmostEqual(oben, 1080 * 0.04, delta=2)


if __name__ == "__main__":
    unittest.main()
