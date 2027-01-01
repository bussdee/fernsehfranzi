"""FernsehFranzi 9.1.2 - Abzeichen in Retro-Spielen (RetroAchievements, retroachievements.org). Ab Werk aus.

RetroArch bringt die Abzeichen selbst mit; hier geht es um Anmeldung und Anzeige:
  * Eltern tragen auf ihrer Seite Name und Passwort eines eigenen RetroAchievements-Kontos ein. Das Passwort geht genau einmal
    an retroachievements.org und wird nirgends gespeichert; zurück kommt ein Anmelde-Schlüssel (Token).
  * ``system/retro-vorher`` trägt Name und Token vor jedem Spielstart in retroarch.cfg ein (und beim Abmelden wieder aus).
  * Für die Kinderseite „Meine Abzeichen“ holt der Server mit dem Web-API-Schlüssel des Kontos die Liste, höchstens alle
    ALLE_S Sekunden und nur, wenn jemand den Bereich öffnet. Bilder liegen danach auf dem Gerät.

Dateien im Datenordner (alle nicht in der Sicherung):
  retro-abzeichen.json         aktiv, name, token, webkey (nur der Server liest sie; nie an Browser oder Protokoll)
  retro-abzeichen-liste.json   geholte Abzeichen
  retro-abzeichen/             Bilder
Hinausgehen: Konto-Name, Schlüssel und - von RetroArch - welches Spiel läuft und welche Abzeichen es gab.
"""
import json
import logging
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import daten as daten_mod

log = logging.getLogger("fernsehfranzi.abzeichen")

DATEI, LISTE, ORDNER = "retro-abzeichen.json", "retro-abzeichen-liste.json", "retro-abzeichen"
SEITE, BILDER = "https://retroachievements.org", "https://media.retroachievements.org"
KENNUNG = "FernsehFranzi/9 (Kinderfernseher, privat)"
NAME, TOKEN, WEBKEY = re.compile(r"[A-Za-z0-9_-]{2,40}"), re.compile(r"[A-Za-z0-9]{8,64}"), re.compile(r"[A-Za-z0-9]{16,64}")
BILD = re.compile(r"/(?:Badge|Images)/([0-9]{1,9})\.png")
ALLE_S, ERSTER_RUECKBLICK_MIN, MAX, BILDER_JE, BILD_MAX = 600, 365 * 24 * 60, 500, 60, 200 * 1024
ANTWORT_MAX = 2 * 1024 * 1024


def _text(wert, laenge):
    return "".join(z for z in str(wert or "") if z.isprintable())[:laenge].strip()


def _zahl(wert):
    try:
        return max(0, int(wert))
    except (TypeError, ValueError):
        return 0


