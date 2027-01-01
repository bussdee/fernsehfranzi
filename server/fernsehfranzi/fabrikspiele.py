"""FernsehFranzi 9.0.2 - Detektivfälle, Abenteuer und Quiz der Familienfabrik als eigene Spiele am Fernseher.

Die Familienfabrik legt alle Spieldaten als eine Datei bereit (``fernseher/spiele.json``, dort aus den Seiten erzeugt).
Der Server holt sie höchstens alle paar Stunden, prüft sie streng und baut sie Feld für Feld neu auf (nur bekannte Felder,
nur Text, alle Verweise vorhanden). Danach liegt sie im Datenordner (``fabrikspiele/``), samt Bildern: Ab dann gehen die
Spiele auch ohne Internet. Gibt es die Datei noch nicht, öffnet „Geschichten & Rätsel“ wie bisher die Webseite.

Spielstände gehören der Person (``fabrikspiele-stand.json``): angefangener Lauf, gelöst, Rekord, gefundene Enden.
Alles hängt am vorhandenen Eltern-Schalter „Spiele“ der Kinderwelten.
"""
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request

from . import daten

log = logging.getLogger("fernsehfranzi.fabrikspiele")

BASIS = "https://app.familienfabrik.at/"
WEG = "fernseher/spiele.json"
SCHEMA = 1
FRISCH_S, NOCHMAL_S = 6 * 3600, 15 * 60          # so lange gilt ein Stand · so lange nach einem Fehlschlag warten
MAX_BYTES, MAX_BILD = 3 * 1024 * 1024, 3 * 1024 * 1024
MAX_STAND = 256 * 1024
ORDNER, DATEI = "fabrikspiele", "fabrikspiele-stand.json"
KENNUNG = re.compile(r"[A-Za-z0-9_-]{1,60}\Z")
BILD = re.compile(r"(?:img|images)/(?:[A-Za-z0-9_-]{1,60}/){0,2}[A-Za-z0-9_-]{1,80}\.(png|jpg|jpeg|webp)\Z")
TYPEN = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
ANFANG = {"png": (b"\x89PNG\r\n\x1a\n",), "jpg": (b"\xff\xd8\xff",), "jpeg": (b"\xff\xd8\xff",), "webp": (b"RIFF",)}
ARTEN = ("detektiv", "abenteuer", "quiz")
KARTEN = {"detektiv": ("🔎 Detektivfälle", "Spuren suchen, Zeugen befragen, Fälle lösen"),
          "abenteuer": ("🗺️ Abenteuer", "Du entscheidest, wie es weitergeht"),
          "quiz": ("💡 Quiz", "Wissen und Fragen zu den Geschichten")}


# ---------------------------------------------------------------- Prüfen und neu aufbauen
class Ungueltig(ValueError):
    pass


def _nicht(ok, was):
    if not ok:
        raise Ungueltig("Spieldaten: " + was)


def _text(d, name, n=4000, pflicht=False):
    wert = d.get(name)
    if wert is None and not pflicht:
        return ""
    _nicht(isinstance(wert, str) and len(wert) <= n and (wert.strip() or not pflicht), "%s fehlt oder ist zu lang" % name)
    return re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", " ", wert).strip()


def _id(wert, was="Kennung"):
    _nicht(isinstance(wert, str) and KENNUNG.match(wert), "%s ungültig" % was)
    return wert


def _zahl(d, name, von=0, bis=100000, vorgabe=None):
    wert = d.get(name, vorgabe)
    _nicht(isinstance(wert, int) and not isinstance(wert, bool) and von <= wert <= bis, "%s ist keine passende Zahl" % name)
    return wert


def _objekt(wert, was):
    _nicht(isinstance(wert, dict), "%s fehlt" % was)
    return wert


def _liste(d, name, n, mindestens=0):
    wert = d.get(name)
    wert = [] if wert is None else wert
    _nicht(isinstance(wert, list) and mindestens <= len(wert) <= n, "%s hat die falsche Länge" % name)
    return wert


def _objekte(d, name, n, mindestens=0):
    return [_objekt(x, name) for x in _liste(d, name, n, mindestens)]


def _einmalig(eintraege, was):
    _nicht(len({e["id"] for e in eintraege}) == len(eintraege), "%s doppelt" % was)
    return eintraege


def _bild(d, bilder):
    wert = d.get("bild")
    _nicht(wert is None or wert in bilder, "Bild steht nicht in der Bilderliste")
    return wert


def _verweis(wert, erlaubt, was):
    _nicht(wert is None or (isinstance(wert, str) and wert in erlaubt), "%s verweist ins Leere" % was)
    return wert


def _verweise(d, name, erlaubt, n=80, mindestens=0):
    werte = _liste(d, name, n, mindestens)
    _nicht(all(isinstance(w, str) and w in erlaubt for w in werte), "%s verweist ins Leere" % name)
    return list(werte)


