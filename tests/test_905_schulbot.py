"""9.0.5: Klassenkiste in Telegram - abrufen, beantworten, bestätigen, krankmelden, buchen. Falscher Server auf localhost mit den
Feldnamen der echten Schnittstelle (erweitert ``test_902_klassenkiste.Kiste``), Telegram wird aufgezeichnet, nie ins Netz."""
import json
import logging
import os
import io
import re
import sys
import time
import unittest
from urllib.parse import urlsplit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import klassenkiste, schulbot, schulpost, telegram  # noqa: E402
from test_902_klassenkiste import ANDERE, BRUDER, KIND, KLASSE, Fall, Kiste, aufgabe, brief, gespraech  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402

PAPA, MAMA, LENA = 111, 222, 333
ELTERN_TOKEN = "987654:ELTERNbotTESTtoken_nur_fuer_tests"
LANG = "c" * 32                                       # so lang sind die Kennungen dort wirklich


class Kiste5(Kiste):
    def alles(self):
        z, weg = self.server.z, urlsplit(self.path).path
        sitzung = z["sitzung"] and self.headers.get("Cookie") == "KKSESS=%s" % z["sitzung"]
        if not sitzung or weg in z["stoerung"] or not self.eigene(z, weg):
            return super().alles()

    def eigene(self, z, weg):
        """True: beantwortet. Sonst macht die Grundausstattung weiter (sie liest dann den Inhalt)."""
        m = re.fullmatch(r"/api/(dm|comments|absences|files|homework/attachments|messages|polls|briefe|groups|super-groups|parent/conference|parent/conferences|"
                         r"parent/conference-slots|sprechtage|sprechtag-termine)(?:/(.*))?", weg)
        if not m or weg in ("/api/messages", "/api/briefe"):
            return False
        art, rest, neu = m.group(1), (m.group(2) or "").split("/"), self.command == "POST"
        roh = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        d = json.loads(roh) if roh else {}
        z["anfragen"].append((self.command, self.path, ""))
        if neu:
            z["gesendet"].append((weg, d))
        if neu and weg in z["verschluckt"]:                       # angenommen, aber die Antwort kommt nie an
            if z["verschluckt"].pop(weg):
                self.tun(z, art, rest, d)
            self.close_connection = True
            self.connection.shutdown(2)
            return True
        self.antwort(*self.tun(z, art, rest, d)) if art not in ("files", "homework/attachments") and rest[-1] != "anhang" else self.datei(z["dateien"].get(weg))
        return True

    def datei(self, inhalt):
        if not inhalt:
            return self.antwort({"error": "Datei nicht gefunden."}, 404)
        self.send_response(200)
        self.send_header("Content-Type", inhalt[1])
        self.send_header("Content-Length", str(len(inhalt[0])))
        self.end_headers()
        self.wfile.write(inhalt[0])

    def tun(self, z, art, rest, d):
        ok, weg = ({"ok": True}, 200), self.command
        if art == "dm":
            if rest == ["contacts"]:
                return (z["kontakte"],)
            if rest[-1] == "read":
                for g in z["dm"]:
                    for n in g["messages"]:
                        n["read_at"] = n["read_at"] or ("jetzt" if n["id"] == rest[0] else None)
                return ok
            if weg == "GET":
                return (z["dm"],)
            if d["to_id"] not in [k["id"] for k in z["kontakte"]]:
                return {"error": "Diese Lehrkraft nimmt gerade keine Direktnachrichten an."}, 403
            g = next((g for g in z["dm"] if g["partner_id"] == d["to_id"]), None)
            if not g:
                g = {"partner_id": d["to_id"], "partner_name": "Neu", "partner_role": "teacher", "unread_count": 0, "messages": []}
                z["dm"].append(g)
            g["messages"].insert(0, dm("ff%02d" % len(g["messages"]), d["body"], mein=True))
            return {"id": "ff"}, 201
        if art == "comments":
            if weg == "POST":
                z["kommentare"].append({"id": "c2", "body": d["body"], "author_name": "Mama von Mia", "created_at": "2026-11-18 12:00:00", "is_deleted": False})
                return {"id": "c2"}, 201
            return (z["kommentare"],)
        if art == "messages":
            p = next(p for p in z["klassenpost"] if p["id"] == rest[0])
            if rest[1] == "read":
                p["is_read"] = True
            else:
                p["reactions"] = {"counts": {}, "my_emoji": d["emoji"] or None}
            return ok
        if art == "polls":
            p = next(p["poll"] for p in z["klassenpost"] if p.get("poll"))
            if d["namen_gesehen"] is not p["namen_sichtbar"]:
                return {"error": "Die Umfrage wurde geändert."}, 409
            p["my_vote"] = d["option_id"]
            return ok
        if art == "briefe":
            b = next(b for b in z["briefe"] if b["id"] == rest[0])
            for a in d["kinder"]:
                k = next(k for k in b["kinder"] if k["student_id"] == a["student_id"])
                if b["frage"] and a.get("antwort") not in b["antworten"]:
                    return {"error": "Bitte eine Antwort wählen."}, 400
                k.update(beantwortet=True, antwort=a.get("antwort"))
            b["offen"] = int(not all(k["beantwortet"] for k in b["kinder"]))
            return ok
        if art in ("groups", "super-groups"):
            g = z["gruppen"][rest[0]]
            if weg == "POST":
                g["messages"].append({"id": "n9", "body": d["body"], "created_at": "2026-11-18 12:00:00", "author_name": "Mama von Mia", "is_deleted": False, "attachments": []})
                return {"id": "n9"}, 201
            return (g,)
        if art == "absences":
            if weg == "POST":
                z["krank"].append(dict(d, id="ac%02d" % len(z["krank"]), student_name="Mia", confirmed_at=None))
                return {"id": "ac"}, 201
            if weg == "DELETE":
                z["krank"] = [a for a in z["krank"] if a["id"] != rest[0]]
                return ok
            return (z["krank"],)
        if art == "parent/conferences":
            return (z["klassentag"],)
        if art == "parent/conference-slots":
            for t in z["klassentag"]:
                for s in t["slots"]:
                    if s["id"] == rest[0]:
                        if rest[1] == "book" and not s["free"]:
                            return {"error": "Diese Zeit wurde gerade vergeben."}, 409
                        s["free"], s["mine"] = rest[1] != "book", rest[1] == "book"
                        t["my_booking"] = {"slot_id": s["id"], "start": s["start"], "end": s["end"]} if s["mine"] else None
            return ok
        if art == "sprechtage":
            return ({"sprechtage": z["schultag"]},)
        if art == "sprechtag-termine":
            for t in z["schultag"]:
                for lk in t["lehrkraefte"]:
                    for s in lk["termine"]:
                        if s["id"] == rest[0]:
                            s["mein"] = rest[1] == "buchen"
                            s["frei"] = not s["mein"]
                            lk["meiner"] = {"id": s["id"], "start": s["start"], "end": s["end"]} if s["mein"] else None
            return ok
        return {"error": "Nicht gefunden"}, 404

    do_GET = do_POST = do_DELETE = do_PUT = alles


