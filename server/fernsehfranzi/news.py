"""FernsehFranzi - Kinder-News: nur Quellen, die die Eltern selbst eintragen.

Ab Werk steht keine Adresse drin, also gibt es keine Kachel (Grundsatz 6). Gezeigt werden Überschrift, ein kurzer Text und
das Datum - als reiner Text, ohne Links und fremdes HTML.

v10: Gelesen werden RSS 2.0, RSS 1.0 (RDF) und Atom. ``pruefe_quelle`` sagt den Eltern beim Eintragen sofort, ob eine Adresse geht; eine
normale Internetseite genügt, den Feed dazu sucht sie selbst. Je Quelle gibt es ``optionen`` (Adresse -> aus, bilder, filter). Bilder sind
ab Werk aus; der Fernseher bekommt sie nur verkleinert über ``/api/news/bild`` und nur aus Meldungen eingeschalteter Quellen.
"""
import hashlib
import html.parser
import io
import ipaddress
import logging
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

log = logging.getLogger("fernsehfranzi.news")

MAX_FEEDS = 10
MAX_LAENGE = 500
CACHE_S = 60 * 60
FEHLER_S = 10 * 60                   # eine kaputte Quelle bremst die Kachel höchstens alle 10 Minuten
MAX_BYTES = 2 * 1024 * 1024
BILD_BYTES = 6 * 1024 * 1024
BILD_BREITE = 800
BILDER_MAX = 60
JE_QUELLE = 15
WARTEN_S = 10
FILTER_MAX = 120
UEBLICH = ("/feed/", "/rss.xml", "/feed.xml", "/atom.xml", "/rss")
FEED_ART = re.compile(r"application/(rss|atom|rdf)\+xml", re.I)
MEDIEN = "{http://search.yahoo.com/mrss/}"


def _gueltig(url):
    if not isinstance(url, str) or not url.strip() or len(url) > MAX_LAENGE:
        return False
    try:
        teile = urllib.parse.urlsplit(url.strip())
        return teile.scheme in ("http", "https") and bool(teile.hostname) and not re.search(r"\s", url.strip())
    except ValueError:
        return False


def _optionen(roh, feeds):
    """Nur, was vom Üblichen abweicht, und nur zu eingetragenen Adressen: {url: {"aus": True, "bilder": True, "filter": "bass, gitarre"}}"""
    aus = {}
    for url, o in (roh.items() if isinstance(roh, dict) else ()):
        if url in feeds and isinstance(o, dict):
            e = {k: True for k in ("aus", "bilder") if o.get(k) is True}
            filter_ = ", ".join(_worte(o.get("filter")))[:FILTER_MAX].strip(", ")
            if filter_:
                e["filter"] = filter_
            if e:
                aus[url] = e
    return aus


def _worte(text):
    return [w for w in (re.sub(r"\s+", " ", w).strip() for w in str(text or "").split(",")) if w]


def einstellungen(roh):
    """Ältere Stände (feste Quellen-Liste) werden still verworfen: dann ist einfach keine Adresse eingetragen."""
    roh = roh or {}
    feeds = roh.get("feeds") if isinstance(roh.get("feeds"), list) else []
    aus = []
    for f in feeds:
        if _gueltig(f) and f.strip() not in aus:
            aus.append(f.strip())
    aus = aus[:MAX_FEEDS]
    optionen = _optionen(roh.get("optionen"), aus)
    return {"feeds": aus, "optionen": optionen} if optionen else {"feeds": aus}


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - {"feeds", "optionen"} or not isinstance(roh.get("feeds", []), list) or not isinstance(roh.get("optionen", {}), dict):
        raise ValueError("Kinder-News: bitte nur eine Liste von Adressen.")
    feeds = roh.get("feeds", [])
    if len(feeds) > MAX_FEEDS:
        raise ValueError(f"Kinder-News: höchstens {MAX_FEEDS} Adressen.")
    falsch = [f for f in feeds if not _gueltig(f)]
    if falsch:
        raise ValueError(f"Kinder-News: keine gültige Adresse (http:// oder https://): {str(falsch[0])[:80]}")
    return einstellungen(roh)


def _name(url):
    return urllib.parse.urlsplit(url).hostname.removeprefix("www.")


