"""9.0.8: Film-Archiv (jeder Film einzeln zu leihen) und Serien mit Preis für die ganze Serie, je Folge und Folgen am Tag."""
import unittest

import test_v9_videothek as vt
from fernsehfranzi import videothek_regeln as regeln
from test_v9_videothek import A, B, C, S1, STD

F1, F2, F3 = (S1 % n for n in (1, 2, 3))
SERIE = {"serien": {"Serie S": {"an": True, "ganz": 60, "folge": 10, "tag": 2}}}


class Regeln(unittest.TestCase):
    def test_modus_und_preise(self):
        e = regeln.einstellungen({"film_archiv": {"an": True, "preis": 30}, **SERIE, "titel": {"K/teuer.mp4": {"preis": 50}, "K/x.mp4": {"preis_archiv": 12},
                                  "K/nie.mp4": {"im_archiv": False}}})
        self.assertEqual(regeln.modus(e, "Serie S/Staffel 1/1.mp4", "serie"), "serie")
        self.assertIsNone(regeln.serie(e, "Serie S2"))
        self.assertEqual([regeln.preis(e, p, weg="archiv") for p in ("K/a.mp4", "K/teuer.mp4", "K/x.mp4")], [30, 50, 12])
        self.assertEqual((regeln.preis(e, "Serie S", weg="ganz"), regeln.preis(e, "Serie S/1.mp4", weg="folge")), (60, 10))
        self.assertTrue(regeln.im_film_archiv(e, "K/a.mp4", "film"))
        self.assertFalse(regeln.im_film_archiv(e, "K/nie.mp4", "film"))
        self.assertFalse(regeln.im_film_archiv(e, "Serie T", "serie"))
        self.assertFalse(regeln.leihen_an(regeln.einstellungen({"archiv": True})))
        self.assertTrue(regeln.leihen_an(regeln.einstellungen(dict(SERIE, archiv=True))))

    def test_ab_werk_aus_und_erwachsene_frei(self):
        self.assertFalse(regeln.einstellungen({})["film_archiv"]["an"])
        e = regeln.einstellungen({"film_archiv": {"an": True}, **SERIE}, "erwachsen")
        self.assertEqual((e["film_archiv"]["an"], e["serien"]), (False, {}))

    def test_pruefung(self):
        regeln.pruefe(SERIE)
        for falsch in ({"film_archiv": {"an": 1}}, {"film_archiv": {"preis": -1}}, {"film_archiv": {"mehr": 1}}, {"serien": {"a/../b": {"an": True}}},
                       {"serien": {"S": {"an": True, "ganz": None, "folge": None}}}, {"serien": {"S": {"tag": 0}}}, {"serien": {"S": {"folge": True}}},
                       {"titel": {"a.mp4": {"im_archiv": "ja"}}}):
            with self.assertRaises(ValueError, msg=falsch):
                regeln.pruefe(falsch)


