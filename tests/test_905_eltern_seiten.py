"""9.0.5: Schulpost und Telegram-Seite auf der Eltern-Seite - Schnittstelle und Bedienung im Browser. Nie ins Netz."""
import json
import os
import re
import ssl
import sys
import threading
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

import test_902_klassenkiste as kk  # noqa: E402
from fernsehfranzi import schulbot, telegram, tls, web  # noqa: E402
from test_902_klassenkiste import KIND, PIN  # noqa: E402
from test_905_schulbot import LANG, LENA, MAMA, PAPA, Bot  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

BRIEF = "d" * 32


class Seite(Bot):
    server, ruf = kk.Schnittstelle.server, kk.Schnittstelle.ruf

    def setUp(self):
        super().setUp()
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.lan, self.tv = self.server(web.LanHandler), self.server(web.KioskHandler)
        self.token = self.hub.eltern_anmelden(PIN, quelle="tv", von="127.0.0.1")[0]
        echt = self.t._aufruf

        def aufruf(methode, daten, timeout=40):
            if methode == "getMe":
                return {"first_name": "Franzi", "username": "beispiel_bot"}
            return echt(methode, daten, timeout)
        self.t._aufruf = aufruf

    def post(self, was, **mehr):
        code, text = self.ruf(self.lan, "/api/eltern/schule/post", dict(mehr, was=was))
        return code, json.loads(text)


