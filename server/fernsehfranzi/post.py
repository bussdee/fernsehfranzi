"""FernsehFranzi 8.0.304 - E-Mail fürs Kind: ein eigenes Postfach beim eigenen Webhoster, nur am Fernseher.

Regeln (Sebastian, 22.12.2026):
  * Das Kind schreibt nur an Kontakte, die die Eltern freigegeben haben, und liest nur deren Mails.
  * Jede Mail des Kindes (auch mit Bild) wartet, bis Mama oder Papa sie freigeben. Sie dürfen den Text vorher ändern oder
    das Bild entfernen - oder die Mail nicht senden.
  * Mails von Unbekannten sieht nur der Elternbereich; dort lässt sich der Absender mit einem Tipp freigeben.
  * Die Eltern sehen das ganze Postfach.

Dateien im Datenordner:
  post-konto.json  Server, Ports, Benutzer, Passwort (nur der Server liest es; nie an Browser oder Sicherung)
  post.json        Kontakte und Nachrichten (in der Sicherung)
  post/            Bilder aus Mails und Bilder, die das Kind verschickt

Abruf: IMAP über TLS, nur lesen (BODY.PEEK, das Postfach am Server bleibt unverändert), je Runde höchstens ABRUF_JE neue
Mails ab der zuletzt gesehenen UID. Senden: SMTP über TLS (Port 465) oder STARTTLS (andere Ports).
HTML-Mails werden nie angezeigt, nur ihr Text. Anhänge: Bilder bis ANHANG_MAX werden gespeichert, alles andere nur genannt.

v9 (P18): Das Kind darf eine neue Adresse vorschlagen; sie wird erst mit der Freigabe zum Kontakt. Nachrichten bilden Fäden
(``faeden``). Alle Änderungen an post.json laufen unter ``_SPERRE``; während des Versands steht eine Mail auf „sendet“ und die
Sperre ist frei, damit ein Abruf in der Zwischenzeit nichts überschreibt und niemand zweimal sendet.
"""
import email
import email.policy
import email.utils
import functools
import imaplib
import logging
import os
import re
import secrets
import smtplib
import ssl
import threading
from collections import Counter
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, getaddresses, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

from . import bilder as bilder_mod, daten as daten_mod

log = logging.getLogger("fernsehfranzi.post")

