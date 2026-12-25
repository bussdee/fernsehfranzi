"""v9: Prüfung von Videothek (P5) und Nachrichten (P18) - Fälle, die beim Angreifen aufgefallen sind.
Nur Attrappen, nichts geht ins Netz."""
import copy
import os
import sys
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(REPO, "server"), os.path.dirname(os.path.abspath(__file__))]
import test_v9_videothek as vt  # noqa: E402
from fernsehfranzi import daten, post, telegram  # noqa: E402
from test_80304 import FakeImap, FakeSmtp, mail  # noqa: E402
from test_v9_eingang import CHATS, MAMA  # noqa: E402
from test_v9_eingang import Basis as MitHub  # noqa: E402
from test_v9_postfach import MitPost  # noqa: E402

KOPF = b"From: Oma <oma@beispiel.test>\r\nMessage-ID: <k%d@test>\r\nSubject: Gru\xc3\x9f\r\n"
GRUPPE = -1001234


class Diamanten(vt.Basis):
    def test_karte_voll_haelt_keine_diamanten_zurueck(self):
        """Reservieren klappt noch, danach geht kein Schreiben mehr: Der nächste Takt gibt die Diamanten wieder frei."""
        echt, zahl = daten.schreibe_json, []

        def voll(pfad, *a, **k):
            zahl.append(pfad)
            if len(zahl) > 1:
                raise OSError("kein Platz")
            return echt(pfad, *a, **k)
        with mock.patch.object(daten, "schreibe_json", voll), self.assertRaisesRegex(ValueError, "nichts speichern"):
            self.v.leihen(vt.A)
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, self.hub.diamanten.reserviert, self.v.d["leihen"]), (100, [], []))


class ImapMitLaunen(FakeImap):
    """Gibt einzelne Mails nicht heraus (NO) oder bricht bei ihnen ab."""
    nein, weg = set(), set()

    def uid(self, befehl, *args):
        if befehl == "FETCH" and int(args[0]) in self.weg:
            raise OSError("Leitung weg")
        if befehl == "FETCH" and int(args[0]) in self.nein:
            return "NO", [b"gerade nicht"]
        return super().uid(befehl, *args)


