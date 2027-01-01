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
import ssl
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

from . import bilder as bilder_mod, hoerbuch as hoerbuch_mod, katalog as katalog_mod, kinderwelten as kinderwelten_mod, klaenge as klaenge_mod, metadaten as metadaten_mod, sicherung as sicherung_mod, telegram as telegram_mod, wetter as wetter_mod
from . import rechte, sparziel                                          # v9, 9.0.6
from . import einblick as einblick_mod                                  # v9 P11
from . import postfach_beispiel                                         # v9: Nachrichten im Probelauf
from . import sprechen as sprechen_mod                                  # 8.0.263
from . import band_songs as band_songs_mod                              # 8.0.281
from . import hoeren as hoeren_mod                                      # 8.0.286
from . import auftritte as auftritte_mod                                # 8.0.295
from . import projekte as projekte_mod                                  # v9
from . import stimme as stimme_mod                                      # 8.0.303
from . import post as post_mod                                          # 8.0.304
from . import eingang as eingang_mod                                    # v9
from . import meintag_blick as meintag_blick_mod                        # v9
from . import witze as witze_mod                                        # 8.1: Franzi erzählt die Witze
from . import bildersatz as bildersatz_mod                              # v9 P13
from . import datenseite as datenseite_mod                              # v9 P15
from . import drucken as drucken_mod                                    # 9.0.4
from . import schulpost                                                 # 9.0.5
from . import schatzkiste as schatzkiste_mod                              # 9.3
from . import huepfen_level as huepfen_mod   # 8.0.104
from . import huepfen_sets as hsets_mod   # 8.0.125
from . import huepfen_figuren as hfig_mod   # 8.0.127
from . import lieder as lieder_mod   # 8.0.129

mimetypes.add_type("application/manifest+json", ".webmanifest")      # 8.0.280: Eltern-App (PWA)
log = logging.getLogger("fernsehfranzi.web")

JSON_MAX = 64 * 1024
BILD_MAX = 5 * 1024 * 1024
ZEICHNUNG = re.compile(r"[A-Za-z0-9._-]+\.png\Z")
KIOSK_URSPRUNG = "http://127.0.0.1:8765"
# 8.0.72: regelmäßige Abfragen nicht ins Log (SD-Karte); Fehler werden weiter geloggt
STILLE_ROUTEN = frozenset(("/api/fernbedienung", "/api/status", "/api/status/strom", "/api/raum/neigung", "/api/raum/neigung/strom", "/api/apps", "/api/kiosk/auftraege", "/api/kiosk/ort", "/api/eingabe",
                           "/api/kiosk/domains", "/api/franzi/sichtbar", "/api/franzi", "/api/startseite", "/api/retro", "/api/retro/bereich",
                           "/api/wetter", "/api/meintag", "/api/meintag/tag"))
