"""8.0.80: Leistungs-Hotfix - keine Dauer-Prozesse (systemctl, pgrep, pactl), sparsame Tonhöhe, PipeWire-Puffer."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "eingabe"))

import eingabe  # noqa: E402
from fernsehfranzi import kern, system  # noqa: E402


class Zaehler(system.System):
    def __init__(self):
        self.aufrufe = []

    def _run(self, befehl, timeout=10, sitzung=False):
        self.aufrufe.append(befehl)
        return subprocess.CompletedProcess(befehl, 0, "ActiveState=inactive\nActiveEnterTimestampMonotonic=0\n\n", "")


class RetropieOhneSystemctl(unittest.TestCase):
    """8.0.93: Zustand aus /run/systemd/units/invocation:<unit> (cgroups waren bei PAMName=login leer)."""
    def setUp(self):
        self.units = tempfile.mkdtemp(prefix="ff-units-")
        self.addCleanup(shutil.rmtree, self.units, True)
        self.s = Zaehler()
        self.s.UNITS = self.units

    def an(self, unit, kennung):
        os.symlink(kennung, os.path.join(self.units, "invocation:" + unit))

    def test_aus_den_zustandsdateien(self):
        self.assertEqual(self.s.retropie_zustand(), (False, 0))
        self.an(system.RETROPIE_UNIT, "2391f0214f904f9aaaf9304eaf0b71c9")
        laeuft, marke = self.s.retropie_zustand()
        self.assertTrue(laeuft)
        self.assertEqual(marke, int("2391f0214f90", 16))
        os.remove(os.path.join(self.units, "invocation:" + system.RETROPIE_UNIT))
        self.assertEqual(self.s.retropie_zustand(), (False, marke))                  # Marke bleibt
        self.an(system.SPIEL_UNIT, "aaaabbbbccccdddd")
        self.assertTrue(self.s.retropie_zustand()[0])                                 # Spiel direkt gestartet
        self.assertEqual(self.s.aufrufe, [])                                          # kein einziger Prozess

    def test_ohne_verzeichnis_systemctl_gemerkt(self):
        self.s.UNITS = os.path.join(self.units, "gibt-es-nicht")
        for _ in range(5):
            self.s.retropie_zustand()
        self.assertEqual(len(self.s.aufrufe), 1)


class Abstaende(unittest.TestCase):
    def test_kopfhoerer_und_tonwache_seltener(self):
        self.assertGreaterEqual(kern.KOPFHOERER_S, 15)


class Emulator(unittest.TestCase):
    def test_aus_proc(self):
        proc = tempfile.mkdtemp(prefix="ff-proc-")
        self.addCleanup(shutil.rmtree, proc, True)
        for nr, name in ((1, "systemd"), (50, "python3")):
            os.makedirs(os.path.join(proc, str(nr)))
            with open(os.path.join(proc, str(nr), "comm"), "w") as f:
                f.write(name + "\n")
        self.assertFalse(eingabe.emulator_laeuft(proc=proc))
        os.makedirs(os.path.join(proc, "77"))
        with open(os.path.join(proc, "77", "comm"), "w") as f:
            f.write("retroarch\n")
        self.assertTrue(eingabe.emulator_laeuft(proc=proc))


class PipeWire(unittest.TestCase):
    def test_dateien_und_installation(self):
        for name in ("50-fernsehfranzi.conf", "50-fernsehfranzi-pulse.conf"):
            pfad = os.path.join(REPO, "system", "pipewire", name)
            self.assertTrue(os.path.isfile(pfad))
            if shutil.which("spa-json-dump"):                                       # Syntax wie PipeWire sie liest
                r = subprocess.run(["spa-json-dump", pfad], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("min", r.stdout)
        with open(os.path.join(REPO, "install", "install.sh")) as f:
            inst = f.read()
        self.assertIn("pipewire-pulse.conf.d/50-fernsehfranzi.conf", inst)
        self.assertIn('"$PW_CONF" "$PW_PULSE"', inst)                               # vorher gesichert / in neu.txt
        with open(os.path.join(REPO, "install", "rollback.sh")) as f:
            self.assertIn("pipewire.conf.d/50-fernsehfranzi.conf", f.read())


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class Tonhoehe(unittest.TestCase):
    def test_genau_und_schnell(self):
        skript = r'''
import fs from "fs";
const s = fs.readFileSync(process.argv[1], "utf8"), a = s.indexOf("export function stimmHz"), b = s.indexOf("\nexport function", a + 10);
const stimmHz = new Function(s.slice(a, b).replace("export ", "") + "; return stimmHz;")();
let schlimmst = 0;
for (let f = 80; f <= 1000; f += 7) { const p = new Float32Array(4096);
  for (let i = 0; i < p.length; i++) { const t = i / 48000; p[i] = 0.3 * Math.sin(2 * Math.PI * f * t) + 0.15 * Math.sin(4 * Math.PI * f * t) + 0.08 * Math.sin(6 * Math.PI * f * t); }
  const r = stimmHz(p, 48000); schlimmst = Math.max(schlimmst, r ? Math.abs(1200 * Math.log2(r / f)) : 9999); }
const ruhe = new Float32Array(4096).map(() => 0.004 * (Math.random() - 0.5));
console.log(JSON.stringify({ schlimmst, ruhe: stimmHz(ruhe, 48000) }));
'''
        r = subprocess.run(["node", "--input-type=module", "-e", skript, os.path.join(REPO, "web", "js", "spiele", "stimme.js")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        import json
        d = json.loads(r.stdout)
        self.assertLess(d["schlimmst"], 20)                 # Cent - keine Oktavfehler mehr von 80 bis 1000 Hz
        self.assertIsNone(d["ruhe"])

    def test_karaoke_prueft_nicht_jedes_bild(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "karaoke.js"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("seit >= 0.125", text)
        self.assertIn("jetzt - zuletzt < 30", text)


if __name__ == "__main__":
    unittest.main()
