"""8.0.144 (F2): hafter() im Spiele-Kern - Ereignisse, Zeitgeber und Takte werden beim Schließen gemeinsam abgebaut."""
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRUEFUNG = r"""
const leer = () => ({ dataset: {}, style: {}, classList: { add() {}, remove() {} }, append() {}, addEventListener() {} });
globalThis.document = { documentElement: leer(), body: leer(), createElement: leer, querySelectorAll: () => [], querySelector: () => null,
                        getElementById: () => null, addEventListener() {}, hidden: true };
globalThis.window = globalThis;
globalThis.addEventListener ??= () => {};
const { hafter } = await import("%s/web/js/spiele/kern.js");
const aktiv = new Set();
const ziel = { addEventListener(t, f) { aktiv.add(t + ":" + f.name); }, removeEventListener(t, f) { aktiv.delete(t + ":" + f.name); } };
let ticks = 0, spaet = 0, gestoppt = 0, reihenfolge = [];
const h = hafter();
h.an(ziel, "resize", function groesse() {});
h.an(ziel, "keydown", function taste() {});
h.intervall(() => ticks++, 5);
h.spaeter(() => spaet++, 30);
h.takt({ stopp() { gestoppt++; } });
h.weg(() => reihenfolge.push("erst"));
h.weg(() => { throw new Error("kaputt"); });
h.weg(() => reihenfolge.push("zuletzt angemeldet"));
const vorher = { aktiv: aktiv.size, anzahl: h.anzahl };
const warn = console.warn; let warnungen = 0; console.warn = () => warnungen++;
await new Promise((f) => setTimeout(f, 12));
h.alles();
const ticksBeimStopp = ticks;
await new Promise((f) => setTimeout(f, 40));
h.alles();
console.warn = warn;
console.log(JSON.stringify({ vorher, aktiv: aktiv.size, anzahl: h.anzahl, tickten: ticksBeimStopp > 0, weiter: ticks - ticksBeimStopp,
                             spaet, gestoppt, reihenfolge, warnungen }));
process.exit(0);
"""


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class Hafter(unittest.TestCase):
    def test_alles_wird_abgebaut(self):
        import json
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG % REPO], capture_output=True, text=True, timeout=60, cwd=REPO)
        self.assertEqual(r.returncode, 0, r.stderr)
        e = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(e["vorher"], {"aktiv": 2, "anzahl": 8})
        self.assertEqual(e["aktiv"], 0, "Ereignisse abgemeldet")
        self.assertEqual(e["anzahl"], 0)
        self.assertTrue(e["tickten"])
        self.assertEqual(e["weiter"], 0, "Intervall steht nach alles()")
        self.assertEqual(e["spaet"], 0, "Zeitgeber kam nicht mehr")
        self.assertEqual(e["gestoppt"], 1, "Takt genau einmal gestoppt, auch bei doppeltem alles()")
        self.assertEqual(e["reihenfolge"], ["zuletzt angemeldet", "erst"], "rückwärts abgebaut, ein Fehler hält nicht auf")
        self.assertEqual(e["warnungen"], 1)

    def test_levelbau_nutzt_hafter(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "levelbau.js"), encoding="utf-8") as f:
            s = f.read()
        self.assertIn("hafter()", s)
        self.assertNotIn('removeEventListener("resize"', s)


if __name__ == "__main__":
    unittest.main()