class FilmArchiv(vt.Basis):
    VIDEOTHEK = {"film_archiv": {"an": True, "preis": 30}, "woche_max": 1, "tag_max": 1}

    def setUp(self):
        super().setUp()
        self.v.paket_aendern({"aktion": "ja", "titel": [A], "aktiv": True})      # nur Film A ist im Wochenpaket

    def test_jeder_film_auch_ohne_wochenpaket(self):
        a = self.v.einzeln(B)["angebote"][0]
        self.assertEqual((a["weg"], a["preis"], a["grund"]), ("archiv", 30, ""))
        with self.assertRaisesRegex(ValueError, "nicht im Paket"):
            self.v.leihen(B)
        x = self.v.leihen(B, preis=30, weg="archiv")
        self.assertEqual((x["weg"], self.geld), ("archiv", 70))
        self.assertEqual(self.v.leihen(B, preis=30, weg="archiv")["id"], x["id"])
        self.assertEqual(self.geld, 70, "zweiter Druck kostet nichts")

    def test_paketpreis_zuerst_danach_einzeln(self):
        self.assertEqual((self.v.einzeln(A)["angebote"][0]["weg"], self.v.einzeln(A)["angebote"][0]["preis"]), ("", 20))
        self.v.paket_aendern({"aktion": "ja", "titel": [A, C], "aktiv": True})
        self.v.leihen(A, preis=20)
        a = self.v.einzeln(C)["angebote"][0]                                      # die eine Ausleihe der Woche ist weg
        self.assertEqual((a["weg"], a["preis"], a["grund"]), ("archiv", 30, ""))

    def test_zaehlt_weder_zur_woche_noch_zum_tag_noch_zur_zeit(self):
        self.oeffnen()
        for film in (B, C):
            self.v.leihen(film, weg="archiv")
            self.assertTrue(self.v.starten(film)["ok"])
            self.schauen(film, 5)
            self.v.beenden(film)
        self.assertEqual(self.v.uebersicht()["woche_zahl"], 0)
        self.assertEqual(self.hub.konto._tag(self.uhr())["genutzt_s"] if "genutzt_s" in self.hub.konto._tag(self.uhr()) else 0, 0)
        self.v.leihen(A)
        self.assertTrue(self.v.starten(A)["ok"], "der Leihfilm der Woche geht trotzdem")

    def test_einmal_ansehen(self):
        self.oeffnen()
        self.v.leihen(B, weg="archiv")
        self.v.starten(B)
        self.schauen(B, 85)
        self.v.beenden(B, fertig=True)
        self.assertEqual(self.v.aktive(), [])
        with self.assertRaisesRegex(ValueError, "ausleihen"):
            self.v.starten(B)

    def test_tagesgrenze_nur_auf_wunsch(self):
        self.v.einstellen({"film_archiv": {"tag": 1}})
        self.oeffnen()
        self.v.leihen(B, weg="archiv")
        self.v.leihen(C, weg="archiv")
        self.v.starten(B)
        self.schauen(B, 2)
        with self.assertRaisesRegex(ValueError, "morgen"):
            self.v.starten(C)

    def test_aus_und_zu_alt(self):
        self.hub.metadaten.daten["filme"][B] = {"titel": "Film B", "fsk": 16}
        self.assertFalse(self.v.im_film_archiv(B))
        with self.assertRaises(ValueError):
            self.v.leihen(B, weg="archiv")
        self.assertEqual(self.v.fuer_eltern()["film_archiv"], {"filme": 3, "zu_alt": 1})
        self.v.einstellen({"titel": {B: {"alter": 6}}})                           # die Eltern haben entschieden
        self.assertTrue(self.v.im_film_archiv(B))
        self.v.einstellen({"film_archiv": {"an": False}})
        with self.assertRaises(ValueError):
            self.v.leihen(C, weg="archiv")

    def test_nachts_gesperrt(self):
        self.v.leihen(B, weg="archiv")
        self.weiter(6 * STD)                                                      # Mittwoch, nach 19 Uhr
        with self.assertRaises(ValueError):
            self.v.starten(B)


