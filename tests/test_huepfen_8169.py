"""8.0.169: Franzi hüpft aus der Beta - feste Portale über Ebenen hinweg, Vorrats-Bilder im Arbeitsspeicher (Grafikchip des
Pi 3 lief voll: schwarzer Fernseher, danach Schlieren), Grafikspeicher-Grenze für Chromium, lesbare Apps im Elternbereich."""
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


def karte(extra, zeile=8, breite=30):
    k = [" " * breite for _ in range(12)]
    k[8] = "S" + " " * (breite - 2) + "Z"
    k[zeile] = (k[zeile][:10] + extra + k[zeile][10 + len(extra):]) if zeile != 8 else "S" + " " * 8 + extra + " " * (breite - 10 - len(extra)) + "Z"
    k[9] = k[10] = k[11] = "#" * breite
    return k


def ebene(extra, x=20):
    k = [" " * 30 for _ in range(12)]
    k[5] = " " * x + extra + " " * (30 - x - len(extra))
    k[6] = "#" * 30
    return k


SPIEL = r"""
async (lvl) => {
  const m = await import("/js/spiele/huepfen.js?t=" + Date.now());
  document.body.innerHTML = '<div id="box" class="overlay"></div>';
  window.SP = m.default.oeffne(document.getElementById("box"), { hole: (u) => fetch(u).then(r => r.json()), testLevel: lvl, testZustand: (x) => { window.Z = x; } });
  const w = (ms) => new Promise(r => setTimeout(r, ms));
  const feld = () => Math.floor((Z.z.x + 15) / 40) + "," + Math.floor((Z.z.y + Z.z.h - 16) / 40);
  const hin = async (x, y) => { Z.z.x = x * 40 + 5; Z.z.y = y * 40 + 40 - Z.z.h - 2; Z.z.vy = 0; Z.z.lauf = 0; };
  await w(800);
  const erg = {};
  await hin(9, 8);                                                     // ins blaue Portal unten
  for (let i = 0; i < 60 && Z.ebene === "haupt"; i++) await w(33);
  await w(600);
  erg.ebene1 = Z.ebene; erg.feld1 = feld();                            // steht noch im orangen Portal (kein Pingpong)
  await hin(16, 5); await w(300);                                      // weg und wieder hinein
  await hin(20, 5);
  for (let i = 0; i < 60 && Z.ebene !== "haupt"; i++) await w(33);
  await w(300);
  erg.ebene2 = Z.ebene; erg.feld2 = feld();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class Portale(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8169-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 10, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def spiele(self, lvl):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e) + " | " + (e.stack or "")[:600]))
            seite.on("console", lambda m: fehler.append(m.text) if m.type == "error" else None)   # abgefangene Zeichenfehler
            seite.goto(URL + "/level-anleitung.html")
            e = seite.evaluate(SPIEL, lvl)
            browser.close()
        self.assertEqual(fehler, [])
        return e

    def test_portal_in_den_himmel_und_zurueck(self):
        e = self.spiele({"name": "P", "karte": karte("o"), "ebenen": {"himmel": ebene("O")}})
        self.assertEqual((e["ebene1"], e["feld1"]), ("himmel", "20,5"), e)
        self.assertEqual((e["ebene2"], e["feld2"]), ("haupt", "9,8"), e)

    def test_portal_in_die_erde(self):
        e = self.spiele({"name": "P", "karte": karte("o"), "ebenen": {"erde": ebene("O")}})
        self.assertEqual((e["ebene1"], e["feld1"]), ("erde", "20,5"), e)
        self.assertEqual(e["ebene2"], "haupt", e)


class Grafik(unittest.TestCase):
    def test_vorrats_bilder_im_arbeitsspeicher(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        self.assertNotIn('getContext("2d")', js)                       # alle Hilfs-Leinwände mit CPU-Option
        self.assertIn("const CPU = { willReadFrequently: true };", js)
        self.assertIn("g.setTransform(basis)", js)                     # jedes Bild beginnt sauber (keine Schlieren)
        self.assertIn("g.reset?.()", js)

    def test_chromium_grafikspeicher_grenze(self):
        import kiosk
        k = kiosk.Kiosk(tempfile.mkdtemp())
        self.assertIn("--force-gpu-mem-available-mb=%d" % kiosk.GPU_SPEICHER_MB, k.chromium_befehl())
        self.assertLessEqual(kiosk.GPU_SPEICHER_MB, 128)

    def test_apps_im_elternbereich_mit_fernseh_farben(self):
        css = lies("web", "css", "eltern.css")
        self.assertIn(".eh-probe, .eh-spieltest {\n  --bg: #090d14; --flaeche: #151c28;", css)


if __name__ == "__main__":
    unittest.main()


class FranziSpieleZaehlen(unittest.TestCase):
    """8.0.169: Spiele im Reiter „Spielen“ von Franzi (Franzi hüpft, Memory …) liefen ohne Zeitkonto - Franzi ist „frei“."""

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8169z-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 9, 15, 0))                    # Mittwoch, Schultag
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"zeit": {"gaming_min": {"schultag": 2, "frei": 2}}})

    def test_spiel_in_franzi_kostet_gaming_zeit(self):
        ok, _ = self.hub.starte("spiel-franzi")
        self.assertTrue(ok)
        ok, meldung = self.hub.starte("spiel-huepfen", merken=False)
        self.assertTrue(ok, meldung)
        self.assertEqual(self.hub.aktuell, "spiel-huepfen")
        self.assertNotIn("spiel-huepfen", self.hub.zuletzt())          # nicht unter „Weiter, wo du warst“
        for _ in range(int(4 * 60 / web_tick())):
            self.uhr.weiter(web_tick())
            self.hub.letzte_eingabe = self.hub.monoton()
            self.hub.tick()
        self.hub.ort("spiel-franzi")
        ok, meldung = self.hub.starte("spiel-huepfen", merken=False)
        self.assertFalse(ok, "Gaming-Zeit ist aufgebraucht")
        self.assertTrue(self.hub.starte("spiel-franzi")[0], "Franzi selbst bleibt frei")

    def test_franzi_meldet_die_spiele(self):
        js = lies("web", "js", "spiele", "franzi.js")
        self.assertIn('api.sende("/api/start", { id: ZEIT_ID[id], innen: true })', js)
        self.assertIn('api.sende("/api/ort", { app: "spiel-franzi" })', js)
        for kat in re.findall(r'": "(spiel-[a-z]+)"', js[js.index("const ZEIT_ID"):js.index("async function starteSpiel")]):
            if kat in ("spiel-bassabenteuer", "spiel-lieder"):              # 8.1: Bass und Tonstudio zählen wie im Studio
                continue
            self.assertEqual(self.hub.app(kat)["zeit"], "gaming", kat)


def web_tick():
    from fernsehfranzi import kern
    return kern.TICK_S