def dm(kennung, text, mein=False, gelesen=None):
    return {"id": kennung, "from_id": "e1" if mein else "abc1", "from_name": "Mama von Mia" if mein else "Frau Beispiel", "subject": "", "body": text,
            "read_at": gelesen, "edited_at": None, "created_at": "2026-11-18 09:00:00", "is_mine": mein}


def fuelle(z):
    """Alles, was die neuen Wege brauchen."""
    z["klassenpost"][0].update(id=LANG, attachments=[{"id": "f11e", "name": "Plan.pdf", "mime_type": "application/pdf", "size": 9}], comment_count=1, comments_enabled=True,
                               reactions={"counts": {}, "my_emoji": None}, reactions_enabled=True, poll={
        "id": "b011", "question": "Kommt ihr zum Fest?", "my_vote": None, "total_votes": 3, "namen_sichtbar": True,
        "options": [{"id": "0a", "label": "Ja, gern", "votes": 2, "percent": 67}, {"id": "0b", "label": "Nein", "votes": 1, "percent": 33}]})
    z["klassenpost"] = z["klassenpost"][:1]
    z["aufgaben"][0]["attachments"] = [{"id": "f22e", "original_name": "Blatt.jpg", "mime_type": "image/jpeg", "size_bytes": 5}]
    b = z["briefe"][0]
    b.update(id="d" * 32, frage="Darf euer Kind mit?", antworten=["Ja", "Nein"], anhang={"name": "Brief.pdf", "mime": "application/pdf", "groesse": 4},
             kinder=[{"student_id": KIND, "kind": "Mia", "klasse": "3b", "beantwortet": False, "antwort": None}])
    z.update(gesendet=[], verschluckt={}, krank=[], kommentare=[{"id": "c1", "body": "Danke!", "author_name": "Papa von Tim", "created_at": "2026-11-17 11:00:00", "is_deleted": False}],
             kontakte=[{"id": "ab9", "name": "Zoe Elternteil", "role": "parent"}, {"id": "abc1", "name": "Frau Beispiel", "role": "teacher"}],
             dm=[{"partner_id": "abc1", "partner_name": "Frau Beispiel", "partner_role": "teacher", "unread_count": 1,
                  "messages": [dm("a2", "Koennen wir morgen kurz telefonieren?"), dm("a1", "Guten Tag, 5 < 7 & *wichtig*", mein=True, gelesen="x")]}],
             gruppen={"ff1": {"id": "ff1", "name": "Elterngruppe 3b", "members_can_write": 1, "my_role": "member", "members": [{"id": "m1"}, {"id": "m2"}, {"id": "m3"}],
                              "messages": [{"id": "n1", "body": "Hallo alle", "created_at": "2026-11-18 08:00:00", "author_name": "Papa von Tim", "is_deleted": False, "attachments": []}]}},
             dateien={"/api/files/f11e": (b"%PDF-plan", "application/pdf"), "/api/homework/attachments/f22e": (b"\xff\xd8bild", "image/jpeg"),
                      "/api/briefe/%s/anhang" % ("d" * 32): (b"%PDF", "application/pdf")},
             klassentag=[{"id": "5a1", "title": "Sprechtag 3b", "class_name": "3b", "teacher_name": "Frau Beispiel", "date": "2026-11-25", "location": "Raum 12", "notes": "Bitte pünktlich",
                          "children": [{"id": KIND, "name": "Mia"}], "my_booking": None,
                          "slots": [{"id": "e1" * 16, "start": "15:00:00", "end": "15:10:00", "free": True, "mine": False}, {"id": "51b", "start": "15:10:00", "end": "15:20:00", "free": False, "mine": False}]}],
             schultag=[{"id": "5b1", "title": "Großer Sprechtag", "date": "2026-12-02", "notes": None, "schule": "GS", "lehrkraefte": [
                 {"teacher_id": "9a", "name": "Herr Muster", "raum": "Aula", "kinder": [{"id": KIND, "name": "Mia"}, {"id": BRUDER, "name": "Ben"}], "meiner": None,
                  "termine": [{"id": "52a", "start": "16:00:00", "end": "16:10:00", "frei": True, "mein": False, "offen": True}]}]}])


