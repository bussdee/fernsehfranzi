"""FernsehFranzi 9.0.2 - Eltern-Konto der Klassenkiste: Hausaufgaben bestätigen, persönliche Nachrichten sehen, Schule ohne Kiosk-Seite.

Die Eltern melden sich auf der Eltern-Seite an, der Server spricht dann selbst mit der Klassenkiste.

- **Passwort:** nur für diese eine Anfrage im Speicher. Es wird nie gespeichert, nie geloggt und steht in keinem Fehlertext.
- **Gespeichert** (``klassenkiste-konto.json`` im Datenordner der Familie, nur für den Benutzer lesbar): die Sitzung (Cookie), der
  Name des Kontos, welches Kind zu welchem Profil gehört und Prüfwerte schon gemeldeter Nachrichten. Die Datei steht nicht in der
  Sicherung, und keine Schnittstelle gibt die Sitzung heraus.
- **Persönliche Nachrichten und Elternbriefe** bleiben im Arbeitsspeicher und gehen nur an die Eltern-Seite im Heimnetz
  (``web.LanHandler``) - nie an den Fernseher, nie ins Postfach des Kindes. 9.0.5: Öffnet ein Elternteil sie in Telegram, gehen sie
  auch dorthin und gelten als gelesen (``schulbot.py``). Von selbst nennt eine Meldung nur Absender und Betreff.
- **Verbindungen** gehen nur an die Adresse der eingerichteten Klassenkiste, nur https (http nur für Tests auf diesem Gerät),
  Weiterleitungen werden nicht verfolgt.

Läuft die Sitzung ab (401), erfahren es die Eltern einmal. Neu angemeldet wird nie von selbst; bis dahin gilt wieder die
Anmeldung des Kindes am Fernseher (``schule.py``).
"""
import hashlib
import http.client
import json
import logging
import os
import re
import threading
import urllib.error
import urllib.request
from datetime import timedelta
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlsplit

from . import daten, schule

log = logging.getLogger("fernsehfranzi.klassenkiste")

DATEI = "klassenkiste-konto.json"
ZEIT_S = 15
ANTWORT_MAX = 8 * 1024 * 1024
DATEI_MAX = 20 * 1024 * 1024         # 9.0.5: Anhänge für Telegram
POST_S = 15 * 60                    # so oft nach persönlichen Nachrichten sehen
FEHLER_S = 5 * 60
FRISCH_S = 45                       # die Eltern-Seite fragt beim Neuzeichnen nicht jedes Mal neu
VERSUCHE, VERSUCHE_S = 5, 10 * 60
CODE_S = 9 * 60                     # die Klassenkiste wartet zehn Minuten auf den zweiten Faktor
ZURUECK_TAGE = 14                   # überfällige und erledigte Hausaufgaben für die Eltern
NOTIZ_MAX = 500
BEKANNT_MAX = 300
ID = re.compile(r"[a-f0-9]{1,64}\Z")
COOKIE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}\Z")
COOKIE_WERT = re.compile(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]{1,1000}\Z")
ABGELAUFEN = "Die Anmeldung bei der Klassenkiste ist abgelaufen. Bitte meldet euch auf der Eltern-Seite unter „Online-Angebote → Klassenkiste“ neu an."


class Abgelaufen(ValueError):
    """Die Klassenkiste kennt die Sitzung nicht mehr."""


class Abgelehnt(ValueError):
    """``grund`` ist der Satz, den die Klassenkiste dazu schreibt („Diese Zeit wurde gerade vergeben.“) - leer, wenn sie keinen nennt."""

    def __init__(self, code, grund=""):
        super().__init__("Die Klassenkiste antwortet gerade nicht wie erwartet (%d)." % code)
        self.code, self.grund = code, grund


class Unerreichbar(ValueError):
    """Keine Antwort. Beim Schreiben ist dann offen, ob es noch angekommen ist."""


class _KeineWeiterleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


_OEFFNER = urllib.request.build_opener(_KeineWeiterleitung)


def _basis_ok(basis):
    t = urlsplit(basis or "")
    return bool(t.netloc) and (t.scheme == "https" or (t.scheme == "http" and t.hostname in ("127.0.0.1", "localhost")))


