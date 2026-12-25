"""RC-Wettrennen (Handyspiel mit Neige-Steuerung): Rennen und Punkte auf dem Server, Strecken am Fernseher.

Historie: entstanden mit 8.0.149.
"""
import json
import os
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import raum as raum_mod  # noqa: E402


class Rennen(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.r = raum_mod.Raum(monoton=lambda: self.t)
        self.a = self.r.beitreten("Mia")[0]
        self.b = self.r.beitreten("Ben")[0]
        self.c = self.r.beitreten("Oma")[0]
        self.r.starte("rennen", stufe=2)
        self.s = self.r.spiel

    def weiter(self, s):
        self.t += s
        self.r.tick()

    def test_lenkfeld_stufe_und_start(self):
        z = self.r.zustand_fuer(self.a)
        self.assertEqual((z["steuerung"], z["ansicht"]), ("neigen", "lenken"))
        self.assertIn("Bremsen", z["text"], "Profi erklärt das Bremsen")
        tv = self.s.fuer_tv()
        self.assertEqual((tv["phase"], tv["stufe"], tv["runden"], tv["rennen"]), ("zeigen", 2, 3, 1))
        self.r.tv_aktion({"art": "ziel", "sid": self.a})
        self.assertEqual(self.s.im_ziel, [], "vor dem Start zählt nichts")
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.assertEqual(self.s.phase, "fahren")

    def test_runden_ziel_und_punkte(self):
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.r.tv_aktion({"art": "runde", "sid": self.a, "n": 2})
        self.r.tv_aktion({"art": "runde", "sid": self.a, "n": 99})     # gibt es nicht
        self.assertEqual(self.s.runde[self.a], 2)
        self.assertIn("Runde 2 von 3", self.r.zustand_fuer(self.a)["text"])
        for sid in (self.b, self.a, self.a, self.c):
            self.r.tv_aktion({"art": "ziel", "sid": sid})
        p = {s["id"]: s["punkte"] for s in self.r.alle()}
        self.assertEqual((p[self.b], p[self.a], p[self.c]), (3, 2, 1))
        self.assertIn("Platz 2", self.r.zustand_fuer(self.a)["text"])

    def test_nach_dem_sieger_ist_bald_schluss(self):
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.r.tv_aktion({"art": "ziel", "sid": self.a})
        self.assertTrue(self.s.fuer_tv()["schluss_bald"])
        self.assertIn("schon im Ziel", self.r.zustand_fuer(self.b)["text"])
        self.weiter(self.s.NACH_SIEGER_S - 1)
        self.assertEqual(self.s.phase, "fahren")
        self.weiter(1.1)
        self.assertEqual(self.s.phase, "auswerten")

    def test_drei_rennen_drei_strecken(self):
        strecken = []
        for _ in range(3):
            strecken.append(self.s.strecke)
            self.weiter(self.s.ZEIGEN_S + 0.1)
            self.weiter(self.s.FAHREN_S + 0.1)
            self.weiter(self.s.AUSWERTEN_S + 0.1)
        self.assertIsNone(self.r.spiel)
        self.assertEqual(sorted(strecken), [0, 1, 2])


NODE = r"""
import { baueStrecke, naechster, startplaetze, BREITE, FELD_B, FELD_H, STRECKEN } from "./web/js/spiele/rennen-strecke.js";
const aus = [];
for (let nr = 0; nr < STRECKEN.length; nr++) {
  const s = baueStrecke(nr);
  let enge = Infinity;
  for (let i = 0; i < s.N; i++) for (let j = i + 1; j < s.N; j++) {
    if (Math.min(j - i, s.N - (j - i)) < s.N / 8) continue;
    enge = Math.min(enge, Math.hypot(s.punkte[i][0] - s.punkte[j][0], s.punkte[i][1] - s.punkte[j][1]));
  }
  const schritte = s.punkte.map((p, i) => Math.hypot(p[0] - s.punkte[(i + 1) % s.N][0], p[1] - s.punkte[(i + 1) % s.N][1]));
  const start = startplaetze(s, 8);
  aus.push({ nr, enge, laenge: s.laenge, kontrolle: s.kontrolle,
    imFeld: s.punkte.every(([x, y]) => x > BREITE && x < FELD_B - BREITE && y > BREITE && y < FELD_H - BREITE),
    gleichmaessig: Math.max(...schritte) < 0.25 && Math.min(...schritte) > 0.15,
    deko: s.deko.length, dekoFrei: s.deko.every((d) => naechster(s, d.x, d.y).abstand >= BREITE * 0.95),
    startAufStrasse: start.every((p) => naechster(s, p.x, p.y).abstand < BREITE / 2),
    startHinterLinie: start.every((p) => p.index > s.N / 2),
    startGetrennt: start.every((p, i) => start.every((q, j) => i === j || Math.hypot(p.x - q.x, p.y - q.y) > 0.5)) });
}
console.log(JSON.stringify(aus));
process.exit(0);
"""

AUTOPILOT = r"""
import { baueStrecke, startplaetze, fahrSchritt, kontrollpunkt } from "./web/js/spiele/rennen-strecke.js";
const aus = [];
for (const stufe of [1, 2]) for (let nr = 0; nr < 3; nr++) {
  const s = baueStrecke(nr);
  const a = { ...startplaetze(s, 1)[0], v: 0, runde: 1, naechsteKontrolle: 1 };
  const ereignisse = [];
  let t = 0, abkuerzung = null;
  while (t < 120 && !ereignisse.includes("ziel")) {
    const vorne = s.punkte[(a.index + 6) % s.N];
    const w = Math.atan2(vorne[1] - a.y, vorne[0] - a.x);
    const lenkung = stufe === 1 ? [Math.cos(w), Math.sin(w)]                          /* dahin neigen, wo es hingeht */
      : [Math.max(-1, Math.min(1, Math.atan2(Math.sin(w - a.w), Math.cos(w - a.w)) * 2)), 0];
    fahrSchritt(a, lenkung, stufe, s, 1 / 30);
    const e = kontrollpunkt(a, s, 3);
    if (e) ereignisse.push(e);
    t += 1 / 30;
  }
  /* Nur über die Linie fahren (ohne die anderen Kontrollpunkte) zählt keine Runde */
  const b = { ...startplaetze(s, 1)[0], v: 0, runde: 1, naechsteKontrolle: 1 };
  for (let i = 0; i < 40; i++) { b.index = (b.index + 1) % s.N; kontrollpunkt(b, s, 3); }
  abkuerzung = b.runde;
  aus.push({ stufe, nr, zeit: Math.round(t), ereignisse, abkuerzung });
}
console.log(JSON.stringify(aus));
process.exit(0);
"""


class Fahren(unittest.TestCase):
    def test_autopilot_schafft_drei_runden(self):
        r = subprocess.run(["node", "--input-type=module", "-e", AUTOPILOT], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in json.loads(r.stdout.strip().splitlines()[-1]):
            with self.subTest(stufe=f["stufe"], strecke=f["nr"]):
                self.assertEqual(f["ereignisse"], ["runde", "runde", "ziel"])
                self.assertLess(f["zeit"], 90, "drei Runden passen locker in die Rennzeit")
                self.assertGreater(f["zeit"], 15, "nicht unrealistisch schnell")
                self.assertEqual(f["abkuerzung"], 1, "nur über die Linie fahren zählt keine Runde")



class Strecken(unittest.TestCase):
    def test_strecken_fahrbar_und_fair(self):
        r = subprocess.run(["node", "--input-type=module", "-e", NODE], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        for s in json.loads(r.stdout.strip().splitlines()[-1]):
            with self.subTest(strecke=s["nr"]):
                self.assertGreater(s["enge"], 1.25 * 1.5, "zwei Streckenteile berühren sich nie")
                self.assertTrue(s["imFeld"])
                self.assertTrue(s["gleichmaessig"], "der Index misst den Fortschritt")
                self.assertGreater(s["laenge"], 25)
                self.assertEqual(len(set(s["kontrolle"])), 4)
                self.assertGreaterEqual(s["deko"], 10)
                self.assertTrue(s["dekoFrei"], "Bäume und Reifen stehen nie auf der Straße")
                self.assertTrue(s["startAufStrasse"] and s["startHinterLinie"] and s["startGetrennt"])

    def test_tafel_ist_eingebunden(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "handys.js"), encoding="utf-8") as f:
            h = f.read()
        self.assertIn('import { rennTafel } from "./rennen.js"', h)
        self.assertIn('spiel: "rennen", stufe: 2', h)


if __name__ == "__main__":
    unittest.main()
