"""Lernort am Server: Runde von Anfang bis Belohnung, Diamanten-Grenze, Rechte, Personen, Spiegel, Einstellungen der Eltern."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import diamanten, lernen, lernstand, rechte  # noqa: E402
from test_lernen import richtig  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MONTAG = datetime(2026, 11, 2, 15, 0)


class Basis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-lernen-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(MONTAG)

    def hub(self, klasse=3, **einst):
        h = neuer_hub(self.ordner, self.uhr)
        if klasse:
            h.einstellungen_aendern({"inhalte": {"klasse": klasse}})
        if einst:
            h.einstellungen_aendern({"lernen": einst})
        return h

    def spiele(self, h, art="tag", sid="", treffer=lambda i: True):
        """Wie der Bildschirm: nur über die öffentlichen Aufrufe. Rückgabe (Ende, alle Ereignisse)."""
        o, ereignisse = h.lernort, []
        st = json.loads(json.dumps(o.starte({"art": art, "sid": sid})))
        while st["aufgabe"]:
            a = o.stand()._aktuelle(o.quelle())
            erg = o.antwort({"runde": st["runde"], "pos": st["pos"], "antwort": richtig(a) if treffer(st["pos"]) else None, "sekunden": 12})
            json.dumps(erg)
            ereignisse += erg["ereignisse"]
            st = erg["weiter"]
        ende = o.ende({"runde": st["runde"]})
        json.dumps(ende)
        return ende, ereignisse + ende["ereignisse"]

    @staticmethod
    def konto(h):
        return h.diamanten.stand


class Belohnung(Basis):
    def test_diamanten_nur_fuer_fortschritt_und_bis_zur_grenze(self):
        h = self.hub(diamanten_tag=2)
        _, e = self.spiele(h)
        self.assertEqual(sum(x["diamanten"] for x in e), 2, "Tagesgrenze der Eltern")
        self.assertEqual(self.konto(h), 2)
        for _ in range(3):
            _, e = self.spiele(h, "station", "mathe-3-rechnen/plusminus")
        self.assertEqual(self.konto(h), 2)
        self.uhr.weiter(86400)
        self.spiele(h, "station", "sachkunde-3-natur/luft")
        self.assertEqual(self.konto(h), 3)
        _, e = self.spiele(h, "station", "sachkunde-3-natur/luft")            # dieselbe leichte Runde noch einmal
        self.assertEqual((e, self.konto(h)), ([], 3))

    def test_schlechte_runde_gibt_sterne_aber_keine_diamanten(self):
        h = self.hub()
        ende, e = self.spiele(h, treffer=lambda i: False)
        self.assertEqual(sum(x["diamanten"] for x in e), 0)
        self.assertGreaterEqual(ende["sterne"], 1)

    def test_grenze_null_schaltet_diamanten_ab(self):
        h = self.hub(diamanten_tag=0)
        self.spiele(h)
        self.assertEqual(self.konto(h), 0)

    def test_gekonnt_gibt_abzeichen_geschenk_und_urkunde(self):
        h = self.hub(diamanten_tag=10)
        h.einstellungen_aendern({"franzi": {"aktiv": True}})
        from fernsehfranzi import franzi
        h.franzi_zustand = franzi.neu(self.uhr.jetzt)
        sid = "sachkunde-3-raum/steinzeit"
        with self.assertRaises(ValueError):
            h.lernort.urkunde(sid)
        for _ in range(3):
            _, e = self.spiele(h, "station", sid)
            self.uhr.weiter(86400)
        gekonnt = [x for x in e if x["art"] == "gekonnt"][0]
        self.assertTrue(gekonnt["geschenk"])
        self.assertIn("Lernreise", h.franzi_zustand["tagebuch"][-1]["text"])
        self.assertEqual(h.lernort.urkunde(sid)["station"], "Steinzeit")
        self.assertEqual([x["sid"] for x in h.lernort.statistik()["abzeichen"]], [sid])

    def test_schatztruhe_einmal_je_woche_und_nicht_doppelt_zur_alten(self):
        h = self.hub(ziel_tage=2, truhe_text="Kino am Samstag")
        self.spiele(h)
        self.assertEqual(h.lernort.uebersicht()["truhe"], "zu")
        self.uhr.weiter(86400)
        self.assertEqual(self.spiele(h)[0]["truhe"], "bereit")
        self.assertIn("Kino am Samstag", h.lernort.truhe()["inhalt"])
        with self.assertRaises(ValueError):
            h.lernort.truhe()
        h.einstellungen_aendern({"motivation": dict(h.motivation_einst(), aktiv=True)})
        self.assertEqual(h.lernort.uebersicht()["truhe"], "aufgaben")

    def test_diamanten_stehen_mit_schluessel_im_konto_und_im_spiegel(self):
        h = self.hub()
        self.spiele(h, "station", "sachkunde-3-natur/luft")
        b = h.diamanten.buchungen()
        self.assertEqual([(x["betrag"], x["quelle"], x["schluessel"]) for x in b], [(1, "lernen", "lernen:station:sachkunde-3-natur/luft:1")])
        self.assertEqual(h.meintag_zustand["sterne"], 1, "Spiegel für 8.x")

    def test_volle_karte_haelt_das_lernen_nicht_auf(self):
        h = self.hub()
        def voll(*_):
            raise diamanten.SpeicherFehler()
        h.diamanten_geben = voll
        with self.assertLogs("fernsehfranzi.lernen", "ERROR"):
            ende, e = self.spiele(h, "station", "sachkunde-3-natur/luft")
        self.assertEqual(sum(x["diamanten"] for x in e), 0)
        self.assertGreaterEqual(ende["sterne"], 1)

    def test_erwachsene_bekommen_keine_diamanten(self):
        h = self.hub()
        h.diamanten.erlaubt = lambda: False
        self.spiele(h)
        self.assertEqual((self.konto(h), h.lernort.uebersicht()["diamanten"]["grenze"]), (0, 0))


class Sticker(Basis):
    def test_erfolge_der_alten_lernspiele_meldet_der_server(self):
        h, gemeldet = self.hub(), []
        h.familie.erfolg = lambda art, wert: gemeldet.append((art, wert)) or []
        for schluessel in ("1x1:7", "uhr:5", "en:tiere:1", "wissen:tiere", "gs:3:mathe:mix"):
            h.lernort._sticker([(schluessel, "", 10, 10, True)])
        self.assertEqual(gemeldet, [("einmaleins", 10), ("uhr", 10), ("englisch", 10), ("wissen", 1)])
        h.lernort._sticker([("1x1:7", "", 9, 10, True), ("wissen:tiere", "", 9, 10, True)])
        self.assertEqual(len(gemeldet), 4, "nur fehlerfrei")


class Stand(Basis):
    def test_umzug_beim_ersten_oeffnen_und_spiegel_fuer_8x(self):
        with open(os.path.join(self.ordner, "lernstand.json"), "w", encoding="utf-8") as f:
            json.dump({"themen": {"gs:3:mathe:Geteilt mit Rest": {"name": "Geteilt mit Rest", "sterne": 3, "best": 10, "runden": 2, "zuletzt": "2026-10-30"}},
                       "tage": {}, "kartei": {"dog": {"de": "Hund", "fach": 0, "falsch": 2, "zuletzt": "2026-10-30"}}}, f)
        h = self.hub()
        karte = {s["sid"]: s for s in h.lernort.karte("mathe")["stationen"]}
        self.assertEqual((karte["mathe-3-rechnen/rest"]["zustand"], karte["mathe-3-rechnen/rest"]["vor"]), ("dran", 3))
        self.assertEqual(h.lernort.uebersicht()["karten"], 1)
        self.spiele(h, "station", "englisch-1/tiere", lambda i: i > 3)     # 4 falsche: bei 2 traf es zufällig manchmal kein neues Wort
        ls = lernstand.Lernstand(os.path.join(self.ordner, "lernstand.json"))
        self.assertEqual(ls.daten["themen"]["gs:3:mathe:Geteilt mit Rest"]["sterne"], 3)
        self.assertIn("en:tiere:1", ls.daten["themen"])
        self.assertEqual(ls.kennzahlen(self.uhr())["lernrunden"], 1)
        self.assertGreater(len(ls.daten["kartei"]), 1, "neue schwere Wörter stehen auch in der alten Kartei")

    def test_stand_ueberlebt_den_neustart(self):
        h = self.hub()
        st = h.lernort.starte({"art": "tag"})
        for i in range(5):
            st = h.lernort.antwort({"runde": st["runde"], "pos": i, "antwort": None, "sekunden": 3})["weiter"]
        neu = neuer_hub(self.ordner, self.uhr)
        self.assertEqual(neu.lernort.uebersicht()["tagesrunde"]["offen"]["pos"], 5)
        self.assertEqual(neu.lernort.weiter()["runde"], st["runde"])

    def test_klasse_waehlt_das_kind_nur_wenn_die_eltern_nichts_eingestellt_haben(self):
        h = self.hub(klasse=0)
        self.assertTrue(h.lernort.uebersicht()["klasse_waehlen"])
        self.assertEqual(h.lernort.klasse_waehlen(4)["klasse"], 4)
        with self.assertRaises(ValueError):
            h.lernort.klasse_waehlen(2)
        h.lernort.eltern_aendern({"klasse": 2})
        self.assertEqual(h.lernort.uebersicht()["klasse"], 2)

    def test_jugend_ist_ruhig_ohne_diamanten_und_mit_eigenen_paketen(self):
        h = self.hub()
        h.profile.recht = lambda: {"id": "1", "stufe": "jugend", "postfach": True, "zu": False}
        u = h.lernort.uebersicht()
        self.assertEqual([f["id"] for f in u["faecher"]], ["wissen", "tippen"])
        self.assertTrue(u["aelter"] and not u["klasse_waehlen"] and not u["vorlesen"])
        self.assertEqual(u["diamanten"]["grenze"], 0)
        self.spiele(h)
        self.assertEqual(self.konto(h), 0)

    def test_jede_person_hat_ihren_eigenen_stand(self):
        from fernsehfranzi import profile
        self.assertIn("lernen.json", profile.PERSON_DATEIEN)
        self.assertIn("lernen", profile.PERSON_FELDER)
        self.assertIn("lernort", profile.PERSON_ATTRIBUTE)

    def test_kaputte_eingaben_geben_eine_klare_antwort(self):
        h = self.hub()
        for aufruf in (lambda: h.lernort.karte("kochen"), lambda: h.lernort.karte("mathe", 9), lambda: h.lernort.starte({"art": "quatsch"}),
                       lambda: h.lernort.starte({"art": "station", "sid": "../../etc"}), lambda: h.lernort.antwort({}), lambda: h.lernort.ende({}),
                       lambda: h.lernort.woerter("mathe-1-zahlen/zaehlen"), lambda: h.lernort.weiter()):
            with self.assertRaises(ValueError):
                aufruf()


class Eltern(Basis):
    def test_einstellungen_einzeln_aendern_und_pruefen(self):
        h = self.hub()
        h.lernort.eltern_aendern({"minuten": 15})
        d = h.lernort.eltern_aendern({"anteile": [70, 20, 10], "pakete_aus": ["mathe-3-groessen"]})
        self.assertEqual((d["einstellungen"]["minuten"], d["einstellungen"]["anteile"]), (15, [70, 20, 10]))
        self.assertEqual(set(h.einstellungen["lernen"]), {"minuten", "anteile", "pakete_aus"}, "nur Geändertes wird gespeichert")
        self.assertNotIn("mathe-3-groessen", {s["paket"] for s in h.lernort.karte("mathe")["stationen"]})
        with self.assertRaises(ValueError):
            h.lernort.eltern_aendern({"anteile": [90, 20, 10]})
        json.dumps(d)

    def test_eigene_aufgaben_erscheinen_auf_der_karte(self):
        h = self.hub()
        h.lernort.eltern_aendern({"eigene": [{"id": "diktat-1", "name": "Diktat", "fach": "deutsch",
                                              "aufgaben": [{"id": "a", "art": "legen", "frage": "Schreib das Tier.", "richtig": "Katze"}]}]})
        self.assertIn("eigen-deutsch/diktat-1", [s["sid"] for s in h.lernort.karte("deutsch")["stationen"]])
        self.assertIn("eigen-deutsch/diktat-1", [s["sid"] for s in h.lernort.karte("deutsch", 1)["stationen"]])

    def test_rechte(self):
        for pfad in ("", "/karte", "/statistik", "/woerter"):
            self.assertEqual(rechte.aktion_fuer("GET", "/api/lernen" + pfad), "ansehen")
        for pfad in ("start", "weiter", "antwort", "ende", "truhe", "klasse"):
            self.assertEqual(rechte.aktion_fuer("POST", "/api/lernen/" + pfad), "lernen")
        self.assertEqual(rechte.aktion_fuer("POST", "/api/eltern/lernen"), "eltern_verwalten")

    def test_vorgaben_sind_gueltig(self):
        self.assertEqual(lernen.pruefe_einstellungen({}), lernen.VORGABEN)


if __name__ == "__main__":
    unittest.main()
