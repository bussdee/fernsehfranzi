"""Joypad überall: Hilfezeilen zeigen die Joypad-Knöpfe, Start (P) hält Spiele an, F16/F15 melden gehaltene Richtungen
(eingabe.py), Spiele fragen gehalten()/beimLoslassen() - für Tastatur, Fernbedienung und Joypad gleich."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402

REPO = test_80221.REPO


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class Quelltext(unittest.TestCase):
    def test_halte_spiele_gleich_in_eingabe_und_startseite(self):
        self.assertIn('HALTE_SPIELE = ("spiel-huepfen", "spiel-franzi")', lies("eingabe", "eingabe.py"))
        self.assertIn('HALTE_SPIELE = new Set(["spiel-huepfen", "spiel-franzi"])', lies("web", "js", "start.js"))

    def test_spiele_hoeren_auf_echtes_loslassen(self):
        """Ein keyup-Hörer sähe jeden Einzeldruck des Joypads als Loslassen - dafür gibt es beimLoslassen()."""
        for datei in ("stimmspiele.js", "neigung.js"):
            js = lies("web", "js", "spiele", datei)
            self.assertIn("beimLoslassen(", js, datei)
            self.assertNotIn('"keyup"', js, datei)

    def test_pausierbare_spiele(self):
        for datei in ("huepfen.js", "stimmspiele.js", "handy-duelle.js"):
            self.assertIn("pausierbar = true", lies("web", "js", "spiele", datei), datei)

    def test_player_start_knopf(self):
        self.assertIn('"MediaPlayPause", "p", "P"]', lies("web", "js", "musik.js"))
        self.assertIn('ANHALTEN = new Set(["MediaPause", "p", "P"])', lies("web", "js", "hoerbuch.js"))


@unittest.skipIf(test_80221.sync_playwright is None, "playwright fehlt")
class Joypad(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def steine_oeffnen(self):
        s = self.seite
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-keks')")
        s.click("[data-id=spiel-keks]")
        s.wait_for_selector(".overlay-kopf .hilfe")
        s.wait_for_timeout(700)                         # das OK, das die Kachel geöffnet hat, gehört noch nicht dem Spiel

    def huepfen_oeffnen(self):
        """8.1: Der Steine-Brecher ist weg - die gemeinsame Pause zeigt jetzt „Franzi hüpft“ (eigener Takt, pausierbar)."""
        s = self.seite
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-huepfen')")
        s.click("[data-id=spiel-huepfen]")
        s.wait_for_selector(".overlay-kopf .hilfe")
        s.wait_for_timeout(700)

    def test_hilfezeile_mit_knoepfen(self):
        self.steine_oeffnen()
        s = self.seite
        hilfe = s.locator(".overlay-kopf .hilfe")
        self.assertEqual(hilfe.locator(".pad-a").count(), 1)
        self.assertEqual(hilfe.locator(".pad-b").count(), 1)
        self.assertEqual(hilfe.locator(".pad-start").count(), 1)
        # der Text der Zeile bleibt der alte (Fernbedienung, Tastatur, ältere Tests)
        text = hilfe.evaluate("h => h.textContent")
        self.assertTrue(text.startswith("Pfeile: Platz") and "OK: Helfer bauen" in text and text.endswith("STOP zurück"), text)
        # setzt ein Spiel den Text neu, kommen die Knöpfe wieder
        s.evaluate("() => { document.querySelector('.overlay-kopf .hilfe').textContent = 'OK weiter · STOP zurück'; }")
        s.wait_for_function("document.querySelectorAll('.overlay-kopf .hilfe .pad-taste').length === 2")
        self.assertEqual(s.locator("footer .pad-a").count(), 1)          # Startseite: Ⓐ OK, Ⓑ STOP
        self.assertEqual(self.fehler, [])

    def test_halten_und_loslassen(self):
        e = self.seite.evaluate("""async () => {
          const k = await import('/js/spiele/kern.js');
          const los = [];
          const weg = k.beimLoslassen((t) => los.push(t));
          const tipp = (key, code) => { for (const typ of ['keydown', 'keyup']) window.dispatchEvent(new KeyboardEvent(typ, { key, code: code || key })); };
          const r = {};
          // Joypad: F16, dann Einzeldrücke mit Wiederholung - bleibt gehalten bis F15
          tipp('F16'); tipp('ArrowLeft');
          r.padNachDruck = k.gehalten('ArrowLeft'); r.ersterWiederholt = k.wiederholt();
          tipp('ArrowLeft'); r.zweiterWiederholt = k.wiederholt();
          r.losVorF15 = los.length;
          tipp('F15');
          r.padNachF15 = k.gehalten('ArrowLeft'); r.losNachF15 = [...los];
          // Tastatur / Fernbedienung: keydown ... keyup
          window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
          r.tastatur = k.gehalten('ArrowRight');
          window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', repeat: true }));
          r.tastaturWiederholt = k.wiederholt();
          window.dispatchEvent(new KeyboardEvent('keyup', { key: 'ArrowRight' }));
          r.tastaturLos = k.gehalten('ArrowRight'); r.losAlle = [...los];
          weg();
          return r;
        }""")
        self.assertEqual(e, {"padNachDruck": True, "ersterWiederholt": False, "zweiterWiederholt": True, "losVorF15": 0,
                             "padNachF15": False, "losNachF15": ["ArrowLeft"], "tastatur": True,
                             "tastaturWiederholt": True, "tastaturLos": False, "losAlle": ["ArrowLeft", "ArrowRight"]})

    def test_start_knopf_pausiert(self):
        self.huepfen_oeffnen()
        s = self.seite
        s.keyboard.press("Enter")                       # erstes Level
        s.wait_for_selector("canvas.spielfeld")
        s.keyboard.press("p")                           # Start-Knopf am Joypad
        s.wait_for_selector(".pause-schild")
        self.assertEqual(s.locator(".pause-schild .pad-start").count(), 1)
        s.keyboard.press("ArrowLeft")                   # in der Pause ruht alles
        self.assertEqual(s.locator(".pause-schild").count(), 1)
        s.keyboard.press("p")
        s.wait_for_selector(".pause-schild", state="detached")
        s.keyboard.press("p")
        s.wait_for_selector(".pause-schild")
        s.keyboard.press("Escape")                      # B: Pause zu und zurück ins Level-Menü
        s.wait_for_selector(".pause-schild", state="detached")
        s.wait_for_selector(".knopfreihe .knopf")
        self.assertEqual(s.locator("canvas.spielfeld").count(), 0)
        self.assertEqual(self.fehler, [])

    def test_marken_ausserhalb_des_jump_and_run_wirken_nicht(self):
        """F16/F15 gehen nur an „Franzi hüpft“ - sonst würden sie wie „irgendeine Taste“ wirken."""
        self.steine_oeffnen()
        s = self.seite
        s.evaluate("""() => { window.__gesehen = [];
          const o = FernsehFranzi.zustand.overlay; const alt = o.taste; o.taste = (t) => { window.__gesehen.push(t); return alt(t); }; }""")
        marke = "(c) => { for (const t of ['keydown', 'keyup']) document.dispatchEvent(new KeyboardEvent(t, { key: c, code: c, bubbles: true })); }"
        s.evaluate(marke, "F16")
        s.keyboard.press("ArrowRight")
        s.evaluate(marke, "F15")
        self.assertEqual(s.evaluate("window.__gesehen"), ["ArrowRight"])

    def test_bildschirmfoto(self):
        self.huepfen_oeffnen()
        s = self.seite
        s.keyboard.press("Enter")
        s.wait_for_selector("canvas.spielfeld")
        s.keyboard.press("p")
        s.wait_for_selector(".pause-schild")
        ziel = os.path.join(REPO, ".local", "bildschirm")
        os.makedirs(ziel, exist_ok=True)
        for b, h in ((1920, 1080), (1600, 900)):
            s.set_viewport_size({"width": b, "height": h})
            s.wait_for_timeout(200)
            s.screenshot(path=os.path.join(ziel, f"joypad-pause-{b}.png"))


if __name__ == "__main__":
    unittest.main()
