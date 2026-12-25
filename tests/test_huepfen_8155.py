"""8.0.155/156: „Franzi hüpft“ - Leben, Kiste und Wunderblöcke, Skateboard, Batterie (Blitze), Sachen im Schwimm-Wasser,
Ebenen Himmel und Erde (Spiel, Eltern-Editor, Kinder-Baukasten, Server).

Historie: entstanden mit 8.0.155 und 8.0.156.
"""
import json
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

from fernsehfranzi import bilder, huepfen_level, web  # noqa: E402
from test_huepfen_8152 import konstante, lies, sprung  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

T = 40


def karte(extra="", breite=30):
    k = [" " * breite for _ in range(12)]
    k[8] = "S" + extra + " " * (breite - 2 - len(extra)) + "Z"
    k[9] = k[10] = k[11] = "#" * breite
    return k


class Regeln(unittest.TestCase):
    def setUp(self):
        self.js = lies("web", "js", "spiele", "huepfen.js")

    def test_skateboard_springt_ein_feld_hoeher(self):
        g, s, l = (konstante(self.js, n) for n in ("SCHWERE", "SPRUNG", "LAUF"))
        normal, _ = sprung(s, g, l)
        brett, _ = sprung(konstante(self.js, "BRETT_SPRUNG"), g, konstante(self.js, "BRETT_TEMPO"), 30)
        self.assertAlmostEqual(brett - normal, T, delta=8)               # +1 Feld

    def test_leben_und_blitze(self):
        js = self.js
        self.assertIn("LEBEN_START = 3", js)
        self.assertIn("STERNE_FUER_LEBEN = 100", js)
        self.assertIn("lauf.leben--", js)
        self.assertIn('if (lauf.leben <= 0)', js)
        self.assertIn('if (t === "m" || t === "M" || t === "b") { blitzen(); return true; }', js)   # Joypad Y
        self.assertIn('if (t === " " && z.blitz) { blitzen(); return true; }', js)                 # Joypad X
        self.assertIn('if (t === "ArrowDown" && blitzen()) return true;', js)                      # Fernbedienung
        self.assertIn('z.blitz = false;', js)                                                      # weg beim Leben-Verlust
        self.assertIn('const BLOCK_INHALT = { "?": "M", "!": "P", "%": "C" };', js)

    def test_ueberall_verfuegbar(self):
        for z in "K?!%uRCd":
            self.assertIn(z, huepfen_level.NEU_ZEICHEN)
        self.assertTrue(set("K?!%u") <= set(huepfen_level.FEST))
        ed = lies("web", "js", "eltern-level-editor.js")
        self.assertIn('["Blöcke", "K?!%u"]', ed)
        self.assertIn('"GQUPRC"', ed)
        self.assertIn('"XoOHAVd"', ed)
        self.assertIn("ebenen: ebenenFuerServer()", ed)
        bau = lies("web", "js", "spiele", "levelbau.js")
        for z in ('["K", "📦", "Kiste"]', '["R", "🛹", "Skateboard"]', '["C", "🔋", "Batterie"]', '["d", "⬇️", "Erdloch"]', '["ebene", "🌍 Ebene"]'):
            self.assertIn(z, bau)
        for n in ("kiste", "wunderblock", "skateboard", "batterie", "erdloch"):
            self.assertIn("spiele/huepfen/%s.png" % n, bilder.BILDPLAETZE)
            self.assertIn('"%s"' % n, lies("web", "js", "eltern-inhalte.js"))
        self.assertIn("🌈 Himmel & Erde", lies("web", "js", "eltern-inhalte.js"))
        a = lies("web", "level-anleitung.html")
        self.assertIn("Himmel und Erde (Ebenen)", a)
        self.assertIn("Skateboard", a)


class Ebenen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_json_mit_ebenen(self):
        himmel = [" " * 40 for _ in range(11)] + ["*" * 40]
        roh = huepfen_level.json_bauen("T", karte("d"), [], ebenen={"himmel": himmel, "erde": [" " * 25] * 12})
        r = huepfen_level.json_lesen(roh)
        self.assertEqual(r["fehler"], [])
        self.assertEqual(list(r["ebenen"]), ["himmel"])                  # leere Erde fällt weg
        self.assertTrue(any("Erdlöcher" in h for h in r["hinweise"]))
        with self.assertRaises(ValueError):
            huepfen_level.json_bauen("T", karte(), [], ebenen={"himmel": [" " * 30] * 11})          # falsche Höhe
        with self.assertRaises(ValueError):
            huepfen_level.json_bauen("T", karte(), [], ebenen={"erde": karte()})                    # Start nur in der Hauptkarte
        with self.assertRaises(ValueError):
            huepfen_level.json_bauen("T", karte(), [], ebenen={"keller": karte()})

    def test_eltern_und_kind_speichern_mit_ebenen(self):
        h = self.hub
        erde = [" " * 30 for _ in range(12)]
        erde[5] = "  K?!%RC" + " " * 22
        r = h.huepfen_level_editor_speichern("", "Keller", karte("d"), ebenen={"erde": erde})
        self.assertEqual(r["fehler"], [])
        self.assertEqual(h.huepfen_level_editor_laden(r["datei"])["ebenen"]["erde"][5], erde[5])
        tv = [l for l in h.huepfen_level_tv() if l["datei"] == r["datei"]][0]
        self.assertIn("erde", tv["ebenen"])
        k = h.huepfen_kind_speichern("", "Mein Keller", karte("K?!%RCd"), {"himmel": erde})
        self.assertEqual(h.huepfen_kind_level()["level"][0]["ebenen"]["himmel"][5], erde[5])
        with self.assertRaises(ValueError):
            h.huepfen_kind_speichern(k["datei"], "Mein Keller", karte(), {"himmel": [" t" + " " * 28] * 12})   # Deko auch in Ebenen gesperrt
        kopie = h.huepfen_level_kopieren(r["datei"])
        self.assertIn("erde", h.huepfen_level_editor_laden(kopie["datei"])["ebenen"])


