"""8.0.305: Telegram - eigener Eltern-Bot (Meldungen/Knöpfe/Befehle über den zweiten Token), /umfrage (das Kind wählt am
Fernseher) und der Wochenbericht als Bild. Die Bot-Aufrufe werden aufgezeichnet (nie ins Netz).

Historie: entstanden mit 8.0.305.
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import bericht_bild, telegram, web  # noqa: E402
from test_80288 import TG  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ELTERN_TOKEN = "987654:ELTERNbotTESTtoken_nur_fuer_tests"
SONNTAG = datetime(2026, 12, 27, 20, 0)


class Basis(unittest.TestCase):
    eltern_bot = True

    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-80305-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(SONNTAG)
        self.hub = neuer_hub(self.ordner, self.uhr)
        tg = dict(TG, eltern_token=ELTERN_TOKEN) if self.eltern_bot else TG
        self.hub.einstellungen_aendern({"telegram": tg, "name": "Mia", "fragen": {"aktiv": True, "zeit": True}})
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.hub.telegram._halt.set()
        for lauf in (self.hub.telegram._lauf, self.hub.telegram._lauf_eltern):
            if lauf:
                lauf.join(timeout=3)
        self.aufrufe = []
        t = self.hub.telegram

        def aufruf(methode, daten, timeout=40):
            if methode == "getUpdates":
                time.sleep(0.05)
                return []
            self.aufrufe.append((methode, daten, "eltern" if getattr(t._kanal, "eltern", False) else "familie", t._token()))
            return {"message_id": len(self.aufrufe)} if methode == "sendMessage" else True
        t._aufruf = aufruf
        self.bilder = []
        t.sende_bild = lambda chat, roh, name, text="": self.bilder.append((chat, roh, name, getattr(t._kanal, "eltern", False))) or True

    def warte(self, methode, anzahl):
        for _ in range(150):
            treffer = [a for a in self.aufrufe if a[0] == methode]
            if len(treffer) >= anzahl:
                return treffer
            time.sleep(0.02)
        self.fail("%s kam nicht %d-mal: %s" % (methode, anzahl, self.aufrufe))


class ElternBot(Basis):
    def test_pruefen(self):
        with self.assertRaises(ValueError):
            telegram.pruefe(dict(TG, eltern_token=TOKEN))                  # derselbe Bot zweimal
        with self.assertRaises(ValueError):
            telegram.pruefe(dict(TG, eltern_token="kein-token"))
        self.assertEqual(telegram.pruefe(dict(TG, eltern_token=""))["eltern_token"], "")

    def test_token_nie_an_den_browser(self):
        einst = self.hub.eltern_daten()["einstellungen"]["telegram"]
        self.assertEqual(einst["eltern_token"], telegram.VERSTECKT)
        self.hub.einstellungen_aendern({"telegram": dict(einst, token=telegram.VERSTECKT)})     # Speichern ohne Änderung behält ihn
        self.assertEqual(self.hub.einstellungen["telegram"]["eltern_token"], ELTERN_TOKEN)

    def test_meldungen_und_knoepfe_ueber_den_eltern_bot(self):
        self.hub.zeitbitte_stellen()
        gesendet = self.warte("sendMessage", 2)
        self.assertTrue(all(a[2] == "eltern" and a[3] == ELTERN_TOKEN for a in gesendet))
        self.hub.zeitbitte_beantworten(15)
        geaendert = self.warte("editMessageText", 2)
        self.assertTrue(all(a[3] == ELTERN_TOKEN for a in geaendert))

    def test_familien_bot_ohne_menue_eltern_bot_mit(self):
        self.hub.telegram.menue_setzen()
        familie = [a for a in self.aufrufe if a[0] == "setMyCommands"]
        self.assertTrue(familie and all(a[1]["commands"] == [] for a in familie))
        self.aufrufe.clear()
        threading.Thread(target=self.hub.telegram._ueber_eltern_bot(self.hub.telegram.menue_setzen)).start()
        eltern = self.warte("setMyCommands", 3)
        self.assertTrue(any(a[1]["commands"] for a in eltern))
        self.assertIn("umfrage", [b["command"] for a in eltern for b in a[1]["commands"]])

    def test_eltern_bot_nimmt_nur_eltern(self):
        t = self.hub.telegram
        lauf = threading.Thread(target=t._ueber_eltern_bot(lambda: (
            t.empfangen_eltern({"chat": {"id": 333, "type": "private"}, "text": "/status"}),        # Lena ist kein Elternteil
            t.empfangen_eltern({"chat": {"id": 111, "type": "private"}, "text": "/status"}),
            t.empfangen_eltern({"chat": {"id": 111, "type": "private"}, "text": "Hallo Mia"}))))
        lauf.start()
        lauf.join(5)
        texte = [(a[1]["chat_id"], a[1]["text"], a[2]) for a in self.aufrufe if a[0] == "sendMessage"]
        self.assertIn("nur für die Eltern", texte[0][1])
        self.assertIn("Übrig heute", texte[1][1])
        self.assertIn("Familien-Bot", texte[2][1])
        self.assertTrue(all(x[2] == "eltern" for x in texte))
        self.assertEqual(self.hub.familie.offene_meldungen(), [])                                  # nichts ans Kind


class OhneElternBot(Basis):
    eltern_bot = False

    def test_alles_wie_bisher_ueber_einen_bot(self):
        self.hub.zeitbitte_stellen()
        gesendet = self.warte("sendMessage", 2)
        self.assertTrue(all(a[3] == TOKEN for a in gesendet))
        self.hub.telegram.menue_setzen()
        self.assertTrue(any(a[1]["commands"] for a in self.aufrufe if a[0] == "setMyCommands"))


class Umfrage(Basis):
    def test_umfrage_per_befehl_und_antwort_bei_allen_eltern(self):
        t = self.hub.telegram
        c = t.kontakt_von(111)
        t.befehl(c, "/umfrage Was essen wir heute? | Pizza | Nudeln | Pfannkuchen")
        offen = self.hub.familie.offene_meldungen()
        self.assertEqual(len(offen), 1)
        self.assertEqual(offen[0]["umfrage"]["optionen"], ["Pizza", "Nudeln", "Pfannkuchen"])
        self.assertEqual(offen[0]["quelle"], "Frage von Papa")
        self.warte("sendMessage", 3)                                   # Bestätigung an Papa + Meldung an beide Eltern
        self.assertEqual(self.hub.umfrage_antworten(offen[0]["nr"], 1), "Nudeln")
        geaendert = self.warte("editMessageText", 2)
        self.assertTrue(all("Mia hat gewählt: Nudeln" in a[1]["text"] for a in geaendert))
        self.assertEqual(self.hub.familie.offene_meldungen(), [])
        with self.assertRaises(ValueError):
            self.hub.umfrage_antworten(offen[0]["nr"], 0)              # nicht zweimal

    def test_falsche_umfragen(self):
        t = self.hub.telegram
        c = t.kontakt_von(111)
        t.befehl(c, "/umfrage Nur eine Frage | Ja")
        self.assertIn("So geht's", [a for a in self.aufrufe if a[0] == "sendMessage"][-1][1]["text"])
        nr = self.hub.umfrage_stellen("Ja oder nein?", ["Ja", "Nein"], c)
        for falsch in (5, -1, "1", True, None):
            with self.assertRaises(ValueError):
                self.hub.umfrage_antworten(nr, falsch)
        with self.assertRaises(ValueError):
            self.hub.umfrage_antworten(999, 0)


class Wochenbild(Basis):
    def test_bild_und_text(self):
        for tag, app, minuten in ((22, "spiel-keks", 40), (24, "spiel-malen", 25), (27, "spiel-keks", 15)):
            self.hub.nutzung.daten.setdefault("2026-12-%02d" % tag, {})[app] = {"15": [minuten * 60, minuten * 60]}
        text = bericht_bild.woche_text(self.hub, SONNTAG)
        self.assertIn("1 h 20 min", text)
        self.assertIn("Keks-Wache 55 min", text)
        png = bericht_bild.woche_png(self.hub, SONNTAG)
        self.assertTrue(png.startswith(b"\x89PNG"))
        from PIL import Image
        import io
        self.assertEqual(Image.open(io.BytesIO(png)).size, (1080, 1350))

    def test_sonntags_mit_bild_ueber_den_eltern_bot(self):
        self.hub.telegram._bericht_tag = None                               # Start war schon nach der Berichtszeit
        self.hub.telegram.bericht_takt(SONNTAG)
        for _ in range(150):
            if len(self.bilder) >= 2:
                break
            time.sleep(0.02)
        self.assertEqual({b[0] for b in self.bilder}, {111, 222})
        self.assertTrue(all(b[3] for b in self.bilder))                    # über den Eltern-Bot
        self.bilder.clear()
        self.hub.telegram.befehl(self.hub.telegram.kontakt_von(222), "/woche")
        self.assertEqual([b[0] for b in self.bilder], [222])

    def test_ohne_pil_kommt_text(self):
        t = self.hub.telegram
        alt = bericht_bild.woche_png
        bericht_bild.woche_png = lambda hub, jetzt: None
        self.addCleanup(setattr, bericht_bild, "woche_png", alt)
        t.wochenbild_senden([t.kontakt_von(111)])
        self.assertIn("Woche", [a for a in self.aufrufe if a[0] == "sendMessage"][-1][1]["text"])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class UmfrageAmFernseher(unittest.TestCase):
    def test_kind_waehlt(self):
        ordner = tempfile.mkdtemp(prefix="ff-80305-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16, 0)))
        hub.einstellungen_aendern({"name": "Mia"})
        nr = hub.umfrage_stellen("Was essen wir heute?", ["Pizza", "Nudeln", "Suppe"], {"name": "Mama"})
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector("#meldungen.umfrage .umfrage-knoepfe .knopf", timeout=15000)
            self.assertIn("Was essen wir heute?", s.inner_text("#meldungen"))
            self.assertIn("Frage von Mama", s.inner_text("#meldungen"))
            s.keyboard.press("ArrowRight")
            s.keyboard.press("ArrowRight")
            self.assertEqual(s.inner_text(".umfrage-knoepfe .knopf.gewaehlt"), "Suppe")
            s.keyboard.press("Enter")
            s.wait_for_selector("#meldungen", state="detached", timeout=8000)
            b.close()
        self.assertEqual(fehler, [])
        m = next(x for x in hub.familie.zustand["meldungen"] if x["nr"] == nr)
        self.assertEqual(m["umfrage"]["antwort"], "Suppe")
        self.assertTrue(m["gesehen"])


if __name__ == "__main__":
    unittest.main()
