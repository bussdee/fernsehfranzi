"""Das Gehirn von FernsehFranzi 3.0 (docs/ENTWICKLUNG.md, „Wer besitzt was“).

``Hub`` hält Einstellungen, App-Katalog, Zeitkonto, PIN und Eltern-Sitzungen und entscheidet,
was gestartet werden darf. Es kennt keine HTTP-Details (siehe ``web.py``) und ruft das Gerät nur
über ``system`` auf - in Tests eine Attrappe, Uhr und Monotonuhr sind ebenfalls einsetzbar.

Besitzer (docs/ENTWICKLUNG.md, „Wer besitzt was“): RetroPie startet/stoppt nur der Hub (über ``system``), Chromium und
Desktop-Apps steuert ``kiosk.py`` - der Hub legt ihm dafür Aufträge in eine Warteschlange.
"""
import base64
import copy
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from . import lernstand as lernstand_mod  # noqa: E402  (8.0.54)
from . import huepfen_level as huepfen_mod  # noqa: E402  (8.0.104)
from . import huepfen_sets as hsets_mod  # noqa: E402  (8.0.125)
from . import huepfen_figuren as hfig_mod  # noqa: E402  (8.0.127)
from . import lieder as lieder_mod  # noqa: E402  (8.0.129)
from . import motivation as motivation_mod  # noqa: E402  (8.0.65)
from . import laerm as laerm_mod  # noqa: E402  (8.0.123)
from . import update as update_mod, metadaten as metadaten_mod, sprueche as sprueche_mod, archiv as archiv_mod, bilder as bilder_mod, daten, franzi as franzi_mod, design as design_mod, klaenge as klaenge_mod, meintag as meintag_mod, kinderwelten as kinderwelten_mod, news as news_mod, schule as schule_mod, wetter as wetter_mod, ferien as ferien_mod, qr, raum as raum_mod, system as system_mod, sicherung as sicherung_mod, telegram as telegram_mod, familie as familie_mod, gutschein as gutschein_mod, hoerbuch, nutzung as nutzung_mod, katalog as katalog_mod, wecker as wecker_mod, youtube as youtube_mod, pin as pin_mod, whitelist, zeitkonto

log = logging.getLogger("fernsehfranzi.hub")

TICK_S = 5
KOPFHOERER_S = 15                      # 4.3: so oft wird nach einem Bluetooth-Kopfhörer geschaut (8.0.80: 15 statt 5 s - jeder pactl-Aufruf stört den Ton kurz)
SPEICHERN_S = 30
LEERLAUF_S = 180            # ohne Eingabe zählt nichts
WARN_SPERRE_MIN = (1, 5, 10)   # Hinweise vor Beginn einer Sperrzeit (kleinste zuerst prüfen: nur einer je Takt)
INTERNET_LEERLAUF_S = 600   # im Internet nach 10 min ohne Eingabe zurück zur Startseite
SITZUNG_S = 15 * 60         # Eltern-Sitzung läuft nach 15 min ohne Aktion ab
START_URL = "http://127.0.0.1:%s/" % os.environ.get("FF_TESTPORT", "8765")   # 8.0.51: Tests laufen parallel auf eigenen Ports

# Spielzimmer-Spiele gehören zum Katalog wie Apps (Zeitkonto: Malen zählt nicht).
SPIELZIMMER = [
    {"id": "spiel-snake", "name": "Snake", "zeit": "gaming"},
    {"id": "spiel-memory", "name": "Memory", "zeit": "gaming"},
    {"id": "spiel-drei", "name": "Drei Gewinnt", "zeit": "gaming"},
    {"id": "spiel-echo", "name": "Farben-Echo", "zeit": "gaming"},
    {"id": "spiel-malen", "name": "Malen", "zeit": "frei"},
    {"id": "spiel-witz", "name": "Witz", "zeit": "frei"},
    {"id": "spiel-bass", "name": "Musik-Akademie", "zeit": "frei", "lernen": True},   # 3.5 (vorher Bass-Ecke); Lernen zählt nicht
    {"id": "spiel-duell", "name": "Zu zweit", "zeit": "gaming"},                 # 3.1: Spiele für zwei
    {"id": "spiel-sticker", "name": "Sticker", "zeit": "frei"},                  # 3.1: Sticker-Album
    {"id": "spiel-lernen", "name": "Lernspiele", "zeit": "frei", "lernen": True},  # 3.2: Einmaleins, Uhr, Englisch
    {"id": "spiel-gutschein", "name": "Gutschein", "zeit": "frei", "sperr_erlaubt": "alle"},   # 3.5: immer einlösbar
    {"id": "spiel-wecker", "name": "Wecker", "zeit": "frei", "sperr_erlaubt": "alle"},         # 3.5: selbst einstellen
    {"id": "spiel-nachrichten", "name": "Nachrichten", "zeit": "frei", "sperr_erlaubt": "alle"},   # 3.5: alte und neue
    {"id": "spiel-konto", "name": "Mein Konto", "zeit": "frei", "sperr_erlaubt": "alle"},          # 8.0.32: Zeit, Bonus, Sterne fürs Kind
    {"id": "spiel-gestalten", "name": "Gestalten", "zeit": "frei", "sperr_erlaubt": "alle"},       # 4.0: Startseite selbst gestalten
    {"id": "spiel-handys", "name": "Mit Handys spielen", "zeit": "gaming"},     # 4.3: Spielraum (nur wenn die Eltern es erlauben)
    {"id": "spiel-fotoalbum", "name": "Fotoalbum", "zeit": "frei"},             # 4.4: Bilder auswählen, Bildschirmschoner
    {"id": "spiel-karaoke", "name": "Karaoke", "zeit": "frei"},                 # 4.4: Lieder der Klassenkiste (wenn eingerichtet)
    # 5.0: Seiten mit Inhalten von außen (nur lesen) - erscheinen erst, wenn die Eltern sie eingeschaltet haben
    {"id": "spiel-wetter", "name": "Wetter", "zeit": "frei", "sperr_erlaubt": "alle"},
    {"id": "spiel-schule", "name": "Schule", "zeit": "frei", "sperr_erlaubt": "alle", "lernen": True},
    {"id": "spiel-kinderwelten", "name": "Geschichten & Rätsel", "zeit": "frei", "lernen": True},
    {"id": "spiel-news", "name": "Kinder-News", "zeit": "frei"},
    {"id": "spiel-stimme", "name": "Stimm-Spiele", "zeit": "gaming"},
    {"id": "spiel-steine", "name": "Steine-Brecher", "zeit": "gaming"},              # 6.8.2: eigene Spiele
    {"id": "spiel-labyrinth", "name": "3D-Labyrinth", "zeit": "gaming"},
    {"id": "spiel-huepfen", "name": "Franzi hüpft", "zeit": "gaming"},               # 6.8.4: Jump'n'Run                 # 6.8: mit der Stimme steuern
    {"id": "spiel-hilfe", "name": "Ich brauche Hilfe", "zeit": "frei", "sperr_erlaubt": "alle"},   # 6.8.5: Telegram an die Eltern
    {"id": "spiel-meintag", "name": "Mein Tag", "zeit": "frei", "sperr_erlaubt": "alle"},   # 6.2: Routinen abhaken
    {"id": "spiel-franzi", "name": "Franzi", "zeit": "frei"},
    {"id": "spiel-browser", "name": "Internet", "zeit": "internet", "bereich": "lernen"},
    {"id": "spiel-lieder", "name": "Lied-Bastler", "zeit": "frei", "bereich": "musik"},                # 8.0.129: eigene Lieder aus Klängen
    {"id": "spiel-aufgaben", "name": "Franzis Aufgaben", "zeit": "frei", "sperr_erlaubt": "alle"},   # 8.0.65: Tagesaufgaben & Truhe   # 8.0.47: Browser nur mit erlaubten Seiten                         # 6.9: Franzi als Haustier + Sterne-Shop
    # 6.9.41: Archiv-Ordner der Eltern (nur freigegebene Filme/Musik; Kachel erst mit Ordner und Freigabe)
    {"id": "archiv-video", "name": "Filme", "zeit": "zaehlt", "typ": "video", "symbol": "film"},
    {"id": "archiv-musik", "name": "Musik", "zeit": "frei", "typ": "hoerbuch", "symbol": "musik"},
]
HANDYSPIELE_PORT = 8767
KK_LIED = re.compile(r"[A-Za-z0-9_-]{1,64}")
KK_ANMELDEN = ("Dafür muss die Klassenkiste am Fernseher angemeldet sein: einmal die Kachel „Klassenkiste“ öffnen "
               "und anmelden, dann hier nochmal versuchen.")
SPEICHER_VORGABE_MB = 200                  # 4.4: Platz für Zeichnungen und Album des Kindes (die Eltern stellen ihn ein)
ALBUM_NAME = re.compile(r"a[0-9]{10}-[a-z0-9]{6}\.(jpg|png)\Z")
ZEICHNUNG_NAME = re.compile(r"zeichnung-[0-9]{8}-[0-9]{6}(-[0-9]+)?\.png\Z")
FOTO_AUSWAHL = re.compile(r"(album|ordner|zeichnung):[^\x00-\x1f]{1,400}\Z")
GUTE_NACHT_ID = "gute-nacht"        # 3.4: die Hörbuch-App "Gute Nacht" (Katalog), auch automatisch zur Nachtruhe
ALTE_RETRO_GRENZE = {"schultag": 45, "frei": 75}
PIN_QUELLEN = ("tv", "lan")            # 8.0.75
PIN_MELDEN_AB = 3                      # ab dem 3. Fehlversuch Telegram an die Eltern
PIN_MELDEN_PAUSE_S = 600               # höchstens eine Meldung je 10 min und Ort
BASS_ARTEN = ("video", "tab", "backing")
BASS_MAX = 200
EINSTELLUNGEN_FELDER = {"name": str, "untertitel": str, "geburtstage": list, "zeit": dict,
                        "whitelist": dict, "eltern_lan": dict, "ton": dict, "desktop": dict, "bass": list,
                        "familie": dict, "wecker": dict,
                        "youtube": dict, "inhalte": dict, "sticker_eigen": list,
                        "startseite": dict, "telegram": dict, "handyspiele": dict, "speicher": dict, "fotoalbum": dict,
                        "spielzimmer": dict, "design": dict, "wetter": dict, "schule": dict, "kinderwelten": dict,
                        "news": dict, "klaenge": dict, "meintag": dict, "hilfe": dict, "fragen": dict, "browser": dict, "motivation": dict, "franzi": dict, "archiv": dict, "bildschirm": dict, "kachel_reihenfolge": dict, "playlisten": list, "metadaten": dict, "update": dict,
                        "erst_dann": dict, "eltern_ansicht": dict, "chromium": dict, "einrichtung": dict}
ROMS = os.path.expanduser("~/RetroPie/roms")
GAMELISTS = [os.path.expanduser("~/.emulationstation/gamelists"),
             "/opt/retropie/configs/all/emulationstation/gamelists"]


def uhr_ist_sicher():
    """Pi 3 ohne Echtzeituhr: erst nach NTP-Abgleich (systemd-timesyncd) gilt die Uhr."""
    return os.path.exists("/run/systemd/timesync/synchronized")


C64_HINWEIS = "SHOW_MSG C64: A = Feuer   Y = Leertaste   Start = F1   LB = anderer Joystick"