def _raetsel(r):
    if r is None:
        return None
    r = _objekt(r, "Rätsel")
    art = r.get("art")
    aus = {"art": art, "titel": _text(r, "titel", 120, True), "einleitung": _text(r, "einleitung", 2000), "aufgabe": _text(r, "aufgabe", 400),
           "hilfe": _text(r, "hilfe", 600), "plus": _zahl(r, "plus", 0, 1000), "minus": _zahl(r, "minus", 0, 1000), "tipp_minus": _zahl(r, "tipp_minus", 0, 1000)}
    if art == "code":
        aus["loesung"] = _text(r, "loesung", 8, True)
        _nicht(re.fullmatch(r"[0-9]{2,8}", aus["loesung"]), "Zahlencode ungültig")
    elif art == "chiffre":
        aus["loesung"] = _text(r, "loesung", 14, True)
        _nicht(re.fullmatch(r"[A-Z]{3,14}", aus["loesung"]) and re.fullmatch(r"[A-Z]{3,14}", aus["aufgabe"])
               and len(aus["aufgabe"]) == len(aus["loesung"]), "Geheimschrift ungültig")
    elif art == "karte":
        felder = _liste(r, "felder", 7, 2)
        _nicht(all(isinstance(z, list) and len(z) == len(felder[0]) and 2 <= len(z) <= 8 and all(isinstance(f, str) and len(f) <= 12 for f in z)
                   for z in felder), "Karte ungültig")
        ziel = _liste(r, "ziel", 2, 2)
        _nicht(all(isinstance(z, int) and not isinstance(z, bool) for z in ziel) and 0 <= ziel[0] < len(felder) and 0 <= ziel[1] < len(felder[0])
               and felder[ziel[0]][ziel[1]], "Ziel der Karte ungültig")
        aus.update(felder=[list(z) for z in felder], ziel=list(ziel), tipp=_text(r, "tipp", 200))
    elif art == "schieben":
        n = _zahl(r, "spalten", 2, 4)
        symbole, start = _liste(r, "symbole", n * n, n * n), _liste(r, "start", n * n, n * n)
        _nicht(all(isinstance(s, str) and len(s) <= 12 for s in symbole) and all(type(s) is int for s in start) and sorted(start) == list(range(n * n))
               and r.get("leer") == n * n - 1 and loesbar(start, n), "Schiebe-Rätsel ungültig")
        aus.update(symbole=list(symbole), start=list(start), leer=n * n - 1, spalten=n)
    else:
        raise Ungueltig("Spieldaten: unbekannte Rätselart")
    return aus