def _neue_cookies(kopfzeilen, alt):
    aus = dict(alt)
    for zeile in kopfzeilen:
        try:
            teile = SimpleCookie(zeile)
        except CookieError:
            continue
        for name, m in teile.items():
            if not COOKIE_NAME.match(name):
                continue
            if m["max-age"] == "0" or m.value in ("", "deleted"):
                aus.pop(name, None)
            elif COOKIE_WERT.match(m.value) and (name in aus or len(aus) < 8):
                aus[name] = m.value
    return aus


def _grund(roh):
    try:
        return schule._t(_dict(json.loads(roh.decode("utf-8"))).get("error"), 200)
    except (ValueError, AttributeError):
        return ""


def anfrage(basis, methode, pfad, cookies, inhalt=None, datei=False):
    """Eine Anfrage an die Klassenkiste -> (Antwort, Cookies danach). Fehlertexte enthalten nie, was gesendet wurde.
    ``datei``: Die Antwort ist ein Anhang und kommt als (Bytes, Typ) zurück."""
    if not _basis_ok(basis) or not pfad.startswith("/api/") or re.search(r"[\s#\\]", pfad):
        raise ValueError("Ungültige Abfrage.")
    kopf = {"Accept": "application/json", "User-Agent": "FernsehFranzi"}
    if cookies:
        kopf["Cookie"] = "; ".join("%s=%s" % x for x in cookies.items())
    roh = None
    if inhalt is not None:
        roh, kopf["Content-Type"] = json.dumps(inhalt).encode("utf-8"), "application/json"
    try:
        with _OEFFNER.open(urllib.request.Request(basis + pfad, data=roh, headers=kopf, method=methode), timeout=ZEIT_S) as a:
            text = a.read((DATEI_MAX if datei else ANTWORT_MAX) + 1)
            typ = a.headers.get_content_type()
            neu = _neue_cookies(a.headers.get_all("Set-Cookie") or [], cookies)
    except urllib.error.HTTPError as fehler:
        code = fehler.code
        try:
            grund = _grund(fehler.read(4096)) if code in (400, 403, 404, 409, 429) else ""
        except (OSError, http.client.HTTPException):
            grund = ""
        fehler.close()
        raise Abgelehnt(code, grund) from None
    except (OSError, http.client.HTTPException):
        raise Unerreichbar("Die Klassenkiste ist gerade nicht erreichbar.") from None
    if datei:
        if len(text) > DATEI_MAX:
            raise ValueError("Dieser Anhang ist zu groß für Telegram. Bitte öffnet ihn in der Klassenkiste.")
        return (text, typ), neu
    try:
        if len(text) > ANTWORT_MAX:
            raise ValueError
        return json.loads(text.decode("utf-8")), neu
    except ValueError:
        raise ValueError("Die Klassenkiste hat unverständlich geantwortet.") from None


def _liste(wert):
    return [x for x in wert if isinstance(x, dict)] if isinstance(wert, list) else []


def _dict(wert):
    return wert if isinstance(wert, dict) else {}


def anhaenge(eintrag):
    return [{"id": str(a["id"]), "name": schule._t(a.get("original_name") or a.get("name"), 80) or "Anhang", "groesse": a.get("size_bytes") or a.get("size") or 0}
            for a in _liste(eintrag.get("attachments")) if ID.match(str(a.get("id") or ""))][:10]


def aufgaben_fuer_eltern(roh, heute):
    """Antwort von /homework/for-child -> offene (auch kürzlich überfällige) und zuletzt erledigte Hausaufgaben."""
    offen, erledigt = [], []
    grenze = heute - timedelta(days=ZURUECK_TAGE)
    for h in _liste(roh):
        if not ID.match(str(h.get("id") or "")) or h.get("class_archived_at"):
            continue
        faellig, fertig = schule._datum(h.get("due_date")), schule._datum(h.get("completed_at"))
        if (fertig or faellig or heute) < grenze:
            continue
        e = {"id": str(h["id"]), "fach": schule._t(h.get("subject"), 60), "titel": schule._t(h.get("title"), 160),
             "text": schule._absatz(h.get("description"), 400), "klasse": schule._t(h.get("class_name"), 60),
             "faellig": faellig.isoformat() if faellig else None, "faellig_text": schule.tag_text(faellig, heute) if faellig else "",
             "ueberfaellig": bool(faellig and faellig < heute and not fertig), "erledigt": bool(h.get("completed_at")),
             "anhaenge": anhaenge(h)}
        if e["erledigt"]:
            e.update(erledigt_am=fertig.isoformat() if fertig else "", erledigt_text=schule.tag_text(fertig, heute) if fertig else "",
                     von="eltern" if h.get("completed_by_user_id") else "kind", von_name=schule._t(h.get("completed_by_name"), 80),
                     notiz=schule._absatz(h.get("note"), NOTIZ_MAX))
        (erledigt if e["erledigt"] else offen).append(e)
    offen.sort(key=lambda h: (h["faellig"] is None, h["faellig"] or ""))
    erledigt.sort(key=lambda h: h["erledigt_am"], reverse=True)
    return {"offen": offen[:40], "erledigt": erledigt[:12]}


