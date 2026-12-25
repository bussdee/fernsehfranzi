"""8.0.144 (F4): Fehler nicht still schlucken - sendeSicher() wiederholt wichtige Rückmeldungen, protokoll() schreibt in die Konsole,
Wecker/Nacht sagen am Fernseher Bescheid, die Eltern-Seite zeigt Ladefehler in der Karte."""
import glob
import json
import os
import re
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRUEFUNG = r"""
globalThis.localStorage = { getItem: () => "", setItem() {} };
globalThis.document = { cookie: "", documentElement: { dataset: {} }, querySelector: () => null };
let antworten = [], aufrufe = 0;
globalThis.fetch = async () => { aufrufe++; const a = antworten.shift(); if (a === "netz") throw new TypeError("Netz weg");
  return { ok: a < 400, status: a, json: async () => (a < 400 ? { ok: true } : { fehler: "nein" }) }; };
const warnungen = []; console.warn = (...x) => warnungen.push(x.join(" "));
const { sendeSicher, protokoll } = await import("%s/web/js/gemeinsam.js");
const erg = {};
antworten = ["netz", 500, 200]; aufrufe = 0; erg.dritterKlappt = [await sendeSicher("/api/x", {}, [1, 1]), aufrufe];
antworten = ["netz", "netz", "netz"]; aufrufe = 0; erg.aufgegeben = [await sendeSicher("/api/x", {}, [1, 1]), aufrufe];
antworten = [403]; aufrufe = 0; erg.abgelehnt = [await sendeSicher("/api/x", {}, [1, 1]), aufrufe];
erg.protokoll = protokoll("/api/y")(new Error("kaputt"));
erg.warnungen = warnungen;
console.log(JSON.stringify(erg));
process.exit(0);
"""


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class FehlerSichtbar(unittest.TestCase):
    @unittest.skipIf(shutil.which("node") is None, "node fehlt")
    def test_sende_sicher_und_protokoll(self):
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG % REPO], capture_output=True, text=True, timeout=60, cwd=REPO)
        self.assertEqual(r.returncode, 0, r.stderr)
        e = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(e["dritterKlappt"][1], 3)
        self.assertTrue(e["dritterKlappt"][0])
        self.assertEqual(e["aufgegeben"], [False, 3])
        self.assertEqual(e["abgelehnt"], [False, 1], "4xx wird nicht wiederholt")
        self.assertIsNone(e["protokoll"])
        self.assertEqual(len(e["warnungen"]), 3)
        self.assertIn("[/api/y] kaputt", e["warnungen"][-1])

    def test_wecker_und_nacht_melden_sich(self):
        s = lies("web", "js", "start.js")
        self.assertIn('sendeSicher("/api/wecker/aktion"', s)
        self.assertIn('sendeSicher("/api/nacht"', s)

    def test_keine_stillen_api_aufrufe_mehr(self):
        still = []
        for p in glob.glob(os.path.join(REPO, "web", "js", "**", "*.js"), recursive=True):
            for z in lies(p).splitlines():
                if re.search(r'sende\("/api/[^;]*\.catch\(\(\) => \{\}\)', z):
                    still.append(os.path.relpath(p, REPO))
        self.assertEqual(still, [])

    def test_eltern_seite_zeigt_ladefehler(self):
        s = lies("web", "js", "eltern-handy.js")
        self.assertIn("Bilder konnten nicht geladen werden", s)
        self.assertIn("Eigene Wecktöne nicht geladen", s)


if __name__ == "__main__":
    unittest.main()
