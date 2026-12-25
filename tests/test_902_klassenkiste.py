"""9.0.2: Eltern-Konto der Klassenkiste - Anmeldung (auch mit zweitem Faktor), Sitzung, Hausaufgaben bestätigen, persönliche
Nachrichten nur für Eltern, Schule über die Eltern-Wege und Rückfall auf die Anmeldung des Kindes. Falscher Server auf localhost
mit den Feldnamen der echten Schnittstelle, nie ins Netz."""
import io
import json
import logging
import os
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import datenseite, klassenkiste, sicherung, web  # noqa: E402
from test_karaoke import kiosk_attrappe  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
EMAIL, PASSWORT = "eltern@beispiel.test", "Ganz-Geheim-77!"
KIND, BRUDER, KLASSE, ANDERE = "aa11", "bb22", "c1a55e", "c1a55f"
HEUTE = "2026-11-18"                      # ein Mittwoch (MITTWOCH)


def aufgabe(kennung, fach, titel, bis, **mehr):
    return dict({"id": kennung, "class_id": KLASSE, "subject": fach, "title": titel, "description": "Nr. 1 bis 3", "due_date": bis,
                 "created_at": "2026-11-16 10:00:00", "class_name": "3b", "class_archived_at": None, "completed_at": None,
                 "completed_by_user_id": None, "note": None, "completed_by_name": None, "attachments": []}, **mehr)