def _text(wert, n):
    wert = unescape(re.sub(r"<[^>]{0,500}>", " ", unescape(str(wert or ""))))
    wert = re.sub(r"\s+", " ", wert).strip()
    return wert[:n] + ("…" if len(wert) > n else "")


def _baum(roh):
    """Feed -> XML-Wurzel. Verzeiht, was im Netz üblich ist: Leerzeichen davor, Steuerzeichen und HTML-Kürzel wie &nbsp;."""
    if isinstance(roh, str):
        roh = roh.encode("utf-8")
    roh = roh.lstrip()
    if re.search(rb"<!ENTITY", roh[:4096], re.I):                 # aufgeblähte Dateien gar nicht erst entpacken
        raise ValueError("unerlaubte Angaben im Feed")
    try:
        return ET.fromstring(roh)
    except ET.ParseError:
        kopf = re.match(rb"<\?xml[^>]*encoding=[\"']([\w-]+)", roh)
        try:
            text = roh.decode(kopf[1].decode() if kopf else "utf-8", "replace")
        except LookupError:
            text = roh.decode("utf-8", "replace")
        text = re.sub(r"^\ufeff?\s*<\?xml[^>]*\?>", "", text)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
        text = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)(\w+;)?", lambda m: unescape(m[0]).replace("&", "&amp;") if m[1] else "&amp;", text)
        return ET.fromstring(text)


def _ohne_raum(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _kind(knoten, *namen):
    for name in namen:
        for k in knoten:
            if _ohne_raum(k.tag) == name and not (isinstance(k.tag, str) and k.tag.startswith(MEDIEN)):
                wert = "".join(k.itertext()).strip()
                if wert:
                    return wert
    return ""


def _datum(wert):
    wert = (wert or "").strip()
    for lies in (parsedate_to_datetime, lambda w: datetime.fromisoformat(re.sub(r"Z$", "+00:00", w))):
        try:
            d = lies(wert)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError, IndexError):
            continue
    return None


def _bild_von(item, basis):
    """Adresse des Bilds zu einer Meldung: media:content/thumbnail, Anhang oder das erste Bild im Text."""
    kandidaten = []
    for k in item.iter():
        name, art = _ohne_raum(k.tag), (k.get("type") or k.get("medium") or "").lower()
        if isinstance(k.tag, str) and k.tag.startswith(MEDIEN) and name in ("content", "thumbnail") and (not art or "image" in art):
            kandidaten.append(k.get("url"))
        elif name == "enclosure" and art.startswith("image/"):
            kandidaten.append(k.get("url"))
        elif name == "link" and k.get("rel") == "enclosure" and art.startswith("image/"):
            kandidaten.append(k.get("href"))
    for k in item:
        if _ohne_raum(k.tag) in ("description", "encoded", "content", "summary"):
            m = re.search(r"<img[^>]{0,800}?\ssrc=[\"']([^\"']{5,500})[\"']", unescape("".join(k.itertext())), re.I)
            kandidaten.append(m and m[1])
    for url in kandidaten:
        voll = urllib.parse.urljoin(basis, unescape(url).strip()) if url else ""
        if _gueltig(voll):
            return voll
    return ""


def lies_feed(roh, quelle):
    """RSS 2.0, RSS 1.0 oder Atom -> [{titel, text, datum, zeit, quelle, bild, worte}] (höchstens JE_QUELLE, neueste zuerst wie im Feed).
    Der Name kommt aus dem Titel des Feeds."""
    wurzel = _baum(roh)
    if _ohne_raum(wurzel.tag) not in ("rss", "rdf", "feed"):
        raise ValueError("kein Feed")
    kanal = next((k for k in wurzel if _ohne_raum(k.tag) == "channel"), wurzel)
    name = _text(_kind(kanal, "title"), 60)
    if name:
        quelle = dict(quelle, name=name)
    aus = []
    for item in (k for k in wurzel.iter() if _ohne_raum(k.tag) in ("item", "entry")):
        titel = _text(_kind(item, "title"), 160)
        if not titel:
            continue
        datum = _datum(_kind(item, "pubdate", "date", "published", "updated"))
        text = _text(_kind(item, "description", "summary", "encoded", "content"), 360)
        worte = " ".join([titel, text] + [(k.get("term") or "") + " " + (k.text or "") for k in item if _ohne_raum(k.tag) in ("category", "subject")]).lower()
        aus.append({"titel": titel, "text": text, "datum": datum.strftime("%d.%m.") if datum else "", "zeit": datum.timestamp() if datum else 0,
                    "quelle": quelle["name"], "bild": _bild_von(item, quelle.get("url") or ""), "worte": worte})
        if len(aus) >= JE_QUELLE * 4:                             # mit Filter bleibt so noch genug übrig
            break
    return aus


