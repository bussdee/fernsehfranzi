"""8.0.153: Mikrofon - Pegel in dB mit fester Skala, ruhiger Anzeige und Zimmer-Grundpegel; Einmessung ohne Nullen.

Anlass: Am Fernseher war eine Einmessung mit Stille = 0,0 gespeichert (das USB-Mikro lieferte beim Anlaufen nur Nullen),
und die Skala passte sich laufend an die letzte Spitze an - Zimmergeräusche schlugen fast voll aus.

Historie: entstanden mit 8.0.153.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import daten  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


SIM = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const teil = src.slice(src.indexOf("const BODEN_DB"), src.indexOf("export async function mikroOeffnen"));
const { pegelSchritt, zuDb } = new Function(teil.replace(/export /g, "") + "; return { pegelSchritt, zuDb };")();
const lauf = (werte, z) => werte.map((r) => pegelSchritt(z, r > 0 ? zuDb(r) : -81, 1 / 30));
const zimmer = () => 0.006 + 0.004 * Math.sin(Math.random() * 6.28);       // Rauschen ±
const erg = {};
let z = { pegel: -80, grund: zuDb(0.02), spanne: 28 };
erg.still = lauf(Array.from({ length: 150 }, zimmer), z);                    // 5 s Zimmer
erg.grundNachStille = z.grund;
erg.sprechen = lauf(Array.from({ length: 60 }, () => 0.15), z);              // 2 s laut
erg.grundNachSprechen = z.grund;
erg.danach = lauf(Array.from({ length: 30 }, zimmer), z);                    // 1 s wieder still
z = { pegel: -80, grund: -40, spanne: 28 };
erg.nullen = lauf(Array.from({ length: 60 }, () => 0), z);                   // Mikro läuft an: nur Nullen
erg.grundNachNullen = z.grund;
console.log(JSON.stringify(erg));
"""


class Pegel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "-e", SIM, os.path.join(REPO, "web", "js", "spiele", "mikro.js")],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        cls.e = json.loads(out)

    def test_zimmer_bleibt_ruhig(self):
        e = self.e
        self.assertLess(max(e["still"][30:]), 0.1)            # Zimmer-Rauschen schlägt nicht aus
        self.assertLess(max(e["danach"][15:]), 0.15)          # nach dem Sprechen schnell wieder ruhig

    def test_sprechen_voll_und_grund_bleibt(self):
        e = self.e
        self.assertGreater(min(e["sprechen"][5:]), 0.85)      # laut = voll, ohne Zappeln
        self.assertLess(e["grundNachSprechen"] - e["grundNachStille"], 1.5)   # Sprechen hebt den Zimmerpegel kaum (dB)

    def test_nullen_ziehen_den_grund_nicht_auf_null(self):
        self.assertEqual(self.e["grundNachNullen"], -40)
        self.assertEqual(max(self.e["nullen"]), 0)

    def test_quelltext(self):
        js = lies("web", "js", "spiele", "mikro.js")
        self.assertIn('tiefen.type = "highpass"', js)
        self.assertIn("Das Mikro liefert noch kein Signal", js)
        self.assertIn("Mikro startet", js)
        self.assertNotIn("spitze * 0.995", js)                 # die wandernde Skala ist weg
        self.assertIn("Zimmer ${Math.round(w.grundDb", lies("web", "js", "spiele", "stimmspiele.js"))


class Einmessung(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_stille_null_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.hub.mikro_einmessen(0.0, 0.0448)

    def test_alte_kaputte_einmessung_zaehlt_nicht(self):
        daten.schreibe_json(self.hub._pfad("mikro.json"), {"grund": 0.0, "sprechen": 0.0448, "zeit": "2026-12-09T13:19"})
        m = self.hub.mikro_messung()
        self.assertEqual((m["grund"], m["sprechen"], m["zeit"]), (0.02, 0.15, ""))
        self.hub.mikro_einmessen(0.008, 0.2)
        self.assertEqual(self.hub.mikro_messung()["grund"], 0.008)


if __name__ == "__main__":
    unittest.main()