class Kiste(BaseHTTPRequestHandler):
    """Falsche Klassenkiste. Der Zustand liegt am Server (self.server.z)."""

    def log_message(self, *a):
        pass

    def antwort(self, daten, code=200, cookies=()):
        roh = json.dumps(daten).encode()
        self.send_response(code)
        for c in cookies:
            self.send_header("Set-Cookie", "KKSESS=%s; expires=Fri, 18 Dec 2026 10:00:00 GMT; Max-Age=2592000; path=/; HttpOnly; SameSite=Lax" % c)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def alles(self):
        z, teile = self.server.z, urlsplit(self.path)
        weg, q = teile.path, parse_qs(teile.query)
        roh = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        inhalt = json.loads(roh) if roh else {}
        cookie = self.headers.get("Cookie") or ""
        z["anfragen"].append((self.command, self.path, cookie))
        nutzer = {"id": "e1", "email": EMAIL, "role": z["rolle"], "name": "Mama von Mia"}
        if weg in z["stoerung"]:
            return self.antwort({"error": "kaputt"}, z["stoerung"][weg])
        if weg == "/api/auth/login":
            if z["weiter"]:
                self.send_response(302)
                self.send_header("Location", z["weiter"])
                self.send_header("Content-Length", "0")
                return self.end_headers()
            if (inhalt.get("email"), inhalt.get("password")) != (EMAIL, PASSWORT):
                return self.antwort({"error": "E-Mail oder Passwort stimmt nicht."}, 401)
            if z["zweifaktor"]:
                return self.antwort({"requires_2fa": True, "email": EMAIL}, cookies=["halb"])
            z["sitzung"] = "geheimsitzung1"
            return self.antwort(nutzer, cookies=["vorher", "geheimsitzung1"])
        if weg == "/api/auth/2fa/verify":
            if cookie != "KKSESS=halb" or (inhalt.get("code") != "123456" and inhalt.get("recovery_code") != "abcd-efgh"):
                return self.antwort({"error": "Der Code stimmt nicht."}, 401)
            z["sitzung"] = "geheimsitzung2x%d" % len(z["anfragen"])
            return self.antwort(nutzer, cookies=[z["sitzung"]])
        if weg == "/api/auth/logout":
            z["sitzung"] = None if cookie == "KKSESS=%s" % z["sitzung"] else z["sitzung"]
            return self.antwort({"ok": True}, cookies=["deleted"])
        kind = cookie == "PHPSESSID=kind123"
        if not kind and (not z["sitzung"] or cookie != "KKSESS=" + z["sitzung"]):
            return self.antwort({"error": "Nicht eingeloggt"}, 401, cookies=["leer"])
        neu = []
        if z["erneuern"] and not kind:
            z["sitzung"], z["erneuern"] = z["erneuern"], None
            neu = [z["sitzung"]]
        if kind and weg == "/api/homework/mine":
            return self.antwort([{k: v for k, v in h.items() if not k.startswith("completed_by")} for h in z["aufgaben"]])
        if not kind and weg == "/api/parent/children":
            return self.antwort([{"id": i, "username": n.lower(), "name": n, "classes": [{"id": k, "name": "3b", "archived_at": None}], "wartend": []}
                                 for i, n, k in z["kinder"]], cookies=neu)
        if not kind and weg == "/api/homework/for-child/" + KIND:
            return self.antwort(z["aufgaben"])
        if not kind and weg == "/api/homework/for-child/" + BRUDER:
            return self.antwort([aufgabe("dd01", "Kunst", "Bruder malt", "2026-11-20", class_id=ANDERE)])
        m = re.fullmatch(r"/api/homework/([a-f0-9]+)/complete", weg)
        if m and not kind:
            h = next(h for h in z["aufgaben"] if h["id"] == m.group(1))
            if (inhalt.get("student_id") or q.get("student_id", [""])[0]) != KIND:
                return self.antwort({"error": "Kind nicht gefunden oder keine Berechtigung."}, 404)
            if self.command == "DELETE":
                h.update(completed_at=None, completed_by_user_id=None, completed_by_name=None, note=None)
            elif h["completed_at"]:
                h["note"] = inhalt.get("note")                    # wie ON DUPLICATE KEY UPDATE note = VALUES(note)
            else:
                h.update(completed_at=HEUTE + " 16:00:00", completed_by_user_id="e1", completed_by_name="Mama von Mia", note=inhalt.get("note"))
            return self.antwort({"ok": True})
        if weg == "/api/messages":
            return self.antwort(z["klassenpost"])
        if weg == "/api/overview":
            if kind:
                return self.antwort({"role": "student", "unread_messenger": 0, "next_events": [], "today_free": [],
                                     "today_lessons": [{"period": 1, "subject": "Kindweg", "room": "", "start": "08:00", "end": "08:45"}]})
            return self.antwort({"role": "parent", "unread_messenger": 7, "briefe_offen": 1, "children": [], "next_events": [
                {"id": "f1", "class_id": KLASSE, "class_name": "3b", "title": "Wandertag", "event_date": "2026-11-20", "event_time": None, "event_type": "x"},
                {"id": "f2", "class_id": ANDERE, "class_name": "1a", "title": "Bruder-Fest", "event_date": "2026-11-20", "event_time": None}]})
        if weg == "/api/timetable":
            def klasse(k, fach):
                return {"class_id": k, "class_name": "x", "lesson_times": {"1": {"start": "08:00", "end": "08:45"}},
                        "slots": [{"id": "s", "weekday": t, "period": 1, "subject": "%s%d" % (fach, t), "room": "12"} for t in range(1, 6)],
                        "overrides": [], "closures": [], "lesson_cancellations": z["ausfall"] if k == KLASSE else []}
            return self.antwort({"week_start": "2026-11-16", "week_end": "2026-11-20", "classes": [klasse(ANDERE, "Bruderfach"), klasse(KLASSE, "Fach")]})
        if not kind and weg == "/api/messenger/threads":
            return self.antwort({"threads": z["gespraeche"], "unread_total": 1, "gruppen_angebote": []})
        if not kind and weg == "/api/briefe":
            return self.antwort({"briefe": z["briefe"]})
        return self.antwort({"error": "Nicht gefunden"}, 404)

    do_GET = do_POST = do_DELETE = do_PUT = alles


def gespraech(wer="Frau Beispiel", text="Koennen wir morgen kurz telefonieren?", um="2026-11-18 09:00:00", neu=1, **mehr):
    return dict({"members": None, "channel": "dm", "ref_id": "abc1", "thread_key": "dm:abc1", "title": wer, "role": "teacher", "is_group": False,
                 "is_channel": False, "read_only": False, "last_preview": text, "last_at": um, "last_from_me": False, "unread": neu}, **mehr)


def brief(kennung="be01", titel="Ausflug ins Museum"):
    return {"id": kennung, "title": titel, "body": "Bitte gebt eurem Kind fuenf Euro mit.", "schule": "Grundschule Beispiel", "frage": None,
            "antworten": [], "frist": "2026-11-25", "alle_klassen": True, "author_name": "Leitung", "anhang": None, "geaendert_am": None,
            "created_at": "2026-11-17 08:00:00", "kinder": [], "offen": 1, "frist_vorbei": False}


