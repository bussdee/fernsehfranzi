"""v9: Videothek am Server - Ausleihe Zeile für Zeile der Regeltabelle, Diamanten, Zeitgrenzen, Paket, direkte Aufrufe, Profile.

Filme kommen von der FileBrowser-Attrappe aus test_hoerbuch.py, die Uhr ist gestellt, das Diamanten-Konto ist das echte."""
import copy
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from diamanten_hilfe import setze  # noqa: E402
from test_hoerbuch import BAUM, starte_attrappe  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

FILM = b"\x00" * 4000
FILME = {"Kino": {"Film A.mp4": FILM, "Film B.mp4": FILM, "Film C.mp4": FILM, "Film D.mp4": FILM},
         "Serie S": {"Staffel 1": {"Folge %d.mp4" % n: FILM for n in range(1, 7)}}}
A, B, C, D = ("Kino/Film %s.mp4" % x for x in "ABCD")
S1 = "Serie S/Staffel 1/Folge %d.mp4"
NACHT = {"id": "s1", "name": "Nachtruhe", "von": "19:00", "bis": "06:30", "tage": [0, 1, 2, 3, 4, 5, 6], "nacht": True}
STD = 3600


class Basis(unittest.TestCase):
    START = MITTWOCH
    VIDEOTHEK = {}
    FREI = {"Kino": {}, "Serie S": {}}

    @classmethod
    def setUpClass(cls):
        cls.fb, cls.link = starte_attrappe()

    @classmethod
    def tearDownClass(cls):
        cls.fb.shutdown()
        cls.fb.server_close()

    def setUp(self):
        self.alt = dict(BAUM)
        BAUM.update(copy.deepcopy(FILME))
        self.addCleanup(lambda: (BAUM.clear(), BAUM.update(self.alt)))
        self.ordner = tempfile.mkdtemp(prefix="ff-vt-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(self.START)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.eltern = []
        self.einrichten()

    def einrichten(self, **zeit):
        h = self.hub
        h.telegram.melde_eltern = lambda art, text, *a, **k: self.eltern.append(text)
        z = copy.deepcopy(h.einstellungen["zeit"])
        z.update({"sperrzeiten": [NACHT], "ferien": [], "bundesland": "NI"}, **zeit)
        h.einstellungen_aendern({"zeit": z, "archiv": {"video": {"ordner": self.link, "freigaben": self.FREI}},
                                 "videothek": copy.deepcopy(self.VIDEOTHEK)})
        for p in (A, B, C, D, "Serie S"):
            h.videothek.laengen()[p] = 90 * 60
        for n in range(1, 7):
            h.videothek.laengen()[S1 % n] = 25 * 60
        self.v.scannen(warten=True)
        self.assertGreaterEqual(len(self.v.titel()), 5)
        setze(h, 100)
        if self.v.d["vorschlag"] is None:
            self.v.wochenwechsel(self.uhr())
        if self.v.d["vorschlag"]:
            self.v.paket_aendern({"aktion": "ja", "titel": [t for t in (A, B, C, D, "Serie S") if self.v.modus(t) == "paket"]})

    @property
    def v(self):
        return self.hub.videothek

    @property
    def geld(self):
        return self.hub.diamanten.verfuegbar

    def neustart(self):
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.telegram.melde_eltern = lambda art, text, *a, **k: self.eltern.append(text)

    def weiter(self, sekunden):
        self.uhr.weiter(sekunden)

    def schauen(self, datei, minuten, ab=0, dauer=5400):
        """Film läuft so lange: Lebenszeichen alle 15 s, Takt alle 5 s. Rückgabe: letzte Stelle."""
        self.hub.aktuell = self.hub.aktuell or "archiv-video"
        s = ab
        for n in range(int(minuten * 12)):
            self.uhr.weiter(5)
            self.hub.eingabe()
            s += 5
            if n % 3 == 2:
                self.v.melden(datei, s, dauer, True)
            self.hub.tick(5)
            if self.hub.aktuell is None:
                break
        return s

    def oeffnen(self):
        ok, grund = self.hub.starte("archiv-video")
        self.assertTrue(ok, grund)

    def abruf(self, datei):
        return self.hub.hoerbuch_datei("archiv-video", datei)


class Bezahlen(Basis):
    def test_leihen_bucht_einmal_auch_bei_doppeltem_druck(self):
        x = self.v.leihen(A, preis=20)
        y = self.v.leihen(A, preis=20)
        self.assertEqual((x["id"], self.geld), (y["id"], 80))
        self.assertEqual(self.hub.meintag_zustand["sterne"], 80, "Spiegel für Mein Tag")
        self.assertIn("Film A", self.hub.diamanten.d["buchungen"][-1]["grund"])

    def test_gleichzeitig_gedrueckt(self):
        t = [threading.Thread(target=self.v.leihen, args=(A,)) for _ in range(6)]
        [x.start() for x in t]
        [x.join() for x in t]
        self.assertEqual((len(self.v.aktive()), self.geld), (1, 80))

    def test_nicht_gestartet_voller_betrag_zurueck_und_nur_einmal(self):
        x = self.v.leihen(A)
        for _ in range(3):
            self.assertEqual(self.v.zurueckgeben(x["id"])["zustand"], "zurueck")
        self.assertEqual(self.geld, 100)
        self.assertEqual(self.v.woche_zahl(self.v.e(), self.uhr()), 0, "zählt nicht zur Höchstzahl")
        self.v.leihen(A)
        self.assertEqual(self.geld, 80, "neu ausleihen kostet wieder")

    def test_zu_wenig_diamanten(self):
        setze(self.hub, 19)
        with self.assertRaises(ValueError):
            self.v.leihen(A)
        self.assertEqual((self.geld, self.v.aktive()), (19, []))

    def test_anderer_preis_als_angezeigt(self):
        with self.assertRaisesRegex(ValueError, "20 Diamanten"):
            self.v.leihen(A, preis=10)
        self.assertEqual(self.geld, 100)

    def test_strom_weg_an_jeder_stelle(self):
        """Nach dem Zurückhalten, nach dem Speichern der Ausleihe, beim Abbuchen: Nach dem Neustart stimmt beides."""
        with mock.patch.object(self.v, "speichern", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.v.leihen(A)
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, self.v.aktive()), (100, []), "nichts gespeichert: Diamanten wieder frei")
        with mock.patch.object(self.hub.diamanten, "abbuchen", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.v.leihen(A)
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, len(self.v.aktive()), self.hub.diamanten.reserviert), (80, 1, []))

    def test_strom_weg_beim_zurueckgeben(self):
        x = self.v.leihen(A)
        with mock.patch.object(self.v.kasse, "zurueckgeben", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.v.zurueckgeben(x["id"])
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.geld, 100)

    def test_speicher_voll_kostet_nichts(self):
        with mock.patch.object(self.v, "speichern", side_effect=OSError(28, "voll")), self.assertRaises(ValueError):
            self.v.leihen(A)
        self.assertEqual((self.geld, self.v.aktive()), (100, []))

    def test_ohne_diamanten_und_preis_je_titel(self):
        self.v.einstellen({"titel": {A: {"preis": 5}}})
        self.v.leihen(A)
        self.assertEqual(self.geld, 95)
        self.v.einstellen({"diamanten": False})
        self.v.leihen(B)
        self.assertEqual(self.geld, 95)
        self.assertIsNone(self.v.uebersicht()["diamanten"])