class Hub:
    def __init__(self, ordner, system, version="unbekannt", uhr=datetime.now,
                 monoton=time.monotonic, uhr_sicher=uhr_ist_sicher):
        self.ordner, self.system, self.version = ordner, system, version
        self.uhr, self.monoton, self.uhr_sicher = uhr, monoton, uhr_sicher
        self.lock = threading.RLock()
        # 8.0.77: frischer Datenordner = Neuinstallation (keine „übernommen“-Hinweise, Einrichtung am TV)
        self.neu_installiert = not os.path.exists(os.path.join(ordner, "einstellungen.json"))
        self.einstellungen = daten.lade_einstellungen(ordner)
        self.einstellungen.setdefault("eltern_lan", {"aktiv": False, "port": 8766})
        self.einstellungen.setdefault("desktop", {"befehle": []})
        self.einstellungen.setdefault("ton", {"ziel": None})
        self._retro_grenze_34 = self._uebernehme_34(neu=self.neu_installiert)
        if design_mod.migriere(self.einstellungen):              # 6.0: klare Farbnamen
            log.info("6.0: Farben der Startseite auf die neuen Namen umgestellt.")
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        self.katalog = self._lade_katalog()
        self.konto = zeitkonto.Zeitkonto(self._regeln(),
                                         daten.lies_json(self._pfad("zeitkonto.json"), {}) or {})
        self.pin_daten = daten.lies_json(self._pfad("pin.json"), {}) or {}
        self._pin_migrieren()
        # 8.0.75: Fernseher und Eltern-Seite im Heimnetz zählen Fehlversuche getrennt - ein Kind am TV sperrt die Eltern nicht aus
        self.pin_sperren = {q: pin_mod.Sperre(self.pin_daten["sperre_" + q]) for q in PIN_QUELLEN}
        self.sperre = self.pin_sperren["tv"]
        self._pin_gemeldet = {}
        if "einrichtung" not in self.einstellungen and self.pin_gesetzt():     # 8.0.79: vorhandene Geräte sind eingerichtet
            self.einstellungen["einrichtung"] = {"fertig": True}
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        self.token = secrets.token_urlsafe(24)
        token_datei = self._pfad("kiosk-token")
        with open(os.open(token_datei, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as datei:
            datei.write(self.token)
        self.sitzungen = {}                       # eltern-token -> ablauf (monoton)
        self.aktuell = None                       # id der laufenden App/des Spiels
        self.letzte_eingabe = self.monoton()
        self.auftraege, self.auftrag_nr = [], 0   # für kiosk.py
        self.auftrag_neu = threading.Condition(self.lock)
        self._foto = {"nr": 0, "bild": None, "fehler": ""}   # 4.1: Bildschirmfoto für die Eltern-Seite
        self._foto_neu = threading.Condition(threading.Lock())
        self.prozess_neustart = lambda: os._exit(0)          # 4.1: nach dem Einspielen startet systemd den Server neu
        self.meldung = {"nr": 0, "text": ""}      # für die Startseite
        # Vorgabe HDMI (Fernseher, seit 3.2.2 - so wird das Gerät meist genutzt); Klinke z. B. für die Party-Anlage.
        # Die Wahl mit ROT/GRÜN bleibt gespeichert und wird bewacht (ton_wache)
        self.ton = {"ziel": self.einstellungen["ton"].get("ziel") or "hdmi", "nr": 0}
        self._ton_geprueft = self.monoton()
        # 4.3: Bluetooth-Kopfhörer - verbindet sich einer, wechselt der Ton dorthin (wie am Handy) und danach zurück.
        # Gespeichert bleibt die Wahl HDMI/Klinke; der Kopfhörer gilt nur, solange er verbunden ist.
        self.kopfhoerer = []                      # verbundene Bluetooth-Senken (zuletzt gesehen)
        self._kopfhoerer_geprueft = 0.0
        self.gesperrt = self.einstellungen.get("gesperrt")   # {"text": ...} oder None
        self._zuletzt_gespeichert = self.monoton()
        self._retropie_vorher = False
        self.cec = {"nr": 0, "befehl": None}      # für eingabe.py (z. B. Fernseher aus)
        self._hoerbuch_spielt_bis = 0             # 3.3: Hörbuch spielt (Nachtruhe wartet auf den Sleep-Timer)
        self._dunkel_bis = 0                      # 3.4: Einschlafbild ist zu sehen
        self.nachtruhe = False                    # 3.4: Fernseher ist für die Nacht aus - bis zur nächsten Taste still
        self.nachthimmel = False                  # 6.1: statt Standby (Wecker nicht sicher) - dunkler Nachthimmel
        self.schlafen = False                     # 8.0.12: Fernseher aus - der Kiosk zeigt die stromsparende Schlafseite
        self._cec_test = None
        self._sperr_erledigt = set()              # "Name@Beginn" - Umschalten zu Beginn einer Sperrzeit nur einmal
        self.familie = familie_mod.Familie(self)
        self.gutscheine = gutschein_mod.Gutscheine(self._pfad("gutscheine.json"))
        self.nutzung = nutzung_mod.Nutzung(self._pfad("nutzung.json"), self.monoton)   # 4.0: Statistik
        self._cover_cache = {}
        self._yt_versucht = set()
        self.metadaten = metadaten_mod.Metadaten(ordner)   # 8.0.25: Cover/Beschreibungen per Knopf
        self.lernstand = lernstand_mod.Lernstand(os.path.join(ordner, "lernstand.json"))   # 8.0.54: Sterne je Thema
        self.motivation = motivation_mod.Motivation(os.path.join(ordner, "motivation.json"))   # 8.0.65: Tagesaufgaben, Truhe
        self.update = update_mod.Update(ordner)            # 8.0.29: neue Version bei GitHub?
        self._update_laeuft = False
        self._update_ab = None                             # frühestens 10 min nach dem Start (Gerät erst in Ruhe hochfahren)
        self._meta_stand = {"laeuft": False}
        self.telegram = telegram_mod.Telegram(self)      # 4.0: Nachrichten der Familie per Telegram
        self.telegram.neu_starten()
        self._wecker_erledigt = set()
        self._meintag_erledigt = set()             # 6.2: Erinnerungen von Mein Tag (je Tag einmal)
        self.meintag_zustand = daten.lies_json(self._pfad("meintag.json"), {}) or {}
        self.franzi_zustand = daten.lies_json(self._pfad("franzi.json"), {}) or {}     # 6.9
        for zeile in franzi_mod.aufraeumen_migration(self.franzi_zustand):       # 8.0.94: Altlasten ordnen (idempotent)
            log.info("Franzi aufgeräumt - %s", zeile)
        self.wetter = wetter_mod.Wetter(self)                    # 5.0: Wetter und Regenzeiten
        self.schule = schule_mod.Schule(self)                    # 5.0: Klassenkiste (nur lesen)
        self.kinderwelten = kinderwelten_mod.Kinderwelten(self)  # 5.0: Familienfabrik (nur lesen)
        self.news = news_mod.News(self)                          # Kinder-News (nur RSS-Adressen der Eltern)
        self.wecker_laeuft = None                 # 3.5: {"nr", "ton", "laut", "seit", "vorher"} solange es klingelt
        self.raum = None                          # 4.3: offener Spielraum (Handy-Spiele) oder None
        self._kk = {"nr": 0, "cookie": None, "fehler": "", "zeit": 0.0}   # 4.4: Anmeldung der Klassenkiste (nur im Speicher)
        self._kk_neu = threading.Condition(threading.Lock())
        self._raum_lock = threading.RLock()
        self._schlummer = None                    # (Zeitpunkt, Wecker-Eintrag)
        self._sonder_vorher = False
        if self.uhr_sicher():
            self.ferien_auffrischen()             # 4.6: neue Schuljahre kommen mit dem Update

    # ------------------------------------------------------------ Hilfen
    # 8.0.104: eigene Level für „Franzi hüpft“ als Farbkarte (PNG) im Datenordner
    def huepfen_ordner(self):
        return self._pfad(os.path.join("spiele", "huepfen", "level"))

    def huepfen_level_liste(self):
        """Für Eltern: Datei, Name, Prüfergebnis. Für den Fernseher zusätzlich die Karte (siehe huepfen_level_tv)."""
        aus, info, kacheln = [], self.huepfen_level_info(), self.huepfen_kacheln()
        for datei in huepfen_mod.liste(self.huepfen_ordner()):
            p = self._huepfen_level_lesen(datei, kacheln)
            aus.append({"datei": datei, "name": p.get("name") or huepfen_mod.anzeigename(datei), "breite": p["breite"], "fehler": p["fehler"],
                        "hinweise": p["hinweise"], "karte": p["karte"], "eigen": p.get("eigen", {}),
                        "format": "json" if datei.endswith(".json") else "png", "aus": bool((info.get(datei) or {}).get("aus")),
                        "set": (info.get(datei) or {}).get("set", ""), "vorschau": p.get("roh"),
                        "ziele": p.get("ziele", {}), "weiter": p.get("weiter", ""), "kind": bool((info.get(datei) or {}).get("kind"))})
        return aus

    def _huepfen_level_lesen(self, datei, kacheln=None):
        kacheln = self.huepfen_kacheln() if kacheln is None else kacheln
        with open(os.path.join(self.huepfen_ordner(), datei), "rb") as f:
            inhalt = f.read()
        return huepfen_mod.json_lesen(inhalt, kacheln) if datei.endswith(".json") else huepfen_mod.pruefe(inhalt, kacheln)

    def huepfen_level_tv(self):
        return [{"name": l["name"], "karte": l["karte"], "eigen": l["eigen"], "set": l["set"], "datei": l["datei"], "ziele": l["ziele"], "weiter": l["weiter"]}
                for l in self.huepfen_level_liste() if l["karte"] and not l["aus"]]

    # 8.0.126: Level-Editor der Eltern-Seite - Level als JSON, kopieren, Reihenfolge, an/aus
    def _level_info_schreiben(self, info):
        daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)

    def _level_datei(self, datei):
        datei = str(datei or "")
        if datei not in huepfen_mod.liste(self.huepfen_ordner()):
            raise ValueError("Dieses Level gibt es nicht.")
        return datei

    def huepfen_level_editor_laden(self, datei):
        """Karte zum Bearbeiten (auch mit Fehlern) und die Bausteine (eigene Kacheln) dazu."""
        datei = self._level_datei(datei)
        p = self._huepfen_level_lesen(datei)
        if not p.get("roh"):
            raise ValueError("Dieses Level lässt sich nicht öffnen: " + " ".join(p["fehler"]))
        return {"datei": datei, "name": p.get("name") or huepfen_mod.anzeigename(datei), "karte": p["roh"],
                "fehler": p["fehler"], "hinweise": p["hinweise"], "ziele": p.get("ziele", {}), "weiter": p.get("weiter", "")}

    def _level_umbenennen(self, alt, neu, info):
        os.replace(os.path.join(self.huepfen_ordner(), alt), os.path.join(self.huepfen_ordner(), neu))
        if alt in info:
            info[neu] = info.pop(alt)

    def huepfen_level_editor_speichern(self, datei, name, karte, ziele=None, weiter=""):
        """Neues Level (datei leer) oder Änderung. Gespeichert wird auch mit Fehlern (Entwurf) - der Fernseher zeigt
        nur fehlerfreie Level. Eine Farbkarte (PNG), die im Editor geändert wird, wird zur JSON-Datei mit derselben Nummer."""
        kacheln = self.huepfen_kacheln()
        name = str(name or "").strip()[:40] or "Level"
        inhalt = huepfen_mod.json_bauen(name, karte, kacheln, ziele, weiter)
        with self.lock:
            os.makedirs(self.huepfen_ordner(), exist_ok=True)
            vorhanden = huepfen_mod.liste(self.huepfen_ordner())
            info = self.huepfen_level_info()
            if datei:
                datei = self._level_datei(datei)
                nr = int(datei[:2])
            else:
                if len(vorhanden) >= huepfen_mod.ANZAHL_MAX:
                    raise ValueError("Es sind schon %d Level da – bitte erst eins löschen." % huepfen_mod.ANZAHL_MAX)
                nr = max([int(n[:2]) for n in vorhanden] + [0]) + 1
                if nr > 99:
                    raise ValueError("Zu viele Level - bitte alte löschen.")
            neu = huepfen_mod.dateiname(nr, name, "json")
            if neu != datei and neu in vorhanden:
                raise ValueError("Es gibt schon ein Level mit diesem Namen.")
            ziel = os.path.join(self.huepfen_ordner(), neu)
            with open(ziel + ".neu", "wb") as f:
                f.write(inhalt)
            os.replace(ziel + ".neu", ziel)
            if datei and datei != neu:
                os.remove(os.path.join(self.huepfen_ordner(), datei))
                if datei in info:
                    info[neu] = info.pop(datei)
                    self._level_info_schreiben(info)
        p = huepfen_mod.json_lesen(inhalt, kacheln)
        log.info("Franzi hüpft: Level %s im Editor gespeichert.", neu)
        return {"datei": neu, "fehler": p["fehler"], "hinweise": p["hinweise"]}

    # 8.0.138: Level-Editor für das Kind am Fernseher. Kinder-Level sind normale JSON-Level mit {"kind": true} in level-info.json;
    # das Kind darf nur diese ändern und löschen. Die Eltern schalten es in der Level-Karte ab (spiele/huepfen/kind.json).
    KIND_LEVEL_MAX = 12

    def huepfen_kind_darf(self):
        w = daten.lies_json(self._pfad(os.path.join("spiele", "huepfen", "kind.json")), {}) or {}
        return bool(w.get("darf", True)) if isinstance(w, dict) else True

    def huepfen_kind_bauen(self, darf):
        daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "kind.json")), {"darf": bool(darf)})
        return {"darf": bool(darf)}

    def huepfen_kind_level(self):
        info = self.huepfen_level_info()
        level = []
        for l in self.huepfen_level_liste():
            if info.get(l["datei"], {}).get("kind"):
                try:
                    e = self.huepfen_level_editor_laden(l["datei"])
                except ValueError:
                    continue
                level.append({"datei": e["datei"], "name": e["name"], "karte": e["karte"], "fehler": e["fehler"]})
        return {"darf": self.huepfen_kind_darf(), "level": level, "max": self.KIND_LEVEL_MAX}

    def huepfen_kind_speichern(self, datei="", name="", karte=None):
        if not self.huepfen_kind_darf():
            raise ValueError("Level bauen ist gerade ausgeschaltet.")
        info = self.huepfen_level_info()
        datei = str(datei or "")
        if datei and not info.get(datei, {}).get("kind"):
            raise ValueError("Dieses Level darfst du nicht ändern.")
        if not datei and sum(1 for v in info.values() if v.get("kind")) >= self.KIND_LEVEL_MAX:
            raise ValueError("Es sind schon %d eigene Level da – lösch erst eins." % self.KIND_LEVEL_MAX)
        if not isinstance(karte, list) or not karte or not all(isinstance(z, str) for z in karte):
            raise ValueError("Das Level ist leer.")
        erlaubt = set(" #=-*MhkWJHAVxI^~sBgSZfD")                  # die Bausteine des Kinder-Editors (keine eigenen Kacheln)
        if any(set(z) - erlaubt for z in karte):
            raise ValueError("Unbekannter Baustein im Level.")
        name = str(name or "").strip()[:30] or "Mein Level"
        if not datei:                                             # gleicher Name schon da: Nummer anhängen
            vorhanden = {self._huepfen_level_lesen(d).get("name") for d in huepfen_mod.liste(self.huepfen_ordner())}
            basis, n = name, 2
            while name in vorhanden:
                name, n = "%s %d" % (basis, n), n + 1
        r = self.huepfen_level_editor_speichern(datei, name, karte)
        info = self.huepfen_level_info()
        info.setdefault(r["datei"], {})["kind"] = True
        self._level_info_schreiben(info)
        return r

    def huepfen_kind_loeschen(self, datei):
        if not self.huepfen_level_info().get(str(datei or ""), {}).get("kind"):
            raise ValueError("Dieses Level darfst du nicht löschen.")
        self.huepfen_level_loeschen(datei)

    def huepfen_level_kopieren(self, datei):
        l = self.huepfen_level_editor_laden(datei)
        return self.huepfen_level_editor_speichern("", (l["name"] + " Kopie")[:40], l["karte"], l["ziele"], l["weiter"])

    def huepfen_level_verschieben(self, datei, richtung):
        """Reihenfolge = Nummer im Dateinamen; tauscht mit dem Nachbarn (richtung -1 hoch, +1 runter)."""
        with self.lock:
            datei = self._level_datei(datei)
            alle = huepfen_mod.liste(self.huepfen_ordner())
            i = alle.index(datei)
            j = i + (1 if int(richtung or 0) > 0 else -1)
            if not 0 <= j < len(alle):
                return {"level": alle}
            a, b = alle[i], alle[j]
            info = self.huepfen_level_info()
            zwischen = "99-zwischen-" + a[3:]
            self._level_umbenennen(a, zwischen, info)
            self._level_umbenennen(b, a[:2] + b[2:], info)
            self._level_umbenennen(zwischen, b[:2] + a[2:], info)
            self._level_info_schreiben(info)
            return {"level": huepfen_mod.liste(self.huepfen_ordner())}

    def huepfen_level_aktiv(self, datei, an):
        with self.lock:
            datei = self._level_datei(datei)
            info = self.huepfen_level_info()
            e = info.setdefault(datei, {})
            if an:
                e.pop("aus", None)
            else:
                e["aus"] = True
            self._level_info_schreiben({k: v for k, v in info.items() if v})

    # 8.0.125: Kachel-Sets (eigene Bilder der Eltern) und je Level das Set (auch für die eingebauten: „eingebaut-<nr>“)
    def huepfen_set_wurzel(self):
        return self._pfad(os.path.join("spiele", "huepfen", "sets"))

    def huepfen_sets(self):
        return hsets_mod.liste(self.huepfen_set_wurzel())

    def huepfen_set_anlegen(self, name, zip_pfad):
        os.makedirs(self.huepfen_set_wurzel(), exist_ok=True)
        with self.lock:
            s = hsets_mod.anlegen(self.huepfen_set_wurzel(), name, zip_pfad)
        log.info("Franzi hüpft: Kachel-Set %s „%s“ angelegt (%d Bilder, Vorlage %s).", s["id"], s["name"], len(s["dateien"]), s["vorlage"] or "-")
        return s

    def huepfen_set_leer(self, name):                              # 8.0.139
        os.makedirs(self.huepfen_set_wurzel(), exist_ok=True)
        with self.lock:
            return hsets_mod.leer_anlegen(self.huepfen_set_wurzel(), name)

    def huepfen_set_rollen_bild(self, sid, rolle, daten_png):       # 8.0.139
        with self.lock:
            return hsets_mod.rollen_bild(self.huepfen_set_wurzel(), str(sid or ""), str(rolle or ""), daten_png)

    def huepfen_set_aendern(self, sid, rollen=None, himmel=None, name=None):
        with self.lock:
            return hsets_mod.aendern(self.huepfen_set_wurzel(), str(sid or ""), rollen, himmel, name)

    def huepfen_set_loeschen(self, sid):
        with self.lock:
            hsets_mod.loeschen(self.huepfen_set_wurzel(), str(sid or ""))
            info = self.huepfen_level_info()
            for k in [k for k, v in info.items() if v.get("set") == sid]:
                info[k].pop("set", None)
            daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)

    def huepfen_set_bild(self, sid, datei):
        return hsets_mod.bild_pfad(self.huepfen_set_wurzel(), sid, datei)

    def huepfen_level_info(self):
        info = daten.lies_json(self._pfad(os.path.join("spiele", "huepfen", "level-info.json")), {}) or {}
        return {k: v for k, v in info.items() if isinstance(v, dict)} if isinstance(info, dict) else {}

    LEVEL_SCHLUESSEL = re.compile(r"^(eingebaut-[0-9]{1,2}|[0-9]{2}-[a-z0-9-]{1,40}\.(png|json))$")

    def huepfen_level_set(self, level, sid):
        level, sid = str(level or ""), str(sid or "")
        if not self.LEVEL_SCHLUESSEL.match(level):
            raise ValueError("Unbekanntes Level.")
        if sid and not hsets_mod.holen(self.huepfen_set_wurzel(), sid):
            raise ValueError("Dieses Kachel-Set gibt es nicht.")
        with self.lock:
            info = self.huepfen_level_info()
            eintrag = info.setdefault(level, {})
            if sid:
                eintrag["set"] = sid
            else:
                eintrag.pop("set", None)
            daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)
        return info

    def huepfen_sets_tv(self):
        return {"sets": [hsets_mod.fuer_spiel(s) for s in self.huepfen_sets()], "level_info": self.huepfen_level_info()}

    # 8.0.127: austauschbare Spielfigur (ZIP der Eltern) - figur.json im huepfen-Ordner hält die gewählte
    def huepfen_figur_wurzel(self):
        return self._pfad(os.path.join("spiele", "huepfen", "figuren"))

    def huepfen_figuren(self):
        return hfig_mod.liste(self.huepfen_figur_wurzel())

    def huepfen_figur_wahl(self):
        w = daten.lies_json(self._pfad(os.path.join("spiele", "huepfen", "figur.json")), {}) or {}
        aktiv = w.get("aktiv", "") if isinstance(w, dict) else ""
        return {"aktiv": aktiv if hfig_mod.holen(self.huepfen_figur_wurzel(), aktiv) else "",
                "kind_waehlt": bool(w.get("kind_waehlt", True)) if isinstance(w, dict) else True}

    def huepfen_figur_waehlen(self, aktiv=None, kind_waehlt=None):
        w = self.huepfen_figur_wahl()
        if aktiv is not None:
            aktiv = str(aktiv or "")
            if aktiv and not hfig_mod.holen(self.huepfen_figur_wurzel(), aktiv):
                raise ValueError("Diese Figur gibt es nicht.")
            w["aktiv"] = aktiv
        if kind_waehlt is not None:
            w["kind_waehlt"] = bool(kind_waehlt)
        daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "figur.json")), w)
        return w

    def huepfen_figur_anlegen(self, name, zip_pfad):
        os.makedirs(self.huepfen_figur_wurzel(), exist_ok=True)
        with self.lock:
            s = hfig_mod.anlegen(self.huepfen_figur_wurzel(), name, zip_pfad)
        log.info("Franzi hüpft: Figur %s „%s“ angelegt (%d Bilder, Posen %s).", s["id"], s["name"], len(s["dateien"]), ",".join(s["posen"]))
        return s

    def huepfen_figur_aendern(self, fid, posen=None, name=None, groesse=None):
        with self.lock:
            return hfig_mod.aendern(self.huepfen_figur_wurzel(), str(fid or ""), posen, name, groesse)

    def huepfen_figur_loeschen(self, fid):
        with self.lock:
            hfig_mod.loeschen(self.huepfen_figur_wurzel(), str(fid or ""))

    def huepfen_figur_bild(self, fid, datei):
        return hfig_mod.bild_pfad(self.huepfen_figur_wurzel(), fid, datei)

    def huepfen_figuren_tv(self):
        return dict(self.huepfen_figur_wahl(), figuren=[hfig_mod.fuer_spiel(s) for s in self.huepfen_figuren()])

    # 8.0.129: Lied-Bastler - Lieder und Aufnahmen im Datenordner lieder/
    def lieder_ordner(self):
        return self._pfad("lieder")

    def lieder_stand(self):
        o = self.lieder_ordner()
        return {"lieder": lieder_mod.lieder(o), "aufnahmen": lieder_mod.aufnahmen(o), "samples": bool(self.klaenge_ordner("samples")),
                "eingebaut": list(lieder_mod.EINGEBAUT)}

    def lied_speichern(self, d):
        with self.lock:
            l = lieder_mod.lied_speichern(self.lieder_ordner(), d, self.uhr())
        log.info("Lied-Bastler: Lied %s „%s“ gespeichert.", l["id"], l["name"])
        return l

    def lied_loeschen(self, lid):
        with self.lock:
            lieder_mod.lied_loeschen(self.lieder_ordner(), str(lid or ""))

    def lied_aufnahme_speichern(self, inhalt, name=""):
        with self.lock:
            return lieder_mod.aufnahme_speichern(self.lieder_ordner(), inhalt, name, self.uhr())

    def lied_aufnahme_pfad(self, aid):
        return lieder_mod.aufnahme_pfad(self.lieder_ordner(), aid)

    def lied_aufnahme_loeschen(self, aid):
        with self.lock:
            lieder_mod.aufnahme_loeschen(self.lieder_ordner(), str(aid or ""))

    def lied_aufnahme_umbenennen(self, aid, name):
        with self.lock:
            return lieder_mod.aufnahme_umbenennen(self.lieder_ordner(), str(aid or ""), name)

    # 8.0.118: Kachel-Baukasten - eigene Kacheln (Bild, Farbe, Art) in spiele/huepfen/kacheln/
    def huepfen_kachel_ordner(self):
        return self._pfad(os.path.join("spiele", "huepfen", "kacheln"))

    def huepfen_kacheln(self):
        try:
            with open(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), encoding="utf-8") as f:
                liste = json.load(f)
        except (OSError, ValueError):
            return []
        return [k for k in liste if isinstance(k, dict) and huepfen_mod.EIGEN_ID.match(str(k.get("id", "")))
                and k.get("art") in huepfen_mod.ARTEN][:huepfen_mod.EIGEN_MAX]

    def huepfen_kachel_speichern(self, name, farbe, art, bild=None, kid=None):
        """Neue Kachel (mit Bild) oder Änderung einer vorhandenen (kid; Bild optional)."""
        kacheln = self.huepfen_kacheln()
        name = str(name or "").strip()[:30] or "Kachel"
        if art not in huepfen_mod.ARTEN:
            raise ValueError("Unbekannte Art.")
        rgb = huepfen_mod.hex_farbe(farbe)
        if kid is not None and not any(k["id"] == kid for k in kacheln):
            raise ValueError("Diese Kachel gibt es nicht.")
        fehler = huepfen_mod.farbe_frei(rgb, kacheln, ausser=kid)
        if fehler:
            raise ValueError(fehler)
        if bild is not None:
            art_, b, h = bilder_mod.art_und_groesse(bild)
            if art_ != "png":
                raise ValueError("Bitte ein PNG-Bild (gern mit durchsichtigem Hintergrund).")
            if not (8 <= b <= 512 and 8 <= h <= 512) or len(bild) > 512 * 1024:
                raise ValueError("Das Bild sollte zwischen 8 und 512 Pixel groß sein (höchstens 512 KB).")
        elif kid is None:
            raise ValueError("Bitte ein Bild für die Kachel wählen.")
        if kid is None:
            if len(kacheln) >= huepfen_mod.EIGEN_MAX:
                raise ValueError("Es sind schon %d eigene Kacheln da." % huepfen_mod.EIGEN_MAX)
            nr = max([int(k["id"][1:]) for k in kacheln] + [0]) + 1
            kid = "k%d" % nr
            kacheln.append({"id": kid})
        k = next(k for k in kacheln if k["id"] == kid)
        k.update({"name": name, "farbe": "#%02x%02x%02x" % rgb, "art": art})
        os.makedirs(self.huepfen_kachel_ordner(), exist_ok=True)
        if bild is not None:
            with open(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"), "wb") as f:
                f.write(bild)
            k["stand"] = int(time.time())
        daten.schreibe_json(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), kacheln)
        log.info("Franzi hüpft: Kachel %s (%s, %s) gespeichert.", kid, name, art)
        return k

    def huepfen_kachel_loeschen(self, kid):
        kacheln = self.huepfen_kacheln()
        if not any(k["id"] == kid for k in kacheln):
            raise ValueError("Diese Kachel gibt es nicht.")
        daten.schreibe_json(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), [k for k in kacheln if k["id"] != kid])
        try:
            os.remove(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"))
        except OSError:
            pass
        log.info("Franzi hüpft: Kachel %s gelöscht.", kid)

    def huepfen_kachel_bild(self, kid):
        if not huepfen_mod.EIGEN_ID.match(str(kid)) or not any(k["id"] == kid for k in self.huepfen_kacheln()):
            return None
        try:
            with open(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"), "rb") as f:
                return f.read()
        except OSError:
            return None

    def huepfen_level_speichern(self, name, inhalt):
        if len(inhalt) > huepfen_mod.MAX_BYTES:
            raise ValueError("Die Farbkarte ist zu groß (höchstens 512 KB).")
        p = huepfen_mod.pruefe(inhalt, self.huepfen_kacheln())
        if p["fehler"]:
            raise ValueError("Farbkarte nicht übernommen: " + " ".join(p["fehler"]))
        vorhanden = huepfen_mod.liste(self.huepfen_ordner())
        if len(vorhanden) >= huepfen_mod.ANZAHL_MAX:
            raise ValueError("Es sind schon %d Level da – bitte erst eins löschen." % huepfen_mod.ANZAHL_MAX)
        nr = max([int(n[:2]) for n in vorhanden] + [0]) + 1
        if nr > 99:
            raise ValueError("Zu viele Level - bitte alte löschen.")
        datei = huepfen_mod.dateiname(nr, name)
        os.makedirs(self.huepfen_ordner(), exist_ok=True)
        with open(os.path.join(self.huepfen_ordner(), datei), "wb") as f:
            f.write(inhalt)
        log.info("Franzi hüpft: Level %s gespeichert (%d × %d).", datei, p["breite"], p["hoehe"])
        return {"datei": datei, "hinweise": p["hinweise"]}

    def huepfen_level_loeschen(self, datei):
        datei = str(datei or "")
        if datei not in huepfen_mod.liste(self.huepfen_ordner()):
            raise ValueError("Dieses Level gibt es nicht.")
        os.remove(os.path.join(self.huepfen_ordner(), datei))
        info = self.huepfen_level_info()
        if info.pop(datei, None) is not None:
            self._level_info_schreiben(info)
        log.info("Franzi hüpft: Level %s gelöscht.", datei)

    # 8.0.102: Mikro einmessen - Rauschboden und Sprechpegel (RMS nach ×4-Verstärkung), alle Stimm-Spiele nutzen das
    MIKRO_VORGABE = {"grund": 0.02, "sprechen": 0.15, "zeit": ""}

    def mikro_messung(self):
        m = daten.lies_json(self._pfad("mikro.json"), {}) or {}
        return {**self.MIKRO_VORGABE, **{k: m[k] for k in ("grund", "sprechen", "zeit") if k in m}}

    def mikro_einmessen(self, grund, sprechen):
        zahl = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if not zahl(grund) or not zahl(sprechen) or not 0 <= grund < 1 or not 0 < sprechen <= 4:
            raise ValueError("Mikro: Messwerte ungültig.")
        if sprechen < grund * 2 + 0.01:
            raise ValueError("Beim Sprechen war es kaum lauter als in der Stille – bitte näher ans Mikro und nochmal.")
        m = {"grund": round(float(grund), 4), "sprechen": round(float(sprechen), 4), "zeit": self.uhr().isoformat(timespec="minutes")}
        daten.schreibe_json(self._pfad("mikro.json"), m)
        log.info("Mikro eingemessen: Stille %.3f, Sprechen %.3f.", m["grund"], m["sprechen"])
        return m

    def _pfad(self, name):
        return os.path.join(self.ordner, name)

    def _regeln(self):
        return zeitkonto.neue_regeln(self.einstellungen.get("zeit") or {})

    def _uebernehme_34(self, neu=False):
        """3.3 -> 3.4, einmalig: Zeitfenster/Schlafenszeit -> Sperrzeiten, Plex-Gute-Nacht entfällt.
        Rückgabe: alte RetroPie-Grenze (für die Games-App) oder None, wenn schon übernommen."""
        if self.einstellungen.get("schema_zeit") == 34:
            return None
        familie = dict(self.einstellungen.get("familie") or {})
        schlaf = familie.pop("schlafenszeit", None)
        familie.pop("gute_nacht", None)
        zeit_alt = dict(self.einstellungen.get("zeit") or {})
        if "fenster" not in zeit_alt and "sperrzeiten" not in zeit_alt:
            zeit_alt["fenster"] = {"schultag": ["14:00", "19:30"], "frei": ["08:00", "20:00"]}   # alte Vorgabe
        zeit, retro = zeitkonto.alte_regeln_uebernehmen(zeit_alt, schlaf)
        familie["gute_nacht"] = {"automatisch": bool(schlaf and schlaf.get("aktiv"))}
        self.einstellungen.update(zeit=zeit, familie=familie, schema_zeit=34)
        if neu:                                   # 8.0.77: Neuinstallation - nur Vorgaben, nichts „übernommen“
            log.info("Neuinstallation: Vorgabe-Regeln gesetzt (Sperrzeiten %s).", ", ".join(s["name"] for s in zeit["sperrzeiten"]))
        else:
            self.einstellungen["zeit_pruefen"] = True
            log.info("3.4: Zeitregeln übernommen (Sperrzeiten %s).", ", ".join(s["name"] for s in zeit["sperrzeiten"]))
        daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        return retro or dict(ALTE_RETRO_GRENZE)

    def _lade_katalog(self):
        eintraege = daten.lies_json(self._pfad("apps.json"))
        if eintraege is None:
            eintraege = copy.deepcopy(katalog_mod.VORGABE)
            daten.schreibe_json(self._pfad("apps.json"), eintraege)
        korrigiert = False
        for eintrag in eintraege if isinstance(eintraege, list) else []:
            neu = katalog_mod.ADRESS_KORREKTUREN.get(eintrag.get("start")) if isinstance(eintrag, dict) else None
            if neu:
                log.info("Katalog: Adresse von %s korrigiert -> %s", eintrag.get("id"), neu)
                eintrag["start"], korrigiert = neu, True
        # 3.3: "Hörspiele" (Plex-Adresse) wird zur Hörbuch-App mit eigenem Player. Eine Plex-Adresse ist kein
        # Freigabelink - sie fällt weg, die Eltern tragen den FileBrowser-Link ein.
        for eintrag in eintraege if isinstance(eintraege, list) else []:
            if isinstance(eintrag, dict) and eintrag.get("id") == "hoerspiele" and eintrag.get("typ") == "web":
                start = eintrag.get("start", "")
                eintrag.update(typ="hoerbuch", name="Hörbücher" if eintrag.get("name") == "Hörspiele" else eintrag.get("name"),
                               start=start if start and not hoerbuch.pruefe_freigabe(start) else "", domains=[])
                log.info("Katalog: Hörspiele -> Hörbuch-Player (Adresse %s).", "übernommen" if eintrag["start"] else "neu eintragen")
                korrigiert = True
        # 3.4: Zeitarten und Sperrzeiten; Hörbücher-Kachel wird zur Gute-Nacht-App
        if self._retro_grenze_34 is not None and isinstance(eintraege, list):
            hat_gute_nacht = any(isinstance(e, dict) and e.get("id") == GUTE_NACHT_ID for e in eintraege)
            for eintrag in eintraege:
                if not isinstance(eintrag, dict):
                    continue
                alt = eintrag.get("zeit")
                if alt == "nie":
                    eintrag["zeit"] = "frei"
                if "sperr_erlaubt" not in eintrag:
                    # bisher: was zählte, galt nur im Zeitfenster; alles andere ging auch vormittags
                    eintrag["sperr_erlaubt"] = [] if alt == "zaehlt" else ["Schule"]
                if eintrag.get("typ") == "konsole" and "limit_min" not in eintrag:
                    eintrag["limit_min"] = self._retro_grenze_34
                if eintrag.get("id") == "hoerspiele" and eintrag.get("typ") == "hoerbuch" and not hat_gute_nacht:
                    eintrag.update(id=GUTE_NACHT_ID, name="Gute Nacht", symbol="mond", farbe="#2b2f6b",
                                   zeit="frei", sperr_erlaubt="alle", reihenfolge=5)
                    hat_gute_nacht = True
                    stand = daten.lies_json(self._pfad("hoerbuch.json")) or {}
                    if "hoerspiele" in stand:
                        stand[GUTE_NACHT_ID] = stand.pop("hoerspiele")
                        daten.schreibe_json(self._pfad("hoerbuch.json"), stand)
            korrigiert = True
            log.info("3.4: Katalog übernommen (Zeitarten, Sperrzeiten, Gute Nacht).")
        # 3.2: neue Vorgabe-Apps einmal ergänzen
        ergaenzt = self.einstellungen.setdefault("katalog_ergaenzt", [])
        vorhanden = {e.get("id") for e in eintraege if isinstance(e, dict)} if isinstance(eintraege, list) else set()
        for app_id in katalog_mod.NACHTRAEGLICH:
            if app_id not in ergaenzt:
                ergaenzt.append(app_id)
                if app_id not in vorhanden and isinstance(eintraege, list):
                    eintraege.append(copy.deepcopy(next(e for e in katalog_mod.VORGABE if e["id"] == app_id)))
                    log.info("Katalog: %s ergänzt.", app_id)
                korrigiert = True
                daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        # 4.6: Retro-Spiele zählen zur Gaming-Zeit (einmal; die Eltern können es danach wieder ändern)
        if not self.einstellungen.get("gaming_46") and isinstance(eintraege, list):
            self.einstellungen["gaming_46"] = True
            for eintrag in eintraege:
                if isinstance(eintrag, dict) and eintrag.get("typ") == "konsole" and eintrag.get("zeit") == "zaehlt":
                    eintrag["zeit"] = "gaming"
                    log.info("4.6: %s zählt jetzt zur Gaming-Zeit.", eintrag.get("id"))
            korrigiert = True
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        if korrigiert:
            daten.schreibe_json(self._pfad("apps.json"), eintraege)
        try:
            return katalog_mod.pruefe_katalog(eintraege)
        except katalog_mod.KatalogFehler as fehler:
            log.error("apps.json ungültig, Vorgabe gilt:\n%s", fehler)
            return katalog_mod.pruefe_katalog(copy.deepcopy(katalog_mod.VORGABE))

    def app(self, app_id):
        for eintrag in self.katalog:
            if eintrag["id"] == app_id:
                return eintrag
        for eintrag in self.spielzimmer():
            if eintrag["id"] == app_id:
                return eintrag
        return None

    def spielzimmer(self):
        """4.6: eingebaute Spiele und Kacheln mit den Einstellungen der Eltern (an/aus, Zeitart, Limit, Sperrzeiten,
        Bewegungspause)."""
        eigen = self.einstellungen.get("spielzimmer") or {}
        archiv = archiv_mod.einstellungen(self.einstellungen.get("archiv"))
        return [dict(e, **eigen.get(e["id"], {}), **({"start": archiv[archiv_mod.APP_ART[e["id"]]]["ordner"]}
                                                      if e["id"] in archiv_mod.APP_ART else {})) for e in SPIELZIMMER]

    # ------------------------------------------------------------ 6.9.47: Bildschirmschoner und Standby
    SCHONER_WAHL = (0, 2, 5, 10, 15, 30)            # Minuten ohne Eingabe; 0 = aus
    STANDBY_WAHL = (0, 15, 30, 60, 90, 120)          # 0 = aus (ab Werk)
    STANDBY_WARNUNG_S = 60

    def bildschirm(self):
        b = self.einstellungen.get("bildschirm") or {}
        return {"schoner_min": b.get("schoner_min", 5) if b.get("schoner_min", 5) in self.SCHONER_WAHL else 5,
                "standby_min": b.get("standby_min", 0) if b.get("standby_min", 0) in self.STANDBY_WAHL else 0}

    # 6.9.66: „Erst-dann“ - Spiele (Gaming-Zeit) erst, wenn heute gelernt oder eine Mein-Tag-Liste geschafft ist. Ab Werk aus.
    ERST_DANN_LERNEN = (0, 5, 10, 15, 20, 30, 45, 60)

    def erst_dann(self):
        e = self.einstellungen.get("erst_dann") or {}
        return {"aktiv": e.get("aktiv") is True,
                "lernen_min": e.get("lernen_min", 15) if e.get("lernen_min", 15) in self.ERST_DANN_LERNEN else 15,
                "liste": e.get("liste", True) is not False}

    def _erst_dann_offen(self, jetzt):
        """None, wenn Spiele frei sind - sonst ein kindgerechter Satz, was noch fehlt."""
        e = self.erst_dann()
        if not e["aktiv"]:
            return None
        z = self.familie.zustand
        gelernt = 0 if z.get("lern_datum") != jetzt.date().isoformat() else (z.get("lern_s", 0) + z.get("lern_offen_s", 0)) // 60
        if e["lernen_min"] and gelernt >= e["lernen_min"]:
            return None
        if e["liste"] and self.meintag()["aktiv"]:
            mz = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
            if any((mz.get("puenktlich") or {}).get(k) for k in mz.get("geschafft") or {}):   # 8.0.69: nur rechtzeitig geschafft
                return None
        teile = []
        if e["lernen_min"]:
            teile.append("noch %d Minuten lernen" % max(1, e["lernen_min"] - gelernt))
        if e["liste"] and self.meintag()["aktiv"]:
            teile.append("eine Liste in „Mein Tag“ rechtzeitig schaffen")
        if not teile:
            return None
        return "Erst " + " oder ".join(teile) + " – dann gehen die Spiele!"

    def _routine_laeuft(self):
        """8.0.88: Läuft gerade eine Mein-Tag-Liste, die noch nicht geschafft ist (zwischen Beginn und „fertig um“)?"""
        try:
            m = self.meintag()
            if not m["aktiv"]:
                return False
            jetzt = self.uhr()
            return meintag_mod.laufende_liste(m, jetzt, self._ferien_heute(jetzt), self.meintag_zustand) is not None
        except Exception:   # noqa: BLE001 - Standby darf daran nie scheitern
            return False

    def _standby_takt(self, laeuft, ruhig):
        """Fernseher aus, wenn lange niemand eine Taste drückt und keine App läuft (Video, Hörbuch, Spiel, Retro).
        Eine Minute vorher ein Hinweis; ist der Wecker nicht sicher, bleibt der Nachthimmel (nachts_aus)."""
        minuten = self.bildschirm()["standby_min"]
        # 8.0.88: Schläft der Fernseher schon (Schlafseite), gibt es kein neues „aus“ - am Gerät kam alle 15 Minuten ein
        # weiterer Standby-Befehl, den ganzen Vormittag lang
        if self.schlafen:
            self._standby_stand = "aus"
            return
        # 8.0.3: einmal aus reicht - erst nach einer echten Eingabe wieder zählen (vorher kam alle 30 Minuten ein neues „aus“)
        if getattr(self, "_standby_stand", None) == "aus" and getattr(self, "_standby_eingabe", None) == self.letzte_eingabe:
            return
        beschaeftigt = self.aktuell or laeuft or self.hoerbuch_laeuft() or self.wecker_laeuft or self.nachtruhe \
            or self._routine_laeuft()                    # 8.0.88: während einer laufenden Mein-Tag-Liste bleibt der Fernseher an
        if not minuten or beschaeftigt or ruhig < minuten * 60 - self.STANDBY_WARNUNG_S:
            self._standby_stand = None
            return
        stand = getattr(self, "_standby_stand", None)
        if stand is None:
            self._standby_stand = "gewarnt"
            self.auftrag("hinweis", text="Niemand drückt eine Taste – in einer Minute schalte ich den Fernseher aus.")
        elif stand == "gewarnt" and ruhig >= minuten * 60:
            self._standby_stand = "aus"
            self.nachts_aus("Standby nach %d Minuten ohne Eingabe" % minuten)
            self._standby_eingabe = self.letzte_eingabe

    # ------------------------------------------------------------ 6.9.42: eigene Hintergründe der Startseite
    def _hintergrund_ordner(self):
        return self._pfad(os.path.join("bilder", "hintergruende"))

    def hintergruende(self):
        return bilder_mod.liste(self._hintergrund_ordner())

    def hintergrund_datei(self, name):
        """Pfad einer hochgeladenen Hintergrund-Datei (nur gültige Namen) oder ValueError."""
        if not isinstance(name, str) or not bilder_mod.NAME.match(name):
            raise ValueError("Unbekanntes Bild.")
        pfad = os.path.join(self._hintergrund_ordner(), name)
        if not os.path.isfile(pfad):
            raise ValueError("Das Bild gibt es nicht mehr.")
        return pfad

    def hintergrund_speichern(self, inhalt):
        """Ein Bild der Eltern (Bytes) prüfen und ablegen. Rückgabe: Dateiname."""
        import hashlib
        endung = bilder_mod.pruefe_hintergrund(inhalt)
        ordner = self._hintergrund_ordner()
        if len(self.hintergruende()) >= bilder_mod.HINTERGRUND_ANZAHL:
            raise ValueError("Es sind schon %d Bilder da – bitte erst eins löschen." % bilder_mod.HINTERGRUND_ANZAHL)
        os.makedirs(ordner, exist_ok=True)
        name = "hg-%s.%s" % (hashlib.sha1(inhalt).hexdigest()[:12], endung)
        ziel = os.path.join(ordner, name)
        with open(ziel + ".neu", "wb") as f:
            f.write(inhalt)
        os.replace(ziel + ".neu", ziel)
        log.info("Eigener Hintergrund gespeichert: %s (%d KB).", name, len(inhalt) // 1024)
        return name

    def hintergrund_loeschen(self, name):
        pfad = self.hintergrund_datei(name)
        d = dict(self.einstellungen.get("design") or {})
        hg = {k: v for k, v in (d.get("hintergruende") or {}).items() if v != name}
        if hg != (d.get("hintergruende") or {}):
            d["hintergruende"] = hg
            self.einstellungen_aendern({"design": d})
        os.remove(pfad)
        log.info("Eigener Hintergrund gelöscht: %s.", name)

    def hintergrund_ordner_liste(self):
        """Bilder im FileBrowser-Ordner der Eltern (oberste Ebene)."""
        link = design_mod.einstellungen(self.einstellungen.get("design"))["hintergrund_ordner"]
        if not link:
            return []
        return [t["pfad"] for t in hoerbuch.liste(link, "", endungen=hoerbuch.BILD)["titel"]][:200]

    def hintergrund_aus_ordner(self, pfad):
        """Ein Bild aus dem FileBrowser-Ordner als eigene Kopie übernehmen (läuft dann auch ohne Server)."""
        link = design_mod.einstellungen(self.einstellungen.get("design"))["hintergrund_ordner"]
        if not link:
            raise ValueError("Es ist kein Bilder-Ordner eingetragen.")
        adresse = hoerbuch.bild_adresse(link, pfad)
        try:
            with urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "FernsehFranzi"}), timeout=30) as a:
                inhalt = a.read(bilder_mod.HINTERGRUND_MAX_BYTES + 1)
        except OSError as fehler:
            raise ValueError("Das Bild ist gerade nicht erreichbar (%s)." % fehler) from None
        return self.hintergrund_speichern(inhalt)

    # ------------------------------------------------------------ 8.0.66: eigene Ausmalbilder (Malen am TV)
    def _ausmal_ordner(self):
        return self._pfad(os.path.join("bilder", "ausmalbilder"))

    def ausmalbilder(self):
        """Die hochgeladenen Ausmalbilder (neueste zuletzt hochgeladene zuerst)."""
        ordner = self._ausmal_ordner()
        namen = bilder_mod.ausmal_liste(ordner)
        return sorted(namen, key=lambda n: os.path.getmtime(os.path.join(ordner, n)), reverse=True)

    def ausmalbild_datei(self, name):
        if not isinstance(name, str) or not bilder_mod.AUSMAL_NAME.match(name):
            raise ValueError("Unbekanntes Ausmalbild.")
        pfad = os.path.join(self._ausmal_ordner(), name)
        if not os.path.isfile(pfad):
            raise ValueError("Das Ausmalbild gibt es nicht mehr.")
        return pfad

    def ausmalbild_speichern(self, inhalt):
        import hashlib
        endung = bilder_mod.pruefe_ausmalbild(inhalt)
        ordner = self._ausmal_ordner()
        name = "am-%s.%s" % (hashlib.sha1(inhalt).hexdigest()[:12], endung)
        if name not in self.ausmalbilder() and len(self.ausmalbilder()) >= bilder_mod.AUSMAL_ANZAHL:
            raise ValueError("Es sind schon %d Ausmalbilder da – bitte erst eins löschen." % bilder_mod.AUSMAL_ANZAHL)
        os.makedirs(ordner, exist_ok=True)
        ziel = os.path.join(ordner, name)
        with open(ziel + ".neu", "wb") as f:
            f.write(inhalt)
        os.replace(ziel + ".neu", ziel)
        log.info("Ausmalbild gespeichert: %s (%d KB).", name, len(inhalt) // 1024)
        return name

    def ausmalbild_loeschen(self, name):
        os.remove(self.ausmalbild_datei(name))
        log.info("Ausmalbild gelöscht: %s.", name)

    # Franzi-Sticker zum Malen: drei sind immer da, alle 5 Lernrunden kommt einer dazu (Lernen lohnt sich)
    MALEN_FRANZI_START = ("froh", "hallo", "jubel")
    MALEN_FRANZI_LERNEN = ("staunen", "verliebt", "frech", "schlaf", "muede", "schwindelig", "grummelig", "genervt", "traurig")
    MALEN_FRANZI_RUNDEN = 5

    def malen_sticker(self, jetzt=None):
        """Sticker für Malen: Franzi-Posen (nur mit Franzi), Franzis Gegenstände (nur was sie besitzt), gesammelte Sticker."""
        jetzt = jetzt or self.uhr()
        franzi_posen, dinge, naechste = [], [], None
        if self.franzi()["aktiv"] and self.franzi_zustand:
            runden = int(self.lernstand.kennzahlen(jetzt).get("runden_gesamt") or 0)
            n = min(len(self.MALEN_FRANZI_LERNEN), runden // self.MALEN_FRANZI_RUNDEN)
            franzi_posen = list(self.MALEN_FRANZI_START) + list(self.MALEN_FRANZI_LERNEN[:n])
            if n < len(self.MALEN_FRANZI_LERNEN):
                naechste = (n + 1) * self.MALEN_FRANZI_RUNDEN - runden
            namen = {k[0]: k[2] for k in franzi_mod.KATALOG}
            dinge = [{"id": i, "name": namen.get(i, i)} for i in self.franzi_zustand.get("besitz", [])
                     if str(i).startswith(("moebel-", "spielzeug-", "fisch-"))]
        emoji = [s["symbol"] for s in self.familie.album() if s.get("seit")]
        return {"franzi": franzi_posen, "dinge": dinge, "emoji": emoji, "naechste_runden": naechste}

    # ------------------------------------------------------------ 6.9.52: Bild-Plätze (eigene Bilder statt der Vorgaben)
    def _bildplatz_ordner(self):
        return self._pfad(os.path.join("bilder", "plaetze"))

    def bildplatz_datei(self, platz):
        """Pfad eines eigenen Bildes für einen Platz (z. B. "raeume/raum-1.jpg") oder None."""
        if platz not in bilder_mod.BILDPLAETZE:
            return None
        pfad = os.path.join(self._bildplatz_ordner(), platz.replace("/", "__"))
        return pfad if os.path.isfile(pfad) else None

    def bildplaetze(self):
        return [{"platz": p, "name": n, "gruppe": g, "min": list(m), "alpha": a, "eigen": bool(self.bildplatz_datei(p)),
                 "teil": bilder_mod.HUEPFEN_TEIL.get(p, "")}                       # 8.0.136: Untergruppe bei „Franzi hüpft“
                for p, (n, g, m, _, a) in bilder_mod.BILDPLAETZE.items()]

    def bildplatz_speichern(self, platz, inhalt):
        bilder_mod.pruefe_bildplatz(platz, inhalt)
        ordner = self._bildplatz_ordner()
        os.makedirs(ordner, exist_ok=True)
        ziel = os.path.join(ordner, platz.replace("/", "__"))
        with open(ziel + ".neu", "wb") as f:
            f.write(inhalt)
        os.replace(ziel + ".neu", ziel)
        log.info("Eigenes Bild für %s gespeichert (%d KB).", platz, len(inhalt) // 1024)

    def bildplatz_zuruecksetzen(self, platz):
        pfad = self.bildplatz_datei(platz)
        if pfad:
            os.remove(pfad)
            log.info("Bild-Platz %s zurück zur Vorgabe.", platz)

    # ------------------------------------------------------------ 6.9.41: Archiv-Ordner (Filme, Musik)
    def archiv(self):
        return archiv_mod.einstellungen(self.einstellungen.get("archiv"))

    # ------------------------------------------------------------ 8.0.25: Cover und Beschreibungen per Knopf
    def tmdb_schluessel(self):
        return str((self.einstellungen.get("metadaten") or {}).get("tmdb") or "")

    # ------------------------------------------------------------ 8.0.29: neue Version?
    def update_aktiv(self):
        return (self.einstellungen.get("update") or {}).get("aktiv", True) is not False

    def update_status(self):
        st = dict(self.update.stand)
        st["neu"] = bool(st.get("version")) and update_mod.neuer(st.get("version"), self.version)
        st["aktiv"], st["eigene"] = self.update_aktiv(), self.version
        return st

    def update_pruefen(self, warten=False):
        if self._update_laeuft:
            return self.update_status()
        self._update_laeuft = True

        def arbeit():
            try:
                erg = update_mod.pruefen(self.version)
                erg["geprueft"] = self.uhr().isoformat(timespec="seconds")
                alt = self.update.stand
                if erg.get("fehler") and alt.get("version"):          # bei Netzfehler den letzten Stand behalten
                    erg = dict(alt, fehler=erg["fehler"], geprueft=erg["geprueft"])
                self.update.speichern(erg)
                if erg.get("neu") and not alt.get("gemeldet") == erg.get("version"):
                    self.telegram.melde_eltern("bericht", "🆕 FernsehFranzi %s ist da – im Elternbereich steht, was neu ist und wie das Update geht." % erg["version"])
                    self.update.speichern(dict(erg, gemeldet=erg["version"]))
            finally:
                self._update_laeuft = False
        t = threading.Thread(target=arbeit, daemon=True, name="update")
        t.start()
        if warten:
            t.join(20)
        return self.update_status()

    def _update_takt(self, jetzt):
        """Einmal am Tag nachsehen - nicht, solange eine App läuft (volle Leistung), und nur wenn eingeschaltet."""
        if not self.update_aktiv() or self._update_laeuft:
            return
        if self._update_ab is None:
            self._update_ab = self.monoton() + 600
        if self.monoton() < self._update_ab:
            return
        try:
            zuletzt = datetime.fromisoformat(self.update.stand.get("geprueft") or "2000-01-01T00:00:00")
        except ValueError:
            zuletzt = datetime(2000, 1, 1)
        if (jetzt - zuletzt).total_seconds() >= update_mod.ABSTAND_S:
            self.update_pruefen()

    def metadaten_stand(self):
        m = self.metadaten.daten
        return dict(self._meta_stand, musik=len(m["musik"]), filme=len(m["filme"]))

    def metadaten_holen(self, art, neu=False):
        """Im Hintergrund für alle freigegebenen Einträge Infos holen (Musik: je Album, Filme: je Eintrag)."""
        if art not in ("musik", "video"):
            raise ValueError("Unbekannte Art.")
        if self._meta_stand.get("laeuft"):
            raise ValueError("Es werden gerade schon Infos geholt.")
        if art == "video" and not metadaten_mod.SCHLUESSEL.fullmatch(self.tmdb_schluessel()):
            raise ValueError("Für Filme bitte zuerst den TMDB-Schlüssel eintragen.")
        a = self.archiv()[art]
        if not a["ordner"]:
            raise ValueError("Es ist noch kein Ordner eingetragen.")
        self._meta_stand = {"laeuft": True, "art": art, "fertig": 0, "gesamt": 0, "gefunden": 0, "fehler": ""}

        def arbeit():
            try:
                aufgaben = []
                for oben in sorted(a["freigaben"]):
                    name = oben.split("/")[-1]
                    if art == "video":
                        aufgaben += self._film_aufgaben(a["ordner"], oben, name)      # 8.0.49: Kategorie-Ordner -> Filme einzeln
                        continue
                    try:
                        l = hoerbuch.liste(a["ordner"], oben, endungen=archiv_mod.ARTEN["musik"]["endungen"])
                    except hoerbuch.HoerbuchFehler:
                        continue
                    if l["titel"]:
                        aufgaben.append(("musik", oben, ("", name)))
                    aufgaben += [("musik", o["pfad"], (name, o["name"])) for o in l["ordner"]]
                aufgaben = [x for x in aufgaben if not (self.metadaten.eintrag(x[0], x[1]) or {}).get("von_hand")
                            and (neu or not self.metadaten.eintrag(x[0], x[1]))]          # 8.0.45: Wahl von Hand bleibt
                self._meta_stand["gesamt"] = len(aufgaben)
                for wohin, pfad, werte in aufgaben[:300]:
                    try:
                        e = self.metadaten.film_holen(pfad, werte[0], self.tmdb_schluessel()) if wohin == "filme" \
                            else self.metadaten.musik_holen(pfad, *werte)
                        if e:
                            self._meta_stand["gefunden"] += 1
                    except metadaten_mod.MetadatenFehler as f:
                        self._meta_stand["fehler"] = str(f)
                    self._meta_stand["fertig"] += 1
            except Exception as f:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                log.exception("Metadaten")
                self._meta_stand["fehler"] = str(f)[:120]
            finally:
                self._meta_stand["laeuft"] = False
                log.info("Metadaten %s: %s", art, self._meta_stand)
        threading.Thread(target=arbeit, daemon=True, name="metadaten").start()
        return self.metadaten_stand()

    # 8.0.45: Film-Infos von Hand suchen und wählen (wie bei Plex „Passenden Titel suchen“)
    def metadaten_filme_liste(self):
        """Freigegebene Filme/Serien mit Stand: hat Cover? Titel aus TMDB? (für die Liste im Elternbereich)"""
        aus = []
        for pfad in sorted(self.archiv()["video"]["freigaben"]):
            e = self.metadaten.eintrag("filme", pfad) or {}
            aus.append({"pfad": pfad, "name": pfad.split("/")[-1], "suche": metadaten_mod.sauberer_name(pfad.split("/")[-1]),
                        "titel": e.get("titel"), "jahr": e.get("jahr"), "cover": bool(e.get("cover")), "von_hand": bool(e.get("von_hand"))})
        return aus

    def metadaten_suche(self, text):
        return self.metadaten.film_suchen(text, self.tmdb_schluessel())

    def metadaten_waehlen(self, pfad, tmdb_id, art):
        if pfad not in self.archiv()["video"]["freigaben"]:
            raise ValueError("Dieser Film ist nicht freigegeben.")
        e = self.metadaten.film_waehlen(pfad, tmdb_id, art, self.tmdb_schluessel())
        log.info("Film-Infos von Hand: %s -> %s", pfad, e.get("titel"))
        return {k: v for k, v in e.items() if k in ("titel", "jahr", "cover")}

    def _film_aufgaben(self, ordner, oben, name):
        """8.0.49: Ein Film (Datei) oder eine Serie (Ordner mit Staffel-Ordnern oder Folgen „S01E02“) wird als Ganzes gesucht.
        Ein Kategorie-Ordner („Weihnachten“, „DISNEY“ mit lauter Filmen) nicht - dann jeder Film darin einzeln
        (vorher fand TMDB für „Comedy“ eine fremde Serie). Ein falscher Eintrag für den Kategorie-Ordner wird entfernt."""
        if metadaten_mod.VIDEO_ENDUNG.search(oben):
            return [("filme", oben, (name,))]
        try:
            l = hoerbuch.liste(ordner, oben, endungen=archiv_mod.ARTEN["video"]["endungen"])
        except hoerbuch.HoerbuchFehler:
            return [("filme", oben, (name,))]
        serie = bool(l["ordner"]) or any(metadaten_mod.FOLGE.search(t["name"]) for t in l["titel"]) or len(l["titel"]) <= 1
        if serie:
            return [("filme", oben, (name,))]
        alt = self.metadaten.eintrag("filme", oben)
        if alt and not alt.get("von_hand"):
            self.metadaten.loeschen("filme", oben)
        return [("filme", t["pfad"], (t["name"],)) for t in l["titel"]]

    def metadaten_cover(self, app_id, ordner):
        """Lokales Cover (MusicBrainz/TMDB) für einen Ordner oder Film - vor dem Bild im Ordner.
        8.0.49: Für einen Künstler-Ordner (Musik) das Cover seines ersten Albums mit Cover."""
        art = {"archiv-musik": "musik", "archiv-video": "filme"}.get(app_id)
        if not art:
            return None
        pfad = hoerbuch.sauberer_pfad(ordner)
        e = self.metadaten.eintrag(art, pfad)
        if (not e or not e.get("cover")) and art == "musik" and "/" not in pfad:
            e = next((x for k, x in sorted(self.metadaten.daten["musik"].items()) if k.startswith(pfad + "/") and x.get("cover")), None)
        return self.metadaten.bild_pfad(e.get("cover")) if e else None

    def metadaten_fuer_tv(self, art):
        art = {"musik": "musik", "video": "filme", "filme": "filme"}.get(art)
        if not art:
            raise ValueError("Unbekannte Art.")
        frei = self.archiv()["musik" if art == "musik" else "video"]["freigaben"]
        return {p: {k: v for k, v in e.items() if k in ("titel", "kuenstler", "jahr", "beschreibung", "titelliste")}
                for p, e in self.metadaten.daten[art].items() if archiv_mod.oberster(p) in frei}

    def archiv_bereit(self, art):
        a = self.archiv()[art]
        return bool(a["ordner"] and a["freigaben"])

    def _archiv_eintrag_app(self, app, pfad):
        """Die App, wie sie für einen Eintrag (Film) gilt - mit Belohnung (kein Limit / auch in Sperrzeiten)."""
        art = archiv_mod.APP_ART.get(app["id"])
        flaggen = self.archiv()[art]["freigaben"].get(archiv_mod.oberster(pfad)) if art else None
        return archiv_mod.als_belohnung(app, flaggen) if flaggen else app

    def _archiv_jetzt_erlaubt(self, app, pfad, jetzt):
        """Ist ein Eintrag freigegeben und darf er jetzt laufen (Zeit, Sperrzeit, je mit Belohnung)?"""
        art = archiv_mod.APP_ART[app["id"]]
        if archiv_mod.oberster(pfad) not in self.archiv()[art]["freigaben"]:
            return False
        ok, _, _ = self.konto.darf_starten(self._archiv_eintrag_app(app, pfad), jetzt, uhr_sicher=bool(self.uhr_sicher()))
        return ok

    def _start_app(self, app, jetzt, sicher):
        """6.9.41: Archiv-Kachel geht auch, wenn nur ein Belohnungs-Film gerade erlaubt ist."""
        ok, grund, art = self.konto.darf_starten(app, jetzt, uhr_sicher=sicher)
        if ok and erst_lernen(app):                          # 6.9.66: Erst-dann · 8.0.64: je App einstellbar
            fehlt = self._erst_dann_offen(jetzt)
            if fehlt:
                return False, fehlt, "lernen"              # 8.0.49: eigene Art - am TV „📚 erst lernen“, nicht „Zeit um“
        if ok or (app or {}).get("id") not in archiv_mod.APP_ART:
            return ok, grund, art
        a = self.archiv()[archiv_mod.APP_ART[app["id"]]]
        for pfad, flaggen in a["freigaben"].items():
            if any(flaggen.values()) and self.konto.darf_starten(archiv_mod.als_belohnung(app, flaggen), jetzt, uhr_sicher=sicher)[0]:
                return True, "", ""
        return ok, grund, art

    def archiv_inhalt(self, art):
        """Für die Eltern: oberste Ebene des Archiv-Ordners (Ordner und Dateien) mit Freigabe-Stand."""
        if art not in archiv_mod.ARTEN:
            raise ValueError("Unbekanntes Archiv.")
        a = self.archiv()[art]
        if not a["ordner"]:
            return {"eintraege": [], "ordner": ""}
        l = hoerbuch.liste(a["ordner"], "", endungen=archiv_mod.ARTEN[art]["endungen"])
        eintraege = [{"pfad": x["pfad"], "name": x["name"], "ordner": True} for x in l["ordner"]] + \
                    [{"pfad": x["pfad"], "name": x["name"], "ordner": False} for x in l["titel"]]
        for x in eintraege:
            x["freigabe"] = a["freigaben"].get(x["pfad"])
        return {"eintraege": eintraege[:archiv_mod.FREIGABEN_MAX], "ordner": a["ordner"]}

    # ------------------------------------------------------------ Hörbücher (3.3)
    def _hoerbuch_app(self, app_id):
        if app_id == "lied-samples":                       # 8.0.129: Lied-Bastler liest den Klang-Ordner „Samples“
            if not self.klaenge_ordner("samples"):
                raise ValueError("Es gibt noch keine Samples – Mama oder Papa tragen den Ordner „Samples“ ein.")
            return {"id": app_id, "typ": "hoerbuch", "start": self.klaenge_ordner("samples"), "name": "Samples"}
        if app_id == "routine-lieder":                     # 8.0.119: Liederbox liest den Klang-Ordner „Timer- & Routine-Musik“
            if not self.klaenge_ordner("timer"):
                raise ValueError("Die Liederbox hat noch keine Lieder – Mama oder Papa tragen den Ordner „Timer- & Routine-Musik“ ein.")
            return {"id": app_id, "typ": "hoerbuch", "start": self.klaenge_ordner("timer"), "name": "Liederbox"}
        app = self.app(app_id)
        if not app or app.get("typ") not in ("hoerbuch", "video"):
            raise ValueError("Diese Hörbuch-App gibt es nicht.")
        if not app.get("start"):
            raise ValueError("Die Hörbücher sind noch nicht eingerichtet. Bitte Mama oder Papa fragen.")
        return app

    def hoerbuch_laeuft(self):
        """Spielt gerade ein Hörbuch? (Der Player meldet sich alle 15 s, solange er spielt.)"""
        app = self.app(self.aktuell) if self.aktuell else None
        return bool(app) and app.get("typ") == "hoerbuch" and self.aktuell not in archiv_mod.APP_ART \
            and self.monoton() < self._hoerbuch_spielt_bis          # 6.9.48: Musik ist kein Einschlaf-Hörbuch

    def hoerbuch_liste(self, app_id, pfad=""):
        app = self._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART and pfad and not self._archiv_jetzt_erlaubt(app, pfad, self.uhr()):
            raise ValueError("Das ist gerade nicht freigegeben.")
        ergebnis = hoerbuch.liste(app["start"], pfad,
                                  endungen=hoerbuch.VIDEO if app["typ"] == "video" else hoerbuch.AUDIO)
        if app_id in archiv_mod.APP_ART and not hoerbuch.sauberer_pfad(pfad):
            # 6.9.41: oben nur, was die Eltern freigegeben haben und was gerade laufen darf
            jetzt = self.uhr()
            ergebnis["ordner"] = [x for x in ergebnis["ordner"] if self._archiv_jetzt_erlaubt(app, x["pfad"], jetzt)]
            ergebnis["titel"] = [x for x in ergebnis["titel"] if self._archiv_jetzt_erlaubt(app, x["pfad"], jetzt)]
        ergebnis["stand"] = (daten.lies_json(self._pfad("hoerbuch.json")) or {}).get(app_id)
        st = ergebnis["stand"]
        if app_id in archiv_mod.APP_ART and st and not self._archiv_jetzt_erlaubt(app, st.get("titel") or st.get("ordner") or "", self.uhr()):
            ergebnis["stand"] = None                         # 6.9.41: „Weiterschauen“ nur bei Freigegebenem
        # 6.9.51: Fortschritt je Titel (nur was hier sichtbar sein darf) und Belohnungs-Zeichen
        fs = (daten.lies_json(self._pfad("hoerbuch.json")) or {}).get(app_id + "#fortschritt") or {}
        if app_id in archiv_mod.APP_ART:
            jetzt = self.uhr()
            fs = {k: v for k, v in fs.items() if self._archiv_jetzt_erlaubt(app, k, jetzt)}
            fr = self.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]
            ergebnis["belohnung"] = {k: v for k, v in fr.items() if any(v.values())}
        ergebnis["fortschritt"] = fs
        ergebnis["schlaf_max_min"] = int(self.familie.einstellungen()["hoerbuch"].get("schlaf_max_min", 60))
        return ergebnis

    def hoerbuch_cover(self, app_id, ordner):
        """4.0: Adresse des Cover-Bilds eines Ordners (eine Stunde zwischengespeichert) oder None."""
        app = self._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(ordner) not in self.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            return None
        schluessel = (app_id, hoerbuch.sauberer_pfad(ordner))
        treffer = self._cover_cache.get(schluessel)
        if treffer is None or self.monoton() - treffer[1] > 3600:
            try:
                treffer = (hoerbuch.cover_in(app["start"], ordner), self.monoton())
            except hoerbuch.HoerbuchFehler:
                treffer = (None, self.monoton())
            self._cover_cache[schluessel] = treffer
        return hoerbuch.bild_adresse(app["start"], treffer[0]) if treffer[0] else None

    def hoerbuch_datei(self, app_id, pfad):
        app = self._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART and not self._archiv_jetzt_erlaubt(app, pfad, self.uhr()):
            raise ValueError("Das ist gerade nicht freigegeben.")
        return hoerbuch.datei_adresse(app["start"], pfad, hoerbuch.VIDEO if app["typ"] == "video" else hoerbuch.AUDIO)

    def still(self):
        """Gute-Nacht-Modus: Hörbuch spielt, Einschlafbild oder Fernseher für die Nacht aus - dann keine Töne
        (kein Gong, kein Countdown), Erinnerungen warten bis morgen (Entscheidung 9.3)."""
        return self.nachtruhe or self.hoerbuch_laeuft() or self.monoton() < self._dunkel_bis

    FORTSCHRITT_MAX = 120

    def hoerbuch_stand(self, app_id, ordner, titel, sekunde, spielt=False, dunkel=False, dauer=0, fertig=False):
        """Wo das Kind aufgehört hat (je App): beim nächsten Öffnen „Weiterhören“.
        6.9.51: dazu der Fortschritt je Titel (Filme/Folgen: Balken, „gesehen“ ✅, Reihe „Weiterschauen“)."""
        self._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART:                     # 6.9.41: welcher Film läuft (für Belohnungen im Takt)
            self._archiv_laeuft = (app_id, titel or ordner, self.monoton()) if spielt else None
        self._hoerbuch_spielt_bis = self.monoton() + 60 if spielt else 0
        self._dunkel_bis = self.monoton() + 60 if dunkel else 0
        if not titel:
            return None
        titel = hoerbuch.sauberer_pfad(titel)
        jetzt_s = self.uhr().isoformat(timespec="seconds")
        stand = {"ordner": hoerbuch.sauberer_pfad(ordner), "titel": titel, "sekunde": max(0, int(sekunde)), "zeit": jetzt_s}
        with self.lock:
            alle = daten.lies_json(self._pfad("hoerbuch.json")) or {}
            if fertig:
                if (alle.get(app_id) or {}).get("titel") == titel:
                    alle.pop(app_id, None)                   # fertig geschaut: kein „Weiterschauen“ mehr dafür
                stand = None
            else:
                alle[app_id] = stand
            fs = alle.setdefault(app_id + "#fortschritt", {})
            fs[titel] = {"sekunde": max(0, int(sekunde)), "dauer": max(0, int(dauer or 0)), "zeit": jetzt_s,
                         "gesehen": bool(fertig) or bool((fs.get(titel) or {}).get("gesehen"))}
            if len(fs) > self.FORTSCHRITT_MAX:
                for alt in sorted(fs, key=lambda k: fs[k]["zeit"])[:len(fs) - self.FORTSCHRITT_MAX]:
                    del fs[alt]
            daten.schreibe_json(self._pfad("hoerbuch.json"), alle)
        return stand

    FAVORITEN_MAX = 300

    def favoriten(self, app_id):
        """6.9.48: Lieblingslieder/-filme je App (Pfade), z. B. für die Musik-Seite."""
        self._hoerbuch_app(app_id)
        return list((daten.lies_json(self._pfad("hoerbuch.json")) or {}).get(app_id + "#favoriten") or [])

    def favorit_setzen(self, app_id, pfad, an):
        app = self._hoerbuch_app(app_id)
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not pfad:
            raise ValueError("Was soll gemerkt werden?")
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(pfad) not in self.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            raise ValueError("Das ist gerade nicht freigegeben.")
        with self.lock:
            alle = daten.lies_json(self._pfad("hoerbuch.json")) or {}
            liste = [x for x in (alle.get(app_id + "#favoriten") or []) if x != pfad]
            if an:
                liste = [pfad] + liste
            alle[app_id + "#favoriten"] = liste[:self.FAVORITEN_MAX]
            daten.schreibe_json(self._pfad("hoerbuch.json"), alle)
        log.debug("Favorit %s %s: %s", app.get("id"), "an" if an else "aus", pfad)
        return alle[app_id + "#favoriten"]

    # 8.0.17: Playlisten - die Eltern legen Listen an (Name + Symbol), das Kind füllt sie am Fernseher
    PLAYLISTEN_VORGABE = [{"id": "party", "name": "Party", "symbol": "🎉"}, {"id": "schlafen", "name": "Einschlafen", "symbol": "🌙"},
                          {"id": "unterwegs", "name": "Unterwegs", "symbol": "🚗"}]
    PLAYLISTEN_MAX, PLAYLIST_TITEL_MAX = 8, 200

    def playlisten_def(self):
        p = self.einstellungen.get("playlisten")
        return copy.deepcopy(p if isinstance(p, list) else self.PLAYLISTEN_VORGABE)

    def playlisten(self, app_id):
        self._hoerbuch_app(app_id)
        alle = daten.lies_json(self._pfad("hoerbuch.json")) or {}
        return [dict(p, titel=list(alle.get("%s#liste:%s" % (app_id, p["id"])) or [])) for p in self.playlisten_def()]

    def playlist_titel(self, app_id, liste, pfad, an):
        self._hoerbuch_app(app_id)
        if liste not in [p["id"] for p in self.playlisten_def()]:
            raise ValueError("Diese Liste gibt es nicht.")
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not pfad:
            raise ValueError("Welches Lied?")
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(pfad) not in self.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            raise ValueError("Das ist gerade nicht freigegeben.")
        schluessel = "%s#liste:%s" % (app_id, liste)
        with self.lock:
            alle = daten.lies_json(self._pfad("hoerbuch.json")) or {}
            titel = [x for x in (alle.get(schluessel) or []) if x != pfad]
            if an:
                titel.append(pfad)
            alle[schluessel] = titel[-self.PLAYLIST_TITEL_MAX:]
            daten.schreibe_json(self._pfad("hoerbuch.json"), alle)
        return self.playlisten(app_id)

    def hoerbuch_schlaf_ende(self, grund=""):
        """Sleep-Timer abgelaufen (oder das Hörbuch ist im Dunkeln zu Ende): Fernseher aus - wenn der Wecker ihn sicher
        wieder einschalten kann, sonst bleibt der Nachthimmel."""
        # Kein zurueck(): die Startseite wäre hell, falls der Fernseher CEC ignoriert. Das Bild bleibt dunkel.
        log.info("Hörbuch: Sleep-Timer abgelaufen%s.", " (%s)" % grund if grund else "")
        self._hoerbuch_spielt_bis = 0
        self.nachtruhe = True
        return self.nachts_aus("Hörbuch zu Ende")

    # ------------------------------------------------------------ 6.1: Standby nur, wenn der Wecker sicher ist
    WECKER_VORLAUF = timedelta(hours=18)

    def geraet_info(self):
        return daten.lies_json(self._pfad("geraet.json")) or {}

    def _frei_am(self, tag):
        """8.0.90: Ferien oder Feiertag an diesem Tag? (für „Wecker nur an Schultagen / nur an freien Tagen“)"""
        try:
            return bool(zeitkonto.in_ferien(tag, self._regeln()))
        except Exception:   # noqa: BLE001 - im Zweifel wie bisher klingeln
            return False

    def wecker_naechster(self):
        """8.0.90: nächster Wecker für die Eltern-Seite: {"zeit": ISO, "nr", "uhr"} oder None."""
        n = wecker_mod.naechster_eintrag(self.wecker(), self.uhr(), frei_am=self._frei_am)
        return {"zeit": n[0].isoformat(timespec="minutes"), "nr": n[1]["nr"], "uhr": n[1]["zeit"]} if n else None

    def wecker_bald(self, jetzt=None):
        """Nächster Wecker (Beginn mit Sonnenaufgang), wenn er in den nächsten 18 Stunden liegt - sonst None."""
        jetzt = jetzt or self.uhr()
        naechster = wecker_mod.naechster(self.wecker(), jetzt, frei_am=self._frei_am)
        return naechster if naechster and naechster - jetzt <= self.WECKER_VORLAUF else None

    def nachts_aus(self, grund):
        """Fernseher für die Nacht ausschalten (Standby). Steht ein Wecker an und ist nicht geprüft, dass der Fernseher
        sich per HDMI-CEC wieder einschalten lässt, bleibt er an und zeigt den dunklen Nachthimmel."""
        bald = self.wecker_bald()
        if bald and self.geraet_info().get("cec_an") is not True:
            log.info("%s: Wecker um %s und Einschalten per CEC nicht geprüft - Fernseher bleibt an (Nachthimmel).",
                     grund, bald.strftime("%H:%M"))
            self.nachthimmel = True
            return False
        log.info("%s: Fernseher aus (Standby).", grund)
        self.cec_befehl("standby")
        # 8.0.12: Der Pi 3B+ kann sich nicht selbst zum Wecker einschalten (keine Echtzeituhr). Statt der Startseite (Uhr,
        # Animationen, Abfragen alle 2 s) zeigt der Kiosk eine schwarze Seite, die fast nichts tut - bis zu einer Taste,
        # dem Wecker oder dem Beginn einer Routine.
        self.schlafen = True
        self.auftrag("schlafseite")
        return True

    def aufwachen(self, grund=""):
        """8.0.12: Ende der Schlafseite (Taste, Wecker, Routine) - zurück zur Startseite."""
        if self.schlafen:
            log.info("Aufwachen%s.", " (%s)" % grund if grund else "")
            self.schlafen = False
            self.auftrag("startseite")

    def fernseher_an(self):
        """8.0.40: Eltern-Seite „TV an“: Fernseher per CEC an, Schlafseite verlassen (Nachtruhe/Sperren bleiben, wie sie sind)."""
        self.aufwachen("TV an von der Eltern-Seite")
        self.cec_befehl("an")
        log.info("Eltern: Fernseher an.")

    # 8.0.42: Test-Seite (Erweiterte Einstellungen) - jede Funktion per Knopf am Fernseher ausprobieren. Zählt nie zur Zeit.
    TESTS = {"sonne-huegel": ("anker", "#sonne-1-huegel"), "sonne-ostsee": ("anker", "#sonne-1-ostsee"),
             "sonne-wald": ("anker", "#sonne-1-wald"), "nacht": ("anker", "#nacht"), "gute-nacht": ("anker", "#gute-nacht"),
             "pause": ("anker", "#pause-60"), "schoner": ("anker", "#schoner"), "hinweis": ("hinweis", ""),
             "tv-an": ("tv", "an"), "tv-aus": ("tv", "standby"), "startseite": ("startseite", ""),
             "franzi-reise": ("reise", "#spiel-franzi"),                    # 8.0.51: Postkarte testen
             "leistung": ("leistung", "30")}                                # 8.0.74: Leistung am Gerät messen

    def test_starten(self, was):
        art, wert = self.TESTS.get(str(was or ""), (None, None))
        if not art:
            raise ValueError("Diesen Test gibt es nicht.")
        if art == "tv":
            self.aufwachen("Test") if wert == "an" else None
            self.cec_befehl(wert)
        elif art == "hinweis":
            self.auftrag("hinweis", text="🔧 Test vom Elternbereich: Hallo! Der Fernseher bekommt Nachrichten.")
        elif art == "startseite":
            self.auftrag("startseite")
        elif art == "leistung":
            self.auftrag("leistung", sekunden=int(wert))
        elif art == "reise":
            if not self.franzi()["aktiv"]:
                raise ValueError("Franzi ist ausgeschaltet – erst unter „Franzi als Haustier“ einschalten.")
            jetzt = self.uhr()
            with self.lock:
                self.franzi_zustand = franzi_mod.reise_starten(self.franzi(), self.franzi_zustand, jetzt)
                daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
            self.aufwachen("Test")
            self.auftrag("anker", anker=wert)
        else:
            if wert.startswith("#sonne"):
                self.cec_befehl("an")
            self.aufwachen("Test")
            self.auftrag("anker", anker=wert)
        log.info("Test vom Elternbereich: %s", was)
        return {"was": was}

    def cec_test_starten(self):
        """Eltern-Seite: Fernseher aus, nach 15 s wieder an - eingabe.py fragt jeweils den Zustand ab und meldet ihn."""
        with self.lock:
            self._cec_test = {"seit": self.uhr().isoformat(timespec="seconds")}
        self.cec_befehl("test")

    def cec_test_ergebnis(self, aus, an):
        ergebnis = {"cec_aus": bool(aus), "cec_an": bool(aus and an), "geprueft": self.uhr().isoformat(timespec="seconds")}
        with self.lock:
            info = dict(self.geraet_info(), **ergebnis)
            daten.schreibe_json(self._pfad("geraet.json"), info)
            self._cec_test = None
        log.info("CEC-Test: aus=%s, an=%s", aus, an)
        return ergebnis

    def cec_test_stand(self):
        info = self.geraet_info()
        return {"laeuft": bool(self._cec_test), "cec_an": info.get("cec_an"), "cec_aus": info.get("cec_aus"),
                "geprueft": info.get("geprueft"), "wecker_bald": (lambda b: b.strftime("%H:%M") if b else None)(self.wecker_bald())}

    # ------------------------------------------------------------ Wecker (3.5)
    def wecker(self):
        return wecker_mod.einstellungen(self.einstellungen.get("wecker"))

    def wecker_toene(self):
        """Wecktöne aus dem FileBrowser-Ordner (nur die Dateien in der obersten Ebene)."""
        link = self.wecker()["toene"]
        if not link:
            return []
        try:
            return [t["pfad"] for t in hoerbuch.liste(link, "")["titel"]]
        except hoerbuch.HoerbuchFehler as fehler:
            log.warning("Wecktöne: %s", fehler)
            return []

    def wecker_ton_adresse(self, pfad):
        link = self.wecker()["toene"]
        if not link:
            raise ValueError("Es ist kein Weckton-Ordner eingerichtet.")
        return hoerbuch.datei_adresse(link, pfad)

    def wecker_liste_setzen(self, liste):
        """Vom Kind am Fernseher: nur die Wecker selbst - die Grenzen der Eltern gelten (frühestens, Lautstärke)."""
        w = self.wecker()
        w["liste"] = liste
        self.einstellungen_aendern({"wecker": w})

    def _wecker_takt(self, jetzt):
        w = self.wecker()
        faellig = wecker_mod.faellig(w, jetzt, self._wecker_erledigt, frei_am=self._frei_am)
        if self._schlummer and jetzt >= self._schlummer[0]:
            faellig.append(self._schlummer[1])
            self._schlummer = None
        if faellig and not self.wecker_laeuft:
            self._klingeln(w, faellig[0], jetzt)
        t_ = getattr(self, "_wecker_test", None)                         # 8.0.60: Test nach dem Schnell-Sonnenaufgang
        if t_ and self.monoton() >= t_[0] and not self.wecker_laeuft:
            self._wecker_test = None
            self._klingeln(w, t_[1], jetzt, test=True)
        for eintrag, minuten in wecker_mod.sonnenaufgang_faellig(w, jetzt, self._wecker_erledigt, frei_am=self._frei_am):
            log.info("Wecker %s: Sonnenaufgang (%d min).", eintrag["zeit"], minuten)
            self.nachtruhe, self.nachthimmel, self._dunkel_bis, self._hoerbuch_spielt_bis = False, False, 0, 0
            self.schlafen = False
            self.cec_befehl("an")
            self._sonne_ton = eintrag.get("szene_ton", "")                 # 8.0.30: eigener Klang (Weckton-Ordner)
            # 8.0.39: schon zum Sonnenaufgang die Weck-Lautstärke (die Szene wird im Browser in Stufen lauter);
            # der alte Wert kommt nach dem Wecker zurück
            vorher = self.system.lautstaerke_setzen(wecker_mod.lautstaerke(w, eintrag))
            if getattr(self, "_sonne_vorher", None) is None:
                self._sonne_vorher = vorher
            self.auftrag("sonne", minuten=minuten, szene=eintrag.get("szene", "huegel"))
        if len(self._wecker_erledigt) > 50:
            self._wecker_erledigt = set(list(self._wecker_erledigt)[-20:])

    def wecker_testen(self, nr):
        """8.0.60: Eltern-Seite „▶ testen“: Sonnenaufgang dieses Weckers im Schnelldurchlauf (1 Minute, falls eingestellt), dann
        klingelt er mit seinen Einstellungen. Keine Telegram-Meldung, die eingestellte Weckzeit bleibt unberührt."""
        eintrag = next((e for e in self.wecker()["liste"] if e.get("nr") == nr), None)
        if eintrag is None:
            raise ValueError("Diesen Wecker gibt es nicht.")
        w, jetzt = self.wecker(), self.uhr()
        if eintrag.get("sonne"):
            self.schlafen, self.nachtruhe = False, False
            self.cec_befehl("an")
            self._sonne_ton = eintrag.get("szene_ton", "")
            vorher = self.system.lautstaerke_setzen(wecker_mod.lautstaerke(w, eintrag))
            if getattr(self, "_sonne_vorher", None) is None:
                self._sonne_vorher = vorher
            self.auftrag("sonne", minuten=1, szene=eintrag.get("szene", "huegel"))
            self._wecker_test = (self.monoton() + 60, eintrag)
        else:
            self._klingeln(w, eintrag, jetzt, test=True)
        log.info("Wecker %s: Test von der Eltern-Seite.", eintrag.get("zeit"))
        return {"ok": True}

    def _klingeln(self, w, eintrag, jetzt, test=False):
        log.info("Wecker %s klingelt.", eintrag["zeit"])
        self.nachtruhe, self.nachthimmel, self._dunkel_bis, self._hoerbuch_spielt_bis = False, False, 0, 0     # morgens: wach
        self.schlafen = False                                                  # 8.0.12: der Wecker-Auftrag holt die Startseite
        laeuft, _ = self.system.retropie_zustand()
        if laeuft:
            self._retro_beenden()
        self.cec_befehl("an")
        laut = wecker_mod.lautstaerke(w, eintrag)
        vorher = self.system.lautstaerke_setzen(laut)
        if getattr(self, "_sonne_vorher", None) is not None:        # 8.0.39: Wert von vor dem Sonnenaufgang
            vorher, self._sonne_vorher = self._sonne_vorher, None
        self.wecker_laeuft = {"nr": eintrag["nr"], "zeit": eintrag["zeit"], "ton": eintrag.get("ton") or "",
                              "szene": eintrag.get("szene", "huegel"), "klang": eintrag.get("klang", ""),     # 8.0.30
                              "laut": laut, "seit": jetzt.isoformat(timespec="seconds"), "vorher": vorher, "test": test}
        self.auftrag("wecker")
        with self.lock:
            self.aktuell = None

    def wecker_aktion(self, aktion):
        """Vom Weckbildschirm: schlummern (5 min) oder aus."""
        if aktion not in ("schlummern", "aus"):
            raise ValueError("aktion muss schlummern oder aus sein.")
        laeuft = self.wecker_laeuft
        if not laeuft:
            return
        self.wecker_laeuft = None
        if laeuft.get("vorher") is not None:
            self.system.lautstaerke_setzen(laeuft["vorher"])
        if aktion == "aus" and not laeuft.get("test"):
            self.telegram.melde_eltern("wecker", "⏰ Der Wecker (%s Uhr) wurde ausgeschaltet." % laeuft.get("zeit", "?"))
            self.franzi_erlebnis("aufstehen")                              # 8.0.27
        if aktion == "schlummern" and not laeuft.get("test"):          # 8.0.60: ein Test schlummert nicht nach
            eintrag = next((e for e in self.wecker()["liste"] if e["nr"] == laeuft["nr"]), None)
            if eintrag:
                self._schlummer = (self.uhr() + timedelta(minutes=wecker_mod.SCHLUMMERN_MIN), eintrag)
        log.info("Wecker: %s.", aktion)

    # ------------------------------------------------------------ 6.8.5: „Ich brauche Hilfe“
    HILFE_PAUSE_S = 120

    def hilfe_bereit(self):
        """Nur wenn die Eltern es eingeschaltet haben und Telegram mit mindestens einem Eltern-Kontakt läuft."""
        if not (self.einstellungen.get("hilfe") or {}).get("aktiv"):
            return False
        t = telegram_mod.einstellungen(self.einstellungen.get("telegram") or {})
        return bool(t.get("aktiv") and any(c.get("eltern") for c in t.get("chats", [])))

    def hilfe_rufen(self):
        """Das Kind drückt „Ich brauche Hilfe“: sofort Telegram an alle Eltern-Kontakte. Höchstens alle 2 Minuten."""
        if not self.hilfe_bereit():
            raise ValueError("Der Hilfe-Knopf ist gerade aus. Bitte geh zu einem Erwachsenen.")
        jetzt = self.monoton()
        if jetzt - getattr(self, "_hilfe_zuletzt", -10 ** 9) < self.HILFE_PAUSE_S:
            return {"gesendet": [], "schon": True}
        self._hilfe_zuletzt = jetzt
        name = self.einstellungen.get("name") or "Dein Kind"
        namen = self.telegram.melde_eltern("hilfe", "🆘 %s braucht Hilfe und hat am Fernseher den Hilfe-Knopf gedrückt (%s Uhr)."
                                           % (name, self.uhr().strftime("%H:%M")))
        log.info("Hilfe-Knopf gedrückt, Telegram an: %s", ", ".join(namen) or "niemanden")
        return {"gesendet": namen, "schon": False}

    # ------------------------------------------------------------ 6.8.6: „Mama/Papa fragen“ bei gesperrten Seiten
    FRAGE_GILT_S = 180          # so lange nach dem Sperren gilt ROT als „fragen“
    FRAGE_PAUSE_S = 600         # dieselbe Seite höchstens alle 10 Minuten
    FRAGEN_MAX = 20

    def fragen_bereit(self):
        if not (self.einstellungen.get("fragen") or {}).get("aktiv"):
            return False
        t = telegram_mod.einstellungen(self.einstellungen.get("telegram") or {})
        return bool(t.get("aktiv") and any(c.get("eltern") for c in t.get("chats", [])))

    def seite_gesperrt(self, host):
        """kiosk.py: Die Whitelist hat gerade eine Seite gesperrt (Hauptseite, nicht Bilder/Werbung)."""
        host = str(host or "").lower()[:253]
        if not re.fullmatch(r"[a-z0-9.-]+", host):
            raise ValueError("Ungültiger Host.")
        self._gesperrt = {"host": host, "seit": self.monoton()}
        return {"frage": self.fragen_bereit()}

    def fragen_host(self):
        g = getattr(self, "_gesperrt", None)
        if not g or self.monoton() - g["seit"] > self.FRAGE_GILT_S or not self.fragen_bereit():
            return None
        return g["host"]

    def fragen_liste(self):
        return list(getattr(self, "_fragen", []))

    def frage_stellen(self):
        """ROT (Fernbedienung), Y (Controller) oder Suche (Tastatur) auf der Sperrseite: Telegram an die Eltern."""
        host = self.fragen_host()
        if not host:
            raise ValueError("Gerade ist keine Seite gesperrt.")
        fragen = self._fragen = getattr(self, "_fragen", [])
        jetzt = self.monoton()
        if any(f["host"] == host and jetzt - f["mono"] < self.FRAGE_PAUSE_S for f in fragen):
            self.auftrag("hinweis", text="Mama und Papa sind schon gefragt – warte kurz auf die Antwort.")
            return {"schon": True}
        nr = max([f["nr"] for f in fragen] + [0]) + 1
        fragen.append({"nr": nr, "host": host, "zeit": self.uhr().strftime("%H:%M"), "stand": "offen", "mono": jetzt})
        del fragen[:-self.FRAGEN_MAX]
        name = self.einstellungen.get("name") or "Dein Kind"
        self.telegram.melde_eltern("fragen", "❓ %s möchte die Seite %s öffnen. Antwort: /erlauben %d oder /ablehnen %d"
                                   % (name, host, nr, nr))
        self.auftrag("hinweis", text="Mama und Papa sind gefragt. Du bekommst gleich eine Antwort.")
        log.info("Frage an die Eltern: %s (Nr. %d)", host, nr)
        return {"schon": False, "nr": nr}

    # ------------------------------------------------------------ 8.0.35: „Bitte um Zeit“ (Kind fragt per Telegram nach Bonuszeit)
    ZEITBITTE_PAUSE_S = 1800    # höchstens alle 30 Minuten
    ZEITBITTE_MAX_TAG = 3

    def zeitbitte_bereit(self):
        """Nur wenn die Eltern es eingeschaltet haben (ab Werk aus) und Telegram einen Eltern-Kontakt hat."""
        if not (self.einstellungen.get("fragen") or {}).get("zeit"):
            return False
        t = telegram_mod.einstellungen(self.einstellungen.get("telegram") or {})
        return bool(t.get("aktiv") and any(c.get("eltern") for c in t.get("chats", [])))

    def zeitbitte_stand(self):
        """Für „Mein Konto“: darf das Kind jetzt fragen, und was ist aus der letzten Bitte von heute geworden?"""
        b = getattr(self, "_zeitbitte", None)
        heute = self.uhr().date().isoformat()
        if b and b["tag"] != heute:
            b = self._zeitbitte = None
        stand = {"aktiv": self.zeitbitte_bereit(), "stand": b["stand"] if b else None, "zeit": b["zeit"] if b else None,
                 "minuten": b.get("minuten") if b else None, "warten_min": 0}
        if b:
            if b["anzahl"] >= self.ZEITBITTE_MAX_TAG:
                stand["warten_min"] = -1                       # heute nicht mehr
            else:
                stand["warten_min"] = max(0, int((self.ZEITBITTE_PAUSE_S - (self.monoton() - b["mono"])) // 60) + 1) \
                    if self.monoton() - b["mono"] < self.ZEITBITTE_PAUSE_S else 0
        return stand

    def zeitbitte_stellen(self):
        if not self.zeitbitte_bereit():
            raise ValueError("Um Zeit bitten ist gerade nicht eingeschaltet.")
        stand = self.zeitbitte_stand()
        if stand["stand"] == "offen" and stand["warten_min"]:
            return dict(stand, schon=True)
        if stand["warten_min"] == -1:
            raise ValueError("Heute hast du schon %d-mal gefragt. Morgen wieder!" % self.ZEITBITTE_MAX_TAG)
        if stand["warten_min"]:
            raise ValueError("Du hast gerade erst gefragt. In %d Minuten darfst du wieder fragen." % stand["warten_min"])
        alt = getattr(self, "_zeitbitte", None)
        jetzt = self.uhr()
        with self.lock:
            rest = self.konto.rest_s(jetzt)
        self._zeitbitte = {"tag": jetzt.date().isoformat(), "zeit": jetzt.strftime("%H:%M"), "stand": "offen",
                           "mono": self.monoton(), "anzahl": (alt["anzahl"] if alt else 0) + 1}
        name = self.einstellungen.get("name") or "Dein Kind"
        rest_text = "ohne Limit" if rest is None else "noch %d min" % (rest // 60)
        self.telegram.melde_eltern("fragen", "🙋 %s bittet um mehr Zeit (heute %s). Antwort: /zeit 15, /zeit 30 oder /keinezeit"
                                   % (name, rest_text))
        log.info("Bitte um Zeit an die Eltern (%s, %d. heute).", rest_text, self._zeitbitte["anzahl"])
        return dict(self.zeitbitte_stand(), schon=False)

    def zeitbitte_beantworten(self, minuten):
        """Telegram /zeit … (minuten = Zahl oder 'frei') oder /keinezeit (None). Rückgabe: war eine Bitte offen?"""
        b = getattr(self, "_zeitbitte", None)
        if not b or b["stand"] != "offen" or b["tag"] != self.uhr().date().isoformat():
            return False
        b["stand"], b["minuten"] = ("ja", minuten) if minuten else ("nein", None)
        if not minuten:
            self.familie.nachricht("Mama oder Papa sagen: Heute gibt es keine Extra-Zeit mehr.", quelle="Antwort")
        log.info("Bitte um Zeit: %s", b["stand"])
        return True

    # ------------------------------------------------------------ 8.0.47: Browser für Kinder (nur erlaubte Seiten)
    def kinderwelten_spiel(self, art):
        """8.0.52: Abenteuer/Detektivfälle der Kinderwelten öffnen - zählt wie „Geschichten & Rätsel“."""
        url = self.kinderwelten.spiel_adresse(art)
        app = self.app("spiel-kinderwelten") or {"id": "spiel-kinderwelten", "zeit": "frei"}
        if self.gesperrt:
            raise ValueError(self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt.")
        ok, grund, _ = self._start_app(app, self.uhr(), bool(self.uhr_sicher()))
        if not ok:
            raise ValueError(grund)
        self.auftrag("oeffne", url=url, app="spiel-kinderwelten")
        with self.lock:
            self.aktuell = "spiel-kinderwelten"
            self._kw_extern = True                         # EXIT kurz führt zurück (wie bei Webseiten), kein ESC
            self.letzte_eingabe = self.monoton()
        log.info("Kinderwelten-Spiel: %s", art)
        return {"ok": True}

    # ------------------------------------------------------------ 8.0.65: Franzis Tagesaufgaben, Schatztruhe, Lern-Sticker
    ERINNERN_TEXT = {"ranzen": "Packen wir jetzt den Ranzen? Bis 18 Uhr gibt's einen Extra-Stern! 🎒",
                     "lernen": "Hast du Lust auf eine Lernrunde? Das füllt unsere Schatztruhe! 🧰",
                     "lernen2": "Noch zwei Lernrunden – dann ist die heutige Aufgabe geschafft! 🎓"}

    def motivation_einst(self):
        return motivation_mod.einstellungen(self.einstellungen.get("motivation"))

    def _motivation_kontext(self, jetzt):
        ctx = self.lernstand.kennzahlen(jetzt)
        m = self.meintag()
        h = self.meintag_heute(jetzt) if m["aktiv"] else {}
        routinen = h.get("routinen") or []
        ctx["liste"] = any(r.get("geschafft") and r.get("puenktlich") for r in routinen) if routinen else None   # 8.0.69: nur pünktlich
        r = h.get("ranzen")
        ctx["ranzen"] = (r["erledigt"] >= len(r["sachen"])) if r and r.get("sachen") else None
        ctx["franzi"] = (self.motivation.z.get("franzi_tag") == jetzt.date().isoformat()) if self.franzi()["aktiv"] else None
        ctx["lesen"] = ctx["lesen"]
        return ctx

    def motivation_takt(self, jetzt):
        einst = self.motivation_einst()
        if not einst["aktiv"]:
            return []
        ereignisse = self.motivation.takt(einst, self._motivation_kontext(jetzt), jetzt)
        for art, wert, n in ereignisse:
            if art == "erledigt":
                with self.lock:
                    mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
                    meintag_mod.sterne_geben(mz, jetzt, n, "⭐ Tagesaufgabe: %s" % motivation_mod.AUFGABEN[wert][0])
                    self._meintag_speichern()
                text = "⭐ Aufgabe geschafft: %s!" % motivation_mod.AUFGABEN[wert][0] + (" Und weil du so früh warst: ein Extra-Stern!" if n > 1 else "")
                self.familie.nachricht(text, quelle="Franzi")
            elif art == "alle":
                self.familie.nachricht("🔥 Alle Aufgaben von heute geschafft! %d %s am Stück – ich bin so stolz auf dich!" % (wert, "Tag" if wert == 1 else "Tage"),
                                       quelle="Franzi", bleibt=True, symbol="📺")
                self.franzi_erlebnis("aufgabe")
                if motivation_mod.serie_belohnt(einst, wert):                  # 8.0.84: Serien-Belohnung
                    self._serie_belohnen(einst, wert, jetzt)
            elif art == "erinnern":
                self.familie.nachricht(self.ERINNERN_TEXT.get(wert, "Denkst du an deine Aufgaben?"), quelle="Franzi", bleibt=True, symbol="📺")
            elif art == "truhe_bereit":
                inhalt = motivation_mod.truhen_inhalt(einst, self.franzi()["aktiv"])
                self.familie.nachricht("🧰 Die Schatztruhe der Woche ist voll! Am Sonntag geht sie auf%s." % (
                    " – darin: " + ", ".join(inhalt) if inhalt else ""), quelle="Franzi", bleibt=True, symbol="📺")
            elif art == "truhe_offen":
                self._truhe_oeffnen(einst, jetzt)
            elif art == "sticker":
                self.familie.sticker(wert)
        return ereignisse

    def _truhe_oeffnen(self, einst, jetzt):
        """8.0.84: Die Schatztruhe geht auf - Bonuszeit, Sterne, Überraschung für Franzi und die eigene Belohnung der Eltern."""
        bekommen = []
        if einst["belohnung_min"]:
            self.bonus_minuten(einst["belohnung_min"], "🧰 Die Schatztruhe ist offen: %d Minuten Bonuszeit!" % einst["belohnung_min"],
                               quelle="🧰 Schatztruhe")
            bekommen.append("%d Minuten Bonuszeit" % einst["belohnung_min"])
        if einst["belohnung_sterne"]:
            with self.lock:
                mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
                meintag_mod.sterne_geben(mz, jetzt, einst["belohnung_sterne"], "🧰 Schatztruhe der Woche")
                self._meintag_speichern()
            bekommen.append("%d %s" % (einst["belohnung_sterne"], "Stern" if einst["belohnung_sterne"] == 1 else "Sterne"))
        if einst["belohnung_geschenk"] and self.franzi()["aktiv"]:
            with self.lock:
                item = franzi_mod.truhen_geschenk(self.franzi(), self.franzi_zustand, jetzt)
                if item:
                    self.franzi_zustand, name = franzi_mod.schenken(self.franzi_zustand, jetzt, item, von="der Schatztruhe")
                    daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
            if item:
                bekommen.append("für Franzi: %s" % name)
        if einst["belohnung_text"]:
            bekommen.append(einst["belohnung_text"])
        self.familie.nachricht("🧰 Die Schatztruhe der Woche ist offen! Du hast so fleißig gelernt. 💛" +
                               (" Darin: " + ", ".join(bekommen) + "." if bekommen else ""), quelle="Franzi", bleibt=True, symbol="📺")
        self.telegram.melde_eltern("meintag", "🧰 Schatztruhe der Woche geöffnet" + (": " + ", ".join(bekommen) if bekommen else "") + "." +
                                   (" Eigene Belohnung bitte einlösen: „%s“." % einst["belohnung_text"] if einst["belohnung_text"] else ""))
        log.info("Schatztruhe geöffnet: %s", ", ".join(bekommen) or "leer")

    def _serie_belohnen(self, einst, serie, jetzt):
        """8.0.84: alle N Tage am Stück eine kleine Belohnung (Sterne und/oder Bonuszeit)."""
        teile = []
        if einst["serie_sterne"]:
            with self.lock:
                mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
                meintag_mod.sterne_geben(mz, jetzt, einst["serie_sterne"], "🔥 %d Tage am Stück" % serie)
                self._meintag_speichern()
            teile.append("%d %s" % (einst["serie_sterne"], "Stern" if einst["serie_sterne"] == 1 else "Sterne"))
        if einst["serie_min"]:
            self.bonus_minuten(einst["serie_min"], "🔥 %d Tage am Stück: %d Minuten Bonuszeit!" % (serie, einst["serie_min"]), quelle="🔥 Serie")
            teile.append("%d Minuten Bonuszeit" % einst["serie_min"])
        self.familie.nachricht("🔥 %d Tage am Stück! Dafür gibt es %s. 🎉" % (serie, " und ".join(teile)), quelle="Franzi", bleibt=True, symbol="📺")
        self.telegram.melde_eltern("meintag", "🔥 Serie: %d Tage am Stück alle Aufgaben geschafft – %s." % (serie, " und ".join(teile)))

    def motivation_fuer_tv(self):
        jetzt = self.uhr()
        einst = self.motivation_einst()
        if einst["aktiv"] and self.motivation.z.get("tag") != jetzt.date().isoformat():
            self.motivation_takt(jetzt)                                   # Aufgaben des Tages gleich festlegen
        aus = self.motivation.fuer_tv(dict(einst, _franzi=self.franzi()["aktiv"]), jetzt)
        alle = {s[0]: s for s in motivation_mod.STICKER}
        habe = self.familie.zustand.get("sticker") or {}
        aus["sticker"] = [{"id": k, "name": s[1], "symbol": s[2], "bedingung": s[3], "hat": k in habe} for k, s in alle.items()]
        return aus

    def browser_bereit(self):
        return bool((self.einstellungen.get("browser") or {}).get("aktiv"))         # ab Werk aus

    def _browser_domains(self):
        return whitelist.sammle(self.katalog, (self.einstellungen.get("whitelist") or {}).get("zusatz", []), system=False)

    @staticmethod
    def _domain_passt(host, domains):
        return any(host == d or (d.startswith("*.") and (host == d[2:] or host.endswith(d[1:]))) for d in domains)

    def browser_seiten(self):
        """Kacheln im Browser: die Seiten, die die Eltern selbst auf die Liste gesetzt haben."""
        seiten = []
        for d in (self.einstellungen.get("whitelist") or {}).get("zusatz", []):
            host = str(d).lower().lstrip("*.")
            if host and host not in [s["host"] for s in seiten]:
                seiten.append({"host": host, "name": host[4:] if host.startswith("www.") else host})
        return {"aktiv": self.browser_bereit(), "seiten": seiten, "fragen": self.fragen_bereit()}

    def browser_oeffnen(self, adresse):
        if not self.browser_bereit():
            raise ValueError("Das Internet ist gerade ausgeschaltet.")
        adresse = str(adresse or "").strip()[:300]
        if not re.match(r"https?://", adresse, re.I):
            adresse = "https://" + adresse
        teile = urlsplit(adresse)
        host = (teile.hostname or "").lower()
        if not host or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host):
            raise ValueError("Das ist keine Internet-Adresse.")
        if not self._domain_passt(host, self._browser_domains()):
            self.seite_gesperrt(host)                                # damit „Mama/Papa fragen“ genau diese Seite meint
            log.info("Browser: %s ist nicht erlaubt.", host)
            return {"erlaubt": False, "host": host, "fragen": self.fragen_bereit()}
        if self.gesperrt:
            raise ValueError(self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt.")
        app = {"id": "internet", "name": "Internet", "typ": "web", "zeit": "internet"}
        ok, grund, _ = self._start_app(app, self.uhr(), bool(self.uhr_sicher()))
        if not ok:
            raise ValueError(grund)
        url = "https://%s%s" % (host, teile.path or "/") + ("?" + teile.query if teile.query else "")
        self.auftrag("oeffne", url=url, app="internet")
        with self.lock:
            self.aktuell = "internet"
            self.letzte_eingabe = self.monoton()
        log.info("Browser: %s", host)
        return {"erlaubt": True, "host": host}

    def browser_fragen(self, host):
        self.seite_gesperrt(host)
        return self.frage_stellen()

    def frage_beantworten(self, nr, ja, von=None):
        f = next((f for f in getattr(self, "_fragen", []) if f["nr"] == nr and f["stand"] == "offen"), None)
        if f is None:
            raise ValueError("Zu dieser Nummer ist keine Frage offen.")
        f["stand"] = "ja" if ja else "nein"
        if ja:
            self.domains_erlauben([f["host"]])
            self.familie.nachricht("Mama oder Papa sagen ja: %s geht jetzt. Öffne die Seite einfach nochmal." % f["host"],
                                   quelle="Antwort")
        else:
            self.familie.nachricht("Mama oder Papa sagen: %s lieber nicht." % f["host"], quelle="Antwort")
        # 8.0.61: Bestätigung an die (anderen) Eltern - wer per Telegram geantwortet hat, bekommt dort schon die Antwort
        wer = (von or {}).get("name") or "Eltern-Seite"
        self.telegram.melde_eltern("fragen", ("✅ %s ist jetzt erlaubt (%s) – das Kind hat am Fernseher Bescheid bekommen." if ja
                                              else "🚫 %s bleibt gesperrt (%s) – das Kind hat am Fernseher Bescheid bekommen.") % (f["host"], wer),
                                   ausser=(von or {}).get("id"))
        log.info("Frage %d (%s): %s", nr, f["host"], f["stand"])
        return {k: v for k, v in f.items() if k != "mono"}

    # ------------------------------------------------------------ 6.9: Franzi als Haustier + Sterne-Shop
    def franzi(self):
        return franzi_mod.einstellungen(self.einstellungen.get("franzi"))

    def franzi_jetzt(self):
        """8.0.59: Für die Franzi-Testumgebung der Eltern: Stimmung, Farbe, Kleidung, Raum und Größe wie gerade am Fernseher."""
        jetzt = self.uhr()
        with self.lock:
            z = franzi_mod.altern(franzi_mod._vollstaendig(self.franzi_zustand, jetzt), jetzt)
            an = list(z.get("angezogen") or [])
            farbe = next((x.split("-", 1)[1] for x in an if x in ("kleid-blau", "kleid-gruen", "kleid-lila", "kleid-gold")), "grau")
            return {"stimmung": franzi_mod.stimmung(z, jetzt), "farbe": farbe, "kleidung": [x for x in an if x.startswith("kleid-")],
                    "raum": z.get("raum"), "groesse": "1" if "franzi-wachsen-1" in an else "2" if "franzi-wachsen-2" in an else ""}

    def franzi_sichtbar(self):
        """8.0.39: Darf Franzi am Fernseher zu sehen sein? Nur wenn sie an ist, ihre Kachel nicht ausgeblendet ist und sie
        nicht auf Abenteuerreise ist. Sonst verschwindet sie überall (Startseite, Schoner, Mein Tag, Musik, Filme …)."""
        if not self.franzi()["aktiv"]:
            return False
        kachel = next((e for e in self.spielzimmer() if e["id"] == "spiel-franzi"), {})
        if not kachel.get("aktiv", True):
            return False
        with self.lock:
            return not (isinstance(self.franzi_zustand, dict) and self.franzi_zustand.get("abenteuer"))

    def _franzi_sterne(self, jetzt):
        return int(meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())["sterne"])

    FRANZI_WARM_C = 70                       # 6.9.6: ab hier fächelt sich Franzi Luft zu (nur ein Satz, keine Wirkung)

    def _pi_temperatur(self):
        try:
            with open("/sys/class/thermal/thermal_zone0/temp", encoding="ascii") as f:
                return int(f.read().strip()) / 1000
        except (OSError, ValueError):
            return None

    def _franzi_level(self, jetzt):
        """6.9.37: Level-Belohnungen (bis Level 4 Gegenstände, dann Räume) - gesagt beim nächsten Besuch."""
        if not self.franzi()["aktiv"]:
            return
        mz = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
        stufe = meintag_mod.level(mz["verdient"])
        self.franzi_zustand, neu = franzi_mod.level_belohnen(self.franzi_zustand, jetzt, stufe, mz["sammeltage"])
        if neu:
            log.info("Franzi: Level %d - neu: %s.", stufe, ", ".join(neu))

    def _franzi_fertig(self, jetzt, satz=None):
        self._franzi_level(jetzt)
        reaktion = self.franzi_zustand.pop("reaktion", None) if isinstance(self.franzi_zustand, dict) else None   # 6.9.45
        daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
        try:
            wetter = franzi_mod.wetter_art((self.wetter.fuer_tv() or {}).get("daten"))
        except Exception:                                   # noqa: BLE001 - Wetter ist nur Schmuck
            wetter = None
        temp = self._pi_temperatur()
        mz = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
        aus = franzi_mod.fuer_tv(dict(self.franzi(), _kind=str(self.einstellungen.get("name") or "")), self.franzi_zustand, jetzt, self._franzi_sterne(jetzt), satz,
                                 wetter=wetter, warm=bool(temp and temp >= self.FRANZI_WARM_C),
                                 sammeltage=mz["sammeltage"], reaktion=reaktion, musik=self.archiv_bereit("musik"))
        aus["liederbox"] = (franzi_mod.liederbox_info(self.franzi_zustand)                     # 8.0.119
                            if "spielzeug-liederbox" in self.franzi_zustand.get("besitz", []) and self.klaenge_ordner("timer") else None)
        aus["lieder_da"] = bool(self.klaenge_ordner("timer"))
        try:                                                # 6.9.59: Stern gerade eben (8.0.4: 2 Minuten) = Franzi ist verliebt
            aus["lob"] = jetzt - datetime.fromisoformat(mz.get("letzter_stern") or "") < timedelta(minutes=2)   # 8.0.4: nur kurz
        except (TypeError, ValueError):
            aus["lob"] = False
        aus["spruch"] = self._franzi_spruch(jetzt, aus, wetter)
        return aus

    def _franzi_spruch(self, jetzt, stand, wetter):
        """6.9.61: ein passender Satz für die Startseite (Lage aus Mein Tag, Wetter, Kalender)."""
        try:
            m, ferien = self.meintag(), self._ferien_heute(jetzt)
            lage = {"wetter": wetter, "lob": stand.get("lob"), "wochenende": jetzt.weekday() >= 5}
            if m["aktiv"]:
                h = meintag_mod.heute(m, jetzt, ferien, self.meintag_zustand)
                lage["routine"] = meintag_mod.laufende_liste(m, jetzt, ferien, self.meintag_zustand)
                lage["geschafft"] = next((r["name"] for r in reversed(h["routinen"]) if r["geschafft"]), None)
                lage["nicht_geschafft"] = next((r["name"] for r in reversed(h["routinen"]) if r["vorbei"] and not r["geschafft"]), None)
                lage["aufgaben"] = [a["text"] for a in h["aufgaben"] if a.get("stand") not in ("ja", "wartet")]
            morgen = (jetzt + timedelta(days=1)).date()
            try:
                frei_morgen = zeitkonto.in_ferien(morgen, self._regeln())
            except (KeyError, TypeError, ValueError):
                frei_morgen = False
            lage["schule_morgen"] = jetzt.hour >= 15 and morgen.weekday() < 5 and not frei_morgen
            namen = {k[0]: k[2] for k in franzi_mod.KATALOG}
            kleid = next((namen[x] for x in stand.get("angezogen") or [] if x in namen and x.startswith("kleid-")), None)
            lage["kleid"] = kleid
            return sprueche_mod.waehle(self.franzi().get("sprueche"), jetzt, lage)
        except Exception:                                   # noqa: BLE001 - ein Satz darf nie die Seite stören
            log.exception("Franzi-Spruch")
            return None

    def _franzi_an(self):
        if not self.franzi()["aktiv"]:
            raise ValueError("Franzi schläft gerade – Mama oder Papa können sie im Elternbereich wecken.")

    def franzi_stand(self, besuch=False):
        """Zustand für den Fernseher; besuch=True beim Öffnen (Abenteuer, Gedächtnis-Sätze)."""
        jetzt = self.uhr()
        with self.lock:
            if besuch:
                self._franzi_level(jetzt)
                self.franzi_zustand, satz = franzi_mod.besuch(self.franzi(), self.franzi_zustand, jetzt)
            else:
                self.franzi_zustand, satz = franzi_mod.altern(franzi_mod._vollstaendig(self.franzi_zustand, jetzt), jetzt), None
            return self._franzi_fertig(jetzt, satz)

    def franzi_tun(self, aktion, **werte):
        """pflegen / gespielt / anziehen / raum / stellen."""
        self._franzi_an()
        jetzt = self.uhr()
        if aktion in ("fuettern", "gefuettert", "waschen", "gewaschen", "geputzt"):   # 8.0.65: Tagesaufgabe „Franzi versorgen“
            self.motivation.z["franzi_tag"] = jetzt.date().isoformat()
        with self.lock:
            z = self.franzi_zustand
            if aktion == "gespielt":
                z = franzi_mod.gespielt(z, jetzt, werte.get("spiel"), werte.get("punkte") or 0)
            elif aktion == "anziehen":
                z = franzi_mod.anziehen(z, jetzt, werte.get("item"), werte.get("an", True) is not False)
            elif aktion == "raum":
                z = franzi_mod.raum_wechseln(z, jetzt, str(werte.get("raum") or ""))
            elif aktion == "gefuettert":                      # 8.0.7: Füttern-Minispiel
                z = franzi_mod.gefuettert(self.franzi(), z, jetzt, werte.get("gesund", 0), werte.get("ungesund", 0), werte.get("falsch", 0),
                                         werte.get("lieblings", 0), werte.get("igitt", 0))
            elif aktion == "geputzt":                         # 8.0.53: Zähneputzen-Minispiel
                z = franzi_mod.zaehne_geputzt(z, jetzt, werte.get("anteil", 0))
            elif aktion == "gewaschen":                       # 8.0.15: Waschen-Minispiel
                z = franzi_mod.gewaschen(self.franzi(), z, jetzt, werte.get("anteil", 0))
            elif aktion == "setzen":                          # 6.9.54: frei platzieren
                z = franzi_mod.setzen(z, jetzt, str(werte.get("item") or ""), werte.get("x"), werte.get("y"))
            elif aktion == "aufraeumen":                      # 8.0.94: ganzes Zimmer zurück in den Schrank
                z = franzi_mod.zimmer_aufraeumen(z, jetzt)
            elif aktion == "wegraeumen":
                z = franzi_mod.wegraeumen(z, jetzt, str(werte.get("item") or ""))
            elif aktion == "advent":                          # 8.0.111: Adventskalender-Türchen
                z = franzi_mod.advent_oeffnen(z, jetzt)
            elif aktion == "lied":                            # 8.0.119: Liederbox
                z = franzi_mod.lied_gehoert(z, jetzt)
            elif aktion == "trick":                           # 8.0.111: Trick-Training
                z = franzi_mod.trick_geuebt(z, jetzt, werte.get("ja") is not False)
            elif aktion == "pst":                             # 8.0.122: Pst – leise zudecken
                z = franzi_mod.pst_geschafft(z, jetzt, werte.get("ja") is not False)
            elif aktion == "doktor":                          # 8.0.110: Doktor spielen macht gesund
                z = franzi_mod.doktor(z, jetzt, werte.get("ja") is not False)
            elif aktion == "geschichte":                      # 8.0.37: Antwort auf die Geschichte des Tages
                z = franzi_mod.geschichte_antworten(z, jetzt, werte.get("ja") is True)
            else:
                z = franzi_mod.pflegen(self.franzi(), z, jetzt, aktion)
            self.franzi_zustand = z
            return self._franzi_fertig(jetzt)

    # 8.0.123: Lärm, während Franzi schläft - der Fernseher misst nur, wenn es an ist und sie gerade schläft
    def franzi_laerm_an(self, jetzt=None):
        f = self.franzi()
        if not f["aktiv"] or not f["laerm"] or not self.franzi_zustand:
            return False
        jetzt = jetzt or self.uhr()
        with self.lock:
            return bool(franzi_mod.schlaeft(franzi_mod.altern(franzi_mod._vollstaendig(self.franzi_zustand, jetzt), jetzt), jetzt))

    def franzi_laerm_melden(self, pegel, anteil):
        jetzt = self.uhr()
        if not self.franzi_laerm_an(jetzt):
            return {"an": False}
        stufe = self.franzi()["laerm_stufe"]
        with self.lock:
            daten_ = daten.lies_json(self._pfad("franzi-laerm.json"), {}) or {}
            daten_, neu = laerm_mod.minute_melden(daten_, jetzt, pegel, anteil, stufe)
            daten.schreibe_json(self._pfad("franzi-laerm.json"), daten_)
            if neu:
                anzahl = len(daten_["naechte"][laerm_mod.nacht_von(jetzt)]["stoerungen"])
                z = franzi_mod.altern(franzi_mod._vollstaendig(self.franzi_zustand, jetzt), jetzt)
                z["werte"]["ruhe"] = max(0.0, z["werte"].get("ruhe", 50) - 10)
                franzi_mod.notiere(z, jetzt, "laerm", "Heute Nacht war es lange laut – ich konnte nicht gut schlafen. 😣")
                if anzahl >= laerm_mod.KRANK_AB:
                    franzi_mod.krank_werden(z, jetzt, "schnupfen")
                self.franzi_zustand = z
                daten.schreibe_json(self._pfad("franzi.json"), z)
                log.info("Franzi: Lärm-Störung %d in dieser Nacht.", anzahl)
        return {"an": True, "stoerung": neu}

    def franzi_laerm_liste(self):
        return laerm_mod.uebersicht(daten.lies_json(self._pfad("franzi-laerm.json"), {}) or {}, self.franzi()["laerm_stufe"])

    def _franzi_tv(self, jetzt, app_id, sekunden, aktiv):
        """6.9.59: Fernsehzeit des Kindes kostet Franzi Energie/Hunger - alle 5 Minuten gesammelt fortgeschrieben."""
        if not app_id or not aktiv or not self.franzi()["aktiv"] or not self.franzi_zustand:
            return
        self._franzi_tv_s = getattr(self, "_franzi_tv_s", 0) + sekunden
        if self._franzi_tv_s < 300:
            return
        minuten, self._franzi_tv_s = self._franzi_tv_s / 60, 0
        app = self.app(app_id) or {}
        art = "lernen" if app.get("lernen") else "gaming" if zeitkonto.ist_gaming(app) else "tv"     # 8.0.27
        with self.lock:
            self.franzi_zustand = franzi_mod.fernsehzeit(self.franzi_zustand, jetzt, minuten, art)
            daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)

    def franzi_erlebnis(self, art, menge=1):
        """8.0.27: Alltag des Kindes wirkt auf Franzi (nur wenn sie an ist) - Mein Tag, Lesen, Nachrichten, Wecker …"""
        if not self.franzi()["aktiv"] or not self.franzi_zustand:
            return
        try:
            with self.lock:
                self.franzi_zustand = franzi_mod.erlebnis(self.franzi_zustand, self.uhr(), art, menge)
                daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
        except Exception:   # noqa: BLE001 - Franzi darf nie die eigentliche Funktion stören
            log.exception("Franzi-Erlebnis %s", art)

    def _sterne_ausgeben(self, jetzt, anzahl, grund=""):
        mz = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
        meintag_mod.sterne_ausgeben(mz, jetzt, anzahl, grund)
        self.meintag_zustand = mz
        self._meintag_speichern()

    def franzi_kaufen(self, item):
        self._franzi_an()
        jetzt = self.uhr()
        with self.lock:
            self.franzi_zustand, p = franzi_mod.kaufen(self.franzi(), self.franzi_zustand, self._franzi_sterne(jetzt), jetzt, item)
            name = next(k[2] for k in franzi_mod.KATALOG if k[0] == item)
            self._sterne_ausgeben(jetzt, p, "🛍️ Sterne-Shop: %s" % name)
            stand = self._franzi_fertig(jetzt, "Juhu, %s! Danke!" % name)
        self.telegram.melde_eltern("meintag", "🛍️ Im Sterne-Shop gekauft: %s (%d ⭐)." % (name, p))
        log.info("Sterne-Shop: %s für %d Sterne.", item, p)
        return stand

    def franzi_schenken(self, item):
        """6.9.11: die Eltern schenken Franzi etwas (ohne Sterne)."""
        jetzt = self.uhr()
        with self.lock:
            self.franzi_zustand, name = franzi_mod.schenken(self.franzi_zustand, jetzt, str(item or ""))
            daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
        log.info("Franzi: Geschenk %s.", item)
        return {"name": name, "besitz": list(self.franzi_zustand["besitz"])}

    def franzi_angebot(self, nr):
        self._franzi_an()
        jetzt = self.uhr()
        with self.lock:
            einst = self.franzi()
            a = next((x for x in einst["angebote"] if x.get("nr") == nr), None)
            if a and a["art"] in ("minuten", "wochenende") and zeitkonto.aktive_sperrzeiten(jetzt, self.konto.regeln) \
                    and not self.konto.sonder_aktiv(jetzt):
                raise ValueError("Das kannst du einlösen, wenn gerade keine Pause ist.")
            self.franzi_zustand, a, p = franzi_mod.angebot_einloesen(einst, self.franzi_zustand, self._franzi_sterne(jetzt), jetzt, nr)
            self._sterne_ausgeben(jetzt, p, "🛍️ Angebot: %s" % a["name"])
            if a["art"] in ("minuten", "wochenende"):
                self.konto.bonus_frei(jetzt, a["minuten"], "🛍️ Shop: " + a["name"])
                text = "⭐ %s: %d Minuten mehr Spielzeit!" % (a["name"], a["minuten"])
            elif a["art"] == "sperrzeit":
                self.konto.sonder_frei(jetzt, a["minuten"])
                text = "⭐ %s: %d Minuten geht alles!" % (a["name"], a["minuten"])
            else:
                text = "⭐ Eingelöst: %s – Mama oder Papa wissen Bescheid." % a["name"]
            self.speichere_konto()
            stand = self._franzi_fertig(jetzt, "Super, viel Spaß!")
        self.telegram.melde_eltern("meintag", "🛍️ Angebot eingelöst: %s (%d ⭐)." % (a["name"], p))
        self.melde(text)
        return stand

    # ------------------------------------------------------------ Mein Tag (6.2)
    def meintag(self):
        return meintag_mod.einstellungen(self.einstellungen.get("meintag"))

    def meintag_bereit(self):
        m = self.meintag()
        return bool(m["aktiv"] and (m["routinen"] or m["aufgaben"] or m["ranzen"]["aktiv"] or m["lesen"]["aktiv"]))

    def _schulfaecher(self):
        stand = (self.schule.fuer_tv() or {}).get("stand") if self.schule.bereit() else None
        if not stand:
            return []
        alle = [x.get("fach") for x in (stand.get("stunden") or []) + ((stand.get("morgen") or {}).get("stunden") or [])]
        return sorted({f for f in alle if f})

    def _schulmorgen(self):
        """6.3: nächster Schultag aus der Klassenkiste (nur lesen) - oder None."""
        stand = (self.schule.fuer_tv() or {}).get("stand") if self.schule.bereit() else None
        return (stand or {}).get("morgen")

    def _ferien_heute(self, jetzt):
        try:
            return zeitkonto.in_ferien(jetzt.date(), self._regeln())
        except (KeyError, TypeError, ValueError):
            return False

    # ------------------------------------------------------------ 8.0.70: Sterne-Liste der Eltern (zurücknehmen, wenn erschummelt)
    def sterne_liste(self):
        mz = meintag_mod.zustand_fuer(self.meintag_zustand, self.uhr().date())
        return {"eintraege": list(reversed(mz.get("protokoll") or [])), "sterne": int(mz["sterne"]), "verdient": int(mz["verdient"]),
                "level": meintag_mod.level(mz["verdient"])}

    def sterne_zuruecknehmen(self, nr):
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("Diesen Eintrag gibt es nicht.")
        jetzt = self.uhr()
        with self.lock:
            mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
            e = meintag_mod.sterne_zuruecknehmen(mz, jetzt, nr)
            self._meintag_speichern()
        log.info("Sterne zurückgenommen: %d (%s).", e["anzahl"], e["grund"])
        self.familie.nachricht("Mama oder Papa haben %d %s zurückgenommen: %s" % (e["anzahl"], "Stern" if e["anzahl"] == 1 else "Sterne",
                                                                                 e["grund"] or "ohne Grund"), symbol="⭐")
        return self.sterne_liste()

    def meintag_heute(self, jetzt=None):
        jetzt = jetzt or self.uhr()
        with self.lock:
            h = meintag_mod.heute(self.meintag(), jetzt, self._ferien_heute(jetzt), self.meintag_zustand, self._schulmorgen())
        if self.franzi()["aktiv"]:
            h["franzi"] = franzi_mod.aussehen(self.franzi_zustand)     # 8.0.94: ein Aussehen für alle Franzis (Gold überall)
        if h.get("aktiv") and self.franzi()["aktiv"]:
            # 6.9.37: Ist Franzi als Haustier an, gibt es nur EINEN Kleiderschrank (bei Franzi). Mein Tag zeigt dann, was die
            # Level bringen (bis Level 4 Gegenstände, danach Räume) - zum Ansehen, angezogen wird bei Franzi.
            namen = {k[0]: (k[2], k[3]) for k in franzi_mod.KATALOG}
            h["sachen"] = [{"level": lv, "art": "belohnung", "id": item, "name": namen[item][0], "symbol": namen[item][1],
                            "tage": franzi_mod.MIN_TAGE.get(item, 0),
                            "frei": h["level"] >= lv and h["sammeltage"] >= franzi_mod.MIN_TAGE.get(item, 0), "an": False, "belohnung": True}
                           for lv, item in franzi_mod.LEVEL_BELOHNUNG]
        return h

    # 6.9.64: Franzi versteckt sich in Spielen (Labyrinth) - wer sie findet, bekommt höchstens einmal am Tag einen Stern
    def franzi_versteck_moeglich(self):
        jetzt = self.uhr()
        with self.lock:
            mz = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
            return {"aktiv": bool(self.franzi()["aktiv"]), "stern": mz.get("versteck_tag") != jetzt.date().isoformat()}

    # 8.0.56: Labyrinth-Abenteuer - Truhen geben einen Stern (höchstens 3 am Tag), Franzis Tipp kostet einen Stern
    TRUHEN_TAG = 3

    def labyrinth_truhe(self):
        jetzt = self.uhr()
        with self.lock:
            mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
            heute = jetzt.date().isoformat()
            if mz.get("truhen_tag") != heute:
                mz["truhen_tag"], mz["truhen"] = heute, 0
            if mz["truhen"] >= self.TRUHEN_TAG:
                return {"stern": False, "noch": 0}
            mz["truhen"] += 1
            meintag_mod.sterne_geben(mz, jetzt, 1, "🏰 Labyrinth: Truhe geöffnet")
            self._meintag_speichern()
            return {"stern": True, "noch": self.TRUHEN_TAG - mz["truhen"]}

    def labyrinth_tipp(self):
        """Franzi gibt einen Tipp (nur wenn sie an ist) - kostet einen Stern. Den Tipp selbst rechnet das Spiel aus."""
        jetzt = self.uhr()
        with self.lock:
            if not self.franzi()["aktiv"]:
                raise ValueError("Franzi ist gerade nicht dabei.")
            if self._franzi_sterne(jetzt) < 1:
                raise ValueError("Für einen Tipp brauchst du einen Stern.")
            self._sterne_ausgeben(jetzt, 1, "💡 Labyrinth: Tipp von Franzi")
            return {"ok": True, "sterne": self._franzi_sterne(jetzt)}

    def franzi_versteck_gefunden(self):
        jetzt = self.uhr()
        with self.lock:
            if not self.franzi()["aktiv"]:
                return {"stern": False}
            mz = self.meintag_zustand = meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date())
            if mz.get("versteck_tag") == jetzt.date().isoformat():
                return {"stern": False}
            mz["versteck_tag"] = jetzt.date().isoformat()
            meintag_mod.sterne_geben(mz, jetzt, 1, "🐾 Labyrinth: Franzi im Versteck gefunden")
            self._meintag_speichern()
            if isinstance(self.franzi_zustand, dict) and self.franzi_zustand:
                franzi_mod.notiere(self.franzi_zustand, jetzt, "spiel", "Im Labyrinth hast du mich gefunden – ein Bonusstern!")
                daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
        log.info("Franzi im Versteck gefunden: Bonusstern.")
        return {"stern": True}

    def _meintag_speichern(self):
        daten.schreibe_json(self._pfad("meintag.json"), self.meintag_zustand)

    def ranzen_abhaken(self, nr, an=True):
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, fertig = meintag_mod.ranzen_abhaken(self.meintag(), jetzt, self.meintag_zustand,
                                                                     self._schulmorgen(), nr, bool(an))
            self._meintag_speichern()
        if fertig:
            log.info("Mein Tag: Ranzen gepackt.")
        return self.meintag_heute(jetzt)

    def aufgabe_melden(self, nr):
        """Das Kind sagt „erledigt“ - die Eltern bekommen eine Frage (Telegram /ja nr · /nein nr oder Eltern-Seite)."""
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, a = meintag_mod.aufgabe_melden(self.meintag(), jetzt, self.meintag_zustand, nr)
            self._meintag_speichern()
        log.info("Mein Tag: Aufgabe „%s“ gemeldet.", a["text"])
        self.telegram.melde_eltern("meintag", "%s Aufgabe erledigt: %s – stimmt das? Antwort: /ja %d oder /nein %d"
                                   % (a.get("symbol") or "📋", a["text"], nr, nr))
        return self.meintag_heute(jetzt)

    def franzi_anziehen(self, art, kennung):
        """6.4: Franzi-Sachen (nur freigespielte)."""
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand = meintag_mod.franzi_setzen(meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date()),
                                                             str(art), str(kennung or ""))
            self._meintag_speichern()
        return self.meintag_heute(jetzt)

    def lesen_melden(self, sekunden):
        """6.5: Vorlese-Zeit (nur gemessen am Pegel des Mikros, nichts aufgenommen)."""
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, stempel = meintag_mod.lesen_melden(self.meintag(), jetzt, self.meintag_zustand, sekunden)
            self._meintag_speichern()
        if stempel:
            log.info("Mein Tag: Lese-Stempel.")
            self.franzi_erlebnis("lesen")                                  # 8.0.27
            self.telegram.melde_eltern("meintag", "📖 Heute %d Minuten vorgelesen – Stempel im Lesepass!" % self.meintag()["lesen"]["ziel_min"])
        return dict(self.meintag_heute(jetzt), neuer_stempel=stempel)

    def sterne_tauschen(self, art="spiel"):
        """6.4: ein Stern gegen Spielzeit - nur wenn die Eltern es eingeschaltet haben (ab Werk aus).
        8.0.120: art "bildschirm" = gegen Bildschirmzeit (Filme, Musik …)."""
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, minuten = meintag_mod.tauschen(self.meintag(), jetzt, self.meintag_zustand, art)
            self._meintag_speichern()
        if art == "bildschirm":
            with self.lock:
                self.konto.bonus_bildschirm(jetzt, minuten, "⭐ Sterne getauscht (Bildschirmzeit)")
                self.speichere_konto()
            self.melde("⭐ Getauscht: %d Minuten mehr Bildschirmzeit!" % minuten)
        else:
            self.bonus_minuten(minuten, "⭐ Getauscht: %d Minuten mehr Zeit!" % minuten, "⭐ Sterne getauscht")
        log.info("Mein Tag: 1 Stern gegen %d Minuten getauscht.", minuten)
        return self.meintag_heute(jetzt)

    def aufgabe_bestaetigen(self, nr, ja):
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, a = meintag_mod.aufgabe_bestaetigen(self.meintag(), jetzt, self.meintag_zustand, nr, bool(ja))
            self._meintag_speichern()
        sterne = int(a.get("sterne", 1))
        text = ("Super! %s – du bekommst %d %s." % (a["text"], sterne, "Stern" if sterne == 1 else "Sterne")) if ja else \
            ("%s – fast geschafft! Schau nochmal nach, dann klappt's." % a["text"])
        self.familie.nachricht(text, quelle="Mein Tag")
        if ja:
            self.franzi_erlebnis("aufgabe")                                # 8.0.27
        return self.meintag_heute(jetzt)

    def meintag_abhaken(self, nr, schritt, an=True):
        """Das Kind hakt einen Schritt ab (oder wieder weg). Ist die Liste damit geschafft: Meldung an die Eltern."""
        jetzt = self.uhr()
        with self.lock:
            self.meintag_zustand, geschafft = meintag_mod.abhaken(self.meintag(), jetzt, self._ferien_heute(jetzt),
                                                                  self.meintag_zustand, nr, schritt, bool(an))
            self._meintag_speichern()
        if geschafft:
            puenktlich = (self.meintag_zustand.get("puenktlich") or {}).get(str(nr))
            log.info("Mein Tag: „%s“ geschafft%s.", geschafft["name"], "" if puenktlich else " (zu spät, ohne Belohnung)")
            if puenktlich:
                self.franzi_erlebnis("liste")                              # 8.0.27; 8.0.69: nur pünktlich
            b = (self.meintag_zustand.get("verlauf") or {}).get(jetzt.date().isoformat(), {}).get(str(nr)) or {}
            # 8.0.8: mit der Zeit je Schritt - so sieht man unterwegs, ob wirklich 2 Minuten Zähne geputzt wurde
            zeilen = ["%s %s: %s%s" % (s["symbol"] or "•", s["text"], meintag_mod.dauer_text(s["dauer_s"]),
                                       " ⚠️" if s.get("timer_s") and (s["dauer_s"] or 0) < s["timer_s"] * 0.6 else "")
                      for s in b.get("schritte", [])]
            self.telegram.melde_eltern("meintag", "✅ %s geschafft (%s Uhr, %s)%s.\n%s" % (
                geschafft["name"], jetzt.strftime("%H:%M"), meintag_mod.dauer_text(b.get("dauer_s")),
                " – pünktlich, 2 Sterne" if puenktlich else " – nach %s Uhr, keine Sterne" % geschafft["fertig"], "\n".join(zeilen)))
        return self.meintag_heute(jetzt)

    def meintag_starten(self, nr):
        """8.0.8: Die Liste ist am Fernseher offen - ab hier misst Mein Tag die Zeit für den ersten Schritt."""
        jetzt = self.uhr()
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("Diese Liste gibt es nicht.")
        with self.lock:
            self.meintag_zustand = meintag_mod.starten(self.meintag(), jetzt, self._ferien_heute(jetzt), self.meintag_zustand, nr)
            self._meintag_speichern()
        return {}

    def _meintag_takt(self, jetzt):
        m = self.meintag()
        if not m["aktiv"]:
            return
        ferien = self._ferien_heute(jetzt)
        for r, offen in meintag_mod.erinnerungen_faellig(m, jetzt, ferien, self._meintag_erledigt, self.meintag_zustand):
            log.info("Mein Tag: Erinnerung „%s“ (%s).", r["name"], "Beginn" if offen is None else "noch %d offen" % offen)

            # ohne Emoji: Plex-Seiten und RetroArch haben auf dem Gerät keine Emoji-Schrift
            text = "%s – los geht's!" % r["name"] if offen is None else \
                "%s – noch %s offen!" % (r["name"], "1 Sache" if offen == 1 else "%d Sachen" % offen)
            self.familie.nachricht(text, quelle="Mein Tag", klang=r.get("klang"))
        # 8.0.6: Beginnt eine Liste, die sich „von selbst öffnet“, schaltet sich der Fernseher ein (einmal je Liste und Tag)
        laufend = meintag_mod.laufende_liste(m, jetzt, ferien, self.meintag_zustand)
        if laufend and laufend["runde"] == 0 and (laufend["oeffnen"] or self.schlafen):   # 8.0.63: aus dem Standby immer an
            schluessel = "meintag-an:" + laufend["schluessel"]
            if schluessel not in self._meintag_erledigt:
                self._meintag_erledigt.add(schluessel)
                log.info("Mein Tag: „%s“ beginnt - Fernseher an.", laufend["name"])
                self.nachtruhe, self.nachthimmel, self._dunkel_bis = False, False, 0
                self.cec_befehl("an")
                self.aufwachen("Routine")
        for r, fertig, anzahl in meintag_mod.nicht_geschafft(m, jetzt, ferien, self._meintag_erledigt, self.meintag_zustand):
            log.info("Mein Tag: „%s“ nicht geschafft (%d von %d).", r["name"], fertig, anzahl)
            self.telegram.melde_eltern("meintag", "⏰ %s nicht geschafft (%d von %d erledigt, fertig um %s Uhr)." %
                                       (r["name"], fertig, anzahl, r["fertig"]))
        if len(self._meintag_erledigt) > 50:
            self._meintag_erledigt = set(list(self._meintag_erledigt)[-20:])

    # ------------------------------------------------------------ Musik-Akademie: Song-Suche (3.5)
    def musik_suche(self, text):
        from urllib.parse import quote_plus
        text = " ".join(str(text or "").split())[:60]
        if len(text) < 2:
            raise ValueError("Bitte mindestens zwei Buchstaben.")
        self.auftrag("oeffne", url=UG_SUCHE % quote_plus(text), app="spiel-bass")
        with self.lock:
            self.aktuell = "spiel-bass"
            self.letzte_eingabe = self.monoton()
        log.info("Musik-Akademie: Suche %r", text)
        return True, "Ich suche „%s“ …" % text

    # ------------------------------------------------------------ YouTube-Bereich (3.5)
    def youtube(self):
        return copy.deepcopy(self.einstellungen.get("youtube") or {"kategorien": []})

    # 8.0.19: Leistung - auf dem Pi 3 ruckelt YouTube; dort ab Werk ausgeblendet (die Eltern können es mit 480p erlauben)
    def leistung(self):
        f = getattr(self.system, "leistung", None)
        return f() if f else "pc"

    def youtube_ok(self):
        return self.leistung() != "pi3" or bool((self.einstellungen.get("youtube") or {}).get("auf_pi3"))

    def leistungsmodus(self):
        """Läuft gerade eine App (YouTube, Filme, Retro, Programm …)? Dann ruht alles, was warten kann."""
        return bool(self.aktuell) or bool(getattr(self, "_retro_laeuft", False))

    def youtube_fuer_tv(self):
        """Für den Fernseher: Playlisten ohne Videoliste (vor 4.0.1 gespeichert) einmal nachträglich auslesen."""
        y = self.youtube()
        geaendert = False
        for k in y["kategorien"]:
            for e in k["eintraege"]:
                if e["art"] == "playlist" and not e.get("videos") and e["id"] not in self._yt_versucht:
                    self._yt_versucht.add(e["id"])            # je Playlist nur einmal pro Start versuchen
                    try:
                        e["videos"] = youtube_mod.playlist_videos(e["id"])
                        geaendert = geaendert or bool(e["videos"])
                    except ValueError as fehler:
                        log.warning("YouTube-Playlist %s: %s", e["id"], fehler)
        if geaendert:
            self.einstellungen_aendern({"youtube": y})
        # 6.0: ausgeschaltete Kategorien sieht das Kind nicht (sie bleiben gespeichert)
        return dict(y, kategorien=[k for k in y["kategorien"] if k.get("aktiv", True)])

    def youtube_eintrag(self, kategorie, link):
        """Eltern: Link einfügen -> Video/Playlist mit Titel in die Kategorie (wird angelegt, wenn neu)."""
        art, kennung = youtube_mod.link_lesen(link)
        titel, bild = youtube_mod.titel_holen(art, kennung)
        y = self.youtube()
        name = str(kategorie or "").strip() or "Videos"
        kat = next((k for k in y["kategorien"] if k["name"] == name), None)
        if kat is None:
            kat = {"name": name, "eintraege": []}
            y["kategorien"].append(kat)
        if any(e["id"] == kennung for e in kat["eintraege"]):
            raise ValueError("Ist schon in „%s“." % name)
        eintrag = {"art": art, "id": kennung, "titel": titel}
        if bild:
            eintrag["bild"] = bild
        if art == "playlist":
            eintrag["videos"] = youtube_mod.playlist_videos(kennung)
            if not eintrag["videos"]:
                raise ValueError("In der Playlist sind keine Videos zu finden (privat oder leer?).")
        kat["eintraege"].append(eintrag)
        self.einstellungen_aendern({"youtube": y})
        return eintrag

    # ------------------------------------------------------------ Gutscheine (3.5)
    def gutschein_einloesen(self, code):
        """Rückgabe (ok, Meldung fürs Kind)."""
        jetzt = self.uhr()
        with self.lock:
            eintrag, fehler = self.gutscheine.pruefen(code, jetzt.timestamp())
            if eintrag is None:
                log.info("Gutschein abgewiesen: %s", fehler)
                return False, fehler
            if eintrag["art"] in ("normal", "bildschirm"):
                if zeitkonto.aktive_sperrzeiten(jetzt, self.konto.regeln) and not self.konto.sonder_aktiv(jetzt):
                    return False, "Diesen Gutschein kannst du einlösen, wenn gerade keine Pause ist."
                if eintrag["art"] == "bildschirm":
                    self.konto.bonus_bildschirm(jetzt, eintrag["minuten"], "🎟️ Gutschein Bildschirmzeit")
                    text = "Gutschein eingelöst: %d Minuten mehr Bildschirmzeit (Filme, Musik …)!" % eintrag["minuten"]
                else:
                    self.konto.bonus_frei(jetzt, eintrag["minuten"], "🎟️ Gutschein")
                    text = "Gutschein eingelöst: %d Minuten mehr Spielzeit!" % eintrag["minuten"]
            elif eintrag["art"] == "nachrichten":                  # 8.0.18: VIP - mehr Nachrichten heute
                self.telegram.mehr_nachrichten(eintrag["minuten"])
                text = "VIP-Gutschein: heute %d Nachrichten mehr! 💬" % eintrag["minuten"]
            elif eintrag["art"] == "vip":                          # 8.0.18: VIP - Freunde auch in der Sperrzeit
                self.telegram.vip_setzen(eintrag["minuten"])
                text = "VIP-Gutschein: %d Minuten mit Freunden schreiben – auch in der Pause! 💬" % eintrag["minuten"]
                if eintrag.get("nachrichten"):                     # 8.0.49: dazu Nachrichten
                    self.telegram.mehr_nachrichten(eintrag["nachrichten"])
                    text = "VIP-Gutschein: %d Minuten mit Freunden und %d Nachrichten mehr – auch in der Pause! 💬" % (
                        eintrag["minuten"], eintrag["nachrichten"])
            else:
                self.konto.sonder_frei(jetzt, eintrag["minuten"])
                text = "Besonderer Gutschein: %d Minuten geht alles!" % eintrag["minuten"]
            self.gutscheine.einloesen(eintrag, jetzt)
            self.speichere_konto()
        log.info("Gutschein %s eingelöst (%s, %d min).", eintrag["code"], eintrag["art"], eintrag["minuten"])
        self.telegram.melde_eltern("gutschein", "🎟️ " + text)
        self.melde(text)
        return True, text

    def _sonder_ende(self, jetzt, laeuft):
        """Besonderer Gutschein abgelaufen: eine App, die jetzt gesperrt wäre, wird beendet."""
        aktiv = self.konto.sonder_aktiv(jetzt)
        if self._sonder_vorher and not aktiv:
            app = self.app("games" if laeuft else self.aktuell) if (laeuft or self.aktuell) else None
            if app is not None and self.konto.sperre_fuer(app, jetzt):
                log.info("Gutschein abgelaufen - %s ist gesperrt und wird beendet.", app["id"])
                if laeuft:
                    self._retro_beenden()
                self.zurueck()
                self.melde("Der Gutschein ist abgelaufen.")
        self._sonder_vorher = aktiv

    # ------------------------------------------------------------ Gute Nacht und Nachtruhe (3.4)
    def gute_nacht_starten(self, automatisch=False):
        """Öffnet den Gute-Nacht-Player auf dem Fernseher (Eltern-Seite, Elternbereich, Beginn der Nachtruhe)."""
        app = self._hoerbuch_app(GUTE_NACHT_ID)          # wirft ValueError, wenn nicht eingerichtet
        laeuft, _ = self.system.retropie_zustand()
        if laeuft:
            self._retro_beenden()
        self.auftrag("dimmen", stufe=0)
        self.auftrag("gute_nacht", automatisch=bool(automatisch))
        with self.lock:
            self.aktuell = app["id"]
            self.letzte_eingabe = self.monoton()
        log.info("Gute Nacht gestartet (%s).", "automatisch" if automatisch else "von Hand")
        return True

    def nacht_wahl(self, wahl):
        """Countdown zu Beginn der Nachtruhe: aus (Fernseher aus), an (Startseite) oder gute-nacht."""
        if wahl not in ("aus", "an", "gute-nacht"):
            raise ValueError("wahl muss aus, an oder gute-nacht sein.")
        log.info("Nachtruhe: %s", wahl)
        if wahl == "aus":
            self.nachtruhe = True
            self.nachts_aus("Nachtruhe")
        elif wahl == "gute-nacht":
            self.gute_nacht_starten()

    def _retro_beenden(self):
        if self.system.retroarch_laeuft():
            self.system.retroarch("SAVE_STATE")      # Spielstand sichern, dann beenden
            time.sleep(2)
            self.system.retroarch("QUIT")
            time.sleep(2)
        self.system.retropie("stop")
        self.system.spiel("stop")

    def _sperrzeiten(self, jetzt, app, laeuft):
        """Sperrzeiten während der Nutzung: vorher 10/5/1 min Hinweis, zu Beginn nicht erlaubte App beenden;
        zu Beginn der Nachtruhe Gute Nacht (automatisch) oder der Countdown mit drei Knöpfen."""
        regeln = self.konto.regeln
        if app and not self.still():
            for s, beginn in zeitkonto.naechste_sperrzeiten(jetzt, regeln, 10 * 60 + 30):
                if zeitkonto.erlaubt_in(app, s):
                    continue
                rest = (beginn - jetzt).total_seconds()
                for minuten in WARN_SPERRE_MIN:
                    schluessel = "warn:%s@%s:%d" % (s["name"], beginn.isoformat(), minuten)
                    if rest <= minuten * 60 and schluessel not in self._sperr_erledigt:
                        self._sperr_erledigt.add(schluessel)
                        self._warne("In %d %s: %s." % (minuten, "Minute" if minuten == 1 else "Minuten",
                                                       "Nachtruhe" if s.get("nacht") else s["name"]), laeuft)
                        break
        for s, beginn in zeitkonto.begonnene_sperrzeiten(jetzt, regeln, 5 * 60):
            schluessel = "%s@%s" % (s["name"], beginn.isoformat())
            if schluessel in self._sperr_erledigt:
                continue
            self._sperr_erledigt.add(schluessel)
            erlaubt = app is not None and zeitkonto.erlaubt_in(app, s)
            if app is not None and not erlaubt:
                log.info("Sperrzeit %s beginnt - %s wird beendet.", s["name"], app.get("id"))
                if laeuft:
                    self._retro_beenden()
                self.zurueck()
            if not s.get("nacht"):
                if app is not None and not erlaubt:
                    self.melde("Jetzt ist %s – die App macht Pause." % s["name"])
                continue
            if erlaubt or self.still():
                continue                                       # z. B. Gute Nacht läuft schon
            gute_nacht = self.app(GUTE_NACHT_ID)
            if self.familie.einstellungen()["gute_nacht"].get("automatisch") and gute_nacht and gute_nacht.get("start"):
                self.gute_nacht_starten(automatisch=True)
            else:
                self.auftrag("nacht")                          # Startseite: 15-s-Countdown mit drei Knöpfen
        if len(self._sperr_erledigt) > 200:
            self._sperr_erledigt = set(list(self._sperr_erledigt)[-100:])

    def cec_befehl(self, befehl):
        """eingabe.py führt ihn aus (holt ihn mit dem Status ab): 'standby' = Fernseher aus."""
        with self.lock:
            self.cec = {"nr": self.cec["nr"] + 1, "befehl": befehl}
        log.info("CEC-Befehl: %s", befehl)

    def mein_konto(self):
        """8.0.32: Die wichtigsten Zahlen fürs Kind am Fernseher - Zeit heute, woher der Bonus kommt, Sterne, Lernen, Woche."""
        jetzt = self.uhr()
        with self.lock:
            z = self.konto._tag(jetzt)
            rest = self.konto.rest_s(jetzt)
            budget = self.konto.budget_s(jetzt) if hasattr(self.konto, "budget_s") else None
            gaming = self.konto.gaming_rest_s(jetzt)
            quellen = list(z.get("bonus_quellen") or [])
            mt = self.meintag_heute(jetzt) if self.meintag_bereit() else {}
            woche = daten.lies_json(self._pfad("woche.json"), {}) or {}
        tage = sorted(woche.items())[-6:] + [(jetzt.date().isoformat(), {"genutzt_min": z["genutzt_s"] // 60})]
        anzahl, grenze = self.telegram.zaehler_heute() if self.telegram.aktiv() else (0, 0)
        return {"heute": {"genutzt_min": z["genutzt_s"] // 60, "rest_min": None if rest is None else rest // 60,
                          "erlaubt_min": None if budget is None else budget // 60, "ohne_limit": bool(z.get("ohne_limit")),
                          "gaming_rest_min": None if gaming is None else gaming // 60,
                          "bonus_min": int(z.get("bonus_min", 0)) + int(z.get("bildschirm_bonus_min", 0)), "bonus": quellen,
                          "tagesart": zeitkonto.tagesart(jetzt.date(), self._regeln())},
                "sterne": mt.get("sterne"), "level": mt.get("level"), "listen": [r_.get("name") for r_ in mt.get("routinen", []) if r_.get("geschafft")],
                "lernen_min": self.familie.lernstand()["bestaetigt_min"],
                "nachrichten": {"gesendet": anzahl, "grenze": grenze} if grenze else None,
                "woche": [{"tag": t, "min": int((w or {}).get("genutzt_min", 0))} for t, w in tage],
                "zeitbitte": self.zeitbitte_stand()}

    def bonus_minuten(self, minuten, text, quelle="🎁 Bonus"):
        with self.lock:
            self.konto.bonus_frei(self.uhr(), minuten, quelle)
            self.speichere_konto()
        self.melde(text)

    # 8.0.74: Messungen von kiosk.py (CPU je Chromium-Prozess, Layout/Stil/Skript-Zeiten) - die letzten 10
    LEISTUNG_MAX = 10
    LEISTUNG_FELDER = {"sekunden": (int, float), "cpu": dict, "seite": dict, "last": list, "temperatur": (int, float, type(None)),
                       "start_ms": (int, float, type(None)), "adresse": str, "barrierefreiheit_aus": bool, "fehler": str}

    def leistung_melden(self, d):
        if not isinstance(d, dict) or set(d) - set(self.LEISTUNG_FELDER) or any(
                not isinstance(d[k], t) for k, t in self.LEISTUNG_FELDER.items() if k in d):
            raise ValueError("Leistung: unbekannte oder falsche Felder.")
        eintrag = dict(d, zeit=self.uhr().isoformat(timespec="seconds"), adresse=str(d.get("adresse", ""))[:200])
        with self.lock:
            liste = (daten.lies_json(self._pfad("leistung.json"), []) or [])[-(self.LEISTUNG_MAX - 1):]
            liste.append(eintrag)
            daten.schreibe_json(self._pfad("leistung.json"), liste)
        log.info("Leistung gemessen: %s", ", ".join("%s %s %%" % (k, v) for k, v in sorted((d.get("cpu") or {}).items())))
        return eintrag

    def leistung_liste(self):
        return list(reversed(daten.lies_json(self._pfad("leistung.json"), []) or []))

    def melde(self, text):
        with self.lock:
            self.meldung = {"nr": self.meldung["nr"] + 1, "text": text}
        log.info("Meldung: %s", text)

    def auftrag(self, art, **werte):
        with self.lock:
            self.auftrag_nr += 1
            self.auftraege.append(dict(werte, nr=self.auftrag_nr, art=art))
            self.auftraege = self.auftraege[-50:]
            self.auftrag_neu.notify_all()

    # ------------------------------------------------------------ 4.1: Bildschirmfoto (Eltern-Seite)
    FOTO_MAX = 3_000_000

    def bildschirmfoto(self, warten_s=8.0, melden=True):
        """JPEG des Fernsehbilds über kiosk.py (DevTools). Rückgabe (bytes, "") oder (None, Grund).
        Nur das Chromium-Bild - läuft RetroPie, gibt es kein Foto. Danach erscheint am Fernseher kurz „📷“."""
        if self.system.retropie_zustand()[0]:
            return None, "Gerade läuft ein Retro-Spiel – davon kann der Pi kein Foto machen."
        with self._foto_neu:
            self._foto = {"nr": self._foto["nr"] + 1, "bild": None, "fehler": ""}
            nr = self._foto["nr"]
        self.auftrag("foto", foto=nr)
        ende = time.monotonic() + warten_s
        with self._foto_neu:
            while self._foto["nr"] == nr and self._foto["bild"] is None and not self._foto["fehler"]:
                rest = ende - time.monotonic()
                if rest <= 0:
                    return None, "Der Fernseher antwortet gerade nicht."
                self._foto_neu.wait(rest)
            bild, fehler = self._foto["bild"], self._foto["fehler"]
        if bild is None:
            return None, fehler or "Kein Bild."
        if melden:
            text = "📷 Mama oder Papa haben kurz auf den Fernseher geschaut."
            self.melde(text)
            self.auftrag("hinweis", text=text)
        return bild, ""

    KIND_FOTO_S = 30 * 60

    def kind_foto_machen(self):
        """8.0.18: BLAU auf der Fernbedienung - das Kind macht ein Bild vom Fernseher und kann es im Messenger verschicken."""
        bild, fehler = self.bildschirmfoto(melden=False)
        if bild is None:
            self.auftrag("hinweis", text="📸 " + fehler)
            return False
        self.kind_foto = {"bild": bild, "zeit": self.monoton()}
        self.auftrag("hinweis", text="📸 Foto gemacht! Im Messenger kannst du es verschicken.")
        return True

    def kind_foto_bild(self):
        f = getattr(self, "kind_foto", None)
        return f["bild"] if f and self.monoton() - f["zeit"] < self.KIND_FOTO_S else None

    def foto_empfangen(self, nr, bild_b64="", fehler=""):
        """kiosk.py liefert das Foto (base64-JPEG) oder einen Grund."""
        bild = None
        if not fehler:
            try:
                bild = base64.b64decode(str(bild_b64), validate=True)
            except (ValueError, TypeError):
                fehler = "Das Bild war kaputt."
            else:
                if not bild.startswith(b"\xff\xd8") or len(bild) > self.FOTO_MAX:
                    bild, fehler = None, "Das Bild war kaputt."
        with self._foto_neu:
            if nr != self._foto["nr"]:
                return False                      # zu spät - die Eltern-Seite hat schon aufgegeben
            self._foto.update(bild=bild, fehler=str(fehler)[:200])
            self._foto_neu.notify_all()
        return True

    def auftraege_nach(self, nr, warten_s=0.0):
        """Aufträge mit Nummer > nr (kiosk.py fragt so ab, wartet höchstens warten_s)."""
        with self.lock:
            if warten_s and not any(a["nr"] > nr for a in self.auftraege):
                self.auftrag_neu.wait(timeout=warten_s)
            return [a for a in self.auftraege if a["nr"] > nr], self.auftrag_nr

    # ------------------------------------------------------------ Status und Kacheln
    def status(self):
        jetzt = self.uhr()
        laeuft, marke = self.system.retropie_zustand()
        with self.lock:
            rest = self.konto.rest_s(jetzt)
            return {
                "version": self.version, "uhr_sicher": bool(self.uhr_sicher()),
                "name": self.einstellungen.get("name", ""),
                "untertitel": self.einstellungen.get("untertitel", ""),
                "aktuell": "games" if laeuft else self.aktuell,
                "aktuell_typ": "konsole" if laeuft else
                ("web" if self.aktuell == "internet" or (self.aktuell == "spiel-kinderwelten" and getattr(self, "_kw_extern", False)) else (self.app(self.aktuell) or {}).get("typ", "spiel")
                 if self.aktuell else None),
                "running": laeuft, "retropie_start": marke,
                "rest_min": None if rest is None else rest // 60,
                "erst_dann": self._erst_dann_offen(jetzt),                                    # 8.0.49: fürs Kind sichtbar
                "bonus_min": (self.konto.zustand.get("bonus_min", 0) + self.konto.zustand.get("bildschirm_bonus_min", 0))
                if self.konto.zustand.get("datum") == jetzt.date().isoformat() else 0,          # 8.0.4: Bonus sichtbar
                "budget_min": None if rest is None else self.konto.budget_s(jetzt) // 60,     # 6.0: für den Balken
                "ton": self.ton["ziel"], "ton_nummer": self.ton["nr"], "kopfhoerer": bool(self.kopfhoerer),
                "meldung": dict(self.meldung), "gesperrt": self.gesperrt_anzeige(jetzt), "wartung": self.wartung(),
                "pin_gesetzt": bool(self.pin_daten.get("hash")),
                "cec": dict(self.cec), "pause": self.familie.in_pause(),
                "pause_rest": self.familie.pause_rest(jetzt),
                "still": self.still(), "nachtruhe": self.nachtruhe, "nachthimmel": self.nachthimmel and self.nachtruhe,
                "sperrzeit": self._sperrzeit_jetzt(jetzt),
                "wecker": {k: v for k, v in self.wecker_laeuft.items() if k != "vorher"} if self.wecker_laeuft else None,
                "freunde_spaeter": self.familie.gezaehlt_gesperrt(),
                "freunde_neu": self.telegram.freunde_ungelesen(),    # 8.0.18: ungelesene Nachrichten von Freunden
                "leistung": self.leistung(), "youtube_max": 720 if self.leistung() != "pi3" else 480,      # 8.0.19
                "sonne_ton": getattr(self, "_sonne_ton", ""),                                     # 8.0.30
                "schlafen": self.schlafen,                    # 8.0.12: Schlafseite aktiv
                "routine": self._laufende_routine(jetzt),       # 6.9.58: Mein Tag hervorheben / von selbst öffnen
                "fragen_host": self.fragen_host(),          # 6.8.6: gesperrte Seite - ROT/Y/Suche fragt die Eltern
                "meldungen": [{k: m.get(k) for k in ("nr", "text", "quelle", "zeit", "symbol", "medium")}
                              for m in self.familie.offene_meldungen()],
            }

    def _laufende_routine(self, jetzt):
        try:
            return meintag_mod.laufende_liste(self.meintag(), jetzt, self._ferien_heute(jetzt), self.meintag_zustand)
        except (KeyError, TypeError, ValueError):
            return None

    def _sperrzeit_jetzt(self, jetzt):
        """6.1: gerade geltende Sperrzeit für die Startseite (keine Diashow, nachts der Nachthimmel)."""
        try:
            aktiv = zeitkonto.aktive_sperrzeiten(jetzt, self._regeln())
        except (KeyError, TypeError, ValueError):
            return None
        if not aktiv:
            return None
        s = next((s for s, _ in aktiv if s.get("nacht")), aktiv[0][0])
        return {"name": s.get("name", ""), "nacht": bool(s.get("nacht"))}

    def kacheln(self):
        jetzt = self.uhr()
        sicher = bool(self.uhr_sicher())
        with self.lock:
            ergebnis = []
            handyspiele = bool((self.einstellungen.get("handyspiele") or {}).get("aktiv"))
            fotoalbum = bool((self.einstellungen.get("fotoalbum") or {}).get("erlaubt"))
            karaoke = bool(self.klassenkiste_basis())
            franzi_an = self.franzi()["aktiv"]              # 6.9.13: Minispiele wohnen dann bei Franzi
            bedingt = {"spiel-handys": handyspiele, "spiel-fotoalbum": fotoalbum, "spiel-karaoke": karaoke,   # 5.0: Seiten von außen
                       "spiel-wetter": self.wetter.einstellungen()["aktiv"], "spiel-schule": self.schule.bereit(),
                       "spiel-kinderwelten": self.kinderwelten.einstellungen()["aktiv"], "spiel-news": self.news.aktiv(),
                       "spiel-meintag": self.meintag_bereit(), "spiel-hilfe": self.hilfe_bereit(),
                       "spiel-franzi": self.franzi()["aktiv"], "spiel-browser": self.browser_bereit(),   # 8.0.47
                       "spiel-aufgaben": self.motivation_einst()["aktiv"],   # 8.0.65
                       "archiv-video": self.archiv_bereit("video"), "archiv-musik": self.archiv_bereit("musik")}   # 6.9.41
            for kachel in katalog_mod.kacheln(self.katalog) + [
                    dict(e, typ=e.get("typ", "spiel"), eingerichtet=True) for e in self.spielzimmer()
                    if e.get("aktiv", True) and bedingt.get(e["id"], True)
                    and not (franzi_an and e["id"] in franzi_mod.UMGEZOGEN)
                    and not (franzi_an and e["id"] == "spiel-witz" and (self.franzi().get("sprueche") or {}).get("witze"))]:
                app = self.app(kachel["id"])
                if app and app.get("typ") == "youtube" and not self.youtube_ok():      # 8.0.19
                    continue
                ok, grund, art = self._start_app(app, jetzt, sicher)
                if self.gesperrt:
                    ok, grund, art = False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt.", "eltern"
                if kachel["id"] == "spiel-aufgaben":                     # 8.0.65: „1 von 3“ auf der Kachel
                    a_ = self.motivation.fuer_tv(self.motivation_einst(), jetzt)["aufgaben"]
                    if a_:
                        kachel = dict(kachel, zusatz="%d von %d geschafft" % (sum(1 for x in a_ if x["erledigt"]), len(a_)))
                ergebnis.append(dict(kachel, frei=ok, grund=grund, sperre=art, zaehlt=zeitkonto.zaehlt(app)))
            return ergebnis

    # ------------------------------------------------------------ Starten und Zurück
    def starte(self, app_id):
        """Rückgabe (ok, kindgerechte Meldung)."""
        app = self.app(app_id)
        if app is None:
            return False, "Diese App gibt es nicht."
        if app.get("aktiv", True) is False:
            return False, "%s ist gerade ausgeschaltet. Bitte Mama oder Papa fragen." % app["name"]
        if app.get("typ") == "youtube" and not self.youtube_ok():
            return False, "YouTube ist auf diesem Fernseher zu langsam. Bitte Mama oder Papa fragen."
        if (self.wartung() or {}).get("rest_s"):
            return False, "Der Fernseher wird gerade aktualisiert. Bitte warten."
        if self.gesperrt:
            return False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        ok, grund, _ = self._start_app(app, self.uhr(), bool(self.uhr_sicher()))
        if not ok:
            return False, grund
        typ, start = app.get("typ"), app.get("start", "")
        if typ in ("web", "desktop", "konsole", "hoerbuch", "video") and not start:
            return False, "%s ist noch nicht eingerichtet. Bitte Mama oder Papa fragen." % app["name"]
        if typ == "konsole":
            if not self.system.retropie("start"):
                return False, "RetroPie startet gerade nicht. Bitte Mama oder Papa holen."
        elif typ == "web":
            self.auftrag("oeffne", url=start, app=app_id, profil=app.get("plex_profil", ""))
        elif typ == "desktop":
            self.auftrag("desktop", befehl=start, app=app_id)
        with self.lock:
            self.aktuell = app_id
            self.letzte_eingabe = self.monoton()
        self._zuletzt_merken(app_id)
        log.info("Start: %s", app_id)
        return True, "%s startet ..." % app["name"]

    # ------------------------------------------------------------ 6.0: „Weiter, wo du warst“ auf der Startseite
    ZULETZT_MAX = 8
    OHNE_ZULETZT = ("spiel-gestalten", "spiel-gutschein", "spiel-wecker", "spiel-nachrichten", "spiel-meintag")

    def _zuletzt_merken(self, app_id):
        if app_id in self.OHNE_ZULETZT:
            return
        pfad = self._pfad("zuletzt.json")
        liste = [x for x in (daten.lies_json(pfad, []) or []) if isinstance(x, str) and x != app_id]
        daten.schreibe_json(pfad, ([app_id] + liste)[:self.ZULETZT_MAX])

    def zuletzt(self):
        """Zuletzt gestartete Apps und Spiele (neueste zuerst), nur solche, die es noch gibt."""
        liste = daten.lies_json(self._pfad("zuletzt.json"), []) or []
        return [x for x in liste if isinstance(x, str) and self.app(x) is not None][:self.ZULETZT_MAX]

    def ort(self, app_id):
        """Die Startseite meldet ein Spielzimmer-Spiel (oder None = zurück auf der Startseite)."""
        with self.lock:
            if app_id is None or self.app(app_id) is not None:
                self.aktuell = app_id

    def kiosk_ort(self, url):
        """kiosk.py meldet die Adresse im Browser: daraus folgt die App (für das Zeitkonto)."""
        with self.lock:
            if not url or url.startswith(START_URL):
                if self.aktuell and (self.app(self.aktuell) or {}).get("typ") == "web":
                    self.aktuell = None
                self._kw_extern = False                       # 8.0.52: wieder auf der eigenen Seite
                return
            if self.aktuell == "spiel-kinderwelten" and urlsplit(url).hostname == kinderwelten_mod.SPIELE_HOST:
                return      # 8.0.52: Spiele der Kinderwelten zählen wie Geschichten & Rätsel
            for app in self.katalog:
                start = app.get("start", "")
                if app.get("typ") == "web" and start and _gleicher_ursprung(url, start):
                    self.aktuell = app["id"]
                    return
            if self.aktuell == "spiel-bass" and any(
                    _gleicher_ursprung(url, link) for link in self._bass_links()):
                return      # Video/Tabs/Backing aus der Musik-Akademie: zählt nicht
            if self.aktuell == "spiel-bass" and (urlsplit(url).hostname or "").endswith("ultimate-guitar.com"):
                return      # Song-Suche der Musik-Akademie
            self.aktuell = "internet"

    def zurueck(self, eltern=False):
        """„Zur Startseite“ - von überall (langes EXIT, Guide-Taste, Zeitende)."""
        laeuft, _ = self.system.retropie_zustand()
        if laeuft:
            self.system.retropie("stop")
            self.system.spiel("stop")
        self.auftrag("dimmen", stufe=0)
        with self.lock:
            zurueck_zu = "#spiel-kinderwelten" if self.aktuell == "spiel-kinderwelten" and getattr(self, "_kw_extern", False) and not eltern else ""   # 8.0.52
            self.aktuell, self._kw_extern = None, False
        self.auftrag("startseite", eltern=bool(eltern), anker=zurueck_zu)
        return True

    # ------------------------------------------------------------ Bass-Ecke
    def _bass_links(self):
        for song in self.einstellungen.get("bass") or []:
            for art in BASS_ARTEN:
                if song.get(art):
                    yield song[art]
                    if youtube_player(song[art]) != song[art]:
                        yield youtube_player(song[art])
        for adresse in self.familie.einstellungen()["bass_bibliotheken"].values():
            if adresse:
                yield adresse

    def bass_bibliothek(self, art):
        """Plex-Bibliotheken der Bass-Ecke (Unterricht, Backing Tracks) - von den Eltern eingetragen."""
        adresse = self.familie.einstellungen()["bass_bibliotheken"].get(art)
        if not adresse:
            return False, "Diese Bibliothek ist noch nicht eingerichtet."
        self.auftrag("oeffne", url=adresse, app="spiel-bass")
        with self.lock:
            self.aktuell = "spiel-bass"
        return True, "Öffnet ..."

    # ------------------------------------------------------------ Retro: zuletzt gespielt
    def retro_spiele(self):
        return familie_mod.zuletzt_gespielt(familie_mod.lese_gamelists(GAMELISTS, ROMS))

    def retro_starten(self, system, rom):
        """Nur Spiele aus den Spielelisten - die Datei muss unter ~/RetroPie/roms/<system>/ liegen."""
        bekannt = {(s["system"], s["rom"]) for s in familie_mod.lese_gamelists(GAMELISTS, ROMS)}
        if (system, rom) not in bekannt:
            return False, "Dieses Spiel gibt es nicht."
        ok, grund, _ = self.konto.darf_starten(self.app("games"), self.uhr(), uhr_sicher=bool(self.uhr_sicher()))
        if self.gesperrt:
            ok, grund = False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        if not ok:
            return False, grund
        daten.schreibe_json(self._pfad("spiel-start.json"), {"system": system, "rom": rom})
        if not self.system.spiel("start"):
            return False, "Das Spiel startet gerade nicht. Bitte Mama oder Papa holen."
        with self.lock:
            self.aktuell = "games"
        if system == "c64":                       # 4.1.1: welche Taste was macht - im Spiel eingeblendet
            for sekunden in (15, 35):
                zeit = threading.Timer(sekunden, self.system.retroarch, args=(C64_HINWEIS,))
                zeit.daemon = True
                zeit.start()
        return True, "Los geht's!"

    def bass_songs(self):
        return [{"nr": i, "titel": song.get("titel", ""), "arten": [a for a in BASS_ARTEN if song.get(a)]}
                for i, song in enumerate(self.einstellungen.get("bass") or [])]

    def bass_oeffne(self, nr, art):
        """Nur Links, die die Eltern eingetragen haben - das Kind kann keine Adresse eingeben."""
        songs = self.einstellungen.get("bass") or []
        if art not in BASS_ARTEN or not isinstance(nr, int) or not 0 <= nr < len(songs) or not songs[nr].get(art):
            return False, "Diesen Link gibt es nicht."
        if self.gesperrt:
            return False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        self.auftrag("oeffne", url=youtube_player(songs[nr][art]), app="spiel-bass")
        with self.lock:
            self.aktuell = "spiel-bass"
            self.letzte_eingabe = self.monoton()
        return True, "%s öffnet ..." % songs[nr].get("titel", "Song")

    # ------------------------------------------------------------ Domains aus dem Kiosk (Whitelist, 3.2)
    def kiosk_domains(self, eintraege):
        """kiosk.py meldet geladene und von der Richtlinie blockierte Hosts. Gespeichert für die Eltern-Seite."""
        import re as _re
        jetzt = self.uhr().isoformat(timespec="seconds")
        with self.lock:
            bekannt = daten.lies_json(self._pfad("domains.json"), {}) or {}
            for e in eintraege[:200]:
                host = str(e.get("host", "")).lower()[:253]
                if not _re.fullmatch(r"[a-z0-9.-]+", host) or host in ("127.0.0.1", "localhost"):
                    continue
                d = bekannt.setdefault(host, {"anzahl": 0, "blockiert": 0, "apps": []})
                d["anzahl"] += int(e.get("anzahl", 1))
                d["blockiert"] += int(e.get("blockiert", 0))
                d["zuletzt"] = jetzt
                app = self.aktuell or "startseite"
                if app not in d["apps"]:
                    d["apps"] = (d["apps"] + [app])[-5:]
            if len(bekannt) > 500:     # die ältesten wegwerfen
                for host in sorted(bekannt, key=lambda h: bekannt[h].get("zuletzt", ""))[:len(bekannt) - 500]:
                    del bekannt[host]
            daten.schreibe_json(self._pfad("domains.json"), bekannt)

    def domains_erlauben_eltern(self, hosts):
        """8.0.61: Eltern-Seite erlaubt Seiten - war das Kind gerade danach am Fragen, bekommt es Bescheid (wie bei /erlauben)."""
        self.domains_erlauben(hosts)
        for f in list(getattr(self, "_fragen", [])):
            if f["stand"] == "offen" and f["host"] in hosts:
                self.frage_beantworten(f["nr"], True)

    def domains_erlauben(self, hosts):
        w = dict(self.einstellungen.get("whitelist") or {})
        zusatz = list(w.get("zusatz", []))
        for host in hosts:
            if host not in zusatz:
                zusatz.append(host)
        w["zusatz"] = zusatz
        self.einstellungen_aendern({"whitelist": w})

    # ------------------------------------------------------------ 4.4: Speicherplatz des Kindes, Album, Fotoalbum
    def _ordner_groesse(self, ordner):
        try:
            return sum(os.path.getsize(os.path.join(ordner, n)) for n in os.listdir(ordner)
                       if os.path.isfile(os.path.join(ordner, n)))
        except OSError:
            return 0

    def speicher_status(self):
        limit = int((self.einstellungen.get("speicher") or {}).get("limit_mb", SPEICHER_VORGABE_MB))
        belegt = self._ordner_groesse(self._pfad("zeichnungen")) + self._ordner_groesse(self._pfad("album"))
        return {"belegt_mb": round(belegt / 1048576, 1), "limit_mb": limit, "voll": belegt >= limit * 1048576}

    def speicher_pruefen(self, dazu_bytes=0):
        s = self.speicher_status()
        if s["voll"] or s["belegt_mb"] + dazu_bytes / 1048576 > s["limit_mb"]:
            raise ValueError("Dein Speicher ist voll (%d MB). Lösch erst ein paar alte Bilder im Fotoalbum." % s["limit_mb"])

    def album_liste(self):
        ordner = self._pfad("album")
        namen = sorted((n for n in os.listdir(ordner) if ALBUM_NAME.fullmatch(n)), reverse=True) if os.path.isdir(ordner) else []
        return [{"datei": n, "url": "/album/" + n} for n in namen]

    def album_pfad(self, name):
        pfad = self._pfad(os.path.join("album", str(name)))
        return pfad if ALBUM_NAME.fullmatch(str(name or "")) and os.path.isfile(pfad) else None

    def album_uebernehmen(self, datei):
        """Ein Foto von Telegram ins Album des Kindes (bleibt, zählt zum Speicherplatz)."""
        quelle = self.telegram.medium_pfad(datei)
        if not quelle or not quelle.endswith(".jpg"):
            raise ValueError("Dieses Foto ist nicht mehr da.")
        self.speicher_pruefen(os.path.getsize(quelle))
        os.makedirs(self._pfad("album"), exist_ok=True)
        name = "a" + os.path.basename(quelle)[1:]
        import shutil
        shutil.copyfile(quelle, self._pfad(os.path.join("album", name)))
        log.info("Album: %s übernommen.", name)
        return name

    def kind_datei_loeschen(self, art, name):
        """Das Kind löscht eigene Bilder (Album oder Zeichnung), z. B. wenn der Speicher voll ist."""
        if art == "album" and self.album_pfad(name):
            os.remove(self.album_pfad(name))
        elif art == "zeichnung" and ZEICHNUNG_NAME.fullmatch(str(name or "")) and os.path.isfile(self._pfad(os.path.join("zeichnungen", name))):
            os.remove(self._pfad(os.path.join("zeichnungen", name)))
        else:
            raise ValueError("Dieses Bild gibt es nicht.")
        auswahl = [a for a in self.fotoalbum()["auswahl"] if a != "%s:%s" % (art, name)]
        self.fotoalbum_kind({"auswahl": auswahl}, intern=True)
        log.info("Kind hat %s %s gelöscht.", art, name)

    def fotoalbum(self):
        f = dict({"erlaubt": False, "ordner": "", "bildschirmschoner": False, "auswahl": []}, **(self.einstellungen.get("fotoalbum") or {}))
        return f

    def fotoalbum_kind(self, aenderung, intern=False):
        """Das Kind wählt Bilder aus (⭐) und schaltet den Bildschirmschoner ein oder aus - nur, wenn erlaubt."""
        f = self.fotoalbum()
        if not intern and not f["erlaubt"]:
            raise ValueError("Das Fotoalbum ist noch nicht eingeschaltet. Frag Mama oder Papa.")
        if "bildschirmschoner" in aenderung:
            f["bildschirmschoner"] = bool(aenderung["bildschirmschoner"])
        if "auswahl" in aenderung:
            auswahl = aenderung["auswahl"]
            if not isinstance(auswahl, list) or len(auswahl) > 300 or not all(isinstance(a, str) and FOTO_AUSWAHL.fullmatch(a) for a in auswahl):
                raise ValueError("Ungültige Auswahl.")
            f["auswahl"] = list(dict.fromkeys(auswahl))
        with self.lock:
            self.einstellungen["fotoalbum"] = f
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        return f

    def fotoalbum_ordner_liste(self, pfad):
        f = self.fotoalbum()
        if not f["erlaubt"] or not f["ordner"]:
            raise ValueError("Es ist noch kein Foto-Ordner eingerichtet.")
        return hoerbuch.liste(f["ordner"], pfad, endungen=hoerbuch.BILD)

    def fotoalbum_bild_adresse(self, pfad):
        f = self.fotoalbum()
        if not f["erlaubt"] or not f["ordner"]:
            raise ValueError("Es ist noch kein Foto-Ordner eingerichtet.")
        return hoerbuch.bild_adresse(f["ordner"], pfad)

    def bild_teilen(self, art, name, chat):
        """4.4: Das Kind schickt ein eigenes Bild (Zeichnung oder Album) an einen freigegebenen Kontakt."""
        if art == "zeichnung" and ZEICHNUNG_NAME.fullmatch(str(name or "")):
            pfad = self._pfad(os.path.join("zeichnungen", name))
        else:
            pfad = self.album_pfad(name) if art == "album" else None
        if not pfad or not os.path.isfile(pfad):
            raise ValueError("Dieses Bild gibt es nicht.")
        ziel = next((c for c in self.telegram.schreibbar() if c["id"] == chat), None)
        if ziel is None:
            raise ValueError("Diesem Kontakt kannst du nicht schreiben.")
        with open(pfad, "rb") as f:
            roh = f.read()
        kind = self.einstellungen.get("name") or "FernsehFranzi"
        if not self.telegram.sende_bild(ziel["id"], roh, os.path.basename(pfad), "🎨 Von %s" % kind):
            raise ValueError("Das Bild ist gerade nicht angekommen. Versuch es später nochmal.")
        self.telegram._merke(ziel["id"], "raus", "🎨 Bild geschickt")
        if not ziel["eltern"]:
            self.telegram.melde_eltern("freunde", "%s hat %s %s ein Bild geschickt." % (kind, ziel["symbol"], ziel["name"]))
        return ziel["name"]

    # ------------------------------------------------------------ 4.4: Karaoke mit den Liedern der Klassenkiste
    KK_COOKIE_S = 600

    def klassenkiste_basis(self):
        """https://<host> der Klassenkiste-Kachel (wenn eingerichtet und aktiv), sonst ""."""
        app = next((a for a in self.katalog if a.get("id") == "klassenkiste" and a.get("aktiv", True) and a.get("start")), None)
        if not app:
            return ""
        teile = urlsplit(app["start"])
        sicher = teile.scheme == "https" or (teile.scheme == "http" and teile.hostname in ("127.0.0.1", "localhost"))   # http nur für Tests
        return "%s://%s" % (teile.scheme, teile.netloc) if sicher and teile.netloc else ""

    def kk_anmeldung_empfangen(self, nr, cookie="", fehler=""):
        with self._kk_neu:
            if nr == self._kk["nr"]:
                self._kk.update(cookie=str(cookie or "")[:8000] or None, fehler=str(fehler or "")[:200], zeit=self.monoton())
            self._kk_neu.notify_all()

    KK_VERSUCHE = 2                          # 6.9.35: ist der Fernseher-Browser gerade beschäftigt, einmal nachfassen

    def _kk_cookie(self, neu=False, warten_s=8.0):
        for versuch in range(self.KK_VERSUCHE):
            try:
                return self._kk_cookie_einmal(neu or versuch > 0, warten_s)
            except ValueError as e:
                if "antwortet gerade nicht" not in str(e) or versuch == self.KK_VERSUCHE - 1:
                    raise
                log.info("Klassenkiste: Fernseher hat nicht geantwortet - zweiter Versuch.")
        raise ValueError("Der Fernseher antwortet gerade nicht. Bitte nochmal versuchen.")

    def _kk_cookie_einmal(self, neu, warten_s):
        basis = self.klassenkiste_basis()
        if not basis:
            raise ValueError("Die Klassenkiste ist nicht eingerichtet.")
        with self._kk_neu:
            if not neu and self._kk["cookie"] and self.monoton() - self._kk["zeit"] < self.KK_COOKIE_S:
                return basis, self._kk["cookie"]
            self._kk = {"nr": self._kk["nr"] + 1, "cookie": None, "fehler": "", "zeit": 0.0}
            nr = self._kk["nr"]
        self.auftrag("kk_anmeldung", kk=nr, adresse=basis)
        ende = time.monotonic() + warten_s
        with self._kk_neu:
            while self._kk["nr"] == nr and not self._kk["zeit"]:
                rest = ende - time.monotonic()
                if rest <= 0:
                    raise ValueError("Der Fernseher antwortet gerade nicht. Bitte nochmal versuchen.")
                self._kk_neu.wait(rest)
            if not self._kk["cookie"]:
                raise ValueError(self._kk["fehler"] or KK_ANMELDEN)
            return basis, self._kk["cookie"]

    # ------------------------------------------------------------ 5.0: Designs der Startseite
    def startseite_anzeige(self):
        st = self.einstellungen.get("startseite") or {"lieblinge": [], "thema": "huegel"}
        return dict(st, design=design_mod.fuer_startseite(self.einstellungen.get("design"), st, self.uhr()),
                    klang=klaenge_mod.fuer_tv(self.einstellungen.get("klaenge")),     # 6.9.40
                    bildschirm=self.bildschirm(),                                     # 6.9.47
                    reihenfolge=self.einstellungen.get("kachel_reihenfolge") or {})   # 6.9.52

    def startseite_setzen(self, d):
        """Vom Kind (Meine Startseite): Lieblinge und Design - nur ein Design, das die Eltern erlaubt haben."""
        if not isinstance(d, dict):
            raise ValueError("Startseite: ungültige Angaben.")
        thema = design_mod.neu(d.get("thema", "huegel"))
        alt = design_mod.neu((self.einstellungen.get("startseite") or {}).get("thema", "huegel"))
        erlaubt = design_mod.einstellungen(self.einstellungen.get("design"))
        if thema != alt and thema not in erlaubt["erlaubt"]:
            raise ValueError("Dieses Design haben Mama oder Papa ausgeschaltet.")
        ansicht = d.get("ansicht", (self.einstellungen.get("startseite") or {}).get("ansicht", "konsole"))
        if ansicht != (self.einstellungen.get("startseite") or {}).get("ansicht", "konsole") and ansicht not in erlaubt["ansichten"]:
            raise ValueError("Diese Ansicht haben Mama oder Papa ausgeschaltet.")
        self.einstellungen_aendern({"startseite": {"lieblinge": d.get("lieblinge", []), "thema": thema, "ansicht": ansicht}})

    def klassenkiste_json(self, pfad):
        """GET an die Klassenkiste mit der Anmeldung des Kindes (5.0: auch für die Schul-Seite). Nur lesen."""
        if not pfad.startswith("/api/") or any(z in pfad for z in "\r\n #"):
            raise ValueError("Ungültige Abfrage.")
        for neu in (False, True):
            basis, cookie = self._kk_cookie(neu=neu)
            anfrage = urllib.request.Request(basis + pfad,
                                             headers={"Cookie": cookie, "Accept": "application/json", "User-Agent": "FernsehFranzi"})
            try:
                with urllib.request.urlopen(anfrage, timeout=15) as antwort:
                    return json.loads(antwort.read(8 * 1024 * 1024).decode("utf-8"))
            except urllib.error.HTTPError as fehler:
                if fehler.code in (401, 403) and not neu:
                    continue
                raise ValueError(KK_ANMELDEN if fehler.code in (401, 403) else "Die Klassenkiste antwortet gerade nicht (%s)." % fehler.code) from None
            except (OSError, ValueError) as fehler:
                raise ValueError("Die Klassenkiste ist gerade nicht erreichbar (%s)." % fehler) from None
        return None

    def karaoke_liste(self):
        """Lieder mit Text aus der Klassenkiste (nur lesen, mit der Anmeldung des Kindes)."""
        daten = self.klassenkiste_json("/api/playlists/karaoke") or {}
        lieder = []
        for s in (daten.get("songs") or [])[:500]:
            kennung = str(s.get("id", ""))
            if not KK_LIED.fullmatch(kennung) or not str(s.get("lyrics") or "").strip():
                continue
            lieder.append({"id": kennung, "titel": str(s.get("title") or "")[:120], "liste": str(s.get("playlist") or "")[:80],
                           "dauer": s.get("duration") if isinstance(s.get("duration"), int) else None,
                           "text": str(s.get("lyrics"))[:20000], "musik": bool(s.get("src")),
                           "marken": _karaoke_marken(s.get("marken"))})
        return lieder

    def karaoke_musik(self, kennung):
        """(Adresse, Kopfzeilen) für die Musik eines Liedes - der Server reicht sie mit Range durch."""
        if not KK_LIED.fullmatch(str(kennung or "")):
            raise ValueError("Unbekanntes Lied.")
        basis, cookie = self._kk_cookie()
        return "%s/api/playlists/song/%s/stream" % (basis, kennung), {"Cookie": cookie, "User-Agent": "FernsehFranzi"}

    # ------------------------------------------------------------ 4.3: Spielraum (Handy-Spiele)
    def handyspiele(self):
        hs = self.einstellungen.get("handyspiele") or {}
        return {"aktiv": bool(hs.get("aktiv")), "port": int(hs.get("port", HANDYSPIELE_PORT))}

    def _eigene_ip(self):
        import socket
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))      # Testnetz-Adresse: es wird nichts gesendet, nur die Route gewählt
                return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"

    def raum_oeffnen(self):
        """Neuer Spielraum (oder der offene). Nur wenn die Eltern Handy-Spiele erlaubt haben und die App gerade geht."""
        if not self.handyspiele()["aktiv"]:
            raise ValueError("Handy-Spiele sind ausgeschaltet. Mama oder Papa können sie auf der Eltern-Seite einschalten.")
        ok, grund, _ = self.konto.darf_starten(self.app("spiel-handys"), self.uhr(), uhr_sicher=bool(self.uhr_sicher()))
        if not ok or self.gesperrt:
            raise ValueError(grund if not ok else (self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."))
        with self._raum_lock:
            if self.raum is None:
                quiz = (self.einstellungen.get("inhalte") or {}).get("quiz") or []
                self.raum = raum_mod.Raum(self.einstellungen.get("name") or "Fernseher", eigene_fragen=quiz,
                                          monoton=self.monoton)
                log.info("Spielraum geöffnet (Code %s).", self.raum.code)
            return self.raum_tv()

    def raum_adresse(self):
        return "http://%s:%d" % (self._eigene_ip(), self.handyspiele()["port"])

    def raum_tv(self, striche_ab=None):
        with self._raum_lock:
            if self.raum is None:
                raise ValueError("Es ist gerade kein Spielraum offen.")
            self.raum.tick()                       # der Fernseher fragt oft - so laufen Zeiten und Runden flüssig
            z = self.raum.tv_zustand()
            adresse = self.raum_adresse()
            z["adresse"], z["qr"] = adresse, qr.svg("%s/mitspielen?r=%s" % (adresse, self.raum.token))
            if striche_ab is not None and isinstance(self.raum.spiel, raum_mod.MalenRaten):
                z["striche"] = self.raum.spiel.striche_ab(striche_ab)
            return z

    def raum_tv_aktion(self, daten):
        with self._raum_lock:
            if self.raum is None:
                raise ValueError("Es ist gerade kein Spielraum offen.")
            self.raum.tv_aktion(daten if isinstance(daten, dict) else {})

    # Handys (über den eigenen Server im Heimnetz, siehe web.RaumHandler)
    def raum_beitreten(self, schluessel, name, symbol, leicht):
        with self._raum_lock:
            r = self.raum
            if r is None or not schluessel or not (secrets.compare_digest(str(schluessel), r.token) or
                                                     str(schluessel).upper() == r.code):
                raise ValueError("Diesen Spielraum gibt es nicht (mehr). Bitte den QR-Code am Fernseher neu scannen.")
            sid, geheim = r.beitreten(name, symbol, leicht)
            log.info("Spielraum: %s ist dabei.", r.spieler[sid]["name"])
            return {"geheim": geheim, "id": sid}

    def raum_spieler(self, geheim):
        with self._raum_lock:
            sid = self.raum.spieler_von(geheim) if self.raum else None
            if sid is None:
                raise ValueError("Du bist nicht (mehr) im Spielraum.")
            return sid

    def raum_zustand(self, geheim):
        with self._raum_lock:
            sid = self.raum_spieler(geheim)
            self.raum.tick()
            return self.raum.zustand_fuer(sid)

    def raum_aktion(self, geheim, daten):
        with self._raum_lock:
            sid = self.raum_spieler(geheim)
            self.raum.aktion(sid, daten if isinstance(daten, dict) else {})
            zustand = self.raum.zustand_fuer(sid)
        with self.lock:
            self.letzte_eingabe = self.monoton()    # am Handy wird gespielt = aktiv (fürs Zeitkonto)
        return zustand

    def raum_schliessen(self, grund=""):
        with self._raum_lock:
            if self.raum is not None:
                log.info("Spielraum geschlossen%s.", (" (%s)" % grund) if grund else "")
            self.raum = None
        if grund:
            self.auftrag("hinweis", text=grund)

    def raum_tick(self):
        with self._raum_lock:
            if self.raum is None:
                return
            if self.monoton() - self.raum.geoeffnet > raum_mod.RAUM_MAX_S:
                grund = "Die Handy-Spiele sind nach zwei Stunden beendet."
            elif not self.handyspiele()["aktiv"]:
                grund = "Handy-Spiele wurden ausgeschaltet."
            else:
                ok, grund, _ = self.konto.darf_starten(self.app("spiel-handys"), self.uhr(), uhr_sicher=bool(self.uhr_sicher()))
                grund = None if ok and not self.gesperrt else (grund or "Der Fernseher ist gerade gesperrt.")
            if grund is None:
                try:
                    self.raum.tick()
                except Exception:   # noqa: BLE001 - ein Spielfehler darf den Takt nie stören
                    log.exception("Spielraum")
                return
        self.raum_schliessen(grund)

    def lan_adressen(self):
        """Adressen der Eltern-Seite fürs Handy (Name im Heimnetz und IP), nur wenn sie an ist."""
        import socket
        lan = self.einstellungen.get("eltern_lan") or {}
        if not lan.get("aktiv"):
            return []
        port = lan.get("port", 8766)
        adressen = ["http://%s.%s:%d" % (socket.gethostname(), "local", port)]   # Name im Heimnetz (mDNS)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))      # Testnetz-Adresse: es wird nichts gesendet, nur die Route gewählt
                adressen.append("http://%s:%d" % (s.getsockname()[0], port))
        except OSError:
            pass
        return adressen

    def eingabe(self, tasten=None):
        with self.lock:
            self.letzte_eingabe = self.monoton()
            if tasten:
                self.nachtruhe = self.nachthimmel = False     # jemand ist wach und drückt Tasten
                self.schlafen = False                         # 8.0.12: die Schlafseite geht dann selbst zur Startseite
        if tasten:
            self.familie.tasten(tasten)

    # ------------------------------------------------------------ Zeitkonto (alle 5 s)
    def tick(self, sekunden=TICK_S):
        jetzt = self.uhr()
        self._auszeit_takt(jetzt)                  # 5.1: Auszeit vorbei -> frei
        if self.konto.zustand.get("datum") not in (None, jetzt.date().isoformat()):
            self.woche_fortschreiben()             # neuer Tag: gestern in die Wochenübersicht
            self.ferien_auffrischen()
        laeuft, _ = self.system.retropie_zustand()
        with self.lock:
            if self._retropie_vorher and not laeuft and self.aktuell == "games":
                self.aktuell = None
            self._retropie_vorher = laeuft
            app_id = "games" if laeuft else self.aktuell
            app = self.app(app_id) if app_id != "internet" else \
                {"id": "internet", "name": "Internet", "typ": "web", "zeit": "internet"}     # 8.0.10: Internet-Zeit
            laeuft_archiv = getattr(self, "_archiv_laeuft", None)
            if app and laeuft_archiv and laeuft_archiv[0] == app_id and self.monoton() - laeuft_archiv[2] < 60:
                app = self._archiv_eintrag_app(app, laeuft_archiv[1])     # 6.9.41: Belohnungs-Film
            ruhig = self.monoton() - self.letzte_eingabe
            ereignisse = self.konto.tick(jetzt, app, sekunden, aktiv=ruhig < LEERLAUF_S)
            internet_ruhig = app_id == "internet" and ruhig >= INTERNET_LEERLAUF_S
        self.familie.tick(jetzt, app, sekunden, aktiv=ruhig < LEERLAUF_S)
        self.telegram.tick()                       # 4.3: wartende Nachrichten nach der Sperrzeit zeigen
        self.raum_tick()                           # 4.3: Spielraum (Zeit, Sperrzeiten, Spielablauf)
        self.nutzung.zaehle(jetzt, app_id, sekunden, ruhig < LEERLAUF_S or self.hoerbuch_laeuft())
        self._franzi_tv(jetzt, app_id, sekunden, ruhig < LEERLAUF_S)
        if not self.konto.sonder_aktiv(jetzt):
            self._sperrzeiten(jetzt, app, laeuft)
        self._sonder_ende(jetzt, laeuft)
        self._standby_takt(laeuft, ruhig)                # 6.9.47
        self._wecker_takt(jetzt)
        self._meintag_takt(jetzt)
        try:
            self.motivation_takt(jetzt)                                   # 8.0.65
        except Exception:   # noqa: BLE001 - Motivation darf nie den Takt stören
            log.exception("Tagesaufgaben")
        self._retro_laeuft = laeuft
        if not (laeuft or self.aktuell):           # 8.0.19: läuft eine App, warten Abrufe im Hintergrund (volle Leistung)
            self._scraper_nachts(jetzt, laeuft)
            self._update_takt(jetzt)               # 8.0.29: einmal am Tag nach einer neuen Version sehen
            self.wetter.tick()                     # 5.0: im Hintergrund, höchstens alle 30 min
            self.schule.tick(jetzt)                # 5.0: Klassenkiste alle 15 min, Morgen-Check am Abend
        for art, wert in ereignisse:
            if art == "warnung":
                self._warne("Noch %d %s!" % (wert, "Minute" if wert == 1 else "Minuten"), laeuft)
            elif art == "kulanz":
                self._warne("Die Zeit ist um - noch %d Minuten zum Speichern und Beenden." % wert, laeuft)
            elif art == "schluss":
                self._beende_wegen_zeit(laeuft)
        if internet_ruhig:
            log.info("Internet ohne Eingabe - zurück zur Startseite.")
            self.zurueck()
        if self.monoton() - self._zuletzt_gespeichert >= SPEICHERN_S:
            self.speichere_konto()
        if self.monoton() - self._kopfhoerer_geprueft >= KOPFHOERER_S:
            self._kopfhoerer_geprueft = self.monoton()
            try:
                self.kopfhoerer_pruefen()
            except Exception:   # noqa: BLE001 - Ton darf den Takt nie stören
                log.exception("Kopfhörer")
        if self.monoton() - self._ton_geprueft >= (180 if (laeuft or self.aktuell) else 60):     # 8.0.19/8.0.80: seltener, wenn eine App läuft
            self._ton_geprueft = self.monoton()
            try:
                self.system.ton_wache(self.ton["ziel"])
                self.system.mikro_wache()                  # 8.0.5: Mikro immer kräftig genug für die Stimm-Spiele
            except Exception:   # noqa: BLE001 - Ton darf den Takt nie stören
                log.exception("Ton-Wache")

    def _warne(self, text, retropie):
        if self.still():
            return                       # Gute-Nacht-Modus: keine Töne, nichts einblenden
        self.system.gong()
        self.melde(text)
        self.auftrag("hinweis", text=text)
        if retropie:
            self.system.retroarch("SHOW_MSG " + text)

    def _beende_wegen_zeit(self, retropie):
        self.melde("Für heute ist die Spielzeit vorbei. Freie Apps gehen noch.")
        self.telegram.melde_eltern("zeit", "Die Spielzeit für heute ist aufgebraucht.")
        if retropie:
            self._retro_beenden()
        self.zurueck()
        self.familie.zeitende()

    # 8.0.67: Bereiche für die Statistik (Symbol der App bzw. feste Zuordnung im Spielzimmer)
    STAT_BEREICHE = {"film": "filme", "video": "filme", "spiel": "spiele", "lernen": "lernen", "buch": "lernen",
                     "musik": "musik", "malen": "kreativ", "web": "internet", "mond": "gutenacht"}
    STAT_SPIELZIMMER = {"spiel-malen": "kreativ", "spiel-gestalten": "kreativ", "spiel-karaoke": "musik", "spiel-stimme": "lernen",
                        "spiel-franzi": "franzi", "spiel-aufgaben": "franzi", "spiel-meintag": "franzi", "spiel-nachrichten": "familie",
                        "spiel-handys": "spiele", "spiel-fotoalbum": "familie", "spiel-lieder": "kreativ", "spiel-browser": "internet", "archiv-video": "filme",
                        "archiv-musik": "musik"}

    def _stat_bereich(self, e):
        if e["id"] in self.STAT_SPIELZIMMER:
            return self.STAT_SPIELZIMMER[e["id"]]
        if e["id"] == "gute-nacht":
            return "gutenacht"
        if e.get("lernen"):
            return "lernen"
        if e.get("zeit") == "gaming" or e["id"].startswith("spiel-") and e.get("zeit") != "frei":
            return "spiele"
        if e["id"].startswith("spiel-"):
            return "sonstiges"
        return self.STAT_BEREICHE.get(e.get("symbol"), "sonstiges")

    def statistik(self):
        """4.0: Nutzung der letzten 62 Tage (8.0.67: für den Vergleich mit dem Zeitraum davor) mit Namen, Farben und Bereich der Apps,
        dazu Lernen je Tag (Runden, Aufgaben, richtig, Lesetexte) und Sterne je Tag (verdient, gegen Zeit getauscht)."""
        namen = {e["id"]: {"name": e["name"], "farbe": e.get("farbe", ""), "zeit": e.get("zeit", "frei"),
                           "lernen": bool(e.get("lernen")), "bereich": self._stat_bereich(e)} for e in self.katalog + SPIELZIMMER}
        namen["internet"] = {"name": "Internet", "farbe": "#607d8b", "zeit": "zaehlt", "lernen": False, "bereich": "internet"}
        namen["games"] = {"name": "Retro-Spiele", "farbe": "#e4002b", "zeit": "zaehlt", "lernen": False, "bereich": "spiele"}
        gutscheine = [c for c in self.gutscheine.liste() if c.get("eingeloest")]
        lernen = {}
        for tag, themen in self.lernstand.daten["tage"].items():
            x = lernen.setdefault(tag, {"runden": 0, "aufgaben": 0, "richtig": 0, "lesen": 0})
            for k, v in themen.items():
                if k.startswith("lesen:"):
                    x["lesen"] += v[2] if len(v) > 2 else 1
                else:
                    x["runden"] += v[2] if len(v) > 2 else 1
                    x["aufgaben"] += v[1]
                    x["richtig"] += v[0]
        mz = self.meintag_zustand or {}
        return {"tage": self.nutzung.auszug(62), "apps": namen, "gutscheine": gutscheine,
                "woche": daten.lies_json(self._pfad("woche.json"), {}) or {},
                "lernen": {"tage": lernen, **{k: v for k, v in self.lernstand.kennzahlen(self.uhr()).items()
                                               if k in ("runden_gesamt", "lesen_gesamt", "lerntage_folge", "themen_stern", "themen_drei")}},
                "sterne": {"tage": dict(mz.get("sterne_tage") or {}), "getauscht": dict(mz.get("getauscht") or {}),
                           "listen": dict(mz.get("listen_tage") or {}), "konto": int(mz.get("sterne") or 0)}}

    # ------------------------------------------------------------ 4.2: Bilder für Retro-Spiele (Scraper)
    SCRAPER_NACHTS = (4, 0)          # jede Nacht um 4 Uhr nach neuen Spielen schauen (holt nur, was fehlt)

    def scraper_status(self):
        try:
            with open(self._pfad("scraper.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"laeuft": False, "start": None, "ende": None, "systeme": {}, "fehler": ""}

    def scraper_starten(self):
        if self.system.retropie_zustand()[0]:
            raise ValueError("RetroPie läuft gerade – bitte erst zur Startseite, dann noch einmal.")
        if self.scraper_status().get("laeuft") and time.time() - (self.scraper_status().get("start") or 0) < 3600:
            raise ValueError("Die Bilder werden gerade schon geholt.")
        if not self.system.scraper():
            raise ValueError("Der Scraper startet gerade nicht (Logs: journalctl -u fernsehfranzi-scraper).")
        log.info("Scraper gestartet.")
        return True

    def _scraper_nachts(self, jetzt, retro_laeuft):
        if retro_laeuft or (jetzt.hour, jetzt.minute) < self.SCRAPER_NACHTS or jetzt.hour > self.SCRAPER_NACHTS[0]:
            return
        if getattr(self, "_scraper_tag", None) == jetzt.date():
            return
        self._scraper_tag = jetzt.date()
        try:
            self.scraper_starten()
        except ValueError as fehler:
            log.info("Scraper nachts nicht gestartet: %s", fehler)

    # ------------------------------------------------------------ 4.1: Bluetooth (Eltern-Seite; das Kind koppelt nicht)
    BT_AKTIONEN = ("suchen", "koppeln", "verbinden", "trennen", "entfernen")
    BT_MAC = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}\Z")

    def bluetooth_liste(self):
        ok, aus = self.system.bluetooth("liste")
        if not ok:
            raise ValueError("Bluetooth antwortet nicht: %s" % aus.strip()[-200:])
        geraete = []
        for zeile in aus.splitlines():
            teile = (zeile.split("\t") + ["", "", "", ""])[:4]
            if self.BT_MAC.match(teile[0]):
                geraete.append({"mac": teile[0], "name": teile[1][:60] or teile[0], "verbunden": teile[2] == "ja",
                                "akku": int(teile[3]) if teile[3].isdigit() else None})
        return geraete

    def bluetooth_aktion(self, aktion, mac=""):
        if aktion not in self.BT_AKTIONEN:
            raise ValueError("Unbekannte Bluetooth-Aktion.")
        mac = str(mac or "").upper()
        if aktion != "suchen" and not self.BT_MAC.match(mac):
            raise ValueError("Ungültige Geräte-Adresse.")
        ok, aus = self.system.bluetooth(aktion, "" if aktion == "suchen" else mac)
        if aktion == "suchen":
            if not ok:
                raise ValueError("Suchen ging nicht: %s" % aus.strip()[-200:])
            gekoppelt = {g["mac"] for g in self.bluetooth_liste()}
            neu = []
            for zeile in aus.splitlines():
                teile = (zeile.split("\t") + [""])[:2]
                if self.BT_MAC.match(teile[0]) and teile[0] not in gekoppelt:
                    neu.append({"mac": teile[0], "name": teile[1][:60] or teile[0]})
            return {"gefunden": neu}
        if not ok:
            raise ValueError({"koppeln": "Koppeln ging nicht – ist das Gerät im Kopplungsmodus?",
                              "verbinden": "Verbinden ging nicht – ist das Gerät an?"}.get(aktion, "Das ging nicht.")
                             + " (%s)" % aus.strip()[-160:])
        log.info("Bluetooth: %s %s.", aktion, mac)
        return {"geraete": self.bluetooth_liste()}

    # ------------------------------------------------------------ 4.1: Sicherung (Eltern-Seite)
    def sicherung_erstellen(self):
        self.speichere_konto()
        self.familie.speichern(sofort=True)
        with self.lock:
            return sicherung_mod.erstellen(self.ordner, self.version, self.uhr().isoformat(timespec="seconds"))

    def sicherung_einspielen(self, roh):
        """Prüfen, alten Stand sichern, dann schreiben und den Server neu starten (systemd startet ihn wieder).
        Geschrieben wird erst kurz nach der Antwort an die Eltern-Seite, unter der Sperre und direkt vor dem Neustart -
        so kann der laufende Server die eingespielten Dateien nicht mehr überschreiben."""
        inhalt = sicherung_mod.pruefen(roh)
        zeit = self.uhr().isoformat(timespec="seconds")
        with self.lock:
            self.speichere_konto()
            self.familie.speichern(sofort=True)
            alt = sicherung_mod.eigene_sicherung(self.ordner, self.version, zeit)
        token = (self.einstellungen.get("telegram") or {}).get("token", "")

        def los():
            with self.lock:
                sicherung_mod.einspielen(self.ordner, inhalt, token)
                log.warning("Sicherung eingespielt (alter Stand: sicherungen/%s) - Server startet neu.", alt)
                self.prozess_neustart()
        threading.Timer(1.0, los).start()
        bilder = sum(1 for n in inhalt if n.startswith("zeichnungen/"))
        return "Sicherung wird eingespielt (%d Bilder). Der Fernseher lädt gleich neu. Alter Stand: %s" % (bilder, alt)

    def speichere_konto(self):
        self.nutzung.speichern()
        with self.lock:
            daten.schreibe_json(self._pfad("zeitkonto.json"), self.konto.zustand)
            self._zuletzt_gespeichert = self.monoton()

    # ------------------------------------------------------------ Ton
    def lautstaerke(self, richtung):
        """Lauter/leiser (GELB + Pfeile, Controller Back + Pfeile, Tastatur). Höchstwert stellen die Eltern ein.
        4.1: "stumm" schaltet den Ton aus und wieder an (Stumm-Taste der Tastatur)."""
        if richtung == "stumm":
            stumm = self.system.stumm_umschalten()
            if stumm is None:
                return None
            text = "🔇 Ton aus" if stumm else "🔊 Ton an"
            self.melde(text)
            self.auftrag("hinweis", text=text)
            if self.system.retropie_zustand()[0]:
                self.system.retroarch("SHOW_MSG " + text)
            return 0 if stumm else 1
        schritt = {"lauter": 5, "leiser": -5}.get(richtung)
        if schritt is None:
            raise ValueError("richtung muss lauter, leiser oder stumm sein.")
        hoechstens = int((self.einstellungen.get("ton") or {}).get("max", 100))
        wert = self.system.lautstaerke(schritt, hoechstens)
        if wert is None:
            return None
        text = "Lautstärke: %d %%" % wert + (" (höchste Stufe)" if wert >= hoechstens and schritt > 0 else "")
        self.melde(text)
        self.auftrag("hinweis", text=text)
        laeuft, _ = self.system.retropie_zustand()
        if laeuft:
            self.system.retroarch("SHOW_MSG " + text)
        return wert

    def ton_setzen(self, ziel):
        if ziel not in ("hdmi", "klinke", "kopfhoerer"):
            raise ValueError("ziel muss hdmi, klinke oder kopfhoerer sein")
        if ziel == "kopfhoerer" and not system_mod.waehle_ausgang(self.system.ton_ausgaenge(), "kopfhoerer"):
            raise ValueError("Kein Bluetooth-Kopfhörer verbunden.")
        ok, name = self.system.ton_setzen(ziel)
        if ok:
            self.system.bestaetigungston(name)
            with self.lock:
                self.ton = {"ziel": ziel, "nr": self.ton["nr"] + 1}
                if ziel != "kopfhoerer":              # gespeichert wird nur HDMI/Klinke (der Kopfhörer kommt und geht)
                    self.einstellungen["ton"] = dict(self.einstellungen.get("ton") or {}, ziel=ziel)
                    daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        return ok, name

    def kopfhoerer_pruefen(self):
        """4.3: Neu verbundener Bluetooth-Kopfhörer -> Ton dorthin; getrennt -> zurück auf die gespeicherte Wahl.
        Wählen die Eltern bei verbundenem Kopfhörer HDMI/Klinke, bleibt das so, bis er sich neu verbindet."""
        jetzt = system_mod.waehle_ausgang(self.system.ton_ausgaenge(), "kopfhoerer")
        neu = [s for s in jetzt if s not in self.kopfhoerer]
        weg = self.kopfhoerer and not jetzt
        self.kopfhoerer = jetzt
        automatisch = (self.einstellungen.get("ton") or {}).get("kopfhoerer_auto", True)
        if neu and automatisch and self.ton["ziel"] != "kopfhoerer":
            ok, _ = self.system.ton_setzen("kopfhoerer")
            if ok:
                with self.lock:
                    self.ton = {"ziel": "kopfhoerer", "nr": self.ton["nr"] + 1}
                log.info("Kopfhörer verbunden: %s", neu[0])
        elif weg and self.ton["ziel"] == "kopfhoerer":
            ziel = (self.einstellungen.get("ton") or {}).get("ziel") or "hdmi"
            ok, _ = self.system.ton_setzen(ziel)
            with self.lock:
                self.ton = {"ziel": ziel, "nr": self.ton["nr"] + 1}
            log.info("Kopfhörer getrennt - Ton zurück auf %s (%s).", ziel, "ok" if ok else "fehlgeschlagen")

    # ------------------------------------------------------------ Eltern
    def pin_gesetzt(self):
        return bool(self.pin_daten.get("hash"))

    def _pin_migrieren(self):
        """8.0.75: eine gemeinsame Sperre -> je eine für Fernseher und Heimnetz (idempotent, protokolliert)."""
        leer = {"fehler": 0, "gesperrt_bis": 0}
        alt = self.pin_daten.pop("sperre", None)
        if "sperre_tv" not in self.pin_daten:
            self.pin_daten["sperre_tv"] = dict(alt) if isinstance(alt, dict) else dict(leer)
            if alt is not None:
                log.info("8.0.75: PIN-Sperre getrennt (Fernseher übernimmt den bisherigen Stand, Heimnetz frei).")
        self.pin_daten.setdefault("sperre_lan", dict(leer))
        if alt is not None:
            daten.schreibe_json(self._pfad("pin.json"), self.pin_daten)

    def eltern_anmelden(self, pin, quelle="tv", von=""):
        """Rückgabe (token oder None, meldung). quelle: "tv" (Kiosk) oder "lan" (Eltern-Seite im Heimnetz)."""
        quelle = "lan" if quelle == "lan" else "tv"
        if not self.pin_gesetzt():
            return None, "Es ist noch keine PIN festgelegt."
        with self.lock:
            sperre = self.pin_sperren[quelle]
            rest = sperre.gesperrt_fuer(time.time())
            eintrag = dict(self.pin_daten["hash"])
        if rest:
            meldung = pin_mod.sperr_meldung(rest)
            log.warning("Eltern-Anmeldung (%s) abgewiesen: %s", quelle, meldung)
            return None, meldung
        stimmt = pin_mod.pin_stimmt(pin, eintrag)          # 8.0.75: der langsame Hash läuft außerhalb des Locks
        token = None
        with self.lock:
            ok, meldung = sperre.eintragen(stimmt, time.time())
            fehler, gesperrt = sperre.zustand.get("fehler", 0), bool(sperre.gesperrt_fuer(time.time()))
            if not ok:
                heute = self.uhr().date().isoformat()
                zaehler = self.pin_daten.get("fehler_heute") or {}
                if zaehler.get("datum") != heute:
                    zaehler = {"datum": heute}
                zaehler[quelle] = zaehler.get(quelle, 0) + 1
                self.pin_daten["fehler_heute"] = zaehler
            daten.schreibe_json(self._pfad("pin.json"), self.pin_daten)
            if ok:
                token = secrets.token_urlsafe(24)
                self.sitzungen[token] = self.monoton() + SITZUNG_S
        if not ok:
            log.warning("Eltern-Anmeldung (%s) abgewiesen: %s", quelle, meldung)
            self._pin_fehler_melden(quelle, fehler, gesperrt, von)
            return None, meldung
        log.info("Eltern angemeldet (%s).", "Fernseher" if quelle == "tv" else "Heimnetz")
        return token, ""

    def _pin_fehler_melden(self, quelle, fehler, gesperrt, von=""):
        """8.0.75: Ab dem 3. Fehlversuch (und bei jeder Sperre) die Eltern per Telegram benachrichtigen, höchstens alle 10 min."""
        if fehler < PIN_MELDEN_AB or not (fehler == PIN_MELDEN_AB or gesperrt):
            return
        jetzt = self.monoton()
        if quelle in self._pin_gemeldet and jetzt - self._pin_gemeldet[quelle] < PIN_MELDEN_PAUSE_S:
            return
        self._pin_gemeldet[quelle] = jetzt
        ort = "Am Fernseher" if quelle == "tv" else "Auf der Eltern-Seite im Heimnetz%s" % (" (Gerät %s)" % von if von else "")
        rest = self.pin_sperren[quelle].gesperrt_fuer(time.time())
        text = "🔐 %s wurde %d× eine falsche Eltern-PIN eingegeben (%s Uhr)." % (ort, fehler, self.uhr().strftime("%H:%M"))
        if rest:
            text += " Die Anmeldung dort ist jetzt %d Minuten gesperrt." % ((rest + 59) // 60)
        self.telegram.melde_eltern("pin", text)

    def pin_fehler_heute(self):
        z = self.pin_daten.get("fehler_heute") or {}
        if z.get("datum") != self.uhr().date().isoformat():
            return {"tv": 0, "lan": 0}
        return {q: int(z.get(q, 0)) for q in PIN_QUELLEN}

    def sitzung_neu(self):
        """8.0.79: Sitzung direkt nach dem Festlegen der ersten PIN am Fernseher (keine dritte Eingabe)."""
        token = secrets.token_urlsafe(24)
        with self.lock:
            self.sitzungen[token] = self.monoton() + SITZUNG_S
        return token

    def einrichtung_offen(self):
        return not (self.einstellungen.get("einrichtung") or {}).get("fertig")

    def eltern_qr(self):
        """8.0.79: QR-Code (SVG) für die Eltern-Seite am Handy - der Name im Heimnetz; nur, wenn sie an ist."""
        adressen = self.lan_adressen()
        if not adressen:
            raise ValueError("Die Eltern-Seite ist aus.")
        return qr.svg(adressen[0])

    def sitzung_gueltig(self, token):
        with self.lock:
            ablauf = self.sitzungen.get(token or "")
            if not ablauf or ablauf < self.monoton():
                self.sitzungen.pop(token or "", None)
                return False
            self.sitzungen[token] = self.monoton() + SITZUNG_S
            return True

    def abmelden(self, token):
        with self.lock:
            self.sitzungen.pop(token or "", None)

    def pin_festlegen(self, neu, alt=None, erster_start_am_tv=False):
        """Erste PIN nur am Fernseher (ohne alte), danach nur mit der alten PIN."""
        with self.lock:
            if self.pin_gesetzt():
                if not pin_mod.pin_stimmt(alt or "", self.pin_daten["hash"]):
                    return False, "Die alte PIN stimmt nicht."
            elif not erster_start_am_tv:
                return False, "Die erste PIN wird am Fernseher festgelegt."
            try:
                self.pin_daten["hash"] = pin_mod.hash_erzeugen(neu)
            except ValueError as fehler:
                return False, str(fehler)
            for sperre in self.pin_sperren.values():               # 8.0.75: neue PIN = beide Sperren frei
                sperre.zustand.update(fehler=0, gesperrt_bis=0)
            daten.schreibe_json(self._pfad("pin.json"), self.pin_daten)
            self.sitzungen.clear()
        log.info("Eltern-PIN festgelegt.")
        return True, "PIN gespeichert."

    def eltern_daten(self):
        jetzt = self.uhr()
        with self.lock:
            z = self.konto._tag(jetzt)
            einst = copy.deepcopy(self.einstellungen)
            if (einst.get("telegram") or {}).get("token"):
                einst["telegram"]["token"] = telegram_mod.VERSTECKT    # Token nie zurück an den Browser
            if (einst.get("metadaten") or {}).get("tmdb"):             # 8.0.25: TMDB-Schlüssel auch nicht
                einst["metadaten"]["tmdb"] = telegram_mod.VERSTECKT
            if isinstance(einst.get("telegram"), dict):              # 4.3: Kontakte mit allen Feldern (alte = Eltern)
                einst["telegram"]["chats"] = telegram_mod.einstellungen(einst["telegram"])["chats"]
            return {
                "wecker_naechster": self.wecker_naechster(),                      # 8.0.90
                "einrichtung_offen": self.einrichtung_offen(),                     # 8.0.79
                "pin_fehler_heute": self.pin_fehler_heute(),                       # 8.0.75
                "version": self.version,
                "telegram_unbekannt": list(self.telegram.unbekannt),
                "telegram_verlauf": self.telegram.verlauf_fuer_eltern(),
                "nachrichten_stand": dict(zip(("gesendet", "grenze"), self.telegram.zaehler_heute()), neu=self.telegram.freunde_ungelesen(),
                                          vip=self.telegram.vip_bis[11:16] if self.telegram.vip_aktiv() else ""),             # 8.0.26
                "ton_jetzt": self.ton["ziel"], "kopfhoerer": bool(self.kopfhoerer),
                "speicher": self.speicher_status(), "album": self.album_liste(),
                "telegram_meldungen": dict(telegram_mod.MELDUNG_ARTEN),
                "einstellungen": einst,
                "regeln": self._regeln(), "apps": copy.deepcopy(self.katalog),
                "spielzimmer": copy.deepcopy(self.spielzimmer()),           # 4.6: eingebaute Spiele und Kacheln
                "bundeslaender": ferien_mod.LAENDER, "ferien_bekannt_bis": ferien_mod.bekannt_bis(),
                "klaenge": klaenge_mod.liste(),                          # 5.2: Klang-Archiv
                "archiv": self.archiv(),                                                       # 6.9.41
                "hintergruende": self.hintergruende(),                                         # 6.9.42
                "bildschirm": self.bildschirm(),                                               # 6.9.47
                "erst_dann": self.erst_dann(),                                                 # 6.9.66
                "bildplaetze": self.bildplaetze(),                                             # 6.9.52
                "kachel_reihenfolge": self.einstellungen.get("kachel_reihenfolge") or {},
                "playlisten": self.playlisten_def(),
                "metadaten_stand": self.metadaten_stand(),                                     # 8.0.25
                "update": self.update_status(),                                                # 8.0.29
                "klang_arten": [{"id": a, "name": n, "symbol": y} for a, n, y in klaenge_mod.ARTEN],          # 6.9.40
                "klang_ereignisse": [{"id": e, "gruppe": g, "name": n, "art": a} for e, g, n, a in klaenge_mod.EREIGNISSE],
                "klang_pakete": {k: {"name": p["name"], "ereignisse": p["ereignisse"], "bedienung_laut": p["bedienung_laut"]}
                                 for k, p in klaenge_mod.PAKETE.items()},
                # 5.0: Designs, Wetter, Schule, Kinderwelten, Kinder-News (vollständig, mit Vorgaben)
                "design": dict(design_mod.einstellungen(einst.get("design")),
                               alle=[{"id": k, "name": n, "hell": h, "abends": sw if h else k} for k, n, h, sw in design_mod.DESIGNS],
                               alle_ansichten=[{"id": k, "name": n} for k, n in design_mod.ANSICHTEN],
                               ),
                "wetter": dict(wetter_mod.einstellungen(einst.get("wetter")), jetzt=self.wetter.fuer_tv()),
                "schule": dict(schule_mod.einstellungen(einst.get("schule")), eingerichtet=bool(self.klassenkiste_basis()),
                               stand=self.schule.fuer_tv()),
                "kinderwelten": kinderwelten_mod.einstellungen(einst.get("kinderwelten")),
                "news": self.news.fuer_eltern(),
                "meintag": meintag_mod.einstellungen(einst.get("meintag")),            # 6.2
                "meintag_heute": self.meintag_heute(jetzt),
                "meintag_verlauf": (meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date()).get("verlauf") or {}),   # 8.0.8
                "meintag_faecher": self._schulfaecher(),
                "franzi": franzi_mod.einstellungen(einst.get("franzi")),               # 6.9
                "franzi_besitz": list((self.franzi_zustand or {}).get("besitz") or []),  # 6.9.11: was Franzi schon hat
                "franzi_katalog": [{"id": k[0], "art": k[1], "name": k[2], "symbol": k[3], "preis": k[4], "start": k[5],
                                    "level": franzi_mod.NUR_LEVEL.get(k[0]), "tage": franzi_mod.MIN_TAGE.get(k[0]),
                                    "info": franzi_mod.ding_info(k[0])}                                  # 8.0.44
                                   for k in franzi_mod.KATALOG],
                "fragen": [{k: v for k, v in f.items() if k != "mono"} for f in self.fragen_liste()],      # 6.8.6                              # 6.3: Hilfe für den Ranzen-Check
                "lernwoche": self.lernstand.woche(jetzt),                                     # 8.0.54
                "heute": {"genutzt_min": z["genutzt_s"] // 60, "retropie_min": z["retropie_s"] // 60,
                          "apps_min": {k: v // 60 for k, v in z["app_s"].items()},
                          "bonus_min": z["bonus_min"], "ohne_limit": z["ohne_limit"],
                          "gaming_min": z["gaming_s"] // 60,
                          "gaming_rest_min": None if self.konto.gaming_rest_s(jetzt) is None
                          else self.konto.gaming_rest_s(jetzt) // 60,
                          "teile_rest_min": {t: (self.konto.teil_rest_s(jetzt, t) // 60 if self.konto.teil_rest_s(jetzt, t) is not None else None)
                                             for t in ("internet", "multimedia")},                        # 8.0.10
                          "rest_min": None if self.konto.rest_s(jetzt) is None
                          else self.konto.rest_s(jetzt) // 60,
                          "tagesart": zeitkonto.tagesart(jetzt.date(), self._regeln())},
                "woche": daten.lies_json(self._pfad("woche.json"), {}) or {},
                "gesperrt": self.gesperrt_anzeige(jetzt),
                "familie": self.familie.einstellungen(),
                "bass_tagebuch": self.familie.bass_tagebuch(jetzt.date()),
                "sticker": self.familie.album(),
                "lernen_heute_min": self.familie.zustand["lern_s"] // 60
                if self.familie.zustand["lern_datum"] == jetzt.date().isoformat() else 0,
                "lernstand": self.familie.lernstand(),
                "domains": daten.lies_json(self._pfad("domains.json"), {}) or {},
                "adressen": self.lan_adressen(),
                "zeichnungen_gesehen": self.familie.zustand["zeichnungen_gesehen"],
                "meldungen": list(reversed(self.familie.zustand["meldungen"][-10:])),
                "zeit_pruefen": bool(self.einstellungen.get("zeit_pruefen")),
                "gutscheine": self.gutscheine.liste(),
                "wecker": self.wecker(),
                "youtube": self.youtube(), "leistung": self.leistung(),                           # 8.0.19
                "sonder_bis": self.konto.zustand.get("sonder_bis") if self.konto.sonder_aktiv(jetzt) else None,
                "sperrzeiten_jetzt": [s["name"] for s, _ in zeitkonto.aktive_sperrzeiten(jetzt, self._regeln())],
            }

    def einstellungen_aendern(self, aenderungen):
        """Nur bekannte Felder mit passendem Typ. Zeitregeln werden vorher geprüft."""
        if not isinstance(aenderungen, dict):
            raise ValueError("Einstellungen müssen ein Objekt sein.")
        with self.lock:
            neu = copy.deepcopy(self.einstellungen)
            for feld, wert in aenderungen.items():
                typ = EINSTELLUNGEN_FELDER.get(feld)
                if typ is None or not isinstance(wert, typ):
                    raise ValueError("Unbekanntes oder falsches Feld: %s" % feld)
                neu[feld] = wert
            regeln = zeitkonto.neue_regeln(neu.get("zeit") or {})
            zeitkonto.pruefe_regeln(regeln)
            _pruefe_bass(neu.get("bass") or [])
            familie_mod.pruefe(neu.get("familie") or {})
            if "wecker" in neu:
                neu["wecker"] = wecker_mod.pruefe(neu["wecker"])
            fr = neu.get("fragen") or {}
            if set(fr) - {"aktiv", "zeit"} or not all(isinstance(fr.get(k, False), bool) for k in ("aktiv", "zeit")):
                raise ValueError("Mama/Papa fragen: nur an oder aus.")
            if "motivation" in neu:                                              # 8.0.65
                neu["motivation"] = motivation_mod.pruefe(neu["motivation"])
            br = neu.get("browser") or {}                                      # 8.0.47
            if set(br) - {"aktiv"} or not isinstance(br.get("aktiv", False), bool):
                raise ValueError("Internet am Fernseher: nur an oder aus.")
            hi = neu.get("hilfe") or {}
            if set(hi) - {"aktiv"} or not isinstance(hi.get("aktiv", False), bool):
                raise ValueError("Hilfe-Knopf: nur an oder aus.")
            if "youtube" in neu:
                youtube_mod.pruefe(neu["youtube"])
            _pruefe_inhalte(neu.get("inhalte") or {})
            _pruefe_startseite(neu.get("startseite") or {})
            klaenge_mod.pruefe_einstellungen(neu.get("klaenge") or {}, hoerbuch.pruefe_freigabe)    # 6.9.40: Ordner je Art, Ereignisse
            archiv_mod.pruefe(neu.get("archiv") or {}, hoerbuch.pruefe_freigabe)                    # 6.9.41: Archiv-Ordner
            up = neu.get("update") or {}                                                            # 8.0.29
            if set(up) - {"aktiv"} or not isinstance(up.get("aktiv", True), bool):
                raise ValueError("Update-Suche: an oder aus.")
            md = neu.get("metadaten") or {}                                                         # 8.0.25
            if set(md) - {"tmdb"} or not isinstance(md.get("tmdb", ""), str) or (md.get("tmdb") and not metadaten_mod.SCHLUESSEL.fullmatch(md["tmdb"])
                                                                                  and md["tmdb"] != telegram_mod.VERSTECKT):
                raise ValueError("TMDB-Schlüssel: 32 Zeichen (0-9, a-f) – der „API-Schlüssel (v3)“ aus den TMDB-Einstellungen.")
            if md.get("tmdb") == telegram_mod.VERSTECKT:
                neu["metadaten"] = dict(md, tmdb=self.tmdb_schluessel())
            pl = neu.get("playlisten", self.PLAYLISTEN_VORGABE)                                    # 8.0.17
            if not isinstance(pl, list) or len(pl) > self.PLAYLISTEN_MAX or len({p.get("id") for p in pl if isinstance(p, dict)}) != len(pl) or any(
                    not isinstance(p, dict) or set(p) - {"id", "name", "symbol"} or not isinstance(p.get("id"), str) or not re.fullmatch(r"[a-z0-9-]{1,20}", p["id"])
                    or not isinstance(p.get("name"), str) or not 1 <= len(p["name"].strip()) <= 30 or not isinstance(p.get("symbol", ""), str) or len(p.get("symbol", "")) > 8
                    for p in pl):
                raise ValueError("Playlisten: höchstens %d, je Name (bis 30 Zeichen) und Symbol." % self.PLAYLISTEN_MAX)
            kr = neu.get("kachel_reihenfolge") or {}                                                # 6.9.52
            if any(not isinstance(k, str) or len(k) > 20 or not isinstance(v, list) or len(v) > 100
                   or any(not isinstance(x, str) or len(x) > 64 for x in v) for k, v in kr.items()) or len(kr) > 12:
                raise ValueError("Reihenfolge der Kacheln: ungültige Angaben.")
            ed = neu.get("erst_dann") or {}                                                         # 6.9.66
            if set(ed) - {"aktiv", "lernen_min", "liste"} or not isinstance(ed.get("aktiv", False), bool) \
                    or not isinstance(ed.get("liste", True), bool) or ed.get("lernen_min", 15) not in self.ERST_DANN_LERNEN \
                    or isinstance(ed.get("lernen_min", 15), bool):
                raise ValueError("Erst-dann: an/aus, Lernminuten aus der Liste, Mein-Tag-Liste ja/nein.")
            ei = neu.get("einrichtung") or {}                                                       # 8.0.79
            if set(ei) - {"fertig"} or not isinstance(ei.get("fertig", False), bool):
                raise ValueError("Einrichtung: fertig ja oder nein.")
            cr = neu.get("chromium") or {}                                                          # 8.0.74
            if set(cr) - {"barrierefreiheit_aus", "aufloesung"} or not isinstance(cr.get("barrierefreiheit_aus", False), bool) \
                    or cr.get("aufloesung", "720p") not in ("720p", "1080p"):
                raise ValueError("Chromium: Barrierefreiheit an/aus, Auflösung 720p oder 1080p.")
            ea = neu.get("eltern_ansicht") or {}                                                    # 8.0.33
            if set(ea) - {"erweitert"} or not isinstance(ea.get("erweitert", False), bool):
                raise ValueError("Elternbereich: erweiterte Einstellungen nur an oder aus.")
            bs = neu.get("bildschirm") or {}                                                        # 6.9.47
            if set(bs) - {"schoner_min", "standby_min"} or bs.get("schoner_min", 5) not in self.SCHONER_WAHL \
                    or bs.get("standby_min", 0) not in self.STANDBY_WAHL or any(isinstance(v, bool) for v in bs.values()):
                raise ValueError("Bildschirmschoner/Standby: bitte eine der angebotenen Zeiten wählen.")
            for feld, pruefung in (("design", design_mod.pruefe), ("wetter", wetter_mod.pruefe), ("schule", schule_mod.pruefe),
                                   ("kinderwelten", kinderwelten_mod.pruefe), ("news", news_mod.pruefe),
                                   ("meintag", meintag_mod.pruefe), ("franzi", franzi_mod.pruefe)):
                if feld in aenderungen:
                    neu[feld] = pruefung(neu[feld])
            if "design" in aenderungen:                                    # 6.9.42: gewählte Bilder müssen da sein
                for name in neu["design"]["hintergruende"].values():
                    self.hintergrund_datei(name)
            if "telegram" in aenderungen:
                t = dict(neu["telegram"])
                if t.get("token") == telegram_mod.VERSTECKT:      # Eltern-Seite zeigt den Token nie - alten behalten
                    t["token"] = (self.einstellungen.get("telegram") or {}).get("token", "")
                neu["telegram"] = telegram_mod.pruefe(t)
            _pruefe_sticker_eigen(neu.get("sticker_eigen") or [])
            whitelist.sammle(self.katalog, (neu.get("whitelist") or {}).get("zusatz", []))
            sp = neu.get("speicher") or {}
            if set(sp) - {"limit_mb"} or not (isinstance(sp.get("limit_mb", SPEICHER_VORGABE_MB), int) and
                                                10 <= sp.get("limit_mb", SPEICHER_VORGABE_MB) <= 5000):
                raise ValueError("Speicherplatz: 10 bis 5000 MB.")
            fa = neu.get("fotoalbum") or {}
            if set(fa) - {"erlaubt", "ordner", "bildschirmschoner", "auswahl"} or not isinstance(fa.get("erlaubt", False), bool) \
                    or not isinstance(fa.get("bildschirmschoner", False), bool) or not isinstance(fa.get("auswahl", []), list):
                raise ValueError("Fotoalbum: unbekannte oder ungültige Felder.")
            if fa.get("ordner") and hoerbuch.pruefe_freigabe(fa["ordner"]):
                raise ValueError("Foto-Ordner " + hoerbuch.pruefe_freigabe(fa["ordner"]))
            _pruefe_spielzimmer(neu.get("spielzimmer") or {})
            hs = neu.get("handyspiele") or {}
            if set(hs) - {"aktiv", "port"} or not isinstance(hs.get("aktiv", False), bool) or \
                    not (isinstance(hs.get("port", HANDYSPIELE_PORT), int) and 1024 < hs.get("port", HANDYSPIELE_PORT) < 65536):
                raise ValueError("Handy-Spiele: aktiv (ja/nein) und port (1025-65535).")
            lan = neu.get("eltern_lan") or {}

            ton = neu.get("ton") or {}
            if "max" in ton and (not isinstance(ton["max"], int) or not 20 <= ton["max"] <= 100):
                raise ValueError("Höchstlautstärke: 20 bis 100 %.")
            if not isinstance(ton.get("kopfhoerer_auto", True), bool):
                raise ValueError("Kopfhörer automatisch: ja oder nein.")
            if ton.get("ziel") not in (None, "hdmi", "klinke"):
                raise ValueError("Ton: Fernseher oder Klinke.")
            if not isinstance(lan.get("aktiv", False), bool) or \
                    not (isinstance(lan.get("port", 8766), int) and 1024 < lan.get("port", 8766) < 65536):
                raise ValueError("eltern_lan: aktiv (true/false) und port (1025-65535).")
            if "zeit" in aenderungen:
                neu.pop("zeit_pruefen", None)        # die Eltern haben die Regeln angesehen
            self.einstellungen = neu
            self.konto.regeln = regeln
            daten.schreibe_json(self._pfad("einstellungen.json"), neu)
        log.info("Einstellungen geändert: %s", ", ".join(sorted(aenderungen)))
        if "telegram" in aenderungen:
            self.telegram.neu_starten()
        if "chromium" in aenderungen:                                     # 8.0.74: Schalter wirkt beim nächsten Chromium-Start
            self.auftrag("neu_starten")
        if {"whitelist", "bass", "familie", "youtube", "kinderwelten"} & set(aenderungen):
            self.richtlinie_aktualisieren()

    # ------------------------------------------------------------ Ferien des Bundeslandes (4.6)
    def ferien_eintragen(self, land, feiertage=True, auto=False):
        """Ferien (und Feiertage) des Landes ab heute eintragen; eigene Einträge bleiben, Vergangenes fällt weg."""
        if land not in ferien_mod.LAENDER:
            raise ValueError("Bitte zuerst das Bundesland wählen.")
        heute = self.uhr().date()
        with self.lock:
            zeit = copy.deepcopy(self.einstellungen.get("zeit") or {})
            vorher = {tuple(z) for z in zeit.get("ferien", [])}
            zeit["ferien"] = ferien_mod.zusammenfuehren(zeit.get("ferien", []),
                                                        ferien_mod.zeitraeume(land, heute, bool(feiertage)), heute)
            zeit.update(bundesland=land, ferien_feiertage=bool(feiertage), ferien_auto=bool(auto))
            self.einstellungen_aendern({"zeit": zeit})
            neu = len({tuple(z) for z in zeit["ferien"]} - vorher)
        return {"neu": neu, "ferien": zeit["ferien"], "bekannt_bis": ferien_mod.bekannt_bis(),
                "land": ferien_mod.LAENDER[land]}

    def ferien_auffrischen(self):
        """Mit „jedes Jahr automatisch“: beim Start und an jedem neuen Tag fehlende Ferien ergänzen (neue Schuljahre
        kommen mit den Updates). Ändert die Regeln still, ohne den Hinweis „Regeln prüfen“ zu löschen."""
        regeln = self._regeln()
        if not regeln.get("ferien_auto") or regeln.get("bundesland") not in ferien_mod.LAENDER:
            return
        heute = self.uhr().date()
        try:
            neu = ferien_mod.zusammenfuehren(regeln["ferien"], ferien_mod.zeitraeume(
                regeln["bundesland"], heute, regeln.get("ferien_feiertage", True)), heute)
        except (OSError, ValueError) as fehler:
            log.warning("Ferien automatisch: %s", fehler)
            return
        if neu == regeln["ferien"]:
            return
        with self.lock:
            zeit = dict(self.einstellungen.get("zeit") or {}, ferien=neu)
            self.einstellungen["zeit"] = zeit
            self.konto.regeln = zeitkonto.neue_regeln(zeit)
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        log.info("Ferien automatisch aufgefrischt (%d Zeiträume).", len(neu))

    def katalog_aendern(self, eintraege):
        geprueft = katalog_mod.pruefe_katalog(eintraege)   # wirft KatalogFehler
        with self.lock:
            self.katalog = geprueft
            daten.schreibe_json(self._pfad("apps.json"), geprueft)
        log.info("App-Katalog geändert (%d Einträge).", len(geprueft))
        self.richtlinie_aktualisieren()

    def bonus(self, art):
        with self.lock:
            if art == "ohne_limit":
                self.konto.heute_ohne_limit(self.uhr())
            else:
                self.konto.bonus(self.uhr(), int(art))
            self.speichere_konto()
        self.melde("Mama oder Papa haben dir mehr Zeit geschenkt!")

    def sperren(self, text):
        with self.lock:
            self.gesperrt = {"text": (text or "Der Fernseher macht jetzt Pause.")[:120]}
            self.einstellungen["gesperrt"] = self.gesperrt
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        self.zurueck()

    # ------------------------------------------------------------ 5.3: Wartungsmodus beim Ausliefern
    # make v3-deploy legt nach der zweiten Bestätigung wartung.json in den Datenordner ({"ab": …, "bis": …}, Unix-Zeit),
    # make v3-pruefen löscht sie, wenn alles grün ist. Bis "ab" läuft eine Vorwarnung (Countdown in der Ecke, damit das Kind
    # noch speichern kann), danach: Warnbildschirm über allem, keine Taste, kein Start. Sicherheit: höchstens bis "bis"
    # (der Deploy setzt 45 Minuten), danach gilt die Datei nicht mehr.
    WARTUNG_MAX_S = 2 * 3600
    WARTUNG_VORWARNUNG_MAX_S = 60

    def wartung(self):
        """None, {"vorwarnung_s": …} (läuft noch, nichts gesperrt) oder {"rest_s": …} (gesperrt). Liest die Datei
        höchstens alle 2 Sekunden."""
        jetzt = time.time()
        if jetzt - getattr(self, "_wartung_gelesen", 0) >= 2:
            self._wartung_gelesen = jetzt
            roh = daten.lies_json(self._pfad("wartung.json"), None)
            roh = roh if isinstance(roh, dict) else {}
            bis, ab = roh.get("bis"), roh.get("ab")
            self._wartung_bis = min(float(bis), jetzt + self.WARTUNG_MAX_S) if isinstance(bis, (int, float)) else None
            self._wartung_ab = min(float(ab), jetzt + self.WARTUNG_VORWARNUNG_MAX_S) if isinstance(ab, (int, float)) else None
        bis, ab = getattr(self, "_wartung_bis", None), getattr(self, "_wartung_ab", None)
        if not bis or jetzt >= bis:
            self._wartung_gemeldet = False
            return None
        if ab and jetzt < ab:
            if not getattr(self, "_wartung_gemeldet", False):          # einmal: auch im Retro-Spiel ankündigen
                self._wartung_gemeldet = True
                text = "Gleich kommt ein Update - jetzt schnell speichern!"
                self.melde(text)
                self.auftrag("hinweis", text=text)                     # auch über Plex und Webseiten
                try:
                    if self.system.retropie_zustand()[0]:
                        self.system.retroarch("SHOW_MSG " + text)
                except Exception:   # noqa: BLE001 - die Vorwarnung darf nichts stören
                    log.exception("Vorwarnung")
            return {"vorwarnung_s": int(ab - jetzt) + 1}
        return {"rest_s": int(bis - jetzt)}

    # ------------------------------------------------------------ 5.3: Nachricht von der Eltern-Seite mit Absender
    def eltern_nachricht(self, text, von=None):
        """von = Chat-Nummer eines Eltern-Kontakts aus Telegram: dann steht dessen Symbol und Name am Fernseher und es
        klingt sein Klang. Ohne Absender wie bisher „Nachricht von Mama oder Papa“ mit dem Klang für Eltern-Nachrichten."""
        if von == "franzi":                                  # 8.0.4: Nachricht „von Franzi“ (spielerisch, z. B. Erinnerungen)
            return self.familie.nachricht(text, quelle="Franzi", bleibt=True, symbol="📺",
                                          klang=self.familie.einstellungen().get("klang_nachricht"), wecken=True)
        if von not in (None, ""):
            kontakt = next((c for c in self.telegram.einstellungen()["chats"] if c["id"] == von and c["eltern"]), None)
            if not kontakt:
                raise ValueError("Unbekannter Absender.")
            return self.familie.nachricht(text, quelle=kontakt["name"], bleibt=True, symbol=kontakt["symbol"],
                                          klang=kontakt.get("klang") or self.familie.einstellungen().get("klang_nachricht"), wecken=True)
        return self.familie.nachricht(text, bleibt=True, klang=self.familie.einstellungen().get("klang_nachricht"), wecken=True)

    # ------------------------------------------------------------ 5.2: Klang am Fernseher probehören
    def klang_testen(self, klang):
        if klang not in klaenge_mod.ARCHIV and not klaenge_mod.eigen_pfad(klang):
            raise ValueError("Unbekannter Klang.")
        self.klang_spielen(klang, warten=True)

    # ------------------------------------------------------------ 6.0: eigene Klänge aus einem Ordner der Eltern
    KLANG_MAX_BYTES = 50 * 1024 * 1024        # 6.8.11: lange eigene Klänge erlaubt (vorher 4 MB)

    def klaenge_ordner(self, art=None):
        """Freigabe-Link des allgemeinen Klang-Ordners oder (6.9.40) des Ordners einer Art."""
        kl = klaenge_mod.einstellungen(self.einstellungen.get("klaenge"))
        return kl["ordner_arten"].get(art, "") if art else kl["ordner"]

    def klaenge_eigen(self, art=None):
        """[{id, name}] der Audiodateien im Klang-Ordner (oberste Ebene); 6.9.40: art = Ordner einer Art."""
        if art and art not in klaenge_mod.ART_IDS:
            raise ValueError("Unbekannte Klang-Art.")
        link = self.klaenge_ordner(art)
        if not link:
            return []
        try:
            titel = hoerbuch.liste(link, "")["titel"]
        except hoerbuch.HoerbuchFehler as fehler:
            raise ValueError("Der Klang-Ordner ist gerade nicht erreichbar (%s)." % fehler) from None
        vorne = ("eigen@%s:" % art) if art else klaenge_mod.EIGEN
        aus = [{"id": vorne + t["pfad"], "name": t["name"].rsplit(".", 1)[0]} for t in titel
               if t["name"].lower().endswith(klaenge_mod.EIGEN_ENDUNGEN)]
        if art == "timer":                                  # 8.0.119: Routine-Lieder - Unterordner = Kategorie (eine Ebene)
            try:
                for o in hoerbuch.liste(link, "")["ordner"][:30]:
                    aus += [{"id": vorne + t["pfad"], "name": "%s · %s" % (o["name"], t["name"].rsplit(".", 1)[0])}
                            for t in hoerbuch.liste(link, o["pfad"])["titel"] if t["name"].lower().endswith(klaenge_mod.EIGEN_ENDUNGEN)]
            except hoerbuch.HoerbuchFehler:
                pass
        return aus[:300]

    def klang_eigen_adresse(self, klang):
        pfad = klaenge_mod.eigen_pfad(klang)
        link = self.klaenge_ordner(klaenge_mod.eigen_art(klang))
        if not pfad or not link:
            raise ValueError("Unbekannter Klang.")
        return hoerbuch.datei_adresse(link, pfad, endungen=klaenge_mod.EIGEN_ENDUNGEN)

    def _eigene_klangdatei(self, klang):
        """Lokale Kopie eines eigenen Klangs (einmal heruntergeladen, höchstens 50 MB)."""
        import hashlib
        adresse = self.klang_eigen_adresse(klang)
        endung = os.path.splitext(klaenge_mod.eigen_pfad(klang))[1].lower()
        ordner = self._pfad("klang-cache")
        os.makedirs(ordner, exist_ok=True)
        pfad = os.path.join(ordner, hashlib.sha1(adresse.encode()).hexdigest()[:20] + endung)
        if not os.path.exists(pfad):
            with urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "FernsehFranzi"}), timeout=60) as a:
                inhalt = a.read(self.KLANG_MAX_BYTES + 1)
            if len(inhalt) > self.KLANG_MAX_BYTES:
                raise ValueError("Der Klang ist zu groß (höchstens 50 MB).")
            with open(pfad + ".neu", "wb") as f:
                f.write(inhalt)
            os.replace(pfad + ".neu", pfad)
        return pfad

    def klang_spielen(self, klang, warten=False):
        """Klang aus dem Archiv oder eigener Klang; geht ein eigener nicht, kommt der Gong.
        6.9.40: ohne eigenen Klang gilt der Klang, den die Eltern für „Meldungen“ gewählt haben."""
        if not klang:
            klang = klaenge_mod.einstellungen(self.einstellungen.get("klaenge"))["ereignisse"]["meldung"] or None
        if not klaenge_mod.eigen_pfad(klang):
            self.system.gong(klang)
            return

        def lauf():
            try:
                self.system.gong_datei(self._eigene_klangdatei(klang))
            except (OSError, ValueError) as fehler:
                log.warning("Eigener Klang %s: %s", klang, fehler)
                self.system.gong()
                if warten:
                    raise ValueError(str(fehler)) from None
        if warten:
            lauf()
        else:
            threading.Thread(target=lauf, daemon=True, name="klang").start()

    # ------------------------------------------------------------ 5.1: Auszeit = Sperre mit Countdown
    AUSZEIT_MAX_MIN = 240

    def auszeit(self, minuten):
        """Alles gesperrt, am Fernseher nur ein Countdown; danach von selbst wieder frei. Erneut aufgerufen verlängert sie
        sich (bei laufender Auszeit ab dem bisherigen Ende)."""
        if isinstance(minuten, bool) or not isinstance(minuten, int) or not 1 <= minuten <= self.AUSZEIT_MAX_MIN:
            raise ValueError("Auszeit: 1 bis %d Minuten." % self.AUSZEIT_MAX_MIN)
        jetzt = self.uhr().replace(microsecond=0)
        with self.lock:
            alt = self.auszeit_bis()
            start = alt if alt and alt > jetzt else jetzt
            bis = min(start + timedelta(minutes=minuten), jetzt + timedelta(minutes=self.AUSZEIT_MAX_MIN))
            neu = not self.gesperrt
            self.gesperrt = {"text": "Auszeit – gleich geht es weiter.", "auszeit": True, "bis": bis.isoformat()}
            self.einstellungen["gesperrt"] = self.gesperrt
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        log.info("Auszeit bis %s", bis.strftime("%H:%M:%S"))
        if neu:
            self.zurueck()
        return {"bis": bis.strftime("%H:%M"), "rest_s": int((bis - jetzt).total_seconds())}

    def auszeit_bis(self):
        g = self.gesperrt or {}
        if not g.get("auszeit"):
            return None
        try:
            return datetime.fromisoformat(g["bis"])
        except (KeyError, TypeError, ValueError):
            return None

    def _auszeit_takt(self, jetzt):
        bis = self.auszeit_bis()
        if bis and jetzt >= bis:
            log.info("Auszeit vorbei.")
            self.entsperren("Die Auszeit ist vorbei – weiter geht's!")

    def gesperrt_anzeige(self, jetzt=None):
        """Für Startseite und Eltern-Seite: Sperre mit der Restzeit einer Auszeit in Sekunden."""
        if not self.gesperrt:
            return None
        bis = self.auszeit_bis()
        if not bis:
            return dict(self.gesperrt)
        rest = max(0, int((bis - (jetzt or self.uhr())).total_seconds()))
        return dict(self.gesperrt, rest_s=rest, bis_uhr=bis.strftime("%H:%M"))

    def entsperren(self, meldung="Der Fernseher ist wieder frei."):
        with self.lock:
            self.gesperrt = None
            self.einstellungen.pop("gesperrt", None)
            daten.schreibe_json(self._pfad("einstellungen.json"), self.einstellungen)
        self.melde(meldung)

    def richtlinie_aktualisieren(self):
        """Browser-Whitelist (Kap. 12, zweite Schicht) an Chromium geben: Wunschliste schreiben,
        root-Helfer prüft und setzt sie als Richtlinie. Startadressen der Web-Apps sind immer erlaubt."""
        from urllib.parse import urlsplit
        with self.lock:
            w = self.einstellungen.get("whitelist") or {}
            domains = whitelist.sammle(self.katalog, w.get("zusatz", []))
            starts = [app.get("start", "") for app in self.katalog if app.get("typ") == "web"]
            links = list(self._bass_links())
            for adresse in starts + links:
                host = urlsplit(adresse).hostname
                if host and host not in domains:
                    domains.append(host)
            domains += [d for d in UG_DOMAINS if d not in domains]
            kw = kinderwelten_mod.einstellungen(self.einstellungen.get("kinderwelten"))
            if kw["aktiv"] and kw["spiele"] and kinderwelten_mod.SPIELE_HOST not in domains:   # 8.0.52
                domains.append(kinderwelten_mod.SPIELE_HOST)
            youtube_bereich = any(a.get("typ") == "youtube" and a.get("aktiv", True) for a in self.katalog)
            if youtube_bereich or any(youtube_player(l) != l for l in links):
                domains += [d for d in YOUTUBE_DOMAINS if d not in domains]
            daten.schreibe_json(self._pfad("whitelist-richtlinie.json"),
                                {"aktiv": bool(w.get("browser_sperre", True)), "domains": domains})
        return self.system.richtlinie()

    def whitelist_export(self, format_):
        domains = whitelist.sammle(self.katalog, (self.einstellungen.get("whitelist") or {}).get("zusatz", []))
        if format_ == "pihole":
            return whitelist.export_pihole(domains)
        if format_ == "fritzbox":
            return whitelist.export_fritzbox(domains)
        return "\n".join(domains) + "\n"

    def woche_fortschreiben(self):
        """Einmal pro Tag: gestrige Nutzung in die Wochenübersicht (7 Tage)."""
        with self.lock:
            z = self.konto.zustand
            if not z.get("datum"):
                return
            woche = daten.lies_json(self._pfad("woche.json"), {}) or {}
            woche[z["datum"]] = {"genutzt_min": z.get("genutzt_s", 0) // 60,
                                 "retropie_min": z.get("retropie_s", 0) // 60}
            for alt in sorted(woche)[:-7]:
                del woche[alt]
            daten.schreibe_json(self._pfad("woche.json"), woche)


# YouTube (Bass-Songs): als reinen Player öffnen - ohne Kommentare, Empfehlungen, Werbe-Seite; leichter für den Pi 3.
YOUTUBE_ID = re.compile(r"^(?:https?://)?(?:www\.|m\.)?(?:youtube\.com/watch\?(?:.*&)?v=|youtu\.be/)([A-Za-z0-9_-]{11})")
# Ohne diese Hosts bleibt der Player bei aktiver Browser-Whitelist schwarz (Video-Server, Bilder, Skripte).
# 3.5: Song-Suche der Musik-Akademie (Akkorde/Tabs) - nur diese Seite, nur aus der Akademie heraus
UG_DOMAINS = ["www.ultimate-guitar.com", "ultimate-guitar.com", "tabs.ultimate-guitar.com"]
UG_SUCHE = "https://www.ultimate-guitar.com/search.php?search_type=title&value=%s"
YOUTUBE_DOMAINS = ["www.youtube-nocookie.com", "www.youtube.com", "youtube.com", "googlevideo.com", "ytimg.com",
                   "ggpht.com", "gstatic.com", "googleapis.com"]


def youtube_player(url):
    treffer = YOUTUBE_ID.match(url or "")
    if not treffer:
        return url
    return "https://www.youtube-nocookie.com/embed/%s?autoplay=1&rel=0&modestbranding=1&playsinline=1" % treffer.group(1)


def _gleicher_ursprung(url, start):
    from urllib.parse import urlsplit
    a, b = urlsplit(url), urlsplit(start)
    return (a.scheme, a.hostname, a.port) == (b.scheme, b.hostname, b.port)


def _pruefe_bass(songs):
    from urllib.parse import urlsplit
    if len(songs) > BASS_MAX:
        raise ValueError("Höchstens %d Bass-Songs." % BASS_MAX)
    for nr, song in enumerate(songs, 1):
        if not isinstance(song, dict) or not str(song.get("titel", "")).strip():
            raise ValueError("Bass-Song %d: Titel fehlt." % nr)
        if len(song["titel"]) > 80:
            raise ValueError("Bass-Song %d: Titel zu lang." % nr)
        for art in BASS_ARTEN:
            adresse = song.get(art, "")
            if adresse and (not isinstance(adresse, str) or urlsplit(adresse).scheme not in ("http", "https")
                            or not urlsplit(adresse).hostname):
                raise ValueError("Bass-Song %d (%s): keine gültige http(s)-Adresse." % (nr, song["titel"]))
        unbekannt = set(song) - {"titel"} - set(BASS_ARTEN)
        if unbekannt:
            raise ValueError("Bass-Song %d: unbekannte Felder %s." % (nr, ", ".join(sorted(unbekannt))))


def _text(wert, wo, laenge=120):
    if not isinstance(wert, str) or not wert.strip() or len(wert) > laenge:
        raise ValueError("%s: Text fehlt oder ist länger als %d Zeichen." % (wo, laenge))


def _pruefe_inhalte(inhalte):
    """3.5: eigene Witze und Quizfragen der Eltern."""
    if not isinstance(inhalte, dict) or set(inhalte) - {"witze", "quiz", "klasse", "englisch"}:
        raise ValueError("Inhalte: unbekannte Felder.")
    if inhalte.get("klasse", 0) not in (0, 1, 2, 3, 4) or isinstance(inhalte.get("klasse", 0), bool):     # 8.0.22
        raise ValueError("Lernen: Klasse 1 bis 4 (oder keine).")
    englisch = inhalte.get("englisch", [])                         # 8.0.98: Wortlisten aus der Schule
    if not isinstance(englisch, list) or len(englisch) > 300:
        raise ValueError("Englisch: höchstens 300 Wörter.")
    for nr, w in enumerate(englisch, 1):
        if not isinstance(w, dict) or set(w) - {"en", "de"}:
            raise ValueError("Englisch-Wort %d: unbekannte Felder." % nr)
        _text(w.get("en"), "Englisch-Wort %d" % nr, 40)
        _text(w.get("de"), "Englisch-Wort %d (Deutsch)" % nr, 40)
    witze, quiz = inhalte.get("witze", []), inhalte.get("quiz", [])
    if not isinstance(witze, list) or not isinstance(quiz, list) or len(witze) > 200 or len(quiz) > 200:
        raise ValueError("Höchstens 200 Witze und 200 Quizfragen.")
    for nr, w in enumerate(witze, 1):
        if isinstance(w, dict) and "zeilen" in w:                  # 6.8.8: mehrzeilig, Zeile für Zeile am Fernseher
            if set(w) - {"zeilen"} or not isinstance(w["zeilen"], list) or not 1 <= len(w["zeilen"]) <= 10:
                raise ValueError("Witz %d: 1 bis 10 Zeilen." % nr)
            for z in w["zeilen"]:
                _text(z, "Witz %d" % nr, 200)
            continue
        if not isinstance(w, dict) or set(w) - {"frage", "pointe"}:
            raise ValueError("Witz %d: unbekannte Felder." % nr)
        _text(w.get("frage"), "Witz %d" % nr)
        _text(w.get("pointe"), "Witz %d (Pointe)" % nr)
    for nr, q in enumerate(quiz, 1):
        if not isinstance(q, dict) or set(q) - {"frage", "richtig", "falsch"}:
            raise ValueError("Quizfrage %d: unbekannte Felder." % nr)
        _text(q.get("frage"), "Quizfrage %d" % nr)
        _text(q.get("richtig"), "Quizfrage %d (richtig)" % nr, 60)
        falsch = q.get("falsch")
        if not isinstance(falsch, list) or len(falsch) != 3:
            raise ValueError("Quizfrage %d: genau drei falsche Antworten." % nr)
        for f in falsch:
            _text(f, "Quizfrage %d (falsch)" % nr, 60)


def _pruefe_sticker_eigen(sticker):
    """3.5: eigene Sticker der Eltern (vergeben von Hand auf der Eltern-Seite)."""
    if not isinstance(sticker, list) or len(sticker) > 30:
        raise ValueError("Höchstens 30 eigene Sticker.")
    ids = set()
    for nr, s in enumerate(sticker, 1):
        if not isinstance(s, dict) or set(s) - {"id", "name", "symbol", "bedingung"}:
            raise ValueError("Sticker %d: unbekannte Felder." % nr)
        if not re.fullmatch(r"eigen-[a-z0-9]{1,12}", str(s.get("id", ""))) or s["id"] in ids:
            raise ValueError("Sticker %d: ungültige Kennung." % nr)
        ids.add(s["id"])
        _text(s.get("name"), "Sticker %d" % nr, 30)
        _text(s.get("symbol"), "Sticker %d (Symbol)" % nr, 8)
        if s.get("bedingung"):
            _text(s["bedingung"], "Sticker %d (wofür)" % nr, 80)


THEMEN = design_mod.KENNUNGEN                # 5.0: helle und dunkle Designs (vorher nur dunkle Hintergründe)


def _karaoke_marken(marken):
    """4.6.1: Zeitmarken der Klassenkiste (Sekunde je gesungener Zeile, null = ohne Marke) - nur Zahlen oder null."""
    if not isinstance(marken, list) or not 0 < len(marken) <= 2000:
        return None
    aus = [round(float(m), 2) if isinstance(m, (int, float)) and not isinstance(m, bool) and 0 <= m < 36000 else None
           for m in marken]
    return aus if any(m is not None for m in aus) else None


SPIELZIMMER_FELDER = {"aktiv", "zeit", "limit_min", "sperr_erlaubt", "bewegung", "erst_lernen"}   # 8.0.64: erst_lernen


def erst_lernen(app):
    """8.0.64: Gilt Erst-dann für diese App? Eigener Schalter der Eltern, sonst wie bisher: alles mit Gaming-Zeit.
    Lern-Apps sind nie gesperrt (sonst könnte man nie lernen)."""
    app = app or {}
    if app.get("lernen"):
        return False
    return app["erst_lernen"] if isinstance(app.get("erst_lernen"), bool) else zeitkonto.ist_gaming(app)


def _pruefe_spielzimmer(eigen):
    """4.6: Einstellungen der Eltern zu den eingebauten Spielen und Kacheln - dieselben Regeln wie im App-Katalog."""
    ids = {e["id"]: e for e in SPIELZIMMER}
    for app_id, werte in eigen.items():
        if app_id not in ids:
            raise ValueError("Unbekanntes Spiel: %s" % app_id)
        if not isinstance(werte, dict) or set(werte) - SPIELZIMMER_FELDER:
            raise ValueError("%s: nur %s." % (ids[app_id]["name"], ", ".join(sorted(SPIELZIMMER_FELDER))))
        probe = dict(ids[app_id], typ="web", start="", **werte)
        fehler = katalog_mod._pruefe_eintrag(probe, 1)
        if fehler:
            raise ValueError(fehler[0].replace("App '%s'" % app_id, ids[app_id]["name"]))


def _pruefe_startseite(st):
    """4.0: vom Kind gestaltet - Lieblinge (App-Kennungen) und Hintergrund."""
    if not isinstance(st, dict) or set(st) - {"lieblinge", "thema", "ansicht"}:
        raise ValueError("Startseite: unbekannte Felder.")
    lieblinge = st.get("lieblinge", [])
    if not isinstance(lieblinge, list) or len(lieblinge) > 12 or not all(
            isinstance(x, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", x) for x in lieblinge):
        raise ValueError("Startseite: höchstens 12 Lieblinge.")
    if design_mod.neu(st.get("thema", "huegel")) not in THEMEN:
        raise ValueError("Startseite: unbekanntes Design.")
    if st.get("ansicht", "konsole") not in design_mod.ANSICHT_IDS:
        raise ValueError("Startseite: unbekannte Ansicht.")