class MailsKommenAn(MitPost):
    def setUp(self):
        super().setUp()
        ImapMitLaunen.nein, ImapMitLaunen.weg = set(), set()

    def holen(self):
        return post.abrufen(self.ordner, imap=ImapMitLaunen)

    def test_kaputte_mail_verschwindet_nicht(self):
        tief = b"".join(b"Content-Type: multipart/mixed; boundary=b%d\r\n\r\n--b%d\r\n" % (i, i) for i in range(1500))
        koerper = {"halbes Zeichen": b"Content-Type: text/plain; charset=utf-7\r\n\r\nHallo +2AA-",
                   "Datum": b"Date: Fri, 31 Dec 9999 23:59:59 -1200\r\n\r\nHallo", "tief verschachtelt": tief + b"\r\nHallo"}
        for nr, (name, rest) in enumerate(koerper.items(), 1):
            with self.subTest(name), self.assertNoLogs("fernsehfranzi.post", "ERROR") if nr < 3 else mock.MagicMock():
                FakeImap.postfach = {nr: KOPF % nr + rest}
                neu = self.holen()
                self.assertEqual([(n["status"], n["kontakt"], n["betreff"]) for n in neu], [("neu", self.oma["id"], "Gruß")])
                self.assertIn("Hallo" if nr < 3 else "ließ sich nicht lesen", neu[0]["text"])
        self.assertEqual(len(self.mails()), 3)

    def test_server_gibt_mail_gerade_nicht_heraus(self):
        FakeImap.postfach = {1: mail("oma@beispiel.test", "Eins", "Hallo"), 2: mail("oma@beispiel.test", "Zwei", "Hallo")}
        ImapMitLaunen.nein = {1}
        with self.assertRaisesRegex(ValueError, "gerade nicht"):
            self.holen()
        ImapMitLaunen.nein = set()
        self.assertEqual([n["betreff"] for n in self.holen()], ["Eins", "Zwei"])

    def test_nie_herausgegebene_mail_haelt_andere_nicht_ewig_auf(self):
        FakeImap.postfach = {1: b"x", 2: mail("oma@beispiel.test", "Zwei", "Hallo")}
        ImapMitLaunen.nein = {1}
        for _ in range(post.VERSUCHE_MAX - 1):
            with self.assertRaises(ValueError):
                self.holen()
        self.assertEqual([(n["betreff"], n["status"]) for n in self.holen()], [("Unlesbare Mail", "unbekannt"), ("Zwei", "neu")])

    def test_abbruch_mittendrin_meldet_was_schon_da_ist(self):
        FakeImap.postfach = {1: mail("oma@beispiel.test", "Eins", "Hallo"), 2: mail("oma@beispiel.test", "Zwei", "Hallo")}
        ImapMitLaunen.weg = {2}
        self.assertEqual([n["betreff"] for n in self.holen()], ["Eins"])
        ImapMitLaunen.weg = set()
        self.assertEqual([n["betreff"] for n in self.holen()], ["Zwei"])

    def test_stromausfall_nach_dem_speichern_bringt_keine_zweite(self):
        """Ohne Message-ID erkennt man eine Mail nur an ihrer Nummer im Postfach."""
        FakeImap.postfach = {1: b"From: oma@beispiel.test\r\nSubject: Ohne\r\n\r\nHallo"}
        with mock.patch.object(post, "_stand_merken", side_effect=OSError("Strom weg")):
            try:
                self.holen()
            except ValueError:
                pass
        self.holen()
        self.assertEqual(len(self.mails()), 1)

    def test_flut_verdraengt_keine_ungelesene_mail(self):
        d = post.lade(self.ordner)
        d["nachrichten"] = [{"id": "m%010x" % i, "richtung": "rein", "status": "unbekannt" if i else "neu", "kontakt": "" if i else self.oma["id"],
                             "von": "x@beispiel.test", "betreff": "", "text": "", "zeit": "2026-12-01T10:00:00", "anhaenge": []}
                            for i in range(post.NACHRICHTEN_MAX)]
        post._schreibe(self.ordner, d)
        post.einsortieren(self.ordner, mail("fremd@beispiel.test", "Werbung", "x"))
        ids = [n["id"] for n in self.mails()]
        self.assertEqual((len(ids), "m%010x" % 0 in ids, "m%010x" % 1 in ids), (post.NACHRICHTEN_MAX, True, False))

    def test_hunderttausend_teile_bremsen_nicht(self):
        FakeImap.postfach = {1: KOPF % 1 + b"Content-Type: multipart/mixed; boundary=z\r\n\r\n" + b"--z\r\nContent-Type: image/png\r\n\r\nx\r\n" * 60000}
        ab = time.process_time()
        neu = self.holen()
        self.assertLess(time.process_time() - ab, 2)
        self.assertEqual((neu[0]["status"], neu[0]["betreff"]), ("neu", "Gruß"))
        self.assertIn("ließ sich nicht lesen", neu[0]["text"])

    def test_verschachteltes_html_bremst_nicht(self):
        ab = time.process_time()
        self.assertEqual(post.html_zu_text("<div hidden>" + "<b>" * 40000 + "</i>" * 40000 + "</div>Hallo"), "Hallo")
        self.assertLess(time.process_time() - ab, 4)


class Freigabe(MitPost):
    def test_eltern_sehen_den_ganzen_text(self):
        """Was am Ende steht, gehört zur Entscheidung: Per Telegram gibt man die Mail mit einem Druck frei."""
        self.b.senden(self.entwurf(an={"art": "mail", "id": self.oma["id"]}, text="a" * 1400 + " ENDE")["id"])
        self.assertIn("ENDE", self.gemeldet[-1][1])

    def test_nach_fehler_geaenderter_entwurf_geht_nicht_verloren(self):
        e = self.entwurf()
        with mock.patch.object(self.b, "entwurf_loeschen", side_effect=ValueError("Karte voll")), self.assertRaises(ValueError):
            self.b.senden(e["id"])
        with mock.patch.object(self.b, "entwurf_loeschen", side_effect=ValueError("Karte voll")), self.assertRaises(ValueError):
            self.b.senden(e["id"])
        self.assertEqual(len(self.mails()), 1)                        # unverändert: keine zweite
        self.b.entwurf_speichern(dict(e, text="Doch erst übermorgen!"))
        self.b.senden(e["id"])
        self.assertEqual([(n["text"], n["status"]) for n in self.mails()], [("Kommst du morgen?", "wartet"), ("Doch erst übermorgen!", "wartet")])
        self.assertEqual(FakeSmtp.gesendet, [])