class Bot(Fall):
    eltern_token = ELTERN_TOKEN

    def setUp(self):
        super().setUp()
        self.srv.RequestHandlerClass = Kiste5
        fuelle(self.z)
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.t = self.hub.telegram
        del self.t.melde_eltern                                    # hier zählt der echte Weg
        self.aufrufe, self.dateien = [], []

        def aufruf(methode, daten, timeout=40):
            if methode == "getUpdates":
                time.sleep(0.05)
                return []
            self.aufrufe.append((methode, daten, "eltern" if getattr(self.t._kanal, "eltern", False) else "familie"))
            return {"message_id": 1000 + len(self.aufrufe)} if methode == "sendMessage" else True
        self.t._aufruf = aufruf
        self.t._hochladen = lambda methode, feld, chat, roh, name, typ, text="": self.dateien.append((methode, chat, roh, name))
        self.hub.einstellungen_aendern({"name": "Mia", "telegram": {"aktiv": True, "token": TOKEN, "eltern_token": self.eltern_token, "chats": [
            {"id": PAPA, "name": "Papa", "eltern": True}, {"id": MAMA, "name": "Mama", "eltern": True}, {"id": LENA, "name": "Lena", "eltern": False}]}})
        self.addCleanup(lambda: self.hub.einstellungen_aendern({"telegram": {"aktiv": False, "token": TOKEN}}))
        self.t._halt.set()
        self.t.schulbot.sofort = True
        self.t._kanal.eltern = bool(self.eltern_token)
        self.verbinden()
        time.sleep(0.15)
        self.leeren()

    def leeren(self):
        self.aufrufe.clear()
        self.dateien.clear()
        self.z["gesendet"].clear()

    # was die Eltern tun
    def schreibt(self, text, chat=PAPA, auf=None):
        n = {"chat": {"id": chat, "type": "private"}, "message_id": 5, "text": text}
        if auf:
            n["reply_to_message"] = {"message_id": auf[0], "text": auf[1], "from": {"is_bot": True}}
        (self.t.empfangen_eltern if self.eltern_token else self.t.empfangen)(n)

    def tippt(self, daten, chat=PAPA, in_chat=None, mid=77):
        self.assertLessEqual(len(daten.encode()), 64, "Telegram nimmt höchstens 64 Zeichen je Knopf")
        self.t.knopf({"id": "q", "from": {"id": chat}, "data": daten, "message": {"message_id": mid, "chat": {"id": in_chat or chat}}})

    # was sie sehen
    def seite(self):
        return next(d for m, d, _ in reversed(self.aufrufe) if m in ("sendMessage", "editMessageText"))

    def text(self):
        return self.seite()["text"]

    def knoepfe(self):
        return {k["text"]: k["callback_data"] for z in self.seite().get("reply_markup", {}).get("inline_keyboard", []) for k in z}

    def druecke(self, anfang, chat=PAPA):
        k = self.knoepfe()
        treffer = [t for t in k if anfang in t]
        self.assertTrue(treffer, "%s fehlt in %s" % (anfang, list(k)))
        self.tippt(k[treffer[0]], chat)

    def frage(self):
        """(Nummer, Text) der letzten Bitte um Text."""
        nr = max(i for i, (m, d, _) in enumerate(self.aufrufe) if m == "sendMessage" and d.get("reply_markup", {}).get("force_reply"))
        return 1001 + nr, self.aufrufe[nr][1]["text"]

    def gesendet(self, weg):
        return [d for w, d in self.z["gesendet"] if w == weg]


