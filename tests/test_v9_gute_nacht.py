"""v9: Gute Nacht - „Weiter, wo du warst“, sanftes Leiserwerden am Ende, längere Hörzeit vor freien Tagen."""
import json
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
from test_hoerbuch import hoerbuch_app, starte_attrappe  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DIENSTAG, FREITAG = datetime(2026, 11, 17, 20, 0), datetime(2026, 11, 20, 20, 0)
# Der Player hält sein Audio-Element für sich: hier wird es mitgeschrieben (Lautstärke bei jeder Änderung)
MITHOEREN = """window.__ffHoerbuch = %s; window.laut = [];
const Echt = window.Audio; window.Audio = function (...a) { const x = new Echt(...a); window.spieler = x;
  x.addEventListener('volumechange', () => window.laut.push(x.volume)); return x; };"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9-gn-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        attrappe, start = starte_attrappe()
        self.addCleanup(attrappe.shutdown)
        self.uhr = Uhr(DIENSTAG)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.katalog_aendern([hoerbuch_app(start)])

    def einstellen(self, **hoerbuch):
        f = self.hub.familie.einstellungen()
        f["hoerbuch"] = hoerbuch
        self.hub.einstellungen_aendern({"familie": f})

    def seite(self, zeiten=None):
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        s = self.browser.new_page(viewport={"width": 1280, "height": 720}, bypass_csp=True)
        self.addCleanup(s.close)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.add_init_script(MITHOEREN % json.dumps(zeiten or {}))
        s.goto("http://127.0.0.1:%d/#gute-nacht" % server.server_address[1])
        s.wait_for_selector(".hb-wahl:not([hidden])")
        return s

    def foto(self, s, name):
        if os.environ.get("FF_FOTOS"):
            s.wait_for_timeout(500)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], name + ".png"))

    def stand(self, titel, sekunde, dauer=20):
        self.hub.hoerbuch_stand("gute-nacht", titel.rpartition("/")[0], titel, sekunde, dauer=dauer)

    def test_weiter_zeigt_buch_titel_und_stelle(self):
        self.stand("Bibi Blocksberg/Folge 2.wav", 5)
        s = self.seite()
        text = s.inner_text(".hb-weiter-karte")
        for teil in ("Weiter, wo du warst", "Bibi Blocksberg", "Folge 2", "0:05 von 0:20"):
            self.assertIn(teil, text)
        s.wait_for_selector(".hb-weiter-karte .rg-bild.da > img")
        self.assertNotIn("Morgen ist frei", s.inner_text(".hb-wahl"))
        self.foto(s, "gutenacht-weiter")
        s.keyboard.press("Enter")                                              # ein OK genügt: 30 min, an der alten Stelle
        s.wait_for_function("() => window.spieler.currentTime >= 5 && !window.spieler.paused")
        self.assertEqual(s.inner_text(".hb-titel"), "Folge 2")
        self.assertEqual(s.evaluate("window.spieler.volume"), 1)
        s.keyboard.press("p")
        s.wait_for_function("() => window.spieler.paused")
        s.wait_for_timeout(300)
        stand = self.hub.hoerbuch_liste("gute-nacht")
        self.assertGreaterEqual(stand["stand"]["sekunde"], 5)
        self.assertEqual(stand["fortschritt"]["Bibi Blocksberg/Folge 2.wav"]["dauer"], 20, "die Länge wird jetzt mitgemerkt")
        self.assertEqual(self.fehler, [])

    def test_anderes_hoerbuch_mit_stop(self):
        self.stand("Bibi Blocksberg/Folge 2.wav", 5)
        s = self.seite()
        s.keyboard.press("Escape")
        s.wait_for_selector(".hb-wahl", state="hidden")
        self.assertIn("Weiter, wo du warst", s.inner_text(".gn-weiter.gewaehlt"))
        self.assertIn("0:05 von 0:20", s.inner_text(".gn-weiter.gewaehlt"))
        self.foto(s, "gutenacht-liste")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")
        s.wait_for_selector(".gn-folge >> text=Folge 10")
        self.assertIn("hier warst du", s.inner_text(".gn-folge.gewaehlt"), "die letzte Folge ist schon gewählt")
        self.assertEqual(self.fehler, [])

    def test_stand_aus_8_ohne_laenge(self):
        with open(os.path.join(self.hub.person_ordner, "hoerbuch.json"), "w") as f:
            json.dump({"gute-nacht": {"ordner": "Bibi Blocksberg", "titel": "Bibi Blocksberg/Folge 2.wav", "sekunde": 7, "zeit": "2026-11-16T20:30:00"}}, f)
        s = self.seite()
        self.assertIn("0:07", s.inner_text(".hb-weiter-karte"))
        s.keyboard.press("Enter")
        s.wait_for_function("() => window.spieler.currentTime >= 7")
        self.assertEqual(s.inner_text(".hb-titel"), "Folge 2")

    def test_zu_ende_gehoert(self):
        """Beim Einschlafen zu Ende gelaufen: am nächsten Abend kommt der nächste Titel, nach dem letzten wieder der erste."""
        for titel, kopf, danach in (("Folge 1", "nächsten Titel", "Folge 2"), ("Folge 10", "von vorn", "Folge 1")):
            self.stand("Bibi Blocksberg/%s.wav" % titel, 20)
            s = self.seite()
            self.assertIn(kopf, s.inner_text(".hb-weiter-karte"))
            s.keyboard.press("Enter")
            s.wait_for_function("(t) => document.querySelector('.hb-titel').textContent === t && !window.spieler.paused", arg=danach)
            self.assertLess(s.evaluate("window.spieler.currentTime"), 3)
            self.assertEqual(self.fehler, [])
            s.close()

    def test_ton_wird_sanft_leiser(self):
        """5 min = 15 s im Test, davon 3 s Ausblenden; der Titelwechsel mittendrin bleibt leise. Danach Fernseher aus."""
        self.stand("Bibi Blocksberg/Folge 1.wav", 7)                           # 13 s bis zum nächsten Titel: mitten im Leiserwerden
        s = self.seite({"schwarzS": 1, "minuteMs": 3000})
        for _ in range(4):
            s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_function("() => window.spieler.currentTime > 7")
        s.wait_for_timeout(7000)
        self.assertEqual(s.evaluate("window.laut.filter((x) => x < 1)"), [], "vorher volle Lautstärke")
        self.assertIsNone(self.hub.cec["befehl"])
        s.wait_for_function("() => window.spieler.paused && document.querySelector('.hb-zeit').textContent.includes('angehalten')", timeout=15000)
        laut = s.evaluate("window.laut")
        self.assertGreaterEqual(len(laut), 2)
        self.assertEqual(laut, sorted(laut, reverse=True), "nie wieder lauter, auch nicht beim nächsten Titel")
        self.assertLess(laut[-1], 0.2)
        s.wait_for_timeout(500)
        self.assertEqual(self.hub.cec["befehl"], "standby")
        self.assertTrue(s.is_visible(".hb-schwarz"))
        self.assertEqual(self.hub.hoerbuch_liste("gute-nacht")["stand"]["titel"], "Bibi Blocksberg/Folge 2.wav")
        self.assertEqual(self.fehler, [])

    def test_vor_freien_tagen_laenger(self):
        self.einstellen(schlaf_max_min=30, schlaf_max_min_frei=180)
        self.stand("Bibi Blocksberg/Folge 2.wav", 5)
        s = self.seite()
        zeiten = [x.replace("\n", " ") for x in s.locator(".hb-wahl .gn-zeit").all_inner_texts()]
        self.assertEqual(zeiten[-1], "30 min")
        s.close()
        self.uhr.jetzt = FREITAG
        s = self.seite()
        zeiten = [x.replace("\n", " ") for x in s.locator(".hb-wahl .gn-zeit").all_inner_texts()]
        self.assertEqual(zeiten[-2:], ["2 h", "3 h"])
        self.assertEqual(s.inner_text(".hb-wahl .gn-zeit.gewaehlt").replace("\n", " "), "30 min", "die Vorauswahl bleibt wie gewohnt")
        self.assertIn("Morgen ist frei", s.inner_text(".hb-wahl"))
        self.foto(s, "gutenacht-frei")


if __name__ == "__main__":
    unittest.main()