def persoenliches(gespraeche, briefe, heute):
    """Ungelesene Direktnachrichten und Elternbriefe ohne Antwort - Absender und kurze Vorschau. ``schluessel`` nur zum Merken."""
    aus = []
    for t in _liste(_dict(gespraeche).get("threads")):
        if t.get("channel") != "dm" or not isinstance(t.get("unread"), int) or t["unread"] < 1:
            continue
        tag = schule._datum(t.get("last_at"))
        aus.append({"art": "nachricht", "von": schule._t(t.get("title"), 80) or "Klassenkiste", "titel": "",
                    "vorschau": "" if t.get("last_from_me") else schule._t(t.get("last_preview"), 100), "anzahl": t["unread"],
                    "zeit": str(t.get("last_at") or ""), "datum_text": schule.tag_text(tag, heute) if tag else "",
                    "ziel": "dm:%s" % t.get("ref_id"), "schluessel": None if t.get("last_from_me") else "dm:%s:%s" % (t.get("ref_id"), t.get("last_at"))})
    for b in _liste(_dict(briefe).get("briefe")):
        if not b.get("offen") or b.get("frist_vorbei"):
            continue
        tag, frist = schule._datum(b.get("created_at")), schule._datum(b.get("frist"))
        aus.append({"art": "brief", "von": schule._t(b.get("schule") or b.get("author_name"), 80) or "Schule", "titel": schule._t(b.get("title"), 120),
                    "vorschau": schule._t(b.get("body"), 100), "anzahl": 1, "zeit": str(b.get("created_at") or ""),
                    "datum_text": schule.tag_text(tag, heute) if tag else "", "frist_text": schule.tag_text(frist, heute) if frist else "",
                    "ziel": "brief:%s" % b.get("id"), "frist": frist.isoformat() if frist else "", "schluessel": "brief:%s" % b.get("id")})
    aus.sort(key=lambda x: x["zeit"], reverse=True)
    return aus[:20]


MELDUNG = {"brief": "Elternbrief von %(von)s: %(titel)s", "frist": "⏳ Der Elternbrief „%(titel)s“ wartet noch auf eure Antwort (bis %(frist_text)s)",
           "nachricht": "Persönliche Nachricht von %(von)s", "krank": "✔ Die Schule hat die Krankmeldung von %(von)s bestätigt"}


def _knopf(x):
    """Die Knopfzeile zu einer Meldung (schulbot.py)."""
    art, _, kennung = x["ziel"].partition(":")
    if art == "krank" or not ID.match(kennung):
        return []
    if art == "brief":
        return [("📄 Lesen: " + x["titel"][:40], "s:ba:" + kennung)]
    return [("💬 Lesen: " + x["von"][:30], "s:na:dm:" + kennung), ("✍️ Antworten", "s:nw:dm:" + kennung)]


def _merkwert(schluessel):
    return hashlib.sha256(schluessel.encode("utf-8")).hexdigest()[:16]


