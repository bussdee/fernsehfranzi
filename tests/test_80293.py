"""8.0.293: Reaktionen vom Fernseher - das Kind reagiert mit einem Emoji auf die letzte Nachricht eines Kontakts.

Historie: entstanden mit 8.0.293.
"""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import telegram, web  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TG = {"aktiv": True, "token": TOKEN, "chats": [{"id": 111, "name": "Papa"},
                                               {"id": 333, "name": "Oma", "eltern": False, "darf_schreiben": True},
                                               {"id": 444, "name": "Lena", "eltern": False, "darf_schreiben": False}]}


class Reaktionen(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-80293-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 22, 16)))
        self.hub.einstellungen_aendern({"telegram": TG})
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.hub.telegram._halt.set()
        self.aufrufe = []
        self.hub.telegram._aufruf = lambda m, d, timeout=40: self.aufrufe.append((m, d)) or True
        self.hub.telegram.melde_eltern = lambda *a, **k: []
        self.hub.familie.nachricht = lambda *a, **k: None

    def test_auf_letzte_nachricht(self):
        t = self.hub.telegram
        t.empfangen({"chat": {"id": 333}, "message_id": 7, "text": "Hallo Schatz"})
        t.empfangen({"chat": {"id": 333}, "message_id": 9, "text": "Frohe Weihnachten!"})
        vorher = t.zaehler_heute()[0]
        self.assertIn("🎄 an Oma", t.reagieren(333, "🎄"))
        self.assertEqual(self.aufrufe[-1], ("setMessageReaction", {"chat_id": 333, "message_id": 9, "reaction": [{"type": "emoji", "emoji": "🎄"}]}))
        self.assertEqual(t.zaehler_heute()[0], vorher)                                # zählt nicht als Nachricht
        g = next(x for x in t.gespraeche_fuer_tv() if x["id"] == 333)
        self.assertEqual(g["nachrichten"][-1]["reaktion"], "🎄")
        self.assertIn("🎄", t.fuer_tv()["reaktionen"])

    def test_grenzen(self):
        t = self.hub.telegram
        t.empfangen({"chat": {"id": 444}, "message_id": 3, "text": "Hi"})
        for chat, emoji in ((444, "👍"), (333, "👍"), (333, "💩"), (999, "👍")):
            with self.assertRaises(ValueError, msg=(chat, emoji)):
                t.reagieren(chat, emoji)                                            # Lena: darf nicht · Oma: keine Nachricht · 💩 nicht erlaubt


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class MeinTagKalender(unittest.TestCase):
    def test_streifen_mit_dem_heutigen_tag(self):
        ordner = tempfile.mkdtemp(prefix="ff-80293-mt-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 21, 16, 0)))           # Montag nachmittags (keine Erinnerung offen)
        hub.einstellungen_aendern({"meintag": LISTE})
        hub.kalender_eltern_speichern({"titel": "Bass-Unterricht", "datum": "2026-12-21", "zeit": "20:00", "symbol": "🎸"})
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_selector(".kachel")
            seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-meintag')")
            seite.click("[data-id=spiel-meintag]")
            seite.wait_for_selector(".mt-kalender")
            self.assertIn("20:00 🎸 Bass-Unterricht", seite.inner_text(".mt-kalender"))
            seite.keyboard.press("ArrowRight")                                  # andere Liste: Streifen bleibt
            seite.wait_for_timeout(300)
            self.assertEqual(seite.locator(".mt-kalender").count(), 1)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