class Regeltabelle(Basis):
    def test_gestartet_keine_rueckgabe_48_stunden(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.assertTrue(self.v.starten(A)["ok"])
        with self.assertRaisesRegex(ValueError, "angefangen"):
            self.v.zurueckgeben(x["id"])
        s = self.schauen(A, 30)
        self.v.melden(A, s, 5400, False)
        self.v.beenden(A)
        self.hub.zurueck()
        self.weiter(24 * STD)                                              # morgen
        self.oeffnen()
        self.assertEqual(self.v.starten(A)["ab"], s, "an derselben Stelle weiter")
        self.v.beenden(A)
        self.weiter(23 * STD + 29 * 60)
        self.assertTrue(self.v.darf(A, self.uhr())[0])
        self.weiter(120)
        self.assertEqual(self.v.darf(A, self.uhr())[2], "frist")
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.v.leihe(x["id"])["zustand"], self.geld), ("abgelaufen", 80))
        with self.assertRaises(ValueError):
            self.v.starten(A)

    def test_pause_und_zurueckspulen(self):
        self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 20)
        self.v.melden(A, 60, 5400, False)
        self.weiter(300)
        self.assertTrue(self.v.starten(A)["ok"])
        self.assertEqual(self.v.starten(A)["ab"], 60)
        self.assertEqual(self.v.leihe_fuer(A)[0]["zustand"], "gestartet")

    def test_angesehen_endet_erst_beim_verlassen(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 82)                                                # 91 %
        self.assertTrue(self.v.leihe(x["id"])["teile"][0]["gesehen"])
        self.assertTrue(self.v.darf(A, self.uhr())[0], "solange er offen ist, darf zurückgespult werden")
        aus = self.v.beenden(A)
        self.assertTrue(aus["schluss"])
        self.assertTrue(aus["ideen"])
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "fertig")
        self.assertFalse(self.v.darf(A, self.uhr())[0])
        self.assertTrue(next(t for t in self.v.uebersicht()["titel"] if t["pfad"] == A)["gesehen"])

    def test_vorspulen_verbraucht_den_film_nicht(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 2)
        self.v.melden(A, 5300, 5400, True)
        self.v.beenden(A)
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "gestartet")

    def test_home_taste_nach_90_prozent(self):
        """HOME beendet ohne Meldung der Seite: Der nächste Takt schließt die Ausleihe."""
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 82)
        self.hub.zurueck()
        self.hub.tick(5)
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "fertig")

    def test_stromausfall_behaelt_ausleihe_und_stelle(self):
        self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 31)
        self.neustart()
        self.assertGreaterEqual(self.v.starten(A)["ab"], 29.5 * 60, "höchstens eine gute Minute geht verloren")
        self.assertEqual(self.geld, 80)

    def test_netz_weg_kostet_nichts(self):
        x = self.v.leihen(A)
        self.v.oeffne = mock.Mock(side_effect=urllib.error.URLError("weg"))
        with self.assertRaisesRegex(ValueError, "Ausleihe bleibt"):
            self.v.starten(A)
        self.assertEqual((self.v.leihe(x["id"])["zustand"], self.v.leihe(x["id"])["frist"]), ("offen", None))

    def test_ganze_freigabe_weg_ist_kein_fehlender_film(self):
        x = self.v.leihen(A)
        fehler = urllib.error.HTTPError("u", 404, "weg", {}, None)
        self.v.oeffne = mock.Mock(side_effect=fehler)
        with self.assertRaisesRegex(ValueError, "nicht erreichbar"):
            self.v.starten(A)
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "offen")

    def test_datei_fehlt_diamanten_von_selbst_zurueck(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 5)
        self.v.beenden(A)
        del BAUM["Kino"]["Film A.mp4"]
        with self.assertRaisesRegex(ValueError, "Diamanten zurück"):
            self.v.starten(A)
        self.assertEqual((self.v.leihe(x["id"])["zustand"], self.geld), ("fehlt", 100))
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.geld, 100)

    def test_freigabe_oder_alter_entzogen(self):
        self.v.leihen(A)
        self.v.einstellen({"titel": {A: {"alter": 16}}})
        self.assertEqual((self.v.aktive(), self.geld), ([], 100))
        with self.assertRaises(ValueError):
            self.v.leihen(A)
        self.v.leihen(B)
        self.hub.einstellungen_aendern({"archiv": {"video": {"ordner": self.link, "freigaben": {}}}})
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.v.aktive(), self.geld), ([], 100))

    def test_woche_wechselt_ausgeliehenes_bleibt(self):
        self.uhr.jetzt = datetime(2026, 11, 20, 13, 0)                     # Freitag vor dem Wechsel um 14 Uhr
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        s = self.schauen(A, 30)
        self.v.beenden(A)
        self.weiter(STD)
        self.v.wochenwechsel(self.uhr())
        self.v.paket_aendern({"aktion": "ja", "titel": [B, C]})
        self.assertEqual(self.v.paket_titel(), [B, C])
        self.assertEqual(self.v.starten(A)["ab"], s)
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "gestartet")

    def test_frist_endet_waehrend_der_film_laeuft(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.v.beenden(A)
        self.weiter(47 * STD + 30 * 60)                                    # Freitag 14:30
        self.v.starten(A)
        self.schauen(A, 60)
        self.assertTrue(self.v.darf(A, self.uhr())[0], "läuft zu Ende")
        self.v.beenden(A)
        self.hub.zurueck()
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "abgelaufen")


