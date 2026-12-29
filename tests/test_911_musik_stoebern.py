"""9.1.1: Musik-Shop zum Stöbern - Kategorien, Künstler, alle Alben. Und überall, auch in Franzis Musikbox, spielt nur, was dem Kind gehört."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_91_musikshop as alt
from test_91_musikshop import EINS, TAG, ZWEI, einrichten
from fernsehfranzi import metadaten, musikstile

APP = "archiv-musik"
MBID = "467f792f-7a09-4c76-b4d1-4bcc542d0b71"


class Stile(unittest.TestCase):
    def test_kategorie(self):
        for stile, k in ((["children's music", "pop"], "kinder"), (["pop", "soundtrack"], "film"), (["folk metal", "rock"], "metal"), (["hip hop", "german hip hop"], "hiphop"),
                         (["pop rock"], "rock"), (["dance-pop", "pop"], "pop"), (["eurodance", "pop"], "tanz"), (["neue deutsche welle"], "pop"), (["alternative hip hop"], "hiphop"),
                         (["trap metal"], "metal"), (["medieval rock"], "folk"), (["klezmer"], None), ([], None), (None, None)):
            self.assertEqual(musikstile.kategorie(stile), k, stile)

    def test_ohne_stil_zaehlt_der_kuenstler(self):
        d = musikstile.zuordnen([("a/1", "Band", ["heavy metal"]), ("a/2", "band", None), ("b/1", "Verschiedene", ["pop"]), ("b/2", "Verschiedene", []), ("Rolf Zuckowski - x", "", [])])
        self.assertEqual(d, {"a/1": "metal", "a/2": "metal", "b/1": "pop", "b/2": "rest", "Rolf Zuckowski - x": "kinder"})
        self.assertEqual(set(k.rstrip("2") for k, *_ in musikstile.KATEGORIEN) | {"rest"}, set(musikstile.NAMEN))
        self.assertEqual(set(musikstile.REIHENFOLGE), set(musikstile.NAMEN))


class Shop(alt.Shop):
    def test_kategorien_und_alben(self):
        s, md = self.hub.musikshop, self.hub.metadaten.daten
        self.assertEqual(s.uebersicht()["kategorien"], [], "noch nichts eingeordnet")
        md["musik"][EINS] = {"titel": "Erstes", "kuenstler": "Bandname", "stile": ["punk rock"]}
        md["musik"]["Andere/Platte [E]"] = {"titel": "Laut", "kuenstler": "Andere", "stile": ["hip hop"]}
        self.assertEqual([(k["id"], k["anzahl"]) for k in s.uebersicht()["kategorien"]], [("rock", 2), ("hiphop", 1)])
        d = s.stoebern("rock")
        self.assertEqual(([x["pfad"] for x in d["alben"]], d["anzahl"], d["buchstaben"]), ([EINS, ZWEI], 2, []))
        self.assertEqual({x["pfad"] for x in s.stoebern()["alben"]}, {EINS, ZWEI, "Andere/Platte [E]"}, "Gratis-Musik steht nicht im Shop")
        with self.assertRaises(ValueError):
            self.hub.hoerbuchshop.stoebern()

    def test_viele_alben_mit_buchstaben(self):
        s = self.hub.musikshop
        s.hub.metadaten.daten["katalog"]["musik"]["eintraege"] = [
            {"pfad": "Bandname/%s %02d" % (b, n), "name": "%s %02d" % (b, n), "typ": "album", "gruppe": "Bandname", "kuenstler": "Bandname"} for b in ("Über", "Alt", "7 Tage", "Zoo") for n in range(12)]
        d = s.stoebern()
        self.assertEqual((d["buchstaben"], d["buchstabe"], len(d["alben"]), d["anzahl"]), (["0-9", "A", "U", "Z"], "A", 13, 49))
        self.assertEqual([x["name"] for x in s.stoebern("", "U")["alben"]][:2], ["Über 00", "Über 01"])

    def test_nummerierter_ordner_ist_kein_kuenstler(self):
        x = {"pfad": "Bandname/04 - Laut (2011)/CD", "name": "CD", "kuenstler": "04 - Laut (2011)"}
        self.assertEqual(self.hub.musikshop._zeigen(x)["kuenstler"], "Bandname")

    def test_musikbox_spielt_nur_was_dem_kind_gehoert(self):
        """Franzis Musikbox und „Alles zufällig“ gehen alle Ordner durch: Gekauftes und Gratis-Musik ja, der Rest des Shops nie."""
        s = self.hub.musikshop
        def alles(pfad=""):
            d = self.hub.hoerbuch_liste(APP, pfad)
            return [t["pfad"] for t in d["titel"]] + [p for o in d["ordner"] for p in alles(o["pfad"])]
        gratis = {"Kinderlieder/Alle meine Entchen.mp3", "Kinderlieder/Hänschen klein.mp3"}
        self.assertEqual(set(alles()), gratis)
        s.kaufen(EINS + "/01 Los.mp3", s.preis("", "lied"))
        self.assertEqual(set(alles()), gratis | {EINS + "/01 Los.mp3"})
        for p in (EINS + "/02 Weiter.mp3", ZWEI + "/CD 1/01 Eins.mp3", "Andere/Platte [E]/01 Laut.mp3"):
            with self.assertRaises(ValueError):
                self.hub.hoerbuch_datei(APP, p)
        self.assertTrue(self.hub.hoerbuch_datei(APP, EINS + "/01 Los.mp3"))

    def test_verzeichnis_merkt_aenderungen(self):
        s = self.hub.musikshop
        self.assertIn(EINS, s.alben())
        s.eltern_aktion({"was": "stufe", "pfade": ["Bandname"], "stufe": "aus"})
        self.assertNotIn(EINS, s.alben())

    def test_stile_nachholen(self):
        md = self.hub.metadaten
        md.daten["musik"][EINS] = {"titel": "Erstes", "kuenstler": "B", "mbid": MBID, "cover": "m-1.jpg"}
        fragen = []
        def mb(pfad, **w):
            fragen.append((pfad, w["inc"]))
            return {"genres": [{"name": "punk", "count": 1}], "release-group": {"secondary-types": ["Soundtrack"], "genres": [{"name": "pop", "count": 1}, {"name": "rock", "count": 5}]},
                    "artist-credit": [{"artist": {"genres": [{"name": "children's music", "count": 2}, {"name": "jazz", "count": 9}]}}]}
        md._mb = mb
        self.assertTrue(self.hub.medienarchiv.musik_stile_ergaenzen())
        for t in __import__("threading").enumerate():
            if t.name == "musikstile":
                t.join(5)
        self.assertEqual((md.daten["musik"][EINS]["stile"], md.daten["musik"][EINS]["cover"]), (["soundtrack", "rock", "pop", "punk", "children's music"], "m-1.jpg"))
        self.assertEqual(len(fragen), 1)
        self.assertFalse(md.stile_offen(EINS))


for _n in [n for n in dir(alt.Shop) if n.startswith("test_")]:               # die alten Tests laufen in ihrer eigenen Datei
    setattr(Shop, _n, None)
del alt


if __name__ == "__main__":
    unittest.main()
