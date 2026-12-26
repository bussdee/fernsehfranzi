"""9.0.9: Eigene Serien-Ordner (TV-Serien, YouTube-Serien …), Vorgabe je Ordner, Preis nach Länge, Tagesgrenze in Minuten."""
import copy
import time
import unittest

import test_v9_videothek as vt
from test_hoerbuch import BAUM
from fernsehfranzi import archiv, hoerbuch, medienscan, videolaenge, videothek_regeln as regeln

V = b"video"
SERIEN = {
    "TV": {"Peppa": {"Staffel 1": {"1.mp4": V, "2.mp4": V}, "Staffel 2": {"1.mp4": V}}, "Maus": {"Die Sendung.mp4": V, "Noch eine.mp4": V},
           "Krimis": {"Fall A": {"Staffel 1": {"a.mp4": V}}, "Fall B": {"Staffel 1": {"b.mp4": V}}}, "Leer": {}, "lose.mp4": V},
    "YT": {"Checker Tobi": {"Warum ist es nass.mp4": V, "Der Bagger.mp4": V, "Kurz.mp4": V}, "Bastelkanal": {"Papier": {"x.mp4": V}, "Holz": {"y.mp4": V}}},
}
TOBI = "@s2/Checker Tobi"
BAGGER, KURZ, NASS = TOBI + "/Der Bagger.mp4", TOBI + "/Kurz.mp4", TOBI + "/Warum ist es nass.mp4"


class Basis(vt.Basis):
    def setUp(self):
        super().setUp()
        BAUM.update(copy.deepcopy(SERIEN))
        for name, ordner in (("TV-Serien", "TV"), ("YouTube-Serien", "YT")):
            self.v.ordner_aendern({"name": name, "link": self.link + "/" + ordner})
            self.neu = dict(self.v.e()["serien"]["@s%d" % len(self.hub.einstellungen["serien_ordner"]["liste"])])
        self.hub.einstellungen_aendern({"videothek": dict(self.hub.einstellungen["videothek"], serien={})})           # hier zählen die Werte ab Werk
        self.lesen()
        self.v.laengen().update({BAGGER: 25 * 60, KURZ: 5 * 60, NASS: 40 * 60})

    def lesen(self):
        for _ in range(400):                                        # der Durchgang nach dem Eintragen läuft im Hintergrund
            if not self.v._scan["laeuft"]:
                break
            time.sleep(.01)
        self.v._scan["ab"] = -1e9
        self.v.hub.metadaten.daten["katalog"]["filme"]["zeit"] = "2000-01-01T00:00:00"
        self.v.scannen(warten=True)


class Quellen(unittest.TestCase):
    LINK = "http://s/share/AAAA\n@s1 http://s/share/BBBB/TV\n@s12 http://s/share/CCCC"

    def test_benannte_quellen(self):
        self.assertEqual(hoerbuch.links(self.LINK), ["http://s/share/AAAA"])
        self.assertEqual(hoerbuch.teile_pfad(self.LINK, "@s1/Peppa/1.mp4"), ("http://s/share/BBBB/TV", "Peppa/1.mp4", "@s1"))
        self.assertEqual(hoerbuch.teile_pfad(self.LINK, "Film.mp4"), ("http://s/share/AAAA", "Film.mp4", ""))
        with self.assertRaises(hoerbuch.HoerbuchFehler):
            hoerbuch.teile_pfad(self.LINK, "@s2/x")
        self.assertEqual(archiv.oberster("@s1/Peppa/1.mp4"), "@s1")
        self.assertEqual(archiv.oberster("@2/Film B/x.mp4"), "@2/Film B")

    def test_pruefung(self):
        gut = {"nr": 1, "liste": [{"id": "s1", "name": "TV", "link": "http://s/share/AAAA"}]}
        archiv.pruefe_serien_ordner(gut, hoerbuch.pruefe_freigabe)
        for falsch in ({"id": "x1"}, {"name": ""}, {"link": "http://s/share/AAAA\nhttp://s/share/BBBB"}, {"link": "kein"}, {"link": ""}, {"sammlung": ["@s2/a"]}, {"tmdb": 1}, {"mehr": 1}):
            with self.assertRaises(ValueError, msg=falsch):
                archiv.pruefe_serien_ordner({"nr": 1, "liste": [dict(gut["liste"][0], **falsch)]}, hoerbuch.pruefe_freigabe)


