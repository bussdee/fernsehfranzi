"""FernsehFranzi 8.0.25 - Cover, Beschreibungen und Titellisten per Knopf (nur auf Wunsch der Eltern, lokal gespeichert).

Musik:  MusicBrainz (Album suchen: Künstler = oberster Ordner, Album = Unterordner) + Cover Art Archive (Cover) - ohne Konto.
Filme:  TMDB (The Movie Database) mit dem eigenen API-Schlüssel der Eltern (Einstellung "metadaten": {"tmdb": "…"}).
Gespeichert in <daten>/metadaten.json, Bilder in <daten>/metadaten/. Nichts passiert von selbst: die Eltern drücken
„Infos holen“. MusicBrainz verlangt höchstens eine Anfrage je Sekunde und eine Kennung (User-Agent ohne private Daten).

Eintrag Musik  {"titel", "kuenstler", "jahr", "titelliste": [..], "cover": "m-…jpg", "quelle": "musicbrainz"}
Eintrag Film   {"titel", "jahr", "beschreibung", "cover": "f-…jpg", "quelle": "tmdb"}
"""
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request

from . import daten

MB = "https://musicbrainz.org/ws/2"
CAA = "https://coverartarchive.org"
TMDB = "https://api.themoviedb.org/3"
TMDB_BILD = "https://image.tmdb.org/t/p/w342"
TMDB_KLEIN = "https://image.tmdb.org/t/p/w154"          # 8.0.45: Vorschau in der Suche von Hand (lädt der Browser der Eltern)
KENNUNG = "FernsehFranzi/8 (Kinderfernseher, privat)"
BILD_MAX = 1_500_000
NAME = re.compile(r"[mf]-[0-9a-f]{16}\.jpg\Z")
SCHLUESSEL = re.compile(r"[0-9a-fA-F]{32}\Z")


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
    n = VIDEO_ENDUNG.sub("", str(name or "").strip())
    n = re.sub(r"^\s*\d{1,3}\s*[-._]\s*", "", n)             # „03_Album“, „01 - Album“ (nicht „101 Dalmatiner“)
    n = re.sub(r"[_.]+", " ", n)
    n = re.sub(r"\b(19\d\d|20\d\d)\b(?!\))", "(\\1)", n) if not re.search(r"\((19|20)\d\d\)", n) else n
    n = ZUSAETZE.sub("", n)
    n = FOLGE.sub("", n)
    n = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", n)
    n = re.sub(r"^\s*\d{1,3}\s*[-._]\s*", "", n)
    n = re.sub(r"[_.]+", " ", n)
    return " ".join(n.split()).strip(" -–:,")


def jahr_aus(name):
    m = re.search(r"\((19\d\d|20\d\d)\)|\b(19\d\d|20\d\d)\b", str(name or ""))
    return (m.group(1) or m.group(2)) if m else ""