class Sperrzeit(Basis):
    START = datetime(2026, 11, 18, 18, 10)

    def test_warnung_pause_und_frist_wartet(self):
        x = self.v.leihen(A)
        self.oeffnen()
        w = self.v.starten(A)
        self.assertEqual((w["ok"], w["minuten"]), (False, 50))
        self.assertIn("Du schaffst heute 50 Minuten", w["warnung"])
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "offen", "erst mit dem Ja beginnt die Frist")
        self.assertTrue(self.v.starten(A, trotzdem=True)["ok"])
        frist = self.v.leihe(x["id"])["frist"]
        s = self.schauen(A, 60)
        self.assertIsNone(self.hub.aktuell, "zur Sperrzeit beendet")
        self.assertAlmostEqual(s, 50 * 60, delta=15)
        self.assertAlmostEqual(self.v.leihe(x["id"])["frist"] - frist, 11.5 * STD, delta=10)
        self.assertEqual(self.v.darf(A, self.uhr())[2], "nacht" if self.v.darf(A, self.uhr())[2] == "nacht" else self.v.darf(A, self.uhr())[2])
        self.assertFalse(self.v.darf(A, self.uhr())[0])
        self.assertFalse(self.hub.starte("archiv-video")[0])
        for _ in range(3):
            self.v.aufraeumen(self.uhr())
        self.assertAlmostEqual(self.v.leihe(x["id"])["frist"] - frist, 11.5 * STD, delta=10, msg="nur einmal verlängert")
        self.uhr.jetzt = datetime(2026, 11, 19, 15, 0)
        self.assertAlmostEqual(self.v.starten(A)["ab"], s, delta=30)

    def test_wer_vorher_aufhoert_bekommt_keine_laengere_frist(self):
        x = self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A, trotzdem=True)
        self.schauen(A, 20)
        self.v.beenden(A)
        frist = self.v.leihe(x["id"])["frist"]
        self.hub.zurueck()
        self.uhr.jetzt = datetime(2026, 11, 18, 19, 5)
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.v.leihe(x["id"])["frist"], frist)

    def test_leihfilm_zaehlt_nicht_als_bildschirmzeit(self):
        self.v.leihen(A)
        vorher = self.hub.konto.rest_s(self.uhr(), self.hub.app("archiv-video"))
        self.oeffnen()
        self.v.starten(A, trotzdem=True)
        self.schauen(A, 20)
        self.assertEqual(self.hub.konto.rest_s(self.uhr(), self.hub.app("archiv-video")), vorher)


