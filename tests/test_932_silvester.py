"""9.3.2: Silvester - Countdown ab Mittag am 31.12., die letzte Minute groß, Feuerwerk um Mitternacht."""
import os
import unittest

from test_v9_oberflaeche import AmFernseher as Fernseher, REPO, sync_playwright

FOTOS = os.environ.get("FF_FOTOS")
PASSFORM = open(os.path.join(REPO, "tests", "passform.js"), encoding="utf-8").read()
PASSFORM = PASSFORM[PASSFORM.index("(wo) =>"):]


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Silvester(Fernseher):
    def seite(self, *a, zeit="2026-12-31T15:08:12", **k):
        s = super().seite(*a, **k)
        self.stelle(s, zeit)
        return s

    def stelle(self, s, zeit):
        s.clock.set_fixed_time(zeit)
        s.evaluate("document.dispatchEvent(new Event('visibilitychange'))")          # sonst sieht die Seite erst zur nächsten Minute nach

    def foto(self, s, name):
        if FOTOS:
            s.screenshot(path=os.path.join(FOTOS, name + ".png"))

    def test_stand(self):
        s = self.seite("konsole")
        aus = s.evaluate("""async () => { const { silvesterStand: f } = await import("/js/silvester.js");
          return ["2026-12-31T11:59:59", "2026-12-31T12:00:00", "2026-12-31T23:58:59", "2026-12-31T23:59:00", "2027-01-01T00:00:00", "2027-01-01T00:01:59", "2027-01-01T00:02:00", "2026-11-18T13:00:00"]
            .map((z) => { const x = f(new Date(z)); return x && x.art + " " + x.jahr; }); }""")
        self.assertEqual(aus, [None, "warten 2027", "warten 2027", "gross 2027", "feier 2027", "feier 2027", None, None])

    def test_band_auf_jeder_ansicht(self):
        for ansicht in ("konsole", "klar", "kino", "studio"):
            with self.subTest(ansicht=ansicht):
                s = self.seite(ansicht)
                s.wait_for_selector("#silvester:not([hidden])")
                s.wait_for_selector(".kachel")
                self.assertEqual(s.eval_on_selector_all(".sv-teil b", "e => e.map(x => x.textContent)"), ["08", "51", "48"])
                self.foto(s, "sv-" + ansicht)
                self.assertEqual(s.evaluate(PASSFORM, "main"), [])
                self.assertEqual(self.fehler, [])

    def test_ablauf_bis_neujahr(self):
        s = self.seite("konsole")
        self.stelle(s, "2026-12-31T23:59:23")
        self.assertEqual(s.inner_text(".sv-riesig"), "37")
        self.foto(s, "sv-gross")
        s.keyboard.press("Enter")
        self.assertEqual(s.locator("#silvester-gross").count(), 0)
        self.assertFalse(s.evaluate("Boolean(window.FernsehFranzi.zustand.overlay)"), "die Taste schließt nur den Countdown")
        self.stelle(s, "2027-01-01T00:00:01")
        s.wait_for_timeout(2500)
        self.assertEqual(s.inner_text(".sv-jahr"), "2027")
        self.assertEqual(s.locator(".sv-feuerwerk").count(), 1)
        self.foto(s, "sv-feier")
        self.stelle(s, "2027-01-01T00:02:01")
        s.wait_for_timeout(60)
        self.assertEqual(s.locator("#silvester-gross, #silvester-klein").count(), 0)
        self.assertTrue(s.evaluate("document.getElementById('silvester').hidden"))
        self.assertEqual(self.fehler, [])

    def test_ueber_spiel_und_nachtruhe(self):
        s = self.seite("konsole")
        s.evaluate("window.FernsehFranzi.oeffneApp('spiel-vier')")
        s.wait_for_selector(".overlay")
        self.stelle(s, "2026-12-31T20:00:00")
        self.assertEqual(s.locator("#silvester-klein").count(), 0, "beim Spielen erst in der letzten Minute")
        self.stelle(s, "2026-12-31T23:59:50")
        self.assertEqual(s.inner_text("#silvester-klein"), "Noch 10 Sekunden bis zum großen Knall")
        self.foto(s, "sv-spiel")
        self.stelle(s, "2027-01-01T00:00:02")
        self.assertEqual(s.evaluate("getComputedStyle(document.getElementById('silvester-gross')).pointerEvents"), "none")
        s.wait_for_timeout(1500)
        self.foto(s, "sv-spiel-feier")
        self.stelle(s, "2027-01-01T00:00:15")
        self.assertEqual(s.locator("#silvester-gross").count(), 0)
        self.assertEqual(s.locator(".overlay").count(), 1, "das Spiel läuft weiter")

    def test_nachtruhe(self):
        self.status_mehr = {"gesperrt": {"text": "Jetzt ist Nachtruhe. Schlaf gut!"}}
        s = self.seite("konsole")
        self.stelle(s, "2026-12-31T22:30:00")
        s.wait_for_function("!document.getElementById('sperre').hidden")
        self.stelle(s, "2026-12-31T22:30:00")
        self.assertEqual(s.inner_text("#silvester-klein"), "Noch 1:30:00 bis zum großen Knall")
        self.foto(s, "sv-nacht")


del Fernseher


if __name__ == "__main__":
    unittest.main()