class Regeln(unittest.TestCase):
    def test_vorgabe_erben_und_preis_nach_laenge(self):
        e = regeln.einstellungen({"serien": {"@s1": {"an": True, "preis_art": "laenge", "je10": 2, "grenze": "minuten", "minuten": 30}, "@s1/A": {"an": False}, "@s1/B": {"je10": 4}}})
        self.assertIsNone(regeln.serie(e, "@s1/A/1.mp4"))
        self.assertEqual(regeln.modus(e, "@s1/A/1.mp4", "serie"), "aus")
        self.assertEqual((regeln.serie(e, "@s1/B")["je10"], regeln.serie(e, "@s1/B")["minuten"]), (4, 30))
        self.assertEqual([regeln.preis(e, "@s1/B/x", weg="folge", dauer=m * 60) for m in (1, 10, 24, 45)], [1, 4, 10, 18])
        self.assertEqual(regeln.modus(regeln.einstellungen({}, "erwachsen"), "@s1/A", "serie"), "archiv")
        self.assertEqual(regeln.modus(regeln.einstellungen({"archiv": True}), "@s1/A", "serie"), "aus", "auch mit freiem Archiv erst nach dem Angebot")

    def test_pruefung(self):
        regeln.pruefe({"serien": {"@s1": {"folge": None}}, "serien_min": 60})
        for falsch in ({"serien": {"@s1": {"preis_art": "x"}}}, {"serien": {"@s1": {"grenze": 1}}}, {"serien": {"@s1": {"minuten": 0}}}, {"serien_min": -1},
                       {"serien": {"@s1": {"an": True, "folge": None}, "@s1/A": {"ganz": None}}}):
            with self.assertRaises(ValueError, msg=falsch):
                regeln.pruefe(falsch)


