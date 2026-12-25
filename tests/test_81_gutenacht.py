"""8.1: Gute Nacht - längerer Sleep-Timer vor freien Tagen (Fr, Sa, vor Ferien), Einschlaf-Protokoll für die Eltern.

Historie: entstanden mit 8.1.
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
from fernsehfranzi import web  # noqa: E402
from test_hoerbuch import hoerbuch_app  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DIENSTAG_ABEND = datetime(2026, 11, 17, 20, 0)
FREITAG_ABEND = datetime(2026, 11, 20, 20, 0)


def mit_gute_nacht(hub):
    apps = [a for a in hub.eltern_daten()["apps"] if a["id"] != "gute-nacht"] + [hoerbuch_app("http://127.0.0.1:9/share/AbCd1234")]
    hub.katalog_aendern(apps)
    return hub


class Timer(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-gn-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(DIENSTAG_ABEND)
        self.hub = mit_gute_nacht(neuer_hub(self.ordner, self.uhr))
        f = self.hub.familie.einstellungen()
        f["hoerbuch"] = {"schlaf_max_min": 30, "schlaf_max_min_frei": 90}
        self.hub.einstellungen_aendern({"familie": f})

    def test_vor_freien_tagen_laenger(self):
        ma = self.hub.medienarchiv
        self.assertEqual(ma.schlaf_max_min(DIENSTAG_ABEND), 30)
        self.assertEqual(ma.schlaf_max_min(FREITAG_ABEND), 90)
        self.assertEqual(ma.schlaf_max_min(datetime(2026, 11, 21, 0, 30)), 90)            # nach Mitternacht: Freitagabend
        self.assertEqual(ma.schlaf_max_min(datetime(2026, 11, 22, 20, 0)), 30)            # Sonntagabend: Montag Schule

    def test_falscher_wert(self):
        f = self.hub.familie.einstellungen()
        f["hoerbuch"] = {"schlaf_max_min": 30, "schlaf_max_min_frei": 500}
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"familie": f})

    def test_protokoll_und_schnitt(self):
        ma = self.hub.medienarchiv
        for start, ende in ((datetime(2026, 11, 17, 20, 0), datetime(2026, 11, 17, 20, 40)),
                            (datetime(2026, 11, 18, 23, 30), datetime(2026, 11, 19, 0, 20))):
            self.uhr.jetzt = start
            self.hub.hoerbuch_stand("gute-nacht", "Bibi", "Bibi/Folge 3.mp3", 10, spielt=True)
            self.uhr.jetzt = ende
            ma.schlaf_merken("ende")
        self.uhr.jetzt = datetime(2026, 11, 19, 14, 0)
        ma.schlaf_merken("ende")                                                          # tagsüber: nicht gezählt
        p = ma.schlaf_protokoll()
        self.assertEqual([n["nacht"] for n in p["naechte"]], ["2026-11-18", "2026-11-17"])
        self.assertEqual((p["naechte"][0]["start"], p["naechte"][0]["ende"], p["naechte"][0]["titel"]), ("23:30", "00:20", "Folge 3"))
        self.assertEqual(p["schnitt_ende"], "22:30")                                     # (20:40 + 24:20) / 2


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternSeite(unittest.TestCase):
    def test_protokoll_und_auswahl(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-gn-e-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(DIENSTAG_ABEND)
        hub = mit_gute_nacht(neuer_hub(ordner, uhr))
        hub.hoerbuch_stand("gute-nacht", "Bibi", "Bibi/Folge 3.mp3", 10, spielt=True)
        uhr.jetzt = datetime(2026, 11, 17, 20, 35)
        hub.medienarchiv.schlaf_merken("ende")
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:%d/" % srv.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url)
            s.fill(".eh-pin", "482913")
            s.click("button:has-text('Anmelden')")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#medien/gutenacht")
            s.wait_for_selector("text=Einschlafen")
            text = s.inner_text("main")
            self.assertIn("20:00 – 20:35", text)
            self.assertIn("Folge 3", text)
            self.assertIn("vor freien Tagen", text)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
