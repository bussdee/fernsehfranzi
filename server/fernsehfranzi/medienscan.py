"""Medien-Scanner: was in einem freigegebenen Archiv-Ordner ein Film, eine Serie, ein Album oder nur eine Kategorie ist.

Vorher wurde jeder freigegebene Ordner der obersten Ebene, der Unterordner hatte, als *eine Serie* gesucht. Legten die Eltern
Ordner wie „Disney/König der Löwen (1994)/film.mkv“ an, suchte TMDB nach „Disney“ statt nach den Filmen darin.
Jetzt gilt (je Ordner, bis zu ``TIEFE`` Ebenen tief):

Filme
  * Video-Datei                                            -> Film (gesucht wird der Dateiname)
  * Ordner mit Staffel-Unterordnern („Staffel 1“, „Season 2“, „S03“) oder nummerierten Folgen („S01E02“, „Folge 3“)
                                                           -> Serie (gesucht wird der Ordnername)
  * Ordner ohne (echte) Unterordner mit genau einem Video  -> Film-Ordner (gesucht wird der Ordnername)
  * jeder andere Ordner                                    -> Kategorie: jeder Film/jede Serie darin wird einzeln gesucht
  Ordner wie „Extras“, „Bonus“, „Trailer“ und Dateien mit „sample“/„trailer“ im Namen zählen nicht mit.
Musik
  * Ordner mit Liedern (oder nur „CD1“/„Disc 2“-Unterordnern) -> Album; Künstler ist der Ordner darüber
  * jeder andere Ordner                                       -> Kategorie bzw. Künstler

Rein (ohne Netz): ``liste(pfad)`` liefert wie ``hoerbuch.liste`` {"ordner": [...], "titel": [...]}.
"""
import difflib
import re
import unicodedata

from . import hoerbuch
from .metadaten import FOLGE, VIDEO_ENDUNG, sauberer_name

TIEFE = 8                 # Ordner-Ebenen unter der Freigabe (Kategorie/Unterkategorie/Film-Ordner/…)
ORDNER_MAX = 5000         # so viele Ordner liest ein Scan höchstens (9.0.2: vorher 600 - große Musiksammlungen endeten bei „O“)
STAFFEL = re.compile(r"^\s*(staffel|season|series|serie|s)\s*[-_.]?\s*\d{1,2}\b|^\s*\d{1,2}\.?\s*staffel\b|^\s*(volume|vol\.?)\s*\d", re.I)
DISC = re.compile(r"^\s*(cd|disc|disk|dvd|teil|part)\s*[-_.]?\s*\d{1,2}\s*$|^\s*(cd|disc|disk)\s*[-_.]?\s*\d{1,2}(?=[\s_\-(\[:]).*$", re.I)
EXTRAS = re.compile(r"^\s*(extras?|bonus(material)?|featurettes?|trailers?|behind.the.scenes|making.of|specials?|"
                    r"subs?|untertitel|subtitles|samples?|artwork|covers?|scans?|.*_(dateien|files)|body_data\w*)\s*$", re.I)
NEBEN = re.compile(r"(^|[\s._-])(sample|trailer)([\s._-]|$)", re.I)
UNSICHER = 70             # darunter zeigt der Elternbereich „unsicher“


def _ist_folge(name):
    return bool(FOLGE.search(VIDEO_ENDUNG.sub("", name))) or bool(re.match(r"^\s*\d{1,3}\s*[-._ ]", name))


def film_typ(l):
    """Was ist ein Ordner (seine Liste l)? -> "serie", "film", "kategorie" oder "leer"."""
    unter = [o for o in l["ordner"] if not EXTRAS.match(o["name"])]
    videos = [t for t in l["titel"] if not NEBEN.search(t["name"])]
    if unter:
        if all(STAFFEL.match(o["name"]) or DISC.match(o["name"]) for o in unter):
            return "serie"
        return "kategorie"
    if not videos:
        return "leer"
    if len(videos) == 1:
        return "film"
    folgen = sum(1 for t in videos if _ist_folge(t["name"]))
    if folgen >= max(2, len(videos) * 0.6):
        return "serie"
    return "kategorie"