class Premium(Basis):
    START = datetime(2026, 11, 20, 17, 30)                                 # Freitag

    def test_mehr_diamanten_und_auch_in_der_sperrzeit(self):
        self.v.leihen(A, "premium", preis=30)
        self.assertEqual(self.geld, 70)
        self.uhr.jetzt = datetime(2026, 11, 20, 19, 30)
        self.oeffnen()
        self.assertTrue(self.v.starten(A)["ok"], "90 Minuten passen bis 22 Uhr")
        self.schauen(A, 40)
        self.assertEqual(self.hub.aktuell, "archiv-video")

    def test_spaeteste_endzeit(self):
        self.v.leihen(A, "premium")
        self.uhr.jetzt = datetime(2026, 11, 20, 21, 0)
        self.oeffnen()
        self.assertEqual(self.v.starten(A)["minuten"], 60)
        self.v.starten(A, trotzdem=True)
        self.schauen(A, 70)
        self.assertIsNone(self.hub.aktuell, "um 22 Uhr ist Schluss")
        self.assertLessEqual(self.uhr(), datetime(2026, 11, 20, 22, 0, 10))

    def test_auch_wenn_die_app_heute_schon_einmal_beendet_wurde(self):
        self.v.einstellen({"tag_max": 2})
        self.v.leihen(B)
        self.v.leihen(A, "premium")
        self.uhr.jetzt = datetime(2026, 11, 20, 18, 50)
        self.oeffnen()
        self.v.starten(B, trotzdem=True)
        self.schauen(B, 15)
        self.assertIsNone(self.hub.aktuell)
        self.uhr.jetzt = datetime(2026, 11, 20, 21, 40)
        self.oeffnen()
        self.v.starten(A, trotzdem=True)
        self.schauen(A, 30)
        self.assertIsNone(self.hub.aktuell)

    def test_ohne_ausleihe_ist_die_videothek_in_der_sperrzeit_zu(self):
        """9.0.14: Premium-Zeit allein öffnet nichts - auch nicht zum Stöbern."""
        self.v.leihen(B)
        self.uhr.jetzt = datetime(2026, 11, 20, 18, 59, 50)
        self.oeffnen()
        self.assertFalse(self.v.uebersicht().get("sperrzeit"))
        for _ in range(4):
            self.uhr.weiter(5)
            self.hub.eingabe()
            self.hub.tick(5)
        self.assertIsNone(self.hub.aktuell, "die offene Videothek schließt sich")
        self.assertFalse(self.hub.starte("archiv-video")[0])
        self.assertFalse(next(k for k in self.hub.kacheln() if k["id"] == "archiv-video")["frei"])
        for art in ("premium", "standard"):
            with self.assertRaisesRegex(ValueError, "Sperrzeit"):
                self.v.leihen(A, art)
        with self.assertRaisesRegex(ValueError, "Sperrzeit"):
            self.v.einzeln(A)
        d = self.v.uebersicht()
        self.assertTrue(d["sperrzeit"])
        self.assertEqual([d[k] for k in ("titel", "leihen", "weiter", "liste", "paket", "aktionen", "youtube")], [[]] * 7)
        self.assertGreater(len(self.v.uebersicht(eltern=True)["titel"]), 3, "die Eltern sehen am Handy alles")
        self.assertEqual(self.v.einzeln(A, eltern=True)["pfad"], A)

    def test_mit_premium_nur_dieser_film(self):
        self.v.einstellen({"woche_max": 5})
        self.v.leihen(A, "premium")
        self.v.leihen(B)
        self.uhr.jetzt = datetime(2026, 11, 20, 18, 59, 50)
        self.oeffnen()
        self.v.uebersicht()
        for _ in range(4):
            self.uhr.weiter(5)
            self.hub.eingabe()
            self.hub.tick(5)
        self.assertIsNone(self.hub.aktuell, "die Seite mit allen Filmen schließt sich")
        self.oeffnen()
        d = self.v.uebersicht()
        self.assertEqual(([t["pfad"] for t in d["titel"]], [x["pfad"] for x in d["leihen"]]), ([A], [A]))
        for _ in range(12):
            self.uhr.weiter(5)
            self.hub.eingabe()
            self.hub.tick(5)
        self.assertEqual(self.hub.aktuell, "archiv-video", "die kleine Auswahl bleibt offen")
        self.assertEqual(self.v.einzeln(A)["pfad"], A)
        with self.assertRaisesRegex(ValueError, "Sperrzeit"):
            self.v.einzeln(C)
        with self.assertRaisesRegex(ValueError, "Sperrzeit"):
            self.v.leihen(C, "premium")
        with self.assertRaises(ValueError):
            self.v.starten(B)
        self.uhr.jetzt = datetime(2026, 11, 20, 22, 0, 5)
        self.hub.tick(5)
        self.assertIsNone(self.hub.aktuell, "nach der spätesten Endzeit ist auch das zu")
        self.assertFalse(self.hub.starte("archiv-video")[0])

    def test_nur_erlaubte_kacheln_sind_in_der_sperrzeit_offen(self):
        from fernsehfranzi import kern
        self.uhr.jetzt = datetime(2026, 11, 20, 19, 30)
        for eintrag in kern.SPIELZIMMER:
            app = self.hub.app(eintrag["id"])
            if app:
                self.assertEqual(self.hub._start_app(app, self.uhr(), True)[0], app.get("sperr_erlaubt") == "alle", eintrag["id"])

    def test_nach_einer_freigabe_wird_wieder_beendet(self):
        self.uhr.jetzt = datetime(2026, 11, 20, 19, 30)
        self.hub.aktuell = "spiel-malen"
        self.hub.tick(5)
        self.assertIsNone(self.hub.aktuell)
        zeit = copy.deepcopy(self.hub.einstellungen["zeit"])
        self.hub.einstellungen_aendern({"zeit": dict(zeit, sperrzeiten=[])})
        self.assertTrue(self.hub.starte("spiel-malen")[0])
        self.hub.tick(5)
        self.hub.einstellungen_aendern({"zeit": zeit})
        self.hub.tick(5)
        self.assertIsNone(self.hub.aktuell)

    def test_standard_bleibt_in_der_sperrzeit_zu(self):
        self.v.leihen(A)
        self.uhr.jetzt = datetime(2026, 11, 20, 19, 30)
        with self.assertRaises(ValueError):
            self.v.starten(A)

    def test_sonntagabend_kein_premium(self):
        self.uhr.jetzt = datetime(2026, 11, 22, 13, 0)
        with self.assertRaisesRegex(ValueError, "Premium"):
            self.v.leihen(A, "premium")

    def test_ungestartet_ueber_das_wochenende(self):
        x = self.v.leihen(A, "premium")
        self.uhr.jetzt = datetime(2026, 11, 23, 15, 0)
        with self.assertRaisesRegex(ValueError, "zurückgeben"):
            self.v.starten(A)
        self.v.zurueckgeben(x["id"])
        self.assertEqual(self.geld, 100)


