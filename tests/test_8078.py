"""8.0.78: Ist Franzi an, steht sie vorne in „Meine Lieblinge“ (ohne Ziffer) und zeigt, was sie braucht."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi as franzi_mod, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FOTOS = os.path.join(REPO, ".local", "bildschirm", "8078")
OHNE_GESCHICHTE = mock.patch.object(franzi_mod, "geschichte_heute", lambda z, jetzt: False)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Zuhause(unittest.TestCase):
    def setUp(self):
        OHNE_GESCHICHTE.start()
        self.addCleanup(OHNE_GESCHICHTE.stop)
        self.ordner = tempfile.mkdtemp(prefix="ff-8078-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 5, 15, 0))
        self.hub = neuer_hub(self.ordner, self.uhr)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.hub.einstellungen["startseite"] = {"lieblinge": ["spiel-steine", "spiel-labyrinth"], "thema": "huegel"}

    def franzi_an(self, hunger=None):
        self.hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 30, "preise": {}, "angebote": []}
        z, _ = franzi_mod.besuch(franzi_mod.einstellungen({"aktiv": True}), {}, self.uhr())
        if hunger is not None:
            z["werte"]["hunger"] = hunger
        self.hub.franzi_zustand = z

    def lieblinge(self, seite):
        return seite.evaluate("""() => [...document.querySelectorAll('.zeile-kacheln.lieblinge .kachel')]
            .map(k => [k.dataset.id, (k.querySelector('.taste')?.textContent || ''), (k.querySelector('.zusatz')?.textContent || '')])""")

    def test_franzi_vorne_ohne_ziffer(self):
        self.franzi_an(hunger=3.0)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_selector('.zeile-kacheln.lieblinge .kachel[data-id="spiel-franzi"]')
            seite.wait_for_timeout(5500)                                    # Kopf-Franzi holt die Lage
            liste = self.lieblinge(seite)
            self.assertEqual([x[0] for x in liste], ["spiel-franzi", "spiel-steine", "spiel-labyrinth"])
            self.assertEqual([x[1] for x in liste], ["", "1", "2"])
            self.assertEqual(liste[0][2], "hat Hunger")
            os.makedirs(FOTOS, exist_ok=True)
            seite.screenshot(path=os.path.join(FOTOS, "zuhause-franzi-1280.png"))
            seite.keyboard.press("1")                                      # Ziffer 1 = erster echter Liebling
            seite.wait_for_selector(".overlay")
            self.assertEqual(seite.evaluate("FernsehFranzi.zustand.overlay.id"), "spiel-steine")
            seite.keyboard.press("Escape")
            seite.wait_for_timeout(400)
            seite.evaluate("FernsehFranzi.zuhause()")
            seite.wait_for_timeout(300)
            seite.keyboard.press("Home")
            seite.keyboard.press("Enter")                                  # erste Kachel = Franzi
            seite.wait_for_selector(".fz-raum", timeout=15000)
            self.assertEqual(fehler, [])
            b.close()

    def test_ohne_franzi_keine_kachel(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            seite.goto(URL + "/")
            seite.wait_for_selector(".zeile-kacheln.lieblinge .kachel")
            seite.wait_for_timeout(800)
            self.assertEqual([x[0] for x in self.lieblinge(seite)], ["spiel-steine", "spiel-labyrinth"])
            b.close()

    def test_auf_reise_keine_kachel(self):
        self.franzi_an()
        z = franzi_mod.reise_starten(self.hub.franzi(), self.hub.franzi_zustand, self.uhr())
        self.hub.franzi_zustand, _ = franzi_mod.besuch(self.hub.franzi(), z, self.uhr())      # beim Besuch geht sie los
        self.assertTrue(self.hub.franzi_zustand.get("abenteuer"))
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1920, "height": 1080})
            seite.goto(URL + "/")
            seite.wait_for_selector(".zeile-kacheln.lieblinge .kachel")
            seite.wait_for_timeout(1200)
            self.assertNotIn("spiel-franzi", [x[0] for x in self.lieblinge(seite)])
            b.close()


if __name__ == "__main__":
    unittest.main()
