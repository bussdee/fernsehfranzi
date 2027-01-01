"""9.1.1: Hörbuch-Shop - gratis oder gekauft, „Gute Nacht“ spielt nur Eigenes; Auswahl der Eltern; Gute Nacht in der Musik-Kachel."""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
import test_hoerbuch  # noqa: E402
from test_91_musikshop import MUSIK, TAG, einrichten  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

from fernsehfranzi import medienscan, musikshop  # noqa: E402

GN, FOLGE = "gute-nacht", "Mondbande/001-Nachtwache [58] [2009]"
KLEIN, GROSS = b"\0" * 100, b"\0" * 5000
BUECHER = {"Mondbande": {"001-Nachtwache [58] [2009]": {"01 Eins.mp3": KLEIN, "02 Zwei.mp3": KLEIN}, "002-Sternenjagd": {"01 Eins.mp3": KLEIN}},
           "Pudding": {"Pudding - %d Schatz.mp3" % i: GROSS for i in range(1, 5)}, "Wald": {"01 Eins.mp3": KLEIN, "02 Zwei.mp3": KLEIN, "03 Drei.mp3": KLEIN}}


class Basis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_hoerbuch.BAUM.update(MUSIK, _B=BUECHER)
        cls.att, cls.link = test_hoerbuch.starte_attrappe()
        cls.grenze, medienscan.FOLGE_AB_BYTES = medienscan.FOLGE_AB_BYTES, 1000

    @classmethod
    def tearDownClass(cls):
        cls.att.shutdown()
        medienscan.FOLGE_AB_BYTES = cls.grenze
        for k in list(MUSIK) + ["_B"]:
            test_hoerbuch.BAUM.pop(k, None)

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-911-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(TAG))
        einrichten(self.hub, self.link)
        apps = self.hub.eltern_daten()["apps"]
        for x in apps:
            if x["id"] == GN:
                x.update(start=self.link + "/_B", aktiv=True)
        self.hub.katalog_aendern(apps)
        self.hub.medienarchiv.hoerbuecher_scannen(warten=True)
        self.shop = self.hub.hoerbuchshop

    def an(self):
        self.shop.eltern_aktion({"was": "stufe", "pfade": ["Wald"], "stufe": "gratis"})
        self.shop.einstellen({"hoerbuch_an": True})

    def oben(self):
        return sorted(x["pfad"] for x in self.hub.hoerbuch_liste(GN)["ordner"])


