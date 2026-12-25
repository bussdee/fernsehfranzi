"""8.0.129: Lied-Bastler - Lieder (Step-Sequencer) und Aufnahmen vom USB-Mikro, Samples aus dem Klang-Ordner."""
import os
import struct
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import lieder as lm, klaenge  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)

JETZT = datetime(2026, 12, 7, 18, 0)


def wav(sekunden=1.0, rate=22050):
    n = int(sekunden * rate)
    daten = b"\x00\x00" * n
    return (b"RIFF" + struct.pack("<I", 36 + len(daten)) + b"WAVE" + b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
            + b"data" + struct.pack("<I", len(daten)) + daten)


def lied(**extra):
    d = {"name": "Party", "tempo": 120, "spuren": [{"klang": "ein:trommel", "schritte": "x...x...x...x..."},
                                                   {"klang": "smp:Tiere/kuh.mp3", "schritte": "....x..........."}]}
    d.update(extra)
    return d


class Lieder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.o = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_aendern_loeschen(self):
        l = lm.lied_speichern(self.o, lied(), JETZT)
        self.assertEqual(l["id"], "l1")
        l2 = lm.lied_speichern(self.o, lied(id="l1", name="Neu", tempo=90), JETZT)
        self.assertEqual((l2["id"], l2["name"], l2["tempo"]), ("l1", "Neu", 90))
        self.assertEqual(len(lm.lieder(self.o)), 1)
        lm.lied_loeschen(self.o, "l1")
        self.assertEqual(lm.lieder(self.o), [])
        with self.assertRaises(ValueError):
            lm.lied_loeschen(self.o, "l1")

    def test_pruefung(self):
        for falsch in (lied(tempo=20), lied(tempo="schnell"), lied(spuren=[]),
                       lied(spuren=[{"klang": "ein:gibtsnicht", "schritte": "x" * 16}]),
                       lied(spuren=[{"klang": "smp:../../geheim", "schritte": "x" * 16}]),
                       lied(spuren=[{"klang": "ein:bass", "schritte": "x" * 15}]),
                       lied(spuren=[{"klang": "ein:bass", "schritte": "x" * 16}, {"klang": "ein:piep", "schritte": "x" * 8}]),
                       lied(spuren=[{"klang": "ein:bass", "schritte": "x" * 16}] * 7)):
            with self.assertRaises(ValueError):
                lm.pruefe_lied(falsch)
        self.assertEqual(lm.pruefe_lied(lied(name=""))["name"], "Mein Lied")

    def test_aufnahmen(self):
        a = lm.aufnahme_speichern(self.o, wav(), "Kuh", JETZT)
        self.assertEqual((a["id"], a["name"]), ("a1", "Kuh"))
        self.assertTrue(lm.aufnahme_pfad(self.o, "a1").endswith("a1.wav"))
        self.assertIsNone(lm.aufnahme_pfad(self.o, "../a1"))
        with self.assertRaises(ValueError):
            lm.aufnahme_speichern(self.o, wav(11), "", JETZT)         # zu lang (8.0.156: bis 10 s)
        with self.assertRaises(ValueError):
            lm.aufnahme_speichern(self.o, b"OggS" + b"\x00" * 60, "", JETZT)
        lm.aufnahme_umbenennen(self.o, "a1", "Muh")
        self.assertEqual(lm.aufnahmen(self.o)[0]["name"], "Muh")
        lm.aufnahme_loeschen(self.o, "a1")
        self.assertEqual(lm.aufnahmen(self.o), [])

    def test_aelteste_aufnahme_weicht(self):
        for _ in range(lm.AUFNAHMEN_MAX + 2):
            lm.aufnahme_speichern(self.o, wav(0.1), "", JETZT)
        ids = [a["id"] for a in lm.aufnahmen(self.o)]
        self.assertEqual(len(ids), lm.AUFNAHMEN_MAX)
        self.assertNotIn("a1", ids)
        self.assertEqual(ids[-1], "a%d" % (lm.AUFNAHMEN_MAX + 2))


class Hub(unittest.TestCase):
    def test_stand_und_samples_ordner(self):
        with tempfile.TemporaryDirectory() as ordner:
            hub = neuer_hub(ordner, Uhr(MITTWOCH))
            st = hub.lieder_stand()
            self.assertEqual((st["lieder"], st["aufnahmen"], st["samples"]), ([], [], False))
            self.assertIn("samples", klaenge.ART_IDS)
            with self.assertRaises(ValueError):
                hub._hoerbuch_app("lied-samples")                       # ohne Ordner: freundliche Meldung
            l = hub.lied_speichern(lied())
            hub.lied_aufnahme_speichern(wav(), "Test")
            self.assertEqual(len(hub.lieder_stand()["lieder"]), 1)
            self.assertTrue(hub.lied_aufnahme_pfad("a1"))
            self.assertIn("spiel-lieder", [a["id"] for a in hub.spielzimmer()])
            hub.lied_loeschen(l["id"])


class Oberflaeche(unittest.TestCase):
    def lies(self, *t):
        with open(os.path.join(REPO, *t), encoding="utf-8") as f:
            return f.read()

    def test_dateien(self):
        js = self.lies("web", "js", "spiele", "liedbastler.js")
        for wort in ("liedAbspielen", "klangSpielen", "/api/lieder/aufnahme", "lied-samples", "MediaPlayPause", "createScriptProcessor"):
            self.assertIn(wort, js)
        self.assertIn('"spiel-lieder": ["🎹", "liedbastler"]', self.lies("web", "js", "start.js"))
        web = self.lies("server", "fernsehfranzi", "web.py")
        for r in ('"/api/lieder"', '"/api/lieder/lied"', '"/api/lieder/aufnahme"', '"/api/eltern/lieder"', '"/api/eltern/lied-aufnahme"'):
            self.assertIn(r, web)
        self.assertIn("karteLiedBastler", eltern_seite())


if __name__ == "__main__":
    unittest.main()