class NurEltern(MitHub):
    def test_gruppe_ist_nie_eltern(self):
        gruppe = {"id": GRUPPE, "name": "Familie", "symbol": "👪", "eltern": True}
        with self.assertRaisesRegex(ValueError, "Gruppe kann nicht"):
            self.h.einstellungen_aendern({"telegram": {"aktiv": True, "token": "1:a", "chats": CHATS + [gruppe]}})
        # auch ein alter Eintrag (vor 4.3 ohne das Feld, oder schon gespeichert) gibt keine Rechte
        for alt in (gruppe, {"id": GRUPPE, "name": "Familie"}):
            self.h.einstellungen["telegram"]["chats"] = CHATS + [alt]
            self.gesendet.clear()
            with mock.patch.object(self.h.telegram, "befehl") as befehl:
                for empfang in (self.h.telegram.empfangen, self.h.telegram.empfangen_eltern):
                    empfang({"chat": {"id": GRUPPE, "type": "supergroup"}, "from": {"id": 999}, "text": "/status"})
            befehl.assert_not_called()
            self.assertEqual(self.gesendet, [])
            self.h.telegram.melde_eltern("post", "Geheim")
            for _ in range(100):
                if any(m == "sendMessage" for m, _ in self.gesendet):
                    break
                time.sleep(0.02)
            time.sleep(0.1)
            self.assertEqual({d["chat_id"] for m, d in self.gesendet if m == "sendMessage"}, {MAMA})

    def test_fremde_kommen_an_nichts(self):
        self.h.einstellungen["telegram"]["eltern_token"] = "2:b"
        zustand = self.h.status()["meldungen"]
        befehle = ["/" + b for b, _ in telegram.MENUE] + ["/start", "/zeit 30", "/status@Bot"]
        with mock.patch.object(self.h.telegram, "befehl") as befehl, mock.patch.object(self.h.telegram, "knopf_ausfuehren") as knopf:
            for chat in ({"id": 999, "type": "private"}, {"id": GRUPPE, "type": "group"}, {"id": 222, "type": "private"}):       # 222: Oma, keine Eltern
                for text in befehle:
                    for empfang in (self.h.telegram.empfangen, self.h.telegram.empfangen_eltern):
                        # „from“ und Weiterleitung nennen einen Elternteil, der Chat ist trotzdem fremd
                        empfang({"chat": chat, "from": {"id": 999}, "forward_from": {"id": MAMA}, "text": text})
            for wer in (999, 222, None):
                self.h.telegram.knopf({"id": "q", "from": {"id": wer}, "data": "j:plus", "message": {"chat": {"id": MAMA}}})
        befehl.assert_not_called()
        knopf.assert_not_called()
        self.assertEqual(self.h.status()["meldungen"], zustand)
        self.assertEqual({d["text"] for m, d in self.gesendet if m in ("sendMessage", "answerCallbackQuery")}, {"Dieser Bot ist nur für die Eltern.", "Nicht erlaubt."})

    def test_eine_seltsame_nachricht_macht_den_bot_nicht_taub(self):
        for schleife in ("_schleife", "_schleife_eltern"):
            with self.subTest(schleife):
                halt, tg, gesehen = threading.Event(), self.h.telegram, []

                def empfangen(n):
                    gesehen.append(n)
                    if len(gesehen) == 1:
                        raise TypeError("seltsam")
                    halt.set()
                with mock.patch.object(tg, "_aufruf", lambda m, d=None, **k: [{"update_id": 1, "message": {"a": 1}}, {"update_id": 2, "message": {"b": 2}}]), \
                        mock.patch.object(tg, "menue_setzen"), mock.patch.object(tg, "empfangen", empfangen), mock.patch.object(tg, "empfangen_eltern", empfangen):
                    getattr(tg, schleife)(halt)
                self.assertEqual(gesehen, [{"a": 1}, {"b": 2}])


class ErsterTag(vt.Basis):
    def test_umstieg_behaelt_alles_und_ein_schalter_oeffnet_wieder(self):
        self.hub.medienarchiv.stelle_merken("archiv-video", "Kino", vt.A, 600, 5400)
        vorher = copy.deepcopy(self.hub.einstellungen["archiv"])
        with self.assertRaises(ValueError):
            self.v.starten(vt.A)
        self.neustart()
        self.assertEqual(self.hub.einstellungen["archiv"], vorher)
        self.v.einstellen({"archiv": True})
        self.hub.aktuell = "archiv-video"
        self.assertEqual(self.v.starten(vt.A, trotzdem=True)["ab"], 600)

    def test_sommerzeit_schenkt_keinen_zweiten_film(self):
        """Nacht der Umstellung (29.03.2026): Der Videotag bleibt einer."""
        self.uhr.jetzt = datetime(2026, 3, 28, 15, 0)
        self.v.leihen(vt.A)
        self.v.leihen(vt.B)
        self.hub.aktuell = "archiv-video"
        self.assertTrue(self.v.starten(vt.A, trotzdem=True)["ok"])
        self.v.beenden(vt.A)
        self.uhr.jetzt = datetime(2026, 3, 28, 18, 0)
        with self.assertRaisesRegex(ValueError, "wartet auf morgen"):
            self.v.starten(vt.B, trotzdem=True)
        self.uhr.jetzt = datetime(2026, 3, 29, 15, 0)
        self.assertTrue(self.v.starten(vt.B, trotzdem=True)["ok"])


if __name__ == "__main__":
    unittest.main()