class Grenzen(Basis):
    def test_hoechstzahl_je_woche(self):
        self.v.leihen(A)
        self.v.leihen(B)
        with self.assertRaisesRegex(ValueError, "Freitag um 14:00"):
            self.v.leihen(C)
        self.uhr.jetzt = datetime(2026, 11, 20, 14, 5)
        self.v.paket_aendern({"aktion": "ja", "titel": [C, D]})
        with self.assertRaises(ValueError, msg="Ungestartetes lässt sich nicht ansparen"):
            self.v.leihen(C)
        self.assertEqual(self.geld, 60)

    def test_einer_am_tag_weiterschauen_geht(self):
        self.v.leihen(A)
        self.v.leihen(B)
        self.v.starten(A)
        self.v.beenden(A)
        with self.assertRaisesRegex(ValueError, "wartet auf morgen"):
            self.v.starten(B)
        self.assertEqual(self.v.leihe_fuer(B)[0]["zustand"], "offen")
        self.assertTrue(self.v.starten(A)["ok"])
        self.v.beenden(A)
        self.uhr.jetzt = datetime(2026, 11, 19, 15, 0)
        self.assertTrue(self.v.starten(B)["ok"])
        self.v.beenden(B)
        self.assertTrue(self.v.starten(A)["ok"], "Angefangenes geht immer")

    def test_unsichere_uhr(self):
        x = self.v.leihen(A)
        self.v.starten(A)
        self.v.beenden(A)
        self.hub.uhr_sicher = lambda: False
        self.uhr.jetzt = datetime(2030, 1, 1, 12)
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "gestartet", "nichts läuft ab")
        self.assertFalse(self.v.darf(A, self.uhr())[0])
        with self.assertRaises(ValueError):
            self.v.leihen(B)

    def test_nicht_im_paket(self):
        self.v.paket_aendern({"aktion": "ja", "aktiv": True, "titel": [B]})
        with self.assertRaisesRegex(ValueError, "nicht im Paket"):
            self.v.leihen(A)