class Abzeichen:
    def __init__(self, ordner, oeffne=urllib.request.urlopen, jetzt=time.time):
        self.ordner, self.oeffne, self.jetzt = ordner, oeffne, jetzt
        self._sperre = threading.Lock()                   # schützt die Dateien
        self._holt = threading.Lock()                     # höchstens ein Abruf gleichzeitig
        self.fehler, self.versucht = "", 0
        self.bei_neuen = lambda neue, anzahl: None         # 9.3: Diamanten und Andenken (kern.retro_abzeichen_neu)

    # -------------------------------------------------------------- Dateien
    def _pfad(self, name):
        return os.path.join(self.ordner, name)

    def wahl(self):
        w = daten_mod.lies_json(self._pfad(DATEI), {})
        w = w if isinstance(w, dict) else {}
        return {"aktiv": w.get("aktiv") is True, "name": str(w.get("name") or ""), "token": str(w.get("token") or ""), "webkey": str(w.get("webkey") or "")}

    def _schreibe_wahl(self, **neu):
        with self._sperre:
            daten_mod.schreibe_json(self._pfad(DATEI), dict(self.wahl(), **neu))       # Rechte 0600

    def _liste(self):
        d = daten_mod.lies_json(self._pfad(LISTE), {})
        return d if isinstance(d, dict) else {}

    # -------------------------------------------------------------- Netz (Adressen mit Schlüssel nie protokollieren)
    def _json(self, anfrage):
        with self.oeffne(anfrage, timeout=20) as a:
            return json.loads(a.read(ANTWORT_MAX).decode("utf-8"))

    def _api(self, name, webkey, **werte):
        ziel = "%s/API/%s.php?%s" % (SEITE, name, urllib.parse.urlencode(dict(werte, y=webkey)))
        return self._json(urllib.request.Request(ziel, headers={"User-Agent": KENNUNG, "Accept": "application/json"}))

    # -------------------------------------------------------------- Eltern
    def eltern(self):
        w, d = self.wahl(), self._liste()
        return {"aktiv": w["aktiv"], "name": w["name"], "angemeldet": bool(w["token"]), "schluessel": bool(w["webkey"]),
                "anzahl": len(d.get("abzeichen") or []), "stand": d.get("stand") or 0, "fehler": self.fehler}

    def aendern(self, d):
        art = d.get("art")
        if art == "anmelden":
            self._anmelden(str(d.get("name") or "").strip(), d.get("passwort"))
        elif art == "an":
            if d.get("an") and not self.wahl()["token"]:
                raise ValueError("Bitte zuerst anmelden.")
            self._schreibe_wahl(aktiv=d.get("an") is True)
        elif art == "schluessel":
            self._webkey(str(d.get("schluessel") or "").strip())
        elif art == "abmelden":
            self._schreibe_wahl(aktiv=False, name="", token="", webkey="")
            with self._sperre:
                if os.path.exists(self._pfad(LISTE)):
                    os.unlink(self._pfad(LISTE))
                shutil.rmtree(self._pfad(ORDNER), ignore_errors=True)
            self.fehler, self.versucht = "", 0
            log.info("Abzeichen: Konto abgemeldet.")
        else:
            raise ValueError("Unbekannte Angabe.")
        return self.eltern()

    def _anmelden(self, name, passwort):
        if not NAME.fullmatch(name):
            raise ValueError("Der Benutzername besteht aus Buchstaben und Ziffern.")
        if not isinstance(passwort, str) or not 1 <= len(passwort) <= 255:
            raise ValueError("Bitte das Passwort eintragen.")
        koerper = urllib.parse.urlencode({"r": "login2", "u": name, "p": passwort}).encode("utf-8")
        try:
            a = self._json(urllib.request.Request(SEITE + "/dorequest.php", data=koerper, headers={"User-Agent": KENNUNG}))
        except urllib.error.HTTPError as f:
            if f.code in (401, 403):
                raise ValueError("RetroAchievements hat die Anmeldung abgelehnt. Stimmen Name und Passwort, und ist die E-Mail-Adresse dort bestätigt?") from None
            raise ValueError("RetroAchievements antwortet gerade nicht (Fehler %d). Bitte später noch einmal." % f.code) from None
        except (OSError, ValueError):
            raise ValueError("RetroAchievements ist gerade nicht erreichbar. Bitte später noch einmal.") from None
        a = a if isinstance(a, dict) else {}
        token, wer = str(a.get("Token") or ""), str(a.get("User") or name)
        if a.get("Success") is not True or not TOKEN.fullmatch(token) or not NAME.fullmatch(wer):
            raise ValueError("Die Anmeldung hat nicht geklappt. Stimmen Name und Passwort?")
        self._schreibe_wahl(aktiv=True, name=wer, token=token)
        self.fehler, self.versucht = "", 0
        log.info("Abzeichen: Konto angemeldet.")

    def _webkey(self, schluessel):
        if not schluessel:
            self._schreibe_wahl(webkey="")
            return
        if not WEBKEY.fullmatch(schluessel):
            raise ValueError("Der Web-API-Schlüssel sieht nicht richtig aus (nur Buchstaben und Ziffern).")
        w = self.wahl()
        if not w["name"]:
            raise ValueError("Bitte zuerst anmelden.")
        try:
            antwort = self._api("API_GetUserRecentAchievements", schluessel, u=w["name"], m=60)
        except urllib.error.HTTPError as f:
            raise ValueError("RetroAchievements lehnt diesen Schlüssel ab." if f.code in (401, 403)
                             else "RetroAchievements antwortet gerade nicht (Fehler %d)." % f.code) from None
        except (OSError, ValueError):
            raise ValueError("RetroAchievements ist gerade nicht erreichbar. Bitte später noch einmal.") from None
        if not isinstance(antwort, list):
            raise ValueError("RetroAchievements lehnt diesen Schlüssel ab.")
        self._schreibe_wahl(webkey=schluessel)
        self.versucht = 0

    # -------------------------------------------------------------- Holen
    def anstossen(self):
        """Holt im Hintergrund Neues, wenn der letzte Versuch lange genug her ist."""
        w = self.wahl()
        if not (w["aktiv"] and w["token"] and w["webkey"]) or self.jetzt() - self.versucht < ALLE_S:
            return False
        self.versucht = self.jetzt()
        threading.Thread(target=self.holen, name="abzeichen", daemon=True).start()
        return True

    def holen(self):
        if not self._holt.acquire(blocking=False):
            return
        try:
            self._holen()
            self.fehler = ""
        except urllib.error.HTTPError as f:
            self.fehler = "Der Web-API-Schlüssel gilt nicht mehr." if f.code in (401, 403) else "RetroAchievements antwortet mit Fehler %d." % f.code
        except (OSError, ValueError, TypeError, AttributeError) as f:
            self.fehler = "RetroAchievements war nicht erreichbar."
            log.info("Abzeichen nicht geholt: %s", type(f).__name__)     # nie den Text: darin könnte die Adresse mit Schlüssel stehen
        finally:
            self._holt.release()

    def _holen(self):
        w, alt = self.wahl(), self._liste()
        jetzt = int(self.jetzt())
        minuten = min(ERSTER_RUECKBLICK_MIN, (jetzt - _zahl(alt.get("stand"))) // 60 + 1440)       # ein Tag Überlappung
        neu = self._api("API_GetUserRecentAchievements", w["webkey"], u=w["name"], m=minuten)
        stand = self._api("API_GetUserCompletionProgress", w["webkey"], u=w["name"], c=200)
        if not isinstance(neu, list) or not isinstance(stand, dict):
            raise ValueError("unerwartete Antwort")
        alle = {a["id"]: a for a in alt.get("abzeichen") or []}
        for a in neu:
            nr, bild = _zahl(a.get("AchievementID")), BILD.fullmatch(str(a.get("BadgeURL") or ""))
            if nr:
                alle[nr] = {"id": nr, "titel": _text(a.get("Title"), 80), "text": _text(a.get("Description"), 200), "punkte": _zahl(a.get("Points")),
                            "bild": bild.group(1) if bild else "", "spiel": _text(a.get("GameTitle"), 80), "datum": _text(a.get("Date"), 19)}
        abzeichen = sorted(alle.values(), key=lambda a: a["datum"], reverse=True)[:MAX]
        spiele = [{"name": _text(s.get("Title"), 80), "konsole": _text(s.get("ConsoleName"), 40), "hat": _zahl(s.get("NumAwarded")), "von": _zahl(s.get("MaxPossible"))}
                  for s in stand.get("Results") or [] if _zahl(s.get("NumAwarded"))]
        with self._sperre:
            if self.wahl()["name"] != w["name"]:
                return                                    # inzwischen abgemeldet
            daten_mod.schreibe_json(self._pfad(LISTE), {"stand": jetzt, "abzeichen": abzeichen, "spiele": spiele})
        self._bilder_holen(abzeichen)
        if alt.get("stand"):                              # der erste Abruf holt nur nach, was es vorher schon gab
            bekannt = {a["id"] for a in alt.get("abzeichen") or []}
            self.bei_neuen([a for a in abzeichen if a["id"] not in bekannt], len(abzeichen))
        else:
            self.bei_neuen([], len(abzeichen))

    def _bilder_holen(self, abzeichen):
        os.makedirs(self._pfad(ORDNER), exist_ok=True)
        fehlt = [a["bild"] for a in abzeichen if a["bild"] and not os.path.exists(self._bildpfad(a["bild"]))]
        for nr in list(dict.fromkeys(fehlt))[:BILDER_JE]:
            with self.oeffne(urllib.request.Request("%s/Badge/%s.png" % (BILDER, nr), headers={"User-Agent": KENNUNG}), timeout=20) as a:
                roh = a.read(BILD_MAX + 1)
            if roh[:8] == b"\x89PNG\r\n\x1a\n" and len(roh) <= BILD_MAX:
                with open(self._bildpfad(nr) + ".neu", "wb") as f:
                    f.write(roh)
                os.replace(self._bildpfad(nr) + ".neu", self._bildpfad(nr))

    def _bildpfad(self, nr):
        return os.path.join(self._pfad(ORDNER), nr + ".png")

    # -------------------------------------------------------------- Fernseher
    def kurz(self):
        """Für den Retro-Bereich: None = Kachel „Meine Abzeichen“ nicht zeigen."""
        w = self.wahl()
        if not (w["aktiv"] and w["token"]):
            return None
        self.anstossen()
        return {"anzahl": len(self._liste().get("abzeichen") or [])}

    def letzte(self, n=30):
        """9.3: für die Eltern - die neuesten Abzeichen, ohne Bilder."""
        return [{k: a[k] for k in ("titel", "text", "punkte", "spiel", "datum")} for a in (self._liste().get("abzeichen") or [])[:n]]

    def fuer_tv(self):
        if self.kurz() is None:
            raise ValueError("Die Abzeichen sind ausgeschaltet.")
        d = self._liste()
        return {"abzeichen": [dict(a, bild=a["bild"] if a["bild"] and os.path.exists(self._bildpfad(a["bild"])) else "") for a in d.get("abzeichen") or []],
                "spiele": d.get("spiele") or [], "liste_da": bool(self.wahl()["webkey"])}

    def bild(self, nr):
        if not re.fullmatch(r"[0-9]{1,9}", nr or "") or not os.path.isfile(self._bildpfad(nr)):
            return None
        return self._bildpfad(nr), "image/png"
