"""Finale Runde (18.12.2026): Spiel-Grafiken als Bild-Plätze (Vorgaben, eigene Bilder fürs Spiel) und Korb-Fangen bei Franzi
(Füttern = gleicher Spielkern, die Korb-Kachel verschwindet, solange Franzi eingeschaltet ist)."""
import base64
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import bilder  # noqa: E402
from test_6952 import png  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JS = os.path.join(REPO, "web", "js", "spiele")


def lies(datei):
    with open(os.path.join(JS, datei), encoding="utf-8") as f:
        return f.read()


class SpielGrafiken(unittest.TestCase):
    def test_gruppen_und_vorgaben(self):
        gruppen = {v[1] for p, v in bilder.BILDPLAETZE.items() if bilder.spiel_ordner(p)}
        for name in ("Franzi: Füttern", "Keks-Wache", "Franzis Garten", "Vier in einer Reihe", "Memory", "Labyrinth"):
            self.assertIn(name, gruppen)
        for platz in bilder.SPIEL_NUR_EIGEN:
            datei = os.path.join(REPO, "web", "bilder", "vorgaben", platz)
            self.assertTrue(os.path.isfile(datei), platz)
            self.assertLess(os.path.getsize(datei), 120 * 1024, "kleine Vorgaben (Pi 3): " + platz)
            self.assertFalse(os.path.exists(os.path.join(REPO, "web", "bilder", platz)), "das Spiel zeichnet selbst: " + platz)
            self.assertIn(platz, bilder.EMPFOHLEN)

    def test_spiele_laden_eigene_bilder(self):
        for datei, ordner in (("franzi-pflege.js", "fuettern"), ("keks.js", "keks"),
                              ("garten.js", "garten"), ("vier.js", "vier"), ("memory.js", "memory")):
            text = lies(datei)
            self.assertIn('eigeneBilder("%s"' % ordner, text, datei)

    def test_eigene_bilder_fuers_spiel(self):
        ordner = tempfile.mkdtemp(prefix="ff-bk-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 18, 15)))
        self.assertEqual(hub.spielbilder("fuettern"), {})
        hub.bildplatz_speichern("spiele/fuettern/apfel.png", png(128, 128, alpha=True))
        k = hub.spielbilder("fuettern")
        self.assertEqual(list(k), ["apfel"])
        self.assertTrue(k["apfel"].startswith("/bilder/spiele/fuettern/apfel.png?v="))
        self.assertEqual(hub.spielbilder("gibtsnicht"), {})
        self.assertEqual(hub.spielbilder("korb"), {})                 # 8.1: Korb-Fangen und Rallye sind keine Spiele mehr
        eintrag = next(b for b in hub.bildplaetze() if b["platz"] == "spiele/fuettern/apfel.png")
        self.assertEqual((eintrag["spiel"], eintrag["eigen"], eintrag["gezeichnet"], eintrag["ideal"]), ("fuettern", True, True, [128, 128]))
        self.assertEqual(eintrag["vorgabe"], "/bilder/vorgaben/spiele/fuettern/apfel.png")
        fest = next(b for b in hub.bildplaetze() if b["platz"] == "spiele/fuettern/korb.png")
        self.assertEqual((fest["vorgabe"], fest["gezeichnet"]), ("/bilder/spiele/fuettern/korb.png", False))
        with self.assertRaises(ValueError):                   # Teil braucht Durchsicht
            hub.bildplatz_speichern("spiele/keks/ameise.png", png(96, 96))
        with self.assertRaises(ValueError):                   # Hintergrund: Seitenverhältnis
            hub.bildplatz_speichern("spiele/fuettern/hintergrund.jpg", png(1000, 1000))


class KorbBeiFranzi(unittest.TestCase):
    def test_keine_kachel_mehr(self):
        """8.1: Korb-Fangen gibt es nur noch als Franzis Füttern."""
        ordner = tempfile.mkdtemp(prefix="ff-bk-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 18, 15)))
        self.assertNotIn("spiel-korb", [k["id"] for k in hub.kacheln()])
        hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.assertIn("spiel-franzi", [k["id"] for k in hub.kacheln()])

    def test_fuettern_nutzt_den_korb_kern(self):
        text = lies("franzi-pflege.js")
        self.assertIn('import { korbRunde, STUFEN, REKORD } from "./fangen.js"', text)
        self.assertIn('art: "korb"', text)                    # Punkte zählen fürs Korb-Fangen (Sammelalbum)


import test_80221  # noqa: E402  (Server + Browser wie beim Schiebepuzzle)


class FuetternImBrowser(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def test_logik(self):
        e = self.seite.evaluate("""async () => {
          const p = await import('/js/spiele/franzi-pflege.js');
          const art = (z, pk = 0) => p.naechstesEssen(z, pk, { essen: "banane" }, () => 0).art;
          return { schlecht: [art(0.01), art(0.15)], gold: art(0.2), herz: art(0.25), gut: art(0.9), spaet: art(0.3, 100) };
        }""")
        self.assertEqual(e["schlecht"], ["ungesund", "falsch"])
        self.assertEqual((e["gold"], e["herz"], e["gut"], e["spaet"]), ("gold", "herz", "gesund", "falsch"))

    def test_spielen(self):
        s = self.seite
        s.evaluate("""async () => {
          const p = await import('/js/spiele/franzi-pflege.js');
          const f = document.createElement('div'); f.id = 'probe'; document.body.append(f);
          window.probeEnde = null;
          window.probe = p.essenFangen(f, 50, (e) => { window.probeEnde = e; });
        }""")
        s.wait_for_selector("#probe .knopfreihe .knopf")
        s.evaluate("window.probe.taste('Enter')")            # Gemütlich
        s.wait_for_selector("#probe canvas.spielfeld")
        for _ in range(9):
            self.assertTrue(s.evaluate("window.probe.taste('ArrowRight')"))
        s.wait_for_function("document.querySelector('#probe .punkte').textContent.includes('❤️❤️❤️')")
        self.assertFalse(s.evaluate("window.probe.taste('Escape')"), "STOP geht an Franzi zurück")
        e = s.evaluate("window.probe.ergebnis()")
        self.assertEqual(sorted(e), ["falsch", "gesund", "igitt", "lieblings", "punkte", "ungesund"])
        s.evaluate("window.probe.schliesse()")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
