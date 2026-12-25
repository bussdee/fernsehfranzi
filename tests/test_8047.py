"""8.0.47: Browser für Kinder - nur erlaubte Seiten, sonst Mama/Papa fragen; ab Werk aus."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import telegram  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

TG = {"aktiv": True, "token": TOKEN, "chats": [{"id": 111, "name": "Papa"}]}


class Browser(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-8047-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        self.gesendet = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: (self.gesendet.append(text), ["Papa"])[1]
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))

    def test_ab_werk_aus(self):
        self.assertFalse(self.hub.browser_bereit())
        with self.assertRaises(ValueError):
            self.hub.browser_oeffnen("kinder.example")
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"browser": {"aktiv": "ja"}})

    def test_erlaubt_und_gesperrt(self):
        self.hub.einstellungen_aendern({"browser": {"aktiv": True}, "fragen": {"aktiv": True}, "telegram": TG, "name": "Kind",
                                        "whitelist": {"zusatz": ["kinder.example", "*.lernen.example"]}})
        self.assertEqual([s["host"] for s in self.hub.browser_seiten()["seiten"]], ["kinder.example", "lernen.example"])
        a = self.hub.browser_oeffnen("kinder.example/spiele?x=1")
        self.assertTrue(a["erlaubt"])
        self.assertEqual(self.hub.auftraege[-1]["url"], "https://kinder.example/spiele?x=1")
        self.assertEqual(self.hub.aktuell, "internet")
        self.assertTrue(self.hub.browser_oeffnen("https://www.lernen.example")["erlaubt"], "Unterdomain bei *.")
        a = self.hub.browser_oeffnen("boese.example")
        self.assertEqual((a["erlaubt"], a["host"], a["fragen"]), (False, "boese.example", True))
        self.assertFalse(self.hub.browser_fragen("boese.example")["schon"])
        self.assertIn("boese.example", self.gesendet[-1])
        for falsch in ("", "javascript:alert(1)", "http://localhost", "nur text"):
            with self.assertRaises(ValueError, msg=falsch):
                self.hub.browser_oeffnen(falsch)

    def test_zeit_zaehlt(self):
        self.hub.einstellungen_aendern({"browser": {"aktiv": True}, "whitelist": {"zusatz": ["kinder.example"]}})
        self.hub.sperren("Pause")
        with self.assertRaisesRegex(ValueError, "Pause"):
            self.hub.browser_oeffnen("kinder.example")


if __name__ == "__main__":
    unittest.main()
