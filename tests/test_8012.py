"""8.0.12: Nach dem Ausschalten (Gute Nacht, Standby) zeigt der Kiosk die Schlafseite - Taste, Wecker oder Routine wecken."""
import copy
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_62 import LISTE, MORGEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Schlafen(unittest.TestCase):
    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-8012-")
        self.addCleanup(shutil.rmtree, o, True)
        self.uhr = Uhr(datetime(2026, 11, 30, 21, 0))
        self.hub = neuer_hub(o, self.uhr)

    def auftraege(self):
        return [a["art"] for a in self.hub.auftraege]

    def test_aus_und_aufwachen(self):
        self.assertTrue(self.hub.nachts_aus("Test"))
        self.assertTrue(self.hub.status()["schlafen"])
        self.assertEqual(self.auftraege()[-1], "schlafseite")
        self.hub.eingabe(["Enter"])                          # eine Taste: Schlafseite geht selbst zur Startseite
        self.assertFalse(self.hub.status()["schlafen"])

    def test_routine_weckt(self):
        self.uhr.jetzt = MORGEN                              # 06:40, Liste ab 06:45
        self.hub.einstellungen_aendern({"meintag": copy.deepcopy(LISTE)})
        self.hub.nachts_aus("Nacht")
        for _ in range(12):
            self.uhr.weiter(30)
            self.hub._meintag_takt(self.uhr())
        self.assertFalse(self.hub.schlafen)
        self.assertEqual(self.auftraege()[-1], "startseite")

    def test_seite_wird_ausgeliefert(self):
        from fernsehfranzi import web
        import urllib.request
        srv = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(tempfile.mkdtemp(), "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        basis = "http://127.0.0.1:%d" % srv.server_address[1]
        self.assertIn(b"/js/schlaf.js", urllib.request.urlopen(basis + "/schlaf.html").read())
        self.assertIn(b"schlafen", urllib.request.urlopen(basis + "/js/schlaf.js").read())


if __name__ == "__main__":
    unittest.main()