class Abrufen(Bot):
    def test_uebersicht(self):
        self.schreibt("/schule")
        t = self.text()
        for erwartet in ("Mia", "Ben", "2 Hausaufgaben offen, davon 1 überfällig", "Mathe: Seite 12", "Ein Elternbrief wartet", "Eine ungelesene Nachricht", "Eine neue Mitteilung"):
            self.assertIn(erwartet, t)
        self.assertNotIn("telefonieren", t, "Inhalte erst auf Tippen")
        self.assertEqual({m for m, p, _ in self.z["anfragen"] if "/auth/" not in p}, {"GET"})

    def test_ein_teil_klemmt(self):
        self.z["stoerung"]["/api/briefe"] = 500
        self.schreibt("/schule")
        self.assertIn("Gerade nicht abrufbar: Elternbriefe", self.text())
        self.assertIn("Hausaufgaben offen", self.text())

    def test_alle_befehle_und_knoepfe_oeffnen_etwas(self):
        """Von jeder Seite aus jeden Knopf tippen, der nichts verschickt."""
        gesehen, offen = set(), []
        for name, _ in schulbot.BEFEHLE:
            self.schreibt("/" + name)
            self.assertNotIn("⚠️", self.text(), name)
            offen += self.knoepfe().values()
        while offen:
            k = offen.pop()
            if k in gesehen or k.startswith(("s:x", "s:p:")) or k == "s:hj:dd01":        # Bens Aufgabe kennt der falsche Server nur zum Lesen
                continue
            gesehen.add(k)
            self.tippt(k)
            self.assertNotIn("⚠️", self.text(), k)
            offen += self.knoepfe().values()
        self.assertGreater(len(gesehen), 25)
        self.assertFalse(self.gesendet("/api/dm") + self.gesendet("/api/absences") + self.gesendet("/api/comments"))

    def test_plan_termine_lang(self):
        self.schreibt("/plan morgen")
        self.assertIn("Fach4", self.text())
        self.assertIn("Bruderfach4", self.text())
        self.assertNotIn("Fach3", self.text())
        self.druecke("Fr ▶")
        self.assertIn("Fach5", self.text())
        self.assertEqual(self.seite()["message_id"], 77, "die Knöpfe blättern in derselben Nachricht")
        self.schreibt("/plan neulich")
        self.assertIn("verstehe ich nicht", self.text())
        self.schreibt("/schultermine")
        self.assertIn("Wandertag", self.text())

    def test_unterrichtsausfall(self):
        self.z["ausfall"] = [{"date": "2026-11-19", "title": "Konferenz"}]
        self.schreibt("/stundenplan 19.11.")
        self.assertIn("Konferenz", self.text())

    def test_lange_texte_und_sonderzeichen(self):
        self.z["dm"][0]["messages"][0]["body"] = "Anfang <b>& " + "Wort 😀 " * 900 + "ENDE"
        self.tippt("s:na:dm:abc1")
        texte = [d["text"] for m, d, _ in self.aufrufe if m in ("sendMessage", "editMessageText")]
        self.assertGreater(len(texte), 1)
        self.assertTrue(all(schulbot._laenge(t) <= 4096 for t in texte))
        self.assertIn("ENDE", texte[-1])
        self.assertIn("&amp;", texte[0])
        self.assertEqual([("reply_markup" in d) for m, d, _ in self.aufrufe if m in ("sendMessage", "editMessageText")], [False] * (len(texte) - 1) + [True])

    def test_formatierung(self):
        self.assertEqual(schulbot.schoen("*Wichtig*: a<b & 2*3*4 _kursiv_ snake_case_x https://a.de/_x_/"),
                         "<b>Wichtig</b>: a&lt;b &amp; 2*3*4 <i>kursiv</i> snake_case_x https://a.de/_x_/")
        self.assertEqual("".join(schulbot.stuecke("abc " * 3000)).replace(" ", ""), "abc" * 3000)

    def test_telegram_mag_das_html_nicht(self):
        import urllib.error
        echt = self.t._aufruf

        def zickig(methode, daten, timeout=40):
            if daten.get("parse_mode"):
                raise urllib.error.HTTPError("x", 400, "Bad", {}, io.BytesIO(b'{"description":"can\'t parse entities"}'))
            return echt(methode, daten, timeout)
        self.t._aufruf = zickig
        self.schreibt("/hausaufgaben")
        self.assertIn("Mathe: Seite 12", self.text())
        self.assertNotIn("<b>", self.text())


class Hausaufgaben(Bot):
    def test_bestaetigen_und_zurueck(self):
        self.schreibt("/hausaufgaben")
        self.assertIn("Bruder malt", self.text())
        self.druecke("Mathe: Seite 12")
        self.druecke("Bestätigen")
        self.assertIn("Bestätigt von Mama von Mia", self.text())
        self.assertEqual(self.z["aufgaben"][0]["completed_by_user_id"], "e1")
        self.druecke("Zurücknehmen")
        self.assertIsNone(self.z["aufgaben"][0]["completed_at"])

    def test_haken_des_kindes(self):
        self.schreibt("/ha")
        self.druecke("Bestätigen: Sachkunde: Plakat")
        self.assertEqual(self.z["aufgaben"][2]["completed_by_user_id"], "e1")

    def test_notiz(self):
        self.tippt("s:hn:ab01")
        self.schreibt("Mit Hilfe geschafft", auf=self.frage())
        self.assertEqual(self.z["aufgaben"][0]["note"], "Mit Hilfe geschafft")
        self.assertIn("Notiz: Mit Hilfe geschafft", self.text())

    def test_anhang(self):
        self.tippt("s:ha:ab01")
        self.druecke("📎")
        self.assertEqual(self.dateien, [("sendPhoto", PAPA, b"\xff\xd8bild", "Blatt.jpg")])