class Shop(Basis):
    def test_einlesen(self):
        alben = {x["pfad"]: x for x in self.hub.metadaten.daten["katalog"]["hoerbuch"]["eintraege"]}
        self.assertEqual(len(alben), 7)                       # 2 Folgen-Ordner, 4 Folgen als Datei, 1 Buch mit Kapiteln
        self.assertTrue(alben["Pudding/Pudding - 1 Schatz.mp3"]["datei"])
        self.assertNotIn("datei", alben["Wald"])

    def test_ab_werk_ist_alles_frei(self):
        self.assertFalse(self.shop.an())
        self.assertEqual(self.oben(), ["Mondbande", "Pudding", "Wald"])

    def test_ohne_einlesen_bleibt_alles_frei(self):
        self.hub.metadaten.daten["katalog"].pop("hoerbuch")
        self.shop.einstellen({"hoerbuch_an": True})
        self.assertFalse(self.shop.an())
        self.assertEqual(self.oben(), ["Mondbande", "Pudding", "Wald"])

    def test_nur_eigene(self):
        self.an()
        self.assertEqual(self.oben(), ["Wald"])
        with self.assertRaisesRegex(ValueError, "Hörbuch-Shop"):
            self.hub.hoerbuch_datei(GN, FOLGE + "/01 Eins.mp3")
        self.assertTrue(self.hub.hoerbuch_datei(GN, "Wald/01 Eins.mp3"))
        self.assertTrue(self.shop.probe(FOLGE + "/01 Eins.mp3"))
        self.assertEqual(self.hub.hoerbuch_liste("archiv-musik")["ordner"][0]["pfad"], "Kinderlieder", "Die Musik ist davon unberührt")

    def test_kaufen(self):
        self.an()
        u = self.shop.uebersicht()
        self.assertEqual((u["preis_album"], u["preis_lied"]), (15, None))
        a = self.shop.album(FOLGE)
        self.assertEqual((a["name"], a["kuenstler"], a["preis"], len(a["titel"])), ("001-Nachtwache", "Mondbande", 15, 2))
        for _ in range(2):                                    # derselbe Druck zweimal: nur einmal bezahlt
            self.shop.kaufen(FOLGE, 15, "anfrage-0001")
        self.assertEqual(self.hub.diamanten.stand, 85)
        self.assertEqual(self.oben(), ["Mondbande", "Wald"])
        self.assertEqual([x["pfad"] for x in self.hub.hoerbuch_liste(GN, "Mondbande")["ordner"]], [FOLGE])
        with self.assertRaises(ValueError):
            self.shop.kaufen(FOLGE + "/01 Eins.mp3", 5)       # einzelne Kapitel gibt es nicht
        self.shop.kaufen("Pudding/Pudding - 1 Schatz.mp3", 15)
        self.assertEqual([x["name"] for x in self.hub.hoerbuch_liste(GN, "Pudding")["titel"]], ["Pudding - 1 Schatz.mp3"])

    def test_eigener_preis_je_reihe(self):
        """9.3.2"""
        self.an()
        reihe = FOLGE.split("/")[0]
        self.shop.eltern_aktion({"was": "preis", "pfad": reihe, "preis": 9})
        self.assertEqual(self.shop.album(FOLGE)["preis"], 9)
        self.assertEqual(self.hub.musikshop.e()["preise"], {}, "Musik und Hörbücher haben getrennte Preise")
        with self.assertRaises(ValueError):
            self.shop.kaufen(FOLGE, 15, "anfrage-0003")
        self.shop.kaufen(FOLGE, 9, "anfrage-0003")
        self.assertEqual(self.hub.diamanten.stand, 91)

    def test_aus_gilt_auch_ohne_shop(self):
        self.shop.eltern_aktion({"was": "stufe", "pfade": ["Pudding"], "stufe": "aus"})
        self.assertEqual(self.oben(), ["Mondbande", "Wald"])
        with self.assertRaisesRegex(ValueError, "nicht freigegeben"):
            self.hub.hoerbuch_datei(GN, "Pudding/Pudding - 1 Schatz.mp3")

    def test_gehoertes_schenken(self):
        self.hub.hoerbuch_stand(GN, FOLGE, FOLGE + "/01 Eins.mp3", 9)
        self.an()
        self.assertIsNone(self.hub.hoerbuch_liste(GN)["stand"], "Was noch im Shop steht, wird nicht als „Weiter“ angeboten")
        self.assertEqual(self.shop.fuer_eltern()["lieblinge"], 1)
        self.shop.eltern_aktion({"was": "lieblinge"})
        self.assertEqual((self.oben(), self.hub.diamanten.stand), (["Mondbande", "Wald"], 100))
        self.assertEqual(self.hub.hoerbuch_liste(GN)["stand"]["titel"], FOLGE + "/01 Eins.mp3")

    def test_leer_wird_gemeldet(self):
        self.shop.einstellen({"hoerbuch_an": True})
        self.assertTrue(self.shop.fuer_eltern()["leer"])

    def test_auswahl(self):
        d = self.shop.ordner_liste()
        self.assertEqual({x["pfad"]: (x["stufe"], x["alben"]) for x in d["ordner"]}, {"Mondbande": ("shop", 2), "Pudding": ("shop", 4), "Wald": ("shop", 1)})
        m = self.hub.musikshop
        m.eltern_aktion({"was": "stufe", "pfade": ["Bandname"], "stufe": "gratis"})
        m.eltern_aktion({"was": "stufe", "pfade": ["Andere"], "stufe": "aus"})
        self.assertEqual({x["pfad"]: x["stufe"] for x in m.ordner_liste()["ordner"] if x["pfad"] in MUSIK}, {"Kinderlieder": "gratis", "Bandname": "gratis", "Andere": "aus"})
        for falsch in ({"pfade": ["Bandname/x"], "stufe": "aus"}, {"pfade": ["../x"], "stufe": "aus"}, {"pfade": [], "stufe": "aus"}, {"pfade": ["Bandname"], "stufe": "weg"}):
            with self.assertRaises(ValueError):
                m.eltern_aktion(dict(falsch, was="stufe"))

    def test_einstellungen_pruefen(self):
        for falsch in ({"hoerbuch": -1}, {"hoerbuch_an": 1}, {"hoerbuecher": {"a/b": "gratis"}}, {"hoerbuecher": {"a": "x"}}):
            with self.assertRaises(ValueError):
                musikshop.pruefe(falsch)

    def test_kachel_steckt_in_der_musik(self):
        kachel = lambda: {k["id"]: k for k in self.hub.kacheln()}[GN]  # noqa: E731
        self.assertTrue(kachel().get("in_musik"))
        apps = self.hub.eltern_daten()["apps"]
        for x in apps:
            if x["id"] == "archiv-musik":
                x["aktiv"] = False
        self.hub.katalog_aendern(apps)
        e = self.hub.einstellungen["archiv"]
        e["musik"]["ordner"] = ""
        self.hub.einstellungen_aendern({"archiv": e})
        self.assertFalse(kachel().get("in_musik"), "Ohne Musik steht Gute Nacht allein da")


if __name__ == "__main__":
    unittest.main()
