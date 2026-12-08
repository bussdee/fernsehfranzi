"""HTTP-Schicht von FernsehFranzi 3.0.

Zwei Server, gleiche Logik (``kern.Hub``):

* **Kiosk** auf ``127.0.0.1:8765`` (Grundsatz 10, docs/ENTWICKLUNG.md): Startseite, Kiosk-API, Elternbereich am TV.
  Aktionen nur per POST mit Token (steht in der ausgelieferten Startseite) und ohne fremde Herkunft.
* **Eltern-Seite im Heimnetz** (nur wenn im Elternbereich eingeschaltet, Port einstellbar):
  liefert ausschließlich die Eltern-Seite und ``/api/eltern/*``. Ohne PIN-Sitzung geht nichts,
  die Kiosk-API ist dort nicht erreichbar.
"""
import base64
import binascii
import json
import logging
import mimetypes
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bilder as bilder_mod, hoerbuch as hoerbuch_mod, katalog as katalog_mod, kinderwelten as kinderwelten_mod, klaenge as klaenge_mod, metadaten as metadaten_mod, sicherung as sicherung_mod, telegram as telegram_mod, wetter as wetter_mod
from . import huepfen_level as huepfen_mod   # 8.0.104
from . import huepfen_sets as hsets_mod   # 8.0.125
from . import huepfen_figuren as hfig_mod   # 8.0.127
from . import lieder as lieder_mod   # 8.0.129

log = logging.getLogger("fernsehfranzi.web")

JSON_MAX = 64 * 1024
BILD_MAX = 5 * 1024 * 1024
ZEICHNUNG = re.compile(r"[A-Za-z0-9._-]+\.png\Z")
KIOSK_URSPRUNG = "http://127.0.0.1:8765"
# 8.0.72: regelmäßige Abfragen nicht ins Log (SD-Karte); Fehler werden weiter geloggt
STILLE_ROUTEN = frozenset(("/api/status", "/api/apps", "/api/kiosk/auftraege", "/api/kiosk/ort", "/api/eingabe",
                           "/api/kiosk/domains", "/api/franzi/sichtbar", "/api/franzi", "/api/startseite", "/api/retro",
                           "/api/wetter", "/api/meintag"))
STILLE_PRAEFIXE = ("/bilder/", "/icons/", "/js/", "/css/", "/fonts/", "/hintergrund/")


# 8.0.76: Seiten im Heimnetz (Eltern-Seite, Handy-Spiele) antworten nur unter den eigenen Namen und IPs des Geräts.
# Schutz gegen DNS-Rebinding: Eine fremde Webseite, deren Name auf das Gerät zeigt, bringt sonst passende Origin- und
# Host-Köpfe mit und könnte z. B. PINs probieren.
_HOSTS = {"zeit": -1e9, "namen": frozenset()}
_HOSTS_LOCK = threading.Lock()
_HOST_WARNUNG = {}


def eigene_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))      # Testnetz-Adresse: es wird nichts gesendet, nur die Route gewählt
            return s.getsockname()[0]
    except OSError:
        return ""


def eigene_hostnamen():
    """Erlaubte Host-Namen (klein, ohne Port), 60 s zwischengespeichert - die IP kann sich im WLAN ändern."""
    with _HOSTS_LOCK:
        if time.monotonic() - _HOSTS["zeit"] < 60:
            return _HOSTS["namen"]
        name = socket.gethostname().lower()
        namen = {"localhost", "127.0.0.1", "[::1]", name, name + ".local", eigene_ip()}
        _HOSTS.update(zeit=time.monotonic(), namen=frozenset(n for n in namen if n))
        return _HOSTS["namen"]


def host_ohne_port(host):
    host = (host or "").strip().lower()
    if host.startswith("["):
        return host.split("]")[0] + "]"
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


class Antwort(Exception):
    def __init__(self, code, daten):
        super().__init__(code)
        self.code, self.daten = code, daten