class Gespraeche(Bot):
    def test_lesen_und_antworten(self):
        self.schreibt("/schulpost")
        self.assertNotIn("telefonieren", self.text())
        self.druecke("Frau Beispiel")
        self.assertIn("telefonieren", self.text())
        self.assertIn("5 &lt; 7 &amp; <b>wichtig</b>", self.text())
        self.assertEqual(self.gesendet("/api/dm/a2/read"), [{}], "wer es öffnet, hat es gelesen")
        self.druecke("Antworten")
        self.schreibt("Ja, ab 17 Uhr", auf=self.frage())
        self.assertIn("So geht es raus", self.text())
        self.assertIn("Mama von Mia", self.text(), "gesendet wird als dieses Konto")
        self.assertEqual(self.gesendet("/api/dm"), [], "erst nach dem Tippen")
        senden = self.knoepfe()["✅ Senden"]
        self.tippt(senden)
        self.assertIn("Gesendet", self.text())
        self.tippt(senden)
        self.assertIn("gibt es nicht mehr", self.text())
        self.assertEqual(self.gesendet("/api/dm"), [{"to_id": "abc1", "subject": "", "body": "Ja, ab 17 Uhr"}], "zweimal getippt, einmal gesendet")
        time.sleep(0.1)
        an_mama = [d["text"] for m, d, _ in self.aufrufe if d.get("chat_id") == MAMA]
        self.assertTrue(an_mama and "an Frau Beispiel geschrieben" in an_mama[0] and "17 Uhr" not in an_mama[0])

    def test_verwerfen_und_fremder_entwurf(self):
        self.tippt("s:nw:dm:abc1")
        self.schreibt("Entwurf", auf=self.frage())
        k = self.knoepfe()
        self.tippt(k["✅ Senden"], MAMA)
        self.assertIn("gibt es nicht mehr", self.text())
        self.tippt(k["✖ Verwerfen"])
        self.tippt(k["✅ Senden"])
        self.assertEqual(self.gesendet("/api/dm"), [])

    def test_gruppe_warnt_und_schreibt(self):
        self.tippt("s:na:group:ff1")
        self.assertIn("Hallo alle", self.text())
        self.druecke("Antworten")
        self.schreibt("Wir bringen Kuchen", auf=self.frage())
        self.assertIn("3 Leute lesen mit", self.text())
        self.druecke("Senden")
        self.assertEqual(self.gesendet("/api/groups/ff1/messages"), [{"body": "Wir bringen Kuchen"}])
        self.z["gruppen"]["ff1"]["members_can_write"] = 0
        self.tippt("s:nw:group:ff1")
        self.assertIn("nur mitlesen", self.text())

    def test_neue_nachricht(self):
        self.schreibt("/schreiben")
        self.assertEqual(list(self.knoepfe())[0], "👩‍🏫 Frau Beispiel", "Lehrkräfte zuerst")
        self.druecke("Zoe")
        self.schreibt("Hallo Zoe", auf=self.frage())
        self.druecke("Senden")
        self.assertEqual(self.gesendet("/api/dm")[0]["to_id"], "ab9")

    def test_antwort_der_schule_bleibt_aus(self):
        for angekommen, erwartet in ((True, "Gesendet"), (False, "unklar")):
            self.leeren()
            self.z["verschluckt"]["/api/dm"] = angekommen
            self.tippt("s:nw:dm:abc1")
            self.schreibt("Text %s" % angekommen, auf=self.frage())
            self.druecke("Senden")
            self.assertIn(erwartet, self.text())
            self.assertEqual(len(self.gesendet("/api/dm")), 1, "nie von selbst noch einmal")

    def test_abgelehnt_nennt_den_grund_und_behaelt_den_text(self):
        self.tippt("s:nw:dm:abc1")
        self.schreibt("Langer Text", auf=self.frage())
        self.z["kontakte"] = []
        self.druecke("Senden")
        for t in ("Nicht verschickt", "keine Direktnachrichten", "Langer Text"):
            self.assertIn(t, self.text())

    def test_alte_frage_nach_neustart(self):
        self.tippt("s:nw:dm:abc1")
        f = self.frage()
        self.t.schulbot = schulbot.Schulbot(self.t)
        self.t.schulbot.sofort = True
        self.schreibt("Verspätet", auf=f)
        self.assertIn("nichts</b> verschickt", self.text())
        self.assertEqual(self.gesendet("/api/dm"), [])

    def test_ohne_antwort_geste_im_eltern_bot(self):
        self.tippt("s:nw:dm:abc1")
        self.schreibt("Einfach getippt")
        self.assertIn("So geht es raus", self.text())
        self.schreibt("Und jetzt?")
        self.assertIn("Das ist der Eltern-Bot", self.text())


