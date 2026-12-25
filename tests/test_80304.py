"""8.0.304: E-Mail fürs Kind - Konto, Kontakte, Abruf (IMAP-Attrappe), Freigabe und Senden (SMTP-Attrappe), Telegram-Knöpfe,
Nachrichten-App am Fernseher und Eltern-Seite. Nie ins Netz.

Historie: entstanden mit 8.0.304.
"""
import base64
import os
import shutil
import smtplib
import imaplib
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from email.message import EmailMessage
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import post, telegram, web  # noqa: E402
from test_80288 import TG  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
KONTO = {"imap_host": "mail.beispiel.test", "imap_port": 993, "smtp_host": "mail.beispiel.test", "smtp_port": 465,
         "benutzer": "kind@beispiel.test", "passwort": "geheim-123", "absender": "Mia", "aktiv": True}


def mail(von, betreff, text, html=None, bild=False, mid=None, anhang=None):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = von, "kind@beispiel.test", betreff
    m["Date"] = "Tue, 22 Dec 2026 15:00:00 +0100"
    m["Message-ID"] = mid or "<%s@test>" % abs(hash((von, betreff, text)))
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    if bild:
        m.add_attachment(PNG, maintype="image", subtype="png", filename="katze.png")
    if anhang:
        m.add_attachment(b"%PDF", maintype="application", subtype="pdf", filename=anhang)
    return m.as_bytes()


class FakeImap:
    """Postfach mit UIDs; merkt sich, ob nur gelesen wurde."""
    postfach, validity, befehle = {}, b"77", []

    def __init__(self, host, port, ssl_context=None, timeout=None):
        FakeImap.befehle.append(("connect", host, port))

    def login(self, u, p):
        if p != "geheim-123":
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        FakeImap.befehle.append(("login", u))

    def select(self, box, readonly=False):
        FakeImap.befehle.append(("select", box, readonly))
        return "OK", [b"1"]

    def response(self, code):
        return (code, [FakeImap.validity]) if code == "UIDVALIDITY" else (code, [None])

    def uid(self, befehl, *args):
        if befehl == "SEARCH":
            ab = int(args[1].split()[1].split(":")[0])
            return "OK", [b" ".join(str(u).encode() for u in sorted(FakeImap.postfach) if u >= ab)]
        if befehl == "FETCH":
            FakeImap.befehle.append(("fetch", args[0], args[1]))
            return "OK", [(b"1 (UID %s BODY[] {n}" % args[0].encode(), FakeImap.postfach[int(args[0])]), b")"]
        raise AssertionError(befehl)

    def logout(self):
        pass


class FakeSmtp:
    gesendet = []

    def __init__(self, host, port, context=None, timeout=None):
        self.host = host

    def login(self, u, p):
        if p != "geheim-123":
            raise smtplib.SMTPAuthenticationError(535, b"nein")

    def send_message(self, m):
        FakeSmtp.gesendet.append(m)

    def starttls(self, context=None):
        pass

    def quit(self):
        pass


