"""8.0.205: Die Eltern geben Franzi eine Laune vor (z. B. „Kein Bock“ wie das Kind) - sie überstimmt die berechnete Stimmung,
läuft von selbst ab. Kein Bock: Ball nie, Pflege erst beim 5. Bitten, Streicheln beim 2."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi as fm  # noqa: E402
from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 14, 15, 0)
EINST = fm.einstellungen({"aktiv": True})


class Laune(unittest.TestCase):
    def test_ueberstimmt_und_laeuft_ab(self):
        z = fm.laune_setzen(fm.neu(JETZT), JETZT, "bockig", 30)
        self.assertEqual(fm.stimmung(z, JETZT), "bockig")
        self.assertEqual(fm.fuer_tv(EINST, z, JETZT, 0)["laune"], "bockig")
        self.assertIn(fm.fuer_tv(EINST, z, JETZT, 0)["satz"], (fm.SAETZE["bockig"],) + fm.MEHR_SAETZE["bockig"])
        spaeter = JETZT + timedelta(minutes=31)
        self.assertNotEqual(fm.stimmung(z, spaeter), "bockig")
        self.assertIsNone(fm.laune_info(z, spaeter)["art"])

    def test_beenden_und_fehler(self):
        z = fm.laune_setzen(fm.neu(JETZT), JETZT, "traurig", 60)
        self.assertEqual(fm.laune_info(z, JETZT)["art"], "traurig")
        z = fm.laune_setzen(z, JETZT, "", None)
        self.assertIsNone(fm.laune(z, JETZT))
        for art, minuten in (("wuetend", 30), ("bockig", 2), ("bockig", 2000), ("bockig", "viel")):
            with self.assertRaises(ValueError):
                fm.laune_setzen(fm.neu(JETZT), JETZT, art, minuten)

    def test_jede_laune_hat_saetze(self):
        for art, _, _ in fm.LAUNEN:
            self.assertIn(art, fm.SAETZE, art)

    def test_bockig_viermal_nein_dann_na_gut(self):
        z = fm.laune_setzen(fm.neu(JETZT), JETZT, "bockig", 60)
        z["werte"]["hunger"] = 10.0
        for _ in range(4):
            z = fm.pflegen(EINST, z, JETZT, "schlafen")
            self.assertEqual(z["reaktion"]["gesicht"], "grummelig")
            self.assertEqual(z["werte"]["hunger"], 10.0)
        vorher = z["werte"]["energie"]
        z = fm.pflegen(EINST, z, JETZT, "schlafen")
        self.assertIn("Na gut", z["reaktion"]["text"])
        self.assertGreater(z["werte"]["energie"], vorher)

    def test_streicheln_beim_zweiten_mal(self):
        z = fm.laune_setzen(fm.neu(JETZT), JETZT, "bockig", 60)
        z["werte"]["glueck"] = 20.0
        z = fm.pflegen(EINST, z, JETZT, "streicheln")
        self.assertEqual(z["werte"]["glueck"], 20.0)
        z = fm.pflegen(EINST, z, JETZT, "streicheln")
        self.assertIn("Na gut", z["reaktion"]["text"])
        self.assertGreater(z["werte"]["glueck"], 20.0)

    def test_ball_nie(self):
        z = fm.laune_setzen(fm.neu(JETZT), JETZT, "bockig", 60)
        z["besitz"].append("spielzeug-ball")
        z["werte"]["glueck"] = 20.0
        for _ in range(8):
            z = fm.pflegen(EINST, z, JETZT, "ball")
        self.assertEqual(z["werte"]["glueck"], 20.0)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternKarte(unittest.TestCase):
    def test_bockig_setzen_und_beenden(self):
        ordner = tempfile.mkdtemp(prefix="ff-80205-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": True}, "franzi": {"aktiv": True}})
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            q = b.new_page(viewport={"width": 390, "height": 844})
            fehler = []
            q.on("pageerror", lambda e: fehler.append(str(e)))
            q.goto("http://127.0.0.1:%d/" % server.server_address[1])
            q.fill(".eh-pin", "482913")
            q.click("text=Anmelden")
            q.wait_for_selector(".eh-leiste, .eh-menue")
            q.evaluate("location.hash='#franzi/franzi'")
            q.wait_for_selector("text=Franzis Laune")
            karte = q.locator(".eh-karte", has_text="Franzis Laune").first
            karte.locator("select").select_option("30")
            karte.locator("button", has_text="Kein Bock").click()
            q.wait_for_selector("text=Franzis Laune: Kein Bock")
            self.assertEqual(hub.franzi_laune()["art"], "bockig")
            self.assertEqual(hub.franzi_zustand["laune"]["bis"], (JETZT + timedelta(minutes=30)).isoformat(timespec="seconds"))
            karte.locator("button", has_text="Wieder normale Laune").click()
            q.wait_for_selector("text=Franzi hat ihre eigene Laune (aus")
            self.assertIsNone(hub.franzi_laune()["art"])
            self.assertEqual(fehler, [])
            b.close()


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def test_tanzen_geht_nicht(self):
        ordner = tempfile.mkdtemp(prefix="ff-80205-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.einstellungen["franzi"] = {"aktiv": True}
        hub.franzi_stand(besuch=True)
        hub.franzi_zustand["besitz"].append("spielzeug-musikbox")
        hub.franzi_laune_setzen("bockig", 60)
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto("http://127.0.0.1:%d/#spiel-franzi" % srv.server_address[1])
            s.wait_for_selector(".fz-raum")
            s.wait_for_timeout(700)
            for _ in range(12):
                if s.locator(".gewaehlt:has-text('Musik & tanzen')").count():
                    break
                s.keyboard.press("ArrowUp")
                s.wait_for_timeout(80)
            for _ in range(3):
                s.keyboard.press("Enter")
                s.wait_for_timeout(150)
            self.assertEqual(s.locator(".gewaehlt:has-text('Alles zufällig')").count(), 0, "kein Tanz-Menü")
            self.assertEqual(s.locator(".fz-raum .franzi-froh, .fz-raum .franzi-jubel").count(), 0, "im Zimmer kein frohes Gesicht")
            blase = s.locator(".fz-blase").inner_text()
            self.assertTrue(any(x.split("!")[0].split(".")[0] in blase for x in ("Spielen? Kein Bock", "Pfff, langweilig", "Nö. Heute nicht")), blase)
            self.assertEqual(fehler, [])
            b.close()


    def test_kopf_oben_grummelig(self):
        """Sebastian 14.12.: „sie grinst oben auf dem TV, wenn sie bockig ist“ - Kopf und Spruch folgen der Laune."""
        ordner = tempfile.mkdtemp(prefix="ff-80205-kopf-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.einstellungen["franzi"] = {"aktiv": True}
        hub.franzi_stand(besuch=True)
        hub.franzi_laune_setzen("bockig", 60)
        self.assertIn(hub.franzi_stand()["spruch"]["text"], (fm.SAETZE["bockig"],) + fm.MEHR_SAETZE["bockig"])
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1280, "height": 720})
            s.clock.install(time=JETZT)     # 8.0.231: Browser-Uhr wie der Server (nachts zeigt der Kopf sonst den Schlaf)
            s.goto("http://127.0.0.1:%d/" % srv.server_address[1])
            s.wait_for_selector("#franzi-kopf .franzi-grummelig", timeout=15000)
            b.close()


if __name__ == "__main__":
    unittest.main()
