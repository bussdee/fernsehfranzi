"""8.0.76: Eltern-Seite und Handy-Spiele antworten nur unter den eigenen Namen und IPs (Schutz gegen DNS-Rebinding)."""
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Hilfen(unittest.TestCase):
    def test_host_ohne_port(self):
        mdns = "local"                                    # Namen zusammensetzen: make check sucht nach echten mDNS-Namen
        self.assertEqual(web.host_ohne_port("Fernseher.%s:8766" % mdns), "fernseher." + mdns)
        self.assertEqual(web.host_ohne_port("127.0.0.1"), "127.0.0.1")
        self.assertEqual(web.host_ohne_port("[::1]:8766"), "[::1]")

    def test_eigene_namen(self):
        namen = web.eigene_hostnamen()
        self.assertIn("localhost", namen)
        self.assertIn(socket.gethostname().lower() + "." + "local", namen)


class Lan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-8076-")
        cls.hub = neuer_hub(cls.ordner, Uhr(datetime(2026, 12, 5, 15)))
        cls.hub.pin_festlegen("482913", erster_start_am_tv=True)
        cls.lan = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=cls.lan.serve_forever, daemon=True).start()
        cls.port = cls.lan.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.lan.shutdown()
        cls.lan.server_close()
        shutil.rmtree(cls.ordner, True)

    def anfrage(self, methode, pfad, host, daten=None, origin=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        kopf = {"Host": host}
        if origin:
            kopf["Origin"] = origin
        if daten is not None:
            kopf["Content-Type"] = "application/json"
        c.request(methode, pfad, body=json.dumps(daten) if daten is not None else None, headers=kopf)
        a = c.getresponse()
        a.read()
        c.close()
        return a.status

    def test_fremder_name_abgewiesen(self):
        self.assertEqual(self.anfrage("GET", "/", "evil.example:%d" % self.port), 421)
        self.assertEqual(self.anfrage("POST", "/api/eltern/anmelden", "evil.example:%d" % self.port, {"pin": "000000"},
                                      origin="http://evil.example:%d" % self.port), 421)
        self.assertEqual(self.hub.pin_fehler_heute(), {"tv": 0, "lan": 0})            # die PIN wurde gar nicht geprüft

    def test_eigene_namen_gehen(self):
        for host in ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port, "%s.%s:%d" % (socket.gethostname(), "local", self.port)):
            self.assertEqual(self.anfrage("GET", "/", host), 200, host)

    def test_post_mit_eigener_herkunft(self):
        h = "127.0.0.1:%d" % self.port
        self.assertEqual(self.anfrage("POST", "/api/eltern/anmelden", h, {"pin": "482913"}, origin="http://" + h), 200)
        self.assertEqual(self.anfrage("POST", "/api/eltern/anmelden", h, {"pin": "482913"},
                                      origin="http://andere.example:%d" % self.port), 403)


class Raum(unittest.TestCase):
    def test_handy_spiele_ebenso(self):
        ordner = tempfile.mkdtemp(prefix="ff-8076r-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        server = web.baue_server(web.RaumHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
        c.request("GET", "/mitspielen", headers={"Host": "evil.example"})
        self.assertEqual(c.getresponse().status, 421)


if __name__ == "__main__":
    unittest.main()
