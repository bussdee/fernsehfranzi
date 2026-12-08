"""8.0.29: Update-Prüfung - einmal am Tag bei GitHub (Attrappe, kein Netz), Versionen vergleichen, Eltern sehen es."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import update  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


class Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Versionen(unittest.TestCase):
    def test_vergleich(self):
        self.assertTrue(update.neuer("v8.1.0", "8.0.29"))
        self.assertTrue(update.neuer("9.0.0", "8.0.29"))
        self.assertFalse(update.neuer("v8.0.0", "8.0.29"))
        self.assertFalse(update.neuer("quatsch", "8.0.29"))

    def test_pruefen_mit_attrappe(self):
        gefragt = []
        def oeffne(anfrage, timeout=0):
            gefragt.append((anfrage.full_url, anfrage.get_header("User-agent")))
            return Antwort(json.dumps({"tag_name": "v8.1.0", "name": "Abenteuer", "body": "- Neu: Labyrinth"}).encode())
        e = update.pruefen("8.0.29", oeffne)
        self.assertTrue(e["neu"])
        self.assertEqual(e["version"], "8.1.0")
        self.assertIn("api.github.com/repos/bussdee/fernsehfranzi", gefragt[0][0])
        e = update.pruefen("8.0.29", lambda *a, **k: (_ for _ in ()).throw(OSError("weg")))
        self.assertIn("antwortet", e["fehler"])


class ImHub(unittest.TestCase):
    def test_nicht_gleich_nach_dem_start_und_abschaltbar(self):
        ordner = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 30, 15)))
        aufrufe = []
        hub.update_pruefen = lambda warten=False: aufrufe.append(1)
        hub._update_takt(hub.uhr())
        self.assertEqual(aufrufe, [], "erst 10 Minuten nach dem Start")
        hub._update_ab = 0
        hub._update_takt(hub.uhr())
        self.assertEqual(aufrufe, [1])
        hub.update.stand = {"geprueft": hub.uhr().isoformat(timespec="seconds"), "version": "9.0.0"}
        hub._update_takt(hub.uhr() + timedelta(hours=2))
        self.assertEqual(aufrufe, [1], "höchstens einmal am Tag")
        self.assertTrue(hub.update_status()["neu"])
        hub.einstellungen_aendern({"update": {"aktiv": False}})
        hub._update_takt(hub.uhr() + timedelta(days=2))
        self.assertEqual(aufrufe, [1])


if __name__ == "__main__":
    unittest.main()
