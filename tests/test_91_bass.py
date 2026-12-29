"""9.1: Bass - Takt sehen (Zupf-Tor, Zähllampen, Taktstriche), Rückmeldung beim Zupfen, neue Übungen und Lieder."""
import json
import os
import subprocess
import sys
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import bass_lernen as bl, bass_linien, familie  # noqa: E402

SKRIPT = """
const r = await import(process.argv[1]), b = await import(process.argv[2]);
const soll = r.sollZeiten(1000, 60, 'xxxxx.x');
const f = r.mitzaehler(soll, 100);
const live = [1100, 2100, 3105, 3950, 5230, 6100].map((t) => f(t));
/* Uhr: currentTime springt in 40-ms-Stufen, 100 ms Ausgabe-Verzögerung */
let ms = 0; const ac = { get currentTime() { return Math.floor(ms / 40) * 0.04; }, outputLatency: 0.1 };
const uhr = b.tonUhr(ac, () => ms); const weg = [];
for (ms = 0; ms < 4000; ms += 16) weg.push(uhr() - (ms / 1000 - 0.1));
console.log(JSON.stringify({ live, uhr: Math.max(...weg.slice(60).map(Math.abs)),
  neigung: [r.neigung([{spielen:true,abw:-120},{spielen:true,abw:-90},{spielen:true,abw:10}]), r.neigung([{spielen:true,abw:100},{spielen:true,abw:130}]), r.neigung([{spielen:true,abw:20}])] }));
"""


class Rechnung(unittest.TestCase):
    def test_sofort_und_uhr(self):
        js = lambda n: "file://" + os.path.join(REPO, "web", "js", "spiele", n)  # noqa: E731
        quelle = open(os.path.join(REPO, "web", "js", "spiele", "noten-bahn.js"), encoding="utf-8").read().replace('import { el } from "../gemeinsam.js";', "")
        import base64
        bahn = "data:text/javascript;base64," + base64.b64encode(quelle.encode()).decode()
        aus = subprocess.run(["node", "--input-type=module", "-e", SKRIPT, js("bass-rhythmus.js"), bahn], capture_output=True, text=True, timeout=30)
        self.assertEqual(aus.returncode, 0, aus.stderr)
        e = json.loads(aus.stdout)
        self.assertEqual([x and x["richtung"] for x in e["live"]], ["genau", "genau", "genau", "frueh", "spaet", None], "in der Pause zählt nichts")
        self.assertEqual([x["i"] for x in e["live"][:5]], [0, 1, 2, 3, 4])
        self.assertLess(e["uhr"], 0.02, "die Anzeige läuft glatt mit dem gehörten Ton")
        self.assertEqual(e["neigung"], ["frueh", "spaet", None])


class Inhalte(unittest.TestCase):
    def test_missionen(self):
        ids = [m["id"] for m in bl.MISSIONEN]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 60)
        gesehen, regionen, sticker = set(), {r["id"] for r in bl.REGIONEN}, {s[0] for s in familie.STICKER}
        for m in bl.MISSIONEN:
            with self.subTest(m["id"]):
                self.assertTrue(set(m["voraus"]) <= gesehen, "Voraussetzung steht davor")
                gesehen.add(m["id"])
                self.assertIn(m["region"], regionen)
                self.assertTrue(set(m["faehigkeiten"]) <= set(bl.FAEHIGKEITEN))
                if m.get("sticker"):
                    self.assertIn(m["sticker"], sticker)
                if m["typ"] == "rhythmus":
                    voll = m.get("takt", 4) * m.get("teilung", 1)
                    self.assertEqual(len(m["muster"]) % voll, 0, "ganze Takte")
                    self.assertEqual(len(m.get("toene") or m["muster"]), len(m["muster"]))
                    self.assertLessEqual(m["tempo"] * m.get("teilung", 1), 140, "bleibt spielbar")

    def test_lieder(self):
        self.assertGreaterEqual(len(bass_linien.LIEDER), 13)
        for l in bass_linien.LIEDER:
            schlaege = len(l["schritte"]) / l["teilung"]
            self.assertLessEqual(schlaege, 64, l["titel"])
        self.assertEqual(next(x for x in bass_linien.fuer_tv(REPO) if x["titel"].startswith("Kuckuck"))["takt"], 3)


if __name__ == "__main__":
    unittest.main()
