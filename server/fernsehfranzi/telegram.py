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

8.0.288: Knöpfe statt Tipp-Befehle. Meldungen, auf die die Eltern antworten (Zeit-Bitte, gesperrte Seite, Aufgabe aus
„Mein Tag“, unbekannter Kontakt), kommen mit Knöpfen (InlineKeyboard). Wer tippt, löst dasselbe aus wie der Befehl; danach
ändert sich die Meldung bei ALLEN Eltern auf das Ergebnis (editMessageText) - keiner antwortet doppelt. Die alten Befehle
bleiben. Dazu: Befehlsmenü nur für Eltern (setMyCommands je Chat), /jetzt (was läuft, mit Knöpfen: Pause, Beenden,
+15 min, Gute Nacht) und /erinnern 18:00 Text (Erinnerung heute am Fernseher).

4.4: Fotos, Sprachnachrichten, Musik und kurze Videos kommen ans TV (Recht je Kontakt "medien"; Eltern dürfen immer).
Gespeichert in <daten>/medien/, nach MEDIEN_TAGE Tagen (und über MEDIEN_MAX_MB) löscht der Pi sie selbst. Was das
Kind ins Album übernimmt, wandert nach <daten>/album/ und bleibt (zählt zum Speicherplatz des Kindes).

8.0.305: Eltern-Bot (freiwillig, "eltern_token"). Ist er eingetragen, laufen alle Meldungen, Knöpfe, Berichte und das
Befehlsmenü über ihn; der Familien-Bot ("token") bleibt fürs Schreiben mit dem Kind. Befehle gehen in beiden. Welcher Bot
gerade spricht, merkt sich der Thread (self._kanal.eltern) - so bleibt _aufruf(methode, daten, timeout) unverändert.
Dazu /umfrage Frage | A | B (das Kind wählt am Fernseher, das Ergebnis geht an alle Eltern) und sonntags der
Wochenbericht als Bild (bericht_bild.py, nur wenn PIL da ist).
"""
import contextlib
import functools
import json
import logging
import os
import re
import secrets
import ssl
import threading
from threading import local as faden_lokal
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from . import daten as daten_mod, klaenge, profile as profile_mod, schulbot as schulbot_mod, tls as tls_mod, zeitkonto

log = logging.getLogger("fernsehfranzi.telegram")

BASIS = "https://api.telegram.org"          # Tests setzen hier eine Attrappe ein
VORGABE = {"aktiv": False, "token": "", "chats": [], "antworten": [
    "👍 Okay!", "Komme gleich!", "Bin fertig!", "Ich hab dich lieb ❤️", "Kannst du kurz kommen?", "Gute Nacht 🌙"],
    "eigene_texte": True, "bericht_uhr": "19:30", "sperrzeit_still": True,
    "senden_pro_tag": 60, "gruppen": [], "eltern_token": ""}          # 8.0.18 · 8.0.57: Gruppen (z. B. Oma + Opa) · 8.0.305
GRUPPEN_MAX = 5
EIGENER_TEXT_MAX = 300
VERSTECKT = "••••••••"                       # so zeigt die Eltern-Seite einen gesetzten Token
# 8.1: /zeit 15 <art> - gezielte Zusatzzeit (Wort im Chat -> zeitkonto.TOEPFE)
ZEIT_TOEPFE = {"alles": "alle", "alle": "alle", "spiele": "gaming", "gaming": "gaming", "internet": "internet", "filme": "multimedia",
               "videos": "multimedia", "multimedia": "multimedia", "bildschirm": "bildschirm", "bildschirmzeit": "bildschirm"}
SENDEN_ABSTAND_S = 5                         # 8.0.18: für Gespräche mit Freunden kürzer (vorher 10)
SENDEN_PRO_TAG = 60                          # Vorgabe; die Eltern stellen 10 bis 300 ein (vorher fest 40)
SPRACHE_MAX = 2 * 1024 * 1024                # Sprachnachricht vom Fernseher (etwa 2 Minuten)
KONTAKT_FELDER = {"id", "name", "symbol", "eltern", "darf_schreiben", "eigene_texte", "nur_freizeit", "medien", "meldungen",
                  "klang", "mitlesen", "schule"}    # 5.2: eigener Klang je Kontakt · 8.0.18: Mitlesen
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
                 "pin": "Falsche Eltern-PIN (wichtig – besser anlassen)",
                 "kreativ": "Kreatives: eigene Lieder aus dem Liederbuch (mit Text)",           # 8.0.294
                 "drucken": "Drucken: Bitten mit Vorschau und Knöpfen",                      # 9.0.4
                 "antwort": "Euer Kind antwortet euch aus seinem Postfach",
                 "post": "E-Mail: Freigaben und neue Post",                                 # 8.0.304
                 "kalender": "Kalender: Geschenk-Erinnerung vor Geburtstagen"}               # 8.1
MEDIEN_TAGE = 7
MEDIEN_MAX_MB = 200
DATEI_MAX = 20 * 1024 * 1024                 # mehr gibt die Bot-Schnittstelle ohnehin nicht heraus
MEDIUM_NAME = re.compile(r"m[0-9]{10}-[a-z0-9]{6}\.(jpg|ogg|mp3|mp4|m4a)\Z")
MEDIEN_TEXT = {"foto": "📷 Foto", "sprache": "🎙️ Sprachnachricht", "musik": "🎵 Musik", "video": "🎬 Video"}
VERLAUF_MAX = 50
VERLAUF_TAGE = 30
KNOPF_MELDUNGEN_MAX = 40                     # 8.0.288: so viele Meldungen mit Knöpfen merkt sich der Bot (je Meldung alle Eltern)
ERINNERN_MAX = 10
FRAGEN_S = 60                                 # v9: so oft wird eine gescheiterte Rückfrage „Für wen ist das?“ wiederholt
# 8.0.293: Reaktionen vom Fernseher - nur Emojis, die Telegram als Reaktion erlaubt (Auswahl für Kinder)
REAKTIONEN = ("👍", "❤", "😁", "🤩", "🎉", "👏", "🤗", "😢", "🎅", "🎄")
# 8.0.288: Befehlsmenü (nur in Eltern-Chats sichtbar)
MENUE = [("jetzt", "Was läuft gerade – mit Knöpfen"), ("status", "Restzeit und was läuft"), ("zeit", "Extra-Zeit: /zeit 15, 30 oder frei"),
         ("sperren", "Fernseher sperren"), ("freigeben", "Sperre aufheben"), ("auszeit", "Auszeit mit Countdown: /auszeit 15"),
         ("erinnern", "Erinnerung heute: /erinnern 18:00 Zähne putzen"), ("termin", "In den Kalender: /termin 24.12. 18:00 Bescherung"),
         ("termine", "Kalender: die nächsten zwei Wochen"), ("foto", "Bild vom Fernseher"), ("bericht", "Tagesbericht"),
         ("umfrage", "Frage ans Kind: /umfrage Was essen wir? | Pizza | Nudeln"), ("woche", "Wochenbericht als Bild"),
         ("gutenacht", "Gute Nacht starten"), ("freunde", "Freunde und Mitlesen"), ("zertifikat", "Zertifikat fürs Handy, für die Eltern-App"), ("hilfe", "Alle Befehle")]
UMFRAGE_OPTIONEN = (2, 4)
# 9.0.5: Befehle nach Themen, zum Nachschlagen auf der Eltern-Seite: (Symbol, Titel, Farbe, [(so tippt man es, was passiert)])
BEFEHL_GRUPPEN = [
    ("🏫", "Klassenkiste", "blau", [
        ("/schule", "Alles auf einen Blick, mit Knöpfen zum Öffnen"), ("/hausaufgaben", "Ansehen, bestätigen, Notiz an die Lehrkraft"), ("/plan", "Stundenplan, auch /plan morgen oder /plan freitag"),
        ("/mitteilungen", "Lesen, abstimmen, reagieren, kommentieren"), ("/schulpost", "Gespräche mit Lehrkräften und Gruppen lesen und beantworten"),
        ("/briefe", "Elternbriefe lesen und beantworten"), ("/schreiben", "Einer Lehrkraft schreiben"), ("/krank heute", "Kind krankmelden, auch /krank morgen bis freitag"),
        ("/schultermine", "Was in der Schule ansteht"), ("/sprechtag", "Zeit beim Elternsprechtag buchen oder absagen")]),
    ("⏳", "Zeit und Fernseher", "orange", [
        ("/jetzt", "Was gerade läuft, mit Knöpfen für Pause, Beenden und mehr Zeit"), ("/status", "Restzeit und was läuft"), ("/zeit 15", "Mehr Zeit: 15, 30 oder frei. Gezielt: /zeit 15 filme"),
        ("/keinezeit", "Bitte um mehr Zeit ablehnen"), ("/auszeit 15", "Pause mit Countdown"), ("/sperren", "Fernseher sperren, auf Wunsch mit Text"), ("/freigeben", "Sperre aufheben"),
        ("/gutenacht", "Gute Nacht starten"), ("/aus", "Fernseher ausschalten"), ("/foto", "Bild vom Fernseher"), ("/zertifikat", "Datei fürs Handy, damit sich die Eltern-Seite als App installieren lässt")]),
    ("📋", "Alltag", "gruen", [
        ("/erinnern 18:00 Zähne putzen", "Erinnerung am Fernseher"), ("/umfrage Was essen wir? | Pizza | Nudeln", "Euer Kind wählt am Fernseher"),
        ("/termin 24.12. 18:00 Bescherung", "In den Kalender eintragen"), ("/termine", "Kalender der nächsten zwei Wochen"), ("/ja 3", "Aufgabe aus „Mein Tag“ bestätigen, /nein 3 lehnt ab"),
        ("/erlauben 2", "Gesperrte Seite freigeben, /ablehnen 2 lehnt ab"), ("/bericht", "Tagesbericht jetzt"), ("/woche", "Wochenbericht als Bild")]),
    ("💬", "Freunde und Nachrichten", "rosa", [
        ("/freunde", "Freunde und wer mitliest"), ("/mehr 20", "Heute 20 Nachrichten mehr"), ("/stumm Lena heute", "Mitlesen bei Lena still, auch 2h oder immer"), ("/laut Lena", "Mitlesen wieder an")])]


def kontakt(c):
    """Ein Chat mit allen Feldern. Fehlt "eltern", ist es ein Eintrag von vor 4.3 = Eltern."""
    voll = dict(KONTAKT_ALT if "eltern" not in c else KONTAKT_NEU)
    voll.update(c)
    if isinstance(voll.get("id"), int) and voll["id"] < 0:           # v9: Gruppe oder Kanal - dort liest und schreibt jeder mit
        voll["eltern"] = False
    return voll


def einstellungen(gespeichert):
    t = dict(VORGABE)
    t.update(gespeichert or {})
    t["chats"] = [kontakt(c) for c in t["chats"] if isinstance(c, dict)] if isinstance(t["chats"], list) else t["chats"]
    return t


def pruefe(t):
    if not isinstance(t, dict) or set(t) - set(VORGABE):
        raise ValueError("Telegram: unbekannte Felder.")
    if any(isinstance(c, dict) and isinstance(c.get("id"), int) and c["id"] < 0 and c.get("eltern") is True
           for c in (t.get("chats") if isinstance(t.get("chats"), list) else [])):
        raise ValueError("Telegram: Eine Gruppe kann nicht „Eltern“ sein, sonst dürfte jeder in der Gruppe alles. Bitte jeden Elternteil einzeln eintragen.")
    t = einstellungen(t)
    if not isinstance(t["aktiv"], bool):
        raise ValueError("Telegram: an/aus muss ja/nein sein.")
    if t["token"] and (not isinstance(t["token"], str) or ":" not in t["token"] or len(t["token"]) > 100):
        raise ValueError("Telegram: Der Bot-Token sieht nicht richtig aus (Zahl:Buchstaben von @BotFather).")
    if t["eltern_token"] and (not isinstance(t["eltern_token"], str) or ":" not in t["eltern_token"] or len(t["eltern_token"]) > 100):
        raise ValueError("Telegram: Der Token des Eltern-Bots sieht nicht richtig aus (Zahl:Buchstaben von @BotFather).")
    if t["eltern_token"] and t["eltern_token"] == t["token"]:
        raise ValueError("Telegram: Der Eltern-Bot braucht einen eigenen Bot (zweiter Token von @BotFather).")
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
        if not isinstance(c.get("schule", True), bool):                     # 9.0.5
            raise ValueError("Telegram: Klassenkiste bei %s muss ja/nein sein." % c["name"])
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


class Fach:
    """v9: Was zu einer Person gehört - ``telegram-verlauf.json`` in ihrem Ordner (beim ersten Profil dieselbe Datei wie in 8.x)."""

    def __init__(self, pfad):
        self.pfad = pfad
        g = daten_mod.lies_json(pfad, {}) or {}
        g = g if isinstance(g, dict) else {}

        def feld(name, art):
            return g[name] if isinstance(g.get(name), art) else art()
        self.verlauf = feld("kontakte", dict)
        self.wartend = feld("wartend", list)
        self.zaehler = feld("zaehler", dict)            # 8.0.18: {"datum", "anzahl", "extra"}
        self.stumm = feld("stumm", dict)                # {chat_id: ISO-Zeit oder "immer"}
        self.gelesen_bis = feld("gelesen", dict)        # {chat_id: ISO-Zeit} - die Person hat gelesen
        self.vip_bis = str(g.get("vip_bis") or "")      # VIP-Gutschein: bis dahin Freunde auch in der Sperrzeit
        self.erinnern = [e for e in feld("erinnern", list) if isinstance(e, dict)][:ERINNERN_MAX]   # 8.0.288: {"zeit": ISO, "text", "von"}
        self.fragen = [f for f in feld("fragen", list) if isinstance(f, dict)]        # v9: „An wen?“ noch offen

    def speichern(self):
        os.makedirs(os.path.dirname(self.pfad), exist_ok=True)
        daten_mod.schreibe_json(self.pfad, {"kontakte": self.verlauf, "wartend": self.wartend, "zaehler": self.zaehler, "stumm": self.stumm,
                                            "gelesen": self.gelesen_bis, "vip_bis": self.vip_bis, "erinnern": self.erinnern,
                                            **({"fragen": self.fragen} if self.fragen else {})})


def _im_fach(name):
    """Eigenschaft von Telegram, die im Fach der gerade gemeinten Person liegt."""
    return property(lambda self: getattr(self.fach(), name), lambda self, wert: setattr(self.fach(), name, wert))


def _bleibt_bei_der_person(tun):
    """Wechselt mittendrin das Profil, gehört der Rest trotzdem der Person, die angefangen hat."""
    @functools.wraps(tun)
    def lauf(self, *a, **k):
        with self.fuer(self.person()):
            return tun(self, *a, **k)
    return lauf


class Telegram:
    verlauf, wartend, zaehler, stumm = _im_fach("verlauf"), _im_fach("wartend"), _im_fach("zaehler"), _im_fach("stumm")
    gelesen_bis, vip_bis, erinnern = _im_fach("gelesen_bis"), _im_fach("vip_bis"), _im_fach("erinnern")

    def __init__(self, hub):
        self.hub = hub
        self.unbekannt = []               # [{"id", "name", "text"}] - für die Eltern-Seite
        self._versatz = 0
        self._gesendet = []               # Zeitpunkte (monoton) - gegen zu viele Nachrichten
        self._lauf = None
        self._halt = threading.Event()
        self._sperre = threading.Lock()
        self._faecher = {}                # v9: Profil -> Fach (Verlauf, Zähler, Gelesen-Stand, Wartendes)
        self.knopf_meldungen = {}                # 8.0.288: Schlüssel -> [(chat_id, message_id)] (nur im Speicher)
        self._fach_sperre = threading.RLock()
        self._frage_sperre = threading.Lock()    # v9: eine Rückfrage geht nur einmal hinaus
        self._gefragt_um = float("-inf")
        self._gestoert = set()                   # v9: Profile, deren Zustellung gerade scheitert (einmal ins Protokoll)
        self._kanal = faden_lokal()              # 8.0.305: spricht dieser Thread über den Eltern-Bot?
        self._versatz_eltern = 0
        self._lauf_eltern = None
        self._unbekannt_gemeldet = set()
        self._stoerung, self._doppelt = {}, {}    # v9: "familie"/"eltern" -> warum Telegram nichts abholt; 409 in Folge

        self._bots = {}                                # 9.0.5: "familie"/"eltern" -> (Token-Merkwert, Name, @name)
        self.schulbot = schulbot_mod.Schulbot(self)    # 9.0.5: die Klassenkiste im Chat der Eltern

        jetzt = hub.uhr()                         # nach einem Neustart am Abend nicht gleich noch einen Bericht
        self._bericht_tag = jetzt.date().isoformat() if jetzt.strftime("%H:%M") >= self.einstellungen()["bericht_uhr"] else None

    def einstellungen(self):
        return einstellungen(self.hub.einstellungen.get("telegram"))

    def aktiv(self):
        t = self.einstellungen()
        return bool(t["aktiv"] and t["token"])

    def _ohne_token(self, text):
        t = self.einstellungen()
        text = str(text)
        for token in (t["token"], t.get("eltern_token")):
            if token:
                text = text.replace(token, "…")
        return text

    def eltern_bot(self):
        """8.0.305: Gibt es einen eigenen Eltern-Bot?"""
        return bool(self.aktiv() and self.einstellungen().get("eltern_token"))

    def _token(self):
        t = self.einstellungen()
        return t["eltern_token"] if getattr(self._kanal, "eltern", False) and t.get("eltern_token") else t["token"]

    def _ueber_eltern_bot(self, tun):
        """Für Hintergrund-Threads: tun() spricht über den Eltern-Bot (wenn es ihn gibt)."""
        def lauf():
            self._kanal.eltern = True
            tun()
        return lauf

    # ------------------------------------------------------------ Thread
    def neu_starten(self):
        self._halt.set()
        if self._lauf and self._lauf.is_alive():
            self._lauf.join(timeout=2)
        self._halt = threading.Event()
        self._stoerung, self._doppelt = {}, {}
        if self.aktiv():
            self._lauf = threading.Thread(target=self._schleife, args=(self._halt,), daemon=True, name="telegram")
            self._lauf.start()
            if self.eltern_bot():                                         # 8.0.305
                self._lauf_eltern = threading.Thread(target=self._schleife_eltern, args=(self._halt,), daemon=True,
                                                     name="telegram-eltern")
                self._lauf_eltern.start()

    def _aufruf(self, methode, daten, timeout=40):
        anfrage = urllib.request.Request("%s/bot%s/%s" % (BASIS, self._token(), methode),
                                         data=json.dumps(daten).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            ergebnis = json.loads(antwort.read().decode("utf-8"))
        if not ergebnis.get("ok"):
            raise OSError(ergebnis.get("description", "Telegram-Fehler"))
        return ergebnis.get("result")

    # ------------------------------------------------------------ v9: Warum kommen Knöpfe und Befehle nicht an?
    def _bot(self):
        return "eltern" if getattr(self._kanal, "eltern", False) else "familie"

    def _abruf_ging(self):
        self._stoerung.pop(self._bot(), None)
        self._doppelt.pop(self._bot(), None)

    def _abruf_fehler(self, fehler):
        """Abholen misslang: 409 (ein fremder Server hat den Bot, oder ein zweites Gerät fragt ab) und 401 (Token gilt nicht) für die
        Eltern-Seite merken. Der fremde Server bleibt eingetragen - lösen können das nur die Eltern bei @BotFather."""
        bot, code = self._bot(), getattr(fehler, "code", None)
        if code in (401, 404):
            self._stoerung[bot] = {"grund": "token", "server": ""}
        elif code == 409:
            self._doppelt[bot] = self._doppelt.get(bot, 0) + 1
            server = self._fremder_server()
            if server:
                self._stoerung[bot] = {"grund": "webhook", "server": server}
            elif self._doppelt[bot] >= 4:              # nach einem Neustart läuft die alte Abfrage bis zu 25 Sekunden weiter
                self._stoerung[bot] = {"grund": "doppelt", "server": ""}

    def _fremder_server(self):
        """Nur der Name des Servers, an den Telegram gerade ausliefert ("" = keiner). Die ganze Adresse kann den Token enthalten."""
        try:
            url = str((self._aufruf("getWebhookInfo", {}, timeout=10) or {}).get("url") or "")
        except (OSError, ValueError):
            return ""
        return (urllib.parse.urlsplit(url).hostname or "unbekannt")[:120] if url else ""

    def stoerungen(self):
        return {bot: dict(s) for bot, s in list(self._stoerung.items())}

    def verbindung_pruefen(self):
        """Knopf „Jetzt prüfen“ der Eltern-Seite: fragt beide Bots sofort, ohne etwas zu ändern."""
        if not self.aktiv():
            raise ValueError("Telegram ist ausgeschaltet.")
        aus, vorher = [], getattr(self._kanal, "eltern", False)
        try:
            for bot in ("familie", "eltern") if self.eltern_bot() else ("familie",):
                self._kanal.eltern = bot == "eltern"
                try:
                    url = str((self._aufruf("getWebhookInfo", {}, timeout=10) or {}).get("url") or "")
                except (OSError, ValueError) as fehler:
                    if getattr(fehler, "code", None) in (401, 404):
                        self._stoerung[bot] = {"grund": "token", "server": ""}
                    else:
                        aus.append(bot)
                    continue
                if url:
                    self._stoerung[bot] = {"grund": "webhook", "server": (urllib.parse.urlsplit(url).hostname or "unbekannt")[:120]}
                elif self._stoerung.get(bot, {}).get("grund") != "doppelt":      # ob ein zweites Gerät abfragt, zeigt erst der nächste Abruf
                    self._stoerung.pop(bot, None)
        finally:
            self._kanal.eltern = vorher
        return {"stoerungen": self.stoerungen(), "nicht_erreicht": aus}

    def bot_namen(self):
        """9.0.5: Wie heißen die Bots? Einmal je Token gefragt - für den Knopf „Bot öffnen“ (t.me/name)."""
        aus, vorher = {}, getattr(self._kanal, "eltern", False)
        try:
            for bot in ("familie", "eltern") if self.eltern_bot() else ("familie",) if self.aktiv() else ():
                self._kanal.eltern = bot == "eltern"
                marke = hash(self._token())
                if self._bots.get(bot, ("",))[0] != marke:
                    try:
                        ich = self._aufruf("getMe", {}, timeout=6)
                        name = str(ich.get("username") or "")
                        self._bots[bot] = (marke, str(ich.get("first_name") or "")[:60], name if re.fullmatch(r"[A-Za-z0-9_]{3,64}", name) else "")
                    except (OSError, ValueError, AttributeError):
                        continue
                aus[bot] = {"name": self._bots[bot][1], "adresse": self._bots[bot][2]}
        finally:
            self._kanal.eltern = vorher
        return aus

    def seite(self):
        """9.0.5: Was die Telegram-Seite zusätzlich braucht (mit Abruf nach außen, darum nicht in eltern_daten)."""
        konto = self.hub.klassenkiste.konto()
        gesendet, grenze = self.zaehler_heute()
        return {"bots": self.bot_namen(), "klassenkiste": {k: konto[k] for k in ("verbunden", "abgelaufen", "name", "melden", "eingerichtet")},
                "befehle": [{"symbol": s, "titel": t, "farbe": f, "befehle": [{"befehl": b, "text": x} for b, x in liste]} for s, t, f, liste in BEFEHL_GRUPPEN],
                "gesendet": gesendet, "grenze": grenze}

    def _zertifikat(self, c):
        """9.0.5: Die CA des Fernsehers als Datei (öffentlich, kein Geheimnis). Direkt vom Fernseher bricht Chrome am Handy den
        Download mitunter ab, solange es dem Zertifikat noch nicht vertraut - genau dafür wird es aber gebraucht."""
        pem = tls_mod.ca_pem(self.hub.ordner) if self.hub.heimnetz_tls() else None
        if not pem:
            raise ValueError("Schaltet zuerst auf der Eltern-Seite unter „Gerät & Aussehen“ HTTPS ein.")
        self._hochladen("sendDocument", "document", c["id"], ssl.PEM_cert_to_DER_cert(pem), "fernsehfranzi-ca.crt", "application/x-x509-ca-cert",
                        "🔒 Zertifikat eures Fernsehers\n\n1. Datei über ⋮ in „Downloads“ speichern.\n2. In den Android-Einstellungen nach „CA-Zertifikat“ "
                        "suchen, „CA-Zertifikat“ wählen (nicht WLAN, nicht VPN und Apps) und diese Datei nehmen.\n3. Chrome ganz schließen und öffnen:\n%s\n"
                        "4. Im Menü ⋮ „App installieren“ wählen." % "\noder ".join(self.hub.lan_adressen()))

    def zertifikat_senden(self, chat_id):
        return self.probe(chat_id, self._zertifikat)

    def probe(self, chat_id, tun=None):
        """9.0.5: Testnachricht an einen Elternteil - kommt sie an, stimmt der ganze Weg. ``tun(kontakt)`` schickt stattdessen etwas anderes."""
        c = self.kontakt_von(chat_id)
        if not self.aktiv() or not c or not c["eltern"]:
            raise ValueError("Telegram ist aus oder das ist kein Eltern-Kontakt.")
        vorher, self._kanal.eltern = getattr(self._kanal, "eltern", False), self.eltern_bot()
        try:
            if tun:
                tun(c)
                return {"name": c["name"]}
            self._aufruf("sendMessage", {"chat_id": c["id"], "text": "✅ Testnachricht von eurem Fernseher. Alles richtig eingestellt!\n\n/hilfe zeigt alle Befehle.", **({"reply_markup": {
                "inline_keyboard": [[{"text": "🏫 Klassenkiste öffnen", "callback_data": "s:s"}]]}} if self.schulbot.befehle(c) else {})}, timeout=10)
        except (OSError, json.JSONDecodeError) as fehler:
            if getattr(fehler, "code", None) in (400, 403):
                raise ValueError("%s hat dem %s noch nicht geschrieben. Öffnet ihn in Telegram und tippt auf „Start“." % (c["name"], "Eltern-Bot" if self.eltern_bot() else "Bot")) from None
            log.warning("Telegram-Test: %s", self._ohne_token(fehler))
            raise ValueError("Telegram ist gerade nicht erreichbar.") from None
        finally:
            self._kanal.eltern = vorher
        return {"name": c["name"]}

    @staticmethod
    def _einzeln(tun, was):
        """v9: Eine einzelne Nachricht darf den Abruf nie beenden - sonst wäre der Bot bis zum Neustart taub."""
        try:
            tun(was)
        except (OSError, ValueError):
            raise
        except Exception:                                    # noqa: BLE001 - der Inhalt kommt von außen
            log.exception("Telegram: Eine Nachricht ließ sich nicht verarbeiten.")

    def _schleife(self, halt):
        pause = 1
        self.menue_setzen()
        while not halt.is_set():
            try:
                for u in self._aufruf("getUpdates", {"offset": self._versatz, "timeout": 25}) or []:
                    self._versatz = max(self._versatz, int(u.get("update_id", 0)) + 1)
                    if u.get("callback_query"):                   # 8.0.288: ein Knopf wurde getippt
                        self._einzeln(self.knopf, u["callback_query"])
                    else:
                        self._einzeln(self.empfangen, u.get("message") or {})
                pause = 1
                self._abruf_ging()
            except (OSError, ValueError) as fehler:
                self._abruf_fehler(fehler)
                log.warning("Telegram: %s", self._ohne_token(fehler))
                halt.wait(pause)
                pause = min(pause * 2, 300)

    def _schleife_eltern(self, halt):
        """8.0.305: Abruf des Eltern-Bots - nur Eltern; Knöpfe und Befehle, keine Nachrichten ans Kind."""
        self._kanal.eltern = True
        pause = 1
        self.menue_setzen()
        while not halt.is_set():
            try:
                for u in self._aufruf("getUpdates", {"offset": self._versatz_eltern, "timeout": 25}) or []:
                    self._versatz_eltern = max(self._versatz_eltern, int(u.get("update_id", 0)) + 1)
                    if u.get("callback_query"):
                        self._einzeln(self.knopf, u["callback_query"])
                    else:
                        self._einzeln(self.empfangen_eltern, u.get("message") or {})
                pause = 1
                self._abruf_ging()
            except (OSError, ValueError) as fehler:
                self._abruf_fehler(fehler)
                log.warning("Telegram (Eltern-Bot): %s", self._ohne_token(fehler))
                halt.wait(pause)
                pause = min(pause * 2, 300)

    def empfangen_eltern(self, nachricht):
        chat = nachricht.get("chat") or {}
        text = str(nachricht.get("text") or "").strip()
        c = self.kontakt_von(chat.get("id"))
        if not c or not c["eltern"]:
            if chat.get("type") == "private" and isinstance(chat.get("id"), int):
                self._aufruf_sicher("sendMessage", {"chat_id": chat["id"], "text": "Dieser Bot ist nur für die Eltern."})
            return
        if text.startswith("/"):
            return self.befehl(c, text)
        if self.schulbot.text(c, nachricht, nur_antworten=False):              # 9.0.5: Antwort an die Schule
            return
        if text:
            self.antwort(c, "Das ist der Eltern-Bot – hier kommen Meldungen und Befehle (/hilfe). Nachrichten an %s schreibst du "
                            "im Familien-Bot." % (self.hub.einstellungen.get("name") or "euer Kind"))

    # ------------------------------------------------------------ 4.3: Kontakte, Verlauf, Freizeit
    def kontakt_von(self, chat_id):
        return next((c for c in self.einstellungen()["chats"] if c["id"] == chat_id), None)

    def schreibbar(self):
        """Kontakte, denen das Kind schreiben darf. 4.4: Freunde mit „nur außerhalb der Sperrzeiten“ in Sperrzeiten nicht."""
        sperre = self._sperrzeit_jetzt() and not self.vip_aktiv()       # 8.0.18: VIP-Gutschein
        return [c for c in self.kontakte()
                if c["eltern"] or (c["darf_schreiben"] and not (c["nur_freizeit"] and sperre))]

    def gesperrte_chats(self):
        """4.4: Freunde, deren Nachrichten gerade (Sperrzeit) nicht gelesen werden dürfen - nur gezählt."""
        if not self._sperrzeit_jetzt() or self.vip_aktiv():
            return set()
        return {c["id"] for c in self.kontakte() if not c["eltern"] and c["nur_freizeit"]}

    def _sperrzeit_jetzt(self):
        jetzt, pid = self.hub.uhr(), self.person()
        if pid != self.hub.profile.ablage.aktiv_id:                      # v9: ruhendes Profil - seine eigenen Regeln
            try:
                return bool(zeitkonto.aktive_sperrzeiten(jetzt, self.hub.sichten.von(pid)._regeln()))
            except ValueError:                                           # beschädigt: Was warten darf, wartet bis zur Reparatur
                return True
        return bool(zeitkonto.aktive_sperrzeiten(jetzt, self.hub.konto.regeln)) and not self.hub.konto.sonder_aktiv(jetzt)

    # ------------------------------------------------------------ v9: ein Fach je Person
    def person(self):
        """Für wen gilt das gerade? Sonst das Profil am Fernseher."""
        return getattr(self._kanal, "person", None) or self.hub.profile.ablage.aktiv_id

    @contextlib.contextmanager
    def fuer(self, pid):
        vorher, self._kanal.person = getattr(self._kanal, "person", None), pid
        try:
            yield
        finally:
            self._kanal.person = vorher

    def fach(self, pid=None):
        pid = pid or self.person()
        with self._fach_sperre:
            if pid not in self._faecher:
                self._faecher[pid] = Fach(os.path.join(self.hub.profile.ablage.ordner_von(pid), "telegram-verlauf.json"))
            return self._faecher[pid]

    def vergessen(self, pid):
        """Profil gelöscht: Seine Dateien sind umgezogen. Seine Freunde gehören wieder zum ersten Profil, bis Eltern wählen."""
        with self._fach_sperre:
            self._faecher.pop(pid, None)

    def _speichern(self):
        self.fach().speichern()

    def person_von(self, c):
        """Zu wem gehört ein Freund? (``postfach`` in den Einstellungen des Geräts, ohne Angabe das erste Profil)"""
        pid = (self.hub.einstellungen.get("postfach") or {}).get(str(c["id"]))
        return pid if pid in self.hub.postfaecher.ids() else profile_mod.STAMM_ID

    def zuordnen(self, chat_id, pid):
        """Eltern: Dieser Freund schreibt ab jetzt mit dieser Person. Gelesenes bleibt, wo es ist, Ungelesenes kommt mit."""
        c = self.kontakt_von(chat_id)
        if not c or c["eltern"]:
            raise ValueError("Diesen Freund gibt es nicht.")
        self.hub.postfaecher.pruefe_id(pid)
        vorher = self.person_von(c)
        with self.hub.lock:
            alle = {str(x["id"]) for x in self.einstellungen()["chats"]}
            p = {k: v for k, v in (self.hub.einstellungen.get("postfach") or {}).items() if k in alle}
            p[str(chat_id)] = pid
            self.hub.einstellungen["postfach"] = p
            self.hub.einstellungen_schreiben()
            if vorher != pid:
                self._mitnehmen(chat_id, vorher, pid)
        return p

    def _mitnehmen(self, chat_id, von, zu):
        """Ungelesenes und Wartendes eines Freundes zieht mit um: Beim alten Profil könnte es niemand mehr öffnen."""
        k, eingang = str(chat_id), self.hub.postfaecher
        with self._sperre:
            alt, neu = self.fach(von), self.fach(zu)
            bis, liste = alt.gelesen_bis.get(k, ""), alt.verlauf.get(k, [])
            offen = [e for e in liste if e.get("richtung") == "rein" and (e.get("wartet") or e.get("zeit", "") > bis)]
            wartend = [w for w in alt.wartend if w.get("chat") == chat_id]
            if offen or wartend:
                neu.verlauf[k] = sorted(neu.verlauf.get(k, []) + offen, key=lambda e: e.get("zeit", ""))[-VERLAUF_MAX:]
                neu.wartend = (neu.wartend + wartend)[-20:]
                neu.speichern()                                          # zuerst das Ziel: lieber doppelt als weg
                alt.verlauf[k] = [e for e in liste if e not in offen]
                alt.wartend = [w for w in alt.wartend if w not in wartend]
                alt.speichern()
        umzug = [e for e in eingang.von(von).eintraege if e["art"] == "freund" and e.get("chat") == chat_id and not e["gelesen"]]
        for e in umzug:
            eingang.von(zu).ablegen(e["zeit"], "freund", e["text"], e["quelle"], chat=chat_id, symbol=e.get("symbol"), klang=e.get("klang"))
        eingang.setzen([e["nr"] for e in umzug], "erledigt", von)

    def kontakte(self):
        """Eltern und die Freunde dieser Person."""
        pid = self.person()
        return [c for c in self.einstellungen()["chats"] if c["eltern"] or self.person_von(c) == pid]

    def name(self):
        return self.hub.profile.name(self.person())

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
        with self.fuer(self.person_von({"id": chat_id})):                 # v9: steht im Fach der Person, der dieser Freund schreibt
            return self._ist_stumm(chat_id, jetzt)

    def _ist_stumm(self, chat_id, jetzt):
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
            with self.fuer(self.person_von(c)):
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

    @_bleibt_bei_der_person
    def gelesen_setzen(self, chat_id):
        gr = self.gruppe(chat_id)                                     # 8.0.57: Gruppe = alle Mitglieder gelesen
        with self._sperre:
            for c in (gr["mitglieder"] if gr else [chat_id]):
                self.gelesen_bis[str(c)] = self.hub.uhr().isoformat(timespec="seconds")
            self._speichern()
        self.hub.postfaecher.chat_gelesen(set(gr["mitglieder"] if gr else [chat_id]), self.person())      # v9: auch im Eingang

    def freunde_ungelesen(self):
        """Ungelesene Nachrichten von Freunden (für „🔔 neu“ auf der Startseite) - ohne die, die in der Sperrzeit warten."""
        gesperrt = self.gesperrte_chats()
        return sum(self.ungelesen(c["id"]) for c in self.kontakte() if not c["eltern"] and c["id"] not in gesperrt)

    @_bleibt_bei_der_person
    def gespraeche_fuer_tv(self):
        """8.0.18: Gespräche je Kontakt für den Messenger am Fernseher (neueste oben)."""
        t = self.einstellungen()
        schreibbar = {c["id"] for c in self.schreibbar()}
        gesperrt = self.gesperrte_chats()
        aus = []
        for c in self.kontakte():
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
        namen = {c["id"]: c for c in self.kontakte()}
        for nr, gr in enumerate(t.get("gruppen") or [], 1):          # 8.0.57: Gruppen - Nachrichten der Mitglieder zusammen
            mit = [m for m in gr["mitglieder"] if m in namen]
            if not mit or (len(mit) < len(gr["mitglieder"]) and all(namen[m]["eltern"] for m in mit)):
                continue                                              # v9: Gruppe mit Freunden einer anderen Person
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

    def _merke(self, chat_id, richtung, text, wartet=False, medium=None, nachricht_id=None):
        grenze = (self.hub.uhr() - timedelta(days=VERLAUF_TAGE)).isoformat(timespec="seconds")
        with self._sperre:
            liste = [e for e in self.verlauf.get(str(chat_id), []) if e.get("zeit", "") >= grenze]
            eintrag = {"zeit": self.hub.uhr().isoformat(timespec="seconds"), "richtung": richtung, "text": text[:EIGENER_TEXT_MAX]}
            if wartet:
                eintrag["wartet"] = True
            if medium:
                eintrag["medium"] = medium
            if isinstance(nachricht_id, int):
                eintrag["mid"] = nachricht_id                      # 8.0.293: für Reaktionen
            liste.append(eintrag)
            self.verlauf[str(chat_id)] = liste[-VERLAUF_MAX:]
            self._speichern()

    def verlauf_fuer_eltern(self):
        """8.0.18: Nur Verläufe, die die Eltern mitlesen (Freund mit „mitlesen“, Eltern-Chats sowieso)."""
        aus = {}
        for pid in self.hub.postfaecher.ids():                       # v9: die Verläufe aller Personen, je Kontakt zusammen
            fach = self.fach(pid)
            for c in self.einstellungen()["chats"]:
                liste = fach.verlauf.get(str(c["id"]))
                if not liste or not (c["eltern"] or c.get("mitlesen", False)):
                    continue
                v = aus.setdefault(c["id"], {"id": c["id"], "name": c["name"], "symbol": c["symbol"], "nachrichten": [],
                                             "stumm_bis": self.fach(self.person_von(c)).stumm.get(str(c["id"]))})
                v["nachrichten"] = sorted(v["nachrichten"] + list(liste), key=lambda e: e.get("zeit", ""))
        return list(aus.values())

    def fuer_tv(self):
        t = self.einstellungen()
        anzahl, grenze = self.zaehler_heute()
        return {"aktiv": self.aktiv(), "antworten": t["antworten"], "eigene_texte": t["eigene_texte"],
                "gesendet": anzahl, "grenze": grenze, "sprache": True, "bild": True,           # 8.0.18
                "reaktionen": list(REAKTIONEN),                                              # 8.0.293
                "vip_bis": self.vip_bis[11:16] if self.vip_aktiv() else "",
                "kontakte": [{"id": c["id"], "name": c["name"], "symbol": c["symbol"],
                              "eigene_texte": bool(t["eigene_texte"] and (c["eltern"] or c["eigene_texte"]))}
                             for c in self.schreibbar()]}

    def _zeigen(self, c, text, medium=None):
        pid = self.person()
        if not c["eltern"]:                    # 8.0.18: Freunde - kein Fenster, nur kurzer Hinweis; das Gespräch steht im Messenger
            self.hub.postfaecher.zustellen(text[:80], "freund", c["name"], profil=pid, chat=c["id"], symbol=c["symbol"], klang=c.get("klang"))
            return
        self.hub.familie.nachricht(text, quelle=c["name"], art="eltern", profil=pid, bleibt=True, chat=c["id"], symbol=c["symbol"], medium=medium,
                                   klang=c.get("klang"), wecken=True)                        # 8.0.63: Eltern wecken den Fernseher

    # ------------------------------------------------------------ 4.4: Meldungen und Befehle für die Eltern
    def melde_eltern(self, art, text, ausser=None, knoepfe=None, schluessel=None, bild=None):
        """Kurze Meldung an alle Eltern-Kontakte, die diese Art nicht abgeschaltet haben (im Hintergrund).
        ausser = Chat, der es schon weiß (z. B. hat er gerade selbst geantwortet).
        8.0.288: knoepfe = [[(Text, Daten), …], …] (eine Liste je Zeile) und schluessel = Name der Meldung - dann merkt sich
        der Bot die Nachrichten und ändert sie mit abschliessen(schluessel, …) bei allen Eltern auf das Ergebnis.
        9.0.4: bild = JPEG, kommt als Foto vor dem Text (die Knöpfe hängen am Text, den kann abschliessen ändern)."""
        if not self.aktiv():
            return []
        ziele = [c for c in self.einstellungen()["chats"] if c["eltern"] and c["id"] != ausser and (c.get("meldungen") or {}).get(art, True)]
        daten = {"text": "📺 " + text}
        tasten = [[{"text": t, "callback_data": d[:64]} for t, d in zeile] for zeile in knoepfe or []]
        if schluessel:
            with self._sperre:
                self.knopf_meldungen[schluessel] = []
                while len(self.knopf_meldungen) > KNOPF_MELDUNGEN_MAX:
                    self.knopf_meldungen.pop(next(iter(self.knopf_meldungen)))

        def senden():
            for c in ziele:
                if knoepfe and not self.schulbot.darf(c):                       # 9.0.5: Knöpfe der Klassenkiste nur, wer sie benutzen darf
                    zeilen = [z for z in ([k for k in z if not k["callback_data"].startswith("s:")] for z in tasten) if z]
                    daten.pop("reply_markup", None)
                    if zeilen:
                        daten["reply_markup"] = {"inline_keyboard": zeilen}
                elif knoepfe:
                    daten["reply_markup"] = {"inline_keyboard": tasten}
                try:
                    if bild:
                        self._hochladen("sendPhoto", "photo", c["id"], bild, "blatt.jpg", "image/jpeg")
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Bild: %s", self._ohne_token(fehler))
                try:
                    erg = self._aufruf("sendMessage", dict(daten, chat_id=c["id"]), timeout=15)
                    if schluessel and isinstance(erg, dict) and erg.get("message_id"):
                        with self._sperre:
                            self.knopf_meldungen.setdefault(schluessel, []).append((c["id"], erg["message_id"]))
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Meldung: %s", self._ohne_token(fehler))
        if ziele:
            threading.Thread(target=self._ueber_eltern_bot(senden), daemon=True, name="telegram-meldung").start()
        return [c["name"] for c in ziele]

    def kind_schreibt_eltern(self, text):
        """9.0.11: Was das Kind selbst an Mama und Papa schreibt, kommt im Familien-Bot an, wo die Eltern direkt antworten können. Über den
        Eltern-Bot geht es nur, wenn jemand den Familien-Bot nie gestartet hat - verloren gehen darf es nicht."""
        if not self.aktiv():
            return []
        ziele = [c for c in self.einstellungen()["chats"] if c["eltern"] and (c.get("meldungen") or {}).get("antwort", True)]

        def senden():
            for c in ziele:
                for eltern in (False, True) if self.eltern_bot() else (False,):
                    self._kanal.eltern = eltern
                    try:
                        self._aufruf("sendMessage", {"chat_id": c["id"], "text": text}, timeout=15)
                        break
                    except (OSError, ValueError) as fehler:
                        log.warning("Telegram, Nachricht vom Kind (%s-Bot): %s", self._bot(), self._ohne_token(fehler))
        if ziele:
            threading.Thread(target=senden, daemon=True, name="telegram-kind").start()
        return [c["name"] for c in ziele]

    # ------------------------------------------------------------ 8.0.288: Knöpfe
    def abschliessen(self, schluessel, text):
        """Eine Meldung mit Knöpfen ist beantwortet: bei allen Eltern den Text ersetzen und die Knöpfe entfernen.
        Gibt zurück, wie viele Nachrichten geändert werden (0 = die Meldung kennt der Bot nicht, z. B. nach einem Neustart)."""
        with self._sperre:
            ziele = self.knopf_meldungen.pop(schluessel, [])
        if not ziele or not self.aktiv():
            return 0

        def aendern():
            for chat_id, nachricht_id in ziele:
                try:
                    self._aufruf("editMessageText", {"chat_id": chat_id, "message_id": nachricht_id, "text": "📺 " + text}, timeout=15)
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Meldung ändern: %s", self._ohne_token(fehler))
        threading.Thread(target=self._ueber_eltern_bot(aendern), daemon=True, name="telegram-aendern").start()
        return len(ziele)

    def knopf(self, cq):
        """Ein Eltern-Kontakt hat einen Knopf getippt (callback_query). Nur Eltern; Fremde bekommen nur „nicht erlaubt“."""
        c = self.kontakt_von((cq.get("from") or {}).get("id"))      # wer getippt hat (in Gruppen zählt die Person, nicht die Gruppe)
        if not c or not c["eltern"]:
            self._aufruf_sicher("answerCallbackQuery", {"callback_query_id": cq.get("id"), "text": "Nicht erlaubt."})
            return
        try:
            daten, nachricht = str(cq.get("data") or ""), cq.get("message") or {}
            if daten.startswith("s:"):                               # 9.0.5: Klassenkiste. In einer Gruppe nie, dort lesen andere mit
                if (nachricht.get("chat") or {}).get("id") != c["id"]:
                    raise ValueError("Das geht nur in eurem eigenen Chat mit dem Bot.")
                meldung = self.schulbot.knopf(c, daten, nachricht.get("message_id"))
            else:
                meldung = self.knopf_ausfuehren(c, daten)
        except ValueError as fehler:
            meldung = "⚠️ " + str(fehler)
        self._aufruf_sicher("answerCallbackQuery", {"callback_query_id": cq.get("id"), "text": meldung[:190]})

    def knopf_ausfuehren(self, c, daten):
        """Knopf-Daten -> Aktion (wie die Befehle). Gibt den kurzen Text für die Antwort zurück."""
        h, teile = self.hub, daten.split(":")
        art = teile[0]
        if art == "z" and len(teile) in (2, 3):                      # Zeit-Bitte: z:15 · z:30 · z:0, v9: mit Profil dahinter
            pid = teile[2] if len(teile) == 3 else None
            if teile[1] in ("15", "30"):
                if not h.zeitbitte_beantworten(int(teile[1]), von=c, profil=pid):       # zwei Eltern tippen gleichzeitig: nur einmal Zeit
                    return "Diese Bitte ist schon beantwortet."
                h.bonus(teile[1], "alle", profil=pid)
                return "✅ %s Minuten dazu." % teile[1]
            if teile[1] == "0":
                if not h.zeitbitte_beantworten(None, von=c, profil=pid):
                    return "Diese Bitte ist schon beantwortet."
                return "👍 Heute keine Extra-Zeit."
        if art in ("f", "a") and len(teile) == 3 and teile[1].isdigit() and teile[2] in ("j", "n"):
            nr, ja = int(teile[1]), teile[2] == "j"
            if art == "f":                                           # gesperrte Seite: f:<nr>:j|n
                f = h.frage_beantworten(nr, ja, von=c)
                return ("✅ %s erlaubt." if ja else "🚫 %s bleibt gesperrt.") % f["host"]
            h.aufgabe_bestaetigen(nr, ja, von=c, profil=h.aufgabe_von(nr))      # Aufgabe aus Mein Tag, Knopf von vor v9: a:<nr>:j|n
            return "💎 Bestätigt." if ja else "👍 Kind schaut nochmal nach."
        if art == "n" and len(teile) == 3 and teile[1].isdigit():         # v9: Empfänger einer Nachricht: n:<nr>:<profil>
            return self._empfaenger_gewaehlt(c, int(teile[1]), teile[2])
        if art == "a" and len(teile) == 4 and teile[1].isdigit() and teile[2] in ("j", "n"):      # v9: a:<nr>:j|n:<profil>
            h.aufgabe_bestaetigen(int(teile[1]), teile[2] == "j", von=c, profil=teile[3])
            return "✔ Bestätigt." if teile[2] == "j" else "👍 Kind schaut nochmal nach."
        if art == "x" and len(teile) == 3 and teile[1].isdigit() and teile[2] in ("j", "n"):   # 8.1: Löschen-Bitte aus „Meine Musik“
            b = h.meine_musik_entscheiden(int(teile[1]), teile[2] == "j", von=c)
            return ("🗑️ „%s“ gelöscht." if teile[2] == "j" else "💾 „%s“ bleibt.") % b["titel"]
        if art == "d" and len(teile) == 3 and teile[1].isdigit() and teile[2] in ("j", "n"):   # 9.0.4: Druck-Bitte
            b = h.druckstelle.entscheiden(int(teile[1]), teile[2] == "j", von=c)
            return ("🖨️ „%s“ geht an den Drucker." if teile[2] == "j" else "🚫 „%s“ wird nicht gedruckt.") % b["titel"]
        if art == "k" and len(teile) == 3 and teile[2] in ("l", "i"):   # unbekannter Kontakt: k:<chat>:l|i
            try:
                chat_id = int(teile[1])
            except ValueError:
                raise ValueError("Unbekannter Kontakt.") from None
            u = next((x for x in self.unbekannt if x["id"] == chat_id), None)
            if teile[2] == "i":
                self.unbekannt = [x for x in self.unbekannt if x["id"] != chat_id]
                self.abschliessen("kontakt-%d" % chat_id, "🙈 %s ignoriert (%s)." % (u["name"] if u else "Kontakt", c["name"]))
                return "Ignoriert."
            name = self.kontakt_anlegen(chat_id, u["name"] if u else "Neuer Kontakt")
            self.abschliessen("kontakt-%d" % chat_id, "✅ %s ist jetzt Kontakt – darf schreiben, das Kind kann noch nicht antworten "
                              "(im Elternbereich änderbar) (%s)." % (name, c["name"]))
            return "✅ %s angelegt." % name
        if art == "j" and len(teile) == 2:                           # /jetzt-Knöpfe
            if teile[1] == "pause":
                a = h.auszeit(15)
                return "⏸️ Pause bis %s Uhr." % a["bis"]
            if teile[1] == "ende":
                h.zurueck()
                return "⏹️ Zur Startseite."
            if teile[1] == "plus":
                h.bonus("15", "alle")
                return "✅ 15 Minuten dazu."
            if teile[1] == "nacht":
                h.gute_nacht_starten()
                return "🌙 Gute Nacht gestartet."
            if teile[1] == "frei":
                h.entsperren()
                return "🔓 Wieder frei."
        if art in ("m", "p") and len(teile) == 3 and teile[2] in ("s", "n", "j", "k"):   # 8.0.304: E-Mail des Kindes / unbekannter Absender
            try:
                if art == "m" and teile[2] in ("s", "k"):             # k: neue Adresse, Kontakt gleich mit erlauben
                    n = h.post_freigeben(teile[1], von=c, kontakt={} if teile[2] == "k" else None)
                    return "✅ Verschickt an %s." % n["an"]
                if art == "m" and teile[2] == "n":
                    h.post_ablehnen(teile[1], von=c)
                    return "🚫 Nicht verschickt."
                if teile[2] == "j":
                    return "✅ %s ist jetzt Kontakt." % h.post_absender_freigeben(teile[1], von=c)["name"]
                h.post_ignorieren(teile[1], von=c)
                return "🙈 Gelöscht."
            except ValueError as e:
                return str(e)
        raise ValueError("Dieser Knopf ist veraltet.")

    def kontakt_anlegen(self, chat_id, name):
        """8.0.288: Unbekannten Chat streng als Kontakt anlegen (empfangen ja; schreiben, Medien, eigene Texte aus)."""
        t = self.einstellungen()
        if self.kontakt_von(chat_id):
            return self.kontakt_von(chat_id)["name"]
        neu = dict(KONTAKT_NEU, id=chat_id, name=str(name)[:30] or "Kontakt")
        roh = dict(self.hub.einstellungen.get("telegram") or {})
        roh["chats"] = list(roh.get("chats") or []) + [{k: v for k, v in neu.items() if k in KONTAKT_FELDER}]
        self.hub.einstellungen_aendern({"telegram": roh})
        self.unbekannt = [x for x in self.unbekannt if x["id"] != chat_id]
        log.info("Telegram: %s als Kontakt angelegt (per Knopf).", neu["name"])
        return neu["name"]

    def menue_setzen(self):
        """Befehlsmenü: Eltern-Chats sehen alle Befehle, alle anderen gar keins (sie schreiben nur).
        8.0.305: Mit Eltern-Bot steht das Menü nur dort; der Familien-Bot zeigt dann gar keins."""
        if not self.aktiv():
            return
        leer = self.eltern_bot() and not getattr(self._kanal, "eltern", False)
        self._aufruf_sicher("setMyCommands", {"commands": [], "scope": {"type": "default"}})
        for c in self.einstellungen()["chats"]:
            if c["eltern"]:
                befehle = [] if leer else [{"command": n, "description": b} for n, b in MENUE[:-1] + self.schulbot.befehle(c) + MENUE[-1:]]
                self._aufruf_sicher("setMyCommands", {"commands": befehle, "scope": {"type": "chat", "chat_id": c["id"]}})

    def menue_erneuern(self):
        """9.0.5: Die Klassenkiste ist jetzt verbunden oder abgemeldet - ihre Befehle kommen und gehen mit."""
        if self.aktiv():
            threading.Thread(target=self._ueber_eltern_bot(self.menue_setzen) if self.eltern_bot() else self.menue_setzen, daemon=True, name="telegram-menue").start()

    def jetzt_knoepfe(self):
        s = self.hub.status()
        zeile1 = [("🔓 Freigeben", "j:frei")] if s.get("gesperrt") else [("⏸️ 15 min Pause", "j:pause"), ("⏹️ Beenden", "j:ende")]
        return [zeile1, [("➕ 15 min", "j:plus"), ("🌙 Gute Nacht", "j:nacht")]]

    # ------------------------------------------------------------ 8.0.288: /erinnern 18:00 Text
    def erinnern_setzen(self, c, rest):
        m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s+(.{1,120})", rest or "", re.S)
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise ValueError("So geht's: /erinnern 18:00 Zähne putzen")
        jetzt = self.hub.uhr()
        zeit = jetzt.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        if zeit <= jetzt:
            zeit += timedelta(days=1)
        with self._sperre:
            if len(self.erinnern) >= ERINNERN_MAX:
                raise ValueError("Es warten schon %d Erinnerungen." % ERINNERN_MAX)
            self.erinnern.append({"zeit": zeit.isoformat(timespec="minutes"), "text": m.group(3).strip(), "von": c["name"]})
            self.erinnern.sort(key=lambda e: e["zeit"])
            self._speichern()
        return zeit, m.group(3).strip()

    def _erinnern_takt(self, jetzt):
        self._je_person(lambda: self._erinnern_zustellen(jetzt))         # v9: auch für Personen, die gerade nicht schauen

    def _je_person(self, tun):
        """Für jede Person einmal. Was bei einer nicht geht, hält die anderen nicht auf."""
        for pid in self.hub.postfaecher.ids():
            try:
                with self.fuer(pid):
                    tun()
                self._gestoert.discard(pid)
            except Exception as fehler:   # noqa: BLE001
                if pid not in self._gestoert:
                    self._gestoert.add(pid)
                    log.error("Telegram: Zustellen an Profil %s ging nicht (%s) - neuer Versuch folgt.", pid, fehler)

    def _erinnern_zustellen(self, jetzt):
        faellig = [e for e in self.erinnern if e.get("zeit", "") <= jetzt.isoformat(timespec="minutes")]
        if not faellig:
            return
        with self._sperre:
            self.erinnern = [e for e in self.erinnern if e not in faellig]
            self._speichern()
        for e in faellig:
            self.hub.familie.nachricht("⏰ " + e["text"], quelle="Erinnerung von %s" % e.get("von", "Mama oder Papa"),
                                       art="erinnerung", profil=self.person(), bleibt=True, wecken=True)

    @_bleibt_bei_der_person
    def reagieren(self, chat_id, emoji):
        """8.0.293: Das Kind reagiert am Fernseher mit einem Emoji auf die letzte Nachricht dieses Kontakts.
        Zählt nicht zum Tageslimit (kein Text), aber nur bei Kontakten, denen das Kind schreiben darf."""
        if not self.aktiv():
            raise ValueError("Telegram ist nicht eingerichtet.")
        if emoji not in REAKTIONEN:
            raise ValueError("Diese Reaktion gibt es nicht.")
        c = self.kontakt_von(chat_id)
        if not c or c["id"] not in {x["id"] for x in self.schreibbar()}:
            raise ValueError("Diesem Kontakt kannst du nicht antworten.")
        with self._sperre:
            liste = self.verlauf.get(str(c["id"]), [])
            letzte = next((e for e in reversed(liste) if e.get("richtung") == "rein" and e.get("mid")), None)
            if not letzte:
                raise ValueError("Hier gibt es noch keine Nachricht, auf die du reagieren kannst.")
            letzte["reaktion"] = emoji
            self._speichern()
        self._aufruf("setMessageReaction", {"chat_id": c["id"], "message_id": letzte["mid"],
                                             "reaction": [{"type": "emoji", "emoji": emoji}]}, timeout=15)
        if self.mitlesen(c):
            self.melde_eltern("freunde", "%s an %s %s: Reaktion %s" % (self.hub.einstellungen.get("name") or "Kind", c["symbol"], c["name"], emoji))
        return "%s an %s ✔" % (emoji, c["name"])

    def sende_eltern_ton(self, art, ogg, text):
        """8.0.295: Eine Aufnahme (OGG/Opus) als Sprachnachricht an alle Eltern, die diese Meldungsart wollen (im Hintergrund).
        Ohne OGG (kein ffmpeg) nur der Text."""
        if not self.aktiv():
            return []
        ziele = [c for c in self.einstellungen()["chats"] if c["eltern"] and (c.get("meldungen") or {}).get(art, True)]

        def senden():
            for c in ziele:
                try:
                    if ogg:
                        self._hochladen("sendVoice", "voice", c["id"], ogg, "auftritt.ogg", "audio/ogg", "📺 " + text)
                    else:
                        self._aufruf("sendMessage", {"chat_id": c["id"], "text": "📺 " + text + " (Anhören am Fernseher)"}, timeout=15)
                except (OSError, ValueError) as fehler:
                    log.warning("Telegram-Ton: %s", self._ohne_token(fehler))
        if ziele:
            threading.Thread(target=self._ueber_eltern_bot(senden), daemon=True, name="telegram-ton").start()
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

    HILFE = ("Befehle für Eltern:\n/jetzt – was gerade läuft, mit Knöpfen (Pause, Beenden, +15 min)\n/status – Restzeit und was gerade läuft\n/zeit 15 · /zeit 30 · /zeit frei (dazu z. B. „/zeit 15 filme“: spiele, internet, filme, bildschirm)\n/keinezeit – Bitte um Zeit ablehnen\n"
             "/sperren [Text] · /freigeben\n/auszeit 15 – Auszeit mit Countdown (Minuten)\n/gutenacht – Gute Nacht starten\n/aus – Fernseher aus\n"
             "/foto – Bild vom Fernseher\n/zertifikat – Datei fürs Handy, damit die Eltern-Seite als App geht\n/bericht – Tagesbericht jetzt\n/ja 3 · /nein 3 – Aufgabe aus „Mein Tag“ bestätigen\n/erlauben 2 · /ablehnen 2 – gesperrte Seite freigeben\n"
             "/erinnern 18:00 Zähne putzen – Erinnerung heute am Fernseher\n/umfrage Was essen wir? | Pizza | Nudeln – Frage ans Kind (2 bis 4 Antworten)\n/woche – Wochenbericht als Bild\n/termin 24.12. 18:00 Bescherung – in den Kalender\n/termine – die nächsten zwei Wochen\n/mehr 20 – heute 20 Nachrichten mehr\n/freunde – Freunde und Mitlesen\n/stumm Lena heute · /stumm Lena 2h – Mitlesen still\n/laut Lena – Mitlesen wieder an")

    def antwort(self, c, text):
        self._aufruf_sicher("sendMessage", {"chat_id": c["id"], "text": text})

    def befehl(self, c, text):
        """Befehl eines Eltern-Kontakts (nur Eltern, siehe empfangen)."""
        teile = text.split(None, 1)
        name, rest = teile[0].lower().split("@")[0], (teile[1].strip() if len(teile) > 1 else "")
        h = self.hub
        try:
            if name in ("/start", "/hilfe", "/help"):
                return self.antwort(c, self.HILFE + (schulbot_mod.HILFE if self.schulbot.befehle(c) else ""))
            if self.schulbot.befehl(c, name, rest):          # 9.0.5: Klassenkiste
                return None
            if name == "/status":
                return self.antwort(c, self.status_text())
            if name == "/jetzt":                             # 8.0.288: mit Knöpfen
                return self._aufruf_sicher("sendMessage", {"chat_id": c["id"], "text": self.status_text(), "reply_markup": {
                    "inline_keyboard": [[{"text": t, "callback_data": d} for t, d in z] for z in self.jetzt_knoepfe()]}})
            if name == "/termin":                            # 8.0.289: Kalender
                from . import kalender as kalender_mod
                e = h.kalender_eltern_speichern(kalender_mod.telegram_termin(rest, h.uhr().date()))
                return self.antwort(c, "📅 Im Kalender: %s %s am %s%s." % (e["symbol"], e["titel"], "%s.%s." % (e["datum"][8:], e["datum"][5:7]),
                                                                        " um %s Uhr (Erinnerung 15 min vorher)" % e["zeit"] if e["zeit"] else ""))
            if name == "/termine":
                bald = h.kalender_tv()["bald"]
                zeilen = ["%s.%s. %s %s%s" % (t["datum"][8:], t["datum"][5:7], x["symbol"], x["titel"], " %s" % x["zeit"] if x.get("zeit") else "")
                          for t in bald for x in t["ereignisse"]]
                return self.antwort(c, "📅 Die nächsten zwei Wochen:\n" + ("\n".join(zeilen) if zeilen else "Nichts eingetragen."))
            if name == "/erinnern":                          # 8.0.288
                pid, rest = self._name_pflicht(rest, "/erinnern %s: 18:00 Zähne putzen")
                with self.fuer(pid):
                    zeit, was = self.erinnern_setzen(c, rest)
                return self.antwort(c, "⏰ Am Fernseher erinnere ich %s um %s Uhr: „%s“" % (
                    "heute" if zeit.date() == self.hub.uhr().date() else "morgen", zeit.strftime("%H:%M"), was))
            if name == "/zeit":
                teile = rest.lower().split()
                art = {"15": "15", "30": "30", "frei": "ohne_limit", "ohne": "ohne_limit"}.get(teile[0] if teile else "")
                topf = ZEIT_TOEPFE.get(teile[1] if len(teile) > 1 else "alles")          # 8.1: gezielte Zusatzzeit
                if not art or not topf:
                    return self.antwort(c, "So geht's: /zeit 15, /zeit 30 oder /zeit frei – gezielt z. B. /zeit 15 filme "
                                           "(spiele, internet, filme, bildschirm)")
                h.bonus(art, topf)
                gebeten = h.zeitbitte_beantworten("frei" if art == "ohne_limit" else int(art), von=c)     # 8.0.35
                return self.antwort(c, ("✅ Erledigt – die Bitte ist beantwortet. " if gebeten else "✅ Erledigt. ")
                                    + self.status_text(kurz=True))
            if name == "/keinezeit":                      # 8.0.35: Bitte um Zeit ablehnen
                if not h.zeitbitte_beantworten(None, von=c):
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
            if name == "/zertifikat":                    # 9.0.5
                try:
                    return self._zertifikat(c)
                except OSError as fehler:
                    log.warning("Telegram-Zertifikat: %s", self._ohne_token(fehler))
                    return self.antwort(c, "Die Datei ging gerade nicht raus. Versucht es gleich noch einmal.")
            if name in ("/ja", "/nein"):                 # 6.3: Aufgaben aus „Mein Tag“
                pid, zahl = self._empfaenger_aus(rest) if ":" in rest else (None, rest)
                try:
                    nr = int(zahl)
                except ValueError:
                    return self.antwort(c, "So geht's: /ja 3 oder /nein 3 (die Nummer steht in der Meldung)")
                pid = pid or h.aufgabe_von(nr)
                h.aufgabe_bestaetigen(nr, name == "/ja", von=c, profil=pid)
                return self.antwort(c, ("💎 Bestätigt – die Diamanten sind gutgeschrieben." if h.sichten.von(pid).diamanten.erlaubt()
                                        else "✔ Bestätigt.") if name == "/ja"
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
            if name == "/umfrage":                           # 8.0.305
                pid, rest = self._name_pflicht(rest, "/umfrage %s: Was essen wir? | Pizza | Nudeln")
                teile = [x.strip() for x in rest.split("|")]
                if len(teile) < 1 + UMFRAGE_OPTIONEN[0] or len(teile) > 1 + UMFRAGE_OPTIONEN[1] or not all(teile):
                    return self.antwort(c, "So geht's: /umfrage Was essen wir heute? | Pizza | Nudeln (2 bis 4 Antworten, getrennt mit |)")
                h.umfrage_stellen(teile[0], teile[1:], c, profil=pid)
                return self.antwort(c, "📊 Die Frage steht am Fernseher. Die Antwort kommt hierher.")
            if name == "/woche":                             # 8.0.305
                return self.wochenbild_senden([c])
            if name == "/mehr":                            # 8.0.18
                pid, zahl = self._empfaenger_aus(rest) if ":" in rest else (None, rest)      # v9: /mehr Mia: 20, sonst wer gerade schaut
                try:
                    with self.fuer(pid or self.person()):
                        anzahl, grenze = self.mehr_nachrichten(int(zahl or "20"))
                except ValueError:
                    return self.antwort(c, "So geht's: /mehr 20")
                return self.antwort(c, "✉️ Heute %d von %d Nachrichten verschickt." % (anzahl, grenze))
            if name == "/freunde":
                zeilen = ["%s %s – %s" % (f["symbol"], f["name"], "mitlesen (bis %s)" % self.fach(self.person_von(f)).stumm[str(f["id"])][:16].replace("T", " ") + " still"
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
                    with self.fuer(self.person_von(f)), self._sperre:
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
        anfrage = urllib.request.Request("%s/bot%s/sendPhoto" % (BASIS, self._token()), data=b"".join(teile),
                                         headers={"Content-Type": "multipart/form-data; boundary=" + grenze})
        try:
            with urllib.request.urlopen(anfrage, timeout=30) as a:
                if not json.loads(a.read().decode()).get("ok"):
                    raise OSError("Telegram hat das Bild abgelehnt.")
        except (OSError, ValueError) as fehler:
            log.warning("Telegram-Bild: %s", self._ohne_token(fehler))
            return False
        return True

    def wochenbild_senden(self, ziele=None):
        """8.0.305: Wochenbericht als Bild (PNG) an die Eltern - ohne PIL als Text."""
        from . import bericht_bild
        ziele = ziele if ziele is not None else [c for c in self.einstellungen()["chats"]
                                                 if c["eltern"] and (c.get("meldungen") or {}).get("bericht", True)]
        try:
            bild = bericht_bild.woche_png(self.hub, self.hub.uhr())
        except Exception:                                    # noqa: BLE001 - ein Bild darf den Bericht nie verhindern
            log.exception("Wochenbild")
            bild = None
        for c in ziele:
            if bild is None or not self.sende_bild(c["id"], bild, "woche.png", "📊 Eure Woche am Fernseher"):
                self.antwort(c, bericht_bild.woche_text(self.hub, self.hub.uhr()))

    def bericht_takt(self, jetzt):
        """Einmal am Tag zur eingestellten Uhrzeit den Tagesbericht an die Eltern (die ihn nicht abgeschaltet haben)."""
        if not self.aktiv():
            return
        uhr = self.einstellungen()["bericht_uhr"]
        heute = jetzt.date().isoformat()
        if jetzt.strftime("%H:%M") >= uhr and self._bericht_tag != heute:
            self._bericht_tag = heute
            self.melde_eltern("bericht", self.bericht_text())
            if jetzt.weekday() == 6:                             # 8.0.305: sonntags dazu die Woche als Bild
                threading.Thread(target=self._ueber_eltern_bot(self.wochenbild_senden), daemon=True, name="telegram-woche").start()

    # ------------------------------------------------------------ 4.4: Fotos, Sprache, Musik, Videos
    @property
    def medien_ordner(self):
        return os.path.join(self.hub.ordner, "medien")

    def _mein_medium(self, name, eltern=False):
        """v9: Gibt es mehrere Profile, bekommt der Fernseher nur Medien aus dem Fach der aktiven Person."""
        if eltern or len(self.hub.postfaecher.ids()) == 1:
            return True
        if self.hub.profile.zu():
            return False
        im_verlauf = any((e.get("medium") or {}).get("datei") == name for liste in self.verlauf.values() for e in liste if not e.get("wartet"))
        return im_verlauf or any((e.get("medium") or {}).get("datei") == name for e in self.hub.postfaecher.von().eintraege)

    def medium_pfad(self, name, eltern=False):
        if not MEDIUM_NAME.fullmatch(str(name or "")) or not self._mein_medium(name, eltern):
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
        self._erinnern_takt(jetzt)                         # 8.0.288
        if getattr(self, "_aufgeraeumt", None) != jetzt.date():
            self._aufgeraeumt = jetzt.date()
            self.aufraeumen()
        self._je_person(self._wartende_zustellen)
        self._fragen_takt()

    def _wartende_zustellen(self):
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
            if c and w.get("text"):
                self._zeigen(c, w["text"], w.get("medium"))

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
        c = self.kontakt_von(chat.get("id"))
        if c and c["eltern"] and self.schulbot.text(c, nachricht, nur_antworten=True):     # 9.0.5: gehört der Schule, nicht dem Kind
            return
        if not text and not medium:
            return
        if c is None:
            name = " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or chat.get("title") or "?"
            self.unbekannt = ([u for u in self.unbekannt if u["id"] != chat.get("id")] +
                              [{"id": chat.get("id"), "name": str(name)[:30], "text": text[:60]}])[-5:]
            log.info("Telegram: Nachricht aus unbekanntem Chat abgewiesen.")
            if isinstance(chat.get("id"), int) and chat["id"] not in self._unbekannt_gemeldet:     # 8.0.288: einmal je Chat und Neustart
                self._unbekannt_gemeldet.add(chat["id"])
                self.melde_eltern("fragen", "👤 Unbekannt hat geschrieben: %s – „%s“. Als Kontakt anlegen (darf schreiben, das Kind "
                                  "kann noch nicht antworten)?" % (str(name)[:30], text[:60]),
                                  knoepfe=[[("✅ Anlegen", "k:%d:l" % chat["id"]), ("🙈 Ignorieren", "k:%d:i" % chat["id"])]],
                                  schluessel="kontakt-%d" % chat["id"])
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
        if c["eltern"]:                                                             # v9: Für wen ist das?
            pid, text = self._empfaenger_aus(text)
            if pid is None:
                return self._empfaenger_fragen(c, text, medium, nachricht.get("message_id"))
        else:
            pid = self.person_von(c)
        with self.fuer(pid):
            self._zustellen(c, text, medium, nachricht.get("message_id"))

    def _empfaenger_aus(self, text):
        """„Mia: Essen ist fertig“ -> (Profil, Text). Mit nur einem Profil geht alles an dieses, sonst heißt None: nachfragen."""
        ids = self.hub.postfaecher.ids()
        if len(ids) == 1:
            return ids[0], text
        vorn, punkt, rest = text.partition(":")
        if punkt:
            for pid in ids:
                if self.hub.profile.name(pid).casefold() == vorn.strip().casefold():
                    return pid, rest.strip() or text
        return None, text

    def _name_pflicht(self, rest, beispiel):
        """Befehl mit Empfänger: Bei mehreren Profilen gehört der Name davor."""
        pid, rest = self._empfaenger_aus(rest)
        if pid is None:
            raise ValueError("Für wen? Zum Beispiel: %s (%s)" % (beispiel % self.hub.profile.name(self.hub.postfaecher.ids()[0]),
                                                                 ", ".join(self.hub.profile.name(p) for p in self.hub.postfaecher.ids())))
        return pid, rest

    def _empfaenger_fragen(self, c, text, medium, mid):
        """Mehrere Profile und kein Name davor: aufheben und die Eltern wählen lassen. Bis dahin sieht die Nachricht niemand."""
        with self.fuer(profile_mod.STAMM_ID), self._sperre:
            fach = self.fach()
            nr = max([f["nr"] for f in fach.fragen] + [0]) + 1
            f = {"nr": nr, "chat": c["id"], "text": text, "medium": medium, "mid": mid, "von": c["name"],
                 "zeit": self.hub.uhr().isoformat(timespec="seconds")}
            fach.fragen = fach.fragen + [f]
            fach.speichern()
        self._frage_senden(f)

    def _frage_senden(self, f):
        """Rückfrage mit einem Knopf je Profil. Rückgabe: Ist sie hinausgegangen? (sonst versucht es ``_fragen_takt`` wieder)"""
        with self._frage_sperre:
            fach = self.fach(profile_mod.STAMM_ID)
            if f.get("gefragt") or f not in fach.fragen:
                return True
            try:
                self._aufruf("sendMessage", {"chat_id": f["chat"], "text": "Für wen ist „%s“?" % f["text"][:60], "reply_markup": {"inline_keyboard": [
                    [{"text": self.hub.profile.name(p), "callback_data": "n:%d:%s" % (f["nr"], p)}] for p in self.hub.postfaecher.ids()]}}, timeout=15)
            except (OSError, ValueError) as fehler:
                log.warning("Telegram: Rückfrage nicht gesendet (%s) - neuer Versuch folgt, die Nachricht steht auf der Eltern-Seite.",
                            self._ohne_token(fehler))
                return False
            with self._sperre:
                f["gefragt"] = True
                fach.speichern()
            return True

    def _fragen_takt(self):
        if self.hub.monoton() - self._gefragt_um < FRAGEN_S or not self.aktiv():
            return
        self._gefragt_um = self.hub.monoton()
        offen = [f for f in self.fach(profile_mod.STAMM_ID).fragen if not f.get("gefragt")]
        if offen and not self._frage_sperre.locked():
            threading.Thread(target=lambda: all(self._frage_senden(f) for f in offen), daemon=True, name="telegram-frage").start()

    def offene_fragen(self):
        """Für die Eltern-Seite: Nachrichten, die noch niemand sieht, weil der Empfänger fehlt. Neueste zuerst."""
        return [{"nr": f["nr"], "text": f.get("text", ""), "von": f.get("von") or (self.kontakt_von(f.get("chat")) or {}).get("name") or "",
                 "zeit": f.get("zeit") or ""} for f in reversed(self.fach(profile_mod.STAMM_ID).fragen)]

    def frage_klaeren(self, nr, pid):
        """Eltern-Seite: Empfänger gewählt."""
        f = next((f for f in self.fach(profile_mod.STAMM_ID).fragen if f["nr"] == nr), None)
        if f is None:
            raise ValueError("Diese Nachricht ist schon zugestellt.")
        c = self.kontakt_von(f["chat"]) or {"id": f["chat"], "name": f.get("von") or "Mama oder Papa", "symbol": "💬"}
        return self._empfaenger_gewaehlt(dict(c, eltern=True), nr, pid)

    def _empfaenger_gewaehlt(self, c, nr, pid):
        self.hub.postfaecher.pruefe_id(pid)
        with self._sperre:
            fach = self.fach(profile_mod.STAMM_ID)
            f = next((f for f in fach.fragen if f["nr"] == nr and f["chat"] == c["id"]), None)
            if f is None:
                raise ValueError("Diese Nachricht ist schon zugestellt.")
            fach.fragen = [x for x in fach.fragen if x is not f]
        try:
            with self.fuer(pid):
                self._zustellen(c, f["text"], f.get("medium"), f.get("mid"))
        except Exception:
            with self._sperre:
                fach.fragen = sorted(fach.fragen + [f], key=lambda x: x["nr"])
            raise
        try:
            with self._sperre:                                           # erst zustellen, dann vergessen
                fach.speichern()
        except OSError as fehler:
            log.error("Telegram: offene Rückfragen nicht gespeichert: %s", fehler)
        return "✔ An %s." % self.hub.profile.name(pid)

    def _zustellen(self, c, text, medium, nachricht_id):
        """In den Verlauf und den Eingang der gemeinten Person (``fuer``)."""
        if not c["eltern"] and c["nur_freizeit"] and self._sperrzeit_jetzt() and not self.vip_aktiv():
            self._merke(c["id"], "rein", text, wartet=True, medium=medium)
            with self._sperre:
                self.wartend = (self.wartend + [{"chat": c["id"], "text": text[:140], "medium": medium}])[-20:]
                self._speichern()
            self.hub.postfaecher.eltern_warnen(self.person())
            log.info("Telegram: Nachricht von %s wartet (Sperrzeit).", c["name"])
            return
        self._merke(c["id"], "rein", text, medium=medium, nachricht_id=nachricht_id)
        self._zeigen(c, text, medium)
        if self.mitlesen(c):
            self.melde_eltern("freunde", "%s %s hat%s geschrieben: %s" % (
                c["symbol"], c["name"], " an " + self.name() if len(self.hub.postfaecher.ids()) > 1 else "", text[:120]))

    # ------------------------------------------------------------ Senden (Antwort des Kindes)
    @_bleibt_bei_der_person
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
        name = self.name()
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
                                       sachlich="Für heute sind alle Nachrichten verschickt. Morgen geht es weiter.", bleibt=True, symbol="📺",
                                       profil=self.person())
            bild = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "bilder", "franzi", "versteck.png")
            name = self.name()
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
    @_bleibt_bei_der_person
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
        name = self.name()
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
        anfrage = urllib.request.Request("%s/bot%s/%s" % (BASIS, self._token(), methode), data=b"".join(teile),
                                         headers={"Content-Type": "multipart/form-data; boundary=" + grenze})
        with urllib.request.urlopen(anfrage, timeout=60) as a:
            if not json.loads(a.read().decode()).get("ok"):
                raise OSError("Telegram hat die Datei abgelehnt.")

    @_bleibt_bei_der_person
    def senden_sprache(self, chat, roh):
        """Sprachnachricht vom Fernseher (Aufnahme des Browsers, WebM/Opus). Mit ffmpeg ohne Umrechnen in OGG umgepackt
        (= echte Sprachnachricht), sonst als Audiodatei."""
        c = self._ziel(chat)
        if not roh or len(roh) > SPRACHE_MAX:
            raise ValueError("Die Aufnahme ist leer oder zu lang.")
        self._darf_senden()
        name = self.name()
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

    @_bleibt_bei_der_person
    def senden_bildschirm(self, chat):
        """Das letzte Bild vom Fernseher (BLAU, höchstens 30 Minuten alt) an einen Kontakt."""
        c = self._ziel(chat)
        self._darf_senden()
        bild = self.hub.kind_foto_bild()                 # das Foto, das das Kind mit BLAU gemacht hat
        if bild is None:
            raise ValueError("Mach zuerst mit der blauen Taste ein Foto vom Fernseher.")
        name = self.name()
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