def loesbar(feld, n):
    """Schiebe-Rätsel mit der Lücke am Ende: Zahl der vertauschten Paare (und bei gerader Breite die Zeile der Lücke)."""
    ohne = [t for t in feld if t != n * n - 1]
    paare = sum(1 for i in range(len(ohne)) for j in range(i + 1, len(ohne)) if ohne[i] > ohne[j])
    return paare % 2 == 0 if n % 2 else (paare + n - 1 - feld.index(n * n - 1) // n) % 2 == 0


def _ende(e, bilder):
    if e is None:
        return None
    e = _objekt(e, "Ende")
    return {"titel": _text(e, "titel", 120, True), "text": _text(e, "text", 600), "bild": _bild(e, bilder), "symbol": _text(e, "symbol", 12),
            "abschnitte": [{"titel": _text(a, "titel", 120), "text": _text(a, "text", 4000, True)} for a in _objekte(e, "abschnitte", 6, 1)]}


def _fall(f, bilder):
    roh_hinweise = _objekt(f.get("hinweise"), "hinweise")
    _nicht(1 <= len(roh_hinweise) <= 80, "zu viele oder keine Hinweise")
    hinweise = {}
    for hid, h in roh_hinweise.items():
        h = _objekt(h, "Hinweis")
        hinweise[_id(hid)] = {"name": _text(h, "name", 120, True), "kurz": _text(h, "kurz", 160), "text": _text(h, "text", 2000, True), "symbol": _text(h, "symbol", 12),
                              "bild": _bild(h, bilder), "marke": _text(h, "marke", 60), "falsche_spur": h.get("falsche_spur") is True}
    roh_orte = _objekte(f, "orte", 12, 1)
    aktionen = {a.get("id") for o in roh_orte for a in _objekte(o, "aktionen", 8, 1)}
    frei = {u for o in roh_orte for a in o["aktionen"] for u in _liste(a, "gibt_frei", 8) if isinstance(u, str)}
    orte = _einmalig([{
        "id": _id(o.get("id")), "name": _text(o, "name", 80, True), "text": _text(o, "text", 200), "symbol": _text(o, "symbol", 12), "bild": _bild(o, bilder),
        "ab": _zahl(o, "ab", 0, len(hinweise)), "gesperrt": _text(o, "gesperrt", 300), "szene": _text(o, "szene", 4000, True), "nebenbei": _text(o, "nebenbei", 2000),
        "aktionen": [{
            "id": _id(a.get("id")), "symbol": _text(a, "symbol", 12), "name": _text(a, "name", 120, True), "text": _text(a, "text", 300), "ergebnis": _text(a, "ergebnis", 4000, True),
            "hinweis": _verweis(a.get("hinweis"), hinweise, "Hinweis"), "gibt_frei": [_id(u) for u in _liste(a, "gibt_frei", 8)],
            "braucht_frei": _verweis(a.get("braucht_frei"), frei, "Freischaltung"), "braucht_aktion": _verweis(a.get("braucht_aktion"), aktionen, "Aktion"),
            "gesperrt": _text(a, "gesperrt", 200), "raetsel": _raetsel(a.get("raetsel"))} for a in o["aktionen"]]} for o in roh_orte], "Ort")
    _einmalig([a for o in orte for a in o["aktionen"]], "Aktion")
    verdaechtige = []
    for v in _objekte(f, "verdaechtige", 8):
        aus = {"id": _id(v.get("id")), "name": _text(v, "name", 80, True), "rolle": _text(v, "rolle", 120), "text": _text(v, "text", 600), "symbol": _text(v, "symbol", 12),
               "bild": _bild(v, bilder), "braucht_frei": _verweis(v.get("braucht_frei"), frei, "Verdächtiger"), "fragen": None, "gespraech": None}
        if v.get("gespraech") is not None:
            g = _objekt(v["gespraech"], "Gespräch")
            knoten = _objekt(g.get("knoten"), "Gespräch")
            _nicht(1 <= len(knoten) <= 60 and g.get("start") in knoten, "Gespräch ohne Anfang")
            aus["gespraech"] = {"start": g["start"], "knoten": {_id(k): {
                "text": _text(_objekt(x, "Gespräch"), "text", 2000, True), "hinweis": _verweis(x.get("hinweis"), hinweise, "Gespräch"),
                "wahl": [{"text": _text(w, "text", 200, True), "weiter": _verweis(w.get("weiter"), knoten, "Gespräch")} for w in _objekte(x, "wahl", 5, 1)]}
                for k, x in knoten.items()}}
        else:
            aus["fragen"] = _einmalig([{"id": _id(q.get("id")), "frage": _text(q, "frage", 300, True), "antwort": _text(q, "antwort", 3000, True), "marke": _text(q, "marke", 60),
                                        "art": q["art"] if q.get("art") in ("key", "hint", "lie") else "hint"} for q in _objekte(v, "fragen", 8, 1)], "Frage")
        verdaechtige.append(aus)
    _einmalig(verdaechtige, "Verdächtiger")
    kombis = _einmalig([{"id": _id(k.get("id")), "name": _text(k, "name", 120, True), "braucht": _verweise(k, "braucht", hinweise, 6, 2), "punkte": _zahl(k, "punkte", 0, 2000),
                         "text": _text(k, "text", 600, True)} for k in _objekte(f, "kombis", 12)], "Kombination")
    tipps = None
    if f.get("tipps") is not None:
        t = _objekt(f["tipps"], "Tipps")
        wer, wo, liste = _verweise(t, "hinweise", hinweise, 8), _verweise(t, "orte", {o["id"] for o in orte}, 4), _objekte(t, "liste", 40)
        tabelle = _liste(t, "tabelle", 4096)
        _nicht(len(tabelle) == 1 << (len(wer) + len(wo)) and all(type(n) is int and -1 <= n < len(liste) for n in tabelle), "Tipps passen nicht")
        tipps = {"hinweise": wer, "orte": wo, "tabelle": list(tabelle),
                 "liste": [{"name": _text(x, "name", 60, True), "bild": _bild(x, bilder), "text": _text(x, "text", 400, True)} for x in liste]}
    a = _objekt(f.get("anklage"), "anklage")
    schritte = []
    for s in _objekte(a, "schritte", 5, 1):
        neu = {"id": _id(s.get("id")), "art": s.get("art"), "frage": _text(s, "frage", 200, True), "nebensache": s.get("nebensache") is True, "minus": _zahl(s, "minus", 0, 2000),
               "zaehlt": s.get("zaehlt") is True, "falsch": _text(s, "falsch", 400)}
        if neu["art"] == "wahl":
            neu["optionen"] = _einmalig([{"id": _id(o.get("id")), "name": _text(o, "name", 120, True), "text": _text(o, "text", 300), "symbol": _text(o, "symbol", 12),
                                          "bild": _bild(o, bilder)} for o in _objekte(s, "optionen", 8, 2)], "Antwort")
            neu["richtig"] = _verweis(_id(s.get("richtig")), {o["id"] for o in neu["optionen"]}, "Lösung")
            neu["ohne_wahl_aus"] = _verweis(s.get("ohne_wahl_aus"), {x["id"] for x in schritte}, "Schritt")
        else:
            _nicht(neu["art"] == "hinweise", "unbekannter Schritt der Anklage")
            hoechstens = s.get("hoechstens")
            _nicht(hoechstens is None or (type(hoechstens) is int and 1 <= hoechstens <= 10), "hoechstens ungültig")
            neu.update(mindestens=_zahl(s, "mindestens", 1, 10), hoechstens=hoechstens, richtige=_verweise(s, "richtige", hinweise, 80, 1), noetig=_zahl(s, "noetig", 1, 10))
        schritte.append(neu)
    _einmalig(schritte, "Schritt")
    _nicht(not schritte[0]["nebensache"], "Der erste Schritt der Anklage muss zählen")
    w = _objekt(f.get("wertung"), "wertung")
    enden = _objekt(f.get("enden"), "enden")
    _nicht(enden.get("geloest") and enden.get("verloren"), "Auflösung fehlt")
    return {
        "id": _id(f.get("id")), "nr": _zahl(f, "nr", 1, 99), "titel": _text(f, "titel", 120, True), "untertitel": _text(f, "untertitel", 200), "stufe": _zahl(f, "stufe", 1, 3),
        "stufe_name": _text(f, "stufe_name", 30), "braucht": f.get("braucht"), "kurz": _text(f, "kurz", 1000),
        "einleitung": [{"bild": _bild(e, bilder), "schritt": _text(e, "schritt", 120), "titel": _text(e, "titel", 160), "text": _text(e, "text", 4000, True)}
                       for e in _objekte(f, "einleitung", 8, 1)],
        "orte": orte, "hinweise": hinweise, "verdaechtige": verdaechtige, "verhoer_ab": _zahl(f, "verhoer_ab", 0, len(hinweise), 0), "kombis": kombis,
        "kombi_text": _text(f, "kombi_text", 400), "mappe_text": _text(f, "mappe_text", 400), "tipps": tipps,
        "anklage": {"ab": _zahl(a, "ab", 0, len(hinweise)), "knopf": _text(a, "knopf", 40, True), "fehler_max": _zahl(a, "fehler_max", 1, 9), "schritte": schritte},
        "wertung": {"start": _zahl(w, "start"), "ende_basis": _zahl(w, "ende_basis"), "hinweis": _zahl(w, "hinweis", 0, 1000), "ende_hinweis": _zahl(w, "ende_hinweis", 0, 1000),
                    "zeitbonus": [{"unter_minuten": _zahl(z, "unter_minuten", 1, 600), "punkte": _zahl(z, "punkte", 0, 5000)} for z in _objekte(w, "zeitbonus", 20)],
                    "raenge": [{"ab": _zahl(r, "ab"), "name": _text(r, "name", 60, True)} for r in _objekte(w, "raenge", 12)]},
        "enden": {n: _ende(enden.get(n), bilder) for n in ("geloest", "teils", "verloren")}}


def _abenteuer(g, bilder):
    enden = _einmalig([{"id": _id(e.get("id")), "symbol": _text(e, "symbol", 12), "name": _text(e, "name", 80, True), "punkte": _zahl(e, "punkte", 0, 10000)}
                       for e in _objekte(g, "enden", 12, 1)], "Ende")
    roh = _objekt(g.get("knoten"), "knoten")
    _nicht(2 <= len(roh) <= 200 and g.get("start") in roh, "Abenteuer ohne Anfang")
    knoten = {}
    for kid, k in roh.items():
        k = _objekt(k, "Knoten")
        knoten[_id(kid)] = {"text": _text(k, "text", 4000, True), "ende": _verweis(k.get("ende"), {e["id"] for e in enden}, "Ende"),
                            "wahl": [{"text": _text(w, "text", 200, True), "symbol": _text(w, "symbol", 12), "weiter": _verweis(_id(w.get("weiter")), roh, "Weg")}
                                     for w in _objekte(k, "wahl", 5)]}
        _nicht(knoten[kid]["ende"] or knoten[kid]["wahl"], "Abenteuer endet in einer Sackgasse")
    return {"id": _id(g.get("id")), "titel": _text(g, "titel", 120, True), "kurztitel": _text(g, "kurztitel", 80), "held": _text(g, "held", 60), "bild": _bild(g, bilder),
            "text": _text(g, "text", 300), "start": g["start"], "enden": enden, "knoten": knoten}


def _quiz(q):
    art = q.get("art")
    _nicht(art in ("geschichte", "wissen"), "unbekanntes Quiz")
    bereiche = [{"id": _id(b.get("id")), "name": _text(b, "name", 60, True)} for b in _objekte(q, "bereiche", 12)]
    kennt = {b["id"] for b in bereiche}
    fragen = []
    for f in _objekte(q, "fragen", 500, 1):
        antworten = _liste(f, "antworten", 6, 2)
        _nicht(all(isinstance(a, str) and 0 < len(a) <= 200 for a in antworten), "Antwort ungültig")
        fragen.append({"frage": _text(f, "frage", 300, True), "antworten": list(antworten), "richtig": _zahl(f, "richtig", 0, len(antworten) - 1),
                       "erklaerung": _text(f, "erklaerung", 600), "bereich": _verweis(f.get("bereich"), kennt, "Bereich")})
    zeitpunkte = q.get("zeitpunkte", 0)
    _nicht(isinstance(zeitpunkte, (int, float)) and not isinstance(zeitpunkte, bool) and 0 <= zeitpunkte <= 10, "zeitpunkte ungültig")
    adresse = q.get("adresse")
    _nicht(adresse is None or (isinstance(adresse, str) and re.fullmatch(r"[a-z0-9-]{1,160}", adresse)), "Adresse der Geschichte ungültig")
    return {"id": _id(q.get("id")), "art": art, "titel": _text(q, "titel", 120, True), "reihe": _text(q, "reihe", 80), "symbol": _text(q, "symbol", 12), "adresse": adresse,
            "band": q.get("band") is True, "punkte": [{"serie": _zahl(p, "serie", 0, 100), "punkte": _zahl(p, "punkte", 0, 1000)} for p in _objekte(q, "punkte", 6, 1)],
            "zeitpunkte": zeitpunkte, "runde": None if q.get("runde") is None else _zahl(q, "runde", 1, 50), "sekunden": None if q.get("sekunden") is None else _zahl(q, "sekunden", 5, 300),
            "bereiche": bereiche, "fragen": fragen}


def pruefe(d):
    """Spieldaten streng prüfen und nur mit bekannten Feldern neu aufbauen. Wirft Ungueltig (ValueError)."""
    d = _objekt(d, "Inhalt")
    _nicht(d.get("schema") == SCHEMA, "unbekanntes Schema")
    bilder = _liste(d, "bilder", 300)
    _nicht(all(isinstance(b, str) and BILD.match(b) for b in bilder), "unerlaubter Bildpfad")
    erlaubt = set(bilder)
    aus = {"schema": SCHEMA, "stand": _id(d.get("stand"), "Stand"), "bilder": list(bilder),
           "detektiv": _einmalig([_fall(f, erlaubt) for f in _objekte(d, "detektiv", 30)], "Fall"),
           "abenteuer": _einmalig([_abenteuer(g, erlaubt) for g in _objekte(d, "abenteuer", 60)], "Abenteuer"),
           "quiz": _einmalig([_quiz(q) for q in _objekte(d, "quiz", 200)], "Quiz")}
    ids = [f["id"] for f in aus["detektiv"]]
    for i, f in enumerate(aus["detektiv"]):
        _verweis(f["braucht"], ids[:i], "Voraussetzung")             # nur frühere Fälle: sonst käme man nie hinein
    _nicht(any(aus[a] for a in ARTEN), "kein einziges Spiel")
    return aus


# ---------------------------------------------------------------- Laden, Bilder, Spielstände
class _KeineUmleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _netz(weg, kopf, grenze):
    """(Status, ETag, Inhalt) von app.familienfabrik.at - ohne Umleitungen, damit nie ein anderer Server antwortet."""
    anfrage = urllib.request.Request(BASIS + weg, headers=dict({"User-Agent": "FernsehFranzi"}, **kopf))
    try:
        with urllib.request.build_opener(_KeineUmleitung).open(anfrage, timeout=15) as antwort:
            return antwort.status, antwort.headers.get("ETag") or "", antwort.read(grenze + 1)
    except urllib.error.HTTPError as fehler:
        return fehler.code, "", b""


class Fabrikspiele:
    def __init__(self, hub, holer=None, zeit=time.time):
        self.hub, self._holer, self._zeit = hub, holer, zeit
        self._lock, self._holt, self._stand_lock = threading.RLock(), threading.Lock(), threading.Lock()
        self._daten, self._gelesen, self._versuch, self._info = None, False, 0.0, {}

    @property
    def ordner(self):
        return os.path.join(self.hub.ordner, ORDNER)

    # ------------------------------------------------------------ Spieldaten
    def _von_platte(self):
        if self._gelesen:
            return
        self._gelesen = True
        roh = daten.lies_json(os.path.join(self.ordner, "spiele.json"))
        if roh is None:
            return
        try:
            self._daten = pruefe(_objekt(roh, "Datei").get("daten"))
            self._info = {"geholt": float(roh.get("geholt") or 0), "neu": float(roh.get("neu") or 0), "etag": str(roh.get("etag") or "")[:200]}
        except (ValueError, TypeError) as fehler:
            log.warning("Gespeicherte Spieldaten sind nicht brauchbar: %s", fehler)

    def _frisch(self):
        jetzt = self._zeit()
        return (self._daten is not None and 0 <= jetzt - self._info.get("geholt", 0) < FRISCH_S) or 0 <= jetzt - self._versuch < NOCHMAL_S

    def _holen(self):
        """Einmal nachfragen. Ein Fehler ändert nie etwas am gespeicherten Stand."""
        with self._holt:
            with self._lock:
                if self._frisch():
                    return
                self._versuch, alt = self._zeit(), self._daten
                kopf = {"Accept": "application/json"}
                if alt is not None and self._info.get("etag"):
                    kopf["If-None-Match"] = self._info["etag"]
            try:
                status, etag, inhalt = (self._holer or _netz)(WEG, kopf, MAX_BYTES)
                if status == 304 and alt is not None:
                    neu, etag = alt, self._info.get("etag", "")
                elif status == 404:
                    log.info("Die Familienfabrik bietet noch keine Spieldaten für den Fernseher an.")
                    return
                elif status != 200 or len(inhalt) > MAX_BYTES:
                    raise ValueError("Antwort %s, %d Bytes" % (status, len(inhalt)))
                else:
                    neu = pruefe(json.loads(inhalt.decode("utf-8")))
            except (OSError, ValueError, RecursionError) as fehler:
                log.warning("Spiele der Familienfabrik: %s", fehler)
                return
            with self._lock:
                anders = alt is None or alt["stand"] != neu["stand"]
                self._daten = neu
                self._info = {"geholt": self._zeit(), "neu": self._zeit() if anders else self._info.get("neu", 0), "etag": etag}
                daten.schreibe_json(os.path.join(self.ordner, "spiele.json"), dict(self._info, daten=neu))
            if anders:
                log.info("Spiele der Familienfabrik: Stand %s mit %d Fällen, %d Abenteuern, %d Quiz.", neu["stand"], *(len(neu[a]) for a in ARTEN))
        self._bilder_vorab()

    def daten(self):
        """Geprüfte Spieldaten oder None. Beim allerersten Mal wird gewartet, danach im Hintergrund aufgefrischt."""
        with self._lock:
            self._von_platte()
            frisch, da = self._frisch(), self._daten is not None
        if not frisch and da:
            threading.Thread(target=self._holen, name="fabrikspiele", daemon=True).start()
        elif not frisch:
            self._holen()
        return self._daten

    def _an(self):
        e = self.hub.kinderwelten.einstellungen()
        return bool(e["aktiv"] and e.get("spiele", True))

    def bereit(self):
        """Kachel auf der Startseite: Eltern-Schalter an und Spieldaten auf dem Gerät. Fragt nie im Netz nach."""
        if not self._an():
            return False
        with self._lock:
            self._von_platte()
            return self._daten is not None

    def tick(self):
        """Im Hintergrund auffrischen, solange die Spiele an sind (höchstens alle paar Stunden, siehe _frisch)."""
        if not self._an() or self._holt.locked():
            return
        with self._lock:
            self._von_platte()
            if self._frisch():
                return
        threading.Thread(target=self._holen, name="fabrikspiele", daemon=True).start()

    def _pflicht(self):
        self.hub.kinderwelten._pflicht("spiele")
        d = self.daten()
        if d is None:
            raise ValueError("Die Spiele sind gerade nicht erreichbar.")
        return d

    # ------------------------------------------------------------ Bilder
    def _bilder_vorab(self):
        """Alle Bilder einmal holen, damit die Spiele auch ohne Internet vollständig sind."""
        for name in (self._daten or {}).get("bilder", []):
            try:
                self._bild_datei(name)
            except (OSError, ValueError) as fehler:
                log.info("Bild %s noch nicht geholt: %s", name, fehler)
                return

    def _bild_datei(self, name):
        endung = name.rsplit(".", 1)[1]
        pfad = os.path.join(self.ordner, "bilder", hashlib.sha1(name.encode("utf-8")).hexdigest()[:20] + "." + endung)
        try:
            if os.path.getmtime(pfad) >= self._info.get("neu", 0):
                return pfad
        except OSError:
            pass
        try:
            status, _, inhalt = (self._holer or _netz)(name, {}, MAX_BILD)
            if status != 200 or len(inhalt) > MAX_BILD or not inhalt.startswith(ANFANG[endung]):
                raise ValueError("Antwort %s ist kein passendes Bild" % status)
        except (OSError, ValueError):
            if os.path.exists(pfad):
                return pfad                                  # lieber das alte Bild als keins
            raise
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(pfad))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(inhalt)
            jetzt = self._zeit()
            os.utime(tmp, (jetzt, jetzt))
            os.replace(tmp, pfad)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        return pfad

    def bild(self, name):
        """(Inhalt, Typ) eines Bildes - nur, wenn es in den geprüften Spieldaten steht."""
        d = self._pflicht()
        if name not in d["bilder"]:
            raise ValueError("Unbekanntes Bild.")
        try:
            with open(self._bild_datei(name), "rb") as f:
                return f.read(), TYPEN[name.rsplit(".", 1)[1]]
        except OSError:
            raise ValueError("Das Bild ist gerade nicht erreichbar.") from None

    # ------------------------------------------------------------ Spielstände der Person
    def _stand(self):
        roh = daten.lies_json(self.hub._pfad(DATEI), {})
        roh = roh if isinstance(roh, dict) else {}
        return {a: {k: v for k, v in (roh.get(a) if isinstance(roh.get(a), dict) else {}).items() if isinstance(v, dict)} for a in ARTEN}

    def _spiel(self, d, art, kennung):
        spiel = next((x for x in d.get(art, []) if x["id"] == kennung), None) if art in ARTEN else None
        if spiel is None:
            raise ValueError("Dieses Spiel gibt es nicht.")
        return spiel

    @staticmethod
    def _zu(fall, stand):
        return bool(fall["braucht"]) and not stand["detektiv"].get(fall["braucht"], {}).get("geloest")

    def karten(self):
        """Einträge für den Reiter „Spiele“ oder None (dann bleibt es bei der Webseite)."""
        d = self.daten()
        if d is None:
            return None
        s = self._stand()
        geloest = sum(1 for f in d["detektiv"] if s["detektiv"].get(f["id"], {}).get("geloest"))
        gefunden = sum(len(s["abenteuer"].get(g["id"], {}).get("enden") or []) for g in d["abenteuer"])
        rechts = {"detektiv": "%d von %d gelöst" % (geloest, len(d["detektiv"])), "abenteuer": "%d von %d Enden" % (gefunden, sum(len(g["enden"]) for g in d["abenteuer"])), "quiz": ""}
        return [{"adresse": a, "titel": KARTEN[a][0], "anriss": KARTEN[a][1], "rechts": rechts[a], "eigen": True} for a in ARTEN if d[a]]

    def uebersicht(self, art):
        d, s = self._pflicht(), self._stand()
        if art == "detektiv":
            nummern = {f["id"]: f["nr"] for f in d[art]}
            return [dict({k: f[k] for k in ("id", "nr", "titel", "untertitel", "stufe", "stufe_name")}, zu=nummern.get(f["braucht"]) if self._zu(f, s) else None,
                         geloest=bool(x.get("geloest")), rekord=x.get("rekord") or 0, angefangen=bool(x.get("lauf")))
                    for f in d[art] for x in (s[art].get(f["id"], {}),)]
        if art == "abenteuer":
            return [dict({k: g[k] for k in ("id", "titel", "text", "bild")}, angefangen=bool(x.get("lauf")), enden=[
                {"symbol": e["symbol"], "name": e["name"]} if e["id"] in (x.get("enden") or []) else None for e in g["enden"]])
                    for g in d[art] for x in (s[art].get(g["id"], {}),)]
        if art == "quiz":
            erlaubt = self._lesbare_geschichten()
            return [dict({k: q[k] for k in ("id", "art", "titel", "reihe", "symbol", "bereiche")}, fragen=len(q["fragen"]), rekord=x.get("rekord") or 0, gespielt=x.get("gespielt") or 0)
                    for q in d[art] for x in (s[art].get(q["id"], {}),)
                    if q["art"] == "wissen" or q["band"] or erlaubt is None or q["adresse"] in erlaubt]
        raise ValueError("Diese Spiele gibt es nicht.")

    def _lesbare_geschichten(self):
        """Quiz nur zu Geschichten, die es am Fernseher auch zu lesen gibt; ohne Netz lieber alle."""
        try:
            return {g["adresse"] for g in self.hub.kinderwelten.geschichten()} or None
        except (ValueError, KeyError, AttributeError, TypeError):
            return None

    def spiel(self, art, kennung):
        d, s = self._pflicht(), self._stand()
        spiel = self._spiel(d, art, kennung)
        if art == "detektiv" and self._zu(spiel, s):
            raise ValueError("Löse zuerst den Fall davor.")
        stand = s[art].get(kennung, {})
        if stand.get("lauf"):
            stand = dict(stand, lauf=self._lauf(art, spiel, stand["lauf"]))       # nach neuen Spieldaten: Unbekanntes fällt weg
        return {"spiel": spiel, "stand": stand}

    @staticmethod
    def _lauf(art, spiel, roh):
        """Angefangenes Spiel säubern: nur Kennungen, die es gibt, und begrenzte Zahlen. None = nichts Brauchbares."""
        if not isinstance(roh, dict):
            return None

        def zahl(name, hoch=1000000):
            w = roh.get(name, 0)
            return max(0, min(hoch, int(w))) if isinstance(w, (int, float)) and not isinstance(w, bool) and w == w and abs(w) < 1e12 else 0

        def aus(name, erlaubt):
            w = roh.get(name)
            return [x for x in dict.fromkeys(y for y in w[:500] if isinstance(y, str)) if x in erlaubt] if isinstance(w, list) else []
        if art == "abenteuer":
            weg = [k for k in (roh.get("weg") if isinstance(roh.get("weg"), list) else [])[:200] if isinstance(k, str) and k in spiel["knoten"]]
            return {"weg": weg} if weg else None
        if art != "detektiv":
            return None
        aktionen = {a["id"]: a for o in spiel["orte"] for a in o["aktionen"]}
        fragen = {v["id"] + ":" + q["id"] for v in spiel["verdaechtige"] for q in v["fragen"] or []}
        kombis = {k["id"] for k in spiel["kombis"]}
        return {"hinweise": aus("hinweise", spiel["hinweise"]), "aktionen": aus("aktionen", aktionen), "orte": aus("orte", {o["id"] for o in spiel["orte"]}),
                "frei": aus("frei", {u for a in aktionen.values() for u in a["gibt_frei"]}), "raetsel": aus("raetsel", {i for i, a in aktionen.items() if a["raetsel"]}),
                "personen": aus("personen", {v["id"] for v in spiel["verdaechtige"]}), "fragen": aus("fragen", fragen), "kombis": aus("kombis", kombis),
                "sekunden": zahl("sekunden"), "fehler": zahl("fehler", 9), "tipps": zahl("tipps", 999), "minus": zahl("minus")}

    def speichern(self, d):
        """POST vom Fernseher: {art, id, lauf} merkt den Zwischenstand, {art, id, ergebnis} schließt ab."""
        spiele = self._pflicht()
        if not isinstance(d, dict) or len(json.dumps(d)) > 32 * 1024:
            raise ValueError("Dieser Spielstand ist nicht lesbar.")
        art, spiel = d.get("art"), self._spiel(spiele, d.get("art"), d.get("id"))
        with self._stand_lock:
            s = self._stand()
            if art == "detektiv" and self._zu(spiel, s):
                raise ValueError("Löse zuerst den Fall davor.")
            x = s[art].setdefault(spiel["id"], {})
            antwort = {"ok": True}
            if "ergebnis" in d:
                antwort.update(self._abschliessen(spiele, art, spiel, x, s, d["ergebnis"]))
                x.pop("lauf", None)
            else:
                lauf = self._lauf(art, spiel, d.get("lauf"))
                x.pop("lauf", None)
                if lauf:
                    x["lauf"] = lauf
            if len(json.dumps(s)) > MAX_STAND:
                raise ValueError("Der Spielstand ist zu groß geworden.")
            daten.schreibe_json(self.hub._pfad(DATEI), s)
        if "ergebnis" in d and art == "detektiv":                             # 9.3: Andenken
            self.hub.familie.erfolg("detektiv", sum(1 for f in s["detektiv"].values() if f.get("geloest")))
            antwort["andenken"] = self.hub.abenteuer.aus_erfolg("detektiv")
        return antwort

    def _abschliessen(self, spiele, art, spiel, x, s, e):
        if not isinstance(e, dict):
            raise ValueError("Dieses Ergebnis ist nicht lesbar.")
        punkte = e.get("punkte", 0)
        if not isinstance(punkte, int) or isinstance(punkte, bool) or not 0 <= punkte <= 100000:
            raise ValueError("Diese Punktzahl gibt es nicht.")
        alt, x["am"] = x.get("rekord") or 0, self.hub.uhr().date().isoformat()
        if art == "abenteuer":
            ende = next((n for n in spiel["enden"] if n["id"] == e.get("ende")), None)
            if ende is None:
                raise ValueError("Dieses Ende gibt es nicht.")
            kennt = [n for n in x.get("enden") or [] if any(n == b["id"] for b in spiel["enden"])]
            neu = ende["id"] not in kennt
            x["enden"] = kennt + [ende["id"]] * neu
            x["rekord"], x["gespielt"] = max(alt, ende["punkte"]), (x.get("gespielt") or 0) + 1
            return {"neu": neu, "enden": list(x["enden"])}
        x["gespielt"] = (x.get("gespielt") or 0) + 1
        if art == "detektiv":
            if e.get("wie") not in ("geloest", "teils", "verloren"):
                raise ValueError("Dieses Ergebnis gibt es nicht.")
            if e["wie"] == "verloren":
                return {"neu": False, "rekord": alt, "frei": []}
            vorher = {f["id"] for f in spiele["detektiv"] if self._zu(f, s)}
            x["geloest"] = True
            if e["wie"] == "geloest":
                x["perfekt"] = True
            x["rekord"] = max(alt, punkte)
            return {"neu": punkte > alt, "rekord": x["rekord"], "frei": [f["titel"] for f in spiele["detektiv"] if f["id"] in vorher and not self._zu(f, s)]}
        x["rekord"] = max(alt, punkte)
        return {"neu": punkte > alt, "rekord": x["rekord"]}
