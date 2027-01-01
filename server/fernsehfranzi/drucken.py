"""FernsehFranzi 9.0.4 - Drucken mit Freigabe: Das Kind schickt ein fertiges Blatt, die Eltern sagen ja, dann geht es an den Drucker.

Der Fernseher macht aus Bild, Foto oder Urkunde ein A4-Blatt als JPEG (web/js/druckblatt.js) - genau dieses Blatt sehen die Eltern
und genau dieses druckt der Drucker. Gesprochen wird IPP direkt mit dem Drucker (Port 631, wie es jeder WLAN-Drucker mit AirPrint
oder „Mopria“ versteht): keine Druckwarteschlange, kein Treiber. Drucker, die kein JPEG verstehen (viele Epson), bekommen das Blatt
als PWG-Raster; ffmpeg packt das Bild dafür aus, den Rest macht die Standardbibliothek.

Einstellung ``drucken`` (gehört dem Gerät): ``{"aktiv": bool, "adresse": "ipp://…/ipp/print", "name": "…", "farbe": bool}``, ab Werk aus.
Ablage: ``drucken/bitten.json`` und je offener Bitte ``drucken/<nr>.jpg``. Ein Bild bleibt nur, bis es gedruckt oder abgelehnt ist.
Zustände: offen → druckt → gedruckt | fehler (noch einmal möglich) · offen → nein.
"""
import hashlib
import itertools
import logging
import os
import re
import shutil
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from . import daten

log = logging.getLogger("fernsehfranzi")

VORGABE = {"aktiv": False, "adresse": "", "name": "", "farbe": True}
ARTEN = {"malen": "gemaltes Bild", "ausmalbild": "Ausmalbild", "foto": "Foto", "urkunde": "Urkunde", "tuxpaint": "Bild aus Tux Paint", "jahrbuch": "Seite aus dem Jahrbuch"}
BLATT_MAX = 8 * 1024 * 1024
OFFEN_MAX = 20                         # so viele Bitten dürfen gleichzeitig warten (kein Tageslimit, so gewünscht)
VERLAUF_MAX = 20
FERTIG = ("gedruckt", "nein")
AUFPASSEN_S, ABSTAND_S = 180, 3
TUX_NAME = re.compile(r"[0-9]{8,20}\.png")

GRUENDE = (("media-jam", "Papierstau"), ("media-empty", "das Papier ist leer"), ("media-needed", "Papier fehlt"), ("input-tray-missing", "das Papierfach fehlt"),
           ("cover-open", "eine Klappe ist offen"), ("door-open", "eine Klappe ist offen"), ("marker-supply-empty", "die Tinte ist leer"),
           ("marker-waste-full", "der Resttintenbehälter ist voll"), ("paused", "der Drucker ist angehalten"), ("shutdown", "der Drucker ist aus"))


class DruckFehler(Exception):
    """Text ist für die Eltern gedacht."""


# ---------------------------------------------------------------- Einstellung
def einstellungen(einst):
    return dict(VORGABE, **{k: v for k, v in (einst if isinstance(einst, dict) else {}).items() if k in VORGABE})


def pruefe(einst):
    if not isinstance(einst, dict) or set(einst) - set(VORGABE):
        raise ValueError("Drucken: ungültige Angaben.")
    e = einstellungen(einst)
    if not isinstance(e["aktiv"], bool) or not isinstance(e["farbe"], bool) or not isinstance(e["name"], str) or len(e["name"]) > 80:
        raise ValueError("Drucken: an/aus, farbig ja/nein und ein kurzer Name.")
    e["adresse"] = adresse(e["adresse"]) if e["adresse"] else ""
    if e["aktiv"] and not e["adresse"]:
        raise ValueError("Bitte zuerst den Drucker auswählen.")
    return e


