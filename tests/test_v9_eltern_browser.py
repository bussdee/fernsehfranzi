"""v9 P3: Eltern-Seite mit zwei Profilen (Empfänger wählen, Freund zuordnen, Buchungen) und die Routen des Eingangs."""
import json
import os
import re
import sys
import threading
import unittest
import urllib.error
import urllib.request

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernsehfranzi import web  # noqa: E402
from test_v9_eingang import FREUND, MAMA, Basis  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"


class MitServer(Basis):
    def server(self, klasse):
        s = web.baue_server(klasse, self.h, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]


class Routen(MitServer):
    def ruf(self, pfad, d=None):
        kopf = {"X-FF-Token": self.token, "Content-Type": "application/json", "X-FF-Profil": self.h.profile.ablage.aktiv_id}
        a = urllib.request.Request(self.url + pfad, json.dumps(d).encode() if d is not None else None, kopf)
        try:
            with urllib.request.urlopen(a, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_lesen_und_setzen(self):
        self.url, self.token = self.server(web.KioskHandler), self.h.token
        nr = self.h.eltern_nachricht("Hallo")["nr"]
        code, a = self.ruf("/api/eingang")
        self.assertEqual((code, a["neu"], a["franzi"], a["eintraege"][0]["zustand"], a["eintraege"][0]["zeigen"]), (200, 1, "aus", "neu", "karte"))
        self.assertEqual(self.ruf("/api/eingang", {"nummern": [nr], "zustand": "gelesen"})[1]["neu"], 0)
        self.assertIsNotNone(self.h.postfaecher.von().finde(nr)["gelesen"])
        for falsch in ({"nummern": [nr], "zustand": "weg"}, {"nummern": "1", "zustand": "neu"}, {"nummern": [True], "zustand": "neu"}):
            self.assertEqual(self.ruf("/api/eingang", falsch)[0], 400)

    def test_ohne_auswahl_gesperrt(self):
        self.url, self.token = self.server(web.KioskHandler), self.h.token
        self.zweites()
        self.h.profile._auswahl = True
        self.assertEqual(self.ruf("/api/eingang")[0], 403)
        self.assertEqual(self.ruf("/api/meldungen")[1]["meldungen"], [])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Fernseher(MitServer):
    """Was das Kind sieht, wenn Franzi nie eingeschaltet war und wenn die Eltern sie ausgeschaltet haben."""

    def seite(self, b):
        s = b.new_page(viewport={"width": 1280, "height": 720})
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(self.server(web.KioskHandler) + "/")
        s.wait_for_selector(".kachel")
        s.wait_for_function("() => document.querySelector('#post-marke span')?.textContent === 'Post'")
        return s

    def test_nie_eingeschaltet_wie_bisher(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = self.seite(b)
            self.h.eltern_nachricht("Essen ist fertig!")
            s.wait_for_selector("#meldungen:has-text('Essen ist fertig!')")
            s.wait_for_function("() => document.querySelector('#post-marke.hat-neue span')?.textContent === '1 neu'")
            s.click("#meldungen button:has-text('OK, gesehen')")
            s.wait_for_selector("#meldungen", state="detached")
            s.wait_for_function("() => document.querySelector('#post-marke:not(.hat-neue) span')?.textContent === 'Post'")
            b.close()
        self.assertEqual(self.fehler, [])

    def test_bewusst_aus_franzi_still_eltern_als_karte(self):
        self.franzi("aus")
        p2 = self.zweites()                                                    # auch bei mehreren Profilen
        self.franzi("aus", p2)
        self.h.profile.wechseln("p1", eltern=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = self.seite(b)
            self.h.familie.nachricht("Trink mal was!", quelle="Franzi", bleibt=True)
            s.wait_for_function("() => document.querySelector('#glocke.hat-neue span')?.textContent === '1'")
            self.assertEqual(s.locator("#meldungen").count(), 0)
            self.h.eltern_nachricht("Essen ist fertig!", None, "p1")
            s.wait_for_selector("#meldungen.schlicht:has-text('Essen ist fertig!')")
            self.assertEqual(s.locator("#meldungen .franzi").count(), 0)
            self.assertNotIn("Trink", s.inner_text("#meldungen"))
            self.h.umfrage_stellen("Was essen wir?", ["Pizza", "Nudeln"], {"name": "Mama"}, "p1")
            s.wait_for_selector("#meldungen:has-text('Was essen wir?')")
            b.close()
        self.assertEqual(self.fehler, [])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternSeite(MitServer):
    def test_offene_rueckfrage_auf_der_startseite(self):
        self.h.pin_festlegen(PIN, erster_start_am_tv=True)
        p2 = self.zweites()

        def aus(*a, **k):
            raise OSError("netz")
        self.h.telegram._aufruf = aus
        self.schreibe(MAMA, "Kommt nach Hause")
        url = self.server(web.LanHandler)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url + "/")
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            k = s.locator(".eh-karte:has-text('Für wen ist das?')")
            k.wait_for()
            self.assertIn("Kommt nach Hause", k.inner_text())
            k.locator("button:has-text('Tom')").click()
            k.wait_for(state="detached")
            b.close()
        self.assertEqual((fehler, self.texte(), self.texte(p2)), ([], [], ["Kommt nach Hause"]))

    def test_empfaenger_freund_und_buchungen(self):
        self.h.pin_festlegen(PIN, erster_start_am_tv=True)
        p2 = self.zweites()
        self.h.diamanten_geben(3, "Zimmer aufgeräumt", "eltern", "probe:1")
        url = self.server(web.LanHandler)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url + "/")
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            an = s.locator("label.eh-zeile", has=s.locator("span", has_text=re.compile("^An$"))).locator("select")
            s.fill("input[placeholder='Nachricht …']", "Komm bitte essen")
            s.locator("form button:has-text('Senden')").first.click()
            s.wait_for_selector(".eh-meldung.zeigen.fehler")                       # niemand gewählt: nichts geht an die falsche Person
            self.assertEqual((self.texte(), self.texte(p2)), ([], []))
            an.select_option(p2)
            s.locator("form button:has-text('Senden')").first.click()
            s.wait_for_selector(".eh-meldung.zeigen:not(.fehler)")
            self.assertEqual((self.texte(), self.texte(p2)), ([], ["Komm bitte essen"]))
            s.evaluate("location.hash = '#familie/telegram'")
            s.locator(".tg-kontakt:has-text('Chat %d') summary" % FREUND).first.click(timeout=8000)      # 9.0.5: Kontakte klappen auf
            s.wait_for_selector(".tg-kontakt[open] label.eh-zeile:has-text('Schreibt mit')", timeout=8000)
            with s.expect_response("**/api/eltern/postfach"):
                s.locator(".eh-eintrag:has-text('Chat %d') label.eh-zeile:has-text('Schreibt mit') select" % FREUND).select_option(p2)
            self.assertEqual(self.h.telegram.person_von({"id": FREUND}), p2)
            s.evaluate("location.hash = '#franzi/belohnungen/konto'")
            s.wait_for_selector(".eh-stern:has-text('Zimmer aufgeräumt')", timeout=8000, state="attached")
            self.assertIn("3 💎", s.locator(".eh-karte:has-text('Diamanten-Buchungen')").first.inner_text())
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
