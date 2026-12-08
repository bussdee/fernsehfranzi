"""FernsehFranzi 4.0 - Telegram: Nachrichten der Familie ans TV, das Kind antwortet mit vorbereiteten Texten.

Einstellungen (einstellungen.json, Feld "telegram"; der Token steht nur auf dem Gerät, nie im Repo):
    {"aktiv": true, "token": "123:ABC…", "chats": [{"id": 123456, "name": "Papa"}],
     "antworten": ["👍 Okay!", "Komme gleich!", …], "eigene_texte": true}
4.1: Mit "eigene_texte" darf das Kind auch selbst getippte Texte schicken (Tastatur, höchstens 300 Zeichen).
Nur Nachrichten aus erlaubten Chats kommen an. Unbekannte Chats werden gemerkt (Eltern-Seite: „Erlauben“).
Abgerufen wird per Long-Polling (getUpdates) in einem eigenen Thread - keine offene Tür nach außen.

4.3: Kontakte mit Grenzen. Je Chat: "symbol" (Emoji am TV), "eltern" (darf alles), "darf_schreiben" (das Kind kann
diesem Kontakt schreiben), "eigene_texte" (frei getippte Texte an ihn), "nur_freizeit" (seine Nachrichten warten in
Sperrzeiten, bis die Sperrzeit vorbei ist). Alte Einträge ohne diese Felder sind Eltern (so waren sie gemeint).
Neue Kontakte legt die Eltern-Seite streng an (empfangen ja, schreiben aus). Ein- und ausgehende Nachrichten stehen je
Kontakt im Verlauf (telegram-verlauf.json, die letzten 50 je Kontakt, höchstens 30 Tage) - die Eltern lesen mit.
Der Verlauf ist nicht in der Sicherung.

8.0.18: Messenger für Freunde. Zähler „x / y heute“ (gespeichert, Eltern stellen y ein, /mehr 20 gibt mehr), Mitlesen je
Freund ("mitlesen", ab Werk aus - die Eltern-Seite warnt beim Einschalten), /stumm Name [heute|2h|30m] schaltet das
Mitlesen eines Freundes zeitweise stumm, /laut Name wieder an. Freunde-Nachrichten öffnen am
Fernseher kein Fenster mehr, sie stehen als Gespräch im Messenger (ungelesen gezählt). Das Kind kann Sprachnachrichten
und ein Bild vom Fernseher schicken.

4.4: Fotos, Sprachnachrichten, Musik und kurze Videos kommen ans TV (Recht je Kontakt "medien"; Eltern dürfen immer).
Gespeichert in <daten>/medien/, nach MEDIEN_TAGE Tagen (und über MEDIEN_MAX_MB) löscht der Pi sie selbst. Was das
Kind ins Album übernimmt, wandert nach <daten>/album/ und bleibt (zählt zum Speicherplatz des Kindes).
"""
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import timedelta

from . import daten as daten_mod, klaenge, zeitkonto

log = logging.getLogger("fernsehfranzi.telegram")

BASIS = "https://api.telegram.org"          # Tests setzen hier eine Attrappe ein
VORGABE = {"aktiv": False, "token": "", "chats": [], "antworten": [
    "👍 Okay!", "Komme gleich!", "Bin fertig!", "Ich hab dich lieb ❤️", "Kannst du kurz kommen?", "Gute Nacht 🌙"],
    "eigene_texte": True, "bericht_uhr": "19:30", "sperrzeit_still": True,
    "senden_pro_tag": 60, "gruppen": []}                              # 8.0.18 · 8.0.57: Gruppen (z. B. Oma + Opa)
GRUPPEN_MAX = 5
EIGENER_TEXT_MAX = 300
VERSTECKT = "••••••••"                       # so zeigt die Eltern-Seite einen gesetzten Token
SENDEN_ABSTAND_S = 5                         # 8.0.18: für Gespräche mit Freunden kürzer (vorher 10)
SENDEN_PRO_TAG = 60                          # Vorgabe; die Eltern stellen 10 bis 300 ein (vorher fest 40)
SPRACHE_MAX = 2 * 1024 * 1024                # Sprachnachricht vom Fernseher (etwa 2 Minuten)
KONTAKT_FELDER = {"id", "name", "symbol", "eltern", "darf_schreiben", "eigene_texte", "nur_freizeit", "medien", "meldungen",
                  "klang", "mitlesen"}    # 5.2: eigener Klang je Kontakt · 8.0.18: Mitlesen
KONTAKT_ALT = {"symbol": "💬", "eltern": True, "darf_schreiben": True, "eigene_texte": True, "nur_freizeit": False,
               "medien": True}
KONTAKT_NEU = {"symbol": "💬", "eltern": False, "darf_schreiben": False, "eigene_texte": False, "nur_freizeit": True,
               "medien": False}
MELDUNG_ARTEN = {"zeit": "Spielzeit aufgebraucht, Sperrzeit beginnt", "freunde": "Nachrichten mit Freunden",
                 "gutschein": "Gutschein eingelöst", "wecker": "Wecker ausgeschaltet", "gelesen": "Nachricht gelesen",
                 "bericht": "Tagesbericht am Abend", "schule": "Klassenkiste: Neues und Morgen-Check",
                 "meintag": "Mein Tag: Liste geschafft, Aufgabe erledigt (mit /ja · /nein)",
                 "hilfe": "Hilfe-Knopf am Fernseher (wichtig – besser anlassen)",
                 "fragen": "Mama/Papa fragen: gesperrte Seite (mit /erlauben · /ablehnen)",
                 "pin": "Falsche Eltern-PIN (wichtig – besser anlassen)"}
MEDIEN_TAGE = 7
MEDIEN_MAX_MB = 200
DATEI_MAX = 20 * 1024 * 1024                 # mehr gibt die Bot-Schnittstelle ohnehin nicht heraus
MEDIUM_NAME = re.compile(r"m[0-9]{10}-[a-z0-9]{6}\.(jpg|ogg|mp3|mp4|m4a)\Z")
MEDIEN_TEXT = {"foto": "📷 Foto", "sprache": "🎙️ Sprachnachricht", "musik": "🎵 Musik", "video": "🎬 Video"}
VERLAUF_MAX = 50
VERLAUF_TAGE = 30


def kontakt(c):
    """Ein Chat mit allen Feldern. Fehlt "eltern", ist es ein Eintrag von vor 4.3 = Eltern."""
    voll = dict(KONTAKT_ALT if "eltern" not in c else KONTAKT_NEU)
    voll.update(c)
    return voll


def einstellungen(gespeichert):
    t = dict(VORGABE)
    t.update(gespeichert or {})
    t["chats"] = [kontakt(c) for c in t["chats"] if isinstance(c, dict)] if isinstance(t["chats"], list) else t["chats"]
    return t


