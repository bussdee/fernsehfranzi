"""FernsehFranzi 3.3 - Hörbücher aus einem Ordner im Netzwerk (FileBrowser-Freigabelink).

Die Eltern geben im FileBrowser einen Ordner frei ("Teilen", unbefristet, ohne Passwort) und tragen den
Link als Adresse der Hörbuch-App ein, z. B. ``http://server:8080/share/AbCdEf12``. Der Fernseher liest
darüber nur: Ordnerliste und MP3-Dateien. Der Server reicht beides durch (Chromium spricht nur mit
127.0.0.1, die Whitelist bleibt unberührt, Spulen geht über Range-Anfragen).

FileBrowser 2.x, öffentliche Schnittstelle:
    GET <basis>/api/public/share/<hash>/<pfad>   -> JSON {"isDir": true, "items": [...]}
    GET <basis>/api/public/dl/<hash>/<pfad>?inline=true   -> Datei (mit Range)
"""
import json
import re
import urllib.request
from urllib.parse import quote, urlsplit

AUDIO = (".mp3", ".m4a", ".m4b", ".ogg", ".opus", ".aac", ".wav", ".flac")
BILD = (".jpg", ".jpeg", ".png", ".webp")
VIDEO = (".mp4", ".m4v", ".webm", ".mkv", ".mov")          # 4.0: Video-Player (am Pi 3 am besten H.264 in .mp4)
COVER_NAMEN = ("cover", "folder", "front", "album", "albumart")       # bevorzugt (ohne Endung)
FREIGABE = re.compile(r"^(?P<basis>.*?)/share/(?P<hash>[A-Za-z0-9_-]{4,64})(?P<unter>/.*)?$")
ZEITLIMIT_S = 15


class HoerbuchFehler(ValueError):
    pass


QUELLEN_MAX = 8
QUELLE = re.compile(r"^@(\d|s\d{1,3})$")          # 8.0.13: "@2/…" = Pfad in der zweiten Quelle, 9.0.9: "@s1/…" = in einem Serien-Ordner
BENANNT = re.compile(r"^(@s\d{1,3})\s+(\S+)$")     # Zeile „@s1 http://…“: fester Name statt Platz in der Liste


def links(url):
    """8.0.13: Ein Ordner-Feld darf mehrere Freigabelinks enthalten (eine Zeile je Link)."""
    return [z.strip() for z in str(url or "").splitlines() if z.strip() and not BENANNT.match(z.strip())]


def benannte(url):
    """9.0.9: {"@s1": Freigabelink} - Quellen mit festem Namen (Serien-Ordner). Oben in der Liste erscheinen sie nicht."""
    return dict(t.groups() for t in (BENANNT.match(z.strip()) for z in str(url or "").splitlines()) if t)


def teile_pfad(url, pfad):
    """(einzelner Link, Pfad in dieser Quelle, Präfix) für einen Pfad wie "@2/Künstler/Album"."""
    alle = links(url) or [""]
    rel = sauberer_pfad(pfad)
    kopf, _, rest = rel.partition("/")
    fest = benannte(url)
    if kopf in fest:
        return fest[kopf], rest, kopf
    treffer = QUELLE.match(kopf)
    if treffer and kopf.startswith("@s"):
        raise HoerbuchFehler("Diesen Serien-Ordner gibt es nicht (mehr).")
    if treffer and len(alle) > 1:
        nr = int(treffer.group(1))
        if not 2 <= nr <= len(alle):
            raise HoerbuchFehler("Diese Quelle gibt es nicht (mehr).")
        return alle[nr - 1], rest, kopf
    return alle[0], rel, ""


def _mit(praefix, pfad):
    return "/".join(t for t in (praefix, pfad) if t)