class _Leser:
    """Zählt die gelesenen Ordner (Grenze) und merkt sich nicht erreichbare Ordner (ihr alter Stand soll bleiben)."""
    def __init__(self, liste):
        self.liste, self.gelesen, self.fehler, self.nicht_lesbar, self.unvollstaendig = liste, 0, [], [], False

    def __call__(self, pfad):
        if self.gelesen >= ORDNER_MAX:
            self.unvollstaendig = True
            self.nicht_lesbar.append(pfad)
            return None
        self.gelesen += 1
        for versuch in (1, 2):                          # ein kurzer Aussetzer im Heimnetz soll keinen Ordner kosten
            try:
                return self.liste(pfad)
            except hoerbuch.HoerbuchFehler as f:
                if versuch == 2:
                    self.fehler.append("%s: %s" % (pfad, f))
                    self.nicht_lesbar.append(pfad)
        return None


def _name(pfad):
    return pfad.split("/")[-1]


def _quelle(pfad):
    kopf = pfad.split("/")[0]
    return kopf if hoerbuch.QUELLE.match(kopf) else ""


def _oben(liste, freigaben):
    """(vorhandene Freigaben, nicht mehr vorhandene, noch nicht freigegebene). Freigaben bleiben stehen, wenn ihre Quelle gerade nichts
    zeigt oder die oberste Ebene nicht lesbar ist: Dann ist der Server weg und nicht der Film."""
    try:
        l = liste("")
    except hoerbuch.HoerbuchFehler:
        return sorted(freigaben), [], []
    da = {x["pfad"] for x in l["ordner"] + l["titel"]}
    quellen = {_quelle(p) for p in da}
    weg = sorted(p for p in freigaben if p not in da and _quelle(p) in quellen)
    return sorted(set(freigaben) - set(weg)), weg, sorted(p for p in da if p not in freigaben and not EXTRAS.match(_name(p)))


def _ergebnis(lies, eintraege, kategorien, weg, neu):
    """Kategorien ohne Inhalt fallen weg."""
    voll = set()
    for e in eintraege:
        p = e["pfad"]
        while "/" in p:
            p = p.rsplit("/", 1)[0]
            voll.add(p)
    return {"eintraege": eintraege, "kategorien": [k for k in kategorien if k["pfad"] in voll], "gelesen": lies.gelesen, "fehler": lies.fehler[:5],
            "nicht_lesbar": lies.nicht_lesbar, "unvollstaendig": lies.unvollstaendig, "weg": weg, "neu": neu}


def _serien_ordner(lies, o, eintraege, kategorien):
    """Ein Serien-Ordner der Eltern: Jeder Unterordner ist eine Serie, egal wie die Folgen heißen. Seine Unterordner sind Staffeln."""
    kopf, sammlung = "@" + o["id"], set(o.get("sammlung") or [])

    def inhalt(l):
        return [x for x in l["ordner"] if not EXTRAS.match(x["name"])], [t for t in l["titel"] if not NEBEN.search(t["name"])]

    def serie(pfad, name, gruppe, videos, unter):
        teile = [lies(u["pfad"]) for u in unter]
        folgen = len(videos) + sum(len(inhalt(t)[1]) for t in teile if t)
        eintraege.append({"pfad": pfad, "name": name, "typ": "serie", "gruppe": gruppe, "folgen": folgen, "staffeln": len(unter)})

    def mehrere(pfad, name, gruppe, l, tiefe):
        unter, videos = inhalt(l)
        kategorien.append({"pfad": pfad, "name": name, "eltern": gruppe, "lose": len(videos)})
        for u in unter:
            drin = lies(u["pfad"])
            if drin is None:
                continue
            u2, v2 = inhalt(drin)
            if not u2 and not v2:
                continue
            if tiefe < 3 and not v2 and (u["pfad"] in sammlung or _sicher_sammlung(u2)):
                mehrere(u["pfad"], u["name"], pfad, drin, tiefe + 1)
            else:
                serie(u["pfad"], u["name"], pfad, v2, u2)

    def _sicher_sammlung(unter):
        """Kein Unterordner sieht nach Staffel aus, und mindestens einer hat selbst Staffeln: Das sind mehrere Serien."""
        if not unter or any(STAFFEL.match(u["name"]) or DISC.match(u["name"]) for u in unter):
            return False
        for u in unter[:6]:
            l = lies(u["pfad"])
            if l and any(STAFFEL.match(x["name"]) for x in inhalt(l)[0]):
                return True
        return False

    l = lies(kopf)
    if l is None:
        return
    unter, videos = inhalt(l)
    if (videos and not unter) or (unter and all(STAFFEL.match(u["name"]) for u in unter)):        # der Link zeigt direkt auf eine Serie
        kategorien.append({"pfad": kopf, "name": o["name"], "eltern": "", "lose": 0})
        serie(kopf, o["name"], kopf, videos, unter)
    else:
        mehrere(kopf, o["name"], "", l, 1)


