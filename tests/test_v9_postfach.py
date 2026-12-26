"""v9 P18: Postfach und Benachrichtigungs-Center am Server - neue Adressen, Freigabe, Entwürfe, Einsicht der Eltern, Zähler.
Mail-Server und Telegram sind Attrappen, nichts geht ins Netz."""
import json
import os
import smtplib
import sys
import threading
import unittest
from email.message import EmailMessage
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernsehfranzi import briefkasten, eingang, post, profile, rechte, sicherung  # noqa: E402
from test_80304 import KONTO, PNG, FakeImap, FakeSmtp, mail  # noqa: E402
from test_v9_eingang import MAMA, OMA, Basis  # noqa: E402

NEU = "lena@beispiel.test"


class MitPost(Basis):
    def setUp(self):
        super().setUp()
        post.konto_speichern(self.ordner, KONTO)
        self.oma = post.kontakt_speichern(self.ordner, {"name": "Oma", "adresse": "oma@beispiel.test", "symbol": "👵"})
        FakeSmtp.gesendet, FakeImap.postfach = [], {}
        p = mock.patch.object(smtplib, "SMTP_SSL", FakeSmtp)
        p.start()
        self.addCleanup(p.stop)
        self.b = self.h.briefkasten
        self.b.hub.telegram.melde_eltern = lambda art, text, **k: self.gemeldet.append((art, text, k)) or []
        self.gemeldet = []
        self.an_eltern = []
        self.b.hub.telegram.kind_schreibt_eltern = lambda text: self.an_eltern.append(text) or []

    def entwurf(self, **d):
        return self.b.entwurf_speichern(dict({"an": {"art": "adresse", "adresse": NEU, "name": "Lena"}, "betreff": "Hallo Lena", "text": "Kommst du morgen?"}, **d))

    def mails(self):
        return post.lade(self.ordner)["nachrichten"]

    def center(self):
        return self.h.postfaecher.center()["eintraege"]

    def stufe(self, stufe):
        self.h.profile.aendern({"id": "p1", "stufe": stufe})