class ArchivAus(Basis):
    def test_kein_weg_ins_archiv(self):
        """Freigaben, Merkliste und Positionen bleiben - aber kein alter Weg öffnet etwas."""
        self.hub.favorit_setzen("archiv-video", A, True)
        self.hub.medienarchiv.stelle_merken("archiv-video", "Kino", A, 600, 5400)
        self.assertEqual(self.hub.favoriten("archiv-video"), [A])
        for weg in (lambda: self.abruf(A), lambda: self.v.starten(A), lambda: self.hub.hoerbuch_liste("archiv-video", "Kino")):
            with self.assertRaises(ValueError):
                weg()
        l = self.hub.hoerbuch_liste("archiv-video")
        self.assertEqual((l["ordner"], l["titel"], l["stand"], l["fortschritt"]), ([], [], None, {}))
        u = self.v.uebersicht()
        self.assertEqual((u["archiv"], u["weiter"], u["liste"]), (False, [], [A]))

    def test_leihfilm_nicht_an_der_frist_vorbei(self):
        self.v.leihen(A)
        with self.assertRaisesRegex(ValueError, "starten"):
            self.abruf(A)
        self.assertIsNone(self.v.leihe_fuer(A)[0]["frist"])
        self.v.starten(A)
        self.assertTrue(self.abruf(A))
        with self.assertRaises(ValueError):
            self.abruf(B)

    def test_eltern_schalten_es_wieder_ein(self):
        self.hub.medienarchiv.stelle_merken("archiv-video", "Kino", A, 600, 5400)
        self.v.einstellen({"archiv": True})
        self.assertEqual(self.v.starten(A, trotzdem=True)["ab"], 600)
        self.assertTrue(self.abruf(A))
        self.assertEqual(self.v.uebersicht()["weiter"][0]["datei"], A)
        self.assertEqual(self.geld, 100)

    def test_einmaliger_hinweis_an_die_eltern(self):
        self.assertEqual(sum("Archiv ist aus" in t for t in self.eltern), 1)
        self.assertTrue(self.v.fuer_eltern()["umstieg"])
        self.neustart()
        self.v.wochenwechsel(self.uhr())
        self.assertEqual(sum("Archiv ist aus" in t for t in self.eltern), 1)
        self.v.umstieg_gelesen()
        self.assertFalse(self.v.fuer_eltern()["umstieg"])

    def test_belohnungs_film_oeffnet_das_archiv_nicht(self):
        self.hub.einstellungen_aendern({"archiv": {"video": {"ordner": self.link, "freigaben": {"Kino": {"frei": True, "sperre": True}}}}})
        self.uhr.jetzt = datetime(2026, 11, 18, 20, 0)
        self.assertFalse(self.hub.starte("archiv-video")[0])


class Archiv(Basis):
    VIDEOTHEK = {"archiv": True, "archiv_min": {"schultag": 45, "frei": 90}}

    def test_tagesgrenze_beendet_und_morgen_geht_es_weiter(self):
        self.oeffnen()
        self.v.starten(A, trotzdem=True)
        s = self.schauen(A, 60)
        self.assertIsNone(self.hub.aktuell)
        self.assertLess(s, 48 * 60)
        self.assertGreaterEqual(s, 45 * 60)
        self.assertEqual(self.v.darf(B, self.uhr())[2], "archiv")
        self.uhr.jetzt = datetime(2026, 11, 19, 15, 0)
        self.assertGreater(self.v.starten(A, trotzdem=True)["ab"], 44 * 60)

    def test_alter_weg_ohne_start_zaehlt_mit(self):
        self.oeffnen()
        self.abruf(A)
        for _ in range(10):
            self.uhr.weiter(5)
            self.hub.eingabe()
            self.hub.tick(5)
        self.assertEqual(self.v.archiv_rest_s(self.uhr()), 45 * 60 - 50)

    def test_nur_ein_teil_im_wochenpaket(self):
        self.v.einstellen({"titel": {"Serie S": {"modus": "paket"}}})
        self.assertTrue(self.v.darf(A, self.uhr())[0])
        self.assertFalse(self.v.darf(S1 % 1, self.uhr())[0])
        self.assertTrue(self.v.uebersicht()["leihen_an"])

    def test_archiv_zaehlt_als_bildschirmzeit(self):
        self.oeffnen()
        self.v.starten(A, trotzdem=True)
        vorher = self.hub.konto.zustand.get("alle_s", 0), json.dumps(self.hub.konto.zustand, default=str)
        self.schauen(A, 5)
        self.assertNotEqual(json.dumps(self.hub.konto.zustand, default=str), vorher[1])


