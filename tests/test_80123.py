"""8.0.123: Lärm, während Franzi schläft - Störung erst bei ≥ 5 lauten Minuten in 15 Minuten, Folgen für Franzi, Eltern-Protokoll."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import laerm, franzi  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (Eltern-Seite in Modulen)


def minuten(daten, ab, folge, stufe="mittel"):
    """folge: Liste von Anteilen je Minute ab `ab`. Rückgabe (daten, Zeitpunkte neuer Störungen)."""
    neu = []
    for i, anteil in enumerate(folge):
        t = ab + timedelta(minutes=i)
        daten, s = laerm.minute_melden(daten, t, 0.2, anteil, stufe)
        if s:
            neu.append(t.strftime("%H:%M"))
    return daten, neu


class Regeln(unittest.TestCase):
    def test_krankenwagen_zaehlt_nicht(self):
        _, neu = minuten({}, datetime(2026, 12, 7, 23, 0), [0, 0, 0.9, 0.8, 0, 0, 0, 0, 0, 0.9, 0, 0, 0, 0, 0, 0])
        self.assertEqual(neu, [])

    def test_fuenf_laute_minuten_in_15(self):
        folge = [0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0, 0.5, 0, 0]
        _, neu = minuten({}, datetime(2026, 12, 7, 23, 0), folge)
        self.assertEqual(neu, ["23:09"])

    def test_dauerlaerm_zaehlt_alle_15_minuten_einmal(self):
        _, neu = minuten({}, datetime(2026, 12, 7, 23, 50), [0.9] * 40)
        self.assertEqual(neu, ["23:54", "00:09", "00:24"])

    def test_nacht_ueber_mitternacht_und_empfindlichkeit(self):
        self.assertEqual(laerm.nacht_von(datetime(2026, 12, 8, 3, 0)), "2026-12-07")
        _, neu = minuten({}, datetime(2026, 12, 7, 23, 0), [0.2] * 6, "hoch")
        self.assertEqual(len(neu), 1)
        _, neu = minuten({}, datetime(2026, 12, 7, 23, 0), [0.2] * 6, "niedrig")
        self.assertEqual(neu, [])

    def test_falsche_werte(self):
        with self.assertRaises(ValueError):
            laerm.minute_melden({}, datetime(2026, 12, 7, 23, 0), 2, 0.1)

    def test_uebersicht_und_30_naechte(self):
        daten = {}
        for tag in range(35):
            daten, _ = laerm.minute_melden(daten, datetime(2026, 11, 1, 22, 0) + timedelta(days=tag), 0.1, 0.9)
        self.assertEqual(len(daten["naechte"]), 30)
        u = laerm.uebersicht(daten)
        self.assertEqual(u[0]["nacht"], "2026-12-05")
        self.assertEqual(u[0]["stunden"][0], {"stunde": "22", "gemessen": 1, "laut": 1})


class Einstellung(unittest.TestCase):
    def test_vorgabe_aus(self):
        e = franzi.einstellungen({})
        self.assertFalse(e["laerm"])
        self.assertEqual(e["laerm_stufe"], "mittel")
        with self.assertRaises(ValueError):
            franzi.pruefe({"aktiv": True, "laerm_stufe": "laut"})


class Kern(unittest.TestCase):
    def test_zweite_stoerung_macht_schnupfen(self):
        sys.path.insert(0, os.path.join(REPO, "tests"))
        from test_v3_server import Uhr, neuer_hub
        with tempfile.TemporaryDirectory() as ordner:
            uhr = Uhr(datetime(2026, 12, 7, 23, 0))
            hub = neuer_hub(ordner, uhr)
            hub.einstellungen["franzi"] = dict(franzi.einstellungen({}), aktiv=True, laerm=True)
            hub.franzi_zustand = franzi.neu(uhr.jetzt)
            self.assertTrue(hub.franzi_laerm_an())
            for i in range(40):
                uhr.jetzt = datetime(2026, 12, 7, 23, 0) + timedelta(minutes=i)
                hub.franzi_laerm_melden(0.3, 0.9)
            self.assertEqual(franzi.krank(hub.franzi_zustand, uhr.jetzt), "schnupfen")
            self.assertGreaterEqual(len(hub.franzi_laerm_liste()[0]["stoerungen"]), 2)
            hub.einstellungen["franzi"]["laerm"] = False
            self.assertEqual(hub.franzi_laerm_melden(0.3, 0.9), {"an": False})


class Oberflaeche(unittest.TestCase):
    def test_kiosk_und_eltern(self):
        with open(os.path.join(REPO, "web", "js", "start.js"), encoding="utf-8") as f:
            self.assertIn("nachtwacheStarten()", f.read())
        s = eltern_seite()
        self.assertIn("karteFranziLaerm()", s)
        self.assertIn("/api/eltern/franzi-laerm", s)


if __name__ == "__main__":
    unittest.main()