class NeueAdresse(MitPost):
    def test_ganzer_weg_bis_zur_antwort(self):
        e = self.entwurf()
        self.b.senden(e["id"])
        self.assertEqual(self.b.entwuerfe(), [])
        n = self.mails()[-1]
        self.assertEqual((n["status"], n["an"], n["kontakt"], FakeSmtp.gesendet), ("wartet", NEU, "", []))
        art, text, mehr = self.gemeldet[-1]
        self.assertEqual(art, "post")
        self.assertIn("NEUE Adresse", text)
        self.assertEqual([k[1] for z in mehr["knoepfe"] for k in z], ["m:%s:k" % n["id"], "m:%s:n" % n["id"]])
        f = self.b.fuer_tv()["faeden"][0]
        self.assertTrue(f["wartet"])
        self.assertEqual((f["art"], f["raus"]["stand"]), ("mail", "wartet"))
        # Eltern: Freigabe ohne Kontakt geht nicht, mit Kontakt schon
        frei = self.b.fuer_eltern("p1")["freigaben"][0]
        self.assertEqual((frei["neu"], frei["adresse"], frei["art"]), (True, NEU, "senden"))
        with self.assertRaisesRegex(ValueError, "ist neu"):
            self.h.post_freigeben(n["id"])
        self.assertEqual((FakeSmtp.gesendet, self.mails()[-1]["status"]), ([], "wartet"))
        self.h.post_freigeben(n["id"], kontakt={"name": "Lena aus der Schule", "symbol": "👧"})
        self.assertEqual(FakeSmtp.gesendet[0]["To"], "Lena aus der Schule <%s>" % NEU)
        self.assertEqual(FakeSmtp.gesendet[0]["Subject"], "Hallo Lena")
        self.assertIn("Lena aus der Schule", [k["name"] for k in post.lade(self.ordner)["kontakte"]])
        self.assertEqual((self.center()[0]["art"], self.center()[0]["gruppe"], self.center()[0]["ziel"]), ("system", "system", "spiel-nachrichten"))
        # Antwort kommt an und gehört zur selben Unterhaltung, auch mit anderem Betreff
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Message-ID"] = "Lena <%s>" % NEU, KONTO["benutzer"], "Ja!", "<antwort-1@beispiel.test>"
        m["In-Reply-To"], m["Date"] = FakeSmtp.gesendet[0]["Message-ID"], "Tue, 01 Dec 2026 16:00:00 +0100"
        m.set_content("Klar, ich komme.")
        FakeImap.postfach = {5: m.as_bytes()}
        self.h.post_neu_melden(post.abrufen(self.ordner, imap=FakeImap))
        faeden = [f for f in self.b.fuer_tv()["faeden"] if f["art"] == "mail"]
        self.assertEqual([(f["name"], f["betreff"], f["ungelesen"], f["anzahl"]) for f in faeden], [("Lena aus der Schule", "Hallo Lena", 1, 2)])
        self.assertEqual(self.b.ungelesen(), 1)
        self.b.gelesen(faeden[0]["id"])
        self.assertEqual(self.b.ungelesen(), 0)
        # Antwort des Kindes: hängt an derselben Unterhaltung und trägt die richtigen Kopfzeilen
        kid = faeden[0]["kontakt"]
        self.b.senden(self.entwurf(an={"art": "mail", "id": kid}, betreff="Re: Hallo Lena", text="Super!", faden=faeden[0]["id"])["id"])
        self.h.post_freigeben(self.mails()[-1]["id"])
        self.assertEqual(FakeSmtp.gesendet[1]["In-Reply-To"], "<antwort-1@beispiel.test>")
        self.assertIn(FakeSmtp.gesendet[0]["Message-ID"], FakeSmtp.gesendet[1]["References"])
        self.assertEqual(self.b.faden(faeden[0]["id"])["anzahl"], 3)

    def test_telegram_knopf_erlaubt_kontakt_und_sendet(self):
        self.b.senden(self.entwurf()["id"])
        nid = self.mails()[-1]["id"]
        c = {"id": MAMA, "name": "Mama"}
        self.assertIn("ist neu", self.h.telegram.knopf_ausfuehren(c, "m:%s:s" % nid))
        self.assertEqual(FakeSmtp.gesendet, [])
        self.assertIn("Verschickt", self.h.telegram.knopf_ausfuehren(c, "m:%s:k" % nid))
        self.assertEqual(len(FakeSmtp.gesendet), 1)
        self.assertIn("schon erledigt", self.h.telegram.knopf_ausfuehren(c, "m:%s:k" % nid))
        self.assertEqual(len(FakeSmtp.gesendet), 1)

    def test_ablehnen_mit_grund_und_noch_einmal(self):
        e = self.entwurf()
        self.b.senden(e["id"])
        nid = self.mails()[-1]["id"]
        self.h.post_ablehnen(nid, grund="Lena kennen wir noch nicht.", sperren=True)
        n = self.b.faden("mail:" + nid)["nachrichten"][-1]
        self.assertEqual((n["stand"], n["grund"]), ("abgelehnt", "Lena kennen wir noch nicht."))
        self.assertIn("Lena kennen wir noch nicht.", self.center()[0]["text"])
        neu = self.b.ueberarbeiten(nid)
        self.assertEqual((neu["text"], neu["an"]["adresse"]), ("Kommst du morgen?", NEU))
        with self.assertRaisesRegex(ValueError, "darfst du nicht schreiben"):
            self.b.senden(neu["id"])
        self.assertEqual(len(self.b.entwuerfe()), 1, "der Entwurf bleibt")
        self.assertEqual(self.b.fuer_eltern("p1")["kontakte"]["gesperrt"], [NEU])
        post.adresse_entsperren(self.ordner, NEU)
        self.b.senden(neu["id"])
        self.assertEqual(self.mails()[-1]["status"], "wartet")

    def test_rettungskopie_macht_keinen_doppelten_entwurf(self):
        a = self.entwurf()
        self.assertEqual(self.entwurf()["id"], a["id"])
        self.assertNotEqual(self.entwurf(text="Anders")["id"], a["id"])
        self.assertEqual(len(self.b.entwuerfe()), 2)

    def test_adresse_und_betreff_nehmen_keine_kopfzeilen(self):
        for falsch in ("a@b.test\nBcc: x@y.test", "a@b.test, c@d.test", "a b@c.test", "a@b", "a@@b.test", "Oma <oma@b.test>", "a@b.test;c@d.test", "a..b@c.test", ".a@c.test",
                       "a@-b.test", "a@b..test", "a@b.test\x00", "", "a" * 65 + "@b.test", '"x y"@b.test', "a@[127.0.0.1]", "a@127.0.0.1"):
            with self.subTest(falsch=falsch), self.assertRaises(ValueError):
                post.verfassen(self.ordner, an=falsch, betreff="x", text="x")
        self.assertEqual(post.adresse_pruefen(" Lena.M+tv@Beispiel.TEST "), "lena.m+tv@beispiel.test")
        self.assertEqual(post.adresse_pruefen("oma@müller.test"), "oma@xn--mller-kva.test")
        for falsch in ("Hallo\r\nBcc: x@y.test", "Hallo\nSubject: z", "a\u2028b"):
            with self.subTest(betreff=falsch), self.assertRaises(ValueError):
                post.verfassen(self.ordner, an=NEU, betreff=falsch, text="x")
        self.assertEqual(self.mails(), [])
        self.b.senden(self.entwurf()["id"])
        with self.assertRaises(ValueError):
            self.h.post_freigeben(self.mails()[-1]["id"], betreff="x\nBcc: b@c.test", kontakt={})
        self.assertEqual(FakeSmtp.gesendet, [])
        with self.assertRaises(ValueError):
            post.kontakt_speichern(self.ordner, {"name": "Zwei", "adresse": "a@b.test, c@d.test"})