class Mitteilungen(Bot):
    def test_lesen_abstimmen_reagieren_kommentieren(self):
        self.schreibt("/mitteilungen")
        self.druecke("Turnbeutel")
        self.assertTrue(self.z["klassenpost"][0]["is_read"])
        self.assertIn("Kommt ihr zum Fest?", self.text())
        self.assertIn("wer was gewählt hat", self.text())
        self.druecke("Ja, gern")
        self.assertEqual(self.gesendet("/api/polls/b011/vote"), [{"option_id": "0a", "namen_gesehen": True}])
        self.assertIn("✅ Ja, gern", "".join(self.knoepfe()))
        self.druecke("🎉")
        self.assertEqual(self.z["klassenpost"][0]["reactions"]["my_emoji"], "🎉")
        self.druecke("[🎉]")
        self.assertIsNone(self.z["klassenpost"][0]["reactions"]["my_emoji"])
        self.druecke("Kommentare (1)")
        self.assertIn("Danke!", self.text())
        self.druecke("Kommentieren")
        self.assertIn("alle Familien", self.frage()[1])
        self.schreibt("Wir sind dabei", auf=self.frage())
        self.druecke("Senden")
        self.assertEqual(self.gesendet("/api/comments"), [{"message_id": LANG, "body": "Wir sind dabei"}])

    def test_geaenderte_antwort_zaehlt_nicht(self):
        self.tippt("s:ma:" + LANG)
        ja = self.knoepfe()["🗳️ Ja, gern"]
        self.z["klassenpost"][0]["poll"]["options"].reverse()
        self.tippt(ja)
        self.assertIn("haben sich geändert", self.text())
        self.assertEqual(self.gesendet("/api/polls/b011/vote"), [])

    def test_anhang(self):
        self.tippt("s:d:m:%s:0" % LANG)
        self.assertEqual(self.dateien, [("sendDocument", PAPA, b"%PDF-plan", "Plan.pdf")])
        self.tippt("s:d:m:%s:7" % LANG)
        self.assertIn("nicht mehr", self.text())


class Briefe(Bot):
    def test_beantworten_und_aendern(self):
        self.schreibt("/elternbriefe")
        self.druecke("Ausflug")
        self.assertIn("fuenf Euro", self.text())
        self.druecke("Nein")
        self.assertIn("Mia: Nein", self.text())
        self.druecke("Ja")
        self.assertEqual([d["kinder"] for d in self.gesendet("/api/briefe/%s/antwort" % ("d" * 32))], [[{"student_id": KIND, "antwort": "Nein"}], [{"student_id": KIND, "antwort": "Ja"}]])
        self.druecke("📎")
        self.assertEqual(self.dateien[0][2:], (b"%PDF", "Brief.pdf"))

    def test_nur_lesen_zwei_kinder_und_frist(self):
        b = self.z["briefe"][0]
        b.update(frage=None, antworten=[], kinder=b["kinder"] + [{"student_id": BRUDER, "kind": "Ben", "klasse": "1a", "beantwortet": False, "antwort": None}])
        self.tippt("s:ba:" + b["id"])
        self.druecke("Gelesen für Ben")
        self.assertEqual([k["beantwortet"] for k in b["kinder"]], [False, True])
        alt = self.knoepfe()["✅ Gelesen für Mia"]
        b["frist_vorbei"] = True
        self.tippt(alt)
        self.assertIn("Frist", self.text())
        self.assertFalse(b["kinder"][0]["beantwortet"])


class Krank(Bot):
    def test_mit_notiz_und_bestaetigung(self):
        self.schreibt("/krank morgen bis freitag")
        self.druecke("Mia")
        self.assertIn("19.11. bis 20.11.", self.text())
        self.druecke("Krankheit")
        self.assertIn("stimmt das so", self.text())
        self.druecke("Notiz dazu")
        self.schreibt("Fieber", auf=self.frage())
        self.assertIn("Fieber", self.text())
        self.assertEqual(self.gesendet("/api/absences"), [])
        self.druecke("Abschicken")
        self.assertEqual(self.gesendet("/api/absences"), [{"student_id": KIND, "date_from": "2026-11-19", "date_to": "2026-11-20", "reason": "krankheit", "notify_school": False, "note": "Fieber"}])
        self.assertIn("krankgemeldet", self.text())
        self.k.tick(gleich=True)
        self.z["krank"][0]["confirmed_at"] = "2026-11-18 13:00:00"
        self.leeren()
        for _ in range(2):
            self.uhr.weiter(klassenkiste.POST_S + 1)
            self.k.tick(gleich=True)
        time.sleep(0.1)
        meldung = [d["text"] for m, d, _ in self.aufrufe if "bestätigt" in d.get("text", "")]
        self.assertEqual(len(meldung), 2, "einmal je Elternteil")

    def test_doppelt_und_zuruecknehmen(self):
        self.z["krank"].append({"id": "ac77", "student_id": KIND, "student_name": "Mia", "date_from": "2026-11-18", "date_to": "2026-11-19", "reason": "arzttermin", "confirmed_at": None})
        self.schreibt("/krank heute")
        self.druecke("Mia")
        self.assertIn("schon abgemeldet", self.text())
        self.schreibt("/krank")
        self.druecke("Zurücknehmen")
        self.assertEqual(len(self.z["krank"]), 1, "erst nach dem Ja")
        self.druecke("Ja")
        self.assertEqual(self.z["krank"], [])

    def test_andere_tage_und_unsinn(self):
        self.tippt("s:ke:" + KIND)
        self.schreibt("23.11. bis 24.11.", auf=self.frage())
        self.assertIn("23.11. bis 24.11.", self.text())
        for daten in ("s:kg:%s:20261118-20270118" % KIND, "s:kg:%s:x" % KIND, "s:kg:ffff:20261118-20261118", "s:kg:%s:20261119-20261118:k" % KIND):
            self.tippt(daten)
            self.assertIn("⚠️", self.text(), daten)

    def test_tage_verstehen(self):
        from datetime import date
        h = date(2026, 12, 30)                                     # ein Mittwoch
        for text, von, bis in (("heute", (2026, 12, 30), (2026, 12, 30)), ("Morgen bis Montag", (2026, 12, 31), (2027, 1, 4)), ("3.1.", (2027, 1, 3), (2027, 1, 3)),
                               ("30.12. - 2.1.", (2026, 12, 30), (2027, 1, 2)), ("4.1.27", (2027, 1, 4), (2027, 1, 4))):
            self.assertEqual(schulpost.zeitraum_lesen(text, h), (date(*von), date(*bis)), text)
        for falsch in ("", "irgendwann", "32.1.", "1.1. bis 2.1. bis 3.1.", "."):
            with self.assertRaises(ValueError, msg=falsch):
                schulpost.zeitraum_lesen(falsch, h)


