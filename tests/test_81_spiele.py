"""8.1 (A11): die sieben großen Spiele mit mehr Inhalt - je Spiel: startet ohne JS-Fehler, neue Inhalte erreichbar,
Freischalten greift. Dazu die neuen Sticker-Schwellen am Server."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402  (gleicher Aufbau: Server + Browser)
from test_80236 import SIM  # noqa: E402  (Spieler-Automat der Keks-Wache)
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Sticker(unittest.TestCase):
    def test_neue_schwellen(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-")
        self.addCleanup(shutil.rmtree, ordner, True)
        f = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 15, 0))).familie
        self.assertEqual(f.erfolg("vier", 6), ["vier", "drei-schwer", "vier-schwer"])   # Aufräumen 8.1: „drei-schwer“ = Fuchs
        self.assertEqual(f.erfolg("vier", 8), ["vier-drache"])
        self.assertEqual(f.erfolg("puzzle", 6), ["puzzle", "rallye-nacht", "puzzle-5", "puzzle-6"])
        self.assertEqual(f.erfolg("keks", 6), ["keks", "rallye", "keks-3", "keks-6"])
        self.assertEqual(f.erfolg("memory-franzi", 1), ["memory-franzi"])
        self.assertEqual(f.erfolg("memory-sets", 7), [])
        self.assertEqual(f.erfolg("memory-sets", 8), ["memory-sets"])
        self.assertEqual(f.erfolg("garten-stufe", 5), ["garten-meister"])
        self.assertEqual(f.erfolg("labyrinth", 5), ["labyrinth-burg"])
        self.assertEqual(f.erfolg("labyrinth", 10), ["labyrinth-drache"])
        self.assertEqual(f.erfolg("huepfen", 1), ["huepfen-1"])
        self.assertEqual(f.erfolg("huepfen", 12), ["huepfen-alle"])
        album = {s["id"] for s in f.album()}
        self.assertTrue({"vier-drache", "puzzle-6", "huepfen-alle", "labyrinth-drache"} <= album)


class Spiele(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def oeffne(self, app, vorher=""):
        s = self.seite
        s.evaluate("localStorage.clear();" + vorher)
        s.wait_for_function(f"window.FernsehFranzi && FernsehFranzi.zeige('{app}')")
        s.click(f"[data-id={app}]")

    def zu(self):
        s = self.seite
        s.keyboard.press("Escape")
        if s.locator(".overlay").count():
            s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])

    # ------------------------------------------------------------ Vier in einer Reihe
    def test_vier(self):
        s = self.seite
        e = s.evaluate("""async () => {
          localStorage.clear();
          const v = await import('/js/spiele/vier.js'), st = await import('/js/spiele/spielstand.js');
          const aus = { frei0: v.gegnerFrei(0), frei1: v.gegnerFrei(1), stufen: v.STUFEN.map((x) => x.id) };
          st.freischalten('vier', 'hase'); aus.frei1danach = v.gegnerFrei(1);
          /* Drache gegen Küken: der Drache gewinnt (der Küken-Zug kommt gespiegelt aus dem Rechenkern) */
          const f = Array(42).fill(null); let dran = '🔴', sieger = null, laengster = 0;
          const spiegel = (b) => b.map((z) => (z === '🔴' ? '🟡' : z === '🟡' ? '🔴' : null));
          for (let n = 0; n < 42 && !sieger; n++) {
            const drache = dran === '🔴', s0 = v.STUFEN[drache ? 4 : 0];
            const t0 = performance.now();
            const x = v.computerZug(drache ? f : spiegel(f), s0.tiefe, Math.random, { patzer: s0.patzer, zeit: s0.zeit });
            laengster = Math.max(laengster, performance.now() - t0);
            f[v.freieReihe(f, x) * 7 + x] = dran;
            sieger = v.sieger(f)?.wer; dran = drache ? '🟡' : '🔴';
          }
          aus.sieger = sieger; aus.laengster = laengster;
          /* Anpassung: drei Niederlagen machen den Fuchs gemütlicher */
          const p0 = v.patzerFuer(2);
          st.aendern('vier', (s) => { s.zaehler['verloren-fuchs'] = 3; });
          aus.patzer = [p0, v.patzerFuer(2)];
          return aus;
        }""")
        self.assertEqual(e["stufen"], ["kueken", "hase", "fuchs", "eule", "drache"])
        self.assertEqual((e["frei0"], e["frei1"], e["frei1danach"]), (True, False, True))
        self.assertEqual(e["sieger"], "🔴")
        self.assertLess(e["laengster"], 2500)
        self.assertGreater(e["patzer"][1], e["patzer"][0])
        self.oeffne("spiel-vier", "localStorage.setItem('ff-stand-vier', JSON.stringify({frei: ['hase']}))")
        s.wait_for_selector(".knopf:has-text('Hase')")
        self.assertEqual(s.locator(".knopf.vp-zu").count(), 3)              # Fuchs, Eule, Drache noch zu
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")                                          # Hase
        s.wait_for_selector(".vp-gegner-bild:has-text('🐰')")
        self.zu()

    # ------------------------------------------------------------ Memory
    def test_memory(self):
        s = self.seite
        e = s.evaluate("""async () => {
          localStorage.clear();
          const m = await import('/js/spiele/memory.js'), st = await import('/js/spiele/spielstand.js');
          const aus = { sets: m.SETS.length, voll: m.SETS.every((x) => new Set(x.karten).size >= 15), frei: [m.setFrei(0), m.setFrei(1)] };
          st.freischalten('memory', 'set-lecker'); aus.frei1 = m.setFrei(1);
          const karten = ['a', 'b', 'a', 'c', 'b', 'c'].map((bild) => ({ bild, gefunden: false }));
          aus.paar = m.franziZug(karten, new Map([[0, 'a'], [2, 'a']]));
          aus.zufall = m.franziZug(karten, new Map(), () => 0).length;
          return aus;
        }""")
        self.assertEqual(e["sets"], 8)
        self.assertTrue(e["voll"])
        self.assertEqual(e["frei"], [True, False])
        self.assertTrue(e["frei1"])
        self.assertEqual(e["paar"][:2], [0, 2])
        self.assertEqual(e["zufall"], 2)
        self.oeffne("spiel-memory")
        s.wait_for_selector(".mp-raster .knopf")
        self.assertEqual(s.locator(".mp-raster .knopf.sp-zu").count(), 3)    # Riesig für alle drei Arten zu
        s.locator(".knopf", has_text="Karten").click()
        s.wait_for_selector(".mp-sets .knopf")
        self.assertEqual(s.locator(".mp-sets .knopf.sp-zu").count(), 7)
        s.keyboard.press("Escape")                                         # zurück zur Auswahl
        s.wait_for_selector(".mp-raster")
        s.keyboard.press("ArrowRight"); s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")                                          # Klein gegen Franzi
        s.wait_for_selector(".mp-franzi")
        self.assertEqual(s.locator(".memory-feld .karte").count(), 12)
        self.zu()
        self.oeffne("spiel-memory", "localStorage.setItem('ff-stand-memory', JSON.stringify({frei: ['riesig']}))")
        s.wait_for_selector(".mp-raster .knopf")
        s.locator(".mp-raster .knopf", has_text="Riesig").first.click()
        s.wait_for_selector(".mp-riesig .karte")
        self.assertEqual(s.locator(".memory-feld .karte").count(), 30)
        self.zu()

    # ------------------------------------------------------------ Schiebe-Puzzle
    def test_puzzle(self):
        s = self.seite
        e = s.evaluate("""async () => {
          localStorage.clear();
          const p = await import('/js/spiele/puzzle.js'), st = await import('/js/spiele/spielstand.js');
          const aus = { szenen: p.SZENEN.length, frei: [p.szeneFrei(2), p.szeneFrei(3)] };
          st.freischalten('puzzle', 'bild-' + p.SZENEN[3].id); aus.frei3 = p.szeneFrei(3);
          return aus;
        }""")
        self.assertEqual(e["szenen"], 12)
        self.assertEqual(e["frei"], [True, False])
        self.assertTrue(e["frei3"])
        self.oeffne("spiel-puzzle", "localStorage.setItem('ff-stand-puzzle', JSON.stringify({frei: ['6'], zahlen: true}))")
        s.wait_for_selector(".puzzle-bild")
        self.assertEqual(s.locator(".puzzle-bild.pp-zu").count(), 9)
        s.keyboard.press("Enter")                                          # erstes Bild
        s.wait_for_selector(".knopf:has-text('Riesig (6×6)')")
        s.locator(".knopf", has_text="Riesig (6×6)").click()
        s.wait_for_selector(".pp-brett.pp-zahlen .puzzle-teil")
        self.assertEqual(s.locator(".puzzle-teil").count(), 36)
        for t in ("ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown"):
            s.keyboard.press(t)
        self.assertRegex(s.text_content(".overlay-kopf .punkte"), r"\d+ Züge")
        self.zu()

    # ------------------------------------------------------------ Franzis Garten
    def test_garten(self):
        s = self.seite
        e = s.evaluate("""async () => {
          const g = await import('/js/spiele/garten.js');
          const MIN = 60000, dez = Date.UTC(2026, 11, 22, 12), juli = Date.UTC(2026, 6, 1, 12);
          const st = g.neu(dez);
          const aus = { saison: [g.saison(dez), g.saison(juli)], stufe1: g.gaertnerStufe(st) };
          aus.tanne1 = g.samenFrei(st, 'tanne', dez); aus.tomate1 = g.samenFrei(st, 'tomate', dez);
          st.ernte = 12;
          aus.stufe3 = g.gaertnerStufe(st); aus.tanne = g.samenFrei(st, 'tanne', dez); aus.melone = g.samenFrei(st, 'melone', dez);
          aus.bonus = [g.bonus(st, 'karotte', dez), g.bonus(st, 'tomate', dez)];
          st.deko.push('bienen'); aus.bienen = g.bonus(st, 'tomate', dez);
          st.beete[0] = { pflanze: 'salat', wachs: 0, wasser_bis: 0, unkraut: false, schnecke: true };
          aus.kurz = g.ereignis(st, dez, 10 * MIN);
          aus.igel = g.ereignis(st, dez, 120 * MIN, () => 0.99).art;
          aus.schnecke = st.beete[0].schnecke;
          aus.gleich = g.ereignis(st, dez + 5 * MIN, 120 * MIN);           // höchstens eins je Stunde
          const w = g.wunsch(st, dez); aus.wunsch = [w.tag, w.anzahl >= 2, g.wunsch(st, dez) === w];
          return aus;
        }""")
        self.assertEqual(e["saison"], ["winter", "sommer"])
        self.assertEqual(e["stufe1"], 1)
        self.assertIn("Stufe 2", e["tanne1"])
        self.assertIn("Stufe 3", e["tomate1"])
        self.assertEqual(e["stufe3"], 3)
        self.assertIs(e["tanne"], True)
        self.assertIn("Sommer", e["melone"])
        self.assertEqual(e["bonus"], [3, 0])                               # Karotte ist im Winter Saison (+50 %)
        self.assertEqual(e["bienen"], 1)
        self.assertIsNone(e["kurz"])
        self.assertEqual(e["igel"], "igel")
        self.assertFalse(e["schnecke"])
        self.assertIsNone(e["gleich"])
        self.assertEqual(e["wunsch"], ["2026-12-22", True, True])
        self.oeffne("spiel-garten")
        s.wait_for_selector(".ga-beet.gewaehlt")
        s.wait_for_selector("[class*=ga-saison-] .ga-himmel", state="attached")   # v9 P19: der gemalte Hintergrund zeigt die Jahreszeit
        s.wait_for_selector(".gemalt-natur[data-saison]")
        self.assertIn("wünscht sich heute", s.text_content(".ga-wunsch"))
        s.keyboard.press("Enter")                                          # Samen-Menü: gesperrte Samen mit 🔒
        s.wait_for_selector(".ga-menue .knopf.sp-zu")
        s.keyboard.press("Escape")
        for _ in range(4):
            s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")                                          # Laden
        s.locator(".ga-menue .knopf", has_text="Erntebuch").click()
        s.wait_for_selector(".ga-buch-eintrag")
        self.zu()

    # ------------------------------------------------------------ Keks-Wache
    def test_keks(self):
        s = self.seite
        for karte in range(6):
            mit = s.evaluate(SIM, [karte, True])
            self.assertEqual(mit["aus"], "sieg", karte)
        e = s.evaluate("""async () => {
          const k = await import('/js/spiele/keks.js');
          const r = k.neueRunde(0);
          const aus = { karten: k.KARTEN.length, glockeFrei: [k.helferFrei('glocke', []), k.helferFrei('glocke', [0, 1])],
                        sterne: [10, 7, 2].map(k.sterneFuer), maus: k.welle(5, 3).some(([a]) => a === 'maus'), mausWiese: k.welle(5, 0).some(([a]) => a === 'maus') };
          r.bonbons = 99; k.bauen(r, 'glocke', 5, 2);
          r.krabbler.push({ art: 'ameise', d: 5, mut: 3, voll: 3, langsam: 0 }, { art: 'ameise', d: 6, mut: 3, voll: 3, langsam: 0 });
          r.welle = 1; r.warteschlange = [['ameise', 99]]; r.bis = 99;
          k.schritt(r);
          aus.getroffen = r.krabbler.filter((x) => x.mut < 3).length;
          return aus;
        }""")
        self.assertEqual(e["karten"], 6)
        self.assertEqual(e["glockeFrei"], [False, True])
        self.assertEqual(e["sterne"], [3, 2, 1])
        self.assertTrue(e["maus"])
        self.assertFalse(e["mausWiese"])
        self.assertEqual(e["getroffen"], 2)                                # die Glocke trifft beide auf einmal
        self.oeffne("spiel-keks", "localStorage.setItem('ff-keks', '[0, 1, 2]')")
        s.wait_for_selector(".knopfreihe .knopf:has-text('Strand')")
        self.assertIn("🔒", s.text_content(".knopf:has-text('Schneeland')"))
        s.locator(".knopf", has_text="Strand").click()
        s.wait_for_selector("canvas.spielfeld")
        s.keyboard.press("ArrowRight")                                     # (5,3) liegt am Strand auf dem Weg
        s.keyboard.press("Enter")                                          # Bau-Menü mit Glocke
        s.wait_for_selector(".kw-menue .knopf:has-text('Glocke · 30')")
        s.keyboard.press("Escape")
        s.keyboard.press("PageDown")                                       # nächste Welle sofort
        s.wait_for_function("document.querySelector('.overlay-kopf .punkte').textContent.includes('🌊 1/10')")
        self.zu()

    # ------------------------------------------------------------ 3D-Labyrinth
    def test_labyrinth(self):
        s = self.seite
        e = s.evaluate("""async () => {
          const a = await import('/js/spiele/labyrinth-abenteuer.js');
          return { anzahl: a.STOCKWERKE.length, kapitel: a.KAPITEL.map((k) => [k.von, k.bis]),
                   loesbar: a.STOCKWERKE.map((_, i) => a.loesbar(a.stockwerk(i))), dunkel: a.stockwerk(5).dunkel };
        }""")
        self.assertEqual(e["anzahl"], 10)
        self.assertEqual(e["kapitel"], [[0, 5], [5, 10]])
        self.assertTrue(all(e["loesbar"]))
        self.assertTrue(e["dunkel"])
        self.oeffne("spiel-labyrinth")
        s.wait_for_selector(".knopf.sp-zu:has-text('Drachenturm')")      # ohne geschaffte Burg zu
        self.zu()
        self.oeffne("spiel-labyrinth", "localStorage.setItem('ff-lab-burg', '5')")
        s.locator(".knopf", has_text="Der Drachenturm").click()
        s.wait_for_selector(".lab-intro.lab-turm")
        s.keyboard.press("Enter")
        s.wait_for_selector("canvas.labyrinth-bild")
        self.assertIn("1/5", s.text_content(".overlay-kopf .punkte"))
        self.zu()

    # ------------------------------------------------------------ Franzi hüpft
    def test_huepfen(self):
        s = self.seite
        self.oeffne("spiel-huepfen")
        s.wait_for_selector(".hf-gruppe-titel:has-text('Neue Welten')")
        self.assertNotIn("🔒", s.text_content(".knopf:has-text('Strand')"))
        self.assertIn("🔒", s.text_content(".knopf:has-text('Zuckerland')"))
        self.zu()
        self.oeffne("spiel-huepfen", "localStorage.setItem('ff-stand-huepfen', JSON.stringify({frei: ['ziel-eingebaut-8', 'alle-eingebaut-0']}))")
        s.wait_for_selector(".knopf:has-text('Zuckerland')")
        self.assertNotIn("🔒", s.text_content(".knopf:has-text('Zuckerland')"))
        self.assertIn("🔒", s.text_content(".knopf:has-text('Nachtwald')"))
        self.assertIn("👑", s.text_content(".knopf:has-text('Wiese')"))
        s.locator(".knopf", has_text="Zuckerland").click()
        s.wait_for_selector("canvas.spielfeld")
        s.wait_for_timeout(500)
        self.zu()


if __name__ == "__main__":
    unittest.main()
