"""v9: Profile am Fernseher mit dem echten Server - Auswahl nach dem Start, Wechsel mitten im Spiel, Rückfall nach Leerlauf,
falsche PIN, ein Profil ohne Auswahl, Stände je Person im Browser und die Eltern-Seite nach einem Wechsel."""
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
FERTIG = "() => window.FernsehFranzi?.startMs"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ProfileAmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def seite(self, zwei=True, gewaehlt=None, pfad="/"):
        ordner = tempfile.mkdtemp(prefix="ff-v9-pb-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.uhr = Uhr(MITTWOCH)
        self.hub = h = neuer_hub(ordner, self.uhr)
        h.richtlinie_im_hintergrund = h.richtlinie_aktualisieren
        h.pin_festlegen(PIN, erster_start_am_tv=True)
        if zwei:
            h.profile.anlegen({"name": "Mia", "stufe": "kind"})
            self.hub = h = neuer_hub(ordner, self.uhr)                    # neu gestartet: noch hat niemand gewählt
            h.richtlinie_im_hintergrund = h.richtlinie_aktualisieren
        if gewaehlt:
            h.profile.wechseln(gewaehlt, eltern=True)
        klasse = web.LanHandler if pfad != "/" else web.KioskHandler
        server = web.baue_server(klasse, h, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        kontext = self.browser.new_context(viewport={"width": 1280, "height": 720}, bypass_csp=True)
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        self.addCleanup(s.unroute_all, behavior="ignoreErrors")            # laufende Statusabfragen beim Schließen sind kein Fehler
        self.fehler, self.gesendet = [], []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.on("request", lambda r: r.method == "POST" and self.gesendet.append((r.url.split("/", 3)[3], r.headers.get("x-ff-profil"))))
        s.goto("http://127.0.0.1:%d%s" % (server.server_address[1], pfad))
        if pfad == "/":
            s.wait_for_function(FERTIG)
        return s

    def aktiv(self):
        return self.hub.profile.recht()["id"]

    def tippe(self, s, *tasten):
        for t in tasten:
            s.keyboard.press(t)

    def neu_geladen(self, s, tun):
        """tun() ausführen und warten, bis die Seite danach frisch steht."""
        s.evaluate("() => { window.alteSeite = true; }")
        tun()
        s.wait_for_function("() => !window.alteSeite && window.FernsehFranzi?.startMs", timeout=15000)

    def test_ein_profil_keine_auswahl(self):
        s = self.seite(zwei=False)
        s.wait_for_timeout(600)
        self.assertEqual(s.locator(".wer").count(), 0)
        self.assertFalse(s.is_visible("#profil"))
        s.evaluate("() => FernsehFranzi.zeige && import('/js/gemeinsam.js').then((g) => g.sende('/api/ort', { app: null }))")
        self.assertIn(("api/ort", "p1"), self.gesendet)
        self.assertEqual(self.fehler, [])

    def test_auswahl_nach_start_mit_falscher_und_richtiger_pin(self):
        s = self.seite()
        s.wait_for_selector(".wer .person.gewaehlt")
        self.tippe(s, "Escape", "Backspace")
        self.assertEqual(s.locator(".wer").count(), 1, "ohne Wahl geht es nicht weiter")
        s.locator('.person[data-id="p2"]').click()
        s.wait_for_selector(".pin")
        self.tippe(s, *"000000", "Enter")
        s.wait_for_selector(".pin .mahnung")
        self.assertTrue(self.hub.profile.auswahl_noetig)
        self.neu_geladen(s, lambda: self.tippe(s, *PIN, "Enter"))
        s.wait_for_timeout(500)
        self.assertEqual(self.aktiv(), "p2")
        self.assertEqual(s.locator(".wer").count(), 0)
        self.assertIn("Mia", s.inner_text("#profil"))
        self.assertEqual(self.fehler, [])

    def test_auch_das_aktive_profil_wird_ausdruecklich_gewaehlt(self):
        s = self.seite()
        s.wait_for_selector(".wer .person.gewaehlt")
        aktiv = self.aktiv()
        s.locator('.person[data-id="%s"]' % aktiv).click()
        s.wait_for_selector(".pin")
        self.neu_geladen(s, lambda: self.tippe(s, *PIN, "Enter"))
        self.assertEqual((self.aktiv(), self.hub.profile.auswahl_noetig), (aktiv, False))
        self.assertEqual(s.locator(".wer").count(), 0)

    def test_wechsel_mitten_im_spiel(self):
        s = self.seite(gewaehlt="p1")
        s.evaluate("() => { location.hash = '#spiel-garten'; }")
        s.wait_for_function("() => FernsehFranzi.zustand.overlay?.id === 'spiel-garten' && document.documentElement.dataset.app")
        s.wait_for_timeout(500)
        s.evaluate("""() => import('/js/gemeinsam.js').then((g) => { const o = FernsehFranzi.zustand.overlay, alt = o.schliesse;
            o.schliesse = () => { alt?.call(o); g.sende('/api/ort', { app: null }).catch(() => {}); }; })""")          # ein Spiel, das beim Beenden noch speichert
        self.gesendet.clear()
        self.neu_geladen(s, lambda: self.hub.profile.wechseln("p2", eltern=True))
        s.wait_for_timeout(500)
        self.assertEqual(s.evaluate("() => FernsehFranzi.zustand.overlay?.id || null"), None, "das Spiel ist zu")
        self.assertIn(("api/ort", "p1"), self.gesendet, "der letzte Stand geht noch unter der alten ID hinaus")
        s.evaluate("() => import('/js/gemeinsam.js').then((g) => { localStorage.setItem(g.persoenlich('ff-x'), '1'); return g.sende('/api/ort', { app: null }); })")
        self.assertEqual(self.gesendet[-1], ("api/ort", "p2"))
        self.assertEqual(s.evaluate("() => localStorage.getItem('p2:ff-x')"), "1")
        self.assertEqual(self.fehler, [])

    def test_409_laedt_neu_statt_zu_wiederholen(self):
        s = self.seite(gewaehlt="p1")
        s.route("**/api/status**", lambda r: r.abort())                 # der Status meldet nichts, nur die Antwort auf die Änderung
        self.hub.profile.wechseln("p2", eltern=True)
        self.gesendet.clear()
        s.evaluate("() => { window.alteSeite = true; import('/js/gemeinsam.js').then((g) => g.sendeSicher('/api/ort', { app: 'spiel-garten' })).catch(() => {}); }")
        s.unroute("**/api/status**")
        s.wait_for_function("() => !window.alteSeite && window.FernsehFranzi?.startMs", timeout=15000)
        self.assertEqual(self.gesendet.count(("api/ort", "p1")), 1)

    def test_rueckfall_nach_leerlauf(self):
        s = self.seite(gewaehlt="p2")
        s.wait_for_timeout(400)
        self.assertEqual(s.locator(".wer").count(), 0)

        def ruhe():
            self.uhr.weiter(11 * 60)
            self.hub.tick()
        self.neu_geladen(s, ruhe)
        s.wait_for_selector(".wer .person.gewaehlt")
        self.assertTrue(self.hub.profile.auswahl_noetig)
        self.assertEqual(self.fehler, [])

    def test_eltern_seite_nach_wechsel(self):
        s = self.seite(gewaehlt="p1", pfad="/eltern.html")
        s.fill("input", PIN)
        s.keyboard.press("Enter")
        s.wait_for_selector(".eh-inhalt")
        ids = "() => import('/js/gemeinsam.js').then((g) => g.leseProfil())"
        self.assertEqual(s.evaluate(ids), "p1")
        self.hub.profile.wechseln("p2", eltern=True)
        antwort = s.evaluate("() => import('/js/gemeinsam.js').then((g) => g.sende('/api/eltern/einstellungen', {}).then(() => 'ging', (f) => f.daten))")
        self.assertTrue(isinstance(antwort, dict) and antwort.get("anderes_profil"), antwort)
        s.wait_for_function("() => import('/js/gemeinsam.js').then((g) => g.leseProfil() === 'p2')", timeout=8000)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
