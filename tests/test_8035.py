"""8.0.35: „Bitte um Zeit“ - das Kind bittet in „Mein Konto“ um Extra-Zeit, die Eltern antworten per Telegram."""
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


class ZeitBitte(unittest.TestCase):
    """Kind bittet in „Mein Konto“ um Zeit, Eltern antworten per Telegram."""
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-8034-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 1, 15, 0))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.gesendet, self.antworten = [], []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: (self.gesendet.append((art, text)), ["Papa"])[1]
        self.hub.telegram.antwort = lambda c, text: self.antworten.append(text)
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))

    def test_ab_werk_aus(self):
        self.assertFalse(self.hub.mein_konto()["zeitbitte"]["aktiv"])
        with self.assertRaises(ValueError):
            self.hub.zeitbitte_stellen()
        self.hub.einstellungen_aendern({"fragen": {"zeit": True}})        # ohne Telegram geht es nicht
        self.assertFalse(self.hub.zeitbitte_bereit())
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"fragen": {"zeit": "ja"}})

    def test_bitten_und_ja(self):
        self.hub.einstellungen_aendern({"fragen": {"zeit": True}, "telegram": TG, "name": "Kind"})
        self.assertTrue(self.hub.mein_konto()["zeitbitte"]["aktiv"])
        b = self.hub.zeitbitte_stellen()
        self.assertEqual((b["stand"], b["zeit"], b["schon"]), ("offen", "15:00", False))
        self.assertEqual(self.gesendet[0][0], "fragen")
        self.assertIn("🙋 Kind bittet um mehr Zeit", self.gesendet[0][1])
        self.assertNotIn("/keinezeit", self.gesendet[0][1])                    # 8.0.288: Knöpfe statt Befehl in der Meldung
        self.assertTrue(self.hub.zeitbitte_stellen()["schon"], "keine zweite Nachricht")
        self.assertEqual(len(self.gesendet), 1)
        self.hub.telegram.befehl({"id": 111}, "/zeit 15")
        self.assertIn("Bitte ist beantwortet", self.antworten[-1])
        st = self.hub.mein_konto()["zeitbitte"]
        self.assertEqual((st["stand"], st["minuten"]), ("ja", 15))
        self.assertGreater(st["warten_min"], 0)
        with self.assertRaises(ValueError):
            self.hub.zeitbitte_stellen()                                       # Pause 30 min
        self.hub.telegram.befehl({"id": 111}, "/zeit 30")
        self.assertNotIn("Bitte", self.antworten[-1], "ohne offene Bitte wie früher")

    def test_nein_und_tagesgrenze(self):
        self.hub.einstellungen_aendern({"fragen": {"zeit": True}, "telegram": TG})
        self.hub.telegram.befehl({"id": 111}, "/keinezeit")
        self.assertIn("keine Bitte", self.antworten[-1])
        for _ in range(3):
            self.hub.zeitbitte_stellen()
            self.hub.telegram.befehl({"id": 111}, "/keinezeit")
            self.uhr.weiter(1801)
        self.assertIn("keine Extra-Zeit", self.hub.meldung["text"])
        self.assertEqual(self.hub.zeitbitte_stand()["warten_min"], -1)
        with self.assertRaises(ValueError):
            self.hub.zeitbitte_stellen()
        self.uhr.weiter(24 * 3600)                                              # neuer Tag
        self.assertEqual(self.hub.zeitbitte_stand()["stand"], None)
        self.hub.zeitbitte_stellen()


if __name__ == "__main__":
    unittest.main()
