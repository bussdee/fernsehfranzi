"""8.0.167: „Am Fernseher testen“ - der Bildschirmschoner-Test bleibt auch in der Nachtruhe stehen."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class SchonerNachts(unittest.TestCase):
    def test_schoner_test_in_der_nachtruhe(self):
        ordner = tempfile.mkdtemp(prefix="ff-8167-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 9, 22, 22)))          # Nachtruhe läuft
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1920, "height": 1080})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#schoner")
            seite.wait_for_selector("#schoner", timeout=8000)
            seite.wait_for_timeout(5000)                                     # mehrere Status-Runden mit Nachtruhe
            self.assertEqual(seite.locator("#schoner").count(), 1)
            self.assertEqual(fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