class Klassenkiste:
    """Gehört der Familie (ein Konto für alle Profile). Welches Kind gemeint ist, merkt es sich je Profil."""

    def __init__(self, hub):
        self.hub = hub
        self.pfad = os.path.join(hub.ordner, DATEI)              # bewusst nicht hub._pfad: nicht Sache der aktiven Person
        self._sperre = threading.RLock()                         # nur für den Zustand, nie während einer Anfrage nach außen
        self._holt = threading.Lock()                            # immer nur ein Abruf der persönlichen Nachrichten
        self.z = _dict(daten.lies_json(self.pfad, {}))
        self._nr = 0                                             # zählt Anmeldungen: verspätete Antworten der alten gelten nicht
        self._code = None                                        # wartet auf den zweiten Faktor (nur im Speicher)
        self._versuche = []
        self.post, self.post_zeit, self.post_fehler, self._laeuft = None, None, "", False

    # ------------------------------------------------------------ Zustand
    def _schreiben(self):
        daten.schreibe_json(self.pfad, self.z)                   # mkstemp: von Anfang an 0600
        os.chmod(self.pfad, 0o600)

    def verbunden(self):
        """Sitzung da, und sie gehört zur eingerichteten Klassenkiste (ohne Kachel gilt die Adresse der Anmeldung)."""
        basis = self.hub.klassenkiste_basis()
        return bool(self.z.get("cookies")) and _basis_ok(self.z.get("basis")) and basis in ("", self.z["basis"])

    def _seit(self, pid):
        p = self.hub.profile.ablage.finde(pid)
        return (p or {}).get("angelegt")

    def kind(self, pid):
        """{"id", "name"} des Kindes zu diesem Profil - None ohne Verbindung oder ohne Wahl."""
        k = _dict(self.z.get("kinder")).get(pid)
        if not self.verbunden() or not k or k.get("seit") != self._seit(pid) or not ID.match(str(k.get("id"))):
            return None
        return {"id": k["id"], "name": k["name"]}

    # ------------------------------------------------------------ Anfragen mit der Sitzung
    def _ruf(self, methode, pfad, inhalt=None, datei=False):
        with self._sperre:
            if not self.verbunden():
                raise Abgelaufen(ABGELAUFEN if self.z.get("abgelaufen") else "Ihr seid nicht bei der Klassenkiste angemeldet.")
            nr, basis, cookies = self._nr, self.z["basis"], dict(self.z["cookies"])
        try:
            antwort, neu = anfrage(basis, methode, pfad, cookies, inhalt, datei)
        except Abgelehnt as fehler:
            if fehler.code == 401:
                self._ist_abgelaufen(nr)
                raise Abgelaufen(ABGELAUFEN) from None
            raise
        with self._sperre:
            if nr == self._nr and self.z.get("cookies") and neu != cookies and neu:
                self.z["cookies"] = neu
                self._schreiben()
        return antwort

    def _ist_abgelaufen(self, nr):
        with self._sperre:
            if nr != self._nr or not self.z.get("cookies"):
                return                                            # schon gemeldet oder inzwischen neu angemeldet
            self._nr += 1
            self.z.update(cookies={}, abgelaufen=True)
            self.post = None
            self._schreiben()
        log.info("Klassenkiste: Eltern-Anmeldung abgelaufen.")
        if self.hub.schule.einstellungen()["telegram"]:
            self.hub.telegram.melde_eltern("schule", "🏫 " + ABGELAUFEN)

    # ------------------------------------------------------------ Anmelden und Abmelden
    def _versuch(self):
        with self._sperre:
            jetzt = self.hub.monoton()
            self._versuche = [t for t in self._versuche if jetzt - t < VERSUCHE_S]
            if len(self._versuche) >= VERSUCHE:
                raise ValueError("Zu viele Versuche. Bitte wartet zehn Minuten.")
            self._versuche.append(jetzt)

    @staticmethod
    def _anmelde_fehler(code, falsch):
        if code == 401:
            return falsch
        if code == 403:
            return "Die Klassenkiste lässt dieses Konto gerade nicht hinein. Bitte meldet euch dort einmal direkt an und schaut nach dem Grund."
        if code == 429:
            return "Die Klassenkiste nimmt gerade keine Anmeldung an (zu viele Versuche). Bitte später noch einmal."
        if 300 <= code < 400:
            return "Die Adresse der Klassenkiste leitet auf eine andere Seite weiter. Bitte die Adresse der Kachel „Klassenkiste“ prüfen."
        return "Die Klassenkiste antwortet gerade nicht (%d)." % code

    def anmelden(self, d):
        basis = self.hub.klassenkiste_basis()
        if not basis:
            raise ValueError("Bitte zuerst unter „Apps“ die Kachel „Klassenkiste“ einrichten.")
        email, passwort = d.get("email"), d.get("passwort")
        if not isinstance(email, str) or not isinstance(passwort, str) or not email.strip() or not passwort \
                or len(email) > 254 or len(passwort) > 1000:
            raise ValueError("Bitte E-Mail und Passwort eintragen.")
        self._versuch()
        self._code = None
        try:
            antwort, cookies = anfrage(basis, "POST", "/api/auth/login", {}, {"email": email.strip(), "password": passwort})
        except Abgelehnt as fehler:
            raise ValueError(self._anmelde_fehler(fehler.code, "E-Mail oder Passwort stimmt nicht.")) from None
        if _dict(antwort).get("requires_2fa") is True:
            self._code = {"basis": basis, "cookies": cookies, "bis": self.hub.monoton() + CODE_S}
            return {"code_noetig": True}
        return self._angemeldet(basis, antwort, cookies)

    def code(self, d):
        """Zweiter Schritt: Code aus der App (sechs Ziffern) oder ein Wiederherstellungs-Code."""
        offen = self._code
        if not offen or self.hub.monoton() > offen["bis"]:
            self._code = None
            raise ValueError("Die Anmeldung hat zu lange gedauert. Bitte noch einmal mit E-Mail und Passwort beginnen.")
        wert = d.get("code")
        if not isinstance(wert, str) or not 4 <= len(wert.strip()) <= 60:
            raise ValueError("Bitte den Code eintragen.")
        self._versuch()
        ziffern = re.sub(r"\s", "", wert)
        feld = {"code": ziffern} if re.fullmatch(r"\d{6}", ziffern) else {"recovery_code": wert.strip()}
        try:
            antwort, cookies = anfrage(offen["basis"], "POST", "/api/auth/2fa/verify", offen["cookies"], feld)
        except Abgelehnt as fehler:
            raise ValueError(self._anmelde_fehler(fehler.code, "Der Code stimmt nicht oder wurde schon benutzt.")) from None
        self._code = None
        return self._angemeldet(offen["basis"], antwort, cookies)

    def _angemeldet(self, basis, antwort, cookies):
        antwort = _dict(antwort)
        if not antwort.get("id") or not cookies:
            raise ValueError("Die Klassenkiste hat unverständlich geantwortet.")
        if antwort.get("role") != "parent":
            self._serverseitig_abmelden(basis, cookies)
            raise ValueError("Das ist kein Eltern-Konto. Bitte meldet euch mit dem Eltern-Konto der Klassenkiste an.")
        with self._sperre:
            alt_basis, alt = self.z.get("basis"), self.z.get("cookies")
            self._nr += 1
            self._versuche = []
            # Merkwerte schon gemeldeter Nachrichten beginnen neu: Beim ersten Abruf wird wieder nur gemerkt
            self.z = {"basis": basis, "cookies": cookies, "name": schule._t(antwort.get("name"), 80), "abgelaufen": False,
                      "kinder": _dict(self.z.get("kinder")), "melden": self.z.get("melden") is not False, "bekannt": None}
            self.post, self.post_zeit, self.post_fehler = None, None, ""
            self._schreiben()
        log.info("Klassenkiste: Eltern-Konto verbunden.")
        if alt and _basis_ok(alt_basis):
            self._serverseitig_abmelden(alt_basis, alt)
        try:
            self._zuordnung_pruefen(self.kinder())
        except ValueError:
            pass                                                  # die Eltern-Seite fragt gleich noch einmal
        self.hub.schule.neu_beginnen()
        self.hub.telegram.menue_erneuern()                        # 9.0.5: Befehle der Klassenkiste ins Menü der Eltern
        return self.konto()

    def _zuordnung_pruefen(self, kinder):
        """Fremde Zuordnungen (anderes Konto) fallen weg. Ein Kind und ein Profil: Da gibt es nichts zu wählen."""
        profile = [p["id"] for p in self.hub.profile.ablage.v["profile"]]
        da = {k["id"]: k["name"] for k in kinder}
        with self._sperre:
            alt = _dict(self.z.get("kinder"))
            neu = {p: dict(k, name=da[k["id"]]) for p, k in alt.items() if p in profile and _dict(k).get("id") in da}
            if len(kinder) == 1 and len(profile) == 1 and not neu:
                neu = {profile[0]: {"id": kinder[0]["id"], "name": kinder[0]["name"], "seit": self._seit(profile[0])}}
            if neu != alt:
                self.z["kinder"] = neu
                self._schreiben()

    @staticmethod
    def _serverseitig_abmelden(basis, cookies):
        try:
            anfrage(basis, "POST", "/api/auth/logout", cookies, {})
            return True
        except ValueError:
            return False

    def abmelden(self):
        with self._sperre:
            basis, cookies = self.z.get("basis"), self.z.get("cookies")
            self._nr += 1
            self._code, self.z = None, {}
            self.post, self.post_zeit, self.post_fehler = None, None, ""
            try:
                os.unlink(self.pfad)
            except FileNotFoundError:
                pass
        self.hub.schule.neu_beginnen()
        self.hub.telegram.menue_erneuern()
        dort = self._serverseitig_abmelden(basis, cookies) if cookies and _basis_ok(basis) else True
        log.info("Klassenkiste: Eltern-Konto abgemeldet%s.", "" if dort else " (nur hier, die Klassenkiste war nicht erreichbar)")
        return dict(self.konto(), dort=dort)

    # ------------------------------------------------------------ Kinder und Schule (Eltern-Wege)
    def kinder(self):
        aus = []
        for k in _liste(self._ruf("GET", "/api/parent/children")):
            if ID.match(str(k.get("id") or "")):
                klassen = [c for c in _liste(k.get("classes")) if c.get("id") and not c.get("archived_at")]
                aus.append({"id": k["id"], "name": schule._t(k.get("name"), 80), "klassen": [str(c["id"]) for c in klassen],
                            "klasse": ", ".join(schule._t(c.get("name"), 40) for c in klassen if c.get("name")),
                            "krank_geht": any(c.get("absences_enabled", 1) for c in klassen),         # 9.0.5
                            "sekretariat": any(c.get("school_copy") for c in klassen)})
        return aus

    def kind_waehlen(self, kennung):
        pid = self.hub.profile.ablage.aktiv_id
        kind = next((k for k in self.kinder() if k["id"] == kennung), None)
        if kennung and not kind:
            raise ValueError("Dieses Kind gehört nicht zu eurem Konto.")
        with self._sperre:
            alle = dict(_dict(self.z.get("kinder")))
            alle.pop(pid, None)
            if kind:
                alle[pid] = {"id": kind["id"], "name": kind["name"], "seit": self._seit(pid)}
            self.z["kinder"] = alle
            self._schreiben()
        self.hub.schule.neu_beginnen()
        return self.konto()

    def _aufgaben_roh(self, kind_id):
        try:
            return self._ruf("GET", "/api/homework/for-child/%s" % kind_id)
        except Abgelehnt as fehler:
            if fehler.code in (403, 404):
                raise ValueError("Dieses Kind gehört nicht mehr zu eurem Klassenkiste-Konto. Bitte wählt es neu.") from None
            raise

    def schuldaten(self, kind, heute, morgen):
        """Rohdaten für schule.py, schon auf dieses Kind beschränkt. Nichts Persönliches der Eltern dabei. None: Sitzung abgelaufen."""
        try:
            return self._schuldaten(kind, heute, morgen)
        except Abgelaufen:
            return None

    def _schuldaten(self, kind, heute, morgen):
        klassen = next((set(k["klassen"]) for k in self.kinder() if k["id"] == kind["id"]), None)
        if klassen is None:
            raise ValueError("Dieses Kind gehört nicht mehr zu eurem Klassenkiste-Konto. Bitte wählt es neu.")
        aufgaben = _liste(self._aufgaben_roh(kind["id"]))
        post = [m for m in _liste(self._ruf("GET", "/api/messages"))
                if m.get("class_id") in klassen and m.get("target_student_id") in (None, "", kind["id"])]
        termine = [e for e in _liste(_dict(self._ruf("GET", "/api/overview")).get("next_events"))
                   if e.get("class_id") in klassen or (not e.get("class_id") and e.get("von_schule"))]

        def plan(tag):
            p = _dict(self._ruf("GET", "/api/timetable?week=%s" % tag.isoformat()))
            return dict(p, classes=[k for k in _liste(p.get("classes")) if k.get("class_id") in klassen])
        plan_heute = plan(heute) if heute.weekday() < 5 else {}
        gleiche = bool(plan_heute) and morgen and morgen.isocalendar()[:2] == heute.isocalendar()[:2]
        return {"aufgaben": aufgaben, "nachrichten": post, "termine": termine, "plan_heute": plan_heute,
                "plan_morgen": plan_heute if gleiche else plan(morgen) if morgen else {}}

    # ------------------------------------------------------------ Eltern-Seite
    def konto(self):
        """Stand ohne Abruf nach außen - ohne Sitzung, ohne E-Mail."""
        an = self.verbunden()
        return {"verbunden": an, "abgelaufen": bool(self.z.get("abgelaufen")), "name": self.z.get("name", "") if an else "",
                "eingerichtet": bool(self.hub.klassenkiste_basis()), "melden": self.z.get("melden") is not False,
                "adresse": self.z["basis"] if an else "", "kind": self.kind(self.hub.profile.ablage.aktiv_id)}

    def fuer_eltern(self):
        """Alles für die Karte. Klemmt ein Teil, stehen die anderen trotzdem da."""
        if not self.verbunden():
            return self.konto()
        aus, fehler = {}, ""
        try:
            kinder = self.kinder()
            self._zuordnung_pruefen(kinder)
            kind = self.kind(self.hub.profile.ablage.aktiv_id)
            aus = {"kinder": [{"id": k["id"], "name": k["name"]} for k in kinder],
                   "aufgaben": aufgaben_fuer_eltern(self._aufgaben_roh(kind["id"]), self.hub.uhr().date()) if kind else None}
        except Abgelaufen:
            return self.konto()
        except ValueError as f:
            fehler = str(f)
        if self.post_zeit is None or self.post_fehler or self.hub.monoton() - self.post_zeit > FRISCH_S:
            self._post_holen()
        aus["post"] = [{k: v for k, v in x.items() if k not in ("schluessel", "zeit", "frist")} for x in self.post or []]
        return dict(self.konto(), **aus, fehler=fehler or self.post_fehler)

    def melden_setzen(self, an):
        with self._sperre:
            if not self.verbunden():
                raise ValueError("Ihr seid nicht bei der Klassenkiste angemeldet.")
            self.z["melden"] = bool(an)
            self._schreiben()
        return self.konto()

    def bestaetigen(self, d, kind=None):
        """Hausaufgabe als Eltern bestätigen oder zurücknehmen. Vorher wird der Stand neu gelesen.
        9.0.5: ``kind`` {"id"} - Telegram kennt das Kind schon, dort zählt nicht, wer gerade schaut."""
        kind = kind or self.kind(self.hub.profile.ablage.aktiv_id)
        if not kind:
            raise ValueError("Bitte zuerst euer Kind auswählen.")
        kennung, notiz = str(d.get("id") or ""), d.get("notiz") or ""
        if not ID.match(kennung) or not isinstance(notiz, str):
            raise ValueError("Diese Hausaufgabe gibt es nicht.")
        if len(notiz.strip()) > NOTIZ_MAX:
            raise ValueError("Die Notiz ist zu lang (höchstens %d Zeichen)." % NOTIZ_MAX)
        h = next((h for h in _liste(self._aufgaben_roh(kind["id"])) if h.get("id") == kennung), None)
        if not h:
            raise ValueError("Diese Hausaufgabe gibt es nicht mehr.")
        weg = "/api/homework/%s/complete" % kennung
        if d.get("an") is False:
            if h.get("completed_at"):
                self._ruf("DELETE", "%s?student_id=%s" % (weg, kind["id"]))
        else:
            inhalt = {"student_id": kind["id"]}
            notiz = notiz.strip() or str(h.get("note") or "")     # ohne Notiz würde die Klassenkiste eine vorhandene leeren
            if notiz:
                inhalt["note"] = notiz
            vom_kind = bool(h.get("completed_at")) and not h.get("completed_by_user_id")
            if vom_kind:
                # Ein vorhandener Haken behält in der Klassenkiste seinen Urheber. Erst ohne ihn zählt die Bestätigung der Eltern.
                self._ruf("DELETE", "%s?student_id=%s" % (weg, kind["id"]))
            try:
                self._ruf("POST", weg, inhalt)
            except ValueError as fehler:
                if not vom_kind:
                    raise
                raise ValueError("Das Bestätigen hat nicht geklappt, und der Haken eures Kindes ist gerade weg. Bitte tippt noch "
                                 "einmal auf „Bestätigen“. (%s)" % fehler) from None
        aufgaben = aufgaben_fuer_eltern(self._aufgaben_roh(kind["id"]), self.hub.uhr().date())
        self.hub.schule.bald_holen()
        return {"aufgaben": aufgaben}

    # ------------------------------------------------------------ Persönliche Nachrichten
    def _post_holen(self):
        """Ungelesenes holen und Neues einmal melden. Beim ersten Abruf nur merken."""
        with self._holt:
            nr, fehler = self._nr, ""
            try:
                neu = persoenliches(self._ruf("GET", "/api/messenger/threads"), self._ruf("GET", "/api/briefe"), self.hub.uhr().date())
                dazu = self._erinnern(neu) + self._krank_bestaetigt()
            except ValueError as f:
                neu, fehler = None, str(f)
            with self._sperre:
                if nr != self._nr:
                    return
                self.post_zeit, self.post_fehler = self.hub.monoton(), fehler
                if neu is None:
                    return
                self.post = neu
                alt = self.z.get("bekannt")
                jetzt = {_merkwert(x["schluessel"]): x for x in dazu + neu if x["schluessel"]}
                frisch = [x for m, x in jetzt.items() if m not in alt] if isinstance(alt, list) else []
                ganz_neu = {x["ziel"] for x in frisch if x["art"] == "brief"}         # kommt er erst jetzt, steht die Frist schon dabei
                frisch = [x for x in frisch if x["art"] != "frist" or x["ziel"] not in ganz_neu]
                merken = (list(jetzt) + [m for m in alt or [] if m not in jetzt])[:BEKANNT_MAX]
                if merken != alt:
                    self.z["bekannt"] = merken
                    self._schreiben()
                melden = self.z.get("melden") is not False
        if frisch and melden and self.hub.schule.einstellungen()["telegram"]:
            # nur Absender und Betreff eines Briefs: Den Inhalt zeigt der Bot erst, wenn jemand ihn öffnet
            texte = [MELDUNG[x["art"]] % x for x in frisch[:5]]
            if len(frisch) > 5:
                texte.append("und %d weitere" % (len(frisch) - 5))
            self.hub.telegram.melde_eltern("schule", "💌 Klassenkiste: " + " · ".join(texte), knoepfe=[z for z in map(_knopf, frisch[:5]) if z])

    @staticmethod
    def _erinnern(neu):
        """9.0.5: Ein Elternbrief wartet noch und die Frist endet heute oder morgen - einmal daran erinnern."""
        return [dict(x, art="frist", schluessel="frist:" + x["ziel"]) for x in neu if x["art"] == "brief" and x["frist_text"] in ("heute", "morgen")]

    def _krank_bestaetigt(self):
        """9.0.5: Die Lehrkraft hat eine Krankmeldung bestätigt. Ist das Modul aus oder klemmt es, fehlt nur diese Meldung."""
        heute, aus = self.hub.uhr().date(), []
        try:
            for a in _liste(self._ruf("GET", "/api/absences/mine")):
                tag = schule._datum(a.get("confirmed_at"))
                if tag and tag >= heute - timedelta(days=2) and a.get("id"):
                    aus.append({"art": "krank", "von": schule._t(a.get("student_name"), 80), "titel": "", "ziel": "krank", "schluessel": "krank:%s" % a["id"]})
        except Abgelaufen:
            raise
        except ValueError:
            pass
        return aus

    def tick(self, gleich=False):
        """Alle 15 Minuten nach persönlichen Nachrichten sehen. Das hält auch die Sitzung wach."""
        if not self.verbunden() or self._laeuft:
            return
        if self.post_zeit is not None and self.hub.monoton() - self.post_zeit < (FEHLER_S if self.post_fehler else POST_S):
            return

        def lauf():
            try:
                self._post_holen()
            except Exception:   # noqa: BLE001 - darf den Takt nie stören
                log.exception("Klassenkiste")
            finally:
                self._laeuft = False
        self._laeuft = True
        if gleich:
            lauf()
        else:
            threading.Thread(target=lauf, daemon=True, name="klassenkiste").start()
