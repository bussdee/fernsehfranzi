"""8.0.13: mehrere Quellen je Ordner, Ranzen-Check nur an gewählten Wochentagen."""
import json
import os
import sys
import unittest
from datetime import date, datetime
from urllib.parse import unquote

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import archiv, hoerbuch, meintag  # noqa: E402
from test_63 import EINST, MORGEN_SCHULE  # noqa: E402

BAUM = {"AAAA": {"": [{"name": "Künstler A", "isDir": True}, {"name": "lied.mp3", "size": 3}],
                 "Künstler A": [{"name": "a.mp3"}]},
        "BBBB": {"": [{"name": "Künstler B", "isDir": True}],
                 "Künstler B": [{"name": "b.mp3"}, {"name": "cover.jpg"}]}}
ZWEI = "http://server:8080/share/AAAA\n  http://server:8080/share/BBBB  \n"


class Antwort:
    def __init__(self, items):
        self.items = items

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return json.dumps({"items": self.items}).encode()


def oeffne(anfrage, timeout=0):
    kennung, _, pfad = anfrage.full_url.split("/api/public/share/")[1].partition("/")
    if kennung not in BAUM:
        raise OSError("weg")
    return Antwort(BAUM[kennung][unquote(pfad)])


class Quellen(unittest.TestCase):
    def test_oberste_ebene_zeigt_alle_quellen(self):
        l = hoerbuch.liste(ZWEI, "", oeffne)
        self.assertEqual([o["pfad"] for o in l["ordner"]], ["Künstler A", "@2/Künstler B"])
        self.assertEqual([t["pfad"] for t in l["titel"]], ["lied.mp3"])

    def test_unterordner_der_zweiten_quelle(self):
        l = hoerbuch.liste(ZWEI, "@2/Künstler B", oeffne)
        self.assertEqual(l["eltern"], "", "zurück führt zur gemeinsamen obersten Ebene")
        self.assertEqual([t["pfad"] for t in l["titel"]], ["@2/Künstler B/b.mp3"])
        self.assertEqual(l["cover"], "@2/Künstler B/cover.jpg")
        self.assertIn("/dl/BBBB/K%C3%BCnstler%20B/b.mp3", hoerbuch.datei_adresse(ZWEI, "@2/Künstler B/b.mp3"))
        self.assertIn("/dl/AAAA/K%C3%BCnstler%20A/a.mp3", hoerbuch.datei_adresse(ZWEI, "Künstler A/a.mp3"))
        with self.assertRaises(hoerbuch.HoerbuchFehler):
            hoerbuch.datei_adresse(ZWEI, "@5/x.mp3")

    def test_eine_quelle_wie_bisher(self):
        l = hoerbuch.liste("http://server:8080/share/AAAA", "", oeffne)
        self.assertEqual([o["pfad"] for o in l["ordner"]], ["Künstler A"])

    def test_nicht_erreichbare_quelle_fehlt_nur(self):
        l = hoerbuch.liste(ZWEI + "http://server:8080/share/CCCC", "", oeffne)
        self.assertEqual(len(l["ordner"]), 2)

    def test_pruefung_je_zeile(self):
        self.assertIsNone(hoerbuch.pruefe_freigabe(ZWEI))
        self.assertIn("Zeile", hoerbuch.pruefe_freigabe(ZWEI + "http://server/kein-link"))
        self.assertIn("zu viele", hoerbuch.pruefe_freigabe("\n".join(["http://s/share/AAAA"] * 9)))

    def test_freigaben_der_zweiten_quelle(self):
        self.assertEqual(archiv.oberster("@2/Film B/CD1/x.mp4"), "@2/Film B")
        archiv.pruefe({"video": {"ordner": ZWEI, "freigaben": {"@2/Film B": {"frei": True}, "Film A": {}}}}, hoerbuch.pruefe_freigabe)
        with self.assertRaises(ValueError):
            archiv.pruefe({"video": {"ordner": ZWEI, "freigaben": {"Film A/CD1": {}}}}, hoerbuch.pruefe_freigabe)


class RanzenTage(unittest.TestCase):
    def test_kein_ranzen_am_samstag(self):
        m = meintag.pruefe(dict(EINST, ranzen=dict(EINST["ranzen"], tage=[0, 1, 2, 3, 4, 6])))
        self.assertIsNone(meintag.packliste(m, MORGEN_SCHULE, date(2026, 11, 21)), "Samstag ohne Haken")
        self.assertIsNotNone(meintag.packliste(m, MORGEN_SCHULE, date(2026, 11, 22)), "Sonntag mit Haken")
        h = meintag.heute(m, datetime(2026, 11, 21, 10, 0), False, {}, MORGEN_SCHULE)
        self.assertIsNone(h["ranzen"])

    def test_vorgabe_alle_tage_und_pruefung(self):
        m = meintag.pruefe(EINST)
        self.assertEqual(m["ranzen"]["tage"], [0, 1, 2, 3, 4, 5, 6])
        with self.assertRaises(ValueError):
            meintag.pruefe(dict(EINST, ranzen=dict(EINST["ranzen"], tage=[7])))


if __name__ == "__main__":
    unittest.main()