class Sprechtag(Bot):
    def test_klasse_buchen_und_absagen(self):
        self.schreibt("/sprechtag")
        self.druecke("Frau Beispiel")
        self.assertNotIn("15:10", self.knoepfe())
        self.druecke("15:00")
        self.assertIn("Diesen Termin buchen?", self.text())
        self.druecke("Buchen")
        self.assertEqual(self.gesendet("/api/parent/conference-slots/%s/book" % ("e1" * 16)), [{"child_id": KIND}])
        self.schreibt("/sprechtag")
        self.assertIn("Euer Termin: 15:00", self.text())
        self.druecke("Frau Beispiel")
        self.druecke("absagen")
        self.druecke("Ja, absagen")
        self.assertIsNone(self.z["klassentag"][0]["my_booking"])

    def test_schule_mit_zwei_kindern(self):
        self.schreibt("/sprechtag")
        self.druecke("Herr Muster")
        self.druecke("16:00")
        self.druecke("Ben")
        self.druecke("Buchen")
        self.assertEqual(self.gesendet("/api/sprechtag-termine/52a/buchen"), [{"child_id": BRUDER}])

    def test_gerade_vergeben(self):
        self.tippt("s:gb:" + "e1" * 16)
        self.z["klassentag"][0]["slots"][0]["free"] = False
        self.druecke("Buchen")
        self.assertIn("nicht mehr frei", self.text())


