"""8.0.128: Franzi hüpft - Level verknüpfen (Ausgang X, Weiter-Level) und neue Gegenstände (Portale, Blase, Magnet, Pilz, Schalter/Tor)."""
import json
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_level as hl  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402


def karte(breite=30, ende="Z"):
    k = [" " * breite for _ in range(hl.HOEHE)]
    k[10] = "SGQUPLoO" + " " * (breite - 10) + "E" + ende
    k[11] = "#" * breite
    return k


class Verknuepfung(unittest.TestCase):
    def test_neue_zeichen_erlaubt(self):
        hl.editor_karte(karte(), [])
        self.assertIn("E", hl.FEST)

    def test_ausgang_zaehlt_als_ziel(self):
        r = hl.json_lesen(hl.json_bauen("x", karte(ende="X"), [], {"29,10": "eingebaut-0"}), [])
        self.assertEqual(r["fehler"], [])
        self.assertEqual(r["ziele"], {"29,10": "eingebaut-0"})

    def test_ziele_werden_geprueft_und_aufgeraeumt(self):
        roh = hl.json_bauen("x", karte(ende="X"), [], {"29,10": "eingebaut-1", "3,3": "eingebaut-2"}, "02-wald.json")
        d = json.loads(roh)
        self.assertEqual(d["ziele"], {"29,10": "eingebaut-1"})          # kein X bei 3,3 → fällt weg
        self.assertEqual(d["weiter"], "02-wald.json")
        for falsch in ({"29,10": "../x"}, {"a,b": "eingebaut-1"}, ["29,10"]):
            with self.assertRaises(ValueError):
                hl.json_bauen("x", karte(ende="X"), [], falsch)
        with self.assertRaises(ValueError):
            hl.json_bauen("x", karte(), [], {}, "/etc/passwd")

    def test_hub_reicht_ziele_an_den_fernseher(self):
        with tempfile.TemporaryDirectory() as ordner:
            hub = neuer_hub(ordner, Uhr(MITTWOCH))
            hub.huepfen_level_editor_speichern("", "Eins", karte(ende="X"), {"29,10": "eingebaut-3"}, "eingebaut-0")
            tv = hub.huepfen_level_tv()[0]
            self.assertEqual((tv["datei"], tv["ziele"], tv["weiter"]), ("01-eins.json", {"29,10": "eingebaut-3"}, "eingebaut-0"))
            kopie = hub.huepfen_level_kopieren("01-eins.json")
            self.assertEqual(hub.huepfen_level_editor_laden(kopie["datei"])["ziele"], {"29,10": "eingebaut-3"})


class Oberflaeche(unittest.TestCase):
    def test_spiel_und_editor(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8") as f:
            js = f.read()
        for wort in ("portalZeichnen", "z.kanone", "z.blase", "z.magnet", "z.riese", "levelNr(", "L.weiter", '"#=IJxDEK?!%u"'):
            self.assertIn(wort, js)
        with open(os.path.join(REPO, "web", "js", "eltern-level-editor.js"), encoding="utf-8") as f:
            ed = f.read()
        for wort in ("zielWaehlen", "weiterWahl", "EXTRA", "ziele, weiter"):
            self.assertIn(wort, ed)


if __name__ == "__main__":
    unittest.main()
