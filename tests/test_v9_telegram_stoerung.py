"""v9 P13: Telegram-Seite erklärt, warum Knöpfe und Befehle nicht ankommen (409: fremder Server oder zweites Gerät, 401: Token).

Nur eine nachgestellte Gegenstelle. Der Token taucht nirgends auf, der fremde Server bleibt eingetragen.
"""
import json
import logging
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
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import telegram  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

TOKEN, ELTERN = "123456:" + "A" * 35, "654321:" + "B" * 35


class Gegenstelle(BaseHTTPRequestHandler):
    code, webhook, aufrufe = {}, {}, []

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        token, methode = self.path[4:].rsplit("/", 1)
        self.aufrufe.append(methode)
        code, antwort = 200, {"ok": True, "result": {}}
        if methode == "getUpdates":
            code, antwort = self.code.get(token, 200), {"ok": True, "result": []}
            time.sleep(0.05)
        elif methode == "getWebhookInfo":
            code = 401 if self.code.get(token) == 401 else 200
            antwort = {"ok": True, "result": {"url": self.webhook.get(token, "")}}
        if code != 200:
            antwort = {"ok": False, "error_code": code, "description": "Fehler"}
        inhalt = json.dumps(antwort).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(inhalt)))
        self.end_headers()
        self.wfile.write(inhalt)


class Mitschrift(logging.Handler):
    def __init__(self):
        super().__init__()
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append(self.format(record))


class Stoerung(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Gegenstelle)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:%d" % self.server.server_address[1]
        self.addCleanup(setattr, telegram, "BASIS", alt)
        Gegenstelle.code, Gegenstelle.webhook, Gegenstelle.aufrufe = {}, {}, []
        self.log = Mitschrift()
        logging.getLogger().addHandler(self.log)
        self.addCleanup(logging.getLogger().removeHandler, self.log)
        ordner = tempfile.mkdtemp(prefix="ff-tgs-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 18, 15, 0)))
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))

    def an(self, **mehr):
        self.hub.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": [{"id": 111, "name": "Papa"}], **mehr}})

    def warte(self, bedingung, sekunden=12):
        ende = time.time() + sekunden
        while time.time() < ende:
            if bedingung():
                return
            time.sleep(0.05)
        self.fail("nicht eingetreten: %s" % self.hub.telegram.stoerungen())

    def kein_token(self):
        for t in (TOKEN, ELTERN):
            self.assertNotIn(t, json.dumps(self.hub.telegram.stoerungen()) + "\n".join(self.log.zeilen))
        self.assertNotIn("deleteWebhook", Gegenstelle.aufrufe)
        self.assertNotIn("setWebhook", Gegenstelle.aufrufe)

    def test_fremder_server_beim_eltern_bot(self):
        Gegenstelle.code = {ELTERN: 409}
        Gegenstelle.webhook = {ELTERN: "https://bots.example.org:8443/hook/%s?x=1" % ELTERN}
        self.an(eltern_token=ELTERN)
        self.warte(lambda: self.hub.telegram.stoerungen())
        self.assertEqual(self.hub.telegram.stoerungen(), {"eltern": {"grund": "webhook", "server": "bots.example.org"}})
        self.assertEqual(self.hub.eltern_daten()["telegram_stoerung"], self.hub.telegram.stoerungen())
        self.kein_token()
        Gegenstelle.code, Gegenstelle.webhook = {}, {}                   # am anderen Dienst getrennt: verschwindet von selbst
        self.warte(lambda: not self.hub.telegram.stoerungen())

    def test_zweites_geraet_erst_nach_mehreren_malen(self):
        """Nach einem Neustart läuft die alte Abfrage noch kurz weiter - ein einzelner 409 ist keine Störung."""
        t, fehler = self.hub.telegram, OSError()
        fehler.code = 409
        t._fremder_server = lambda: ""
        for _ in range(3):
            t._abruf_fehler(fehler)
        self.assertEqual(t.stoerungen(), {})
        t._abruf_fehler(fehler)
        self.assertEqual(t.stoerungen(), {"familie": {"grund": "doppelt", "server": ""}})
        t._abruf_ging()
        self.assertEqual(t.stoerungen(), {})

    def test_token_gilt_nicht(self):
        Gegenstelle.code = {TOKEN: 401}
        self.an()
        self.warte(lambda: self.hub.telegram.stoerungen())
        self.assertEqual(self.hub.telegram.stoerungen(), {"familie": {"grund": "token", "server": ""}})
        self.kein_token()

    def test_jetzt_pruefen(self):
        with self.assertRaises(ValueError):
            self.hub.telegram.verbindung_pruefen()
        self.an()
        self.assertEqual(self.hub.telegram.verbindung_pruefen(), {"stoerungen": {}, "nicht_erreicht": []})
        Gegenstelle.webhook = {TOKEN: "https://bots.example.org/%s" % TOKEN}
        self.assertEqual(self.hub.telegram.verbindung_pruefen()["stoerungen"], {"familie": {"grund": "webhook", "server": "bots.example.org"}})
        self.kein_token()


if __name__ == "__main__":
    unittest.main()
