"""v9 P10: Bass-Spiele im gemalten Stil - nur das Aussehen ist neu, Regeln und Anzeigen bleiben."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))

import test_v9_oberflaeche as basis  # noqa: E402

AUFBAU = """async ([modul, name]) => {
  const m = await import('/js/spiele/' + modul), { gemalt } = await import('/js/spiele/spielgrafik.js');
  document.querySelector('#probe')?.remove(); window.spiel?.stopp();
  const box = document.createElement('div'), flaeche = document.createElement('div');
  box.id = 'probe'; box.className = 'overlay spiel-seite'; flaeche.className = 'bs-flaeche'; box.append(flaeche); document.body.append(box); gemalt(flaeche, 'bass');
  window.spiel = m[name](flaeche, { zufall: () => 0.99, ende() {} }); }"""


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
class BassGrafik(basis.AmFernseher):
    for _name in [n for n in dir(basis.AmFernseher) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_maeuseflucht(self):
        s = self.seite("klar")
        s.evaluate(AUFBAU, ["bass-arcade.js", "maeuseFlucht"])
        s.wait_for_function("() => window.spiel.zustand().loch === 3")
        self.assertEqual(s.evaluate("() => [...document.querySelectorAll('.ba-loch b')].map((k) => k.textContent)"), ["E", "A", "D", "G"])
        self.assertIn("svg", s.evaluate("() => getComputedStyle(document.querySelector('.ba-loch.kaese .ba-kaese')).backgroundImage"))
        aussen = s.evaluate("""() => { const f = document.querySelector('.ba-mausfeld').getBoundingClientRect();
          return [...document.querySelectorAll('.ba-loch, .ba-loch b')].filter((k) => { const r = k.getBoundingClientRect(); return r.left < f.left || r.right > f.right || r.top < f.top || r.bottom > f.bottom; }).length; }""")
        self.assertEqual(aussen, 0, "Löcher und Saiten-Namen liegen ganz im Feld")
        s.evaluate("() => window.spiel.beiTon('E')")
        self.assertEqual(s.evaluate("() => window.spiel.zustand().punkte"), 0, "falsche Saite zählt nicht")
        s.evaluate("() => window.spiel.beiTon('G')")
        self.assertEqual(s.evaluate("() => window.spiel.zustand().punkte"), 1)
        self.assertEqual(s.inner_text(".bs-anzeige").split(), ["🐭", "1", "❤️❤️❤️", "⏱"] + s.inner_text(".bs-anzeige").split()[-1:])
        self.assertEqual(self.fehler, [])

    def test_doppelter_stern_zaehlt_zwei(self):
        s = self.seite("klar")
        s.evaluate(AUFBAU.replace("0.99", "0.1"), ["bass-arcade.js", "sternenFaenger"])
        s.evaluate("() => { window.spiel._neu(); window.spiel._setzeY(0, 80); window.spiel.beiTon('E'); }")
        self.assertEqual(s.evaluate("() => window.spiel.zustand().punkte"), 2)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
