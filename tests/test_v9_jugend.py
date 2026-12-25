"""v9 (P11): die sachliche Fassung für Jugendliche - ohne Sticker, Diamanten und Franzi, wenn sie aus ist. Für die Stufe „kind“
bleibt alles, wie es war."""
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import jugend, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def hub_fuer(test, stufe="jugend", franzi="aus", uhr=None):
    ordner = tempfile.mkdtemp(prefix="ff-v9-jugend-")
    test.addCleanup(shutil.rmtree, ordner, True)
    test.uhr = uhr or Uhr(MITTWOCH)
    h = neuer_hub(ordner, test.uhr)
    h.richtlinie_im_hintergrund = h.richtlinie_aktualisieren
    h.profile.aendern({"id": "p1", "name": "Mia", "stufe": stufe, "franzi": franzi, "oberflaeche": "klar" if stufe == "jugend" else "konsole"})
    h.einstellungen_aendern({"motivation": {"aktiv": True}})
    test.ordner = ordner
    return h


class Server(unittest.TestCase):
    def test_wann_sachlich(self):
        for stufe, franzi, soll in (("klein", "aus", False), ("kind", "aus", False), ("kind", "begleiterin", False), ("jugend", "aus", True),
                                    ("jugend", "begleiterin", False), ("jugend", "hintergrund", False), ("erwachsen", "aus", True)):
            self.assertIs(jugend.sachlich(stufe, franzi), soll, (stufe, franzi))

    def test_kind_behaelt_alles(self):
        h = hub_fuer(self, "kind")
        kacheln = {k["id"]: k["name"] for k in h.kacheln()}
        self.assertIn("spiel-aufgaben", kacheln)
        self.assertEqual(kacheln["spiel-huepfen"], "Franzi hüpft")
        self.assertTrue(h.diamanten.erlaubt() and h.motivation_einst()["aktiv"])
        self.assertTrue(h.familie.sticker("maler-1"))
        self.assertFalse(h.profile.fuer_status()["sachlich"])

    def test_jugend_ohne_sticker_diamanten_aufgaben(self):
        h = hub_fuer(self)
        ids = {k["id"]: k["name"] for k in h.kacheln()}
        self.assertNotIn("spiel-aufgaben", ids)
        self.assertNotIn("Franzi", " ".join(ids.values()))
        self.assertFalse(h.diamanten.erlaubt() or h.motivation_einst()["aktiv"] or h.familie.sticker("maler-1"))
        k = h.mein_konto()
        self.assertTrue(k["sachlich"])
        self.assertFalse(k["diamanten"]["moeglich"])

    def test_verdientes_kommt_wieder(self):
        h = hub_fuer(self, "kind")
        h.diamanten.geben(h.uhr(), 7, "Probe", "eltern", "probe:1")
        h.familie.sticker("maler-1")
        h.profile.aendern({"id": "p1", "stufe": "jugend"})
        self.assertEqual(h.diamanten.verfuegbar, 0)
        h.profile.aendern({"id": "p1", "stufe": "kind"})
        self.assertEqual(h.diamanten.verfuegbar, 7)
        self.assertIn("maler-1", h.familie.zustand["sticker"])
        self.assertTrue(h.einstellungen["motivation"]["aktiv"], "Einstellung der Eltern bleibt gespeichert")


def oeffne_tv(test, browser, hub, hoehe=720):
    server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(test.ordner, "z"), ("127.0.0.1", 0))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    kontext = browser.new_context(viewport={"width": hoehe * 16 // 9, "height": hoehe}, bypass_csp=True)
    test.addCleanup(kontext.close)
    s = kontext.new_page()
    test.addCleanup(s.unroute_all, behavior="ignoreErrors")
    test.fehler = []
    s.on("pageerror", lambda e: test.fehler.append(str(e)))
    test.url = "http://127.0.0.1:%d/" % server.server_address[1]
    s.goto(test.url)
    s.wait_for_function("() => window.FernsehFranzi?.startMs")
    return s


def eltern_seite(test, browser, hub, wohin, breite=390):
    pin = "482913"
    hub.pin_festlegen(pin, erster_start_am_tv=True)
    server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(test.ordner, "z"), ("127.0.0.1", 0))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    kontext = browser.new_context(viewport={"width": breite, "height": 844})
    test.addCleanup(kontext.close)
    s = kontext.new_page()
    test.fehler = []
    s.on("pageerror", lambda e: test.fehler.append(str(e)))
    s.goto("http://127.0.0.1:%d/" % server.server_address[1])
    s.fill(".eh-pin", pin)
    s.click("text=Anmelden")
    s.wait_for_selector(".eh-leiste")
    s.evaluate("(w) => { location.hash = '#' + w; }", wohin)
    return s


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def test_anrede(self):
        s = oeffne_tv(self, self.browser, hub_fuer(self))
        paare = {"Bitte Mama oder Papa fragen.": "Bitte deine Eltern fragen.", "Mama oder Papa können ihn freigeben.": "Deine Eltern können ihn freigeben.",
                 "Das geht nur mit Mama oder Papa.": "Das geht nur mit deinen Eltern.", "Sag Mama oder Papa Bescheid": "Sag deinen Eltern Bescheid",
                 "Bis 15 Uhr · Mama oder Papa können sie beenden.": "Bis 15 Uhr · deine Eltern können sie beenden.",
                 "Kein Netz. Mama und Papa wissen es.": "Kein Netz. Deine Eltern wissen es.", "ohne Paar": "ohne Paar",
                 "🦘 Franzi hüpft": "🦘 Jump and Run", "📺 Gegen Franzi": "📺 Gegen den Computer", "Franzi wünscht sich heute": "Franzi wünscht sich heute"}
        for vorher, nachher in paare.items():
            self.assertEqual(s.evaluate("async (t) => { const j = await import('/js/jugend.js'); return j.anrede(t); }", vorher), nachher)
            self.assertEqual(s.evaluate("async (t) => { const j = await import('/js/jugend.js'); j.sachlichSetzen(false); const x = j.anrede(t); j.sachlichSetzen(true); return x; }",
                                        vorher), vorher)
        self.assertEqual(self.fehler, [])

    def test_konto_und_bereiche_ohne_kinderreste(self):
        s = oeffne_tv(self, self.browser, hub_fuer(self))
        for bereich in ("musik", "spiele", "tag", "familie"):
            s.evaluate("() => FernsehFranzi.zuhause()")
            s.locator('[data-id="ordner-%s"]' % bereich).click()
            s.wait_for_timeout(150)
            text = s.inner_text("main")
            for wort in ("Franzis", "Diamant", "Sticker", "Mama"):
                self.assertNotIn(wort, text, bereich)
        s.evaluate("() => { location.hash = '#spiel-konto'; }")
        s.wait_for_selector(".kt-karte")
        text = s.inner_text("#overlay-wurzel")
        for wort in ("Sticker", "💎", "Diamant", "Mama"):
            self.assertNotIn(wort, text)
        self.assertEqual(s.locator("#overlay-wurzel .franzi:visible").count(), 0)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