STILLE_PRAEFIXE = ("/bilder/", "/icons/", "/js/", "/css/", "/fonts/", "/hintergrund/", "/api/retro/bild", "/api/retro/abzeichen-bild")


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
    zeichnungen_stamm = None
    _frage = None           # v9: (Methode, Pfad, Aktion) der laufenden Anfrage, siehe profil_pruefen
    lan = False             # True = Eltern-Seite im Heimnetz
    server_version = "FernsehFranzi"
    sys_version = ""

    @property
    def zeichnungen(self):
        """v9: Bilder des aktiven Profils (erstes Profil: wie bisher der Ordner aus baue_server)."""
        ablage = self.hub.profile.ablage
        return self.zeichnungen_stamm if ablage.aktiv()["stamm"] else ablage.pfad("zeichnungen")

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
        self.profil_pruefen()                 # v9: Beim Übertragen kann das Profil gewechselt haben
        return daten

    # 8.0.142 (V3): eine geprüfte Stelle für Uploads statt sieben bzw. vier Kopien
    def lies_data_url(self, maximal, feld="daten", fehler="Das Bild kam nicht vollständig an.", pflicht=True):
        """JSON mit einer Datei als data-URL (Handy-Browser ohne Formular-Bibliothek) → (daten, bytes oder None).
        maximal = Höchstgröße der Datei; das JSON darf Base64-bedingt ein Drittel größer sein."""
        d = self.lies_json(grenze=maximal * 4 // 3 + 4096)
        roh = d.get(feld)
        if not roh and not pflicht:
            return d, None
        try:
            return d, base64.b64decode(str(roh or "").split(",", 1)[-1], validate=True)
        except (ValueError, binascii.Error):
            raise ValueError(fehler) from None

    def roh_laenge(self, maximal, fehler):
        """Länge eines rohen Körpers (ZIP, WAV, Sprachnachricht) - 413 mit Meldung, wenn leer oder zu groß."""
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            laenge = 0
        if not 0 < laenge <= maximal:
            raise Antwort(413, {"ok": False, "fehler": fehler})
        return laenge

    def lies_roh(self, maximal, fehler):
        roh = self.rfile.read(self.roh_laenge(maximal, fehler))
        self.profil_pruefen()
        return roh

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
            schema = "https" if getattr(self.server, "tls", False) else "http"     # 8.0.141
            return {"%s://%s:%d" % (schema, n, port) for n in eigene_hostnamen()}
        # 8.0.51: der eigene Ursprung (am Gerät immer 127.0.0.1:8765) - so laufen Tests parallel auf eigenen Ports
        return {"http://127.0.0.1:%d" % self.server.server_address[1]}

    def pruefe_post(self):
        """Fremde Herkunft (z. B. eine Webseite in Plex) wird immer abgewiesen."""
        origin = self.headers.get("Origin")
        if self._youtube_fenster_post(origin):
            return
        if origin is not None and origin not in self.eigener_ursprung():
            log.warning("Fremde Herkunft abgewiesen: %s %s", origin, self.path)
            raise Antwort(403, {"ok": False, "fehler": "Nicht erlaubt."})
        if not self.lan and self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False, "fehler": "Token fehlt."})

    def _youtube_fenster_post(self, origin):
        """v9: Das YouTube-Fenster läuft unter localhost (von der reinen IP verweigert YouTube viele Videos) und hat einen
        eigenen Schlüssel statt des Kiosk-Tokens. Beides zusammen gilt nur für diese eine Route."""
        return not self.lan and urlsplit(self.path).path == "/api/youtube/fenster" \
            and origin == "http://localhost:%d" % self.server.server_address[1] \
            and self.hub.yt_fenster.schluessel_gueltig(self.headers.get("X-FF-Token"))

    def eltern_pflicht(self):
        if not self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")):
            raise Antwort(401, {"ok": False, "fehler": "Bitte zuerst die PIN eingeben."})

    # ------------------------------------------------------------ 8.0.168: Ausprobieren (TV-Apps im Elternbereich)
    # „Ausprobieren“ setzt ein Cookie mit der Eltern-Sitzung. Damit beantwortet der Heimnetz-Server die Anfragen einer TV-App
    # wie der Fernseher selbst - so laufen die Apps unverändert (auch Bilder, Klänge, Medien per URL). Was das Kind betrifft
    # (Zeitkonto, Sterne, Highscores, Franzi, Nachrichten, Gerät), wird nur bestätigt, nicht ausgeführt; Werke (Lieder,
    # Aufnahmen, Bilder, Level) werden echt gespeichert.
    PROBE_COOKIE = "ff_probe"
    PROBE_WERKE = frozenset(("/api/zeichnung", "/api/huepfen/kind-level", "/api/huepfen/kind-level-loeschen", "/api/nachmalen/gemalt",
                             "/api/lieder/lied", "/api/lieder/lied-loeschen", "/api/lieder/aufnahme", "/api/lieder/aufnahme-aendern",
                             "/api/lieder/aufnahme-loeschen", "/api/lieder/aufnahmen-ordnen", "/api/lieder/song", "/api/lieder/song-loeschen",
                             "/api/lieder/soundboard", "/api/bass/bibliothek", "/api/musik/suche", "/api/projekte/neu", "/api/projekte/aendern", "/api/projekte/spur",
                             "/api/projekte/mischung", "/api/projekte/spur-aendern", "/api/projekte/ton-loeschen", "/api/projekte/zurueckholen",
                             "/api/projekte/leer-loeschen"))
    PROBE_GESPERRT = frozenset(("/api/status/strom", "/api/raum/neigung/strom", "/api/kiosk/auftraege",
                                "/api/post/bild", "/api/postfach/bild", "/api/meintag/plan"))                  # v9: Nachrichten des Kindes nie im Probelauf
    # nicht ausgeführte Änderungen antworten mit dem unveränderten Stand (die Apps lesen ihn aus der Antwort)
    PROBE_STAND = (("/api/franzi/", "/api/franzi"), ("/api/meintag/", "/api/meintag"), ("/api/wecker", "/api/wecker"),
                   ("/api/bass-abenteuer/", "/api/bass-abenteuer"), ("/api/ueben", "/api/ueben"), ("/api/einmessung", "/api/einmessung"),
                   ("/api/tablett", "/api/tablett"), ("/api/atelier/", "/api/atelier"), ("/api/tournee/", "/api/tournee"), ("/api/schatzkiste/", "/api/schatzkiste"), ("/api/fit/", "/api/fit"))
    PROBE_FEST = {"/api/abenteuer/geschafft": {"ok": True, "neu": [], "probe": True},
                  "/api/hilfe": {"ok": True, "gesendet": ["Probelauf"], "schon": False, "probe": True},
                  "/api/postfach/entwurf": {"ok": True, "entwurf": postfach_beispiel.ENTWURF, "probe": True},
                  "/api/postfach/senden": {"ok": True, "meldung": "Probelauf: Es geht nichts raus.", "probe": True}}

    # 9.0.8: Fernseher-Ansicht - hier erwartet die Seite echte Antworten; statt „ok“ kommt ein ehrlicher Satz
    PROBE_NEIN = {"/api/videothek/": "Nur zum Ansehen: Hier wird nichts ausgeliehen und kein Film gestartet.",
                  "/api/musikshop/": "Nur zum Ansehen: Hier wird nichts gekauft.", "/api/retroshop/": "Nur zum Ansehen: Hier wird nichts gekauft.", "/api/zeittausch": "Nur zum Ansehen: Hier wird nichts getauscht.",
                  "/api/kurzzeit": "Nur zum Ansehen: Der Timer läuft nur am Fernseher.",
                  "/api/hoerbuch/favorit": "Nur zum Ansehen: Hier wird nichts gemerkt.",
                  "/api/retro/start": "Nur zum Ansehen: Retro-Spiele starten nur am Fernseher.",
                  "/api/youtube/extern": "Nur zum Ansehen: Videos laufen nur am Fernseher."}
    PROBE_WACH = {"gesperrt": None, "wartung": None, "wecker": None, "routine": None, "sperrzeit": None, "still": False, "nachtruhe": False,
                  "nachthimmel": False, "schlafen": False, "running": False, "pause": False, "pause_rest": 0, "meldungen": [],
                  "meldung": {"nr": 0, "text": ""}, "eingang": {"neu": 0, "nachrichten": 0, "benachrichtigungen": 0}}

    def probe_token(self):
        for teil in (self.headers.get("Cookie") or "").split(";"):
            name, _, wert = teil.strip().partition("=")
            if name == self.PROBE_COOKIE:
                return wert
        return ""

    def probe_gueltig(self):
        t = self.probe_token()
        return bool(t) and self.hub.sitzung_gueltig(t)

    def eltern_oder_probe(self):
        return self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")) or self.probe_gueltig()

    def probe_start(self):
        self.eltern_pflicht()
        token = self.headers.get("X-FF-Eltern")
        self.sende(200, b'{"ok": true}', "application/json; charset=utf-8",
                   {"Set-Cookie": "%s=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=7200" % (self.PROBE_COOKIE, token)})

    def probe_ende(self):
        self.sende(200, b'{"ok": true}', "application/json; charset=utf-8",
                   {"Set-Cookie": "%s=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0" % self.PROBE_COOKIE})

    def probe(self, methode, pfad, abfrage):
        if pfad in self.PROBE_GESPERRT:
            raise Antwort(404, {"ok": False, "fehler": "Im Elternbereich nicht verfügbar."})
        if methode == "POST" and pfad not in self.PROBE_WERKE:
            laenge = int(self.headers.get("Content-Length") or 0)
            if 0 < laenge <= 8_000_000:
                self.rfile.read(laenge)                                  # Inhalt abholen, damit die Verbindung sauber bleibt
            if pfad in self.PROBE_FEST:
                return self.json(self.PROBE_FEST[pfad])
            nein = next((satz for vorn, satz in self.PROBE_NEIN.items() if pfad.startswith(vorn)), None)
            if nein:
                raise Antwort(409, {"ok": False, "fehler": nein, "probe": True})
            stand = next((ziel for vorn, ziel in self.PROBE_STAND if pfad.startswith(vorn)), None)
            if not stand:
                return self.json({"ok": True, "probe": True})
            methode, pfad, abfrage = "GET", stand, {}
        beispiel = postfach_beispiel.lesen(pfad, abfrage, self.hub.uhr()) if methode == "GET" else None
        if beispiel is not None:
            return self.json(beispiel)
        if pfad == "/api/status":
            return self.json(dict(self.hub.status(), **self.PROBE_WACH))
        if pfad == "/api/apps":                                          # 9.0.14: Ansehen geht für die Eltern auch in der Sperrzeit
            return self.json({"apps": [dict(k, frei=True, grund="", sperre="") if k.get("sperre") in ("nacht", "schule", "sperrzeit", "zeit") else k
                                       for k in self.hub.kacheln()]})
        if pfad == "/api/hoerbuch/datei" and abfrage.get("app") == ["archiv-video"]:
            raise Antwort(409, {"ok": False, "fehler": self.PROBE_NEIN["/api/videothek/"]})     # sonst liefe die Ausleihe des Kindes
        klasse = type(self)
        mix = klasse.__dict__.get("_probe_klasse")
        if mix is None:                                                  # Heimnetz-Handler + Methoden des Fernseher-Handlers
            mix = klasse._probe_klasse = type("Probe" + klasse.__name__, (klasse, KioskHandler), {})
            mix._probe_routen = KioskHandler.routen(self.hub)
        ziel = mix._probe_routen.get((methode, pfad))
        if ziel is None:
            raise Antwort(404, {"ok": False, "fehler": "Unbekannter Pfad."})
        self.__class__ = mix
        try:
            ziel(self, abfrage)
        finally:
            self.__class__ = klasse

    # ------------------------------------------------------------ Dateien
    def datei(self, relativ, ersetze_token=False, ansicht=False):
        wurzel = os.path.realpath(self.web_ordner)
        pfad = os.path.realpath(os.path.join(wurzel, relativ))
        if not pfad.startswith(wurzel + os.sep) or not os.path.isfile(pfad):
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        merkmal = self._merkmal(pfad, self.hub.token if ersetze_token else "ansicht" if ansicht else "")
        if self._unveraendert(merkmal, ersetze_token):
            return None
        with open(pfad, "rb") as f:
            inhalt = f.read()
        if ersetze_token:
            inhalt = inhalt.replace(b"__FF_TOKEN__", self.hub.token.encode())
        if pfad.endswith(os.sep + "index.html") and not ansicht and self.hub.startbild_zeigen():      # 9.3.2: nur beim ersten Laden nach dem Hochfahren
            inhalt = inhalt.replace(b"<html ", b'<html data-startbild="1" ', 1)
        if ansicht:                                                      # 9.0.8: Startseite im Elternbereich, ohne Schlüssel des Fernsehers
            inhalt = inhalt.replace(b"__FF_TOKEN__", b"").replace(b"<html ", b'<html data-ansicht="1" ', 1)
        typ = mimetypes.guess_type(pfad)[0] or "application/octet-stream"
        if typ.startswith("text/") or typ in ("application/javascript", "text/javascript"):
            typ += "; charset=utf-8"
        kopf = {"Content-Security-Policy":
                "default-src 'self'; img-src 'self' data: blob: https://i.ytimg.com https://i9.ytimg.com https://image.tmdb.org "   # blob: 4.2 (Bildschirmfoto, Zeichnungen)
                "https://coverartarchive.org https://archive.org https://*.archive.org; "     # Album-Cover in der Suche der Eltern
                "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; media-src 'self' blob:; "
                # v9: YouTube läuft nur noch im eigenen Fenster (yt-rahmen.html), nicht mehr auf der Startseite
                "script-src 'self'; frame-src 'none'"} if pfad.endswith(".html") else {}
        if pfad.endswith(os.sep + "yt-rahmen.html"):
            # 8.0.237: YouTube-Rahmen. Von „http://127.0.0.1“ (reine IP) verweigert YouTube viele Videos (Fehler 150), von
            # „http://localhost“ nicht. Die Seite läuft als eigenes Fenster und lässt sich nirgends einbetten.
            kopf["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data: https://i.ytimg.com; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' https://www.youtube.com https://s.ytimg.com; frame-src https://www.youtube-nocookie.com; "
                "connect-src 'self'; frame-ancestors 'none'")
            kopf["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if self.lan and (ansicht or relativ == "eltern.html"):           # 9.0.8: nur die Eltern-Seite zeigt die Fernseher-Ansicht, nur sich selbst
            alt = "frame-ancestors 'none'" if ansicht else "frame-src 'none'"
            kopf["Content-Security-Policy"] = kopf["Content-Security-Policy"].replace(alt, alt.replace("'none'", "'self'"))
        kopf["ETag"] = merkmal[0]
        if not ersetze_token:
            kopf["Last-Modified"] = merkmal[1]
        self.sende(200, inhalt, typ, kopf)

    # 8.0.142 (V5): statische Dateien mit ETag/Last-Modified - der Browser fragt weiter jedes Mal nach („no-cache“), bekommt
    # aber „304 Nicht geändert“ ohne Inhalt, solange die Datei gleich ist. Spart am Pi 3 das Lesen und Senden aller
    # Skripte bei jedem Laden der Startseite. Seiten mit eingesetztem Token tragen den Token im ETag (neu nach Neustart).
    @staticmethod
    def _merkmal(pfad, token=""):
        import email.utils
        import hashlib
        st = os.stat(pfad)
        etag = '"%x-%x%s"' % (st.st_mtime_ns, st.st_size, "-" + hashlib.sha256(token.encode()).hexdigest()[:10] if token else "")
        return etag, email.utils.formatdate(st.st_mtime, usegmt=True), int(st.st_mtime)

    def _unveraendert(self, merkmal, nur_etag=False):
        etag, geaendert, sekunden = merkmal
        frage_etag = self.headers.get("If-None-Match")
        if frage_etag is not None:
            treffer = etag in [t.strip() for t in frage_etag.split(",")] or frage_etag.strip() == "*"
        elif not nur_etag and self.headers.get("If-Modified-Since"):
            import email.utils
            try:
                seit = email.utils.parsedate_to_datetime(self.headers["If-Modified-Since"]).timestamp()
            except (TypeError, ValueError, IndexError, OverflowError):
                return False
            treffer = sekunden <= seit
        else:
            return False
        if not treffer:
            return False
        self.send_response(304)
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        return True

    # ------------------------------------------------------------ Verteiler
    @classmethod
    def routen_tabelle(cls):
        """8.0.142 (V2): Routen einmal je Server-Klasse (baue_server legt je Server eine an) statt bei jeder Anfrage
        rund 250 Lambdas neu - am Pi 3 spürbar bei der Status-Abfrage alle 2 s."""
        tabelle = cls.__dict__.get("_routen")
        if tabelle is None:
            tabelle = cls.routen(cls.hub)
            cls._routen = tabelle
        return tabelle

    @staticmethod
    def routen(h):
        return {}

    # ------------------------------------------------------------ Verteiler (Anfragen)
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self._verteile("GET")

    def do_POST(self):
        self._verteile("POST")

    def _verteile(self, methode):
        teile = urlsplit(self.path)
        pfad, abfrage = teile.path, parse_qs(teile.query)
        self._frage = None                                      # v9: für profil_pruefen (Verbindungen werden wiederverwendet)
        try:
            if self.lan and not self.host_erlaubt():
                raise Antwort(421, {"ok": False, "fehler": "Bitte die Adresse des Fernsehers benutzen."})
            if methode == "POST":
                self.pruefe_post()
            ziel = self.routen_tabelle().get((methode, pfad))
            if ziel is None and self.lan and pfad.startswith("/api/") and self.probe_gueltig():
                return self.probe(methode, pfad, abfrage)                     # 8.0.168: TV-App im Elternbereich ausprobieren
            if ziel is None:
                if methode == "GET" and not pfad.startswith("/api/"):
                    return self.statisch(pfad)
                raise Antwort(404, {"ok": False, "fehler": "Unbekannter Pfad."})
            aktion, marke = self.recht_pruefen(methode, pfad), self.hub.profile.marke
            ziel(self, abfrage)
            if methode == "POST" and (aktion in ("start_anfragen", "internet") or pfad == "/api/youtube/extern") \
                    and pfad != "/api/start" and marke != self.hub.profile.marke:
                self.hub.profile.zu_spaet()     # v9: während des Starts gewechselt (/api/start prüft Hub.starte selbst)
            if methode == "POST":
                self.hub.angestossen()          # 8.0.147: Änderung - der Status-Strom des Fernsehers rechnet sofort neu
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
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

    def recht_pruefen(self, methode, pfad):
        """v9: Jede Route geht hier durch rechte.py - auch neue, denn ohne Zuordnung ist sie verboten."""
        aktion = rechte.aktion_fuer(methode, pfad)
        eltern = aktion == "eltern_verwalten" and self.eltern_oder_probe()
        e = rechte.pruefe(self.hub.profile.recht(), aktion, eltern=eltern)
        if not e.erlaubt:
            if aktion != "eltern_verwalten":
                log.info("Nicht erlaubt: %s %s (%s).", methode, pfad, aktion)
            raise Antwort(401 if e.art == "eltern" else 403, {"ok": False, "fehler": e.grund, "recht": aktion})
        self._frage = (methode, pfad, aktion)
        self.profil_pruefen()
        return aktion

    def profil_pruefen(self):
        """v9: Eine Änderung trifft nur das Profil, für das die Seite geladen wurde - sonst 409. Verspätete Meldungen der alten
        Seite landen so nicht bei der nächsten Person. Vor der Route und noch einmal, wenn der Inhalt angekommen ist."""
        if not self._frage:
            return
        methode, pfad, aktion = self._frage
        p, gemeint = self.hub.profile, self.headers.get("X-FF-Profil")
        passt = rechte.profil_passt(methode, pfad, aktion, gemeint, p.ablage.aktiv_id, len(p.ablage.v["profile"]) > 1)
        if passt and aktion == "eltern_verwalten" and methode == "POST" and not pfad.startswith("/api/eltern/profil-"):
            passt = p.sitzung_passt(self.headers.get("X-FF-Eltern"))
        if not passt:
            log.info("Meldung für ein anderes Profil abgewiesen: %s (%s, aktiv ist %s).", pfad, gemeint or "ohne Angabe", p.ablage.aktiv_id)
            raise Antwort(409, {"ok": False, "fehler": "Inzwischen ist ein anderes Profil aktiv. Bitte die Seite neu laden.",
                                "anderes_profil": True, "aktiv": p.ablage.aktiv_id})

    def _ort(self):
        app = self.lies_json().get("app")
        if app is not None and not self.headers.get("X-FF-Profil") and len(self.hub.profile.ablage.v["profile"]) > 1:
            raise Antwort(409, {"ok": False, "fehler": "Die Meldung nennt kein Profil.", "anderes_profil": True,
                                "aktiv": self.hub.profile.ablage.aktiv_id})
        self.hub.ort(app)
        self.json({"ok": True})

    def _eltern_daten(self):
        self.eltern_pflicht()
        self.hub.profile.sitzung_merken(self.headers.get("X-FF-Eltern"))
        self.json(self.hub.eltern_daten())

    def _profil_wechseln(self):
        """Am Fernseher: ohne PIN nur, was rechte.darf_wechseln erlaubt. Eine falsche PIN zählt wie bei der Anmeldung."""
        d = self.lies_json()
        eltern, token = self.hub.sitzung_gueltig(self.headers.get("X-FF-Eltern")), None
        if not eltern and d.get("pin"):
            token, meldung = self.hub.eltern_anmelden(str(d["pin"]), quelle="tv", von=self.client_address[0])
            if token is None:
                raise Antwort(403, {"ok": False, "fehler": meldung, "braucht_pin": True})
        try:
            e = self.hub.profile.wechseln(str(d.get("id") or ""), eltern=eltern or token is not None)
        finally:
            if token:
                self.hub.abmelden(token)            # die PIN galt nur für diesen einen Wechsel
        self._profil_ergebnis(e)

    def _profil_ergebnis(self, e):
        if not e.erlaubt:
            raise Antwort(403, {"ok": False, "fehler": e.grund, "braucht_pin": e.art == "eltern"})
        self.json({"ok": True, "profil": self.hub.profile.fuer_status()})

    def _eltern_profil_wechseln(self):
        self.eltern_pflicht()
        self._profil_ergebnis(self.hub.profile.wechseln(str(self.lies_json().get("id") or ""), eltern=True, grund="Eltern"))

    # ------------------------------------------------------------ Eltern (beide Server)
    @staticmethod
    def eltern_routen(h):
        """Routen der Eltern-Seite (Fernseher und Heimnetz). 8.0.142 (V2): einmal je Server-Klasse gebaut (routen_tabelle),
        jede Route bekommt den Handler s und die Abfrage q."""
        return {
            ("POST", "/api/eltern/anmelden"): lambda s, q: s._anmelden(),
            ("POST", "/api/eltern/abmelden"): lambda s, q: (h.abmelden(s.headers.get("X-FF-Eltern")),
                                                       s.json({"ok": True})),
            ("POST", "/api/eltern/pin"): lambda s, q: s._pin(),
            ("GET", "/api/eltern/daten"): lambda s, q: s._eltern_daten(),
            # v9: Personen-Profile (P1). Wechseln betrifft das Gerät, alles andere nur das genannte Profil.
            ("GET", "/api/eltern/profile"): lambda s, q: (s.eltern_pflicht(), s.json(h.profile.fuer_eltern())),
            ("POST", "/api/eltern/profil-anlegen"): lambda s, q: s._eltern_ergebnis(h.profile.anlegen),
            ("POST", "/api/eltern/profil-aendern"): lambda s, q: s._eltern_ergebnis(h.profile.aendern),
            ("POST", "/api/eltern/profil-loeschen"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.profile.loeschen(str(d.get("id") or ""))),
            ("POST", "/api/eltern/profil-geraet"): lambda s, q: s._eltern_ergebnis(h.profile.geraet),
            ("POST", "/api/eltern/profil-wechseln"): lambda s, q: s._eltern_profil_wechseln(),
            ("POST", "/api/eltern/probe-start"): lambda s, q: s.probe_start(),          # 8.0.168: Ausprobieren
            ("POST", "/api/eltern/probe-ende"): lambda s, q: s.probe_ende(),
            ("POST", "/api/eltern/einstellungen"): lambda s, q: s._eltern(
                lambda d: h.einstellungen_aendern(d.get("einstellungen"))),
            ("POST", "/api/eltern/apps"): lambda s, q: s._eltern(lambda d: h.katalog_aendern(d.get("apps"))),
            ("POST", "/api/eltern/gutscheine"): lambda s, q: s._gutscheine_neu(),
            ("POST", "/api/eltern/sticker-vergeben"): lambda s, q: s._eltern(
                lambda d: h.familie.sticker(str(d.get("id", ""))) or None),
            ("POST", "/api/eltern/youtube-eintrag"): lambda s, q: s._youtube_eintrag(),
            ("GET", "/api/eltern/statistik"): lambda s, q: (s.eltern_pflicht(), s.json(h.statistik())),
            ("GET", "/api/eltern/lernen"): lambda s, q: (s.eltern_pflicht(), s.json(h.lernort.fuer_eltern())),                    # v9: Lernort
            ("POST", "/api/eltern/lernen"): lambda s, q: s._eltern_ergebnis(h.lernort.eltern_aendern),
            ("GET", "/api/eltern/lernen/urkunde"): lambda s, q: (s.eltern_pflicht(), s.json(h.lernort.urkunde(q.get("sid", [""])[0]))),
            ("GET", "/api/eltern/datenseite"): lambda s, q: (s.eltern_pflicht(), s.json(datenseite_mod.stand(h))),      # v9 P15
            ("GET", "/api/eltern/hardware"): lambda s, q: (s.eltern_pflicht(), s.json(h.hardware())),          # 8.0.186
            ("GET", "/api/eltern/fernbedienung"): lambda s, q: (s.eltern_pflicht(), s.json(h.fernbedienung_anzeige())),   # 8.0.312
            ("GET", "/api/eltern/drucken"): lambda s, q: (s.eltern_pflicht(), s.json(h.druckstelle.fuer_eltern())),   # 9.0.4
            ("GET", "/api/eltern/druck-bild"): lambda s, q: (s.eltern_pflicht(), s._druck_bild(q.get("nr", [""])[0])),
            ("POST", "/api/eltern/druck-bitte"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"bitte": h.druckstelle.entscheiden(d.get("nr"), d.get("ja") is True, von={"name": "Elternbereich"})}),
            ("GET", "/api/eltern/drucker-suche"): lambda s, q: (s.eltern_pflicht(), s._drucker(lambda: {"drucker": drucken_mod.suche()})),
            ("POST", "/api/eltern/drucker-pruefen"): lambda s, q: (s.eltern_pflicht(), s._drucker(s._drucker_pruefen)),
            ("POST", "/api/eltern/druck-probe"): lambda s, q: (s.eltern_pflicht(), s._drucker(s._druck_probe)),
            ("GET", "/api/eltern/tablett"): lambda s, q: (s.eltern_pflicht(), s.json(h.tablett_anzeige())),       # 9.0.4
            ("POST", "/api/eltern/tablett"): lambda s, q: s._eltern_ergebnis(lambda d: {"tablett": h.tablett_aendern(d, eltern=True)}),
            ("POST", "/api/eltern/fernbedienung/zuruecksetzen"): lambda s, q: s._eltern(lambda d: h.fernbedienung_zuruecksetzen()),
            ("GET", "/api/eltern/bildschirm"): lambda s, q: s._bildschirm(),
            ("GET", "/api/eltern/sicherung"): lambda s, q: s._sicherung(q.get("bilder", ["1"])[0] != "0"),
            ("GET", "/api/eltern/scraper"): lambda s, q: (s.eltern_pflicht(), s.json(h.scraper_status())),
            ("GET", "/api/eltern/retro"): lambda s, q: (s.eltern_pflicht(), s.json(h.retro_welt.eltern())),           # 8.1
            ("POST", "/api/eltern/retro/neu"): lambda s, q: s._eltern_ergebnis(lambda d: h.retro_welt.neu_suchen(eltern=True)),        # 9.1.2
            ("GET", "/api/eltern/schatzkiste"): lambda s, q: (s.eltern_pflicht(), s.json(h.schatzkiste.eltern())),                 # 9.3
            ("POST", "/api/eltern/schatzkiste"): lambda s, q: s._eltern_ergebnis(h.schatzkiste.eltern_aendern),
            ("GET", "/api/eltern/andenken"): lambda s, q: (s.eltern_pflicht(), s.json(dict(h.abenteuer.sammlung(alles=True), abzeichen=h.retro_welt.abzeichen.letzte()))),      # 9.3
            ("GET", "/api/eltern/retro/abzeichen"): lambda s, q: (s.eltern_pflicht(), s.json(h.retro_welt.abzeichen.eltern())),     # 9.1.2
            ("POST", "/api/eltern/retro/abzeichen"): lambda s, q: s._eltern_ergebnis(h.retro_welt.abzeichen.aendern),
            ("POST", "/api/eltern/retro"): lambda s, q: s._eltern_ergebnis(lambda d: {"einstellungen": h.retro_welt.eltern_speichern(d)}),
            ("POST", "/api/eltern/scraper"): lambda s, q: s._eltern(lambda d: h.scraper_starten()),
            ("GET", "/api/eltern/bluetooth"): lambda s, q: s._bluetooth_liste(),
            ("POST", "/api/eltern/bluetooth"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.bluetooth_aktion(str(d.get("aktion", "")), str(d.get("mac", "")))),
            ("POST", "/api/eltern/sicherung-einspielen"): lambda s, q: s._sicherung_einspielen(),
            ("GET", "/api/eltern/wecker-toene"): lambda s, q: (s.eltern_pflicht(), s.json({"toene": h.wecker_toene()})),
            ("GET", "/api/eltern/programme"): lambda s, q: (s.eltern_pflicht(), s.json({"programme": h.system.programme()})),   # 8.0.11
            ("POST", "/api/eltern/gutschein-loeschen"): lambda s, q: s._eltern(
                lambda d: h.gutscheine.loeschen(str(d.get("code", "")))),
            # 5.0: Wetter-Ort suchen, Klassenkiste jetzt abrufen
            ("GET", "/api/eltern/wetter/orte"): lambda s, q: (s.eltern_pflicht(),
                                                            s.json({"orte": wetter_mod.orte_suchen(q.get("q", [""])[0])})),
            ("POST", "/api/eltern/schule/abrufen"): lambda s, q: s._eltern_ergebnis(lambda d: h.schule.jetzt_holen()),
            ("POST", "/api/eltern/ferien-eintragen"): lambda s, q: s._eltern_ergebnis(lambda d: h.ferien_eintragen(
                str(d.get("land", "")), d.get("feiertage") is not False, d.get("auto") is True)),
            ("POST", "/api/eltern/bonus"): lambda s, q: s._eltern(lambda d: h.bonus(_bonus_art(d), _bonus_topf(d))),   # 8.1: topf
            ("GET", "/api/eltern/vereinbarung"): lambda s, q: (s.eltern_pflicht(), s.json({"vereinbarung": h.vereinbarung_stand("eltern")})),   # v9
            ("POST", "/api/eltern/vereinbarung"): lambda s, q: s._eltern_ergebnis(lambda d: {"vereinbarung": h.vereinbarung_handeln("eltern", d)}),
            ("POST", "/api/eltern/wochenkonto"): lambda s, q: s._eltern_ergebnis(lambda d: {"wochenkonto": h.wochenkonto_setzen(d)}),   # v9
            ("POST", "/api/eltern/sperr-ausnahmen-aufraeumen"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.sperr_ausnahmen_aufraeumen()),                                                         # 8.1
            ("POST", "/api/eltern/sperre"): lambda s, q: s._eltern(
                lambda d: h.entsperren() if d.get("frei") else h.sperren(d.get("text", ""))),
            # 5.2: Klang-Archiv - Datei zum Probehören (ohne Anmeldung: sie ist für alle gleich) und Probe am Fernseher
            ("GET", "/api/klang"): lambda s, q: s._klang(q.get("id", [""])[0]),
            # 8.0.263: eigene Englisch-Wörter mit Piper gesprochen (Liste + Datei, ohne Anmeldung wie die eingebauten)
            ("GET", "/api/englisch-ton-liste"): lambda s, q: s.json(h.englisch_ton_liste()),
            ("GET", "/api/englisch-ton"): lambda s, q: s._englisch_ton(q.get("name", [""])[0]),
            ("GET", "/api/sticker-bild"): lambda s, q: s._sticker_bild(q.get("id", [""])[0]),                # 8.0.279
            ("GET", "/api/band-song-audio"): lambda s, q: s._band_song_audio(q.get("id", [""])[0]),          # 8.0.281
            ("POST", "/api/eltern/band-song"): lambda s, q: s._roh_hochladen(h.band_songs_ordner(), band_songs_mod.MAX_BYTES,
                lambda pfad: (lambda neu: {"song": neu[0], "songs": neu})(
                    h.band_songs_anlegen({k: q.get(k, [""])[0] for k in ("titel", "linie", "tempo", "start", "einsaetze", "spass")}, pfad))),
            ("GET", "/api/eltern/news"): lambda s, q: (s.eltern_pflicht(), s.json(h.news.stand())),                # v10
            ("POST", "/api/eltern/news-pruefen"): lambda s, q: s._eltern_ergebnis(lambda d: {"ergebnis": h.news.pruefe_quelle(d.get("adresse"))}),
            ("GET", "/api/eltern/band-songs"): lambda s, q: (s.eltern_pflicht(), s.json(h.band_songs_eltern())),
            ("GET", "/api/eltern/sprache"): lambda s, q: (s.eltern_pflicht(), s.json(h.hoeren_stand())),          # 8.0.286
            ("GET", "/api/eltern/stimme-probe"): lambda s, q: (s.eltern_pflicht(), s._stimme(stimme_mod.PROBE)),   # 8.0.303
            ("GET", "/api/eltern/kalender"): lambda s, q: (s.eltern_pflicht(), s.json(h.kalender_eltern())),        # 8.0.289
            # 8.0.296: Kreatives des Kindes - Liederbuch und Auftritte (lesen, anhören, löschen)
            ("GET", "/api/eltern/kreativ"): lambda s, q: (s.eltern_pflicht(), s.json(h.kreativ_eltern())),
            ("GET", "/api/eltern/auftritt-audio"): lambda s, q: (s.eltern_pflicht(), s._auftritt_audio(q.get("id", [""])[0])),
            ("POST", "/api/eltern/auftritt-loeschen"): lambda s, q: s._eltern(lambda d: h.auftritt_loeschen(d.get("id")) or True),
            ("POST", "/api/eltern/liederbuch-loeschen"): lambda s, q: s._eltern(lambda d: h.liederbuch_loeschen(d.get("id")) or True),
            # 8.1: Meine Musik - alles, was das Kind gemacht hat, und seine Löschen-Bitten (ja = löschen)
            ("GET", "/api/eltern/musik-datei"): lambda s, q: (s.eltern_pflicht(), s._datei_senden(*h.tonstudio.eltern_datei({k: v[0] for k, v in q.items()}))),
            ("GET", "/api/eltern/meine-musik"): lambda s, q: (s.eltern_pflicht(), s.json(h.meine_musik_eltern())),
            ("POST", "/api/eltern/meine-musik-bitte"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"bitte": h.meine_musik_entscheiden(d.get("nr"), d.get("ja") is True, von={"name": "Elternbereich"})}),
            ("POST", "/api/eltern/kalender"): lambda s, q: s._eltern_ergebnis(lambda d: {"eintrag": h.kalender_eltern_speichern(d)}),
            ("POST", "/api/eltern/kalender-loeschen"): lambda s, q: s._eltern(lambda d: h.kalender_eltern_loeschen(d.get("id")) or True),
            # 8.0.304: E-Mail fürs Kind - Konto, Kontakte, ganzes Postfach, Freigaben
            ("GET", "/api/eltern/schlaf"): lambda s, q: (s.eltern_pflicht(), s.json(h.medienarchiv.schlaf_protokoll())),   # 8.1
            ("GET", "/api/eltern/post"): lambda s, q: (s.eltern_pflicht(), s.json(h.briefkasten.post_eltern())),
            ("GET", "/api/eltern/post-bild"): lambda s, q: (s.eltern_pflicht(), s._post_bild(h.briefkasten.bild_eltern(q.get("datei", [""])[0]))),
            ("POST", "/api/eltern/post-konto"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": post_mod.konto_speichern(h.ordner, d.get("konto"))}),
            ("POST", "/api/eltern/post-test"): lambda s, q: s._eltern_ergebnis(lambda d: {"ergebnis": post_mod.verbindung_testen(h.ordner)}),
            ("POST", "/api/eltern/post-abrufen"): lambda s, q: s._eltern_ergebnis(lambda d: {"neu": len(s._post_abrufen())}),
            ("POST", "/api/eltern/post-kontakt"): lambda s, q: s._eltern_ergebnis(lambda d: {"kontakt": post_mod.kontakt_speichern(h.ordner, d)}),
            ("POST", "/api/eltern/post-kontakt-loeschen"): lambda s, q: s._eltern(lambda d: post_mod.kontakt_loeschen(h.ordner, str(d.get("id"))) or True),
            ("POST", "/api/eltern/post-senden"): lambda s, q: s._eltern_ergebnis(lambda d: {"nachricht": h.post_freigeben(
                str(d.get("id")), d.get("text") if isinstance(d.get("text"), str) else None, bool(d.get("ohne_bild")),
                d.get("betreff") if isinstance(d.get("betreff"), str) else None, kontakt=d["kontakt"] if isinstance(d.get("kontakt"), dict) else None)}),
            ("POST", "/api/eltern/post-ablehnen"): lambda s, q: s._eltern(lambda d: h.post_ablehnen(
                str(d.get("id")), grund=str(d.get("grund") or ""), sperren=d.get("sperren") is True) and True),
            ("POST", "/api/eltern/post-entsperren"): lambda s, q: s._eltern(lambda d: post_mod.adresse_entsperren(h.ordner, d.get("adresse")) or True),
            # v9 (P18): das Postfach je Person
            ("GET", "/api/eltern/mein-plan"): lambda s, q: (s.eltern_pflicht(), s.json(h.mein_plan.fuer_eltern())),   # nur Freigegebenes
            ("GET", "/api/eltern/postfach"): lambda s, q: (s.eltern_pflicht(), s.json(h.briefkasten.fuer_eltern(
                q.get("person", [""])[0] or None, q.get("suche", [""])[0][:60]))),
            ("GET", "/api/eltern/postfach-faden"): lambda s, q: (s.eltern_pflicht(), s.json(h.briefkasten.faden(
                q.get("id", [""])[0], q.get("person", [""])[0] or None, eltern=True))),
            ("POST", "/api/eltern/postfach-gelesen"): lambda s, q: s._eltern(lambda d: h.briefkasten.eltern_gelesen(d.get("person"), str(d.get("id"))) or True),
            ("POST", "/api/eltern/postfach-nachricht"): lambda s, q: s._eltern_ergebnis(lambda d: {"an": h.briefkasten.eltern_schreiben(
                d.get("personen"), d.get("text"), d.get("betreff") or "", d.get("von"), str(d.get("faden") or ""))}),
            ("POST", "/api/eltern/postfach-umfrage"): lambda s, q: s._eltern_ergebnis(lambda d: {"an": h.briefkasten.eltern_umfrage(
                d.get("personen"), d.get("frage"), d.get("optionen"), {"name": str(d["name"])[:30]} if d.get("name") else None)}),
            ("POST", "/api/eltern/postfach-regeln"): lambda s, q: s._eltern_ergebnis(lambda d: {"regeln": h.briefkasten.regeln_setzen(
                d.get("person"), d.get("freigabe"), d.get("einsicht"))}),
            ("POST", "/api/eltern/post-absender"): lambda s, q: s._eltern_ergebnis(lambda d: {"kontakt": h.post_absender_freigeben(
                str(d.get("id")), str(d.get("name") or "") or None)}),
            ("POST", "/api/eltern/post-loeschen"): lambda s, q: s._eltern(lambda d: post_mod.nachricht_loeschen(h.ordner, str(d.get("id"))) or True),
            ("POST", "/api/eltern/band-song-aendern"): lambda s, q: s._eltern_ergebnis(lambda d: {"song": h.band_song_aendern(d.get("id"), d)}),
            ("POST", "/api/eltern/band-songs-schalten"): lambda s, q: s._eltern_ergebnis(h.band_songs_schalten),                       # 9.3
            ("POST", "/api/eltern/band-song-loeschen"): lambda s, q: s._eltern(lambda d: h.band_song_loeschen(d.get("id")) or True),
            ("POST", "/api/eltern/sticker-bild"): lambda s, q: s._sticker_bild_hochladen(),
            ("POST", "/api/eltern/sticker-bild-loeschen"): lambda s, q: s._eltern(lambda d: h.familie.sticker_bild_loeschen(d.get("id")) or True),
            # 6.9.42: eigene Hintergründe (Bild ohne Anmeldung - der Fernseher zeigt es; hochladen nur mit PIN)
            ("GET", "/api/hintergrund"): lambda s, q: s._hintergrund(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/hintergrund"): lambda s, q: s._hintergrund_hochladen(),
            ("POST", "/api/eltern/hintergrund-loeschen"): lambda s, q: s._eltern(lambda d: h.hintergrund_loeschen(d.get("datei"))),
            ("GET", "/api/eltern/hintergrund-ordner"): lambda s, q: (s.eltern_pflicht(), s.json({"bilder": h.hintergrund_ordner_liste()})),
            ("POST", "/api/eltern/hintergrund-aus-ordner"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"datei": h.hintergrund_aus_ordner(str(d.get("pfad", "")))}),
            # 8.0.70: Sterne-Liste (verdient/ausgegeben) und Zurücknehmen erschummelter Sterne
            ("GET", "/api/eltern/sterne"): lambda s, q: (s.eltern_pflicht(), s.json(h.sterne_liste())),
            ("GET", "/api/eltern/franzi-laerm"): lambda s, q: (s.eltern_pflicht(), s.json({"naechte": h.franzi_laerm_liste()})),   # 8.0.123
            ("POST", "/api/eltern/sterne-zuruecknehmen"): lambda s, q: s._eltern_ergebnis(lambda d: h.sterne_zuruecknehmen(d.get("nr"))),
            # 8.0.66: eigene Ausmalbilder (Liste und Bild ohne Anmeldung - der Fernseher zeigt sie; hochladen nur mit PIN)
            ("GET", "/api/ausmalbilder"): lambda s, q: s.json({"bilder": s._ausmalbilder()}),
            ("GET", "/api/ausmalbild"): lambda s, q: s._ausmalbild(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/ausmalbild"): lambda s, q: s._ausmalbild_hochladen(),
            ("POST", "/api/eltern/ausmalbild-loeschen"): lambda s, q: s._eltern(lambda d: h.ausmalbild_loeschen(d.get("datei"))),
            ("GET", "/api/huepfen/level"): lambda s, q: s.json({"level": h.huepfen_level_tv()}),                  # 8.0.104
            ("POST", "/api/eltern/huepfen-kind-bauen"): lambda s, q: s._eltern_ergebnis(lambda d: h.huepfen_kind_bauen(bool(d.get("darf")))),   # 8.0.138
            # 8.0.125: Kachel-Sets - Liste und Bilder ohne Anmeldung (das Spiel zeigt sie), Ändern nur mit PIN
            ("GET", "/api/huepfen/sets"): lambda s, q: s.json(dict(h.huepfen_sets_tv(), texturen=s._huepfen_texturen_eigen(),
                                                                  streifen={p[15:-4]: n for p, n in h.bildplatz_bilder().items()},   # 8.0.158
                                                                  eigene_pix=s._huepfen_texturen_eigen(alle=True))),
            ("GET", "/api/huepfen/set-bild"): lambda s, q: s._huepfen_set_bild(q.get("set", [""])[0], q.get("datei", [""])[0]),
            ("GET", "/api/eltern/huepfen-sets"): lambda s, q: (s.eltern_pflicht(), s.json({
                "sets": h.huepfen_sets(), "level_info": h.huepfen_level_info(),
                "rollen": [[r, t, g] for r, (t, g) in hsets_mod.ROLLEN.items()]})),
            ("POST", "/api/eltern/huepfen-set"): lambda s, q: s._huepfen_set_hochladen(q.get("name", [""])[0]),
            ("POST", "/api/eltern/huepfen-set-aendern"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"set": h.huepfen_set_aendern(d.get("id"), d.get("rollen"), d.get("himmel"), d.get("name"), d.get("bilder"))}),
            ("POST", "/api/eltern/huepfen-set-leer"): lambda s, q: s._eltern_ergebnis(lambda d: {"set": h.huepfen_set_leer(d.get("name"))}),   # 8.0.139
            ("POST", "/api/eltern/huepfen-set-rollenbild"): lambda s, q: s._huepfen_set_rollenbild(),
            ("POST", "/api/eltern/huepfen-set-loeschen"): lambda s, q: s._eltern(lambda d: h.huepfen_set_loeschen(d.get("id"))),
            ("POST", "/api/eltern/huepfen-level-set"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"level_info": h.huepfen_level_set(d.get("level"), d.get("set"))}),
            # 8.0.118: Kachel-Baukasten (Bilder ohne Anmeldung - sie stehen im Spiel; Ändern nur mit PIN)
            # 8.0.129: Lied-Bastler - Eltern sehen Lieder und Aufnahmen (Aufnahmen nur mit Anmeldung)
            ("GET", "/api/eltern/lieder"): lambda s, q: (s.eltern_pflicht(), s.json(h.lieder_stand_eltern())),
            ("GET", "/api/eltern/bass-abenteuer"): lambda s, q: (s.eltern_pflicht(), s.json(h.bass_abenteuer_eltern())),   # 8.0.176
            ("GET", "/api/eltern/bass-linien"): lambda s, q: (s.eltern_pflicht(), s.json(h.bass_linien_eltern())),         # 8.0.192
            ("POST", "/api/eltern/aufnahmen-grenze"): lambda s, q: s._eltern_ergebnis(lambda d: h.aufnahmen_grenze_setzen(d.get("anzahl"))),   # 8.0.168
            # 8.0.156: Sound-Archiv (Upload roh mit ?name=&kategorie=)
            ("POST", "/api/eltern/klang-archiv"): lambda s, q: (s.eltern_pflicht(), s.json({"ok": True, "klang": h.klang_archiv_speichern(
                s.lies_roh(lieder_mod.ARCHIV_MAX_BYTES, "Die Datei ist leer oder zu groß (höchstens 4 MB)."),
                q.get("name", [""])[0], q.get("kategorie", [""])[0])})),
            ("POST", "/api/eltern/klang-archiv-aendern"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"klang": h.klang_archiv_aendern(d.get("id"), d.get("name"), d.get("kategorie"), d.get("an"))}),
            ("POST", "/api/eltern/klang-archiv-loeschen"): lambda s, q: s._eltern(lambda d: h.klang_archiv_loeschen(d.get("id"))),
            ("GET", "/api/eltern/klang-archiv"): lambda s, q: (s.eltern_pflicht(), s._klang_senden(*h.klang_archiv_pfad(q.get("id", [""])[0], False))),
            ("GET", "/api/eltern/lied-aufnahme"): lambda s, q: (s.eltern_pflicht(), s._wav_senden(h.lied_aufnahme_pfad(q.get("id", [""])[0]))),
            ("POST", "/api/eltern/lied-loeschen"): lambda s, q: s._eltern(lambda d: h.lied_loeschen(d.get("id"))),
            ("POST", "/api/eltern/lied-aufnahme-loeschen"): lambda s, q: s._eltern(lambda d: h.lied_aufnahme_loeschen(d.get("id"))),
            ("POST", "/api/eltern/lied-aufnahme-name"): lambda s, q: s._eltern_ergebnis(lambda d: {"aufnahme": h.lied_aufnahme_umbenennen(d.get("id"), d.get("name"))}),
            # 8.0.127: Spielfiguren
            ("GET", "/api/huepfen/figuren"): lambda s, q: s.json(h.huepfen_figuren_tv()),
            ("GET", "/api/huepfen/figur-bild"): lambda s, q: s._bild_senden(h.huepfen_figur_bild(q.get("figur", [""])[0], q.get("datei", [""])[0])),
            ("GET", "/api/eltern/huepfen-figuren"): lambda s, q: (s.eltern_pflicht(), s.json(dict(h.huepfen_figur_wahl(),
                figuren=h.huepfen_figuren(), posen=[[p, t] for p, t in hfig_mod.POSEN.items()]))),
            ("POST", "/api/eltern/huepfen-figur"): lambda s, q: s._roh_hochladen(h.huepfen_figur_wurzel(), hfig_mod.ZIP_MAX,
                lambda pfad: (lambda alle: {"figur": alle[0], "figuren": alle})(h.huepfen_figur_anlegen(q.get("name", [""])[0], pfad))),
            ("POST", "/api/eltern/huepfen-figur-aendern"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"figur": h.huepfen_figur_aendern(d.get("id"), d.get("posen"), d.get("name"), d.get("groesse"))}),
            ("POST", "/api/eltern/huepfen-figur-loeschen"): lambda s, q: s._eltern(lambda d: h.huepfen_figur_loeschen(d.get("id"))),
            ("GET", "/api/eltern/huepfen-gegner"): lambda s, q: (s.eltern_pflicht(), s.json({"groessen": h.huepfen_gegner_groessen()})),   # 8.0.163
            ("POST", "/api/eltern/huepfen-gegner"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"groessen": h.huepfen_gegner_groesse(d.get("name"), d.get("faktor"))}),
            ("POST", "/api/eltern/huepfen-figur-wahl"): lambda s, q: s._eltern_ergebnis(lambda d: h.huepfen_figur_waehlen(d.get("aktiv"), d.get("kind_waehlt"))),
            ("GET", "/api/huepfen/kachel"): lambda s, q: s._huepfen_kachel_bild(q.get("id", [""])[0]),
            ("GET", "/api/eltern/huepfen-kacheln"): lambda s, q: (s.eltern_pflicht(), s.json({
                "kacheln": h.huepfen_kacheln(), "arten": [[a, z, t] for a, (z, t) in huepfen_mod.ARTEN.items()],
                "farben": [["#%02x%02x%02x" % f, z, n, w] for f, z, n, w in huepfen_mod.FARBEN]})),
            ("POST", "/api/eltern/huepfen-kachel"): lambda s, q: s._huepfen_kachel(),
            ("POST", "/api/eltern/huepfen-kachel-loeschen"): lambda s, q: s._eltern(lambda d: h.huepfen_kachel_loeschen(str(d.get("id", "")))),
            ("GET", "/api/eltern/huepfen-level"): lambda s, q: (s.eltern_pflicht(), s.json({"level": h.huepfen_level_liste(), "kind_darf": h.huepfen_kind_darf()})),
            ("POST", "/api/eltern/huepfen-level"): lambda s, q: s._huepfen_hochladen(),
            ("GET", "/api/eltern/huepfen-level-bild"): lambda s, q: s._huepfen_bild(q.get("datei", [""])[0]),
            ("POST", "/api/eltern/huepfen-level-loeschen"): lambda s, q: s._eltern(lambda d: h.huepfen_level_loeschen(d.get("datei"))),
            ("POST", "/api/eltern/huepfen-highscores-loeschen"): lambda s, q: s._eltern(lambda d: h.huepfen_highscores_loeschen(str(d.get("level") or ""))),   # 8.0.151
            # 8.0.126: Level-Editor
            ("GET", "/api/eltern/huepfen-level-editor"): lambda s, q: (s.eltern_pflicht(), s.json(h.huepfen_level_editor_laden(q.get("datei", [""])[0]))),
            ("POST", "/api/eltern/huepfen-level-editor"): lambda s, q: s._huepfen_editor_speichern(),
            ("POST", "/api/eltern/huepfen-level-kopieren"): lambda s, q: s._eltern_ergebnis(lambda d: h.huepfen_level_kopieren(d.get("datei"))),
            ("POST", "/api/eltern/huepfen-level-verschieben"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.huepfen_level_verschieben(d.get("datei"), d.get("richtung"))),
            ("POST", "/api/eltern/huepfen-level-aktiv"): lambda s, q: s._eltern(lambda d: h.huepfen_level_aktiv(d.get("datei"), bool(d.get("an")))),
            # 6.9.52: Bild-Plätze
            ("POST", "/api/eltern/bildplatz"): lambda s, q: s._bildplatz_hochladen(),
            ("GET", "/api/eltern/huepfen-vorlagen.zip"): lambda s, q: (s.eltern_pflicht(), s._huepfen_vorlagen_zip()),   # 8.0.136
            ("GET", "/api/spielbilder"): lambda s, q: s.json({"bilder": h.spielbilder(q.get("spiel", [""])[0])}),   # Spiel-Grafiken
            ("GET", "/api/eltern/spiel-vorlagen.zip"): lambda s, q: (s.eltern_pflicht(), s._spiel_vorlagen_zip(q.get("spiel", [""])[0])),   # 8.0.148
            ("GET", "/api/eltern/bildersatz"): lambda s, q: (s.eltern_pflicht(), s.json(h.bildersatz.fuer_eltern())),   # v9 P13
            ("GET", "/api/eltern/bildersatz-vorlage.zip"): lambda s, q: (s.eltern_pflicht(), s._bildersatz_vorlage()),
            ("POST", "/api/eltern/bildersatz"): lambda s, q: s._roh_hochladen(h.bildersatz.eigene_wurzel, bildersatz_mod.ZIP_MAX,
                lambda pfad: h.bildersatz.anlegen(q.get("name", [""])[0], pfad)),
            ("POST", "/api/eltern/bildersatz-waehlen"): lambda s, q: s._eltern_ergebnis(lambda d: h.bildersatz.waehlen(d.get("id"))),
            ("POST", "/api/eltern/bildersatz-loeschen"): lambda s, q: s._eltern_ergebnis(lambda d: h.bildersatz.loeschen(d.get("id"))),
            ("POST", "/api/eltern/bildplatz-bilder"): lambda s, q: s._eltern_ergebnis(                     # 8.0.158: Bilder im Streifen
                lambda d: h.bildplatz_bilder_aendern(str(d.get("platz", "")), d.get("bilder"))),
            ("POST", "/api/eltern/bildplatz-zuruecksetzen"): lambda s, q: s._eltern(lambda d: h.bildplatz_zuruecksetzen(str(d.get("platz", "")))),
            ("GET", "/api/eltern/archiv"): lambda s, q: (s.eltern_pflicht(), s.json(h.archiv_inhalt(q.get("art", [""])[0]))),
            ("GET", "/api/eltern/klaenge-eigen"): lambda s, q: (s.eltern_pflicht(),
                                                              s.json({"klaenge": h.klaenge_eigen(q.get("art", [""])[0] or None)})),
            ("POST", "/api/eltern/update-pruefen"): lambda s, q: s._eltern_ergebnis(lambda d: h.update_pruefen(warten=True)),   # 8.0.29
            ("POST", "/api/eltern/nachrichten-mehr"): lambda s, q: s._eltern_ergebnis(lambda d: dict(zip(("gesendet", "grenze"),    # 8.0.26
                h.telegram.mehr_nachrichten(int(d.get("anzahl") or 20))))),
            ("POST", "/api/eltern/metadaten"): lambda s, q: s._eltern_ergebnis(lambda d: h.metadaten_holen(str(d.get("art") or ""), d.get("neu") is True)),   # 8.0.25
            ("GET", "/api/eltern/metadaten"): lambda s, q: (s.eltern_pflicht(), s.json(h.metadaten_stand())),
            ("GET", "/api/eltern/franzi-jetzt"): lambda s, q: (s.eltern_pflicht(), s.json(h.franzi_jetzt())),        # 8.0.59
            ("GET", "/api/eltern/metadaten-filme"): lambda s, q: (s.eltern_pflicht(), s.json({"filme": h.metadaten_filme_liste()})),   # 8.0.45
            ("POST", "/api/eltern/metadaten-suche"): lambda s, q: s._eltern_ergebnis(lambda d: {"treffer": h.metadaten_suche(d.get("text"))}),
            ("POST", "/api/eltern/metadaten-waehlen"): lambda s, q: s._eltern_ergebnis(lambda d: h.metadaten_waehlen(str(d.get("pfad") or ""), d.get("id"), str(d.get("art") or ""))),
            # v9: Videothek
            ("GET", "/api/eltern/musikshop"): lambda s, q: (s.eltern_pflicht(), s.json(h.shop_art(q.get("art", [""])[0]).fuer_eltern())),          # 9.1
            ("GET", "/api/eltern/retroshop"): lambda s, q: (s.eltern_pflicht(), s.json(h.retroshop.fuer_eltern())),          # 9.2
            ("POST", "/api/eltern/retroshop"): lambda s, q: s._eltern_ergebnis(h.retroshop.eltern_aktion),
            ("GET", "/api/eltern/musikshop-ordner"): lambda s, q: (s.eltern_pflicht(), s.json(h.shop_art(q.get("art", [""])[0]).ordner_liste())),
            ("POST", "/api/eltern/musikshop"): lambda s, q: s._eltern_ergebnis(lambda d: h.shop_art(d.pop("art", "")).einstellen(d)),
            ("POST", "/api/eltern/musikshop-aktion"): lambda s, q: s._eltern_ergebnis(lambda d: h.shop_art(d.get("art")).eltern_aktion(d)),
            ("GET", "/api/eltern/videothek"): lambda s, q: (s.eltern_pflicht(), s.json(h.videothek.fuer_eltern())),
            ("GET", "/api/eltern/videothek-woche"): lambda s, q: (s.eltern_pflicht(), s.json(h.videothek.woche(q.get("zurueck", ["0"])[0]))),
            ("POST", "/api/eltern/videothek"): lambda s, q: s._eltern_ergebnis(h.videothek.einstellen),
            ("POST", "/api/eltern/videothek-paket"): lambda s, q: s._eltern_ergebnis(h.videothek.paket_aendern),
            ("POST", "/api/eltern/videothek-aktion"): lambda s, q: s._eltern_ergebnis(h.videothek.aktion_aendern),
            ("POST", "/api/eltern/videothek-serie-zurueck"): lambda s, q: s._eltern_ergebnis(lambda d: h.videothek.serie_erstatten(d.get("id"))),   # 9.0.8
            ("POST", "/api/eltern/serien-ordner"): lambda s, q: s._eltern_ergebnis(h.videothek.ordner_aendern),   # 9.0.9
            ("POST", "/api/eltern/serien-einlesen"): lambda s, q: s._eltern_ergebnis(lambda d: h.videothek.serien_einlesen()),   # 9.0.11
            ("POST", "/api/eltern/videothek-gelesen"): lambda s, q: s._eltern(lambda d: h.videothek.umstieg_gelesen()),
            # Medien prüfen und ausbessern (Filme & Musik): Liste mit Kategorien, Suche, Wahl, eigenes Cover, ohne Cover
            ("GET", "/api/eltern/medien"): lambda s, q: (s.eltern_pflicht(), s.json(h.medienarchiv.medien_liste(q.get("art", [""])[0]))),
            ("GET", "/api/eltern/medien-bild"): lambda s, q: (s.eltern_pflicht(), s._medien_bild(q)),
            ("POST", "/api/eltern/medien-suche"): lambda s, q: s._eltern_ergebnis(
                lambda d: {"treffer": h.medienarchiv.medien_suchen(d.get("art"), d.get("text"))}),
            ("POST", "/api/eltern/medien-waehlen"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.medienarchiv.medien_waehlen(d.get("art"), str(d.get("pfad") or ""), d.get("id"), str(d.get("typ") or ""))),
            ("POST", "/api/eltern/medien-cover"): lambda s, q: s._medien_cover_hochladen(),
            ("POST", "/api/eltern/medien-ohne-cover"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.medienarchiv.medien_ohne_cover(d.get("art"), str(d.get("pfad") or ""), d.get("an") is True)),
            ("POST", "/api/eltern/medien-kategorie"): lambda s, q: s._eltern_ergebnis(
                lambda d: h.medienarchiv.medien_kategorie(d.get("art"), str(d.get("pfad") or ""), d.get("anzeige"), d.get("symbol"))),
            ("GET", "/api/eltern/franzi-laune"): lambda s, q: (s.eltern_pflicht(), s.json(h.franzi_laune())),        # 8.0.205
            ("GET", "/api/eltern/radar"): lambda s, q: (s.eltern_pflicht(), s.json(h.radar.zusammenfassung())),     # 8.0.209
            ("POST", "/api/eltern/franzi-laune"): lambda s, q: s._eltern_ergebnis(lambda d: h.franzi_laune_setzen(d.get("art"), d.get("minuten"))),
            ("POST", "/api/eltern/franzi-geschenk"): lambda s, q: s._eltern_ergebnis(lambda d: h.franzi_schenken(d.get("item"))),   # 6.9.11
            ("POST", "/api/eltern/frage"): lambda s, q: s._eltern_ergebnis(                      # 6.8.6
                lambda d: h.frage_beantworten(d.get("nr") if isinstance(d.get("nr"), int) else -1, d.get("ja") is True)),
            ("POST", "/api/eltern/meintag-aufgabe"): lambda s, q: s._eltern_ergebnis(          # 6.3: ja/nein
                lambda d: h.aufgabe_bestaetigen(d.get("nr") if isinstance(d.get("nr"), int) else -1, d.get("ja") is True)),
            ("POST", "/api/eltern/klang-test"): lambda s, q: s._eltern(lambda d: h.klang_testen(d.get("klang"))),
            ("POST", "/api/eltern/auszeit"): lambda s, q: s._eltern_ergebnis(lambda d: h.auszeit(d.get("minuten"))),   # 5.1
            ("POST", "/api/eltern/bass-linie"): lambda s, q: (s.eltern_pflicht(),                               # 8.0.192
                                                         s.json({"ok": True, "id": h.bass_linie_speichern(s.lies_json())})),
            ("POST", "/api/eltern/bass-linie-loeschen"): lambda s, q: s._eltern(h.bass_linie_loeschen),
            ("POST", "/api/eltern/geraet"): lambda s, q: s._eltern(lambda d: h.system.geraet(
                _wahl(d.get("aktion"), ("neustart", "aus")))),
            ("POST", "/api/eltern/zeichnung-loeschen"): lambda s, q: s._eltern(s._zeichnung_loeschen),
            ("GET", "/api/eltern/zeichnungen"): lambda s, q: (s.eltern_pflicht(),
                                                         s.json({"zeichnungen": s._zeichnungen()})),
            ("POST", "/api/eltern/desktop"): lambda s, q: s._eltern(lambda d: s._desktop()),
            ("POST", "/api/eltern/nachricht"): lambda s, q: s._eltern(lambda d: h.eltern_nachricht(d.get("text"), d.get("von"), d.get("empfaenger"))),
            ("POST", "/api/eltern/telegram-pruefen"): lambda s, q: s._eltern_ergebnis(lambda d: h.telegram.verbindung_pruefen()),   # v9
            ("POST", "/api/eltern/postfach"): lambda s, q: s._eltern(lambda d: h.telegram.zuordnen(d.get("chat"), d.get("profil"))),   # v9
            ("POST", "/api/eltern/nachricht-fuer"): lambda s, q: s._eltern(lambda d: h.telegram.frage_klaeren(d.get("nr"), d.get("profil"))),   # v9
            ("POST", "/api/eltern/gute-nacht"): lambda s, q: s._eltern(lambda d: h.gute_nacht_starten()),
            ("POST", "/api/eltern/test"): lambda s, q: s._eltern(lambda d: h.test_starten(d.get("was"))),      # 8.0.42
            ("GET", "/api/eltern/qr"): lambda s, q: (s.eltern_pflicht(),                                       # 8.0.79
                                                 s.sende(200, h.eltern_qr().encode("utf-8"), "image/svg+xml")),
            ("GET", "/api/eltern/leistung"): lambda s, q: (s.eltern_pflicht(), s.json({"messungen": h.leistung_liste()})),   # 8.0.74
            ("POST", "/api/eltern/wecker-test"): lambda s, q: s._eltern(lambda d: h.wecker_testen(d.get("nr"))),        # 8.0.60
            ("POST", "/api/eltern/fernseher-an"): lambda s, q: s._eltern(lambda d: h.fernseher_an()),      # 8.0.40
            ("POST", "/api/eltern/fernseher-aus"): lambda s, q: s._eltern(lambda d: h.cec_befehl("standby")),
            ("POST", "/api/eltern/cec-test"): lambda s, q: s._eltern(lambda d: h.cec_test_starten()),
            ("GET", "/api/eltern/cec-test"): lambda s, q: (s.eltern_pflicht(), s.json(h.cec_test_stand())),
            ("POST", "/api/eltern/ton"): lambda s, q: s._eltern(
                lambda d: h.ton_setzen(_wahl(str(d.get("ziel")), ("hdmi", "klinke", "kopfhoerer")))[0]),
            ("POST", "/api/eltern/lautstaerke"): lambda s, q: s._eltern(
                lambda d: h.lautstaerke(_wahl(str(d.get("richtung")), ("lauter", "leiser")))),
            ("POST", "/api/eltern/domains-erlauben"): lambda s, q: s._eltern(
                lambda d: h.domains_erlauben_eltern([str(x) for x in (d.get("hosts") or [])][:50])),   # 8.0.61: offene Fragen mit beantworten
            ("POST", "/api/eltern/zeichnungen-gesehen"): lambda s, q: s._eltern(
                lambda d: h.familie.zeichnungen_gesehen(float(d.get("zeit", 0)))),
            ("GET", "/api/eltern/whitelist"): lambda s, q: s._whitelist(q),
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

    def _sicherung(self, bilder=True):
        self.eltern_pflicht()
        name = "fernsehfranzi-sicherung-%s.zip" % self.hub.uhr().strftime("%Y-%m-%d")
        self.sende(200, self.hub.sicherung_erstellen(bilder), "application/zip",
                   {"Content-Disposition": 'attachment; filename="%s"' % name})

    def _sicherung_einspielen(self):
        self.eltern_pflicht()
        self.json({"ok": True, "meldung": self.hub.sicherung_einspielen(
            self.lies_roh(sicherung_mod.ZIP_MAX, "Die Datei ist leer oder zu groß."))})

    def _foto(self):
        d = self.lies_json(grenze=4_500_000)
        self.json({"ok": self.hub.foto_empfangen(int(d.get("nr", 0)), d.get("bild", ""), str(d.get("fehler", "")))})

    def _telegram_senden(self):
        d = self.lies_json()
        chat = d.get("chat")
        an = self.hub.telegram.senden(str(d.get("text", "")), chat if isinstance(chat, int) else None)
        self.json({"ok": True, "meldung": "Gesendet an %s ✔" % ", ".join(an)})

    def _telegram_sprache(self, q):
        an = self.hub.telegram.senden_sprache(int(q.get("chat", ["0"])[0]),
                                              self.lies_roh(telegram_mod.SPRACHE_MAX, "Die Aufnahme ist leer oder zu lang."))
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
        self.eltern_pflicht()
        d, inhalt = self.lies_data_url(bilder_mod.BILDPLATZ_MAX_BYTES)
        self.hub.bildplatz_speichern(str(d.get("platz", "")), inhalt, d.get("bilder") or 1)
        self.json({"ok": True})

    def _eingang(self):
        d = self.lies_json()
        nummern = d.get("nummern")
        if not isinstance(nummern, list) or len(nummern) > 500 or not all(isinstance(n, int) and not isinstance(n, bool) for n in nummern):
            raise ValueError("nummern: Liste von Zahlen.")
        if d.get("zustand") not in eingang_mod.ZUSTAENDE:
            raise ValueError("zustand: gelesen, erledigt oder neu.")
        if d["zustand"] == "neu":
            self.hub.postfaecher.setzen(nummern, "neu")
        else:
            self.hub.familie.meldungen_gesehen(nummern)               # sagt den Eltern „gelesen“
            self.hub.postfaecher.setzen(nummern, d["zustand"])
        self.json(dict(self.hub.postfaecher.fuer_status(), ok=True))

    def medium(self, pfad):   # 8.0.71: in der Basis - auch die Eltern-Seite spielt Sprachnachrichten (vorher AttributeError)
        """4.4: Foto, Sprachnachricht, Musik oder Video von Telegram (nur Dateien aus <daten>/medien)."""
        voll = self.hub.telegram.medium_pfad(os.path.basename(pfad), eltern=not isinstance(self, KioskHandler))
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
        self._vorlagen_zip("huepfen", "franzi-huepft-vorlagen")

    def _spiel_vorlagen_zip(self, spiel):
        """8.0.148: dasselbe für die Handyspiele mit Neige-Steuerung (murmel, rennen)."""
        if spiel not in bilder_mod.LENKSPIEL_GRUPPEN and spiel not in bilder_mod.SPIEL_GRUPPEN:
            raise ValueError("Unbekanntes Spiel.")
        self._vorlagen_zip(spiel, "%s-vorlagen" % spiel)

    def _bildersatz_vorlage(self):
        """v9 P13: alle Bilder in ihren Ordnern. Über eine Zwischendatei, damit der Pi 3 sie nicht im Speicher baut."""
        import shutil
        import tempfile
        with tempfile.TemporaryFile() as f:
            self.hub.bildersatz.vorlage(f)
            laenge = f.tell()
            f.seek(0)
            self.send_response(200)
            for name, wert in (("Content-Type", "application/zip"), ("Content-Length", str(laenge)), ("Cache-Control", "no-store"),
                               ("Content-Disposition", 'attachment; filename="bildersatz-vorlage.zip"')):
                self.send_header(name, wert)
            self.end_headers()
            shutil.copyfileobj(f, self.wfile)

    def _vorlagen_zip(self, ordner_name, zip_name):
        import io
        import zipfile
        ordner = os.path.join(self.web_ordner, "bilder", "spiele", ordner_name)
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
            for platz in bilder_mod.BILDPLAETZE:
                if platz.startswith("spiele/%s/" % ordner_name):
                    datei = os.path.join(ordner, platz.rsplit("/", 1)[1])
                    if platz in bilder_mod.SPIEL_NUR_EIGEN:          # Spiel-Grafiken: die gerenderte Vorgabe
                        datei = os.path.join(self.web_ordner, "bilder", "vorgaben", platz)
                    if os.path.isfile(datei):
                        z.write(datei, zip_name + "/" + os.path.basename(datei))
        self.sende(200, puffer.getvalue(), "application/zip",
                   {"Content-Disposition": 'attachment; filename="%s.zip"' % zip_name})

    def _huepfen_texturen_eigen(self, alle=False):
        """8.0.136: welche der neuen Texturen („nur eigen“) die Eltern hochgeladen haben. alle=True (8.0.139): auch die alten
        Bild-Plätze (gras, erde …) - Höhle und Wolken nehmen nur eigene Bilder, nie die grünen Beispiele."""
        namen = bilder_mod.HUEPFEN_NUR_EIGEN if not alle else [p.rsplit("/", 1)[1][:-4] for p in bilder_mod.BILDPLAETZE
                                                               if p.startswith("spiele/huepfen/") and p.endswith(".png")]
        return [n for n in namen if self.hub.bild_datei("spiele/huepfen/%s.png" % n)]

    def eigenes_bild(self, pfad):
        """6.9.52: /bilder/<platz> - eigenes Bild der Eltern hat Vorrang vor der Vorgabe (Typ aus dem Inhalt)."""
        platz = pfad[len("/bilder/"):]
        if "vorgabe=1" in self.path.partition("?")[2]:          # 8.0.118: Eltern sehen die Vorgabe, auch wenn ein eigenes Bild da ist
            return False
        eigen = self.hub.bildersatz.vorschau(platz) if platz.startswith("saetze/eigen-") else self.hub.bild_datei(platz)       # 8.0.139: kein privater Ordner mehr für Texturen - nur Uploads der Eltern
        if not eigen:
            return False
        with open(eigen, "rb") as f:
            inhalt = f.read()
        self.sende(200, inhalt, bilder_mod.TYPEN.get(bilder_mod.art_und_groesse(inhalt)[0], "image/png"))
        return True

    def _ausmalbilder(self):
        """8.0.66: hochgeladene Ausmalbilder. 8.0.167: keine mitgelieferten mehr - nur, was die Eltern selbst hochladen
        (die ließen sich nicht löschen)."""
        return [{"name": n, "url": "/api/ausmalbild?datei=" + n, "eigen": True} for n in self.hub.ausmalbilder()]

    def _ausmalbild(self, name):
        with open(self.hub.ausmalbild_datei(name), "rb") as f:
            inhalt = f.read()
        self.sende(200, inhalt, bilder_mod.TYPEN[name.rsplit(".", 1)[1]], {"Cache-Control": "max-age=86400"})

    def _ausmalbild_hochladen(self):
        self.eltern_pflicht()
        d, inhalt = self.lies_data_url(bilder_mod.AUSMAL_MAX_BYTES)
        self.json({"ok": True, "datei": self.hub.ausmalbild_speichern(inhalt)})

    # ------------------------------------------------------------ 9.0.4: Drucken
    def _druck_bitte(self):
        d, blatt = self.lies_data_url(drucken_mod.BLATT_MAX, fehler="Das Blatt kam nicht richtig an. Bitte noch einmal versuchen.")
        b = self.hub.druckstelle.bitte(d.get("titel"), d.get("art"), blatt, d.get("quer"))
        self.json({"ok": True, "schon": b["schon"], "nr": b["nr"]})

    def _druck_bild(self, nr):
        self.sende(200, self.hub.druckstelle.vorschau(int(nr) if nr.isdigit() else None), "image/jpeg", {"Cache-Control": "no-store"})

    def _drucker(self, tun):
        try:
            self.json(dict(tun(), ok=True))
        except drucken_mod.DruckFehler as fehler:
            self.json({"ok": False, "fehler": str(fehler)}, 400)

    def _drucker_pruefen(self):
        uri = drucken_mod.adresse(self.lies_json().get("adresse"))
        return {"adresse": uri, "info": drucken_mod.drucker_info(uri)}

    def _druck_probe(self):
        d, blatt = self.lies_data_url(drucken_mod.BLATT_MAX)
        e = self.hub.druckstelle.einst()
        if not e["adresse"]:
            raise ValueError("Es ist kein Drucker eingerichtet.")
        drucken_mod.drucke(e["adresse"], blatt, "FernsehFranzi Probeseite", e["farbe"])
        return {"meldung": "Die Probeseite ist beim Drucker."}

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
        self._ton_mit_range(pfad, "audio/wav", "no-store")                      # v9: Vorspulen im eigenen Lied

    def _datei_senden(self, roh, art, name):
        """v9: Musik zum Herunterladen (Eltern-Seite, Code vom Fernseher)."""
        self.sende(200, roh, art, {"Cache-Control": "no-store", "Content-Disposition":
                                   "attachment; filename=\"musik.%s\"; filename*=UTF-8''%s" % (name.rsplit(".", 1)[-1], quote(name))})

    def _musik_abholen(self, code):
        try:
            self._datei_senden(*self.hub.tonstudio.abholen(code))
        except ValueError as fehler:
            self.sende(404, str(fehler).encode("utf-8"), "text/plain; charset=utf-8")

    def _lied_aufnahme(self, name, bild=""):
        """8.0.129: Aufnahme vom Fernseher (WAV als roher Körper, höchstens 600 KB)."""
        roh = self.lies_roh(lieder_mod.AUFNAHME_MAX_BYTES, "Die Aufnahme ist leer oder zu groß.")
        self.json({"ok": True, "aufnahme": self.hub.lied_aufnahme_speichern(roh, name, bild)})

    def _klang_senden(self, pfad, art):
        """8.0.156: Klang aus dem Sound-Archiv."""
        if not pfad:
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})
        with open(pfad, "rb") as f:
            self.sende(200, f.read(), art, {"Cache-Control": "max-age=3600"})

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
        laenge = self.roh_laenge(maximal, "Die Datei ist leer oder zu groß (höchstens %d MB)." % (maximal // (1024 * 1024)))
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
        self.eltern_pflicht()
        d, bild = self.lies_data_url(512 * 1024, pflicht=False)
        k = self.hub.huepfen_kachel_speichern(d.get("name"), d.get("farbe"), str(d.get("art", "")), bild,
                                              str(d["id"]) if d.get("id") else None, d.get("bilder"))
        self.json({"ok": True, "kachel": k})

    def _huepfen_hochladen(self):
        """8.0.104: Farbkarte für „Franzi hüpft“ (PNG als data-URL) - wird geprüft, Fehler kommen als Meldung zurück."""
        self.eltern_pflicht()
        d, inhalt = self.lies_data_url(huepfen_mod.MAX_BYTES, fehler="Die Farbkarte kam nicht vollständig an.")
        self.json(dict(self.hub.huepfen_level_speichern(str(d.get("name", ""))[:40], inhalt), ok=True))

    def _huepfen_set_rollenbild(self):
        """8.0.139: ein eigenes Bild (PNG als data-URL) für eine Rolle eines Kachel-Sets."""
        self.eltern_pflicht()
        d, inhalt = self.lies_data_url(hsets_mod.BILD_MAX)
        self.json({"ok": True, "set": self.hub.huepfen_set_rollen_bild(d.get("id"), d.get("rolle"), inhalt, d.get("bilder"))})

    def _huepfen_editor_speichern(self):
        """8.0.126: Level aus dem Editor (Karte als Zeilen) - bis 1000 Felder breit, daher eigene Grenze."""
        self.eltern_pflicht()
        d = self.lies_json(grenze=huepfen_mod.JSON_MAX * 2)
        self.json(dict(self.hub.huepfen_level_editor_speichern(str(d.get("datei") or ""), d.get("name"), d.get("karte"),
                                                                d.get("ziele"), d.get("weiter"), d.get("ebenen"),
                                                                d.get("set")), ok=True))   # 8.0.163: Kachel-Set gleich mit

    def _malen_sticker(self):
        """8.0.66: Sticker für Malen - Gegenstände nur, wenn es ein Bild dazu gibt."""
        st = self.hub.malen_sticker()
        ordner = os.path.join(self.web_ordner, "bilder", "dinge")
        st["dinge"] = [dict(x, bild="/bilder/dinge/%s.png" % x["id"]) for x in st["dinge"]
                       if os.path.isfile(os.path.join(ordner, x["id"] + ".png"))]
        self.json(st)

    def _hintergrund_hochladen(self):
        """6.9.42: Bild als Base64 im JSON (Handy-Browser, ohne Formular-Bibliothek)."""
        self.eltern_pflicht()
        d, inhalt = self.lies_data_url(bilder_mod.HINTERGRUND_MAX_BYTES)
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

    def _medien_bild(self, q):
        """Cover-Vorschau für den Elternbereich (dort lädt der Browser Bilder per fetch mit der Eltern-Sitzung)."""
        datei = self.hub.medienarchiv.medien_bild(q.get("art", [""])[0], q.get("pfad", [""])[0])
        if not datei:
            raise Antwort(404, {"ok": False})
        with open(datei, "rb") as f:
            roh = f.read()
        self.sende(200, roh, "image/png" if roh[:4] == b"\x89PNG" else "image/jpeg")

    def _medien_cover_hochladen(self):
        self.eltern_pflicht()
        d, roh = self.lies_data_url(metadaten_mod.BILD_MAX, feld="bild")
        self.json(dict(self.hub.medienarchiv.medien_cover(d.get("art"), str(d.get("pfad") or ""), roh), ok=True))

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

    def _sticker_bild(self, sid):
        b = self.hub.familie.sticker_bild_datei(sid)
        if not b:
            return self.sende(404, b"", "text/plain")
        with open(b[0], "rb") as f:
            self.sende(200, f.read(), b[1], {"Cache-Control": "max-age=86400"})

    def _band_song_audio(self, sid):
        """8.0.281: Aufnahme eines Band-Songs (mit Range, damit der Browser vorspulen/puffern kann)."""
        b = self.hub.band_song_datei(sid)
        if not b:
            return self.sende(404, b"", "text/plain")
        self._ton_mit_range(b[0], b[1], "max-age=86400")

    def _ton_mit_range(self, pfad, art, cache):
        groesse = os.path.getsize(pfad)
        von, bis = 0, groesse - 1
        bereich = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if bereich and (bereich.group(1) or bereich.group(2)):
            if bereich.group(1):
                von = int(bereich.group(1))
                bis = min(int(bereich.group(2)), groesse - 1) if bereich.group(2) else groesse - 1
            else:
                von = max(0, groesse - int(bereich.group(2)))
            if von > bis:
                return self.sende(416, b"", "text/plain", {"Content-Range": "bytes */%d" % groesse})
        with open(pfad, "rb") as f:
            f.seek(von)
            inhalt = f.read(bis - von + 1)
        kopf = {"Accept-Ranges": "bytes", "Cache-Control": cache}
        if bereich and (bereich.group(1) or bereich.group(2)):
            kopf["Content-Range"] = "bytes %d-%d/%d" % (von, bis, groesse)
            return self.sende(206, inhalt, art, kopf)
        self.sende(200, inhalt, art, kopf)

    def _sticker_bild_hochladen(self):
        self.eltern_pflicht()
        from . import familie as familie_mod
        d, roh = self.lies_data_url(familie_mod.STICKER_BILD_MAX, feld="bild")
        self.hub.familie.sticker_bild_speichern(d.get("id"), roh)
        self.json({"ok": True})

    def _auftritt_audio(self, kennung):
        d = self.hub.auftritt_datei(kennung)
        if not d:
            return self.sende(404, b"", "text/plain")
        with open(d[0], "rb") as f:
            self.sende(200, f.read(), d[1], {"Cache-Control": "no-store"})

    def _post_bild(self, pfad):
        if not pfad:
            return self.sende(404, b"", "text/plain")
        typ = {"jpg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}[pfad.rsplit(".", 1)[1]]
        with open(pfad, "rb") as f:
            self.sende(200, f.read(), typ, {"Cache-Control": "no-store"})

    def _post_abrufen(self):
        neu = post_mod.abrufen(self.hub.ordner)
        self.hub.post_neu_melden(neu)
        return neu

    def _stimme(self, text):
        p = self.hub.stimme_datei(text[:400])
        if not p:
            return self.sende(404, b"", "text/plain")
        with open(p, "rb") as f:
            self.sende(200, f.read(), "audio/wav", {"Cache-Control": "max-age=86400"})

    def _englisch_ton(self, name):
        p = sprechen_mod.datei(self.hub.ordner, name)
        if not p:
            return self.sende(404, b"", "text/plain")
        with open(p, "rb") as f:
            self.sende(200, f.read(), "audio/wav", {"Cache-Control": "max-age=3600"})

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
    # 8.0.147: Server-Push statt Abfrage alle 2 s. Der Fernseher öffnet einen Ereignis-Strom; der Server rechnet den Status
    # nach jeder Änderung (POST, Takt) sofort und sonst spätestens alle STROM_TAKT_S neu, schickt aber nur, was sich
    # geändert hat. Ruhepausen bekommen alle STROM_LEBEN_S ein Lebenszeichen (so merkt der Server, wenn Chromium weg ist).
    # Nach STROM_MAX_S schließt der Server von sich aus; EventSource verbindet sich dann neu (kein Faden hängt ewig).
    STROM_TAKT_S, STROM_LEBEN_S, STROM_MAX_S = 2.0, 15.0, 600.0

    # 8.0.148: Neige-Steuerung - die Lenkwerte aller Handys als Strom (höchstens NEIGUNG_HZ je Sekunde, nur bei Änderung).
    NEIGUNG_HZ, NEIGUNG_MAX_S = 30.0, 600.0

    def neigung_strom(self):
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "HEAD":
            return
        self.wfile.write(b"retry: 2000\n\n")
        start = still = time.monotonic()
        letzte = None
        while time.monotonic() - start < self.NEIGUNG_MAX_S:
            stand, werte = self.hub.raum_neigungen()
            if stand is None:
                return                                   # kein Raum offen - der Strom endet
            text = json.dumps(werte, separators=(",", ":"), sort_keys=True)
            jetzt = time.monotonic()
            if text != letzte:
                self.wfile.write(b"data: " + text.encode("utf-8") + b"\n\n")
                letzte, still = text, jetzt
            elif jetzt - still >= self.STROM_LEBEN_S:
                self.wfile.write(b": still\n\n")
                still = jetzt
            self.wfile.flush()
            time.sleep(1.0 / self.NEIGUNG_HZ)            # Lenkwerte sammeln - nicht jede einzelne Meldung extra schicken
            self.hub.raum_neigung_warten(stand, 1.0)

    def status_strom(self):
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "HEAD":
            return
        self.wfile.write(b"retry: 3000\n\n")
        start = still = time.monotonic()
        letzte, nr = None, self.hub.aenderung_nr()
        while time.monotonic() - start < self.STROM_MAX_S:
            text = json.dumps(self.hub.status(), ensure_ascii=False, sort_keys=True)
            jetzt = time.monotonic()
            if text != letzte:
                self.wfile.write(b"data: " + text.encode("utf-8") + b"\n\n")
                letzte, still = text, jetzt
            elif jetzt - still >= self.STROM_LEBEN_S:
                self.wfile.write(b": still\n\n")
                still = jetzt
            self.wfile.flush()
            nr = self.hub.warte_auf_aenderung(nr, self.STROM_TAKT_S)

    @staticmethod
    def routen(h):
        r = {
            ("GET", "/api/status"): lambda s, q: s.json(h.status()),
            ("GET", "/api/status/strom"): lambda s, q: s.status_strom(),             # 8.0.147: Server-Push
            ("GET", "/api/profile"): lambda s, q: s.json(h.profile.fuer_tv()),                                 # v9
            ("POST", "/api/profil/wechseln"): lambda s, q: s._profil_wechseln(),
            ("POST", "/api/profil/anzeige"): lambda s, q: s.json(
                {"ok": True, "profil": h.profile.anzeige_waehlen(s.lies_json())}),
            ("GET", "/api/apps"): lambda s, q: s.json({"apps": h.kacheln()}),
            ("POST", "/api/start"): lambda s, q: s._start(),
            ("POST", "/api/ort"): lambda s, q: s._ort(),
            ("POST", "/api/youtube/extern"): lambda s, q: s._youtube_extern(),
            ("GET", "/api/youtube/fenster"): lambda s, q: s._youtube_fenster(q),                   # v9
            ("POST", "/api/youtube/fenster"): lambda s, q: s.json({"ok": h.yt_fenster.melden(s.lies_json(2000))}),
            ("POST", "/api/kiosk/youtube"): lambda s, q: s._kiosk_youtube(),
            ("POST", "/api/youtube/protokoll"): lambda s, q: (log.info("YouTube-Player: %s", str(s.lies_json(4000).get("text", ""))[:300].replace("\n", " ")),
                                                           s.json({"ok": True})),             # 8.0.249: Fehlersuche am TV
            ("POST", "/api/zurueck"): lambda s, q: (h.zurueck(bool(s.lies_json().get("eltern"))),
                                                s.json({"ok": True})),
            ("POST", "/api/eingabe"): lambda s, q: s._eingabe(),
            ("POST", "/api/geraet/cec-test"): lambda s, q: s._cec_test(),
            ("POST", "/api/geraet/fernseher"): lambda s, q: s._fernseher_gemeldet(),     # 9.2
            ("POST", "/api/kiosk/leistung"): lambda s, q: s.json(h.leistung_melden(s.lies_json())),            # 8.0.74
            ("POST", "/api/audio"): lambda s, q: s._ton(),
            ("POST", "/api/lautstaerke"): lambda s, q: s._lautstaerke(),
            ("GET", "/api/malen/sticker"): lambda s, q: s._malen_sticker(),                                    # 8.0.66
            ("GET", "/api/zeichnungen"): lambda s, q: s.json({"zeichnungen": s._zeichnungen()}),
            ("POST", "/api/zeichnung"): lambda s, q: s._zeichnung_speichern(),
            ("GET", "/api/kiosk/auftraege"): lambda s, q: s._auftraege(q),
            ("GET", "/api/bass"): lambda s, q: s.json({
                "songs": h.bass_songs(), "tagebuch": h.familie.bass_tagebuch(), "an": h.bass_an(),
                "bibliotheken": [k for k, v in h.familie.einstellungen()["bass_bibliotheken"].items() if v]}),
            ("POST", "/api/bass/oeffne"): lambda s, q: s._bass(),
            ("GET", "/api/musikstudio"): lambda s, q: s.json(h.musikstudio()),                                 # 8.1
            # v9: Tonstudio (tonstudio.py) - Bibliothek, Spuren, Einmessung, Üben
            ("GET", "/api/projekte"): lambda s, q: s.json(h.tonstudio.liste()),
            ("GET", "/api/projekte/projekt"): lambda s, q: s.json(h.tonstudio.projekt(q.get("id", [""])[0])),
            ("GET", "/api/projekte/ton"): lambda s, q: s._wav_senden(h.tonstudio.ton_pfad(q.get("projekt", [""])[0], q.get("id", [""])[0])),
            ("GET", "/api/projekte/begleitung"): lambda s, q: s.sende(200, h.tonstudio.begleitung(q.get("id", [""])[0]), "application/octet-stream", {"Cache-Control": "no-store"}),   # 9.0.13
            ("POST", "/api/projekte/neu"): lambda s, q: s.json(h.tonstudio.neu(s.lies_json())),
            ("POST", "/api/projekte/aendern"): lambda s, q: s.json(h.tonstudio.aendern(s.lies_json())),
            ("POST", "/api/projekte/spur"): lambda s, q: s.json(h.tonstudio.spur_speichern(
                {k: v[0] for k, v in q.items()}, s.lies_roh(projekte_mod.SPUR_MAX_BYTES, "Die Aufnahme ist leer oder zu lang."))),
            ("POST", "/api/projekte/mischung"): lambda s, q: s.json(h.tonstudio.mischung_speichern(
                {k: v[0] for k, v in q.items()}, s.lies_roh(projekte_mod.SPUR_MAX_BYTES, "Die Mischung ist leer oder zu lang."))),
            ("POST", "/api/projekte/spur-aendern"): lambda s, q: s.json(h.tonstudio.spur_aendern(s.lies_json())),
            ("POST", "/api/projekte/ton-loeschen"): lambda s, q: s.json(h.tonstudio.ton_loeschen(s.lies_json())),
            ("POST", "/api/projekte/zurueckholen"): lambda s, q: s.json(h.tonstudio.zurueckholen(s.lies_json())),
            ("POST", "/api/projekte/leer-loeschen"): lambda s, q: (h.tonstudio.leer_loeschen(s.lies_json()), s.json({"ok": True})),
            ("GET", "/api/einmessung"): lambda s, q: s.json(h.tonstudio.einmessung()),
            ("POST", "/api/einmessung"): lambda s, q: s.json(h.tonstudio.einmessen(s.lies_json())),
            ("GET", "/api/ueben"): lambda s, q: s.json(h.tonstudio.ueben()),
            ("POST", "/api/ueben"): lambda s, q: s.json(h.tonstudio.geuebt(s.lies_json())),
            ("POST", "/api/ueben/bestwerte"): lambda s, q: s.json(h.tonstudio.ueben_bestwerte(s.lies_json())),
            ("POST", "/api/ueben/ziel"): lambda s, q: s.json(h.tonstudio.ueben_ziel(s.lies_json())),
            ("POST", "/api/musik/teilen"): lambda s, q: s.json(h.tonstudio.teilen(s.lies_json())),
            ("GET", "/api/meine-musik"): lambda s, q: s.json(h.meine_musik()),
            ("POST", "/api/meine-musik/bitte"): lambda s, q: s.json({"ok": True, "bitte": h.meine_musik_bitte(s.lies_json())}),
            ("POST", "/api/bass/bibliothek"): lambda s, q: s._ergebnis(
                *h.bass_bibliothek(str(s.lies_json().get("art", "")))),
            ("GET", "/api/sticker"): lambda s, q: s.json({"sticker": h.familie.album()}),
            ("POST", "/api/erfolg"): lambda s, q: s._erfolg(),
            ("GET", "/api/andenken"): lambda s, q: s.json(h.abenteuer.sammlung()),                            # 9.3
            ("GET", "/api/aufgaben"): lambda s, q: s.json(h.motivation_fuer_tv()),                           # 8.0.65
            ("GET", "/api/heute"): lambda s, q: s.json(h.heute_fuer_dich()),                                         # v10
            ("GET", "/api/lernstand"): lambda s, q: s.json({"sterne": h.lernstand.sterne_alle()}),            # 8.0.54
            ("GET", "/api/lernen"): lambda s, q: s.json(h.lernort.uebersicht()),                               # v9: Lernort
            ("GET", "/api/lernen/karte"): lambda s, q: s.json(h.lernort.karte(q.get("fach", [""])[0], int(q.get("klasse", ["0"])[0] or 0))),
            ("GET", "/api/lernen/statistik"): lambda s, q: s.json(h.lernort.statistik()),
            ("GET", "/api/lernen/woerter"): lambda s, q: s.json(h.lernort.woerter(q.get("sid", [""])[0])),
            ("GET", "/api/lernen/raetsel"): lambda s, q: s.json(h.lernort.raetsel()),
            ("POST", "/api/lernen/start"): lambda s, q: s.json(h.lernort.starte(s.lies_json())),
            ("POST", "/api/lernen/weiter"): lambda s, q: s.json(h.lernort.weiter()),
            ("POST", "/api/lernen/antwort"): lambda s, q: s.json(h.lernort.antwort(s.lies_json())),
            ("POST", "/api/lernen/ende"): lambda s, q: s.json(h.lernort.ende(s.lies_json())),
            ("POST", "/api/lernen/truhe"): lambda s, q: s.json(h.lernort.truhe()),
            ("POST", "/api/lernen/klasse"): lambda s, q: s.json(h.lernort.klasse_waehlen(s.lies_json().get("klasse"))),
            ("GET", "/api/lernen/kartei"): lambda s, q: s.json({"woerter": h.lernstand.kartei_liste()}),       # 8.0.98
            ("GET", "/api/bass-abenteuer"): lambda s, q: s.json(h.bass_abenteuer()),                          # 8.0.173
            ("GET", "/api/bass-linien"): lambda s, q: s.json(h.bass_linien()),                                # 8.0.192
            ("GET", "/api/band-songs"): lambda s, q: s.json(h.band_songs()),                                  # 8.0.281
            # 8.0.286: Sprachsteuerung - nur nach Tastendruck, Aufnahme als rohes PCM (16 kHz, mono, s16le), nichts gespeichert
            ("GET", "/api/hoeren"): lambda s, q: s.json(h.hoeren_stand()),
            # 8.0.292: Franzi spricht - Satz als WAV (erzeugt bei Bedarf), Sätze vorab vorbereiten
            ("GET", "/api/stimme"): lambda s, q: s._stimme(q.get("text", [""])[0]),
            ("POST", "/api/stimme/vorab"): lambda s, q: s.json({"offen": h.stimme_vorab(s.lies_json().get("texte"))}),
            # 8.0.289: Kalender - lesen, das Kind trägt selbst ein (Grenzen prüft der Server)
            ("GET", "/api/kalender"): lambda s, q: s.json(h.kalender_tv(q.get("monat", [""])[0])),
            ("POST", "/api/umfrage"): lambda s, q: (lambda d: s.json({"ok": True, "antwort": h.umfrage_antworten(                   # 8.0.305
                d.get("nr"), d.get("wahl"))}))(s.lies_json()),
            ("GET", "/api/post/gespraeche"): lambda s, q: s.json({"aktiv": h.post_aktiv(), "gespraeche": h.post_tv()}),    # 8.0.304
            ("GET", "/api/post/kontakte"): lambda s, q: s.json({"kontakte": h.post_kontakte_tv()}),
            ("GET", "/api/post/bild"): lambda s, q: s._post_bild(post_mod.bild_fuer_kind(h.ordner, q.get("datei", [""])[0])),
            ("POST", "/api/post/senden"): lambda s, q: (lambda d: s.json({"ok": True, "meldung": h.post_kind_senden(
                d.get("chat"), str(d.get("text") or ""), bool(d.get("foto")))}))(s.lies_json()),
            ("POST", "/api/post/gelesen"): lambda s, q: (lambda d: (h.post_gelesen(d.get("chat")), s.json({"ok": True})))(s.lies_json()),
            # 8.0.295: Meine Auftritte - Karaoke mit Band aufgenommen (roher Körper: WebM/OGG aus dem MediaRecorder)
            ("GET", "/api/auftritte"): lambda s, q: s.json(h.auftritte()),
            ("POST", "/api/auftritt"): lambda s, q: s.json({"auftritt": h.auftritt_speichern(
                s.lies_roh(auftritte_mod.GROESSE_MAX, "Die Aufnahme ist leer oder zu groß."), q.get("titel", [""])[0], q.get("sekunden", ["0"])[0],
                q.get("projekt", [""])[0])}),
            ("GET", "/api/auftritt-audio"): lambda s, q: s._auftritt_audio(q.get("id", [""])[0]),
            ("POST", "/api/auftritt/loeschen"): lambda s, q: s.json({"ok": h.auftritt_loeschen(s.lies_json().get("id"))}),
            # 8.0.294: Mein Liederbuch - eigene Texte zu Band-Melodien
            ("POST", "/api/liederbuch"): lambda s, q: s.json({"lied": h.liederbuch_speichern(s.lies_json())}),
            ("POST", "/api/liederbuch/loeschen"): lambda s, q: s.json({"ok": h.liederbuch_loeschen(s.lies_json().get("id"))}),
            ("POST", "/api/kalender/eintrag"): lambda s, q: s.json({"eintrag": h.kalender_kind_anlegen(s.lies_json())}),
            ("POST", "/api/kalender/loeschen"): lambda s, q: s.json({"ok": h.kalender_kind_loeschen(s.lies_json().get("id"))}),
            ("POST", "/api/hoeren/wecken"): lambda s, q: s.json(h.hoeren_wecken()),
            ("POST", "/api/hoeren/musik"): lambda s, q: s.json(h.sprachmusik.gemeint(s.lies_json())),            # 9.0.6: „Meintest du …?“
            ("POST", "/api/hoeren"): lambda s, q: s.json(h.hoeren(q.get("art", ["befehl"])[0],
                                                                  s.lies_roh(hoeren_mod.PCM_MAX, "Die Aufnahme ist leer oder zu lang."))),
            ("POST", "/api/bass-abenteuer/ergebnis"): lambda s, q: s.json(dict(h.bass_abenteuer_ergebnis(s.lies_json()), ok=True)),
            ("POST", "/api/bass-abenteuer/mikro"): lambda s, q: s.json(dict(h.bass_abenteuer_mikro(s.lies_json()), ok=True)),
            ("GET", "/api/mikro"): lambda s, q: s.json(h.mikro_messung()),                                    # 8.0.102
            ("POST", "/api/mikro"): lambda s, q: (lambda d: s.json(dict(h.mikro_einmessen(d.get("grund"), d.get("sprechen")), ok=True)))(s.lies_json()),
            ("POST", "/api/lernen/kartei"): lambda s, q: (lambda d: s.json(dict(h.lernstand.kartei_melden(d.get("en"), d.get("de"),
                                                         d.get("ok"), h.uhr()), ok=True)))(s.lies_json()),
            ("POST", "/api/lernen/runde"): lambda s, q: (lambda d: s.json(dict(h.lernstand.runde(d.get("thema"), d.get("name"),
                                                         d.get("richtig"), d.get("gesamt"), h.uhr()), ok=True)))(s.lies_json()),
            ("GET", "/api/retro"): lambda s, q: s.json({"spiele": h.retro_spiele()}),
            ("POST", "/api/retro/start"): lambda s, q: s._retro(),
            ("GET", "/api/retro/bereich"): lambda s, q: s.json(h.retro_welt.bereich()),                        # 8.1: Retro-Bereich
            ("GET", "/api/retro/system"): lambda s, q: s.json(h.retro_welt.system_liste(q.get("id", [""])[0])),
            ("GET", "/api/retro/bild"): lambda s, q: s._retro_bild(q.get("id", [""])[0]),
            ("POST", "/api/retro/neu"): lambda s, q: (s.lies_json(), s.json(h.retro_welt.neu_suchen())),            # 9.1.2
            ("GET", "/api/retro/abzeichen"): lambda s, q: s.json(h.retro_welt.abzeichen.fuer_tv()),               # 9.1.2
            ("GET", "/api/retro/abzeichen-bild"): lambda s, q: s._retro_bild("", h.retro_welt.abzeichen.bild(q.get("id", [""])[0])),
            ("POST", "/api/gutschein"): lambda s, q: s._ergebnis(*h.gutschein_einloesen(str(s.lies_json().get("code", "")))),
            ("POST", "/api/nacht"): lambda s, q: (h.nacht_wahl(str(s.lies_json().get("wahl", ""))),
                                               s.json({"ok": True})),
            ("POST", "/api/meldungen/gesehen"): lambda s, q: (h.familie.meldungen_gesehen(
                [int(n) for n in (s.lies_json().get("nummern") or [])][:50]), s.json({"ok": True})),
            ("POST", "/api/kiosk/ort"): lambda s, q: (h.kiosk_ort(str(s.lies_json().get("url", ""))),
                                                  s.json({"ok": True})),
            ("POST", "/api/kiosk/domains"): lambda s, q: s._domains(),
            ("POST", "/api/kiosk/foto"): lambda s, q: s._foto(),
            ("POST", "/api/kiosk/kk-anmeldung"): lambda s, q: s._kk_anmeldung(),
            ("GET", "/api/karaoke"): lambda s, q: s.json({"lieder": h.band_karaoke() if q.get("quelle", [""])[0] == "band" else h.karaoke_liste()}),   # 8.0.294: band = schnell
            ("GET", "/api/karaoke/musik"): lambda s, q: s._karaoke_musik(q),
            # 3.3 Hörbücher: Liste und Dateien kommen über den Server (Chromium spricht nur mit 127.0.0.1)
            ("GET", "/api/musikshop"): lambda s, q: s.json(h.shop_art(q.get("art", [""])[0]).uebersicht()),                       # 9.1
            ("GET", "/api/laden"): lambda s, q: s.json(h.laden.uebersicht()),                       # 9.2: der gemeinsame Shop
            ("GET", "/api/laden/meine"): lambda s, q: s.json(h.laden.meine()),
            ("GET", "/api/laden/videothek"): lambda s, q: s.json(h.laden.videothek(q.get("art", [""])[0], q.get("kat", [""])[0], q.get("meine", [""])[0] == "1")),    # 9.3.1
            ("POST", "/api/zeittausch"): lambda s, q: (lambda d: s.json({"ok": True, "karten": h.zeittausch.tauschen(d.get("art"), d.get("preis"), d.get("anfrage"))}))(s.lies_json()),   # 9.3
            ("GET", "/api/retroshop"): lambda s, q: s.json(h.retroshop.uebersicht()),                       # 9.2
            ("GET", "/api/retroshop/spiele"): lambda s, q: s.json(h.retroshop.stoebern(q.get("system", [""])[0])),
            ("GET", "/api/retroshop/spiel"): lambda s, q: s.json(h.retroshop.spiel(q.get("id", [""])[0])),
            ("POST", "/api/retroshop/kaufen"): lambda s, q: (lambda d: s.json({"ok": True, "spiel": h.retroshop.kaufen(d.get("id"), d.get("preis"), d.get("anfrage"))}))(s.lies_json()),
            ("POST", "/api/retroshop/wunsch"): lambda s, q: (lambda d: s.json(dict(h.retroshop.wuenschen(d.get("id"), d.get("an") is True), ok=True)))(s.lies_json()),
            ("GET", "/api/musikshop/kuenstler"): lambda s, q: s.json(h.shop_art(q.get("art", [""])[0]).von_kuenstler(q.get("name", [""])[0])),
            ("GET", "/api/musikshop/alben"): lambda s, q: s.json(h.shop_art(q.get("art", [""])[0]).stoebern(q.get("kat", [""])[0], q.get("b", [""])[0])),   # 9.1.1
            ("GET", "/api/musikshop/album"): lambda s, q: s.json(h.shop_art(q.get("art", [""])[0]).album(q.get("pfad", [""])[0])),
            ("GET", "/api/musikshop/probe"): lambda s, q: s._durchreichen(h.shop_art(q.get("art", [""])[0]).probe(q.get("pfad", [""])[0]), q.get("pfad", [""])[0]),
            ("POST", "/api/musikshop/kaufen"): lambda s, q: (lambda d: s.json({"ok": True, "album": h.shop_art(d.get("art")).kaufen(d.get("pfad"), d.get("preis"), d.get("anfrage"))}))(s.lies_json()),
            ("POST", "/api/musikshop/wunsch"): lambda s, q: (lambda d: s.json(dict(h.shop_art(d.get("art")).wuenschen(d.get("pfad"), d.get("an") is True), ok=True)))(s.lies_json()),
            ("GET", "/api/hoerbuch/liste"): lambda s, q: s._hoerbuch_liste(q),
            ("GET", "/api/hoerbuch/datei"): lambda s, q: s._hoerbuch_datei(q),
            ("GET", "/api/hoerbuch/cover"): lambda s, q: s._hoerbuch_cover(q),
            ("POST", "/api/hoerbuch/stand"): lambda s, q: s._hoerbuch_stand(),
            # v9: Videothek - jede Regel prüft der Server, die Seite fragt nur
            ("GET", "/api/videothek"): lambda s, q: s.json(h.videothek.uebersicht(eltern=s.probe_gueltig())),
            ("GET", "/api/videothek/titel"): lambda s, q: s.json(h.videothek.einzeln(q.get("pfad", [""])[0], q.get("ordner", [""])[0], eltern=s.probe_gueltig())),
            ("GET", "/api/videothek/szene"): lambda s, q: s._szenenbild(q.get("pfad", [""])[0]),
            ("POST", "/api/videothek/leihen"): lambda s, q: (lambda d: s.json({"ok": True, "leihe": h.videothek.leihen(
                str(d.get("pfad") or ""), str(d.get("art") or ""), str(d.get("ab") or ""), _ganz_oder_nichts(d.get("preis")), str(d.get("weg") or ""))}))(s.lies_json()),
            ("POST", "/api/videothek/paket-leihen"): lambda s, q: (lambda d: s.json({"ok": True, "leihen": h.videothek.aktion_leihen(d.get("id"), d.get("preis"))}))(s.lies_json()),
            ("POST", "/api/videothek/zurueck"): lambda s, q: s.json({"ok": True, "leihe": h.videothek.zurueckgeben(s.lies_json().get("id"))}),
            ("POST", "/api/videothek/start"): lambda s, q: (lambda d: s.json(h.videothek.starten(
                str(d.get("datei") or ""), d.get("trotzdem") is True)))(s.lies_json()),
            ("POST", "/api/videothek/stand"): lambda s, q: (lambda d: s.json(h.videothek.melden(
                str(d.get("datei") or ""), _ganz_oder_nichts(d.get("sekunde")) or 0, _ganz_oder_nichts(d.get("dauer")) or 0,
                d.get("spielt") is True, d.get("fertig") is True)))(s.lies_json()),
            ("POST", "/api/videothek/ende"): lambda s, q: (lambda d: s.json(h.videothek.beenden(
                str(d.get("datei") or ""), d.get("fertig") is True)))(s.lies_json()),
            # 6.9.48: Lieblingslieder (Musik-Seite) - lesen und setzen vom Fernseher
            ("GET", "/api/hoerbuch/favoriten"): lambda s, q: s.json({"favoriten": h.favoriten(q.get("app", [""])[0])}),
            ("POST", "/api/hoerbuch/favorit"): lambda s, q: (lambda d: s.json({"ok": True, "favoriten": h.favorit_setzen(
                str(d.get("app", "")), str(d.get("pfad", "")), d.get("an") is not False)}))(s.lies_json()),
            # 8.0.17: Playlisten
            ("GET", "/api/metadaten"): lambda s, q: s.json({"eintraege": h.metadaten_fuer_tv(q.get("art", [""])[0])}),     # 8.0.25
            ("GET", "/api/katalog"): lambda s, q: s.json(h.medienarchiv.katalog_fuer_tv(q.get("art", [""])[0])),
            ("GET", "/api/hoerbuch/playlisten"): lambda s, q: s.json({"listen": h.playlisten(q.get("app", [""])[0])}),
            ("POST", "/api/hoerbuch/playlist"): lambda s, q: (lambda d: s.json({"ok": True, "listen": h.playlist_titel(
                str(d.get("app", "")), str(d.get("liste", "")), str(d.get("pfad", "")), d.get("an") is not False)}))(s.lies_json()),
            ("GET", "/api/youtube"): lambda s, q: s.json(h.youtube_fuer_tv(q.get("app", ["youtube"])[0])),   # 8.0.218: je Kachel
            ("GET", "/api/startseite"): lambda s, q: s.json(dict(h.startseite_anzeige(), zuletzt=h.zuletzt(), gespielt=h.spiele_wann())),
            # 5.0: Wetter, Schule (Klassenkiste), Kinderwelten (Familienfabrik), Kinder-News - alles nur lesen
            ("GET", "/api/wetter"): lambda s, q: s.json(h.wetter.fuer_tv()),
            ("GET", "/api/schule"): lambda s, q: s.json(h.schule.fuer_tv()),
            ("GET", "/api/kinderwelten"): lambda s, q: s.json(h.kinderwelten.uebersicht()),
            ("GET", "/api/kinderwelten/geschichten"): lambda s, q: s.json({"eintraege": h.kinderwelten.geschichten()}),
            ("GET", "/api/kinderwelten/geschichte"): lambda s, q: s.json(h.kinderwelten.geschichte(q.get("a", [""])[0])),
            ("GET", "/api/kinderwelten/buecher"): lambda s, q: s.json({"eintraege": h.kinderwelten.buecher()}),
            ("GET", "/api/kinderwelten/kapitel"): lambda s, q: s.json(h.kinderwelten.kapitel(
                q.get("a", [""])[0], _ganzzahl(q.get("n", ["1"])[0]))),
            ("GET", "/api/kinderwelten/news"): lambda s, q: s.json({"eintraege": h.kinderwelten.news()}),
            ("GET", "/api/kinderwelten/draussen"): lambda s, q: s.json({"eintraege": h.kinderwelten.draussen()}),
            ("GET", "/api/kinderwelten/beitrag"): lambda s, q: s.json(h.kinderwelten.beitrag(q.get("a", [""])[0])),
            ("GET", "/api/kinderwelten/spiele"): lambda s, q: s.json({"eintraege": h.kinderwelten.spiele()}),       # 8.0.52
            ("POST", "/api/kinderwelten/spiel"): lambda s, q: s.json(h.kinderwelten_spiel(str(s.lies_json().get("art") or ""))),
            # 9.0.2: Detektivfälle, Abenteuer und Quiz als eigene Seiten (fabrikspiele.py)
            ("GET", "/api/kinderwelten/fabrik"): lambda s, q: s.json({"eintraege": h.fabrikspiele.uebersicht(q.get("art", [""])[0])}),
            ("GET", "/api/kinderwelten/fabrik/spiel"): lambda s, q: s.json(h.fabrikspiele.spiel(q.get("art", [""])[0], q.get("id", [""])[0])),
            ("GET", "/api/kinderwelten/fabrik/bild"): lambda s, q: s.sende(200, *h.fabrikspiele.bild(q.get("b", [""])[0]), {"Cache-Control": "max-age=3600"}),
            ("POST", "/api/kinderwelten/fabrik/stand"): lambda s, q: s.json(h.fabrikspiele.speichern(s.lies_json())),
            ("GET", "/api/kinderwelten/raetsel"): lambda s, q: s.json(h.kinderwelten.raetsel(h.uhr().date())),
            ("GET", "/api/radar"): lambda s, q: s.json({"orte": h.radar.orte(q.get("f", ["alle"])[0])}),               # 8.0.209
            ("GET", "/api/radar/ort"): lambda s, q: s.json(h.radar.ort_mit_qr(q.get("s", [""])[0], q.get("f", ["alle"])[0])),
            ("GET", "/api/radar/ueberraschung"): lambda s, q: s.json(h.radar.ueberraschung()),
            ("GET", "/api/kinderwelten/bild"): lambda s, q: s._durchreichen(kinderwelten_mod.bild_adresse(q.get("u", [""])[0]),
                                                                            q.get("u", [""])[0], {"User-Agent": "FernsehFranzi"}),
            ("GET", "/api/news"): lambda s, q: s.json(h.news.liste()),
            ("GET", "/api/news/bild"): lambda s, q: (lambda b: s.sende(200, b[1], b[0], {"Cache-Control": "max-age=86400"}))(h.news.bild(q.get("n", [""])[0])),
            ("POST", "/api/startseite"): lambda s, q: s._startseite(),
            ("GET", "/api/telegram"): lambda s, q: s.json(h.telegram.fuer_tv()),
            ("GET", "/api/einblick"): lambda s, q: s.json(einblick_mod.uebersicht(h)),             # v9 P11: Was sehen meine Eltern?
            ("GET", "/api/vereinbarung"): lambda s, q: s.json({"vereinbarung": h.vereinbarung_stand("jugend")}),     # v9 P11
            ("POST", "/api/vereinbarung"): lambda s, q: s.json({"ok": True, "vereinbarung": h.vereinbarung_handeln("jugend", s.lies_json())}),
            ("GET", "/api/mein-konto"): lambda s, q: s.json(h.mein_konto()),                     # 8.0.32
            ("POST", "/api/telegram/senden"): lambda s, q: s._telegram_senden(),
            # 8.0.18: Messenger - Gespräche, gelesen, Sprachnachricht, Foto vom Fernseher (BLAU)
            ("POST", "/api/telegram/reaktion"): lambda s, q: (lambda d: s.json({"ok": True, "meldung": h.telegram.reagieren(
                int(d.get("chat", 0)) if str(d.get("chat", "")).lstrip("-").isdigit() else 0, str(d.get("emoji") or ""))}))(s.lies_json()),   # 8.0.293
            ("GET", "/api/telegram/gespraeche"): lambda s, q: s.json({"gespraeche": h.telegram.gespraeche_fuer_tv(), **h.telegram.fuer_tv()}),
            ("POST", "/api/telegram/gelesen"): lambda s, q: (lambda d: (h.telegram.gelesen_setzen(int(d.get("chat", 0))), s.json({"ok": True})))(s.lies_json()),
            ("POST", "/api/telegram/sprache"): lambda s, q: s._telegram_sprache(q),
            ("POST", "/api/telegram/sticker"): lambda s, q: (lambda d: s.json({"ok": True, "meldung": "Sticker an %s ✔" % ", ".join(
                h.telegram.senden_sticker(d.get("chat") if isinstance(d.get("chat"), int) else 0, str(d.get("code") or "")))}))(s.lies_json()),   # 8.0.57
            ("POST", "/api/telegram/bild"): lambda s, q: (lambda d: s.json({"ok": True, "meldung": "Bild an %s ✔" % h.telegram.senden_bildschirm(int(d.get("chat", 0)))}))(s.lies_json()),
            ("POST", "/api/kind-foto"): lambda s, q: s.json({"ok": h.kind_foto_machen()}),
            ("GET", "/api/kind-foto"): lambda s, q: s._kind_foto(),
            # 4.4: Speicherplatz, Album, Fotoalbum, Bilder teilen
            ("GET", "/api/speicher"): lambda s, q: s.json(h.speicher_status()),
            ("GET", "/api/album"): lambda s, q: s.json({"bilder": h.album_liste(), "speicher": h.speicher_status()}),
            ("POST", "/api/album/uebernehmen"): lambda s, q: s.json({"ok": True, "datei": h.album_uebernehmen(s.lies_json().get("datei"))}),
            ("POST", "/api/kind/loeschen"): lambda s, q: (lambda d: (h.kind_datei_loeschen(str(d.get("art")), str(d.get("name"))),
                                                                  s.json({"ok": True, "speicher": h.speicher_status()})))(s.lies_json()),
            ("GET", "/api/fotoalbum"): lambda s, q: s.json(dict(h.fotoalbum(), ordner=bool(h.fotoalbum()["ordner"]))),
            ("POST", "/api/fotoalbum"): lambda s, q: s.json(dict(h.fotoalbum_kind(s.lies_json()), ordner=bool(h.fotoalbum()["ordner"]))),
            ("GET", "/api/fotoalbum/liste"): lambda s, q: s._fotoalbum_liste(q),
            ("GET", "/api/fotoalbum/bild"): lambda s, q: s._durchreichen(h.fotoalbum_bild_adresse(q.get("pfad", [""])[0]), q.get("pfad", [""])[0]),
            ("POST", "/api/bild/teilen"): lambda s, q: (lambda d: s.json({"ok": True, "meldung": "Geschickt an %s ✔" % h.bild_teilen(
                str(d.get("art")), str(d.get("name")), d.get("chat") if isinstance(d.get("chat"), int) or str(d.get("chat") or "").startswith("mail:")
                else None)}))(s.lies_json()),
            # 4.3: Spielraum - der Fernseher als Tafel (die Handys kommen über RaumHandler im Heimnetz)
            ("POST", "/api/raum/oeffnen"): lambda s, q: s.json(h.raum_oeffnen()),
            ("GET", "/api/raum/tv"): lambda s, q: s.json(h.raum_tv(_zahl_oder_none(q.get("striche_ab", [None])[0]))),
            ("POST", "/api/raum/tv-aktion"): lambda s, q: (h.raum_tv_aktion(s.lies_json()), s.json({"ok": True})),
            ("POST", "/api/raum/schliessen"): lambda s, q: (h.raum_schliessen(), s.json({"ok": True})),
            ("GET", "/api/raum/neigung/strom"): lambda s, q: s.neigung_strom(),      # 8.0.148: Lenkwerte der Handys
            ("GET", "/api/inhalte"): lambda s, q: s.json(dict(h.einstellungen.get("inhalte") or {"witze": [], "quiz": []}, klasse=h.lernort.klasse())),
            ("GET", "/api/witze"): lambda s, q: s.json(witze_mod.fuer_tv(h.einstellungen.get("inhalte"))),   # 8.1: Franzi erzählt
            # v9: Nachrichten-Eingang der Person am Fernseher. POST: nummern und zustand (gelesen, erledigt, neu)
            ("GET", "/api/eingang"): lambda s, q: s.json(h.postfaecher.fuer_tv()),
            ("POST", "/api/eingang"): lambda s, q: s._eingang(),
            ("GET", "/api/mitteilungen"): lambda s, q: s.json(h.postfaecher.center()),
            # v9 (P18): ein Postfach für E-Mail, Telegram, Familie und Umfragen (briefkasten.py)
            ("GET", "/api/postfach"): lambda s, q: s.json(h.briefkasten.fuer_tv(q.get("suche", [""])[0][:60])),
            ("GET", "/api/postfach/faden"): lambda s, q: s.json(h.briefkasten.faden(q.get("id", [""])[0])),
            ("GET", "/api/postfach/bild"): lambda s, q: s._post_bild(h.briefkasten.bild_pfad(q.get("datei", [""])[0])),
            ("POST", "/api/postfach/gelesen"): lambda s, q: (h.briefkasten.gelesen(s.lies_json().get("id")), s.json({"ok": True})),
            ("POST", "/api/postfach/antwort"): lambda s, q: (lambda d: s.json(dict(h.briefkasten.familie_antworten(
                d.get("text"), str(d.get("faden") or "")), ok=True)))(s.lies_json()),
            ("POST", "/api/postfach/entwurf"): lambda s, q: s.json({"ok": True, "entwurf": h.briefkasten.entwurf_speichern(s.lies_json())}),
            ("POST", "/api/postfach/entwurf-loeschen"): lambda s, q: (h.briefkasten.entwurf_loeschen(s.lies_json().get("id")), s.json({"ok": True})),
            ("POST", "/api/postfach/entwurf-bild"): lambda s, q: (lambda d: s.json({"ok": True, "entwurf": (
                h.briefkasten.entwurf_bild_weg(d.get("id"), d.get("weg")) if d.get("weg") else
                h.briefkasten.entwurf_bild(d.get("id"), str(d.get("art")), str(d.get("name") or "")))}))(s.lies_json()),
            ("POST", "/api/postfach/ueberarbeiten"): lambda s, q: s.json({"ok": True, "entwurf": h.briefkasten.ueberarbeiten(s.lies_json().get("id"))}),
            ("POST", "/api/postfach/senden"): lambda s, q: s.json(dict(h.briefkasten.senden(s.lies_json().get("id")), ok=True)),
            ("GET", "/api/meldungen"): lambda s, q: s.json({"meldungen": list(reversed(h.familie.sichtbare_meldungen(20))),
                                                            "freunde_spaeter": h.familie.gezaehlt_gesperrt()}),
            ("POST", "/api/musik/suche"): lambda s, q: s._ergebnis(*h.musik_suche(s.lies_json().get("text"))),
            ("GET", "/api/meintag"): lambda s, q: s.json(h.meintag_heute()),                    # 6.2
            ("GET", "/api/meintag/tag"): lambda s, q: s.json(meintag_blick_mod.tag(h)),         # v9
            ("GET", "/api/meintag/plan"): lambda s, q: s.json(h.mein_plan.fuer_tv()),           # v9: Jugend
            ("POST", "/api/meintag/plan"): lambda s, q: s.json(h.mein_plan.aendern(s.lies_json())),
            # 9.2: die vier großen Franzi-Spiele (abenteuer.py)
            ("POST", "/api/kurzzeit"): lambda s, q: s.json(h.kurzzeit.aendern(s.lies_json())),                    # 9.3: Timer
            ("GET", "/api/tournee"): lambda s, q: s.json(h.tournee.stand()),                                    # 9.3
            ("POST", "/api/tournee/konzert"): lambda s, q: s.json(h.tournee.konzert(s.lies_json())),
            # 9.3: Meine Schatzkiste (schatzkiste.py, jahrbuch.py) und Fit mit Franzi (fit.py)
            ("GET", "/api/schatzkiste"): lambda s, q: s.json(h.schatzkiste.stand()),
            ("POST", "/api/schatzkiste/oeffnen"): lambda s, q: s.json(h.schatzkiste.oeffnen(s.lies_json().get("id"))),
            ("POST", "/api/schatzkiste/kapsel"): lambda s, q: s.json(h.schatzkiste.kapsel_neu(s.lies_json(schatzkiste_mod.KAPSEL_BYTES))),
            ("POST", "/api/schatzkiste/kapsel-aendern"): lambda s, q: s.json(h.schatzkiste.kapsel_aendern(s.lies_json())),
            ("GET", "/api/schatzkiste/bild"): lambda s, q: s._bild_senden(h.schatzkiste.kapsel_datei(q.get("id", [""])[0], q.get("nr", [""])[0])),
            ("GET", "/api/schatzkiste/ton"): lambda s, q: s._wav_senden(h.schatzkiste.kapsel_datei(q.get("id", [""])[0], "ton")),
            ("GET", "/api/jahrbuch"): lambda s, q: s.json(h.jahrbuch.buch(int(q["jahr"][0]) if q.get("jahr", [""])[0].isdigit() else None, s.zeichnungen)),
            ("GET", "/api/fit"): lambda s, q: s.json(h.fit.stand()),
            ("POST", "/api/fit/geschafft"): lambda s, q: s.json(h.fit.geschafft(s.lies_json().get("kurs"))),
            ("POST", "/api/fit/teller"): lambda s, q: s.json(h.fit.essen(s.lies_json().get("speise"))),
            ("GET", "/api/abenteuer"): lambda s, q: s.json(h.abenteuer.stand(q.get("spiel", [""])[0])),
            ("POST", "/api/abenteuer/stand"): lambda s, q: (lambda d: s.json(h.abenteuer.speichern(d.get("spiel"), d.get("stand"))))(s.lies_json()),
            ("POST", "/api/abenteuer/geschafft"): lambda s, q: (lambda d: s.json(h.abenteuer.geschafft(d.get("spiel"), d.get("was"))))(s.lies_json()),
            ("GET", "/api/atelier"): lambda s, q: s.json(h.abenteuer.atelier()),
            ("GET", "/api/atelier/bild"): lambda s, q: s._bild_senden(h.abenteuer.bild(q.get("id", [""])[0])),
            ("POST", "/api/atelier/werk"): lambda s, q: s.json(h.abenteuer.werk_speichern(s.lies_json(BILD_MAX))),
            ("POST", "/api/atelier/loeschen"): lambda s, q: s.json(h.abenteuer.werk_loeschen(str(s.lies_json().get("id") or ""))),
            ("POST", "/api/atelier/tragen"): lambda s, q: (lambda d: s.json(h.abenteuer.tragen(d.get("art"), d.get("id") or "")))(s.lies_json()),
            ("GET", "/api/nachtzimmer"): lambda s, q: s.json(h.nachtzimmer()),                                 # v10
            ("GET", "/api/franzi/sichtbar"): lambda s, q: s.json({"sichtbar": h.franzi_sichtbar()}),    # 8.0.39
            ("GET", "/api/franzi"): lambda s, q: s.json(h.franzi_stand(besuch=q.get("besuch", [""])[0] == "1")),   # 6.9
            # 8.0.129: Lied-Bastler am Fernseher
            # 8.0.138: Level-Editor für das Kind am Fernseher (nur eigene Kinder-Level ändern/löschen)
            ("GET", "/api/huepfen/kind-level"): lambda s, q: s.json(h.huepfen_kind_level()),
            ("POST", "/api/huepfen/kind-level"): lambda s, q: s.json(dict(h.huepfen_kind_speichern(**{k: v for k, v in s.lies_json(grenze=600_000).items()
                                                                                                  if k in ("datei", "name", "karte", "ebenen")}), ok=True)),
            ("POST", "/api/huepfen/kind-level-loeschen"): lambda s, q: (h.huepfen_kind_loeschen(s.lies_json().get("datei")), s.json({"ok": True})),
            # 8.0.151: Highscores je Level von „Franzi hüpft“ (Name tippt das Kind am Fernseher ein)
            ("GET", "/api/huepfen/highscores"): lambda s, q: s.json({"highscores": h.huepfen_highscores()}),
            ("POST", "/api/huepfen/highscore"): lambda s, q: s.json(dict(h.huepfen_highscore_eintragen(**{k: v for k, v in s.lies_json().items()
                                                                       if k in ("level", "name", "punkte", "zeit", "sterne", "extras")}), ok=True)),
            # 8.0.150: Bilder zum Nachmalen - das Kind hakt gemalte Bilder ab, die Eltern sehen es bei den Bild-Plätzen
            ("GET", "/api/nachmalen"): lambda s, q: s.json(h.nachmalen_stand()),
            ("POST", "/api/nachmalen/gemalt"): lambda s, q: (lambda d: s.json(h.nachmalen_markieren(d.get("platz"), bool(d.get("gemalt")))))(s.lies_json()),
            ("GET", "/api/lieder"): lambda s, q: s.json(h.lieder_stand()),
            ("POST", "/api/lieder/lied"): lambda s, q: s.json({"ok": True, "lied": h.lied_speichern(s.lies_json())}),
            ("POST", "/api/lieder/lied-loeschen"): lambda s, q: (h.lied_loeschen(s.lies_json().get("id")), s.json({"ok": True})),
            ("POST", "/api/lieder/aufnahme"): lambda s, q: s._lied_aufnahme(q.get("name", [""])[0], q.get("bild", [""])[0]),
            # 8.0.156: Tonstudio am Fernseher
            ("POST", "/api/lieder/aufnahme-aendern"): lambda s, q: (lambda d: s.json({"ok": True, "aufnahme": h.lied_aufnahme_aendern(
                d.get("id"), d.get("name"), d.get("bild"), d.get("fest"))}))(s.lies_json() or {}),
            ("POST", "/api/lieder/aufnahme-loeschen"): lambda s, q: (h.lied_aufnahme_loeschen((s.lies_json() or {}).get("id")), s.json({"ok": True})),
            ("POST", "/api/lieder/aufnahmen-ordnen"): lambda s, q: s.json({"ok": True, "aufnahmen": h.lied_aufnahmen_ordnen((s.lies_json() or {}).get("ids"))}),
            ("POST", "/api/lieder/song"): lambda s, q: s.json({"ok": True, "song": h.lied_song_speichern(s.lies_json())}),
            ("POST", "/api/lieder/song-loeschen"): lambda s, q: (h.lied_song_loeschen((s.lies_json() or {}).get("id")), s.json({"ok": True})),
            ("POST", "/api/lieder/soundboard"): lambda s, q: s.json({"ok": True, "soundboard": h.soundboard_speichern((s.lies_json() or {}).get("felder"))}),
            ("GET", "/api/lieder/archiv"): lambda s, q: s._klang_senden(*h.klang_archiv_pfad(q.get("id", [""])[0])),
            ("GET", "/api/lieder/aufnahme"): lambda s, q: s._wav_senden(h.lied_aufnahme_pfad(q.get("id", [""])[0])),
            ("GET", "/api/franzi/laerm"): lambda s, q: s.json({"an": h.franzi_laerm_an() and not (h.nachtmikro and h.nachtmikro.misst)}),                        # 8.0.123
            ("POST", "/api/franzi/nachtbitte"): lambda s, q: (h.franzi_welt.nachtbitte_ende(s.lies_json().get("wach") is True), s.json({"ok": True})),     # 9.0.11
            ("POST", "/api/franzi/laerm"): lambda s, q: (lambda d: s.json({"an": False} if h.nachtmikro and h.nachtmikro.misst else h.franzi_laerm_melden(d.get("pegel"), d.get("anteil"), d.get("stumm") is True)))(s.lies_json() or {}),
            ("POST", "/api/franzi/tun"): lambda s, q: (lambda d: s.json(dict(h.franzi_tun(str(d.get("aktion") or ""), **{k: v for k, v in d.items() if k in ("spiel", "punkte", "item", "an", "raum", "platz", "x", "y", "gesund", "ungesund", "falsch", "anteil", "ja", "lieblings", "igitt", "richtig", "frage", "wert")}), ok=True)))(s.lies_json()),
            ("POST", "/api/franzi/versteck"): lambda s, q: s.json(dict(h.franzi_versteck_gefunden(), ok=True)),      # 6.9.64
            ("GET", "/api/franzi/versteck"): lambda s, q: s.json(h.franzi_versteck_moeglich()),
            ("POST", "/api/franzi/kaufen"): lambda s, q: (lambda d: s.json(dict(h.franzi_kaufen(str(d.get("item") or ""), d.get("anfrage")), ok=True)))(s.lies_json()),
            ("POST", "/api/franzi/angebot"): lambda s, q: (lambda d: s.json(dict(h.franzi_angebot(d.get("nr"), d.get("anfrage")), ok=True)))(s.lies_json()),
            ("GET", "/api/browser"): lambda s, q: s.json(h.browser_seiten()),                           # 8.0.47
            ("POST", "/api/browser/oeffne"): lambda s, q: s.json(dict(h.browser_oeffnen(s.lies_json().get("adresse")), ok=True)),
            ("POST", "/api/browser/fragen"): lambda s, q: s.json(dict(h.browser_fragen(s.lies_json().get("host")), ok=True)),
            ("POST", "/api/labyrinth/truhe"): lambda s, q: s.json(dict(h.labyrinth_truhe(), ok=True)),     # 8.0.56
            ("POST", "/api/labyrinth/tipp"): lambda s, q: s.json(dict(h.labyrinth_tipp(), ok=True)),
            ("POST", "/api/frage"): lambda s, q: s.json(dict(h.frage_stellen(), ok=True)),            # 6.8.6
            ("GET", "/api/fernbedienung"): lambda s, q: s.json(h.fernbedienung_anzeige()),            # 8.0.312
            ("GET", "/api/sparziel"): lambda s, q: s.json(sparziel.fuer_tv(h)),                       # 9.0.6
            ("POST", "/api/sparziel"): lambda s, q: s.json(sparziel.setzen(h, str(s.lies_json().get("id") or ""))),
            ("GET", "/api/drucken"): lambda s, q: s.json(h.druckstelle.fuer_kind()),
            ("POST", "/api/drucken"): lambda s, q: s._druck_bitte(),
            ("GET", "/api/drucken/tux"): lambda s, q: s.json({"bilder": h.druckstelle.tux_bilder()}),
            ("GET", "/api/drucken/tux-bild"): lambda s, q: s.sende(200, h.druckstelle.tux_bild(q.get("datei", [""])[0]), "image/png"),
            ("GET", "/api/lernen/urkunde"): lambda s, q: s.json(h.lernort.urkunde(q.get("sid", [""])[0])),
            ("GET", "/api/tablett"): lambda s, q: s.json(h.tablett_anzeige()),                        # 9.0.4
            ("POST", "/api/tablett"): lambda s, q: s.json(h.tablett_aendern(s.lies_json())),
            ("POST", "/api/tablett/gemeldet"): lambda s, q: s.json(h.tablett_gemeldet(s.lies_json())),
            ("POST", "/api/fernbedienung/lernen"): lambda s, q: s.json(h.fernbedienung_lernen(s.lies_json().get("funktion"))),
            ("POST", "/api/fernbedienung/abbrechen"): lambda s, q: (h.fernbedienung_abbrechen(), s.json({"ok": True})),
            ("POST", "/api/fernbedienung/gelernt"): lambda s, q: s.json(h.fernbedienung_gelernt(s.lies_json().get("code"))),
            ("POST", "/api/fernbedienung/zuruecksetzen"): lambda s, q: (h.fernbedienung_zuruecksetzen(), s.json({"ok": True})),
            ("POST", "/api/zeitbitte"): lambda s, q: s.json(dict(h.zeitbitte_stellen(), ok=True)),    # 8.0.35
            ("POST", "/api/kiosk/gesperrt"): lambda s, q: s.json(dict(h.seite_gesperrt(s.lies_json().get("host")), ok=True)),
            ("POST", "/api/hilfe"): lambda s, q: s.json(dict(h.hilfe_rufen(), ok=True)),             # 6.8.5
            ("POST", "/api/meintag/abhaken"): lambda s, q: s._meintag_abhaken(),
            ("POST", "/api/meintag/start"): lambda s, q: s.json(dict(h.meintag_starten((s.lies_json() or {}).get("nr")), ok=True)),   # 8.0.8
            ("POST", "/api/meintag/ranzen"): lambda s, q: s._meintag_zahl(lambda d, n: h.ranzen_abhaken(n, d.get("an", True) is not False)),
            ("POST", "/api/meintag/franzi"): lambda s, q: (lambda d: s.json(dict(h.franzi_anziehen(d.get("art"), d.get("id")), ok=True)))(s.lies_json()),
            ("POST", "/api/meintag/lesen"): lambda s, q: (lambda d: s.json(dict(h.lesen_melden(d.get("sekunden")), ok=True)))(s.lies_json()),
            ("POST", "/api/meintag/aufgabe"): lambda s, q: s._meintag_zahl(lambda d, n: h.aufgabe_melden(n)),
            ("GET", "/api/wecker"): lambda s, q: s.json({"wecker": {k: v for k, v in h.wecker().items() if k != "toene"},
                                                         "toene": h.wecker_toene(), "laeuft": h.status()["wecker"]}),
            ("POST", "/api/wecker"): lambda s, q: (h.wecker_liste_setzen(s.lies_json().get("liste")), s.json({"ok": True})),
            ("GET", "/api/wecker/ton"): lambda s, q: s._durchreichen(h.wecker_ton_adresse(q.get("pfad", [""])[0]),
                                                                     q.get("pfad", [""])[0]),
            ("POST", "/api/wecker/aktion"): lambda s, q: (h.wecker_aktion(str(s.lies_json().get("aktion", ""))),
                                                       s.json({"ok": True})),
            ("POST", "/api/hoerbuch/schlaf-ende"): lambda s, q: s.json({"ok": True, "standby": bool(h.hoerbuch_schlaf_ende(str((s.lies_json() or {}).get("grund") or "")[:30]))}),
        }
        eltern = Basis.eltern_routen(h)
        doppelt = sorted(r.keys() & eltern.keys())
        if doppelt:                                   # 8.0.142: sonst überschreibt die eine Route still die andere
            raise RuntimeError("Doppelte Routen: %s" % doppelt)
        r.update(eltern)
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
        if self.hub.medienarchiv.ohne_cover_gewuenscht(q.get("app", [""])[0], q.get("pfad", [""])[0]):
            raise Antwort(404, {"ok": False})                       # die Eltern wollen hier kein Bild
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

    def _szenenbild(self, pfad):
        datei = self.hub.videothek.szenenbild(pfad)
        if not datei:
            raise Antwort(404, {"ok": False})
        with open(datei, "rb") as f:
            roh = f.read()
        self.sende(200, roh, "image/png" if roh[:4] == b"\x89PNG" else "image/jpeg")

    def _hoerbuch_stand(self):
        d = self.lies_json()
        self.json({"ok": True, "stand": self.hub.hoerbuch_stand(
            str(d.get("app", "")), str(d.get("ordner", "")), str(d.get("titel", "")), int(d.get("sekunde") or 0),
            d.get("spielt") is True, d.get("dunkel") is True, int(d.get("dauer") or 0), d.get("fertig") is True, str(d.get("was") or "")[:80])})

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
        d = self.lies_json()
        ok, meldung = self.hub.starte(str(d.get("id", "")), merken=not d.get("innen"))   # 8.0.169: Spiel in Franzi
        self.json({"ok": ok, "meldung": meldung}, 200 if ok else 409)

    def _eingabe(self):
        tasten = self.lies_json().get("tasten") or []
        if not isinstance(tasten, list):
            raise ValueError("tasten muss eine Liste sein.")
        self.hub.eingabe([str(t)[:16] for t in tasten[:60]])
        self.json({"ok": True})

    def _youtube_extern(self):
        """v9: Einen Eintrag der YouTube-Kachel im eigenen Browser-Fenster abspielen (die Liste bleibt auf der Startseite)."""
        d = self.lies_json(2000)
        ok, text = self.hub.yt_fenster.starten(str(d.get("app") or ""), d.get("kategorie"), d.get("eintrag"))
        self.json({"ok": ok, "text": text})

    def _kiosk_youtube(self):
        d = self.lies_json(2000)
        self.json({"ok": self.hub.yt_fenster.kiosk_zu(d.get("fenster"), d.get("von_selbst") is not False)})

    def _youtube_fenster(self, q):
        """v9: Mit seinem Schlüssel fragt das Fenster selbst, sonst die Startseite (nur „offen?“ und wo die Liste steht)."""
        f = self.hub.yt_fenster
        if self.headers.get("X-FF-Token") in (None, self.hub.token):
            return self.json(f.fuer_startseite())
        if not f.schluessel_gueltig(self.headers.get("X-FF-Token")):
            raise Antwort(403, {"ok": False, "fehler": "Dieses Fenster gehört zu keinem Video mehr."})
        self.json(f.fuer_fenster(alles="alles" in q))

    def _cec_test(self):
        """6.1: Ergebnis des CEC-Tests von eingabe.py (nur mit dem Kiosk-Token)."""
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        d = self.lies_json()
        self.json(dict(self.hub.cec_test_ergebnis(d.get("aus") is True, d.get("an") is True), ok=True))

    def _fernseher_gemeldet(self):
        """9.2: eingabe.py nach „an“: Ist der Fernseher wirklich an? (nur mit dem Kiosk-Token)"""
        if self.headers.get("X-FF-Token") != self.hub.token:
            raise Antwort(403, {"ok": False})
        self.hub.franzi_welt.tv_gemeldet(self.lies_json().get("an") is True)
        self.json({"ok": True})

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
        art = str(daten.get("art", ""))
        if art in ("bilder", "detektiv", "abzeichen", "tournee"):                # die zählt der Server selbst
            raise Antwort(400, {"ok": False, "fehler": "Unbekannter Erfolg."})
        neu = self.hub.familie.erfolg(art, daten.get("wert"))
        self.json({"ok": True, "neu": neu, "andenken": self.hub.abenteuer.aus_erfolg(art)})             # 9.3

    def _retro(self):
        daten = self.lies_json()
        self._ergebnis(*self.hub.retro_starten(str(daten.get("system", "")), str(daten.get("rom", "")), daten.get("weiter") is True))

    def _retro_bild(self, spiel_id, bild=None):
        """8.1: Cover eines Retro-Spiels (nur Bilder aus der Spieleliste, einen Tag zwischengespeichert)."""
        bild = bild or self.hub.retro_welt.bild(spiel_id)
        if not bild:
            raise Antwort(404, {"ok": False, "fehler": "Kein Bild."})
        with open(bild[0], "rb") as f:
            inhalt = f.read()
        # eigene Köpfe statt sende(): dort steht immer „no-cache“ - die Adresse trägt die Änderungszeit (&v=), also darf
        # Chromium das Bild behalten (am Pi 3 sonst bei jedem Öffnen des Bereichs neu laden und dekodieren)
        self.send_response(200)
        self.send_header("Content-Type", bild[1])
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "private, max-age=604800")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(inhalt)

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
        self.json({"ok": True, "datei": name, "andenken": self.hub.abenteuer.aus_erfolg("bilder")})


class LanHandler(Basis):
    lan = True

    @staticmethod
    def routen(h):
        # 9.0.2: Eltern-Konto der Klassenkiste. Bewusst nur hier und nicht in eltern_routen, die auch der Fernseher bekommt:
        # Persönliche Nachrichten der Eltern gibt es am Fernseher nicht.
        return {**Basis.eltern_routen(h),
                ("GET", "/api/eltern/schule/konto"): lambda s, q: (s.eltern_pflicht(), s.json({"konto": h.klassenkiste.fuer_eltern()})),
                ("POST", "/api/eltern/schule/konto-anmelden"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": h.klassenkiste.anmelden(d)}),
                ("POST", "/api/eltern/schule/konto-code"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": h.klassenkiste.code(d)}),
                ("POST", "/api/eltern/schule/konto-abmelden"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": h.klassenkiste.abmelden()}),
                ("POST", "/api/eltern/schule/konto-kind"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": h.klassenkiste.kind_waehlen(d.get("kind"))}),
                ("POST", "/api/eltern/schule/konto-melden"): lambda s, q: s._eltern_ergebnis(lambda d: {"konto": h.klassenkiste.melden_setzen(d.get("an") is True)}),
                ("POST", "/api/eltern/schule/post"): lambda s, q: s._eltern_ergebnis(lambda d: schulpost.eltern_seite(h, d)),       # 9.0.5
                ("POST", "/api/eltern/schule/anhang"): lambda s, q: s._schul_anhang(h),
                ("GET", "/api/eltern/telegram-seite"): lambda s, q: (s.eltern_pflicht(), s.json({"seite": h.telegram.seite()})),
                ("POST", "/api/eltern/telegram-zertifikat"): lambda s, q: s._eltern_ergebnis(lambda d: h.telegram.zertifikat_senden(d.get("chat"))),
                ("POST", "/api/eltern/telegram-probe"): lambda s, q: s._eltern_ergebnis(lambda d: h.telegram.probe(d.get("chat"))),
                ("POST", "/api/eltern/schule/hausaufgabe"): lambda s, q: s._eltern_ergebnis(h.klassenkiste.bestaetigen)}

    def _schul_anhang(self, h):
        """9.0.5: Anhang aus der Klassenkiste. Immer als Datei zum Sichern, nie als Seite dieses Geräts."""
        self.eltern_pflicht()
        d = self.lies_json()
        roh, _, _ = schulpost.Schulpost(h).anhang(d.get("art"), str(d.get("id") or ""), d.get("nr") if type(d.get("nr")) is int else 0)
        self.sende(200, roh, "application/octet-stream")

    def _ca_zertifikat(self):
        from . import tls as tls_mod
        pem = tls_mod.ca_pem(self.hub.ordner) if self.hub.heimnetz_tls() else None
        if not pem:
            raise Antwort(404, {"ok": False, "fehler": "Erst HTTPS einschalten (Gerät → Verschlüsselt im Heimnetz)."})
        self.sende(200, ssl.PEM_cert_to_DER_cert(pem), "application/x-x509-ca-cert",
                   {"Content-Disposition": 'attachment; filename="fernsehfranzi-ca.crt"', "Cache-Control": "no-store"})

    def statisch(self, pfad):
        if pfad in ("/", "/eltern", "/eltern.html"):
            return self.datei("eltern.html")
        if pfad == "/fernseher-ansicht" and self.probe_gueltig():       # 9.0.8
            return self.datei("index.html", ansicht=True)
        if pfad.startswith("/js/") and self.probe_gueltig():
            return self.datei(pfad.lstrip("/"))
        if pfad in ("/eltern.webmanifest", "/eltern-sw.js", "/eltern-offline.html", "/lizenzen.json"):   # 8.0.280: Eltern-App (PWA)
            return self.datei(pfad.lstrip("/"))
        if pfad == "/fernsehfranzi-ca.crt":                 # 8.0.280: CA des Geräts fürs Handy (öffentlich, kein Geheimnis)
            return self._ca_zertifikat()
        if pfad in ("/anleitung.pdf", "/kinder-anleitung.pdf", "/handbuch.pdf", "/kurzanleitung.pdf", "/level-anleitung.html", "/datenschutz.html", "/urkunde.html"):   # Anleitungen (nichts Privates)
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/bilder/privat/") and not self.eltern_oder_probe():   # 8.0.23: private Bilder (Familie, Lizenz) nur für den
            raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})            # Fernseher; 8.0.168: und angemeldete Eltern (Ausprobieren)
        if pfad.startswith(("/css/", "/js/LIZENZ-segmentcrew.txt", "/js/eltern", "/js/gemeinsam", "/js/jugend.js", "/js/franzi-gross.js", "/js/spiele/", "/js/musik.js", "/js/musik-shop.js", "/js/bausteine.js", "/js/sprache.js", "/js/anfrage.js", "/js/schreibtastatur.js", "/js/postfach-", "/fonts/", "/icons/", "/klang/")):   # 8.0.243: /klang/ (Vorsprechen)   # 8.0.117: Icons/Sticker + Spiel-Code (Level-Test)
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/bilder/"):                     # 6.9.52: Vorschau der Bild-Plätze im Elternbereich
            if self.eigenes_bild(pfad):
                return None
            return self.datei(pfad.lstrip("/"))
        if pfad.startswith("/medien/") and self.eltern_oder_probe():         # 8.0.168: auch beim Ausprobieren (Cookie)
            return self.medium(pfad)
        if pfad.startswith("/album/") and self.eltern_oder_probe():
            return self.album_bild(pfad)
        if pfad.startswith("/zeichnung/") and self.eltern_oder_probe():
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

    @staticmethod
    def routen(h):
        geheim = lambda s: s.headers.get("X-FF-Spieler", "")       # noqa: E731
        return {
            ("POST", "/api/raum/beitreten"): lambda s, q: s._beitreten(),
            ("GET", "/api/musik/abholen"): lambda s, q: s._musik_abholen(q.get("code", [""])[0]),        # v9
            ("GET", "/api/raum/zustand"): lambda s, q: s.json(h.raum_zustand(geheim(s))),
            ("POST", "/api/raum/aktion"): lambda s, q: s.json(h.raum_aktion(geheim(s), s.lies_json(grenze=200_000))),
            ("POST", "/api/raum/neigung"): lambda s, q: s._neigung(geheim(s)),                                       # 8.0.148
            ("POST", "/api/raum/sensor"): lambda s, q: (h.spielraum.raum_sensor(geheim(s), s.lies_json(grenze=1000)), s.json({"ok": True})),   # 9.1.2
        }

    # 9.1.2: Die Verbindung bleibt offen (HTTP/1.1). Vorher baute das Handy für jeden Lenkwert eine neue verschlüsselte
    # Verbindung auf; im WLAN kostet das mehrere Hin- und Rückwege. Nach Fehlern und nach 30 s Ruhe schließt der Server sie.
    protocol_version, timeout, disable_nagle_algorithm = "HTTP/1.1", 30, True
    path = ""                                             # Verbindungen ohne Anfrage (Chrome öffnet sie auf Vorrat)

    def log_error(self, fmt, *args):
        if not (args and isinstance(args[0], TimeoutError)):       # Ruhe auf der offenen Leitung ist kein Fehler
            super().log_error(fmt, *args)

    def sende(self, code, inhalt, typ, kopf=None):
        if code >= 400:                                   # ein nicht gelesener Rest der Anfrage darf nie als nächste Anfrage gelten
            self.close_connection = True
            kopf = dict(kopf or {}, Connection="close")
        super().sende(code, inhalt, typ, kopf)

    def _neigung(self, geheim):
        d = self.lies_json(grenze=200)
        signal = self.hub.raum_neigen(geheim, d.get("x"), d.get("y"))
        self.json({"ok": True, "signal": signal} if signal else {"ok": True})

    def _beitreten(self):
        d = self.lies_json()
        self.json(self.hub.raum_beitreten(d.get("schluessel"), d.get("name", ""), d.get("symbol", ""), bool(d.get("leicht")),
                                          absender=self.client_address[0]))

    def statisch(self, pfad):
        if self.hub.raum is None:
            raise Antwort(404, {"ok": False, "fehler": "Gerade ist kein Spielraum offen."})
        if pfad in ("/", "/mitspielen"):
            return self.datei("mitspielen.html")
        if pfad in ("/js/mitspielen.js", "/css/mitspielen.css"):
            return self.datei(pfad.lstrip("/"))
        raise Antwort(404, {"ok": False, "fehler": "Nicht gefunden."})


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


def _bonus_topf(daten):
    """8.1: Zusatzzeit für eine Zeit-Art (ohne Angabe: für alles)."""
    return _wahl(str(daten.get("topf") or "alle"), ("alle", "bildschirm", "gaming", "internet", "multimedia"))


def _ganz_oder_nichts(wert):
    return int(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) and abs(wert) < 1e9 else None


def _wahl(wert, erlaubt):
    if wert not in erlaubt:
        raise ValueError("Erlaubt: %s" % ", ".join(erlaubt))
    return wert


class _TlsServer(ThreadingHTTPServer):
    """8.0.141: HTTPS - der Handschlag läuft im Faden der Anfrage, nicht in accept() (ein trödelndes Handy hält
    sonst alle anderen auf). Klartext-Anfragen an den HTTPS-Port scheitern nur für diese eine Verbindung."""
    tls = True

    def __init__(self, adresse, klasse, kontext):
        super().__init__(adresse, klasse)
        self.socket = kontext.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)

    def finish_request(self, request, client_address):
        import ssl
        request.settimeout(15)
        try:
            request.do_handshake()
        except (ssl.SSLError, OSError):
            return
        request.settimeout(None)
        super().finish_request(request, client_address)


def baue_server(handler, hub, web_ordner, zeichnungen, adresse, tls=None):
    klasse = type(handler.__name__, (handler,), {"hub": hub, "web_ordner": web_ordner,
                                                 "zeichnungen_stamm": zeichnungen})
    server = _TlsServer(adresse, klasse, tls) if tls is not None else ThreadingHTTPServer(adresse, klasse)
    server.daemon_threads = True
    return server