def adresse(text):
    """Nur der Name, eine IP-Adresse oder „ipp://…/ipp/print“ -> vollständige ipp-Adresse."""
    text = str(text or "").strip()
    if len(text) > 200 or re.search(r"[\s@\"'<>\\]", text):
        raise ValueError("Diese Drucker-Adresse sieht nicht richtig aus.")
    try:
        teile = urlsplit(text if "://" in text else "ipp://" + text)
        port = teile.port or 631
    except ValueError:
        raise ValueError("Diese Drucker-Adresse sieht nicht richtig aus.") from None
    if teile.scheme not in ("ipp", "http") or not teile.hostname:
        raise ValueError("Die Adresse vom Drucker beginnt mit ipp:// oder ist nur sein Name.")
    wirt = "[%s]" % teile.hostname if ":" in teile.hostname else teile.hostname
    return "ipp://%s%s%s" % (wirt, "" if port == 631 else ":%d" % port, teile.path if len(teile.path) > 1 else "/ipp/print")


# ---------------------------------------------------------------- IPP (RFC 8010/8011), nur was hier gebraucht wird
DRUCKEN, STAND_AUFTRAG, STAND_DRUCKER = 0x0002, 0x0009, 0x000B
_GANZ, _JA, _AUFZAEHLUNG, _TEXT, _NAME, _WORT, _URI, _ZEICHEN, _SPRACHE, _MIME = 0x21, 0x22, 0x23, 0x41, 0x42, 0x44, 0x45, 0x47, 0x48, 0x49


def _attribut(art, name, *werte):
    aus = b""
    for i, w in enumerate(werte):
        roh = struct.pack(">i", w) if art in (_GANZ, _AUFZAEHLUNG) else (b"\1" if w else b"\0") if art == _JA else str(w).encode()
        n = b"" if i else name.encode()
        aus += struct.pack(">BH", art, len(n)) + n + struct.pack(">H", len(roh)) + roh
    return aus


def anfrage(was, uri, mehr=b"", auftrag=b""):
    kopf = _attribut(_ZEICHEN, "attributes-charset", "utf-8") + _attribut(_SPRACHE, "attributes-natural-language", "de") \
        + _attribut(_URI, "printer-uri", uri)
    return struct.pack(">BBHI", 2, 0, was, 1) + b"\x01" + kopf + mehr + (b"\x02" + auftrag if auftrag else b"") + b"\x03"


def lies_antwort(roh):
    """(Status, {Attribut: [Werte]}) - alle Gruppen zusammen; Unverständliches bleibt Bytes."""
    if len(roh) < 9:
        raise DruckFehler("Der Drucker antwortet unverständlich.")
    status, i, werte, name = struct.unpack(">H", roh[2:4])[0], 8, {}, ""
    try:
        while i < len(roh):
            art = roh[i]
            i += 1
            if art == 0x03:
                break
            if art < 0x10:
                continue
            n = struct.unpack(">H", roh[i:i + 2])[0]
            if n:
                name = roh[i + 2:i + 2 + n].decode("utf-8", "replace")
            i += 2 + n
            n = struct.unpack(">H", roh[i:i + 2])[0]
            wert = roh[i + 2:i + 2 + n]
            i += 2 + n
            if art in (_GANZ, _AUFZAEHLUNG) and n == 4:
                wert = struct.unpack(">i", wert)[0]
            elif art == _JA and n == 1:
                wert = wert == b"\1"
            elif 0x41 <= art <= 0x49:
                wert = wert.decode("utf-8", "replace")
            werte.setdefault(name, []).append(wert)
    except struct.error:
        raise DruckFehler("Der Drucker antwortet unverständlich.") from None
    return status, werte


_VERSCHLUESSELT = set()                 # Drucker, die nur mit TLS reden (merkt sich der Server bis zum Neustart)


def _tls():
    """Drucker haben selbst ausgestellte Zertifikate, die niemand prüfen kann - verschlüsselt ist es trotzdem, und nur im Heimnetz."""
    k = ssl.create_default_context()
    k.check_hostname, k.verify_mode = False, ssl.CERT_NONE
    return k