def pruefe_freigabe(url):
    """Fehlertext oder None - für die Katalogprüfung (8.0.13: jede Zeile ein Link)."""
    alle = links(url)
    if len(alle) > QUELLEN_MAX:
        return "hat zu viele Quellen (höchstens %d)" % QUELLEN_MAX
    for link in alle or [url]:
        fehler = _pruefe_ein(link)
        if fehler:
            return fehler + (" (Zeile „%s“)" % link[:60] if len(alle) > 1 else "")
    return None


def _pruefe_ein(url):
    teile = urlsplit(url)
    if teile.scheme not in ("http", "https") or not teile.netloc:
        return "muss eine http(s)-Adresse sein (FileBrowser-Freigabelink)"
    if not FREIGABE.match(teile.path):
        return "muss ein FileBrowser-Freigabelink sein (…/share/…)"
    return None


def _zerlege(url):
    teile = urlsplit(url)
    treffer = FREIGABE.match(teile.path)
    if teile.scheme not in ("http", "https") or not teile.netloc or not treffer:
        raise HoerbuchFehler("Die Hörbuch-Adresse ist kein FileBrowser-Freigabelink.")
    wurzel = "%s://%s%s" % (teile.scheme, teile.netloc, treffer.group("basis"))
    unter = (treffer.group("unter") or "").strip("/")
    return wurzel, treffer.group("hash"), unter


def sauberer_pfad(pfad):
    """Relativer Pfad innerhalb der Freigabe: kein "..", keine führenden Schrägstriche."""
    teile = [t for t in str(pfad or "").replace("\\", "/").split("/") if t not in ("", ".")]
    if any(t == ".." for t in teile):
        raise HoerbuchFehler("Ungültiger Pfad.")
    return "/".join(teile)


def _voll(url, pfad):
    url, pfad, _ = teile_pfad(url, pfad)
    wurzel, kennung, unter = _zerlege(url)
    rel = "/".join(t for t in (unter, sauberer_pfad(pfad)) if t)
    return wurzel, kennung, quote(rel, safe="/")


