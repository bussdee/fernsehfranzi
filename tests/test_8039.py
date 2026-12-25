"""8.0.39: Nachricht „als Franzi“ in ihrer Sprechblase; Franzi aus / Kachel aus / auf Reise = überall unsichtbar."""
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
except ImportError:      # pragma: no cover
    sync_playwright = None


class Sichtbar(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8039-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))

    def test_regeln(self):
        self.assertFalse(self.hub.franzi_sichtbar(), "ab Werk aus")
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.assertTrue(self.hub.franzi_sichtbar())
        self.hub.einstellungen["spielzimmer"] = {"spiel-franzi": {"aktiv": False}}
        self.assertFalse(self.hub.franzi_sichtbar(), "Kachel ausgeblendet")
        self.hub.einstellungen["spielzimmer"] = {}
        self.hub.franzi_stand(besuch=True)
        self.hub.franzi_zustand["abenteuer"] = {"ort": "am Meer"}
        self.assertFalse(self.hub.franzi_sichtbar(), "auf Reise")


class WeckLautstaerke(unittest.TestCase):
    """Schon zum Sonnenaufgang die Weck-Lautstärke; nach dem Wecker kommt der Wert von vor dem Sonnenaufgang zurück."""
    def test_sonne_setzt_laut(self):
        ordner = tempfile.mkdtemp(prefix="ff-8039w-")
        self.addCleanup(shutil.rmtree, ordner, True)
        jetzt = datetime(2026, 11, 18, 6, 55)
        hub = neuer_hub(ordner, Uhr(jetzt))
        stand = {"laut": 20}
        hub.system.lautstaerke_setzen = lambda v: (stand["laut"], stand.update(laut=v))[0]
        hub.cec_befehl = lambda b: None
        hub.einstellungen_aendern({"wecker": {"aktiv": True, "max_laut": 90, "liste": [
            {"nr": 1, "zeit": "07:00", "tage": [2], "sonne": 5, "szene": "ostsee", "laut": 80}]}})
        hub._wecker_takt(jetzt)
        self.assertEqual(stand["laut"], 80)
        hub._klingeln(hub.wecker(), hub.wecker()["liste"][0], datetime(2026, 11, 18, 7, 0))
        hub.wecker_aktion("aus")
        self.assertEqual(stand["laut"], 20, "Wert von vor dem Sonnenaufgang")


@unittest.skipUnless(sync_playwright and port_frei(PORT), "Playwright oder Port 8765 fehlt")
class ImBrowser(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8039-web-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))
        srv = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        self.seite = b.new_page(viewport={"width": 1600, "height": 900})
        # Browser-Uhr auf die Testzeit (15 Uhr): ab 21 Uhr schläft Franzi und zeigt bewusst keine Sprechblase -
        # sonst hing der Test von der echten Uhrzeit ab (scheiterte abends)
        self.seite.clock.set_system_time(datetime(2026, 12, 1, 15, 0))

    def test_franzi_aus_unsichtbar(self):
        self.seite.goto(URL + "/")
        self.seite.wait_for_function("() => document.documentElement.dataset.franzi === 'aus' && document.querySelector('#kacheln, .kachel')")
        self.assertFalse(self.seite.locator("#franzi-kopf").is_visible())

    def test_sprechblase_verschwindet_wieder(self):
        """9.0.3: Nach Ablauf blieb sie stehen - dunkle Schrift auf dunklem Grund, quer über den Bildschirm."""
        s = self.seite
        s.clock.install(time=datetime(2026, 12, 1, 15, 0))
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.hub.einstellungen.setdefault("startseite", {})["ansicht"] = "eigen"
        s.goto(URL + "/")
        s.wait_for_function("() => document.documentElement.dataset.franzi === 'an'")
        self.hub.eltern_nachricht("Trink mal was! Und denk daran, dass wir heute noch zu Oma fahren.", von="franzi")
        s.wait_for_selector("#franzi-kopf .kopf-blase", timeout=15000)
        # die Auffrischung jede Minute räumt sie auch weg: gesucht ist eine Blase, die nach Ablauf anders aussieht als vorher
        s.evaluate("""() => { const b = document.querySelector('#franzi-kopf .kopf-blase'), farbe = getComputedStyle(b).backgroundColor;
            window.verwandelt = 0;
            new MutationObserver(() => { if (b.isConnected && getComputedStyle(b).backgroundColor !== farbe) window.verwandelt++; })
              .observe(b, { attributes: true }); }""")
        s.clock.fast_forward(61000)
        s.wait_for_function("() => ![...document.querySelectorAll('.kopf-blase')].some((b) => b.textContent.includes('Trink'))", timeout=5000)
        self.assertEqual(s.evaluate("window.verwandelt"), 0)

    def test_nachricht_als_franzi(self):
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.seite.goto(URL + "/")
        self.seite.wait_for_function("() => document.documentElement.dataset.franzi === 'an'")
        self.hub.eltern_nachricht("Trink mal was!", von="franzi")
        self.seite.wait_for_selector("#franzi-kopf .kopf-blase", timeout=15000)
        self.assertIn("Trink mal was!", self.seite.inner_text("#franzi-kopf .kopf-blase"))
        self.assertEqual(self.seite.locator("#meldungen").count(), 0, "keine Eltern-Box")
        self.seite.wait_for_function("() => true")
        self.seite.wait_for_timeout(2500)
        self.assertTrue(all(m["gesehen"] for m in self.hub.familie.zustand["meldungen"]))


if __name__ == "__main__":
    unittest.main()