DATEI = "post.json"
KONTO = "post-konto.json"
ORDNER = "post"
NACHRICHTEN_MAX = 400
KONTAKTE_MAX = 40
TEXT_MAX = 4000              # gespeicherter Text einer Mail
KIND_TEXT_MAX = 1500         # so viel schreibt das Kind höchstens
BETREFF_MAX = 120
ANHANG_MAX = 5 * 1024 * 1024
BILDER_MAX = 6               # je empfangener Mail
BILDER_KIND = 3              # je Mail des Kindes
BILDPUNKTE_MAX = 25_000_000  # mehr entpackt der kleine Pi nicht
MAIL_MAX = 12 * 1024 * 1024  # größere Mails: nur Absender und Betreff holen
TEILE_MAX = 2000             # mehr „--“-Zeilen: nur der Kopf der Mail
HTML_MAX = 400_000
WARTEN_MAX = 20
VERSUCHE_MAX = 5             # so oft fragt der Abruf nach einer Mail, die der Server nicht herausgibt
ABRUF_JE = 30
ABRUF_S = 300
ZEIT_S = 30
BILD_TYPEN = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}
HOST = re.compile(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+\Z")
ADRESSE = re.compile(r"[^@\s<>\"',;]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}\Z")
LOKAL = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*\Z")      # Teil vor dem @
STATUS = ("neu", "gelesen", "unbekannt", "wartet", "sendet", "gesendet", "abgelehnt", "fehler")
UNTERBROCHEN = "Beim Senden ging der Fernseher aus. Vielleicht ist die Mail schon angekommen – bitte kurz nachfragen."
_SPERRE = threading.RLock()                  # für jede Änderung an post.json
_UNTERWEGS = set()                           # (Ordner, Nachricht), die gerade versendet werden
KONTO_VORGABE = {"aktiv": False, "imap_host": "", "imap_port": 993, "smtp_host": "", "smtp_port": 465, "benutzer": "",
                 "passwort": "", "absender": ""}


def _gesperrt(tun):
    @functools.wraps(tun)
    def lauf(*a, **k):
        with _SPERRE:
            return tun(*a, **k)
    return lauf


# ------------------------------------------------------------------ Konto
def konto_lade(wurzel):
    k = dict(KONTO_VORGABE)
    k.update({a: b for a, b in (daten_mod.lies_json(os.path.join(wurzel, KONTO), {}) or {}).items() if a in KONTO_VORGABE})
    return k


def konto_fuer_eltern(wurzel):
    k = konto_lade(wurzel)
    ok = bereit(k)
    passwort = bool(k.pop("passwort"))
    return dict(k, passwort_gesetzt=passwort, bereit=ok)


def bereit(k):
    return bool(k.get("imap_host") and k.get("smtp_host") and k.get("benutzer") and k.get("passwort"))


def konto_speichern(wurzel, angaben):
    """Eltern ändern das Konto. Ein leeres Passwort behält das alte."""
    alt = konto_lade(wurzel)
    neu = dict(alt)
    a = angaben or {}
    for feld in ("imap_host", "smtp_host"):
        if feld in a:
            wert = str(a[feld] or "").strip().lower()
            if wert and not HOST.fullmatch(wert):
                raise ValueError("Der Server-Name sieht nicht richtig aus (z. B. mail.beispiel.de).")
            neu[feld] = wert
    for feld in ("imap_port", "smtp_port"):
        if feld in a:
            try:
                wert = int(a[feld])
            except (TypeError, ValueError):
                raise ValueError("Der Port muss eine Zahl sein.") from None
            if not 1 <= wert <= 65535:
                raise ValueError("Der Port muss zwischen 1 und 65535 liegen.")
            neu[feld] = wert
    if "benutzer" in a:
        wert = str(a["benutzer"] or "").strip()
        if wert and not ADRESSE.fullmatch(wert):
            raise ValueError("Der Benutzer ist die E-Mail-Adresse des Postfachs.")
        neu["benutzer"] = wert
    if "absender" in a:
        neu["absender"] = " ".join(str(a["absender"] or "").split())[:40]
    if a.get("passwort"):
        if not isinstance(a["passwort"], str) or len(a["passwort"]) > 200:
            raise ValueError("Das Passwort ist zu lang.")
        neu["passwort"] = a["passwort"]
    if "aktiv" in a:
        neu["aktiv"] = bool(a["aktiv"])
    if neu["aktiv"] and not bereit(neu):
        raise ValueError("Zum Einschalten fehlen noch Server, Benutzer oder Passwort.")
    pfad = os.path.join(wurzel, KONTO)
    daten_mod.schreibe_json(pfad, neu)
    try:
        os.chmod(pfad, 0o600)
    except OSError:
        pass
    return konto_fuer_eltern(wurzel)


# ------------------------------------------------------------------ Kontakte und Nachrichten
def lade(wurzel):
    d = daten_mod.lies_json(os.path.join(wurzel, DATEI), {}) or {}
    nachrichten = [n for n in d.get("nachrichten") or [] if isinstance(n, dict) and n.get("id")]
    for n in nachrichten:                                # Strom weg mitten im Versand: nie still noch einmal senden
        if n.get("status") == "sendet" and (os.path.realpath(wurzel), n["id"]) not in _UNTERWEGS:
            n["status"], n["fehler"] = "fehler", UNTERBROCHEN
    return {"kontakte": [k for k in d.get("kontakte") or [] if isinstance(k, dict) and k.get("id")],
            "nachrichten": nachrichten, "gesperrt": [a for a in d.get("gesperrt") or [] if isinstance(a, str)],
            "uid": int(d.get("uid") or 0), "uidvalidity": str(d.get("uidvalidity") or "")}


def _schreibe(wurzel, d):
    """Zu viele: zuerst fallen erledigte weg. Was noch auf die Eltern wartet, bleibt."""
    zu_viel = len(d["nachrichten"]) - NACHRICHTEN_MAX
    if zu_viel > 0:
        rang = {"unbekannt": 0, "abgelehnt": 0, "neu": 2}         # fremde Mails verdrängen nie eine ungelesene von Oma
        weg = sorted((n for n in d["nachrichten"] if n.get("status") not in ("wartet", "sendet", "fehler")),
                     key=lambda n: rang.get(n.get("status"), 1))[:zu_viel]
        for n in weg:
            _anhaenge_weg(wurzel, n)
        namen = {n["id"] for n in weg}
        d["nachrichten"] = [n for n in d["nachrichten"] if n["id"] not in namen]
    daten_mod.schreibe_json(os.path.join(wurzel, DATEI), d)


def adresse_normal(text):
    return parseaddr(str(text or ""))[1].strip().lower()


def adresse_pruefen(text):
    """Genau eine Adresse, wie jemand sie eintippt. Steuerzeichen, Zeilenumbrüche und Listen sind ein Fehler, keine Einladung zum
    Aufräumen: Sonst landet etwas im Kopf der Mail, das niemand gesehen hat."""
    text = str(text or "")
    if any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError("In der Adresse stehen Zeichen, die da nicht hingehören.")
    lokal, at, domain = text.strip().partition("@")
    if not at or not lokal:
        raise ValueError("In die Adresse gehört ein @, zum Beispiel oma@example.org.")
    try:
        domain = domain.encode("idna").decode("ascii").lower()              # müller.de -> xn--mller-kva.de
    except UnicodeError:
        domain = ""
    if len(lokal) > 64 or not LOKAL.fullmatch(lokal) or len(domain) > 190 or not HOST.fullmatch(domain) \
            or not re.search(r"\.[a-z][a-z0-9-]*[a-z0-9]\Z", domain):
        raise ValueError("Die E-Mail-Adresse sieht nicht richtig aus. Schau sie dir Buchstabe für Buchstabe an.")
    return lokal.lower() + "@" + domain


def betreff_pruefen(text):
    """Ein Betreff ist eine Zeile. Ein Umbruch könnte eine Kopfzeile einschleusen (z. B. Bcc) und wird abgelehnt."""
    text = str(text or "")
    if any(ord(c) < 32 or ord(c) == 127 or c in "\x85\u2028\u2029" for c in text):
        raise ValueError("Der Betreff ist nur eine Zeile lang.")
    return " ".join(text.split())[:BETREFF_MAX]


def _name_sauber(text, grenze):
    return "".join(c for c in " ".join(str(text or "").split()) if c.isprintable())[:grenze]


def kontakt_von(d, adresse):
    a = adresse_normal(adresse)
    return next((k for k in d["kontakte"] if k["adresse"] == a), None)


@_gesperrt
def kontakt_speichern(wurzel, angaben):
    """Neuer oder geänderter Kontakt (Eltern). Ein freigegebener Kontakt darf schreiben und bekommt Mails vom Kind."""
    d = lade(wurzel)
    a = angaben or {}
    name = _name_sauber(a.get("name"), 30)
    roh = str(a.get("adresse") or "")
    if len(getaddresses([roh])) > 1:
        raise ValueError("Bitte nur eine Adresse je Kontakt.")
    adresse = adresse_pruefen(parseaddr(roh)[1] if "<" in roh and not any(ord(c) < 32 for c in roh) else roh)
    if not name:
        raise ValueError("Bitte einen Namen eingeben (so sieht ihn euer Kind).")
    symbol = _name_sauber(a.get("symbol") or "✉️", 8) or "✉️"
    k = next((x for x in d["kontakte"] if x["id"] == a.get("id")), None)
    doppelt = kontakt_von(d, adresse)
    if doppelt and doppelt is not k:
        raise ValueError("Diese Adresse ist schon ein Kontakt (%s)." % doppelt["name"])
    if k is None:
        if len(d["kontakte"]) >= KONTAKTE_MAX:
            raise ValueError("Höchstens %d Kontakte." % KONTAKTE_MAX)
        k = {"id": "k" + secrets.token_hex(5)}
        d["kontakte"].append(k)
    k.update(name=name, adresse=adresse, symbol=symbol)
    d["gesperrt"] = [x for x in d["gesperrt"] if x != adresse]
    for n in d["nachrichten"]:                          # was schon von dieser Adresse kam, darf das Kind jetzt lesen
        if n["richtung"] == "rein" and n.get("status") == "unbekannt" and adresse_normal(n.get("von")) == adresse:
            n["status"] = "neu"
            n["kontakt"] = k["id"]
        elif n["richtung"] == "raus" and not n.get("kontakt") and n.get("an") == adresse:
            n["kontakt"] = k["id"]
    _schreibe(wurzel, d)
    return k


@_gesperrt
def kontakt_loeschen(wurzel, kid):
    d = lade(wurzel)
    d["kontakte"] = [k for k in d["kontakte"] if k["id"] != kid]
    _schreibe(wurzel, d)


@_gesperrt
def adresse_entsperren(wurzel, adresse):
    """Die Eltern nehmen ein „An diese Adresse nicht“ zurück. Das Kind darf sie wieder vorschlagen."""
    d = lade(wurzel)
    d["gesperrt"] = [x for x in d["gesperrt"] if x != str(adresse)]
    _schreibe(wurzel, d)


@_gesperrt
def mail_zeigen(wurzel, nid):
    """Eine zurückgehaltene Mail eines Kontakts (z. B. mit Warnung zum Absender) doch zeigen."""
    d = lade(wurzel)
    n = next((x for x in d["nachrichten"] if x["id"] == nid and x["richtung"] == "rein"), None)
    k = kontakt_von(d, n["von"]) if n else None
    if not k:
        raise ValueError("Diese Mail gibt es nicht mehr.")
    if n["status"] == "unbekannt":
        n["status"], n["kontakt"] = "neu", k["id"]
        _schreibe(wurzel, d)
    return k


def _ordner(wurzel):
    o = os.path.join(wurzel, ORDNER)
    os.makedirs(o, exist_ok=True)
    return o


def anhang_pfad(wurzel, datei):
    if not re.fullmatch(r"[mk][0-9a-f]{10}-\d{1,2}\.(jpg|png|gif|webp)", str(datei or "")):
        return None
    p = os.path.join(wurzel, ORDNER, datei)
    return p if os.path.isfile(p) else None


def _anhaenge_weg(wurzel, n):
    for a in n.get("anhaenge") or []:
        p = anhang_pfad(wurzel, a.get("datei"))
        if p:
            try:
                os.remove(p)
            except OSError:
                pass


@_gesperrt
def nachricht_loeschen(wurzel, nid):
    d = lade(wurzel)
    n = next((x for x in d["nachrichten"] if x["id"] == nid), None)
    if n:
        _anhaenge_weg(wurzel, n)
        d["nachrichten"].remove(n)
        _schreibe(wurzel, d)


# ------------------------------------------------------------------ Mails lesen
class _Text(HTMLParser):
    """Nur der sichtbare Text. Unterschiebt ein Link ein anderes Ziel, als sein Text sagt, steht das echte Ziel dahinter."""
    LEER = frozenset("area base br col embed hr img input link meta source track wbr".split())
    WEG = frozenset("script style head title template noscript svg object iframe".split())
    ABSATZ = frozenset("p div li tr h1 h2 h3 h4 h5 h6 blockquote table ul ol section article".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.teile, self.weg, self.link = [], [], None
        self.offen = Counter()                           # dasselbe wie weg, gezählt: Zigtausend offene Tags dürfen nicht bremsen

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        stil = re.sub(r"\s", "", (a.get("style") or "").lower())
        if tag not in self.LEER and (self.weg or tag in self.WEG or "hidden" in a or "display:none" in stil or "visibility:hidden" in stil):
            self.weg.append(tag)
            self.offen[tag] += 1
        elif tag == "br" or tag in self.ABSATZ:
            self.teile.append("\n")
        elif tag == "a" and not self.weg:
            self.link = (a.get("href") or "", len(self.teile))

    def handle_endtag(self, tag):
        if self.weg:
            while self.offen[tag]:                       # schlampig geschlossenes HTML: bis zum passenden Anfang zurück
                zu = self.weg.pop()
                self.offen[zu] -= 1
                if zu == tag:
                    break
            return
        if tag == "a" and self.link:
            ziel, ab = self.link
            self.link = None
            text = "".join(self.teile[ab:]).strip().lower()
            try:
                host = (urlsplit(ziel).hostname or "").lower()
            except ValueError:
                host = "?"
            if host and text and host not in text and re.sub(r"^www\.", "", host) not in text:
                self.teile.append(" [Link zu %s]" % host[:60])
        elif tag in self.ABSATZ:
            self.teile.append("\n")

    def handle_data(self, data):
        if not self.weg:
            self.teile.append(data)


def html_zu_text(roh):
    """HTML -> schlichter Text (Absätze bleiben, Skripte, Stile und Verstecktes fallen weg). Angezeigt wird nie HTML, geladen nie etwas."""
    t = _Text()
    t.feed(str(roh or "")[:HTML_MAX])
    t.close()
    return "\n".join(" ".join(z.split()) for z in "".join(t.teile).splitlines()).strip()


def _sauber(text, grenze):
    zeilen = [z.rstrip() for z in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    t = re.sub(r"\n{3,}", "\n\n", "\n".join(zeilen)).strip()
    t = "".join(c for c in t if c in "\n\t" or (ord(c) >= 32 and c not in "\x7f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"))
    return t[:grenze]


def ohne_zitat(text):
    """Antworten von Erwachsenen tragen oft die ganze alte Mail mit - das Kind sieht nur den neuen Teil."""
    aus = []
    for z in text.split("\n"):
        if z.startswith(">") or re.match(r"(?i)^(am|on) .{5,80}(schrieb|wrote).{0,40}:$", z.strip()) or z.strip() in ("-----Original Message-----", "-----Ursprüngliche Nachricht-----"):
            break
        aus.append(z)
    return "\n".join(aus).strip() or text


def bild_endung(roh):
    """Endung nach dem Inhalt der Datei (nicht nach ihrem Namen) oder None: kein Bild, das wir zeigen, oder zu groß."""
    if not roh or len(roh) > ANHANG_MAX:
        return None
    if roh[:6] in (b"GIF87a", b"GIF89a") and len(roh) > 10:
        endung, b, h = "gif", int.from_bytes(roh[6:8], "little"), int.from_bytes(roh[8:10], "little")
    else:
        try:
            endung, b, h = bilder_mod.art_und_groesse(roh)
        except Exception:                                # noqa: BLE001 - fremde Bytes: alles Unlesbare ist kein Bild
            return None
    return endung if 0 < b * h <= BILDPUNKTE_MAX else None


def _kennungen(text):
    return re.findall(r"<[^<>\s]{3,190}>", str(text or ""))[-20:]


def _faelschung(m):
    """Der eigene Mail-Server sagt „der Absender ist nicht echt“ (DMARC). Fehlt die Angabe, gilt die Mail wie bisher."""
    return any(re.search(r"\bdmarc\s*=\s*fail\b", str(h), re.I) for h in m.get_all("Authentication-Results", []))


def zerlege(roh, nid):
    """Rohe Mail -> (Felder, [(Dateiname, Bytes, Endung)]) ohne Speichern."""
    if roh.count(b"\n--") > TEILE_MAX:                    # Hunderttausende Teile würden den kleinen Pi minutenlang beschäftigen
        raise ValueError("Die Mail hat zu viele Teile.")
    m = email.message_from_bytes(roh, policy=email.policy.default)
    von_name, von = parseaddr(str(m.get("From", "")))
    try:
        zeit = parsedate_to_datetime(m.get("Date")).astimezone().replace(tzinfo=None) if m.get("Date") else None
    except (TypeError, ValueError, IndexError, OverflowError, OSError):
        zeit = None
    text = ""
    for art in ("plain", "html"):                       # leerer Text-Teil (nur HTML gemeint): dann der HTML-Teil als Text
        teil = m.get_body(preferencelist=(art,))
        if teil is None:
            continue
        try:
            inhalt = teil.get_content()
        except (LookupError, ValueError, AssertionError):
            inhalt = teil.get_payload(decode=True).decode("utf-8", "replace") if teil.get_payload(decode=True) else ""
        text = html_zu_text(inhalt) if art == "html" else inhalt
        if text.strip():
            break
    bilder, sonst = [], []
    for nr, a in enumerate(m.iter_attachments()):
        typ, name = a.get_content_type(), _name_sauber(a.get_filename() or "Anhang", 80)
        roh_a = a.get_payload(decode=True) or b""
        endung = bild_endung(roh_a) if typ in BILD_TYPEN and len(bilder) < BILDER_MAX else None
        if endung:
            bilder.append(("%s-%d.%s" % (nid, len(bilder), endung), roh_a, name))
        else:
            sonst.append(name)
    felder = {"von": adresse_normal(von), "von_name": _name_sauber(von_name, 60),
              "an": ", ".join(adresse_normal(x[1]) for x in getaddresses(m.get_all("To", [])) if x[1])[:300],
              "betreff": _name_sauber(m.get("Subject", ""), BETREFF_MAX),
              "text": _sauber(text, TEXT_MAX), "zeit": (zeit or datetime.now()).isoformat(timespec="seconds"),
              "nicht_gespeichert": sonst[:10], "message_id": str(m.get("Message-ID", "")).strip()[:200]}
    bezug = _kennungen("%s %s" % (m.get("References", ""), m.get("In-Reply-To", "")))
    if bezug:
        felder["bezug"] = bezug
    if _faelschung(m):
        felder["warnung"] = "Der Mail-Server sagt: Der Absender ist vielleicht gefälscht."
    return _speicherbar(felder), [(datei, inhalt, _speicherbar(name)) for datei, inhalt, name in bilder]


def _speicherbar(x):
    """Halbe Zeichen (Surrogate) aus falsch angegebenen Zeichensätzen lassen sich nicht speichern - daraus wird „?“."""
    if isinstance(x, str):
        return x.encode("utf-8", "replace").decode("utf-8")
    if isinstance(x, list):
        return [_speicherbar(y) for y in x]
    return {k: _speicherbar(v) for k, v in x.items()} if isinstance(x, dict) else x


@_gesperrt
def einsortieren(wurzel, roh, uid=None, zu_gross=False, gueltig=None, unlesbar=False):
    """Eine abgerufene Mail speichern. Gibt die Nachricht zurück (oder None, wenn sie schon da ist). Mit ``gueltig``
    (UIDVALIDITY) steht im selben Schreibvorgang, dass sie geholt ist: Stromausfall bringt sie nicht doppelt."""
    d = lade(wurzel)
    nid = "m" + secrets.token_hex(5)
    felder, bilder = zerlege(roh, nid)
    if zu_gross:
        felder["text"] = "Diese Mail ist zu groß für den Fernseher. Ihr findet sie im Postfach beim Anbieter."
    if unlesbar:
        felder["text"] = "Diese Mail ließ sich nicht lesen. Ihr findet sie im Postfach beim Anbieter."
    if felder["message_id"] and any(n.get("message_id") == felder["message_id"] for n in d["nachrichten"]):
        return None
    k = kontakt_von(d, felder["von"])
    n = dict(felder, id=nid, richtung="rein", status="neu" if k and not felder.get("warnung") else "unbekannt",
             kontakt=k["id"] if k and not felder.get("warnung") else "",
             anhaenge=[], uid=uid)
    if bilder:
        o = _ordner(wurzel)
        for datei, inhalt, name in bilder:
            with open(os.path.join(o, datei), "wb") as f:
                f.write(inhalt)
            n["anhaenge"].append({"datei": datei, "name": name})
    d["nachrichten"].append(n)
    if uid and gueltig:
        d["uid"], d["uidvalidity"] = max(d["uid"] if d["uidvalidity"] == gueltig else 0, uid), gueltig
    _schreibe(wurzel, d)
    return n


def _sicher_einsortieren(wurzel, roh, kopf, uid, zu_gross, gueltig):
    """Eine kaputte Mail hält die anderen nicht auf und verschwindet nicht: Dann kommt wenigstens ihr Kopf an, zur Not nur ein Hinweis."""
    kopf = kopf and re.split(rb"\r?\n\r?\n", kopf, maxsplit=1)[0] + b"\r\n\r\n"
    for inhalt, unlesbar in ((roh, False), (kopf, True), (b"Subject: Unlesbare Mail\r\n\r\n", True)):
        if not inhalt:
            continue
        try:
            return einsortieren(wurzel, inhalt, uid, zu_gross, gueltig, unlesbar)
        except OSError:
            raise
        except Exception:                                # noqa: BLE001 - fremder Inhalt darf alles sein
            log.exception("Eine Mail ließ sich nicht lesen.")
    return None


_NICHT_GEHOLT = {}                                       # (Ordner, UIDVALIDITY, UID) -> wie oft der Server sie nicht herausgab


def abrufen(wurzel, imap=None):
    """Neue Mails holen (nur lesen). Gibt die neuen Nachrichten zurück. Fehler gehen als ValueError raus."""
    imap = imap or imaplib.IMAP4_SSL
    k = konto_lade(wurzel)
    if not (k["aktiv"] and bereit(k)):
        return []
    neu = []
    try:
        verbindung = imap(k["imap_host"], k["imap_port"], ssl_context=ssl.create_default_context(), timeout=ZEIT_S)
    except TypeError:                                    # ältere Python-Versionen kennen timeout= nicht
        verbindung = imap(k["imap_host"], k["imap_port"], ssl_context=ssl.create_default_context())
    except (OSError, imaplib.IMAP4.error) as e:
        raise ValueError("Der Mail-Server ist nicht erreichbar: %s" % _fehlertext(e, k)) from None
    try:
        verbindung.login(k["benutzer"], k["passwort"])
        typ, _ = verbindung.select("INBOX", readonly=True)
        if typ != "OK":
            raise ValueError("Der Posteingang lässt sich nicht öffnen.")
        d = lade(wurzel)
        gueltig = _uidvalidity(verbindung)
        start = d["uid"] if gueltig and gueltig == d["uidvalidity"] else 0
        typ, treffer = verbindung.uid("SEARCH", None, "UID %d:*" % (start + 1))
        uids = sorted(int(x) for x in (treffer[0] or b"").split() if x.isdigit() and int(x) > start) if typ == "OK" else []
        if start == 0 and len(uids) > ABRUF_JE:
            uids = uids[-ABRUF_JE:]                     # erstes Mal: nur die neuesten, nicht das ganze alte Postfach
        for uid in uids[:ABRUF_JE]:
            kopf, roh = _holen(verbindung, uid, "(RFC822.SIZE BODY.PEEK[HEADER])")
            nur_kopf = roh
            groesse = re.search(rb"RFC822\.SIZE (\d+)", kopf)
            zu_gross = bool(groesse and int(groesse.group(1)) > MAIL_MAX)
            if roh and not zu_gross:
                roh = _holen(verbindung, uid, "(BODY.PEEK[])")[1]
            if roh is False or nur_kopf is False:        # „gerade nicht“: beim nächsten Abruf noch einmal, aber nicht ewig
                wer = (os.path.realpath(wurzel), gueltig, uid)
                _NICHT_GEHOLT[wer] = _NICHT_GEHOLT.get(wer, 0) + 1
                if _NICHT_GEHOLT[wer] < VERSUCHE_MAX:
                    raise ValueError("Der Mail-Server gibt eine Mail gerade nicht heraus.")
                del _NICHT_GEHOLT[wer]
                n = _sicher_einsortieren(wurzel, None, nur_kopf or None, uid, False, gueltig)
            else:
                n = _sicher_einsortieren(wurzel, roh, nur_kopf, uid, zu_gross, gueltig) if roh else None
            if n:
                neu.append(n)
            else:
                _stand_merken(wurzel, uid, gueltig)
        if not uids and gueltig and d["uidvalidity"] != gueltig:
            _stand_merken(wurzel, 0, gueltig)
    except (imaplib.IMAP4.error, OSError, ValueError) as e:
        if neu:                                          # Was schon gespeichert ist, muss gemeldet werden. Der Rest kommt beim nächsten Mal
            log.warning("E-Mail: Abruf nach %d Mails unterbrochen: %s", len(neu), _fehlertext(e, k))
            return neu
        if isinstance(e, ValueError):
            raise
        raise ValueError(("Anmeldung am Mail-Server klappt nicht: %s" if isinstance(e, imaplib.IMAP4.error)
                          else "Verbindung zum Mail-Server abgebrochen: %s") % _fehlertext(e, k)) from None
    finally:
        try:
            verbindung.logout()
        except Exception:                                # noqa: BLE001 - schließen darf nie stören
            pass
    return neu


def _holen(verbindung, uid, was):
    """(Antwortzeile, Inhalt) eines FETCH. Inhalt None: die Mail gibt es nicht mehr, False: der Server gab sie gerade nicht her."""
    typ, teile = verbindung.uid("FETCH", str(uid), was)
    if typ != "OK":
        return b"", False
    t = next((t for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None)
    rest = b" ".join(x for x in teile or [] if isinstance(x, bytes))
    return ((t[0] or b"") + b" " + rest, t[1]) if t else (b"", None)


@_gesperrt
def _stand_merken(wurzel, uid, gueltig):
    d = lade(wurzel)
    d["uid"], d["uidvalidity"] = max(d["uid"] if d["uidvalidity"] == gueltig else 0, uid), gueltig
    _schreibe(wurzel, d)


def _fehlertext(e, k=None):
    """Was die Eltern lesen und was im Protokoll steht: verständlich und ohne Zugangsdaten."""
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return "Benutzer oder Passwort stimmen nicht."
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return "Der Mail-Server nimmt diese Adresse nicht an. Bitte die Adresse prüfen."
    text = " ".join(str(e).split())
    for geheim in ((k or {}).get("passwort"), (k or {}).get("benutzer")):
        if geheim:
            text = text.replace(geheim, "•••")
    return text[:200] or type(e).__name__


def _uidvalidity(verbindung):
    try:
        typ, daten = verbindung.response("UIDVALIDITY")
        if typ == "UIDVALIDITY" and daten and daten[0]:
            return daten[0].decode() if isinstance(daten[0], bytes) else str(daten[0])
    except Exception:                                    # noqa: BLE001
        pass
    return ""


# ------------------------------------------------------------------ Mails des Kindes
def entwurf(wurzel, kontakt_id, text, bild=None, jetzt=None):
    """Kurzform (Bilder teilen, 8.x): Text oder ein Bild an einen Kontakt. bild = (Bytes, Endung) oder None."""
    return verfassen(wurzel, kontakt=kontakt_id, text=text, bilder=[bild[0]] if bild else (), jetzt=jetzt)


@_gesperrt
def verfassen(wurzel, kontakt="", an="", an_name="", betreff="", text="", bilder=(), antwort_auf="", marke="", jetzt=None):
    """Das Kind schreibt. Die Mail wartet auf die Freigabe der Eltern - auch an Kontakte. ``an``: neue Adresse, die erst mit der
    Freigabe Kontakt wird. ``marke``: Name des Entwurfs; kommt derselbe noch einmal (Doppeltipp), entsteht keine zweite Mail."""
    d = lade(wurzel)
    schon = next((n for n in d["nachrichten"] if marke and n.get("marke") == marke), None)
    if schon:
        return _mit_name(d, schon)
    k = next((x for x in d["kontakte"] if x["id"] == kontakt), None) if kontakt else None
    if kontakt and not k:
        raise ValueError("Diesem Kontakt kannst du nicht schreiben.")
    if not k:
        an = adresse_pruefen(an)
        k = kontakt_von(d, an)
        if not k and an in d["gesperrt"]:
            raise ValueError("An diese Adresse darfst du nicht schreiben. Frag Mama oder Papa.")
    betreff, text = betreff_pruefen(betreff), _sauber(text, KIND_TEXT_MAX)
    if not text and not bilder:
        raise ValueError("Schreib erst etwas.")
    if sum(1 for n in d["nachrichten"] if n.get("status") == "wartet") >= WARTEN_MAX:
        raise ValueError("Es warten schon viele Mails auf Mama oder Papa. Frag sie, ob sie mal nachschauen.")
    if len(bilder) > BILDER_KIND:
        raise ValueError("Höchstens %d Bilder je Mail." % BILDER_KIND)
    endungen = [bild_endung(b) for b in bilder]
    if None in endungen:
        raise ValueError("Dieses Bild lässt sich nicht verschicken.")
    nid = "m" + secrets.token_hex(5)
    n = {"id": nid, "richtung": "raus", "status": "wartet", "kontakt": k["id"] if k else "", "an": k["adresse"] if k else an, "von": "",
         "betreff": betreff, "text": text, "zeit": (jetzt or datetime.now()).isoformat(timespec="seconds"), "anhaenge": []}
    if not k:
        n["an_name"] = _name_sauber(an_name, 30)
    if marke:
        n["marke"] = marke
    vorher = next((x for x in d["nachrichten"] if x["id"] == antwort_auf), None) if antwort_auf else None
    if vorher and not betreff and vorher.get("betreff"):
        alt = re.sub(r"^((re|aw|fwd?|wg):\s*)+", "", vorher["betreff"], flags=re.I).strip()
        n["betreff"] = betreff_pruefen(("Re: " + " ".join(alt.split()))[:BETREFF_MAX]) if alt else ""
    if vorher and vorher.get("message_id"):
        n["antwort_auf"] = vorher["id"]
        n["bezug"] = (list(vorher.get("bezug") or []) + _kennungen(vorher["message_id"]))[-20:]
    for nr, (roh, endung) in enumerate(zip(bilder, endungen)):
        datei = "%s-%d.%s" % (nid, nr, endung)
        with open(os.path.join(_ordner(wurzel), datei), "wb") as f:
            f.write(roh)
        n["anhaenge"].append({"datei": datei, "name": "bild%s.%s" % ("-%d" % (nr + 1) if nr else "", endung)})
    d["nachrichten"].append(n)
    _schreibe(wurzel, d)
    return _mit_name(d, n)


def _mit_name(d, n):
    k = next((x for x in d["kontakte"] if x["id"] == n.get("kontakt")), None)
    return dict(n, neu=not k, kontakt_name=k["name"] if k else n.get("an_name") or n["an"], kontakt_symbol=k["symbol"] if k else "✉️")


def _ausgehend(d, nid, erlaubt):
    n = next((x for x in d["nachrichten"] if x["id"] == nid), None)
    if not n or n["richtung"] != "raus":
        raise ValueError("Diese Mail gibt es nicht mehr.")
    if n["status"] not in erlaubt:
        raise ValueError("Diese Mail ist schon erledigt.")
    return n


def _brief(wurzel, k, n, kontakt):
    m = EmailMessage()
    m["From"] = formataddr((k["absender"] or "", k["benutzer"]))
    m["To"] = formataddr((kontakt["name"], n["an"]))
    m["Subject"] = n["betreff"]
    m["Date"] = email.utils.formatdate(localtime=True)
    m["Message-ID"] = n["message_id"]
    if n.get("bezug"):
        m["In-Reply-To"] = n["bezug"][-1]
        m["References"] = " ".join(n["bezug"])
    m.set_content(n["text"] or "🖼️")
    for a in n["anhaenge"]:
        p = anhang_pfad(wurzel, a["datei"])
        if p:
            with open(p, "rb") as f:
                endung = p.rsplit(".", 1)[1]
                m.add_attachment(f.read(), maintype="image", subtype="jpeg" if endung == "jpg" else endung, filename=a["name"])
    return m


def senden(wurzel, nid, text=None, ohne_bild=False, betreff=None, smtp_ssl=None, smtp=None, jetzt=None, kontakt=None):
    """Eltern geben frei (Text/Betreff evtl. geändert, Bild evtl. entfernt) - die Mail geht raus. Ist die Adresse neu, gehört zur
    Freigabe der Kontakt: ``kontakt`` = {"name", "symbol"}; ohne ihn bleibt die Mail liegen."""
    smtp_ssl, smtp = smtp_ssl or smtplib.SMTP_SSL, smtp or smtplib.SMTP
    schluessel = (os.path.realpath(wurzel), nid)
    with _SPERRE:
        d = lade(wurzel)
        n = _ausgehend(d, nid, ("wartet", "fehler"))
        k = konto_lade(wurzel)
        if not bereit(k):
            raise ValueError("Das Postfach ist noch nicht eingerichtet.")
        if betreff is not None:
            betreff = betreff_pruefen(betreff)
        wer = next((x for x in d["kontakte"] if x["id"] == n["kontakt"]), None) or kontakt_von(d, n["an"])
        if not wer:
            if kontakt is None:
                raise ValueError("Die Adresse %s ist neu. Bitte zuerst als Kontakt erlauben." % n["an"])
            wer = kontakt_speichern(wurzel, {"name": kontakt.get("name") or n.get("an_name") or n["an"].split("@")[0],
                                             "symbol": kontakt.get("symbol"), "adresse": n["an"]})
            d = lade(wurzel)
            n = _ausgehend(d, nid, ("wartet", "fehler"))
        n["kontakt"] = wer["id"]
        if text is not None:
            neu = _sauber(text, TEXT_MAX)
            if neu != n["text"]:
                n["text"], n["geaendert"] = neu, True         # das Kind soll es erfahren
        if ohne_bild and n["anhaenge"]:
            _anhaenge_weg(wurzel, n)
            n["anhaenge"] = []
        n["betreff"] = (betreff if betreff is not None else n.get("betreff") or "") or "Post von %s" % (k["absender"] or "FernsehFranzi")
        n["message_id"] = email.utils.make_msgid(domain=k["benutzer"].split("@")[-1])
        n["status"] = "sendet"
        n.pop("fehler", None)
        m = _brief(wurzel, k, n, wer)
        _UNTERWEGS.add(schluessel)
        try:
            _schreibe(wurzel, d)
        except BaseException:
            _UNTERWEGS.discard(schluessel)
            raise
    fehler = "Das Senden wurde unterbrochen."
    try:
        try:
            if int(k["smtp_port"]) == 465:
                verbindung = smtp_ssl(k["smtp_host"], k["smtp_port"], context=ssl.create_default_context(), timeout=ZEIT_S)
            else:
                verbindung = smtp(k["smtp_host"], k["smtp_port"], timeout=ZEIT_S)
                verbindung.starttls(context=ssl.create_default_context())
            try:
                verbindung.login(k["benutzer"], k["passwort"])
                verbindung.send_message(m)
            finally:
                try:
                    verbindung.quit()
                except Exception:                        # noqa: BLE001
                    pass
            fehler = ""
        except (OSError, smtplib.SMTPException) as e:
            fehler = _fehlertext(e, k)
            raise ValueError("Die Mail ging nicht raus: %s" % fehler) from None
    finally:
        with _SPERRE:
            try:
                d = lade(wurzel)                         # frisch: In der Zwischenzeit kann Post gekommen sein
                n = next((x for x in d["nachrichten"] if x["id"] == nid), n)
                if fehler:
                    n["status"], n["fehler"] = "fehler", fehler
                else:
                    n["status"], n["gesendet"] = "gesendet", (jetzt or datetime.now()).isoformat(timespec="seconds")
                    n.pop("fehler", None)
                _schreibe(wurzel, d)
            finally:
                _UNTERWEGS.discard(schluessel)
    return n


@_gesperrt
def ablehnen(wurzel, nid, grund="", sperren=False):
    """Nicht senden. ``grund`` liest das Kind. ``sperren``: Diese neue Adresse soll es nicht noch einmal vorschlagen."""
    d = lade(wurzel)
    n = _ausgehend(d, nid, ("wartet", "fehler"))
    n["status"] = "abgelehnt"
    n.pop("fehler", None)
    grund = _name_sauber(grund, 200)
    if grund:
        n["grund"] = grund
    if sperren and not kontakt_von(d, n["an"]) and n["an"] not in d["gesperrt"]:
        d["gesperrt"] = (d["gesperrt"] + [n["an"]])[-50:]
    _schreibe(wurzel, d)
    return n


def gelesen(wurzel, kontakt_id):
    return gelesen_setzen(wurzel, lambda n: n.get("kontakt") == kontakt_id)


@_gesperrt
def gelesen_setzen(wurzel, welche):
    """``welche(n)``: diese empfangenen Mails sind gelesen. Rückgabe: Kontakte, bei denen jetzt nichts Neues mehr liegt."""
    d = lade(wurzel)
    betroffen = set()
    for n in d["nachrichten"]:
        if n["richtung"] == "rein" and n["status"] == "neu" and welche(n):
            n["status"] = "gelesen"
            betroffen.add(n.get("kontakt"))
    if betroffen:
        _schreibe(wurzel, d)
    return betroffen - {n.get("kontakt") for n in d["nachrichten"] if n["richtung"] == "rein" and n["status"] == "neu"}


# ------------------------------------------------------------------ Fäden: Was gehört zusammen?
_VORSATZ = re.compile(r"(?i)^\s*((re|aw|fw|fwd|wg|antw)\s*(\[\d+\])?\s*:\s*)+")


def betreff_kern(text):
    return _VORSATZ.sub("", str(text or "")).strip().lower()


def gegenueber(n):
    """Mit wem? Kontakt, sonst die Adresse."""
    return n.get("kontakt") or (n.get("von") if n["richtung"] == "rein" else n.get("an")) or ""


def faeden(nachrichten):
    """Gruppiert Mails zu Unterhaltungen: gleiche Gegenstelle und Bezug auf eine Mail darin oder gleicher Betreff.
    Rückgabe: Liste von Listen, in der Reihenfolge der ersten Mail. Nur gerechnet, nichts gespeichert."""
    aus, nach_kennung, nach_betreff = [], {}, {}
    for n in sorted(nachrichten, key=lambda n: n.get("zeit") or ""):
        wer = gegenueber(n)
        f = next((nach_kennung[(wer, b)] for b in reversed(n.get("bezug") or []) if (wer, b) in nach_kennung), None)
        kern = betreff_kern(n.get("betreff"))
        if f is None and kern:
            f = nach_betreff.get((wer, kern))
        if f is None:
            f = []
            aus.append(f)
        f.append(n)
        if kern:
            nach_betreff.setdefault((wer, kern), f)
        for b in _kennungen(n.get("message_id")):
            nach_kennung[(wer, b)] = f
    return aus


# ------------------------------------------------------------------ Ansichten
STATUS_KIND = {"wartet": "⏳ Mama oder Papa schauen noch drüber", "sendet": "📤 geht gerade raus", "gesendet": "✔ verschickt",
               "abgelehnt": "✖ nicht verschickt", "fehler": "⏳ Mama oder Papa schauen noch drüber"}


def fuer_tv(wurzel):
    """Gespräche je freigegebenem Kontakt in der Form des Messengers (Telegram-Gespräche)."""
    d = lade(wurzel)
    aus = []
    for k in d["kontakte"]:
        nachrichten = []
        for n in d["nachrichten"]:
            if n.get("kontakt") != k["id"] or n["status"] == "unbekannt":
                continue
            text = n["text"] if n["richtung"] == "raus" else ohne_zitat(n["text"])
            if n["richtung"] == "rein" and n.get("betreff"):
                text = "📌 %s\n%s" % (n["betreff"], text)
            if n["richtung"] == "raus":
                text = "%s\n%s" % (text, STATUS_KIND.get(n["status"], "")) if text else STATUS_KIND.get(n["status"], "")
            e = {"richtung": n["richtung"], "text": text, "zeit": n["zeit"], "mail": True}
            if n["anhaenge"]:
                e["medium"] = {"art": "foto", "url": "/api/post/bild?datei=" + n["anhaenge"][0]["datei"]}
            nachrichten.append(e)
        nachrichten.sort(key=lambda e: e["zeit"])
        aus.append({"id": "mail:" + k["id"], "name": k["name"], "symbol": k["symbol"], "eltern": False, "mail": True,
                    "darf_schreiben": True, "gesperrt": False, "eigene_texte": True,
                    "ungelesen": sum(1 for n in d["nachrichten"] if n.get("kontakt") == k["id"] and n["status"] == "neu"),
                    "nachrichten": nachrichten[-30:], "zuletzt": nachrichten[-1]["zeit"] if nachrichten else ""})
    return aus


def bild_fuer_kind(wurzel, datei):
    """Nur Bilder aus Mails, die das Kind sehen darf."""
    d = lade(wurzel)
    for n in d["nachrichten"]:
        if n["status"] != "unbekannt" and any(a.get("datei") == datei for a in n.get("anhaenge") or []):
            return anhang_pfad(wurzel, datei)
    return None


def fuer_eltern(wurzel):
    d = lade(wurzel)
    namen = {k["id"]: k for k in d["kontakte"]}
    nachrichten = []
    for n in reversed(d["nachrichten"]):
        k = namen.get(n.get("kontakt"))
        nachrichten.append(dict({a: b for a, b in n.items() if a not in ("uid", "message_id", "bezug", "marke")},
                                kontakt_name=("%s %s" % (k["symbol"], k["name"])) if k else ""))
    return {"konto": konto_fuer_eltern(wurzel), "kontakte": d["kontakte"], "nachrichten": nachrichten[:200],
            "wartet": sum(1 for n in d["nachrichten"] if n["status"] in ("wartet", "fehler")),
            "unbekannt": sum(1 for n in d["nachrichten"] if n["status"] == "unbekannt")}


def verbindung_testen(wurzel, imap=None, smtp_ssl=None, smtp=None):
    """Für den Knopf „Verbindung testen“: anmelden bei IMAP und SMTP, nichts lesen, nichts senden."""
    imap, smtp_ssl, smtp = imap or imaplib.IMAP4_SSL, smtp_ssl or smtplib.SMTP_SSL, smtp or smtplib.SMTP
    k = konto_lade(wurzel)
    if not bereit(k):
        raise ValueError("Es fehlen noch Server, Benutzer oder Passwort.")
    ergebnis = []
    try:
        v = imap(k["imap_host"], k["imap_port"], ssl_context=ssl.create_default_context())
        v.login(k["benutzer"], k["passwort"])
        v.logout()
        ergebnis.append("✅ Abrufen (IMAP) klappt.")
    except (OSError, imaplib.IMAP4.error) as e:
        ergebnis.append("⚠️ Abrufen (IMAP): %s" % _fehlertext(e, k))
    try:
        if int(k["smtp_port"]) == 465:
            v = smtp_ssl(k["smtp_host"], k["smtp_port"], context=ssl.create_default_context(), timeout=ZEIT_S)
        else:
            v = smtp(k["smtp_host"], k["smtp_port"], timeout=ZEIT_S)
            v.starttls(context=ssl.create_default_context())
        v.login(k["benutzer"], k["passwort"])
        v.quit()
        ergebnis.append("✅ Senden (SMTP) klappt.")
    except (OSError, smtplib.SMTPException) as e:
        ergebnis.append("⚠️ Senden (SMTP): %s" % _fehlertext(e, k))
    return ergebnis
