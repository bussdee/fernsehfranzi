"""9.0.6: Am Fernseher bleibt in der Klassenkiste nur das Konto des Kindes angemeldet. Falsche Klassenkiste auf localhost."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "kiosk"), os.path.join(REPO, "tests")]

import kiosk  # noqa: E402
from test_karaoke import kiosk_attrappe  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class Kiste(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.server.anfragen.append(self.path)
        roh = json.dumps({"profile": self.server.profil}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)


class Waechter(unittest.TestCase):
    def setUp(self):
        self.kiste = ThreadingHTTPServer(("127.0.0.1", 0), Kiste)
        self.kiste.anfragen, self.kiste.profil = [], None
        threading.Thread(target=self.kiste.serve_forever, daemon=True).start()
        self.addCleanup(self.kiste.server_close)
        self.addCleanup(self.kiste.shutdown)
        ordner = tempfile.mkdtemp(prefix="ff-906kk-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.uhr = Uhr(MITTWOCH)
        self.hub = neuer_hub(ordner, self.uhr)
        self.adresse = "http://127.0.0.1:%d" % self.kiste.server_address[1]
        apps = self.hub.eltern_daten()["apps"]
        next(a for a in apps if a["id"] == "klassenkiste")["start"] = self.adresse + "/"
        self.hub.katalog_aendern(apps)
        self.eltern = []
        self.hub.telegram.melde_eltern = lambda art, text, *a, **k: self.eltern.append(text) or []
        self.hub.kk_waechter.sofort = True
        stopp = threading.Event()
        self.addCleanup(stopp.set)
        threading.Thread(target=kiosk_attrappe, args=(self.hub, stopp), daemon=True).start()

    def abgemeldet(self):
        return [a for a in self.hub.auftraege if a["art"] == "kk_abmelden"]

    def oeffnen(self):
        self.assertTrue(self.hub.starte("klassenkiste")[0])
        self.hub.kk_waechter.tick()

    def test_kind_bleibt_und_wird_nur_einmal_gefragt(self):
        self.kiste.profil = {"id": "k1", "role": "student", "name": "Mia"}
        self.oeffnen()
        for _ in range(3):
            self.uhr.weiter(30)
            self.hub.kk_waechter.tick()
        self.assertEqual(self.kiste.anfragen, ["/api/auth/me"])
        self.assertEqual((self.abgemeldet(), self.eltern, self.hub.aktuell), ([], [], "klassenkiste"))

    def test_erwachsene_fliegen_raus(self):
        for rolle, wort in (("parent", "Eltern-Konto"), ("teacher", "Lehrkraft"), ("leitung", "Erwachsene")):
            self.kiste.profil = {"id": "e1", "role": rolle, "name": "Mama"}
            self.eltern.clear()
            vorher = len(self.abgemeldet())
            self.oeffnen()
            self.assertEqual(len(self.abgemeldet()), vorher + 1, rolle)
            self.assertEqual(self.abgemeldet()[-1]["adresse"], self.adresse)
            self.assertEqual(self.hub.auftraege[-1]["art"], "startseite", "erst abmelden, dann nach Hause")
            self.assertNotEqual(self.hub.aktuell, "klassenkiste")
            self.assertIn(wort, self.eltern[0])
            self.uhr.weiter(30)

    def test_anmeldung_waehrend_die_seite_offen_ist(self):
        self.oeffnen()                                           # Anmeldeseite: niemand da
        self.assertEqual(self.abgemeldet(), [])
        self.kiste.profil = {"id": "e1", "role": "parent"}
        self.hub.kk_waechter.tick()
        self.assertEqual(self.abgemeldet(), [], "höchstens alle 20 Sekunden")
        self.uhr.weiter(21)
        self.hub.kk_waechter.tick()
        self.assertEqual(len(self.abgemeldet()), 1)

    def test_nur_solange_die_klassenkiste_offen_ist(self):
        self.kiste.profil = {"id": "e1", "role": "parent"}
        self.hub.kk_waechter.tick()
        self.assertEqual(self.kiste.anfragen, [])


class AmFernseher(unittest.TestCase):
    def test_kiosk_vergisst_nur_die_klassenkiste(self):
        gesendet = []

        class Pipe:
            def senden(self, methode, params=None, sitzung=None, warten=5.0):
                gesendet.append((methode, params, sitzung))
                return {"cookies": [{"name": "KKSESS", "value": "x", "domain": "klassenkiste.beispiel", "path": "/"},
                                    {"name": "PLEX", "value": "y", "domain": "plex.beispiel", "path": "/"}]} if methode == "Storage.getCookies" else {}
        k = kiosk.Kiosk.__new__(kiosk.Kiosk)
        k.pipe, k.sitzung = Pipe(), "s1"
        k.kk_abmelden("https://klassenkiste.beispiel")
        self.assertEqual([p["name"] for m, p, _ in gesendet if m == "Network.deleteCookies"], ["KKSESS"])
        self.assertEqual(gesendet[-1], ("Storage.clearDataForOrigin", {"origin": "https://klassenkiste.beispiel", "storageTypes": "all"}, "s1"))


if __name__ == "__main__":
    unittest.main()
