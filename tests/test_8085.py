"""8.0.85: Klang-Ordner je Art erscheinen auch bei Timer-Liedern, Routine-, Erinnerungs-, Schul- und Nachrichtenklängen."""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import meintag, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (Eltern-Seite in Modulen)

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
JS = os.path.join(REPO, "web", "js", "eltern-handy.js")


class Quelltext(unittest.TestCase):
    def test_jede_klangwahl_hat_eine_art(self):
        text = eltern_seite()
        aufrufe = [m.start() for m in re.finditer(r"klangWahl\(", text) if not text[m.start() - 9:m.start()].endswith("function ")]
        for pos in aufrufe:
            self.assertIn("art:", text[pos:pos + 320], "klangWahl ohne art: %s" % text[pos:pos + 80])

    def test_server_nimmt_timer_ordner_an(self):
        meintag.lied_pruefen("eigen@timer:zaehne-putzen.mp3", "Test")      # kein Fehler


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Auswahl(unittest.TestCase):
    def test_timer_ordner_in_der_lied_auswahl(self):
        ordner = tempfile.mkdtemp(prefix="ff-8085-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        hub.einstellungen["klaenge"] = {"ordner": "", "ordner_arten": {"timer": "https://dateien.example/share/abc"}}
        hub.einstellungen["meintag"] = {"aktiv": True, "routinen": [{"nr": 1, "name": "Abend", "symbol": "🌙", "zeit": "19:00", "fertig": "19:45",
                                        "tage": [0, 1, 2, 3, 4, 5, 6], "schritte": [{"text": "Zähne putzen", "symbol": "🦷", "timer": 120}]}]}
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1366, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            # Ordner-Inhalt der Freigabe nachstellen (kein echter FileBrowser im Test)
            seite.route("**/api/eltern/klaenge-eigen?art=timer", lambda r: r.fulfill(content_type="application/json", body=json.dumps(
                {"klaenge": [{"id": "eigen@timer:zahnputz-song.mp3", "name": "zahnputz-song.mp3"},
                             {"id": "eigen@timer:aufraeum-song.mp3", "name": "aufraeum-song.mp3"}]})))
            seite.goto("http://127.0.0.1:%d/" % server.server_address[1])
            seite.fill(".eh-pin", PIN)
            seite.click("text=Anmelden")
            seite.wait_for_selector(".eh-leiste, .eh-menue")
            seite.evaluate("location.hash = '#meintag/meintag'")
            seite.wait_for_function("() => [...document.querySelectorAll('optgroup')].some(g => g.label.includes('Timer'))", timeout=10000)
            optionen = seite.evaluate("""() => [...document.querySelectorAll('optgroup')].filter(g => g.label.includes('Timer'))
                .flatMap(g => [...g.querySelectorAll('option')].map(o => o.value))""")
            self.assertIn("eigen@timer:zahnputz-song.mp3", optionen)
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
