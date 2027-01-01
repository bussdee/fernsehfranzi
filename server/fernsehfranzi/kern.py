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

from . import profile as profile_mod, rechte  # noqa: E402  (v9: Personen-Profile, Rechte)
from . import zeittausch as zeittausch_mod
from . import fit as fit_mod, jahrbuch as jahrbuch_mod, schatzkiste as schatzkiste_mod, tournee as tournee_mod  # noqa: E402  (9.3)
from . import kurzzeit as kurzzeit_mod  # noqa: E402  (9.3)
from . import abenteuer as abenteuer_mod, belohnungen as belohnungen_mod, kk_waechter as kk_waechter_mod, sparziel as sparziel_mod, sprachantwort as sprachantwort_mod, sprachmusik as sprachmusik_mod, musikshop as musikshop_mod, retroshop as retroshop_mod, laden as laden_mod  # noqa: E402  (9.0.6)
from . import lernstand as lernstand_mod  # noqa: E402  (8.0.54)
from . import huepfen_level as huepfen_mod  # noqa: E402  (8.0.104)
from . import huepfen_sets as hsets_mod  # noqa: E402  (8.0.125)
from . import huepfen_figuren as hfig_mod  # noqa: E402  (8.0.127)
from . import lieder as lieder_mod  # noqa: E402  (8.0.129)
from . import hoeren as hoeren_mod  # noqa: E402  (8.0.286)
from . import kalender as kalender_mod  # noqa: E402  (8.0.289)
from . import stimme as stimme_mod  # noqa: E402  (8.0.292)
from . import post as post_mod  # noqa: E402  (8.0.304)
from . import liederbuch as liederbuch_mod  # noqa: E402  (8.0.294)
from . import auftritte as auftritte_mod  # noqa: E402  (8.0.295)
from . import sprechen as sprechen_mod  # noqa: E402  (8.0.263)
from . import bass_lernen  # noqa: E402  (8.0.173)
from . import hardware as hardware_mod  # noqa: E402  (8.0.186)
from . import bass_linien as bass_linien_mod  # noqa: E402  (8.0.192)
from . import band_songs as band_songs_mod  # noqa: E402  (8.0.281)
from . import sichten as sichten_mod  # noqa: E402  (v9: ruhende Profile)
from . import mein_plan as mein_plan_mod  # noqa: E402  (v9: Mein Tag, eigene Listen)
from . import briefkasten as briefkasten_mod  # noqa: E402  (v9: ein Postfach für alles)
from . import eingang as eingang_mod  # noqa: E402  (v9: Nachrichten-Eingang)
from . import diamanten as diamanten_mod  # noqa: E402  (v9: Diamanten-Konto)
from . import motivation as motivation_mod  # noqa: E402  (8.0.65)
from . import lernen as lernen_mod, lernen_anschluss as lernen_anschluss_mod  # noqa: E402  (v9: Lernort)
from . import laerm as laerm_mod  # noqa: E402  (8.0.123)
from . import tls as tls_mod  # noqa: E402  (8.0.141)
from . import fernbedienung as fb_mod  # noqa: E402  (8.0.312)
from . import drucken as drucken_mod  # noqa: E402  (9.0.4)
from . import tablett as tablett_mod  # noqa: E402  (9.0.4)
from . import verdienen as verdienen_mod  # noqa: E402  (9.0.4)
from . import meintag_verwaltung as meintag_verwaltung_mod  # noqa: E402  (Block 4)
from . import meintag_blick as meintag_blick_mod  # noqa: E402  (v9)
from . import spielraum as spielraum_mod  # noqa: E402  (Block 4)
from . import medienarchiv as medienarchiv_mod  # noqa: E402  (Block 4)
from . import franzi_welt as franzi_welt_mod  # noqa: E402  (Block 4)
from . import huepfen_baukasten as huepfen_baukasten_mod  # noqa: E402  (Block 4)
from . import weckerverwaltung as weckerverwaltung_mod  # noqa: E402  (Block 4)
from . import programme as programme_mod  # noqa: E402  (8.0.245)
from . import youtube_fenster as youtube_fenster_mod  # noqa: E402  (v9)
from . import videothek as videothek_mod, videothek_regeln as videothek_regeln_mod  # noqa: E402  (v9)
from . import retro_welt as retro_welt_mod  # noqa: E402  (8.1: Retro-Bereich)
from . import musikstudio as musikstudio_mod  # noqa: E402  (8.1)
from . import tonstudio as tonstudio_mod  # noqa: E402  (v9: Bibliothek, Mehrspur, Üben)
from . import wochenkonto as wochenkonto_mod  # noqa: E402  (v9)
from . import einblick as einblick_mod  # noqa: E402  (v9)
from . import vereinbarung as vereinbarung_mod  # noqa: E402  (v9)
from . import jugend as jugend_mod  # noqa: E402  (v9: sachliche Fassung ab „jugend“)
from . import aufraeumen as aufraeumen_mod  # noqa: E402  (8.1: entfernte und zusammengelegte Kacheln)
from . import update as update_mod, metadaten as metadaten_mod, sprueche as sprueche_mod, archiv as archiv_mod, bilder as bilder_mod, bildersatz as bildersatz_mod, daten, franzi as franzi_mod, design as design_mod, klaenge as klaenge_mod, meintag as meintag_mod, kinderwelten as kinderwelten_mod, fabrikspiele as fabrikspiele_mod, radar as radar_mod, news as news_mod, schule as schule_mod, klassenkiste as klassenkiste_mod, wetter as wetter_mod, ferien as ferien_mod, qr, raum as raum_mod, system as system_mod, sicherung as sicherung_mod, telegram as telegram_mod, familie as familie_mod, gutschein as gutschein_mod, hoerbuch, nutzung as nutzung_mod, katalog as katalog_mod, wecker as wecker_mod, youtube as youtube_mod, pin as pin_mod, whitelist, zeitkonto

log = logging.getLogger("fernsehfranzi.hub")

TICK_S = 5
KOPFHOERER_S = 15                      # 4.3: so oft wird nach einem Bluetooth-Kopfhörer geschaut (8.0.80: 15 statt 5 s - jeder pactl-Aufruf stört den Ton kurz)
SPEICHERN_S = 30
LEERLAUF_S = 180            # ohne Eingabe zählt nichts
WARN_SPERRE_MIN = (1, 5, 10)   # Hinweise vor Beginn einer Sperrzeit (kleinste zuerst prüfen: nur einer je Takt)
INTERNET_LEERLAUF_S = 600   # im Internet nach 10 min ohne Eingabe zurück zur Startseite
SITZUNG_S = 60 * 60         # Eltern-Sitzung läuft ohne Aktion ab (8.0.190: ab Werk 60 statt 15 min, einstellbar)
START_URL = "http://127.0.0.1:%s/" % os.environ.get("FF_TESTPORT", "8765")   # 8.0.51: Tests laufen parallel auf eigenen Ports

# Spielzimmer-Spiele gehören zum Katalog wie Apps (Zeitkonto: Malen zählt nicht).
SPIELZIMMER = [
    {"id": "spiel-memory", "name": "Memory", "zeit": "gaming"},
    {"id": "spiel-vier", "name": "Vier in einer Reihe", "zeit": "gaming"},      # 8.0.220: Brettspiel
    {"id": "spiel-puzzle", "name": "Schiebe-Puzzle", "zeit": "gaming"},          # 8.0.221: Denkspiel mit eigenen Bildern
    {"id": "spiel-garten", "name": "Franzis Garten", "zeit": "gaming"},     # 8.0.235: Gartenspiel in echter Zeit
    {"id": "spiel-keks", "name": "Keks-Wache", "zeit": "gaming"},           # 8.0.236: Tower Defense für Kinder
    {"id": "spiel-zauberstift", "name": "Der Zauberstift", "zeit": "gaming"},           # 9.2: Linien malen, Rätsel lösen (Stift)
    {"id": "spiel-insel", "name": "Franzis Inselreise", "zeit": "gaming"},              # 9.2: Seekarte, Inseln, Schätze (Joystick)
    {"id": "spiel-tierrettung", "name": "Franzis Tierrettung", "zeit": "gaming"},       # 9.2: Tiere suchen und pflegen (Joystick, Stift)
    {"id": "spiel-atelier", "name": "Franzis Modeatelier", "zeit": "frei", "bereich": "kreativ"},   # 9.2: Stoffe malen, Kleider nähen (Stift)
    {"id": "spiel-malen", "name": "Malen", "zeit": "frei"},
    {"id": "spiel-lernen", "name": "Lernort", "zeit": "frei", "lernen": True},  # v9: Tagesrunde, Lernpfad, Abzeichen (bis 8.x „Lernspiele“)
    {"id": "spiel-wecker", "name": "Wecker", "zeit": "frei", "sperr_erlaubt": "alle"},         # 3.5: selbst einstellen
    {"id": "spiel-nachrichten", "name": "Nachrichten", "zeit": "frei", "sperr_erlaubt": "alle"},   # 3.5: alte und neue
    {"id": "spiel-konto", "name": "Mein Konto", "zeit": "frei", "sperr_erlaubt": "alle"},          # 8.0.32; 8.1: mit Sticker-Album und Gutschein
    {"id": "spiel-shop", "name": "Shop", "zeit": "frei", "sperr_erlaubt": "alle"},                 # 9.2: Filme, Serien, Musik, Hörbücher und Spiele an einem Ort
    {"id": "spiel-gestalten", "name": "Gestalten", "zeit": "frei", "sperr_erlaubt": "alle"},       # 4.0: Startseite selbst gestalten
    {"id": "spiel-handys", "name": "Mit Handys spielen", "zeit": "gaming"},     # 4.3: Spielraum (nur wenn die Eltern es erlauben)
    {"id": "spiel-fotoalbum", "name": "Fotoalbum", "zeit": "frei"},             # 4.4: Bilder auswählen, Bildschirmschoner
    {"id": "spiel-karaoke", "name": "Karaoke", "zeit": "frei"},                 # 4.4: Lieder der Klassenkiste (wenn eingerichtet)
    # 5.0: Seiten mit Inhalten von außen (nur lesen) - erscheinen erst, wenn die Eltern sie eingeschaltet haben
    {"id": "spiel-wetter", "name": "Wetter", "zeit": "frei", "sperr_erlaubt": "alle"},
    {"id": "spiel-schule", "name": "Schule", "zeit": "frei", "sperr_erlaubt": "alle", "lernen": True, "bereich": "netzwerk"},
    {"id": "spiel-kinderwelten", "name": "Geschichten & Rätsel", "zeit": "frei", "lernen": True, "bereich": "netzwerk"},
    {"id": "spiel-detektiv", "name": "Detektiv & Abenteuer", "zeit": "frei", "bereich": "netzwerk"},   # 9.0.2: Spiele der Familienfabrik (fabrikspiele.py)
    {"id": "spiel-radar", "name": "Ausflugs-Radar", "zeit": "frei", "bereich": "netzwerk"},   # 8.0.209: Familienradar (Netzwerk)
    {"id": "spiel-news", "name": "Kinder-News", "zeit": "frei"},
    {"id": "spiel-stimme", "name": "Stimm-Spiele", "zeit": "gaming", "nur_franzi": True},   # 8.1: nur noch in Franzis Zimmer (zählt wie eine Kachel)
    {"id": "spiel-labyrinth", "name": "3D-Labyrinth", "zeit": "gaming"},
    {"id": "spiel-huepfen", "name": "Franzi hüpft", "zeit": "gaming"},               # 6.8.4: Jump'n'Run                 # 6.8: mit der Stimme steuern
    {"id": "spiel-hilfe", "name": "Ich brauche Hilfe", "zeit": "frei", "sperr_erlaubt": "alle"},   # 6.8.5: Telegram an die Eltern
    {"id": "spiel-meintag", "name": "Mein Tag", "zeit": "frei", "sperr_erlaubt": "alle"},   # 6.2: Routinen abhaken
    {"id": "spiel-franzi", "name": "Franzi", "zeit": "frei"},
    {"id": "spiel-schatzkiste", "name": "Meine Schatzkiste", "zeit": "frei", "bereich": "tag"},      # 9.3: Überraschungspost, Zeitkapsel, Jahrbuch
    {"id": "spiel-fit", "name": "Fit mit Franzi", "zeit": "frei", "bereich": "tag"},                 # 9.3: Bewegungskurse und Regenbogen-Teller
    {"id": "spiel-browser", "name": "Internet", "zeit": "internet", "bereich": "internet"},   # 8.0.184: eigener Bereich
    {"id": "spiel-lieder", "name": "Takte bauen", "zeit": "frei", "bereich": "musik"},                # 8.0.129: eigene Lieder aus Klängen
    {"id": "spiel-bassabenteuer", "name": "Bass-Abenteuer", "zeit": "frei", "lernen": True, "bereich": "musik"},   # 8.0.171: Bass lernen mit Missionen
    {"id": "spiel-musikstudio", "name": "Mein Musikstudio", "zeit": "frei", "bereich": "musik"},   # 8.1: ein Ort für Bass, Singen, Takte und eigene Musik
    {"id": "spiel-kalender", "name": "Kalender", "zeit": "frei", "sperr_erlaubt": "alle"},       # 8.0.289: Termine, Geburtstage, Vorfreude
    {"id": "spiel-aufgaben", "name": "Heute für dich", "zeit": "frei", "sperr_erlaubt": "alle"},   # 8.0.65: Tagesaufgaben & Truhe   # 8.0.47: Browser nur mit erlaubten Seiten                         # 6.9: Franzi als Haustier + Sterne-Shop
    # 6.9.41: Archiv-Ordner der Eltern (nur freigegebene Filme/Musik; Kachel erst mit Ordner und Freigabe)
    {"id": "archiv-video", "name": "Videothek", "zeit": "zaehlt", "typ": "video", "symbol": "film"},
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
                        "youtube": dict, "inhalte": dict, "sticker_eigen": list, "meintag_blick": dict,
                        "startseite": dict, "fernbedienung": dict, "tablett": dict, "drucken": dict, "bonus_wahl": str, "belohnungen": dict, "zeittausch": dict, "telegram": dict, "handyspiele": dict, "speicher": dict, "fotoalbum": dict,
                        "spielzimmer": dict, "design": dict, "wetter": dict, "schule": dict, "kinderwelten": dict, "radar": dict,
                        "news": dict, "klaenge": dict, "meintag": dict, "hilfe": dict, "fragen": dict, "browser": dict, "motivation": dict, "lernen": dict, "franzi": dict, "archiv": dict, "serien_ordner": dict, "videothek": dict, "musikshop": dict, "bildschirm": dict, "kachel_reihenfolge": dict, "playlisten": list, "metadaten": dict, "update": dict,
                        "erst_dann": dict, "eltern_ansicht": dict, "chromium": dict, "einrichtung": dict, "sprache": dict, "kalender": dict}
ROMS = os.path.expanduser("~/RetroPie/roms")
GAMELISTS = [os.path.expanduser("~/.emulationstation/gamelists"),
             "/opt/retropie/configs/all/emulationstation/gamelists"]


def uhr_ist_sicher():
    """Pi 3 ohne Echtzeituhr: erst nach NTP-Abgleich (systemd-timesyncd) gilt die Uhr."""
    return os.path.exists("/run/systemd/timesync/synchronized")


C64_HINWEIS = "SHOW_MSG C64: A = Feuer   Y = Leertaste   Start = F1   LB = anderer Joystick"