class Basis(BaseHTTPRequestHandler):
    hub = None              # kern.Hub
    web_ordner = None       # Ordner mit index.html, eltern.html, css/, js/
    zeichnungen = None
    lan = False             # True = Eltern-Seite im Heimnetz
    server_version = "FernsehFranzi"
    sys_version = ""

    # ------------------------------------------------------------ Antworten
    def sende(self, code, inhalt, typ, kopf=None):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if "Referrer-Policy" not in (kopf or {}):
            self.send_header("Referrer-Policy", "no-referrer")
        for name, wert in (kopf or {}).items():
            self.send_header(name, wert)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(inhalt)

    def json(self, daten, code=200):
        self.sende(code, json.dumps(daten, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        pfad = urlsplit(self.path).path
        code = str(args[1]) if len(args) > 1 else ""
        if pfad == "/favicon.ico" or (code in ("200", "204", "206", "304") and
                                      (pfad in STILLE_ROUTEN or pfad.startswith(STILLE_PRAEFIXE))):
            return
        log.info("%s %s", self.client_address[0], fmt % args)

    # ------------------------------------------------------------ Eingang
    def lies_json(self, grenze=JSON_MAX):
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if laenge > grenze:
            raise Antwort(413, {"ok": False, "fehler": "Zu groß."})
        if laenge == 0:
            return {}
        try:
            daten = json.loads(self.rfile.read(laenge).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise Antwort(400, {"ok": False, "fehler": "Kein gültiges JSON."})
        if not isinstance(daten, dict):
            raise Antwort(400, {"ok": False, "fehler": "JSON-Objekt erwartet."})
        return daten

    def host_erlaubt(self):
        host = host_ohne_port(self.headers.get("Host", ""))
        if host in eigene_hostnamen():
            return True
        jetzt = time.monotonic()
        if jetzt - _HOST_WARNUNG.get(host, -1e9) > 3600:
            _HOST_WARNUNG[host] = jetzt
            log.warning("Fremder Host-Name abgewiesen: %r von %s", host[:80], self.client_address[0])
        return False

    def eigener_ursprung(self):
        if self.lan:                          # 8.0.76: nur eigene Namen/IPs (vorher: was der Host-Kopf sagte)
            port = self.server.server_address[1]
            return {"http://%s:%d" % (n, port) for n in eigene_hostnamen()}
        # 8.0.51: der eigene Ursprung (am Gerät immer 127.0.0.1:8765) - so laufen Tests parallel auf eigenen Ports
        return {"http://127.0.0.1:%d" % self.server.server_address[1]}

    def pruefe_post(self):
        """Fremde Herkunft (z. B. eine Webseite in Plex) wird immer abgewiesen."""
        origin = self.headers.get("Origin")
        if origin is not None and origin not in self.eigener_ursprung():
            log.warning("Fremde Herkunft abgewiesen: %s %s", origin, self.path)
            raise Antwort(403, {"ok": False, "fehler": "Nicht erlaubt."})
        if not self.lan and self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False, "fehler": "Token fehlt."})

    def eltern_pflicht(self):
        if not self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")):
            raise Antwort(401, {"ok": False, "fehler": "Bitte zuerst die PIN eingeben."})

    # ------------------------------------------------------------ Dateien
    def datei(self, relativ, ersetze_token=False):
        wurzel = os.path.realpath(self.web_ordner)
        pfad = os.path.realpath(os.path.join(wurzel, relativ))
        if not pfad.startswith(wurzel + os.sep) or not os.path.isfile(pfad):
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        with open(pfad, "rb") as f:
            inhalt = f.read()
        if ersetze_token:
            inhalt = inhalt.replace(b"__FF_TOKEN__", self.hub.token.encode())
        typ = mimetypes.guess_type(pfad)[0] or "application/octet-stream"
        if typ.startswith("text/") or typ in ("application/javascript", "text/javascript"):
            typ += "; charset=utf-8"
        kopf = {"Content-Security-Policy":
                "default-src 'self'; img-src 'self' data: blob: https://i.ytimg.com https://i9.ytimg.com https://image.tmdb.org; "   # blob: 4.2 (Bildschirmfoto, Zeichnungen)
                "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; media-src 'self' blob:; "
                # 3.5 YouTube-Bereich: nur der eingebettete Player (nocookie) und sein Steuer-Skript
                "script-src 'self' https://www.youtube.com https://s.ytimg.com; "
                "frame-src https://www.youtube-nocookie.com"} if pfad.endswith(".html") else {}
        if pfad.endswith(os.sep + "index.html"):
            # 8.0.92: Der eingebettete YouTube-Player braucht seit 2025 die Herkunft der Seite (sonst Fehler 153 „Video
            # player configuration error“ bei den meisten Videos). Mitgeschickt wird nur „http://127.0.0.1:8765“ - nie ein Pfad.
            kopf["Referrer-Policy"] = "strict-origin-when-cross-origin"
        self.sende(200, inhalt, typ, kopf)

    # ------------------------------------------------------------ Verteiler
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self._verteile("GET")

    def do_POST(self):
        self._verteile("POST")

    def _verteile(self, methode):
        teile = urlsplit(self.path)
        pfad, abfrage = teile.path, parse_qs(teile.query)
        try:
            if self.lan and not self.host_erlaubt():
                raise Antwort(421, {"ok": False, "fehler": "Bitte die Adresse des Fernsehers benutzen."})
            if methode == "POST":
                self.pruefe_post()
            ziel = self.routen().get((methode, pfad))
            if ziel is None:
                if methode == "GET" and not pfad.startswith("/api/"):
                    return self.statisch(pfad)
                raise Antwort(404, {"ok": False, "fehler": "Unbekannter Pfad."})
            ziel(abfrage)
        except (BrokenPipeError, ConnectionResetError):
            return              # Gegenstelle schon weg (z. B. Chromium beim Herunterfahren) - kein Fehler
        except Antwort as antwort:
            self.json(antwort.daten, antwort.code)
        except katalog_mod.KatalogFehler as fehler:
            self.json({"ok": False, "fehler": "Katalog ungültig", "details": fehler.fehler}, 400)
        except ValueError as fehler:
            self.json({"ok": False, "fehler": str(fehler)}, 400)
        except Exception:   # noqa: BLE001 - nie mit offenem Socket abstürzen, immer loggen
            log.exception("Fehler bei %s %s", methode, self.path)
            self.json({"ok": False, "fehler": "Interner Fehler."}, 500)

    # ------------------------------------------------------------ Eltern (beide Server)
    def eltern_routen(self):
        h = self.hub
        return {
            ("POST", "/api/eltern/anmelden"): lambda q: self._anmelden(),
            ("POST", "/api/eltern/abmelden"): lambda q: (h.abmelden(self.headers.get("X-FF-Eltern")),
                                                       self.json({"ok": True})),
            ("POST", "/api/eltern/pin"): lambda q: self._pin(),
            ("GET", "/api/eltern/daten"): lambda q: (self.eltern_pflicht(), self.json(h.eltern_daten())),
            ("POST", "/api/eltern/einstellungen"): lambda q: self._eltern(
                lambda d: h.einstellungen_aendern(d.get("einstellungen"))),
            ("POST", "/api/eltern/apps"): lambda q: self._eltern(lambda d: h.katalog_aendern(d.get("apps"))),
            ("POST", "/api/eltern/gutscheine"): lambda q: self._gutscheine_neu(),
            ("POST", "/api/eltern/sticker-vergeben"): lambda q: self._eltern(
                lambda d: h.familie.sticker(str(d.get("id", ""))) or None),
            ("POST", "/api/eltern/youtube-eintrag"): lambda q: self._youtube_eintrag(),
            ("GET", "/api/eltern/statistik"): lambda q: (self.eltern_pflicht(), self.json(h.statistik())),
            ("GET", "/api/eltern/bildschirm"): lambda q: self._bildschirm(),
            ("GET", "/api/eltern/sicherung"): lambda q: self._sicherung(),
            ("GET", "/api/eltern/scraper"): lambda q: (self.eltern_pflicht(), self.json(h.scraper_status())),
            ("POST", "/api/eltern/scraper"): lambda q: self._eltern(lambda d: h.scraper_starten()),
            ("GET", "/api/eltern/bluetooth"): lambda q: self._bluetooth_liste(),
            ("POST", "/api/eltern/bluetooth"): lambda q: self._eltern_ergebnis(
                lambda d: h.bluetooth_aktion(str(d.get("aktion", "")), str(d.get("mac", "")))),
            ("POST", "/api/eltern/sicherung-einspielen"): lambda q: self._sicherung_einspielen(),
            ("GET", "/api/eltern/wecker-toene"): lambda q: (self.eltern_pflicht(), self.json({"toene": h.wecker_toene()})),
            ("GET", "/api/eltern/programme"): lambda q: (self.eltern_pflicht(), self.json({"programme": h.system.programme()})),   # 8.0.11
            ("POST", "/api/eltern/gutschein-loeschen"): lambda q: self._eltern(
                lambda d: h.gutscheine.loeschen(str(d.get("code", "")))),
            # 5.0: Wetter-Ort suchen, Klassenkiste jetzt abrufen
            ("GET", "/api/eltern/wetter/orte"): lambda q: (self.eltern_pflicht(),
                                                            self.json({"orte": wetter_mod.orte_suchen(q.get("q", [""])[0])})),
            ("POST", "/api/eltern/schule/abrufen"): lambda q: self._eltern_ergebnis(lambda d: h.schule.jetzt_holen()),
            ("POST", "/api/eltern/ferien-eintragen"): lambda q: self._eltern_ergebnis(lambda d: h.ferien_eintragen(
                str(d.get("land", "")), d.get("feiertage") is not False, d.get("auto") is True)),
            ("POST", "/api/eltern/bonus"): lambda q: self._eltern(lambda d: h.bonus(_bonus_art(d))),
            ("POST", "/api/eltern/sperre"): lambda q: self._eltern(
                lambda d: h.entsperren() if d.get("frei") else h.sperren(d.get("text", ""))),
            # 5.2: Klang-Archiv - Datei zum Probehören (ohne Anmeldung: sie ist für alle gleich) und Probe am Fernseher
            ("GET", "/api/klang"): lambda q: self._klang(q.get("id", [""])[0]),
            # 6.9.42: eigene Hintergründe (Bild ohne Anmeldung - der Fernseher zeigt es; hochladen nur mit PIN)
            ("GET", "/api/hintergrund"): lambda q: self._hintergrund(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/hintergrund"): lambda q: self._hintergrund_hochladen(),
            ("POST", "/api/eltern/hintergrund-loeschen"): lambda q: self._eltern(lambda d: h.hintergrund_loeschen(d.get("datei"))),
            ("GET", "/api/eltern/hintergrund-ordner"): lambda q: (self.eltern_pflicht(), self.json({"bilder": h.hintergrund_ordner_liste()})),
            ("POST", "/api/eltern/hintergrund-aus-ordner"): lambda q: self._eltern_ergebnis(
                lambda d: {"datei": h.hintergrund_aus_ordner(str(d.get("pfad", "")))}),
            # 8.0.70: Sterne-Liste (verdient/ausgegeben) und Zurücknehmen erschummelter Sterne
            ("GET", "/api/eltern/sterne"): lambda q: (self.eltern_pflicht(), self.json(h.sterne_liste())),
            ("GET", "/api/eltern/franzi-laerm"): lambda q: (self.eltern_pflicht(), self.json({"naechte": h.franzi_laerm_liste()})),   # 8.0.123
            ("POST", "/api/eltern/sterne-zuruecknehmen"): lambda q: self._eltern_ergebnis(lambda d: h.sterne_zuruecknehmen(d.get("nr"))),
            # 8.0.66: eigene Ausmalbilder (Liste und Bild ohne Anmeldung - der Fernseher zeigt sie; hochladen nur mit PIN)
            ("GET", "/api/ausmalbilder"): lambda q: self.json({"bilder": self._ausmalbilder()}),
            ("GET", "/api/ausmalbild"): lambda q: self._ausmalbild(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/ausmalbild"): lambda q: self._ausmalbild_hochladen(),
            ("POST", "/api/eltern/ausmalbild-loeschen"): lambda q: self._eltern(lambda d: h.ausmalbild_loeschen(d.get("datei"))),
            ("GET", "/api/huepfen/level"): lambda q: self.json({"level": h.huepfen_level_tv()}),                  # 8.0.104
            ("POST", "/api/eltern/huepfen-kind-bauen"): lambda q: self._eltern_ergebnis(lambda d: h.huepfen_kind_bauen(bool(d.get("darf")))),   # 8.0.138
            # 8.0.125: Kachel-Sets - Liste und Bilder ohne Anmeldung (das Spiel zeigt sie), Ändern nur mit PIN
            ("GET", "/api/huepfen/sets"): lambda q: self.json(dict(h.huepfen_sets_tv(), texturen=self._huepfen_texturen_eigen(),
                                                                  eigene_pix=self._huepfen_texturen_eigen(alle=True))),
            ("GET", "/api/huepfen/set-bild"): lambda q: self._huepfen_set_bild(q.get("set", [""])[0], q.get("datei", [""])[0]),
            ("GET", "/api/eltern/huepfen-sets"): lambda q: (self.eltern_pflicht(), self.json({
                "sets": h.huepfen_sets(), "level_info": h.huepfen_level_info(),
                "rollen": [[r, t, g] for r, (t, g) in hsets_mod.ROLLEN.items()]})),
            ("POST", "/api/eltern/huepfen-set"): lambda q: self._huepfen_set_hochladen(q.get("name", [""])[0]),
            ("POST", "/api/eltern/huepfen-set-aendern"): lambda q: self._eltern_ergebnis(
                lambda d: {"set": h.huepfen_set_aendern(d.get("id"), d.get("rollen"), d.get("himmel"), d.get("name"))}),
            ("POST", "/api/eltern/huepfen-set-leer"): lambda q: self._eltern_ergebnis(lambda d: {"set": h.huepfen_set_leer(d.get("name"))}),   # 8.0.139
            ("POST", "/api/eltern/huepfen-set-rollenbild"): lambda q: self._huepfen_set_rollenbild(),
            ("POST", "/api/eltern/huepfen-set-loeschen"): lambda q: self._eltern(lambda d: h.huepfen_set_loeschen(d.get("id"))),
            ("POST", "/api/eltern/huepfen-level-set"): lambda q: self._eltern_ergebnis(
                lambda d: {"level_info": h.huepfen_level_set(d.get("level"), d.get("set"))}),
            # 8.0.118: Kachel-Baukasten (Bilder ohne Anmeldung - sie stehen im Spiel; Ändern nur mit PIN)
            # 8.0.129: Lied-Bastler - Eltern sehen Lieder und Aufnahmen (Aufnahmen nur mit Anmeldung)
            ("GET", "/api/eltern/lieder"): lambda q: (self.eltern_pflicht(), self.json(h.lieder_stand())),
            ("GET", "/api/eltern/lied-aufnahme"): lambda q: (self.eltern_pflicht(), self._wav_senden(h.lied_aufnahme_pfad(q.get("id", [""])[0]))),
            ("POST", "/api/eltern/lied-loeschen"): lambda q: self._eltern(lambda d: h.lied_loeschen(d.get("id"))),
            ("POST", "/api/eltern/lied-aufnahme-loeschen"): lambda q: self._eltern(lambda d: h.lied_aufnahme_loeschen(d.get("id"))),
            ("POST", "/api/eltern/lied-aufnahme-name"): lambda q: self._eltern_ergebnis(lambda d: {"aufnahme": h.lied_aufnahme_umbenennen(d.get("id"), d.get("name"))}),
            # 8.0.127: Spielfiguren
            ("GET", "/api/huepfen/figuren"): lambda q: self.json(h.huepfen_figuren_tv()),
            ("GET", "/api/huepfen/figur-bild"): lambda q: self._bild_senden(h.huepfen_figur_bild(q.get("figur", [""])[0], q.get("datei", [""])[0])),
            ("GET", "/api/eltern/huepfen-figuren"): lambda q: (self.eltern_pflicht(), self.json(dict(h.huepfen_figur_wahl(),
                figuren=h.huepfen_figuren(), posen=[[p, t] for p, t in hfig_mod.POSEN.items()]))),
            ("POST", "/api/eltern/huepfen-figur"): lambda q: self._roh_hochladen(h.huepfen_figur_wurzel(), hfig_mod.ZIP_MAX,
                lambda pfad: {"figur": h.huepfen_figur_anlegen(q.get("name", [""])[0], pfad)}),
            ("POST", "/api/eltern/huepfen-figur-aendern"): lambda q: self._eltern_ergebnis(
                lambda d: {"figur": h.huepfen_figur_aendern(d.get("id"), d.get("posen"), d.get("name"), d.get("groesse"))}),
            ("POST", "/api/eltern/huepfen-figur-loeschen"): lambda q: self._eltern(lambda d: h.huepfen_figur_loeschen(d.get("id"))),
            ("POST", "/api/eltern/huepfen-figur-wahl"): lambda q: self._eltern_ergebnis(lambda d: h.huepfen_figur_waehlen(d.get("aktiv"), d.get("kind_waehlt"))),
            ("GET", "/api/huepfen/kachel"): lambda q: self._huepfen_kachel_bild(q.get("id", [""])[0]),
            ("GET", "/api/eltern/huepfen-kacheln"): lambda q: (self.eltern_pflicht(), self.json({
                "kacheln": h.huepfen_kacheln(), "arten": [[a, z, t] for a, (z, t) in huepfen_mod.ARTEN.items()],
                "farben": [["#%02x%02x%02x" % f, z, n, w] for f, z, n, w in huepfen_mod.FARBEN]})),
            ("POST", "/api/eltern/huepfen-kachel"): lambda q: self._huepfen_kachel(),
            ("POST", "/api/eltern/huepfen-kachel-loeschen"): lambda q: self._eltern(lambda d: h.huepfen_kachel_loeschen(str(d.get("id", "")))),
            ("GET", "/api/eltern/huepfen-level"): lambda q: (self.eltern_pflicht(), self.json({"level": h.huepfen_level_liste(), "kind_darf": h.huepfen_kind_darf()})),
            ("POST", "/api/eltern/huepfen-level"): lambda q: self._huepfen_hochladen(),
            ("GET", "/api/eltern/huepfen-level-bild"): lambda q: self._huepfen_bild(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/huepfen-level-loeschen"): lambda q: self._eltern(lambda d: h.huepfen_level_loeschen(d.get("datei"))),
            # 8.0.126: Level-Editor
            ("GET", "/api/eltern/huepfen-level-editor"): lambda q: (self.eltern_pflicht(), self.json(h.huepfen_level_editor_laden(q.get("datei", [""])[0]))),
            ("POST", "/api/eltern/huepfen-level-editor"): lambda q: self._huepfen_editor_speichern(),
            ("POST", "/api/eltern/huepfen-level-kopieren"): lambda q: self._eltern_ergebnis(lambda d: h.huepfen_level_kopieren(d.get("datei"))),
            ("POST", "/api/eltern/huepfen-level-verschieben"): lambda q: self._eltern_ergebnis(
                lambda d: h.huepfen_level_verschieben(d.get("datei"), d.get("richtung"))),
            ("POST", "/api/eltern/huepfen-level-aktiv"): lambda q: self._eltern(lambda d: h.huepfen_level_aktiv(d.get("datei"), bool(d.get("an")))),
            # 6.9.52: Bild-Plätze
            ("POST", "/api/eltern/bildplatz"): lambda q: self._bildplatz_hochladen(),
            ("GET", "/api/eltern/huepfen-vorlagen.zip"): lambda q: (self.eltern_pflicht(), self._huepfen_vorlagen_zip()),   # 8.0.136
            ("POST", "/api/eltern/bildplatz-zuruecksetzen"): lambda q: self._eltern(lambda d: h.bildplatz_zuruecksetzen(str(d.get("platz", "")))),
            ("GET", "/api/eltern/archiv"): lambda q: (self.eltern_pflicht(), self.json(h.archiv_inhalt(q.get("art", [""])[0]))),
            ("GET", "/api/eltern/klaenge-eigen"): lambda q: (self.eltern_pflicht(),
                                                              self.json({"klaenge": h.klaenge_eigen(q.get("art", [""])[0] or None)})),
            ("POST", "/api/eltern/update-pruefen"): lambda q: self._eltern_ergebnis(lambda d: h.update_pruefen(warten=True)),   # 8.0.29
            ("POST", "/api/eltern/nachrichten-mehr"): lambda q: self._eltern_ergebnis(lambda d: dict(zip(("gesendet", "grenze"),    # 8.0.26
                h.telegram.mehr_nachrichten(int(d.get("anzahl") or 20))))),
            ("POST", "/api/eltern/metadaten"): lambda q: self._eltern_ergebnis(lambda d: h.metadaten_holen(str(d.get("art") or ""), d.get("neu") is True)),   # 8.0.25
            ("GET", "/api/eltern/metadaten"): lambda q: (self.eltern_pflicht(), self.json(h.metadaten_stand())),
            ("GET", "/api/eltern/franzi-jetzt"): lambda q: (self.eltern_pflicht(), self.json(h.franzi_jetzt())),        # 8.0.59
            ("GET", "/api/eltern/metadaten-filme"): lambda q: (self.eltern_pflicht(), self.json({"filme": h.metadaten_filme_liste()})),   # 8.0.45
            ("POST", "/api/eltern/metadaten-suche"): lambda q: self._eltern_ergebnis(lambda d: {"treffer": h.metadaten_suche(d.get("text"))}),
            ("POST", "/api/eltern/metadaten-waehlen"): lambda q: self._eltern_ergebnis(lambda d: h.metadaten_waehlen(str(d.get("pfad") or ""), d.get("id"), str(d.get("art") or ""))),
            ("POST", "/api/eltern/franzi-geschenk"): lambda q: self._eltern_ergebnis(lambda d: h.franzi_schenken(d.get("item"))),   # 6.9.11
            ("POST", "/api/eltern/frage"): lambda q: self._eltern_ergebnis(                      # 6.8.6
                lambda d: h.frage_beantworten(d.get("nr") if isinstance(d.get("nr"), int) else -1, d.get("ja") is True)),
            ("POST", "/api/eltern/meintag-aufgabe"): lambda q: self._eltern_ergebnis(          # 6.3: ja/nein
                lambda d: h.aufgabe_bestaetigen(d.get("nr") if isinstance(d.get("nr"), int) else -1, d.get("ja") is True)),
            ("POST", "/api/eltern/klang-test"): lambda q: self._eltern(lambda d: h.klang_testen(d.get("klang"))),
            ("POST", "/api/eltern/auszeit"): lambda q: self._eltern_ergebnis(lambda d: h.auszeit(d.get("minuten"))),   # 5.1
            ("POST", "/api/eltern/geraet"): lambda q: self._eltern(lambda d: h.system.geraet(
                _wahl(d.get("aktion"), ("neustart", "aus")))),
            ("POST", "/api/eltern/zeichnung-loeschen"): lambda q: self._eltern(self._zeichnung_loeschen),
            ("GET", "/api/eltern/zeichnungen"): lambda q: (self.eltern_pflicht(),
                                                         self.json({"zeichnungen": self._zeichnungen()})),
            ("POST", "/api/eltern/desktop"): lambda q: self._eltern(lambda d: self._desktop()),
            ("POST", "/api/eltern/nachricht"): lambda q: self._eltern(lambda d: h.eltern_nachricht(d.get("text"), d.get("von"))),
            ("POST", "/api/eltern/gute-nacht"): lambda q: self._eltern(lambda d: h.gute_nacht_starten()),
            ("POST", "/api/eltern/test"): lambda q: self._eltern(lambda d: h.test_starten(d.get("was"))),      # 8.0.42
            ("GET", "/api/eltern/qr"): lambda q: (self.eltern_pflicht(),                                       # 8.0.79
                                                 self.sende(200, h.eltern_qr().encode("utf-8"), "image/svg+xml")),
            ("GET", "/api/eltern/leistung"): lambda q: (self.eltern_pflicht(), self.json({"messungen": h.leistung_liste()})),   # 8.0.74
            ("POST", "/api/eltern/wecker-test"): lambda q: self._eltern(lambda d: h.wecker_testen(d.get("nr"))),        # 8.0.60
            ("POST", "/api/eltern/fernseher-an"): lambda q: self._eltern(lambda d: h.fernseher_an()),      # 8.0.40
            ("POST", "/api/eltern/fernseher-aus"): lambda q: self._eltern(lambda d: h.cec_befehl("standby")),
            ("POST", "/api/eltern/cec-test"): lambda q: self._eltern(lambda d: h.cec_test_starten()),
            ("GET", "/api/eltern/cec-test"): lambda q: (self.eltern_pflicht(), self.json(h.cec_test_stand())),
            ("POST", "/api/eltern/ton"): lambda q: self._eltern(
                lambda d: h.ton_setzen(_wahl(str(d.get("ziel")), ("hdmi", "klinke", "kopfhoerer")))[0]),
            ("POST", "/api/eltern/lautstaerke"): lambda q: self._eltern(
                lambda d: h.lautstaerke(_wahl(str(d.get("richtung")), ("lauter", "leiser")))),
            ("POST", "/api/eltern/domains-erlauben"): lambda q: self._eltern(
                lambda d: h.domains_erlauben_eltern([str(x) for x in (d.get("hosts") or [])][:50])),   # 8.0.61: offene Fragen mit beantworten
            ("POST", "/api/eltern/zeichnungen-gesehen"): lambda q: self._eltern(
                lambda d: h.familie.zeichnungen_gesehen(float(d.get("zeit", 0)))),
            ("GET", "/api/eltern/whitelist"): lambda q: self._whitelist(q),
        }

    def _anmelden(self):
        token, meldung = self.hub.eltern_anmelden(str(self.lies_json().get("pin", "")),         # 8.0.75: TV und Heimnetz getrennt
                                                  quelle="lan" if self.lan else "tv", von=self.client_address[0])
        if token is None:
            raise Antwort(403, {"ok": False, "fehler": meldung})
        self.json({"ok": True, "token": token})

    def _pin(self):
        daten = self.lies_json()
        erste = not self.lan and not self.hub.pin_gesetzt()
        ok, meldung = self.hub.pin_festlegen(str(daten.get("neu", "")), alt=daten.get("alt"),
                                             erster_start_am_tv=not self.lan)
        antwort = {"ok": ok, "meldung": meldung}
        if ok and erste:                         # 8.0.79: nach der ersten PIN gleich angemeldet (Einrichtung am TV)
            antwort["token"] = self.hub.sitzung_neu()
        self.json(antwort, 200 if ok else 403)

    def _bildschirm(self):
        self.eltern_pflicht()
        bild, grund = self.hub.bildschirmfoto()
        if bild is None:
            raise Antwort(503, {"ok": False, "fehler": grund})
        self.sende(200, bild, "image/jpeg")

    def _sicherung(self):
        self.eltern_pflicht()
        name = "fernsehfranzi-sicherung-%s.zip" % self.hub.uhr().strftime("%Y-%m-%d")
        self.sende(200, self.hub.sicherung_erstellen(), "application/zip",
                   {"Content-Disposition": 'attachment; filename="%s"' % name})

    def _sicherung_einspielen(self):
        self.eltern_pflicht()
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if not 0 < laenge <= sicherung_mod.ZIP_MAX:
            raise Antwort(413, {"ok": False, "fehler": "Die Datei ist leer oder zu groß."})
        self.json({"ok": True, "meldung": self.hub.sicherung_einspielen(self.rfile.read(laenge))})

    def _foto(self):
        d = self.lies_json(grenze=4_500_000)
        self.json({"ok": self.hub.foto_empfangen(int(d.get("nr", 0)), d.get("bild", ""), str(d.get("fehler", "")))})

    def _telegram_senden(self):
        d = self.lies_json()
        chat = d.get("chat")
        an = self.hub.telegram.senden(str(d.get("text", "")), chat if isinstance(chat, int) else None)
        self.json({"ok": True, "meldung": "Gesendet an %s ✔" % ", ".join(an)})

    def _telegram_sprache(self, q):
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if not 0 < laenge <= telegram_mod.SPRACHE_MAX:
            raise Antwort(413, {"ok": False, "fehler": "Die Aufnahme ist leer oder zu lang."})
        an = self.hub.telegram.senden_sprache(int(q.get("chat", ["0"])[0]), self.rfile.read(laenge))
        self.json({"ok": True, "meldung": "Sprachnachricht an %s ✔" % an})

    def _kind_foto(self):
        bild = self.hub.kind_foto_bild()
        if bild is None:
            raise Antwort(404, {"ok": False, "fehler": "Noch kein Foto."})
        self.sende(200, bild, "image/jpeg")

    def _startseite(self):
        d = self.lies_json()                        # nur einmal lesen (der Körper ist danach leer)
        self.hub.startseite_setzen(d)
        self.json({"ok": True})

    def _youtube_eintrag(self):
        self.eltern_pflicht()
        d = self.lies_json()
        self.json({"ok": True, "eintrag": self.hub.youtube_eintrag(d.get("kategorie"), d.get("link"))})

    def _gutscheine_neu(self):
        self.eltern_pflicht()
        d = self.lies_json()
        neu = self.hub.gutscheine.erstellen(str(d.get("art", "")), d.get("minuten"), d.get("anzahl", 1), self.hub.uhr(),
                                            d.get("nachrichten", 0) or 0)                    # 8.0.49: VIP = Anzahl & Zeit
        self.json({"ok": True, "neu": neu})

    def _hintergrund(self, name):
        pfad = self.hub.hintergrund_datei(name)
        with open(pfad, "rb") as f:
            inhalt = f.read()
        self.sende(200, inhalt, bilder_mod.TYPEN[name.rsplit(".", 1)[1]], {"Cache-Control": "max-age=86400"})

    def _bildplatz_hochladen(self):
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=bilder_mod.BILDPLATZ_MAX_BYTES * 4 // 3 + 4096)
        try:
            inhalt = base64.b64decode(str(d.get("daten", "")).split(",", 1)[-1], validate=True)
        except ValueError:
            raise ValueError("Das Bild kam nicht vollständig an.") from None
        self.hub.bildplatz_speichern(str(d.get("platz", "")), inhalt)
        self.json({"ok": True})

    def medium(self, pfad):   # 8.0.71: in der Basis - auch die Eltern-Seite spielt Sprachnachrichten (vorher AttributeError)
        """4.4: Foto, Sprachnachricht, Musik oder Video von Telegram (nur Dateien aus <daten>/medien)."""
        voll = self.hub.telegram.medium_pfad(os.path.basename(pfad))
        if not voll:
            raise Antwort(404, {"ok": False, "fehler": "Diese Nachricht ist nicht mehr da (nach 7 Tagen gelöscht)."})
        # 8.0.93: ?format=m4a - Ogg-Opus für Safari/iPhone einmal in m4a umwandeln (liegt danach neben dem Original)
        if voll.endswith(".ogg") and "format=m4a" in (urlsplit(self.path).query or ""):
            m4a = voll[:-4] + ".m4a"
            if os.path.isfile(m4a) or self.hub.system.als_m4a(voll, m4a):
                voll = m4a
        typ = {"jpg": "image/jpeg", "ogg": "audio/ogg", "mp3": "audio/mpeg", "mp4": "video/mp4", "m4a": "audio/mp4"}[voll.rsplit(".", 1)[1]]
        with open(voll, "rb") as f:
            self.sende(200, f.read(), typ)

    def _huepfen_vorlagen_zip(self):
        """8.0.136: alle mitgelieferten Vorgaben der Texturen als ZIP (Dateiname = Platz) - zum Übermalen und wieder Hochladen."""
        import io
        import zipfile
        ordner = os.path.join(self.web_ordner, "bilder", "spiele", "huepfen")
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
            for platz in bilder_mod.BILDPLAETZE:
                if platz.startswith("spiele/huepfen/"):
                    datei = os.path.join(ordner, platz.rsplit("/", 1)[1])
                    if os.path.isfile(datei):
                        z.write(datei, "franzi-huepft-vorlagen/" + os.path.basename(datei))
        self.sende(200, puffer.getvalue(), "application/zip",
                   {"Content-Disposition": 'attachment; filename="franzi-huepft-vorlagen.zip"'})

    def _huepfen_texturen_eigen(self, alle=False):
        """8.0.136: welche der neuen Texturen („nur eigen“) die Eltern hochgeladen haben. alle=True (8.0.139): auch die alten
        Bild-Plätze (gras, erde …) - Höhle und Wolken nehmen nur eigene Bilder, nie die grünen Beispiele."""
        namen = bilder_mod.HUEPFEN_NUR_EIGEN if not alle else [p.rsplit("/", 1)[1][:-4] for p in bilder_mod.BILDPLAETZE
                                                               if p.startswith("spiele/huepfen/") and p.endswith(".png")]
        return [n for n in namen if self.hub.bildplatz_datei("spiele/huepfen/%s.png" % n)]

    def eigenes_bild(self, pfad):
        """6.9.52: /bilder/<platz> - eigenes Bild der Eltern hat Vorrang vor der Vorgabe (Typ aus dem Inhalt)."""
        platz = pfad[len("/bilder/"):]
        if "vorgabe=1" in self.path.partition("?")[2]:          # 8.0.118: Eltern sehen die Vorgabe, auch wenn ein eigenes Bild da ist
            return False
        eigen = self.hub.bildplatz_datei(platz)       # 8.0.139: kein privater Ordner mehr für Texturen - nur Uploads der Eltern
        if not eigen:
            return False
        with open(eigen, "rb") as f:
            inhalt = f.read()
        self.sende(200, inhalt, bilder_mod.TYPEN.get(bilder_mod.art_und_groesse(inhalt)[0], "image/png"))
        return True

    def _ausmalbilder(self):
        """8.0.66: mitgelieferte (web/bilder/ausmalbilder/) und hochgeladene Ausmalbilder."""
        ordner = os.path.join(self.web_ordner, "bilder", "ausmalbilder")
        mit = bilder_mod.ausmal_liste(ordner, bilder_mod.AUSMAL_MITGELIEFERT)
        eigene = self.hub.ausmalbilder()
        # 8.0.82: ein mitgeliefertes Bild, das die Eltern auch hochgeladen haben (gleicher Inhalt), nur einmal zeigen
        hochgeladen = {n[3:15] for n in eigene}
        mit = [n for n in mit if ausmal_pruefsumme(os.path.join(ordner, n)) not in hochgeladen]
        return ([{"name": n, "url": "/api/ausmalbild?datei=" + n, "eigen": True} for n in eigene] +
                [{"name": n, "url": "/bilder/ausmalbilder/" + n, "eigen": False} for n in mit])

    def _ausmalbild(self, name):
        with open(self.hub.ausmalbild_datei(name), "rb") as f:
            inhalt = f.read()
        self.sende(200, inhalt, bilder_mod.TYPEN[name.rsplit(".", 1)[1]], {"Cache-Control": "max-age=86400"})

    def _ausmalbild_hochladen(self):
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=bilder_mod.AUSMAL_MAX_BYTES * 4 // 3 + 4096)
        try:
            inhalt = base64.b64decode(str(d.get("daten", "")).split(",", 1)[-1], validate=True)
        except ValueError:
            raise ValueError("Das Bild kam nicht vollständig an.") from None
        self.json({"ok": True, "datei": self.hub.ausmalbild_speichern(inhalt)})

    def _huepfen_bild(self, datei):
        self.eltern_pflicht()
        if datei not in huepfen_mod.liste(self.hub.huepfen_ordner()) or not datei.endswith(".png"):
            raise ValueError("Dieses Level gibt es nicht.")
        with open(os.path.join(self.hub.huepfen_ordner(), datei), "rb") as f:
            inhalt = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(inhalt)

    def _huepfen_set_bild(self, sid, datei):
        pfad = self.hub.huepfen_set_bild(sid, datei)
        if not pfad:
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        with open(pfad, "rb") as f:
            self.sende(200, f.read(), "image/png", {"Cache-Control": "max-age=86400"})

    def _wav_senden(self, pfad):
        if not pfad:
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        with open(pfad, "rb") as f:
            self.sende(200, f.read(), "audio/wav", {"Cache-Control": "no-store"})

    def _lied_aufnahme(self, name):
        """8.0.129: Aufnahme vom Fernseher (WAV als roher Körper, höchstens 600 KB)."""
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if not 0 < laenge <= lieder_mod.AUFNAHME_MAX_BYTES:
            raise Antwort(413, {"ok": False, "fehler": "Die Aufnahme ist leer oder zu groß."})
        self.json({"ok": True, "aufnahme": self.hub.lied_aufnahme_speichern(self.rfile.read(laenge), name)})

    def _bild_senden(self, pfad):
        if not pfad:
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        with open(pfad, "rb") as f:
            self.sende(200, f.read(), "image/png", {"Cache-Control": "max-age=86400"})

    def _huepfen_set_hochladen(self, name):
        """8.0.125: ZIP eines Kachel-Sets als roher Körper (8.0.127: allgemein in _roh_hochladen)."""
        self._roh_hochladen(self.hub.huepfen_set_wurzel(), hsets_mod.ZIP_MAX, lambda pfad: {"set": self.hub.huepfen_set_anlegen(name, pfad)})

    def _roh_hochladen(self, ordner, maximal, tun):
        """ZIP als roher Körper - in Stücken in eine Zwischendatei (große Pakete, Pi 3 mit wenig RAM); tun(pfad) → Antwort."""
        import tempfile
        self.eltern_pflicht()
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if not 0 < laenge <= maximal:
            raise Antwort(413, {"ok": False, "fehler": "Die Datei ist leer oder zu groß (höchstens %d MB)." % (maximal // (1024 * 1024))})
        os.makedirs(ordner, exist_ok=True)
        fd, zwischen = tempfile.mkstemp(suffix=".zip", dir=ordner)
        try:
            with os.fdopen(fd, "wb") as f:
                rest = laenge
                while rest > 0:
                    stueck = self.rfile.read(min(rest, 1024 * 1024))
                    if not stueck:
                        raise Antwort(400, {"ok": False, "fehler": "Die Datei kam nicht vollständig an."})
                    f.write(stueck)
                    rest -= len(stueck)
            erg = tun(zwischen)
        finally:
            try:
                os.remove(zwischen)
            except OSError:
                pass
        self.json(dict(erg, ok=True))

    def _huepfen_kachel_bild(self, kid):
        bild = self.hub.huepfen_kachel_bild(kid)
        if bild is None:
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        self.sende(200, bild, "image/png")

    def _huepfen_kachel(self):
        """8.0.118: eigene Kachel anlegen/ändern - {name, farbe, art, daten (PNG als data-URL, beim Ändern optional), id}."""
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=512 * 1024 * 4 // 3 + 4096)
        bild = None
        if d.get("daten"):
            try:
                bild = base64.b64decode(str(d["daten"]).split(",", 1)[-1], validate=True)
            except ValueError:
                raise ValueError("Das Bild kam nicht vollständig an.") from None
        k = self.hub.huepfen_kachel_speichern(d.get("name"), d.get("farbe"), str(d.get("art", "")), bild,
                                              str(d["id"]) if d.get("id") else None)
        self.json({"ok": True, "kachel": k})

    def _huepfen_hochladen(self):
        """8.0.104: Farbkarte für „Franzi hüpft“ (PNG als data-URL) - wird geprüft, Fehler kommen als Meldung zurück."""
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=huepfen_mod.MAX_BYTES * 4 // 3 + 4096)
        try:
            inhalt = base64.b64decode(str(d.get("daten", "")).split(",", 1)[-1], validate=True)
        except ValueError:
            raise ValueError("Die Farbkarte kam nicht vollständig an.") from None
        self.json(dict(self.hub.huepfen_level_speichern(str(d.get("name", ""))[:40], inhalt), ok=True))

    def _huepfen_set_rollenbild(self):
        """8.0.139: ein eigenes Bild (PNG als data-URL) für eine Rolle eines Kachel-Sets."""
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=hsets_mod.BILD_MAX * 4 // 3 + 4096)
        try:
            inhalt = base64.b64decode(str(d.get("daten", "")).split(",", 1)[-1], validate=True)
        except ValueError:
            raise ValueError("Das Bild kam nicht vollständig an.") from None
        self.json({"ok": True, "set": self.hub.huepfen_set_rollen_bild(d.get("id"), d.get("rolle"), inhalt)})

    def _huepfen_editor_speichern(self):
        """8.0.126: Level aus dem Editor (Karte als Zeilen) - bis 1000 Felder breit, daher eigene Grenze."""
        self.eltern_pflicht()
        d = self.lies_json(grenze=huepfen_mod.JSON_MAX * 2)
        self.json(dict(self.hub.huepfen_level_editor_speichern(str(d.get("datei") or ""), d.get("name"), d.get("karte"),
                                                                d.get("ziele"), d.get("weiter")), ok=True))

    def _malen_sticker(self):
        """8.0.66: Sticker für Malen - Gegenstände nur, wenn es ein Bild dazu gibt."""
        st = self.hub.malen_sticker()
        ordner = os.path.join(self.web_ordner, "bilder", "dinge")
        st["dinge"] = [dict(x, bild="/bilder/dinge/%s.png" % x["id"]) for x in st["dinge"]
                       if os.path.isfile(os.path.join(ordner, x["id"] + ".png"))]
        self.json(st)

    def _hintergrund_hochladen(self):
        """6.9.42: Bild als Base64 im JSON (Handy-Browser, ohne Formular-Bibliothek)."""
        import base64
        self.eltern_pflicht()
        d = self.lies_json(grenze=bilder_mod.HINTERGRUND_MAX_BYTES * 4 // 3 + 4096)
        try:
            inhalt = base64.b64decode(str(d.get("daten", "")).split(",", 1)[-1], validate=True)
        except ValueError:
            raise ValueError("Das Bild kam nicht vollständig an.") from None
        self.json({"ok": True, "datei": self.hub.hintergrund_speichern(inhalt)})

    def _eltern(self, aktion):
        self.eltern_pflicht()
        ergebnis = aktion(self.lies_json())
        self.json({"ok": ergebnis is not False})

    def _bluetooth_liste(self):
        """Antwortet Bluetooth nicht, zeigt die Eltern-Seite den Grund (kein Fehler-Status für die ganze Seite)."""
        self.eltern_pflicht()
        try:
            self.json({"geraete": self.hub.bluetooth_liste()})
        except (ValueError, OSError, AttributeError) as fehler:
            self.json({"geraete": [], "fehler": str(fehler) or "Bluetooth antwortet nicht."})

    def _eltern_ergebnis(self, aktion):
        """Wie _eltern, gibt aber das Ergebnis (dict) mit zurück."""
        self.eltern_pflicht()
        self.json(dict(aktion(self.lies_json()) or {}, ok=True))

    # 6.9.35: in der Basis - auch die Eltern-Seite (LanHandler) reicht eigene Klänge zum Probehören durch
    def _durchreichen(self, adresse, pfad, zusatz=None):
        kopf = dict(zusatz or {})
        if self.headers.get("Range"):
            kopf["Range"] = self.headers["Range"]
        try:
            antwort = urllib.request.urlopen(urllib.request.Request(adresse, headers=kopf), timeout=20)
        except urllib.error.HTTPError as fehler:
            if fehler.code == 416:
                self.send_response(416)
                self.send_header("Content-Range", fehler.headers.get("Content-Range", "bytes */0"))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            raise Antwort(502, {"ok": False, "fehler": "Hörbuch-Datei nicht erreichbar (%s)." % fehler.code})
        except OSError as fehler:
            raise Antwort(502, {"ok": False, "fehler": "Hörbuch-Datei nicht erreichbar (%s)." % fehler})
        with antwort:
            self.send_response(antwort.status)
            typ = antwort.headers.get("Content-Type", "")
            if not typ.startswith(("audio/", "image/")):
                typ = mimetypes.guess_type(pfad)[0] or "audio/mpeg"
            self.send_header("Content-Type", typ)
            for name in ("Content-Length", "Content-Range"):
                if antwort.headers.get(name):
                    self.send_header(name, antwort.headers[name])
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command == "HEAD":
                return
            while True:
                block = antwort.read(64 * 1024)
                if not block:
                    break
                self.wfile.write(block)

    def _klang(self, kennung):
        """5.2/6.0: Klang zum Probehören - aus dem Archiv (erzeugt) oder ein eigener aus dem Klang-Ordner (durchgereicht)."""
        if klaenge_mod.eigen_pfad(kennung):
            return self._durchreichen(self.hub.klang_eigen_adresse(kennung), klaenge_mod.eigen_pfad(kennung))
        self.sende(200, klaenge_mod.erzeuge(kennung), "audio/wav", {"Cache-Control": "max-age=86400"})

    def _whitelist(self, abfrage):
        self.eltern_pflicht()
        format_ = (abfrage.get("format") or ["liste"])[0]
        text = self.hub.whitelist_export(_wahl(format_, ("liste", "pihole", "fritzbox")))
        self.sende(200, text.encode("utf-8"), "text/plain; charset=utf-8",
                   {"Content-Disposition": 'attachment; filename="fernsehfranzi-%s.txt"' % format_})

    def _desktop(self):
        """Linux-Desktop nur am Fernseher und nur mit PIN (kiosk.py wechselt, zurück nach 20 min)."""
        if self.lan:
            raise ValueError("Der Linux-Desktop lässt sich nur am Fernseher öffnen.")
        self.hub.auftrag("desktop_modus")

    def _zeichnungen(self):
        try:
            namen = [n for n in os.listdir(self.zeichnungen) if ZEICHNUNG.fullmatch(n)]
        except FileNotFoundError:
            return []
        namen.sort(key=lambda n: os.path.getmtime(os.path.join(self.zeichnungen, n)), reverse=True)
        return [{"datei": n, "url": "/zeichnung/" + n,
                 "zeit": os.path.getmtime(os.path.join(self.zeichnungen, n))} for n in namen[:200]]

    def _zeichnung_loeschen(self, daten):
        name = os.path.basename(str(daten.get("datei", "")))
        if not ZEICHNUNG.fullmatch(name):
            raise ValueError("Ungültiger Dateiname.")
        pfad = os.path.join(self.zeichnungen, name)
        if os.path.isfile(pfad):
            os.remove(pfad)
            log.info("Zeichnung gelöscht: %s", name)


class KioskHandler(Basis):
    def routen(self):
        h = self.hub
        r = {
            ("GET", "/api/status"): lambda q: self.json(h.status()),
            ("GET", "/api/apps"): lambda q: self.json({"apps": h.kacheln()}),
            ("POST", "/api/start"): lambda q: self._start(),
            ("POST", "/api/ort"): lambda q: (h.ort(self.lies_json().get("app")), self.json({"ok": True})),
            ("POST", "/api/zurueck"): lambda q: (h.zurueck(bool(self.lies_json().get("eltern"))),
                                                self.json({"ok": True})),
            ("POST", "/api/eingabe"): lambda q: self._eingabe(),
            ("POST", "/api/geraet/cec-test"): lambda q: self._cec_test(),
            ("POST", "/api/kiosk/leistung"): lambda q: self.json(h.leistung_melden(self.lies_json())),            # 8.0.74
            ("POST", "/api/audio"): lambda q: self._ton(),
            ("POST", "/api/lautstaerke"): lambda q: self._lautstaerke(),
            ("GET", "/api/malen/sticker"): lambda q: self._malen_sticker(),                                    # 8.0.66
            ("GET", "/api/zeichnungen"): lambda q: self.json({"zeichnungen": self._zeichnungen()}),
            ("POST", "/api/zeichnung"): lambda q: self._zeichnung_speichern(),
            ("GET", "/api/kiosk/auftraege"): lambda q: self._auftraege(q),
            ("GET", "/api/bass"): lambda q: self.json({
                "songs": h.bass_songs(), "tagebuch": h.familie.bass_tagebuch(),
                "bibliotheken": [k for k, v in h.familie.einstellungen()["bass_bibliotheken"].items() if v]}),
            ("POST", "/api/bass/oeffne"): lambda q: self._bass(),
            ("POST", "/api/bass/bibliothek"): lambda q: self._ergebnis(
                *h.bass_bibliothek(str(self.lies_json().get("art", "")))),
            ("GET", "/api/sticker"): lambda q: self.json({"sticker": h.familie.album()}),
            ("POST", "/api/erfolg"): lambda q: self._erfolg(),
            ("GET", "/api/aufgaben"): lambda q: self.json(h.motivation_fuer_tv()),                           # 8.0.65
            ("GET", "/api/lernstand"): lambda q: self.json({"sterne": h.lernstand.sterne_alle()}),            # 8.0.54
            ("GET", "/api/lernen/kartei"): lambda q: self.json({"woerter": h.lernstand.kartei_liste()}),       # 8.0.98
            ("GET", "/api/mikro"): lambda q: self.json(h.mikro_messung()),                                    # 8.0.102
            ("POST", "/api/mikro"): lambda q: (lambda d: self.json(dict(h.mikro_einmessen(d.get("grund"), d.get("sprechen")), ok=True)))(self.lies_json()),
            ("POST", "/api/lernen/kartei"): lambda q: (lambda d: self.json(dict(h.lernstand.kartei_melden(d.get("en"), d.get("de"),
                                                         d.get("ok"), h.uhr()), ok=True)))(self.lies_json()),
            ("POST", "/api/lernen/runde"): lambda q: (lambda d: self.json(dict(h.lernstand.runde(d.get("thema"), d.get("name"),
                                                         d.get("richtig"), d.get("gesamt"), h.uhr()), ok=True)))(self.lies_json()),
            ("GET", "/api/retro"): lambda q: self.json({"spiele": h.retro_spiele()}),
            ("POST", "/api/retro/start"): lambda q: self._retro(),
            ("POST", "/api/gutschein"): lambda q: self._ergebnis(*h.gutschein_einloesen(str(self.lies_json().get("code", "")))),
            ("POST", "/api/nacht"): lambda q: (h.nacht_wahl(str(self.lies_json().get("wahl", ""))),
                                               self.json({"ok": True})),
            ("POST", "/api/meldungen/gesehen"): lambda q: (h.familie.meldungen_gesehen(
                [int(n) for n in (self.lies_json().get("nummern") or [])][:50]), self.json({"ok": True})),
            ("POST", "/api/kiosk/ort"): lambda q: (h.kiosk_ort(str(self.lies_json().get("url", ""))),
                                                  self.json({"ok": True})),
            ("POST", "/api/kiosk/domains"): lambda q: self._domains(),
            ("POST", "/api/kiosk/foto"): lambda q: self._foto(),
            ("POST", "/api/kiosk/kk-anmeldung"): lambda q: self._kk_anmeldung(),
            ("GET", "/api/karaoke"): lambda q: self.json({"lieder": h.karaoke_liste()}),
            ("GET", "/api/karaoke/musik"): lambda q: self._karaoke_musik(q),
            # 3.3 Hörbücher: Liste und Dateien kommen über den Server (Chromium spricht nur mit 127.0.0.1)
            ("GET", "/api/hoerbuch/liste"): lambda q: self._hoerbuch_liste(q),
            ("GET", "/api/hoerbuch/datei"): lambda q: self._hoerbuch_datei(q),
            ("GET", "/api/hoerbuch/cover"): lambda q: self._hoerbuch_cover(q),
            ("POST", "/api/hoerbuch/stand"): lambda q: self._hoerbuch_stand(),
            # 6.9.48: Lieblingslieder (Musik-Seite) - lesen und setzen vom Fernseher
            ("GET", "/api/hoerbuch/favoriten"): lambda q: self.json({"favoriten": h.favoriten(q.get("app", [""])[0])}),
            ("POST", "/api/hoerbuch/favorit"): lambda q: (lambda d: self.json({"ok": True, "favoriten": h.favorit_setzen(
                str(d.get("app", "")), str(d.get("pfad", "")), d.get("an") is not False)}))(self.lies_json()),
            # 8.0.17: Playlisten
            ("GET", "/api/metadaten"): lambda q: self.json({"eintraege": h.metadaten_fuer_tv(q.get("art", [""])[0])}),     # 8.0.25
            ("GET", "/api/hoerbuch/playlisten"): lambda q: self.json({"listen": h.playlisten(q.get("app", [""])[0])}),
            ("POST", "/api/hoerbuch/playlist"): lambda q: (lambda d: self.json({"ok": True, "listen": h.playlist_titel(
                str(d.get("app", "")), str(d.get("liste", "")), str(d.get("pfad", "")), d.get("an") is not False)}))(self.lies_json()),
            ("GET", "/api/youtube"): lambda q: self.json(h.youtube_fuer_tv()),
            ("GET", "/api/startseite"): lambda q: self.json(dict(h.startseite_anzeige(), zuletzt=h.zuletzt())),
            # 5.0: Wetter, Schule (Klassenkiste), Kinderwelten (Familienfabrik), Kinder-News - alles nur lesen
            ("GET", "/api/wetter"): lambda q: self.json(h.wetter.fuer_tv()),
            ("GET", "/api/schule"): lambda q: self.json(h.schule.fuer_tv()),
            ("GET", "/api/kinderwelten"): lambda q: self.json(h.kinderwelten.uebersicht()),
            ("GET", "/api/kinderwelten/geschichten"): lambda q: self.json({"eintraege": h.kinderwelten.geschichten()}),
            ("GET", "/api/kinderwelten/geschichte"): lambda q: self.json(h.kinderwelten.geschichte(q.get("a", [""])[0])),
            ("GET", "/api/kinderwelten/buecher"): lambda q: self.json({"eintraege": h.kinderwelten.buecher()}),
            ("GET", "/api/kinderwelten/kapitel"): lambda q: self.json(h.kinderwelten.kapitel(
                q.get("a", [""])[0], _ganzzahl(q.get("n", ["1"])[0]))),
            ("GET", "/api/kinderwelten/news"): lambda q: self.json({"eintraege": h.kinderwelten.news()}),
            ("GET", "/api/kinderwelten/draussen"): lambda q: self.json({"eintraege": h.kinderwelten.draussen()}),
            ("GET", "/api/kinderwelten/beitrag"): lambda q: self.json(h.kinderwelten.beitrag(q.get("a", [""])[0])),
            ("GET", "/api/kinderwelten/spiele"): lambda q: self.json({"eintraege": h.kinderwelten.spiele()}),       # 8.0.52
            ("POST", "/api/kinderwelten/spiel"): lambda q: self.json(h.kinderwelten_spiel(str(self.lies_json().get("art") or ""))),
            ("GET", "/api/kinderwelten/raetsel"): lambda q: self.json(h.kinderwelten.raetsel(h.uhr().date())),
            ("GET", "/api/kinderwelten/bild"): lambda q: self._durchreichen(kinderwelten_mod.bild_adresse(q.get("u", [""])[0]),
                                                                            q.get("u", [""])[0], {"User-Agent": "FernsehFranzi"}),
            ("GET", "/api/news"): lambda q: self.json(h.news.liste()),
            ("POST", "/api/startseite"): lambda q: self._startseite(),
            ("GET", "/api/telegram"): lambda q: self.json(h.telegram.fuer_tv()),
            ("GET", "/api/mein-konto"): lambda q: self.json(h.mein_konto()),                     # 8.0.32
            ("POST", "/api/telegram/senden"): lambda q: self._telegram_senden(),
            # 8.0.18: Messenger - Gespräche, gelesen, Sprachnachricht, Foto vom Fernseher (BLAU)
            ("GET", "/api/telegram/gespraeche"): lambda q: self.json({"gespraeche": h.telegram.gespraeche_fuer_tv(), **h.telegram.fuer_tv()}),
            ("POST", "/api/telegram/gelesen"): lambda q: (lambda d: (h.telegram.gelesen_setzen(int(d.get("chat", 0))), self.json({"ok": True})))(self.lies_json()),
            ("POST", "/api/telegram/sprache"): lambda q: self._telegram_sprache(q),
            ("POST", "/api/telegram/sticker"): lambda q: (lambda d: self.json({"ok": True, "meldung": "Sticker an %s ✔" % ", ".join(
                h.telegram.senden_sticker(d.get("chat") if isinstance(d.get("chat"), int) else 0, str(d.get("code") or "")))}))(self.lies_json()),   # 8.0.57
            ("POST", "/api/telegram/bild"): lambda q: (lambda d: self.json({"ok": True, "meldung": "Bild an %s ✔" % h.telegram.senden_bildschirm(int(d.get("chat", 0)))}))(self.lies_json()),
            ("POST", "/api/kind-foto"): lambda q: self.json({"ok": h.kind_foto_machen()}),
            ("GET", "/api/kind-foto"): lambda q: self._kind_foto(),
            # 4.4: Speicherplatz, Album, Fotoalbum, Bilder teilen
            ("GET", "/api/speicher"): lambda q: self.json(h.speicher_status()),
            ("GET", "/api/album"): lambda q: self.json({"bilder": h.album_liste(), "speicher": h.speicher_status()}),
            ("POST", "/api/album/uebernehmen"): lambda q: self.json({"ok": True, "datei": h.album_uebernehmen(self.lies_json().get("datei"))}),
            ("POST", "/api/kind/loeschen"): lambda q: (lambda d: (h.kind_datei_loeschen(str(d.get("art")), str(d.get("name"))),
                                                                  self.json({"ok": True, "speicher": h.speicher_status()})))(self.lies_json()),
            ("GET", "/api/fotoalbum"): lambda q: self.json(dict(h.fotoalbum(), ordner=bool(h.fotoalbum()["ordner"]))),
            ("POST", "/api/fotoalbum"): lambda q: self.json(dict(h.fotoalbum_kind(self.lies_json()), ordner=bool(h.fotoalbum()["ordner"]))),
            ("GET", "/api/fotoalbum/liste"): lambda q: self._fotoalbum_liste(q),
            ("GET", "/api/fotoalbum/bild"): lambda q: self._durchreichen(h.fotoalbum_bild_adresse(q.get("pfad", [""])[0]), q.get("pfad", [""])[0]),
            ("POST", "/api/bild/teilen"): lambda q: (lambda d: self.json({"ok": True, "meldung": "Geschickt an %s ✔" % h.bild_teilen(
                str(d.get("art")), str(d.get("name")), d.get("chat") if isinstance(d.get("chat"), int) else None)}))(self.lies_json()),
            # 4.3: Spielraum - der Fernseher als Tafel (die Handys kommen über RaumHandler im Heimnetz)
            ("POST", "/api/raum/oeffnen"): lambda q: self.json(h.raum_oeffnen()),
            ("GET", "/api/raum/tv"): lambda q: self.json(h.raum_tv(_zahl_oder_none(q.get("striche_ab", [None])[0]))),
            ("POST", "/api/raum/tv-aktion"): lambda q: (h.raum_tv_aktion(self.lies_json()), self.json({"ok": True})),
            ("POST", "/api/raum/schliessen"): lambda q: (h.raum_schliessen(), self.json({"ok": True})),
            ("GET", "/api/inhalte"): lambda q: self.json(h.einstellungen.get("inhalte") or {"witze": [], "quiz": []}),
            ("GET", "/api/meldungen"): lambda q: self.json({"meldungen": list(reversed(h.familie.sichtbare_meldungen(20))),
                                                            "freunde_spaeter": h.familie.gezaehlt_gesperrt()}),
            ("POST", "/api/musik/suche"): lambda q: self._ergebnis(*h.musik_suche(self.lies_json().get("text"))),
            ("GET", "/api/meintag"): lambda q: self.json(h.meintag_heute()),                    # 6.2
            ("GET", "/api/franzi/sichtbar"): lambda q: self.json({"sichtbar": h.franzi_sichtbar()}),    # 8.0.39
            ("GET", "/api/franzi"): lambda q: self.json(h.franzi_stand(besuch=q.get("besuch", [""])[0] == "1")),   # 6.9
            # 8.0.129: Lied-Bastler am Fernseher
            # 8.0.138: Level-Editor für das Kind am Fernseher (nur eigene Kinder-Level ändern/löschen)
            ("GET", "/api/huepfen/kind-level"): lambda q: self.json(h.huepfen_kind_level()),
            ("POST", "/api/huepfen/kind-level"): lambda q: self.json(dict(h.huepfen_kind_speichern(**{k: v for k, v in self.lies_json(grenze=200_000).items()
                                                                                                  if k in ("datei", "name", "karte")}), ok=True)),
            ("POST", "/api/huepfen/kind-level-loeschen"): lambda q: (h.huepfen_kind_loeschen(self.lies_json().get("datei")), self.json({"ok": True})),
            ("GET", "/api/lieder"): lambda q: self.json(h.lieder_stand()),
            ("POST", "/api/lieder/lied"): lambda q: self.json({"ok": True, "lied": h.lied_speichern(self.lies_json())}),
            ("POST", "/api/lieder/lied-loeschen"): lambda q: (h.lied_loeschen(self.lies_json().get("id")), self.json({"ok": True})),
            ("POST", "/api/lieder/aufnahme"): lambda q: self._lied_aufnahme(q.get("name", [""])[0]),
            ("GET", "/api/lieder/aufnahme"): lambda q: self._wav_senden(h.lied_aufnahme_pfad(q.get("id", [""])[0])),
            ("GET", "/api/franzi/laerm"): lambda q: self.json({"an": h.franzi_laerm_an()}),                        # 8.0.123
            ("POST", "/api/franzi/laerm"): lambda q: (lambda d: self.json(h.franzi_laerm_melden(d.get("pegel"), d.get("anteil"))))(self.lies_json() or {}),
            ("POST", "/api/franzi/tun"): lambda q: (lambda d: self.json(dict(h.franzi_tun(str(d.get("aktion") or ""), **{k: v for k, v in d.items() if k in ("spiel", "punkte", "item", "an", "raum", "platz", "x", "y", "gesund", "ungesund", "falsch", "anteil", "ja", "lieblings", "igitt")}), ok=True)))(self.lies_json()),
            ("POST", "/api/franzi/versteck"): lambda q: self.json(dict(h.franzi_versteck_gefunden(), ok=True)),      # 6.9.64
            ("GET", "/api/franzi/versteck"): lambda q: self.json(h.franzi_versteck_moeglich()),
            ("POST", "/api/franzi/kaufen"): lambda q: (lambda d: self.json(dict(h.franzi_kaufen(str(d.get("item") or "")), ok=True)))(self.lies_json()),
            ("POST", "/api/franzi/angebot"): lambda q: (lambda d: self.json(dict(h.franzi_angebot(d.get("nr")), ok=True)))(self.lies_json()),
            ("GET", "/api/browser"): lambda q: self.json(h.browser_seiten()),                           # 8.0.47
            ("POST", "/api/browser/oeffne"): lambda q: self.json(dict(h.browser_oeffnen(self.lies_json().get("adresse")), ok=True)),
            ("POST", "/api/browser/fragen"): lambda q: self.json(dict(h.browser_fragen(self.lies_json().get("host")), ok=True)),
            ("POST", "/api/labyrinth/truhe"): lambda q: self.json(dict(h.labyrinth_truhe(), ok=True)),     # 8.0.56
            ("POST", "/api/labyrinth/tipp"): lambda q: self.json(dict(h.labyrinth_tipp(), ok=True)),
            ("POST", "/api/frage"): lambda q: self.json(dict(h.frage_stellen(), ok=True)),            # 6.8.6
            ("POST", "/api/zeitbitte"): lambda q: self.json(dict(h.zeitbitte_stellen(), ok=True)),    # 8.0.35
            ("POST", "/api/kiosk/gesperrt"): lambda q: self.json(dict(h.seite_gesperrt(self.lies_json().get("host")), ok=True)),
            ("POST", "/api/hilfe"): lambda q: self.json(dict(h.hilfe_rufen(), ok=True)),             # 6.8.5
            ("POST", "/api/meintag/abhaken"): lambda q: self._meintag_abhaken(),
            ("POST", "/api/meintag/start"): lambda q: self.json(dict(h.meintag_starten((self.lies_json() or {}).get("nr")), ok=True)),   # 8.0.8
            ("POST", "/api/meintag/ranzen"): lambda q: self._meintag_zahl(lambda d, n: h.ranzen_abhaken(n, d.get("an", True) is not False)),
            ("POST", "/api/meintag/franzi"): lambda q: (lambda d: self.json(dict(h.franzi_anziehen(d.get("art"), d.get("id")), ok=True)))(self.lies_json()),
            ("POST", "/api/meintag/lesen"): lambda q: (lambda d: self.json(dict(h.lesen_melden(d.get("sekunden")), ok=True)))(self.lies_json()),
            ("POST", "/api/meintag/tauschen"): lambda q: self.json(dict(h.sterne_tauschen(
                "bildschirm" if (self.lies_json() or {}).get("art") == "bildschirm" else "spiel"), ok=True)),   # 8.0.120
            ("POST", "/api/meintag/aufgabe"): lambda q: self._meintag_zahl(lambda d, n: h.aufgabe_melden(n)),
            ("GET", "/api/wecker"): lambda q: self.json({"wecker": {k: v for k, v in h.wecker().items() if k != "toene"},
                                                         "toene": h.wecker_toene(), "laeuft": h.status()["wecker"]}),
            ("POST", "/api/wecker"): lambda q: (h.wecker_liste_setzen(self.lies_json().get("liste")), self.json({"ok": True})),
            ("GET", "/api/wecker/ton"): lambda q: self._durchreichen(h.wecker_ton_adresse(q.get("pfad", [""])[0]),
                                                                     q.get("pfad", [""])[0]),
            ("POST", "/api/wecker/aktion"): lambda q: (h.wecker_aktion(str(self.lies_json().get("aktion", ""))),
                                                       self.json({"ok": True})),
            ("POST", "/api/hoerbuch/schlaf-ende"): lambda q: self.json({"ok": True, "standby": bool(h.hoerbuch_schlaf_ende(str((self.lies_json() or {}).get("grund") or "")[:30]))}),
        }
        r.update(self.eltern_routen())
        return r

    def _fotoalbum_liste(self, q):
        try:
            self.json(self.hub.fotoalbum_ordner_liste(q.get("pfad", [""])[0]))
        except hoerbuch_mod.HoerbuchFehler as fehler:
            self.json({"ok": False, "fehler": str(fehler)}, 502)

    def album_bild(self, pfad):
        voll = self.hub.album_pfad(os.path.basename(pfad))
        if not voll:
            raise Antwort(404, {"ok": False})
        with open(voll, "rb") as f:
            self.sende(200, f.read(), "image/png" if voll.endswith(".png") else "image/jpeg")

    def statisch(self, pfad):
        if pfad in ("/", "/index.html"):
            return self.datei("index.html", ersetze_token=True)
        if pfad.startswith("/medien/"):
            return self.medium(pfad)
        if pfad.startswith("/album/"):
            return self.album_bild(pfad)
        if pfad.startswith("/zeichnung/"):
            name = os.path.basename(pfad)
            voll = os.path.join(self.zeichnungen, name)
            if ZEICHNUNG.fullmatch(name) and os.path.isfile(voll):
                with open(voll, "rb") as f:
                    return self.sende(200, f.read(), "image/png")
            raise Antwort(404, {"ok": False})
        if pfad.startswith("/bilder/") and self.eigenes_bild(pfad):
            return None
        return self.datei(pfad.lstrip("/"))

    # ------------------------------------------------------------ Hörbücher
    def _hoerbuch_liste(self, q):
        try:
            self.json(self.hub.hoerbuch_liste(q.get("app", [""])[0], q.get("pfad", [""])[0]))
        except hoerbuch_mod.HoerbuchFehler as fehler:
            self.json({"ok": False, "fehler": str(fehler)}, 502)

    def _hoerbuch_cover(self, q):
        eigen = self.hub.metadaten_cover(q.get("app", [""])[0], q.get("pfad", [""])[0])    # 8.0.25: geholtes Cover zuerst
        if eigen:
            with open(eigen, "rb") as f:
                roh = f.read()
            return self.sende(200, roh, "image/png" if roh[:4] == b"\x89PNG" else "image/jpeg")
        pfad = q.get("pfad", [""])[0]
        if metadaten_mod.VIDEO_ENDUNG.search(pfad):                # 8.0.49: Film ohne eigenes Cover -> Bild seines Ordners
            pfad = pfad.rsplit("/", 1)[0] if "/" in pfad else ""
            if not pfad:
                raise Antwort(404, {"ok": False})
        adresse = self.hub.hoerbuch_cover(q.get("app", [""])[0], pfad)
        if not adresse:
            raise Antwort(404, {"ok": False})
        self._durchreichen(adresse, adresse.split("?")[0])

    def _hoerbuch_stand(self):
        d = self.lies_json()
        self.json({"ok": True, "stand": self.hub.hoerbuch_stand(
            str(d.get("app", "")), str(d.get("ordner", "")), str(d.get("titel", "")), int(d.get("sekunde") or 0),
            d.get("spielt") is True, d.get("dunkel") is True, int(d.get("dauer") or 0), d.get("fertig") is True)})

    def _hoerbuch_datei(self, q):
        """Audiodatei durchreichen - mit Range (Spulen, Weiterhören an der gemerkten Stelle)."""
        self._durchreichen(self.hub.hoerbuch_datei(q.get("app", [""])[0], q.get("pfad", [""])[0]), q.get("pfad", [""])[0])

    def _kk_anmeldung(self):
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        d = self.lies_json(grenze=20_000)
        self.hub.kk_anmeldung_empfangen(int(d.get("nr") or 0), d.get("cookie", ""), d.get("fehler", ""))
        self.json({"ok": True})

    def _karaoke_musik(self, q):
        adresse, kopf = self.hub.karaoke_musik(q.get("id", [""])[0])
        self._durchreichen(adresse, "lied.mp3", kopf)

    def _start(self):
        ok, meldung = self.hub.starte(str(self.lies_json().get("id", "")))
        self.json({"ok": ok, "meldung": meldung}, 200 if ok else 409)

    def _eingabe(self):
        tasten = self.lies_json().get("tasten") or []
        if not isinstance(tasten, list):
            raise ValueError("tasten muss eine Liste sein.")
        self.hub.eingabe([str(t)[:16] for t in tasten[:60]])
        self.json({"ok": True})

    def _cec_test(self):
        """6.1: Ergebnis des CEC-Tests von eingabe.py (nur mit dem Kiosk-Token)."""
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        d = self.lies_json()
        self.json(dict(self.hub.cec_test_ergebnis(d.get("aus") is True, d.get("an") is True), ok=True))

    def _domains(self):
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        eintraege = self.lies_json().get("domains") or []
        if not isinstance(eintraege, list):
            raise ValueError("domains muss eine Liste sein.")
        self.hub.kiosk_domains([e for e in eintraege if isinstance(e, dict)])
        self.json({"ok": True})

    def _ergebnis(self, ok, meldung):
        self.json({"ok": ok, "meldung": meldung}, 200 if ok else 409)

    def _erfolg(self):
        daten = self.lies_json()
        neu = self.hub.familie.erfolg(str(daten.get("art", "")), daten.get("wert"))
        self.json({"ok": True, "neu": neu})

    def _retro(self):
        daten = self.lies_json()
        self._ergebnis(*self.hub.retro_starten(str(daten.get("system", "")), str(daten.get("rom", ""))))

    def _meintag_zahl(self, tun):
        """6.3: Ranzen abhaken / Aufgabe melden - nur eine Nummer."""
        daten = self.lies_json()
        nr = daten.get("nr")
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("nr muss eine Zahl sein.")
        self.json(dict(tun(daten, nr), ok=True))

    def _meintag_abhaken(self):
        """6.2: Schritt abhaken - nur Zahlen, nichts an den Listen änderbar."""
        daten = self.lies_json()
        nr, schritt = daten.get("nr"), daten.get("schritt")
        if not isinstance(nr, int) or not isinstance(schritt, int) or isinstance(nr, bool) or isinstance(schritt, bool):
            raise ValueError("nr und schritt müssen Zahlen sein.")
        self.json(dict(self.hub.meintag_abhaken(nr, schritt, daten.get("an", True) is not False), ok=True))

    def _bass(self):
        daten = self.lies_json()
        ok, meldung = self.hub.bass_oeffne(daten.get("nr"), daten.get("art"))
        self.json({"ok": ok, "meldung": meldung}, 200 if ok else 409)

    def _lautstaerke(self):
        wert = self.hub.lautstaerke(str(self.lies_json().get("richtung", "")))
        self.json({"ok": wert is not None, "lautstaerke": wert}, 200 if wert is not None else 500)

    def _ton(self):
        ziel = self.lies_json().get("ziel")
        if ziel not in ("hdmi", "klinke", "kopfhoerer"):
            raise ValueError("ziel muss hdmi, klinke oder kopfhoerer sein.")
        ok, name = self.hub.ton_setzen(ziel)
        self.json({"ok": ok, "ziel": ziel, "name": name}, 200 if ok else 500)

    def _auftraege(self, abfrage):
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        try:
            nach = int((abfrage.get("nach") or ["0"])[0])
            warten = min(25.0, float((abfrage.get("warten") or ["0"])[0]))
        except ValueError:
            raise Antwort(400, {"ok": False})
        auftraege, letzte = self.hub.auftraege_nach(nach, warten)
        self.json({"auftraege": auftraege, "letzte": letzte})

    def _zeichnung_speichern(self):
        daten = self.lies_json(BILD_MAX)
        bild = str(daten.get("bild", ""))
        praefix = "data:image/png;base64,"
        try:
            if not bild.startswith(praefix):
                raise ValueError
            png = base64.b64decode(bild[len(praefix):], validate=True)
            if not png.startswith(b"\x89PNG"):
                raise ValueError
        except (ValueError, binascii.Error):
            raise Antwort(400, {"ok": False, "fehler": "Das Bild konnte nicht gelesen werden."})
        self.hub.speicher_pruefen(len(png))            # 4.4: Speicherplatz des Kindes (die Eltern stellen ihn ein)
        os.makedirs(self.zeichnungen, exist_ok=True)
        stamm = datetime.now().strftime("zeichnung-%Y%m%d-%H%M%S")
        name, nr = stamm + ".png", 2
        while os.path.exists(os.path.join(self.zeichnungen, name)):
            name, nr = "%s-%d.png" % (stamm, nr), nr + 1
        with open(os.path.join(self.zeichnungen, name), "wb") as f:
            f.write(png)
        log.info("Zeichnung gespeichert: %s", name)
        self.hub.familie.zeichnung_gespeichert(len(self._zeichnungen()))
        self.json({"ok": True, "datei": name})


class LanHandler(Basis):
    lan = True

    def routen(self):
        return self.eltern_routen()

    def statisch(self, pfad):
        if pfad in ("/", "/eltern", "/eltern.html"):
            return self.datei("eltern.html")
        if pfad in ("/anleitung.pdf", "/kinder-anleitung.pdf", "/handbuch.pdf", "/kurzanleitung.pdf", "/level-anleitung.html", "/datenschutz.html"):   # Anleitungen (nichts Privates)
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/bilder/privat/"):              # 8.0.23: private Bilder (Familie, Lizenz) nur für den Fernseher selbst
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        if pfad.startswith(("/css/", "/js/eltern", "/js/gemeinsam", "/js/spiele/", "/fonts/", "/icons/")):   # 8.0.117: Icons/Sticker + Spiel-Code (Level-Test)
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/bilder/"):                     # 6.9.52: Vorschau der Bild-Plätze im Elternbereich
            if self.eigenes_bild(pfad):
                return None
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/medien/") and self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")):
            return self.medium(pfad)
        if pfad.startswith("/album/") and self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")):
            return self.album_bild(pfad)
        if pfad.startswith("/zeichnung/") and self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")):
            name = os.path.basename(pfad)
            voll = os.path.join(self.zeichnungen, name)
            if ZEICHNUNG.fullmatch(name) and os.path.isfile(voll):
                with open(voll, "rb") as f:
                    return self.sende(200, f.read(), "image/png")
        raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})


class RaumHandler(Basis):
    """4.3: Handys im Heimnetz - nur die Mitspiel-Seite und /api/raum/*, sonst nichts (keine Startseite, keine
    Eltern-Seite). Läuft nur, solange am Fernseher ein Spielraum offen ist und die Eltern Handy-Spiele erlaubt haben.
    Beitreten braucht den Schlüssel aus dem QR-Code (oder den Raumcode), danach weist sich jedes Handy mit seinem
    eigenen Geheimnis aus (X-FF-Spieler)."""
    lan = True

    def routen(self):
        h = self.hub
        geheim = lambda: self.headers.get("X-FF-Spieler", "")       # noqa: E731
        return {
            ("POST", "/api/raum/beitreten"): lambda q: self._beitreten(),
            ("GET", "/api/raum/zustand"): lambda q: self.json(h.raum_zustand(geheim())),
            ("POST", "/api/raum/aktion"): lambda q: self.json(h.raum_aktion(geheim(), self.lies_json(grenze=200_000))),
        }

    def _beitreten(self):
        d = self.lies_json()
        self.json(self.hub.raum_beitreten(d.get("schluessel"), d.get("name", ""), d.get("symbol", ""), bool(d.get("leicht"))))

    def statisch(self, pfad):
        if self.hub.raum is None:
            raise Antwort(404, {"ok": False, "fehler": "Gerade ist kein Spielraum offen."})
        if pfad in ("/", "/mitspielen"):
            return self.datei("mitspielen.html")
        if pfad in ("/js/mitspielen.js", "/css/mitspielen.css"):
            return self.datei(pfad.lstrip("/"))
        raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})


_PRUEFSUMMEN = {}


def ausmal_pruefsumme(pfad):
    """8.0.82: die ersten 12 Zeichen von SHA-1 (so heißen hochgeladene Ausmalbilder: am-<pruefsumme>.png), gemerkt je Datei-Stand."""
    try:
        stand = os.stat(pfad)
    except OSError:
        return ""
    schluessel = (pfad, stand.st_mtime_ns, stand.st_size)
    if schluessel not in _PRUEFSUMMEN:
        import hashlib
        with open(pfad, "rb") as f:
            _PRUEFSUMMEN[schluessel] = hashlib.sha1(f.read()).hexdigest()[:12]
    return _PRUEFSUMMEN[schluessel]


def _zahl_oder_none(wert):
    try:
        return max(0, int(wert)) if wert is not None else None
    except ValueError:
        return None


def _bonus_art(daten):
    return _wahl(str(daten.get("art")), ("15", "30", "ohne_limit"))


def _ganzzahl(wert):
    try:
        return int(wert)
    except (TypeError, ValueError):
        raise ValueError("Bitte eine Zahl.") from None


def _wahl(wert, erlaubt):
    if wert not in erlaubt:
        raise ValueError("Erlaubt: %s" % ", ".join(erlaubt))
    return wert


def baue_server(handler, hub, web_ordner, zeichnungen, adresse):
    klasse = type(handler.__name__, (handler,), {"hub": hub, "web_ordner": web_ordner,
                                                 "zeichnungen": zeichnungen})
    server = ThreadingHTTPServer(adresse, klasse)
    server.daemon_threads = True
    return server
