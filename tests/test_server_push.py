"""Server-Push: der Fernseher bekommt den Status als Ereignis-Strom statt ihn alle 2 s abzufragen.

Historie: entstanden mit 8.0.147. Geprüft: erster Status sofort, Änderung (POST) kommt ohne Warten auf den Takt, gleicher
Status wird nicht doppelt geschickt, Lebenszeichen in Ruhepausen, der Server schließt nach der Höchstdauer selbst.
"""
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402


class Strom:
    """Liest einen text/event-stream zeilenweise: Ereignisse (data) und Lebenszeichen (: still)."""

    def __init__(self, port, pfad="/api/status/strom"):
        self.conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        self.conn.request("GET", pfad)
        self.sock = self.conn.sock                     # bei „Connection: close“ gibt http.client den Socket an die Antwort ab
        self.antwort = self.conn.getresponse()

    def naechstes(self, frist=5.0):
        self.sock.settimeout(frist)
        while True:
            zeile = self.antwort.fp.readline()
            if not zeile:
                return ("ende", None)
            zeile = zeile.decode("utf-8").rstrip("\n")
            if zeile.startswith("data: "):
                return ("daten", json.loads(zeile[6:]))
            if zeile.startswith(": "):
                return ("still", None)

    def zu(self):
        self.antwort.close()
        self.conn.close()


class ServerPush(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-push-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"),
                                      ("127.0.0.1", 0))
        self.handler = self.server.RequestHandlerClass
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def post(self, pfad, daten):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("POST", pfad, json.dumps(daten), {"Content-Type": "application/json", "X-FF-Token": self.hub.token})
        r = c.getresponse()
        r.read()
        c.close()
        return r.status

    def test_aenderung_kommt_sofort(self):
        self.handler.STROM_TAKT_S = 30.0               # ohne Anstoß käme 30 s nichts
        s = Strom(self.port)
        self.addCleanup(s.zu)
        self.assertEqual(s.antwort.getheader("Content-Type"), "text/event-stream; charset=utf-8")
        art, erster = s.naechstes()
        self.assertEqual(art, "daten")
        self.assertIn("ton_nummer", erster)
        start = time.monotonic()
        self.assertEqual(self.post("/api/audio", {"ziel": "klinke"}), 200)
        art, neu = s.naechstes(frist=3)
        self.assertEqual(art, "daten")
        self.assertLess(time.monotonic() - start, 2.0, "kommt vor dem Takt")
        self.assertEqual(neu["ton"], "klinke")
        self.assertEqual(neu["ton_nummer"], erster["ton_nummer"] + 1)

    def test_gleiches_nicht_doppelt_aber_lebenszeichen(self):
        self.handler.STROM_TAKT_S, self.handler.STROM_LEBEN_S = 0.1, 0.5
        s = Strom(self.port)
        self.addCleanup(s.zu)
        self.assertEqual(s.naechstes()[0], "daten")
        arten = [s.naechstes(frist=3)[0] for _ in range(2)]
        self.assertEqual(arten, ["still", "still"], "nichts geändert: nur Lebenszeichen, kein erneuter Status")
        self.hub.angestossen()                          # Anstoß ohne Änderung schickt ebenfalls nichts Neues
        self.assertEqual(s.naechstes(frist=3)[0], "still")

    def test_server_schliesst_nach_hoechstdauer(self):
        self.handler.STROM_TAKT_S, self.handler.STROM_MAX_S = 0.1, 0.5
        s = Strom(self.port)
        self.addCleanup(s.zu)
        self.assertEqual(s.naechstes()[0], "daten")
        art = s.naechstes(frist=3)[0]
        while art == "still":
            art = s.naechstes(frist=3)[0]
        self.assertEqual(art, "ende")

    def test_abgerissene_verbindung_beendet_den_faden(self):
        self.handler.STROM_TAKT_S, self.handler.STROM_LEBEN_S = 0.05, 0.1
        vorher = threading.active_count()
        s = Strom(self.port)
        self.assertEqual(s.naechstes()[0], "daten")
        s.sock.shutdown(socket.SHUT_RDWR)
        s.antwort.close()
        s.zu()
        frist = time.monotonic() + 5
        while threading.active_count() > vorher and time.monotonic() < frist:
            time.sleep(0.05)
        self.assertLessEqual(threading.active_count(), vorher, "Strom-Faden endet, wenn der Fernseher weg ist")

    def test_warte_auf_aenderung(self):
        nr = self.hub.aenderung_nr()
        start = time.monotonic()
        self.assertEqual(self.hub.warte_auf_aenderung(nr, 0.2), nr)
        self.assertGreaterEqual(time.monotonic() - start, 0.15)
        threading.Timer(0.1, self.hub.angestossen).start()
        self.assertEqual(self.hub.warte_auf_aenderung(nr, 5), nr + 1)

    def test_fernseher_nutzt_den_strom(self):
        with open(os.path.join(REPO, "web", "js", "start.js"), encoding="utf-8") as f:
            s = f.read()
        self.assertIn('new EventSource("/api/status/strom")', s)
        self.assertIn("if (strom.offen && strom.letzter) statusVerarbeiten(strom.letzter);", s)


if __name__ == "__main__":
    unittest.main()
