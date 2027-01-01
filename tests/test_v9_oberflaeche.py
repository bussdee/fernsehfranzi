"""v9: neue Startseite - Klar, bedienbare Seitenspalte, Franzis Welt mit Wohnung, „Wer schaut?“ und Meldungen je nach Franzi.
Die Profile kommen aus nachgestellten Antworten (/api/status, /api/profile, /api/profil/wechseln), wie P1-PROFILE.md sie beschreibt."""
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
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

LEUTE = [{"id": "p1", "name": "Mia", "stufe": "kind", "oberflaeche": "studio", "franzi": "begleiterin", "braucht_pin": False},
         {"id": "p2", "name": "Mama", "stufe": "erwachsen", "oberflaeche": "klar", "franzi": "aus", "braucht_pin": True}]
GEWAEHLT = "() => document.querySelector('.gewaehlt')?.dataset.id || document.querySelector('.gewaehlt')?.id"


class Licht(unittest.TestCase):
    def test_nur_erlaubte_werte(self):
        self.assertEqual(design.eigen_einstellungen(None)["licht"], "auto")
        self.assertEqual(design.eigen_einstellungen({"licht": "hell"})["licht"], "hell")
        self.assertEqual(design.eigen_einstellungen({"licht": "bunt"})["licht"], "auto")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    status_mehr = {}                          # so antwortet /api/status zusätzlich

    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def seite(self, oberflaeche, franzi="begleiterin", mehrere=False, uhrzeit="15:30", vorher=None, gewaehlt=True):
        ordner = tempfile.mkdtemp(prefix="ff-v9-ob-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 18, 15, 30)))
        hub.einstellungen["franzi"] = {"aktiv": True}
        hub.einstellungen["startseite"] = {"lieblinge": ["spiel-vier", "spiel-malen"], "thema": "huegel", "ansicht": "studio"}
        hub.kalender_eltern_speichern({"titel": "Oma kommt", "datum": "2026-11-18", "zeit": "17:30", "symbol": "🏠"})
        if vorher:
            vorher(hub)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        kontext = self.browser.new_context(viewport={"width": 1280, "height": 720}, bypass_csp=True)
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        self.addCleanup(s.unroute_all, behavior="ignoreErrors")            # laufende Statusabfragen beim Schließen sind kein Fehler
        s.clock.set_fixed_time("2026-11-18T%s:00" % uhrzeit)
        self.fehler, self.gewechselt = [], []
        self.profil = dict(LEUTE[0], oberflaeche=oberflaeche, franzi=franzi, mehrere=mehrere, auswahl_noetig=mehrere and not gewaehlt)
        self.profil.pop("braucht_pin")
        s.on("pageerror", lambda e: self.fehler.append(str(e)))

        def status(r):
            antwort = r.fetch()
            r.fulfill(response=antwort, json=dict(antwort.json(), profil=self.profil, **self.status_mehr))

        def wechseln(r):
            wunsch = r.request.post_data_json
            self.gewechselt.append(wunsch)
            if wunsch["id"] == "p2" and wunsch.get("pin") != "1357":
                return r.fulfill(status=403, json={"fehler": "Die PIN stimmt nicht.", "braucht_pin": True})
            self.profil = dict(LEUTE[1], mehrere=True, auswahl_noetig=False)
            return r.fulfill(json={"ok": True, "profil": self.profil})
        s.route("**/api/status", status)
        s.route("**/api/status/strom", lambda r: r.abort())
        s.route("**/api/profile", lambda r: r.fulfill(json={"aktiv": self.profil["id"], "profile": LEUTE, "rechte": {}, "wahl": {"oberflaechen": [], "franzi": []}}))
        s.route("**/api/profil/wechseln", wechseln)
        s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        return s

    def tasten(self, s, *tasten):
        for t in tasten:
            s.keyboard.press(t)

    def test_klar_hell_am_tag_dunkel_am_abend(self):
        s = self.seite("klar")
        self.assertEqual(s.evaluate("[document.body.dataset.ansicht, document.body.dataset.licht]"), ["klar", "tag"])
        self.assertEqual(s.locator("#studio").count(), 0)
        self.assertIn("Oma kommt", s.inner_text(".termin"))
        self.assertFalse(s.is_visible("#franzi-kopf"))
        s.clock.set_fixed_time("2026-11-18T20:30:00")
        s.reload()
        s.wait_for_selector(".kachel")
        self.assertEqual(s.evaluate("document.body.dataset.licht"), "nacht")
        self.assertEqual(self.fehler, [])

    def test_erst_lernen_schiebt_post_und_glocke_nicht_aus_dem_bild(self):
        """Der lange Satz „Erst noch 30 Minuten lernen …“ schob die Knöpfe daneben über den rechten Rand (1400 von 1280 Punkten)."""
        self.status_mehr = {"rest_min": 153, "budget_min": 153, "bonus_min": 63,
                            "erst_dann": "Erst noch 30 Minuten lernen oder eine Liste in „Mein Tag“ rechtzeitig schaffen – dann gehen die Spiele!"}
        for ansicht, mehrere in (("studio", False), ("klar", False), ("konsole", True), ("studio", True), ("eigen", False), ("franzis-welt", True)):
            with self.subTest(ansicht=ansicht, mehrere=mehrere):
                s = self.seite(ansicht, mehrere=mehrere)
                s.wait_for_selector("#restzeit .rest-erst")
                self.assertIn("lernen", s.inner_text("#restzeit"))
                raus = s.evaluate("""() => ['restzeit', 'post-marke', 'glocke', 'profil'].map((id) => document.getElementById(id))
                    .filter((e) => !e.hidden).map((e) => [e.id, e.getBoundingClientRect()])
                    .filter(([, r]) => r.width < 20 || r.left < 0 || r.top < 0 || r.right > innerWidth).map(([id, r]) => [id, r.left, r.top, r.right])""")
                self.assertEqual(raus, [])
                self.assertLessEqual(s.evaluate("""() => document.querySelector('.rest-erst').getBoundingClientRect().bottom
                    - document.getElementById('restzeit').getBoundingClientRect().bottom"""), 0)      # beide Zeilen stehen im Schild
                self.assertGreaterEqual(s.evaluate("""() => document.querySelector('#restzeit > span').getBoundingClientRect().top
                    - document.getElementById('restzeit').getBoundingClientRect().top"""), 0)
                self.assertIn("30 Minuten lernen", s.get_attribute("#restzeit", "data-info"))     # der ganze Satz unten, wenn das Feld gewählt ist
                if ansicht != "franzis-welt":                                                     # 9.0.9: „Guten Morgen, G…“
                    self.assertLessEqual(s.evaluate("() => { const g = document.getElementById('gruss'); return g.scrollWidth - g.clientWidth; }"), 0)
                if os.environ.get("BILDER"):
                    s.screenshot(path=os.path.join(os.environ["BILDER"], "kopf-%s-%s.png" % (ansicht, mehrere)), clip={"x": 0, "y": 0, "width": 1280, "height": 160})
                if ansicht == "franzis-welt":                                       # auch neben einer langen Begrüßung
                    self.assertGreaterEqual(s.evaluate("""() => { document.querySelector('.sprech h1').textContent = 'Fröhliche Weihnachten, Mia! Was machen wir denn heute?';
                        return document.getElementById('restzeit').getBoundingClientRect().left - document.querySelector('.sprech').getBoundingClientRect().right; }"""), 0)

    def test_spalte_und_kopf_mit_pfeilen(self):
        s = self.seite("studio", mehrere=True)
        s.wait_for_selector("#st-heute:not([hidden])")
        self.tasten(s, "ArrowUp")
        self.assertEqual(s.evaluate(GEWAEHLT), "restzeit")
        self.tasten(s, "ArrowRight")
        self.assertEqual(s.evaluate(GEWAEHLT), "post-marke")
        self.tasten(s, "ArrowRight")
        self.assertEqual(s.evaluate(GEWAEHLT), "glocke")
        self.tasten(s, "ArrowDown", "ArrowDown", "ArrowDown", "Home", "ArrowLeft")
        self.assertTrue(s.evaluate("document.querySelector('.gewaehlt').closest('#studio') !== null"))
        for _ in range(6):
            if s.evaluate(GEWAEHLT) == "st-heute":
                break
            self.tasten(s, "ArrowUp" if s.evaluate("(() => { const k = [...document.querySelectorAll('#studio [data-f]')]; return k.indexOf(document.querySelector('.gewaehlt')) > k.findIndex((x) => x.id === 'st-heute'); })()") else "ArrowDown")
        self.assertEqual(s.evaluate(GEWAEHLT), "st-heute")
        self.tasten(s, "ArrowRight")
        self.assertTrue(s.evaluate("document.querySelector('.gewaehlt').classList.contains('kachel')"), "→ führt zurück in die Kacheln")
        self.tasten(s, "ArrowLeft")
        while s.evaluate(GEWAEHLT) != "st-heute":
            self.tasten(s, "ArrowDown")
        self.tasten(s, "Enter")
        s.wait_for_function("() => FernsehFranzi.zustand.overlay?.id === 'spiel-kalender'")
        self.assertEqual(self.fehler, [])

    def test_nichts_ragt_hinaus(self):
        for oberflaeche in ("studio", "kino", "buehne", "eigen", "klar", "konsole"):
            s = self.seite(oberflaeche, vorher=lambda h: h.einstellungen["startseite"].update(
                lieblinge=["spiel-vier", "spiel-malen", "spiel-puzzle", "spiel-garten", "spiel-keks", "spiel-labyrinth"]))
            s.wait_for_timeout(400)
            self.assertGreaterEqual(s.locator(".lieblinge .kachel").count(), 6, "voller Fall: zwei Zeilen Lieblinge neben der Spalte")
            self.assertEqual(s.evaluate("""() => [...document.querySelectorAll('.kachel, .b-karte:not([hidden]), .b-marke:not([hidden])')].filter((k) => {
                const r = k.getBoundingClientRect(); return r.width && (r.left < 0 || r.right > innerWidth || r.bottom > document.querySelector('footer').getBoundingClientRect().top + 1); })
                .map((k) => k.dataset.id || k.id)"""), [], oberflaeche)

    def test_welt_wohnung_und_zurueck(self):
        s = self.seite("franzis-welt")
        s.wait_for_selector("#welt.welt")
        self.assertEqual(s.locator(".tuer").count(), 5)                     # 9.1: dazu „Kreativ“
        self.assertEqual(s.evaluate(GEWAEHLT), "tuer-spielen")
        self.tasten(s, "ArrowRight", "ArrowRight", "ArrowRight", "ArrowRight", "Enter")
        s.wait_for_selector("#welt.wohnung")
        self.assertEqual(s.evaluate(GEWAEHLT), "ding-franzi")
        s.locator("[data-id=ding-regal]").click()                                 # Bücherregal -> Geschichten
        s.wait_for_selector("#pfad:has-text('Geschichten')")
        self.tasten(s, "Escape")
        s.wait_for_selector("#welt.wohnung")
        self.assertEqual(s.evaluate(GEWAEHLT), "ding-regal", "STOP führt zu dem Ding zurück, von dem man kam")
        self.tasten(s, "Escape")
        s.wait_for_selector("#welt.welt")
        self.assertEqual(s.evaluate(GEWAEHLT), "tuer-wohnung")
        self.tasten(s, "Escape")                                                   # hier ist Zuhause: STOP tut nichts
        self.assertEqual(s.locator("#welt.welt").count(), 1)
        self.assertEqual(self.fehler, [])

    def test_welt_als_kachel_im_studio(self):
        s = self.seite("studio")
        s.locator("[data-id=ordner-welt]").click()
        s.wait_for_selector("#welt")
        self.tasten(s, "Escape")
        s.wait_for_selector("#welt", state="detached")
        self.assertEqual(s.evaluate(GEWAEHLT), "ordner-welt")
        self.assertTrue(s.is_visible("header #restzeit") and s.is_visible("header #glocke"), "die Marken sind zurück im Kopf")

    def test_wer_schaut_mit_pin(self):
        s = self.seite("studio", mehrere=True, gewaehlt=False)
        s.wait_for_selector(".wer .person.gewaehlt")                               # nach dem Einschalten von selbst
        self.tasten(s, "ArrowRight", "Enter")
        s.wait_for_selector(".pin")
        self.tasten(s, "9", "9", "9", "9", "Enter")
        s.wait_for_selector(".pin .mahnung")
        self.assertIn("stimmt nicht", s.inner_text(".pin"))
        self.assertEqual(s.locator(".pin .voll").count(), 0)
        self.tasten(s, "1", "3", "5", "7", "Enter")
        s.wait_for_function("() => document.body.dataset.ansicht === 'klar' && window.FernsehFranzi?.startMs")
        self.assertEqual(self.gewechselt, [{"id": "p2", "pin": "9999"}, {"id": "p2", "pin": "1357"}])
        self.assertEqual(s.locator(".wer").count(), 0, "nach der Wahl fragt die Seite nicht noch einmal")
        self.assertNotIn("1357", s.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])"))
        self.assertEqual(self.fehler, [])

    def test_bereich_mit_wenigen_apps_und_eingang(self):
        s = self.seite("studio")
        s.click('[data-id="ordner-netzwerk"]')                                        # „Lernen“ öffnet den Lernort
        s.wait_for_selector('.zeile[data-art="raster gross"] .kachel.gewaehlt .zusatz')
        breit = s.evaluate("() => document.querySelector('.kachel.gewaehlt').getBoundingClientRect().height")
        self.assertGreater(breit, 170, "wenige Apps stehen als große Kacheln da")
        self.tasten(s, "Escape")
        s.click("#glocke")
        s.wait_for_selector("#mitteilungen.b-wurzel")
        self.tasten(s, "Escape")
        s.wait_for_selector("#mitteilungen", state="detached")
        s.click("#post-marke")
        s.wait_for_selector(".postfach.b-wurzel")
        self.assertEqual(self.fehler, [])

    def test_klar_lieblinge_fuellen_die_breite(self):
        s = self.seite("klar")
        rechts = s.evaluate("() => ['.lieblinge > :last-child', '#reihen .bereiche > :last-child'].map((k) => Math.round(document.querySelector(k).getBoundingClientRect().right))")
        self.assertAlmostEqual(rechts[0], rechts[1], delta=2)

    def test_meldung_spaeter_bleibt_im_eingang(self):
        s = self.seite("studio", vorher=lambda h: h.familie.nachricht("Essen ist fertig!", bleibt=True))
        s.wait_for_selector("#meldungen.mit-franzi")
        self.tasten(s, "Escape")
        s.wait_for_selector("#meldungen", state="detached")
        s.evaluate("() => FernsehFranzi.ladeKacheln()")
        s.wait_for_timeout(2500)
        self.assertEqual(s.locator("#meldungen").count(), 0)
        self.assertEqual([s.inner_text("#post-marke").strip(), s.inner_text("#glocke").strip()], ["1 neu", ""])

    def test_franzi_aus_nur_wichtiges(self):
        def vorher(h):                                                         # was erscheint, entscheidet der Server
            h.profile.aendern({"id": "p1", "franzi": "aus"})
            h.familie.nachricht("Nur so ein Gruß", quelle="Franzi", bleibt=True)
        s = self.seite("klar", franzi="aus", mehrere=True, vorher=vorher)
        s.wait_for_function("() => document.getElementById('glocke').innerText.trim() === '1'")
        self.assertEqual(s.locator("#meldungen").count(), 0)
        self.hub.familie.nachricht("Turnbeutel!", quelle="Erinnerung", bleibt=True)
        s.reload()
        s.wait_for_selector("#meldungen.schlicht")
        self.assertIn("Turnbeutel!", s.inner_text("#meldungen"))
        self.assertNotIn("Gruß", s.inner_text("#meldungen"))
        self.assertEqual(s.locator("#meldungen .franzi").count(), 0)

    def test_ein_profil_ohne_franzi_zeigt_alle_meldungen(self):
        s = self.seite("studio", franzi="aus", vorher=lambda h: h.familie.nachricht("Nur so ein Gruß", quelle="Oma", bleibt=True))
        s.wait_for_selector("#meldungen.schlicht")
        self.assertIn("Gruß", s.inner_text("#meldungen"))


if __name__ == "__main__":
    unittest.main()
