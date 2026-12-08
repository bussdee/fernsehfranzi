"""8.0.89: Unbestätigte Erinnerungen/Nachrichten wiederholen sich höchstens 6-mal und nicht, solange der Fernseher schläft."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import familie  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Wiederholen(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8089-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 3, 7, 35))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hinweise = []
        alt = self.hub.auftrag
        self.hub.auftrag = lambda art, **k: (self.hinweise.append(k.get("text")) if art == "hinweis" else None, alt(art, **k))

    def stunden(self, n):
        for _ in range(n * 12):
            self.uhr.weiter(familie.WIEDERHOLEN_S)
            self.hub.familie._wiederholen()

    def test_hoechstens_sechsmal(self):
        self.hub.familie.nachricht("Viel Spaß in der Schule.", quelle="Erinnerung", bleibt=True)
        self.stunden(6)
        self.assertEqual(sum("Viel Spaß" in (h or "") for h in self.hinweise), 1 + familie.WIEDERHOLEN_MAX)
        self.assertEqual(len(self.hub.familie.offene_meldungen()), 1, "bleibt unter 🔔 stehen")

    def test_nicht_im_standby(self):
        self.hub.familie.nachricht("Viel Spaß in der Schule.", quelle="Erinnerung", bleibt=True)
        self.hub.schlafen = True
        self.stunden(2)
        self.assertEqual(sum("Viel Spaß" in (h or "") for h in self.hinweise), 1)
        self.hub.schlafen = False                                   # Fernseher wieder an: es geht weiter
        self.stunden(1)
        self.assertEqual(sum("Viel Spaß" in (h or "") for h in self.hinweise), 1 + familie.WIEDERHOLEN_MAX)

    def test_neue_nachricht_hat_eigene_runden(self):
        self.hub.familie.nachricht("Erste", quelle="Mama", bleibt=True)
        self.stunden(1)
        self.hub.familie.nachricht("Zweite", quelle="Papa", bleibt=True)
        self.stunden(1)
        self.assertEqual(sum("Zweite" in (h or "") for h in self.hinweise), 1 + familie.WIEDERHOLEN_MAX)


if __name__ == "__main__":
    unittest.main()