def pruefe(t):
    if not isinstance(t, dict) or set(t) - set(VORGABE):
        raise ValueError("Telegram: unbekannte Felder.")
    t = einstellungen(t)
    if not isinstance(t["aktiv"], bool):
        raise ValueError("Telegram: an/aus muss ja/nein sein.")
    if t["token"] and (not isinstance(t["token"], str) or ":" not in t["token"] or len(t["token"]) > 100):
        raise ValueError("Telegram: Der Bot-Token sieht nicht richtig aus (Zahl:Buchstaben von @BotFather).")
    if not isinstance(t["bericht_uhr"], str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", t["bericht_uhr"]):
        raise ValueError("Telegram: Uhrzeit des Tagesberichts als HH:MM.")
    if not isinstance(t["sperrzeit_still"], bool):
        raise ValueError("Telegram: „in Sperrzeiten ohne Ton“ muss ja/nein sein.")
    if not isinstance(t["eigene_texte"], bool):
        raise ValueError("Telegram: eigene Texte muss ja/nein sein.")
    if not isinstance(t["senden_pro_tag"], int) or isinstance(t["senden_pro_tag"], bool) or not 10 <= t["senden_pro_tag"] <= 300:
        raise ValueError("Telegram: Nachrichten am Tag 10 bis 300.")
    if t["aktiv"] and not t["token"]:
        raise ValueError("Telegram: Bitte zuerst den Bot-Token eintragen.")
    if not isinstance(t["chats"], list) or len(t["chats"]) > 10:
        raise ValueError("Telegram: höchstens 10 Chats.")
    for c in t["chats"]:
        if not isinstance(c, dict) or not isinstance(c.get("id"), int) or not str(c.get("name", "")).strip() \
                or len(str(c["name"])) > 30:
            raise ValueError("Telegram: Chat braucht eine Nummer und einen Namen.")
        if set(c) - KONTAKT_FELDER:
            raise ValueError("Telegram: unbekannte Felder bei %s." % str(c["name"])[:30])
        if not all(isinstance(c[f], bool) for f in ("eltern", "darf_schreiben", "eigene_texte", "nur_freizeit", "medien")):
            raise ValueError("Telegram: Die Schalter bei %s müssen ja/nein sein." % c["name"])
        if "meldungen" in c and (not isinstance(c["meldungen"], dict) or set(c["meldungen"]) - set(MELDUNG_ARTEN) or
                                 not all(isinstance(v, bool) for v in c["meldungen"].values())):
            raise ValueError("Telegram: Meldungen bei %s sind ungültig." % c["name"])
        if not isinstance(c.get("mitlesen", False), bool):
            raise ValueError("Telegram: Mitlesen bei %s ungültig." % c["name"])
        if not klaenge.gueltig(c.get("klang")):
            raise ValueError("Telegram: unbekannter Klang bei %s." % c["name"])
        if not isinstance(c["symbol"], str) or not c["symbol"].strip() or len(c["symbol"]) > 8:
            raise ValueError("Telegram: Symbol bei %s fehlt oder ist zu lang." % c["name"])
    if len({c["id"] for c in t["chats"]}) != len(t["chats"]):
        raise ValueError("Telegram: Jeder Chat nur einmal.")
    ids = {c["id"] for c in t["chats"]}
    if not isinstance(t["gruppen"], list) or len(t["gruppen"]) > GRUPPEN_MAX:
        raise ValueError("Telegram: höchstens %d Gruppen." % GRUPPEN_MAX)
    for nr, gr in enumerate(t["gruppen"], 1):                     # 8.0.57
        if not isinstance(gr, dict) or set(gr) - {"name", "symbol", "mitglieder"} or not str(gr.get("name", "")).strip() \
                or len(str(gr["name"])) > 30 or not isinstance(gr.get("symbol", "👪"), str) or len(gr.get("symbol", "👪")) > 8:
            raise ValueError("Telegram: Gruppe %d braucht einen Namen (höchstens 30 Zeichen)." % nr)
        m = gr.get("mitglieder")
        if not isinstance(m, list) or len(m) < 2 or len(set(m)) != len(m) or any(x not in ids for x in m):
            raise ValueError("Telegram: Gruppe „%s“ braucht mindestens zwei Kontakte aus der Liste." % str(gr["name"])[:30])
    if not isinstance(t["antworten"], list) or len(t["antworten"]) > 12 or \
            not all(isinstance(a, str) and a.strip() and len(a) <= 60 for a in t["antworten"]):
        raise ValueError("Telegram: höchstens 12 Antworten, je höchstens 60 Zeichen.")
    return t


class Telegram:
    def __init__(self, hub):
        self.hub = hub
        self.unbekannt = []               # [{"id", "name", "text"}] - für die Eltern-Seite
        self._versatz = 0
        self._gesendet = []               # Zeitpunkte (monoton) - gegen zu viele Nachrichten
        self._lauf = None
        self._halt = threading.Event()
        self._sperre = threading.Lock()
        self._verlauf_pfad = os.path.join(hub.ordner, "telegram-verlauf.json")
        gespeichert = daten_mod.lies_json(self._verlauf_pfad, {}) or {}
        self.verlauf = gespeichert.get("kontakte", {}) if isinstance(gespeichert, dict) else {}
        self.wartend = gespeichert.get("wartend", []) if isinstance(gespeichert, dict) else []
        g = gespeichert if isinstance(gespeichert, dict) else {}
        self.zaehler = g.get("zaehler") if isinstance(g.get("zaehler"), dict) else {}     # 8.0.18: {"datum", "anzahl", "extra"}
        self.stumm = g.get("stumm") if isinstance(g.get("stumm"), dict) else {}           # {chat_id: ISO-Zeit oder "immer"}
        self.gelesen_bis = g.get("gelesen") if isinstance(g.get("gelesen"), dict) else {}  # {chat_id: ISO-Zeit} - Kind hat gelesen
        self.vip_bis = str(g.get("vip_bis") or "")      # VIP-Gutschein: bis dahin Freunde auch in der Sperrzeit

        jetzt = hub.uhr()                         # nach einem Neustart am Abend nicht gleich noch einen Bericht
        self._bericht_tag = jetzt.date().isoformat() if jetzt.strftime("%H:%M") >= self.einstellungen()["bericht_uhr"] else None

    def einstellungen(self):
        return einstellungen(self.hub.einstellungen.get("telegram"))

    def aktiv(self):
        t = self.einstellungen()
        return bool(t["aktiv"] and t["token"])

    def _ohne_token(self, text):
        token = self.einstellungen()["token"]
        return str(text).replace(token, "…") if token else str(text)

    # ------------------------------------------------------------ Thread
    def neu_starten(self):
        self._halt.set()
        if self._lauf and self._lauf.is_alive():
            self._lauf.join(timeout=2)
        self._halt = threading.Event()
        if self.aktiv():
            self._lauf = threading.Thread(target=self._schleife, args=(self._halt,), daemon=True, name="telegram")
            self._lauf.start()

    def _aufruf(self, methode, daten, timeout=40):
        anfrage = urllib.request.Request("%s/bot%s/%s" % (BASIS, self.einstellungen()["token"], methode),
                                         data=json.dumps(daten).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            ergebnis = json.loads(antwort.read().decode("utf-8"))
        if not ergebnis.get("ok"):
            raise OSError(ergebnis.get("description", "Telegram-Fehler"))
        return ergebnis.get("result")

    def _schleife(self, halt):
        pause = 1
        while not halt.is_set():
            try:
                for u in self._aufruf("getUpdates", {"offset": self._versatz, "timeout": 25}) or []:
                    self._versatz = max(self._versatz, int(u.get("update_id", 0)) + 1)
                    self.empfangen(u.get("message") or {})
                pause = 1
            except (OSError, ValueError) as fehler:
                log.warning("Telegram: %s", self._ohne_token(fehler))
                halt.wait(pause)
                pause = min(pause * 2, 300)

    # ------------------------------------------------------------ 4.3: Kontakte, Verlauf, Freizeit
    def kontakt_von(self, chat_id):
        return next((c for c in self.einstellungen()["chats"] if c["id"] == chat_id), None)

    def schreibbar(self):
        """Kontakte, denen das Kind schreiben darf. 4.4: Freunde mit „nur außerhalb der Sperrzeiten“ in Sperrzeiten nicht."""
        sperre = self._sperrzeit_jetzt() and not self.vip_aktiv()       # 8.0.18: VIP-Gutschein
        return [c for c in self.einstellungen()["chats"]
                if c["eltern"] or (c["darf_schreiben"] and not (c["nur_freizeit"] and sperre))]

    def gesperrte_chats(self):
        """4.4: Freunde, deren Nachrichten gerade (Sperrzeit) nicht gelesen werden dürfen - nur gezählt."""
        if not self._sperrzeit_jetzt() or self.vip_aktiv():
            return set()
        return {c["id"] for c in self.einstellungen()["chats"] if not c["eltern"] and c["nur_freizeit"]}

    def _sperrzeit_jetzt(self):
        jetzt = self.hub.uhr()
        return bool(zeitkonto.aktive_sperrzeiten(jetzt, self.hub.konto.regeln)) and not self.hub.konto.sonder_aktiv(jetzt)

    def _speichern(self):
        daten_mod.schreibe_json(self._verlauf_pfad, {"kontakte": self.verlauf, "wartend": self.wartend, "zaehler": self.zaehler,
                                                     "stumm": self.stumm, "gelesen": self.gelesen_bis, "vip_bis": self.vip_bis})

    def vip_aktiv(self):
        return bool(self.vip_bis) and self.hub.uhr().isoformat(timespec="seconds") < self.vip_bis

    def vip_setzen(self, minuten):
        with self._sperre:
            ab = max(self.hub.uhr().isoformat(timespec="seconds"), self.vip_bis or "")
            from datetime import datetime as _dt
            self.vip_bis = (_dt.fromisoformat(ab) + timedelta(minutes=int(minuten))).isoformat(timespec="seconds")
            self._speichern()
        return self.vip_bis

    # ------------------------------------------------------------ 8.0.18: Zähler, Mitlesen, stumm, gelesen
    def zaehler_heute(self):
        heute = self.hub.uhr().date().isoformat()
        if self.zaehler.get("datum") != heute:
            self.zaehler = {"datum": heute, "anzahl": 0, "extra": 0}
        grenze = self.einstellungen()["senden_pro_tag"] + int(self.zaehler.get("extra") or 0)
        return int(self.zaehler.get("anzahl") or 0), grenze

    def mehr_nachrichten(self, n):
        with self._sperre:
            self.zaehler_heute()
            self.zaehler["extra"] = int(self.zaehler.get("extra") or 0) + max(1, min(200, int(n)))
            self.zaehler["gemeldet"] = []                                 # 8.0.62: neue Grenze - wieder warnen/melden
            self._speichern()
        return self.zaehler_heute()

    def ist_stumm(self, chat_id, jetzt=None):
        bis = self.stumm.get(str(chat_id))
        if not bis:
            return False
        if bis == "immer":
            return True
        jetzt = jetzt or self.hub.uhr()
        if jetzt.isoformat(timespec="seconds") >= bis:
            with self._sperre:
                self.stumm.pop(str(chat_id), None)
                self._speichern()
            return False
        return True

    def mitlesen(self, c):
        """Bekommen die Eltern Kopien der Nachrichten mit diesem Freund? Eltern-Kontakte: nein (ist ja ihr eigener Chat)."""
        return bool(c and not c["eltern"] and c.get("mitlesen", False) and not self.ist_stumm(c["id"]))

    def stumm_setzen(self, c, dauer):
        """dauer: "heute", "morgen", "immer", "2h", "30m" - bis wann das Mitlesen für diesen Freund still ist."""
        jetzt = self.hub.uhr()
        d = (dauer or "heute").strip().lower()
        if d == "immer":
            bis = "immer"
        elif d == "heute":
            bis = (jetzt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).isoformat(timespec="seconds")
        elif d == "morgen":
            bis = (jetzt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=2)).isoformat(timespec="seconds")
        else:
            m = re.fullmatch(r"(\d{1,3})\s*(h|std|m|min)", d)
            if not m:
                raise ValueError("So geht's: /stumm Name heute · /stumm Name 2h · /stumm Name 30m · /stumm Name immer")
            zahl = int(m.group(1))
            bis = (jetzt + (timedelta(hours=zahl) if m.group(2) in ("h", "std") else timedelta(minutes=zahl))).isoformat(timespec="seconds")
        with self._sperre:
            self.stumm[str(c["id"])] = bis
            self._speichern()
        return bis

    def freund_nach_name(self, name):
        name = (name or "").strip().casefold()
        freunde = [c for c in self.einstellungen()["chats"] if not c["eltern"]]
        treffer = [c for c in freunde if c["name"].casefold() == name] or [c for c in freunde if c["name"].casefold().startswith(name)]
        if not name or len(treffer) != 1:
            raise ValueError("Welcher Freund? " + (", ".join(c["name"] for c in freunde) or "Es sind keine Freunde eingetragen."))
        return treffer[0]

    def ungelesen(self, chat_id):
        bis = self.gelesen_bis.get(str(chat_id), "")
        return sum(1 for e in self.verlauf.get(str(chat_id), []) if e.get("richtung") == "rein" and not e.get("wartet") and e.get("zeit", "") > bis)

    def gelesen_setzen(self, chat_id):
        gr = self.gruppe(chat_id)                                     # 8.0.57: Gruppe = alle Mitglieder gelesen
        with self._sperre:
            for c in (gr["mitglieder"] if gr else [chat_id]):
                self.gelesen_bis[str(c)] = self.hub.uhr().isoformat(timespec="seconds")
            self._speichern()

    def freunde_ungelesen(self):
        """Ungelesene Nachrichten von Freunden (für „🔔 neu“ auf der Startseite) - ohne die, die in der Sperrzeit warten."""
        gesperrt = self.gesperrte_chats()
        return sum(self.ungelesen(c["id"]) for c in self.einstellungen()["chats"] if not c["eltern"] and c["id"] not in gesperrt)

    def gespraeche_fuer_tv(self):
        """8.0.18: Gespräche je Kontakt für den Messenger am Fernseher (neueste oben)."""
        t = self.einstellungen()
        schreibbar = {c["id"] for c in self.schreibbar()}
        gesperrt = self.gesperrte_chats()
        aus = []
        for c in t["chats"]:
            nachrichten = [e for e in self.verlauf.get(str(c["id"]), []) if not e.get("wartet")]
            if c["id"] in gesperrt:
                nachrichten = [e for e in nachrichten if e.get("richtung") == "raus"]
            if not nachrichten and c["id"] not in schreibbar:
                continue
            aus.append({"id": c["id"], "name": c["name"], "symbol": c["symbol"], "eltern": c["eltern"],
                        "darf_schreiben": c["id"] in schreibbar, "gesperrt": c["id"] in gesperrt,
                        "eigene_texte": bool(t["eigene_texte"] and (c["eltern"] or c["eigene_texte"])),
                        "ungelesen": 0 if c["id"] in gesperrt else self.ungelesen(c["id"]),
                        "nachrichten": nachrichten[-30:], "zuletzt": nachrichten[-1]["zeit"] if nachrichten else ""})
        namen = {c["id"]: c for c in t["chats"]}
        for nr, gr in enumerate(t.get("gruppen") or [], 1):          # 8.0.57: Gruppen - Nachrichten der Mitglieder zusammen
            mit = [m for m in gr["mitglieder"] if m in namen]
            gesehen, alle = set(), []
            for m in mit:
                for e in self.verlauf.get(str(m), []):
                    if e.get("wartet") or (m in gesperrt and e.get("richtung") != "raus"):
                        continue
                    if e.get("richtung") == "raus":
                        key = (e["zeit"][:16], e["text"])
                        if key in gesehen:
                            continue
                        gesehen.add(key)
                    alle.append(dict(e, von="%s %s" % (namen[m]["symbol"], namen[m]["name"])) if e.get("richtung") == "rein" else e)
            alle.sort(key=lambda e: e["zeit"])
            aus.append({"id": -nr, "name": gr["name"], "symbol": gr.get("symbol") or "👪", "gruppe": True, "eltern": False,
                        "darf_schreiben": any(m in schreibbar for m in mit), "gesperrt": False,
                        "eigene_texte": bool(t["eigene_texte"] and all(namen[m]["eltern"] or namen[m]["eigene_texte"] for m in mit)),
                        "ungelesen": sum(0 if m in gesperrt else self.ungelesen(m) for m in mit), "nachrichten": alle[-30:],
                        "zuletzt": alle[-1]["zeit"] if alle else ""})
        aus.sort(key=lambda g: (-g["ungelesen"], g["zuletzt"]), reverse=False)
        aus.sort(key=lambda g: g["zuletzt"], reverse=True)
        aus.sort(key=lambda g: g["ungelesen"] == 0)
        return aus

    def _merke(self, chat_id, richtung, text, wartet=False, medium=None):
        grenze = (self.hub.uhr() - timedelta(days=VERLAUF_TAGE)).isoformat(timespec="seconds")
        with self._sperre:
            liste = [e for e in self.verlauf.get(str(chat_id), []) if e.get("zeit", "") >= grenze]
            eintrag = {"zeit": self.hub.uhr().isoformat(timespec="seconds"), "richtung": richtung, "text": text[:EIGENER_TEXT_MAX]}
            if wartet:
                eintrag["wartet"] = True
            if medium:
                eintrag["medium"] = medium
            liste.append(eintrag)
            self.verlauf[str(chat_id)] = liste[-VERLAUF_MAX:]
            self._speichern()

    def verlauf_fuer_eltern(self):
        """8.0.18: Nur Verläufe, die die Eltern mitlesen (Freund mit „mitlesen“, Eltern-Chats sowieso)."""
        namen = {str(c["id"]): c for c in self.einstellungen()["chats"]}
        return [{"id": int(k), "name": namen[k]["name"], "symbol": namen[k]["symbol"], "nachrichten": list(v),
                 "stumm_bis": self.stumm.get(k)}
                for k, v in self.verlauf.items() if k in namen and v and (namen[k]["eltern"] or namen[k].get("mitlesen", False))]

    def fuer_tv(self):
        t = self.einstellungen()
        anzahl, grenze = self.zaehler_heute()
        return {"aktiv": self.aktiv(), "antworten": t["antworten"], "eigene_texte": t["eigene_texte"],
                "gesendet": anzahl, "grenze": grenze, "sprache": True, "bild": True,           # 8.0.18
                "vip_bis": self.vip_bis[11:16] if self.vip_aktiv() else "",
                "kontakte": [{"id": c["id"], "name": c["name"], "symbol": c["symbol"],
                              "eigene_texte": bool(t["eigene_texte"] and (c["eltern"] or c["eigene_texte"]))}
                             for c in self.schreibbar()]}

    def _zeigen(self, c, text, medium=None):
        if not c["eltern"]:                    # 8.0.18: Freunde - kein Fenster, nur kurzer Hinweis; das Gespräch steht im Messenger
            self.hub.familie._zeigen("%s %s: %s" % (c["symbol"], c["name"], text[:80]), c.get("klang"))
            return
        self.hub.familie.nachricht(text, quelle=c["name"], bleibt=True, chat=c["id"], symbol=c["symbol"], medium=medium,
                                   klang=c.get("klang"), wecken=True)                        # 8.0.63: Eltern wecken den Fernseher

    # ------------------------------------------------------------ 4.4: Meldungen und Befehle für die Eltern
    def melde_eltern(self, art, text, ausser=None):
        """Kurze Meldung an alle Eltern-Kontakte, die diese Art nicht abgeschaltet haben (im Hintergrund).
        ausser = Chat, der es schon weiß (z. B. hat er gerade selbst geantwortet)."""
        if not self.aktiv():
            return []
        ziele = [c for c in self.einstellungen()["chats"] if c["eltern"] and c["id"] != ausser and (c.get("meldungen") or {}).get(art, True)]

        def senden():
            for c in ziele:
                try:
                    self._aufruf("sendMessage", {"chat_id": c["id"], "text": "📺 " + text}, timeout=15)
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Meldung: %s", self._ohne_token(fehler))
        if ziele:
            threading.Thread(target=senden, daemon=True, name="telegram-meldung").start()
        return [c["name"] for c in ziele]

    def gelesen(self, meldungen):
        """Das Kind hat Nachrichten am Fernseher bestätigt: dem Absender (Eltern) Bescheid geben."""
        for m in meldungen:
            c = self.kontakt_von(m.get("chat"))
            if c and c["eltern"] and (c.get("meldungen") or {}).get("gelesen", True) and self.aktiv():
                text = "✔ gelesen: „%s“" % str(m.get("text", ""))[:60]
                threading.Thread(target=self._aufruf_sicher, args=("sendMessage", {"chat_id": c["id"], "text": text}),
                                 daemon=True).start()

    def _aufruf_sicher(self, methode, daten):
        try:
            self._aufruf(methode, daten, timeout=15)
        except (OSError, ValueError) as fehler:
            log.warning("Telegram: %s", self._ohne_token(fehler))

    HILFE = ("Befehle für Eltern:\n/status – Restzeit und was gerade läuft\n/zeit 15 · /zeit 30 · /zeit frei\n/keinezeit – Bitte um Zeit ablehnen\n"
             "/sperren [Text] · /freigeben\n/auszeit 15 – Auszeit mit Countdown (Minuten)\n/gutenacht – Gute Nacht starten\n/aus – Fernseher aus\n"
             "/foto – Bild vom Fernseher\n/bericht – Tagesbericht jetzt\n/ja 3 · /nein 3 – Aufgabe aus „Mein Tag“ bestätigen\n/erlauben 2 · /ablehnen 2 – gesperrte Seite freigeben\n"
             "/mehr 20 – heute 20 Nachrichten mehr\n/freunde – Freunde und Mitlesen\n/stumm Lena heute · /stumm Lena 2h – Mitlesen still\n/laut Lena – Mitlesen wieder an")

    def antwort(self, c, text):
        self._aufruf_sicher("sendMessage", {"chat_id": c["id"], "text": text})

    def befehl(self, c, text):
        """Befehl eines Eltern-Kontakts (nur Eltern, siehe empfangen)."""
        teile = text.split(None, 1)
        name, rest = teile[0].lower().split("@")[0], (teile[1].strip() if len(teile) > 1 else "")
        h = self.hub
        try:
            if name in ("/start", "/hilfe", "/help"):
                return self.antwort(c, self.HILFE)
            if name == "/status":
                return self.antwort(c, self.status_text())
            if name == "/zeit":
                art = {"15": "15", "30": "30", "frei": "ohne_limit", "ohne": "ohne_limit"}.get(rest.lower())
                if not art:
                    return self.antwort(c, "So geht's: /zeit 15, /zeit 30 oder /zeit frei")
                h.bonus(art)
                gebeten = h.zeitbitte_beantworten("frei" if art == "ohne_limit" else int(art))     # 8.0.35
                return self.antwort(c, ("✅ Erledigt – die Bitte ist beantwortet. " if gebeten else "✅ Erledigt. ")
                                    + self.status_text(kurz=True))
            if name == "/keinezeit":                      # 8.0.35: Bitte um Zeit ablehnen
                if not h.zeitbitte_beantworten(None):
                    return self.antwort(c, "Gerade ist keine Bitte um Zeit offen.")
                return self.antwort(c, "👍 Abgelehnt – am Fernseher steht: heute keine Extra-Zeit.")
            if name == "/sperren":
                h.sperren(rest or "Der Fernseher macht jetzt Pause.")
                return self.antwort(c, "🔒 Der Fernseher ist gesperrt.")
            if name == "/auszeit":                   # 5.1: Auszeit mit Countdown
                try:
                    a = h.auszeit(int(rest or "15"))
                except ValueError:
                    return self.antwort(c, "So geht's: /auszeit 15 (1 bis 240 Minuten)")
                return self.antwort(c, "⏳ Auszeit bis %s Uhr. Mit /freigeben früher beenden." % a["bis"])
            if name == "/freigeben":
                h.entsperren()
                return self.antwort(c, "🔓 Der Fernseher ist wieder frei.")
            if name == "/gutenacht":
                h.gute_nacht_starten()
                return self.antwort(c, "🌙 Gute Nacht ist gestartet.")
            if name == "/aus":
                h.cec_befehl("standby")
                return self.antwort(c, "📴 Der Fernseher geht aus.")
            if name == "/foto":
                bild, fehler = h.bildschirmfoto()
                if bild is None:
                    return self.antwort(c, "📷 " + fehler)
                return self.sende_bild(c["id"], bild, "bild.jpg", "📷 So sieht der Fernseher gerade aus.")
            if name in ("/ja", "/nein"):                 # 6.3: Aufgaben aus „Mein Tag“
                try:
                    nr = int(rest)
                except ValueError:
                    return self.antwort(c, "So geht's: /ja 3 oder /nein 3 (die Nummer steht in der Meldung)")
                h.aufgabe_bestaetigen(nr, name == "/ja")
                return self.antwort(c, "⭐ Bestätigt – die Sterne sind gutgeschrieben." if name == "/ja"
                                    else "👍 Danke – am Fernseher steht „fast geschafft, schau nochmal nach“.")
            if name in ("/erlauben", "/ablehnen"):       # 6.8.6: gesperrte Seite
                try:
                    nr = int(rest)
                except ValueError:
                    return self.antwort(c, "So geht's: /erlauben 2 oder /ablehnen 2 (die Nummer steht in der Frage)")
                f = h.frage_beantworten(nr, name == "/erlauben", von=c)
                return self.antwort(c, ("✅ %s ist jetzt erlaubt." if name == "/erlauben" else "🚫 %s bleibt gesperrt.") % f["host"])
            if name == "/bericht":
                return self.antwort(c, self.bericht_text())
            if name == "/mehr":                            # 8.0.18
                try:
                    anzahl, grenze = self.mehr_nachrichten(int(rest or "20"))
                except ValueError:
                    return self.antwort(c, "So geht's: /mehr 20")
                return self.antwort(c, "✉️ Heute %d von %d Nachrichten verschickt." % (anzahl, grenze))
            if name == "/freunde":
                zeilen = ["%s %s – %s" % (f["symbol"], f["name"], "mitlesen (bis %s)" % self.stumm[str(f["id"])][:16].replace("T", " ") + " still"
                          if f.get("mitlesen") and self.ist_stumm(f["id"]) else "mitlesen" if f.get("mitlesen") else "nicht mitlesen")
                          for f in self.einstellungen()["chats"] if not f["eltern"]]
                anzahl, grenze = self.zaehler_heute()
                return self.antwort(c, "\n".join(zeilen or ["Keine Freunde eingetragen."]) + "\n✉️ Heute %d / %d Nachrichten" % (anzahl, grenze))
            if name in ("/stumm", "/laut"):
                teile_ = rest.split()
                if not teile_:
                    return self.antwort(c, "So geht's: /stumm Lena heute (oder 2h, 30m, immer) · /laut Lena")
                dauer = teile_[-1] if name == "/stumm" and len(teile_) > 1 and re.fullmatch(r"heute|morgen|immer|\d{1,3}\s*(h|std|m|min)", teile_[-1].lower()) else None
                f = self.freund_nach_name(" ".join(teile_[:-1] if dauer else teile_))
                if name == "/laut":
                    with self._sperre:
                        self.stumm.pop(str(f["id"]), None)
                        self._speichern()
                    return self.antwort(c, "🔔 %s: Mitlesen wieder an%s." % (f["name"], "" if f.get("mitlesen") else " (im Elternbereich ist Mitlesen aus)"))
                bis = self.stumm_setzen(f, dauer or "heute")
                return self.antwort(c, "🔕 %s: Mitlesen still %s." % (f["name"], "bis auf Weiteres" if bis == "immer" else "bis " + bis[:16].replace("T", " ")))
            return self.antwort(c, "Diesen Befehl kenne ich nicht.\n\n" + self.HILFE)
        except ValueError as fehler:
            return self.antwort(c, "⚠️ " + str(fehler))

    def status_text(self, kurz=False):
        s = self.hub.status()
        rest = "ohne Limit" if s["rest_min"] is None else "%d Minuten" % s["rest_min"]
        zeilen = ["⏳ Übrig heute: %s" % rest]
        if kurz:
            return zeilen[0]
        app = self.hub.app(s["aktuell"]) if s["aktuell"] not in (None, "internet") else None
        zeilen.append("▶️ Gerade: %s" % (app["name"] if app else "Internet" if s["aktuell"] == "internet" else "Startseite"))
        if s["gesperrt"]:
            zeilen.append("🔒 Gesperrt: %s" % s["gesperrt"].get("text", ""))
        zeilen.append("🔊 Ton: %s" % {"hdmi": "Fernseher", "klinke": "Klinke", "kopfhoerer": "Kopfhörer"}.get(s["ton"], s["ton"]))
        return "\n".join(zeilen)

    def bericht_text(self):
        jetzt = self.hub.uhr()
        tag = self.hub.nutzung.auszug(1).get(jetzt.date().isoformat(), {})
        namen = {e["id"]: e["name"] for e in self.hub.katalog}
        from . import kern as kern_mod                          # Spielzimmer-Namen (zur Laufzeit, kein Kreis beim Laden)
        namen.update({e["id"]: e["name"] for e in kern_mod.SPIELZIMMER})
        summen = sorted(((sum(w[0] for w in stunden.values()) // 60, app) for app, stunden in tag.items()), reverse=True)
        d = self.hub.eltern_daten()["heute"]
        zeilen = ["📊 Tagesbericht %s" % jetzt.strftime("%d.%m."),
                  "⏳ Mit Timer gespielt: %d min (Retro %d min), übrig: %s" % (
                      d["genutzt_min"], d["retropie_min"], "ohne Limit" if d["rest_min"] is None else "%d min" % d["rest_min"])]
        if summen:
            zeilen.append("📺 Am meisten: " + ", ".join("%s %d min" % (namen.get(a, a), m) for m, a in summen[:5] if m))
        else:
            zeilen.append("📺 Heute lief nichts.")
        if jetzt.weekday() == 6:                                # 8.0.54: sonntags mit Lern-Wochenbericht
            zeilen.append(self.hub.lernstand.wochen_text(jetzt))
        return "\n".join(zeilen)

    def sende_bild(self, chat_id, roh, dateiname, text=""):
        """Ein Bild an einen Chat schicken (multipart/form-data, nur Standardbibliothek)."""
        grenze = "----FF" + secrets.token_hex(12)
        teile = []
        for name, wert in (("chat_id", str(chat_id)), ("caption", text[:900])):
            teile.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (grenze, name, wert)).encode())
        typ = "image/png" if dateiname.endswith(".png") else "image/jpeg"
        teile.append(("--%s\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                      % (grenze, dateiname, typ)).encode() + roh + b"\r\n")
        teile.append(("--%s--\r\n" % grenze).encode())
        anfrage = urllib.request.Request("%s/bot%s/sendPhoto" % (BASIS, self.einstellungen()["token"]), data=b"".join(teile),
                                         headers={"Content-Type": "multipart/form-data; boundary=" + grenze})
        try:
            with urllib.request.urlopen(anfrage, timeout=30) as a:
                if not json.loads(a.read().decode()).get("ok"):
                    raise OSError("Telegram hat das Bild abgelehnt.")
        except (OSError, ValueError) as fehler:
            log.warning("Telegram-Bild: %s", self._ohne_token(fehler))
            return False
        return True

    def bericht_takt(self, jetzt):
        """Einmal am Tag zur eingestellten Uhrzeit den Tagesbericht an die Eltern (die ihn nicht abgeschaltet haben)."""
        if not self.aktiv():
            return
        uhr = self.einstellungen()["bericht_uhr"]
        heute = jetzt.date().isoformat()
        if jetzt.strftime("%H:%M") >= uhr and self._bericht_tag != heute:
            self._bericht_tag = heute
            self.melde_eltern("bericht", self.bericht_text())

    # ------------------------------------------------------------ 4.4: Fotos, Sprache, Musik, Videos
    @property
    def medien_ordner(self):
        return os.path.join(self.hub.ordner, "medien")

    def medium_pfad(self, name):
        if not MEDIUM_NAME.fullmatch(str(name or "")):
            return None
        pfad = os.path.join(self.medien_ordner, name)
        return pfad if os.path.isfile(pfad) else None

    @staticmethod
    def dauer_von(nachricht):
        """8.0.57: Länge einer Sprach-/Musik-/Videonachricht in Sekunden (0, wenn unbekannt)."""
        for feld in ("voice", "audio", "video", "video_note"):
            d = nachricht.get(feld)
            if isinstance(d, dict) and isinstance(d.get("duration"), (int, float)) and not isinstance(d.get("duration"), bool):
                return max(0, min(3600, int(d["duration"])))
        return 0

    @staticmethod
    def medium_von(nachricht):
        """(art, file_id, endung, größe) aus einer Telegram-Nachricht oder None."""
        if nachricht.get("photo"):
            fotos = [p for p in nachricht["photo"] if isinstance(p, dict) and (p.get("file_size") or 0) <= DATEI_MAX]
            passend = [p for p in fotos if max(p.get("width", 0), p.get("height", 0)) <= 1600] or fotos
            if passend:
                p = max(passend, key=lambda x: x.get("width", 0) * x.get("height", 0))
                return "foto", p.get("file_id"), "jpg", p.get("file_size") or 0
        for feld, art, endung in (("voice", "sprache", "ogg"), ("audio", "musik", "mp3"), ("video", "video", "mp4"),
                                  ("video_note", "video", "mp4")):
            d = nachricht.get(feld)
            if isinstance(d, dict) and d.get("file_id"):
                if feld == "audio" and str(d.get("mime_type", "")).endswith(("mp4", "m4a", "aac")):
                    endung = "m4a"
                return art, d["file_id"], endung, d.get("file_size") or 0
        return None

    def _ablegen(self, roh, endung):
        """8.0.93: eine eigene Aufnahme/ein Foto vom Fernseher in die Medien legen (gleiches Schema wie Downloads)."""
        os.makedirs(self.medien_ordner, exist_ok=True)
        name = "m%010d-%s.%s" % (int(time.time()), secrets.token_hex(3), endung)
        with open(os.path.join(self.medien_ordner, name), "wb") as f:
            f.write(roh)
        self.aufraeumen()
        return name

    def _herunterladen(self, file_id, endung):
        info = self._aufruf("getFile", {"file_id": file_id}, timeout=20) or {}
        weg = str(info.get("file_path") or "")
        if not weg or (info.get("file_size") or 0) > DATEI_MAX or ".." in weg:
            raise ValueError("Datei zu groß oder nicht abrufbar.")
        adresse = "%s/file/bot%s/%s" % (BASIS, self.einstellungen()["token"], weg)
        with urllib.request.urlopen(adresse, timeout=60) as antwort:
            roh = antwort.read(DATEI_MAX + 1)
        if len(roh) > DATEI_MAX:
            raise ValueError("Datei zu groß.")
        os.makedirs(self.medien_ordner, exist_ok=True)
        name = "m%010d-%s.%s" % (int(time.time()), secrets.token_hex(3), endung)
        with open(os.path.join(self.medien_ordner, name), "wb") as f:
            f.write(roh)
        self.aufraeumen()
        return name

    def aufraeumen(self, jetzt=None):
        """Medien älter als MEDIEN_TAGE löschen, dann die ältesten, bis höchstens MEDIEN_MAX_MB übrig sind."""
        if not os.path.isdir(self.medien_ordner):
            return 0
        jetzt = jetzt or time.time()
        dateien = sorted((os.path.getmtime(os.path.join(self.medien_ordner, n)), n) for n in os.listdir(self.medien_ordner)
                         if MEDIUM_NAME.fullmatch(n))
        geloescht, summe = 0, sum(os.path.getsize(os.path.join(self.medien_ordner, n)) for _, n in dateien)
        for zeit, n in dateien:
            pfad = os.path.join(self.medien_ordner, n)
            if jetzt - zeit > MEDIEN_TAGE * 86400 or summe > MEDIEN_MAX_MB * 1024 * 1024:
                summe -= os.path.getsize(pfad)
                os.remove(pfad)
                geloescht += 1
        return geloescht

    def tick(self):
        """Wartende Nachrichten (nur_freizeit) zeigen, sobald keine Sperrzeit mehr gilt; Tagesbericht; Aufräumen."""
        jetzt = self.hub.uhr()
        self.bericht_takt(jetzt)
        if getattr(self, "_aufgeraeumt", None) != jetzt.date():
            self._aufgeraeumt = jetzt.date()
            self.aufraeumen()
        if not self.wartend or self._sperrzeit_jetzt():
            return
        with self._sperre:
            jetzt, self.wartend = self.wartend, []
            for liste in self.verlauf.values():            # 8.0.18: jetzt im Gespräch sichtbar (und ungelesen)
                for e in liste:
                    e.pop("wartet", None)
            self._speichern()
        for w in jetzt:
            c = self.kontakt_von(w.get("chat"))
            if c:
                self._zeigen(c, w.get("text", ""), w.get("medium"))

    def empfangen(self, nachricht):
        chat = nachricht.get("chat") or {}
        text = str(nachricht.get("text") or nachricht.get("caption") or "").strip()
        medium = self.medium_von(nachricht)
        self._dauer = self.dauer_von(nachricht)                    # 8.0.57
        if text.startswith("/"):
            c = self.kontakt_von(chat.get("id"))
            if c and c["eltern"]:
                self.befehl(c, text)
            return
        if not text and not medium:
            return
        c = self.kontakt_von(chat.get("id"))
        if c is None:
            name = " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or chat.get("title") or "?"
            self.unbekannt = ([u for u in self.unbekannt if u["id"] != chat.get("id")] +
                              [{"id": chat.get("id"), "name": str(name)[:30], "text": text[:60]}])[-5:]
            log.info("Telegram: Nachricht aus unbekanntem Chat abgewiesen.")
            return
        datei = None
        if medium:
            art, file_id, endung, _ = medium
            if not (c["eltern"] or c["medien"]):
                log.info("Telegram: %s darf keine Fotos/Medien schicken - nur der Text kommt an.", c["name"])
                medium = None
            else:
                try:
                    datei = self._herunterladen(file_id, endung)
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram: Medium nicht geladen (%s).", self._ohne_token(fehler))
                    medium = None
            text = text or ("%s von %s" % (MEDIEN_TEXT[art], c["name"]) if medium else "")
            if not text:
                return
        medium = ({"art": medium[0], "datei": datei, **({"dauer": self._dauer} if getattr(self, "_dauer", 0) and medium[0] != "foto" else {})}
                  if medium and datei else None)                                  # 8.0.57: Länge (Sekunden) für die Anzeige
        self._dauer = 0
        if c["nur_freizeit"] and not c["eltern"] and self._sperrzeit_jetzt() and not self.vip_aktiv():
            self._merke(c["id"], "rein", text, wartet=True, medium=medium)
            with self._sperre:
                self.wartend = (self.wartend + [{"chat": c["id"], "text": text[:140], "medium": medium}])[-20:]
                self._speichern()
            log.info("Telegram: Nachricht von %s wartet bis nach der Sperrzeit.", c["name"])
            return
        self._merke(c["id"], "rein", text, medium=medium)
        self._zeigen(c, text, medium)
        if self.mitlesen(c):
            self.melde_eltern("freunde", "%s %s hat geschrieben: %s" % (c["symbol"], c["name"], text[:120]))

    # ------------------------------------------------------------ Senden (Antwort des Kindes)
    def senden(self, text, chat=None):
        """chat=None: an die Eltern-Kontakte (wie bis 4.2 „an die Familie“). Sonst nur an einen erlaubten Kontakt."""
        t = self.einstellungen()
        if not self.aktiv():
            raise ValueError("Telegram ist nicht eingerichtet.")
        if chat is None:
            ziele = [c for c in t["chats"] if c["eltern"]]
            if not ziele:
                raise ValueError("Bitte zuerst aussuchen, an wen die Nachricht geht.")
        else:
            ziele = self._ziele(chat)
        text = str(text or "").strip()
        if text not in t["antworten"]:
            if not t["eigene_texte"] or not all(c["eltern"] or c["eigene_texte"] for c in ziele):
                raise ValueError("Nur die vorbereiteten Antworten.")
            text = " ".join(text.split())                       # Zeilenumbrüche/Steuerzeichen raus
            text = "".join(z for z in text if z.isprintable())
            if not text:
                raise ValueError("Die Nachricht ist leer.")
            if len(text) > EIGENER_TEXT_MAX:
                raise ValueError("Höchstens %d Zeichen." % EIGENER_TEXT_MAX)
        self._darf_senden()
        name = self.hub.einstellungen.get("name") or "FernsehFranzi"
        for c in ziele:
            self._aufruf("sendMessage", {"chat_id": c["id"], "text": "%s: %s" % (name, text)}, timeout=15)
            self._merke(c["id"], "raus", text)
            if self.mitlesen(c):
                self.melde_eltern("freunde", "%s an %s %s: %s" % (name, c["symbol"], c["name"], text[:120]))
        self._gezaehlt(ziele)
        log.info("Telegram: Antwort an %d Chat(s).", len(ziele))
        return [c["name"] for c in ziele]

    # ------------------------------------------------------------ 8.0.18: Zähler, Sprachnachricht, Bild vom Fernseher
    def _darf_senden(self):
        jetzt = time.monotonic()
        if self._gesendet and jetzt - self._gesendet[-1] < SENDEN_ABSTAND_S:
            raise ValueError("Einen Moment – gleich kannst du wieder schreiben.")
        anzahl, grenze = self.zaehler_heute()
        if anzahl >= grenze:
            raise ValueError("Heute sind schon %d von %d Nachrichten verschickt – morgen geht es weiter (oder frag Mama/Papa)." % (anzahl, grenze))

    def _gezaehlt(self, ziele=()):
        self._gesendet = (self._gesendet + [time.monotonic()])[-5:]
        if hasattr(self.hub, "franzi_erlebnis"):
            self.hub.franzi_erlebnis("nachricht")                     # 8.0.27: Franzi freut sich mit
        with self._sperre:
            self.zaehler_heute()
            self.zaehler["anzahl"] = int(self.zaehler.get("anzahl") or 0) + 1
            self._speichern()
        self._grenze_melden(ziele)

    WARNEN_AB = 0.8                                                    # 8.0.62: ab 80 % der Tagesgrenze Bescheid geben

    def _grenze_melden(self, ziele):
        """8.0.62: Nachrichten-Grenze - einmal am Tag warnen (ab 80 %), bei 100 % Franzi-Bild an das Kind und an die Freunde,
        mit denen es gerade schreibt: „Morgen können wir wieder schreiben“."""
        anzahl, grenze = self.zaehler_heute()
        if not grenze:
            return
        rest = grenze - anzahl
        with self._sperre:
            gemeldet = self.zaehler.setdefault("gemeldet", [])
        if rest <= 0 and "voll" not in gemeldet:
            gemeldet.append("voll")
            self.hub.familie.nachricht("Für heute sind alle Nachrichten verschickt. Morgen können wir wieder schreiben! 💛", quelle="Franzi",
                                       bleibt=True, symbol="📺")
            bild = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "bilder", "franzi", "versteck.png")
            name = self.hub.einstellungen.get("name") or "FernsehFranzi"
            for c in ziele:
                if c.get("eltern"):
                    continue
                try:
                    with open(bild, "rb") as f:
                        roh = f.read()
                    self._hochladen("sendPhoto", "photo", c["id"], roh, "franzi.png", "image/png",
                                    "📺 Franzi: %s hat für heute alle Nachrichten verschickt. Morgen könnt ihr wieder schreiben! 👋" % name)
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Grenze: %s", self._ohne_token(fehler))
        elif rest > 0 and anzahl >= grenze * self.WARNEN_AB and "warnung" not in gemeldet:
            gemeldet.append("warnung")
            self.hub.melde("Noch %d %s heute – danach geht es morgen weiter." % (rest, "Nachricht" if rest == 1 else "Nachrichten"))
        with self._sperre:
            self._speichern()

    def gruppe(self, chat):
        """8.0.57: Gruppe zu einer negativen Nummer (-1 = erste Gruppe) oder None."""
        g = self.einstellungen().get("gruppen") or []
        return g[-chat - 1] if isinstance(chat, int) and chat < 0 and -chat <= len(g) else None

    def _ziele(self, chat):
        """Ein Kontakt oder alle Mitglieder einer Gruppe, denen das Kind schreiben darf."""
        gr = self.gruppe(chat)
        erlaubt = self.schreibbar()
        ziele = [c for c in erlaubt if c["id"] in gr["mitglieder"]] if gr else [c for c in erlaubt if c["id"] == chat]
        if not ziele:
            raise ValueError("Diesem Kontakt kannst du nicht schreiben." if not gr else "In dieser Gruppe darfst du gerade niemandem schreiben.")
        return ziele

    # 8.0.57: Sticker - eines der 3D-Bilder (web/icons) als Bild an einen Kontakt oder eine Gruppe
    def senden_sticker(self, chat, code):
        if not re.fullmatch(r"[0-9a-f]{2,6}(-[0-9a-f]{2,6})?", str(code or "")):
            raise ValueError("Unbekannter Sticker.")
        pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "icons", code + ".png")
        if not os.path.isfile(pfad):
            raise ValueError("Unbekannter Sticker.")
        ziele = self._ziele(chat)
        if not all(c["eltern"] or c["medien"] for c in ziele):
            raise ValueError("Sticker gehen nur an Kontakte, die Bilder bekommen dürfen.")
        self._darf_senden()
        with open(pfad, "rb") as f:
            roh = f.read()
        name = self.hub.einstellungen.get("name") or "FernsehFranzi"
        for c in ziele:
            try:
                self._hochladen("sendPhoto", "photo", c["id"], roh, "sticker.png", "image/png", "😀 " + name)
            except (OSError, ValueError) as fehler:
                log.warning("Telegram-Sticker: %s", self._ohne_token(fehler))
                raise ValueError("Der Sticker ging gerade nicht raus.") from None
            self._merke(c["id"], "raus", "😀 Sticker", medium={"art": "sticker", "code": code})
            if self.mitlesen(c):
                self.melde_eltern("freunde", "%s an %s %s: 😀 Sticker" % (name, c["symbol"], c["name"]))
        self._gezaehlt(ziele)
        return [c["name"] for c in ziele]

    def _ziel(self, chat):
        if not self.aktiv():
            raise ValueError("Telegram ist nicht eingerichtet.")
        c = next((x for x in self.schreibbar() if x["id"] == chat), None)
        if c is None:
            raise ValueError("Diesem Kontakt kannst du nicht schreiben.")
        if not (c["eltern"] or c["medien"]):
            raise ValueError("An %s gehen nur Texte." % c["name"])
        return c

    def _hochladen(self, methode, feld, chat_id, roh, dateiname, typ, text=""):
        grenze = "----FF" + secrets.token_hex(12)
        teile = [("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (grenze, n, w)).encode()
                 for n, w in (("chat_id", str(chat_id)), ("caption", text[:900]))]
        teile.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                      % (grenze, feld, dateiname, typ)).encode() + roh + b"\r\n")
        teile.append(("--%s--\r\n" % grenze).encode())
        anfrage = urllib.request.Request("%s/bot%s/%s" % (BASIS, self.einstellungen()["token"], methode), data=b"".join(teile),
                                         headers={"Content-Type": "multipart/form-data; boundary=" + grenze})
        with urllib.request.urlopen(anfrage, timeout=60) as a:
            if not json.loads(a.read().decode()).get("ok"):
                raise OSError("Telegram hat die Datei abgelehnt.")

    def senden_sprache(self, chat, roh):
        """Sprachnachricht vom Fernseher (Aufnahme des Browsers, WebM/Opus). Mit ffmpeg ohne Umrechnen in OGG umgepackt
        (= echte Sprachnachricht), sonst als Audiodatei."""
        c = self._ziel(chat)
        if not roh or len(roh) > SPRACHE_MAX:
            raise ValueError("Die Aufnahme ist leer oder zu lang.")
        self._darf_senden()
        name = self.hub.einstellungen.get("name") or "FernsehFranzi"
        ogg = self.hub.system.als_ogg(roh) if hasattr(self.hub.system, "als_ogg") else None
        try:
            if ogg:
                self._hochladen("sendVoice", "voice", c["id"], ogg, "sprache.ogg", "audio/ogg", "🎙️ " + name)
            else:
                self._hochladen("sendDocument", "document", c["id"], roh, "sprachnachricht.webm", "audio/webm", "🎙️ " + name)
        except (OSError, ValueError) as fehler:
            log.warning("Telegram-Sprache: %s", self._ohne_token(fehler))
            raise ValueError("Die Sprachnachricht ging gerade nicht raus.") from None
        datei = None
        if ogg:                                       # 8.0.93: die Eltern können die Sprachnachricht des Kindes nachhören
            try:
                datei = self._ablegen(ogg, "ogg")
            except OSError as fehler:
                log.warning("Sprachnachricht nicht abgelegt: %s", fehler)
        self._merke(c["id"], "raus", "🎙️ Sprachnachricht", medium={"art": "sprache", "datei": datei} if datei else None)
        if self.mitlesen(c):
            self.melde_eltern("freunde", "%s an %s %s: 🎙️ Sprachnachricht" % (name, c["symbol"], c["name"]))
        self._gezaehlt([c])
        return c["name"]

    def senden_bildschirm(self, chat):
        """Das letzte Bild vom Fernseher (BLAU, höchstens 30 Minuten alt) an einen Kontakt."""
        c = self._ziel(chat)
        self._darf_senden()
        bild = self.hub.kind_foto_bild()                 # das Foto, das das Kind mit BLAU gemacht hat
        if bild is None:
            raise ValueError("Mach zuerst mit der blauen Taste ein Foto vom Fernseher.")
        name = self.hub.einstellungen.get("name") or "FernsehFranzi"
        try:
            self._hochladen("sendPhoto", "photo", c["id"], bild, "fernseher.jpg", "image/jpeg", "📺 " + name)
        except (OSError, ValueError) as fehler:
            log.warning("Telegram-Bild: %s", self._ohne_token(fehler))
            raise ValueError("Das Bild ging gerade nicht raus.") from None
        self._merke(c["id"], "raus", "📸 Bild vom Fernseher")
        if self.mitlesen(c):
            self.melde_eltern("freunde", "%s an %s %s: 📸 Bild vom Fernseher" % (name, c["symbol"], c["name"]))
        self._gezaehlt([c])
        return c["name"]
