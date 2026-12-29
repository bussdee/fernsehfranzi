"""FernsehFranzi 8.0.25 - Cover, Beschreibungen und Titellisten per Knopf (nur auf Wunsch der Eltern, lokal gespeichert).

Musik:  MusicBrainz (Album suchen: Künstler = oberster Ordner, Album = Unterordner) + Cover Art Archive (Cover) - ohne Konto.
Filme:  TMDB (The Movie Database) mit dem eigenen API-Schlüssel der Eltern (Einstellung "metadaten": {"tmdb": "…"}).
Gespeichert in <daten>/metadaten.json, Bilder in <daten>/metadaten/. Die Eltern drücken „Infos holen“;
nur neue Filme bekommen ihre Infos nach dem Scan der Videothek von selbst (ohne TMDB-Schlüssel nie). MusicBrainz verlangt höchstens eine Anfrage je Sekunde und eine Kennung (User-Agent ohne private Daten).

Eintrag Musik  {"titel", "kuenstler", "jahr", "titelliste": [..], "cover": "m-…jpg", "quelle": "musicbrainz"}
Eintrag Film   {"titel", "jahr", "beschreibung", "cover": "f-…jpg", "quelle": "tmdb", "fsk": 6}
Beide seit 9.0.2 mit "stand": SUCHSTAND. Ältere Einträge sucht „Infos holen“ einmal neu (die Wahl der Eltern bleibt immer).
"""
import difflib
import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request

from . import daten

MB = "https://musicbrainz.org/ws/2"
CAA = "https://coverartarchive.org"
TMDB = "https://api.themoviedb.org/3"
TMDB_BILD = "https://image.tmdb.org/t/p/w342"
TMDB_SZENE = "https://image.tmdb.org/t/p/w780"          # 9.0.11: breites Szenenbild für die Startseite der Videothek
TMDB_KLEIN = "https://image.tmdb.org/t/p/w154"          # 8.0.45: Vorschau in der Suche von Hand (lädt der Browser der Eltern)
TREFFER_AB = 55               # schlechter passende Treffer werden gar nicht erst übernommen
KENNUNG = "FernsehFranzi/8 (Kinderfernseher, privat)"
BILD_MAX = 1_500_000
NAME = re.compile(r"[mfs]-[0-9a-f]{16}\.jpg\Z")
MBID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SCHLUESSEL = re.compile(r"[0-9a-fA-F]{32}\Z")


ZUSATZ = ("genres", "reihe", "szene", "folgen")
STAFFELN_MAX = 15
SUCHSTAND = 2                 # höher: Alle nicht von Hand gewählten Treffer werden beim nächsten „Infos holen“ neu gesucht
MB_VERSUCHE = 5
SCHREIBEN_S = 30              # beim Holen vieler Infos nur so oft auf die Speicherkarte
FSK = (0, 6, 12, 16, 18)


class MetadatenFehler(ValueError):
    pass


VIDEO_ENDUNG = re.compile(r"\.(mp4|m4v|mkv|avi|mov|webm|mpg|mpeg|ts|wmv|flv)\Z", re.I)
# 8.0.45: Zusätze aus Dateinamen, die die Suche verderben (Qualität, Sprache, Staffel/Folge)
ZUSAETZE = re.compile(r"\b(2160p|1080p|720p|576p|480p|4k|uhd|hd|sd|x26[45]|h\.?26[45]|hevc|avc|aac|ac3|dts|bluray|blu-ray|brrip|bdrip|"
                      r"dvdrip|dvd|webrip|web-?dl|web|hdtv|german|deutsch|dl|ml|dubbed|extended|remastered|uncut|complete)\b.*", re.I)
FOLGE = re.compile(r"\b(s\d{1,2}\s*e\d{1,3}|\d{1,2}x\d{2}|staffel\s*\d+|season\s*\d+|folge\s*\d+|episode\s*\d+|teil\s*\d+)\b.*", re.I)


def sauberer_name(name):
    """Ordnernamen fürs Suchen aufräumen: „01 - Album (2004) [mp3]“ -> „Album“. 8.0.45: auch Dateiendung, Qualitäts-
    und Sprach-Zusätze, Staffel/Folge („Film.2018.1080p.German.mp4“ -> „Film“)."""
    n = VIDEO_ENDUNG.sub("", unicodedata.normalize("NFC", str(name or "")).strip())        # „Ü“ aus zwei Zeichen (Mac) findet kein Dienst
    n = re.sub(r"^\s*(0\d\d|\d{1,2})\s*[-._]\s*", "", n)       # „03_Album“, „01 - Album“ (nicht „101.Dalmatiner“)
    n = re.sub(r"[_.]+", " ", n)
    n = re.sub(r"\b(19\d\d|20\d\d)\b(?!\))", "(\\1)", n) if not re.search(r"\((19|20)\d\d\)", n) else n
    n = ZUSAETZE.sub("", n)
    n = FOLGE.sub("", n)
    n = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", n)
    n = re.sub(r"^\s*(0\d\d|\d{1,2})\s*[-._]\s*", "", n)
    n = re.sub(r"[_.]+", " ", n)
    return " ".join(n.split()).strip(" -–:,")