class _FeedSuche(html.parser.HTMLParser):
    """<link rel="alternate" type="application/rss+xml" href="…"> einer normalen Internetseite"""

    def __init__(self):
        super().__init__()
        self.treffer = []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "link" and "alternate" in a.get("rel", "").lower() and FEED_ART.search(a.get("type", "")) and a.get("href"):
            self.treffer.append((a["href"], _text(a.get("title"), 60)))


def feeds_auf(seite, adresse):
    """Feeds, die eine Internetseite nennt: [(Adresse, Name)], ohne Kommentar-Feeds"""
    suche = _FeedSuche()
    suche.feed(seite.decode("utf-8", "replace") if isinstance(seite, bytes) else seite)
    aus = {}
    for href, name in suche.treffer:
        url = urllib.parse.urljoin(adresse, href.strip())
        if _gueltig(url) and not re.search(r"kommentar|comment", url + name, re.I):
            aus.setdefault(url, name)
    return list(aus.items())


def grund(fehler):
    """Warum eine Quelle nicht geht, in einfachen Worten für die Eltern"""
    if isinstance(fehler, urllib.error.HTTPError):
        return {404: "Diese Adresse gibt es dort nicht (mehr).", 410: "Diese Adresse gibt es dort nicht mehr.",
                401: "Die Seite verlangt eine Anmeldung.", 403: "Die Seite lässt FernsehFranzi nicht lesen.",
                429: "Die Seite bittet um eine Pause. Später klappt es wieder."}.get(fehler.code, "Die Seite meldet einen Fehler (%d)." % fehler.code)
    ursache = getattr(fehler, "reason", fehler)
    if isinstance(ursache, socket.gaierror):
        return "Diese Internetadresse gibt es nicht. Ist sie richtig geschrieben?"
    if isinstance(ursache, TimeoutError) or "timed out" in str(ursache):
        return "Die Seite antwortet nicht."
    if isinstance(fehler, (ET.ParseError, ValueError)) and not isinstance(fehler, urllib.error.URLError):
        return "Dort liegt eine normale Internetseite, kein News-Feed (RSS)."
    return "Die Seite ist nicht erreichbar."


