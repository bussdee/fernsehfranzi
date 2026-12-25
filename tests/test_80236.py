"""8.0.236: Keks-Wache - Weg, Wellen, Bauen/Verbessern/Abbauen, ohne Helfer verloren, mit Helfern gewonnen, Spiel mit Tasten."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402  (gleicher Aufbau: Server + Browser)

SIM = """async ([karte, bauen]) => {
  const k = await import('/js/spiele/keks.js');
  const r = k.neueRunde(karte);
  const kand = [];
  for (let x = 0; x < k.SPALTEN; x++) for (let y = 0; y < k.ZEILEN; y++) if (k.frei(r, x, y))
    kand.push([r.weg.filter(([a, b]) => Math.hypot(a - x, b - y) <= 2.2).length, x, y]);
  kand.sort((a, b) => b[0] - a[0]);
  let t = 0;
  while (!r.aus && t < 30 * 60 * 20) {
    if (bauen) { const z = kand.find(([, x, y]) => k.frei(r, x, y)); if (z && r.bonbons >= 10) k.bauen(r, 'puster', z[1], z[2]); }
    k.schritt(r); t++;
  }
  return { aus: r.aus, welle: r.welle, kekse: r.kekse };
}"""


class KeksWache(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def test_regeln_keks(self):
        e = self.seite.evaluate("""async () => {
          const k = await import('/js/spiele/keks.js');
          const aus = {};
          aus.wege = k.KARTEN.map((c) => { const f = k.wegFelder(c.punkte);
            return { anzahl: f.length, innen: f.every(([x, y]) => x >= 0 && y >= 0 && x < k.SPALTEN && y < k.ZEILEN),
                     doppelt: new Set(f.map(String)).size !== f.length, laenge: k.wegLaenge(c.punkte) }; });
          aus.ort = [k.ortAuf(k.KARTEN[0].punkte, 0), k.ortAuf(k.KARTEN[0].punkte, 2.5), k.ortAuf(k.KARTEN[0].punkte, 999)];
          aus.welle1 = k.welle(1).length; aus.welle10 = k.welle(10).map(([a]) => a).includes('waschbaer');
          const r = k.neueRunde(0);
          aus.aufWeg = k.bauen(r, 'puster', 2, 1);
          aus.gebaut = k.bauen(r, 'stern', 5, 3);
          aus.doppelt = k.bauen(r, 'puster', 5, 3);
          aus.bonbons = r.bonbons;
          aus.besser = k.ausbauen(r, r.helfer[0]);
          aus.stufe = r.helfer[0].stufe;
          k.verkaufen(r, r.helfer[0]);
          aus.nachVerkauf = [r.helfer.length, r.bonbons];
          aus.werte = [k.helferWerte('puster', 1).wirkung, k.helferWerte('puster', 3).wirkung, k.ausbauPreis('puster', 3)];
          return aus;
        }""")
        for w in e["wege"]:
            self.assertTrue(w["innen"])
            self.assertFalse(w["doppelt"])
            self.assertGreater(w["laenge"], 15)
        self.assertEqual(e["ort"], [[-1, 1], [1.5, 1], [13, 2]])
        self.assertEqual(e["welle1"], 8)
        self.assertTrue(e["welle10"])
        self.assertFalse(e["aufWeg"])
        self.assertTrue(e["gebaut"])
        self.assertFalse(e["doppelt"])
        self.assertEqual(e["bonbons"], 15)
        self.assertFalse(e["besser"])                       # Ausbau kostet 25, da sind nur 15
        self.assertEqual(e["stufe"], 1)
        self.assertEqual(e["nachVerkauf"], [0, 30])
        self.assertAlmostEqual(e["werte"][1], 2.56)
        self.assertIsNone(e["werte"][2])

    def test_ohne_helfer_verloren_mit_helfern_gewonnen(self):
        ohne = self.seite.evaluate(SIM, [0, False])
        self.assertEqual(ohne["aus"], "verloren")
        self.assertLessEqual(ohne["welle"], 3)
        for karte in range(3):
            mit = self.seite.evaluate(SIM, [karte, True])
            self.assertEqual(mit["aus"], "sieg", karte)
            self.assertEqual(mit["welle"], 10)

    def test_spielen(self):
        s = self.seite
        s.evaluate("localStorage.removeItem('ff-keks')")
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-keks')")
        s.click("[data-id=spiel-keks]")
        s.wait_for_selector(".knopfreihe .knopf:has-text('Küche 🔒')")
        s.keyboard.press("Enter")                            # Wiese
        s.wait_for_selector("canvas.spielfeld")
        s.wait_for_function("document.querySelector('.overlay-kopf .punkte').textContent.includes('🍬 40')")
        s.keyboard.press("Enter")                            # freies Feld: Bau-Menü
        s.wait_for_selector(".kw-menue .knopf.gewaehlt:has-text('Puster')")
        s.keyboard.press("Enter")
        s.wait_for_function("document.querySelector('.overlay-kopf .punkte').textContent.includes('🍬 30')")
        s.keyboard.press("Enter")                            # eigener Helfer: Verbessern-Menü
        s.wait_for_selector(".kw-menue .knopf:has-text('Abbauen')")
        s.keyboard.press("Escape")                           # schließt nur das Menü
        s.wait_for_selector(".kw-menue .knopf", state="detached")
        s.keyboard.press("ArrowUp"); s.keyboard.press("ArrowUp")   # von (5,3) nach (4,1) = Weg
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_selector(".overlay-kopf .hilfe:has-text('Weg')")
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