def frage(uri, was, timeout=15, inhalt=None, **mehr):
    teil = urlsplit(uri)
    sicher = uri in _VERSCHLUESSELT
    ziel = "%s://%s:%d%s" % ("https" if sicher else "http", "[%s]" % teil.hostname if ":" in teil.hostname else teil.hostname, teil.port or 631, teil.path)
    kopf = anfrage(was, "ipps" + uri[3:] if sicher else uri, **mehr)
    laenge = len(kopf)
    if inhalt:                                           # ein Blatt kann 40 MB haben: aus der Datei senden, nicht aus dem Speicher
        laenge += inhalt.seek(0, os.SEEK_END)
        inhalt.seek(0)
    daten_ = itertools.chain((kopf,), iter(lambda: inhalt.read(65536), b"")) if inhalt else kopf
    a = urllib.request.Request(ziel, data=daten_, headers={"Content-Type": "application/ipp", "Content-Length": str(laenge)})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=_tls())).open(a, timeout=timeout) as antwort:
            return lies_antwort(antwort.read(1_000_000))
    except urllib.error.HTTPError as f:
        if f.code == 426 and not sicher:                 # „Upgrade Required“: viele Epson sprechen nur verschlüsselt
            _VERSCHLUESSELT.add(uri)
            return frage(uri, was, timeout=timeout, inhalt=inhalt, **mehr)
        raise DruckFehler("Der Drucker lehnt ab (HTTP %d). Stimmt die Adresse?" % f.code) from None
    except (urllib.error.URLError, OSError):
        raise DruckFehler("Der Drucker ist nicht erreichbar. Ist er eingeschaltet und im WLAN?") from None


def _grund(werte):
    gruende = " ".join(str(g) for g in werte.get("printer-state-reasons", []) + werte.get("job-printer-state-reasons", []) + werte.get("job-state-reasons", []))
    return next((text for wort, text in GRUENDE if wort in gruende), "")


def drucker_info(uri):
    status, w = frage(uri, STAND_DRUCKER, timeout=8, mehr=_attribut(
        _WORT, "requested-attributes", "printer-make-and-model", "printer-info", "printer-state", "printer-state-reasons",
        "document-format-supported", "print-color-mode-supported", "pwg-raster-document-resolution-supported", "pwg-raster-document-type-supported"))
    if status >= 0x0400:
        raise DruckFehler("Unter dieser Adresse meldet sich kein passender Drucker.")
    formate = [str(f) for f in w.get("document-format-supported", [])]
    art, dpi, typen = "jpeg" if "image/jpeg" in formate else "", 0, [str(t) for t in w.get("pwg-raster-document-type-supported", [])]
    if not art and "image/pwg-raster" in formate and {"srgb_8", "sgray_8"} & set(typen):
        dpis = sorted(x for x, y, einheit in (struct.unpack(">iib", r) for r in w.get("pwg-raster-document-resolution-supported", [])
                                              if isinstance(r, bytes) and len(r) == 9) if x == y and einheit == 3 and 100 <= x <= 600)
        if dpis:
            art, dpi = "raster", next((x for x in dpis if x >= 300), dpis[-1])
    return {"modell": str((w.get("printer-make-and-model") or w.get("printer-info") or ["Drucker"])[0])[:80], "passt": bool(art), "format": art, "dpi": dpi, "typen": typen,
            "bereit": (w.get("printer-state") or [3])[0] != 5, "grund": _grund(w), "farbe": "color" in w.get("print-color-mode-supported", ["color"])}