def filme_scannen(liste, freigaben, serien=()):
    """-> {"eintraege": [{"pfad", "name", "typ" (film|serie), "gruppe", "suche"}], "kategorien": [{"pfad", "name", "eltern"}], "gelesen",
           "fehler", "nicht_lesbar": [Ordner], "unvollstaendig", "weg": [Freigaben, die es nicht mehr gibt], "neu": [noch nicht freigegeben]}.
    ``gruppe`` ist der Pfad der Kategorie (oder "" für Einträge ganz oben). ``serien``: die Serien-Ordner der Eltern (9.0.9)."""
    lies = _Leser(liste)
    freigaben = [p for p in freigaben if p not in {"@" + o["id"] for o in serien}]
    eintraege, kategorien = [], []

    def ordner(pfad, gruppe, tiefe):
        l = lies(pfad)
        if l is None:
            return
        typ = film_typ(l) if tiefe < TIEFE else ("serie" if l["ordner"] or len(l["titel"]) > 1 else "film")
        if typ in ("serie", "film"):
            eintraege.append({"pfad": pfad, "name": _name(pfad), "typ": typ, "gruppe": gruppe})
        elif typ == "kategorie":
            kategorien.append({"pfad": pfad, "name": _name(pfad), "eltern": gruppe})
            for o in l["ordner"]:
                if not EXTRAS.match(o["name"]):
                    ordner(o["pfad"], pfad, tiefe + 1)
            for t in l["titel"]:
                if not NEBEN.search(t["name"]):
                    eintraege.append({"pfad": t["pfad"], "name": _name(t["pfad"]), "typ": "film", "gruppe": pfad})

    da, weg, neu = _oben(liste, freigaben)
    for oben in da:
        if VIDEO_ENDUNG.search(oben):
            eintraege.append({"pfad": oben, "name": _name(oben), "typ": "film", "gruppe": ""})
        else:
            ordner(oben, "", 1)
    eigene = []
    for o in serien:
        _serien_ordner(lies, o, eintraege, eigene)
    for e in eintraege:
        e["suche"] = sauberer_name(e["name"])
    aus = _ergebnis(lies, eintraege, kategorien, weg, neu)
    aus["kategorien"] += eigene                                 # auch ein leerer Serien-Ordner ist gelesen
    return aus


def musik_scannen(liste, freigaben):
    """-> {"eintraege": [{"pfad", "name", "typ": "album", "gruppe", "kuenstler", "tiefe"}], "kategorien": [...], …} (wie filme_scannen).
    Künstler = Name des Ordners über dem Album (ganz oben: keiner)."""
    lies = _Leser(liste)
    eintraege, kategorien = [], []

    def ordner(pfad, gruppe, tiefe):
        l = lies(pfad)
        if l is None:
            return
        unter = [o for o in l["ordner"] if not EXTRAS.match(o["name"])]
        cds = [o for o in unter if DISC.match(o["name"])]
        if l["titel"] or cds:                              # auch „CD1, CD2, Bonus-Album“: die CDs gehören zu diesem Album
            eintraege.append({"pfad": pfad, "name": _name(pfad), "typ": "album", "gruppe": gruppe,
                              "kuenstler": _name(gruppe) if gruppe else "", "tiefe": tiefe})
        elif unter:
            kategorien.append({"pfad": pfad, "name": _name(pfad), "eltern": gruppe})
        if tiefe >= TIEFE:
            return
        for o in unter:
            if o not in cds:
                ordner(o["pfad"], pfad, tiefe + 1)

    da, weg, neu = _oben(liste, freigaben)
    for oben in da:
        if oben.lower().endswith(hoerbuch.AUDIO):
            continue                                   # einzelne Lieder ganz oben: kein Album zum Suchen
        ordner(oben, "", 1)
    return _ergebnis(lies, eintraege, kategorien, weg, neu)


FOLGE_AB_BYTES, FOLGEN_AB = 20_000_000, 3           # so groß ist eine ganze Hörspiel-Folge als eine Datei (Kapitel sind viel kleiner)


