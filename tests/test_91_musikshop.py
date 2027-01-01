"""9.1: Musik-Shop - nur Gratis-Musik und Gekauftes gehört dem Kind; bezahlt wird genau einmal; Rückgabe und Geschenk."""
import copy
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
import test_hoerbuch  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

from fernsehfranzi import musikshop  # noqa: E402

TAG = datetime(2026, 12, 29, 16, 0)
M = b"\x00" * 100
MUSIK = {"Kinderlieder": {"Alle meine Entchen.mp3": M, "Hänschen klein.mp3": M},
         "Bandname": {"Erstes Album [123] [2020]": {"01 Los.mp3": M, "02 Weiter.mp3": M}, "Zweites Album (2022)": {"CD 1": {"01 Eins.mp3": M}, "CD 2": {"01 Zwei.mp3": M}}},
         "Andere": {"Platte [E]": {"01 Laut.mp3": M}}}
EINS, ZWEI = "Bandname/Erstes Album [123] [2020]", "Bandname/Zweites Album (2022)"
KATALOG = [{"pfad": "Kinderlieder", "name": "Kinderlieder", "typ": "album", "gruppe": "", "kuenstler": ""},
           {"pfad": EINS, "name": EINS.split("/")[1], "typ": "album", "gruppe": "Bandname", "kuenstler": "Bandname"},
           {"pfad": ZWEI, "name": ZWEI.split("/")[1], "typ": "album", "gruppe": "Bandname", "kuenstler": "Bandname"},
           {"pfad": "Andere/Platte [E]", "name": "Platte [E]", "typ": "album", "gruppe": "Andere", "kuenstler": "Andere"}]


def einrichten(hub, link, diamanten=100, an=True):
    hub.einstellungen_aendern({"archiv": {"musik": {"ordner": link, "freigaben": {"Kinderlieder": {"gratis": True}, "Bandname": {}, "Andere": {}}}},
                               "musikshop": {"an": an}})
    hub.metadaten.daten["katalog"]["musik"] = {"eintraege": copy.deepcopy(KATALOG), "kategorien": [], "zeit": "2026-12-29T10:00:00"}
    if diamanten:
        hub.diamanten.geben(hub.uhr(), diamanten, "Test", "meintag", "test:1")


