"""4.0 Telegram: Nachrichten erlaubter Chats ans TV, unbekannte gemerkt, Antworten nur vorbereitet, Token nie zurück."""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import telegram, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TOKEN = "123456:TESTtoken"


class TelegramAttrappe(BaseHTTPRequestHandler):
    warteschlange, gesendet = [], []

    def log_message(self, *a):
        pass

    def do_POST(self):
        daten = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not self.path.startswith("/bot%s/" % TOKEN):
            antwort = {"ok": False, "description": "Unauthorized"}
        elif self.path.endswith("/setMyCommands"):                   # 8.0.288: Befehlsmenü beim Start - zählt nicht
            antwort = {"ok": True, "result": True}
        elif self.path.endswith("/getUpdates"):
            neu = [u for u in TelegramAttrappe.warteschlange if u["update_id"] >= daten.get("offset", 0)]
            if not neu:
                time.sleep(0.2)
            antwort = {"ok": True, "result": neu}
        else:
            TelegramAttrappe.gesendet.append(daten)
            antwort = {"ok": True, "result": {}}
        inhalt = json.dumps(antwort).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(inhalt)))
        self.end_headers()
        self.wfile.write(inhalt)


class Telegram(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), TelegramAttrappe)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:%d" % self.server.server_address[1]
        self.addCleanup(setattr, telegram, "BASIS", alt)
        TelegramAttrappe.warteschlange, TelegramAttrappe.gesendet = [], []
        self.ordner = tempfile.mkdtemp(prefix="ff-tg-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 11, 18, 15, 0)))
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))

    def einschalten(self):
        self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": [{"id": 111, "name": "Papa"}]}})

    def warte(self, bedingung):
        for _ in range(60):
            if bedingung():
                return True
            time.sleep(0.1)
        return False

    def test_nachricht_erlaubter_chat_kommt_an_unbekannter_nicht(self):
        TelegramAttrappe.warteschlange = [
            {"update_id": 1, "message": {"chat": {"id": 111, "first_name": "Papa"}, "text": "Essen ist fertig!"}},
            {"update_id": 2, "message": {"chat": {"id": 999, "first_name": "Fremd"}, "text": "Hallo"}},
            {"update_id": 3, "message": {"chat": {"id": 111}, "text": "/start"}}]
        self.einschalten()
        self.assertTrue(self.warte(lambda: self.hub.telegram.unbekannt))
        meldungen = self.hub.familie.zustand["meldungen"]
        self.assertEqual([(m["quelle"], m["text"], m["chat"]) for m in meldungen], [("Papa", "Essen ist fertig!", 111)])
        self.assertEqual(self.hub.telegram.unbekannt[0]["id"], 999)
        self.assertEqual(self.hub.eltern_daten()["telegram_unbekannt"][0]["name"], "Fremd")

    def test_antworten_nur_vorbereitet_und_gebremst(self):
        self.einschalten()
        self.assertEqual(self.hub.telegram.senden("👍 Okay!", 111), ["Papa"])
        self.assertEqual(TelegramAttrappe.gesendet[-1]["chat_id"], 111)
        self.assertIn("👍 Okay!", TelegramAttrappe.gesendet[-1]["text"])
        with self.assertRaisesRegex(ValueError, "Einen Moment"):
            self.hub.telegram.senden("Komme gleich!")
        self.hub.telegram._gesendet.clear()
        self.assertEqual(self.hub.telegram.senden("  Ich bin\nim Garten  "), ["Papa"], "4.1: eigene Texte")
        self.assertEqual(TelegramAttrappe.gesendet[-1]["text"].split(": ", 1)[1], "Ich bin im Garten")
        self.hub.telegram._gesendet.clear()
        with self.assertRaisesRegex(ValueError, "300"):
            self.hub.telegram.senden("x" * 301)
        with self.assertRaisesRegex(ValueError, "leer"):
            self.hub.telegram.senden("   ")
        t = dict(self.hub.einstellungen["telegram"], eigene_texte=False)
        self.hub.einstellungen_aendern({"telegram": t})
        with self.assertRaisesRegex(ValueError, "vorbereiteten"):
            self.hub.telegram.senden("irgendwas Freies")

    def test_token_nie_zurueck_an_den_browser(self):
        self.einschalten()
        einst = self.hub.eltern_daten()["einstellungen"]["telegram"]
        self.assertEqual(einst["token"], telegram.VERSTECKT)
        einst["chats"].append({"id": 222, "name": "Mama"})
        self.hub.einstellungen_aendern({"telegram": einst})              # Eltern-Seite speichert mit „••••“
        self.assertEqual(self.hub.einstellungen["telegram"]["token"], TOKEN, "alter Token bleibt")
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": "kaputt"}})

    # ------------------------------------------------------------ 4.3: Kontakte mit Grenzen, Verlauf
    def freundin(self, **werte):
        lena = {"id": 333, "name": "Lena", "symbol": "🦄", "eltern": False, "darf_schreiben": False,
                "eigene_texte": False, "nur_freizeit": True}
        lena.update(werte)
        self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": [
            {"id": 111, "name": "Papa"}, lena]}})

    def test_alte_kontakte_sind_eltern_und_neue_streng(self):
        self.einschalten()
        papa = self.hub.telegram.einstellungen()["chats"][0]
        self.assertTrue(papa["eltern"] and papa["darf_schreiben"] and papa["eigene_texte"])
        self.assertFalse(papa["nur_freizeit"])
        self.assertTrue(self.hub.eltern_daten()["einstellungen"]["telegram"]["chats"][0]["eltern"])
        with self.assertRaisesRegex(ValueError, "unbekannte Felder"):
            self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN,
                                                         "chats": [{"id": 1, "name": "X", "admin": True}]}})

    def test_absender_mit_symbol_und_verlauf(self):
        self.freundin()
        self.hub.telegram.empfangen({"chat": {"id": 333}, "text": "Kommst du raus?"})
        self.assertEqual(self.hub.familie.zustand["meldungen"], [], "8.0.18: Freunde öffnen kein Fenster")
        g = next(x for x in self.hub.telegram.gespraeche_fuer_tv() if x["id"] == 333)
        self.assertEqual((g["name"], g["symbol"], g["ungelesen"]), ("Lena", "🦄", 1))
        self.assertEqual(self.hub.status()["freunde_neu"], 1)
        self.hub.telegram.gelesen_setzen(333)
        self.assertEqual(self.hub.status()["freunde_neu"], 0)
        self.assertEqual(self.hub.eltern_daten()["telegram_verlauf"], [], "Mitlesen aus: Eltern sehen den Verlauf nicht")
        self.freundin(mitlesen=True)
        verlauf = self.hub.eltern_daten()["telegram_verlauf"]
        self.assertEqual(verlauf[0]["name"], "Lena")
        self.assertEqual(verlauf[0]["nachrichten"][-1]["richtung"], "rein")

    def test_freundin_wartet_in_der_sperrzeit(self):
        self.freundin()
        self.hub.uhr.jetzt = datetime(2026, 11, 18, 21, 0)                 # Nachtruhe (Vorgabe)
        self.hub.telegram.empfangen({"chat": {"id": 333}, "text": "Gute Nacht!"})
        self.hub.telegram.empfangen({"chat": {"id": 111}, "text": "Schlaf gut"})
        quellen = [m["quelle"] for m in self.hub.familie.zustand["meldungen"]]
        self.assertEqual(quellen, ["Papa"], "Eltern immer, die Freundin wartet")
        self.assertTrue(self.hub.telegram.verlauf["333"][-1].get("wartet"))
        self.hub.telegram.tick()
        self.assertEqual(self.hub.telegram.freunde_ungelesen(), 0, "in der Sperrzeit bleibt sie liegen")
        self.hub.uhr.jetzt = datetime(2026, 11, 19, 15, 0)
        self.hub.telegram.tick()
        self.assertEqual(self.hub.telegram.freunde_ungelesen(), 1, "8.0.18: danach ungelesen im Gespräch")

    def test_kind_schreibt_nur_freigegebenen_kontakten(self):
        self.freundin()
        tv = self.hub.telegram.fuer_tv()
        self.assertEqual([k["name"] for k in tv["kontakte"]], ["Papa"], "Lena noch nicht zum Schreiben freigegeben")
        with self.assertRaisesRegex(ValueError, "nicht schreiben"):
            self.hub.telegram.senden("👍 Okay!", 333)
        self.freundin(darf_schreiben=True)
        self.assertEqual(self.hub.telegram.senden("👍 Okay!", 333), ["Lena"])
        self.assertEqual(TelegramAttrappe.gesendet[-1]["chat_id"], 333)
        self.hub.telegram._gesendet.clear()
        with self.assertRaisesRegex(ValueError, "vorbereiteten"):
            self.hub.telegram.senden("Treffen wir uns?", 333)           # eigene Texte an Lena aus
        self.freundin(darf_schreiben=True, eigene_texte=True)
        self.assertEqual(self.hub.telegram.senden("Treffen wir uns?", 333), ["Lena"])
        self.hub.telegram._gesendet.clear()
        self.assertEqual(self.hub.telegram.senden("Komme gleich!"), ["Papa"], "ohne Empfänger: nur an die Eltern")
        raus = self.hub.telegram.verlauf["333"]
        self.assertEqual([n["text"] for n in raus if n["richtung"] == "raus"], ["👍 Okay!", "Treffen wir uns?"])
        self.assertTrue(self.hub.telegram.fuer_tv()["kontakte"][1]["eigene_texte"])

    @unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
    @unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
    def test_eigenen_text_am_fernseher_tippen(self):
        self.einschalten()
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"),
                                 os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-nachrichten')")
            seite.click(".kachel[data-id=spiel-nachrichten]")
            seite.wait_for_selector(".pf-neu.gewaehlt")                     # noch keine Nachrichten: „Neue Nachricht“ ist gewählt
            self.assertIn("0 von 60", seite.inner_text(".pf-stand"), "8.0.18: Zähler sichtbar")
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pf-fenster .pf-wahl")                  # „Wem möchtest du schreiben?“
            seite.click(".pf-fenster .pf-wahl:has(b:text-is('Papa'))")
            seite.wait_for_selector(".pf-feld-text.gewaehlt")
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pf-schreiben .pf-tasten")
            seite.keyboard.type("Hallo Papa!x")
            seite.keyboard.press("Backspace")
            self.assertEqual(seite.inner_text(".pf-feld-text .pf-wert"), "Hallo Papa!")
            for pfeil in ("ArrowLeft", "ArrowUp", "ArrowDown"):              # Pfeile wählen Tasten, sie ändern den Text nicht
                seite.keyboard.press(pfeil)
            self.assertEqual(seite.inner_text(".pf-feld-text .pf-wert"), "Hallo Papa!")
            seite.keyboard.press("Escape")
            seite.wait_for_function("() => document.querySelector('.pf-schreiben .gewaehlt')?.innerText.includes('Abschicken')", timeout=5000)
            seite.keyboard.press("Enter")
            self.assertTrue(self.warte(lambda: TelegramAttrappe.gesendet and "Hallo Papa!" in TelegramAttrappe.gesendet[-1]["text"]))
            seite.wait_for_selector(".pf-nachricht.raus")
            seite.wait_for_function("() => document.querySelector('.pf-stand').innerText.includes('1 von 60')", timeout=5000)
            self.assertEqual(fehler, [])
            browser.close()
    @unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
    @unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
    def test_an_wen_am_fernseher(self):
        """4.3: „Nachricht schreiben“ fragt nach dem Empfänger; an Lena nur vorbereitete Antworten."""
        self.freundin(darf_schreiben=True, mitlesen=True)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"),
                                 os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.hub.telegram.empfangen({"chat": {"id": 333}, "text": "Hallo!"})
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900}, bypass_csp=True)
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-nachrichten')")
            self.assertEqual(seite.locator("#meldungen").count(), 0, "8.0.18: kein Fenster für Freunde-Nachrichten")
            seite.click(".kachel[data-id=spiel-nachrichten]")
            seite.wait_for_selector(".pf-zeile.neu.gewaehlt")
            self.assertIn("Lena", seite.inner_text(".pf-zeile.neu"))
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pf-nachricht.rein")
            seite.wait_for_selector(".pf-knoepfe .gewaehlt")
            self.assertNotIn("Antworten", seite.inner_text(".pf-knoepfe"), "keine eigenen Texte an Lena")
            self.assertIn("Fertige Antwort", seite.inner_text(".pf-knoepfe .gewaehlt"))
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".pf-wahl.gewaehlt")
            seite.keyboard.press("Enter")                                   # „👍 Okay!“
            self.assertTrue(self.warte(lambda: any(g.get("chat_id") == 333 for g in TelegramAttrappe.gesendet)))
            self.assertTrue(self.warte(lambda: any(g.get("chat_id") == 111 and "Lena" in g.get("text", "") for g in TelegramAttrappe.gesendet)),
                            "4.4: Papa bekommt eine Meldung, wenn das Kind einem Freund schreibt")
            self.assertEqual(fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
