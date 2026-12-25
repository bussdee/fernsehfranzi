"""8.0.235: Franzis Garten - Wachsen nur mit Wasser und ohne Schnecke, Ernte bringt Taler, nie festgefahren, Spiel mit Tasten."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402  (gleicher Aufbau: Server + Browser)


class Garten(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def test_logik(self):
        e = self.seite.evaluate("""async () => {
          const g = await import('/js/spiele/garten.js');
          const MIN = 60000, t0 = 1_000_000_000_000;
          const st = g.neu(t0);
          const aus = {};
          g.handeln(st, 0, t0, 'karotte');                       // 2 Taler
          aus.taler1 = st.taler;
          g.fortschreiben(st, t0 + 30 * MIN, () => 1);           // ohne Wasser: kein Wachsen
          aus.stufeTrocken = g.stufe(st.beete[0]);
          g.handeln(st, 0, t0 + 30 * MIN);                       // gießen
          try { g.handeln(st, 0, t0 + 31 * MIN); aus.zweimal = 'ging'; } catch (f) { aus.zweimal = f.message; }
          g.fortschreiben(st, t0 + 35 * MIN, () => 1);           // 5 min mit Wasser = 2 Stufen
          aus.stufe5 = g.stufe(st.beete[0]);
          aus.rest = g.restMinuten(st.beete[0]);
          st.beete[0].schnecke = true;
          g.fortschreiben(st, t0 + 40 * MIN, () => 1);           // Schnecke knabbert: kein Wachsen
          aus.stufeSchnecke = g.stufe(st.beete[0]);
          aus.schnecke = g.handeln(st, 0, t0 + 40 * MIN).art;
          g.fortschreiben(st, t0 + 44 * MIN, () => 1);           // 4 min weiter (Wasser bis 45)
          aus.reif = g.reif(st.beete[0]);
          const vorher = st.taler;
          aus.ernte = g.handeln(st, 0, t0 + 44 * MIN);
          aus.plus = st.taler - vorher;
          aus.leer = st.beete[0].pflanze;
          st.taler = 2;
          try { g.handeln(st, 1, t0, 'kuerbis'); aus.teuer = 'ging'; } catch (f) { aus.teuer = f.message; }
          const arm = g.neu(t0); arm.taler = 0;
          aus.fest = g.festgefahren(arm);
          const lang = g.neu(t0);
          g.fortschreiben(lang, t0 + 120 * MIN, () => 0);       // lange weg: Unkraut kommt
          aus.unkraut = lang.beete.filter((b) => b.unkraut).length;
          aus.zupfen = g.handeln(lang, 0, t0 + 120 * MIN).art;
          aus.preis = [g.beetPreis(g.neu(t0)), g.beetPreis({ beete: Array(12) })];
          return aus;
        }""")
        self.assertEqual(e["taler1"], 4)
        self.assertEqual(e["stufeTrocken"], 0)
        self.assertIn("nass", e["zweimal"])
        self.assertEqual(e["stufe5"], 2)
        self.assertEqual(e["rest"], 3)
        self.assertEqual(e["stufeSchnecke"], 2)
        self.assertEqual(e["schnecke"], "schnecke")
        self.assertTrue(e["reif"])
        self.assertEqual(e["ernte"]["art"], "geerntet")
        self.assertEqual(e["plus"], 5)
        self.assertIsNone(e["leer"])
        self.assertIn("8 Taler", e["teuer"])
        self.assertTrue(e["fest"])
        self.assertEqual(e["unkraut"], 6)
        self.assertEqual(e["zupfen"], "unkraut")
        self.assertEqual(e["preis"], [30, None])

    def test_spielen(self):
        s = self.seite
        s.evaluate("localStorage.removeItem('ff-garten')")
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-garten')")
        s.click("[data-id=spiel-garten]")
        s.wait_for_selector(".ga-beet.gewaehlt")
        s.keyboard.press("Enter")                            # leeres Beet: Samen-Menü
        s.wait_for_selector(".ga-menue .knopf.gewaehlt")
        s.keyboard.press("Enter")                            # Salat
        s.wait_for_function("document.querySelector('.ga-beet.gewaehlt .ga-pflanze').textContent === '🌰'")
        s.keyboard.press("Enter")                            # gießen
        s.wait_for_selector(".ga-beet.gewaehlt.nass")
        self.assertIn("🪙 5", s.text_content(".overlay-kopf .punkte"))
        for _ in range(4):
            s.keyboard.press("ArrowDown")                    # ganz unten: Laden
        s.wait_for_selector(".ga-laden.gewaehlt")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ga-menue .knopf:has-text('Neues Beet')")
        s.keyboard.press("Escape")                           # schließt nur das Menü
        s.wait_for_selector(".ga-menue .knopf", state="detached")
        stand = s.evaluate("JSON.parse(localStorage.getItem('ff-garten'))")
        self.assertEqual(stand["beete"][0]["pflanze"], "salat")
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