class Shop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for k, v in MUSIK.items():
            test_hoerbuch.BAUM[k] = v
        cls.att, cls.link = test_hoerbuch.starte_attrappe()

    @classmethod
    def tearDownClass(cls):
        cls.att.shutdown()
        for k in MUSIK:
            test_hoerbuch.BAUM.pop(k, None)

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-91m-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(TAG))
        einrichten(self.hub, self.link)
        self.shop = self.hub.musikshop

    def oben(self):
        return sorted(x["pfad"] for x in self.hub.hoerbuch_liste("archiv-musik")["ordner"])

    def test_aus_ist_alles_wie_vorher(self):
        self.shop.einstellen({"an": False})
        self.assertEqual(self.oben(), ["Andere", "Bandname", "Kinderlieder"])
        self.assertEqual(self.shop.uebersicht(), {"an": False})

    def test_nur_eigene_musik(self):
        self.assertEqual(self.oben(), ["Kinderlieder"])
        for verboten in (EINS + "/01 Los.mp3",):
            with self.assertRaises(ValueError):
                self.hub.hoerbuch_datei("archiv-musik", verboten)
            with self.assertRaises(ValueError):
                self.hub.favorit_setzen("archiv-musik", verboten, True)
        with self.assertRaises(ValueError):
            self.hub.hoerbuch_liste("archiv-musik", "Bandname")
        self.assertTrue(self.hub.hoerbuch_datei("archiv-musik", "Kinderlieder/Alle meine Entchen.mp3"))
        self.assertTrue(self.shop.probe(EINS + "/01 Los.mp3"), "Reinhören geht vor dem Kauf")

    def test_album_kaufen(self):
        a = self.shop.album(ZWEI)
        self.assertEqual((a["name"], a["kuenstler"], a["preis"], [t["name"] for t in a["titel"]]), ("Zweites Album", "Bandname", 30, ["01 Eins", "01 Zwei"]))
        self.shop.kaufen(ZWEI, 30, "anfrage-0001")
        self.shop.kaufen(ZWEI, 30, "anfrage-0001")                               # doppelt gedrückt: einmal bezahlt
        self.assertEqual(self.hub.diamanten.stand, 70)
        self.assertEqual(self.oben(), ["Bandname", "Kinderlieder"])
        self.assertEqual([x["pfad"] for x in self.hub.hoerbuch_liste("archiv-musik", "Bandname")["ordner"]], [ZWEI], "das andere Album bleibt im Shop")
        self.assertTrue(self.hub.hoerbuch_datei("archiv-musik", ZWEI + "/CD 2/01 Zwei.mp3"))
        with self.assertRaises(ValueError):
            self.shop.kaufen(ZWEI, 30, "anfrage-0002")

    def test_eigener_preis_je_ordner(self):
        """9.3.2: Der Preis eines Ordners gilt für seine Alben, leer gilt wieder der gemeinsame."""
        self.shop.eltern_aktion({"was": "preis", "pfad": "Bandname", "preis": 12})
        self.assertEqual([self.shop.album(p)["preis"] for p in (EINS, ZWEI, "Andere/Platte [E]")], [12, 12, 30])
        self.shop.einstellen({"album": 40})
        self.assertEqual([self.shop.album(p)["preis"] for p in (EINS, "Andere/Platte [E]")], [12, 40], "der gemeinsame Preis ändert den eigenen nicht")
        self.shop.kaufen(ZWEI, 12, "anfrage-0002")
        self.assertEqual(self.hub.diamanten.stand, 88)
        self.shop.eltern_aktion({"was": "preis", "pfad": "Bandname", "preis": None})
        self.assertEqual(self.shop.album(EINS)["preis"], 40)
        for falsch in ({"pfad": EINS, "preis": 5}, {"pfad": "../x", "preis": 5}, {"pfad": "Bandname", "preis": -1}, {"pfad": "Bandname", "preis": "5"}):
            with self.assertRaises(ValueError):
                self.shop.eltern_aktion(dict(falsch, was="preis"))

    def test_lied_kaufen_und_anrechnen(self):
        self.shop.kaufen(EINS + "/01 Los.mp3", 5)
        l = self.hub.hoerbuch_liste("archiv-musik", EINS)
        self.assertEqual([t["name"] for t in l["titel"]], ["01 Los.mp3"])
        self.assertEqual(self.shop.uebersicht()["lieder"], [EINS + "/01 Los.mp3"])
        self.assertEqual(self.shop.album(EINS)["preis"], 25)
        self.shop.kaufen(EINS, 25)
        self.assertEqual(self.shop.uebersicht()["lieder"], [], "steckt jetzt im Album")
        self.assertEqual(self.hub.diamanten.stand, 70)

    def test_zu_wenig_oder_falscher_preis(self):
        with self.assertRaises(ValueError):
            self.shop.kaufen(EINS, 10)
        self.shop.einstellen({"album": 500})
        with self.assertRaises(ValueError):
            self.shop.kaufen(EINS, 500)
        self.assertEqual((self.hub.diamanten.stand, self.hub.diamanten.verfuegbar, self.oben()), (100, 100, ["Kinderlieder"]))

    def test_uebersicht(self):
        u = self.shop.uebersicht()
        self.assertEqual(sorted(k["name"] for k in u["kuenstler"]), ["Andere", "Bandname"])
        self.assertEqual([x["pfad"] for x in u["meine"]], ["Kinderlieder"])
        self.assertNotIn("Andere/Platte [E]", [x["pfad"] for x in u["schaufenster"]], "Explizites steht nicht im Schaufenster")
        self.assertEqual(len(u["schaufenster"]), 1, "je Künstler höchstens ein Album")
        self.assertEqual(u["schaufenster"], self.shop.uebersicht()["schaufenster"], "bleibt die Woche über gleich")
        self.shop.wuenschen(EINS, True)
        self.assertEqual([x["pfad"] for x in self.shop.uebersicht()["wunsch"]], [EINS])

    def test_eltern_schenken_und_zurueck(self):
        self.shop.einstellen({"an": False})
        self.hub.favorit_setzen("archiv-musik", EINS + "/02 Weiter.mp3", True)
        self.assertEqual(self.shop.einstellen({"an": True})["lieblinge"], 1)
        self.assertEqual(self.hub.favoriten("archiv-musik"), [])
        self.shop.eltern_aktion({"was": "lieblinge"})
        self.assertEqual(self.hub.favoriten("archiv-musik"), [EINS + "/02 Weiter.mp3"], "Lieblingslieder bleiben")
        self.shop.kaufen(ZWEI, 30)
        self.shop.eltern_aktion({"was": "zurueck", "pfad": ZWEI})
        self.assertEqual(self.hub.diamanten.stand, 100)
        with self.assertRaises(ValueError):
            self.hub.hoerbuch_datei("archiv-musik", ZWEI + "/CD 1/01 Eins.mp3")

    def test_umzug_auf_dem_server(self):
        self.shop.kaufen(EINS, 30)
        kat = self.hub.metadaten.daten["katalog"]["musik"]
        kat["umzug"] = {EINS: "Andere/Erstes"}
        kat["eintraege"][1]["pfad"] = "Andere/Erstes"
        self.shop._stand = (None, None)
        self.assertTrue(self.shop.frei("Andere/Erstes/01 Los.mp3"))

    def test_stromausfall(self):
        self.hub.diamanten.reservieren(self.hub.uhr(), 30, "Album", musikshop.QUELLE, "musikshop:weg-00001")
        self.hub._diamanten_klaeren()
        self.assertEqual(self.hub.diamanten.verfuegbar, 100, "nicht geliefert: wieder frei")
        self.hub.diamanten.reservieren(self.hub.uhr(), 30, "Album", musikshop.QUELLE, "musikshop:da-000001")
        self.shop._dazu(EINS, "album", 30, "musikshop:da-000001")
        self.hub._diamanten_klaeren()
        self.assertEqual(self.hub.diamanten.stand, 70, "geliefert: abgebucht")

    def test_stromausfall_und_neustart(self):
        """Beim Start klärt der Hub offene Käufe, bevor das Archiv geladen ist - das darf das Profil nicht auf den Ersatz werfen."""
        for geliefert, rest in ((False, 100), (True, 70)):
            schluessel = "musikshop:neu-%d-0001" % geliefert
            self.hub.diamanten.reservieren(self.hub.uhr(), 30, "Album", musikshop.QUELLE, schluessel)
            if geliefert:
                self.shop._dazu(EINS, "album", 30, schluessel)
            neu = neuer_hub(self.ordner, Uhr(TAG))
            self.assertEqual((neu.diamanten.stand, neu.diamanten.reserviert), (rest, []))
            self.hub, self.shop = neu, neu.musikshop


    def test_am_fernseher(self):
        """Mit der Fernbedienung: Shop öffnen, Album wählen, kaufen. Zweimal OK allein kauft nichts."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("kein Playwright")
        sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
        from bildschirmfotos_v9 import Szene
        with sync_playwright() as p:
            b = p.chromium.launch()
            with Szene(b, None, TAG) as z:
                z.name()
                einrichten(z.hub, self.link)
                s = z.tv()
                fehler = []
                s.on("pageerror", lambda f: fehler.append(str(f)))
                s.evaluate("() => window.FernsehFranzi.zeige('archiv-musik')")
                s.click(".kachel[data-id=archiv-musik]")
                s.click('.mb-weg[data-id="shop"]')                 # 9.2: der gemeinsame Shop, gleich in der Abteilung Musik
                s.wait_for_selector('.sh-abteilung.an[data-id="abt-musik"]')
                s.locator(".shop .rg-karte, .b-wurzel .rg-karte").first.click()
                s.wait_for_selector("text=Ganzes Album kaufen")
                s.keyboard.press("Enter")
                s.wait_for_selector(".b-dialog")
                s.keyboard.press("Enter")                          # „Lieber nicht“ ist vorgewählt
                s.wait_for_selector(".b-dialog", state="detached")
                self.assertEqual(z.hub.diamanten.stand, 100)
                s.keyboard.press("Enter")
                s.wait_for_selector(".b-dialog")
                s.keyboard.press("ArrowLeft")
                if "nicht" in s.inner_text(".b-dialog .gewaehlt"):
                    s.keyboard.press("ArrowRight")
                s.keyboard.press("Enter")
                s.wait_for_selector("text=Anhören")
                self.assertEqual(z.hub.diamanten.stand, 70)
                self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