def _natuerlich(name):
    """'Folge 2' vor 'Folge 10'."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _eintraege(url, pfad, oeffne):
    wurzel, kennung, rel = _voll(url, pfad)
    adresse = "%s/api/public/share/%s/%s" % (wurzel, kennung, rel)
    try:
        with oeffne(urllib.request.Request(adresse, headers={"Accept": "application/json"}),
                    timeout=ZEITLIMIT_S) as antwort:
            return json.loads(antwort.read().decode("utf-8")).get("items") or []
    except (OSError, ValueError) as fehler:
        raise HoerbuchFehler("Der Hörbuch-Ordner ist gerade nicht erreichbar (%s)." % fehler) from None


def ordner_name(link, oeffne=urllib.request.urlopen):
    """Name des freigegebenen Ordners, wie er auf dem Server heißt, oder ""."""
    try:
        wurzel, kennung, rel = _voll(link, "")
        with oeffne(urllib.request.Request("%s/api/public/share/%s/%s" % (wurzel, kennung, rel), headers={"Accept": "application/json"}), timeout=ZEITLIMIT_S) as a:
            return str(json.loads(a.read().decode("utf-8")).get("name") or "").strip("/ ")[:60]
    except (OSError, ValueError, AttributeError):
        return ""


def cover_in(url, pfad="", oeffne=urllib.request.urlopen):
    """4.0: Cover-Bild eines Ordners (cover.jpg, folder.jpg … oder das erste Bild) - Pfad oder None."""
    url, pfad, praefix = teile_pfad(url, pfad)
    bilder = sorted((str(e.get("name", "")) for e in _eintraege(url, pfad, oeffne)
                     if not e.get("isDir") and str(e.get("name", "")).lower().endswith(BILD)), key=_natuerlich)
    if not bilder:
        return None
    bevorzugt = [b for b in bilder if b.rsplit(".", 1)[0].lower() in COVER_NAMEN]
    return _mit(praefix, "/".join(t for t in (pfad, (bevorzugt or bilder)[0]) if t))


def bild_adresse(url, pfad):
    pfad = sauberer_pfad(pfad)
    if not pfad.lower().endswith(BILD):
        raise HoerbuchFehler("Nur Bilder.")
    wurzel, kennung, rel = _voll(url, pfad)
    return "%s/api/public/dl/%s/%s?inline=true" % (wurzel, kennung, rel)


def liste(url, pfad="", oeffne=urllib.request.urlopen, endungen=AUDIO):
    """Ordner und Audiodateien unter ``pfad`` (relativ zur Freigabe).

    8.0.13: Mehrere Links - auf oberster Ebene erscheinen die Inhalte aller Quellen zusammen
    (Pfade der 2., 3. … Quelle beginnen mit "@2/", "@3/" …); nicht erreichbare Quellen fehlen dann nur."""
    alle = links(url)
    if not alle and benannte(url) and not sauberer_pfad(pfad):            # nur Serien-Ordner eingetragen
        return {"pfad": "", "eltern": None, "ordner": [], "titel": [], "cover": None}
    if len(alle) > 1 and not sauberer_pfad(pfad):
        erg, fehler = None, None
        for nr, link in enumerate(alle, 1):
            try:
                teil = _liste_ein(link, "", oeffne, endungen, "@%d" % nr if nr > 1 else "")
            except HoerbuchFehler as f:
                fehler = f
                continue
            if erg is None:
                erg = teil
            else:
                erg["ordner"] += teil["ordner"]
                erg["titel"] += teil["titel"]
                erg["cover"] = erg["cover"] or teil["cover"]
        if erg is None:
            raise fehler
        erg["ordner"].sort(key=lambda e: _natuerlich(e["name"]))
        erg["titel"].sort(key=lambda e: _natuerlich(e["name"]))
        return erg
    link, rel, praefix = teile_pfad(url, pfad)
    return _liste_ein(link, rel, oeffne, endungen, praefix)


def _liste_ein(url, pfad, oeffne, endungen, praefix):
    pfad = sauberer_pfad(pfad)
    daten = {"items": _eintraege(url, pfad, oeffne)}
    ordner, titel = [], []
    for eintrag in daten.get("items") or []:
        name = str(eintrag.get("name", ""))
        if not name or name.startswith("."):
            continue
        weg = "/".join(t for t in (pfad, name) if t)
        if eintrag.get("isDir"):
            ordner.append({"name": name, "pfad": weg})
        elif name.lower().endswith(endungen):
            titel.append({"name": name, "pfad": weg, "groesse": int(eintrag.get("size") or 0)})
    ordner.sort(key=lambda e: _natuerlich(e["name"]))
    titel.sort(key=lambda e: _natuerlich(e["name"]))
    eltern = pfad.rsplit("/", 1)[0] if "/" in pfad else ("" if pfad else None)
    bilder = [str(e.get("name", "")) for e in daten["items"] if not e.get("isDir") and str(e.get("name", "")).lower().endswith(BILD)]
    bevorzugt = [b for b in bilder if b.rsplit(".", 1)[0].lower() in COVER_NAMEN]
    cover = "/".join(t for t in (pfad, (bevorzugt or sorted(bilder, key=_natuerlich) or [""])[0]) if t) if bilder else None
    if praefix:
        for e in ordner + titel:
            e["pfad"] = _mit(praefix, e["pfad"])
        cover = _mit(praefix, cover) if cover else None
        eltern = _mit(praefix, eltern) if eltern else ""
        pfad = _mit(praefix, pfad)
    return {"pfad": pfad, "eltern": eltern, "ordner": ordner, "titel": titel, "cover": cover}


def datei_adresse(url, pfad, endungen=AUDIO):
    pfad = sauberer_pfad(pfad)
    if not pfad.lower().endswith(endungen):
        raise HoerbuchFehler("Nur Audio- bzw. Videodateien.")
    wurzel, kennung, rel = _voll(url, pfad)
    return "%s/api/public/dl/%s/%s?inline=true" % (wurzel, kennung, rel)