class Fall(unittest.TestCase):
    def setUp(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Kiste)
        self.z = self.srv.z = {
            "anfragen": [], "rolle": "parent", "zweifaktor": False, "sitzung": None, "erneuern": None, "stoerung": {}, "weiter": "", "ausfall": [],
            "kinder": [(KIND, "Mia", KLASSE), (BRUDER, "Ben", ANDERE)],
            "aufgaben": [aufgabe("ab01", "Mathe", "Seite 12", "2026-11-19"), aufgabe("ab02", "Deutsch", "Gedicht lernen", "2026-11-16"),
                         aufgabe("ab03", "Sachkunde", "Plakat", "2026-11-17", completed_at="2026-11-17 15:00:00", note=None)],
            "klassenpost": [
                {"id": "ee01", "class_id": KLASSE, "title": "Turnbeutel", "body": "Bitte mitbringen", "created_at": "2026-11-17 10:00:00", "pinned": False,
                 "target_student_id": None, "classes": {"name": "3b"}, "profiles": {"name": "Frau Beispiel"}, "is_read": False},
                {"id": "ee02", "class_id": ANDERE, "title": "Nur Bruderklasse", "body": "x", "created_at": "2026-11-17 10:00:00", "target_student_id": None},
                {"id": "ee03", "class_id": KLASSE, "title": "Nur fuer ein anderes Kind", "body": "x", "created_at": "2026-11-17 10:00:00", "target_student_id": BRUDER}],
            "gespraeche": [gespraech(), gespraech("Gruppe", "Gruppentext", neu=0, channel="group", ref_id="ff1")], "briefe": [brief()]}
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.o = tempfile.mkdtemp(prefix="ff-902k-")
        self.addCleanup(shutil.rmtree, self.o, True)
        self.uhr = Uhr(MITTWOCH)
        self.hub = neuer_hub(self.o, self.uhr)
        apps = self.hub.eltern_daten()["apps"]
        next(a for a in apps if a["id"] == "klassenkiste")["start"] = "http://127.0.0.1:%d/" % self.srv.server_address[1]
        self.hub.katalog_aendern(apps)
        self.hub.richtlinie_im_hintergrund = lambda *a, **k: None    # schreibt sonst noch, wenn der Ordner schon weg ist
        self.k = self.hub.klassenkiste
        self.hub.schule._starten = lambda gleich=False: None       # Abrufe macht der Test selbst
        self.telegram = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.telegram.append((art, text))

    def verbinden(self, kind=True):
        self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})
        if kind:
            self.k.kind_waehlen(KIND)

    def wege(self):
        return [(m, p) for m, p, _ in self.z["anfragen"]]