def _oeffentlich(host):
    """Bildadressen kommen aus fremden Feeds: nie ins Heimnetz greifen"""
    try:
        adressen = {a[4][0].split("%")[0] for a in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return bool(adressen) and all(ipaddress.ip_address(a).is_global for a in adressen)


class _NurOeffentlich(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _gueltig(newurl) or not _oeffentlich(urllib.parse.urlsplit(newurl).hostname):
            raise ValueError("Umleitung ins Heimnetz")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _verkleinert(roh):
    """Bild -> JPEG, höchstens BILD_BREITE breit (der Pi 3 soll nie ein Riesenfoto auspacken). Ohne PIL gibt es kein Bild."""
    from PIL import Image
    with Image.open(io.BytesIO(roh)) as b:
        if b.width * b.height > 40_000_000 or b.width < 120 or b.height < 80:      # Zählpixel und Riesenbilder
            raise ValueError("Bildgröße passt nicht")
        b.draft("RGB", (BILD_BREITE, BILD_BREITE))
        b = b.convert("RGB")
        b.thumbnail((BILD_BREITE, BILD_BREITE))
        aus = io.BytesIO()
        b.save(aus, "JPEG", quality=82)
        return aus.getvalue()


class News:
    def __init__(self, hub, holer=None, bildholer=None):
        self.hub = hub
        self._cache, self._fehler, self._lock = {}, {}, threading.Lock()
        self._bilder, self._bildadressen = {}, {}
        self._holer = holer or self._netz
        self._bildholer = bildholer or self._bildnetz

    def einstellungen(self):
        return einstellungen(self.hub.einstellungen.get("news"))

    def _an(self):
        e = self.einstellungen()
        return [(u, e.get("optionen", {}).get(u, {})) for u in e["feeds"] if not e.get("optionen", {}).get(u, {}).get("aus")]

    def aktiv(self):
        return bool(self._an())

    def _netz(self, url):
        anfrage = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (FernsehFranzi)",
                                                       "Accept": "application/rss+xml, application/atom+xml, application/xml, text/html;q=0.8, */*;q=0.5"})
        with urllib.request.urlopen(anfrage, timeout=WARTEN_S) as antwort:
            return antwort.read(MAX_BYTES)

    def _bildnetz(self, url):
        if not _oeffentlich(urllib.parse.urlsplit(url).hostname):
            raise ValueError("Bild liegt nicht im Internet")
        anfrage = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (FernsehFranzi)"})
        with urllib.request.build_opener(_NurOeffentlich).open(anfrage, timeout=WARTEN_S) as antwort:
            return antwort.read(BILD_BYTES)

    def _quelle(self, url):
        jetzt = time.time()
        with self._lock:
            treffer, fehler = self._cache.get(url), self._fehler.get(url)
        if treffer and jetzt - treffer[0] < CACHE_S:
            return treffer[1]
        if fehler and jetzt - fehler[0] < FEHLER_S:
            return treffer[1] if treffer else None
        try:
            eintraege = lies_feed(self._holer(url), {"name": _name(url), "url": url})
        except (OSError, ValueError, ET.ParseError) as f:
            log.warning("Kinder-News %s: %s", _name(url), f)
            with self._lock:
                self._fehler[url] = (jetzt, grund(f))
            return treffer[1] if treffer else None
        with self._lock:
            self._cache[url] = (jetzt, eintraege)
            self._fehler.pop(url, None)
        return eintraege

    def _alle(self, urls):
        with ThreadPoolExecutor(max_workers=4) as pool:           # eine langsame Seite hält die anderen nicht auf
            return list(pool.map(self._quelle, urls))

    @staticmethod
    def _gefiltert(eintraege, option):
        worte = [w.lower() for w in _worte(option.get("filter"))]
        return [e for e in eintraege if not worte or any(w in e["worte"] for w in worte)][:JE_QUELLE]

    def liste(self):
        an = self._an()
        if not an:
            raise ValueError("Kinder-News sind ausgeschaltet.")
        eintraege, quellen, fehlen, bildadressen = [], [], [], {}
        for (url, option), e in zip(an, self._alle([u for u, _ in an])):
            if e is None:
                fehlen.append(_name(url))
                continue
            quellen.append(e[0]["quelle"] if e else _name(url))
            for x in self._gefiltert(e, option):
                x = {k: v for k, v in x.items() if k not in ("bild", "worte")} | {"bild": x["bild"] if option.get("bilder") else ""}
                if x["bild"]:
                    nr = hashlib.sha256(x["bild"].encode()).hexdigest()[:20]
                    bildadressen[nr] = x["bild"]
                    x["bild"] = "/api/news/bild?n=" + nr
                eintraege.append(x)
        eintraege.sort(key=lambda e: -e["zeit"])
        with self._lock:
            self._bildadressen = bildadressen
        return {"eintraege": eintraege[:60], "quellen": quellen, "fehlen": fehlen}

    def bild(self, nr):
        """(Art, Daten) - nur für Bilder aus der letzten Liste"""
        with self._lock:
            url, da = self._bildadressen.get(nr), self._bilder.get(nr)
        if not url:
            raise ValueError("Dieses Bild gibt es nicht.")
        if da is None:
            try:
                da = _verkleinert(self._bildholer(url))
            except Exception as f:                                # fremde Bilddaten: was auch immer daran kaputt ist, es gibt eben kein Bild
                log.info("News-Bild von %s: %s", _name(url), f)
                da = b""
            with self._lock:
                while len(self._bilder) >= BILDER_MAX:
                    self._bilder.pop(next(iter(self._bilder)))
                self._bilder[nr] = da
        if not da:
            raise ValueError("Dieses Bild lässt sich nicht zeigen.")
        return "image/jpeg", da

    def _probe(self, url):
        """Adresse lesen und als Feed deuten: (Meldungen, None) oder (None, Inhalt der Seite)"""
        roh = self._holer(url)
        try:
            return lies_feed(roh, {"name": _name(url), "url": url}), None
        except (ValueError, ET.ParseError):
            return None, roh

    def pruefe_quelle(self, adresse):
        """Für „Hinzufügen“ im Elternbereich: {"ok", "url", "name", "anzahl", "vorschau", "mit_bild"}, {"ok": False, "grund"} oder, wenn eine
        Seite mehrere Feeds hat, {"ok": False, "auswahl": [{url, name}]}"""
        adresse = str(adresse or "").strip()
        if adresse and "://" not in adresse:
            adresse = "https://" + adresse
        if not _gueltig(adresse) or "." not in (urllib.parse.urlsplit(adresse).hostname or ""):
            return {"ok": False, "grund": "Das ist keine Internetadresse. Beispiel: www.beispiel.de"}
        fehler = seite = None
        try:
            meldungen, seite = self._probe(adresse)
            if meldungen is not None:
                return self._gefunden(adresse, meldungen)
        except (OSError, ValueError) as f:
            fehler = f
            if not isinstance(f, urllib.error.HTTPError):
                return {"ok": False, "grund": grund(f)}
        gefunden = feeds_auf(seite, adresse) if seite else []
        if not gefunden:                                           # die Startseite fragen, dann die üblichen Stellen
            teile = urllib.parse.urlsplit(adresse)
            start = "%s://%s/" % (teile.scheme, teile.netloc)
            if adresse.rstrip("/") + "/" != start:
                try:
                    meldungen, seite = self._probe(start)
                    gefunden = [(start, "")] if meldungen is not None else feeds_auf(seite, start)
                except (OSError, ValueError):
                    gefunden = []
            if not gefunden:
                gefunden = [(urllib.parse.urljoin(start, p), "") for p in UEBLICH]
        gut = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            for (url, _), m in zip(gefunden[:8], pool.map(self._sicher, [u for u, _ in gefunden[:8]])):
                if m and m not in [x for _, x in gut]:             # /feed/ und /rss zeigen oft dasselbe
                    gut.append((url, m))
        if len(gut) == 1:
            return dict(self._gefunden(*gut[0]), gesucht=True)
        if gut:
            return {"ok": False, "auswahl": [{"url": u, "name": m[0]["quelle"], "titel": m[0]["titel"]} for u, m in gut]}
        return {"ok": False, "grund": (grund(fehler) + " " if fehler else "") + "Auf dieser Seite gibt es keinen News-Feed. "
                                      "Solche Seiten kann FernsehFranzi nicht als News zeigen."}

    def _sicher(self, url):
        try:
            return self._probe(url)[0]
        except (OSError, ValueError):
            return None

    def _gefunden(self, url, meldungen):
        if not meldungen:
            return {"ok": False, "grund": "Der Feed ist da, aber gerade leer."}
        with self._lock:
            self._cache[url] = (time.time(), meldungen)
            self._fehler.pop(url, None)
        return {"ok": True, "url": url, "name": meldungen[0]["quelle"], "anzahl": len(meldungen), "vorschau": [m["titel"] for m in meldungen[:3]],
                "mit_bild": any(m["bild"] for m in meldungen)}

    def stand(self):
        """Für den Elternbereich: je Adresse, ob sie geht, und die neuesten Überschriften"""
        e = self.einstellungen()
        aus = []
        for url, m in zip(e["feeds"], self._alle(e["feeds"])):
            o = e.get("optionen", {}).get(url, {})
            with self._lock:
                fehler = self._fehler.get(url)
            gezeigt = self._gefiltert(m or [], o)
            aus.append({"url": url, "name": m[0]["quelle"] if m else _name(url), "ok": m is not None and not fehler, "grund": fehler[1] if fehler else "",
                        "anzahl": len(gezeigt), "vorschau": [x["titel"] for x in gezeigt[:3]], "mit_bild": any(x["bild"] for x in m or [])})
        return {"quellen": aus}

    def fuer_eltern(self):
        return self.einstellungen()
