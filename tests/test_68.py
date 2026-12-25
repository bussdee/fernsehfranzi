"""6.8: Stimm-Spiele Möwenflug und „Pst – der Drache schläft“, 6.8.1: Klatsch-Läufer, Ton-Kanone, Stimmen-Erkennung."""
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

from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TON = """navigator.mediaDevices.getUserMedia = async () => {
  const ac = new AudioContext(), o = ac.createOscillator(), g = ac.createGain(), ziel = ac.createMediaStreamDestination();
  o.frequency.value = 520; g.gain.value = 0.6; o.connect(g).connect(ziel); o.start(); return ziel.stream; };"""
KEIN_MIKRO = "navigator.mediaDevices.getUserMedia = async () => { throw new Error('kein Mikro'); };"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class StimmSpiele(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-68-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 11, 18, 15, 0)))
        # 8.1: Die Stimm-Spiele haben keine Kachel mehr - sie wohnen bei Franzi (Reiter „Spielen“, gekauft im Shop)
        from fernsehfranzi import franzi as franzi_mod
        self.hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 4, "preise": {}, "angebote": []}
        self.hub.franzi_zustand = franzi_mod._vollstaendig({}, self.hub.uhr())
        self.hub.franzi_zustand["wunsch"] = {"tag": self.hub.uhr().date().isoformat()}
        self.hub.franzi_zustand["geschichte"] = {"tag": self.hub.uhr().date().isoformat(), "nr": 0, "antwort": True}   # keine Karte, die Tasten fängt
        self.hub.franzi_zustand["besitz"].append("spiel-stimme")
        self.hub.franzi_stand(besuch=True)                       # Begrüßung vorab erledigen (wie test_698)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def oeffnen(self, pw, skript):
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        seite = browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
        self.fehler = []
        seite.on("pageerror", lambda e: self.fehler.append(str(e)))
        seite.add_init_script(skript)
        seite.goto(URL + "/#spiel-franzi")
        seite.wait_for_selector(".fz-raum .fz-figur")
        seite.wait_for_timeout(600)                            # Sperre gegen das Öffnungs-OK
        seite.keyboard.press("ArrowRight")                     # Reiter „Spielen“: die Stimm-Spiele stehen oben
        seite.wait_for_function("() => document.querySelector('.fz-wurzel')?.innerText.includes('Mit Franzi singen')")
        seite.keyboard.press("Enter")
        seite.wait_for_selector(".sp-raster .sp-karte")        # 8.0.55: Menü als Karten
        seite.wait_for_timeout(700)
        return browser, seite

    def test_drache_ohne_mikro_mit_tasten(self):
        with sync_playwright() as pw:
            browser, seite = self.oeffnen(pw, KEIN_MIKRO)
            self.assertIn("Ohne Mikro", seite.inner_text(".overlay"))
            seite.keyboard.press("ArrowRight")                    # zweites Spiel: 8.0.122 Pst – Franzi schläft (statt Drache)
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pst-balken")
            seite.evaluate("() => { Math.random = () => 0.99; }")  # Franzi dreht sich nicht gleich um
            for _ in range(90):                                   # 3 Dinge × 6 Schritte (8.0.154); 8.0.166: dreht Franzi sich genau
                if seite.locator(".sp-raster .sp-karte").count():   # beim Schritt um, geht es von vorn los - weiter schleichen bis fertig
                    break
                if seite.locator(".pst-blase:not([hidden])").count():
                    seite.wait_for_selector(".pst-blase", state="hidden")
                try:
                    seite.wait_for_selector(".pst-tapse.bereit", timeout=3000)   # 8.0.154: erst schleichen, wenn der Fuß hell ist
                except Exception:
                    continue
                seite.keyboard.press("ArrowRight")
            seite.wait_for_selector(".sp-raster .sp-karte", timeout=8000)   # geschafft -> zurück zur Auswahl
            self.assertIn("Zugedeckt", seite.inner_text(".overlay") + "Zugedeckt" * ("nichts gemerkt" in seite.inner_text(".overlay")))
            self.assertEqual(self.hub.aktuell, "spiel-stimme")
            self.assertEqual(self.fehler, [])
            browser.close()

    def test_moewe_steigt_mit_hohem_ton(self):
        with sync_playwright() as pw:
            browser, seite = self.oeffnen(pw, TON)
            self.assertIn("Mikro bereit", seite.inner_text(".overlay"))
            seite.keyboard.press("Enter")                         # Möwenflug
            seite.wait_for_selector("canvas.spielfeld")
            seite.wait_for_timeout(2500)
            seite.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "68-moewenflug.png"))
            self.assertIn("⏱", seite.inner_text(".fz-spiel .punkte"))
            seite.keyboard.press("Escape")                        # STOP: zurück zur Auswahl
            seite.wait_for_selector(".sp-raster .sp-karte")        # 8.0.55: Menü als Karten
            seite.keyboard.press("Escape")                        # zurück in Franzis Zimmer, dann zur Startseite
            seite.wait_for_selector(".fz-spiel", state="detached")
            seite.keyboard.press("Escape")
            seite.wait_for_selector(".overlay", state="detached")
            self.assertEqual(self.fehler, [])
            browser.close()


    def test_stimmen_erkennung_hohe_toene(self):
        """6.8.1: stimmHz erkennt auch hohe Kinderstimmen richtig (tonhoehe aus bass.js geht nur bis 400 Hz)."""
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page()
            seite.goto(URL + "/")
            ergebnis = seite.evaluate("""async () => {
              const { stimmHz } = await import('/js/spiele/stimme.js');
              const rate = 48000, aus = {};
              for (const f of [110, 220, 330, 523, 784, 880]) {
                const p = new Float32Array(4096);
                for (let i = 0; i < p.length; i++) p[i] = 0.5 * Math.sin(2 * Math.PI * f * i / rate) + 0.15 * Math.sin(4 * Math.PI * f * i / rate);
                aus[f] = stimmHz(p, rate);
              }
              const still = new Float32Array(4096);
              const rauschen = Float32Array.from({ length: 4096 }, () => Math.random() - 0.5);
              aus.still = stimmHz(still, rate); aus.rauschen = stimmHz(rauschen, rate);
              return aus; }""")
            for f in (110, 220, 330, 523, 784, 880):
                self.assertAlmostEqual(ergebnis[str(f)], f, delta=f * 0.03, msg="%d Hz" % f)
            self.assertIsNone(ergebnis["still"])
            self.assertIsNone(ergebnis["rauschen"])
            browser.close()

    def test_aussortiert_und_rakete_mit_tasten(self):
        """8.0.213: sechs Stimm-Spiele bleiben; die Franzi-Rakete fliegt ohne Mikro mit OK."""
        with sync_playwright() as pw:
            browser, seite = self.oeffnen(pw, KEIN_MIKRO)
            namen = seite.locator(".sp-karte").all_inner_texts()
            self.assertEqual(len(namen), 6, namen)
            for weg in ("Ton-Kanone", "Klatsch", "Pusteblume", "Tier-Stimmen", "Leise-Spiel", "Ton halten"):
                self.assertNotIn(weg, " ".join(namen))
            seite.keyboard.press("ArrowRight")
            seite.keyboard.press("ArrowRight")                    # Franzi-Rakete
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".fr-wurzel")
            seite.keyboard.down("Enter")
            seite.wait_for_timeout(600)
            seite.keyboard.up("Enter")
            self.assertIn("⭐", seite.inner_text(".fz-spiel .punkte"))
            self.assertEqual(self.fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
