"""8.0.82: Mitgelieferte Ausmalbilder von Sebastian; ein auch hochgeladenes Bild erscheint nur einmal."""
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

from fernsehfranzi import bilder, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

ORDNER = os.path.join(REPO, "web", "bilder", "ausmalbilder")


class Mitgeliefert(unittest.TestCase):
    def test_bilder_gueltig(self):
        namen = bilder.ausmal_liste(ORDNER, bilder.AUSMAL_MITGELIEFERT)
        self.assertGreaterEqual(len(namen), 4)
        for n in namen:
            with open(os.path.join(ORDNER, n), "rb") as f:
                bilder.pruefe_ausmalbild(f.read())                     # Größe, Format wie beim Hochladen

    def test_keine_doppelten(self):
        ordner = tempfile.mkdtemp(prefix="ff-8082-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/api/ausmalbilder" % server.server_address[1]
        vorher = json.loads(urllib.request.urlopen(url, timeout=10).read())
        liste = vorher if isinstance(vorher, list) else vorher.get("bilder", vorher.get("ausmalbilder", []))
        anzahl = len(liste)
        with open(os.path.join(ORDNER, "koala-klasse.png"), "rb") as f:
            hub.ausmalbild_speichern(f.read())                          # dasselbe Bild auch hochgeladen
        nachher = json.loads(urllib.request.urlopen(url, timeout=10).read())
        liste = nachher if isinstance(nachher, list) else nachher.get("bilder", nachher.get("ausmalbilder", []))
        self.assertEqual(len(liste), anzahl)
        self.assertEqual([x["name"] for x in liste if x["eigen"]], ["am-ada57aa092f0.png"])
        self.assertNotIn("koala-klasse.png", [x["name"] for x in liste])


if __name__ == "__main__":
    unittest.main()
