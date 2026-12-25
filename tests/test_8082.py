"""8.0.82: Ausmalbilder. 8.0.167: keine mitgelieferten mehr - am Fernseher erscheinen nur hochgeladene (die sich löschen lassen)."""
import json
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
from test_8066 import ausmalbild_png  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class NurEigene(unittest.TestCase):
    def test_keine_mitgelieferten(self):
        self.assertFalse(os.path.exists(os.path.join(REPO, "web", "bilder", "ausmalbilder")))

    def test_liste_nur_hochgeladene_und_loeschbar(self):
        ordner = tempfile.mkdtemp(prefix="ff-8082-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/api/ausmalbilder" % server.server_address[1]
        liste = lambda: json.loads(urllib.request.urlopen(url, timeout=10).read())["bilder"]   # noqa: E731
        self.assertEqual(liste(), [])
        name = hub.ausmalbild_speichern(ausmalbild_png())
        self.assertEqual([(x["name"], x["eigen"]) for x in liste()], [(name, True)])
        hub.ausmalbild_loeschen(name)
        self.assertEqual(liste(), [])


if __name__ == "__main__":
    unittest.main()
