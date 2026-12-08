"""8.0.57: Messenger - Gruppen (Oma + Opa), Sticker, Länge von Sprachnachrichten."""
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

OMA = {"id": 11, "name": "Oma", "symbol": "👵", "eltern": False, "darf_schreiben": True, "eigene_texte": True, "nur_freizeit": False, "medien": True}
OPA = dict(OMA, id=12, name="Opa", symbol="👴")
LENA = dict(OMA, id=13, name="Lena", symbol="🧒", medien=False)


class Messenger(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-8057-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        self.t = self.hub.telegram
        self.gesendet, self.hoch = [], []
        self.t._aufruf = lambda methode, werte, timeout=0: self.gesendet.append((methode, werte)) or {}
        self.t._hochladen = lambda methode, feld, chat_id, roh, name, typ, text="": self.hoch.append((methode, chat_id, name))
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": [OMA, OPA, LENA],
                                                     "gruppen": [{"name": "Oma und Opa", "symbol": "👪", "mitglieder": [11, 12]}]}})

    def test_gruppen_pruefen(self):
        for falsch in ([{"name": "x", "mitglieder": [11]}], [{"name": "", "mitglieder": [11, 12]}], [{"name": "x", "mitglieder": [11, 99]}],
                       [{"name": "x", "mitglieder": [11, 12], "quatsch": 1}]):
            with self.assertRaises(ValueError, msg=falsch):
                self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": [OMA, OPA], "gruppen": falsch}})

    def test_an_die_gruppe(self):
        an = self.t.senden("Hallo ihr zwei!", -1)
        self.assertEqual(sorted(an), ["Oma", "Opa"])
        self.assertEqual(sorted(w["chat_id"] for m, w in self.gesendet if m == "sendMessage"), [11, 12])
        self.assertEqual(self.t.zaehler_heute()[0], 1, "zählt einmal")
        g = next(x for x in self.t.gespraeche_fuer_tv() if x.get("gruppe"))
        self.assertEqual((g["id"], g["name"]), (-1, "Oma und Opa"))
        self.assertEqual([m["text"] for m in g["nachrichten"]], ["Hallo ihr zwei!"], "nicht doppelt")
        self.t._merke(11, "rein", "Hallo Schatz!")
        g = next(x for x in self.t.gespraeche_fuer_tv() if x.get("gruppe"))
        self.assertEqual(g["nachrichten"][-1]["von"], "👵 Oma")
        self.t.gelesen_setzen(-1)
        self.assertEqual(self.t.ungelesen(11), 0)
        with self.assertRaises(ValueError):
            self.t.senden("x", -5)

    def test_sticker(self):
        an = self.t.senden_sticker(-1, "1f44d")
        self.assertEqual(sorted(an), ["Oma", "Opa"])
        self.assertEqual([h[0] for h in self.hoch], ["sendPhoto", "sendPhoto"])
        self.assertEqual(self.t.verlauf["11"][-1]["medium"], {"art": "sticker", "code": "1f44d"})
        for falsch in ("../../etc/passwd", "zzzz", "ffff"):
            with self.assertRaises(ValueError, msg=falsch):
                self.t.senden_sticker(11, falsch)
        with self.assertRaisesRegex(ValueError, "Bilder"):
            self.t.senden_sticker(13, "1f44d")

    def test_laenge_der_sprachnachricht(self):
        n = {"voice": {"file_id": "x", "duration": 12, "file_size": 100}}
        self.assertEqual(self.t.medium_von(n)[0], "sprache")
        self.assertEqual(self.t.dauer_von(n), 12)
        self.assertEqual(self.t.dauer_von({"photo": [{"file_id": "y"}]}), 0)


if __name__ == "__main__":
    unittest.main()