class Entwuerfe(MitPost):
    def test_bleiben_nach_neustart_und_schreiben_nur_bei_aenderung(self):
        e = self.entwurf(an={"art": "adresse", "adresse": "lena@bei"})                       # halb getippt darf sein
        pfad = os.path.join(self.ordner, briefkasten.DATEI)
        vorher = os.stat(pfad).st_mtime_ns
        self.b.entwurf_speichern(dict(e))
        self.assertEqual(os.stat(pfad).st_mtime_ns, vorher)
        with self.assertRaises(ValueError):
            self.b.senden(e["id"])
        self.b = self.starte().briefkasten
        self.assertEqual([x["text"] for x in self.b.entwuerfe()], ["Kommst du morgen?"])

    def test_bilder_werden_kopiert_und_gehen_mit(self):
        os.makedirs(os.path.join(self.ordner, "zeichnungen"))
        z = os.path.join(self.ordner, "zeichnungen", "zeichnung-20261201-150000.png")
        with open(z, "wb") as f:
            f.write(PNG)
        e = self.entwurf(an={"art": "mail", "id": self.oma["id"]})
        for _ in range(3):
            e = self.b.entwurf_bild(e["id"], "zeichnung", os.path.basename(z))
        with self.assertRaisesRegex(ValueError, "Höchstens 3"):
            self.b.entwurf_bild(e["id"], "zeichnung", os.path.basename(z))
        e = self.b.entwurf_bild_weg(e["id"], e["bilder"][0])
        os.remove(z)
        self.assertTrue(self.b.bild_pfad(e["bilder"][0]))
        self.assertIsNone(self.b.bild_pfad("../post-konto.json"))
        self.b.senden(e["id"])
        self.assertEqual(len(self.mails()[-1]["anhaenge"]), 2)
        self.assertEqual(os.listdir(os.path.join(self.ordner, briefkasten.ORDNER)), [])
        self.h.post_freigeben(self.mails()[-1]["id"])
        self.assertEqual(len(list(FakeSmtp.gesendet[0].iter_attachments())), 2)

    def test_fehler_laesst_den_entwurf_liegen_und_nochmal_macht_keine_zweite(self):
        e = self.entwurf()
        with mock.patch.object(post, "verfassen", side_effect=ValueError("voll")), self.assertRaises(ValueError):
            self.b.senden(e["id"])
        self.assertEqual(len(self.b.entwuerfe()), 1)
        with mock.patch.object(self.b, "entwurf_loeschen", side_effect=ValueError("Karte voll")), self.assertRaises(ValueError):
            self.b.senden(e["id"])                                                           # Mail liegt schon, Entwurf auch noch
        self.b.senden(e["id"])
        self.assertEqual(len(self.mails()), 1)
        for i in range(briefkasten.ENTWUERFE_MAX):
            self.entwurf(text="Text %d" % i)
        with self.assertRaisesRegex(ValueError, "schon 20"):
            self.entwurf()

    def test_telegram_und_familie_aus_demselben_fenster(self):
        namen = [(x["art"], x["name"]) for x in self.b.fuer_tv()["empfaenger"]]
        self.assertEqual(namen[:2], [("familie", "Mama und Papa"), ("mail", "Oma")])
        self.assertIn(("telegram", "Ben"), namen)
        self.b.senden(self.entwurf(an={"art": "telegram", "id": OMA}, betreff="", text="Hallo Oma!")["id"])
        self.assertIn("Hallo Oma!", self.gesendet[-1][1]["text"])
        with self.assertRaisesRegex(ValueError, "300"):
            self.b.senden(self.entwurf(an={"art": "telegram", "id": OMA}, text="x" * 301)["id"])
        r = self.b.senden(self.entwurf(an={"art": "familie", "id": "0"}, betreff="Frage", text="Darf ich morgen zu Lena?")["id"])
        self.assertIn("(Frage): Darf ich morgen zu Lena?", self.an_eltern[-1])                 # 9.0.11: Familien-Bot, keine Meldung
        f = self.b.faden(r["faden"], "p1", eltern=True)
        self.assertEqual((f["betreff"], f["nachrichten"][0]["text"]), ("Frage", "Darf ich morgen zu Lena?"))
        self.assertEqual(self.b.offen_fuer_eltern()["antworten"], 1)
        self.b.eltern_gelesen("p1", r["faden"])
        self.assertEqual(self.b.faden(r["faden"])["nachrichten"][0]["standtext"], "Gelesen")

    def test_beschaedigte_datei_kommt_zur_seite(self):
        with open(os.path.join(self.ordner, briefkasten.DATEI), "w") as f:
            json.dump({"entwuerfe": "kaputt"}, f)
        self.assertEqual(self.starte().briefkasten.entwuerfe(), [])
        self.assertTrue(os.path.exists(os.path.join(self.ordner, briefkasten.DATEI + ".kaputt")))