class Serie(Basis):
    def test_folgen_paket_und_schluss_nach_zwei(self):
        x = self.v.leihen("Serie S", ab=S1 % 2)
        self.assertEqual([t["datei"] for t in x["teile"]], [S1 % n for n in (2, 3, 4)])
        self.assertEqual(self.geld, 80, "eine Ausleihe")
        self.oeffnen()
        self.v.starten(S1 % 2)
        self.schauen(S1 % 2, 24, dauer=1500)
        eins = self.v.beenden(S1 % 2, fertig=True)
        self.assertEqual((eins["schluss"], eins["naechste"]["datei"], eins["von_selbst"]), (False, S1 % 3, False))
        self.assertTrue(self.v.starten(S1 % 3)["ok"], "dieselbe Ausleihe am selben Tag")
        self.schauen(S1 % 3, 24, dauer=1500)
        zwei = self.v.beenden(S1 % 3, fertig=True)
        self.assertTrue(zwei["schluss"])
        self.assertIsNone(zwei["naechste"])
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "gestartet")
        self.v.starten(S1 % 4)
        self.schauen(S1 % 4, 24, dauer=1500)
        self.v.beenden(S1 % 4, fertig=True)
        self.assertEqual(self.v.leihe(x["id"])["zustand"], "fertig")

    def test_fremde_folge(self):
        for ab in ("", A, "Serie S/Staffel 1/Folge 99.mp4"):
            with self.assertRaises(ValueError):
                self.v.leihen("Serie S", ab=ab)
        self.assertEqual(self.geld, 100)
        self.v.leihen("Serie S", ab=S1 % 1)
        self.assertFalse(self.v.darf(S1 % 5, self.uhr())[0])


class Paket(Basis):
    def test_vorschlag_zwei_tage_vorher_und_bestaetigung(self):
        self.uhr.jetzt = datetime(2026, 11, 18, 15, 0)
        self.v.wochenwechsel(self.uhr())
        v = self.v.d["vorschlag"]
        self.assertEqual((v["woche"], v["ok"]), ("2026-11-20", False))
        alt = self.v.paket_titel()
        self.uhr.jetzt = datetime(2026, 11, 20, 14, 1)
        self.v.wochenwechsel(self.uhr())
        self.assertEqual(self.v.paket_titel(), alt, "ohne Ja bleibt das alte Paket")
        self.v.paket_aendern({"aktion": "ja"})
        self.assertEqual(self.v.d["paket"]["woche"], "2026-11-20")
        self.assertIsNone(self.v.d["vorschlag"])

    def test_vorher_bestaetigt_wechselt_puenktlich(self):
        self.v.wochenwechsel(self.uhr())
        self.v.paket_aendern({"aktion": "ja", "titel": [D]})
        self.assertNotEqual(self.v.paket_titel(), [D])
        self.uhr.jetzt = datetime(2026, 11, 20, 14, 0)
        self.v.wochenwechsel(self.uhr())
        self.assertEqual(self.v.paket_titel(), [D])

    def test_automatik_nur_mit_altersangabe(self):
        self.v.einstellen({"paket": {"automatik": True}, "titel": {A: {"alter": 6}, B: {"alter": 0}, C: {"alter": 12}}})
        self.uhr.jetzt = datetime(2026, 11, 27, 14, 0)
        self.v.wochenwechsel(self.uhr())
        self.assertEqual(set(self.v.paket_titel()), {A, B})
        self.assertEqual(self.v.d["paket"]["woche"], "2026-11-27")

    def test_fremdes_im_paket(self):
        for titel in ([], ["Gibt es nicht"], [A, A], "x"):
            with self.assertRaises(ValueError):
                self.v.paket_aendern({"aktion": "ja", "titel": titel})

    def test_wochenuebersicht(self):
        self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        self.schauen(A, 30)
        w = self.v.woche()
        self.assertEqual((w["min"], w["arten"], w["diamanten"]), (30, {"standard": 30}, 20))
        self.assertEqual(w["tage"][2]["titel"][0]["name"], "Film A")
        self.assertEqual(self.v.woche(1)["min"], 0)