class Serien(vt.Basis):
    VIDEOTHEK = SERIE

    def folge(self, datei, minuten=24, **mehr):
        self.assertTrue(self.v.starten(datei)["ok"])
        self.schauen(datei, minuten, dauer=1500)
        return self.v.beenden(datei, **mehr)

    def test_einzelne_folge(self):
        d = self.v.einzeln("Serie S")
        self.assertEqual((d["modus"], d["preise"]["folge"]["preis"], d["preise"]["ganz"]["preis"], d["folgen_tag"]), ("serie", 10, 60, 2))
        self.assertNotIn("Serie S", self.v.paket_titel())
        with self.assertRaises(ValueError):
            self.v.leihen("Serie S", ab=F1)                                       # nicht mehr als Wochenpaket
        self.oeffnen()
        self.v.leihen("Serie S", ab=F1, preis=10, weg="folge")
        self.v.leihen("Serie S", ab=F1, preis=10, weg="folge")
        self.assertEqual(self.geld, 90)
        with self.assertRaisesRegex(ValueError, "ausleihen"):
            self.v.starten(F2)
        r = self.folge(F1, fertig=True)
        self.assertTrue(r["schluss"], "die nächste Folge ist nicht bezahlt")
        self.assertEqual(self.v.aktive(), [])
        self.assertFalse(self.v.darf(F1, self.uhr())[0], "einmal ansehen")

    def test_folgen_am_tag_und_morgen_weiter(self):
        self.oeffnen()
        self.v.leihen("Serie S", preis=60, weg="ganz")
        self.v.leihen("Serie S", preis=60, weg="ganz")
        self.assertEqual(self.geld, 40)
        r = self.folge(F1, fertig=True)
        self.assertEqual(r["naechste"]["datei"], F2)
        self.assertEqual(self.v.einzeln("Serie S")["folgen_heute"], 1)
        r = self.folge(F2, fertig=True)
        self.assertIsNone(r["naechste"])
        with self.assertRaisesRegex(ValueError, "2 Folgen"):
            self.v.starten(F3)
        self.assertIn("Morgen", self.v.einzeln("Serie S")["folgen"][2]["grund"])
        self.weiter(86400)
        self.neustart()
        self.oeffnen()
        self.folge(F3, 10)
        self.assertGreater(self.v.einzeln("Serie S")["folgen"][2]["s"], 500, "die Stelle bleibt")
        self.folge(F1)                                                            # gekauft: so oft man will
        self.assertTrue(self.v.starten(F3)["ok"], "heute angefangen, darf zu Ende laufen")

    def test_rest_von_gestern_zaehlt_nicht_noch_einmal(self):
        self.v.einstellen({"serien": {"Serie S": {"tag": 1}}})
        self.oeffnen()
        self.v.leihen("Serie S", weg="ganz")
        self.folge(F1, 10)
        self.weiter(86400)
        self.folge(F1, 14, fertig=True)
        self.assertEqual(self.v.folgen_heute("Serie S", self.uhr()), 0)
        self.folge(F2, 5)
        with self.assertRaisesRegex(ValueError, "eine Folge"):
            self.v.starten(F3)

    def test_gekauft_bleibt_gekauft(self):
        self.v.leihen("Serie S", weg="ganz")
        self.oeffnen()
        self.folge(F1, 5)
        self.weiter(20 * 86400)
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.v.einstellen({"serien": {"Serie S": {"an": False}}})
        self.oeffnen()
        self.assertTrue(self.v.starten(F2)["ok"])
        d = self.v.einzeln("Serie S")
        self.assertEqual((d["modus"], d["preise"], bool(d["kauf"])), ("serie", {}, True))
        self.assertTrue(next(t for t in self.v.uebersicht()["titel"] if t["pfad"] == "Serie S")["gekauft"])

    def test_zurueckgeben(self):
        x = self.v.leihen("Serie S", weg="ganz")
        self.v.zurueckgeben(x["id"])
        self.assertEqual(self.geld, 100)
        x = self.v.leihen("Serie S", weg="ganz")
        self.oeffnen()
        self.folge(F1, 5)
        with self.assertRaises(ValueError):
            self.v.zurueckgeben(x["id"])
        self.v.serie_erstatten(x["id"])                                           # die Eltern dürfen immer
        self.assertEqual(self.geld, 100)
        with self.assertRaises(ValueError):
            self.v.serie_erstatten(x["id"])
        self.assertEqual(self.geld, 100)

    def test_nur_ein_preis(self):
        self.v.einstellen({"serien": {"Serie S": {"ganz": None}}})
        with self.assertRaisesRegex(ValueError, "gibt es so"):
            self.v.leihen("Serie S", weg="ganz")
        with self.assertRaisesRegex(ValueError, "Preis"):
            self.v.einstellen({"serien": {"Serie S": {"folge": None}}})
        with self.assertRaisesRegex(ValueError, "keine freigegebene Serie"):
            self.v.einstellen({"serien": {A: {"an": True}}})
        with self.assertRaises(ValueError):
            self.v.leihen("Serie S", ab=F1, weg="folge", art="premium")

    def test_stromausfall_beim_bezahlen(self):
        self.v.leihen("Serie S", weg="ganz")
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, len(self.v.aktive())), (40, 1))

    def test_zaehlt_nicht_zur_bildschirmzeit_und_nicht_zur_woche(self):
        self.oeffnen()
        vorher = self.hub.konto.rest_s(self.uhr(), self.hub.app("spiel-memory"))
        self.v.leihen("Serie S", weg="ganz")
        self.folge(F1, 20)
        self.assertEqual(self.hub.konto.rest_s(self.uhr(), self.hub.app("spiel-memory")), vorher)
        self.assertEqual(self.v.uebersicht()["woche_zahl"], 0)


if __name__ == "__main__":
    unittest.main()
