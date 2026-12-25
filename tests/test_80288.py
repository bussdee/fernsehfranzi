"""8.0.288: Telegram mit Knöpfen - Meldungen mit Antwort-Knöpfen, Ergebnis bei allen Eltern, Befehlsmenü, /jetzt, /erinnern,
unbekannte Kontakte per Knopf anlegen. Die Bot-Aufrufe werden aufgezeichnet (nie ins Netz).

Historie: entstanden mit 8.0.288.
"""
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import telegram  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

TG = {"aktiv": True, "token": TOKEN, "chats": [{"id": 111, "name": "Papa"}, {"id": 222, "name": "Mama"},
                                               {"id": 333, "name": "Lena", "eltern": False}]}


class Knoepfe(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-80288-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 22, 16, 0))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"telegram": TG, "fragen": {"aktiv": True, "zeit": True}, "name": "Kind"})
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.hub.telegram._halt.set()                                     # der echte Abruf-Thread läuft hier nicht mit
        if self.hub.telegram._lauf:
            self.hub.telegram._lauf.join(timeout=3)
        self.aufrufe, self.nr = [], 100

        def aufruf(methode, daten, timeout=40):
            if methode == "getUpdates":                                   # nach einem Neustart des Bots (Kontakt angelegt)
                time.sleep(0.05)
                return []
            self.aufrufe.append((methode, daten))
            self.nr += 1
            return {"message_id": self.nr} if methode == "sendMessage" else True
        self.hub.telegram._aufruf = aufruf

    def warte(self, methode, anzahl):
        for _ in range(100):
            if len([a for a in self.aufrufe if a[0] == methode]) >= anzahl:
                return [d for m, d in self.aufrufe if m == methode]
            time.sleep(0.02)
        self.fail("%s kam nicht %d-mal: %s" % (methode, anzahl, self.aufrufe))

    def tippe(self, chat, daten):
        self.hub.telegram.knopf({"id": "cq%d" % len(self.aufrufe), "from": {"id": chat}, "data": daten,
                                 "message": {"chat": {"id": chat, "type": "private"}}})
        return [d for m, d in self.aufrufe if m == "answerCallbackQuery"][-1]["text"]

    def test_zeitbitte_mit_knoepfen_und_ergebnis_bei_allen(self):
        self.hub.zeitbitte_stellen()
        gesendet = self.warte("sendMessage", 2)
        self.assertEqual({d["chat_id"] for d in gesendet}, {111, 222})                       # nur Eltern, nicht Lena
        knoepfe = [k["callback_data"] for z in gesendet[0]["reply_markup"]["inline_keyboard"] for k in z]
        self.assertEqual(knoepfe, ["z:15:p1", "z:30:p1", "z:0:p1"])
        rest = self.hub.status()["rest_min"]
        self.assertIn("15 Minuten", self.tippe(222, "z:15"))
        geaendert = self.warte("editMessageText", 2)
        self.assertEqual({d["chat_id"] for d in geaendert}, {111, 222})
        self.assertTrue(all("+15 min (Mama)" in d["text"] and "reply_markup" not in d for d in geaendert))
        self.assertIn("schon beantwortet", self.tippe(111, "z:30"))                         # Papa zu spät: keine zweite Zeit
        if rest is not None:
            self.assertLessEqual(self.hub.status()["rest_min"], rest + 15)

    def test_fremde_duerfen_nicht_tippen(self):
        self.hub.zeitbitte_stellen()
        self.assertEqual(self.tippe(333, "z:30"), "Nicht erlaubt.")
        self.assertEqual(self.tippe(999, "z:30"), "Nicht erlaubt.")
        self.assertEqual(self.hub.zeitbitte_stand()["stand"], "offen")
        self.assertIn("veraltet", self.tippe(111, "quatsch"))

    def test_gesperrte_seite_und_aufgabe(self):
        self.hub.seite_gesperrt("spiele.example.org")
        nr = self.hub.frage_stellen()["nr"]
        gesendet = self.warte("sendMessage", 2)
        self.assertEqual(gesendet[0]["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "f:%d:j" % nr)
        self.assertIn("erlaubt", self.tippe(111, "f:%d:j" % nr))
        self.assertTrue(all("erlaubt (Papa)" in d["text"] for d in self.warte("editMessageText", 2)))

    def test_jetzt_und_menue(self):
        self.hub.telegram.befehl(self.hub.telegram.kontakt_von(111), "/jetzt")
        d = self.warte("sendMessage", 1)[-1]
        self.assertIn("Übrig heute", d["text"])
        self.assertEqual(d["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "j:pause")
        self.assertIn("Pause bis", self.tippe(111, "j:pause"))
        self.assertTrue(self.hub.status()["gesperrt"])
        self.assertEqual(self.hub.telegram.jetzt_knoepfe()[0][0][1], "j:frei")
        self.assertIn("frei", self.tippe(111, "j:frei"))
        self.hub.telegram.menue_setzen()
        menues = [d for m, d in self.aufrufe if m == "setMyCommands"]
        self.assertEqual(menues[0], {"commands": [], "scope": {"type": "default"}})
        self.assertEqual({d["scope"].get("chat_id") for d in menues[1:]}, {111, 222})        # Lena bekommt kein Menü
        self.assertIn("jetzt", [b["command"] for b in menues[1]["commands"]])

    def test_erinnern(self):
        papa = self.hub.telegram.kontakt_von(111)
        antworten = []
        self.hub.telegram.antwort = lambda c, text: antworten.append(text)
        self.hub.telegram.befehl(papa, "/erinnern 18:30 Zähne putzen")
        self.assertIn("heute um 18:30 Uhr: „Zähne putzen“", antworten[-1])
        self.hub.telegram.befehl(papa, "/erinnern 9:00 Turnbeutel")
        self.assertIn("morgen um 09:00", antworten[-1])
        self.hub.telegram.befehl(papa, "/erinnern später")
        self.assertIn("So geht's", antworten[-1])
        self.uhr.weiter(2 * 3600 + 31 * 60)
        self.hub.telegram.tick()
        self.assertIn("Zähne putzen", self.hub.meldung["text"])
        self.assertEqual([e["text"] for e in self.hub.telegram.erinnern], ["Turnbeutel"])
        t2 = telegram.Telegram(self.hub)                                                    # bleibt nach Neustart
        self.assertEqual([e["text"] for e in t2.erinnern], ["Turnbeutel"])

    def test_unbekannt_per_knopf_anlegen(self):
        self.hub.telegram.empfangen({"chat": {"id": 444, "first_name": "Oma"}, "text": "Hallo Schatz"})
        self.hub.telegram.empfangen({"chat": {"id": 444, "first_name": "Oma"}, "text": "Noch was"})
        gesendet = self.warte("sendMessage", 2)
        self.assertEqual(len([d for d in gesendet if "Unbekannt" in d["text"]]), 2)          # einmal je Eltern, nicht je Nachricht
        self.assertIn("Oma angelegt", self.tippe(222, "k:444:l"))
        oma = self.hub.telegram.kontakt_von(444)
        self.assertEqual((oma["eltern"], oma["darf_schreiben"], oma["medien"]), (False, False, False))
        self.assertEqual(self.hub.telegram.unbekannt, [])


if __name__ == "__main__":
    unittest.main()