class Anmeldung(Fall):
    def test_anmelden_speichert_nur_die_sitzung(self):
        a = self.k.anmelden({"email": " %s " % EMAIL, "passwort": PASSWORT})
        self.assertEqual((a["verbunden"], a["name"], a["kind"]), (True, "Mama von Mia", None))
        pfad = os.path.join(self.o, klassenkiste.DATEI)
        self.assertEqual(stat.S_IMODE(os.stat(pfad).st_mode), 0o600)
        with open(pfad, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(d["cookies"], {"KKSESS": "geheimsitzung1"}, "die letzte Sitzung gilt")
        self.assertEqual(set(d), {"basis", "cookies", "name", "abgelaufen", "kinder", "melden", "bekannt"})
        self.assertTrue(neuer_hub(self.o, self.uhr).klassenkiste.verbunden(), "überlebt einen Neustart")

    def test_falsches_passwort_und_begrenzung(self):
        for _ in range(klassenkiste.VERSUCHE):
            with self.assertRaisesRegex(ValueError, "stimmt nicht") as f:
                self.k.anmelden({"email": EMAIL, "passwort": "falsch-99"})
            self.assertNotIn("falsch-99", str(f.exception))
        vorher = len(self.z["anfragen"])
        with self.assertRaisesRegex(ValueError, "Zu viele"):
            self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})
        self.assertEqual(len(self.z["anfragen"]), vorher, "gesperrt: keine Anfrage nach außen")
        self.assertFalse(os.path.exists(os.path.join(self.o, klassenkiste.DATEI)))
        self.uhr.weiter(klassenkiste.VERSUCHE_S + 1)
        self.verbinden()

    def test_zweiter_faktor(self):
        self.z["zweifaktor"] = True
        for code in ("123 456", "abcd-efgh"):
            self.assertEqual(self.k.anmelden({"email": EMAIL, "passwort": PASSWORT}), {"code_noetig": True})
            with self.assertRaisesRegex(ValueError, "Code stimmt nicht"):
                self.k.code({"code": "000000"})
            self.assertTrue(self.k.code({"code": code})["verbunden"])
        with self.assertRaisesRegex(ValueError, "zu lange"):
            self.k.code({"code": "123456"})

    def test_nur_eltern_konten(self):
        self.z["rolle"] = "teacher"
        with self.assertRaisesRegex(ValueError, "kein Eltern-Konto"):
            self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})
        self.assertFalse(self.k.verbunden())
        self.assertIn(("POST", "/api/auth/logout"), self.wege())

    def test_keine_weiterleitung_und_nur_https(self):
        ziel = ThreadingHTTPServer(("127.0.0.1", 0), Kiste)
        self.addCleanup(ziel.server_close)
        self.z["weiter"] = "http://127.0.0.1:%d/api/auth/login" % ziel.server_address[1]
        with self.assertRaisesRegex(ValueError, "leitet"):
            self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})
        for basis in ("http://klassenkiste.example", "ftp://localhost", "", "http://192.0.2.7"):
            with self.assertRaisesRegex(ValueError, "Ungültige"):
                klassenkiste.anfrage(basis, "GET", "/api/overview", {})
        with self.assertRaisesRegex(ValueError, "Ungültige"):
            klassenkiste.anfrage("https://x.example", "GET", "/api/x\r\nHost: y", {})

    def test_sitzung_geht_nur_an_ihre_klassenkiste(self):
        self.verbinden()
        self.hub.klassenkiste_basis = lambda: "https://andere.example"
        self.assertFalse(self.k.verbunden())
        self.assertIsNone(self.k.kind("p1"))

    def test_erneuerte_sitzung_wird_uebernommen(self):
        self.verbinden()
        self.z["erneuern"] = "geheimsitzung9"
        self.k.kinder()
        self.k.kinder()
        with open(self.k.pfad, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["cookies"], {"KKSESS": "geheimsitzung9"})

    def test_abgelaufen_einmal_bescheid_und_keine_schleife(self):
        self.verbinden()
        self.z["sitzung"] = None
        for _ in range(3):
            self.k.tick(gleich=True)
            self.assertFalse(self.k.fuer_eltern()["verbunden"])
            self.uhr.weiter(3600)
        self.assertEqual(len(self.telegram), 1)
        self.assertIn("abgelaufen", self.telegram[0][1])
        self.assertTrue(self.k.konto()["abgelaufen"])
        self.assertEqual([w for w in self.wege() if "login" in w[1]], [("POST", "/api/auth/login")], "nie von selbst neu")
        self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})
        self.assertEqual(self.k.konto()["kind"], {"id": KIND, "name": "Mia"}, "die Wahl des Kindes bleibt")

    def test_abmelden_auch_dort(self):
        self.verbinden()
        self.assertTrue(self.k.abmelden()["dort"])
        self.assertIsNone(self.z["sitzung"])
        self.assertFalse(os.path.exists(self.k.pfad))
        self.verbinden()
        self.srv.shutdown()
        self.srv.server_close()
        self.assertFalse(self.k.abmelden()["dort"])
        self.assertFalse(os.path.exists(self.k.pfad), "hier in jedem Fall weg")


