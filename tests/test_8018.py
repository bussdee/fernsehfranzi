"""8.0.18: Messenger - Tageszähler, /mehr, /stumm, Mitlesen je Freund, VIP-Gutscheine."""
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
from test_v3_server import Uhr, neuer_hub  # noqa: E402

PAPA = {"id": 111, "name": "Papa", "eltern": True, "darf_schreiben": True, "eigene_texte": True, "nur_freizeit": False, "medien": True, "symbol": "👨"}
LENA = {"id": 333, "name": "Lena", "symbol": "🦄", "eltern": False, "darf_schreiben": True, "eigene_texte": True, "nur_freizeit": True, "medien": False}


class Messenger(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8018-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 11, 30, 15))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": "1:A", "chats": [PAPA, LENA], "senden_pro_tag": 10}})
        self.tg = self.hub.telegram
        self.tg._aufruf = lambda *a, **k: {}
        self.tg.neu_starten = lambda: None

    def test_zaehler_grenze_und_mehr(self):
        for i in range(10):
            self.tg._gesendet.clear()
            self.tg.senden("👍 Okay!", 333)
        self.assertEqual(self.tg.fuer_tv()["gesendet"], 10)
        self.tg._gesendet.clear()
        with self.assertRaisesRegex(ValueError, "10 von 10"):
            self.tg.senden("👍 Okay!", 333)
        self.tg.befehl(PAPA, "/mehr 5")
        self.assertEqual(self.tg.fuer_tv()["grenze"], 15)
        self.uhr.jetzt = datetime(2026, 12, 1, 9)
        self.assertEqual((self.tg.fuer_tv()["gesendet"], self.tg.fuer_tv()["grenze"]), (0, 10), "neuer Tag")

    def test_stumm_und_mitlesen(self):
        lena = self.tg.kontakt_von(333)
        self.assertFalse(self.tg.mitlesen(lena), "ab Werk aus")
        self.hub.einstellungen_aendern({"telegram": dict(self.hub.einstellungen["telegram"], chats=[PAPA, dict(LENA, mitlesen=True)])})
        lena = self.tg.kontakt_von(333)
        self.assertTrue(self.tg.mitlesen(lena))
        self.tg.befehl(PAPA, "/stumm Lena 2h")
        self.assertFalse(self.tg.mitlesen(lena))
        self.uhr.jetzt = datetime(2026, 11, 30, 17, 1)
        self.assertTrue(self.tg.mitlesen(lena), "nach 2 Stunden wieder")
        self.tg.befehl(PAPA, "/stumm lena heute")
        self.assertFalse(self.tg.mitlesen(lena))
        self.tg.befehl(PAPA, "/laut Lena")
        self.assertTrue(self.tg.mitlesen(lena))
        with self.assertRaises(ValueError):
            self.tg.freund_nach_name("Niemand")

    def test_vip_gutscheine(self):
        neu = self.hub.gutscheine.erstellen("vip", 30, 1, self.uhr())
        nachr = self.hub.gutscheine.erstellen("nachrichten", 15, 1, self.uhr())
        self.uhr.jetzt = datetime(2026, 11, 30, 21, 0)               # Nachtruhe: Lena nicht anschreibbar
        self.assertNotIn(333, [c["id"] for c in self.tg.schreibbar()])
        ok, _ = self.hub.gutschein_einloesen(neu[0]["code"])
        self.assertTrue(ok)
        self.assertIn(333, [c["id"] for c in self.tg.schreibbar()], "VIP: auch in der Sperrzeit")
        self.uhr.jetzt = datetime(2026, 11, 30, 21, 31)
        self.assertNotIn(333, [c["id"] for c in self.tg.schreibbar()], "nach 30 Minuten vorbei")
        self.hub.gutschein_einloesen(nachr[0]["code"])
        self.assertEqual(self.tg.fuer_tv()["grenze"], 25)

    def test_grenze_pruefen(self):
        for falsch in (5, 500, "60"):
            with self.assertRaises(ValueError):
                telegram.pruefe({"aktiv": False, "senden_pro_tag": falsch})


if __name__ == "__main__":
    unittest.main()
