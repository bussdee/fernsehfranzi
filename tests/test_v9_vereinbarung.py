"""v9 (P11): Vereinbarung - es gilt nur, was beide bestätigt haben, und niemand bestätigt etwas Ungesehenes."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import vereinbarung  # noqa: E402
from test_v3_server import neuer_hub  # noqa: E402
from test_v9_jugend import eltern_seite, hub_fuer, oeffne_tv, sync_playwright  # noqa: E402


class Ablauf(unittest.TestCase):
    def tun(self, seite, aktion, **mehr):
        v = self.h.vereinbarung_stand(seite)
        return self.h.vereinbarung_handeln(seite, dict({"aktion": aktion, "nr": v["nr"]}, **mehr))

    def setUp(self):
        self.h = hub_fuer(self)

    def test_gilt_erst_wenn_beide_zustimmen(self):
        v = self.tun("eltern", "vorschlagen", regeln=["Handy  aus um 21 Uhr", "", "Handy aus um 21 Uhr"])
        self.assertEqual((v["gilt"], v["offen"]["regeln"], v["offen"]["meiner"]), (None, ["Handy aus um 21 Uhr"], True))
        self.assertIn("Vereinbarung", self.h.postfaecher.von().eintraege[-1]["text"])
        with self.assertRaises(ValueError):
            self.tun("eltern", "zustimmen")
        self.assertIsNone(self.h.vereinbarung_stand("jugend")["gilt"])
        self.assertEqual(self.tun("jugend", "zustimmen")["gilt"]["regeln"], ["Handy aus um 21 Uhr"])

    def test_gegenvorschlag_aenderungen_und_verlauf(self):
        self.tun("eltern", "vorschlagen", regeln=["A", "B"])
        self.tun("jugend", "zustimmen")
        self.tun("jugend", "vorschlagen", regeln=["B", "C"])
        o = self.h.vereinbarung_stand("eltern")
        self.assertEqual((o["offen"]["neu"], o["offen"]["weg"], o["offen"]["meiner"], o["gilt"]["regeln"]), (["C"], ["A"], False, ["A", "B"]))
        self.tun("eltern", "ablehnen")
        self.assertEqual(self.h.vereinbarung_stand("jugend")["gilt"]["regeln"], ["A", "B"])
        self.tun("jugend", "vorschlagen", regeln=["C"])
        v = self.tun("eltern", "zustimmen")
        self.assertEqual((v["gilt"]["regeln"], [f["regeln"] for f in v["verlauf"]]), (["C"], [["A", "B"]]))
        self.tun("eltern", "vorschlagen", regeln=[])
        self.assertIsNone(self.tun("jugend", "zustimmen")["gilt"])

    def test_ungesehenes_laesst_sich_nicht_bestaetigen(self):
        alt = self.tun("eltern", "vorschlagen", regeln=["A"])["nr"]
        self.tun("eltern", "vorschlagen", regeln=["Z"])
        for nr in (alt, None, True, "2"):
            with self.assertRaises(ValueError):
                self.h.vereinbarung_handeln("jugend", {"aktion": "zustimmen", "nr": nr})
        self.assertIsNone(self.h.vereinbarung_stand("jugend")["gilt"])

    def test_grenzen_und_kaputte_daten(self):
        for regeln in (["x" * 121], ["r%d" % i for i in range(13)], "Text", [1], [], None):
            with self.assertRaises(ValueError):
                self.tun("jugend", "vorschlagen", regeln=regeln)
        for kaputt in ("x", {"nr": "a", "gilt": 3, "offen": {"von": "fremd", "zeit": "", "regeln": []}, "verlauf": [1, {}]}):
            v = vereinbarung.lesen(kaputt)
            self.assertEqual((v["nr"], v["gilt"], v["offen"], v["verlauf"]), (0, None, None, []))

    def test_neustart_profilwechsel_und_stufe(self):
        self.tun("eltern", "vorschlagen", regeln=["A"])
        self.tun("jugend", "zustimmen")
        self.h = neuer_hub(self.ordner, self.uhr)
        self.assertEqual(self.h.vereinbarung_stand("jugend")["gilt"]["regeln"], ["A"])
        p2 = self.h.profile.anlegen({"name": "Jonas", "stufe": "jugend"})["id"]
        self.h.profile.wechseln(p2, eltern=True)
        self.assertIsNone(self.h.vereinbarung_stand("jugend")["gilt"])
        self.h.profile.wechseln("p1", eltern=True)
        self.h.profile.aendern({"id": "p1", "stufe": "kind"})
        self.assertIsNone(self.h.vereinbarung_stand("eltern"))
        with self.assertRaises(ValueError):
            self.h.vereinbarung_handeln("eltern", {"aktion": "vorschlagen", "nr": 2, "regeln": ["B"]})


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(unittest.TestCase):
    def test_eltern_schlagen_vor_jugend_stimmt_zu_und_aendert(self):
        h = hub_fuer(self)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = eltern_seite(self, b, h, "regeln/zeit")
        s.click("text=Regeln vorschlagen")
        s.locator("[aria-label='Regel 1']").fill("Handy aus um 21 Uhr")
        s.click("text=Vorschlag schicken")
        s.wait_for_selector("text=Euer Vorschlag wartet auf euer Kind")
        self.assertEqual(self.fehler, [])
        tv = oeffne_tv(self, b, h)
        tv.evaluate("() => { location.hash = '#spiel-konto'; }")
        tv.wait_for_selector(".kt-karte")
        for _ in range(2):
            tv.keyboard.press("ArrowLeft")
        tv.wait_for_selector("text=Vorschlag deiner Eltern")
        tv.keyboard.press("ArrowDown")
        self.assertEqual(tv.inner_text(".vb .gewaehlt"), "Zustimmen")
        tv.keyboard.press("Enter")
        tv.wait_for_selector("text=Gilt seit")
        self.assertEqual(h.vereinbarung_stand("jugend")["gilt"]["regeln"], ["Handy aus um 21 Uhr"])
        tv.keyboard.press("Enter")                                # Änderung vorschlagen
        tv.wait_for_selector("text=Dein Vorschlag")
        tv.keyboard.press("ArrowDown")
        self.assertEqual(tv.inner_text(".vb .gewaehlt"), "+ Regel schreiben")
        tv.keyboard.press("Enter")
        tv.wait_for_selector(".vb-schreiben")
        tv.keyboard.type("Samstag 2 Stunden mehr")
        self.assertEqual(tv.inner_text(".vb-feld"), "Samstag 2 Stunden mehr")
        tv.keyboard.press("Enter")
        tv.wait_for_selector(".vb-ziel.neu")
        while tv.inner_text(".vb .gewaehlt") != "Vorschlag schicken":
            tv.keyboard.press("ArrowDown")
        tv.keyboard.press("Enter")
        tv.wait_for_selector("text=Dein Vorschlag wartet auf deine Eltern")
        self.assertEqual(h.vereinbarung_stand("eltern")["offen"]["neu"], ["Samstag 2 Stunden mehr"])
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
