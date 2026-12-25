"""8.0.238: Franzi erschrickt bei lautem Krach - nur bei offener Franzi-App, Schwelle aus der Mikro-Einmessung."""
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

from fernsehfranzi import franzi, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                          # pragma: no cover
    sync_playwright = None

NACHMITTAG = datetime(2026, 12, 16, 15, 0)

RECHNER = """async () => {
  const m = await import("/js/spiele/franzi-schreck.js?t=" + Date.now());
  const sprechen = m.sprechPegel({ grund: 0.0055, sprechen: 0.5359 });          // Einmessung am Fernseher (09.12.)
  const r = m.schreckRechner(sprechen);
  const lauf = (werte, t0) => werte.map(([rms, spitze], i) => r({ rms, spitze }, t0 + i * 50));
  return {
    sprechen, ohneMessung: m.sprechPegel(null), kaputteMessung: m.sprechPegel({ grund: 0, sprechen: 0 }),
    reden: lauf(Array(40).fill([0.54, 2.0]), 0).some(Boolean),                 // normal laut sprechen: nie
    kurzLaut: lauf([[1.5, 2], [1.5, 2], [0.3, 1]], 10000).some(Boolean),       // nur 100 ms laut: nein
    schreien: lauf([[1.4, 2.5], [1.5, 2.6], [1.6, 2.8]], 20000),               // 150 ms Schreien: ja, beim dritten Fenster
    gesperrt: lauf([[3, 4], [3, 4], [3, 4]], 30000).some(Boolean),             // 10 s später: Franzi hört nicht hin
    knall: lauf([[0.4, 3.4]], 61000),                                          // nach der Sperre: ein Knall reicht
  };
}"""

# Nachgebautes Mikro: ein Ton, dessen Lautstärke der Test stellt (window.__lautst.gain.value)
MIKRO = """
navigator.mediaDevices.getUserMedia = async () => {
  const ac = new AudioContext(); const o = ac.createOscillator(); o.frequency.value = 440;
  const g = ac.createGain(); g.gain.value = 0.005; window.__lautst = g;
  const d = ac.createMediaStreamDestination(); o.connect(g).connect(d); o.start();
  window.__mikroOffen = (window.__mikroOffen || 0) + 1;
  return d.stream;
};
"""


def hub_mit_franzi(ordner, **einst):
    uhr = Uhr(NACHMITTAG)
    hub = neuer_hub(ordner, uhr)
    hub.einstellungen_aendern({"franzi": {"aktiv": True, "schreck": True, **einst}})   # 8.1: ab Werk aus - hier an
    hub.franzi_zustand = franzi.neu(uhr.jetzt)
    hub.franzi_zustand["geschichte"] = {"tag": uhr.jetzt.date().isoformat(), "nr": 0, "antwort": True}   # Tagesgeschichte schon beantwortet
    return hub


class Einstellung(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80238-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_ab_werk_aus_und_einschaltbar(self):
        hub = neuer_hub(self.ordner, Uhr(NACHMITTAG))
        hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.assertFalse(hub.franzi_stand()["schreck"])                   # 8.1: ab Werk aus
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "schreck": True}})
        self.assertTrue(hub.franzi_stand()["schreck"])
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "schreck": False}})
        self.assertFalse(hub.franzi_stand()["schreck"])
        with self.assertRaises(ValueError):
            hub.einstellungen_aendern({"franzi": {"aktiv": True, "schreck": "ja"}})


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80238b-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def server(self, hub):
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return "http://127.0.0.1:%d" % srv.server_address[1]

    def test_schwellen(self):
        url = self.server(hub_mit_franzi(self.ordner))
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page()
            s.goto(url + "/level-anleitung.html")
            e = s.evaluate(RECHNER)
            b.close()
        self.assertAlmostEqual(e["sprechen"], 0.5359)
        self.assertEqual(e["ohneMessung"], 0.15)
        self.assertEqual(e["kaputteMessung"], 0.15)
        self.assertFalse(e["reden"])
        self.assertFalse(e["kurzLaut"])
        self.assertEqual(e["schreien"], [False, False, True])
        self.assertFalse(e["gesperrt"])
        self.assertEqual(e["knall"], [True])

    def oeffne(self, pw, url):
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        s = b.new_page(viewport={"width": 1280, "height": 720})
        s.add_init_script(MIKRO)
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(url + "/#spiel-franzi")
        s.wait_for_selector(".fz-raum")
        return b, s, fehler

    def test_franzi_erschrickt_und_beruhigt_sich(self):
        url = self.server(hub_mit_franzi(self.ordner))
        with sync_playwright() as pw:
            b, s, fehler = self.oeffne(pw, url)
            s.wait_for_function("() => window.__mikroOffen === 1")
            s.wait_for_timeout(1500)
            self.assertEqual(s.locator(".franzi-haus.fz-schreck").count(), 0, "leise: nichts")
            s.evaluate("window.__lautst.gain.value = 1")                  # sehr laut (Schreien)
            s.wait_for_selector(".franzi-haus.fz-schreck", timeout=5000)
            satz = s.inner_text(".franzi-haus")
            self.assertTrue(any(x in satz for x in ("laut", "Krach", "erschrocken", "Was war das")), satz)
            self.assertGreater(s.locator(".fz-raum .franzi-staunen").count(), 0, "erschrockenes Gesicht")
            s.evaluate("window.__lautst.gain.value = 0.005")
            s.keyboard.press("Escape")                                    # App zu: Mikro aus, kein Fehler
            s.wait_for_timeout(300)
            b.close()
        self.assertEqual(fehler, [])

    def test_abgeschaltet_kein_mikro(self):
        url = self.server(hub_mit_franzi(self.ordner, schreck=False))
        with sync_playwright() as pw:
            b, s, fehler = self.oeffne(pw, url)
            s.wait_for_timeout(1500)
            self.assertIsNone(s.evaluate("window.__mikroOffen ?? null"), "Mikro bleibt zu")
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
