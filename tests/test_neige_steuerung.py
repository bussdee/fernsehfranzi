"""Neige-Steuerung für Handyspiele: Handys schicken Lenkwerte (Neigen oder Finger), der Fernseher bekommt sie als Strom.

Historie: entstanden mit 8.0.148.
"""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import raum as raum_mod, web  # noqa: E402
from test_raum_web import anfrage  # noqa: E402
from test_server_push import Strom  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class Lenkspiel(raum_mod.Spiel):
    ID, NAME, STEUERUNG = "lenk", "Lenk-Test", "neigen"


class RaumLogik(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.r = raum_mod.Raum(monoton=lambda: self.t)
        self.sid = self.r.beitreten("Mia")[0]

    def test_werte_werden_begrenzt_und_geprueft(self):
        version = self.r.version
        self.r.neigen(self.sid, 2.5, "-0.25")
        self.assertEqual(self.r.neigungen(), {self.sid: [1.0, -0.25]})
        self.assertEqual(self.r.version, version, "Lenken ist kein neuer Spielstand")
        for kaputt in (None, "links", float("nan")):
            with self.assertRaises(ValueError):
                self.r.neigen(self.sid, kaputt, 0)

    def test_wer_weg_ist_lenkt_nicht(self):
        self.r.neigen(self.sid, 0.5, 0)
        self.t = raum_mod.WEG_S + 1
        self.assertEqual(self.r.neigungen(), {})

    def test_handy_bekommt_das_lenkfeld(self):
        self.r.spiel = Lenkspiel(self.r)
        self.assertEqual(self.r.zustand_fuer(self.sid)["steuerung"], "neigen")
        self.r.spiel = raum_mod.Spiel(self.r)
        self.assertNotIn("steuerung", self.r.zustand_fuer(self.sid))


class UeberHttp(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-neigen-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.einstellungen_aendern({"handyspiele": {"aktiv": True}})
        self.hub.raum_oeffnen()
        self.server = {}
        for name, handler in (("raum", web.RaumHandler), ("kiosk", web.KioskHandler)):
            s = web.baue_server(handler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
            self.server[name] = s
        self.raum_url = "http://127.0.0.1:%d" % self.server["raum"].server_address[1]
        status, d = anfrage(self.raum_url + "/api/raum/beitreten", {"schluessel": self.hub.raum.token, "name": "Papa"})
        self.assertEqual(status, 200)
        self.geheim = d["geheim"]
        self.sid = self.hub.raum.spieler_von(self.geheim)

    def test_handy_lenkt_fernseher_sieht_es_sofort(self):
        s = Strom(self.server["kiosk"].server_address[1], "/api/raum/neigung/strom")
        self.addCleanup(s.zu)
        art, erst = s.naechstes()
        self.assertEqual((art, erst), ("daten", {}))
        start = time.monotonic()
        status, _ = anfrage(self.raum_url + "/api/raum/neigung", {"x": 0.5, "y": -0.2}, {"X-FF-Spieler": self.geheim})
        self.assertEqual(status, 200)
        art, werte = s.naechstes(frist=3)
        self.assertEqual(art, "daten")
        self.assertEqual(werte, {self.sid: [0.5, -0.2]})
        self.assertLess(time.monotonic() - start, 1.0)

    def test_fremde_duerfen_nicht_lenken(self):
        status, d = anfrage(self.raum_url + "/api/raum/neigung", {"x": 1, "y": 0}, {"X-FF-Spieler": "falsch"})
        self.assertEqual(status, 400)
        self.assertEqual(self.hub.raum.neigungen(), {})

    def test_strom_endet_ohne_raum(self):
        self.hub.raum_schliessen()
        c = http.client.HTTPConnection("127.0.0.1", self.server["kiosk"].server_address[1], timeout=5)
        c.request("GET", "/api/raum/neigung/strom")
        r = c.getresponse()
        self.assertEqual(r.status, 200)
        self.assertNotIn(b"data:", r.read())
        c.close()

    def test_fernseher_und_handy_nutzen_es(self):
        with open(os.path.join(REPO, "web", "js", "mitspielen.js"), encoding="utf-8") as f:
            m = f.read()
        self.assertIn('anfrage("/api/raum/neigung"', m)
        self.assertIn("window.DeviceOrientationEvent", m)
        self.assertIn("K.requestPermission()", m)
        with open(os.path.join(REPO, "web", "js", "spiele", "neigung.js"), encoding="utf-8") as f:
            self.assertIn('new EventSource("/api/raum/neigung/strom")', f.read())


if __name__ == "__main__":
    unittest.main()
