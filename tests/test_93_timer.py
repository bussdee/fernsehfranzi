"""9.3: Timer für zwischendurch - stellen (Leiste, Stimme), zählen, klingeln über allem, auch im Retro-Spiel."""
import os
import sys
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_92_spiele as basis  # noqa: E402

from fernsehfranzi import hoeren, kurzzeit  # noqa: E402


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)
        self.k = self.hub.kurzzeit

    def test_stellen_verlaengern_stoppen_neustart(self):
        a = self.k.aendern({"aktion": "start", "wofuer": "pizza", "minuten": 12})["liste"]
        self.assertEqual((a[0]["name"], a[0]["symbol"], a[0]["dauer_s"]), ("Pizza", "🍕", 720))
        self.k.aendern({"aktion": "start", "wofuer": "quatsch", "minuten": 5})
        self.assertEqual([t["name"] for t in self.k.stand()["liste"]], ["Timer", "Pizza"], "der nächste zuerst")
        self.k.aendern({"aktion": "start", "minuten": 180})
        with self.assertRaises(ValueError):
            self.k.aendern({"aktion": "start", "minuten": 1})
        for m in (0, 181, "5", True, None, 2.5):
            with self.assertRaises(ValueError, msg=repr(m)):
                self.k.aendern({"aktion": "start", "minuten": m})
        nr = a[0]["nr"]
        vorher = next(t["ende"] for t in self.k.liste if t["nr"] == nr)
        self.k.aendern({"aktion": "plus", "nr": nr, "minuten": 5})
        self.assertEqual(next(t["ende"] for t in self.k.liste if t["nr"] == nr) - vorher, 300000)
        self.assertEqual(kurzzeit.Kurzzeit(self.hub).stand(), self.k.stand(), "ein Neustart verliert nichts")
        self.assertEqual(len(self.hub.status()["timer"]), 3)
        self.k.aendern({"aktion": "stopp", "nr": nr})
        self.k.aendern({"aktion": "stopp", "nr": 99})
        self.assertEqual(len(self.k.liste), 2)

    def test_stimme(self):
        self.assertEqual(kurzzeit.deuten("timer zehn minuten"), {"art": "start", "wofuer": "timer", "minuten": 10})
        self.assertEqual(kurzzeit.deuten("stell den timer auf zwölf minuten")["minuten"], 12)
        self.assertIsNone(kurzzeit.deuten("timer"))
        for s in kurzzeit.saetze():
            self.assertIsNotNone(kurzzeit.deuten(s), s)
        a = self.hub._sprache_deuten("pizza zwölf minuten", "befehl", [], False)
        self.assertEqual(a, {"aktion": "sagen", "text": "Alles klar! Ich passe auf. Pizza klingelt in 12 Minuten."})
        self.assertEqual(self.k.sprechen({"art": "wie_lange"}), "Pizza: noch 12 Minuten.")
        self.assertEqual(self.k.sprechen({"art": "aus"}), "Der Timer für Pizza ist aus.")
        self.assertEqual(self.k.sprechen({"art": "aus"}), "Gerade läuft kein Timer.")
        kacheln = self.hub.kacheln()
        g = hoeren.grammatik("befehl", kacheln, kurzzeit.saetze())
        self.assertIn("timer zehn minuten", g)
        self.assertLessEqual(len(g), hoeren.SAETZE_MAX)

    def test_klingelt_im_retro_spiel_und_raeumt_auf(self):
        gerufen = []
        self.hub.system.gong = lambda *a: gerufen.append("gong")
        self.hub.system.retroarch = gerufen.append
        self.k.aendern({"aktion": "start", "wofuer": "pizza", "minuten": 1})
        self.k.takt(True)
        self.assertEqual(gerufen, [])
        self.hub.uhr.jetzt += timedelta(seconds=61)
        self.k.takt(False)
        self.assertEqual(gerufen, [], "auf den eigenen Seiten klingelt der Fernseher selbst")
        for _ in range(10):
            self.k.takt(True)
        self.assertEqual(gerufen, ["gong", "SHOW_MSG Timer: Pizza ist fertig!"] * 6)
        self.hub.uhr.jetzt += timedelta(minutes=11)
        self.k.takt(False)
        self.assertEqual(self.k.liste, [])


@unittest.skipUnless(basis.sync_playwright, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten"))

    def test_leiste_band_und_karte(self):
        import datetime as dt
        s = self.seite
        self.hub.uhr = lambda: dt.datetime.now()                     # Server und Browser zählen dieselbe Zeit
        self.tasten("F9")
        s.wait_for_selector(".mz-timer.neu")
        self.foto("timer-leiste")
        for _ in range(8):
            if "neu" in (s.locator(".dran").get_attribute("class") or ""):
                break
            self.tasten("ArrowUp")
        self.tasten("Enter")
        s.wait_for_selector(".mz-timer.wofuer.dran")
        self.tasten("ArrowRight", "Enter")
        s.wait_for_selector(".mz-timer.minuten.dran .gewaehlt:has-text('10')")
        self.foto("timer-stellen")
        self.tasten("Enter")
        s.wait_for_selector(".mz-timer.laeuft:has-text('Pizza')")
        self.foto("timer-laeuft")
        self.tasten("Escape")
        s.wait_for_selector("#timer-band:has-text('9:5')")
        self.foto("timer-start")
        t = self.hub.kurzzeit.liste[0]
        self.oeffne("spiel-wecker", ".overlay")          # geht auch in der Schulzeit
        t["ende"] = self.hub.kurzzeit._jetzt() + 1500
        s.wait_for_selector("#timer-karte")
        s.wait_for_timeout(600)
        self.foto("timer-klingelt")
        self.tasten("ArrowRight", "Enter")
        s.wait_for_selector("#timer-karte", state="detached")
        s.wait_for_timeout(300)
        self.assertGreater(self.hub.kurzzeit.liste[0]["ende"] - self.hub.kurzzeit._jetzt(), 290000)
        self.assertTrue(s.locator(".overlay").count(), "das Spiel bleibt offen")
        self.hub.kurzzeit.liste[0]["ende"] = self.hub.kurzzeit._jetzt()
        s.wait_for_selector("#timer-karte")
        self.tasten("Enter")
        s.wait_for_selector("#timer-karte", state="detached")
        s.wait_for_timeout(2500)
        self.assertEqual((self.hub.kurzzeit.liste, s.locator("#timer-karte").count(), s.locator("#timer-band").is_visible()), ([], 0, False))


if __name__ == "__main__":
    unittest.main()