class Sicherheit(Bot):
    def test_nur_eltern_und_nie_in_gruppen(self):
        self.tippt("s:na:dm:abc1", LENA)
        self.assertEqual([m for m, *_ in self.aufrufe], ["answerCallbackQuery"])
        self.leeren()
        self.tippt("s:na:dm:abc1", PAPA, in_chat=-500)
        self.assertIn("eigenen Chat", self.aufrufe[0][1]["text"])
        self.assertEqual(len(self.aufrufe), 1)

    def test_schalter_je_kontakt(self):
        t = self.hub.einstellungen["telegram"]
        self.hub.einstellungen_aendern({"telegram": dict(t, chats=[dict(c, schule=False) if c["id"] == MAMA else c for c in t["chats"]])})
        self.t._halt.set()
        self.leeren()
        self.schreibt("/briefe", MAMA)
        self.assertIn("ausgeschaltet", self.text())
        self.assertEqual(self.t.schulbot.befehle(self.t.kontakt_von(MAMA)), [])
        self.leeren()
        self.t.melde_eltern("schule", "Neu", knoepfe=[[("Lesen", "s:b"), ("Ja", "z:15")]])
        time.sleep(0.15)
        tasten = {d["chat_id"]: [k["callback_data"] for z in d["reply_markup"]["inline_keyboard"] for k in z] for m, d, _ in self.aufrufe if m == "sendMessage"}
        self.assertEqual(tasten, {PAPA: ["s:b", "z:15"], MAMA: ["z:15"]})
        with self.assertRaises(ValueError):
            telegram.pruefe(dict(t, chats=[{"id": 1, "name": "x", "schule": "ja"}]))

    def test_unsinnige_knoepfe(self):
        for daten in ("s:", "s:zz", "s:na", "s:na:dm:../x", "s:na:boese:abc1", "s:mv:%s:99:abcd" % LANG, "s:mv:%s:0:xxxx" % LANG, "s:bj:%s:0:9:abcd" % ("d" * 32),
                      "s:x:gibtsnicht", "s:d:q:ab01", "s:kw:ffff:j", "s:gx:ffff:j", "s:gb:ffff", "s:hj:dd99", "s:ha:ab01:zu:viel"):
            self.leeren()
            self.tippt(daten)
            self.assertIn("⚠️", json.dumps(self.aufrufe, ensure_ascii=False), daten)
            self.assertEqual(self.z["gesendet"], [], daten)

    def test_abgemeldet_und_abgelaufen(self):
        self.z["sitzung"] = None
        self.schreibt("/schule")
        self.assertIn("abgelaufen", json.dumps(self.aufrufe, ensure_ascii=False))
        self.leeren()
        self.schreibt("/schule")
        self.assertIn("nicht verbunden", self.text())
        self.assertNotIn("/schule", telegram.Telegram.HILFE)

    def test_menue_kommt_und_geht_mit_dem_konto(self):
        def menue():
            self.leeren()
            self.t.menue_setzen()
            return [b["command"] for b in next(d for m, d, _ in self.aufrufe if d["scope"].get("chat_id") == PAPA)["commands"]]
        self.assertIn("hausaufgaben", menue())
        self.assertEqual(menue()[-1], "hilfe")
        self.k.abmelden()
        time.sleep(0.1)
        self.assertNotIn("hausaufgaben", menue())

    def test_inhalte_nie_im_protokoll_nie_am_fernseher(self):
        strom, wurzel = io.StringIO(), logging.getLogger("fernsehfranzi")
        h, stufe = logging.StreamHandler(strom), wurzel.level
        wurzel.addHandler(h)
        wurzel.setLevel(logging.DEBUG)
        self.addCleanup(wurzel.setLevel, stufe)
        self.addCleanup(wurzel.removeHandler, h)
        self.tippt("s:na:dm:abc1")
        self.druecke("Antworten")
        self.schreibt("Streng geheim", auf=self.frage())
        self.druecke("Senden")
        self.tippt("s:ba:" + "d" * 32)
        platte = b""
        for wo, _, namen in os.walk(self.o):
            for n in namen:
                with open(os.path.join(wo, n), "rb") as f:
                    platte += f.read()
        for g in ("telefonieren", "Streng geheim", "fuenf Euro"):
            self.assertNotIn(g, strom.getvalue())
            self.assertNotIn(g.encode(), platte)
        self.assertEqual(self.hub.familie.offene_meldungen(), [])

    def test_meldung_hat_knoepfe_und_frist_erinnert_einmal(self):
        self.k.tick(gleich=True)
        self.z["gespraeche"][0] = gespraech(text="Vertraulich", um="2026-11-18 11:00:00", neu=2)
        self.uhr.weiter(klassenkiste.POST_S + 1)
        self.k.tick(gleich=True)
        time.sleep(0.1)
        d = self.seite()
        self.assertNotIn("Vertraulich", d["text"])
        self.assertEqual([k["callback_data"] for z in d["reply_markup"]["inline_keyboard"] for k in z], ["s:na:dm:abc1", "s:nw:dm:abc1"])
        self.leeren()
        self.uhr.weiter(6 * 86400)
        for _ in range(3):
            self.uhr.weiter(klassenkiste.POST_S + 1)
            self.k.tick(gleich=True)
        time.sleep(0.1)
        self.assertEqual(len([1 for m, d, _ in self.aufrufe if "wartet noch auf eure Antwort" in d.get("text", "")]), 2, "einmal je Elternteil")

    def test_neue_hausaufgabe_mit_knopf(self):
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.t._halt.set()
        self.hub.schule.holen()
        self.z["aufgaben"].append(aufgabe("ab09", "Englisch", "Vokabeln", "2026-11-20"))
        self.leeren()
        self.hub.schule.holen()
        time.sleep(0.1)
        self.assertIn({"text": "📖 Vokabeln (bis Freitag)", "callback_data": "s:ha:ab09"}, self.seite()["reply_markup"]["inline_keyboard"][0])


class NurFamilienBot(Bot):
    """Ohne Eltern-Bot schreiben die Eltern im selben Chat auch dem Kind - nichts darf an der falschen Stelle ankommen."""
    eltern_token = ""

    def am_tv(self):
        return json.dumps(self.hub.telegram.verlauf, ensure_ascii=False)

    def test_antwort_an_die_schule_nie_ans_kind_und_umgekehrt(self):
        self.schreibt("Essen ist fertig")
        self.assertIn("Essen ist fertig", self.am_tv())
        self.tippt("s:nw:dm:abc1")
        f = self.frage()
        self.schreibt("Ohne Geste geschrieben")
        self.assertIn("Für wen ist das?", self.text())
        self.schreibt("Mia hat Fieber", auf=f)
        self.assertIn("So geht es raus", self.text())
        self.schreibt("Bis gleich, Maus")
        self.assertIn("Bis gleich, Maus", self.am_tv(), "die Frage ist beantwortet, jetzt gilt wieder das Kind")
        self.schreibt("Zu spät", auf=f)
        for t in ("Ohne Geste", "Fieber", "Zu spät"):
            self.assertNotIn(t, self.am_tv())
        self.assertEqual(self.gesendet("/api/dm"), [])

    def test_frage_schliessen(self):
        self.tippt("s:nw:dm:abc1")
        self.schreibt("Hallo Mia")
        self.druecke("schließen")
        self.schreibt("Hallo Mia, zweiter Versuch")
        self.assertIn("zweiter Versuch", self.am_tv())


if __name__ == "__main__":
    unittest.main()
