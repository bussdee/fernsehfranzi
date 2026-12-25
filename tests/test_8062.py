"""8.0.61/8.0.62: Freigabe bestätigt (Kind + andere Eltern), Nachrichten-Grenze (Warnung ab 80 %, bei 100 % Franzi-Bild an beide)."""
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

PAPA = {"id": 1, "name": "Papa", "symbol": "👨", "eltern": True}
MAMA = {"id": 2, "name": "Mama", "symbol": "👩", "eltern": True}
LENA = {"id": 13, "name": "Lena", "symbol": "🧒", "eltern": False, "darf_schreiben": True, "eigene_texte": True, "nur_freizeit": False, "medien": True}


class Basis(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-8062-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        self.t = self.hub.telegram
        self.meldungen, self.hoch = [], []
        self.t.melde_eltern = lambda art, text, ausser=None, **_: self.meldungen.append((text, ausser))
        self.t._aufruf = lambda m, w, timeout=0: {}
        self.t._hochladen = lambda m, f, chat, roh, name, typ, text="": self.hoch.append((chat, text))
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.hub.einstellungen_aendern({"fragen": {"aktiv": True}, "telegram": {"aktiv": True, "token": TOKEN, "chats": [PAPA, MAMA, LENA], "senden_pro_tag": 10}})


class Freigabe(Basis):
    def test_bestaetigung(self):
        self.hub.seite_gesperrt("lernen.example")
        self.hub.frage_stellen()
        self.hub.frage_beantworten(1, True, von=PAPA)
        self.assertIn("lernen.example geht jetzt", self.hub.meldung["text"])
        text, ausser = self.meldungen[-1]
        self.assertIn("✅ lernen.example ist jetzt erlaubt (Papa)", text)
        self.assertEqual(ausser, 1, "Papa weiß es schon")

    def test_ueber_die_liste_erlaubt(self):
        self.hub.seite_gesperrt("spiele.example")
        self.hub.frage_stellen()
        self.hub.domains_erlauben_eltern(["spiele.example"])
        self.assertEqual(self.hub.fragen_liste()[0]["stand"], "ja")
        self.assertIn("Eltern-Seite", self.meldungen[-1][0])


class Grenze(Basis):
    def test_warnung_und_voll(self):
        for i in range(7):
            self.t.zaehler["anzahl"] = i
            self.t._grenze_melden([LENA])
        self.assertNotIn("Noch", self.hub.meldung["text"] or "")
        self.t.zaehler["anzahl"] = 8
        self.t._grenze_melden([LENA])
        self.assertIn("Noch 2 Nachrichten", self.hub.meldung["text"])
        self.t.zaehler["anzahl"] = 10
        self.t._grenze_melden([LENA, PAPA])
        self.assertEqual([c for c, _ in self.hoch], [13], "Franzi-Bild nur an den Freund (und das Kind am TV)")
        self.assertIn("Morgen können wir wieder schreiben", self.hub.familie.zustand["meldungen"][-1]["text"])
        self.t._grenze_melden([LENA])
        self.assertEqual(len(self.hoch), 1, "nur einmal")
        self.t.mehr_nachrichten(5)
        self.t.zaehler["anzahl"] = 15
        self.t._grenze_melden([LENA])
        self.assertEqual(len(self.hoch), 2, "nach /mehr wieder")


if __name__ == "__main__":
    unittest.main()