class SichereMails(MitPost):
    def test_html_nur_als_text_und_links_sagen_ihr_ziel(self):
        t = post.html_zu_text('<style>p{}</style><p>Hallo</p><img src="http://zaehl.test/p.gif"><script>alert(1)</script>'
                              '<a href="http://boese.test/x">www.bank.de</a> <a href="https://gut.test/a">gut.test</a>'
                              '<div style="display: none">geheim</div><p>Ende')
        self.assertNotRegex(t, "alert|zaehl|geheim|<")
        self.assertIn("www.bank.de [Link zu boese.test]", t)
        self.assertNotIn("[Link zu gut.test]", t)
        self.assertTrue(t.endswith("Ende"))

    def test_nur_echte_bilder(self):
        self.assertEqual(post.bild_endung(PNG), "png")
        for falsch in (b"", b"<svg onload=alert(1)>", b"GIF89a\xff\xff\xff\xff" + b"0" * 9, PNG[:16] + b"\x00\x01\x00\x00" * 2 + PNG[24:], b"\xff\xd8\xff"):
            self.assertIsNone(post.bild_endung(falsch))
        m = EmailMessage()
        m["From"], m["Subject"] = "oma@beispiel.test", "Bild"
        m.set_content("x")
        m.add_attachment(b"<svg onload=alert(1)>", maintype="image", subtype="png", filename="katze.png")
        n = post.einsortieren(self.ordner, m.as_bytes())
        self.assertEqual((n["anhaenge"], n["nicht_gespeichert"]), ([], ["katze.png"]))

    def test_gefaelschter_absender_wartet_auf_die_eltern(self):
        roh = b"Authentication-Results: mx.beispiel.test; dmarc=fail\r\n" + mail("Oma <oma@beispiel.test>", "Schick Geld", "Klick hier")
        n = post.einsortieren(self.ordner, roh)
        self.assertEqual(n["status"], "unbekannt")
        self.assertEqual([f for f in self.b.fuer_tv()["faeden"] if f["art"] == "mail"], [])
        self.assertIn("gefälscht", self.b.fuer_eltern("p1")["freigaben"][0]["warnung"])
        self.h.post_absender_freigeben(n["id"])
        self.assertEqual(len([f for f in self.b.fuer_tv()["faeden"] if f["art"] == "mail"]), 1)

    def test_riesige_mail_kommt_nur_mit_kopf(self):
        class Gross(FakeImap):
            def uid(self, befehl, *a):
                if befehl == "FETCH" and "HEADER" not in a[1]:
                    raise AssertionError("ganze Mail geholt")
                typ, d = super().uid(befehl, *a)
                return typ, [(b"1 (UID 9 RFC822.SIZE 99000000 BODY[HEADER] {9}", d[0][1].split(b"\n\n")[0] + b"\n\n"), b")"] if befehl == "FETCH" else d
        FakeImap.postfach = {9: mail("oma@beispiel.test", "Urlaub", "viele Bilder")}
        n = post.abrufen(self.ordner, imap=Gross)[0]
        self.assertEqual(n["betreff"], "Urlaub")
        self.assertIn("zu groß", n["text"])

    def test_abruf_waehrend_des_sendens_verliert_nichts(self):
        n = post.verfassen(self.ordner, kontakt=self.oma["id"], text="Hallo")
        test = self

        class Langsam(FakeSmtp):
            def send_message(self, m):
                post.einsortieren(test.ordner, mail("oma@beispiel.test", "Dazwischen", "neu"))
                with test.assertRaisesRegex(ValueError, "schon erledigt"):
                    post.senden(test.ordner, n["id"], smtp_ssl=FakeSmtp)                     # Papa tippt gleichzeitig
                super().send_message(m)
        post.senden(self.ordner, n["id"], smtp_ssl=Langsam)
        self.assertEqual([(x["betreff"], x["status"]) for x in self.mails()], [("Post von Mia", "gesendet"), ("Dazwischen", "neu")])
        self.assertEqual(len(FakeSmtp.gesendet), 1)

    def test_strom_weg_mitten_im_senden_sendet_nicht_von_selbst(self):
        n = post.verfassen(self.ordner, kontakt=self.oma["id"], text="Hallo")
        d = post.lade(self.ordner)
        d["nachrichten"][0]["status"] = "sendet"
        post._schreibe(self.ordner, d)
        self.assertEqual((self.mails()[0]["status"], self.mails()[0]["fehler"]), ("fehler", post.UNTERBROCHEN))
        self.h.post_freigeben(n["id"])
        self.assertEqual(len(FakeSmtp.gesendet), 1)

    def test_fehlertext_ohne_zugangsdaten(self):
        class Boese(FakeSmtp):
            def login(self, u, p):
                raise smtplib.SMTPException("login %s %s kaputt" % (u, p))
        n = post.verfassen(self.ordner, kontakt=self.oma["id"], text="Hallo")
        with self.assertRaises(ValueError) as f:
            post.senden(self.ordner, n["id"], smtp_ssl=Boese)
        self.assertNotRegex(str(f.exception) + json.dumps(self.mails()), "geheim-123|kind@beispiel")