@unittest.skipUnless(hasattr(time, "tzset"), "nur mit tzset")
class Zeitumstellung(Basis):
    """48 Stunden sind 48 Stunden, auch in der Nacht der Zeitumstellung und über Silvester."""
    START = datetime(2027, 3, 27, 15, 0)                                   # Sommerzeit ab 28.3.2027, 2 Uhr

    def setUp(self):
        alt = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/Berlin"
        time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(lambda: os.environ.update(TZ=alt) if alt else os.environ.pop("TZ", None))
        super().setUp()

    def frist(self):
        self.v.leihen(A)
        return self.v.starten(A)["leihe"]["bis"]

    def test_fruehling_eine_stunde_spaeter_auf_der_uhr(self):
        self.assertEqual(self.frist(), "2027-03-29T16:00")

    def test_herbst(self):
        self.uhr.jetzt = datetime(2026, 10, 24, 15, 0)
        self.hub.videothek.d["paket"] = {"woche": "2026-10-23", "titel": [A]}
        self.assertEqual(self.frist(), "2026-10-26T14:00")

    def test_silvester(self):
        self.uhr.jetzt = datetime(2026, 12, 31, 15, 0)
        self.hub.videothek.d["paket"] = {"woche": "2026-12-25", "titel": [A]}
        self.assertEqual(self.frist(), "2027-01-02T15:00")
        self.v.beenden(A)
        self.uhr.jetzt = datetime(2027, 1, 1, 13, 0)
        self.assertEqual(self.v.woche_zahl(self.v.e(), self.uhr()), 1, "die Woche läuft über den Jahreswechsel")


class Netz(Basis):
    """Direkt an der Schnittstelle, wie ein findiges Kind mit Browser-Konsole."""

    def setUp(self):
        super().setUp()
        self.server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), self.ordner, ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.kopf = {"X-FF-Token": self.hub.token}

    def frage(self, weg, d=None, **kopf):
        a = urllib.request.Request("http://127.0.0.1:%d/api/%s" % (self.server.server_address[1], weg),
                                   data=None if d is None else json.dumps(d).encode(),
                                   headers=dict({"Content-Type": "application/json"}, **dict(self.kopf, **kopf)))
        try:
            with urllib.request.urlopen(a, timeout=10) as antwort:
                return antwort.status, json.loads(antwort.read() or b"{}")
        except urllib.error.HTTPError as fehler:
            return fehler.code, json.loads(fehler.read() or b"{}")

    def test_ganzer_weg_und_abkuerzungen(self):
        self.assertEqual(self.frage("videothek")[1]["diamanten"], 100)
        datei = "hoerbuch/datei?app=archiv-video&pfad=" + urllib.parse.quote(A)
        self.assertEqual(self.frage(datei)[0], 400)
        self.assertEqual(self.frage("videothek/start", {"datei": A})[0], 400)
        code, d = self.frage("videothek/leihen", {"pfad": A, "art": "standard", "preis": 20})
        self.assertEqual((code, d["leihe"]["zustand"]), (200, "offen"))
        self.assertEqual(self.frage("videothek/leihen", {"pfad": B, "art": "gratis"})[0], 400)
        self.assertEqual(self.frage("videothek/leihen", {"pfad": B, "art": "premium"})[0], 400, "Mittwoch")
        self.assertEqual(self.frage("videothek/leihen", {"pfad": "../../etc", "art": "standard"})[0], 400)
        self.assertTrue(self.frage("videothek/start", {"datei": A})[1]["ok"])
        self.assertEqual(self.frage("videothek/stand", {"datei": A, "sekunde": "x", "dauer": None, "spielt": True})[0], 200)
        self.assertEqual(self.frage("videothek/zurueck", {"id": d["leihe"]["id"]})[0], 400)
        self.assertEqual(self.frage("videothek/titel?pfad=" + urllib.parse.quote(A))[1]["leihe"]["zustand"], "gestartet")

    def test_eltern_wege_brauchen_die_pin(self):
        for weg, d in (("eltern/videothek", None), ("eltern/videothek-woche", None), ("eltern/videothek", {"archiv": True}),
                       ("eltern/videothek-paket", {"aktion": "ja"}), ("eltern/videothek-gelesen", {})):
            self.assertIn(self.frage(weg, d)[0], (401, 403), weg)
        self.assertFalse(self.v.e()["archiv"])


class Profile(Basis):
    def test_jede_person_hat_ihre_eigenen_ausleihen(self):
        h = self.hub
        h.profile.anlegen({"name": "Mia", "stufe": "kind"})
        zwei = h.profile.ablage.v["profile"][-1]["id"]
        self.v.leihen(A)
        self.oeffnen()
        self.v.starten(A)
        eins = self.v
        self.assertTrue(h.profile.wechseln(zwei, eltern=True).erlaubt)
        self.assertIsNot(h.videothek, eins)
        self.assertEqual(h.videothek.aktive(), [])
        self.assertFalse(h.videothek.darf(A, self.uhr())[0], "die Ausleihe des anderen gilt hier nicht")
        self.assertIn("noch einmal starten", h.videothek.melden(A, 10, 5400, True)["stopp"])
        h.profile.wechseln("p1", eltern=True)
        self.assertEqual(len(h.videothek.aktive()), 1)


if __name__ == "__main__":
    unittest.main()
