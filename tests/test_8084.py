"""8.0.84: Schatztruhe mit mehr Belohnungen (Bonuszeit, Sterne, Überraschung für Franzi, eigene Belohnung) und Serien-Belohnung."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi as franzi_mod, motivation  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

SONNTAG = datetime(2026, 12, 6, 10, 0)


class Einstellungen(unittest.TestCase):
    def test_vorgabe_wie_bisher(self):
        e = motivation.einstellungen(None)
        self.assertEqual(motivation.truhen_inhalt(e), ["5 Diamanten"])
        self.assertFalse(motivation.serie_belohnt(e, 7))

    def test_pruefung(self):
        ok = motivation.pruefe({"aktiv": True, "belohnung_sterne": 5, "belohnung_geschenk": True, "belohnung_text": "  Eis essen  ",
                                "serie_tage": 7, "serie_sterne": 2, "serie_min": 10})                  # alte Felder stören nicht
        self.assertNotIn("serie_min", ok)
        self.assertEqual(ok["belohnung_text"], "Eis essen")
        for falsch in ({"belohnung_sterne": 99}, {"belohnung_text": "x" * 61}, {"serie_tage": 4}, {"serie_sterne": 21},
                       {"belohnung_geschenk": "ja"}, {"serie_tage": True}):
            with self.assertRaises(ValueError, msg=falsch):
                motivation.pruefe(falsch)

    def test_inhalt_und_serie(self):
        e = motivation.pruefe({"belohnung_min": 0, "belohnung_sterne": 1, "belohnung_geschenk": True, "belohnung_text": "Kinoabend",
                               "serie_tage": 5, "serie_sterne": 3})
        self.assertEqual(motivation.truhen_inhalt(e), ["1 Diamant", "eine Überraschung für Franzi", "Kinoabend"])
        self.assertEqual(motivation.truhen_inhalt(e, franzi_an=False), ["1 Diamant", "Kinoabend"])
        self.assertEqual([n for n in range(1, 16) if motivation.serie_belohnt(e, n)], [5, 10, 15])


class Hub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8084-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(SONNTAG)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.meldungen = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.meldungen.append(text) or []
        self.hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 30, "preise": {}, "angebote": []}
        z, _ = franzi_mod.besuch(franzi_mod.einstellungen({"aktiv": True}), {}, self.uhr())
        self.hub.franzi_zustand = z

    def sterne(self):
        return self.hub.meintag_zustand.get("sterne", 0)

    def test_truhe_mit_allem(self):
        e = motivation.pruefe({"aktiv": True, "belohnung_min": 20, "belohnung_sterne": 4, "belohnung_geschenk": True,
                               "belohnung_text": "Eis essen"})
        besitz = len(self.hub.franzi_zustand["besitz"])
        vorher = self.sterne()
        self.hub._truhe_oeffnen(e, self.uhr())
        self.assertEqual(self.sterne(), vorher + 4)
        self.assertEqual(len(self.hub.franzi_zustand["besitz"]), besitz + 1)
        self.assertIn("Eis essen", self.meldungen[-1])
        self.assertIn("einlösen", self.meldungen[-1])
        self.assertNotIn("Minuten", self.meldungen[-1])
        self.assertEqual(self.hub.konto._tag(self.uhr())["bonus_min"], 0, "Zeit schenken nur die Eltern")

    def test_alte_minuten_werden_diamanten(self):
        self.assertEqual(motivation.einstellungen({"belohnung_min": 30, "belohnung_sterne": 0})["belohnung_sterne"], 6)
        self.assertEqual(motivation.einstellungen({"belohnung_min": 30, "belohnung_sterne": 4})["belohnung_sterne"], 4)
        self.assertEqual(motivation.einstellungen({"belohnung_min": 0, "belohnung_sterne": 0})["belohnung_sterne"], 0)

    def test_geschenk_ist_der_wunsch(self):
        z = self.hub.franzi_zustand
        wunsch = next(k[0] for k in franzi_mod.KATALOG if k[1] == "spielzeug" and k[0] not in z["besitz"]
                      and k[0] not in franzi_mod.NUR_LEVEL and not franzi_mod.raum_fehlt(z, k[0]))
        z["wunsch"] = {"tag": "2026-12-06", "seit": "2026-12-06", "item": wunsch}
        self.assertEqual(franzi_mod.truhen_geschenk(self.hub.franzi(), z, self.uhr()), wunsch)

    def test_ohne_franzi_kein_geschenk(self):
        self.hub.einstellungen["franzi"]["aktiv"] = False
        e = motivation.pruefe({"aktiv": True, "belohnung_min": 0, "belohnung_geschenk": True})
        besitz = list(self.hub.franzi_zustand["besitz"])
        self.hub._truhe_oeffnen(e, self.uhr())
        self.assertEqual(self.hub.franzi_zustand["besitz"], besitz)

    def test_serien_belohnung(self):
        e = motivation.pruefe({"aktiv": True, "serie_tage": 3, "serie_sterne": 2, "serie_min": 5})
        vorher = self.sterne()
        self.hub._serie_belohnen(e, 3, self.uhr())
        self.assertEqual(self.sterne(), vorher + 2)
        self.assertIn("3 Tage am Stück", self.meldungen[-1])


if __name__ == "__main__":
    unittest.main()
