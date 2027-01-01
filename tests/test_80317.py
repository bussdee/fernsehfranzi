"""8.0.317: Seitenspalte in Studio, Kino, Bühne und „Meine eigene“ (dazu „Mein Bass“), die selbst gebaute Ansicht
(Gestalten → Meine Ansicht bauen) und Franzi, die in jeder Ansicht zu sehen ist: Ihre Meldungen gelten nur dann als von
ihr gesagt (und gesehen), wenn ihr Kopf wirklich sichtbar ist.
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

JETZT = datetime(2026, 12, 23, 16)
GRUND = {"lieblinge": [], "thema": "huegel"}


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80317-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(JETZT))

    def test_vorgabe_und_unbekanntes(self):
        e = design.eigen_einstellungen(None)
        self.assertEqual((e["spalte"], e["groesse"], e["infos"]), ("links", "mittel", list(design.INFOS)))
        self.assertEqual(design.eigen_einstellungen({"farbe": "neon", "infos": ["retro", "x", "bass"]})["infos"], ["bass", "retro"])

    def test_speichern_und_behalten(self):
        eigen = {"spalte": "rechts", "groesse": "gross", "form": "eckig", "farbe": "pink", "szene": "dunkel", "licht": "hell", "infos": ["bass"]}
        self.hub.startseite_setzen(dict(GRUND, ansicht="eigen", eigen=eigen))
        self.assertEqual(self.hub.startseite_anzeige()["design"]["eigen"], eigen)
        self.hub.startseite_setzen(dict(GRUND, ansicht="kino"))                  # andere Ansicht: das Gebaute bleibt
        self.assertEqual(self.hub.startseite_anzeige()["design"]["eigen"], eigen)

    def test_falsches_abgelehnt(self):
        for falsch in ({"spalte": "oben"}, {"x": 1}, {"infos": ["bass", "bass"]}, {"infos": "bass"}, {"infos": ["x"]}, [], {"farbe": "red;}"}):
            with self.assertRaises(ValueError, msg=str(falsch)):
                self.hub.startseite_setzen(dict(GRUND, ansicht="eigen", eigen=falsch))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80317-tv-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(JETZT))
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.hub.familie.zustand["bass_tage"] = {"2026-12-21": 400, "2026-12-22": 400, "2026-12-23": 180}
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.b = self.pw.chromium.launch()
        self.addCleanup(self.b.close)
        self.fehler = []

    def seite(self, breite=1920, hoehe=1080, uhr="16:00"):
        s = self.b.new_page(viewport={"width": breite, "height": hoehe})
        s.clock.set_fixed_time("2026-12-23T%s:00" % uhr)              # v9: ab 21 Uhr schläft Franzi
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(URL + "/")
        s.wait_for_selector(".kachel")
        return s

    def test_spalte_und_franzi_in_jeder_ansicht(self):
        for ansicht in ("studio", "kino", "buehne", "eigen"):
            with self.subTest(ansicht):
                self.hub.startseite_setzen(dict(GRUND, ansicht=ansicht))
                s = self.seite()
                s.wait_for_function("() => (document.getElementById('st-bass')?.innerText || '').includes('3 von 5')")
                self.assertIn("2 Tage", s.inner_text("#st-bass"))
                s.wait_for_function("() => document.documentElement.dataset.franzi === 'an' && document.getElementById('franzi-kopf').getClientRects().length")
                m = s.evaluate("""() => { const r = (x) => document.querySelector(x).getBoundingClientRect(), a = r('#studio'), k = r('#reihen-fenster');
                    return { neben: a.right <= k.left, namen: [...document.querySelectorAll('.zeile-kacheln .kachel .name')].filter((n) => n.scrollWidth > n.clientWidth + 1).map((n) => n.textContent),
                             uhr: getComputedStyle(document.getElementById('uhr')).display } }""")
                self.assertTrue(m["neben"], "Spalte steht neben den Kacheln")
                self.assertEqual(m["namen"], [], "kein Kachel-Name abgeschnitten")
                self.assertEqual(m["uhr"], "none", "nur eine Uhr")
                s.close()
        self.hub.startseite_setzen(dict(GRUND, ansicht="konsole"))
        s = self.seite()
        self.assertEqual(s.locator("#studio").count(), 0)
        self.assertEqual(self.fehler, [])

    def test_franzis_meldung_in_studio_sichtbar(self):
        self.hub.startseite_setzen(dict(GRUND, ansicht="studio"))
        s = self.seite()
        s.wait_for_function("() => document.documentElement.dataset.franzi === 'an'")
        self.hub.familie.nachricht("Spielst du mir was vor?", quelle="Franzi", bleibt=True)
        s.wait_for_selector(".kopf-blase:has-text('Spielst du mir was vor?')", timeout=15000)
        self.assertTrue(s.is_visible(".kopf-blase"))
        # ist ihr Kopf nicht zu sehen, bleibt die Meldung in der Box stehen, bis OK gedrückt wird
        s.add_style_tag(content="#franzi-kopf { display: none !important; }")
        self.hub.familie.nachricht("Zweite Meldung", quelle="Franzi", bleibt=True)
        s.wait_for_selector("#meldungen:has-text('Zweite Meldung')", timeout=15000)
        self.assertEqual(self.fehler, [])

    def test_v9_nachts_steht_ihre_meldung_in_der_box(self):
        self.hub.startseite_setzen(dict(GRUND, ansicht="studio"))
        s = self.seite(uhr="22:00")
        s.wait_for_function("() => document.documentElement.dataset.franzi === 'an'")
        self.hub.familie.nachricht("Schlaf schön!", quelle="Franzi", bleibt=True)
        s.wait_for_selector("#meldungen:has-text('Schlaf schön!')", timeout=15000)
        self.assertEqual(self.fehler, [])

    def test_ansicht_bauen(self):
        s = self.seite()
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-gestalten')")
        s.locator("[data-id=spiel-gestalten]").first.click()
        s.wait_for_selector("[data-id=bauen]")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ab-seite")
        self.assertEqual(s.evaluate("document.body.dataset.ansicht"), "konsole")    # nur ansehen ändert nichts
        s.keyboard.press("ArrowRight")                                              # Spalte: links -> rechts
        s.wait_for_function("document.body.dataset.spalte === 'rechts'")
        self.assertEqual(s.evaluate("document.body.dataset.ansicht"), "eigen")      # wirkt sofort
        for _ in range(3):
            s.keyboard.press("ArrowDown")
        s.keyboard.press("ArrowRight")                                              # Farbe: Gold -> Pink
        for _ in range(5):                                                          # v10: davor „Heute für dich“ und „Meine Diamanten“
            s.keyboard.press("ArrowDown")
        s.wait_for_selector(".gestalten-zeile.gewaehlt[data-id=info-kalender]")
        s.keyboard.press("Enter")                                                   # Karte „Heute & morgen“ aus
        s.keyboard.press("Escape")                                                  # speichert auch das letzte
        s.wait_for_selector(".gestalten-zeile.gewaehlt[data-id=bauen]")
        s.wait_for_timeout(300)
        st = self.hub.einstellungen["startseite"]
        self.assertEqual((st["ansicht"], st["eigen"]["spalte"], st["eigen"]["farbe"]), ("eigen", "rechts", "pink"))
        self.assertNotIn("kalender", st["eigen"]["infos"])
        s.keyboard.press("Escape")
        s.reload()
        s.wait_for_function("() => (document.getElementById('st-bass')?.innerText || '').includes('3 von 5')")
        self.assertFalse(s.is_visible("#st-heute"))
        self.assertGreater(s.evaluate("document.getElementById('studio').getBoundingClientRect().left"), 960)
        self.assertEqual(self.fehler, [])

    def test_eltern_schalten_sie_aus(self):
        self.hub.einstellungen_aendern({"design": {"ansichten": ["konsole", "studio"]}})
        s = self.seite()
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-gestalten')")
        s.locator("[data-id=spiel-gestalten]").first.click()
        s.wait_for_selector("[data-id=fernbedienung]")
        self.assertEqual(s.locator("[data-id=bauen]").count(), 0)


if __name__ == "__main__":
    unittest.main()