class Hub:
    STARTBILD_BIS_S = 180                     # so lange nach dem Einschalten gehört der erste Aufruf der Startseite noch zum Hochfahren
    _startbild_war = False

    def startbild_zeigen(self, uptime="/proc/uptime"):
        """9.3.2: Startbildschirm auf der Startseite nur einmal, direkt nach dem Hochfahren des Geräts"""
        if self._startbild_war:
            return False
        self._startbild_war = True
        try:
            with open(uptime) as f:
                return float(f.read().split()[0]) < self.STARTBILD_BIS_S
        except (OSError, ValueError, IndexError):
            return False

    def __init__(self, ordner, system, version="unbekannt", uhr=datetime.now,
                 monoton=time.monotonic, uhr_sicher=uhr_ist_sicher):
        self.ordner, self.system, self.version = ordner, system, version
        self._hoeren = None                                   # 8.0.286: Spracherkennung (erst bei Bedarf)
        self.sprecher = sprechen_mod.Sprecher(ordner)                       # 8.0.263: Piper für eigene Englisch-Wörter
        self._aenderung = threading.Condition()            # 8.0.147: Server-Push - weckt den Status-Strom
        self._aenderung_nr = 0
        self.meintag_verwaltung = meintag_verwaltung_mod.MeintagVerwaltung(self)                     # Block 4: ausgelagert
        self.spielraum = spielraum_mod.Spielraum(self)                     # Block 4: ausgelagert
        self.medienarchiv = medienarchiv_mod.Medienarchiv(self)                     # Block 4: ausgelagert
        self.huepfen_baukasten = huepfen_baukasten_mod.HuepfenBaukasten(self)                     # Block 4: ausgelagert
        self.weckerverwaltung = weckerverwaltung_mod.Weckerverwaltung(self)                     # Block 4: ausgelagert
        self.uhr, self.monoton, self.uhr_sicher = uhr, monoton, uhr_sicher
        self.lock = threading.RLock()
        # 8.0.77: frischer Datenordner = Neuinstallation (keine „übernommen“-Hinweise, Einrichtung am TV)
        self.neu_installiert = not os.path.exists(os.path.join(ordner, "einstellungen.json"))
        self.tonstudio = tonstudio_mod.Tonstudio(self)                         # v9
        self.profile = profile_mod.Profile(self, self.neu_installiert)       # v9: sichert vor dem Umstieg; aktiv ist das strengste
        self.einstellungen = self.profile.ablage.start(daten.lade_einstellungen(ordner))
        self.einstellungen.setdefault("eltern_lan", {"aktiv": False, "port": 8766})
        self.einstellungen.setdefault("desktop", {"befehle": []})
        self.einstellungen.setdefault("ton", {"ziel": None})
        self.pin_daten = daten.lies_json(self._pfad("pin.json"), {}) or {}
        self._pin_migrieren()
        # 8.0.75: Fernseher und Eltern-Seite im Heimnetz zählen Fehlversuche getrennt - ein Kind am TV sperrt die Eltern nicht aus
        self.pin_sperren = {q: pin_mod.Sperre(self.pin_daten["sperre_" + q]) for q in PIN_QUELLEN}
        self.sperre = self.pin_sperren["tv"]
        self._pin_gemeldet = {}
        if "einrichtung" not in self.einstellungen and self.pin_gesetzt():     # 8.0.79: vorhandene Geräte sind eingerichtet
            self.einstellungen["einrichtung"] = {"fertig": True}
            self.einstellungen_schreiben()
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
        self.fb_lernen = fb_mod.Lernen()          # 8.0.312: „Drück die neue Taste“ (Meine Fernbedienung)
        self.tablett_geraet = None                # 9.0.4: angestecktes Zeichentablett (meldet eingabe.py)
        self._hoerbuch_spielt_bis = 0             # 3.3: Hörbuch spielt (Nachtruhe wartet auf den Sleep-Timer)
        self._dunkel_bis = 0                      # 3.4: Einschlafbild ist zu sehen
        self.nachtruhe = False                    # 3.4: Fernseher ist für die Nacht aus - bis zur nächsten Taste still
        self.nachthimmel = False                  # 6.1: statt Standby (Wecker nicht sicher) - dunkler Nachthimmel
        self.schlafen = False                     # 8.0.12: Fernseher aus - der Kiosk zeigt die stromsparende Schlafseite
        self._cec_test = None
        self.postfaecher = eingang_mod.Postfaecher(self)                                 # v9: Nachrichten-Eingang je Person
        self.mein_plan = mein_plan_mod.MeinPlan(self)                                   # v9: eigene Listen (Jugend)
        self.briefkasten = briefkasten_mod.Briefkasten(self)                             # v9: Postfach (Mail, Telegram, Familie, Umfragen)
        self.sichten = sichten_mod.Sichten(self)                                         # v9: Personen, die gerade nicht schauen
        self.yt_fenster = youtube_fenster_mod.YoutubeFenster(self)          # v9: Videos im eigenen Browser-Fenster
        self.bildersatz = bildersatz_mod.Bildersatz(os.path.join(self.ordner, "bilder"))        # v9 P13
        self.telegram = telegram_mod.Telegram(self)      # 4.0: Nachrichten der Familie per Telegram (vor den Personen-Daten: die melden schon)
        self.druckstelle = drucken_mod.Druckstelle(self)       # 9.0.4: Drucken mit Freigabe der Eltern
        self.musikshop = musikshop_mod.Musikshop(self)          # 9.1
        self.hoerbuchshop = musikshop_mod.Hoerbuchshop(self)    # 9.1.1
        self.retroshop = retroshop_mod.Retroshop(self)          # 9.2
        self.abenteuer = abenteuer_mod.Abenteuer(self)          # 9.2: die vier großen Franzi-Spiele
        self.tournee = tournee_mod.Tournee(self)                # 9.3: Franzis Band-Tournee
        self.schatzkiste = schatzkiste_mod.Schatzkiste(self)    # 9.3: Überraschungspost, Zeitkapsel
        self.fit = fit_mod.Fit(self)                            # 9.3: Bewegungskurse, Regenbogen-Teller
        self.jahrbuch = jahrbuch_mod.Jahrbuch(self)             # 9.3
        self.kurzzeit = kurzzeit_mod.Kurzzeit(self)             # 9.3: Timer für zwischendurch
        self.zeittausch = zeittausch_mod.Zeittausch(self)       # 9.3: Diamanten gegen Zeit
        self.laden = laden_mod.Laden(self)                      # 9.2: der gemeinsame Shop
        self.sprachmusik = sprachmusik_mod.Sprachmusik(self)    # 9.0.6: „Spiel <Künstler>“
        self.kk_waechter = kk_waechter_mod.Waechter(self)       # 9.0.6: am Fernseher nur das Konto des Kindes
        self.klassenkiste = klassenkiste_mod.Klassenkiste(self)  # 9.0.2: Eltern-Konto (gehört der Familie, nicht der Person)
        self.profile.laden(neu=self.neu_installiert)                                     # v9: alles, was zur Person gehört
        self.gutscheine = gutschein_mod.Gutscheine(self._pfad("gutscheine.json"))
        self._cover_cache = {}
        self._yt_versucht = set()
        self.metadaten = metadaten_mod.Metadaten(ordner)   # 8.0.25: Cover/Beschreibungen per Knopf
        self.update = update_mod.Update(ordner)            # 8.0.29: neue Version bei GitHub?
        self._update_laeuft = False
        self._update_ab = None                             # frühestens 10 min nach dem Start (Gerät erst in Ruhe hochfahren)
        self._meta_stand = {"laeuft": False}
        self.telegram.neu_starten()
        self._wecker_erledigt = set()
        self.wetter = wetter_mod.Wetter(self)                    # 5.0: Wetter und Regenzeiten
        self.kinderwelten = kinderwelten_mod.Kinderwelten(self)  # 5.0: Familienfabrik (nur lesen)
        self.fabrikspiele = fabrikspiele_mod.Fabrikspiele(self)  # 9.0.2: Detektivfälle, Abenteuer und Quiz als eigene Spiele
        self.radar = radar_mod.Radar(self)                       # 8.0.209: Familienradar (nur lesen)
        self.news = news_mod.News(self)                          # Kinder-News (nur RSS-Adressen der Eltern)
        self.wecker_laeuft = None                 # 3.5: {"nr", "ton", "laut", "seit", "vorher"} solange es klingelt
        self.raum = None                          # 4.3: offener Spielraum (Handy-Spiele) oder None
        self._kk = {"nr": 0, "cookie": None, "fehler": "", "zeit": 0.0}   # 4.4: Anmeldung der Klassenkiste (nur im Speicher)
        self._kk_neu = threading.Condition(threading.Lock())
        self._raum_lock = threading.RLock()
        self._raum_fehlversuche = {}
        self._lan_fehler = []                              # 8.0.140: Zeitpunkte falscher PINs im Heimnetz (Notbremse)                       # 8.0.140: Absender-IP -> Zeitpunkte falscher Beitritte
        self._schlummer = None                    # (Zeitpunkt, Wecker-Eintrag)
        if self.uhr_sicher():
            self.ferien_auffrischen()             # 4.6: neue Schuljahre kommen mit dem Update
        self.profile.nach_start()                 # v9: beschädigte Daten eines Profils - strenger Ersatz statt Absturz
        self.abenteuer.umzug()                    # v10: doppelter Obstkorb

    def _person_laden(self, neu=False):
        """v9: Einstellungen umstellen und alle Stände des aktiven Profils laden (Start und Profilwechsel).
        Was hier entsteht, steht in ``profile.PERSON_ATTRIBUTE``."""
        self._retro_grenze_34 = self._uebernehme_34(neu=neu)
        if "motivation" in self.einstellungen and set(motivation_mod.ALT_MINUTEN) & set(self.einstellungen["motivation"] or {}):
            self.einstellungen["motivation"] = motivation_mod.einstellungen(self.einstellungen["motivation"])       # 9.0.6: Diamanten statt Minuten
        if design_mod.migriere(self.einstellungen):              # 6.0: klare Farbnamen
            log.info("6.0: Farben der Startseite auf die neuen Namen umgestellt.")
            self.einstellungen_schreiben()
        aufgeraeumt = aufraeumen_mod.migriere(self.einstellungen)      # 8.1: entfernte/zusammengelegte Kacheln (idempotent)
        if aufgeraeumt:
            log.info("8.1: Kacheln aufgeräumt - %s", "; ".join(aufgeraeumt))
            self.einstellungen_schreiben()
        self.katalog = self._lade_katalog()
        self._zeit_81_migrieren()                                # 8.0.277: Sperrzeiten mit fester Kennung (idempotent)
        zustand = daten.lies_json(self._pfad("zeitkonto.json"), {}) or {}
        if not isinstance(zustand, dict):
            raise ValueError("zeitkonto.json ist beschädigt")
        self.konto = zeitkonto.Zeitkonto(self._regeln(), zustand)
        self.konto.faktor = lambda jetzt: 0.5 if self.laune_jetzt(jetzt) == "krank" else 1.0   # 8.0.214
        self.konto.woche = self.profile.wochenkonto_fuer(self.profile.ablage.aktiv_id)         # v9: Wochenkonto ab „jugend“
        self._runde = {"app": None, "s": 0, "gewarnt": False}                                 # 8.0.214: aufgedreht
        self._sperr_erledigt = set()              # "Name@Beginn" - Umschalten zu Beginn einer Sperrzeit nur einmal
        self._sonder_vorher = False
        self._zeitbitte = self._verfall_gewarnt = self._archiv_laeuft = None
        self._franzi_tv_s = 0
        self.familie = familie_mod.Familie(self)
        self.videothek = videothek_mod.Videothek(self)                                        # v9: ausleihen und ansehen
        self._bass_einmal_zuruecksetzen()             # 8.0.179
        self.nutzung = nutzung_mod.Nutzung(self._pfad("nutzung.json"), self.monoton)   # 4.0: Statistik
        self.retro_welt = retro_welt_mod.RetroWelt(self)                                 # 8.1: Retro-Bereich (Katalog, Spielzeit)
        self.lernstand = lernstand_mod.Lernstand(self._pfad("lernstand.json"))           # 8.0.54: Sterne je Thema
        self.lernort = lernen_anschluss_mod.LernOrt(self)                                # v9: Lernpfad, Tagesrunde, Kartei
        self.motivation = motivation_mod.Motivation(self._pfad("motivation.json"))       # 8.0.65: Tagesaufgaben, Truhe
        self.franzi_welt = franzi_welt_mod.FranziWelt(self)                     # Block 4: ausgelagert
        self._meintag_erledigt = set()             # 6.2: Erinnerungen von Mein Tag (je Tag einmal)
        self.meintag_zustand = daten.lies_json(self._pfad("meintag.json"), {}) or {}
        self.diamanten = self.profile.diamanten_laden(self.meintag_zustand)                # v9: eigenes Konto, Mein Tag trägt den Spiegel
        self.franzi_zustand = daten.lies_json(self._pfad("franzi.json"), {}) or {}     # 6.9
        self._diamanten_klaeren()                                                  # v9: vom Stromausfall unterbrochene Einkäufe
        self._spiele_erstatten()                                                   # 8.1: Snake & Co. gibt es nicht mehr
        for zeile in franzi_mod.aufraeumen_migration(self.franzi_zustand):       # 8.0.94: Altlasten ordnen (idempotent)
            log.info("Franzi aufgeräumt - %s", zeile)
        self._musikstudio_migrieren()                                            # 8.1: Musik-Akademie → Musikstudio
        self.schule = schule_mod.Schule(self)                    # 5.0: Klassenkiste (nur lesen)

    def _spiele_erstatten(self):
        """8.1: Hat das Kind Snake, Drei gewinnt oder Farben-Echo in Franzis Shop gekauft, bekommt es die Diamanten zurück.
        Der Schlüssel der Buchung verhindert, dass nach einem Stromausfall doppelt erstattet wird."""
        neu = copy.deepcopy(self.franzi_zustand)
        zurueck = franzi_mod.spiele_erstatten(neu)
        if not zurueck:
            return
        jetzt = self.uhr()
        summe = sum(p for _, p in zurueck)
        namen = " und ".join([", ".join(n for n, _ in zurueck[:-1]), zurueck[-1][0]] if len(zurueck) > 1 else [zurueck[0][0]])
        try:                                                        # erst das Konto: Ein zweiter Versuch bucht nicht noch einmal
            self.diamanten.gutschreiben(jetzt, summe, "Zurück für %s (%s es nicht mehr)" % (
                namen, "die Spiele gibt" if len(zurueck) > 1 else "das Spiel gibt"), "shop", "spiel-weg:" + ",".join(n for n, _ in zurueck))
        except diamanten_mod.SpeicherFehler:
            return                                                  # beim nächsten Start noch einmal
        self.franzi_zustand = neu
        daten.schreibe_json(self._pfad("franzi.json"), self.franzi_zustand)
        self.meintag_verwaltung.spiegeln(jetzt)
        self.familie.nachricht("%s gibt es bei Franzi nicht mehr – du bekommst deine %d Diamanten zurück!" % (namen, summe),
                               quelle="Franzi", symbol="💎", bleibt=True)
        log.info("8.1: %s aus Franzis Besitz genommen, %d Diamanten erstattet.", namen, summe)

    def huepfen_ordner(self):
        return self.huepfen_baukasten.huepfen_ordner()

    def huepfen_level_liste(self):
        return self.huepfen_baukasten.huepfen_level_liste()

    def huepfen_level_tv(self):
        return self.huepfen_baukasten.huepfen_level_tv()

    # 8.0.126: Level-Editor der Eltern-Seite - Level als JSON, kopieren, Reihenfolge, an/aus
    def _level_info_schreiben(self, info):
        daten.schreibe_json(self._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)

    def _level_datei(self, datei):
        datei = str(datei or "")
        if datei not in huepfen_mod.liste(self.huepfen_ordner()):
            raise ValueError("Dieses Level gibt es nicht.")
        return datei

    def huepfen_level_editor_laden(self, datei):
        return self.huepfen_baukasten.huepfen_level_editor_laden(datei)

    def _level_umbenennen(self, alt, neu, info):
        os.replace(os.path.join(self.huepfen_ordner(), alt), os.path.join(self.huepfen_ordner(), neu))
        if alt in info:
            info[neu] = info.pop(alt)

    def huepfen_level_editor_speichern(self, datei, name, karte, ziele=None, weiter='', ebenen=None, set_id=None):
        return self.huepfen_baukasten.huepfen_level_editor_speichern(datei, name, karte, ziele, weiter, ebenen, set_id)

    # 8.0.138: Level-Editor für das Kind am Fernseher. Kinder-Level sind normale JSON-Level mit {"kind": true} in level-info.json;
    # das Kind darf nur diese ändern und löschen. Die Eltern schalten es in der Level-Karte ab (spiele/huepfen/kind.json).
    KIND_LEVEL_MAX = 12

    def huepfen_kind_darf(self):
        return self.huepfen_baukasten.huepfen_kind_darf()

    def huepfen_kind_bauen(self, darf):
        return self.huepfen_baukasten.huepfen_kind_bauen(darf)

    def huepfen_kind_level(self):
        return self.huepfen_baukasten.huepfen_kind_level()

    def huepfen_kind_speichern(self, datei='', name='', karte=None, ebenen=None):
        return self.huepfen_baukasten.huepfen_kind_speichern(datei, name, karte, ebenen)

    def huepfen_kind_loeschen(self, datei):
        return self.huepfen_baukasten.huepfen_kind_loeschen(datei)

    def huepfen_highscores(self):                                    # 8.0.151
        return self.huepfen_baukasten.huepfen_highscores()

    def huepfen_highscore_eintragen(self, level, name, punkte, zeit, sterne=0, extras=0):
        return self.huepfen_baukasten.huepfen_highscore_eintragen(level, name, punkte, zeit, sterne, extras)

    def huepfen_highscores_loeschen(self, level=""):
        return self.huepfen_baukasten.huepfen_highscores_loeschen(level)

    def huepfen_level_kopieren(self, datei):
        return self.huepfen_baukasten.huepfen_level_kopieren(datei)

    def huepfen_level_verschieben(self, datei, richtung):
        return self.huepfen_baukasten.huepfen_level_verschieben(datei, richtung)

    def huepfen_level_aktiv(self, datei, an):
        return self.huepfen_baukasten.huepfen_level_aktiv(datei, an)

    def huepfen_set_wurzel(self):
        return self.huepfen_baukasten.huepfen_set_wurzel()

    def huepfen_sets(self):
        return self.huepfen_baukasten.huepfen_sets()

    def huepfen_set_anlegen(self, name, zip_pfad):
        return self.huepfen_baukasten.huepfen_set_anlegen(name, zip_pfad)

    def huepfen_set_leer(self, name):
        return self.huepfen_baukasten.huepfen_set_leer(name)

    def huepfen_set_rollen_bild(self, sid, rolle, daten_png, bilder=None):
        return self.huepfen_baukasten.huepfen_set_rollen_bild(sid, rolle, daten_png, bilder)

    def huepfen_set_aendern(self, sid, rollen=None, himmel=None, name=None, bilder=None):
        return self.huepfen_baukasten.huepfen_set_aendern(sid, rollen, himmel, name, bilder)

    def huepfen_set_loeschen(self, sid):
        return self.huepfen_baukasten.huepfen_set_loeschen(sid)

    def huepfen_set_bild(self, sid, datei):
        return self.huepfen_baukasten.huepfen_set_bild(sid, datei)

    def huepfen_level_info(self):
        return self.huepfen_baukasten.huepfen_level_info()

    LEVEL_SCHLUESSEL = re.compile(r"^(eingebaut-[0-9]{1,2}|[0-9]{2}-[a-z0-9-]{1,40}\.(png|json))$")

    def huepfen_level_set(self, level, sid):
        return self.huepfen_baukasten.huepfen_level_set(level, sid)

    def huepfen_sets_tv(self):
        return self.huepfen_baukasten.huepfen_sets_tv()

    def huepfen_figur_wurzel(self):
        return self.huepfen_baukasten.huepfen_figur_wurzel()

    def huepfen_figuren(self):
        return self.huepfen_baukasten.huepfen_figuren()

    def huepfen_figur_wahl(self):
        return self.huepfen_baukasten.huepfen_figur_wahl()

    def huepfen_gegner_groessen(self):                                  # 8.0.163
        return self.huepfen_baukasten.huepfen_gegner_groessen()

    def huepfen_gegner_groesse(self, name, faktor):
        return self.huepfen_baukasten.huepfen_gegner_groesse(name, faktor)

    def huepfen_figur_waehlen(self, aktiv=None, kind_waehlt=None):
        return self.huepfen_baukasten.huepfen_figur_waehlen(aktiv, kind_waehlt)

    def huepfen_figur_anlegen(self, name, zip_pfad):
        return self.huepfen_baukasten.huepfen_figur_anlegen(name, zip_pfad)

    def huepfen_figur_aendern(self, fid, posen=None, name=None, groesse=None):
        return self.huepfen_baukasten.huepfen_figur_aendern(fid, posen, name, groesse)

    def huepfen_figur_loeschen(self, fid):
        return self.huepfen_baukasten.huepfen_figur_loeschen(fid)

    def huepfen_figur_bild(self, fid, datei):
        return self.huepfen_baukasten.huepfen_figur_bild(fid, datei)

    def huepfen_figuren_tv(self):
        return self.huepfen_baukasten.huepfen_figuren_tv()

    # 8.0.129: Lied-Bastler - Lieder und Aufnahmen im Datenordner lieder/
    def lieder_ordner(self):
        return self._pfad("lieder")

    def lieder_stand(self):
        o = self.lieder_ordner()
        return {"lieder": lieder_mod.lieder(o), "aufnahmen": lieder_mod.aufnahmen(o), "samples": bool(self.klaenge_ordner("samples")),
                "eingebaut": list(lieder_mod.EINGEBAUT), "songs": lieder_mod.songs(o), "archiv": lieder_mod.archiv(o, nur_an=True),   # 8.0.156
                "soundboard": lieder_mod.soundboard(o), "bilder": list(lieder_mod.BILDER)}

    def lieder_stand_eltern(self):
        return dict(self.lieder_stand(), archiv=lieder_mod.archiv(self.lieder_ordner()),
                    aufnahmen_grenze=self.aufnahmen_grenze(), aufnahmen_bytes=self._aufnahmen_bytes())   # 8.0.168

    # 8.0.168: Höchstzahl der Mikro-Aufnahmen (Eltern stellen ein) - schützt die SD-Karte vor hunderten Aufnahmen
    def aufnahmen_grenze(self):
        w = daten.lies_json(os.path.join(self.lieder_ordner(), "grenze.json"), {}) or {}
        try:
            n = int(w.get("aufnahmen", lieder_mod.AUFNAHMEN_MAX)) if isinstance(w, dict) else lieder_mod.AUFNAHMEN_MAX
        except (TypeError, ValueError):
            n = lieder_mod.AUFNAHMEN_MAX
        return max(lieder_mod.AUFNAHMEN_GRENZEN[0], min(lieder_mod.AUFNAHMEN_GRENZEN[1], n))

    def aufnahmen_grenze_setzen(self, n):
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise ValueError("Bitte eine Zahl angeben.")
        lo, hi = lieder_mod.AUFNAHMEN_GRENZEN
        if not lo <= n <= hi:
            raise ValueError("Bitte zwischen %d und %d Aufnahmen." % (lo, hi))
        with self.lock:
            os.makedirs(self.lieder_ordner(), exist_ok=True)
            daten.schreibe_json(os.path.join(self.lieder_ordner(), "grenze.json"), {"aufnahmen": n})
        log.info("Tonstudio: höchstens %d Aufnahmen.", n)
        return {"aufnahmen_grenze": n}

    def _aufnahmen_bytes(self):
        o = os.path.join(self.lieder_ordner(), "aufnahmen")
        try:
            return sum(e.stat().st_size for e in os.scandir(o) if e.is_file())
        except OSError:
            return 0

    def lied_speichern(self, d):
        with self.lock:
            l = lieder_mod.lied_speichern(self.lieder_ordner(), d, self.uhr())
        self.tonstudio.verknuepfen(d.get("projekt"), "takt", l["id"])
        log.info("Lied-Bastler: Lied %s „%s“ gespeichert.", l["id"], l["name"])
        return l

    def lied_loeschen(self, lid):
        with self.lock:
            benutzt = lieder_mod.takt_in_songs(self.lieder_ordner(), str(lid or ""))
            if benutzt:
                raise ValueError("Dieser Takt steckt noch in „%s“ – erst dort herausnehmen." % benutzt[0])
            lieder_mod.lied_loeschen(self.lieder_ordner(), str(lid or ""))
        self.tonstudio.vergessen("takt", str(lid or ""))

    def lied_aufnahme_speichern(self, inhalt, name="", bild=""):
        with self.lock:
            return lieder_mod.aufnahme_speichern(self.lieder_ordner(), inhalt, name, self.uhr(), bild, grenze=self.aufnahmen_grenze())

    # 8.0.156: Tonstudio - Aufnahmen beschriften/ordnen, Songs, Sound-Archiv, Soundboard
    def lied_aufnahme_aendern(self, aid, name=None, bild=None, fest=None):
        with self.lock:
            return lieder_mod.aufnahme_aendern(self.lieder_ordner(), str(aid or ""), name, bild, fest)

    def lied_aufnahmen_ordnen(self, ids):
        with self.lock:
            return lieder_mod.aufnahmen_ordnen(self.lieder_ordner(), ids)

    def lied_song_speichern(self, d):
        with self.lock:
            song = lieder_mod.song_speichern(self.lieder_ordner(), d, self.uhr())
        self.tonstudio.verknuepfen(d.get("projekt"), "song", song["id"])
        return song

    def lied_song_loeschen(self, sid):
        with self.lock:
            lieder_mod.song_loeschen(self.lieder_ordner(), str(sid or ""))
        self.tonstudio.vergessen("song", str(sid or ""))

    def klang_archiv_speichern(self, daten, name, kategorie):
        with self.lock:
            e = lieder_mod.archiv_speichern(self.lieder_ordner(), daten, name, kategorie, self.uhr())
        log.info("Sound-Archiv: Klang %s „%s“ hochgeladen.", e["id"], e["name"])
        return e

    def klang_archiv_aendern(self, kid, name=None, kategorie=None, an=None):
        with self.lock:
            return lieder_mod.archiv_aendern(self.lieder_ordner(), str(kid or ""), name, kategorie, an)

    def klang_archiv_loeschen(self, kid):
        with self.lock:
            lieder_mod.archiv_loeschen(self.lieder_ordner(), str(kid or ""))

    def klang_archiv_pfad(self, kid, nur_an=True):
        return lieder_mod.archiv_pfad(self.lieder_ordner(), kid, nur_an)

    def soundboard_speichern(self, felder):
        with self.lock:
            return lieder_mod.soundboard_speichern(self.lieder_ordner(), felder)

    def lied_aufnahme_pfad(self, aid):
        return lieder_mod.aufnahme_pfad(self.lieder_ordner(), aid)

    def lied_aufnahme_loeschen(self, aid):
        with self.lock:
            lieder_mod.aufnahme_loeschen(self.lieder_ordner(), str(aid or ""))
        self.tonstudio.vergessen("aufnahme", str(aid or ""))

    def lied_aufnahme_umbenennen(self, aid, name):
        with self.lock:
            return lieder_mod.aufnahme_umbenennen(self.lieder_ordner(), str(aid or ""), name)

    def huepfen_kacheln(self):
        return self.huepfen_baukasten.huepfen_kacheln()

    def huepfen_kachel_speichern(self, name, farbe, art, bild=None, kid=None, bilder=None):
        return self.huepfen_baukasten.huepfen_kachel_speichern(name, farbe, art, bild, kid, bilder)

    def huepfen_kachel_loeschen(self, kid):
        return self.huepfen_baukasten.huepfen_kachel_loeschen(kid)

    def huepfen_kachel_bild(self, kid):
        return self.huepfen_baukasten.huepfen_kachel_bild(kid)

    def huepfen_level_speichern(self, name, inhalt):
        return self.huepfen_baukasten.huepfen_level_speichern(name, inhalt)

    def huepfen_level_loeschen(self, datei):
        return self.huepfen_baukasten.huepfen_level_loeschen(datei)

    # 8.0.102: Mikro einmessen - Rauschboden und Sprechpegel (RMS nach ×4-Verstärkung), alle Stimm-Spiele nutzen das
    MIKRO_VORGABE = {"grund": 0.02, "sprechen": 0.15, "zeit": ""}

    # ------------------------------------------------------------ 8.0.173: Bass-Abenteuer (Lernstand)
    def _bass_einmal_zuruecksetzen(self):
        """8.0.179: Lernstand aus dem Test einmal leeren und die Missions-Sticker aus dem Album nehmen."""
        weg = [k for k in bass_lernen.einmal_zuruecksetzen(self.person_ordner) if k in self.familie.zustand["sticker"]]
        if weg:
            for k in weg:
                del self.familie.zustand["sticker"][k]
            self.familie.speichern(sofort=True)

    def bass_abenteuer(self):
        return dict(bass_lernen.stand(self.person_ordner), tagesmission=self.bass_quest())

    def bass_quest(self):
        """9.0.6: Bass-Mission des Tages - im Wechsel die nächste neue und eine zum Auffrischen. None = kein Bass."""
        if not self.bass_an():
            return None
        tag = self.uhr().date()
        with self.lock:
            q = bass_lernen.tagesmission(self.person_ordner, tag)
        return dict(q, diamanten=self.belohnungen()["bass_quest"] if self.diamanten.erlaubt() else 0)

    def bass_abenteuer_ergebnis(self, d):
        if not isinstance(d, dict):
            raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
        tages = self.bass_quest()                                          # vorher: Das Ergebnis ändert, was als Nächstes dran ist
        geschafft, erstes, punkte, sticker = bass_lernen.ergebnis(self.person_ordner, d.get("mission"), d.get("treffer"), d.get("versuche"),
                                                                 d.get("je_ziel") or {}, self.uhr().date())
        neu = [{k: x[k] for k in ("id", "name", "symbol")} for x in self.familie.album()
               if sticker and x["id"] == sticker] if sticker and self.familie.sticker(sticker) else []
        dia = self.belohnen("bass_mission", "🌟 Bass-Mission geschafft", "musik", "bassmission:%s" % d["mission"]) if erstes else 0
        if geschafft and tages and tages["id"] == d["mission"]:
            dia += self.belohnen("bass_quest", "🎯 Bass-Mission des Tages", "musik", "bassquest:%s" % self.uhr().date().isoformat())
        return dict(self.bass_abenteuer(), ergebnis={"geschafft": geschafft, "erstes": erstes, "punkte": punkte, "sticker": neu, "diamanten": dia})

    # ------------------------------------------------------------ 8.0.192: eigene Bass-Linien der Eltern
    def bass_linien(self):
        return {"linien": bass_linien_mod.fuer_tv(self.ordner, band_songs_mod.stufen_linien(self.ordner))}   # 8.1: + Stufen der Band-Songs

    # 8.0.281: Band-Songs (echte Aufnahme + Bass-Linie) für die Bass-Bühne
    def _linien_ids(self):
        return {x["id"] for x in bass_linien_mod.lade(self.ordner) + bass_linien_mod.LIEDER}

    # 8.0.289: Kalender (siehe kalender.py)
    def _kalender_quellen(self):
        regeln = self._regeln()
        termine = []
        try:
            if self.schule.bereit():
                termine = ((self.schule.fuer_tv() or {}).get("stand") or {}).get("termine") or []   # Termine stehen im Stand
        except Exception:                                   # noqa: BLE001 - die Klassenkiste ist nur Zugabe
            termine = []
        return {"land": regeln.get("bundesland") or "", "ferien": regeln.get("ferien") or [], "schultermine": termine}

    def kalender_einst(self):
        return {"kind_eintragen": True, "melden": True, "geschenk": True, **(self.einstellungen.get("kalender") or {})}

    def _kalender_eintraege(self):
        """8.1: eigene Einträge + der Geburtstag des Kindes aus den Franzi-Einstellungen („Mein Geburtstag“)."""
        eintraege = kalender_mod.lade(self.ordner)
        kind = kalender_mod.kind_geburtstag(franzi_mod._tag_monat((self.einstellungen.get("franzi") or {}).get("geburtstag") or ""))
        return eintraege + [kind] if kind else eintraege

    def _geschenk_melden(self, faellige):
        """Jede Geschenk-Erinnerung genau einmal (gemerkt in kalender-erinnert.json, auch über einen Neustart)."""
        if not faellige:
            return
        pfad = self._pfad("kalender-erinnert.json")
        schon = list(daten.lies_json(pfad, []) or [])
        neu = [(k, t) for k, t in faellige if k not in schon]
        for k, t in neu:
            self.telegram.melde_eltern("kalender", t)
        if neu:
            daten.schreibe_json(pfad, (schon + [k for k, _ in neu])[-200:])

    def kalender_tv(self, monat=""):
        """Für die Kalender-App: Monatsblatt (JJJJ-MM, Vorgabe: jetzt), die nächsten 14 Tage, Countdowns, eigene Einträge."""
        heute = self.uhr().date()
        try:
            erster = datetime.strptime(monat, "%Y-%m").date() if monat else heute.replace(day=1)
        except ValueError:
            erster = heute.replace(day=1)
        bis_monat = (erster.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        q, eintraege = self._kalender_quellen(), self._kalender_eintraege()
        blatt = kalender_mod.tage(eintraege, erster, bis_monat, q["land"], q["ferien"], q["schultermine"])
        weit = kalender_mod.tage(eintraege, heute, heute + timedelta(days=400), q["land"], q["ferien"], q["schultermine"])
        bald = [{"datum": d, "ereignisse": weit[d]} for d in sorted(weit) if d <= (heute + timedelta(days=13)).isoformat()]
        frei = [d.isoformat() for d in (erster + timedelta(days=i) for i in range((bis_monat - erster).days + 1))
                if kalender_mod.ferien_an(d, q["ferien"])]
        return {"heute": heute.isoformat(), "monat": erster.strftime("%Y-%m"), "tage": blatt, "ferientage": frei, "bald": bald,
                "countdowns": kalender_mod.countdowns(weit, heute), "eigene": [e for e in eintraege if e.get("von") == "kind"],
                "darf_eintragen": self.kalender_einst()["kind_eintragen"],
                "vorschlaege": [{"symbol": s_, "titel": t} for s_, t in kalender_mod.VORSCHLAEGE]}

    def kalender_kind_anlegen(self, angaben):
        if not self.kalender_einst()["kind_eintragen"]:
            raise ValueError("Eintragen geht gerade nicht – frag Mama oder Papa.")
        e = kalender_mod.anlegen(self.ordner, {k: v for k, v in (angaben or {}).items() if k in ("datum", "zeit", "titel", "symbol", "art", "erinnern")}, "kind")
        if self.kalender_einst()["melden"]:
            self.telegram.melde_eltern("meintag", "📅 %s hat in den Kalender eingetragen: %s %s am %s%s." % (
                self.einstellungen.get("name") or "Dein Kind", e["symbol"], e["titel"],
                datetime.strptime(e["datum"], "%Y-%m-%d").strftime("%d.%m."), " um %s Uhr" % e["zeit"] if e["zeit"] else ""))
        log.info("Kalender: Kind hat „%s“ am %s eingetragen.", e["titel"], e["datum"])
        return e

    def kalender_kind_loeschen(self, kennung):
        return kalender_mod.loeschen(self.ordner, str(kennung or ""), "kind")

    def kalender_eltern(self):
        return {"eintraege": sorted(kalender_mod.lade(self.ordner), key=lambda e: (e["datum"], e.get("zeit") or "")),
                "einstellungen": self.kalender_einst(), "vorschlaege": [{"symbol": s_, "titel": t} for s_, t in kalender_mod.VORSCHLAEGE]}

    def kalender_eltern_speichern(self, angaben):
        angaben = angaben if isinstance(angaben, dict) else {}
        if angaben.get("id"):
            return kalender_mod.aendern(self.ordner, str(angaben["id"]), angaben, "eltern")
        return kalender_mod.anlegen(self.ordner, angaben, "eltern")

    def kalender_eltern_loeschen(self, kennung):
        return kalender_mod.loeschen(self.ordner, str(kennung or ""), "eltern")

    def _kalender_takt(self, jetzt):
        """Erinnerungen am Fernseher: Termine VORLAUF_MIN vorher, Geburtstage ab 8 Uhr - jeweils einmal."""
        erledigt = self.__dict__.setdefault("_kalender_erledigt", set())
        heute = jetzt.date().isoformat()
        eintraege = self._kalender_eintraege()
        if self.kalender_einst()["geschenk"]:                          # 8.1: Geschenk-Erinnerung an die Eltern
            self._geschenk_melden(kalender_mod.geschenk_faellig(eintraege, jetzt))
        for schluessel, text in kalender_mod.faellig(eintraege, jetzt):
            if schluessel in erledigt or heute not in schluessel:
                continue
            erledigt.add(schluessel)
            for pid in self.postfaecher.ids():                         # v9: Der Kalender gehört der ganzen Familie
                self.familie.nachricht(text, quelle="Kalender", bleibt=True, wecken=True, profil=pid, hinweis=False,
                                       schluessel="kalender:" + schluessel)
        if len(erledigt) > 200:
            erledigt.intersection_update({k for k in erledigt if heute in k})

    # 8.0.305: Umfrage der Eltern (Telegram /umfrage) - das Kind wählt am Fernseher, das Ergebnis geht an alle Eltern
    def umfrage_stellen(self, frage, optionen, von=None, profil=None):
        """``profil``: Empfänger (v9), mit nur einem Profil nicht nötig."""
        profil = self.postfaecher.empfaenger(profil)
        frage = " ".join(str(frage or "").split())[:120]
        optionen = [" ".join(str(o).split())[:30] for o in optionen if str(o).strip()][:4]
        if not frage or len(optionen) < 2:
            raise ValueError("Eine Frage und mindestens zwei Antworten.")
        wer = (von or {}).get("name") or "Mama oder Papa"
        e = self.familie.nachricht(frage, art="umfrage", profil=profil, quelle="Frage von %s" % wer, bleibt=True, symbol="📊", wecken=True,
                               umfrage={"optionen": optionen, "von": wer})
        nr = e["nr"]
        self.telegram.melde_eltern("fragen", "📊 %s fragt: %s\n%s\n(Die Antwort kommt hier, sobald gewählt ist.)"
                                   % (wer, frage, " · ".join(optionen)), schluessel="umfrage-%s-%d" % (profil, nr))
        return nr

    def umfrage_antworten(self, nr, wahl):
        m = self.postfaecher.antworten(nr, wahl)
        kind = self.einstellungen.get("name") or "Euer Kind"
        text = "📊 %s – %s hat gewählt: %s" % (m["text"], kind, m["antwort"])
        if not self.telegram.abschliessen("umfrage-%s-%d" % (self.postfaecher.aktiv_id(), nr), text):   # nach einem Neustart: als neue Meldung
            self.telegram.melde_eltern("fragen", text)
        return m["antwort"]

    # 8.0.304: E-Mail fürs Kind (siehe post.py) - Kontakte und Freigaben durch die Eltern
    def post_aktiv(self):
        k = post_mod.konto_lade(self.ordner)
        return bool(k["aktiv"] and post_mod.bereit(k))

    def post_tv(self):
        return post_mod.fuer_tv(self.ordner) if self.post_aktiv() and self.postfach_da() else []

    def post_kontakte_tv(self):
        """Ziele zum Bilder-Teilen (Malen, Fotoalbum): freigegebene Mail-Kontakte."""
        return [{"id": g["id"], "name": g["name"], "symbol": g["symbol"]} for g in self.post_tv()]

    def _post_kontakt(self, chat):
        kid = str(chat or "")
        if not kid.startswith("mail:") or not self.post_aktiv() or not self.postfach_da():
            raise ValueError("Diesem Kontakt kannst du nicht schreiben.")
        return kid[5:]

    def post_kind_senden(self, chat, text="", foto=False, bild=None):
        """Das Kind schreibt eine Mail (Text, Foto vom Fernseher oder eigenes Bild). Sie wartet auf die Eltern."""
        if foto:
            roh = self.kind_foto_bild()
            if roh is None:
                raise ValueError("Noch kein Foto. Drück irgendwo die BLAUE Taste.")
            bild = (roh, "jpg")
        return self.post_wartet_melden(post_mod.entwurf(self.ordner, self._post_kontakt(chat), text, bild, self.uhr()))

    def post_wartet_melden(self, n):
        """Eine Mail des Kindes ist geschrieben: Eltern fragen. Nur bei Jugend/Erwachsen und nur, wenn die Eltern das so eingestellt
        haben, geht eine Mail an einen Kontakt ohne Freigabe raus. Rückgabe: Satz fürs Kind."""
        kind = self.einstellungen.get("name") or "Euer Kind"
        if not n["neu"] and n["status"] == "wartet" and self.briefkasten.regeln(profile_mod.STAMM_ID)["freigabe"] == "neue":
            threading.Thread(target=self._post_ohne_freigabe, args=(n, kind), name="post-senden", daemon=True).start()
            return "Deine Mail an %s geht jetzt raus. ✉️" % n["kontakt_name"]
        vorschau = (n["text"][:post_mod.KIND_TEXT_MAX] + ("\n🖼️ mit Bild" if n["anhaenge"] else "")) or "🖼️ Bild"
        betreff = "Betreff: %s\n" % n["betreff"] if n.get("betreff") else ""
        if n["neu"]:
            text = "✉️ %s möchte an eine NEUE Adresse schreiben: %s%s\n\n%s%s\n\n(Prüfen und ändern: Eltern-Seite → Postfach.)" % (
                kind, n["an"], " (%s)" % n["an_name"] if n.get("an_name") else "", betreff, vorschau)
            knoepfe = [[("✅ Kontakt erlauben und senden", "m:%s:k" % n["id"])], [("🚫 Nicht senden", "m:%s:n" % n["id"])]]
        else:
            text = "✉️ %s möchte eine Mail an %s %s schicken:\n\n%s%s\n\n(Ändern geht auf der Eltern-Seite → Postfach.)" % (
                kind, n["kontakt_symbol"], n["kontakt_name"], betreff, vorschau)
            knoepfe = [[("✅ Senden", "m:%s:s" % n["id"]), ("🚫 Nicht senden", "m:%s:n" % n["id"])]]
        self.telegram.melde_eltern("post", text, knoepfe=knoepfe, schluessel="post-" + n["id"])
        return "Mama oder Papa schauen kurz drüber, dann geht deine Mail an %s raus. ✉️" % n["kontakt_name"]

    def _post_ohne_freigabe(self, n, kind):
        try:
            post_mod.senden(self.ordner, n["id"], jetzt=self.uhr())
            self.telegram.melde_eltern("post", "✉️ %s hat %s %s eine Mail geschrieben (ohne Freigabe, so habt ihr es eingestellt)."
                                       % (kind, n["kontakt_symbol"], n["kontakt_name"]))
        except ValueError as fehler:
            log.warning("E-Mail: %s", fehler)
            self.telegram.melde_eltern("post", "⚠️ Eine Mail von %s ging nicht raus: %s\n(Eltern-Seite → Postfach)" % (kind, fehler))
        except Exception:   # noqa: BLE001 - eigener Faden: nichts verschlucken
            log.exception("E-Mail")

    def _post_stand_sagen(self, n, text, symbol):
        """Das Kind erfährt im Benachrichtigungs-Center, was aus seiner Mail geworden ist."""
        self.postfaecher.zustellen(text, "system", "Post", profil=profile_mod.STAMM_ID, wie="kurz", symbol=symbol, ziel="spiel-nachrichten",
                                   faden="mail:" + n["id"])

    def post_freigeben(self, nid, text=None, ohne_bild=False, betreff=None, von=None, kontakt=None):
        """``kontakt``: {"name", "symbol"} - bei einer neuen Adresse gehört die Freigabe des Kontakts dazu."""
        n = post_mod.senden(self.ordner, nid, text, ohne_bild, betreff, jetzt=self.uhr(), kontakt=kontakt)
        wer = (von or {}).get("name") or "Elternbereich"
        name = next((k["name"] for k in post_mod.lade(self.ordner)["kontakte"] if k["id"] == n["kontakt"]), n["an"])
        self._post_stand_sagen(n, "Deine Mail an %s ist raus!%s" % (name, " Mama oder Papa haben noch etwas geändert." if text is not None and n.get("geaendert") else ""), "📨")
        self.telegram.abschliessen("post-" + nid, "✅ Mail an %s verschickt (%s)." % (n["an"], wer))
        return n

    def post_ablehnen(self, nid, von=None, grund="", sperren=False):
        n = post_mod.ablehnen(self.ordner, nid, grund, sperren)
        self._post_stand_sagen(n, ("Deine Mail wurde nicht verschickt. %s" % n["grund"]) if n.get("grund") else
                               "Deine Mail wurde nicht verschickt. Frag Mama oder Papa, warum.", "💌")
        wer = (von or {}).get("name") or "Elternbereich"
        self.telegram.abschliessen("post-" + nid, "🚫 Mail an %s nicht verschickt (%s)." % (n["an"], wer))
        return n

    def post_absender_freigeben(self, nid, name=None, von=None):
        d = post_mod.lade(self.ordner)
        n = next((x for x in d["nachrichten"] if x["id"] == nid and x["richtung"] == "rein"), None)
        if not n:
            raise ValueError("Diese Mail gibt es nicht mehr.")
        if post_mod.kontakt_von(d, n["von"]):                     # Kontakt mit Warnung zum Absender: nur diese Mail zeigen
            k = post_mod.mail_zeigen(self.ordner, nid)
            self.telegram.abschliessen("post-" + nid, "✅ Die Mail von %s ist jetzt zu sehen (%s)." % (k["name"], (von or {}).get("name") or "Elternbereich"))
            return k
        k = post_mod.kontakt_speichern(self.ordner, {"name": name or n.get("von_name") or n["von"].split("@")[0], "adresse": n["von"]})
        self.telegram.abschliessen("post-" + nid, "✅ %s ist jetzt Kontakt (%s)." % (k["name"], (von or {}).get("name") or "Elternbereich"))
        return k

    def post_ignorieren(self, nid, von=None):
        post_mod.nachricht_loeschen(self.ordner, nid)
        self.telegram.abschliessen("post-" + nid, "🙈 Mail gelöscht (%s)." % ((von or {}).get("name") or "Elternbereich"))

    def _post_takt(self, jetzt):
        """Alle ABRUF_S Sekunden im Hintergrund abrufen (das Netz darf den Takt nie aufhalten)."""
        if not self.post_aktiv() or getattr(self, "_post_laeuft", False):
            return
        if self.monoton() - getattr(self, "_post_zuletzt", -1e9) < post_mod.ABRUF_S:
            return
        self._post_zuletzt, self._post_laeuft = self.monoton(), True

        def arbeiten():
            try:
                self.post_neu_melden(post_mod.abrufen(self.ordner))
                self._post_fehler = ""
            except ValueError as e:
                if str(e) != getattr(self, "_post_fehler", ""):
                    log.warning("E-Mail: %s", e)
                self._post_fehler = str(e)
            except Exception:   # noqa: BLE001 - nie den Server stören
                log.exception("E-Mail")
            finally:
                self._post_laeuft = False
        threading.Thread(target=arbeiten, name="post-abruf", daemon=True).start()

    def post_gelesen(self, chat):
        kid = self._post_kontakt(chat)
        post_mod.gelesen(self.ordner, kid)
        self.postfaecher.chat_gelesen({"mail:%s" % str(kid).split("mail:")[-1]})

    def post_neu_melden(self, neue):
        kind = self.profile.name(profile_mod.STAMM_ID)
        kontakte = {k["id"]: k for k in post_mod.lade(self.ordner)["kontakte"]}
        for n in neue:
            if n["status"] == "unbekannt":
                self.telegram.melde_eltern("post", "✉️ Mail von %s (%s) an %s – %s, euer Kind sieht sie nicht.\nBetreff: %s"
                                           % (n.get("von_name") or "Unbekannt", n["von"], kind,
                                              "Achtung, der Absender ist vielleicht gefälscht" if n.get("warnung") else "kein Kontakt", n.get("betreff") or "–"),
                                           knoepfe=[[("✅ Absender freigeben", "p:%s:j" % n["id"]), ("🙈 Löschen", "p:%s:n" % n["id"])]],
                                           schluessel="post-" + n["id"])
                continue
            k = kontakte.get(n["kontakt"]) or {"name": n["von"], "symbol": "✉️"}
            if self.briefkasten.regeln(profile_mod.STAMM_ID)["einsicht"] == "alles":
                inhalt = ": %s" % (n.get("betreff") or n["text"][:80])
            else:
                inhalt = "."
            self.telegram.melde_eltern("post", "✉️ %s hat Post von %s %s%s" % (kind, k["symbol"], k["name"], inhalt))
            try:
                self.familie.nachricht("Neue Post von %s! Schau in deine Nachrichten. ✉️" % k["name"], quelle="Post", symbol="✉️",
                                       chat="mail:%s" % n["kontakt"], profil=profile_mod.STAMM_ID)
            except ValueError:
                pass

    # 8.0.286: Sprachsteuerung (Erkennung auf dem Gerät, siehe hoeren.py)
    def _hoerer(self):
        if self._hoeren is None:
            self._hoeren = hoeren_mod.Hoeren(self.ordner, befehl=getattr(self, "HOEREN_BEFEHL", None))
        return self._hoeren

    # 8.0.292: Franzi spricht (deutsche Piper-Stimme, siehe stimme.py)
    def _stimme(self):
        if getattr(self, "_stimme_obj", None) is None:
            self._stimme_obj = stimme_mod.Stimme(self.ordner, klang=lambda: (self.einstellungen.get("sprache") or {}).get("klang", stimme_mod.KLANG))
        return self._stimme_obj

    def stimme_an(self):
        return (self.einstellungen.get("sprache") or {}).get("franzi_stimme", True) is not False and self._stimme().bereit()

    def stimme_datei(self, text):
        return self._stimme().datei(text) if self.stimme_an() else None

    def stimme_vorab(self, texte):
        return self._stimme().vorab(texte if isinstance(texte, list) else []) if self.stimme_an() else 0

    def sprache_an(self):
        return bool((self.einstellungen.get("sprache") or {}).get("aktiv"))

    def hoeren_stand(self):
        return dict(self._hoerer().stand(), an=self.sprache_an(), hilfe=hoeren_mod.HILFE, max_s=hoeren_mod.HOEREN_MAX_S,
                    stimme=self.stimme_an(), stimme_da=self._stimme().bereit(),
                    stimme_schalter=(self.einstellungen.get("sprache") or {}).get("franzi_stimme", True) is not False,
                    klang=(self.einstellungen.get("sprache") or {}).get("klang", stimme_mod.KLANG))

    def hoeren_wecken(self):
        if self.sprache_an():
            self._hoerer().wecken()
            self.sprachmusik.wecken()                      # 9.0.6: die Musik-Namen holen, während das Kind spricht
        return self.hoeren_stand()

    def hoeren(self, art, pcm):
        """Aufnahme -> {"text", "sicher", "aktion"}. art: befehl (Startseite/Spiele), janein (Franzi fragt), diktat (Nachricht)."""
        if not self.sprache_an():
            raise ValueError("Die Sprachsteuerung ist aus – Mama oder Papa können sie einschalten.")
        if art == "diktat":                               # v9: Text für eine Nachricht; was gesagt wurde, steht nicht im Protokoll
            erg = self._hoerer().erkenne(pcm, [], frei=True)
            return dict(erg, aktion={"aktion": "text" if erg["text"] else "nichts"})
        art = "janein" if art == "janein" else "befehl"
        kacheln = self.kacheln() if art == "befehl" else ()
        musik = art == "befehl" and any(k["id"] == sprachmusik_mod.APP for k in kacheln)
        extra = kurzzeit_mod.saetze() + [s for saetze, _ in sprachantwort_mod.FRAGEN for s in saetze] + (self.sprachmusik.saetze() if musik else []) if art == "befehl" else []
        erg = self._hoerer().erkenne(pcm, hoeren_mod.grammatik(art, kacheln, extra))
        erg["aktion"] = self._sprache_deuten(erg["text"], art, kacheln, musik)
        if musik and erg["aktion"]["aktion"] in ("nichts", "musik_unbekannt"):
            # 9.0.6: Namen, die das Modell nicht als Wort kennt (fast alle englischen) - noch einmal frei hören und nach Klang suchen
            frei = self._hoerer().erkenne(pcm, [], frei=True)
            aktion = self._sprache_deuten(frei["text"], art, kacheln, musik)
            if aktion["aktion"] != "nichts":
                erg = dict(frei, aktion=aktion)
        log.info("Sprache (%s): „%s“ -> %s", art, erg["text"], erg["aktion"].get("aktion"))
        return erg

    def _sprache_deuten(self, text, art, kacheln, musik):
        if art == "befehl":
            kurz = kurzzeit_mod.deuten(text)                                       # 9.3: „Timer zehn Minuten“
            if kurz:
                return {"aktion": "sagen", "text": self.kurzzeit.sprechen(kurz)}
            frage = next((a for saetze, a in sprachantwort_mod.FRAGEN if text in saetze), None)
            if frage:
                return {"aktion": "sagen", "text": sprachantwort_mod.antwort(self, frage)}
            befehl = self.sprachmusik.befehl(text) if musik else None
            if befehl:
                return befehl
        aktion = hoeren_mod.deuten(text, art, kacheln)
        return aktion if aktion["aktion"] != "nichts" or not musik else self.sprachmusik.deuten(text) or aktion

    def band_songs(self):
        return {"songs": band_songs_mod.fuer_tv(self.ordner)}

    def band_songs_eltern(self):
        return {"songs": [dict(s, url="/api/band-song-audio?id=%s&v=%s" % (s["id"], s.get("groesse", 0)),        # 8.1: je Song einmal
                               stufen=[st["name"] for st in s.get("stufen") or []]) for s in band_songs_mod.lade(self.ordner)],
                "linien": [{"id": x["id"], "titel": x["titel"], "tempo": x["tempo"], "teilung": x.get("teilung", 1),
                            "takte": -(-len(x["schritte"]) // (4 * x.get("teilung", 1)))}
                           for x in bass_linien_mod.lade(self.ordner) + bass_linien_mod.LIEDER + band_songs_mod.stufen_linien(self.ordner)]}

    def band_songs_ordner(self):
        return os.path.join(self.ordner, band_songs_mod.ORDNER)

    def band_song_anlegen(self, angaben, pfad):
        """Gibt den ersten neuen Song zurück (Pakete mit vielen Songs: alle siehe band_songs_anlegen)."""
        return self.band_songs_anlegen(angaben, pfad)[0]

    def band_songs_anlegen(self, angaben, pfad):
        neu = band_songs_mod.speichern(self.ordner, angaben, pfad, self._linien_ids(), self.uhr())
        for song in neu:
            log.info("Band-Song angelegt: %s (%d KB)", song["titel"], song["groesse"] // 1024)
        return neu

    def band_song_aendern(self, sid, angaben):
        return band_songs_mod.aendern(self.ordner, str(sid or ""), angaben if isinstance(angaben, dict) else {}, self._linien_ids())

    def band_songs_schalten(self, d):
        with self.lock:
            return {"anzahl": band_songs_mod.schalten(self.ordner, d.get("ids"), d.get("an"))}

    def band_song_loeschen(self, sid):
        return band_songs_mod.loeschen(self.ordner, str(sid or ""))

    def band_song_datei(self, sid):
        return band_songs_mod.datei(self.ordner, str(sid or ""))

    def bass_linien_eltern(self):
        return {"linien": bass_linien_mod.lade(self.ordner)}

    def bass_linie_speichern(self, d):
        with self.lock:
            return bass_linien_mod.speichern(self.ordner, (d or {}).get("linie"), self.uhr())

    def bass_linie_loeschen(self, d):
        with self.lock:
            bass_linien_mod.loeschen(self.ordner, str((d or {}).get("id") or ""))

    def bass_abenteuer_eltern(self):
        """8.0.176: Fortschritt für die Eltern - Lernstand plus Übungs-Tagebuch (Serie, Minuten)."""
        return dict(self.bass_abenteuer(), tagebuch=self.familie.bass_tagebuch())

    def bass_abenteuer_mikro(self, d):
        d = d if isinstance(d, dict) else {}
        bass_lernen.mikro_einmessen(self.person_ordner, d.get("grund"), d.get("anschlag"), self.uhr())
        return self.bass_abenteuer()

    def mikro_messung(self):
        m = daten.lies_json(self._pfad("mikro.json"), {}) or {}
        if not isinstance(m, dict) or not isinstance(m.get("grund"), (int, float)) or m["grund"] <= 0.0002:
            return dict(self.MIKRO_VORGABE)          # 8.0.153: Einmessung mit Stille = 0 (Mikro lief noch an) zählt nicht
        return {**self.MIKRO_VORGABE, **{k: m[k] for k in ("grund", "sprechen", "zeit") if k in m}}

    def mikro_einmessen(self, grund, sprechen):
        zahl = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if not zahl(grund) or not zahl(sprechen) or not 0 <= grund < 1 or not 0 < sprechen <= 4:
            raise ValueError("Mikro: Messwerte ungültig.")
        if grund <= 0.0002:
            raise ValueError("In der Stille kam vom Mikro gar nichts an – kurz warten und nochmal einmessen.")
        if sprechen < grund * 2 + 0.01:
            raise ValueError("Beim Sprechen war es kaum lauter als in der Stille – bitte näher ans Mikro und nochmal.")
        m = {"grund": round(float(grund), 4), "sprechen": round(float(sprechen), 4), "zeit": self.uhr().isoformat(timespec="minutes")}
        daten.schreibe_json(self._pfad("mikro.json"), m)
        log.info("Mikro eingemessen: Stille %.3f, Sprechen %.3f.", m["grund"], m["sprechen"])
        return m

    def _pfad(self, name):
        return self.profile.ablage.pfad(name)                    # v9: Dateien der Person liegen beim aktiven Profil

    @property
    def person_ordner(self):
        return self.profile.ablage.person_ordner()

    def einstellungen_schreiben(self):
        self.profile.ablage.schreiben(self.einstellungen)

    def postfach_da(self):
        """v9: E-Mail gibt es nur im ersten Profil. Den Messenger hat jede Person für sich."""
        return self.profile.recht()["postfach"]

    def richtlinie_im_hintergrund(self):
        threading.Thread(target=self.richtlinie_aktualisieren, daemon=True).start()

    # 8.0.263: eigene Englisch-Wörter der Eltern vorsprechen (Piper im Datenordner, siehe sprechen.py)
    def englisch_eigene(self):
        return [str(w.get("en") or "") for w in ((self.einstellungen.get("inhalte") or {}).get("englisch") or []) if isinstance(w, dict) and w.get("en")]

    def englisch_ton_liste(self):
        return sprechen_mod.liste(self.ordner, self.englisch_eigene())

    def englisch_ton_starten(self):
        return self.sprecher.starte(self.englisch_eigene())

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
        self.einstellungen_schreiben()
        return retro or dict(ALTE_RETRO_GRENZE)

    # ------------------------------------------------------------ 8.1: Zeit & Regeln - Sperrzeiten mit fester Kennung
    def _zeit_81_migrieren(self):
        """Einmalig und wiederholbar: jede Sperrzeit bekommt eine feste Kennung (``id``), damit Umbenennen die Ausnahmen der
        Apps behält. Nichts anderes ändert sich (Zeiten, Ausnahmen, Bonus bleiben, wie sie sind)."""
        zeit = self.einstellungen.get("zeit")
        if not isinstance(zeit, dict) or not isinstance(zeit.get("sperrzeiten"), list):
            return
        neu = self._sperr_ids(zeit["sperrzeiten"])
        if neu:
            self.einstellungen_schreiben()
            log.info("8.0.277: Sperrzeiten haben jetzt eine feste Kennung (%s).", ", ".join(neu))

    @staticmethod
    def _sperr_ids(sperrzeiten):
        """Fehlende Kennungen ergänzen - Rückgabe: Namen der ergänzten Sperrzeiten."""
        vergeben = {s.get("id") for s in sperrzeiten if isinstance(s, dict)}
        ergaenzt = []
        for s in sperrzeiten:
            if isinstance(s, dict) and not s.get("id"):
                while True:
                    kennung = "s" + secrets.token_hex(3)
                    if kennung not in vergeben:
                        break
                s["id"] = kennung
                vergeben.add(kennung)
                ergaenzt.append(str(s.get("name", "?")))
        return ergaenzt

    @staticmethod
    def _ausnahmen_umstellen(liste, umbenannt, weg):
        if not isinstance(liste, list):
            return liste, False
        neu = []
        for name in liste:
            name = umbenannt.get(name, name)
            if name not in weg and name not in neu:
                neu.append(name)
        return neu, neu != liste

    def _ausnahmen_anwenden(self, spielzimmer, umbenannt, weg):
        """Ausnahmen („erlaubt in“) in apps.json und bei den eingebauten Spielen umstellen. Nur unter self.lock aufrufen.
        Rückgabe: Anzahl geänderter Apps."""
        anzahl = 0
        for werte in (spielzimmer or {}).values():
            if isinstance(werte, dict) and "sperr_erlaubt" in werte:
                werte["sperr_erlaubt"], geaendert = self._ausnahmen_umstellen(werte["sperr_erlaubt"], umbenannt, weg)
                anzahl += geaendert
        katalog = copy.deepcopy(self.katalog)
        katalog_anders = False
        for eintrag in katalog:
            if "sperr_erlaubt" in eintrag:
                eintrag["sperr_erlaubt"], geaendert = self._ausnahmen_umstellen(eintrag["sperr_erlaubt"], umbenannt, weg)
                anzahl += geaendert
                katalog_anders |= geaendert
        if katalog_anders:
            self.katalog = katalog_mod.pruefe_katalog(katalog)
            daten.schreibe_json(self._pfad("apps.json"), self.katalog)
        return anzahl

    def _sperr_namen_nachziehen(self, alt_zeit, neu):
        """Eltern haben Sperrzeiten umbenannt oder gelöscht (erkannt an der Kennung): die Ausnahmen der Apps ziehen mit."""
        alt = {s["id"]: s["name"] for s in (alt_zeit or {}).get("sperrzeiten") or [] if isinstance(s, dict) and s.get("id")}
        jetzt_da = {s["id"]: s["name"] for s in (neu.get("zeit") or {}).get("sperrzeiten") or [] if s.get("id")}
        umbenannt = {alt[k]: jetzt_da[k] for k in alt if k in jetzt_da and jetzt_da[k] != alt[k]}
        weg = {alt[k] for k in alt if k not in jetzt_da} - set(jetzt_da.values())
        if umbenannt or weg:
            anzahl = self._ausnahmen_anwenden(neu.get("spielzimmer"), umbenannt, weg)
            log.info("Sperrzeiten: %s%s - Ausnahmen bei %d Apps nachgezogen.",
                     ", ".join("%s → %s" % x for x in umbenannt.items()), (" gelöscht: " + ", ".join(sorted(weg))) if weg else "",
                     anzahl)

    def sperr_ausnahmen(self):
        """Für die Eltern: welche Apps in welcher Sperrzeit erlaubt sind, und Ausnahmen für Sperrzeiten, die es nicht mehr gibt."""
        namen = [s["name"] for s in self._regeln()["sperrzeiten"]]
        erlaubt = {n: [] for n in namen}
        veraltet = []
        for app in list(self.katalog) + self.spielzimmer():
            liste = app.get("sperr_erlaubt")
            if liste == "alle":
                for n in namen:
                    erlaubt[n].append(app.get("name", app["id"]))
                continue
            for n in liste or []:
                if n in erlaubt:
                    erlaubt[n].append(app.get("name", app["id"]))
                else:
                    veraltet.append({"app": app.get("name", app["id"]), "sperrzeit": n})
        return {"erlaubt": erlaubt, "veraltet": veraltet}

    def sperr_ausnahmen_aufraeumen(self):
        """Ausnahmen für Sperrzeiten, die es nicht mehr gibt, entfernen (nur auf Knopfdruck der Eltern)."""
        with self.lock:
            namen = {s["name"] for s in self._regeln()["sperrzeiten"]}
            alte = {x["sperrzeit"] for x in self.sperr_ausnahmen()["veraltet"]} - namen
            if not alte:
                return {"entfernt": 0}
            spielzimmer = copy.deepcopy(self.einstellungen.get("spielzimmer") or {})
            anzahl = self._ausnahmen_anwenden(spielzimmer, {}, alte)
            self.einstellungen["spielzimmer"] = spielzimmer
            self.einstellungen_schreiben()
        log.info("Veraltete Sperrzeit-Ausnahmen entfernt (%s) bei %d Apps.", ", ".join(sorted(alte)), anzahl)
        return {"entfernt": anzahl}

    def _lade_katalog(self):
        ablage = self.profile.ablage
        # v9: Nur das erste Profil darf auf den Werkskatalog mit offenen Apps zurückfallen (wie 8.x), sonst sind alle aus
        streng = bool(ablage.ersatz) or not ablage.aktiv()["stamm"]
        eintraege = daten.lies_json(self._pfad("apps.json"))
        if eintraege is None:
            if streng:
                return self._apps_aus("fehlt oder war nicht lesbar")
            eintraege = copy.deepcopy(katalog_mod.VORGABE)
            daten.schreibe_json(self._pfad("apps.json"), eintraege)
        korrigiert = False
        for eintrag in eintraege if isinstance(eintraege, list) else []:
            symbol = katalog_mod.SYMBOL_KORREKTUREN.get((eintrag.get("id"), eintrag.get("symbol"))) if isinstance(eintrag, dict) else None
            if symbol:
                eintrag["symbol"], korrigiert = symbol, True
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
                    if streng:
                        eintraege[-1]["aktiv"] = False
                    log.info("Katalog: %s ergänzt.", app_id)
                korrigiert = True
                self.einstellungen_schreiben()
        # 4.6: Retro-Spiele zählen zur Gaming-Zeit (einmal; die Eltern können es danach wieder ändern)
        if not self.einstellungen.get("gaming_46") and isinstance(eintraege, list):
            self.einstellungen["gaming_46"] = True
            for eintrag in eintraege:
                if isinstance(eintrag, dict) and eintrag.get("typ") == "konsole" and eintrag.get("zeit") == "zaehlt":
                    eintrag["zeit"] = "gaming"
                    log.info("4.6: %s zählt jetzt zur Gaming-Zeit.", eintrag.get("id"))
            korrigiert = True
            self.einstellungen_schreiben()
        korrigiert = self._bereiche_902(eintraege) or korrigiert
        self._bereiche_91()
        if korrigiert:
            try:
                daten.schreibe_json(self._pfad("apps.json"), eintraege)
            except OSError as fehler:                       # v9: gilt trotzdem und läuft beim nächsten Laden erneut
                log.error("apps.json nicht gespeichert: %s", fehler)
        try:
            return katalog_mod.pruefe_katalog(eintraege)
        except katalog_mod.KatalogFehler as fehler:
            if streng:
                log.error("apps.json ungültig:\n%s", fehler)
                return self._apps_aus("ist beschädigt")
            log.error("apps.json ungültig, Vorgabe gilt:\n%s", fehler)
            return katalog_mod.pruefe_katalog(copy.deepcopy(katalog_mod.VORGABE))

    def _bereiche_902(self, eintraege):
        """9.0.2: Vor Version 9 gab es Mein Tag, Familie und Ruhe nicht, deshalb liegen z. B. Gute Nacht unter Musik und das Wetter
        unter Internet. Einmal die alte Wahl lösen, dann ordnet die Startseite sie richtig ein; danach gilt wieder, was die Eltern wählen."""
        if self.einstellungen.get("bereiche_902") or not isinstance(eintraege, list):
            return False
        self.einstellungen["bereiche_902"] = True
        spiele, weg = self.einstellungen.get("spielzimmer"), []
        paare = [(e.get("id"), e) for e in eintraege if isinstance(e, dict)] + (list(spiele.items()) if isinstance(spiele, dict) else [])
        for app_id, e in paare:
            if app_id in katalog_mod.NEUER_ORT and isinstance(e, dict) and e.pop("bereich", None):
                weg.append(app_id)
        if weg:
            log.info("9.0.2: Bereich wieder automatisch: %s.", ", ".join(weg))
        self.einstellungen_schreiben()
        return bool(weg)

    def _bereiche_91(self):
        """9.1: neuer Bereich „Kreativ“. Malen lag mangels Alternative unter Ruhe, Lernen oder Spiele: einmal die alte Wahl lösen."""
        if self.einstellungen.get("bereiche_91"):
            return
        self.einstellungen["bereiche_91"] = True
        spiele = self.einstellungen.get("spielzimmer")
        for app_id in ("spiel-malen", "spiel-gestalten"):
            e = spiele.get(app_id) if isinstance(spiele, dict) else None
            if isinstance(e, dict) and e.pop("bereich", None):
                log.info("9.1: %s liegt jetzt im Bereich Kreativ.", app_id)
        self.einstellungen_schreiben()

    def _apps_aus(self, grund):
        """v9: Die App-Liste eines weiteren Profils ist nicht zu gebrauchen: alles aus, die Eltern schalten wieder ein.
        Eine beschädigte Datei bleibt liegen, bis die Eltern speichern."""
        if not self.profile.ablage.ersatz:
            self.profile.hinweis(self.profile.ablage.aktiv_id, "Die Liste der Apps %s. Alle Apps sind jetzt aus. Bitte im "
                                 "Elternbereich wieder einschalten." % grund)
        return katalog_mod.pruefe_katalog([dict(copy.deepcopy(a), aktiv=False) for a in katalog_mod.VORGABE])

    programm_which = staticmethod(programme_mod.finde)     # 8.0.245: in Tests austauschbar; 8.0.246: mit /usr/games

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
        archiv = archiv_mod.mit_serien(archiv_mod.einstellungen(self.einstellungen.get("archiv")), self.einstellungen.get("serien_ordner"))
        return [dict(e, **eigen.get(e["id"], {}), **({"start": archiv[archiv_mod.APP_ART[e["id"]]]["ordner"]}
                                                      if e["id"] in archiv_mod.APP_ART else {})) for e in SPIELZIMMER]

    # ------------------------------------------------------------ 6.9.47: Bildschirmschoner und Standby
    SCHONER_ARTEN = ("bautrupp", "franzi", "fotos")      # v10
    SCHONER_WAHL = (0, 2, 5, 10, 15, 30)            # Minuten ohne Eingabe; 0 = aus
    STANDBY_WAHL = (0, 15, 30, 60, 90, 120)          # 0 = aus (ab Werk)
    STANDBY_WARNUNG_S = 60

    def bildschirm(self):
        b = self.einstellungen.get("bildschirm") or {}
        rand = b.get("rand_prozent", 0)
        return {"schoner_min": b.get("schoner_min", 5) if b.get("schoner_min", 5) in self.SCHONER_WAHL else 5,
                "standby_min": b.get("standby_min", 0) if b.get("standby_min", 0) in self.STANDBY_WAHL else 0,
                "schoner_art": b.get("schoner_art") if b.get("schoner_art") in self.SCHONER_ARTEN else self.SCHONER_ARTEN[0],
                "rand_prozent": rand if rand in self.RAND_WAHL else 0}                     # 8.0.200: Bildrand-Ausgleich

    RAND_WAHL = (0, 1, 2, 3, 4, 5, 6, 7, 8)          # 8.0.200: % je Rand, um die der Kiosk alles verkleinert (Overscan des TV)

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
        return self.meintag_verwaltung._routine_laeuft()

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
        eigene = [s for s in self.familie.album() if s.get("seit")]
        return {"franzi": franzi_posen, "dinge": dinge, "emoji": [s["symbol"] for s in eigene if not s.get("bild")],
                "bilder": [{"name": s["name"], "bild": s["bild"]} for s in eigene if s.get("bild")], "naechste_runden": naechste}

    # ------------------------------------------------------------ 6.9.52: Bild-Plätze (eigene Bilder statt der Vorgaben)
    def _bildplatz_ordner(self):
        return self._pfad(os.path.join("bilder", "plaetze"))

    def bildplatz_datei(self, platz):
        """Pfad eines eigenen Bildes für einen Platz (z. B. "raeume/raum-1.jpg") oder None."""
        if platz not in bilder_mod.BILDPLAETZE:
            return None
        pfad = os.path.join(self._bildplatz_ordner(), platz.replace("/", "__"))
        return pfad if os.path.isfile(pfad) and bilder_mod.heil(pfad) else None     # v9 P19: kaputt = mitgelieferte Grafik

    def bild_datei(self, platz):
        """v9 P13: Was statt der mitgelieferten Grafik gilt: eigenes Bild, sonst der gewählte Bildersatz, sonst None."""
        return self.bildplatz_datei(platz) or self.bildersatz.datei(platz)

    def bildplaetze(self):
        gemalt, streifen = self.nachmalen_gemalt(), self.bildplatz_bilder()
        return [{"platz": p, "name": n, "gruppe": g, "min": list(m), "alpha": a, "eigen": bool(self.bildplatz_datei(p)),
                 "satz": bool(self.bildersatz.datei(p)),                           # v9 P13: Bild aus dem gewählten Bildersatz
                 "bilder": streifen.get(p, 1), "streifen": p in bilder_mod.STREIFEN_PLAETZE,     # 8.0.158: Animation
                 "teil": bilder_mod.HUEPFEN_TEIL.get(p, ""),                       # 8.0.136: Untergruppe bei „Franzi hüpft“
                 "gemalt": p in gemalt,                                            # 8.0.150: vom Kind am TV als gemalt markiert
                 "vorgabe": bilder_mod.vorgabe_url(p), "ideal": list(bilder_mod.EMPFOHLEN.get(p, m)),   # Spiel-Grafiken
                 "spiel": bilder_mod.spiel_ordner(p) or "", "gezeichnet": p in bilder_mod.SPIEL_NUR_EIGEN}
                for p, (n, g, m, _, a) in bilder_mod.BILDPLAETZE.items()]

    def spielbilder(self, spiel):
        """Spiel-Grafiken mit eigenem Bild der Eltern: {name: Adresse} - das Spiel lädt beim Öffnen nur diese (Pi 3)."""
        aus = {}
        for p in bilder_mod.BILDPLAETZE:
            if bilder_mod.spiel_ordner(p) != spiel:
                continue
            pfad = self.bild_datei(p)
            if pfad:
                aus[p.rsplit("/", 1)[1].rsplit(".", 1)[0]] = "/bilder/%s?v=%d" % (p, int(os.path.getmtime(pfad)))
        return aus

    # ------------------------------------------------------------ 8.0.150: Bilder zum Nachmalen (Kind am TV)
    def _nachmalen_pfad(self):
        return self._pfad("nachmalen.json")

    def nachmalen_gemalt(self):
        d = daten.lies_json(self._nachmalen_pfad(), {}) or {}
        return {p for p in (d.get("gemalt") or []) if p in bilder_mod.BILDPLAETZE} if isinstance(d, dict) else set()

    def nachmalen_stand(self):
        """Alle Spiel-Bilder in Gruppen - je Bild die Adresse (eigenes Bild hat Vorrang), gemalt (Haken des Kindes), eigen (schon im Spiel)."""
        gemalt, streifen = self.nachmalen_gemalt(), self.bildplatz_bilder()
        gruppen = []
        for gruppe, plaetze in bilder_mod.nachmal_gruppen():
            gruppen.append({"name": gruppe, "bilder": [
                {"platz": p, "name": bilder_mod.BILDPLAETZE[p][0], "url": "/bilder/" + p, "gemalt": p in gemalt,
                 "eigen": bool(self.bildplatz_datei(p)), "bilder": streifen.get(p, 1)} for p in plaetze]})
        return {"gruppen": gruppen}

    def nachmalen_markieren(self, platz, gemalt):
        platz = str(platz or "")
        if platz not in bilder_mod.BILDPLAETZE:
            raise ValueError("Unbekanntes Bild.")
        with self.lock:
            menge = self.nachmalen_gemalt()
            (menge.add if gemalt else menge.discard)(platz)
            daten.schreibe_json(self._nachmalen_pfad(), {"gemalt": sorted(menge)})
        return {"ok": True, "gemalt": bool(gemalt)}

    def bildplatz_speichern(self, platz, inhalt, bilder=1):
        bilder = bilder_mod.streifen_zahl(bilder or 1)
        bilder_mod.pruefe_bildplatz(platz, inhalt, bilder)
        ordner = self._bildplatz_ordner()
        os.makedirs(ordner, exist_ok=True)
        ziel = os.path.join(ordner, platz.replace("/", "__"))
        with self.lock:
            with open(ziel + ".neu", "wb") as f:
                f.write(inhalt)
            os.replace(ziel + ".neu", ziel)
            self._bildplatz_bilder_merken(platz, bilder)
        log.info("Eigenes Bild für %s gespeichert (%d KB, %d Bild(er)).", platz, len(inhalt) // 1024, bilder)

    # 8.0.158: Bilder im Streifen (Animation) je Bild-Platz - nur Einträge mit mehr als einem Bild
    def bildplatz_bilder(self):
        d = daten.lies_json(os.path.join(self._bildplatz_ordner(), "streifen.json"), {}) or {}
        return {p: n for p, n in d.items() if p in bilder_mod.STREIFEN_PLAETZE and isinstance(n, int) and 1 < n <= bilder_mod.STREIFEN_MAX} \
            if isinstance(d, dict) else {}

    def _bildplatz_bilder_merken(self, platz, n):
        alle = self.bildplatz_bilder()
        if n > 1:
            alle[platz] = n
        else:
            alle.pop(platz, None)
        os.makedirs(self._bildplatz_ordner(), exist_ok=True)
        daten.schreibe_json(os.path.join(self._bildplatz_ordner(), "streifen.json"), alle)

    def bildplatz_bilder_aendern(self, platz, bilder):
        """Nur die Zahl der Bilder ändern (das Bild bleibt) - wenn die Erkennung danebenlag."""
        pfad = self.bildplatz_datei(platz)
        if not pfad or platz not in bilder_mod.STREIFEN_PLAETZE:
            raise ValueError("Hier gibt es kein eigenes Bild, das eine Animation sein kann.")
        with open(pfad, "rb") as f:
            _, b, h = bilder_mod.art_und_groesse(f.read(65536))
        n = bilder_mod.streifen_pruefen(b, h, bilder)
        with self.lock:
            self._bildplatz_bilder_merken(platz, n)
        return {"ok": True, "bilder": n}

    def bildplatz_zuruecksetzen(self, platz):
        pfad = os.path.join(self._bildplatz_ordner(), platz.replace("/", "__"))
        if platz in bilder_mod.BILDPLAETZE and os.path.isfile(pfad):         # v9 P19: auch ein kaputtes Bild lässt sich entfernen
            os.remove(pfad)
            with self.lock:
                self._bildplatz_bilder_merken(platz, 1)
            log.info("Bild-Platz %s zurück zur Vorgabe.", platz)

    def archiv(self):
        return self.medienarchiv.archiv()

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
        return self.medienarchiv.metadaten_stand()

    def metadaten_holen(self, art, neu=False):
        return self.medienarchiv.metadaten_holen(art, neu)

    def metadaten_filme_liste(self):
        return self.medienarchiv.metadaten_filme_liste()

    def metadaten_suche(self, text):
        return self.medienarchiv.metadaten_suche(text)

    def metadaten_waehlen(self, pfad, tmdb_id, art):
        return self.medienarchiv.metadaten_waehlen(pfad, tmdb_id, art)

    def _film_aufgaben(self, ordner, oben, name):
        return self.medienarchiv._film_aufgaben(ordner, oben, name)

    def metadaten_cover(self, app_id, ordner):
        return self.medienarchiv.metadaten_cover(app_id, ordner)

    def metadaten_fuer_tv(self, art):
        return self.medienarchiv.metadaten_fuer_tv(art)

    def archiv_bereit(self, art):
        return self.medienarchiv.archiv_bereit(art)

    def _archiv_eintrag_app(self, app, pfad):
        return self.medienarchiv._archiv_eintrag_app(app, pfad)

    def _start_app(self, app, jetzt, sicher):
        """v9: Darf das aktive Profil diese App jetzt starten? Entscheidet rechte.py aus Schutzstufe und Zeit."""
        return rechte.pruefe_app(self.profile.recht(), app, rechte.Zeit(*self._start_zeit(app, jetzt, sicher)))

    def _start_zeit(self, app, jetzt, sicher):
        """6.9.41: Archiv-Kachel geht auch, wenn nur ein Belohnungs-Film gerade erlaubt ist."""
        ok, grund, art = self.konto.darf_starten(app, jetzt, uhr_sicher=sicher)
        if ok and zeitkonto.ist_gaming(app):                 # 8.0.214: Franzis Laune hat Folgen
            sperre = self._laune_sperre(jetzt)
            if sperre:
                return False, sperre, "laune"
        if ok and erst_lernen(app):                          # 6.9.66: Erst-dann · 8.0.64: je App einstellbar
            fehlt = self._erst_dann_offen(jetzt)
            if fehlt:
                return False, fehlt, "lernen"              # 8.0.49: eigene Art - am TV „📚 erst lernen“, nicht „Zeit um“
        if ok or (app or {}).get("id") not in archiv_mod.APP_ART:
            return ok, grund, art
        a = self.archiv()[archiv_mod.APP_ART[app["id"]]]
        for pfad, flaggen in a["freigaben"].items():
            if any(flaggen.values()) and (app["id"] != videothek_mod.APP or self.videothek.archiv_frei(pfad)) and self.konto.darf_starten(archiv_mod.als_belohnung(app, flaggen), jetzt, uhr_sicher=sicher)[0]:
                return True, "", ""
        if app["id"] == videothek_mod.APP and sicher and self.videothek.oeffenbar(jetzt):      # v9: Leihfilme kosten keine Zeit
            return True, "", ""
        return ok, grund, art

    def archiv_inhalt(self, art):
        return self.medienarchiv.archiv_inhalt(art)

    def _hoerbuch_app(self, app_id):
        return self.medienarchiv._hoerbuch_app(app_id)

    def hoerbuch_laeuft(self):
        return self.medienarchiv.hoerbuch_laeuft()

    def hoerbuch_liste(self, app_id, pfad=''):
        return self.medienarchiv.hoerbuch_liste(app_id, pfad)

    def hoerbuch_cover(self, app_id, ordner):
        return self.medienarchiv.hoerbuch_cover(app_id, ordner)

    def hoerbuch_datei(self, app_id, pfad):
        return self.medienarchiv.hoerbuch_datei(app_id, pfad)

    def still(self):
        """Gute-Nacht-Modus: Hörbuch spielt, Einschlafbild oder Fernseher für die Nacht aus - dann keine Töne
        (kein Gong, kein Countdown), Erinnerungen warten bis morgen (Entscheidung 9.3)."""
        return self.nachtruhe or self.hoerbuch_laeuft() or self.monoton() < self._dunkel_bis

    FORTSCHRITT_MAX = 120

    def hoerbuch_stand(self, app_id, ordner, titel, sekunde, spielt=False, dunkel=False, dauer=0, fertig=False, was=""):
        return self.medienarchiv.hoerbuch_stand(app_id, ordner, titel, sekunde, spielt, dunkel, dauer, fertig, was)

    FAVORITEN_MAX = 300

    def favoriten(self, app_id):
        """6.9.48: Lieblingslieder/-filme je App (Pfade), z. B. für die Musik-Seite."""
        self._hoerbuch_app(app_id)
        alle = list((daten.lies_json(self._pfad("hoerbuch.json")) or {}).get(app_id + "#favoriten") or [])
        shop = self.shop_von(app_id)
        return shop.nur_eigene(alle) if shop else alle

    def shop_von(self, app_id):
        """Musik- oder Hörbuch-Shop zu einer Kachel, sonst None."""
        return {self.musikshop.APP: self.musikshop, self.hoerbuchshop.APP: self.hoerbuchshop}.get(app_id)

    def shop_art(self, art):
        return self.hoerbuchshop if art == "hoerbuch" else self.musikshop

    def shop_pruefen(self, app_id, pfad):
        shop = self.shop_von(app_id)
        if shop and not shop.frei(pfad):
            raise ValueError("Das steht noch im %s." % shop.WO if shop.an() else "Das ist gerade nicht freigegeben.")

    def favorit_setzen(self, app_id, pfad, an):
        app = self._hoerbuch_app(app_id)
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not pfad:
            raise ValueError("Was soll gemerkt werden?")
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(pfad) not in self.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            raise ValueError("Das ist gerade nicht freigegeben.")
        self.shop_pruefen(app_id, pfad)
        with self.lock:
            alle = daten.lies_json(self._pfad("hoerbuch.json")) or {}
            liste = [x for x in (alle.get(app_id + "#favoriten") or []) if x != pfad]
            if an:
                liste = [pfad] + liste
            alle[app_id + "#favoriten"] = liste[:self.FAVORITEN_MAX]
            daten.schreibe_json(self._pfad("hoerbuch.json"), alle)
        log.debug("Favorit %s %s: %s", app.get("id"), "an" if an else "aus", pfad)
        return self.favoriten(app_id)

    # 8.0.17: Playlisten - die Eltern legen Listen an (Name + Symbol), das Kind füllt sie am Fernseher
    PLAYLISTEN_VORGABE = [{"id": "party", "name": "Party", "symbol": "🎉"}, {"id": "schlafen", "name": "Einschlafen", "symbol": "🌙"},
                          {"id": "unterwegs", "name": "Unterwegs", "symbol": "🚗"}]
    PLAYLISTEN_MAX, PLAYLIST_TITEL_MAX = 8, 200

    def playlisten_def(self):
        return self.medienarchiv.playlisten_def()

    def playlisten(self, app_id):
        return self.medienarchiv.playlisten(app_id)

    def playlist_titel(self, app_id, liste, pfad, an):
        return self.medienarchiv.playlist_titel(app_id, liste, pfad, an)

    def hoerbuch_schlaf_ende(self, grund=''):
        return self.medienarchiv.hoerbuch_schlaf_ende(grund)

    # ------------------------------------------------------------ 6.1: Standby nur, wenn der Wecker sicher ist
    WECKER_VORLAUF = timedelta(hours=18)

    def geraet_info(self):
        return daten.lies_json(self._pfad("geraet.json")) or {}

    def hardware(self):
        """8.0.186: kurzer Blick auf RAM, CPU, Temperatur, Speicherplatz (nur auf Knopfdruck im Elternbereich)."""
        return hardware_mod.abfragen(self.ordner)

    def _frei_am(self, tag):
        """8.0.90: Ferien oder Feiertag an diesem Tag? (für „Wecker nur an Schultagen / nur an freien Tagen“)"""
        try:
            return bool(zeitkonto.in_ferien(tag, self._regeln()))
        except Exception:   # noqa: BLE001 - im Zweifel wie bisher klingeln
            return False

    def wecker_naechster(self):
        return self.weckerverwaltung.wecker_naechster()

    def wecker_bald(self, jetzt=None):
        return self.weckerverwaltung.wecker_bald(jetzt)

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
             "leistung": ("leistung", "30"),                                # 8.0.74: Leistung am Gerät messen
             "nachtbitte": ("nachtbitte", ""),                              # 9.0.11: Franzi bittet nachts um Ruhe
             "bildrand": ("anker", "#bildrand")}                            # 8.0.200: Prüfbild für den Bildrand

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
        elif art == "nachtbitte":
            if not self.franzi_welt.nachtbitte("Test der Eltern"):
                raise ValueError("Am Fernseher läuft gerade etwas – bitte erst beenden.")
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

    def wecker(self):
        return self.weckerverwaltung.wecker()

    def wecker_toene(self):
        return self.weckerverwaltung.wecker_toene()

    def wecker_ton_adresse(self, pfad):
        return self.weckerverwaltung.wecker_ton_adresse(pfad)

    def wecker_liste_setzen(self, liste):
        return self.weckerverwaltung.wecker_liste_setzen(liste)

    def _wecker_takt(self, jetzt):
        return self.weckerverwaltung._wecker_takt(jetzt)

    def wecker_testen(self, nr):
        return self.weckerverwaltung.wecker_testen(nr)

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
        if not test:
            self.postfaecher.zustellen("Der Wecker um %s Uhr hat geklingelt." % eintrag["zeit"], "wecker", wie="still")
        with self.lock:
            self.aktuell = None

    def wecker_aktion(self, aktion):
        return self.weckerverwaltung.wecker_aktion(aktion)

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
        self.postfaecher.zustellen("Du hast um Hilfe gerufen. %s" % ("%s weiß Bescheid." % " und ".join(namen) if len(namen) == 1 else
                                   "%s wissen Bescheid." % " und ".join(namen) if namen else "Bitte geh zu einem Erwachsenen."),
                                   "hilfe", wie="still")                       # die Antwort steht schon auf dem Bildschirm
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
        fragen.append({"nr": nr, "host": host, "zeit": self.uhr().strftime("%H:%M"), "stand": "offen", "mono": jetzt,
                       "profil": self.postfaecher.aktiv_id()})
        del fragen[:-self.FRAGEN_MAX]
        name = self.einstellungen.get("name") or "Dein Kind"
        self.telegram.melde_eltern("fragen", "❓ %s möchte die Seite %s öffnen. (oder /erlauben %d · /ablehnen %d)"
                                   % (name, host, nr, nr), knoepfe=[[("✅ Erlauben", "f:%d:j" % nr), ("🚫 Ablehnen", "f:%d:n" % nr)]],
                                   schluessel="frage-%d" % nr)                                 # 8.0.288: Knöpfe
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
        pid = self.postfaecher.aktiv_id()
        name = self.einstellungen.get("name") or "Dein Kind"
        rest_text = "ohne Limit" if rest is None else "noch %d min" % (rest // 60)
        self.telegram.melde_eltern("fragen", "🙋 %s bittet um mehr Zeit (heute %s)." % (name, rest_text),
                                   knoepfe=[[("➕ 15 min", "z:15:" + pid), ("➕ 30 min", "z:30:" + pid)], [("🚫 Heute nicht", "z:0:" + pid)]],
                                   schluessel="zeitbitte-" + pid)                                      # 8.0.288: Knöpfe statt /zeit
        log.info("Bitte um Zeit an die Eltern (%s, %d. heute).", rest_text, self._zeitbitte["anzahl"])
        return dict(self.zeitbitte_stand(), schon=False)

    def zeitbitte_beantworten(self, minuten, von=None, profil=None):
        """Telegram /zeit … (minuten = Zahl oder 'frei') oder /keinezeit (None). Rückgabe: war eine Bitte offen?"""
        pid = profil or self.postfaecher.aktiv_id()
        b = self._zeitbitte if pid == self.postfaecher.aktiv_id() else self.profile.beiseite(pid, "_zeitbitte")      # v9: wer gefragt hat
        if not b or b["stand"] != "offen" or b["tag"] != self.uhr().date().isoformat():
            return False
        b["stand"], b["minuten"] = ("ja", minuten) if minuten else ("nein", None)
        if not minuten:
            self.familie.nachricht("Mama oder Papa sagen: Heute gibt es keine Extra-Zeit mehr.", quelle="Antwort", art="eltern", profil=pid)
        wer = (von or {}).get("name") or "Eltern-Seite"                                     # 8.0.288: Meldung bei allen Eltern ändern
        self.telegram.abschliessen("zeitbitte-" + pid, "🙋 Bitte um mehr Zeit (%s Uhr): %s (%s)." % (
            b["zeit"], "ohne Limit" if minuten == "frei" else "+%s min" % minuten if minuten else "heute nicht", wer))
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
    ERINNERN_TEXT = {"ranzen": "Packen wir jetzt den Ranzen? Bis 18 Uhr gibt's einen Extra-Diamanten! 💎",
                     "lernen": "Hast du Lust auf eine Lernrunde? Das füllt unsere Schatztruhe! 🧰",
                     "lernen2": "Noch zwei Lernrunden – dann ist die heutige Aufgabe geschafft! 🎓",
                     "bass": "Spielst du mir heute noch was auf dem Bass vor? 5 Minuten reichen schon! 🎸"}

    def motivation_einst(self):
        einst = motivation_mod.einstellungen(self.einstellungen.get("motivation"))
        return dict(einst, aktiv=False) if self.profile.sachlich() else einst          # v9 (P11): Jugendliche ohne Franzi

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
        ctx["bass_min"] = self.bass_heute_min(jetzt) if self.bass_an() else None          # 8.0.314
        return ctx

    def bass_an(self):
        """8.0.314: Ist die Kachel Bass-Abenteuer eingeschaltet?"""
        return next((e for e in self.spielzimmer() if e["id"] == "spiel-bassabenteuer"), {}).get("aktiv", True) is not False

    def bass_heute_min(self, jetzt):
        return int((self.familie.zustand.get("bass_tage") or {}).get(jetzt.date().isoformat(), 0)) // 60

    def motivation_takt(self, jetzt):
        einst = self.motivation_einst()
        if not einst["aktiv"]:
            return []
        if self.monoton() < getattr(self, "_motivation_wartet", 0):
            return []
        with self.lock:
            vorher = copy.deepcopy(self.motivation.z)
            ereignisse = self.motivation.takt(einst, self._motivation_kontext(jetzt), jetzt)
            if not ereignisse:
                return []
            try:                                                  # v9: erst die Diamanten, dann „erledigt“ merken, dann erst Bescheid geben
                self._motivation_buchen(einst, ereignisse, jetzt)
                self.motivation.speichern()
            except (diamanten_mod.SpeicherFehler, OSError) as fehler:
                self.motivation.z = vorher                        # nichts gilt als belohnt - in einer Minute noch einmal
                self._motivation_wartet = self.monoton() + 60
                log.error("Tagesaufgaben: %s", fehler)
                return []
        for art, wert, n in ereignisse:
            if art == "erledigt":
                text = "⭐ Aufgabe geschafft: %s!" % motivation_mod.AUFGABEN[wert][0] + (
                    " Und weil du so früh warst: noch %s dazu!" % belohnungen_mod.text(self.belohnungen()["ranzen_frueh"])
                    if n > 1 and self.belohnungen()["ranzen_frueh"] and self.diamanten.erlaubt() else "")
                self.familie.nachricht(text, quelle="Franzi", art="belohnung", sachlich="Tagesaufgabe geschafft: %s." % motivation_mod.AUFGABEN[wert][0])
            elif art == "alle":
                self.familie.nachricht("🔥 Alle Aufgaben von heute geschafft! %d %s am Stück – ich bin so stolz auf dich!" % (wert, "Tag" if wert == 1 else "Tage"),
                                       art="belohnung", sachlich="Alle Tagesaufgaben geschafft, %d %s am Stück." % (wert, "Tag" if wert == 1 else "Tage"),
                                       quelle="Franzi", bleibt=True, symbol="📺")
                self.franzi_erlebnis("aufgabe")
                if motivation_mod.serie_belohnt(einst, wert):                  # 8.0.84: Serien-Belohnung
                    self._serie_belohnen(einst, wert, jetzt)
            elif art == "erinnern":
                self.familie.nachricht(self.ERINNERN_TEXT.get(wert, "Denkst du an deine Aufgaben?"), quelle="Franzi",
                                       sachlich="Heute noch offen: %s." % motivation_mod.AUFGABEN[wert][0], bleibt=True, symbol="📺")
            elif art == "truhe_bereit":
                inhalt = motivation_mod.truhen_inhalt(einst, self.franzi()["aktiv"])
                self.familie.nachricht("🧰 Die Schatztruhe der Woche ist voll! Am Sonntag geht sie auf%s." % (
                    " – darin: " + ", ".join(inhalt) if inhalt else ""), quelle="Franzi", bleibt=True, symbol="📺")
            elif art == "truhe_offen":
                self._truhe_oeffnen(einst, jetzt)
            elif art == "sticker":
                self.familie.sticker(wert)
        return ereignisse

    def _motivation_buchen(self, einst, ereignisse, jetzt):
        for art, wert, n in ereignisse:
            if art == "erledigt":
                je = self.belohnungen()                           # n = 2: Ranzen früh gepackt
                n = je["tagesaufgabe"] + (je["ranzen_frueh"] if n > 1 else 0)
                n2 = self.laune_sterne(n, wert in ("lernen", "lernen2", "lesen", "bass"))                # 8.0.214: gelangweilt
                if n2:
                    self.diamanten_geben(n2, "⭐ Tagesaufgabe: %s" % motivation_mod.AUFGABEN[wert][0]
                                         + (" (doppelt – Franzi war gelangweilt)" if n2 > n else ""), "aufgaben",
                                         "tagesaufgabe:%s:%s" % (jetzt.date().isoformat(), wert))
            elif art == "alle":
                if self.belohnungen()["alle_aufgaben"]:
                    self.diamanten_geben(self.belohnungen()["alle_aufgaben"], "🔥 Alle Aufgaben des Tages", "aufgaben",
                                         "alle:%s" % jetzt.date().isoformat())
                if motivation_mod.serie_belohnt(einst, wert):
                    self._serie_buchen(einst, wert, jetzt)
            elif art == "truhe_offen":
                self._truhe_buchen(einst, jetzt)

    def _truhe_buchen(self, einst, jetzt):
        if einst["belohnung_sterne"]:
            self.diamanten_geben(einst["belohnung_sterne"], "🧰 Schatztruhe der Woche", "aufgaben",
                                 "truhe:%s" % motivation_mod.woche_von(jetzt.date()))

    def _serie_buchen(self, einst, serie, jetzt):
        if einst["serie_sterne"]:
            self.diamanten_geben(einst["serie_sterne"], "🔥 %d Tage am Stück" % serie, "aufgaben", "serie:%s" % jetzt.date().isoformat())

    def _truhe_oeffnen(self, einst, jetzt):
        """8.0.84: Die Schatztruhe geht auf - Diamanten, Überraschung für Franzi und die eigene Belohnung der Eltern."""
        bekommen = []
        self._truhe_buchen(einst, jetzt)
        if einst["belohnung_sterne"] and self.diamanten.erlaubt():
            bekommen.append("%d %s" % (einst["belohnung_sterne"], "Diamant" if einst["belohnung_sterne"] == 1 else "Diamanten"))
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
        """8.0.84: alle N Tage am Stück eine kleine Belohnung."""
        teile = []
        self._serie_buchen(einst, serie, jetzt)
        if einst["serie_sterne"] and self.diamanten.erlaubt():
            teile.append("%d %s" % (einst["serie_sterne"], "Diamant" if einst["serie_sterne"] == 1 else "Diamanten"))
        if not teile:                                              # erwachsenes Profil: Diamanten gibt es hier nicht
            return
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
        aus["dia"] = self.belohnungen()["tagesaufgabe"] if self.diamanten.erlaubt() else 0                      # 9.0.6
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
        wer_fragt = f.get("profil") if f.get("profil") in self.postfaecher.ids() else None
        if ja:
            self.domains_erlauben([f["host"]])
            self.familie.nachricht("Mama oder Papa sagen ja: %s geht jetzt. Öffne die Seite einfach nochmal." % f["host"],
                                   quelle="Antwort", art="eltern", profil=wer_fragt)
        else:
            self.familie.nachricht("Mama oder Papa sagen: %s lieber nicht." % f["host"], quelle="Antwort", art="eltern", profil=wer_fragt)
        # 8.0.61: Bestätigung an die (anderen) Eltern - wer per Telegram geantwortet hat, bekommt dort schon die Antwort
        wer = (von or {}).get("name") or "Eltern-Seite"
        ergebnis = ("✅ %s ist jetzt erlaubt (%s) – das Kind hat am Fernseher Bescheid bekommen." if ja
                    else "🚫 %s bleibt gesperrt (%s) – das Kind hat am Fernseher Bescheid bekommen.") % (f["host"], wer)
        if not self.telegram.abschliessen("frage-%d" % nr, ergebnis):          # 8.0.288: die Frage selbst ändert sich bei allen
            self.telegram.melde_eltern("fragen", ergebnis, ausser=(von or {}).get("id"))
        log.info("Frage %d (%s): %s", nr, f["host"], f["stand"])
        return {k: v for k, v in f.items() if k != "mono"}

    def franzi(self):
        return self.franzi_welt.franzi()

    def franzi_jetzt(self):
        return self.franzi_welt.franzi_jetzt()

    def franzi_sichtbar(self):
        return self.franzi_welt.franzi_sichtbar()

    def nachtzimmer(self):
        return self.franzi_welt.nachtzimmer()

    def franzi_laune(self):
        return self.franzi_welt.franzi_laune()

    def franzi_laune_setzen(self, art, minuten):
        vorher = self.laune_jetzt()
        info = self.franzi_welt.franzi_laune_setzen(art, minuten)
        neu = art != vorher                                  # 9.0.10: nochmal antippen verlängert nur
        if neu and art == "aufgedreht":
            self._runde = {"app": None, "s": 0, "gewarnt": False}      # die 10 Minuten zählen ab jetzt, mit Vorwarnung
        text = franzi_mod.LAUNE_KIND.get(art)
        if neu and text and self.franzi()["aktiv"]:
            self.postfaecher.zustellen(text, "system", "Franzi", wie="kurz", ziel="spiel-franzi")
        if neu and art == "stolz":                           # 8.0.214, 9.0.6: Stolz bringt sofort Diamanten
            jetzt = self.uhr()
            if self.belohnen("stolz", "🤩 Franzi ist stolz", "franzi", "stolz:%s" % jetzt.isoformat(timespec="minutes")):
                self.postfaecher.zustellen("🤩 Franzi ist stolz auf dich – dafür gibt es %s!" % belohnungen_mod.text(self.belohnungen()["stolz"]),
                                           "belohnung", wie="kurz")
        return info

    # ------------------------------------------------------------ 8.0.214: Launen mit Folgen am Fernseher
    LAUNE_RUNDE_S = 10 * 60

    def laune_jetzt(self, jetzt=None):
        """Die von den Eltern vorgegebene Laune, solange sie gilt und Franzi an ist - sonst None."""
        z = self.franzi_zustand
        if not isinstance(z, dict) or not isinstance(z.get("laune"), dict):
            return None
        try:
            if not self.franzi()["aktiv"]:
                return None
        except Exception:   # noqa: BLE001 - beim Start (vor franzi_welt) gibt es noch keine Laune
            return None
        return franzi_mod.laune(z, jetzt or self.uhr())

    def _laune_sperre(self, jetzt):
        art = self.laune_jetzt(jetzt)
        if art == "muede":
            return "Franzi ist müde – heute nur Ruhiges: Filme, Bücher, Musik, Gute Nacht."
        if art == "traurig" and not franzi_mod.getroestet(self.franzi_zustand, jetzt) and self.franzi_sichtbar():   # 9.0.10: nur, wenn das Kind sie auch trösten kann
            return "Franzi ist traurig. Tröste sie: Öffne Franzi und streichle sie, dann gehen die Spiele wieder."
        return None

    def laune_sterne(self, n, lernen_oder_bewegung=True):
        """Bei „gelangweilt“ zählen Lernen und Bewegung doppelt."""
        return n * 2 if lernen_oder_bewegung and self.laune_jetzt() == "gelangweilt" else n

    def _laune_runde(self, app, sekunden, aktiv, laeuft):
        """Bei „aufgedreht“ dauert eine Spielrunde höchstens 10 Minuten (1 Minute vorher Warnung)."""
        app_id = (app or {}).get("id")
        if not zeitkonto.ist_gaming(app):
            self._runde = {"app": None, "s": 0, "gewarnt": False}
            return
        if self._runde["app"] != app_id:
            self._runde = {"app": app_id, "s": 0, "gewarnt": False}
        if aktiv:
            self._runde["s"] += sekunden
        if self.laune_jetzt() != "aufgedreht":
            return
        if self._runde["s"] >= self.LAUNE_RUNDE_S:
            self._runde = {"app": None, "s": 0, "gewarnt": False}
            self._warne("Franzi ist ganz aufgedreht – Zeit für eine Pause! Danach geht's weiter.")
            if laeuft:
                self._retro_beenden()
            self.zurueck()
        elif self._runde["s"] >= self.LAUNE_RUNDE_S - 60 and not self._runde["gewarnt"]:
            self._runde["gewarnt"] = True
            self._warne("Noch 1 Minute – Franzi ist aufgedreht, gleich ist Pause!")

    def _franzi_sterne(self, jetzt):
        return self.franzi_welt._franzi_sterne(jetzt)

    FRANZI_WARM_C = 70                       # 6.9.6: ab hier fächelt sich Franzi Luft zu (nur ein Satz, keine Wirkung)

    def _pi_temperatur(self):
        try:
            with open("/sys/class/thermal/thermal_zone0/temp", encoding="ascii") as f:
                return int(f.read().strip()) / 1000
        except (OSError, ValueError):
            return None

    def franzi_stand(self, besuch=False):
        return self.franzi_welt.franzi_stand(besuch)

    def franzi_tun(self, aktion, **werte):
        return self.franzi_welt.franzi_tun(aktion, **werte)

    def franzi_laerm_an(self, jetzt=None):
        return self.franzi_welt.franzi_laerm_an(jetzt)

    def franzi_laerm_melden(self, pegel, anteil, stumm=False):
        return self.franzi_welt.franzi_laerm_melden(pegel, anteil, stumm)

    nachtmikro = None                              # 9.0.11: misst am Gerät ohne Browser (nachtmikro.py), nur von __main__ gestartet

    def franzi_laerm_liste(self):
        return self.franzi_welt.franzi_laerm_liste()

    def _franzi_tv(self, jetzt, app_id, sekunden, aktiv):
        return self.franzi_welt._franzi_tv(jetzt, app_id, sekunden, aktiv)

    def franzi_erlebnis(self, art, menge=1):
        if art == "pause":                       # 9.0.6: immer ein Diamant, bei „gelangweilt“ doppelt (8.0.214), bis 3× am Tag
            heute, doppelt = self.uhr().date().isoformat(), self.laune_jetzt() == "gelangweilt"
            nr = next((n for n in range(1, belohnungen_mod.BEWEGUNG_TAG + 1) if not self.diamanten.finde("bewegung:%s:%d" % (heute, n))), None)
            if nr:
                self.belohnen("bewegung", "🤸 Bewegungspause" + (" (doppelt – Franzi war gelangweilt)" if doppelt else ""), "franzi",
                              "bewegung:%s:%d" % (heute, nr), 2 if doppelt else 1)
        return self.franzi_welt.franzi_erlebnis(art, menge)

    # ------------------------------------------------------------ 9.0.6: Belohnungen (belohnungen.py)
    def belohnungen(self):
        return belohnungen_mod.einstellungen(self.einstellungen.get("belohnungen"))

    def belohnen(self, art, grund, quelle, schluessel, mal=1):
        """Die eingestellte Zahl Diamanten für ``art`` buchen. Rückgabe: Anzahl (0 = abgeschaltet, schon gebucht oder kein Konto)."""
        n = self.belohnungen()[art] * mal
        try:
            return n if n and self.diamanten_geben(n, grund, quelle, schluessel) else 0
        except diamanten_mod.SpeicherFehler as fehler:
            log.error("%s: %s", grund, fehler)
            return 0

    def retro_abzeichen_neu(self, neue, anzahl):
        """9.3: Abzeichen aus Retro-Spielen bringen Diamanten (bis 5 am Tag), Andenken und eine kurze Meldung. Läuft im Abruf-Faden."""
        heute, n = self.uhr().date().isoformat(), 0
        with self.lock:
            for a in neue:
                nr = next((i for i in range(1, 6) if not self.diamanten.finde("retro-abzeichen:%s:%d" % (heute, i))), None)
                if nr is None:
                    break
                n += self.belohnen("retro_abzeichen", "🏅 %s (%s)" % (a["titel"][:40], a["spiel"][:30]), "retro", "retro-abzeichen:%s:%d" % (heute, nr))
        if neue:
            self.postfaecher.zustellen("🏅 Neues Abzeichen in %s: „%s“!%s" % (neue[0]["spiel"], neue[0]["titel"], " Dafür gibt es %s." % belohnungen_mod.text(n) if n else "") if len(neue) == 1
                                       else "🏅 %d neue Abzeichen aus deinen Retro-Spielen!%s" % (len(neue), " Dafür gibt es %s." % belohnungen_mod.text(n) if n else ""), "belohnung", wie="kurz")
        if anzahl:
            self.familie.erfolg("abzeichen", anzahl)
            self.abenteuer.aus_erfolg("abzeichen", leise=True)

    def diamanten_status(self, jetzt):
        """Kurz für die Startseite: Stand, heute verdient, das Sparziel. None = dieses Profil sammelt keine Diamanten."""
        k = self.diamanten
        if not k.erlaubt() or not (self.meintag_bereit() or self.motivation_einst()["aktiv"] or k.verdient):
            return None
        letzte = next((b for b in k.buchungen(3) if b["betrag"] > 0 and b["art"] == "verdienst"), None)
        return {"stand": k.verfuegbar, "verdient": k.verdient, "heute": k.tage.get(jetzt.date().isoformat(), 0),
                "grund": letzte["grund"] if letzte else "", "ziel": sparziel_mod.stand(self)}

    def _ueben_takt(self, jetzt):
        """Bass geübt und dazu gelernt - einmal am Tag. Die Schlüssel verhindern Doppeltes, der Merker nur unnötiges Nachsehen."""
        merker = (self.profile.ablage.aktiv_id, jetzt.date().isoformat())
        if getattr(self, "_ueben_fertig", None) == merker or not self.bass_an() or self.bass_heute_min(jetzt) < motivation_mod.BASS_MIN:
            return
        n = self.belohnen("bass_tag", "🎸 Bass geübt", "musik", "bass:%s" % merker[1])
        if n:
            self.postfaecher.zustellen("🎸 Super geübt! Dafür gibt es %s." % belohnungen_mod.text(n), "belohnung", wie="kurz")
        if not self.lernstand.kennzahlen(jetzt).get("lernrunden"):
            return
        n = self.belohnen("duo", "🤝 Gelernt und Bass geübt", "aufgaben", "duo:%s" % merker[1])
        if n:
            self.postfaecher.zustellen("🤝 Gelernt und Bass geübt – der Duo-Bonus: %s!" % belohnungen_mod.text(n), "belohnung", wie="kurz")
        self._ueben_fertig = merker

    # ------------------------------------------------------------ v9: Diamanten-Konto (diamanten.py)
    def diamanten_geben(self, betrag, grund, quelle, schluessel):
        """Belohnung buchen und den Spiegel für 8.x nachziehen. Rückgabe: wurde gebucht (nicht doppelt, nicht erwachsen)?"""
        jetzt = self.uhr()
        with self.lock:
            b = self.diamanten.geben(jetzt, betrag, grund, quelle, schluessel)
            if b:
                self.meintag_verwaltung.spiegeln(jetzt)
        return bool(b)

    def diamanten_bezahlen(self, betrag, grund, quelle, schluessel, liefern):
        """Kauf in drei Schritten: Diamanten zurückhalten, ``liefern()`` speichert die Ware **mit dem Schlüssel**
        (``_diamanten_klaeren`` erkennt sie daran), dann abbuchen. Klappt das Liefern nicht, sind die Diamanten wieder frei.
        Rückgabe: Ergebnis von ``liefern`` - oder None, wenn dieser Schlüssel schon bezahlt ist."""
        jetzt = self.uhr()
        with self.lock:
            if not self.diamanten.reservieren(jetzt, betrag, grund, quelle, schluessel):
                return None
            try:
                ergebnis = liefern()
            except Exception as fehler:
                try:
                    self.diamanten.freigeben(schluessel)
                except diamanten_mod.SpeicherFehler:
                    log.error("Diamanten: Reservierung %s wird später aufgehoben.", schluessel)
                if isinstance(fehler, OSError):
                    log.error("Kauf nicht gespeichert: %s", fehler)
                    raise diamanten_mod.SpeicherFehler() from None
                raise
            try:
                self.diamanten.abbuchen(jetzt, schluessel)
                self.meintag_verwaltung.spiegeln(jetzt)
            except (diamanten_mod.SpeicherFehler, OSError) as fehler:      # Die Ware ist da, die Diamanten sind zurückgehalten
                log.error("Diamanten: %s wird später abgebucht (%s).", schluessel, fehler)
            return ergebnis

    def _diamanten_klaeren(self):
        """Offene Reservierungen des Shops und des Tauschs: Ist die Ware da, wird abgebucht, sonst sind die Diamanten wieder frei.
        Reservierungen anderer Quellen (Ausleihe, P5) klärt deren Modul."""
        offen = [r for r in self.diamanten.reserviert if r["quelle"] in ("shop", "tausch", self.musikshop.QUELLE, self.hoerbuchshop.QUELLE, retroshop_mod.QUELLE)]
        veraltet = (self.meintag_zustand.get("sterne", 0), self.meintag_zustand.get("verdient", 0)) != (self.diamanten.stand, self.diamanten.verdient)
        if not offen and not (veraltet and self.meintag_zustand.get("protokoll")):      # der Spiegel für 8.x blieb zurück
            return
        da = set((self.franzi_zustand or {}).get("kaeufe") or []) | set(self.konto.zustand.get("kaeufe") or []) | self.musikshop.schluessel() | self.hoerbuchshop.schluessel() | self.retroshop.schluessel()
        jetzt = self.uhr()
        try:
            for r in offen:
                log.info("Diamanten: unterbrochener Kauf %s - %s.", r["schluessel"], "abgebucht" if r["schluessel"] in da else "freigegeben")
                if r["schluessel"] in da:
                    self.diamanten.abbuchen(jetzt, r["schluessel"])
                else:
                    self.diamanten.freigeben(r["schluessel"])
            self.meintag_verwaltung.spiegeln(jetzt)
        except (diamanten_mod.SpeicherFehler, OSError) as fehler:
            log.error("Diamanten klären: %s", fehler)

    @staticmethod
    def kauf_schluessel(art, anfrage):
        """Schlüssel eines Kaufs. ``anfrage`` nennt die Seite je Druck auf „Kaufen“: Kommt dieselbe Anfrage noch einmal an, wird nicht
        noch einmal gekauft."""
        if anfrage not in (None, "") and not (isinstance(anfrage, str) and re.fullmatch(r"[A-Za-z0-9-]{8,40}", anfrage)):
            raise ValueError("Diese Anfrage ist ungültig.")
        return "%s:%s" % (art, anfrage or secrets.token_hex(8))

    @staticmethod
    def kauf_merken(zustand, schluessel):
        zustand["kaeufe"] = (list(zustand.get("kaeufe") or []) + [schluessel])[-10:]

    def franzi_kaufen(self, item, anfrage=None):
        return self.franzi_welt.franzi_kaufen(item, anfrage)

    def franzi_schenken(self, item):
        return self.franzi_welt.franzi_schenken(item)

    def franzi_angebot(self, nr, anfrage=None):
        return self.franzi_welt.franzi_angebot(nr, anfrage)

    def meintag(self):
        return self.meintag_verwaltung.meintag()

    def meintag_bereit(self):
        return self.meintag_verwaltung.meintag_bereit()

    def _schulfaecher(self):
        stand = (self.schule.fuer_tv() or {}).get("stand") if self.schule.bereit() else None
        if not stand:
            return []
        alle = [x.get("fach") for x in (stand.get("stunden") or []) + ((stand.get("morgen") or {}).get("stunden") or [])]
        return sorted({f for f in alle if f})

    def _schulmorgen(self):
        """6.3: nächster Schultag aus der Klassenkiste (nur lesen) - oder None. Klemmt die Kiste, laufen die Listen trotzdem."""
        try:
            stand = (self.schule.fuer_tv() or {}).get("stand") if self.schule.bereit() else None
            return (stand or {}).get("morgen")
        except Exception as fehler:            # noqa: BLE001
            log.warning("Mein Tag, Klassenkiste: %s", fehler)
            return None

    def _ferien_heute(self, jetzt):
        try:
            return zeitkonto.in_ferien(jetzt.date(), self._regeln())
        except (KeyError, TypeError, ValueError):
            return False

    # ------------------------------------------------------------ 8.0.70: Sterne-Liste der Eltern (zurücknehmen, wenn erschummelt)
    def sterne_liste(self):
        k = self.diamanten
        return {"eintraege": [dict({f: b[f] for f in ("nr", "zeit", "grund", "quelle", "art")}, anzahl=b["betrag"],
                                   **({"zurueck": b["zurueck"]} if b.get("zurueck") else {})) for b in k.buchungen()],
                "sterne": k.stand, "verdient": k.verdient, "level": meintag_mod.level(k.verdient), "moeglich": k.erlaubt(),
                "reserviert": sum(r["betrag"] for r in k.reserviert)}

    def sterne_zuruecknehmen(self, nr):
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("Diesen Eintrag gibt es nicht.")
        jetzt = self.uhr()
        with self.lock:
            b = self.diamanten.zuruecknehmen(jetzt, nr)
            e = {"anzahl": b["betrag"], "grund": b["grund"]}
            self.meintag_verwaltung.spiegeln(jetzt)
        log.info("Diamanten zurückgenommen: %d (%s).", e["anzahl"], e["grund"])
        self.familie.nachricht("Mama oder Papa haben %d %s zurückgenommen: %s" % (e["anzahl"], "Diamant" if e["anzahl"] == 1 else "Diamanten",
                                                                                 e["grund"] or "ohne Grund"), symbol="💎")
        return self.sterne_liste()

    def meintag_heute(self, jetzt=None):
        return self.meintag_verwaltung.meintag_heute(jetzt)

    def franzi_versteck_moeglich(self):
        return self.franzi_welt.franzi_versteck_moeglich()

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
            mz["truhen"] += 1                                  # 8.0.242: nur gezählt - Spiele verdienen keine Sterne
            self._meintag_speichern()
            return {"stern": False, "noch": self.TRUHEN_TAG - mz["truhen"]}

    def labyrinth_tipp(self):
        """Franzi gibt einen Tipp (nur wenn sie an ist). Den Tipp selbst rechnet das Spiel aus.
        8.0.242: kostenlos - Sterne sind für Belohnungen außerhalb der Spiele, nicht zum Ausgeben in Spielen."""
        jetzt = self.uhr()
        with self.lock:
            if not self.franzi()["aktiv"]:
                raise ValueError("Franzi ist gerade nicht dabei.")
            return {"ok": True, "sterne": self._franzi_sterne(jetzt)}

    def franzi_versteck_gefunden(self):
        return self.franzi_welt.franzi_versteck_gefunden()

    def _meintag_speichern(self):
        return self.meintag_verwaltung._meintag_speichern()

    def ranzen_abhaken(self, nr, an=True):
        jetzt = self.uhr()
        with self.lock:
            z, fertig = meintag_mod.ranzen_abhaken(self.meintag(), jetzt, self.meintag_verwaltung.entwurf(), self._schulmorgen(), nr, bool(an))
            self.meintag_verwaltung.uebernehmen(z, jetzt)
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
        pid = self.postfaecher.aktiv_id()                                 # v9: Die Antwort trifft die Person, die gefragt hat
        self.telegram.melde_eltern("meintag", "%s %sAufgabe erledigt: %s – stimmt das? (oder /ja %s%d · /nein %s%d)"
                                   % (a.get("symbol") or "📋", self.fuer_wen(), a["text"], self.fuer_wen(), nr, self.fuer_wen(), nr),
                                   knoepfe=[[("✔ Stimmt", "a:%d:j:%s" % (nr, pid)), ("✖ Noch nicht", "a:%d:n:%s" % (nr, pid))]],
                                   schluessel="aufgabe-%s-%s-%d" % (pid, jetzt.date().isoformat(), nr))     # 8.0.288
        return self.meintag_heute(jetzt)

    def franzi_anziehen(self, art, kennung):
        return self.franzi_welt.franzi_anziehen(art, kennung)

    def lesen_melden(self, sekunden):
        """6.5: Vorlese-Zeit (nur gemessen am Pegel des Mikros, nichts aufgenommen)."""
        jetzt = self.uhr()
        with self.lock:
            z, stempel = meintag_mod.lesen_melden(self.meintag(), jetzt, self.meintag_verwaltung.entwurf(), sekunden)
            self.meintag_verwaltung.uebernehmen(z, jetzt)
        if stempel:
            log.info("Mein Tag: Lese-Stempel.")
            self.franzi_erlebnis("lesen")                                  # 8.0.27
            self.telegram.melde_eltern("meintag", "📖 Heute %d Minuten vorgelesen – Stempel im Lesepass!" % self.meintag()["lesen"]["ziel_min"])
        return dict(self.meintag_heute(jetzt), neuer_stempel=stempel)

    def fuer_wen(self, pid=None):
        """Vorsatz „Mia: “ für Meldungen an die Eltern - nur, wenn es mehrere Profile gibt."""
        return "%s: " % self.profile.name(pid or self.postfaecher.aktiv_id()) if len(self.postfaecher.ids()) > 1 else ""

    def aufgabe_von(self, nr):
        """Wer wartet auf die Bestätigung dieser Aufgabe? (Antwort ohne Namen oder mit einem Knopf von früher)"""
        wer, heute = [], self.uhr().date()
        for pid in self.postfaecher.ids():
            try:
                z = meintag_mod.zustand_fuer(self.sichten.von(pid).meintag_zustand, heute)
            except ValueError:
                continue
            if (z["aufgaben"].get(str(nr)) or {}).get("stand") == "wartet":
                wer.append(pid)
        if len(wer) > 1:
            raise ValueError("Aufgabe %d wartet bei %s. Bitte mit Namen, zum Beispiel: /ja %s: %d" % (
                nr, " und ".join(self.profile.name(p) for p in wer), self.profile.name(wer[0]), nr))
        return wer[0] if wer else self.postfaecher.aktiv_id()

    def aufgabe_bestaetigen(self, nr, ja, von=None, profil=None):
        """``profil``: wessen Aufgabe (v9) - auch, wenn inzwischen jemand anderes schaut."""
        jetzt = self.uhr()
        with self.lock:
            pid = self.postfaecher.pruefe_id(profil or self.postfaecher.aktiv_id())
            wer = self.sichten.von(pid)
            z, a = meintag_mod.aufgabe_bestaetigen(wer.meintag(), jetzt, wer.meintag_verwaltung.entwurf(), nr, bool(ja))
            wer.meintag_verwaltung.uebernehmen(z, jetzt)
        self.telegram.abschliessen("aufgabe-%s-%s-%d" % (pid, jetzt.date().isoformat(), nr), "%s %s: %s (%s)." % (     # 8.0.288
            a.get("symbol") or "📋", a["text"], "✔ bestätigt" if ja else "✖ noch nicht", (von or {}).get("name") or "Eltern-Seite"))
        sterne = int(a.get("sterne", 1))
        text = ("Super! %s – du bekommst %d Diamanten." % (a["text"], sterne) if wer.diamanten.erlaubt() else "Super! %s." % a["text"]) if ja else \
            ("%s – fast geschafft! Schau nochmal nach, dann klappt's." % a["text"])
        self.familie.nachricht(text, quelle="Mein Tag", art="eltern", profil=pid)            # eine Antwort der Eltern
        if wer is not self:
            return {}
        if ja:
            self.franzi_erlebnis("aufgabe")                                # 8.0.27
        return self.meintag_heute(jetzt)

    def meintag_abhaken(self, nr, schritt, an=True):
        return self.meintag_verwaltung.meintag_abhaken(nr, schritt, an)

    def meintag_starten(self, nr):
        return self.meintag_verwaltung.meintag_starten(nr)

    def _meintag_takt(self, jetzt):
        return self.meintag_verwaltung._meintag_takt(jetzt)

    # ------------------------------------------------------------ Songbuch (8.1, vorher Song-Archiv der Musik-Akademie): Tabs-Suche
    def musik_suche(self, text):
        from urllib.parse import quote_plus
        text = " ".join(str(text or "").split())[:60]
        if len(text) < 2:
            raise ValueError("Bitte mindestens zwei Buchstaben.")
        self._songbuch_oeffnen(UG_SUCHE % quote_plus(text))
        log.info("Songbuch: Suche %r", text)
        return True, "Ich suche „%s“ …" % text

    SONGBUCH_APP = "spiel-bassabenteuer"

    def _songbuch_oeffnen(self, adresse):
        """Eine Seite aus dem Songbuch im Kiosk öffnen. Sie zählt wie das Bass-Abenteuer (Lernen, Übungs-Tagebuch);
        „Zurück“ führt wieder ins Songbuch (Anker in kiosk.ANKER_ZURUECK)."""
        self.auftrag("oeffne", url=adresse, app=self.SONGBUCH_APP)
        with self.lock:
            self.aktuell = self.SONGBUCH_APP
            self._songbuch_extern = True
            self.letzte_eingabe = self.monoton()

    def songbuch_anker(self):
        """8.1: Wohin „Zurück“ nach einer Songbuch-Seite führt - ins Studio, wenn es da ist, sonst ins Bass-Abenteuer."""
        studio = self.app(musikstudio_mod.STUDIO_ID)
        return "#%s/songbuch" % (musikstudio_mod.STUDIO_ID if studio and studio.get("aktiv", True) is not False else self.SONGBUCH_APP)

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

    def youtube_fuer_tv(self, app_id="youtube"):
        """Für den Fernseher: Playlisten ohne Videoliste (vor 4.0.1 gespeichert) einmal nachträglich auslesen.
        8.0.218: mehrere YouTube-Kacheln - jede zeigt nur ihre Kategorien („kachel“; ohne Angabe oder bei einer gelöschten
        Kachel die Haupt-Kachel „youtube“ bzw. die erste YouTube-Kachel)."""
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
        kacheln = [a["id"] for a in self.katalog if a.get("typ") == "youtube"]
        haupt = "youtube" if "youtube" in kacheln else (kacheln[0] if kacheln else "youtube")
        gehoert = lambda k: (k.get("kachel") if k.get("kachel") in kacheln else haupt) == (app_id or haupt)
        return dict(y, kategorien=[k for k in y["kategorien"] if k.get("aktiv", True) and gehoert(k)])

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
            if eintrag["art"] in gutschein_mod.ZEIT_ARTEN:          # 8.1: Zusatzzeit für eine Zeit-Art
                if zeitkonto.aktive_sperrzeiten(jetzt, self.konto.regeln) and not self.konto.sonder_aktiv(jetzt):
                    return False, "Diesen Gutschein kannst du einlösen, wenn gerade keine Pause ist."
                topf = gutschein_mod.ZEIT_ARTEN[eintrag["art"]]
                name = {"alle": "Spielzeit", "bildschirm": "Bildschirmzeit (Filme, Musik …)"}.get(topf, zeitkonto.TOEPFE[topf][1])
                self.konto.zusatz(jetzt, eintrag["minuten"], "🎟️ Gutschein" + ("" if topf == "alle" else " " + name), topf)
                text = "Gutschein eingelöst: %d Minuten mehr %s!" % (eintrag["minuten"], name)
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
        self.postfaecher.zustellen(text, "belohnung", "Gutschein", wie="still", symbol="🎟️", ziel="spiel-konto")      # v9: nachlesbar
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
                self.postfaecher.zustellen("Der Gutschein ist abgelaufen.", "zeit", wie="kurz")
        self._sonder_vorher = aktiv

    # ------------------------------------------------------------ Gute Nacht und Nachtruhe (3.4)
    def gute_nacht_starten(self, automatisch=False):
        """Öffnet den Gute-Nacht-Player auf dem Fernseher (Eltern-Seite, Elternbereich, Beginn der Nachtruhe)."""
        if self.profile.zu():
            raise ValueError(rechte.ZU[self.profile.zu()][0])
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
        self._retro_beendet = self.monoton()
        if self.system.retroarch_laeuft():
            self.system.retroarch("SAVE_STATE")      # Spielstand sichern, dann beenden
            time.sleep(2)
            self.system.retroarch("QUIT")
            time.sleep(2)
        self.system.retropie("stop")
        self.system.spiel("stop")

    def _sperrzeiten(self, jetzt, app, laeuft):
        """Sperrzeiten während der Nutzung: vorher 10/5/1 min Hinweis (mit dem Namen der Sperrzeit), eine nicht erlaubte App
        wird beendet - 8.1: während der ganzen Sperrzeit, nicht nur zu Beginn (z. B. wenn die Eltern eine Sperrzeit ändern, die
        schon läuft); Gute Nacht endet zur Zeit „Gute Nacht bis“. Zu Beginn der Nachtruhe Gute Nacht (automatisch) oder der
        Countdown mit drei Knöpfen."""
        regeln = self.konto.regeln
        if app and not self.still():
            for s, beginn in zeitkonto.naechste_sperrzeiten(jetzt, regeln, 10 * 60 + 30):
                if zeitkonto.erlaubt_in(app, s) or self.konto.sperre_fuer(app, jetzt):
                    continue                                   # erlaubt - oder schon gesperrt (dann kein Hinweis nötig)
                self._sperr_hinweis("warn:%s@%s" % (s["name"], beginn.isoformat()), (beginn - jetzt).total_seconds(),
                                    "%s%s" % (s["name"], " 🌙" if s.get("nacht") else ""), laeuft)
        if app and app.get("id") == zeitkonto.GUTE_NACHT_ID:   # 8.1: Gute Nacht bis …
            gn = zeitkonto.gute_nacht_ende(jetzt, regeln)
            if gn:
                rest = (gn - jetzt).total_seconds()
                for minuten in WARN_SPERRE_MIN:
                    schluessel = "gn:%s:%d" % (gn.isoformat(), minuten)
                    if rest <= minuten * 60 and schluessel not in self._sperr_erledigt:
                        self._sperr_erledigt.add(schluessel)
                        self.postfaecher.zustellen("In %d %s ist Gute Nacht vorbei." % (minuten, "Minute" if minuten == 1 else "Minuten"),
                                                   "zeit", wie="kurz")
                        break
        gesperrt = self.konto.sperre_fuer(app, jetzt) if app else None
        if app and not gesperrt:                               # 9.0.14: durfte zwischendurch wieder - beim nächsten Mal neu beenden
            self._sperr_erledigt -= {k for k in self._sperr_erledigt if k.startswith("ende:") and k.endswith(":%s" % app.get("id"))}
        if gesperrt:
            s, ende = gesperrt
            schluessel = "ende:%s@%s:%s" % (s["name"], ende.isoformat(), app.get("id"))
            if schluessel in self._sperr_erledigt:
                pass                                           # schon beendet (die App läuft nicht wieder an)
            elif app.get("id") == zeitkonto.GUTE_NACHT_ID and zeitkonto.erlaubt_in(app, s):
                self._sperr_erledigt.add(schluessel)
                log.info("Gute Nacht ist vorbei (%s) - Hörbuch aus, Fernseher aus.", s["name"])
                self.zurueck()
                self.nachts_aus("Gute Nacht vorbei")
            else:
                self._sperr_erledigt.add(schluessel)
                log.info("Sperrzeit %s - %s wird beendet.", s["name"], app.get("id"))
                if laeuft:
                    self._retro_beenden()
                self.zurueck()
                if not s.get("nacht"):
                    self.postfaecher.zustellen("Jetzt ist %s – die App macht Pause." % s["name"], "zeit", wie="kurz")
        for s, beginn in zeitkonto.begonnene_sperrzeiten(jetzt, regeln, 5 * 60):
            schluessel = "%s@%s" % (s["name"], beginn.isoformat())
            if schluessel in self._sperr_erledigt:
                continue
            self._sperr_erledigt.add(schluessel)
            if not s.get("nacht"):
                continue
            erlaubt = app is not None and zeitkonto.erlaubt_in(app, s)
            if erlaubt or self.still():
                continue                                       # z. B. Gute Nacht läuft schon
            gute_nacht = self.app(GUTE_NACHT_ID)
            if self.familie.einstellungen()["gute_nacht"].get("automatisch") and gute_nacht and gute_nacht.get("start"):
                self.gute_nacht_starten(automatisch=True)
            else:
                self.auftrag("nacht")                          # Startseite: 15-s-Countdown mit drei Knöpfen
        if len(self._sperr_erledigt) > 200:
            self._sperr_erledigt = set(list(self._sperr_erledigt)[-100:])

    def _sperr_hinweis(self, praefix, rest_s, name, laeuft):
        for minuten in WARN_SPERRE_MIN:
            schluessel = "%s:%d" % (praefix, minuten)
            if rest_s <= minuten * 60 and schluessel not in self._sperr_erledigt:
                self._sperr_erledigt.add(schluessel)
                self._warne("In %d %s: %s." % (minuten, "Minute" if minuten == 1 else "Minuten", name))
                break

    def cec_befehl(self, befehl):
        """eingabe.py führt ihn aus (holt ihn mit dem Status ab): 'standby' = Fernseher aus."""
        with self.lock:
            self.cec = {"nr": self.cec["nr"] + 1, "befehl": befehl}
        log.info("CEC-Befehl: %s", befehl)

    def _sperre_info(self, jetzt):
        """8.1: Sperrzeit jetzt (Name, bis) oder die nächste in 12 Stunden (Name, ab) - für „Mein Konto“ und die Eltern."""
        regeln = self._regeln()
        aktiv = zeitkonto.aktive_sperrzeiten(jetzt, regeln)
        if aktiv:
            s, ende = max(aktiv, key=lambda x: x[1])
            return {"jetzt": True, "name": s["name"], "nacht": bool(s.get("nacht")), "uhr": ende.strftime("%H:%M")}
        bald = sorted(zeitkonto.naechste_sperrzeiten(jetzt, regeln, 12 * 3600), key=lambda x: x[1])
        if bald:
            s, beginn = bald[0]
            return {"jetzt": False, "name": s["name"], "nacht": bool(s.get("nacht")), "uhr": beginn.strftime("%H:%M")}
        return None

    def mein_konto(self):
        """8.0.32: Die wichtigsten Zahlen fürs Kind am Fernseher - Zeit heute, woher der Bonus kommt, Sterne, Lernen, Woche."""
        jetzt = self.uhr()
        with self.lock:
            z = self.konto._tag(jetzt)
            rest = self.konto.rest_s(jetzt)
            budget = self.konto.budget_s(jetzt) if hasattr(self.konto, "budget_s") else None
            gaming = self.konto.gaming_rest_s(jetzt)
            quellen = list(z.get("bonus_quellen") or [])
            bonus_rest = self.konto.bonus_rest_min(jetzt) if hasattr(self.konto, "bonus_rest_min") else None   # 8.0.182
            toepfe = self.konto.toepfe(jetzt)                                                              # 8.1
            sperre = self._sperre_info(jetzt)
            mt = self.meintag_heute(jetzt) if self.meintag_bereit() else {}
            verdient_tage = self.diamanten.tage if self.diamanten.erlaubt() else {}
            woche = daten.lies_json(self._pfad("woche.json"), {}) or {}
        tage = sorted(woche.items())[-6:] + [(jetzt.date().isoformat(), {"genutzt_min": z["genutzt_s"] // 60})]
        anzahl, grenze = self.telegram.zaehler_heute() if self.telegram.aktiv() else (0, 0)
        return {"sachlich": self.profile.sachlich(), "einblick": einblick_mod.erlaubt(self),
                "heute": {"genutzt_min": z["genutzt_s"] // 60, "rest_min": None if rest is None else rest // 60,
                          "erlaubt_min": None if budget is None else budget // 60, "ohne_limit": bool(z.get("ohne_limit")),
                          "gaming_rest_min": None if gaming is None else gaming // 60,
                          "bonus_min": sum(zeitkonto.Zeitkonto._extra(z, t) for t in zeitkonto.TOEPFE), "bonus": quellen,
                          "bonus_rest_min": bonus_rest, "bonus_bis": "heute Abend" if jetzt.weekday() == 6 else "Sonntagabend",
                          "tagesart": zeitkonto.tagesart(jetzt.date(), self._regeln()), "toepfe": toepfe, "sperre": sperre},
                "wochenkonto": self.wochenkonto_stand(jetzt),                                        # v9: None = Tagesregeln
                "sterne": mt.get("sterne"), "level": mt.get("level"), "listen": [r_.get("name") for r_ in mt.get("routinen", []) if r_.get("geschafft")],
                "lernen_min": self.familie.lernstand()["bestaetigt_min"],
                "nachrichten": {"gesendet": anzahl, "grenze": grenze} if grenze else None,
                "woche": [{"tag": t, "min": int((w or {}).get("genutzt_min", 0)), "diamanten": verdient_tage.get(t, 0),
                           "lernen": sum(v[1] for k, v in (self.lernstand.daten["tage"].get(t) or {}).items()
                                         if not k.startswith("lesen:") and isinstance(v, list) and len(v) > 1)} for t, w in tage],
                "zeitbitte": self.zeitbitte_stand(),
                "diamanten": self._konto_diamanten(mt, jetzt), "sticker": self._konto_sticker(),       # 8.1: Reiter in „Mein Konto“
                "andenken": {k: v for k, v in self.abenteuer.sammlung().items() if k != "spiele"},       # 9.3
                "motivation": self._konto_motivation(jetzt)}

    def heute_fuer_dich(self):
        """v10: Seite „Heute für dich“ - was heute geht, nach Bereichen, und alles, was es gibt."""
        return verdienen_mod.heute(self, self.uhr())

    KONTO_VERLAUF = 8

    # ------------------------------------------------ v9 (P11): Wochenkonto (Rechnung in wochenkonto.py)
    def wochenkonto_stand(self, jetzt):
        with self.lock:
            s = wochenkonto_mod.stand(self.konto, jetzt)
            return s and dict(s, bettzeit=wochenkonto_mod.bettzeit(self._regeln()))

    def wochenkonto_eltern(self, jetzt):
        """None, solange die Person nicht in der Stufe „jugend“ ist."""
        if self.profile.recht()["stufe"] not in wochenkonto_mod.STUFEN:
            return None
        return {"einstellung": wochenkonto_mod.einstellungen(self.einstellungen.get(wochenkonto_mod.FELD)), "stand": self.wochenkonto_stand(jetzt),
                "bettzeit": wochenkonto_mod.bettzeit(self._regeln())}

    def wochenkonto_setzen(self, d):
        """Eltern: Wochenkonto einstellen. Die Person erfährt es im Eingang."""
        neu, jetzt = wochenkonto_mod.pruefe(d), self.uhr()
        with self.lock:
            self.profile.pruefe_aenderbar()
            if self.profile.recht()["stufe"] not in wochenkonto_mod.STUFEN:
                raise ValueError("Das Wochenkonto gibt es ab der Stufe „Jugend“.")
            if neu["aktiv"] and not wochenkonto_mod.bettzeit(self._regeln()):
                raise ValueError("Bitte zuerst unter Sperrzeiten eine Nachtruhe eintragen. Sie ist die feste Grenze des Wochenkontos.")
            alt = wochenkonto_mod.einstellungen(self.einstellungen.get(wochenkonto_mod.FELD))
            if neu == alt:
                return self.wochenkonto_eltern(jetzt)
            z = self.konto._tag(jetzt)
            if neu["aktiv"]:
                wochenkonto_mod.nachtragen(z, jetzt.date(), daten.lies_json(self._pfad("woche.json"), {}) or {})
            self.einstellungen[wochenkonto_mod.FELD] = neu
            z["ende_seit"], z["gewarnt"] = None, []                 # neue Grenze: Warnungen und Schlussminuten beginnen neu
            self.einstellungen_schreiben()
            self.speichere_konto()
        text = wochenkonto_mod.meldung(alt, neu)
        if text:
            self.postfaecher.zustellen(text, "zeit", wie="kurz", ziel="spiel-konto")
        log.info("Wochenkonto: %s.", "an" if neu["aktiv"] else "aus")
        return self.wochenkonto_eltern(jetzt)

    # ------------------------------------------------ v9 (P11): Vereinbarung (Ablauf in vereinbarung.py)
    def vereinbarung_stand(self, seite):
        """None, solange die Person nicht in der Stufe „jugend“ ist."""
        if self.profile.recht()["stufe"] not in vereinbarung_mod.STUFEN:
            return None
        return vereinbarung_mod.fuer(self.einstellungen.get(vereinbarung_mod.FELD), seite)

    def vereinbarung_handeln(self, seite, d):
        with self.lock:
            self.profile.pruefe_aenderbar()
            if self.vereinbarung_stand(seite) is None:
                raise ValueError("Die Vereinbarung gibt es in der Stufe „Jugend“.")
            neu, satz = vereinbarung_mod.handeln(self.einstellungen.get(vereinbarung_mod.FELD), seite, d, self.uhr().isoformat(timespec="seconds"))
            self.einstellungen[vereinbarung_mod.FELD] = neu
            self.einstellungen_schreiben()
        if seite == "eltern":
            self.postfaecher.zustellen(satz, "system", "Vereinbarung", wie="kurz", ziel="spiel-konto", symbol="🤝")
        else:
            self.telegram.melde_eltern("antwort", "🤝 " + satz + "\n(Eltern-Seite → Zeit & Regeln)")
        return self.vereinbarung_stand(seite)

    def _konto_diamanten(self, mt, jetzt):
        """8.1: Diamanten, Level mit Fortschritt, die letzten Bewegungen (mit Grund) und das Sparziel."""
        k, je = self.diamanten, meintag_mod.LEVEL_STERNE
        if not k.erlaubt():                                    # v9: Erwachsene haben keine Diamanten
            return {"stand": 0, "verdient": 0, "level": 1, "im_level": 0, "je_level": je, "heute": 0, "verlauf": [],
                    "franzi": bool(self.franzi()["aktiv"]), "moeglich": False}
        verdient = k.verdient
        verlauf = [{"tag": b["zeit"][:10], "uhr": b["zeit"][11:16], "anzahl": b["betrag"], "grund": b["grund"]}
                   for b in k.buchungen(self.KONTO_VERLAUF)]
        return {"stand": k.verfuegbar, "verdient": verdient, "level": meintag_mod.level(verdient),
                "im_level": verdient % je, "je_level": je, "heute": k.tage.get(jetzt.date().isoformat(), 0),
                "verlauf": verlauf, "sparziel": sparziel_mod.fuer_tv(self), "franzi": bool(self.franzi()["aktiv"]),
                "moeglich": bool(self.meintag_bereit() or self.motivation_einst()["aktiv"] or verdient or k.stand)}

    def _konto_sticker(self):
        album = self.familie.album()
        offen = sorted((s for s in album if s.get("seit")), key=lambda s: s["seit"], reverse=True)
        return {"gesammelt": len(offen), "gesamt": len(album),
                "neu": [{"symbol": s["symbol"], "name": s["name"], "bild": s.get("bild")} for s in offen[:3]]}

    def _konto_motivation(self, jetzt):
        e = self.motivation_einst()
        if not e["aktiv"]:
            return None
        m = self.motivation.fuer_tv(e, jetzt)
        return {"serie": m["serie"], "serie_ziel": m["serie_ziel"], "joker": m["joker"], "truhe": {k: m["truhe"][k] for k in ("punkte", "ziel", "bereit", "offen")}}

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
            self.postfaecher.zustellen(text, "system", "Fernseher", wie="still", symbol="📷")      # v9: bleibt nachlesbar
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
    # ------------------------------------------------------------ 8.0.147: Server-Push (Status-Strom)
    def angestossen(self):
        """Etwas hat sich geändert (POST verarbeitet, Takt gelaufen) - der Status-Strom rechnet sofort neu."""
        with self._aenderung:
            self._aenderung_nr += 1
            self._aenderung.notify_all()

    def warte_auf_aenderung(self, nr, hoechstens_s):
        """Wartet, bis angestossen() seit Stand `nr` lief, höchstens `hoechstens_s` Sekunden. Gibt den neuen Stand zurück."""
        with self._aenderung:
            self._aenderung.wait_for(lambda: self._aenderung_nr != nr, timeout=hoechstens_s)
            return self._aenderung_nr

    def aenderung_nr(self):
        with self._aenderung:
            return self._aenderung_nr

    def status(self):
        jetzt = self.uhr()
        laeuft, marke = self.system.retropie_zustand()
        with self.lock:
            rest = self.konto.rest_s(jetzt)
            return {
                "version": self.version, "uhr_sicher": bool(self.uhr_sicher()), "profil": self.profile.fuer_status(),
                "name": self.einstellungen.get("name", ""),
                "untertitel": self.einstellungen.get("untertitel", ""),
                "aktuell": "games" if laeuft else self.aktuell,
                "aktuell_typ": "konsole" if laeuft else
                ("web" if self.aktuell == "internet" or (self.aktuell == "spiel-kinderwelten" and getattr(self, "_kw_extern", False)) else (self.app(self.aktuell) or {}).get("typ", "spiel")
                 if self.aktuell else None),
                "running": laeuft, "retropie_start": marke,
                # 8.0.311: eine fremde App läuft - Controller und Tastatur gehören ihr (eingabe.py wertet sie nicht aus)
                "app_extern": bool(not laeuft and self.aktuell and (self.app(self.aktuell) or {}).get("typ") == "desktop"),
                "rest_min": None if rest is None else rest // 60,
                "erst_dann": self._erst_dann_offen(jetzt),                                    # 8.0.49: fürs Kind sichtbar
                "bonus_min": (self.konto.zustand.get("bonus_min", 0) + self.konto.zustand.get("bildschirm_bonus_min", 0))
                if self.konto.zustand.get("datum") == jetzt.date().isoformat() else 0,          # 8.0.4: Bonus sichtbar
                "budget_min": None if rest is None else self.konto.budget_s(jetzt) // 60,     # 6.0: für den Balken
                "ton": self.ton["ziel"], "ton_nummer": self.ton["nr"], "kopfhoerer": bool(self.kopfhoerer),
                "meldung": dict(self.meldung), "gesperrt": self.gesperrt_anzeige(jetzt), "wartung": self.wartung(),
                "pin_gesetzt": bool(self.pin_daten.get("hash")),
                "cec": dict(self.cec), "pause": self.familie.in_pause(),
                # 8.0.312: eigene Tastenbelegung der Fernbedienung (gedrückter Code -> gemeinte Taste) und Lernmodus
                "fb_tabelle": {str(k): v for k, v in fb_mod.tabelle(self.einstellungen.get("fernbedienung")).items()},
                "fb_lernen": self.fb_lernen.aktiv(),
                # 9.0.4: Tasten am Stift (eingabe.py braucht sie in fremden Programmen) und ob ein Tablett steckt
                "tablett": {"da": bool(self.tablett_geraet), "tasten": tablett_mod.wirksam(self.einstellungen.get("tablett"))["tasten"],
                            "aufloesung": (self.einstellungen.get("chromium") or {}).get("aufloesung", "720p")},
                "pause_rest": self.familie.pause_rest(jetzt), "timer": self.kurzzeit.stand()["liste"],         # 9.3
                "still": self.still(), "nachtruhe": self.nachtruhe, "nachthimmel": self.nachthimmel and self.nachtruhe,
                "sperrzeit": self._sperrzeit_jetzt(jetzt),
                "wecker": {k: v for k, v in self.wecker_laeuft.items() if k != "vorher"} if self.wecker_laeuft else None,
                "freunde_spaeter": 0 if self.profile.zu() else self.familie.gezaehlt_gesperrt(),
                "freunde_neu": 0 if self.profile.zu() else self.telegram.freunde_ungelesen(),    # 8.0.18: ungelesene Nachrichten von Freunden
                "leistung": self.leistung(), "youtube_max": 720 if self.leistung() != "pi3" else 480,      # 8.0.19
                "sonne_ton": getattr(self, "_sonne_ton", ""),                                     # 8.0.30
                "schlafen": self.schlafen,                    # 8.0.12: Schlafseite aktiv
                "routine": self._laufende_routine(jetzt),       # 6.9.58: Mein Tag hervorheben / von selbst öffnen
                "fragen_host": self.fragen_host(),          # 6.8.6: gesperrte Seite - ROT/Y/Suche fragt die Eltern
                "diamanten": self.diamanten_status(jetzt),                                        # 9.0.6: Anzeige oben, Feier beim Verdienen
                "eingang": self.postfaecher.fuer_status(),                                        # v9: Zähler am Nachrichten-Eingang
                "meldungen": [dict({k: m.get(k) for k in ("nr", "text", "quelle", "zeit", "symbol", "medium", "art")},
                                   **({"umfrage": {"optionen": m["umfrage"]["optionen"]}} if m.get("umfrage") else {}))   # 8.0.305
                              for m in self.familie.offene_meldungen()],
            }

    def _laufende_routine(self, jetzt):
        return self.meintag_verwaltung._laufende_routine(jetzt)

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
            karaoke = bool(self.klassenkiste_basis()) or self._band_karaoke_da()          # 8.0.291: auch Band-Songs mit Text
            franzi_an = self.franzi()["aktiv"]              # 6.9.13: Minispiele wohnen dann bei Franzi
            bedingt = {"spiel-handys": handyspiele, "spiel-fotoalbum": fotoalbum, "spiel-karaoke": karaoke,   # 5.0: Seiten von außen
                       "spiel-wetter": self.wetter.einstellungen()["aktiv"], "spiel-schule": self.schule.bereit(),
                       "spiel-kinderwelten": self.kinderwelten.einstellungen()["aktiv"],
                       "spiel-detektiv": self.fabrikspiele.bereit(),
                       "spiel-radar": self.radar.einstellungen()["aktiv"], "spiel-news": self.news.aktiv(),
                       "spiel-meintag": self.meintag_bereit() or self.mein_plan.erlaubt(), "spiel-hilfe": self.hilfe_bereit(),
                       "spiel-franzi": self.franzi()["aktiv"], "spiel-browser": self.browser_bereit(),   # 8.0.47
                       "spiel-aufgaben": not self.profile.sachlich(),        # v10: immer da, auch ohne Aufgaben des Tages
                       "spiel-shop": self.laden.offen(),                     # 9.2
                       "archiv-video": self.archiv_bereit("video"), "archiv-musik": self.archiv_bereit("musik")}   # 6.9.41
            for kachel in katalog_mod.kacheln(self.katalog) + [
                    dict(e, typ=e.get("typ", "spiel"), eingerichtet=True) for e in self.spielzimmer()
                    if e.get("aktiv", True) and bedingt.get(e["id"], True)
                    and not (franzi_an and e["id"] in franzi_mod.UMGEZOGEN)
                    and not e.get("nur_franzi")]:                     # 8.1: Stimm-Spiele wohnen nur noch bei Franzi
                app = self.app(kachel["id"])
                if app and app.get("typ") == "youtube" and not self.youtube_ok():      # 8.0.19
                    continue
                if app and self._programm_fehlt(app):                    # 9.1: deinstalliert = keine Kachel, die nichts tut
                    continue
                ok, grund, art = self._start_app(app, jetzt, sicher)
                if self.gesperrt:
                    ok, grund, art = False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt.", "eltern"
                if kachel["id"] == "spiel-schatzkiste":                # 9.3
                    n_ = self.schatzkiste.wartet()
                    if n_:
                        kachel = dict(kachel, zusatz="Etwas wartet auf dich!" if n_ == 1 else "%d Überraschungen warten" % n_)
                elif kachel["id"] in ("spiel-meintag", "spiel-konto"):   # 9.1: Die Kachel sagt, wie es steht
                    stand = self._kachel_stand(kachel["id"], jetzt)
                    if stand:
                        kachel = dict(kachel, zusatz=stand)
                ergebnis.append(dict(kachel, frei=ok, grund=grund, sperre=art, zaehlt=zeitkonto.zaehlt(app)))
            # 8.1: Bass-Abenteuer, Karaoke und Tonstudio wohnen im Musikstudio - ist es da, stehen sie nicht mehr auf der Startseite
            # (bleiben aber für Sprachbefehle, Deep-Links und das Studio in der Liste). Ist das Studio aus, gibt es sie einzeln.
            studio = any(k["id"] == musikstudio_mod.STUDIO_ID for k in ergebnis)
            for k in ergebnis:
                if k["id"] == musikstudio_mod.STUDIO_ID or k["id"] in musikstudio_mod.TEIL_IDS:
                    k["sprachnamen"] = musikstudio_mod.sprachnamen(k["id"])
                    if studio and k["id"] != musikstudio_mod.STUDIO_ID:
                        k["im_studio"] = True
            # 9.1.1: „Gute Nacht“ steckt in der Musik-Kachel. Ist die gerade gesperrt (abends) oder aus, steht es wieder allein da.
            nach = {k["id"]: k for k in ergebnis}
            gn, mu = nach.get(GUTE_NACHT_ID), nach.get(musikshop_mod.APP)
            if gn and mu and mu["frei"] and mu.get("eingerichtet") is not False:
                gn["in_musik"] = True
            return jugend_mod.kacheln(ergebnis) if self.profile.sachlich() else ergebnis

    def _programm_fehlt(self, app):
        start = str(app.get("start") or "")
        if app.get("typ") != "desktop" or not start.startswith(programme_mod.PRAEFIX):
            return False
        prog = (programme_mod.aus_start(start) or (None, None))[1]
        return bool(prog) and not programme_mod.installiert(prog, self.programm_which)

    def _kachel_stand(self, app_id, jetzt):
        """9.1: ein kurzer Satz für die Kacheln „Mein Tag“ und „Mein Konto“; "" = die feste Beschreibung. Keine Minuten: Die
        stehen oben im Kopf, und jede Änderung hier baut die Startseite neu."""
        try:
            if app_id == "spiel-meintag":
                return meintag_mod.kurz(self.meintag_heute(jetzt), jetzt) if self.meintag_bereit() else ""
            if self.profile.sachlich():
                return ""
            d, s = self.diamanten_status(jetzt), self._konto_sticker()
            return " · ".join(x for x in ("%d Diamanten" % d["stand"] if d and d["stand"] != 1 else "1 Diamant" if d else "",
                                          "%d/%d Sticker" % (s["gesammelt"], s["gesamt"]) if s["gesamt"] else "") if x)
        except Exception:  # noqa: BLE001 - eine Zeile Text darf nie die Startseite kosten
            log.exception("Kachel %s: Stand", app_id)
            return ""

    # ------------------------------------------------------------ Starten und Zurück
    def starte(self, app_id, merken=True):
        """Rückgabe (ok, kindgerechte Meldung). merken=False: Spiel innerhalb einer App (Franzi) - nicht unter „Zuletzt“."""
        marke = self.profile.marke                          # v9: Wechselt inzwischen das Profil, gilt dieser Start nicht mehr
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
            if self.retroshop.an():                             # 9.2: Im RetroPie-Menü stünden alle Spiele, auch die aus dem Shop
                return False, "Deine Spiele findest du unter „Retro-Spiele“. Neue gibt es im Shop."
            if not self.system.retropie("start"):
                return False, "RetroPie startet gerade nicht. Bitte Mama oder Papa holen."
        elif typ == "web":
            self.auftrag("oeffne", url=start, app=app_id, profil=app.get("plex_profil", ""))
        elif typ == "desktop" and start.startswith(programme_mod.PRAEFIX):        # 8.0.245: freies Programm in der Sandbox
            pid, prog = programme_mod.aus_start(start)
            if not prog:
                return False, "%s gibt es auf diesem Fernseher nicht. Bitte Mama oder Papa fragen." % app["name"]
            if not programme_mod.installiert(prog, self.programm_which):
                log.warning("Programm %s ist nicht installiert (%s).", pid, programme_mod.apt_befehl(prog))
                return False, "%s ist auf diesem Fernseher noch nicht installiert. Bitte Mama oder Papa fragen." % app["name"]
            home = self._pfad(os.path.join("programme", pid))
            try:
                os.makedirs(os.path.join(home, "bilder"), exist_ok=True)
            except OSError as fehler:
                log.error("Programm-Ordner %s: %s", home, fehler)
                return False, "%s kann gerade nicht starten. Bitte Mama oder Papa holen." % app["name"]
            self.auftrag("desktop", befehl="", programm=programme_mod.auftrag(pid, home), app=app_id)
        elif typ == "desktop":
            self.auftrag("desktop", befehl=start, app=app_id)
        with self.lock:
            gewechselt = marke != self.profile.marke
            if not gewechselt:
                self.aktuell = app_id
                self.letzte_eingabe = self.monoton()
                if merken:
                    self._zuletzt_merken(app_id)
        if gewechselt:
            self.profile.zu_spaet()
            return False, "Gerade hat das Profil gewechselt. Bitte noch einmal versuchen."
        self.yt_fenster.ort(app_id)                               # v9: ein offenes Video endet, wenn etwas anderes startet
        log.info("Start: %s%s", app_id, "" if merken else " (in Franzi)")
        return True, "%s startet ..." % app["name"]

    # ------------------------------------------------------------ 6.0: „Weiter, wo du warst“ auf der Startseite
    ZULETZT_MAX = 8
    OHNE_ZULETZT = ("spiel-gestalten", "spiel-wecker", "spiel-nachrichten", "spiel-meintag")

    def _zuletzt_merken(self, app_id):
        if app_id in self.OHNE_ZULETZT:
            return
        pfad = self._pfad("zuletzt.json")
        liste = [x for x in (daten.lies_json(pfad, []) or []) if isinstance(x, str) and x != app_id]
        daten.schreibe_json(pfad, ([app_id] + liste)[:self.ZULETZT_MAX])

    def zuletzt(self):
        """Zuletzt gestartete Apps und Spiele (neueste zuerst), nur solche, die es noch gibt."""
        liste = daten.lies_json(self._pfad("zuletzt.json"), []) or []
        liste = list(dict.fromkeys(aufraeumen_mod.neue_id(x) for x in liste if isinstance(x, str)))     # 8.1: Gutschein → Mein Konto
        return [x for x in liste if x and self.app(x) is not None and not self.app(x).get("nur_franzi")][:self.ZULETZT_MAX]

    def spiele_wann(self):
        """v9: Wann lief welches eigene Spiel oder Programm zuletzt (nur Person und nur, was es noch gibt)?"""
        ids = [e["id"] for e in SPIELZIMMER if e["zeit"] == "gaming" or e["id"] == "spiel-malen"]
        return self.nutzung.wann(ids + [e["id"] for e in self.katalog if e.get("typ") == "desktop"])

    def ort(self, app_id):
        """Die Startseite meldet ein Spielzimmer-Spiel (oder None = zurück auf der Startseite)."""
        with self.lock:
            if app_id is not None and self.profile.zu():
                return                                     # v9: Es hat noch niemand ein Profil gewählt
            if app_id is None or self.app(app_id) is not None:
                self.aktuell = app_id
        self.yt_fenster.ort(app_id)

    def kiosk_ort(self, url):
        """kiosk.py meldet die Adresse im Browser: daraus folgt die App (für das Zeitkonto)."""
        with self.lock:
            if not url or url.startswith(START_URL):
                if self.aktuell and (self.app(self.aktuell) or {}).get("typ") == "web":
                    self.aktuell = None
                self._kw_extern = False                       # 8.0.52: wieder auf der eigenen Seite
                return
            if self.profile.zu():
                self.zurueck()                                # v9: noch kein Profil gewählt - keine fremde Seite
                return
            if self.aktuell == "spiel-kinderwelten" and urlsplit(url).hostname == kinderwelten_mod.SPIELE_HOST:
                return      # 8.0.52: Spiele der Kinderwelten zählen wie Geschichten & Rätsel
            for app in self.katalog:
                start = app.get("start", "")
                if app.get("typ") == "web" and start and _gleicher_ursprung(url, start):
                    self.aktuell = app["id"]
                    return
            if self.aktuell == self.SONGBUCH_APP and any(
                    _gleicher_ursprung(url, link) for link in self._bass_links()):
                return      # Video/Tabs/Backing aus dem Songbuch: zählt wie das Bass-Abenteuer
            if self.aktuell == self.SONGBUCH_APP and (urlsplit(url).hostname or "").endswith("ultimate-guitar.com"):
                return      # Tabs-Suche im Songbuch
            self.aktuell = "internet"

    def zurueck(self, eltern=False):
        """„Zur Startseite“ - von überall (langes EXIT, Guide-Taste, Zeitende).
        8.1: ein laufendes Retro-Spiel wird wie beim Zeitende mit Spielstand beendet („Weiter spielen“)."""
        laeuft, _ = self.system.retropie_zustand()
        if laeuft:
            if self.monoton() - getattr(self, "_retro_beendet", -1e9) > 15:
                self._retro_beenden()
            else:                                         # gerade eben schon gesichert und beendet (Zeitende)
                self.system.retropie("stop")
                self.system.spiel("stop")
        self.auftrag("dimmen", stufe=0)
        with self.lock:
            zurueck_zu = "#spiel-kinderwelten" if self.aktuell == "spiel-kinderwelten" and getattr(self, "_kw_extern", False) and not eltern else ""   # 8.0.52
            if self.aktuell == self.SONGBUCH_APP and getattr(self, "_songbuch_extern", False) and not eltern:
                zurueck_zu = self.songbuch_anker()                                                     # 8.1: zurück ins Songbuch
            self.aktuell, self._kw_extern, self._songbuch_extern = None, False, False
        self.yt_fenster.beenden("zur Startseite")                # v9: das Fenster schließt kiosk.py mit diesem Auftrag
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
        self._songbuch_oeffnen(adresse)
        return True, "Öffnet ..."

    # ------------------------------------------------------------ Retro: zuletzt gespielt
    def retro_spiele(self):
        """Favoriten und zuletzt gespielte Spiele (8.1: aus dem gemerkten Katalog, ohne Ausgeblendete)."""
        return self.retro_welt.spiele_kurz()

    def retro_starten(self, system, rom, weiter=False):
        """Nur Spiele aus dem Katalog - die Datei muss unter ~/RetroPie/roms/<system>/ liegen (8.1: retro_welt)."""
        ok, meldung = self.retro_welt.starten(system, rom, weiter)
        if not ok:
            return ok, meldung
        if system == "c64":                       # 4.1.1: welche Taste was macht - im Spiel eingeblendet
            for sekunden in (15, 35):
                zeit = threading.Timer(sekunden, self.system.retroarch, args=(C64_HINWEIS,))
                zeit.daemon = True
                zeit.start()
        return True, meldung

    def bass_songs(self):
        """Songbuch: Songs der Eltern mit ihren Links. 8.1: Erklärvideos nur, wo YouTube flüssig läuft (sonst kein toter Knopf)."""
        arten = tuple(a for a in BASS_ARTEN if a != "video" or self.youtube_ok())
        return [{"nr": i, "titel": song.get("titel", ""), "arten": [a for a in arten if song.get(a)]}
                for i, song in enumerate(self.einstellungen.get("bass") or []) if song.get("titel")]

    def bass_oeffne(self, nr, art):
        """Nur Links, die die Eltern eingetragen haben - das Kind kann keine Adresse eingeben."""
        songs = self.einstellungen.get("bass") or []
        if art not in BASS_ARTEN or not isinstance(nr, int) or not 0 <= nr < len(songs) or not songs[nr].get(art):
            return False, "Diesen Link gibt es nicht."
        if art == "video" and not self.youtube_ok():
            return False, "Videos laufen auf diesem Fernseher zu langsam. Nimm die Tabs!"
        if self.gesperrt:
            return False, self.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        self._songbuch_oeffnen(youtube_player(songs[nr][art]))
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
            self.einstellungen_schreiben()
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

    def eigenes_bild_pfad(self, art, name):
        if art == "zeichnung" and ZEICHNUNG_NAME.fullmatch(str(name or "")):
            pfad = self._pfad(os.path.join("zeichnungen", name))
        else:
            pfad = self.album_pfad(name) if art == "album" else None
        if not pfad or not os.path.isfile(pfad):
            raise ValueError("Dieses Bild gibt es nicht.")
        return pfad

    def bild_teilen(self, art, name, chat):
        """4.4: Das Kind schickt ein eigenes Bild (Zeichnung oder Album) an einen freigegebenen Kontakt."""
        pfad = self.eigenes_bild_pfad(art, name)
        if isinstance(chat, str) and chat.startswith("mail:"):            # 8.0.304: per E-Mail (wartet auf die Eltern)
            with open(pfad, "rb") as f:
                self.post_kind_senden(chat, "", bild=(f.read(), pfad.rsplit(".", 1)[1].lower().replace("jpeg", "jpg")))
            return next((g["name"] for g in self.post_tv() if g["id"] == chat), "Kontakt") + " (wenn Mama oder Papa Ja sagen)"
        return self.telegram_bild_senden(chat, pfad)

    def telegram_bild_senden(self, chat, pfad):
        ziel = next((c for c in self.telegram.schreibbar() if c["id"] == chat), None)
        if ziel is None:
            raise ValueError("Diesem Kontakt kannst du nicht schreiben.")
        if not pfad:
            raise ValueError("Ein Bild ist nicht mehr da. Nimm es heraus und häng es neu an.")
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

    def kk_cookie_frisch(self):
        """(Adresse, Anmeldung) so, wie sie jetzt im Browser des Fernsehers steht."""
        return self._kk_cookie(neu=True)

    def kk_abmelden(self, basis):
        """9.0.6: Der Fernseher vergisst die Anmeldung bei der Klassenkiste (und was sie dort abgelegt hat), dann Startseite."""
        with self._kk_neu:
            self._kk.update(cookie=None, zeit=0.0)
        self.auftrag("kk_abmelden", adresse=basis)
        self.zurueck()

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

    # ------------------------------------------------ 8.0.315: Sonntag - übrige Bonuszeit verfällt am Abend
    VERFALL_WARNEN = (14, 17)                     # um diese Stunden am Sonntag einmal erinnern (falls noch etwas übrig ist)

    def _verfall_takt(self, jetzt):
        if jetzt.weekday() != 6 or jetzt.hour not in self.VERFALL_WARNEN:
            return
        marke = (jetzt.date().isoformat(), jetzt.hour)
        if getattr(self, "_verfall_gewarnt", None) == marke:
            return
        self._verfall_gewarnt = marke
        with self.lock:
            rest = self.konto._uebrig(self.konto._tag(jetzt))
        minuten = sum(rest.values())
        if minuten <= 0:
            return
        self.familie.nachricht("⏳ Heute Abend verfällt deine übrige Bonuszeit dieser Woche: noch %d %s. Nutz sie noch!" % (
            minuten, "Minute" if minuten == 1 else "Minuten"), quelle="Franzi", bleibt=True, symbol="📺",
            sachlich="Heute Abend verfällt Bonuszeit: noch %d %s." % (minuten, "Minute" if minuten == 1 else "Minuten"))

    # ------------------------------------------------ 8.0.312: Meine Fernbedienung
    # ------------------------------------------------------------ 9.0.4: Zeichentablett
    def tablett_anzeige(self):
        e = tablett_mod.wirksam(self.einstellungen.get("tablett"))
        return dict(e, geraet=self.tablett_geraet, funktionen=[
            {"id": f, "name": n, "ueberall": f in tablett_mod.IN_PROGRAMMEN or f == "nichts", "tuxpaint": f in tablett_mod.IN_TUXPAINT or f == "nichts"}
            for f, n in tablett_mod.FUNKTIONEN], vorgabe=dict(tablett_mod.VORGABE))

    def tablett_aendern(self, wunsch, eltern=False):
        self.einstellungen_aendern({"tablett": tablett_mod.aendern(self.einstellungen.get("tablett"), wunsch, eltern)})
        return self.tablett_anzeige()

    def tablett_gemeldet(self, d):
        neu = tablett_mod.geraet(d)
        if neu != self.tablett_geraet:
            self.tablett_geraet = neu
            log.info("Zeichentablett: %s.", neu["name"] if neu else "abgezogen")
        return {"ok": True}

    def fernbedienung_anzeige(self):
        return {"funktionen": fb_mod.anzeige(self.einstellungen.get("fernbedienung")), "lernen": self.fb_lernen.zustand(),
                "fest": "Pfeile, OK und EXIT bleiben immer gleich."}

    def fernbedienung_lernen(self, funktion):
        self.fb_lernen.starten(str(funktion or ""))
        return self.fernbedienung_anzeige()

    def fernbedienung_abbrechen(self):
        self.fb_lernen.abbrechen()

    def fernbedienung_gelernt(self, code):
        """Von eingabe.py: diese Taste wurde im Lernmodus gedrückt."""
        if not self.fb_lernen.aktiv():
            return {"ok": False}
        funktion = self.fb_lernen.funktion
        self.fb_lernen.abbrechen()
        try:
            code = int(code)
            vorher = fb_mod.wirksam(self.einstellungen.get("fernbedienung"))
            neu = fb_mod.zuweisen(self.einstellungen.get("fernbedienung"), funktion, code)
            self.einstellungen_aendern({"fernbedienung": neu})
            getauscht = next((fb_mod.NAMEN[f] for f, c in vorher.items() if c == code and f != funktion), None)
            self.fb_lernen.ergebnis = {"funktion": funktion, "taste": code, "taste_name": fb_mod.tasten_name(code),
                                       "getauscht": getauscht, "getauscht_taste": fb_mod.tasten_name(vorher[funktion])}
        except (TypeError, ValueError) as fehler:
            self.fb_lernen.ergebnis = {"funktion": funktion, "fehler": str(fehler)}
        return {"ok": True}

    def fernbedienung_zuruecksetzen(self):
        self.fb_lernen.abbrechen()
        self.einstellungen_aendern({"fernbedienung": {}})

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
        neu = {"lieblinge": d.get("lieblinge", []), "thema": thema, "ansicht": ansicht}
        eigen = d.get("eigen", (self.einstellungen.get("startseite") or {}).get("eigen"))    # 8.0.317: ohne Angabe bleibt sie
        if eigen is not None:
            neu["eigen"] = eigen
        self.einstellungen_aendern({"startseite": neu})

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

    def _band_karaoke_da(self):
        return any(s.get("text") and not s.get("aus") for s in band_songs_mod.lade(self.ordner)) or bool(liederbuch_mod.lade(self.person_ordner))

    def band_karaoke(self):
        """8.0.291: Band-Songs mit Liedtext als Karaoke-Lieder (Zeitmarken aus Tempo, Takt 0 und den Einsätzen)."""
        takte = {x["id"]: len(x["schritte"]) / (4 * x.get("teilung", 1))
                 for x in bass_linien_mod.lade(self.ordner) + bass_linien_mod.LIEDER + band_songs_mod.stufen_linien(self.ordner)}
        aus, songs = [], {s["id"]: s for s in band_songs_mod.fuer_tv(self.ordner) if not s.get("stufe")}   # 8.1: je Song einmal
        for l in liederbuch_mod.lade(self.person_ordner):                 # 8.0.294: eigene Texte des Kindes zuerst
            s = songs.get(l["band"])
            if s and s.get("linie") in takte:
                text, marken = band_songs_mod.karaoke_marken(dict(s, text=l["text"]), takte[s["linie"]])
                aus.append({"id": "lb-" + l["id"], "titel": "📝 " + l["titel"], "liste": "📝 Mein Liederbuch", "dauer": None, "text": text,
                            "musik": True, "url": s["url"], "marken": marken, "band": s["id"], "eigen": l["text"], "eigen_titel": l["titel"]})
        for s in songs.values():
            if not s.get("text") or s.get("linie") not in takte:
                continue
            text, marken = band_songs_mod.karaoke_marken(s, takte[s["linie"]])
            if text:
                aus.append({"id": "band-" + s["id"], "titel": s["titel"], "liste": "🤘 Band-Songs", "dauer": None, "text": text,
                            "musik": True, "url": s["url"], "marken": marken, "band": s["id"]})
        return aus

    def liederbuch_speichern(self, angaben):
        """8.0.294: Das Kind hat einen eigenen Text zu einer Band-Melodie geschrieben (neu oder geändert)."""
        songs = {s["id"]: s for s in band_songs_mod.lade(self.ordner)}
        lied, neu = liederbuch_mod.speichern(self.person_ordner, angaben, set(songs), self.uhr())
        self.tonstudio.verknuepfen(angaben.get("projekt"), "lied", lied["id"])
        if neu:
            self.telegram.melde_eltern("kreativ", "📝 %s hat ein eigenes Lied gedichtet: „%s“ (Melodie: %s)\n\n%s" % (
                self.einstellungen.get("name") or "Dein Kind", lied["titel"], songs[lied["band"]]["titel"], liederbuch_mod.lesbar(lied["text"])))
            self.franzi_erlebnis("aufgabe")
        log.info("Liederbuch: „%s“ %s.", lied["titel"], "neu" if neu else "geändert")
        return lied

    # 8.0.295: Meine Auftritte (Karaoke mit der Band aufgenommen)
    def auftritte(self):
        return {"auftritte": sorted(auftritte_mod.alle_auftritte(self.person_ordner), key=lambda x: x["zeit"], reverse=True)}

    def auftritt_speichern(self, roh, titel, sekunden, projekt=""):
        if auftritte_mod.art(roh) == "webm":
            umpacken = getattr(self.system, "als_ogg", None)    # ffmpeg packt ohne Umrechnen in OGG um (Telegram: Sprachnachricht)
            roh = (umpacken(roh) if umpacken else None) or roh
        with self.lock:
            e = auftritte_mod.speichern(self.person_ordner, roh, titel, sekunden, self.uhr())
        self.tonstudio.verknuepfen(projekt, "auftritt", e["id"])
        name = self.einstellungen.get("name") or "Dein Kind"
        self.telegram.sende_eltern_ton("kreativ", roh if roh[:4] == b"OggS" else None, "🎤 %s hat gesungen: „%s“" % (name, e["titel"]))
        log.info("Auftritt gespeichert: %s (%d KB)", e["titel"], len(roh) // 1024)
        return e

    def auftritt_datei(self, kennung):
        return auftritte_mod.datei(self.person_ordner, str(kennung or ""))

    def auftritt_loeschen(self, kennung):
        weg = auftritte_mod.loeschen(self.person_ordner, str(kennung or ""))
        self.tonstudio.vergessen("auftritt", str(kennung or ""))
        return weg

    def kreativ_eltern(self):
        """8.0.296: Für die Eltern - eigene Lieder (Liederbuch) und behaltene Auftritte des Kindes."""
        songs = {s["id"]: s["titel"] for s in band_songs_mod.lade(self.ordner)}
        return {"lieder": [dict(l, text=liederbuch_mod.lesbar(l.get("text")), melodie=songs.get(l["band"], "–")) for l in sorted(liederbuch_mod.lade(self.person_ordner), key=lambda x: x.get("zeit", ""), reverse=True)],
                "auftritte": self.auftritte()["auftritte"]}

    def liederbuch_loeschen(self, kennung):
        weg = liederbuch_mod.loeschen(self.person_ordner, str(kennung or ""))
        self.tonstudio.vergessen("lied", str(kennung or ""))
        return weg

    # ------------------------------------------------------------ 8.1: Mein Musikstudio und „Meine Musik“ (musikstudio.py)
    def musikstudio(self):
        """Studio-Startseite: die Teile mit Freigabe (wie ihre Kacheln) und wie viel in „Meine Musik“ liegt."""
        kacheln = {k["id"]: k for k in self.kacheln()}
        teile = []
        for app_id, teil, _ in musikstudio_mod.TEILE:
            k = kacheln.get(app_id)
            if k:
                teile.append({"id": app_id, "teil": teil, "name": k["name"], "frei": k["frei"], "grund": k.get("grund") or ""})
        musik = self._meine_musik_liste()
        return {"teile": teile, "anzahl": len(musik), "neu": musik[0]["titel"] if musik else "",
                "songbuch": bool(self.bass_songs() or any(self.familie.einstellungen()["bass_bibliotheken"].values())),
                "dichten": any(s.get("text") and not s.get("aus") for s in band_songs_mod.lade(self.ordner)),   # Melodien fürs Liederbuch
                "bitten": len(musikstudio_mod.bitten(self.person_ordner)), **self.tonstudio.startseite()}      # v9

    def _meine_musik_liste(self):
        o, zeiten = self.lieder_ordner(), {l["id"]: l.get("zeit", "") for l in liederbuch_mod.lade(self.person_ordner)}
        eigene = [dict(l, zeit=zeiten.get(l["id"][3:], "")) for l in self.band_karaoke() if l["id"].startswith("lb-")]
        return musikstudio_mod.eintraege(auftritte_mod.alle_auftritte(self.person_ordner), eigene, lieder_mod.lieder(o),
                                         lieder_mod.songs(o), lieder_mod.aufnahmen(o) + lieder_mod.aeltere(o))

    def meine_musik(self):
        """Alles, was das Kind selbst gemacht hat - mit offenen Löschen-Bitten (bitte: true)."""
        with self.lock:
            liste = self._meine_musik_liste()
            offen = {(b["art"], b["id"]) for b in musikstudio_mod.aufraeumen(
                self.person_ordner, {(x["art"], x["id"]) for x in liste} | {("projekt", p["id"]) for p in self.tonstudio.liste()["projekte"]})}
        return {"eintraege": [dict(x, bitte=(x["art"], x["id"]) in offen) for x in liste]}

    def meine_musik_bitte(self, d):
        """Das Kind bittet die Eltern, ein Stück zu löschen (Telegram mit Knöpfen, Elternbereich)."""
        d = d if isinstance(d, dict) else {}
        art, kennung = musikstudio_mod.pruefe(d.get("art"), d.get("id"))
        with self.lock:
            stueck = {"titel": self.tonstudio.bitte_titel(kennung)} if art == "projekt" else \
                next((x for x in self._meine_musik_liste() if x["art"] == art and x["id"] == kennung), None)
            if not stueck:
                raise ValueError("Das gibt es in deiner Musik nicht mehr.")
            b, neu = musikstudio_mod.bitte_stellen(self.person_ordner, art, kennung, stueck["titel"], self.uhr())
        if neu:
            self.telegram.melde_eltern("kreativ", "🗑️ %s möchte aus „Meine Musik“ löschen: %s „%s“." % (
                self.einstellungen.get("name") or "Dein Kind", musikstudio_mod.ART_NAME[art], b["titel"]),
                knoepfe=[[("🗑️ Löschen", "x:%d:j" % b["nr"]), ("💾 Behalten", "x:%d:n" % b["nr"])]], schluessel="musik-%d" % b["nr"])
            log.info("Meine Musik: Löschen-Bitte %d (%s %s).", b["nr"], art, kennung)
        return b

    def meine_musik_entscheiden(self, nr, ja, von=None):
        """Eltern beantworten eine Löschen-Bitte. ja = löschen. Rückgabe: die Bitte (ValueError, wenn schon beantwortet)."""
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("Diese Bitte gibt es nicht.")
        with self.lock:
            b = next((x for x in musikstudio_mod.bitten(self.person_ordner) if x["nr"] == nr), None)
            if not b:
                raise ValueError("Diese Bitte ist schon beantwortet.")
            if ja and b["art"] == "takt":            # ein Takt in einem großen Lied: erst dort heraus - die Bitte bleibt offen
                benutzt = lieder_mod.takt_in_songs(self.lieder_ordner(), b["id"])
                if benutzt:
                    raise ValueError("Dieser Takt steckt noch in „%s“ – erst das große Lied löschen." % benutzt[0])
            if ja:
                try:
                    self._musik_stueck_loeschen(b["art"], b["id"])
                except ValueError:
                    pass                                 # schon anders gelöscht - die Bitte ist trotzdem erledigt
            musikstudio_mod.bitte_nehmen(self.person_ordner, nr)
        wer = (von or {}).get("name") or "Mama oder Papa"
        self.familie.nachricht(("🗑️ „%s“ ist jetzt gelöscht." if ja else "💾 „%s“ bleibt in deiner Musik.") % b["titel"], art="eltern",
                               quelle="Meine Musik")
        self.telegram.abschliessen("musik-%d" % nr, "%s „%s“ %s (%s)." % (
            "🗑️" if ja else "💾", b["titel"], "gelöscht" if ja else "bleibt", wer))
        log.info("Meine Musik: Bitte %d %s.", nr, "gelöscht" if ja else "abgelehnt")
        return b

    def _musik_stueck_loeschen(self, art, kennung):
        if art == "projekt":
            self.tonstudio.projekt_loeschen(kennung)
        elif art == "auftritt":
            self.auftritt_loeschen(kennung)
        elif art == "lied":
            self.liederbuch_loeschen(kennung)
        elif art == "takt":
            self.lied_loeschen(kennung)
        elif art == "song":
            self.lied_song_loeschen(kennung)
        elif art == "aufnahme":
            self.lied_aufnahme_loeschen(kennung)

    def meine_musik_eltern(self):
        return {**self.tonstudio.fuer_eltern(), "eintraege": self.meine_musik()["eintraege"], "bitten": musikstudio_mod.bitten(self.person_ordner)}

    def _musikstudio_migrieren(self):
        """8.1: Die Musik-Akademie (spiel-bass) gibt es nicht mehr - Lieblinge, „Zuletzt“ und die Reihenfolge der Kacheln
        zeigen aufs Musikstudio (idempotent, protokolliert). Die Songs des Songbuchs bleiben, wo sie sind (einstellungen.bass,
        familie.bass_bibliotheken); Bass-Abenteuer und Studio lesen sie dort."""
        alt, neu, geaendert = "spiel-bass", musikstudio_mod.STUDIO_ID, []
        st = self.einstellungen.get("startseite")
        if isinstance(st, dict) and alt in (st.get("lieblinge") or []):
            lieb = [neu if x == alt else x for x in st["lieblinge"]]
            st["lieblinge"] = [x for i, x in enumerate(lieb) if x not in lieb[:i]]
            geaendert.append("Lieblinge")
        for bereich, liste in (self.einstellungen.get("kachel_reihenfolge") or {}).items():
            if isinstance(liste, list) and alt in liste:
                self.einstellungen["kachel_reihenfolge"][bereich] = [x for x in liste if x != alt]
                geaendert.append("Reihenfolge " + str(bereich))
        sz = self.einstellungen.get("spielzimmer")
        if isinstance(sz, dict) and alt in sz:
            del sz[alt]
            geaendert.append("Einstellungen der Kachel")
        if geaendert:
            self.einstellungen_schreiben()
        zuletzt = daten.lies_json(self._pfad("zuletzt.json"), None)
        if isinstance(zuletzt, list) and alt in zuletzt:
            daten.schreibe_json(self._pfad("zuletzt.json"), [x for x in zuletzt if x != alt])
            geaendert.append("Zuletzt")
        if geaendert:
            log.info("8.1: Musik-Akademie entfernt - umgestellt: %s.", ", ".join(geaendert))

    def karaoke_liste(self):
        """Lieder mit Text: zuerst die Band-Songs (8.0.291), dann die Klassenkiste (nur lesen, mit der Anmeldung des Kindes)."""
        band = self.band_karaoke()
        if not self.klassenkiste_basis():
            return band
        try:
            daten = self.klassenkiste_json("/api/playlists/karaoke") or {}
        except ValueError:
            if band:
                return band                                  # Klassenkiste gerade nicht da - die Band-Songs gehen trotzdem
            raise
        lieder = band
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
        return {"aktiv": bool(hs.get("aktiv")), "port": int(hs.get("port", HANDYSPIELE_PORT)), "bewegung": hs.get("bewegung") is not False}

    def heimnetz_tls(self):
        """8.0.141: Eltern-Seite und Spielraum über HTTPS (Schalter bei der Eltern-Seite; Standard aus)."""
        return bool((self.einstellungen.get("eltern_lan") or {}).get("tls"))

    def heimnetz_schema(self):
        return "https" if self.heimnetz_tls() else "http"

    def tls_kontext(self):
        """SSL-Kontext für die Heimnetz-Server (legt das Zertifikat beim ersten Mal an) oder None, wenn aus."""
        return tls_mod.kontext(self.ordner, self._eigene_ip()) if self.heimnetz_tls() else None

    def tls_info(self):
        return {"an": self.heimnetz_tls(), **tls_mod.info(self.ordner)} if self.heimnetz_tls() else {"an": False}

    def _eigene_ip(self):
        import socket
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))      # Testnetz-Adresse: es wird nichts gesendet, nur die Route gewählt
                return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"

    def raum_oeffnen(self):
        return self.spielraum.raum_oeffnen()

    def raum_adresse(self):
        return self.spielraum.raum_adresse()

    def raum_tv(self, striche_ab=None):
        return self.spielraum.raum_tv(striche_ab)

    def raum_tv_aktion(self, daten):
        return self.spielraum.raum_tv_aktion(daten)

    # Handys (über den eigenen Server im Heimnetz, siehe web.RaumHandler)
    RAUM_VERSUCHE = 10            # 8.0.140: Fehlversuche je Absender …
    RAUM_VERSUCHE_FENSTER = 60    # … in so vielen Sekunden, danach kurz warten

    def raum_beitreten(self, schluessel, name, symbol, leicht, absender=''):
        return self.spielraum.raum_beitreten(schluessel, name, symbol, leicht, absender)

    def raum_zustand(self, geheim):
        return self.spielraum.raum_zustand(geheim)

    def raum_aktion(self, geheim, daten):
        return self.spielraum.raum_aktion(geheim, daten)

    def raum_schliessen(self, grund=''):
        return self.spielraum.raum_schliessen(grund)

    def raum_tick(self):
        return self.spielraum.raum_tick()

    def raum_neigen(self, geheim, x, y):                    # 8.0.148
        return self.spielraum.raum_neigen(geheim, x, y)

    def raum_neigungen(self):
        return self.spielraum.raum_neigungen()

    def raum_neigung_warten(self, stand, hoechstens_s):
        return self.spielraum.raum_neigung_warten(stand, hoechstens_s)

    def lan_adressen(self):
        """Adressen der Eltern-Seite fürs Handy (Name im Heimnetz und IP), nur wenn sie an ist."""
        import socket
        lan = self.einstellungen.get("eltern_lan") or {}
        if not lan.get("aktiv"):
            return []
        port = lan.get("port", 8766)
        schema = self.heimnetz_schema()
        adressen = ["%s://%s.%s:%d" % (schema, socket.gethostname(), "local", port)]   # Name im Heimnetz (mDNS)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))      # Testnetz-Adresse: es wird nichts gesendet, nur die Route gewählt
                adressen.append("%s://%s:%d" % (schema, s.getsockname()[0], port))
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
        self.franzi_welt.nachtbitte_takt()         # 9.0.11
        if self.diamanten.reserviert and self.monoton() >= getattr(self, "_klaeren_ab", 0):
            self._klaeren_ab = self.monoton() + 60
            with self.lock:                                           # v9: ein Kauf, der sich nicht fertig speichern ließ
                self._diamanten_klaeren()
        self.profile.takt(self.monoton() - self.letzte_eingabe)      # v9: nach Leerlauf gilt das strengste Profil
        if self.konto.zustand.get("datum") not in (None, jetzt.date().isoformat()):
            self.woche_fortschreiben()             # neuer Tag: gestern in die Wochenübersicht
            try:
                self.jahrbuch.sichern((jetzt.date() - timedelta(days=1)).year)               # 9.3
            except Exception:  # noqa: BLE001 - ein Fehler im Jahrbuch darf den Takt nicht anhalten
                log.exception("Jahrbuch sichern")
            self.ferien_auffrischen()
        laeuft, _ = self.system.retropie_zustand()
        self.kurzzeit.takt(laeuft or self.aktuell == "internet" or (self.app(self.aktuell) or {}).get("typ") in ("desktop", "web"))
        with self.lock:
            if self._retropie_vorher and not laeuft and self.aktuell == "games":
                self.aktuell = None
            self._retropie_vorher = laeuft
            app_id = None if self.profile.zu() else "games" if laeuft else self.aktuell      # v9: ohne Auswahl läuft keine Zeit
            app = self.app(app_id) if app_id != "internet" else \
                {"id": "internet", "name": "Internet", "typ": "web", "zeit": "internet"}     # 8.0.10: Internet-Zeit
            laeuft_archiv = getattr(self, "_archiv_laeuft", None)
            if app and laeuft_archiv and laeuft_archiv[0] == app_id and self.monoton() - laeuft_archiv[2] < 60:
                app = self._archiv_eintrag_app(app, laeuft_archiv[1])     # 6.9.41: Belohnungs-Film
            if app and app_id == videothek_mod.APP:
                app = self.videothek.app_im_takt(app, jetzt)                    # v9: Leihfilm, Archiv oder nur stöbern
            ruhig = self.monoton() - self.letzte_eingabe
            ereignisse = self.konto.tick(jetzt, app, sekunden, aktiv=ruhig < LEERLAUF_S)
            internet_ruhig = app_id == "internet" and ruhig >= INTERNET_LEERLAUF_S
        self.familie.tick(jetzt, app, sekunden, aktiv=ruhig < LEERLAUF_S)
        self._laune_runde(app, sekunden, ruhig < LEERLAUF_S, laeuft)          # 8.0.214
        self.telegram.tick()                       # 4.3: wartende Nachrichten nach der Sperrzeit zeigen
        self.raum_tick()                           # 4.3: Spielraum (Zeit, Sperrzeiten, Spielablauf)
        self.nutzung.zaehle(jetzt, app_id, sekunden, ruhig < LEERLAUF_S or self.hoerbuch_laeuft())
        try:
            self.retro_welt.takt(jetzt, laeuft, sekunden)                    # 8.1: Spielzeit je Retro-Spiel
        except Exception:   # noqa: BLE001 - die Retro-Statistik darf nie den Takt stören
            log.exception("Retro-Spielzeit")
        self._franzi_tv(jetzt, app_id, sekunden, ruhig < LEERLAUF_S)
        try:
            self.videothek.takt(jetzt, app_id, sekunden)                     # v9: vor den Sperrzeiten, damit die Leihfrist wartet
        except Exception:   # noqa: BLE001 - die Videothek darf nie den Takt stören
            log.exception("Videothek")
        if not self.konto.sonder_aktiv(jetzt):
            self._sperrzeiten(jetzt, app, laeuft)
        self._sonder_ende(jetzt, laeuft)
        self._standby_takt(laeuft, ruhig)                # 6.9.47
        self._wecker_takt(jetzt)
        self._meintag_takt(jetzt)
        self.sichten.takt(jetzt)                                          # v9: Mein Tag und Erinnerungen der anderen Personen
        self.postfaecher.takt()
        self._post_takt(jetzt)                                            # 8.0.304 (Abruf läuft im Hintergrund)
        try:
            self._kalender_takt(jetzt)                                    # 8.0.289
        except Exception:   # noqa: BLE001 - der Kalender darf nie den Takt stören
            log.exception("Kalender")
        try:
            self.motivation_takt(jetzt)                                   # 8.0.65
        except Exception:   # noqa: BLE001 - Motivation darf nie den Takt stören
            log.exception("Tagesaufgaben")
        try:
            self._ueben_takt(jetzt)                                       # 9.0.6
        except Exception:   # noqa: BLE001
            log.exception("Belohnung fürs Üben")
        try:
            self._verfall_takt(jetzt)                                     # 8.0.315
        except Exception:   # noqa: BLE001
            log.exception("Bonus-Verfall")
        self._retro_laeuft = laeuft
        if not (laeuft or self.aktuell):           # 8.0.19: läuft eine App, warten Abrufe im Hintergrund (volle Leistung)
            self._scraper_nachts(jetzt, laeuft)
            self._update_takt(jetzt)               # 8.0.29: einmal am Tag nach einer neuen Version sehen
            self.wetter.tick()                     # 5.0: im Hintergrund, höchstens alle 30 min
            self.schule.tick(jetzt)                # 5.0: Klassenkiste alle 15 min, Morgen-Check am Abend
            self.fabrikspiele.tick()               # 9.0.2: Spieldaten holen, damit die Kachel erscheint und ohne Warten öffnet
            self.kk_waechter.tick()
            self.klassenkiste.tick()               # 9.0.2: persönliche Nachrichten der Eltern (nur Telegram und Eltern-Seite)
        for art, wert in ereignisse:
            if art == "warnung":
                self._warne("Noch %d %s!" % (wert, "Minute" if wert == 1 else "Minuten"))
            elif art == "kulanz":
                self._warne("Die Zeit ist um - noch %d Minuten zum Speichern und Beenden." % wert)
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

    def _warne(self, text):
        """Zeitwarnung: in den Eingang und mit Gong auf den Bildschirm (auch wenn Franzi aus ist)."""
        if self.still():
            return                       # Gute-Nacht-Modus: keine Töne, nichts einblenden
        self.postfaecher.zustellen(text, "zeit", wie="warnung")

    def _warnung_zeigen(self, text):
        self.system.gong()
        self.melde(text)
        self.auftrag("hinweis", text=text)
        if self.system.retropie_zustand()[0]:
            self.system.retroarch("SHOW_MSG " + text)

    def _beende_wegen_zeit(self, retropie):
        self.postfaecher.zustellen("Für heute ist die Spielzeit vorbei. Freie Apps gehen noch.", "zeit", wie="kurz")
        self.telegram.melde_eltern("zeit", "Die Spielzeit für heute ist aufgebraucht.")
        if retropie:
            self._retro_beenden()
        self.zurueck()
        self.familie.zeitende()

    # 8.0.67: Bereiche für die Statistik (Symbol der App bzw. feste Zuordnung im Spielzimmer)
    STAT_BEREICHE = {"film": "filme", "video": "filme", "spiel": "spiele", "lernen": "lernen", "buch": "lernen",
                     "musik": "musik", "malen": "kreativ", "web": "internet", "mond": "gutenacht"}
    STAT_SPIELZIMMER = {"spiel-malen": "kreativ", "spiel-gestalten": "kreativ", "spiel-karaoke": "musik", "spiel-musikstudio": "musik", "spiel-stimme": "lernen",
                        "spiel-franzi": "franzi", "spiel-schatzkiste": "franzi", "spiel-fit": "franzi", "spiel-aufgaben": "franzi", "spiel-meintag": "franzi", "spiel-nachrichten": "familie",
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
        for alt, name in aufraeumen_mod.ENTFERNT.items():        # 8.1: alte Nutzung entfernter Kacheln behält ihren Namen
            namen.setdefault(alt, {"name": name, "farbe": "", "zeit": "gaming", "lernen": False, "bereich": "spiele", "entfernt": True})
        for alt in aufraeumen_mod.ZUSAMMEN:
            namen.setdefault(alt, dict(namen["spiel-konto"], name={"spiel-gutschein": "Gutschein", "spiel-sticker": "Sticker"}[alt]))
        namen["internet"] = {"name": "Internet", "farbe": "#607d8b", "zeit": "zaehlt", "lernen": False, "bereich": "internet"}
        namen["games"] = {"name": "Retro-Spiele", "farbe": "#e4002b", "zeit": "zaehlt", "lernen": False, "bereich": "spiele"}
        namen["spiel-bass"] = {"name": "Musik-Akademie", "farbe": "", "zeit": "frei", "lernen": True, "bereich": "lernen"}   # 8.1: entfernt, alte Tage bleiben lesbar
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
                "sterne": {"tage": self.diamanten.tage, "getauscht": dict(mz.get("getauscht") or {}),
                           "listen": dict(mz.get("listen_tage") or {}), "konto": self.diamanten.stand}}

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
    def sicherung_erstellen(self, bilder=True):
        self.speichere_konto()
        self.familie.speichern(sofort=True)
        with self.lock:
            self.postfaecher.takt(sofort=True)
            return sicherung_mod.erstellen(self.ordner, self.version, self.uhr().isoformat(timespec="seconds"), bilder)

    def sicherung_einspielen(self, roh):
        """Prüfen, alten Stand sichern, dann schreiben und den Server neu starten (systemd startet ihn wieder).
        Geschrieben wird erst kurz nach der Antwort an die Eltern-Seite, unter der Sperre und direkt vor dem Neustart -
        so kann der laufende Server die eingespielten Dateien nicht mehr überschreiben."""
        inhalt = sicherung_mod.pruefen(roh)
        bleiben = sicherung_mod.passt(self.ordner, inhalt)       # v9: Profile und „Kindergerät“ vertragen sich
        zeit = self.uhr().isoformat(timespec="seconds")
        with self.lock:
            self.speichere_konto()
            self.familie.speichern(sofort=True)
            self.postfaecher.takt(sofort=True)
            alt = sicherung_mod.eigene_sicherung(self.ordner, self.version, zeit)
        token = (self.einstellungen.get("telegram") or {}).get("token", "")

        def los():
            with self.lock:
                sicherung_mod.einspielen(self.ordner, inhalt, token)
                log.warning("Sicherung eingespielt (alter Stand: sicherungen/%s) - Server startet neu.", alt)
                self.prozess_neustart()
        threading.Timer(1.0, los).start()
        bilder = sum(1 for n in inhalt if n.startswith("zeichnungen/"))
        dazu = " Nicht in der Sicherung und deshalb unverändert: %s." % ", ".join(map(self.profile.name, bleiben)) if bleiben else ""
        return "Sicherung wird eingespielt (%d Bilder). Der Fernseher lädt gleich neu. Alter Stand: %s.%s" % (bilder, alt, dazu)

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
                    self.einstellungen_schreiben()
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

    LAN_NOTBREMSE = 30            # 8.0.140: so viele Fehlversuche im Heimnetz (alle Geräte) je Stunde …
    LAN_NOTBREMSE_S = 900         # … sperren das Heimnetz insgesamt für 15 Minuten

    def _pin_sperre(self, quelle, von):
        """8.0.140: Im Heimnetz hat jedes Gerät seine eigene Sperre - Fehlversuche eines Handys sperren nicht alle Eltern.
        Ohne Absender (alte Aufrufer) gilt die gemeinsame Heimnetz-Sperre."""
        if quelle != "lan" or not von:
            return self.pin_sperren[quelle]
        geraete = self.pin_daten.setdefault("sperre_lan_geraete", {})
        if von not in geraete and len(geraete) >= 50:          # nie unbegrenzt wachsen: freie Einträge zuerst weg
            for ip in [ip for ip, z in geraete.items() if not z.get("fehler")] or list(geraete)[:1]:
                geraete.pop(ip, None)
        return pin_mod.Sperre(geraete.setdefault(von, {"fehler": 0, "gesperrt_bis": 0}))

    def _lan_notbremse(self, jetzt, fehler=False):
        """Restsekunden der Notbremse; mit fehler=True wird ein Fehlversuch gezählt."""
        self._lan_fehler = [t for t in self._lan_fehler if jetzt - t < 3600]
        if fehler:
            self._lan_fehler.append(jetzt)
        if len(self._lan_fehler) >= self.LAN_NOTBREMSE:
            return max(0, int(self._lan_fehler[-1] + self.LAN_NOTBREMSE_S - jetzt))
        return 0

    def eltern_anmelden(self, pin, quelle="tv", von=""):
        """Rückgabe (token oder None, meldung). quelle: "tv" (Kiosk) oder "lan" (Eltern-Seite im Heimnetz)."""
        quelle = "lan" if quelle == "lan" else "tv"
        if not self.pin_gesetzt():
            return None, "Es ist noch keine PIN festgelegt."
        with self.lock:
            sperre = self._pin_sperre(quelle, von)
            rest = sperre.gesperrt_fuer(time.time())
            if not rest and quelle == "lan":
                rest = self._lan_notbremse(time.time())
            eintrag = dict(self.pin_daten["hash"])
        if rest:
            meldung = pin_mod.sperr_meldung(rest)
            log.warning("Eltern-Anmeldung (%s) abgewiesen: %s", quelle, meldung)
            return None, meldung
        stimmt = pin_mod.pin_stimmt(pin, eintrag)          # 8.0.75: der langsame Hash läuft außerhalb des Locks
        token = None
        with self.lock:
            ok, meldung = sperre.eintragen(stimmt, time.time())
            if not ok and quelle == "lan":
                self._lan_notbremse(time.time(), fehler=True)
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
                self.sitzungen[token] = self.monoton() + self._sitzung_s()
        if not ok:
            log.warning("Eltern-Anmeldung (%s) abgewiesen: %s", quelle, meldung)
            self._pin_fehler_melden(quelle, fehler, gesperrt, von, sperre)
            return None, meldung
        log.info("Eltern angemeldet (%s).", "Fernseher" if quelle == "tv" else "Heimnetz")
        return token, ""

    def _pin_fehler_melden(self, quelle, fehler, gesperrt, von="", sperre=None):
        """8.0.75: Ab dem 3. Fehlversuch (und bei jeder Sperre) die Eltern per Telegram benachrichtigen, höchstens alle 10 min."""
        if fehler < PIN_MELDEN_AB or not (fehler == PIN_MELDEN_AB or gesperrt):
            return
        jetzt = self.monoton()
        if quelle in self._pin_gemeldet and jetzt - self._pin_gemeldet[quelle] < PIN_MELDEN_PAUSE_S:
            return
        self._pin_gemeldet[quelle] = jetzt
        ort = "Am Fernseher" if quelle == "tv" else "Auf der Eltern-Seite im Heimnetz%s" % (" (Gerät %s)" % von if von else "")
        rest = (sperre or self.pin_sperren[quelle]).gesperrt_fuer(time.time())
        text = "🔐 %s wurde %d× eine falsche Eltern-PIN eingegeben (%s Uhr)." % (ort, fehler, self.uhr().strftime("%H:%M"))
        if rest:
            text += " Die Anmeldung dort ist jetzt %d Minuten gesperrt." % ((rest + 59) // 60)
        self.telegram.melde_eltern("pin", text)

    def pin_fehler_heute(self):
        z = self.pin_daten.get("fehler_heute") or {}
        if z.get("datum") != self.uhr().date().isoformat():
            return {"tv": 0, "lan": 0}
        return {q: int(z.get(q, 0)) for q in PIN_QUELLEN}

    SITZUNG_WAHL = (15, 30, 60, 120, 240)          # 8.0.190: Minuten ohne Aktion bis zur nächsten PIN-Abfrage

    def _sitzung_s(self):
        m = (self.einstellungen.get("eltern_ansicht") or {}).get("sitzung_min", SITZUNG_S // 60)
        return (m if m in self.SITZUNG_WAHL else SITZUNG_S // 60) * 60

    def sitzung_neu(self):
        """8.0.79: Sitzung direkt nach dem Festlegen der ersten PIN am Fernseher (keine dritte Eingabe)."""
        token = secrets.token_urlsafe(24)
        with self.lock:
            self.sitzungen[token] = self.monoton() + self._sitzung_s()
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
            self.sitzungen[token] = self.monoton() + self._sitzung_s()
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
            self.pin_daten["sperre_lan_geraete"] = {}               # 8.0.140: auch die Sperren der einzelnen Geräte
            self._lan_fehler = []
            daten.schreibe_json(self._pfad("pin.json"), self.pin_daten)
            self.sitzungen.clear()
        log.info("Eltern-PIN festgelegt.")
        return True, "PIN gespeichert."

    def eltern_daten(self):
        jetzt = self.uhr()
        # 8.0.142 (V1): Ordner-Durchläufe, Dateien, Netz und openssl vor der Sperre - der Fernseher fragt alle 2 s nach dem
        # Status und soll nicht warten, während die Eltern-Seite das Album zählt (Pi 3, SD-Karte).
        draussen = {"speicher": self.speicher_status(), "album": self.album_liste(), "klaenge": klaenge_mod.liste(),
                    "hintergruende": self.hintergruende(), "bildplaetze": self.bildplaetze(),
                    "woche": daten.lies_json(self._pfad("woche.json"), {}) or {},
                    "domains": daten.lies_json(self._pfad("domains.json"), {}) or {},
                    "adressen": self.lan_adressen(), "tls": self.tls_info(),
                    "programme": programme_mod.uebersicht(self.programm_which)}          # 8.0.245
        with self.lock:
            return dict(self._eltern_daten_gesperrt(jetzt), **draussen)

    def _eltern_daten_gesperrt(self, jetzt):
        """Teil von eltern_daten, der den Zustand liest - nur unter self.lock aufrufen."""
        z = self.konto._tag(jetzt)
        einst = copy.deepcopy(self.einstellungen)
        if (einst.get("telegram") or {}).get("token"):
            einst["telegram"]["token"] = telegram_mod.VERSTECKT    # Token nie zurück an den Browser
        if (einst.get("telegram") or {}).get("eltern_token"):
            einst["telegram"]["eltern_token"] = telegram_mod.VERSTECKT   # 8.0.305: Eltern-Bot ebenso
        if (einst.get("metadaten") or {}).get("tmdb"):             # 8.0.25: TMDB-Schlüssel auch nicht
            einst["metadaten"]["tmdb"] = telegram_mod.VERSTECKT
        if isinstance(einst.get("telegram"), dict):              # 4.3: Kontakte mit allen Feldern (alte = Eltern)
            einst["telegram"]["chats"] = telegram_mod.einstellungen(einst["telegram"])["chats"]
        return {
            "wecker_naechster": self.wecker_naechster(),                      # 8.0.90
            "einrichtung_offen": self.einrichtung_offen(),                     # 8.0.79
            "pin_fehler_heute": self.pin_fehler_heute(),                       # 8.0.75
            "version": self.version,
            "englisch_ton": self.sprecher.stand(self.englisch_eigene()),       # 8.0.263
            "telegram_unbekannt": list(self.telegram.unbekannt),
            "telegram_stoerung": self.telegram.stoerungen(),                        # v9: fremder Server am Bot, Token ungültig
            "telegram_fragen": self.telegram.offene_fragen(),                        # v9: Nachrichten, bei denen der Empfänger fehlt
            # v9: Empfänger zur Auswahl (nur nötig, wenn es mehrere sind) und wem welcher Freund schreibt
            "empfaenger": [{"id": p, "name": self.profile.name(p)} for p in self.postfaecher.ids()],
            "postfach_offen": self.briefkasten.offen_fuer_eltern(),               # Freigaben, zurückgehaltene Mails, Antworten
            "postfach": {str(c["id"]): self.telegram.person_von(c) for c in self.telegram.einstellungen()["chats"] if not c["eltern"]},
            "telegram_verlauf": self.telegram.verlauf_fuer_eltern(),
            "nachrichten_stand": dict(zip(("gesendet", "grenze"), self.telegram.zaehler_heute()), neu=self.telegram.freunde_ungelesen(),
                                      vip=self.telegram.vip_bis[11:16] if self.telegram.vip_aktiv() else ""),             # 8.0.26
            "ton_jetzt": self.ton["ziel"], "kopfhoerer": bool(self.kopfhoerer),
            "telegram_meldungen": dict(telegram_mod.MELDUNG_ARTEN),
            "einstellungen": einst,
            "regeln": self._regeln(), "apps": copy.deepcopy(self.katalog),
            "spielzimmer": copy.deepcopy(self.spielzimmer()),           # 4.6: eingebaute Spiele und Kacheln
            "bundeslaender": ferien_mod.LAENDER, "ferien_bekannt_bis": ferien_mod.bekannt_bis(),
            "archiv": archiv_mod.einstellungen(self.einstellungen.get("archiv")),                                                       # 6.9.41
            "bildschirm": self.bildschirm(),                                               # 6.9.47
            "erst_dann": self.erst_dann(),                                                 # 6.9.66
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
                           alle_ansichten=[{"id": k, "name": n} for k, n in design_mod.ANSICHTEN if k in design_mod.AKTIV],   # 8.0.290
                           ),
            "wetter": dict(wetter_mod.einstellungen(einst.get("wetter")), jetzt=self.wetter.fuer_tv()),
            "schule": dict(schule_mod.einstellungen(einst.get("schule")), eingerichtet=self.schule.eingerichtet(),
                           stand=self.schule.fuer_tv()),
            "kinderwelten": kinderwelten_mod.einstellungen(einst.get("kinderwelten")),
            "radar": radar_mod.einstellungen(einst.get("radar")),                        # 8.0.209
            "news": self.news.fuer_eltern(),
            "meintag": meintag_mod.einstellungen(einst.get("meintag")),            # 6.2
            "meintag_heute": self.meintag_heute(jetzt),
            "meintag_blick": meintag_blick_mod.einstellungen(einst.get("meintag_blick")),   # v9
            "meintag_verlauf": (meintag_mod.zustand_fuer(self.meintag_zustand, jetzt.date()).get("verlauf") or {}),   # 8.0.8
            "meintag_faecher": self._schulfaecher(),
            "franzi": franzi_mod.einstellungen(einst.get("franzi")),               # 6.9
            "franzi_besitz": list((self.franzi_zustand or {}).get("besitz") or []),  # 6.9.11: was Franzi schon hat
            "franzi_katalog": [{"id": k[0], "art": k[1], "name": k[2], "symbol": k[3], "preis": k[4], "start": k[5],
                                "level": franzi_mod.NUR_LEVEL.get(k[0]), "spiel": franzi_mod.NUR_SPIEL.get(k[0]), "tage": franzi_mod.MIN_TAGE.get(k[0]),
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
                      "tagesart": zeitkonto.tagesart(jetzt.date(), self._regeln()),
                      "toepfe": self.konto.toepfe(jetzt), "extra_rest_min": self.konto.extra_rest_min(jetzt),     # 8.1
                      "sperre": self._sperre_info(jetzt)},
            "vereinbarung": self.vereinbarung_stand("eltern"),                                                  # v9
            "wochenkonto": self.wochenkonto_eltern(jetzt),                                                      # v9
            "gesperrt": self.gesperrt_anzeige(jetzt),
            "sperr_ausnahmen": self.sperr_ausnahmen(),                                                          # 8.1
            "familie": self.familie.einstellungen(),
            "bass_tagebuch": self.familie.bass_tagebuch(jetzt.date()),
            "druck_bitten": self.druckstelle.wartend(),                                 # 9.0.4
            "musik_bitten": len(musikstudio_mod.bitten(self.person_ordner)),          # 8.1: Löschen-Bitten aus „Meine Musik“
            "band_songs": band_songs_mod.lade(self.ordner),                                                    # 8.0.281
            "sticker": self.familie.album(),
            "lernen_heute_min": self.familie.zustand["lern_s"] // 60
            if self.familie.zustand["lern_datum"] == jetzt.date().isoformat() else 0,
            "lernstand": self.familie.lernstand(),
            "zeittausch": dict(self.zeittausch.e(), heute=self.zeittausch.heute(self.uhr())),                  # 9.3
            "shop_regale": self.laden.regale_da(),                                                     # 9.3.1
            "belohnungen": belohnungen_mod.fuer_eltern(self.einstellungen.get("belohnungen")),                 # 9.0.6
            "zeichnungen_gesehen": self.familie.zustand["zeichnungen_gesehen"],
            "meldungen": [self.postfaecher.von().wie_8x(e) for e in reversed([e for e in self.postfaecher.von().eintraege if e["bleibt"]][-10:])],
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
        self.profile.pruefe_aenderbar(aenderungen)
        with self.lock:
            neu = copy.deepcopy(self.einstellungen)
            for feld, wert in aenderungen.items():
                typ = EINSTELLUNGEN_FELDER.get(feld)
                if typ is None or not isinstance(wert, typ):
                    raise ValueError("Unbekanntes oder falsches Feld: %s" % feld)
                neu[feld] = wert
            if "zeit" in aenderungen and isinstance(neu["zeit"].get("sperrzeiten"), list):     # 8.1: neue Sperrzeit → Kennung
                neu["zeit"] = copy.deepcopy(neu["zeit"])
                self._sperr_ids([s for s in neu["zeit"]["sperrzeiten"] if isinstance(s, dict)])
            regeln = zeitkonto.neue_regeln(neu.get("zeit") or {})
            zeitkonto.pruefe_regeln(regeln)
            _pruefe_bass(neu.get("bass") or [])
            familie_mod.pruefe(neu.get("familie") or {})
            if "wecker" in neu:
                neu["wecker"] = wecker_mod.pruefe(neu["wecker"])
            _pruefe_einfach(neu)                                                 # 8.0.142 (V4): Schalter & Auswahlen als Tabelle
            if "motivation" in neu:                                              # 8.0.65
                neu["motivation"] = motivation_mod.pruefe(neu["motivation"])
            if "lernen" in neu:                                                  # v9: Lernort
                neu["lernen"] = {k: v for k, v in lernen_mod.pruefe_einstellungen(neu["lernen"]).items() if k in neu["lernen"]}
            if "youtube" in neu:
                youtube_mod.pruefe(neu["youtube"])
            _pruefe_inhalte(neu.get("inhalte") or {})
            _pruefe_startseite(neu.get("startseite") or {})
            fb_mod.pruefe(neu.get("fernbedienung") or {})                                          # 8.0.312
            tablett_mod.pruefe(neu.get("tablett") or {})                                            # 9.0.4
            neu.pop("bonus_wahl", None)                                                             # bis 9.0.5
            if "belohnungen" in aenderungen:                                                        # 9.0.6
                neu["belohnungen"] = belohnungen_mod.pruefe(neu["belohnungen"])
            if "zeittausch" in aenderungen:                                                         # 9.3
                neu["zeittausch"] = zeittausch_mod.pruefe(neu["zeittausch"])
            klaenge_mod.pruefe_einstellungen(neu.get("klaenge") or {}, hoerbuch.pruefe_freigabe)    # 6.9.40: Ordner je Art, Ereignisse
            archiv_mod.pruefe(neu.get("archiv") or {}, hoerbuch.pruefe_freigabe)                    # 6.9.41: Archiv-Ordner
            archiv_mod.pruefe_serien_ordner(neu.get("serien_ordner") or {}, hoerbuch.pruefe_freigabe)      # 9.0.9
            musikshop_mod.pruefe(neu.get("musikshop") or {})                                        # 9.1
            videothek_regeln_mod.pruefe(neu.get("videothek") or {})                                 # v9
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
            for feld, pruefung in (("design", design_mod.pruefe), ("wetter", wetter_mod.pruefe), ("schule", schule_mod.pruefe),
                                   ("kinderwelten", kinderwelten_mod.pruefe), ("radar", radar_mod.pruefe), ("news", news_mod.pruefe),
                                   ("drucken", drucken_mod.pruefe), ("meintag", meintag_mod.pruefe), ("meintag_blick", meintag_blick_mod.pruefe), ("franzi", franzi_mod.pruefe)):
                if feld in aenderungen:
                    neu[feld] = pruefung(neu[feld])
            if "design" in aenderungen:                                    # 6.9.42: gewählte Bilder müssen da sein
                for name in neu["design"]["hintergruende"].values():
                    self.hintergrund_datei(name)
            if "telegram" in aenderungen:
                t = dict(neu["telegram"])
                if t.get("token") == telegram_mod.VERSTECKT:      # Eltern-Seite zeigt den Token nie - alten behalten
                    t["token"] = (self.einstellungen.get("telegram") or {}).get("token", "")
                if t.get("eltern_token") == telegram_mod.VERSTECKT:   # 8.0.305
                    t["eltern_token"] = (self.einstellungen.get("telegram") or {}).get("eltern_token", "")
                neu["telegram"] = telegram_mod.pruefe(t)
            _pruefe_sticker_eigen(neu.get("sticker_eigen") or [])
            whitelist.sammle(self.katalog, (neu.get("whitelist") or {}).get("zusatz", []))
            fa = neu.get("fotoalbum") or {}
            if fa.get("ordner") and hoerbuch.pruefe_freigabe(fa["ordner"]):
                raise ValueError("Foto-Ordner " + hoerbuch.pruefe_freigabe(fa["ordner"]))
            _pruefe_spielzimmer(neu.get("spielzimmer") or {})
            ton = neu.get("ton") or {}
            if "max" in ton and (not isinstance(ton["max"], int) or not 20 <= ton["max"] <= 100):
                raise ValueError("Höchstlautstärke: 20 bis 100 %.")
            if not isinstance(ton.get("kopfhoerer_auto", True), bool):
                raise ValueError("Kopfhörer automatisch: ja oder nein.")
            if ton.get("ziel") not in (None, "hdmi", "klinke"):
                raise ValueError("Ton: Fernseher oder Klinke.")
            if "zeit" in aenderungen:
                neu.pop("zeit_pruefen", None)        # die Eltern haben die Regeln angesehen
                neu["spielzimmer"] = copy.deepcopy(neu.get("spielzimmer") or {})
                self._sperr_namen_nachziehen(self.einstellungen.get("zeit"), neu)    # 8.1
            franzi_war_an = self.profile.franzi(self.profile.ablage.aktiv()) != "aus"
            self.einstellungen = neu
            self.konto.regeln = regeln
            self.einstellungen_schreiben()
            if "franzi" in aenderungen:
                self.profile.franzi_geschaltet(self.profile.ablage.aktiv_id, franzi_war_an)       # v9: bewusst aus?
        log.info("Einstellungen geändert: %s", ", ".join(sorted(aenderungen)))
        if "telegram" in aenderungen:
            self.telegram.neu_starten()
        if "chromium" in aenderungen:                                     # 8.0.74: Schalter wirkt beim nächsten Chromium-Start
            self.auftrag("neu_starten")
        if "bildschirm" in aenderungen:                                   # 8.0.200: Bildrand sofort, ohne Neustart
            self.auftrag("bildrand", prozent=self.bildschirm()["rand_prozent"])
        if "tablett" in aenderungen:                                      # 9.0.4: Drehen macht der Fenster-Verwalter
            self.auftrag("tablett", drehen=tablett_mod.wirksam(self.einstellungen.get("tablett"))["drehen"])
        if {"whitelist", "bass", "familie", "youtube", "kinderwelten"} & set(aenderungen):
            self.richtlinie_aktualisieren()
        if "sticker_eigen" in aenderungen:                                # 8.0.279: Bilder gelöschter Sticker weg
            self.familie.sticker_bilder_aufraeumen()
        if "inhalte" in aenderungen:                                      # 8.0.263: neue Schulwörter vorsprechen lassen
            self.englisch_ton_starten()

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
            self.einstellungen_schreiben()
        log.info("Ferien automatisch aufgefrischt (%d Zeiträume).", len(neu))

    def katalog_aendern(self, eintraege):
        self.profile.pruefe_aenderbar()
        geprueft = katalog_mod.pruefe_katalog(eintraege)   # wirft KatalogFehler
        with self.lock:
            self.katalog = geprueft
            daten.schreibe_json(self._pfad("apps.json"), geprueft)
            self.profile.hinweise.pop(self.profile.ablage.aktiv_id, None)
        log.info("App-Katalog geändert (%d Einträge).", len(geprueft))
        self.richtlinie_aktualisieren()

    def bonus(self, art, topf="alle", profil=None):
        """Eltern-Knopf und Telegram: 15/30 Minuten (8.1: für eine Zeit-Art) oder heute ohne Limit."""
        if topf not in zeitkonto.TOEPFE:
            raise ValueError("Unbekannte Zeit-Art.")
        with self.lock:
            pid = profil or self.postfaecher.aktiv_id()
            konto = self.konto if pid == self.postfaecher.aktiv_id() else self.profile.beiseite(pid, "konto")
            if konto is None:
                raise ValueError("Dieses Profil war seit dem Start noch nicht am Fernseher.")
            if art == "ohne_limit":
                konto.heute_ohne_limit(self.uhr())
            else:
                konto.bonus(self.uhr(), int(art), topf=topf)
            if konto is self.konto:
                self.speichere_konto()
            else:                                                     # v9: Die Bitte kam von einer Person, die gerade ruht
                daten.schreibe_json(os.path.join(self.profile.ablage.ordner_von(pid), "zeitkonto.json"), konto.zustand)
        self.postfaecher.zustellen("Mama oder Papa haben dir mehr Zeit geschenkt!" if topf == "alle" or art == "ohne_limit"
                                   else "Mama oder Papa haben dir mehr Zeit geschenkt: %s!" % zeitkonto.TOEPFE[topf][1], "zeit", wie="kurz", profil=pid)

    def sperren(self, text):
        with self.lock:
            self.gesperrt = {"text": (text or "Der Fernseher macht jetzt Pause.")[:120]}
            self.einstellungen["gesperrt"] = self.gesperrt
            self.einstellungen_schreiben()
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
    def eltern_nachricht(self, text, von=None, profil=None, betreff="", faden=""):
        """von = Chat-Nummer eines Eltern-Kontakts aus Telegram: dann steht dessen Symbol und Name am Fernseher und es
        klingt sein Klang. Ohne Absender wie bisher „Nachricht von Mama oder Papa“ mit dem Klang für Eltern-Nachrichten.
        v9: ``profil`` = Empfänger. Mit nur einem Profil braucht es keine Angabe. ``betreff`` und langer Text stehen ganz im
        Postfach, auf der Karte steht der Anfang; ``faden``: gehört zu dieser Unterhaltung."""
        klang = self.familie.einstellungen().get("klang_nachricht")
        mehr = dict(bleibt=True, wecken=True, klang=klang, profil=self.postfaecher.empfaenger(profil))
        if von == "franzi" and self.postfaecher.franzi(mehr["profil"]) == "aus":             # v9: ohne Franzi kommt sie von Mama oder Papa
            von = None
        text = str(text or "").strip()
        karte = " ".join(("%s: %s" % (betreff, text) if betreff else text).split())
        if text and von != "franzi" and (betreff or faden or len(karte) > eingang_mod.TEXT_MAX):
            mehr.update(betreff=betreff or None, faden=faden or None, lang=text if betreff or karte != text or len(karte) > eingang_mod.TEXT_MAX else None)
            text = karte if len(karte) <= eingang_mod.TEXT_MAX else karte[:eingang_mod.TEXT_MAX - 1].rstrip() + "…"
        if von == "franzi":                                  # 8.0.4: Nachricht „von Franzi“ (spielerisch, z. B. Erinnerungen)
            return self.familie.nachricht(text, quelle="Franzi", symbol="📺", **mehr)
        if von not in (None, ""):
            kontakt = next((c for c in self.telegram.einstellungen()["chats"] if c["id"] == von and c["eltern"]), None)
            if not kontakt:
                raise ValueError("Unbekannter Absender.")
            return self.familie.nachricht(text, quelle=kontakt["name"], symbol=kontakt["symbol"], art="eltern",
                                          **dict(mehr, klang=kontakt.get("klang") or klang))
        return self.familie.nachricht(text, **mehr)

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
            self.einstellungen_schreiben()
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
            self.einstellungen_schreiben()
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
    # 8.0.237: über den YouTube-Rahmen unter localhost - direkt geöffnet fehlt dem Player die Herkunft (Fehler 150/153)
    return "http://localhost:8765/yt-rahmen.html?v=%s" % treffer.group(1)


def _gleicher_ursprung(url, start):
    from urllib.parse import urlsplit
    a, b = urlsplit(url), urlsplit(start)
    return (a.scheme, a.hostname, a.port) == (b.scheme, b.hostname, b.port)


# 8.0.142 (V4): einfache Einstellungs-Gruppen als Tabelle - je Gruppe die erlaubten Schlüssel mit ihrer Prüfung und eine
# Meldung. Fehlende Schlüssel sind erlaubt (dann gilt die Vorgabe). Alles mit eigener Logik bleibt in einstellungen_aendern.
def _ja_nein(wert):
    return isinstance(wert, bool)


def _eins_von(werte):
    return lambda wert: not isinstance(wert, bool) and wert in werte()


def _ganz(von, bis):
    return lambda wert: isinstance(wert, int) and not isinstance(wert, bool) and von <= wert <= bis


EINFACHE_EINSTELLUNGEN = {
    "fragen": ({"aktiv": _ja_nein, "zeit": _ja_nein}, "Mama/Papa fragen: nur an oder aus."),
    "browser": ({"aktiv": _ja_nein}, "Internet am Fernseher: nur an oder aus."),                         # 8.0.47
    "hilfe": ({"aktiv": _ja_nein}, "Hilfe-Knopf: nur an oder aus."),
    "update": ({"aktiv": _ja_nein}, "Update-Suche: an oder aus."),                                      # 8.0.29
    "erst_dann": ({"aktiv": _ja_nein, "liste": _ja_nein, "lernen_min": _eins_von(lambda: Hub.ERST_DANN_LERNEN)},  # 6.9.66
                  "Erst-dann: an/aus, Lernminuten aus der Liste, Mein-Tag-Liste ja/nein."),
    "einrichtung": ({"fertig": _ja_nein}, "Einrichtung: fertig ja oder nein."),                         # 8.0.79
    "sprache": ({"aktiv": _ja_nein, "franzi_stimme": _ja_nein, "klang": _eins_von(lambda: tuple(stimme_mod.KLAENGE))},   # 8.0.286/292/303
                "Sprachsteuerung und Franzis Stimme: an oder aus, Klang aus der Liste."),
    "kalender": ({"kind_eintragen": _ja_nein, "melden": _ja_nein, "geschenk": _ja_nein},
                 "Kalender: Kind darf eintragen / Eltern bekommen Bescheid / Geschenk-Erinnerung (ja/nein)."),   # 8.0.289
    "chromium": ({"barrierefreiheit_aus": _ja_nein, "aufloesung": _eins_von(lambda: ("720p", "1080p"))},  # 8.0.74
                 "Chromium: Barrierefreiheit an/aus, Auflösung 720p oder 1080p."),
    "eltern_ansicht": ({"erweitert": _ja_nein, "sitzung_min": _eins_von(lambda: Hub.SITZUNG_WAHL)},     # 8.0.33; 8.0.190
                       "Elternbereich: erweiterte Einstellungen an/aus; Abmelden nach 15, 30, 60, 120 oder 240 Minuten."),
    "bildschirm": ({"schoner_min": _eins_von(lambda: Hub.SCHONER_WAHL), "standby_min": _eins_von(lambda: Hub.STANDBY_WAHL),
                    "schoner_art": _eins_von(lambda: Hub.SCHONER_ARTEN), "rand_prozent": _eins_von(lambda: Hub.RAND_WAHL)},                                    # 8.0.200
                   "Bildschirmschoner/Standby: bitte eine der angebotenen Zeiten wählen; Bildrand 0–8 %."),  # 6.9.47
    "speicher": ({"limit_mb": _ganz(10, 5000)}, "Speicherplatz: 10 bis 5000 MB."),
    "fotoalbum": ({"erlaubt": _ja_nein, "bildschirmschoner": _ja_nein, "auswahl": lambda w: isinstance(w, list),
                   "ordner": lambda w: w is None or isinstance(w, str)}, "Fotoalbum: unbekannte oder ungültige Felder."),
    "handyspiele": ({"aktiv": _ja_nein, "port": _ganz(1025, 65535), "bewegung": _ja_nein}, "Handy-Spiele: aktiv, bewegung (ja/nein) und port (1025-65535)."),
    "eltern_lan": ({"aktiv": _ja_nein, "port": _ganz(1025, 65535), "tls": _ja_nein},                     # 8.0.141: tls
                   "eltern_lan: aktiv und tls (true/false), port (1025-65535)."),
}


def _pruefe_einfach(einstellungen):
    for feld, (erlaubt, meldung) in EINFACHE_EINSTELLUNGEN.items():
        wert = einstellungen.get(feld) or {}
        if not isinstance(wert, dict) or set(wert) - set(erlaubt) or not all(erlaubt[k](v) for k, v in wert.items()):
            raise ValueError(meldung)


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
        if not isinstance(q, dict) or set(q) - {"frage", "richtig", "falsch", "fach"}:
            raise ValueError("Quizfrage %d: unbekannte Felder." % nr)
        if q.get("fach", "wissen") not in ("mathe", "deutsch", "sachkunde", "englisch", "wissen", "aus"):      # 9.3.2: aus = nur im Quiz mit Handys
            raise ValueError("Quizfrage %d: Dieses Fach gibt es nicht." % nr)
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


SPIELZIMMER_FELDER = {"aktiv", "zeit", "limit_min", "sperr_erlaubt", "bewegung", "erst_lernen", "bereich",
                      "lernen"}   # 8.0.64: erst_lernen; 8.0.184: bereich; 8.0.199: lernen auch für eingebaute Apps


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
    if not isinstance(st, dict) or set(st) - {"lieblinge", "thema", "ansicht", "eigen"}:
        raise ValueError("Startseite: unbekannte Felder.")
    lieblinge = st.get("lieblinge", [])
    if not isinstance(lieblinge, list) or len(lieblinge) > 12 or not all(
            isinstance(x, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", x) for x in lieblinge):
        raise ValueError("Startseite: höchstens 12 Lieblinge.")
    if design_mod.neu(st.get("thema", "huegel")) not in THEMEN:
        raise ValueError("Startseite: unbekanntes Design.")
    if st.get("ansicht", "konsole") not in design_mod.ANSICHT_IDS:
        raise ValueError("Startseite: unbekannte Ansicht.")
    design_mod.pruefe_eigen(st.get("eigen", {}))                                            # 8.0.317