class Metadaten:
    def __init__(self, ordner, oeffne=urllib.request.urlopen, schlaf=time.sleep):
        self.pfad = os.path.join(ordner, "metadaten.json")
        self.bilder = os.path.join(ordner, "metadaten")
        self.oeffne, self.schlaf = oeffne, schlaf
        d = daten.lies_json(self.pfad, {}) or {}
        self.daten = {"musik": d.get("musik") or {}, "filme": d.get("filme") or {}}
        self._mb_zuletzt = 0.0

    def speichern(self):
        daten.schreibe_json(self.pfad, self.daten)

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
        warten = 1.1 - (time.monotonic() - self._mb_zuletzt)
        if warten > 0:
            self.schlaf(warten)
        self._mb_zuletzt = time.monotonic()
        return self._json("%s/%s?%s" % (MB, pfad, urllib.parse.urlencode(dict(werte, fmt="json"))))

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
    def musik_holen(self, pfad, kuenstler, album):
        """Album bei MusicBrainz suchen, Titelliste und Cover holen. Rückgabe: Eintrag oder None (nichts gefunden)."""
        k, a = sauberer_name(kuenstler), sauberer_name(album)
        if not a:
            return None
        frage = 'release:"%s"' % a.replace('"', "") + (' AND artist:"%s"' % k.replace('"', "") if k else "")
        treffer = (self._mb("release/", query=frage, limit=5).get("releases") or [])
        treffer = [t for t in treffer if int(t.get("score") or 0) >= 80]
        if not treffer:
            return None
        rel = treffer[0]
        voll = self._mb("release/%s" % rel["id"], inc="recordings")
        titel = [str(t.get("title") or "") for m in voll.get("media") or [] for t in m.get("tracks") or []][:60]
        kuenstler_ = ", ".join(str(x.get("name") or "") for x in rel.get("artist-credit") or [] if isinstance(x, dict))
        e = {"titel": str(rel.get("title") or a)[:120], "kuenstler": kuenstler_[:120] or k, "jahr": str(rel.get("date") or "")[:4],
             "titelliste": titel, "quelle": "musicbrainz", "mbid": rel["id"]}
        cover = self._bild("%s/release/%s/front-250" % (CAA, rel["id"]), "m", pfad)
        if cover:
            e["cover"] = cover
        self.daten["musik"][pfad] = e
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

    def film_holen(self, pfad, name, schluessel):
        """8.0.45: mehrere Versuche - mit Jahr, ohne Jahr, nur der Teil vor „ - “, zuletzt englisch."""
        self._pruefe_schluessel(schluessel)
        suche, jahr = sauberer_name(name), jahr_aus(name)
        if not suche:
            return None
        versuche = [(suche, jahr, "de-DE")] if jahr else []
        versuche.append((suche, "", "de-DE"))
        kurz = re.split(r"\s+[-–:]\s+", suche)[0].strip()
        if kurz and kurz != suche:
            versuche.append((kurz, "", "de-DE"))
        versuche.append((suche, "", "en-US"))
        treffer = []
        for text, j, sprache in versuche:
            treffer = self._tmdb_suche(text, schluessel, j, sprache)
            if treffer:
                break
        if not treffer:
            return None
        return self._film_speichern(pfad, treffer[0], suche)

    def film_suchen(self, text, schluessel):
        """8.0.45: Suche von Hand (Elternbereich) - bis zu 8 Treffer mit kleinem Poster zum Auswählen."""
        self._pruefe_schluessel(schluessel)
        text = " ".join(str(text or "").split())[:100]
        if not text:
            raise MetadatenFehler("Bitte einen Titel eingeben.")
        return [{"id": int(t["id"]), "art": t["media_type"], "titel": str(t.get("title") or t.get("name") or "")[:120],
                 "jahr": str(t.get("release_date") or t.get("first_air_date") or "")[:4],
                 "poster": (TMDB_KLEIN + str(t["poster_path"])) if t.get("poster_path") else None}
                for t in self._tmdb_suche(text, schluessel)[:8] if isinstance(t.get("id"), int)]

    def film_waehlen(self, pfad, tmdb_id, art, schluessel):
        """8.0.45: Treffer aus der Suche von Hand übernehmen (Titel, Jahr, Beschreibung, Poster)."""
        self._pruefe_schluessel(schluessel)
        if art not in ("movie", "tv") or not isinstance(tmdb_id, int) or isinstance(tmdb_id, bool) or tmdb_id <= 0:
            raise MetadatenFehler("Ungültiger Treffer.")
        t = self._json("%s/%s/%d?%s" % (TMDB, art, tmdb_id, urllib.parse.urlencode({"api_key": schluessel, "language": "de-DE"})))
        t["media_type"] = art
        e = self._film_speichern(pfad, t, "")
        e["von_hand"] = True                                  # „Alles neu holen“ lässt die Wahl der Eltern stehen
        self.speichern()
        return e

    def _film_speichern(self, pfad, t, suche):
        e = {"titel": str(t.get("title") or t.get("name") or suche)[:120],
             "jahr": str(t.get("release_date") or t.get("first_air_date") or "")[:4],
             "beschreibung": str(t.get("overview") or "")[:900], "quelle": "tmdb", "art": t.get("media_type")}
        if t.get("poster_path"):
            cover = self._bild(TMDB_BILD + str(t["poster_path"]), "f", pfad)
            if cover:
                e["cover"] = cover
        self.daten["filme"][pfad] = e
        self.speichern()
        return e

    def loeschen(self, art, pfad):
        e = self.daten.get(art, {}).pop(pfad, None)
        if e and e.get("cover") and self.bild_pfad(e["cover"]):
            os.remove(self.bild_pfad(e["cover"]))
        self.speichern()
