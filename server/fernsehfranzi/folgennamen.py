"""Lesbare Namen für Folgen: aus „Alfred.J.Kwak.S01E03.Hinter.Gittern.mp4“ wird Staffel 1, Folge 3, „Hinter Gittern“ (9.0.11).

Erkannt werden S01E03, S1.e3, 1x03, „Staffel 1 Folge 3“, „Folge 3“, „Episode 3“ und eine Nummer vorn („003 - Titel“). Ist nichts davon
da, bleibt der Dateiname, nur ohne Endung, Unterstriche und YouTube-Kennung. Die Dateien selbst werden nie umbenannt.
"""
import functools
import re

from .metadaten import VIDEO_ENDUNG

YT = re.compile(r"(?<=\S)\s*\[[\w-]{11}\]\Z")
STAFFEL_FOLGE = (re.compile(r"S(\d{1,2})[ ._-]*E[ ._]?(\d{1,3})(?:[ ._-]*E\d{1,3})?(?!\d)", re.I),
                 re.compile(r"(?<![\w])(\d{1,2})x(\d{2,3})(?!\w)", re.I),
                 re.compile(r"\b(?:Staffel|Season)\s*(\d{1,2})\W{0,4}(?:Folge|Episode|Teil|Ep)\W{0,2}(\d{1,3})(?!\d)", re.I))
FOLGE = re.compile(r"\b(?:Folge|Episode|Ep\.?)\s*(\d{1,3})(?!\d)", re.I)
VORN = re.compile(r"\A\s*(\d{1,3})\s*(?:[-–:)]|\.(?=\s))\s*(?=\S)")
# Technik im Dateinamen: ab hier kommt nichts mehr, was ein Kind lesen will. SCHWACH nur hinter S01E03, sonst könnte es zum Titel gehören.
STARK = r"DVD-?Rip|WEB-?Rip|WEB-DL|HDTV\w*|HD-?Rip|BD-?Rip|Blu-?Ray|XviD\w*|DivX\w*|[xh]\.?26[45]|HEVC|\d{3,4}p|AC3D?|AAC|GerDub\w*|SerienStream"
SCHWACH = r"German|Deutsch|DE|DL|FS|WS|SD|sd|HD|WEB|dTV|TVRip|mkv|avi|mp4|INTERNAL|REPACK|UNCUT|Dubbed"
TECHNIK = re.compile(r"(?<![^\W_])(?:%s)(?![^\W_]).*\Z" % STARK, re.I | re.S)
TECHNIK_ALLES = re.compile(r"(?<![^\W_])(?:(?i:%s)|%s)(?![^\W_]).*\Z" % (STARK, SCHWACH), re.S)
STAFFEL_ORDNER = re.compile(r"\A(?:Staffel|Season)[ ._-]*(\d{1,2})\Z", re.I)
RAND = " -–:._,([{"


def _worte(text):
    """Punkte und Unterstriche als Trenner werden Leerzeichen; „Dr. Franz“ und „3.5“ bleiben."""
    text = re.sub(r"(?<!\d)\.(?=\S)|(?<=\d)\.(?=[^\W\d])", " ", re.sub(r"[._]{2,}", " ", text).replace("_", " "))
    return " ".join(text.split())


def _sauber(text, technik):
    text = technik.sub("", text)
    return re.sub(r"\(\s*\)|\[\s*\]", "", _worte(text)).strip(RAND).strip()


def _ohne_serie(titel, serie):
    """„Meine Freundin Conni - Conni zieht um“ -> „Conni zieht um“"""
    s = re.sub(r"\s*\(\d{4}\)\s*\Z", "", _worte(serie or ""))
    if s and titel.lower().startswith(s.lower()):
        rest = titel[len(s):]
        if re.match(r"\s*[-–:]", rest) and rest.strip(RAND):
            return rest.strip(RAND)
    return titel


@functools.lru_cache(maxsize=4000)
def lesen(datei, serie=""):
    """(Staffel oder None, Folge oder None, Titel oder "") für einen Pfad oder Dateinamen."""
    roh = YT.sub("", VIDEO_ENDUNG.sub("", str(datei).split("/")[-1]))
    for muster in STAFFEL_FOLGE:
        m = muster.search(roh)
        if m:
            return int(m.group(1)), int(m.group(2)), _ohne_serie(_sauber(roh[m.end():], TECHNIK_ALLES), serie)
    m = FOLGE.search(roh)
    if m:
        titel = _sauber(roh[m.end():], TECHNIK) or _ohne_serie(_sauber(roh[:m.start()], TECHNIK), serie)
        return None, int(m.group(1)), "" if titel.lower() == _worte(serie or "").lower() else titel
    m = VORN.match(roh)
    if m:
        return None, int(m.group(1)), _ohne_serie(_sauber(roh[m.end():], TECHNIK), serie)
    return None, None, _worte(roh).strip() if " " not in roh else " ".join(roh.replace("_", " ").split())


def name(datei, serie="", titel=""):
    """„Folge 3 – Hinter Gittern“, „Folge 3“ oder der Titel. ``titel``: Name der Folge von TMDB, wenn die Datei keinen hat."""
    _, folge, eigen = lesen(datei, serie)
    t = eigen or titel
    return t if folge is None else "Folge %d%s" % (folge, " – " + t if t else "")


def sortiert(dateien):
    """Nach Staffel und Folge, wenn die meisten Dateien eine Nummer haben; was keine hat, kommt danach. Sonst bleibt die Reihenfolge."""
    werte = {d: lesen(d) for d in dateien}
    if sum(w[1] is not None for w in werte.values()) * 2 <= len(dateien):
        return list(dateien)
    return sorted(dateien, key=lambda d: (werte[d][1] is None, 1 if werte[d][0] is None else werte[d][0] or 99, werte[d][1] or 0))


def staffeln(dateien):
    """Liegen mehrere Staffeln in einem Ordner? [Nummern in Reihenfolge] oder []. Staffel 0 sind Sonderfolgen und kommen zuletzt."""
    da = {lesen(d)[0] if lesen(d)[0] is not None else 1 for d in dateien if lesen(d)[1] is not None}
    return sorted(da, key=lambda n: n or 99) if len(da) > 1 else []


def staffel_name(ordner):
    """„Staffel 01“ -> „Staffel 1“"""
    m = STAFFEL_ORDNER.match(ordner)
    return ("Staffel %d" % int(m.group(1)) if int(m.group(1)) else "Sonderfolgen") if m else ordner