class SchuleUeberEltern(Fall):
    def test_nur_dieses_kind_ohne_kiosk(self):
        self.hub.auftrag = lambda *a, **k: self.fail("Der Kiosk-Browser wird nicht gebraucht")
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.verbinden()
        self.uhr.jetzt = MITTWOCH.replace(hour=8, minute=10)
        st = self.hub.schule.holen()
        self.assertEqual([(s["fach"], s["von"], s["bis"], s["laeuft"]) for s in st["stunden"]], [("Fach3", "08:00", "08:45", True)])
        self.assertEqual([s["fach"] for s in st["morgen"]["stunden"]], ["Fach4"])
        self.assertEqual([h["id"] for h in st["hausaufgaben"]], ["ab01"])
        self.assertEqual([(m["titel"], m["von"], m["klasse"]) for m in st["nachrichten"]], [("Turnbeutel", "Frau Beispiel", "3b")])
        self.assertEqual([t["titel"] for t in st["termine"]], ["Wandertag"])
        self.assertEqual([(h["id"], h["bestaetigt"]) for h in st["erledigt"]], [("ab03", False)])
        self.assertEqual(sum("timetable" in p for _, p in self.wege()), 1, "heute und morgen in einer Woche: ein Abruf")
        self.assertEqual({m for m, p in self.wege() if "/auth/" not in p}, {"GET"})

    def test_unterrichtsausfall_durch_termin(self):
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.verbinden()
        self.z["ausfall"] = [{"date": "2026-11-19", "title": "Konferenz"}]
        self.assertEqual(self.hub.schule.holen()["morgen"]["satz"], "Morgen ist schulfrei (Konferenz).")

    def test_rueckfall_auf_die_anmeldung_des_kindes(self):
        stopp = threading.Event()
        self.addCleanup(stopp.set)
        threading.Thread(target=kiosk_attrappe, args=(self.hub, stopp), daemon=True).start()
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        st = self.hub.schule.holen()
        self.assertEqual(([s["fach"] for s in st["stunden"]], st["erledigt"]), (["Kindweg"], []))
        self.verbinden(kind=False)
        self.assertEqual([s["fach"] for s in self.hub.schule.holen()["stunden"]], ["Kindweg"], "ohne gewähltes Kind")
        self.k.kind_waehlen(KIND)
        self.assertEqual([s["fach"] for s in self.hub.schule.holen()["stunden"]], ["Fach3"])
        self.z["sitzung"] = None
        self.assertEqual([s["fach"] for s in self.hub.schule.holen()["stunden"]], ["Kindweg"], "Sitzung abgelaufen")

    def test_kind_wechseln_meldet_nichts_altes(self):
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.verbinden()
        self.hub.schule.holen()
        with self.assertRaisesRegex(ValueError, "nicht zu eurem Konto"):
            self.k.kind_waehlen("cc33")
        self.k.kind_waehlen(BRUDER)
        self.assertIsNone(self.hub.schule.fuer_tv()["stand"], "kein Stand des anderen Kindes")
        self.assertEqual([h["titel"] for h in self.hub.schule.holen()["hausaufgaben"]], ["Bruder malt"])
        self.assertEqual((self.hub.familie.offene_meldungen(), self.telegram), ([], []))

    def test_konto_gehoert_der_familie_das_kind_der_person(self):
        self.verbinden()
        self.hub.profile.anlegen({"name": "Ben", "stufe": "kind"})
        pid = self.hub.profile.ablage.v["profile"][-1]["id"]
        self.assertTrue(self.hub.profile.wechseln(pid, eltern=True).erlaubt)
        a = self.k.konto()
        self.assertEqual((a["verbunden"], a["kind"]), (True, None))
        self.hub.schule._starten = lambda gleich=False: None
        self.k.kind_waehlen(BRUDER)
        self.assertEqual((self.hub.schule.eltern_kind()["name"], self.k.kind("p1")["name"]), ("Ben", "Mia"))
        self.assertTrue(self.hub.profile.wechseln("p1", eltern=True).erlaubt)
        self.assertEqual(self.hub.schule.eltern_kind()["name"], "Mia")
        self.assertIs(self.hub.klassenkiste, self.k)
        self.assertEqual([n for n in os.listdir(self.hub.profile.ablage.ordner_von(pid)) if "klassenkiste" in n], [])

    def test_ein_kind_ein_profil_ohne_wahl(self):
        self.z["kinder"] = [(KIND, "Mia", KLASSE)]
        self.assertEqual(self.k.anmelden({"email": EMAIL, "passwort": PASSWORT})["kind"], {"id": KIND, "name": "Mia"})


