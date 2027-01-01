"""8.0.87: Funkel-Sterne (Schoner, Nachtruhe, Sperre, Auszeit) ohne Dauer-Animation - einzeln und kurz."""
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
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Css(unittest.TestCase):
    def test_keine_dauer_animation(self):
        with open(os.path.join(REPO, "web", "css", "start.css"), encoding="utf-8") as f:
            css = f.read()
        regel = css[css.index(".funkeln i {"):css.index("}", css.index(".funkeln i {"))]
        self.assertNotIn("infinite", regel)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Schoner(unittest.TestCase):
    def test_hoechstens_ein_stern_kein_layout(self):
        ordner = tempfile.mkdtemp(prefix="ff-8087-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            p.on("pageerror", lambda e: fehler.append(str(e)))
            p.clock.set_fixed_time(datetime(2026, 12, 5, 15))       # 9.3.2: am 31.12. zählt sonst der Silvester-Countdown mit
            p.goto(URL + "/#schoner")
            p.wait_for_selector("#schoner .funkeln i")
            p.wait_for_timeout(1500)
            c = p.context.new_cdp_session(p)
            c.send("Performance.enable")
            vorher = {x["name"]: x["value"] for x in c.send("Performance.getMetrics")["metrics"]}
            laufend, gesehen = [], 0
            for _ in range(12):
                p.wait_for_timeout(500)
                n = p.evaluate("document.getAnimations().filter(a => a.playState === 'running').length")
                laufend.append(n)
                gesehen += n
            nachher = {x["name"]: x["value"] for x in c.send("Performance.getMetrics")["metrics"]}
            self.assertLessEqual(max(laufend), 1, laufend)
            self.assertGreater(gesehen, 0, "die Sterne leuchten weiterhin ab und zu auf")
            self.assertLessEqual(sum(laufend), 7, laufend)                    # meist steht alles still
            self.assertEqual(nachher["LayoutCount"] - vorher["LayoutCount"], 0)
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
