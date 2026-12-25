"""8.0.314: Bass und Lernen mehr in den Mittelpunkt - maßvoll belohnt.

* Bass-Anschläge (Mikro) zählen als Eingabe („BASS“): aktive Lernminuten für den Lernbonus, keine Pfeil-Prüfung mitten
  im Song (wer spielt, ist da).
* Tagesaufgabe „5 Minuten Bass üben“ (immer dabei, solange das Bass-Abenteuer an ist), Erinnerung um 15 Uhr.
* Sticker für 14 Tage am Stück.
* Franzi ermuntert nachmittags zu Bass und Lernen und lobt, wenn es geschafft ist.
* Spaß-Fassungen der Band-Songs sind sofort frei (tests/test_81_bandstufen.py, test_bassabenteuer.py).
"""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import motivation, sprueche  # noqa: E402
from test_8065 import EIN, ctx  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MONTAG = datetime(2026, 11, 30, 15, 30)


class Aufgabe(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80314-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.m = motivation.Motivation(os.path.join(self.ordner, "motivation.json"))

    def test_bass_jeden_tag_dabei(self):
        for tag in range(5):
            m = motivation.Motivation(os.path.join(self.ordner, "m%d.json" % tag))
            m.takt(EIN, ctx(bass_min=0, ranzen=False, liste=False), MONTAG + timedelta(days=tag))
            self.assertEqual(m.z["aufgaben"][:2], ["lernen", "bass"])
            self.assertEqual(len(m.z["aufgaben"]), 3)

    def test_ohne_bass_abenteuer_keine_aufgabe(self):
        self.m.takt(EIN, ctx(bass_min=None), MONTAG)
        self.assertNotIn("bass", self.m.z["aufgaben"])

    def test_fuenf_minuten_schaffen_es(self):
        e = self.m.takt(EIN, ctx(bass_min=4), MONTAG)
        self.assertNotIn(("erledigt", "bass", 1), e)
        self.assertIn(("erinnern", "bass", 0), e)                       # ab 15 Uhr erinnert Franzi
        punkte = self.m.z["woche"]["punkte"]
        e = self.m.takt(EIN, ctx(bass_min=5), MONTAG.replace(minute=40))
        self.assertIn(("erledigt", "bass", 1), e)
        self.assertEqual(self.m.z["woche"]["punkte"], punkte + 2)       # zwei Punkte für die Schatztruhe


class Hub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80314-hub-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MONTAG))

    def test_kontext_und_aus(self):
        self.hub.familie.zustand["bass_tage"] = {MONTAG.date().isoformat(): 400}
        self.assertEqual(self.hub._motivation_kontext(MONTAG)["bass_min"], 6)
        self.hub.einstellungen.setdefault("spielzimmer", {})["spiel-bassabenteuer"] = {"aktiv": False}
        self.assertIsNone(self.hub._motivation_kontext(MONTAG)["bass_min"])

    def test_bass_anschlag_ist_eingabe_und_besteht_die_pruefung(self):
        f = self.hub.familie
        f.check = {"folge": ["UP", "DOWN", "LEFT"], "stand": 0, "bis": self.hub.monoton() + 60}
        f.zustand["lern_offen_s"] = 600
        vorher = len(f.tastendruecke)
        self.hub.eingabe(["BASS"] * 12)
        self.assertEqual(len(f.tastendruecke), vorher + 12)               # zählt für „aktiv genug“ (Lernbonus)
        self.assertIsNone(f.check)                                       # Prüfung bestanden
        self.assertGreaterEqual(f.zustand["lern_s"], 600)

    def test_keine_pfeil_pruefung_waehrend_bass(self):
        f = self.hub.familie
        lb = dict(f.einstellungen()["lernbonus"], aktiv=True, check_min=3, tasten_pro_minute=3)
        self.hub.eingabe(["BASS"] * 5)
        f.zustand.update(lern_datum=MONTAG.date().isoformat(), lern_offen_s=3 * 60)
        f._lernen({"lernbonus": lb}, MONTAG, {"id": "spiel-bassabenteuer", "lernen": True}, 5, True)
        self.assertIsNone(f.check)
        self.assertEqual(f.zustand["lern_offen_s"], 0)

    def test_sticker_zwei_wochen(self):
        tage = {(MONTAG.date() - timedelta(days=i)).isoformat(): 400 for i in range(14)}
        self.hub.familie.zustand["bass_tage"] = tage
        self.hub.letzte_eingabe = self.hub.monoton()
        self.hub.familie._bass(MONTAG, {"id": "spiel-bassabenteuer"}, 5)
        self.assertIn("bass-14tage", self.hub.familie.zustand["sticker"])


class Franzi(unittest.TestCase):
    def saetze(self, jetzt, ueben):
        return [t for _, t, _ in sprueche.kandidaten({}, jetzt, {"ueben": ueben})]

    def test_lockt_nachmittags(self):
        s = self.saetze(MONTAG, {"bass_min": 0, "bass_serie": 3, "lernrunden": 0})
        self.assertTrue(set(sprueche.BASS_LOCKEN) <= set(s))
        self.assertIn("Schon 3 Tage Bass am Stück! Machst du heute den nächsten? 🔥", s)
        self.assertTrue(set(sprueche.LERNEN_LOCKEN) <= set(s))

    def test_lobt_wenn_geschafft(self):
        s = self.saetze(MONTAG, {"bass_min": 7, "bass_serie": 1, "lernrunden": 2})
        self.assertTrue(set(sprueche.BASS_LOB) <= set(s))
        self.assertTrue(set(sprueche.LERNEN_LOB) <= set(s))
        self.assertFalse(set(sprueche.BASS_LOCKEN) & set(s))

    def test_morgens_und_ohne_bass_nicht(self):
        s = self.saetze(MONTAG.replace(hour=8), {"bass_min": 0, "bass_serie": 0, "lernrunden": 0})
        self.assertFalse(set(sprueche.BASS_LOCKEN) & set(s))
        s = self.saetze(MONTAG, {"bass_min": None, "bass_serie": 0, "lernrunden": 1})
        self.assertFalse(set(sprueche.BASS_LOCKEN + sprueche.BASS_LOB) & set(s))


if __name__ == "__main__":
    unittest.main()
