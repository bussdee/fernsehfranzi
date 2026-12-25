"""8.0.92: YouTube braucht die Herkunft der Startseite (sonst Fehler 153) - nur die Startseite schickt sie, nur als Ursprung."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Herkunft(unittest.TestCase):
    def test_nur_abspielseite(self):
        ordner = tempfile.mkdtemp(prefix="ff-8092-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        basis = "http://127.0.0.1:%d" % server.server_address[1]

        def kopf(pfad):
            with urllib.request.urlopen(basis + pfad, timeout=10) as a:
                return a.headers.get_all("Referrer-Policy")
        self.assertEqual(kopf("/yt-rahmen.html"), ["strict-origin-when-cross-origin"])
        self.assertEqual(kopf("/"), ["no-referrer"])                # v9: YouTube läuft nur noch in yt-rahmen.html
        self.assertEqual(kopf("/api/status"), ["no-referrer"])
        self.assertEqual(kopf("/eltern.html"), ["no-referrer"])
        self.assertEqual(kopf("/js/start.js"), ["no-referrer"])

    def test_fehlergruende_im_player(self):
        with open(os.path.join(REPO, "web", "js", "yt-rahmen.js"), encoding="utf-8") as f:
            text = f.read()
        for code in ("101:", "150:", "153:"):
            self.assertIn(code, text)


if __name__ == "__main__":
    unittest.main()
