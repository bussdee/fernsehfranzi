"""8.0.121: Einsatz-Erkennung im Audio-Faden (AudioWorklet) für Klatschen; Klatsch-Rhythmus nutzt sie, alter Weg als Rückfall."""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lies(*teile):
    with open(os.path.join(REPO, "web", "js", *teile), encoding="utf-8") as f:
        return f.read()


class Worklet(unittest.TestCase):
    def test_prozessor(self):
        s = lies("spiele", "mikro-worklet.js")
        self.assertIn('registerProcessor("ff-einsatz"', s)
        self.assertIn("this.kurz * this.faktor", s)          # Dauerlärm löst nicht aus
        self.assertIn("currentTime + i / sampleRate", s)     # Zeit auf die Probe genau

    def test_hoerer_mit_rueckfall(self):
        s = lies("spiele", "mikro.js")
        self.assertIn("export async function einsatzHoerer", s)
        self.assertIn("if (!ac.audioWorklet", s)
        h = lies("spiele", "handys.js")
        self.assertIn("einsatzHoerer(ctx(), m.quelle", h)
        self.assertIn("if (!hoerer) {", h)


if __name__ == "__main__":
    unittest.main()
