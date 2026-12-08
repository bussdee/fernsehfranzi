"""8.0.117: Elternbereich im Heimnetz lädt Icons/Sticker und den Spiel-Code (Level-Test); Privates bleibt zu."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class LanStatisch(unittest.TestCase):
    def test_icons_und_spiele(self):
        ordner = tempfile.mkdtemp(prefix="ff-80117-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 7, 18)))
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:%d" % srv.server_address[1]

        def code(pfad):
            try:
                with urllib.request.urlopen(url + pfad) as a:
                    return a.status
            except urllib.error.HTTPError as f:
                return f.code
        self.assertEqual(code("/icons/1f44d.png"), 200)            # Sticker 👍 im Chat-Verlauf
        self.assertEqual(code("/js/spiele/huepfen.js"), 200)       # Level testen
        self.assertEqual(code("/js/spiele/kern.js"), 200)
        self.assertEqual(code("/medien/x.ogg"), 404)               # Medien nur mit Eltern-Sitzung
        self.assertEqual(code("/bilder/privat/huepfen/x.png"), 404)
        self.assertEqual(code("/index.html"), 404)                 # Kiosk-Startseite nicht im Heimnetz


if __name__ == "__main__":
    unittest.main()