class Ordner(Basis):
    def test_jeder_unterordner_ist_eine_serie(self):
        t = {p: (x["typ"], x.get("folgen"), x["gruppe"]) for p, x in self.v.titel().items() if p.startswith("@s")}
        self.assertEqual(t, {"@s1/Peppa": ("serie", 3, "@s1"), "@s1/Maus": ("serie", 2, "@s1"), "@s1/Krimis/Fall A": ("serie", 1, "@s1/Krimis"), "@s1/Krimis/Fall B": ("serie", 1, "@s1/Krimis"),
                             TOBI: ("serie", 3, "@s2"), "@s2/Bastelkanal": ("serie", 2, "@s2")})
        o = self.v.fuer_eltern()["serien_ordner"]
        self.assertEqual([(x["name"], x["serien"], x["lose"], x["gelesen"]) for x in o], [("TV-Serien", 4, 1, True), ("YouTube-Serien", 2, 0, True)])
        self.assertIn(vt.A, self.v.titel(), "die Filme bleiben")

    def test_sammelordner_von_hand(self):
        self.v.ordner_aendern({"id": "s2", "sammlung": ["@s2/Bastelkanal"]})
        self.lesen()
        self.assertIn("@s2/Bastelkanal/Papier", self.v.titel())
        self.assertNotIn("@s2/Bastelkanal", self.v.titel())

    def test_link_direkt_auf_eine_serie(self):
        self.v.ordner_aendern({"name": "Nur Peppa", "link": self.link + "/TV/Peppa"})
        self.lesen()
        self.assertEqual(self.v.titel()["@s3"]["name"], "Nur Peppa")
        self.v.einstellen({"serien": {"@s3": {"an": True}}})
        self.assertEqual([s["name"] for s in self.v.einzeln("@s3")["staffeln"]], ["Staffel 1", "Staffel 2"])
        self.assertEqual(self.v.leihen("@s3", ab="@s3/Staffel 1/1.mp4", weg="folge")["weg"], "folge")

    def test_nicht_angeboten_ist_unsichtbar(self):
        self.assertFalse([t for t in self.v.uebersicht()["titel"] if t["pfad"].startswith("@s")])
        with self.assertRaises(ValueError):
            self.v.einzeln(TOBI)
        self.assertFalse(self.v.darf(BAGGER, self.uhr())[0])
        self.v.einstellen({"serien": {TOBI: {"an": True}}})
        self.assertEqual([t["pfad"] for t in self.v.uebersicht()["titel"] if t["pfad"].startswith("@s")], [TOBI])
        self.assertEqual(self.v.uebersicht()["kategorien"]["@s2"]["name"], "YouTube-Serien")

    def test_falscher_link_doppelt_und_filmordner_bleibt(self):
        for link in (self.link + "/GibtEsNicht", self.link + "/TV", "http://falsch"):
            with self.assertRaises(ValueError):
                self.v.ordner_aendern({"name": "X", "link": link})
        self.assertEqual(len(self.hub.einstellungen["serien_ordner"]["liste"]), 2)
        self.assertEqual([e["pfad"] for e in self.hub.medienarchiv.archiv_inhalt("video")["eintraege"] if e["pfad"].startswith("@")], [])

    def test_entfernen_gibt_diamanten_zurueck_und_nummern_nie_doppelt(self):
        self.v.einstellen({"serien": {"@s2": {"an": True, "ganz": 40}}})
        self.v.leihen(TOBI, weg="ganz")
        self.assertEqual(self.geld, 60)
        self.v.ordner_aendern({"id": "s2", "loeschen": True})
        self.assertEqual((self.geld, self.v.aktive()), (100, []))
        self.assertNotIn("@s2", self.hub.einstellungen["videothek"].get("serien", {}))
        self.v.ordner_aendern({"name": "Neu", "link": self.link + "/YT"})
        self.assertEqual(self.hub.einstellungen["serien_ordner"]["liste"][-1]["id"], "s3")

    def test_ohne_tmdb(self):
        self.hub.metadaten.daten["filme"].update({TOBI: {"titel": "Falsch"}, "@s1/Peppa": {"titel": "Peppa Wutz"}})
        self.v.ordner_aendern({"id": "s2", "tmdb": False})
        self.assertNotIn(TOBI, self.hub.metadaten.daten["filme"])
        self.assertIn("@s1/Peppa", self.hub.metadaten.daten["filme"])
        a = self.hub.archiv()["video"]
        wege = [x[1] for x in self.hub.medienarchiv._scan_aufgaben("video", a)]
        self.assertIn("@s1/Peppa", wege)
        self.assertNotIn(TOBI, wege)

    def test_neuer_ordner_startet_fair_und_nicht_angeboten(self):
        self.assertEqual(self.neu, regeln.SERIE_NEU)
        self.assertNotIn("an", regeln.SERIE_NEU)

    def test_umbenennen_ohne_neu_zu_lesen(self):
        self.v.ordner_aendern({"id": "s2", "name": "YouTube"})
        self.assertEqual(self.hub.medienarchiv.katalog_fuer_tv("video")["kategorien"]["@s2"]["name"], "YouTube")


