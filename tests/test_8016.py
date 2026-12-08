"""8.0.16: Franzi-Shop einstellbar (ausblenden, alle Preise in %, Angebot der Woche) und Kaufdatum getrennt von den Wochen."""
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi  # noqa: E402

TAG = datetime(2026, 11, 30, 15)


class Shop(unittest.TestCase):
    def test_ausblenden_und_faktor(self):
        e = franzi.einstellungen({"aktiv": True, "faktor": 200, "aus": ["spielzeug-ballon"], "preise": {"spielzeug-zug": 7}})
        z, _ = franzi.besuch(e, {}, TAG)
        v = {k["id"]: k for k in franzi.fuer_tv(e, z, TAG, 99)["katalog"]}
        self.assertNotIn("spielzeug-ballon", v)
        self.assertEqual(v["spielzeug-zug"]["preis"], 7, "eigener Preis bleibt")
        roh = next(k[4] for k in franzi.KATALOG if k[0] == "spielzeug-kreisel")
        self.assertEqual(v["spielzeug-kreisel"]["preis"], roh * 2)
        with self.assertRaises(ValueError):
            franzi.kaufen(e, z, 99, TAG, "spielzeug-ballon")

    def test_angebot_der_woche(self):
        e = franzi.einstellungen({"aktiv": True, "woche_angebot": True})
        z, _ = franzi.besuch(e, {}, TAG)
        wa = franzi.woche_angebot(e, z, TAG)
        self.assertIsNotNone(wa)
        voll = franzi.grundpreis(e, wa)
        z, p = franzi.kaufen(e, z, 99, TAG, wa)
        self.assertEqual(p, max(1, voll // 2))
        self.assertNotEqual(franzi.woche_angebot(e, z, TAG), wa, "gekauft - ein anderes Ding ist dran")

    def test_pruefung(self):
        for falsch in ({"faktor": 10}, {"aus": ["gibt-es-nicht"]}, {"woche_angebot": "ja"}):
            with self.assertRaises(ValueError):
                franzi.pruefe(dict({"aktiv": True}, **falsch))


class Wochenzaehler(unittest.TestCase):
    def test_kaufdatum_stoert_angebote_nicht(self):
        e = franzi.einstellungen({"aktiv": True, "angebote": [{"nr": 1, "name": "x", "art": "minuten", "minuten": 10, "preis": 1, "pro_woche": 1}]})
        z, _ = franzi.besuch(e, {}, TAG)
        z["gekauft"] = {"a-item": "2026-11-01", "b-item": "2026-11-02", "c-item": "2026-11-03", "d-item": "2026-11-04"}
        z = franzi._vollstaendig(z, TAG)
        self.assertEqual(z["gekauft"], {})
        self.assertEqual(len(z["gekauft_am"]), 4)
        z, _, _ = franzi.angebot_einloesen(e, z, 9, TAG, 1)
        with self.assertRaises(ValueError):
            franzi.angebot_einloesen(e, z, 9, TAG, 1)               # pro Woche 1 - greift wieder


if __name__ == "__main__":
    unittest.main()