SPIEL = r"""
async () => {
  const m = await import("/js/spiele/huepfen.js?t=" + Date.now());
  document.body.innerHTML = '<div id="box" class="overlay"></div>';
  window.SP = m.default.oeffne(document.getElementById("box"), { hole: (u) => fetch(u).then(r => r.json()), testZustand: (x) => { window.Z = x; } });
  await new Promise(r => setTimeout(r, 500));
  const k = (t) => window.SP.taste(t), w = (ms) => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 4; i++) k("ArrowRight");   // 8.0.163: ↓ springt im Menü in die nächste Gruppe
  k("Enter"); await w(400);
  const erg = { start: Z.lauf.leben };
  const zu = async (sp) => { for (let i = 0; i < 400; i++) { const d = sp * 40 + 5 - Z.z.x; if (Math.abs(d) < 5) break; Z.z.lauf = d > 0 ? 1 : -1; await w(33); } Z.z.lauf = 0; await w(200); };
  await zu(12); k("Enter"); await w(900);                         // Münz-Block
  erg.muenze = Z.z.sterne;
  await zu(14); k("Enter"); await w(1600);                        // Batterie-Block: rollt heraus
  erg.funde = Z.funde.map((f) => f.c);
  Z.z.blitz = true; k("m"); await w(60); erg.blitz = Z.blitze.length;
  /* 8.0.207: Wunderblöcke und Kiste liegen eine Reihe tiefer (Reihe 4) */
  erg.bloecke = Z.karte[4].slice(12, 15).join("");
  await zu(24); k("Enter"); await w(900);                          // Kiste
  erg.kiste = Z.karte[4][24];
  Z.z.x = 42 * 40 + 5; Z.z.y = 4 * 40; await w(200); k("ArrowUp");  // Leiter hinauf in den Himmel
  for (let i = 0; i < 200 && Z.ebene === "haupt"; i++) await w(33);
  erg.himmel = Z.ebene; erg.sterneHimmel = Z.z.sterne; erg.blitzHimmel = Z.z.blitz;
  Z.z.x = 52 * 40; Z.z.y = 6 * 40; Z.z.vy = 0;                     // unten hinaus = zurück
  for (let i = 0; i < 100 && Z.ebene === "himmel"; i++) await w(33);
  erg.zurueck = Z.ebene; erg.kisteNoch = Z.karte[4][24];          // Zerschlagenes bleibt weg
  Z.z.x = 44 * 40 + 5; Z.z.y = 4 * 40; Z.z.vy = 0;                 // Erdloch
  for (let i = 0; i < 100 && Z.ebene === "haupt"; i++) await w(33);
  erg.erde = Z.ebene;
  await w(800);
  Z.z.x = 66 * 40 + 5; Z.z.y = 6 * 40 - 36 + 40; await w(300); k("ArrowUp");
  for (let i = 0; i < 250 && Z.ebene === "erde"; i++) await w(33);
  await w(400);
  erg.oben = Z.ebene; erg.obenAmBoden = Z.z.amBoden; erg.leben = Z.lauf.leben;
  Z.z.x = 57 * 40; Z.z.y = 7 * 40; Z.z.vy = 5; await w(1200);      // ins Loch: ein Leben weniger
  erg.nachLoch = Z.lauf.leben;
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImBrowser(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8155-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_demo_level_himmel_und_erde(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/level-anleitung.html")                 # leere Seite vom Fernseher (ohne Startseiten-Takte)
            e = seite.evaluate(SPIEL)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["start"], 3)
        self.assertEqual(e["muenze"], 5)
        self.assertIn("C", e["funde"])
        self.assertEqual(e["blitz"], 1)
        self.assertEqual(e["bloecke"][0], "u")
        self.assertEqual(e["kiste"], " ")
        self.assertEqual(e["himmel"], "himmel")
        self.assertEqual(e["sterneHimmel"], 5)                             # Zustand geht mit
        self.assertEqual(e["zurueck"], "haupt")
        self.assertEqual(e["kisteNoch"], " ")
        self.assertEqual(e["erde"], "erde")
        self.assertEqual(e["oben"], "haupt", e)
        self.assertEqual(e["nachLoch"], e["leben"] - 1)


if __name__ == "__main__":
    unittest.main()