class Einsicht(MitPost):
    def test_vorgabe_streng_und_unter_jugend_nicht_zu_lockern(self):
        self.assertEqual(self.b.regeln("p1"), {"freigabe": "jede", "einsicht": "alles", "waehlbar": False})
        with self.assertRaises(ValueError):
            self.b.regeln_setzen("p1", "neue", "absender")
        self.h.einstellungen["nachrichten"] = {"freigabe": "neue", "einsicht": "absender"}      # von Hand in die Datei geschrieben
        self.assertEqual(self.b.regeln("p1")["freigabe"], "jede")
        self.b.senden(self.entwurf(an={"art": "mail", "id": self.oma["id"]})["id"])
        self.assertEqual((self.mails()[-1]["status"], FakeSmtp.gesendet), ("wartet", []))

    def warte_faeden(self):
        for t in threading.enumerate():
            if t.name == "post-senden":
                t.join(5)

    def test_jugend_kontakte_frei_neue_adressen_nie(self):
        self.stufe("jugend")
        self.b.regeln_setzen("p1", "neue", "absender")
        self.assertIn("Neu bei deiner Post", self.center()[0]["text"])
        self.assertLessEqual(len(self.center()[0]["text"]), eingang.TEXT_MAX)
        self.b.senden(self.entwurf()["id"])
        self.warte_faeden()
        self.assertEqual((self.mails()[-1]["status"], FakeSmtp.gesendet), ("wartet", []))
        self.b.senden(self.entwurf(an={"art": "mail", "id": self.oma["id"]}, betreff="Geheimnis", text="nur für Oma")["id"])
        self.warte_faeden()
        self.assertEqual((self.mails()[-1]["status"], len(FakeSmtp.gesendet)), ("gesendet", 1))
        # Eltern sehen: mit wem, nicht was - auf keinem Weg
        post.einsortieren(self.ordner, mail("oma@beispiel.test", "Geheimnis zwei", "psst nur für Oma", bild=True))
        self.h.post_neu_melden([self.mails()[-1]])
        alles = json.dumps([self.b.fuer_eltern("p1"), self.b.post_eltern(), self.gemeldet, self.an_eltern, [self.b.faden(f["id"], "p1", True) for f in self.b.faeden("p1", True)]])
        self.assertNotRegex(alles, "Geheimnis|nur für Oma")
        self.assertIn("Kommst du morgen", alles, "was auf die Freigabe wartet, müssen Eltern lesen können")
        self.assertIsNone(self.b.bild_eltern(self.mails()[-1]["anhaenge"][0]["datei"]))
        tv = {f["name"]: f["einsicht"] for f in self.b.fuer_tv()["faeden"] if f["art"] == "mail"}
        self.assertEqual(set(tv.values()), {"absender"})

    def test_telegram_nur_mitgelesenes_mit_inhalt(self):
        self.schreibe(OMA, "Überraschung für Mama")
        f = next(f for f in self.b.faeden("p1", True) if f["art"] == "telegram" and f["name"] == "Oma")
        self.assertEqual((f["einsicht"], f["vorschau"], f["nachrichten"][0]["text"]), ("absender", "", ""))
        self.assertIn("Überraschung", self.b.faden("tg:%d" % OMA)["nachrichten"][0]["text"])
        self.assertEqual(self.b.faden("tg:%d" % OMA)["einsicht"], "absender", "das Kind sieht, was die Eltern sehen")


