"""8.0.209: Familienradar (radar.familienfabrik.at) – Ausflugstipps am Fernseher, nur lesen.

Quelle ist die öffentliche Schnittstelle des Radars (``/api/locations``, nur veröffentlichte Orte, ohne Anmeldung).
Der Fernseher zeigt Name, Art, Stadtteil, Alter und Merkmale (regentauglich, kostenlos …) als Text und zu jedem Ort
einen QR-Code, mit dem die Eltern die Ortsseite am Handy öffnen. Fremdes HTML oder Bilder kommen nicht auf den TV.
Gehört zum Bereich „Netzwerk“ (Sebastians Projekte) und erscheint erst, wenn die Eltern es eingeschaltet haben.
"""
import json
import logging
import random
import re
import threading
import time
import urllib.parse
import urllib.request

from . import qr

log = logging.getLogger("fernsehfranzi.radar")

BASIS = "https://radar.familienfabrik.at"
ORT_PRAEFIX = BASIS + "/ort/"
CACHE_S = 30 * 60
MAX_BYTES = 2 * 1024 * 1024
MAX_ORTE = 300
VORGABE = {"aktiv": False, "stadtteil": ""}
FILTER = {"alle": "", "regen": "regen=1", "kostenlos": "kostenlos=1"}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,159}\Z")


def einstellungen(roh):
    roh = roh if isinstance(roh, dict) else {}
    e = dict(VORGABE)
    if isinstance(roh.get("aktiv"), bool):
        e["aktiv"] = roh["aktiv"]
    if isinstance(roh.get("stadtteil"), str):
        e["stadtteil"] = roh["stadtteil"].strip()[:60]
    return e


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - set(VORGABE):
        raise ValueError("Familienradar: nur „aktiv“ (ja/nein) und „stadtteil“ (Text).")
    if "aktiv" in roh and not isinstance(roh["aktiv"], bool):
        raise ValueError("Familienradar: „aktiv“ muss ja oder nein sein.")
    if "stadtteil" in roh and (not isinstance(roh["stadtteil"], str) or len(roh["stadtteil"]) > 60):
        raise ValueError("Familienradar: Stadtteil höchstens 60 Zeichen.")
    return einstellungen(roh)


def _t(wert, n=160):
    return re.sub(r"\s+", " ", str(wert or "")).strip()[:n]


def ort(roh):
    """Ein Ort aus der Schnittstelle → nur die Felder, die der Fernseher braucht (alles Text)."""
    if not isinstance(roh, dict):
        return None
    slug, url = _t(roh.get("slug"), 160), str(roh.get("url") or "")
    if not SLUG.match(slug) or not url.startswith(ORT_PRAEFIX):
        return None
    tags = roh.get("tags") if isinstance(roh.get("tags"), list) else []
    return {"slug": slug, "name": _t(roh.get("name"), 120), "art": _t(roh.get("category"), 60),
            "symbol": _t(roh.get("icon"), 8), "stadtteil": _t(roh.get("district"), 60),
            "alter": _t(roh.get("age"), 40), "merkmale": [_t(x, 40) for x in tags[:8] if _t(x, 40)], "url": url}


class Radar:
    def __init__(self, hub, holer=None):
        self.hub = hub
        self._cache, self._lock = {}, threading.Lock()
        self._holer = holer or self._netz

    def einstellungen(self):
        return einstellungen(self.hub.einstellungen.get("radar"))

    def _netz(self, weg):
        anfrage = urllib.request.Request(BASIS + weg, headers={"User-Agent": "FernsehFranzi", "Accept": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=15) as antwort:
            return json.loads(antwort.read(MAX_BYTES).decode("utf-8"))

    def _hole(self, weg):
        with self._lock:
            treffer = self._cache.get(weg)
        if treffer and time.time() - treffer[0] < CACHE_S:
            return treffer[1]
        try:
            daten = self._holer(weg)
        except (OSError, ValueError) as fehler:
            log.warning("Familienradar %s: %s", weg, fehler)
            if treffer:                       # lieber alt als gar nicht
                return treffer[1]
            raise ValueError("Das Familienradar ist gerade nicht erreichbar.") from None
        with self._lock:
            self._cache[weg] = (time.time(), daten)
        return daten

    def orte(self, filter_="alle"):
        if not self.einstellungen()["aktiv"]:
            raise ValueError("Das Familienradar ist ausgeschaltet.")
        if filter_ not in FILTER:
            raise ValueError("Unbekannter Filter.")
        teile = [FILTER[filter_]] if FILTER[filter_] else []
        stadtteil = self.einstellungen()["stadtteil"]
        if stadtteil:
            teile.append("stadtteil=" + urllib.parse.quote(stadtteil))
        daten = self._hole("/api/locations" + ("?" + "&".join(teile) if teile else ""))
        roh = daten.get("locations") if isinstance(daten, dict) else None
        if not isinstance(roh, list):
            raise ValueError("Das Familienradar hat unerwartet geantwortet.")
        liste = [o for o in (ort(x) for x in roh[:MAX_ORTE]) if o]
        return sorted(liste, key=lambda o: o["name"].lower())

    def ueberraschung(self, zufall=random):
        liste = self.orte("alle")
        if not liste:
            raise ValueError("Im Familienradar ist noch kein Ort eingetragen.")
        return self.mit_qr(zufall.choice(liste))

    def ort_mit_qr(self, slug, filter_="alle"):
        treffer = next((o for o in self.orte(filter_) if o["slug"] == slug), None)
        if not treffer:
            raise ValueError("Diesen Ort gibt es im Familienradar nicht (mehr).")
        return self.mit_qr(treffer)

    @staticmethod
    def mit_qr(o):
        return dict(o, qr=qr.svg(o["url"]))

    def zusammenfassung(self):
        """Für die Eltern: eingeschaltet und wie viele Orte gerade zu sehen sind (ohne Fehler zu werfen)."""
        e = self.einstellungen()
        if not e["aktiv"]:
            return dict(e, orte=None, fehler="")
        try:
            return dict(e, orte=len(self.orte("alle")), fehler="")
        except ValueError as f:
            return dict(e, orte=None, fehler=str(f))
