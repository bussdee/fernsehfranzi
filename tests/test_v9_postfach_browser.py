"""v9 P18: der ganze Weg im Browser - Kind schreibt an eine neue Adresse, Eltern prüfen am Handy, die Mail geht raus, die Antwort kommt an.
Der Mail-Server ist eine Attrappe (test_80304), nichts geht ins Netz."""
import imaplib
import json
import os
import re
import smtplib
import sys
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernsehfranzi import post, web  # noqa: E402
from test_80304 import KONTO, FakeImap, FakeSmtp, mail  # noqa: E402
from test_v9_eingang import MAMA, OMA, Basis  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

NEU, PIN = "lena@beispiel.test", "482913"
KNOPF = "() => document.querySelector('.pf-schreiben .gewaehlt')?.innerText.includes('Abschicken')"


class MitServern(Basis):
    def setUp(self):
        super().setUp()
        self.h.pin_festlegen(PIN, erster_start_am_tv=True)
        post.konto_speichern(self.ordner, KONTO)
        self.oma = post.kontakt_speichern(self.ordner, {"name": "Oma", "adresse": "oma@beispiel.test", "symbol": "👵"})
        FakeSmtp.gesendet, FakeImap.postfach = [], {}
        for ziel, name, statt in ((smtplib, "SMTP_SSL", FakeSmtp), (imaplib, "IMAP4_SSL", FakeImap)):
            p = mock.patch.object(ziel, name, statt)
            p.start()
            self.addCleanup(p.stop)
        self.h.telegram.melde_eltern = lambda *a, **k: []
        self.tv, self.lan = (self.server(k) for k in (web.KioskHandler, web.LanHandler))

    def server(self, art):
        s = web.baue_server(art, self.h, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]

    def mails(self):
        return post.lade(self.ordner)["nachrichten"]


class ElternSeiteOhneAnmeldung(MitServern):
    def test_heimnetz_liefert_nur_die_bausteine_der_eltern_seite(self):
        """Die Eltern-Seite lädt eltern-postfach.js mit allem, was es braucht; die Startseite des Fernsehers bleibt zu."""
        def hole(pfad):
            try:
                with urllib.request.urlopen(self.lan + pfad, timeout=5) as r:
                    return r.status, r.read().decode("utf-8")
            except urllib.error.HTTPError as e:
                return e.code, ""
        offen, gesehen = ["/js/eltern-app.js", "/js/eltern-handy.js"], set()
        while offen:
            pfad = offen.pop()
            if pfad in gesehen:
                continue
            gesehen.add(pfad)
            code, text = hole(pfad)
            self.assertEqual(code, 200, pfad)
            offen += [os.path.normpath(os.path.join(os.path.dirname(pfad), m)) for m in re.findall(r'(?:from|import)\s*\(?\s*"(\.{1,2}/[^"]+\.js)"', text)]
        self.assertIn("/js/eltern-postfach.js", gesehen)
        for zu in ("/js/start.js", "/js/startseite.js", "/js/mitteilungen.js", "/api/postfach", "/api/mitteilungen", "/js/postfach-../start.js"):
            self.assertNotEqual(hole(zu)[0], 200, zu)
        self.assertIn(hole("/api/eltern/postfach")[0], (401, 403))


