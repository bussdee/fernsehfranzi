"""8.0.28: Labyrinth-Abenteuer - Schlüssel-Tür und Rätsel-Tür liegen auf dem Weg, der Schlüssel ist vor der Tür erreichbar."""
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRUEFUNG = r"""
const leer = () => ({ dataset: {}, style: {}, classList: { add() {}, remove() {} }, append() {}, addEventListener() {} });
globalThis.document = { documentElement: leer(), body: leer(), createElement: leer, querySelectorAll: () => [], querySelector: () => null,
                        getElementById: () => null, addEventListener() {}, hidden: true };
globalThis.window = globalThis; globalThis.addEventListener = () => {}; globalThis.innerWidth = 1600; globalThis.innerHeight = 900;
globalThis.Image = class { set src(_) {} };
const { baue, abenteuerAufbauen } = await import("%s/web/js/spiele/labyrinth.js");
let fehler = [], mitTuer = 0, mitRaetsel = 0;
const R = [[1,0],[0,1],[-1,0],[0,-1]];
const erreichbar = (k, frei) => { const s = new Set(["1,1"]), q = [[1,1]]; while (q.length) { const [x,y] = q.shift();
  for (const [dx,dy] of R) { const nx=x+dx, ny=y+dy; if (frei(k[ny][nx]) && !s.has(nx+","+ny)) { s.add(nx+","+ny); q.push([nx,ny]); } } } return s; };
for (let i = 0; i < 300; i++) {
  const k = baue(15);
  const alle = erreichbar(k, (v) => v === 0); let schatz = [1,1];
  for (const f of alle) { const [x,y] = f.split(",").map(Number); if (x + y > schatz[0] + schatz[1]) schatz = [x,y]; }
  const sch = abenteuerAufbauen(k, schatz);
  const tueren = k.flat().filter((v) => v === 2).length, raetsel = k.flat().filter((v) => v === 3).length;
  if (tueren) mitTuer++; if (raetsel) mitRaetsel++;
  const ohne = erreichbar(k, (v) => v === 0);
  if (tueren && !sch) fehler.push("Tür ohne Schlüssel");
  if (sch && !ohne.has(sch.x + "," + sch.y)) fehler.push("Schlüssel hinter der Tür");
  if ((tueren || raetsel) && ohne.has(schatz.join(","))) fehler.push("Schatz ohne Tür erreichbar");
  if (!erreichbar(k, (v) => v !== 1).has(schatz.join(","))) fehler.push("Schatz gar nicht erreichbar");
}
console.log(JSON.stringify({ fehler: fehler.slice(0, 5), mitTuer, mitRaetsel }));
process.exit(0);
"""


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class Abenteuer(unittest.TestCase):
    def test_tueren_sinnvoll(self):
        import json
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG % REPO], capture_output=True, text=True, timeout=60, cwd=REPO)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        erg = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(erg["fehler"], [])
        self.assertGreater(erg["mitTuer"], 250)
        self.assertGreater(erg["mitRaetsel"], 250)


if __name__ == "__main__":
    unittest.main()