class Modul(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ff-post-")
        self.addCleanup(shutil.rmtree, self.d, True)
        FakeImap.postfach, FakeImap.befehle, FakeSmtp.gesendet = {}, [], []

    def test_konto_passwort_bleibt_geheim(self):
        k = post.konto_speichern(self.d, KONTO)
        self.assertNotIn("passwort", k)
        self.assertTrue(k["passwort_gesetzt"] and k["bereit"] and k["aktiv"])
        self.assertEqual(oct(os.stat(os.path.join(self.d, post.KONTO)).st_mode & 0o777), "0o600")
        post.konto_speichern(self.d, {"passwort": "", "absender": "Mia M"})             # leer = behalten
        self.assertEqual(post.konto_lade(self.d)["passwort"], "geheim-123")
        for falsch in ({"imap_host": "kein host!"}, {"smtp_port": 70000}, {"benutzer": "keine-adresse"}):
            with self.assertRaises(ValueError):
                post.konto_speichern(self.d, falsch)
        with self.assertRaises(ValueError):
            post.konto_speichern(tempfile.mkdtemp(dir=self.d), {"aktiv": True})            # ohne Server nicht einschalten

    def test_abruf_nur_lesen_kontakte_und_unbekannte(self):
        post.konto_speichern(self.d, KONTO)
        oma = post.kontakt_speichern(self.d, {"name": "Oma", "adresse": "Oma <oma@beispiel.test>", "symbol": "👵"})
        FakeImap.postfach = {
            5: mail("Oma <oma@beispiel.test>", "Hallo Mia", "Liebe Mia,\nwie geht's?\n\nAm 21.12.2026 schrieb Mia:\n> alt", bild=True),
            6: mail("Spam <werbung@spam.test>", "Gewinn!", "Klick hier", anhang="rechnung.pdf"),
            7: mail("oma@beispiel.test", "Nur HTML", "", html="<p>Gute <b>Nacht</b></p><script>alert(1)</script>"),
        }
        neu = post.abrufen(self.d, imap=FakeImap)
        self.assertEqual(len(neu), 3)
        self.assertIn(("select", "INBOX", True), FakeImap.befehle)                       # nur lesen
        self.assertTrue(all("PEEK" in b[2] for b in FakeImap.befehle if b[0] == "fetch"))
        self.assertEqual(post.abrufen(self.d, imap=FakeImap), [])                        # zweites Mal: nichts doppelt
        alle = post.lade(self.d)["nachrichten"]
        self.assertEqual([n["status"] for n in alle], ["neu", "unbekannt", "neu"])
        self.assertEqual(alle[1]["nicht_gespeichert"], ["rechnung.pdf"])
        self.assertEqual(len(alle[0]["anhaenge"]), 1)
        tv = post.fuer_tv(self.d)
        self.assertEqual([g["id"] for g in tv], ["mail:" + oma["id"]])
        texte = [n["text"] for n in tv[0]["nachrichten"]]
        self.assertTrue(texte[0].startswith("📌 Hallo Mia\nLiebe Mia,\nwie geht's?"))
        self.assertNotIn("> alt", texte[0])                                              # Zitat weg
        self.assertNotIn("alert", texte[1])
        self.assertIn("Gute Nacht", texte[1])
        self.assertEqual(tv[0]["ungelesen"], 2)
        datei = alle[0]["anhaenge"][0]["datei"]
        self.assertTrue(post.bild_fuer_kind(self.d, datei))
        self.assertIsNone(post.anhang_pfad(self.d, "../post.json"))
        post.gelesen(self.d, oma["id"])
        self.assertEqual(post.fuer_tv(self.d)[0]["ungelesen"], 0)
        # unbekannter Absender wird Kontakt: seine Mail sieht das Kind jetzt
        post.kontakt_speichern(self.d, {"name": "Werbung", "adresse": "werbung@spam.test"})
        self.assertEqual(len(post.fuer_tv(self.d)), 2)

    def test_neue_uidvalidity_liest_neu(self):
        post.konto_speichern(self.d, KONTO)
        FakeImap.postfach = {3: mail("a@b.test", "eins", "x", mid="<1@t>")}
        post.abrufen(self.d, imap=FakeImap)
        FakeImap.validity = b"78"
        self.addCleanup(setattr, FakeImap, "validity", b"77")
        FakeImap.postfach = {1: mail("a@b.test", "zwei", "y", mid="<2@t>")}
        self.assertEqual(len(post.abrufen(self.d, imap=FakeImap)), 1)

    def test_kind_schreibt_eltern_geben_frei(self):
        post.konto_speichern(self.d, KONTO)
        oma = post.kontakt_speichern(self.d, {"name": "Oma", "adresse": "oma@beispiel.test"})
        n = post.entwurf(self.d, oma["id"], "Hallo Oma! Ich hab dich lieb.", (PNG, "png"))
        self.assertEqual(n["status"], "wartet")
        self.assertIn("schauen noch drüber", post.fuer_tv(self.d)[0]["nachrichten"][-1]["text"])
        with self.assertRaises(ValueError):
            post.entwurf(self.d, "kfalsch00000", "x")
        gesendet = post.senden(self.d, n["id"], text="Hallo Oma! Ich hab dich sehr lieb.", ohne_bild=True, smtp_ssl=FakeSmtp)
        self.assertEqual(gesendet["status"], "gesendet")
        m = FakeSmtp.gesendet[0]
        self.assertEqual(m["To"], "Oma <oma@beispiel.test>")
        self.assertEqual(m["From"], "Mia <kind@beispiel.test>")
        self.assertIn("sehr lieb", m.get_body().get_content())
        self.assertEqual(list(m.iter_attachments()), [])                                  # Bild entfernt
        with self.assertRaises(ValueError):
            post.senden(self.d, n["id"], smtp_ssl=FakeSmtp)                                # nicht zweimal
        n2 = post.entwurf(self.d, oma["id"], "Noch eine")
        self.assertEqual(post.ablehnen(self.d, n2["id"])["status"], "abgelehnt")
        self.assertIn("nicht verschickt", post.fuer_tv(self.d)[0]["nachrichten"][-1]["text"])

    def test_senden_fehler_bleibt_zum_nochmal(self):
        post.konto_speichern(self.d, dict(KONTO, passwort="falsch"))
        oma = post.kontakt_speichern(self.d, {"name": "Oma", "adresse": "oma@beispiel.test"})
        n = post.entwurf(self.d, oma["id"], "Hallo")
        with self.assertRaises(ValueError):
            post.senden(self.d, n["id"], smtp_ssl=FakeSmtp)
        self.assertEqual(post.lade(self.d)["nachrichten"][-1]["status"], "fehler")
        post.konto_speichern(self.d, {"passwort": "geheim-123"})
        self.assertEqual(post.senden(self.d, n["id"], smtp_ssl=FakeSmtp)["status"], "gesendet")

    def test_verbindung_testen(self):
        post.konto_speichern(self.d, KONTO)
        self.assertEqual(post.verbindung_testen(self.d, imap=FakeImap, smtp_ssl=FakeSmtp),
                         ["✅ Abrufen (IMAP) klappt.", "✅ Senden (SMTP) klappt."])


class MitHubUndTelegram(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-80304-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 22, 16, 0)))
        self.hub.einstellungen_aendern({"telegram": TG, "name": "Mia"})
        self.hub.telegram._halt.set()
        if self.hub.telegram._lauf:
            self.hub.telegram._lauf.join(timeout=3)
        self.aufrufe = []

        def aufruf(methode, daten, timeout=40):
            if methode == "getUpdates":
                time.sleep(0.05)
                return []
            self.aufrufe.append((methode, daten))
            return {"message_id": len(self.aufrufe)} if methode == "sendMessage" else True
        self.hub.telegram._aufruf = aufruf
        post.konto_speichern(self.ordner, KONTO)
        self.oma = post.kontakt_speichern(self.ordner, {"name": "Oma", "adresse": "oma@beispiel.test", "symbol": "👵"})
        FakeSmtp.gesendet = []
        p = mock.patch.object(smtplib, "SMTP_SSL", FakeSmtp)
        p.start()
        self.addCleanup(p.stop)

    def warte(self, methode, anzahl):
        for _ in range(100):
            if len([a for a in self.aufrufe if a[0] == methode]) >= anzahl:
                return [d for m, d in self.aufrufe if m == methode]
            time.sleep(0.02)
        self.fail("%s kam nicht %d-mal: %s" % (methode, anzahl, self.aufrufe))

    def tippe(self, chat, daten):
        self.hub.telegram.knopf({"id": "cq%d" % len(self.aufrufe), "from": {"id": chat}, "data": daten,
                                 "message": {"chat": {"id": chat, "type": "private"}}})
        return [d for m, d in self.aufrufe if m == "answerCallbackQuery"][-1]["text"]

    def test_kind_schreibt_eltern_tippen_senden(self):
        satz = self.hub.post_kind_senden("mail:" + self.oma["id"], "Hallo Oma!")
        self.assertIn("Mama oder Papa", satz)
        gesendet = self.warte("sendMessage", 2)
        self.assertEqual({d["chat_id"] for d in gesendet}, {111, 222})                      # nur Eltern
        self.assertIn("Hallo Oma!", gesendet[0]["text"])
        knoepfe = [k["callback_data"] for z in gesendet[0]["reply_markup"]["inline_keyboard"] for k in z]
        nid = post.lade(self.ordner)["nachrichten"][-1]["id"]
        self.assertEqual(knoepfe, ["m:%s:s" % nid, "m:%s:n" % nid])
        self.assertIn("Verschickt", self.tippe(222, "m:%s:s" % nid))
        self.assertEqual(len(FakeSmtp.gesendet), 1)
        self.assertIn("schon erledigt", self.tippe(111, "m:%s:s" % nid))                   # Papa zu spät: nicht doppelt
        self.assertEqual(len(FakeSmtp.gesendet), 1)

    def test_unbekannter_absender_per_knopf_freigeben(self):
        n = post.einsortieren(self.ordner, mail("Tante Eva <eva@beispiel.test>", "Hallo", "Hi Mia"))
        self.hub.post_neu_melden([n])
        text = self.warte("sendMessage", 2)[0]
        self.assertIn("kein Kontakt", text["text"])
        self.assertIn("Tante Eva", self.tippe(111, "p:%s:j" % n["id"]))
        self.assertEqual({g["name"] for g in self.hub.post_tv()}, {"Oma", "Tante Eva"})

    def test_bild_teilen_und_foto_per_mail(self):
        os.makedirs(os.path.join(self.ordner, "zeichnungen"))
        with open(os.path.join(self.ordner, "zeichnungen", "zeichnung-20261222-150000.png"), "wb") as f:
            f.write(PNG)
        name = self.hub.bild_teilen("zeichnung", "zeichnung-20261222-150000.png", "mail:" + self.oma["id"])
        self.assertIn("Oma", name)
        n = post.lade(self.ordner)["nachrichten"][-1]
        self.assertEqual((n["status"], len(n["anhaenge"])), ("wartet", 1))
        with self.assertRaises(ValueError):
            self.hub.post_kind_senden("mail:" + self.oma["id"], "", foto=True)               # kein Foto vom Fernseher
        with self.assertRaises(ValueError):
            self.hub.post_kind_senden("mail:kandere00000", "x")

    def test_aus_heisst_aus(self):
        post.konto_speichern(self.ordner, {"aktiv": False})
        self.assertEqual(self.hub.post_tv(), [])
        with self.assertRaises(ValueError):
            self.hub.post_kind_senden("mail:" + self.oma["id"], "Hallo")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseherUndEltern(unittest.TestCase):
    def test_kind_schreibt_eltern_sehen_und_senden(self):
        ordner = tempfile.mkdtemp(prefix="ff-80304-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16, 0)))
        hub.einstellungen_aendern({"name": "Mia"})
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        post.konto_speichern(ordner, KONTO)
        oma = post.kontakt_speichern(ordner, {"name": "Oma", "adresse": "oma@beispiel.test", "symbol": "👵"})
        post.einsortieren(ordner, mail("oma@beispiel.test", "Grüße", "Hallo Mia, viele Grüße!", bild=True))
        FakeSmtp.gesendet = []
        p = mock.patch.object(smtplib, "SMTP_SSL", FakeSmtp)
        p.start()
        self.addCleanup(p.stop)
        tv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        eltern = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z2"), ("127.0.0.1", 0))
        for s in (tv, eltern):
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-nachrichten")
            s.wait_for_selector(".pf-zeile.gewaehlt")
            self.assertIn("Oma", s.inner_text(".pf-zeile.gewaehlt"))
            s.keyboard.press("Enter")                                            # Unterhaltung öffnen, „Antworten“ ist gewählt
            s.wait_for_selector(".pf-knoepfe .gewaehlt")
            self.assertIn("viele Grüße", s.inner_text(".pf-verlauf"))
            self.assertIn("Antworten", s.inner_text(".pf-knoepfe .gewaehlt"))
            self.assertNotIn("Sprechen", s.inner_text(".pf-knoepfe"))
            s.keyboard.press("Enter")
            s.wait_for_selector(".pf-schreiben .pf-feld-text.gewaehlt")
            s.keyboard.press("Enter")
            s.wait_for_selector(".pf-schreiben .pf-tasten")
            s.keyboard.type("Danke Oma")
            s.keyboard.press("Escape")                                           # fertig getippt, „Abschicken“ ist gewählt
            s.wait_for_function("() => document.querySelector('.pf-schreiben .gewaehlt')?.innerText.includes('Abschicken')", timeout=5000)
            s.keyboard.press("Enter")
            s.wait_for_selector(".pf-n-stand.wartet", timeout=8000)
            self.assertEqual(post.lade(ordner)["nachrichten"][-1]["status"], "wartet")
            # Eltern: freigeben mit geändertem Text
            e = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            e.on("pageerror", lambda x: fehler.append(str(x)))
            e.goto("http://127.0.0.1:%d/" % eltern.server_address[1])
            e.fill(".eh-pin", "482913")
            e.click("text=Anmelden")
            e.wait_for_selector(".eh-leiste")
            e.goto("http://127.0.0.1:%d/#familie/post" % eltern.server_address[1])
            e.wait_for_selector(".ep-freigaben textarea")
            e.fill(".ep-freigaben textarea", "Danke Oma! 💛")
            e.click(".ep-freigaben >> text=Senden >> nth=0")
            e.wait_for_function("() => !document.querySelector('.ep-freigaben')", timeout=8000)
            breite = e.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-karte')].map((k) => k.getBoundingClientRect().right))")
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(FakeSmtp.gesendet[0].get_body().get_content().strip(), "Danke Oma! 💛")
        self.assertLessEqual(breite, 390)


if __name__ == "__main__":
    unittest.main()