class Ausprobieren(MitServern):
    def test_eltern_sehen_im_probelauf_nur_beispiele(self):
        """Ausprobieren zeigt die echte App, aber nie Nachrichten oder Entwürfe des Kindes - sonst wäre „Wer liest mit?“ gelogen."""
        self.h.profile.aendern({"id": "p1", "stufe": "jugend"})
        self.h.briefkasten.regeln_setzen("p1", "neue", "absender")
        post.einsortieren(self.ordner, mail("oma@beispiel.test", "Geheimsache", "Geheimsache Text"))
        self.h.briefkasten.entwurf_speichern({"an": {"art": "mail", "id": self.oma["id"]}, "betreff": "Geheimsache", "text": "Geheimsache Entwurf"})
        self.schreibe(OMA, "Geheimsache Telegram")
        self.h.eltern_nachricht("Geheimsache Meldung")

        def hole(pfad, daten=None, **kopf):
            r = urllib.request.Request(self.lan + pfad, None if daten is None else json.dumps(daten).encode(), dict({"Content-Type": "application/json"}, **kopf))
            try:
                with urllib.request.urlopen(r, timeout=5) as a:
                    return a.status, a.read().decode("utf-8", "replace"), a.headers
            except urllib.error.HTTPError as e:
                return e.code, e.read().decode("utf-8", "replace"), e.headers
        sitzung = json.loads(hole("/api/eltern/anmelden", {"pin": PIN})[1])["token"]
        keks = hole("/api/eltern/probe-start", {}, **{"X-FF-Eltern": sitzung})[2]["Set-Cookie"].split(";")[0]
        for faden in self.h.briefkasten.fuer_tv()["faeden"]:
            self.assertNotIn("Geheimsache", hole("/api/postfach/faden?id=" + faden["id"], Cookie=keks)[1], faden["id"])
        for pfad in sorted(p for m, p in web.KioskHandler.routen(self.h) if m == "GET" and p not in web.KioskHandler.PROBE_GESPERRT):
            if re.search(r"post|nachricht|telegram|eingang|meldung|mitteilung|status|hilfe|umfrage", pfad):
                self.assertNotIn("Geheimsache", hole(pfad, Cookie=keks)[1], pfad)
        code, text, _ = hole("/api/postfach", Cookie=keks)
        self.assertEqual((code, json.loads(text)["name"]), (200, "Mia"))
        self.assertEqual(hole("/api/postfach/bild?datei=x.png", Cookie=keks)[0], 404)
        vorher = len(self.mails())
        self.assertEqual(json.loads(hole("/api/postfach/entwurf", {"text": "x"}, Cookie=keks)[1])["entwurf"]["id"], "probe")
        self.assertTrue(json.loads(hole("/api/postfach/senden", {"id": "probe"}, Cookie=keks)[1])["probe"])
        self.assertEqual((len(self.mails()), len(self.h.briefkasten.entwuerfe()), FakeSmtp.gesendet), (vorher, 1, []))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class GanzerWeg(MitServern):
    def setUp(self):
        super().setUp()
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.b = self.pw.chromium.launch()
        self.addCleanup(self.b.close)
        self.fehler = []

    def seite(self, url, **k):
        c = self.b.new_context(bypass_csp=True, **k)
        s = c.new_page()
        s.set_default_timeout(10000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(url)
        return s

    def fernseher(self):
        return self.seite(self.tv + "/#spiel-nachrichten", viewport={"width": 1280, "height": 720})

    def handy(self, ziel="#familie/post"):
        e = self.seite(self.lan + "/", viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        e.fill(".eh-pin", PIN)
        e.click("text=Anmelden")
        e.wait_for_selector(".eh-leiste")
        e.goto(self.lan + "/" + ziel)
        return e

    def tippe(self, s, feld, text):
        """OK auf dem Feld, tippen, STOP = fertig"""
        s.wait_for_selector(".pf-feld-%s.gewaehlt" % feld)
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-tasten")
        s.keyboard.type(text)
        s.keyboard.press("Escape")

    def schreibe_an_neue_adresse(self, s):
        s.wait_for_selector(".pf-neu.gewaehlt")
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-wahl.gewaehlt:has-text('Neue E-Mail-Adresse')")
        s.keyboard.press("Enter")
        self.tippe(s, "adresse", NEU)
        self.tippe(s, "name", "Lena")
        self.tippe(s, "betreff", "Schlitten")
        self.tippe(s, "text", "Kommst du morgen?")
        s.wait_for_function(KNOPF)

    def test_neue_adresse_pruefen_senden_und_antwort(self):
        s = self.fernseher()
        self.schreibe_an_neue_adresse(s)
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-n-stand.wartet")
        self.assertEqual((self.mails()[-1]["status"], FakeSmtp.gesendet), ("wartet", []), "ohne Ja der Eltern geht nichts raus")
        self.assertEqual((self.h.briefkasten.entwuerfe("p1"), s.evaluate("() => Object.keys(localStorage).filter((k) => k.includes('postfach-rettung'))")), ([], []))
        # Mama oder Papa am Handy: Text anpassen, Namen des Kontakts wählen, Ja sagen
        e = self.handy()
        e.wait_for_selector(".ep-freigaben textarea")
        self.assertIn("Neue Adresse", e.inner_text(".ep-freigaben"))
        self.assertIn(NEU, e.inner_text(".ep-freigaben"))
        e.fill(".ep-freigaben textarea", "Kommst du morgen mit?")
        e.click("text=Senden und Kontakt freigeben")
        e.wait_for_function("() => !document.querySelector('.ep-freigaben')")
        self.assertLessEqual(e.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(len(FakeSmtp.gesendet), 1)
        raus = FakeSmtp.gesendet[0]
        self.assertEqual((raus["To"], raus["Subject"], raus.get_body().get_content().strip()), ("Lena <%s>" % NEU, "Schlitten", "Kommst du morgen mit?"))
        self.assertIn(NEU, [k["adresse"] for k in post.lade(self.ordner)["kontakte"]])
        # Lena antwortet
        FakeImap.postfach = {1: mail("Lena <%s>" % NEU, "Re: Schlitten", "Ja, um zehn am Berg!", mid="<antwort@beispiel.test>")}
        neu = post.abrufen(self.ordner)
        self.assertEqual([n["kontakt"] != "" for n in neu], [True], "Lena ist jetzt Kontakt, ihre Mail kommt direkt an")
        self.h.post_neu_melden(neu)
        s.close()
        s = self.fernseher()
        s.wait_for_selector(".pf-zeile.neu.gewaehlt:has-text('Lena')")
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-nachricht.rein")
        verlauf = s.inner_text(".pf-verlauf")
        self.assertIn("Kommst du morgen mit?", verlauf)
        self.assertIn("Ja, um zehn am Berg!", verlauf)
        self.assertEqual(self.fehler, [])

    def test_ablehnen_mit_grund_und_noch_einmal(self):
        s = self.fernseher()
        self.schreibe_an_neue_adresse(s)
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-n-stand.wartet")
        e = self.handy()
        e.click("text=Nicht senden …")
        e.click("text=Schreib mir vorher kurz, wer das ist.")
        e.click(".ep-freigaben >> text=/^Nicht senden$/")
        e.wait_for_function("() => !document.querySelector('.ep-freigaben')")
        self.assertEqual(FakeSmtp.gesendet, [])
        s.close()
        s = self.fernseher()
        s.wait_for_selector(".pf-zeile.gewaehlt")
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-grund")
        self.assertIn("wer das ist", s.inner_text(".pf-grund"))
        self.assertIn("Noch einmal schreiben", s.inner_text(".pf-knoepfe .gewaehlt"))
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-schreiben")
        self.assertIn("Kommst du morgen?", s.inner_text(".pf-feld-text"))
        self.assertEqual(self.fehler, [])

    def test_entwurf_ueberlebt_das_ausschalten(self):
        s = self.fernseher()
        self.schreibe_an_neue_adresse(s)
        kontext = s.context                                                       # dasselbe Browser-Profil wie nach dem Einschalten
        kopie = json.loads(s.evaluate("() => localStorage.getItem(Object.keys(localStorage).find((k) => k.includes('postfach-rettung')))") or "null")
        da = [e["text"] for e in self.h.briefkasten.fuer_tv()["entwuerfe"]]
        self.assertTrue("Kommst du morgen?" in da or (kopie or {}).get("text") == "Kommst du morgen?", "kein Augenblick ohne Kopie")
        s.close()                                                                 # Strom weg, bevor abgeschickt ist
        s = kontext.new_page()
        s.set_default_timeout(10000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(self.tv + "/#spiel-nachrichten")
        s.wait_for_selector("[data-fach=entwuerfe] b")
        s.click("[data-fach=entwuerfe]")
        s.wait_for_selector(".pf-zeile:has-text('Kommst du morgen?')")
        self.assertEqual(self.mails(), [])
        self.assertEqual(self.fehler, [])

    def test_fremde_mail_bleibt_text(self):
        """HTML wird nie ausgeführt, Bilder aus dem Netz werden nicht geladen, Links sind kein Ziel."""
        post.einsortieren(self.ordner, mail("oma@beispiel.test", "Schau", "Hallo <b>Mia</b> http://boese.test/x",
                                            html="<img src='http://boese.test/pixel.gif'><script>window.boese=1</script><a href='http://boese.test/x'>hier</a>"))
        s = self.seite(self.tv + "/", viewport={"width": 1280, "height": 720})
        netz = []
        s.on("request", lambda r: netz.append(r.url))
        s.goto("about:blank")
        s.goto(self.tv + "/#spiel-nachrichten")
        s.wait_for_selector(".pf-zeile.gewaehlt")
        s.keyboard.press("Enter")
        s.wait_for_selector(".pf-nachricht.rein")
        self.assertIn("<b>Mia</b>", s.inner_text(".pf-verlauf"))
        self.assertEqual(s.locator(".pf-leser a, .pf-leser script, .pf-leser iframe").count(), 0)
        self.assertIsNone(s.evaluate("window.boese ?? null"))
        self.assertEqual([u for u in netz if "boese" in u], [])
        self.assertEqual(self.fehler, [])

    def test_fuer_wen_ist_das(self):
        """Mama schreibt per Telegram ohne Namen: Die Rückfrage steht bei den Freigaben oben, die Wahl stellt die Nachricht zu."""
        jonas = self.h.profile.anlegen({"name": "Jonas", "stufe": "jugend"})["id"]
        self.schreibe(MAMA, "Bin um fünf zu Hause")
        self.assertEqual(len(self.h.telegram.offene_fragen()), 1)
        e = self.handy()
        frage = e.locator(".ep-freigaben [data-frage]")
        frage.wait_for()
        self.assertIn("Bin um fünf zu Hause", frage.inner_text())
        frage.locator("button", has_text="Jonas").click()
        e.wait_for_function("() => !document.querySelector('[data-frage]')")
        self.assertEqual((self.h.telegram.offene_fragen(), self.texte(jonas), self.texte("p1")), ([], ["Bin um fünf zu Hause"], []))
        self.assertEqual(self.fehler, [])

    def test_eltern_schreiben_an_mehrere(self):
        jonas = self.h.profile.anlegen({"name": "Jonas", "stufe": "jugend"})["id"]
        e = self.handy()
        e.click("text=Neue Nachricht")
        e.wait_for_selector(".ep-dialog[open]")
        e.locator(".ep-dialog button", has_text="Jonas").click()
        e.fill(".ep-dialog textarea", "In einer Stunde fahren wir los.")
        e.locator(".ep-dialog button", has_text="Senden").click()
        e.wait_for_selector(".ep-dialog:not([open])", state="attached")
        for pid in ("p1", jonas):
            self.assertIn("In einer Stunde", json.dumps(self.h.briefkasten.fuer_eltern(pid)["faeden"], ensure_ascii=False), pid)
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