def drucke(uri, jpeg, titel, farbe=True):
    """Blatt abschicken. Rückgabe: Nummer des Auftrags beim Drucker."""
    info = drucker_info(uri)                             # klein vorweg: Format, und ob der Drucker verschlüsselt reden will
    if not info["passt"]:
        raise DruckFehler("Dieser Drucker versteht unsere Blätter nicht.")
    with tempfile.TemporaryFile() as blatt:
        if info["format"] == "jpeg":
            blatt.write(jpeg)
        else:
            raster(jpeg, blatt, info["dpi"], "srgb_8" in info["typen"] and (farbe or "sgray_8" not in info["typen"]))
        return _abschicken(uri, blatt, "image/jpeg" if info["format"] == "jpeg" else "image/pwg-raster", titel, farbe)


def _abschicken(uri, blatt, typ, titel, farbe):
    status, w = frage(uri, DRUCKEN, timeout=180, inhalt=blatt,
                      mehr=_attribut(_NAME, "requesting-user-name", "FernsehFranzi") + _attribut(_NAME, "job-name", titel[:100])
                      + _attribut(_MIME, "document-format", typ),
                      auftrag=_attribut(_GANZ, "copies", 1) + _attribut(_WORT, "media", "iso_a4_210x297mm") + _attribut(_AUFZAEHLUNG, "orientation-requested", 3)
                      + _attribut(_WORT, "print-color-mode", "color" if farbe else "monochrome") + _attribut(_WORT, "print-scaling", "fit"))
    if status == 0x040A:
        raise DruckFehler("Dieser Drucker versteht unsere Blätter nicht.")
    if status >= 0x0400:
        raise DruckFehler("Der Drucker nimmt das Blatt nicht an (%s)." % (_grund(w) or "Fehler %04x" % status))
    return (w.get("job-id") or [0])[0]


# ---------------------------------------------------------------- PWG-Raster (PWG 5102.4): ein A4-Blatt, Zeile für Zeile
def _raster_kopf(breite, hoehe, dpi, farbe):
    k, je = bytearray(1796), 3 if farbe else 1
    k[0:9] = b"PwgRaster"
    for wo, wert in ((276, dpi), (280, dpi), (340, 1), (352, 595), (356, 842), (372, breite), (376, hoehe), (384, 8), (388, 8 * je),
                     (392, breite * je), (400, 19 if farbe else 18), (420, je), (452, 1), (456, 1), (460, 1)):
        struct.pack_into(">I", k, wo, wert)
    k[1732:1750] = b"iso_a4_210x297mm\0\0"
    return b"RaS2" + bytes(k)


