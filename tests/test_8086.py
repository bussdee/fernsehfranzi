"""8.0.86: Eltern → Franzi ansehen und testen: gewachsene Franzi (Körper v2) passt mit Hut ins Fenster."""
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

from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Fenster(unittest.TestCase):
    def test_mit_hut_im_fenster(self):
        ordner = tempfile.mkdtemp(prefix="ff-8086-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 4, 15)))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": True}, "franzi": {"aktiv": True}})
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            for vp in ({"width": 1366, "height": 900}, {"width": 390, "height": 844}):
                q = b.new_page(viewport=vp)
                q.goto("http://127.0.0.1:%d/" % server.server_address[1])
                q.fill(".eh-pin", "482913")
                q.click("text=Anmelden")
                q.wait_for_selector(".eh-leiste, .eh-menue")
                q.evaluate("location.hash='#franzi/franzitest'")
                q.wait_for_selector(".eh-ft-buehne")
                karte = q.locator(".eh-ft-buehne").locator("xpath=ancestor::*[contains(@class,'eh-karte')]")
                for groesse in ("", "1"):                     # 8.0.113: nur noch einmal gewachsen
                    karte.locator("select").nth(3).select_option(groesse)
                    for hut in ("krone", "zauberhut"):
                        chip = q.locator(".eh-chips .eh-chip", has_text=hut).first
                        chip.click()
                        q.wait_for_timeout(300)
                        # Bühne gegen alle gezeichneten Teile der Figur (auch den Hut)
                        r = q.evaluate("""() => { const b = document.querySelector('.eh-ft-buehne').getBoundingClientRect();
                            const teile = [...document.querySelectorAll('.eh-ft-figur, .eh-ft-figur *')].map(x => x.getBoundingClientRect()).filter(x => x.height > 0);
                            return [b.top, b.bottom, Math.min(...teile.map(x => x.top)), Math.max(...teile.map(x => x.bottom))]; }""")
                        self.assertGreaterEqual(r[2], r[0] - 1, "Hut ragt oben heraus (Größe %s, %s, %s)" % (groesse, hut, vp))
                        self.assertLessEqual(r[3], r[1] + 1)
                        chip.click()                                                    # wieder ausziehen
                q.close()
            b.close()


if __name__ == "__main__":
    unittest.main()