class AnMehrere(MitPost):
    def test_nachricht_und_umfrage_an_mehrere(self):
        tom = self.zweites("klein")
        lang = "Heute Abend kommt Oma.\n" + "Bitte räumt vorher euer Zimmer auf. " * 8
        self.assertEqual(self.b.eltern_schreiben(["p1", tom], lang, "Besuch"), ["Mia", "Tom"])
        for pid in ("p1", tom):
            f = self.b.faeden(pid)[0]
            self.assertEqual((f["art"], f["betreff"], f["ungelesen"]), ("familie", "Besuch", 1))
            self.assertEqual(self.b.faden(f["id"], pid)["nachrichten"][0]["text"], lang.strip())
            self.assertLessEqual(len(self.h.postfaecher.von(pid).eintraege[-1]["text"]), eingang.TEXT_MAX)
        self.b.eltern_umfrage(["p1", tom], "Was essen wir?", ["Pizza", "Nudeln"])
        u = self.b.faeden("p1")[0]
        self.assertEqual((u["art"], u["antworten"], u["offen"]), ("umfrage", ["Pizza", "Nudeln"], True))
        for falsch in ([], ["p1", "p9"], "p1"):
            with self.assertRaises(ValueError):
                self.b.eltern_schreiben(falsch, "x")
        self.assertEqual(len(self.b.fuer_eltern(tom)["faeden"]), 2, "kein halber Versand")
        # klein: nur fertige Sätze, keine E-Mail
        self.stufe("klein")
        self.assertEqual(self.b.fuer_tv()["darf"], {"schreiben": False, "mail": False, "familie": True})
        self.b.familie_antworten(briefkasten.FERTIG[0])
        with self.assertRaises(ValueError):
            self.b.familie_antworten("selbst getippt")
        with self.assertRaises(ValueError):
            self.b.senden(self.entwurf()["id"])