class Leihen(Basis):
    def folge(self, datei, minuten, dauer):
        self.assertTrue(self.v.starten(datei)["ok"])
        self.schauen(datei, minuten, dauer=dauer)
        self.v.beenden(datei, fertig=True)

    def test_preis_nach_laenge_je_folge(self):
        self.v.einstellen({"serien": {"@s2": {"an": True, "preis_art": "laenge", "je10": 4}}})
        d = self.v.einzeln(TOBI)
        self.assertEqual({f["datei"]: f["preis"] for f in d["folgen"]}, {BAGGER: 10, KURZ: 2, NASS: 16})
        t = next(x for x in self.v.uebersicht()["titel"] if x["pfad"] == TOBI)
        self.assertEqual((t["serie"]["folge"], t["serie"]["folge_bis"]), (2, 16))
        with self.assertRaisesRegex(ValueError, "Preis"):
            self.v.leihen(TOBI, ab=NASS, preis=2, weg="folge")
        self.v.leihen(TOBI, ab=NASS, preis=16, weg="folge")
        self.v.leihen(TOBI, ab=KURZ, preis=2, weg="folge")
        self.assertEqual(self.geld, 82)
        x = self.v.fuer_eltern()["serien"][TOBI]
        self.assertEqual((x["folgen"], x["min"], x["max"], x["preis_min"], x["preis_max"], x["alle"]), (3, 5, 40, 2, 16, 28))

    def test_ganze_serie_nach_folgen(self):
        self.v.einstellen({"serien": {"@s1": {"an": True, "ganz_art": "anteil", "anteil": 50}, "@s2": {"an": True, "preis_art": "laenge", "ganz_art": "anteil", "anteil": 50}}})
        ganz = {t["pfad"]: t["serie"]["ganz"] for t in self.v.uebersicht()["titel"] if t["typ"] == "serie" and "serie" in t}
        self.assertEqual((ganz["@s1/Peppa"], ganz["@s1/Maus"], ganz[TOBI]), (15, 10, 14), "3 × 10, 2 × 10 und 28 Diamanten, davon die Hälfte")
        self.assertEqual(self.v.einzeln(TOBI)["preise"]["ganz"]["preis"], 14)
        self.v.leihen(TOBI, preis=14, weg="ganz")
        self.assertEqual(self.geld, 86)
        for falsch in ({"anteil": 5}, {"ganz_art": "x"}):
            with self.assertRaises(ValueError):
                self.v.einstellen({"serien": {TOBI: falsch}})

    def test_minuten_am_tag(self):
        self.v.einstellen({"serien": {"@s2": {"an": True, "ganz": 10, "grenze": "minuten", "minuten": 30}}})
        self.oeffnen()
        self.v.leihen(TOBI, weg="ganz")
        self.assertIn("30 Minuten", self.v.einzeln(TOBI)["heute"]["text"])
        self.folge(BAGGER, 24, 1500)
        with self.assertRaisesRegex(ValueError, "noch 5 Minuten übrig, diese Folge dauert 40"):
            self.v.starten(NASS)
        self.folge(KURZ, 5, 300)                                          # die kurze passt noch
        self.assertFalse(self.v.einzeln(TOBI)["heute"]["geht"])
        self.weiter(86400)
        self.folge(NASS, 39, 2400)                                        # länger als die Grenze, aber die erste des Tages

    def test_grenze_des_ordners_gilt_fuer_alle_serien_zusammen(self):
        """9.0.14: „2 am Tag“ in der Vorgabe heißt zwei Folgen insgesamt, nicht zwei je Serie."""
        MAUS = "@s1/Maus/Die Sendung.mp4"
        self.v.laengen()[MAUS] = 600
        self.v.einstellen({"serien": {"@s1": {"an": True, "ganz": 0, "tag": 1}, "@s2": {"an": True, "ganz": 0, "tag": 1}}})
        self.oeffnen()
        for p in (TOBI, "@s1/Maus", "@s1/Peppa"):
            self.v.leihen(p, weg="ganz")
        self.assertIn("1 Folge, alle Serien aus „TV-Serien“ zusammen", self.v.einzeln("@s1/Peppa")["heute"]["text"])
        self.assertTrue(self.v.fuer_eltern()["serien"]["@s1/Peppa"]["zusammen"])
        self.folge(MAUS, 9, 600)
        self.assertFalse(self.v.einzeln("@s1/Peppa")["heute"]["geht"])
        erste = self.v.einzeln("@s1/Peppa")["folgen"][0]["datei"]
        with self.assertRaisesRegex(ValueError, "aus „TV-Serien“ schon eine Folge"):
            self.v.starten(erste)
        self.assertTrue(self.v.starten(KURZ)["ok"], "der andere Ordner hat seine eigene Grenze")
        self.v.beenden(KURZ)
        self.v.einstellen({"serien": {"@s1/Peppa": {"tag": 1}}})
        self.assertFalse(self.v.fuer_eltern()["serien"]["@s1/Peppa"]["zusammen"])
        self.assertTrue(self.v.starten(erste)["ok"], "mit eigener Grenze zählt die Serie für sich")

    def test_alle_serien_zusammen(self):
        self.v.laengen().update({"@s1/Maus/Die Sendung.mp4": 30 * 60})
        self.v.einstellen({"serien": {"@s1": {"an": True, "ganz": 0}, "@s2": {"an": True, "ganz": 0}}, "serien_min": 40})
        self.oeffnen()
        self.v.leihen(TOBI, weg="ganz")
        self.v.leihen("@s1/Maus", weg="ganz")
        self.folge(BAGGER, 24, 1500)
        with self.assertRaisesRegex(ValueError, "für Serien"):
            self.v.starten("@s1/Maus/Die Sendung.mp4")
        self.v.einstellen({"serien_min": 0})
        self.assertTrue(self.v.starten("@s1/Maus/Die Sendung.mp4")["ok"])

    def test_eigene_werte_und_zurueck_zur_vorgabe(self):
        self.v.einstellen({"serien": {"@s2": {"folge": 7}, TOBI: {"an": True}}})
        self.assertEqual(self.v.fuer_eltern()["serien"][TOBI]["werte"]["folge"], 7)
        self.v.einstellen({"serien": {TOBI: {"folge": 3}}})
        self.v.einstellen({"serien": {"@s2": {"folge": 9}}})
        self.assertEqual(self.v.fuer_eltern()["serien"][TOBI]["werte"]["folge"], 3)
        self.v.einstellen({"serien": {TOBI: {"wie_ordner": True}}})
        self.assertEqual((self.v.fuer_eltern()["serien"][TOBI]["werte"]["folge"], self.v.e()["serien"][TOBI]), (9, {"an": True}))

    def test_kauf_behaelt_seine_grenze(self):
        self.v.einstellen({"serien": {TOBI: {"an": True, "ganz": 5, "grenze": "minuten", "minuten": 20}}})
        self.oeffnen()
        self.v.leihen(TOBI, weg="ganz")
        self.v.einstellen({"serien": {TOBI: {"an": False}}})
        self.assertIn(TOBI, [t["pfad"] for t in self.v.uebersicht()["titel"]])
        self.assertIn("20 Minuten", self.v.einzeln(TOBI)["heute"]["text"])
        self.assertTrue(self.v.starten(BAGGER)["ok"])

    # ------------------------------------------------ 9.0.11: Zeitart je Serie, neu einlesen
    def test_gekauft_und_zaehlt_als_filmzeit(self):
        self.hub.einstellungen_aendern({"zeit": {"multimedia_min": {"schultag": 30, "frei": 30}}})
        self.v.einstellen({"serien": {"@s2": {"an": True, "folge": None, "ganz": 5, "grenze": "keine", "zeit": "multimedia"}}})
        self.oeffnen()
        self.v.leihen(TOBI, weg="ganz")
        d = self.v.einzeln(TOBI)
        self.assertEqual((d["heute"]["geht"], d["regel"]["zeit"]), (True, "multimedia"))
        self.assertIn("Zeit für Filme und Videos, heute noch 30 Minuten", d["heute"]["text"])
        self.assertTrue(self.v.starten(BAGGER)["ok"])
        jetzt = self.hub.uhr()
        self.assertEqual(self.v.app_im_takt(self.hub.app("archiv-video"), jetzt)["zeit"], "multimedia")
        self.hub.konto._tag(jetzt)["multimedia_s"] = 30 * 60
        self.assertTrue(self.v.abruf_erlaubt(BAGGER, jetzt)[0], "in den Minuten zum Beenden läuft das Bild weiter")
        self.v.beenden(BAGGER)
        self.assertEqual(self.v.app_im_takt(self.hub.app("archiv-video"), jetzt)["zeit"], "frei", "Stöbern kostet nichts")
        self.assertFalse(self.v.einzeln(TOBI)["heute"]["geht"])
        with self.assertRaisesRegex(ValueError, "Filme und Videos ist für heute aufgebraucht"):
            self.v.starten(BAGGER)
        self.v.einstellen({"serien": {"@s2": {"zeit": "frei"}}})
        self.assertTrue(self.v.starten(BAGGER)["ok"], "ohne Limit geht es weiter")

    def test_zeitart_bleibt_beim_kauf_und_wird_geprueft(self):
        self.v.einstellen({"serien": {TOBI: {"an": True, "ganz": 5, "grenze": "keine", "zeit": "internet"}}})
        self.oeffnen()
        self.v.leihen(TOBI, weg="ganz")
        self.v.einstellen({"serien": {TOBI: {"an": False, "zeit": "frei"}}})
        self.assertIn("Internet-Zeit", self.v.einzeln(TOBI)["heute"]["text"], "wie beim Kauf")
        with self.assertRaises(ValueError):
            self.v.einstellen({"serien": {TOBI: {"zeit": "gaming"}}})

    def test_neu_einlesen_findet_neue_serie_und_folge(self):
        self.v.einstellen({"serien": {"@s2": {"an": True}}})
        BAUM["YT"]["Tanzen lernen"] = {"001 - Hüpfen [dQw4w9WgXcQ].mp4": V}
        BAUM["YT"]["Checker Tobi"]["Neu.mp4"] = V
        self.v.scannen()
        self.assertNotIn("@s2/Tanzen lernen", self.v.titel(), "ohne Knopf erst nach Stunden")
        self.v.serien_einlesen()
        for _ in range(400):
            if not self.v._scan["laeuft"]:
                break
            time.sleep(.01)
        r = self.v.fuer_eltern()
        self.assertTrue(r["serien"]["@s2/Tanzen lernen"]["werte"]["an"], "übernimmt die Vorgabe")
        self.assertEqual(r["serien"][TOBI]["folgen"], 4)
        self.assertTrue(r["gelesen_am"])
        self.assertEqual(self.v._folge_name("@s2/Tanzen lernen/001 - Hüpfen [dQw4w9WgXcQ].mp4"), "Folge 1 – Hüpfen")

    def test_messen(self):
        self.v.laengen().clear()
        self.v._messung.update(fertig=False, ohne=set(), laeuft=False)
        self.addCleanup(setattr, videolaenge, "laenge", videolaenge.laenge)
        videolaenge.laenge = lambda lies, datei: None if datei == KURZ else 600
        self.v.messen()
        self.assertTrue(self.v._messung["fertig"])
        self.assertEqual((self.v.laenge(BAGGER), self.v.laenge(KURZ), self.v.folge_dauer(KURZ)), (600, None, 600))


class Umzug(unittest.TestCase):
    def test_film_scan_ohne_serien_unveraendert(self):
        liste = lambda p: {"": {"ordner": [], "titel": [{"name": "a.mp4", "pfad": "a.mp4"}]}}[p]                  # noqa: E731
        self.assertEqual([x["pfad"] for x in medienscan.filme_scannen(liste, ["a.mp4"])["eintraege"]], ["a.mp4"])


if __name__ == "__main__":
    unittest.main()