def hoerbuecher_scannen(liste):
    """Hörbücher und Hörspiele: wie Musik (Reihe = Künstler, Folge = Album). Liegen in einem Ordner lauter große Dateien, ist jede eine Folge."""
    gelesen = {}

    def merken(pfad):
        l = liste(pfad)
        gelesen[pfad] = l
        return l
    oben = merken("")
    scan = musik_scannen(merken, [x["pfad"] for x in oben["ordner"]])
    aus = []
    for x in scan["eintraege"]:
        titel = (gelesen.get(x["pfad"]) or {}).get("titel") or []
        if len(titel) >= FOLGEN_AB and sum(t.get("groesse") or 0 for t in titel) / len(titel) >= FOLGE_AB_BYTES:
            aus += [dict(x, pfad=t["pfad"], name=t["name"], gruppe=x["pfad"], kuenstler=x["name"], datei=True) for t in titel]
        else:
            aus.append(x)
    return dict(scan, eintraege=aus + [{"pfad": t["pfad"], "name": t["name"], "typ": "album", "gruppe": "", "kuenstler": "", "tiefe": 1, "datei": True}
                                       for t in oben["titel"]])


def alten_stand_uebernehmen(scan, alt):
    """Was unter einem gerade nicht lesbaren Ordner lag, bleibt aus dem letzten Katalog stehen."""
    zu = scan.get("nicht_lesbar") or []
    if not zu or not alt:
        return scan
    drunter = lambda p: any(p == z or p.startswith(z + "/") for z in zu)            # noqa: E731
    for feld in ("eintraege", "kategorien"):
        da = {x["pfad"] for x in scan[feld]}
        scan[feld] += [x for x in alt.get(feld) or [] if x["pfad"] not in da and drunter(x["pfad"])]
    return scan


def umgezogen(alt, neu):
    """{alter Pfad: neuer Pfad} - derselbe Dateiname liegt jetzt eindeutig woanders (Eltern haben in Ordner sortiert)."""
    vorher, jetzt = {x["pfad"] for x in alt}, {x["pfad"] for x in neu}
    nach = {}
    for p in jetzt:
        nach.setdefault(_name(p).lower().strip(), []).append(p)
    aus, ziele = {}, set()
    kuenstler = {x["pfad"]: str(x.get("kuenstler") or "").lower() for x in list(alt) + list(neu)}          # „Greatest Hits“ gibt es oft
    for p in sorted(vorher - jetzt):
        ziel = nach.get(_name(p).lower().strip()) or []
        if len(ziel) == 1 and ziel[0] not in ziele and ziel[0] not in vorher and kuenstler[p] == kuenstler[ziel[0]]:
            aus[p] = ziel[0]
            ziele.add(ziel[0])
    return aus


# ------------------------------------------------------------ Treffer-Sicherheit
def _norm(text):
    t = unicodedata.normalize("NFKD", str(text or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\b(der|die|das|the|a|an|ein|eine)\b", " ", t)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _nur_nummer_anders(a, b):
    kurz, lang = sorted((a, b), key=len)
    rest = lang[len(kurz):].strip() if lang.startswith(kurz) else ""
    return bool(re.fullmatch(r"(teil |part |vol |volume )?(\d{1,2}|ii|iii|iv|v)", rest))


def sicherheit(suche, titel, jahr_gesucht="", jahr_gefunden="", weitere_titel=()):
    """0–100: Wie gut passt ein Treffer zur Suche? Titel-Ähnlichkeit (auch Originaltitel), Jahr +/−."""
    return int(max(0, min(100, round(treffer_wert(suche, titel, jahr_gesucht, jahr_gefunden, weitere_titel)))))


def treffer_wert(suche, titel, jahr_gesucht="", jahr_gefunden="", weitere_titel=()):
    """Wie ``sicherheit``, aber ohne Grenze nach oben: zum Vergleichen mehrerer Treffer. Ein Jahr daneben ist normal (Kinostart hier)."""
    s = _norm(suche)
    if not s:
        return 0
    beste = 0.0
    for t in (titel, *weitere_titel):
        n = _norm(t)
        if not n:
            continue
        r = difflib.SequenceMatcher(None, s, n).ratio()
        if s == n:
            r = 1.0
        elif n.startswith(s + " ") or s.startswith(n + " "):
            kurz, lang = sorted((len(s), len(n)))      # „Oben“ ↔ „Oben (Extended)“ ja, „Disney“ ↔ „Disney Junior …“ kaum
            r = max(r, 0.5 + 0.5 * kurz / lang)
        if s != n and _nur_nummer_anders(s, n):
            r = min(r, 0.6)                            # „Paddington“ ↔ „Paddington 2“: wahrscheinlich die Fortsetzung
        beste = max(beste, r)
    wert = beste * 100
    if jahr_gesucht and jahr_gefunden:
        try:
            daneben = abs(int(jahr_gesucht) - int(str(jahr_gefunden)[:4]))
        except ValueError:
            return wert
        wert += {0: 10, 1: 5}.get(daneben, -25 if daneben < 4 else -40)
    return wert