class Zaehler(MitPost):
    def test_nachrichten_und_benachrichtigungen_getrennt(self):
        self.franzi("aus")
        s = lambda: {k: v for k, v in self.h.postfaecher.fuer_status().items() if k != "neu"}  # noqa: E731
        self.assertEqual(s(), {"nachrichten": 0, "benachrichtigungen": 0})
        self.h.familie.nachricht("Trink mal was!", quelle="Franzi")
        self.assertEqual(s(), {"nachrichten": 0, "benachrichtigungen": 1})
        self.h.eltern_nachricht("Essen!")
        self.schreibe(OMA, "Hallo")
        self.schreibe(MAMA, "Komm bitte")
        self.h.post_neu_melden([post.einsortieren(self.ordner, mail("oma@beispiel.test", "Post", "Hallo"))])
        self.h.umfrage_stellen("Pizza?", ["Ja", "Nein"])
        self.assertEqual(s(), {"nachrichten": 5, "benachrichtigungen": 1}, "jede Nachricht zählt genau einmal")
        self.h._warne("Noch 5 Minuten!")
        self.assertEqual(s()["benachrichtigungen"], 1, "Zeitwarnungen standen schon auf dem Bildschirm")
        for f in self.b.faeden():
            self.b.gelesen(f["id"])
        self.assertEqual(s(), {"nachrichten": 0, "benachrichtigungen": 1})
        self.assertEqual({e["gruppe"] for e in self.center()}, {"franzi", "zeit"})
        self.assertEqual(self.center()[-1]["text"], "Trink mal was!")

    def test_karte_bestaetigt_heisst_gelesen(self):
        self.franzi("hintergrund")
        self.schreibe(MAMA, "Komm bitte")
        self.assertEqual(self.b.ungelesen(), 1)
        self.h.familie.meldungen_gesehen([m["nr"] for m in self.h.status()["meldungen"]])
        self.assertEqual(self.b.ungelesen(), 0)

    def test_jede_art_steht_an_genau_einem_ort(self):
        self.assertEqual(set(eingang.ARTEN), eingang.NACHRICHTEN | set(eingang.GRUPPE))
        self.assertFalse(eingang.NACHRICHTEN & set(eingang.GRUPPE))


class ProfilUndUmstieg(MitPost):
    def test_mail_nur_im_ersten_profil_und_entwuerfe_getrennt(self):
        self.entwurf()
        tom = self.zweites()
        self.assertEqual((self.b.entwuerfe(tom), len(self.b.entwuerfe("p1"))), ([], 1))
        self.assertFalse(self.b.fuer_eltern(tom)["mail"]["moeglich"])
        self.assertEqual(self.b.fuer_eltern(tom)["freigaben"], [])
        self.assertTrue({"postfach.json", "postfach"} <= profile.PERSON_DATEIEN)
        self.assertIn("postfach.json", sicherung.PROFIL_DATEIEN)

    def test_zurueck_zu_8x(self):
        """8.x liest post.json weiter: Wartendes ist da, eine neue Adresse sendet es nur nach dem Ja der Eltern."""
        self.b.senden(self.entwurf()["id"])
        with open(os.path.join(self.ordner, post.DATEI), encoding="utf-8") as f:
            n = json.load(f)["nachrichten"][0]
        self.assertTrue({"id", "richtung", "status", "kontakt", "an", "von", "betreff", "text", "zeit", "anhaenge"} <= set(n))
        self.assertIn(n["status"], ("neu", "gelesen", "unbekannt", "wartet", "gesendet", "abgelehnt", "fehler"))

    def test_alte_mails_ohne_kennungen_bilden_unterhaltungen(self):
        d = {"kontakte": [self.oma], "nachrichten": [
            {"id": "m000000000%d" % i, "richtung": r, "status": s, "kontakt": self.oma["id"], "von": "", "an": "oma@beispiel.test", "betreff": b,
             "text": "Text", "zeit": "2026-11-0%dT10:00:00" % (i + 1), "anhaenge": []}
            for i, (r, s, b) in enumerate((("rein", "gelesen", "Ferien"), ("raus", "gesendet", "Re: Ferien"), ("rein", "neu", "AW: Re: ferien"), ("raus", "wartet", "")))]}
        with open(os.path.join(self.ordner, post.DATEI), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.assertEqual([f["anzahl"] for f in self.b.faeden() if f["art"] == "mail"], [1, 3])
        self.assertEqual(self.b.ungelesen(), 1)


class Rechte(unittest.TestCase):
    def test_neue_routen_haben_eine_aktion(self):
        self.assertEqual(rechte.aktion_fuer("POST", "/api/postfach/senden"), "nachrichten_schreiben")
        self.assertEqual(rechte.aktion_fuer("POST", "/api/postfach/antwort"), "familie_antworten")
        self.assertEqual(rechte.aktion_fuer("GET", "/api/mitteilungen"), "eingang_lesen")
        self.assertEqual(rechte.aktion_fuer("POST", "/api/eltern/postfach-regeln"), "eltern_verwalten")


if __name__ == "__main__":
    unittest.main()