def jahr_aus(name):
    m = re.search(r"[(\[](19\d\d|20\d\d)[)\]]", str(name or "")) or re.search(r"(?<!\d)(19\d\d|20\d\d)(?!\d)", str(name or ""))
    return m.group(1) if m else ""


def film_varianten(name):
    """Suchtexte für einen Film, der beste zuerst: „Pixar's.Ratatouille.2007.mp4“ -> Ratatouille, …; „Aladdin.1.1992“ -> Aladdin 1, Aladdin."""
    voll = sauberer_name(name)
    ohne = re.sub(r"^(walt\s+)?(disney|pixar|dreamworks)\s*['’`´]?\s*s?\s+(?=\S)", "", voll, flags=re.I).strip()
    aus = [ohne or voll, voll]
    erste = re.sub(r"\s+(teil\s+)?(1|i)$", "", aus[0], flags=re.I)                  # Teil 1 heißt fast immer nur wie der Film
    aus.append(erste)
    aus.append(re.sub(r"\bbrothers\b", "Bros.", aus[0], flags=re.I))
    roh = " ".join(re.sub(r"[_.]+", " ", VIDEO_ENDUNG.sub("", unicodedata.normalize("NFC", str(name or "")))).split())
    if re.match(r"\d{1,2}\s+\D", roh):                                            # „7.Zwerge“: Die Zahl gehört vielleicht zum Titel
        aus.append("%s %s" % (roh.split()[0], aus[0]))
    aus.append(re.split(r"\s+[-–:]\s+", aus[0])[0].strip())
    return [t for t in dict.fromkeys(aus) if len(t) > 1 or t == voll]


SAMMLUNG = re.compile(r"^(@\d|various( artists)?|verschiedene|diverse?|_diverse|sampler|compilations?|soundtracks?|unknown( artist)?|unbekannt|va|musik)$", re.I)
ALBUM_REST = re.compile(r"\b(flac|mp3|cds|cdm|web|vinyl|\d+\s*cd\s*box|\d*\s*kbp?s|\d*\s*kbits?|cannapower)\b", re.I)


def _glatt(text):
    t = str(text or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"^\s*the\s+", "", t))


def _gleicher_kuenstler(a, b):
    a, b = _glatt(a), _glatt(b)
    return bool(a and b) and (a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8)


def album_angaben(ordner, name):
    """(Künstler, Album, Jahr) aus Ordner darüber und Ordnername. Versteht „1994 -- Künstler - Album“, „[E] Album [123] [2021]“,
    „Künstler_-_Album_(2022)“, „05 - Album“, „Künstler - Album (Deluxe) (192 kbps)“."""
    n, ordner = (unicodedata.normalize("NFC", str(x or "")).strip() for x in (name, ordner))
    jahr = jahr_aus(n)
    n = re.sub(r"\(((vol(ume)?\.?|teil|part)\s*\d+)\)", r" \1 ", n, flags=re.I)              # „(Volume 10)“ unterscheidet die Alben
    n = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}", " ", n)
    n = re.sub(r"(?<=\w)-(\d?cd|de|en|web)-.*$", " ", n, flags=re.I)                   # „-3CD-DE-2017-XY“
    n = re.sub(r"[\[(][^\])]*$", " ", n).replace("_", " ")                            # abgeschnittene Klammer am Ende
    if not re.search(r"\S\s+\S", n):
        n = n.replace(".", " ")                                                     # „Frei.Wild“ ohne Leerzeichen
    n = ALBUM_REST.sub(" ", n)
    k = "" if SAMMLUNG.match(str(ordner or "").strip()) else str(ordner or "").strip()
    if re.search(r"\s-\s", k):                                                       # Ordner darüber ist selbst „Künstler - Album (Jahr)“
        k = album_angaben("", k)[0] or k
    teile = [t.strip(" .,") for t in re.split(r"\s+[-–]+\s*|\s*[-–]+\s+|--+", " " + n + " ")]
    if len([t for t in teile if t]) == 1 and k:                                      # „Kuenstler-Album_Name“
        vorn, _, hinten = teile[[i for i, t in enumerate(teile) if t][0]].partition("-")
        if hinten and _gleicher_kuenstler(vorn, k):
            teile = [vorn, hinten]
    teile = [re.sub(r"[-\s]+(19|20)\d\d$", "", t).strip(" -") if len(t) > 5 else t for t in teile]
    rest = [t for t in teile if t and not (re.fullmatch(r"(19|20)\d\d", t) and t == jahr)]
    if len(rest) > 1 and re.fullmatch(r"\d{1,2}", rest[0]):                            # „05 - Asylum“
        rest = rest[1:]
    if len(rest) > 1 and k and _gleicher_kuenstler(rest[0], k):
        rest = rest[1:]
    elif len(rest) > 1 and not k:
        k, rest = rest[0], rest[1:]
    album = " - ".join(rest) or sauberer_name(name)
    album = re.sub(r"^\d{1,2}\s*[.\-]\s+", "", album)                                  # „04. Freitag Nacht“
    return k, " ".join(album.split()), jahr


