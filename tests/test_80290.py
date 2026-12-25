"""8.0.290: Ansicht „Studio (für Große)“ - Cockpit (Uhr, Kalender, Mein Tag, Vorfreude) neben ruhigeren Kacheln;
nur Ansichten anbieten, die die Startseite wirklich zeigt; einmalige Übernahme für gespeicherte Auswahlen.

Historie: entstanden mit 8.0.290.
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
from fernsehfranzi import design, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Server(unittest.TestCase):
    def test_nur_wirksame_ansichten(self):
        jetzt = datetime(2026, 12, 22, 16)
        st = design.fuer_startseite({}, {"ansicht": "seitenleiste"}, jetzt)
        self.assertEqual([a["id"] for a in st["ansichten"]][:2], ["konsole", "studio"])   # dahinter Kino, Bühne
        self.assertEqual(st["ansicht"], "konsole")                                    # alte Wahl zeigt die Konsole
        self.assertEqual(design.fuer_startseite({}, {"ansicht": "studio"}, jetzt)["ansicht"], "studio")
        self.assertEqual(design.fuer_startseite({"ansichten": ["konsole"]}, {"ansicht": "studio"}, jetzt)["ansicht"], "konsole")
        design.pruefe({"ansichten": ["konsole", "seitenleiste", "studio"]})            # alte Werte bleiben gültig

    def test_uebernahme_einmal(self):
        einst = {"design": {"ansichten": ["konsole", "seitenleiste", "karussell"]}, "migration_8031": True}
        self.assertTrue(design.migriere(einst))
        self.assertIn("studio", einst["design"]["ansichten"])
        einst["design"]["ansichten"] = ["konsole", "seitenleiste", "karussell"]          # Eltern nehmen es wieder weg
        design.migriere(einst)
        self.assertNotIn("studio", einst["design"]["ansichten"])
        nur = {"design": {"ansichten": ["konsole"]}, "migration_8031": True}
        design.migriere(nur)
        self.assertEqual(nur["design"]["ansichten"], ["konsole"])                        # bewusste Auswahl bleibt


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_cockpit_und_umschalten(self):
        ordner = tempfile.mkdtemp(prefix="ff-studio-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16, 0)))
        hub.kalender_eltern_speichern({"titel": "Bass-Unterricht", "datum": "2026-12-23", "zeit": "15:00", "symbol": "🎸"})
        # „heute“ rechnet der Browser mit der echten Uhr - deshalb zuletzt = jetzt (nicht die Test-Uhr des Hubs)
        hub.retro_spiele = lambda: [{"name": "Super Mario World", "system": "snes", "rom": "smw.sfc", "zuletzt": datetime.now().strftime("%Y%m%dT%H%M%S"), "favorit": False,
                                     "anzahl": 3}]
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
            s.wait_for_selector(".kachel")
            self.assertEqual(s.evaluate("document.body.dataset.ansicht"), "konsole")
            self.assertEqual(s.locator("#studio").count(), 0)
            s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-gestalten')")
            s.locator("[data-id=spiel-gestalten]").click()
            s.wait_for_selector(".gestalten-zeile")
            s.keyboard.press("ArrowDown")                                       # Zeile „Ansicht“
            s.keyboard.press("ArrowRight")                                      # Konsole -> Studio
            s.wait_for_function("document.body.dataset.ansicht === 'studio'")
            s.wait_for_function("() => (document.getElementById('st-vorfreude')?.innerText || '').includes('Weihnachten')")
            self.assertIn("Bass-Unterricht", s.inner_text("#st-heute"))
            s.wait_for_function("() => (document.getElementById('st-retro')?.innerText || '').includes('Super Mario World')")
            self.assertIn("heute", s.inner_text("#st-retro"))
            self.assertIn("Studio", s.inner_text(".gestalten"))
            s.keyboard.press("Escape")
            s.wait_for_selector("#studio")
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "ansicht-studio-test.png"))
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(hub.einstellungen["startseite"]["ansicht"], "studio")


if __name__ == "__main__":
    unittest.main()