class Bestaetigen(Fall):
    def finde(self, a, kennung):
        return next(h for h in a["offen"] + a["erledigt"] if h["id"] == kennung)

    def test_liste(self):
        self.verbinden()
        a = self.k.fuer_eltern()["aufgaben"]
        self.assertEqual([(h["id"], h["ueberfaellig"]) for h in a["offen"]], [("ab02", True), ("ab01", False)])
        self.assertEqual([(h["id"], h["von"]) for h in a["erledigt"]], [("ab03", "kind")])

    def test_bestaetigen_und_zuruecknehmen(self):
        self.verbinden()
        h = self.finde(self.k.bestaetigen({"id": "ab01", "notiz": " Hat gut geklappt "})["aufgaben"], "ab01")
        self.assertEqual((h["von"], h["von_name"], h["notiz"]), ("eltern", "Mama von Mia", "Hat gut geklappt"))
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        st = self.hub.schule.holen()
        self.assertTrue(next(x for x in st["erledigt"] if x["id"] == "ab01")["bestaetigt"])
        tv = json.dumps(self.hub.schule.fuer_tv())
        self.assertNotIn("Hat gut geklappt", tv)
        self.assertNotIn("Mama von Mia", tv)
        self.assertFalse(self.finde(self.k.bestaetigen({"id": "ab01", "an": False})["aufgaben"], "ab01")["erledigt"])
        self.hub.schule.holen()
        self.assertEqual((self.hub.familie.offene_meldungen(), self.telegram), ([], []), "zurückgenommen ist keine neue Hausaufgabe")

    def test_haken_des_kindes_bestaetigen(self):
        self.verbinden()
        self.assertEqual(self.finde(self.k.bestaetigen({"id": "ab03"})["aufgaben"], "ab03")["von"], "eltern")
        self.z["aufgaben"][2].update(completed_by_user_id=None)
        self.z["stoerung"]["/api/homework/ab03/complete"] = 500
        with self.assertRaises(ValueError):
            self.k.bestaetigen({"id": "ab03"})
        self.assertTrue(self.z["aufgaben"][2]["completed_at"], "klappt schon der erste Schritt nicht, bleibt der Haken")

    def test_fremdes_abgewiesen(self):
        self.verbinden()
        for falsch in ("dd01", "../x", "", None):
            with self.assertRaisesRegex(ValueError, "gibt es nicht"):
                self.k.bestaetigen({"id": falsch})
        with self.assertRaisesRegex(ValueError, "zu lang"):
            self.k.bestaetigen({"id": "ab01", "notiz": "x" * 501})
        self.assertFalse([w for w in self.wege() if "complete" in w[1]])


class Persoenliches(Fall):
    def test_vorschau_und_einmal_melden(self):
        self.verbinden()
        self.k.tick(gleich=True)
        self.assertEqual(self.telegram, [], "beim ersten Abruf nur merken")
        p = self.k.fuer_eltern()["post"]
        self.assertEqual([(x["art"], x["von"]) for x in p], [("nachricht", "Frau Beispiel"), ("brief", "Grundschule Beispiel")])
        self.z["gespraeche"][0] = gespraech(text="Noch etwas Vertrauliches", um="2026-11-18 11:00:00", neu=2)
        self.z["briefe"].append(brief("be02", "Elternabend"))
        for _ in range(3):
            self.uhr.weiter(klassenkiste.POST_S + 1)
            self.k.tick(gleich=True)
        self.assertEqual(len(self.telegram), 1)
        self.assertEqual(self.telegram[0][0], "schule")
        self.assertIn("Persönliche Nachricht von Frau Beispiel", self.telegram[0][1])
        self.assertIn("Elternabend", self.telegram[0][1])
        self.assertNotIn("Vertrauliches", self.telegram[0][1], "der Inhalt bleibt in der Klassenkiste")
        self.assertFalse([w for w in self.wege() if w[1].endswith("/read") or "gelesen" in w[1] or (w[0] != "GET" and "/auth/" not in w[1])])

    def test_schalter(self):
        self.verbinden()
        self.k.tick(gleich=True)
        for nr, (melden, tg) in enumerate(((False, True), (True, False))):
            self.k.melden_setzen(melden)
            self.hub.einstellungen_aendern({"schule": {"telegram": tg}})
            self.z["briefe"].append(brief("be1%d" % nr))
            self.uhr.weiter(klassenkiste.POST_S + 1)
            self.k.tick(gleich=True)
        self.assertEqual(self.telegram, [])

    def test_eigene_letzte_antwort_ist_nichts_neues(self):
        self.verbinden()
        self.k.tick(gleich=True)
        self.z["gespraeche"][0] = gespraech(text="Meine Antwort", um="2026-11-18 11:30:00", last_from_me=True)
        self.uhr.weiter(klassenkiste.POST_S + 1)
        self.k.tick(gleich=True)
        self.assertEqual(self.telegram, [])
        self.assertEqual(self.k.fuer_eltern()["post"][0]["vorschau"], "")

    def test_ein_teil_klemmt(self):
        self.verbinden()
        self.z["stoerung"]["/api/briefe"] = 500
        a = self.k.fuer_eltern()
        self.assertTrue(a["verbunden"] and a["aufgaben"]["offen"] and a["fehler"])


