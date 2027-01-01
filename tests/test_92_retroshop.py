"""9.2: Spiele-Shop - nur Gratis-Spiele und Gekauftes gehört dem Kind, das RetroPie-Menü ist zu, bezahlt wird genau einmal."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_81_retro import ABEND, baue_retropie
from test_v3_server import Uhr, neuer_hub
from fernsehfranzi import kern, retro

STERN, RITTER, IGEL = "snes/Sternenflitzer (Europe).sfc", "snes/Pixel-Ritter (Germany).sfc", "nes/Turbo Igel.nes"


class Spieleshop(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="ff-92r-")
        self.addCleanup(shutil.rmtree, self.w, True)
        roms, listen, es = baue_retropie(os.path.join(self.w, "rp"))
        for ziel, name, wert in ((kern, "ROMS", roms), (kern, "GAMELISTS", [listen] if isinstance(listen, str) else listen), (retro, "ES_SYSTEME", [es] if isinstance(es, str) else es)):
            p = mock.patch.object(ziel, name, wert)
            p.start()
            self.addCleanup(p.stop)
        os.makedirs(os.path.join(self.w, "d"))
        self.hub = neuer_hub(os.path.join(self.w, "d"), Uhr(ABEND))
        self.shop = self.hub.retroshop
        self.hub.diamanten.geben(self.hub.uhr(), 100, "Test", "meintag", "test:1")

    def an(self, gratis=(STERN,)):
        self.shop.eltern_aktion({"was": "einstellen", "an": True, "preis": 40})
        if gratis:
            self.shop.eltern_aktion({"was": "stufe", "spiele": list(gratis), "stufe": "gratis"})

    def meine(self):
        return set(self.hub.retro_welt.sichtbar()["spiele"])

    def test_ab_werk_aus(self):
        self.assertEqual(self.shop.uebersicht(), {"an": False})
        self.assertIn(IGEL, self.meine())
        self.assertIsNone(self.hub.retro_welt.bereich()["shop"])

    def test_nur_eigenes_und_retropie_zu(self):
        self.an()
        self.assertEqual(self.meine(), {STERN})
        ok, grund = self.hub.starte("games")[:2]
        self.assertFalse(ok)
        self.assertIn("Shop", grund)
        ok, grund = self.hub.retro_welt.starten(*IGEL.split("/", 1))
        self.assertFalse(ok)
        self.assertIn("gehört dir noch nicht", grund)
        self.assertTrue(self.hub.retro_welt.starten(*STERN.split("/", 1))[0])
        self.assertTrue(self.hub.retro_welt.bild(IGEL), "Cover im Schaufenster")
        self.shop.eltern_aktion({"was": "einstellen", "an": False})
        self.assertIn(IGEL, self.meine())
        self.assertTrue(self.hub.starte("games")[0])

    def test_kaufen(self):
        self.an()
        with self.assertRaises(ValueError):
            self.shop.kaufen(IGEL, 30)
        x = self.shop.kaufen(IGEL, 40, "anfrage-1234")
        self.assertTrue(x["meins"])
        self.shop.kaufen(IGEL, 40, "anfrage-1234")                           # doppelt geschickt: einmal bezahlt
        self.assertEqual(self.hub.diamanten.verfuegbar, 60)
        with self.assertRaises(ValueError):
            self.shop.kaufen(IGEL, 40)
        self.assertEqual(self.meine(), {STERN, IGEL})
        self.shop.kaufen(RITTER, 40)
        with self.assertRaises(ValueError):
            self.shop.kaufen("gba/Zauberwald (Europe).gba", 40)              # 20 Diamanten reichen nicht
        self.assertEqual(self.hub.diamanten.verfuegbar, 20)
        self.shop.eltern_aktion({"was": "zurueck", "id": IGEL})
        self.assertEqual((self.hub.diamanten.verfuegbar, self.meine()), (60, {STERN, RITTER}))

    def test_eigene_preise(self):
        """9.3.2: je Spiel und je Konsole ein eigener Preis; leer = der gemeinsame"""
        self.an()
        zauber = "gba/Zauberwald (Europe).gba"
        self.shop.eltern_aktion({"was": "preis", "id": "nes", "preis": 25})
        self.shop.eltern_aktion({"was": "preis", "id": RITTER, "preis": 70})
        self.assertEqual([self.shop.spiel(i)["preis"] for i in (IGEL, RITTER, zauber)], [25, 70, 40])
        self.assertEqual({x["id"]: x["preis"] for x in self.shop.stoebern()["spiele"]}[RITTER], 70)
        self.assertEqual({k["id"]: k["preis"] for r in self.hub.laden.uebersicht()["regale"] if r["id"] == "spiele" for k in r["karten"]}[IGEL], 25)
        with self.assertRaises(ValueError):
            self.shop.kaufen(IGEL, 40)
        self.shop.kaufen(IGEL, 25)
        self.assertEqual(self.hub.diamanten.verfuegbar, 75)
        self.shop.eltern_aktion({"was": "einstellen", "preis": 50})
        self.assertEqual([self.shop.spiel(i)["preis"] for i in (RITTER, zauber)], [70, 50])
        self.assertEqual(self.shop.eltern_aktion({"was": "preis", "id": RITTER, "preis": None})["einstellungen"]["preise"], {"nes": 25})
        self.assertEqual(self.shop.spiel(RITTER)["preis"], 50)
        for falsch in ({"id": RITTER, "preis": -1}, {"id": RITTER, "preis": "5"}, {"id": "gibt/es.nicht", "preis": 5}, {"id": None, "preis": 5}):
            with self.assertRaises(ValueError):
                self.shop.eltern_aktion(dict(falsch, was="preis"))

    def test_wunsch_schenken_aus(self):
        self.an()
        self.shop.wuenschen(IGEL, True)
        self.assertEqual([x["id"] for x in self.shop.uebersicht()["wunsch"]], [IGEL])
        e = self.shop.eltern_aktion({"was": "schenken", "id": IGEL})
        self.assertEqual((e["wunsch"], e["gekauft"][0]["geschenk"]), ([], True))
        self.shop.eltern_aktion({"was": "stufe", "spiele": [IGEL, RITTER], "stufe": "aus"})
        self.assertEqual(self.meine(), {STERN})
        self.assertNotIn(RITTER, {x["id"] for x in self.shop.stoebern()["spiele"]})
        with self.assertRaises(ValueError):
            self.shop.kaufen(RITTER, 40)

    def test_konsole_war_aus(self):
        self.hub.retro_welt.eltern_speichern({"systeme_aus": ["nes"]})
        self.an(gratis=(IGEL,))
        e = self.hub.retro_welt.einst()
        self.assertEqual(e["systeme_aus"], [])
        self.assertEqual(e["spiele_aus"], ["nes/Burg der Raetsel (Germany).zip"])
        self.assertEqual(self.meine(), {IGEL})

    def test_umstieg_schenkt_gern_gespieltes(self):
        with mock.patch.object(self.hub.retro_welt.spielzeit, "schnappschuss", return_value={"spiele": {IGEL: {"s": 3000}, RITTER: {"s": 60}}}):
            self.an()
            self.assertEqual(self.shop.fuer_eltern()["gern"], ["Turbo-Igel"])
            self.shop.eltern_aktion({"was": "gern"})
        self.assertEqual(self.meine(), {STERN, IGEL})

    def test_alte_elternseite_laesst_den_shop_stehen(self):
        self.an()
        self.hub.retro_welt.eltern_speichern({"systeme_aus": [], "spiele_aus": [], "lieblinge": [], "rekorde": True, "franzi": True})
        self.assertTrue(self.shop.an())
        for falsch in ({"an": 1}, {"preis": -1}, {"gratis": ["../x"]}, {"x": 1}):
            with self.assertRaises(ValueError):
                retro.pruefe({"shop": falsch})


if __name__ == "__main__":
    unittest.main()