def _wdh(pixel, n):
    """n gleiche Bildpunkte."""
    return (b"\x7f" + pixel) * (n // 128) + (bytes((n % 128 - 1,)) + pixel if n % 128 else b"")


_LAUF = {je: re.compile(b"(?s)(.{%d})\\1{7,}" % je) for je in (1, 3)}


def raster_zeile(z, je):
    """Gleichfarbige Strecken als Wiederholung, dazwischen die Bildpunkte, wie sie sind. Die Suche macht das re-Modul (schnell genug
    für einen Pi 3). Ein Fund darf mitten im Bildpunkt beginnen: Innerhalb der Strecke ist trotzdem jeder ganze Bildpunkt gleich."""
    n = len(z) // je
    if z == z[:je] * n:
        return _wdh(z[:je], n)
    aus, bis = [], 0

    def einzeln(ende):
        for a in range(bis, ende, 128):
            b = min(a + 128, ende)
            aus.append((bytes((257 - (b - a),)) if b - a > 1 else b"\0") + z[a * je:b * je])
    for m in _LAUF[je].finditer(z):
        a, b = -(-m.start() // je), m.end() // je
        einzeln(a)
        aus.append(_wdh(z[a * je:(a + 1) * je], b - a))
        bis = b
    einzeln(n)
    return b"".join(aus)


def raster(jpeg, ziel, dpi, farbe):
    breite, hoehe, je = int(210 * dpi / 25.4), int(297 * dpi / 25.4), 3 if farbe else 1
    ziel.write(_raster_kopf(breite, hoehe, dpi, farbe))
    with tempfile.TemporaryFile() as ein:
        ein.write(jpeg)
        ein.seek(0)
        try:
            p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "mjpeg", "-i", "pipe:0", "-frames:v", "1", "-vf", "scale=%d:%d" % (breite, hoehe),
                                  "-pix_fmt", "rgb24" if farbe else "gray", "-f", "rawvideo", "pipe:1"], stdin=ein, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            raise DruckFehler("Auf diesem Gerät fehlt das Programm ffmpeg, das der Drucker für Bilder braucht.") from None
        with p:
            alt, mal, zeilen = None, 0, 0
            for z in iter(lambda: p.stdout.read(breite * je), b""):
                if len(z) != breite * je:
                    break
                zeilen += 1
                if z == alt and mal < 256:
                    mal += 1
                    continue
                if alt is not None:
                    ziel.write(bytes((mal - 1,)) + raster_zeile(alt, je))
                alt, mal = z, 1
            if alt is not None:
                ziel.write(bytes((mal - 1,)) + raster_zeile(alt, je))
    if zeilen != hoehe:
        raise DruckFehler("Das Blatt ließ sich nicht für den Drucker umwandeln.")


def auftrag_stand(uri, nummer):
    """(„fertig“ | „laeuft“ | „weg“, Grund). Kennt der Drucker den Auftrag nicht mehr, ist er durch."""
    status, w = frage(uri, STAND_AUFTRAG, timeout=8, mehr=_attribut(_GANZ, "job-id", nummer) + _attribut(
        _WORT, "requested-attributes", "job-state", "job-state-reasons", "job-printer-state-reasons"))
    if status in (0x0406, 0x0407):
        return "fertig", ""
    zustand = (w.get("job-state") or [5])[0]
    grund = _grund(w)
    if zustand in (5, 6) and not grund:
        grund = _grund(frage(uri, STAND_DRUCKER, timeout=8, mehr=_attribut(_WORT, "requested-attributes", "printer-state-reasons"))[1])
    return ("fertig" if zustand == 9 else "weg" if zustand in (7, 8) else "laeuft"), grund


def suche(lauf=subprocess.run):
    """Drucker im WLAN (Bonjour/mDNS) mit dem Werkzeug von CUPS. Rückgabe: Adressen."""
    try:
        aus = lauf(["ippfind", "-T", "5", "_ipp._tcp"], capture_output=True, text=True, timeout=12).stdout
    except FileNotFoundError:
        raise DruckFehler("Auf diesem Gerät fehlt das Suchprogramm. Bitte die Adresse vom Drucker selbst eintragen.") from None
    except (subprocess.TimeoutExpired, OSError):
        raise DruckFehler("Die Suche hat zu lange gedauert. Bitte noch einmal versuchen.") from None
    gefunden = []
    for zeile in aus.splitlines():
        try:
            a = adresse(zeile.strip().replace(".local.:", ".local:"))
        except ValueError:
            continue
        if a not in gefunden:
            gefunden.append(a)
    return gefunden[:8]


def aufrecht(jpeg):
    """Quer gemalte Blätter liegen für den Drucker gedreht. Für die Vorschau (Eltern-Seite, Telegram) sagt ein EXIF-Vermerk
    „so herum anzeigen“ - das Bild selbst bleibt, wie es ist."""
    exif = b"Exif\0\0MM\0*\0\0\0\x08\0\x01" + struct.pack(">HHIHH", 0x0112, 3, 1, 8, 0) + b"\0\0\0\0"
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + jpeg[2:]


# ---------------------------------------------------------------- Bitten
class Druckstelle:
    def __init__(self, hub, schlafen=time.sleep):
        self.hub, self.schlafen = hub, schlafen
        self.ordner = os.path.join(hub.ordner, "drucken")
        self.datei = os.path.join(self.ordner, "bitten.json")
        self.sperre = threading.RLock()
        self.am_drucker = threading.Lock()              # ein Blatt nach dem anderen
        d = daten.lies_json(self.datei, {}) or {}
        self.d = {"nr": int(d.get("nr") or 0), "bitten": [b for b in d.get("bitten") or [] if isinstance(b, dict) and b.get("nr")]}
        for b in self.d["bitten"]:
            if b["stand"] == "druckt":                  # Neustart mitten im Drucken: nicht von selbst noch einmal
                b.update(stand="fehler", grund="Der Fernseher wurde neu gestartet. Kam das Blatt heraus?")

    def einst(self):
        return einstellungen(self.hub.einstellungen.get("drucken"))

    def aktiv(self):
        e = self.einst()
        return bool(e["aktiv"] and e["adresse"])

    def _bild(self, nr):
        return os.path.join(self.ordner, "%d.jpg" % nr)

    def _finde(self, nr):
        b = next((b for b in self.d["bitten"] if b["nr"] == nr), None) if isinstance(nr, int) and not isinstance(nr, bool) else None
        if not b:
            raise ValueError("Diese Druck-Bitte gibt es nicht mehr.")
        return b

    def _speichern(self):
        fertig = [b for b in self.d["bitten"] if b["stand"] in FERTIG]
        weg = {b["nr"] for b in fertig[:-VERLAUF_MAX]}
        self.d["bitten"] = [b for b in self.d["bitten"] if b["nr"] not in weg]
        os.makedirs(self.ordner, exist_ok=True)
        daten.schreibe_json(self.datei, self.d)
        for b in fertig:
            try:
                os.remove(self._bild(b["nr"]))
            except FileNotFoundError:
                pass

    def fuer_kind(self):
        with self.sperre:
            pid = self.hub.postfaecher.aktiv_id()
            return {"aktiv": self.aktiv(), "bitten": [{k: b[k] for k in ("nr", "titel", "art", "stand", "zeit")}
                                                      for b in reversed(self.d["bitten"]) if b["person"] == pid][:8]}

    def bitte(self, titel, art, jpeg, quer=False):
        if not self.aktiv():
            raise ValueError("Drucken ist gerade nicht eingeschaltet.")
        if art not in ARTEN:
            raise ValueError("Das lässt sich nicht drucken.")
        if not jpeg or len(jpeg) > BLATT_MAX or not jpeg.startswith(b"\xff\xd8\xff"):
            raise ValueError("Das Blatt kam nicht richtig an. Bitte noch einmal versuchen.")
        titel = " ".join(str(titel or "").split())[:60] or ARTEN[art]
        pruefsumme = hashlib.sha256(jpeg).hexdigest()[:16]
        with self.sperre:
            wartend = [b for b in self.d["bitten"] if b["stand"] not in FERTIG]
            schon = next((b for b in wartend if b["summe"] == pruefsumme and b["stand"] == "offen"), None)
            if schon:
                return dict(schon, schon=True)
            if len(wartend) >= OFFEN_MAX:
                raise ValueError("Es warten schon %d Blätter. Erst müssen Mama oder Papa nachschauen." % len(wartend))
            nr = self.d["nr"] + 1
            os.makedirs(self.ordner, exist_ok=True)
            with open(self._bild(nr) + ".neu", "wb") as f:
                f.write(jpeg)
            os.replace(self._bild(nr) + ".neu", self._bild(nr))
            b = {"nr": nr, "titel": titel, "art": art, "stand": "offen", "grund": "", "zeit": self.hub.uhr().isoformat(timespec="minutes"),
                 "person": self.hub.postfaecher.aktiv_id(), "name": self.hub.einstellungen.get("name") or "Euer Kind", "summe": pruefsumme, "quer": quer is True}
            self.d["nr"] = nr
            self.d["bitten"].append(b)
            self._speichern()
        self.hub.telegram.melde_eltern("drucken", "🖨️ %s möchte drucken: „%s“ (%s)." % (b["name"], titel, ARTEN[art]), bild=aufrecht(jpeg) if b["quer"] else jpeg,
                                       knoepfe=[[("🖨️ Drucken", "d:%d:j" % nr), ("🚫 Nicht drucken", "d:%d:n" % nr)]], schluessel="druck-%d" % nr)
        log.info("Drucken: Bitte %d (%s, %d KB).", nr, art, len(jpeg) // 1024)
        return dict(b, schon=False)

    def fuer_eltern(self):
        with self.sperre:
            zeig = [{k: b.get(k) for k in ("nr", "titel", "art", "stand", "grund", "zeit", "name")} for b in reversed(self.d["bitten"])]
        return {"einstellung": self.einst(), "bitten": [b for b in zeig if b["stand"] not in FERTIG], "verlauf": [b for b in zeig if b["stand"] in FERTIG]}

    def wartend(self):
        with self.sperre:
            return sum(1 for b in self.d["bitten"] if b["stand"] in ("offen", "fehler"))

    def bild(self, nr):
        with self.sperre:
            b = self._finde(nr)
        try:
            with open(self._bild(b["nr"]), "rb") as f:
                return f.read()
        except FileNotFoundError:
            raise ValueError("Dieses Blatt ist schon weg.") from None

    def vorschau(self, nr):
        roh = self.bild(nr)
        with self.sperre:
            return aufrecht(roh) if self._finde(nr).get("quer") else roh

    def entscheiden(self, nr, ja, von=None):
        """ja = drucken (auch noch einmal nach einem Fehler), sonst ablehnen. Das Drucken läuft im Hintergrund."""
        e = self.einst()
        with self.sperre:
            b = self._finde(nr)
            if b["stand"] not in ("offen", "fehler"):
                raise ValueError("Diese Druck-Bitte ist schon beantwortet.")
            if ja and not e["adresse"]:
                raise ValueError("Es ist kein Drucker eingerichtet.")
            erste_antwort = b["stand"] == "offen"
            b.update(stand="druckt" if ja else "nein", grund="")
            self._speichern()
        wer = (von or {}).get("name") or "Mama oder Papa"
        self.hub.telegram.abschliessen("druck-%d" % nr, "%s „%s“ von %s: %s (%s)." % (
            "🖨️" if ja else "🚫", b["titel"], b["name"], "wird gedruckt" if ja else "nicht gedruckt", wer))
        if erste_antwort:
            self._sage_kind(b, "🖨️ Mama oder Papa sagen ja: „%s“ wird gedruckt!" if ja else "Mama oder Papa sagen: „%s“ wird diesmal nicht gedruckt.")
        log.info("Drucken: Bitte %d %s.", nr, "freigegeben" if ja else "abgelehnt")
        if ja:
            threading.Thread(target=self._drucken, args=(nr, e), daemon=True, name="drucken").start()
        return dict(b)

    def _sage_kind(self, b, text):
        try:
            self.hub.familie.nachricht(text % b["titel"], art="eltern", quelle="Drucken", profil=b["person"])
        except Exception:  # noqa: BLE001 - gibt es das Profil nicht mehr, wird trotzdem gedruckt
            log.exception("Drucken: Bescheid ans Kind")

    def _setze(self, nr, stand, grund=""):
        with self.sperre:
            b = self._finde(nr)
            b.update(stand=stand, grund=grund)
            self._speichern()
            return dict(b)

    def _drucken(self, nr, e):
        try:
            with self.am_drucker:
                self._drucken_warten(nr, e)
        except DruckFehler as fehler:
            b = self._setze(nr, "fehler", str(fehler))
            log.warning("Drucken: Bitte %d: %s", nr, fehler)
            self.hub.telegram.melde_eltern("drucken", "🖨️ „%s“ kam nicht aus dem Drucker: %s Noch einmal geht im Elternbereich (Familie & Post → Drucken)." % (b["titel"], fehler))
        except Exception:  # noqa: BLE001 - die Bitte darf nicht ewig auf „druckt“ stehen
            log.exception("Drucken: Bitte %d", nr)
            self._setze(nr, "fehler", "Unerwarteter Fehler beim Drucken.")

    def _drucken_warten(self, nr, e):
        with self.sperre:
            titel = self._finde(nr)["titel"]
        nummer = drucke(e["adresse"], self.bild(nr), titel, e["farbe"])
        zuletzt = ""
        for _ in range(AUFPASSEN_S // ABSTAND_S if nummer else 0):
            self.schlafen(ABSTAND_S)
            try:
                stand, zuletzt = auftrag_stand(e["adresse"], nummer)
            except DruckFehler:                          # kurz nicht erreichbar - der Auftrag ist aber schon dort
                continue
            if stand == "fertig":
                break
            if stand == "weg":
                raise DruckFehler("Der Druck wurde abgebrochen%s." % (" – " + zuletzt if zuletzt else ""))
            if zuletzt:
                self._setze(nr, "druckt", zuletzt)
        else:
            if zuletzt:
                raise DruckFehler("Der Drucker wartet: %s." % zuletzt)
        self._setze(nr, "gedruckt")
        log.info("Drucken: Bitte %d ist beim Drucker fertig.", nr)

    # ------------------------------------------------------------ Bilder aus Tux Paint
    def _tux(self):
        return self.hub._pfad(os.path.join("programme", "tuxpaint", "bilder", "saved"))

    TUX_LISTE = "uebernommen.json"

    def tux_uebernehmen(self, ziel):
        """9.1: Bilder aus Tux Paint einmal nach „Meine Bilder“ in Malen kopieren (die Originale bleiben liegen). Die Liste merkt
        sich, was schon da war: Löscht das Kind sein Bild in Malen, kommt es nicht wieder."""
        liste = os.path.join(os.path.dirname(self._tux()), self.TUX_LISTE)
        schon, neu = set(daten.lies_json(liste, []) or []), []
        for eintrag in reversed(self.tux_bilder()):
            name = eintrag["datei"]
            m = re.match(r"(\d{8})(\d{6})", name)
            quelle = os.path.join(self._tux(), name)
            if not m or name in schon:
                continue
            os.makedirs(ziel, exist_ok=True)
            stamm, n = "zeichnung-%s-%s" % m.groups(), 1
            neuer = stamm + ".png"
            while os.path.exists(os.path.join(ziel, neuer)):
                n += 1
                neuer = "%s-%d.png" % (stamm, n)
            shutil.copy2(quelle, os.path.join(ziel, neuer))
            neu.append(name)
        if neu:
            daten.schreibe_json(liste, sorted(schon | set(neu)))
            log.info("Tux Paint: %d Bilder nach „Meine Bilder“ übernommen.", len(neu))
        return len(neu)

    def tux_bilder(self):
        """Nur, was noch nicht unter „Meine Bilder“ steht - sonst gäbe es jedes Bild zweimal."""
        schon = set(daten.lies_json(os.path.join(os.path.dirname(self._tux()), self.TUX_LISTE), []) or [])
        try:
            namen = sorted((n for n in os.listdir(self._tux()) if TUX_NAME.fullmatch(n) and n not in schon), reverse=True)
        except OSError:
            return []
        return [{"datei": n, "url": "/api/drucken/tux-bild?datei=" + n} for n in namen[:60]]

    def tux_bild(self, name):
        if not TUX_NAME.fullmatch(str(name or "")):
            raise ValueError("Dieses Bild gibt es nicht.")
        try:
            with open(os.path.join(self._tux(), name), "rb") as f:
                return f.read()
        except FileNotFoundError:
            raise ValueError("Dieses Bild gibt es nicht mehr.") from None