class Schnittstelle(Fall):
    def setUp(self):
        super().setUp()
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.lan, self.tv = self.server(web.LanHandler), self.server(web.KioskHandler)
        self.token = self.hub.eltern_anmelden(PIN, quelle="tv", von="127.0.0.1")[0]

    def server(self, klasse):
        s = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.o, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]

    def ruf(self, basis, weg, daten=None, token=True):
        kopf = {"Content-Type": "application/json", "X-FF": "1"}
        if basis == self.tv:
            kopf["X-FF-Token"] = self.hub.kiosk_token if hasattr(self.hub, "kiosk_token") else ""
        if token:
            kopf["X-FF-Eltern"] = self.token
        r = urllib.request.Request(basis + weg, data=None if daten is None else json.dumps(daten).encode(), headers=kopf)
        try:
            with urllib.request.urlopen(r, timeout=20) as a:
                return a.status, a.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as f:
            with f:
                return f.code, f.read().decode("utf-8", "replace")

    WEGE = ("konto-anmelden", "konto-code", "konto-abmelden", "konto-kind", "konto-melden", "hausaufgabe")

    def test_nur_mit_pin_und_nie_am_fernseher(self):
        self.assertEqual(self.ruf(self.lan, "/api/eltern/schule/konto", token=False)[0], 401)
        for w in self.WEGE:
            self.assertEqual(self.ruf(self.lan, "/api/eltern/schule/" + w, {}, token=False)[0], 401, w)
        self.assertEqual(self.z["anfragen"], [])
        self.assertEqual(self.ruf(self.tv, "/api/eltern/schule/konto")[0], 404)
        routen = {p for _, p in web.KioskHandler.routen(self.hub)}
        self.assertFalse(routen & {"/api/eltern/schule/" + w for w in self.WEGE + ("konto",)})

    def test_geheimes_und_persoenliches_taucht_nirgends_auf(self):
        strom, wurzel = io.StringIO(), logging.getLogger("fernsehfranzi")
        h, stufe = logging.StreamHandler(strom), wurzel.level
        wurzel.addHandler(h)
        wurzel.setLevel(logging.DEBUG)
        self.addCleanup(wurzel.setLevel, stufe)
        self.addCleanup(wurzel.removeHandler, h)
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.assertEqual(self.ruf(self.lan, "/api/eltern/schule/konto-anmelden", {"email": EMAIL, "passwort": "Falsch-123"})[0], 400)
        code, erste = self.ruf(self.lan, "/api/eltern/schule/konto-anmelden", {"email": EMAIL, "passwort": PASSWORT})
        self.assertEqual(code, 200, erste)
        self.assertEqual(self.ruf(self.lan, "/api/eltern/schule/konto-kind", {"kind": KIND})[0], 200)
        self.hub.schule.holen()
        konto = self.ruf(self.lan, "/api/eltern/schule/konto")[1]
        self.assertIn("telefonieren", konto, "die Eltern sehen die Vorschau")
        self.k._post_holen()
        geheim = (PASSWORT, "Falsch-123", "geheimsitzung", EMAIL)
        for name, text in {"konto": konto, "anmelden": erste, "daten": self.ruf(self.lan, "/api/eltern/daten")[1],
                           "datenseite": json.dumps(datenseite.stand(self.hub)), "log": strom.getvalue()}.items():
            for g in geheim:
                self.assertNotIn(g, text, name)
        privat = ("telefonieren", "Ausflug ins Museum", "fuenf Euro", "Grundschule Beispiel")
        for w in ("/api/schule", "/api/status", "/api/eingang", "/api/postfach", "/api/meintag", "/api/startseite", "/api/eltern/daten"):
            text = self.ruf(self.tv, w)[1]
            for g in geheim + privat:
                self.assertNotIn(g, text, w)
        self.assertIn("Seite 12", self.ruf(self.tv, "/api/schule")[1], "die Schul-Seite selbst geht")
        for wo, _, namen in os.walk(self.o):
            for n in namen:
                with open(os.path.join(wo, n), "rb") as f:
                    roh = f.read()
                for g in (PASSWORT, "Falsch-123", EMAIL) + privat + (() if n == klassenkiste.DATEI else ("geheimsitzung",)):
                    self.assertNotIn(g.encode(), roh, n)
        z = zipfile.ZipFile(io.BytesIO(sicherung.erstellen(self.o, "9.0.2", "2026-11-18T12:00:00")))
        self.assertFalse([n for n in z.namelist() if "klassenkiste" in n])
        self.assertNotIn(b"geheimsitzung", b"".join(z.read(n) for n in z.namelist()))

    def test_datenseite(self):
        def dienst():
            return next(d for d in datenseite.stand(self.hub)["dienste"] if d["id"] == "klassenkiste")
        self.assertNotIn("Eltern-Konto auch eure", dienst()["was"])
        self.verbinden()
        self.assertTrue(dienst()["an"] and "Eltern-Konto auch eure" in dienst()["was"])
        self.assertTrue(next(g for g in datenseite.stand(self.hub)["gespeichert"] if g["titel"] == "Klassenkiste der Eltern")["da"])

    @unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
    def test_karte_am_handy(self):
        self.z["zweifaktor"] = True
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s, fehler = b.new_page(viewport={"width": 390, "height": 844}, color_scheme="light"), []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(self.lan + "/")
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.evaluate("location.hash = '#lernen/schule'")
            bild = os.environ.get("FF_BILDER")

            def foto(name):
                self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth"), 390, name)
                if bild:
                    s.wait_for_timeout(400)
                    s.screenshot(path=os.path.join(bild, "kk-%s.png" % name), full_page=True)
            s.fill(".eh-kk input[type=email]", EMAIL)
            s.fill(".eh-kk input[type=password]", "falsch")
            foto("1-anmelden")
            s.press(".eh-kk input[type=password]", "Enter")
            s.wait_for_selector("text=E-Mail oder Passwort stimmt nicht")
            self.assertEqual((s.input_value(".eh-kk input[type=password]"), s.input_value(".eh-kk input[type=email]")), ("", EMAIL))
            s.fill(".eh-kk input[type=password]", PASSWORT)
            s.click(".eh-kk-form button")
            s.wait_for_selector("text=Wiederherstellungs-Code")
            foto("2-code")
            s.click("text=Von vorn beginnen")
            s.fill(".eh-kk input[type=email]", EMAIL)
            s.fill(".eh-kk input[type=password]", PASSWORT)
            s.click(".eh-kk-form button")
            s.wait_for_selector("text=Wiederherstellungs-Code")
            s.fill(".eh-kk-form input", "123456")
            s.click(".eh-kk-form button")
            s.wait_for_selector("text=Verbunden als Mama von Mia")
            s.wait_for_selector(".eh-kk select")
            s.select_option(".eh-kk select", KIND)
            s.wait_for_selector("text=Mathe: Seite 12")
            foto("3-verbunden")
            eintrag = s.locator(".eh-kk-eintrag", has_text="Mathe: Seite 12")
            eintrag.get_by_text("Mit Notiz").click()
            eintrag.locator("input").fill("Mit Hilfe geschafft")
            eintrag.get_by_text("Bestätigen").click()
            s.wait_for_selector("text=bestätigt von Mama von Mia")
            self.assertEqual(self.z["aufgaben"][0]["note"], "Mit Hilfe geschafft")
            foto("4-bestaetigt")
            self.assertTrue(s.get_attribute(".eh-kk a", "href").endswith("/?kkgo=messenger"))
            s.locator(".eh-kk-eintrag", has_text="Mathe: Seite 12").get_by_text("Zurücknehmen").click()
            s.wait_for_selector("text=Notiz: Mit Hilfe geschafft", state="detached")
            self.assertIsNone(self.z["aufgaben"][0]["completed_at"])
            s.click("text=Abmelden >> nth=0")
            s.wait_for_selector(".eh-kk input[type=email]")
            ohne_status = [f for f in fehler if "Failed to load" not in f]
            b.close()
            self.assertEqual(ohne_status, [])

    @unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
    def test_schulseite_am_fernseher(self):
        self.hub.einstellungen_aendern({"schule": {"aktiv": True}})
        self.verbinden()
        self.k.bestaetigen({"id": "ab01"})
        self.hub.schule.holen()
        stand = self.hub.schule.fuer_tv()
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1280, "height": 720})
            s.goto(self.tv + "/")
            s.wait_for_timeout(1500)
            s.evaluate("""async (stand) => {
              const m = (await import('/js/spiele/schule.js')).default;
              document.body.innerHTML = '<div id="spiel" class="spiel-box"></div>';
              const x = m.oeffne(document.getElementById('spiel'), { hole: async () => stand });
              await new Promise((f) => setTimeout(f, 200));
              x.taste('ArrowRight');
            }""", stand)
            text = s.inner_text("#spiel")
            if os.environ.get("FF_BILDER"):
                s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "kk-tv.png"))
            b.close()
        self.assertIn("von Mama oder Papa bestätigt", text)
        self.assertIn("abgehakt", text)


if __name__ == "__main__":
    unittest.main()
