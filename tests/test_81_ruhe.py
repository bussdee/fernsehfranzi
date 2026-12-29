"""8.1 (B1–B4): weniger Störendes am Fernseher.

B1 Franzis Geschichte des Tages öffnet sich nicht mehr von selbst - erster Eintrag im Zimmer, ← → wählt, STOP = später.
B2 Schreck-Wache ab Werk aus (Test in test_80238).
B3 höchstens eine Blase gleichzeitig; jede Neuigkeit sagt Franzi nur einmal.
B4 nach STOP öffnet sich Mein Tag 15 Minuten nicht von selbst.

Historie: entstanden mit 8.1.
"""
import copy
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
from fernsehfranzi import franzi, neuigkeiten, sprueche, web  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

NACHMITTAG = datetime(2026, 12, 22, 16, 0)


class Neuigkeiten(unittest.TestCase):
    def test_gesagte_neuigkeit_kommt_nicht_wieder(self):
        version = max(neuigkeiten.NEUES, key=neuigkeiten._teile)
        texte = {t for _, t in neuigkeiten.aktuell(version)}
        lage = {"version": version}
        alle = {t for _, t, _ in sprueche.kandidaten({}, NACHMITTAG, lage)}
        self.assertTrue(texte <= alle)
        lage["schon_gesagt"] = set(texte)
        self.assertFalse(texte & {t for _, t, _ in sprueche.kandidaten({}, NACHMITTAG, lage)})

    def test_gemerkt_ueber_neustart(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-neu-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(NACHMITTAG))
        welt = hub.franzi_welt if hasattr(hub, "franzi_welt") else None
        if welt is None:
            self.skipTest("FranziWelt nicht am Hub")
        welt._neues_merken("Hallo neu!")
        hub2 = neuer_hub(ordner, Uhr(NACHMITTAG))
        self.assertIn("Hallo neu!", hub2.franzi_welt._neues_gesagt())


def hub_mit_geschichte(ordner):
    hub = neuer_hub(ordner, Uhr(NACHMITTAG))
    hub.einstellungen_aendern({"franzi": {"aktiv": True}})
    hub.franzi_zustand = franzi.neu(NACHMITTAG)
    franzi.geschichte_heute(hub.franzi_zustand, NACHMITTAG)
    return hub


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def server(self, hub, ordner):
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def seite(self, pw):
        b = pw.chromium.launch()                     # schließt mit dem with-Block
        s = b.new_page(viewport={"width": 1600, "height": 900})
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        return s

    def test_b1_geschichte_nur_auf_wunsch(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-b1-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = hub_mit_geschichte(ordner)
        self.server(hub, ordner)
        with sync_playwright() as pw:
            s = self.seite(pw)
            s.goto(URL + "/#spiel-franzi")
            s.wait_for_selector(".fz-raum .fz-figur")
            s.wait_for_timeout(800)
            self.assertEqual(s.locator(".fg-ansicht").count(), 0)                  # kein Fenster von selbst
            self.assertIn("Geschichte von heute", s.inner_text(".overlay"))
            for _ in range(30):
                if "Geschichte" in (s.locator(".seite-eintrag.gewaehlt").first.inner_text() if s.locator(".seite-eintrag.gewaehlt").count() else ""):
                    break
                s.keyboard.press("ArrowUp")
            s.keyboard.press("Enter")
            s.wait_for_selector(".fg-ansicht .fg-knopf.ja.gewaehlt")
            s.keyboard.press("Escape")                                              # später
            s.wait_for_selector(".fg-ansicht", state="detached")
            self.assertTrue(hub.franzi_zustand["geschichte"].get("antwort") is None)
            s.keyboard.press("Enter")
            s.wait_for_selector(".fg-ansicht")
            s.keyboard.press("ArrowRight")
            s.wait_for_selector(".fg-knopf.nein.gewaehlt")
            s.keyboard.press("Enter")
            s.wait_for_selector(".fg-ansicht", state="detached")
            for _ in range(50):
                if hub.franzi_zustand["geschichte"].get("antwort") is not None:
                    break
                s.wait_for_timeout(100)
            self.assertIs(hub.franzi_zustand["geschichte"]["antwort"], False)
        self.assertEqual(self.fehler, [])

    def test_b3_hinweis_verdraengt_franzis_blase(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-b3-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.server(neuer_hub(ordner, Uhr(NACHMITTAG)), ordner)
        with sync_playwright() as pw:
            s = self.seite(pw)
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            weg = s.evaluate("""async () => {
                const k = document.getElementById('franzi-kopf');
                const b = document.createElement('div'); b.className = 'kopf-blase'; k.append(b);
                (await import('/js/start.js')).hinweis('Probe');
                return !b.isConnected; }""")
            self.assertTrue(weg)
        self.assertEqual(self.fehler, [])

    def test_b4_nach_stop_15_minuten_ruhe(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-b4-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(datetime(2026, 11, 18, 6, 50))
        hub = neuer_hub(ordner, uhr)
        hub.einstellungen_aendern({"meintag": copy.deepcopy(LISTE)})
        self.server(hub, ordner)
        with sync_playwright() as pw:
            s = self.seite(pw)
            s.goto(URL + "/")
            s.wait_for_selector(".overlay:has-text('Anziehen')", timeout=15000)
            s.keyboard.press("Escape")
            s.wait_for_selector(".ue-karte")                                        # 9.1: erst die Übersicht
            s.keyboard.press("Escape")
            s.wait_for_selector(".overlay", state="detached")
            for _ in range(24):                                                     # 12 Minuten: neue Erinnerungsrunde
                uhr.weiter(30)
                hub._meintag_takt(uhr())
            s.wait_for_timeout(6000)
            self.assertEqual(s.locator(".overlay:has-text('Anziehen')").count(), 0)  # Ruhe
            s.evaluate("() => { FernsehFranzi.zustand.meintagZu = Date.now() - 16 * 60000; }")
            s.wait_for_selector(".overlay:has-text('Anziehen')", timeout=15000)   # danach wieder
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
