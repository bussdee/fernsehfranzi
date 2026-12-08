"""8.0.22: Grundschule Klasse 1-4 - jede erzeugte Aufgabe hat die richtige Antwort unter 2-4 verschiedenen Antworten."""
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRUEFUNG = r"""
import { FAECHER, themen } from "%s/web/js/spiele/grundschule.js";
let fehler = [], anzahl = 0, je = {};
for (const [fach] of FAECHER) for (const k of [1, 2, 3, 4]) {
  const t = themen(fach, k);
  je[fach + k] = t.length;
  for (const th of t) for (let i = 0; i < 200; i++) {
    const a = th.naechste(); anzahl++;
    const as = a.antworten.map(String);
    if (!as.includes(String(a.richtig))) fehler.push(`${fach} ${k} ${th.name}: ${a.frage} -> ${a.richtig} fehlt in ${as}`);
    if (new Set(as).size !== as.length) fehler.push(`${fach} ${k} ${th.name}: doppelt ${as}`);
    if (as.length < 2 || as.length > 4) fehler.push(`${fach} ${k} ${th.name}: ${as.length} Antworten`);
    if (!a.frage) fehler.push(`${fach} ${k} ${th.name}: keine Frage`);
  }
}
console.log(JSON.stringify({ anzahl, je, fehler: fehler.slice(0, 10) }));
"""


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class Grundschule(unittest.TestCase):
    def test_alle_aufgaben_stimmen(self):
        import json
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG % REPO], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        erg = json.loads(r.stdout)
        self.assertEqual(erg["fehler"], [])
        for fach in ("mathe", "deutsch", "englisch", "sachkunde"):
            for k in (1, 2, 3, 4):
                self.assertGreaterEqual(erg["je"][fach + str(k)], 2, fach + str(k))
        self.assertGreater(erg["anzahl"], 10000)


if __name__ == "__main__":
    unittest.main()
