"""8.0.6: Musikbox wie die Musik-Seite - Künstler → Alben → Lieder (vorher: „Hier sind keine Lieder“ bei Künstler-Ordnern)."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
import test_hoerbuch  # noqa: E402
from test_hoerbuch import starte_attrappe, wav  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

# 8.0.37: Die Geschichte des Tages öffnet sich als Karte und fängt Tasten ab - diese älteren Tests prüfen anderes.
from unittest import mock as _mock  # noqa: E402
from fernsehfranzi import franzi as _franzi_8037  # noqa: E402
from testport import PORT, URL  # noqa: E402
_OHNE_GESCHICHTE = _mock.patch.object(_franzi_8037, "geschichte_heute", lambda z, jetzt: False)


def setUpModule():
    _OHNE_GESCHICHTE.start()


def tearDownModule():
    _OHNE_GESCHICHTE.stop()



class Musikbox(unittest.TestCase):
    def test_kuenstler_album_lied(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("kein Playwright")
        from fernsehfranzi import web
        from test_spiele_wie_am_geraet import port_frei
        if not port_frei(PORT):
            self.skipTest("Port %d belegt" % PORT)
        test_hoerbuch.BAUM["Die Band"] = {"Erstes Album": {"01 Lied Eins.wav": wav(), "02 Lied Zwei.wav": wav()},
                                          "Zweites Album": {"01 Anderes Lied.wav": wav()}}
        self.addCleanup(test_hoerbuch.BAUM.pop, "Die Band")
        att, link = starte_attrappe()
        self.addCleanup(att.shutdown)
        ordner = tempfile.mkdtemp(prefix="ff-806-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 30, 15)))
        hub.einstellungen["franzi"] = {"aktiv": True}
        hub.einstellungen_aendern({"archiv": {"musik": {"ordner": link, "freigaben": {"Die Band": {}}}}})
        hub.franzi_stand(besuch=True)
        hub.franzi_zustand["besitz"].append("spielzeug-musikbox")
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            s = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-franzi")
            s.wait_for_selector(".fz-raum")
            s.wait_for_timeout(700)
            for _ in range(12):
                if s.locator(".gewaehlt:has-text('Musik & tanzen')").count():
                    break
                s.keyboard.press("ArrowUp")
                s.wait_for_timeout(80)
            s.keyboard.press("Enter")
            s.wait_for_selector(".gewaehlt:has-text('Alles zufällig')")
            s.keyboard.press("ArrowDown"); s.keyboard.press("Enter")          # 📁 Die Band → hinein
            s.wait_for_selector(".gewaehlt:has-text('Alle Lieder von Die Band')")
            self.assertEqual(s.locator("text=Erstes Album").count(), 1)
            s.keyboard.press("ArrowDown"); s.keyboard.press("Enter")          # Erstes Album → abspielen
            s.wait_for_selector(".fz-tanzt .fz-tanz-haltung.an")
            self.assertIn("Lied Eins", s.inner_text(".fz-raum"))
            self.assertEqual(fehler, [])
            b.close()


class Videos(unittest.TestCase):
    def test_ordner_als_reihe_mit_videos(self):
        """8.0.6: Ein Kategorie-Ordner (Filme ohne Folgen-Nummern) wird eine Reihe mit seinen Videos; Serien bleiben Karten."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("kein Playwright")
        from fernsehfranzi import web
        from test_spiele_wie_am_geraet import port_frei
        if not port_frei(PORT):
            self.skipTest("Port %d belegt" % PORT)
        alt = dict(test_hoerbuch.BAUM)
        test_hoerbuch.BAUM.clear()
        test_hoerbuch.BAUM.update({"Kinderfilme": {"Der Löwe.webm": wav(), "Die Biene.webm": wav(), "Das Boot.webm": wav()},
                                   "Serie": {"Folge 1.webm": wav(), "Folge 2.webm": wav()}})
        self.addCleanup(lambda: (test_hoerbuch.BAUM.clear(), test_hoerbuch.BAUM.update(alt)))
        att, link = starte_attrappe()
        self.addCleanup(att.shutdown)
        ordner = tempfile.mkdtemp(prefix="ff-806v-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 30, 15)))
        hub.katalog_aendern(hub.eltern_daten()["apps"] + [{"id": "filme", "name": "Filme", "typ": "video", "start": link,
            "zeit": "zaehlt", "sperr_erlaubt": [], "eingabe": "tasten", "domains": [], "aktiv": True, "symbol": "film"}])
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            s.goto(URL + "/")
            s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('filme')")
            s.click(".kachel[data-id=filme]")
            s.wait_for_selector(".st-reihe:has-text('Kinderfilme') .st-karte")
            self.assertEqual(s.locator(".st-reihe:has-text('Kinderfilme') .st-karte").count(), 3)
            self.assertEqual(s.locator(".st-reihe:has-text('Weitere Filme') .st-karte:has-text('Serie')").count(), 1)
            b.close()


if __name__ == "__main__":
    unittest.main()
