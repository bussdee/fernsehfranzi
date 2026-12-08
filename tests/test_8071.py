"""8.0.71: Die Eltern-Seite spielt Telegram-Medien (Sprachnachricht, Foto) - vorher fehlte `medium` im LanHandler."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_eltern_handy import PIN  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class MedienEltern(unittest.TestCase):
    def test_sprachnachricht_nur_mit_anmeldung(self):
        o = tempfile.mkdtemp(prefix="ff-8071-")
        self.addCleanup(shutil.rmtree, o, True)
        hub = neuer_hub(o, Uhr(MITTWOCH))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        os.makedirs(hub.telegram.medien_ordner, exist_ok=True)
        name = "m1796054293-76897e.ogg"
        with open(os.path.join(hub.telegram.medien_ordner, name), "wb") as f:
            f.write(b"OggS-test")
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(o, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/medien/%s" % (server.server_address[1], name)
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(url, timeout=5)
        token, _ = hub.eltern_anmelden(PIN)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"X-FF-Eltern": token}), timeout=5) as a:
            self.assertEqual((a.status, a.headers["Content-Type"], a.read()), (200, "audio/ogg", b"OggS-test"))


if __name__ == "__main__":
    unittest.main()
