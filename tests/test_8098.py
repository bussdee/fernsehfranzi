"""8.0.98: Englisch - Wortschatz in Themen/Stufen, Grammatik, Lernkartei, Schulwörter der Eltern, Wochenbericht."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import kern, lernstand  # noqa: E402

JETZT = datetime(2026, 12, 7, 15, 0)
PRUEF = r"""
import * as e from "%s/web/js/spiele/englisch.js";
const fehler = [];
for (const t of e.THEMEN) {
  if (t.woerter.length < 15 || t.woerter.length > 25) fehler.push(t.id + ": " + t.woerter.length + " Wörter");
  const en = t.woerter.map((w) => w[1]); if (new Set(en).size !== en.length) fehler.push(t.id + ": doppelt");
  for (const s of [1, 2, 3]) { const n = e.themaRunde(t, s); for (let i = 0; i < 60; i++) { const a = n();
    if (!a.antworten.map(String).includes(String(a.richtig))) fehler.push(t.id + " Stufe " + s + ": Lösung fehlt (" + a.frage + ")");
    if (new Set(a.antworten.map(String)).size !== a.antworten.length) fehler.push(t.id + ": doppelte Antwort " + a.antworten);
    if (!a.wort) fehler.push(t.id + ": kein Kartei-Wort"); } }
  for (const w of t.woerter) for (const v of e.verschrieben(w[1])) if (v === w[1]) fehler.push("verschrieben = richtig: " + v);
}
for (const g of e.GRAMMATIK) {
  if (!g.erklaerung.length || g.aufgaben.length < 8) fehler.push(g.id + ": zu wenig");
  for (const [f, r, falsch] of g.aufgaben) if (falsch.includes(r) || new Set(falsch).size !== 3) fehler.push(g.id + ": " + f);
}
const l = e.luecke("elephant"); if (!l.text.includes("_") || !l.antworten.includes(l.richtig)) fehler.push("luecke");
const eig = e.eigeneRunde([{ en: "dog", de: "Hund" }, { en: "cat", de: "Katze" }, { en: "school bag", de: "Ranzen" }, { en: "pen", de: "Kuli" }])();
if (!eig.antworten.includes(eig.richtig)) fehler.push("eigene");
console.log(JSON.stringify({ themen: e.THEMEN.length, grammatik: e.GRAMMATIK.length, fehler }));
"""


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class Inhalte(unittest.TestCase):
    def test_alle_aufgaben_stimmen(self):
        d = tempfile.mkdtemp(prefix="ff-en-")
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "p.mjs")
        with open(p, "w") as f:
            f.write(PRUEF % REPO)
        r = json.loads(subprocess.run(["node", p], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r["fehler"], [])
        self.assertEqual(r["themen"], 12)
        self.assertGreaterEqual(r["grammatik"], 8)


class Kartei(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ff-kartei-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.l = lernstand.Lernstand(os.path.join(self.d, "l.json"))

    def test_falsch_dann_dreimal_richtig(self):
        self.assertEqual(self.l.kartei_melden("dog", "Hund", True, JETZT), {"fach": None})   # richtig ohne Eintrag: nichts
        self.l.kartei_melden("dog", "Hund", False, JETZT)
        self.assertEqual([w["en"] for w in self.l.kartei_liste()], ["dog"])
        for _ in range(3):
            self.l.kartei_melden("dog", "Hund", True, JETZT)
        self.assertEqual(self.l.kartei_liste(), [])
        self.assertEqual(self.l.schwierige_woerter(JETZT), ["dog (Hund)"])

    def test_ungueltig(self):
        with self.assertRaises(ValueError):
            self.l.kartei_melden("", "Hund", False, JETZT)
        with self.assertRaises(ValueError):
            self.l.kartei_melden("dog", "Hund", "ja", JETZT)

    def test_wochenbericht(self):
        self.l.runde("en:tiere:1", "Tiere ⭐", 7, 10, JETZT)
        self.l.kartei_melden("owl", "Eule", False, JETZT)
        t = self.l.wochen_text(JETZT)
        self.assertIn("🇬🇧 Englisch: Tiere", t)
        self.assertIn("owl (Eule)", t)


class Schulwoerter(unittest.TestCase):
    def test_pruefung(self):
        kern._pruefe_inhalte({"witze": [], "quiz": [], "klasse": 3, "englisch": [{"en": "dog", "de": "Hund"}]})
        with self.assertRaises(ValueError):
            kern._pruefe_inhalte({"englisch": [{"en": "dog"}]})
        with self.assertRaises(ValueError):
            kern._pruefe_inhalte({"englisch": [{"en": "dog", "de": "Hund", "x": 1}]})


if __name__ == "__main__":
    unittest.main()