class Schnittstelle(Seite):
    def test_nur_eltern_nur_im_heimnetz(self):
        neu = {("POST", "/api/eltern/schule/post"), ("POST", "/api/eltern/schule/anhang"), ("GET", "/api/eltern/telegram-seite"), ("POST", "/api/eltern/telegram-probe"), ("POST", "/api/eltern/telegram-zertifikat")}
        self.assertFalse(neu & set(web.KioskHandler.routen(self.hub)), "am Fernseher gibt es das nicht")
        self.z["anfragen"].clear()
        for methode, weg in neu:
            self.assertEqual(self.ruf(self.lan, weg, {} if methode == "POST" else None, token=False)[0], 401, weg)
        self.assertEqual(self.z["anfragen"], [])

    def test_alles_lesbar(self):
        for was, mehr in (("mitteilungen", {}), ("mitteilung", {"id": LANG}), ("gespraeche", {}), ("gespraech", {"art": "dm", "id": "abc1"}), ("kontakte", {}), ("briefe", {}), ("krank", {}), ("sprechtage", {})):
            code, a = self.post(was, **mehr)
            self.assertEqual(code, 200, was)
            self.assertTrue(a.get(was) or was == "krank" and a["kinder"], was)

    def test_schreiben(self):
        self.assertEqual(self.post("abstimmen", id=LANG, antwort="0b")[1]["mitteilung"]["umfrage"]["antworten"][1]["meine"], True)
        self.assertEqual(self.post("brief_antwort", id=BRIEF, kind=KIND, antwort="Ja")[1]["brief"]["offen"], False)
        self.assertEqual(self.post("schreiben", art="dm", id="abc1", text="Danke")[1]["gespraech"]["nachrichten"][-1]["text"], "Danke")
        self.assertTrue(self.post("krank_melden", kind=KIND, von="2026-11-19", bis="2026-11-19", grund="arzttermin")[1]["meldungen"])
        self.assertTrue(self.post("buchen", id="52a", kind_nr=1)[1]["sprechtage"][1]["meiner"])

    def test_unsinn(self):
        for was, mehr in (("", {}), ([], {}), ("abstimmen", {"id": LANG, "antwort": ["0b"]}), ("schreiben", {"art": ["dm"], "id": "abc1", "text": "x"}), ("schreiben", {"art": "dm", "id": "../x", "text": "x"}),
                          ("schreiben", {"art": "dm", "id": "abc1", "text": {"a": 1}}), ("krank_melden", {"kind": KIND, "von": "morgen", "bis": 3, "grund": "x"}), ("brief_antwort", {"id": BRIEF, "kind": "ffff"}),
                          ("buchen", {"id": "52a", "kind_nr": True}), ("buchen", {"id": "52a", "kind_nr": 9})):
            code, a = self.post(was, **mehr)
            self.assertEqual(code, 400, (was, mehr, a))
        self.assertEqual([w for w, _ in self.z["gesendet"] if not w.endswith("/read")], [])

    def test_anhang_nur_als_datei(self):
        r = urllib.request.Request(self.lan + "/api/eltern/schule/anhang", data=json.dumps({"art": "brief", "id": BRIEF, "nr": 0}).encode(), headers={"Content-Type": "application/json", "X-FF-Eltern": self.token})
        with urllib.request.urlopen(r, timeout=10) as a:
            self.assertEqual((a.headers["Content-Type"], a.headers["X-Content-Type-Options"], a.read()), ("application/octet-stream", "nosniff", b"%PDF"))

    def test_telegram_seite_und_probe(self):
        code, text = self.ruf(self.lan, "/api/eltern/telegram-seite")
        s = json.loads(text)["seite"]
        self.assertEqual((code, s["bots"]["eltern"]["adresse"], s["klassenkiste"]["verbunden"]), (200, "beispiel_bot", True))
        self.assertNotIn(self.eltern_token, text)
        self.assertEqual(self.ruf(self.lan, "/api/eltern/telegram-probe", {"chat": PAPA})[0], 200)
        self.assertEqual((self.aufrufe[-1][1]["chat_id"], self.aufrufe[-1][2]), (PAPA, "eltern"))
        for falsch in (LENA, 999, None):
            self.assertEqual(self.ruf(self.lan, "/api/eltern/telegram-probe", {"chat": falsch})[0], 400)

        def gesperrt(methode, daten, timeout=40):
            raise urllib.error.HTTPError("x", 403, "Forbidden", {}, None)
        self.t._aufruf = gesperrt
        self.assertIn("noch nicht geschrieben", self.ruf(self.lan, "/api/eltern/telegram-probe", {"chat": MAMA})[1])

    def test_zertifikat_per_telegram(self):
        weg = "/api/eltern/telegram-zertifikat"
        self.assertEqual(self.ruf(self.lan, weg, {"chat": PAPA})[0], 400, "ohne HTTPS gibt es keins")
        self.schreibt("/zertifikat")
        self.assertIn("HTTPS", self.aufrufe[-1][1]["text"])
        self.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        self.hub.tls_kontext()
        dateien = []
        self.t._hochladen = lambda methode, feld, chat, roh, name, typ, text="": dateien.append((methode, chat, roh, name, text))
        self.assertEqual(self.ruf(self.lan, weg, {"chat": PAPA})[0], 200)
        self.schreibt("/zertifikat")
        self.assertEqual([(d[0], d[1], d[3]) for d in dateien], [("sendDocument", PAPA, "fernsehfranzi-ca.crt")] * 2)
        self.assertEqual(ssl.DER_cert_to_PEM_cert(dateien[0][2]).strip(), tls.ca_pem(self.hub.ordner).strip())
        self.assertIn(".local:8766", dateien[0][4])
        self.assertLessEqual(len(dateien[0][4]), 900, "Telegram kürzt längere Texte")
        self.assertEqual(self.ruf(self.lan, weg, {"chat": LENA})[0], 400, "nur Eltern")
        self.assertEqual(len(dateien), 2)

    def test_befehlsliste_ist_vollstaendig_und_stimmt(self):
        liste = {b.split()[0].lstrip("/") for _, _, _, bs in telegram.BEFEHL_GRUPPEN for b, _ in bs}
        self.assertFalse({n for n, _ in telegram.MENUE + schulbot.BEFEHLE} - liste - {"hilfe"})
        for b in sorted(liste - {"aus", "gutenacht"}):
            self.leeren()
            self.schreibt("/" + b)
            self.assertNotIn("kenne ich nicht", json.dumps(self.aufrufe, ensure_ascii=False), b)
        for b in liste:
            self.assertIn("/" + b, telegram.Telegram.HILFE + schulbot.HILFE, b)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Browser(Seite):
    def oeffne(self, pw, hash_, breite=390, schema="light"):
        b = pw.chromium.launch()
        s, self.fehler, self.breite = b.new_page(viewport={"width": breite, "height": 860}, color_scheme=schema, device_scale_factor=2 if os.environ.get("FF_BILDER") else 1), [], breite
        s.set_default_timeout(8000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.on("dialog", lambda d: d.accept())
        s.goto(self.lan + "/")
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.evaluate("h => { location.hash = h; }", hash_)
        return b, s

    def foto(self, s, name):
        self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth"), self.breite, name + ": nichts ragt über den Rand")
        if os.environ.get("FF_BILDER"):
            s.wait_for_timeout(300)
            s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "905-%s.png" % name), full_page=True)

    def test_telegram_seite(self):
        for breite, schema in ((390, "light"), (1280, "dark")):
            with sync_playwright() as pw:
                b, s = self.oeffne(pw, "#familie/telegram", breite, schema)
                s.wait_for_selector(".tg-kachel:has-text('Verbunden')")
                self.assertEqual(s.locator("a:has-text('Eltern-Bot öffnen')").get_attribute("href"), "https://t.me/beispiel_bot")
                for reiter in ("kontakte", "schule", "befehle", "meldungen", "nachrichten", "bots"):
                    s.click("[data-reiter=%s]" % reiter)
                    self.foto(s, "tg-%d-%s" % (breite, reiter))
                s.click("[data-reiter=befehle]")
                s.fill("input[type=search][aria-label='Befehl suchen']", "krank")
                self.assertEqual([x.split()[0] for x in s.locator(".tg-befehl:visible code").all_inner_texts()], ["/krank"])
                self.assertEqual(self.fehler, [])
                b.close()

    def test_telegram_schalter(self):
        with sync_playwright() as pw:
            b, s = self.oeffne(pw, "#familie/telegram")
            s.wait_for_selector(".tg-kachel:has-text('Verbunden')")
            s.click("[data-reiter=schule]")
            with s.expect_response("**/api/eltern/einstellungen"):
                s.locator("label.eh-zeile:has-text('Mama') input").click()
            self.assertFalse(self.t.kontakt_von(MAMA)["schule"])
            s.click("[data-reiter=meldungen]")
            with s.expect_response("**/api/eltern/einstellungen"):
                s.locator("input[aria-label^='Tagesbericht'][aria-label$='Papa']").click()
            self.assertEqual(self.t.kontakt_von(PAPA)["meldungen"], {"bericht": False})
            self.t._halt.set()
            s.click("[data-reiter=bots]")
            with s.expect_response("**/api/eltern/telegram-probe") as a:
                s.click("text=An Papa")
            self.assertEqual(a.value.status, 200)
            b.close()

    def test_app_karte_schickt_das_zertifikat(self):
        self.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        srv = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.hub.ordner, "z"), ("127.0.0.1", 0), tls=self.hub.tls_kontext())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        dateien = []
        self.t._hochladen = lambda *a: dateien.append(a)
        self.breite = 390
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_context(viewport={"width": 390, "height": 860}, ignore_https_errors=True, service_workers="block").new_page()
            s.goto("https://127.0.0.1:%d/#mehr/app" % srv.server_address[1])
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            with s.expect_response("**/api/eltern/telegram-zertifikat") as a:
                s.click("text=Per Telegram an Papa")
            self.assertEqual((a.value.status, dateien[0][2]), (200, PAPA))
            self.foto(s, "app-karte")
            b.close()

    def test_ohne_bot_fuehrt_die_seite(self):
        self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": "", "eltern_token": "", "chats": []}})
        with sync_playwright() as pw:
            b, s = self.oeffne(pw, "#familie/telegram")
            s.wait_for_selector("text=Noch kein Bot eingerichtet")
            self.assertTrue(s.locator("a:has-text('@BotFather öffnen')").is_visible())
            self.foto(s, "tg-neu")
            self.assertEqual(self.fehler, [])
            b.close()

    def test_schulpost(self):
        with sync_playwright() as pw:
            b, s = self.oeffne(pw, "#lernen/schule")
            def auf(reiter):
                s.locator(".sp .tg-reiter button", has_text=reiter).click()
            auf("Gespräche")
            s.click(".sp-eintrag:has-text('Frau Beispiel') summary")
            s.wait_for_selector(".sp-blase:has-text('telefonieren')")
            s.fill(".sp-schreiben textarea", "Ja, gern")
            s.click(".sp-schreiben button")
            s.wait_for_selector(".sp-blase.ich:has-text('Ja, gern')")
            self.foto(s, "sp-gespraech")
            auf("Mitteilungen")
            s.click(".sp-eintrag:has-text('Turnbeutel') summary")
            s.click("text=Ja, gern (2)")
            s.wait_for_selector("text=✅ Ja, gern")
            s.click("[aria-label='Reagieren mit 🎉']")
            s.wait_for_selector(".sp-reaktionen .an")
            with s.expect_download() as laden:
                s.click("text=📎 Plan.pdf")
            self.assertEqual(laden.value.suggested_filename, "Plan.pdf")
            self.foto(s, "sp-mitteilung")
            auf("Elternbriefe")
            s.click(".sp-eintrag:has-text('Ausflug') summary")
            s.locator(".sp-eintrag button", has_text=re.compile("^Ja$")).click()
            s.wait_for_selector("text=Mia: ✅ Ja")
            self.foto(s, "sp-brief")
            auf("Krankmelden")
            s.locator(".sp-inhalt button", has_text=re.compile("^Krankmelden$")).click()
            s.wait_for_selector("text=🤒 Mia: 18.11.")
            self.foto(s, "sp-krank")
            auf("Sprechtag")
            s.click("text=15:00")
            s.wait_for_selector("text=Euer Termin: 15:00 Uhr")
            self.foto(s, "sp-sprechtag")
            self.assertEqual([w for w, _ in self.z["gesendet"] if not w.endswith("/read")], [
                "/api/dm", "/api/polls/b011/vote", "/api/messages/%s/react" % LANG, "/api/briefe/%s/antwort" % BRIEF, "/api/absences", "/api/parent/conference-slots/%s/book" % ("e1" * 16)])
            self.assertEqual(self.fehler, [])
            b.close()


# die geerbten Bot-Fälle laufen in test_905_schulbot.py
del Bot
if __name__ == "__main__":
    unittest.main()