class Metadaten:
    def __init__(self, ordner, oeffne=urllib.request.urlopen, schlaf=time.sleep):
        self.pfad = os.path.join(ordner, "metadaten.json")
        self.bilder = os.path.join(ordner, "metadaten")
        self.oeffne, self.schlaf = oeffne, schlaf
        d = daten.lies_json(self.pfad, {}) or {}
        self.daten = {"musik": d.get("musik") or {}, "filme": d.get("filme") or {},
                      "katalog": d.get("katalog") or {},          # 8.0.27x: Ergebnis des letzten Scans je Art (medienscan.py)
                      "kategorien": d.get("kategorien") or {}}    # Name/Symbol je Kategorie-Ordner (Eltern)
        self.daten["vergeblich"] = d.get("vergeblich") or {}         # 9.0.2: {art: {pfad: SUCHSTAND}} - gesucht und nichts gefunden
        self._mb_zuletzt = 0.0
        self._sammeln, self._offen, self._geschrieben = False, False, 0.0

    def speichern(self):
        if self._sammeln and time.monotonic() - self._geschrieben < SCHREIBEN_S:
            self._offen = True
            return
        daten.schreibe_json(self.pfad, self.daten)
        self._offen, self._geschrieben = False, time.monotonic()

    def sammeln(self, an):
        """Während „Infos holen“ läuft: seltener schreiben. Am Ende steht alles auf der Karte."""
        self._sammeln = bool(an)
        if not an and self._offen:
            self.speichern()

    def offen(self, art, pfad, neu=False):
        """Soll „Infos holen“ diesen Eintrag suchen?"""
        e = self.eintrag(art, pfad) or {}
        if e.get("von_hand"):
            return False
        if neu:
            return True
        if e.get("quelle") not in ("tmdb", "musicbrainz"):
            return (self.daten["vergeblich"].get(art) or {}).get(pfad) != SUCHSTAND
        return e.get("stand") != SUCHSTAND and (art == "filme" or not e.get("cover") or (e.get("sicherheit") or 0) < 70)

    def _nichts(self, art, pfad):
        """Kein passender Treffer: merken. Ein alter, von selbst gesetzter Treffer war dann falsch und geht weg."""
        self.daten["vergeblich"].setdefault(art, {})[pfad] = SUCHSTAND
        e = self.eintrag(art, pfad)
        if e and not e.get("von_hand") and not e.get("cover_eigen") and not e.get("kein_cover"):
            self.loeschen(art, pfad)
        self.speichern()

    def umziehen(self, art, wege):
        """Der Film oder das Album liegt jetzt in einem anderen Ordner: Infos und Cover ziehen mit, der alte Eintrag geht."""
        alle, geaendert = self.daten.get(art) or {}, False
        for alt, neu in wege.items():
            e = alle.get(alt)
            if not e:
                continue
            da = alle.get(neu)
            if not da or (e.get("von_hand") or e.get("cover_eigen")) and not (da.get("von_hand") or da.get("cover_eigen")):
                alle[neu] = e
                (self.daten["vergeblich"].get(art) or {}).pop(neu, None)
            del alle[alt]
            geaendert = True
        if geaendert:
            self.speichern()

    def eintrag(self, art, pfad):
        return self.daten.get(art, {}).get(pfad)

    def bild_pfad(self, name):
        if not NAME.fullmatch(str(name or "")):
            return None
        p = os.path.join(self.bilder, name)
        return p if os.path.isfile(p) else None

    # ------------------------------------------------------------ Netz
    def _json(self, adresse, kopf=None):
        anfrage = urllib.request.Request(adresse, headers=dict({"User-Agent": KENNUNG, "Accept": "application/json"}, **(kopf or {})))
        try:
            with self.oeffne(anfrage, timeout=20) as a:
                return json.loads(a.read(2_000_000).decode("utf-8"))
        except (OSError, ValueError) as f:
            raise MetadatenFehler("Der Dienst antwortet gerade nicht (%s)." % str(f)[:80]) from None

    def _mb(self, pfad, **werte):
        for versuch in range(MB_VERSUCHE):
            warten = 1.1 + versuch * 2 - (time.monotonic() - self._mb_zuletzt)      # der Dienst sagt oft kurz „503, gerade voll“
            if warten > 0:
                self.schlaf(warten)
            self._mb_zuletzt = time.monotonic()
            try:
                return self._json("%s/%s?%s" % (MB, pfad, urllib.parse.urlencode(dict(werte, fmt="json"))))
            except MetadatenFehler:
                if versuch == MB_VERSUCHE - 1:
                    raise

    def _bild(self, adresse, art, schluessel):
        try:
            with self.oeffne(urllib.request.Request(adresse, headers={"User-Agent": KENNUNG}), timeout=30) as a:
                roh = a.read(BILD_MAX + 1)
        except OSError:
            return None
        if len(roh) > BILD_MAX or not (roh[:3] == b"\xff\xd8\xff" or roh[:8] == b"\x89PNG\r\n\x1a\n"):
            return None
        name = "%s-%s.jpg" % (art, hashlib.sha256(schluessel.encode("utf-8")).hexdigest()[:16])
        os.makedirs(self.bilder, exist_ok=True)
        with open(os.path.join(self.bilder, name), "wb") as f:
            f.write(roh)
        return name

    # ------------------------------------------------------------ Musik
    def _mb_releases(self, album, kuenstler="", limit=5, genau=True):
        def feld(name, text):
            text = re.sub(r'[+\-&|!(){}\[\]^"~*?:\\/]', " ", text)
            return '%s:"%s"' % (name, " ".join(text.split())) if genau else "%s:(%s)" % (name, " ".join(text.split()))
        frage = feld("release", album) + (" AND " + feld("artist", kuenstler) if kuenstler else "")
        return [t for t in (self._mb("release/", query=frage, limit=limit).get("releases") or []) if t.get("id")]

    @staticmethod
    def _rel_kurz(t):
        return {"id": str(t["id"]), "titel": str(t.get("title") or "")[:120], "jahr": str(t.get("date") or "")[:4],
                "kuenstler": ", ".join(str(x.get("name") or "") for x in t.get("artist-credit") or [] if isinstance(x, dict))[:120]}

    def musik_holen(self, pfad, kuenstler, album, ohne_kuenstler_erlaubt=False):
        """Album bei MusicBrainz suchen, Titelliste und Cover holen. Rückgabe: Eintrag oder None (nichts gefunden).
        Neu: ohne_kuenstler_erlaubt - ist der Ordner darüber vielleicht nur eine Kategorie („Kinderlieder/Album“), wird
        ohne Künstler noch einmal gesucht (strenger: Treffer-Wert ≥ 90)."""
        from . import medienscan
        k, a, jahr = album_angaben(kuenstler, album)
        if not a:
            return None
        def passend(liste, mit):
            """[(Wert, Treffer)] der beste zuerst: Titel, Künstler und Jahr zählen, nicht die Reihenfolge des Dienstes."""
            aus = []
            for t in liste:
                x = self._rel_kurz(t)
                wert = medienscan.treffer_wert(a, x["titel"], jahr, "")
                if mit and not _gleicher_kuenstler(mit, x["kuenstler"]):
                    wert -= 30
                if jahr and x["jahr"]:
                    wert += 3 if x["jahr"] == jahr else 0
                aus.append((wert, t))
            return sorted(aus, key=lambda w: -w[0])
        kurz = re.split(r"\s+-\s+|:\s", a)[0].strip()
        versuche = [(a, k, True), (a, k, False)] if k else [(a, "", True)]
        if k and kurz != a and len(kurz) > 3:
            versuche.append((kurz, k, True))
        treffer, mit = [], k
        for text, wer, genau in versuche:
            treffer = [w for w in passend(self._mb_releases(text, wer, 8, genau), wer) if w[0] >= 60]
            if treffer:
                break
        if not treffer and k and ohne_kuenstler_erlaubt:
            treffer, mit = [w for w in passend([t for t in self._mb_releases(a) if int(t.get("score") or 0) >= 90], "") if w[0] >= 80], ""
        if not treffer:
            self._nichts("musik", pfad)
            return None
        e = self._album_speichern(pfad, treffer[0][1]["id"], a, treffer[0][1])
        wert = int(max(0, min(100, round(treffer[0][0]))))
        e["sicherheit"] = wert if mit else min(60, wert)
        e["alternativen"] = [self._rel_kurz(t) for _, t in treffer[1:5]]
        e["suche"] = (mit + " – " if mit else "") + a
        e["stand"] = SUCHSTAND
        self.speichern()
        return e

    @staticmethod
    def _stile(voll):
        """9.1.1: Stile eines Albums, die meistgenannten zuerst: von der Platte, sonst vom Künstler."""
        gruppe = voll.get("release-group") if isinstance(voll.get("release-group"), dict) else {}
        def namen(x):
            liste = [g for g in (x or {}).get("genres") or [] if isinstance(g, dict) and g.get("name")]
            return [str(g["name"])[:40] for g in sorted(liste, key=lambda g: -(g.get("count") or 0))]
        aus = ["soundtrack"] if "Soundtrack" in (gruppe.get("secondary-types") or []) else []
        aus += namen(gruppe) + namen(voll)
        for a in voll.get("artist-credit") or []:
            wer = namen(a.get("artist")) if isinstance(a, dict) and isinstance(a.get("artist"), dict) else []
            aus += wer if len(aus) < 2 else [s for s in wer if re.search(r"child|kinder", s, re.I)]
        return list(dict.fromkeys(aus))[:8]

    def stile_offen(self, pfad):
        e = self.eintrag("musik", pfad) or {}
        return "stile" not in e and bool(MBID.fullmatch(str(e.get("mbid") or "")))

    def stile_holen(self, pfad):
        """Nur die Stile zu einem schon gefundenen Album nachholen; Titel und Cover bleiben."""
        e = self.eintrag("musik", pfad)
        stile = self._stile(self._mb("release/%s" % e["mbid"], inc="artist-credits+release-groups+genres"))
        if self.eintrag("musik", pfad) is e:
            e["stile"] = stile
            self.speichern()

    def _album_speichern(self, pfad, mbid, suche="", rel=None):
        voll = dict(rel or {}, **{k: v for k, v in self._mb("release/%s" % mbid, inc="recordings+artist-credits+release-groups+genres").items() if v})
        titel = [str(t.get("title") or "") for m in voll.get("media") or [] for t in m.get("tracks") or []][:60]
        kuenstler_ = ", ".join(str(x.get("name") or "") for x in voll.get("artist-credit") or [] if isinstance(x, dict))
        alt = self.daten["musik"].get(pfad) or {}
        e = {"titel": str(voll.get("title") or suche)[:120], "kuenstler": kuenstler_[:120], "jahr": str(voll.get("date") or "")[:4],
             "titelliste": titel, "quelle": "musicbrainz", "mbid": str(voll.get("id") or mbid)}
        e["stile"] = self._stile(voll)
        if alt.get("kein_cover"):
            e["kein_cover"] = True                                   # „ohne Cover“ der Eltern bleibt
        elif alt.get("cover_eigen") and self.bild_pfad(alt.get("cover")):
            e["cover"], e["cover_eigen"] = alt["cover"], True        # ein hochgeladenes Cover bleibt
        else:
            cover = self._bild("%s/release/%s/front-250" % (CAA, e["mbid"]), "m", pfad)
            gruppe = str((voll.get("release-group") or {}).get("id") or "")
            if not cover and MBID.fullmatch(gruppe):               # 9.0.2: dieselbe Platte in einer anderen Ausgabe hat oft ein Bild
                cover = self._bild("%s/release-group/%s/front-250" % (CAA, gruppe), "m", pfad)
            if cover:
                e["cover"] = cover
            elif alt.get("mbid") == e["mbid"] and self.bild_pfad(alt.get("cover")):
                e["cover"] = alt["cover"]
        self.daten["musik"][pfad] = e
        (self.daten["vergeblich"].get("musik") or {}).pop(pfad, None)
        self.speichern()
        return e

    def musik_suchen(self, text):
        """Suche von Hand (Elternbereich): „Künstler – Album“ oder nur „Album“; bis zu 8 Alben mit kleinem Cover."""
        text = " ".join(str(text or "").split())[:100]
        if not text:
            raise MetadatenFehler("Bitte einen Album-Titel eingeben.")
        k, _, a = text.partition(" – ") if " – " in text else text.partition(" - ")
        album, kuenstler = (a, k) if a else (k, "")
        aus = []
        for t in self._mb_releases(album.strip(), kuenstler.strip(), limit=8)[:8]:
            x = self._rel_kurz(t)
            x["poster"] = "%s/release/%s/front-250" % (CAA, x["id"])
            aus.append(x)
        return aus

    def musik_waehlen(self, pfad, mbid):
        if not MBID.fullmatch(str(mbid or "")):
            raise MetadatenFehler("Ungültiger Treffer.")
        self._wahl_vorbereiten("musik", pfad)
        e = self._album_speichern(pfad, mbid)
        e.update(von_hand=True, sicherheit=100)
        self.speichern()
        return e

    # ------------------------------------------------------------ Filme
    def _tmdb_suche(self, text, schluessel, jahr="", sprache="de-DE"):
        werte = {"api_key": schluessel, "language": sprache, "query": text, "include_adult": "false"}
        if jahr:
            werte["year"] = jahr
        treffer = self._json("%s/search/multi?%s" % (TMDB, urllib.parse.urlencode(werte))).get("results") or []
        return [t for t in treffer if t.get("media_type") in ("movie", "tv")]

    @staticmethod
    def _pruefe_schluessel(schluessel):
        if not SCHLUESSEL.fullmatch(str(schluessel or "")):
            raise MetadatenFehler("Bitte zuerst den TMDB-Schlüssel eintragen (32 Zeichen, „API-Schlüssel (v3)“).")

    def _tmdb_art(self, art, text, schluessel, jahr="", sprache="de-DE"):
        """9.0.2: nur Filme oder nur Serien suchen. Nur dort wirkt das Jahr (bei „multi“ überliest TMDB es)."""
        werte = {"api_key": schluessel, "language": sprache, "query": text, "include_adult": "false"}
        if jahr:
            werte["year" if art == "movie" else "first_air_date_year"] = jahr
        treffer = self._json("%s/search/%s?%s" % (TMDB, art, urllib.parse.urlencode(werte))).get("results") or []
        return [dict(t, media_type=art) for t in treffer if isinstance(t.get("id"), int)]

    def film_treffer(self, name, schluessel, typ=""):
        """Alle Kandidaten mit Wert, der beste zuerst: [(Wert, Treffer)]. Verglichen werden Titel, Originaltitel und Jahr über mehrere
        Schreibweisen; erst bei Gleichstand zählt, wie bekannt ein Film ist."""
        from . import medienscan
        jahr, da = jahr_aus(name), {}

        def dazu(text, abzug, art, j="", sprache="de-DE"):
            liste = self._tmdb_art(art, text, schluessel, j, sprache)
            for t in liste[:12]:
                x = self._treffer_kurz(t)
                wert = medienscan.treffer_wert(text, x["titel"], jahr, x["jahr"], (t.get("original_title") or t.get("original_name") or "",)) - abzug
                if j and x["jahr"] == jahr and len(liste) <= 3:            # genau dieses Jahr und fast nichts anderes: ein zweiter deutscher Titel
                    wert = max(wert, 62)
                alt = da.get((art, t["id"]))
                if alt is None or alt[0] < wert:
                    da[(art, t["id"])] = (wert, t)
        beste = lambda: max((w for w, _ in da.values()), default=0)        # noqa: E731
        arten = ("tv", "movie") if typ == "serie" else ("movie", "tv")
        texte = film_varianten(name)
        for nr, art in enumerate(arten):
            for i, text in enumerate(texte):
                abzug = i * 2 + (12 if nr and typ else 0)
                if jahr:
                    dazu(text, abzug, art, jahr)
                if beste() < 95:
                    dazu(text, abzug, art)
                if beste() >= 95:
                    break
            if beste() >= 80:
                break
        if beste() < 70 and texte:
            dazu(texte[0], 3, arten[0], "", "en-US")
        return sorted(da.values(), key=lambda w: (-round(w[0]), -(w[1].get("vote_count") or 0), -(w[1].get("popularity") or 0)))

    def film_holen(self, pfad, name, schluessel, typ=""):
        """Infos und Cover zu einem Film oder einer Serie. None: nichts Passendes gefunden (lieber der Dateiname als ein falscher Film)."""
        self._pruefe_schluessel(schluessel)
        suche, jahr = sauberer_name(name), jahr_aus(name)
        if not suche:
            return None
        treffer = self.film_treffer(name, schluessel, typ)
        if not treffer or treffer[0][0] < TREFFER_AB:
            self._nichts("filme", pfad)
            return None
        wert, t = treffer[0]
        gleich = [x for x in treffer if x[0] >= wert - 2 and (x[1].get("vote_count") or 0) * 4 >= (t.get("vote_count") or 0)] if not jahr else []
        alt = self.eintrag("filme", pfad) or {}
        if len(gleich) > 1:                                              # gleich heißender Film ohne Jahr: der bisherige bleibt, sonst der bekanntere
            t = next((x[1] for x in gleich if x[1]["id"] == alt.get("tmdb")), t)
            wert = min(wert, 65)
        e = self._film_speichern(pfad, t, suche)
        self._fsk_holen(e, schluessel)
        e["sicherheit"] = int(max(0, min(100, round(wert))))
        e["alternativen"] = [self._treffer_kurz(x) for _, x in treffer if x["id"] != t["id"]][:5]
        e["suche"] = film_varianten(name)[0] + (" (%s)" % jahr if jahr else "")
        e["stand"] = SUCHSTAND
        self.speichern()
        return e

    def _fsk_holen(self, e, schluessel):
        """Altersfreigabe für Deutschland. Fehlt sie, bleibt "fsk" None; ein Netzfehler hier kostet nicht den ganzen Treffer."""
        art = "movie" if e.get("art") != "tv" else "tv"
        try:
            e["fsk"] = self._fsk(self._json("%s/%s/%d/%s?%s" % (TMDB, art, int(e["tmdb"]), "release_dates" if art == "movie" else "content_ratings",
                                                              urllib.parse.urlencode({"api_key": schluessel}))))
        except (MetadatenFehler, TypeError, ValueError):
            e["fsk"] = None

    @staticmethod
    def _fsk(d):
        werte = []
        for land in d.get("results") or []:
            if isinstance(land, dict) and land.get("iso_3166_1") == "DE":
                werte += [land.get("rating")] + [x.get("certification") for x in land.get("release_dates") or [] if isinstance(x, dict)]
        zahlen = [int(m.group()) for m in (re.search(r"\d{1,2}", str(w or "")) for w in werte) if m]
        zahlen = [z for z in zahlen if z in FSK]
        return max(zahlen) if zahlen else None

    @staticmethod
    def _treffer_kurz(t):
        return {"id": int(t["id"]), "art": t.get("media_type"), "titel": str(t.get("title") or t.get("name") or "")[:120],
                "jahr": str(t.get("release_date") or t.get("first_air_date") or "")[:4],
                "poster": (TMDB_KLEIN + str(t["poster_path"])) if t.get("poster_path") else None}

    def film_suchen(self, text, schluessel):
        """8.0.45: Suche von Hand (Elternbereich) - bis zu 8 Treffer mit kleinem Poster zum Auswählen."""
        self._pruefe_schluessel(schluessel)
        text = " ".join(str(text or "").split())[:100]
        if not text:
            raise MetadatenFehler("Bitte einen Titel eingeben.")
        return [self._treffer_kurz(t) for t in self._tmdb_suche(text, schluessel)[:8] if isinstance(t.get("id"), int)]

    def film_waehlen(self, pfad, tmdb_id, art, schluessel):
        """8.0.45: Treffer aus der Suche von Hand übernehmen (Titel, Jahr, Beschreibung, Poster)."""
        self._pruefe_schluessel(schluessel)
        if art not in ("movie", "tv") or not isinstance(tmdb_id, int) or isinstance(tmdb_id, bool) or tmdb_id <= 0:
            raise MetadatenFehler("Ungültiger Treffer.")
        t = self._json("%s/%s/%d?%s" % (TMDB, art, tmdb_id, urllib.parse.urlencode({"api_key": schluessel, "language": "de-DE"})))
        t["media_type"] = art
        self._wahl_vorbereiten("filme", pfad)
        e = self._film_speichern(pfad, t, "")
        self._fsk_holen(e, schluessel)
        e["von_hand"], e["sicherheit"] = True, 100                                 # „Alles neu holen“ lässt die Wahl der Eltern stehen
        self.speichern()
        return e

    def _film_speichern(self, pfad, t, suche):
        e = {"titel": str(t.get("title") or t.get("name") or suche)[:120],
             "jahr": str(t.get("release_date") or t.get("first_air_date") or "")[:4],
             "beschreibung": str(t.get("overview") or "")[:900], "quelle": "tmdb", "art": t.get("media_type"), "tmdb": t.get("id")}
        alt = self.daten["filme"].get(pfad) or {}
        if alt.get("kein_cover"):
            e["kein_cover"] = True                                   # „ohne Cover“ der Eltern bleibt
        elif alt.get("cover_eigen") and self.bild_pfad(alt.get("cover")):
            e["cover"], e["cover_eigen"] = alt["cover"], True        # ein hochgeladenes Cover bleibt
        elif t.get("poster_path"):
            cover = self._bild(TMDB_BILD + str(t["poster_path"]), "f", pfad) or self._bild(TMDB_BILD + str(t["poster_path"]), "f", pfad)
            if cover:
                e["cover"] = cover
            elif alt.get("tmdb") == e["tmdb"] and self.bild_pfad(alt.get("cover")):
                e["cover"] = alt["cover"]
        if alt.get("tmdb") == e["tmdb"]:                             # derselbe Film: Themen und Szenenbild bleiben
            e.update({k: alt[k] for k in ZUSATZ if k in alt})
        elif alt.get("szene") and self.bild_pfad(alt["szene"]):
            os.remove(self.bild_pfad(alt["szene"]))
        self.daten["filme"][pfad] = e
        (self.daten["vergeblich"].get("filme") or {}).pop(pfad, None)
        self.speichern()
        return e

    def zusatz_offen(self, pfad):
        """9.0.11: Fehlen zu diesem Film noch Themen (Genres), Filmreihe und Szenenbild?"""
        e = self.eintrag("filme", pfad) or {}
        return isinstance(e.get("tmdb"), int) and e.get("art") in ("movie", "tv") and "genres" not in e

    def zusatz_holen(self, pfad, schluessel, hoechste=None):
        """Themen, Filmreihe und Szenenbild für die Reihen der Videothek. Titel, Cover und Beschreibung bleiben, wie sie sind.
        Bei Serien auch die Namen der Folgen. ``hoechste``: {Staffel: höchste Folge im Ordner}; hat TMDB weniger, zählt es anders."""
        self._pruefe_schluessel(schluessel)
        e = self.eintrag("filme", pfad)
        nr, art = e["tmdb"], e["art"]
        d = self._json("%s/%s/%d?%s" % (TMDB, art, nr, urllib.parse.urlencode({"api_key": schluessel, "language": "de-DE"})))
        if not isinstance(d, dict):
            raise MetadatenFehler("Der Dienst antwortet gerade nicht.")
        szene = self._bild(TMDB_SZENE + str(d["backdrop_path"]), "s", "szene:" + pfad) if d.get("backdrop_path") else None
        folgen = {}
        for s in (d.get("seasons") or [])[:STAFFELN_MAX] if art == "tv" else []:
            n = s.get("season_number") if isinstance(s, dict) else None
            if not isinstance(n, int) or n < 1:
                continue
            self.schlaf(.3)
            liste = self._json("%s/tv/%d/season/%d?%s" % (TMDB, nr, n, urllib.parse.urlencode({"api_key": schluessel, "language": "de-DE"}))).get("episodes") or []
            namen = {str(x["episode_number"]): str(x.get("name") or "")[:120] for x in liste if isinstance(x, dict) and isinstance(x.get("episode_number"), int)}
            if (hoechste or {}).get(n, 0) <= max([int(k) for k in namen] or [0]):
                folgen[str(n)] = {k: v for k, v in namen.items() if v and not re.fullmatch(r"(Episode|Folge)\s*\d+", v)}
        if self.eintrag("filme", pfad) is not e or e.get("tmdb") != nr:             # die Eltern haben inzwischen etwas anderes gewählt
            return False
        e["genres"] = [g["id"] for g in d.get("genres") or [] if isinstance(g, dict) and isinstance(g.get("id"), int)][:8]
        reihe = (d.get("belongs_to_collection") or {}).get("name") if isinstance(d.get("belongs_to_collection"), dict) else None
        if reihe:
            e["reihe"] = str(reihe)[:80]
        if szene:
            e["szene"] = szene
        if any(folgen.values()):
            e["folgen"] = folgen
        self.speichern()
        return True

    # ------------------------------------------------------------ Von Hand (Elternbereich)
    def _wahl_vorbereiten(self, art, pfad):
        """Wählen die Eltern einen Treffer, kommt dessen Cover (ein eigenes Cover bzw. „ohne Cover“ endet)."""
        alt = self.daten[art].get(pfad) or {}
        alt.pop("kein_cover", None)
        if alt.pop("cover_eigen", None) and self.bild_pfad(alt.get("cover")):
            os.remove(self.bild_pfad(alt.pop("cover")))

    def cover_setzen(self, art, pfad, roh, name_vorschlag=""):
        """Ein eigenes Cover (JPEG/PNG, vom Handy schon verkleinert) für einen Film/ein Album speichern."""
        if art not in ("filme", "musik"):
            raise MetadatenFehler("Unbekannte Art.")
        if not roh or len(roh) > BILD_MAX or not (roh[:3] == b"\xff\xd8\xff" or roh[:8] == b"\x89PNG\r\n\x1a\n"):
            raise MetadatenFehler("Bitte ein JPEG- oder PNG-Bild (höchstens 1,5 MB).")
        e = self.daten[art].setdefault(pfad, {"titel": name_vorschlag[:120], "quelle": "eltern"})
        alt = e.get("cover")
        name = "%s-%s.jpg" % ("f" if art == "filme" else "m",
                              hashlib.sha256(("eigen:%s:%s" % (pfad, hashlib.sha256(roh).hexdigest())).encode("utf-8")).hexdigest()[:16])
        os.makedirs(self.bilder, exist_ok=True)
        with open(os.path.join(self.bilder, name), "wb") as f:
            f.write(roh)
        if alt and alt != name and self.bild_pfad(alt):
            os.remove(self.bild_pfad(alt))
        e.update(cover=name, cover_eigen=True)
        e.pop("kein_cover", None)
        self.speichern()
        return e

    def ohne_cover(self, art, pfad, an, name_vorschlag=""):
        """„Ohne Cover“: am Fernseher nur das Symbol (auch kein Bild aus dem Ordner). an=False nimmt das zurück."""
        e = self.daten[art].setdefault(pfad, {"titel": name_vorschlag[:120], "quelle": "eltern"})
        if an:
            if e.get("cover") and self.bild_pfad(e["cover"]):
                os.remove(self.bild_pfad(e["cover"]))
            e.pop("cover", None)
            e.pop("cover_eigen", None)
            e["kein_cover"] = True
        else:
            e.pop("kein_cover", None)
        self.speichern()
        return e

    def loeschen(self, art, pfad):
        e = self.daten.get(art, {}).pop(pfad, None)
        for bild in ("cover", "szene"):
            if e and e.get(bild) and self.bild_pfad(e[bild]):
                os.remove(self.bild_pfad(e[bild]))
        self.speichern()
