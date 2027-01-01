"""FernsehFranzi 4.1 - Sicherung zum Herunterladen und Einspielen (Eltern-Seite).

Eine ZIP-Datei mit allem, was FernsehFranzi über das Kind und die Familie weiß: Einstellungen (Apps, Zeitregeln, Wecker,
YouTube …), Zeitkonto, Statistik, Gutscheine, Familie (Nachrichten, Sticker, Bass-Tagebuch), Hörbuch-Stände und die
gemalten Bilder.

8.0.295: dazu der Kalender und das Liederbuch (eigene Liedtexte). Nicht dabei: Band-Song- und Auftritts-Aufnahmen
(groß; sie gehören der Familie und bleiben auf dem Gerät).

Nicht in der Sicherung: der Telegram-Bot-Token, die Eltern-PIN (pin.json), der Kiosk-Schlüssel und Protokolle.
Beim Einspielen bleiben PIN und Token des Geräts erhalten. Vorher legt das Gerät selbst eine Sicherung des alten Stands an
(sicherungen/vor-einspielen-<zeit>.zip, die letzten drei bleiben).

9: Dazu je Person Diamanten-Konto, Nachrichten-Eingang, Mein Tag, Franzi, Lernstand und Tagesaufgaben. Sicherungen aus 8.x ohne
diese Dateien lassen sich weiter einspielen, dann bleibt davon der Stand des Geräts. 8.x selbst nimmt Sicherungen aus v9 nicht an.
Gibt es mehr als ein Profil, kommen profile.json und je weiterem Profil profile/<id>/… dazu.
Der Schalter „Kindergerät“ gehört dem Gerät und wird beim Einspielen nie übernommen.
Was hier entsteht, lässt sich auch einspielen: Beim Erstellen gelten dieselben Grenzen (der Pi 3 hat 1 GB Speicher, geprüft
wird im Speicher). Passt es nicht, sagt SicherungsFehler das sofort. Ohne Bilder (``bilder=False``) geht es dann immer noch.
"""
import io
import json
import logging
import os
import re
import zipfile
from datetime import datetime

from . import daten as daten_mod, profile as profile_mod

log = logging.getLogger("fernsehfranzi.sicherung")

DATEIEN = ("apps.json", "einstellungen.json", "familie.json", "gutscheine.json", "hoerbuch.json", "nutzung.json",
           "woche.json", "zeitkonto.json", "domains.json",
           "kalender.json", "liederbuch.json",                 # 8.0.295: Termine/Geburtstage und die eigenen Lieder des Kindes
           "post.json",                                        # 8.0.304: Mail-Kontakte und Mails (ohne post-konto.json = Passwort)
           "postfach.json",                                    # v9: Entwürfe und Antworten an die Eltern
           "mein-plan.json",                                   # v9: eigene Listen in Mein Tag (Jugend)
           "fabrikspiele-stand.json",                          # 9.0.2: Detektivfälle, Abenteuer, Quiz - Stand und Rekorde
           "retro.json",                                       # 8.1: Spielzeit je Retro-Spiel
           # 9: Diamanten-Konto mit Mein Tag (Spiegel für 8.x), Nachrichten-Eingang, Franzi, Lernstand, Tagesaufgaben - je Person
           "diamanten.json", "eingang.json", "meintag.json", "franzi.json", "abenteuer.json", "tournee.json", "schatzkiste.json", "jahrbuch.json", "fit.json",
           "lernstand.json", "motivation.json")
ZEICHNUNG = re.compile(r"zeichnungen/[A-Za-z0-9._-]+\.png\Z")
ATELIER = re.compile(r"atelier/w[1-9][0-9]{0,5}\.png\Z")                     # 9.2: Mode aus dem Modeatelier
KAPSEL = re.compile(r"zeitkapsel/k[1-9][0-9]{0,4}(-[123]\.(png|jpg)|\.wav)\Z")          # 9.3: Bilder und Ton der Zeitkapseln
ALBUM = re.compile(r"album/a[0-9]{10}-[a-z0-9]{6}\.(jpg|png)\Z")         # 4.4: Fotos, die das Kind von Telegram übernommen hat
PROFIL = re.compile(r"profile/(p[1-9][0-9]{0,2})/(.+)\Z", re.S)
PROFIL_DATEIEN = tuple(n for n in DATEIEN if n in profile_mod.PERSON_DATEIEN) + ("einstellungen.json",)
INFO = "fernsehfranzi-sicherung.json"
ZIP_MAX = 40 * 1024 * 1024
ENTPACKT_MAX = 80 * 1024 * 1024
RESERVE = 512 * 1024                         # für Verzeichnis der ZIP und profile.json, die erst beim Packen entstehen
EIGENE_BEHALTEN = 3


class SicherungsFehler(ValueError):
    pass


def _ohne_geheimes(einstellungen_roh):
    einst = json.loads(einstellungen_roh)
    if isinstance(einst.get("telegram"), dict):
        einst["telegram"] = dict(einst["telegram"], token="")
    return json.dumps(einst, ensure_ascii=False, indent=1).encode("utf-8")


def _dateien(ordner, bilder):
    """(Name in der ZIP, Pfad) aller Dateien der Sicherung."""
    def von(wo, namen, vorn=""):
        for name in namen:
            if os.path.isfile(os.path.join(wo, name)):
                yield vorn + name, os.path.join(wo, name)
        for unter, muster in (("zeichnungen", ZEICHNUNG), ("album", ALBUM), ("atelier", ATELIER), ("zeitkapsel", KAPSEL)) if bilder else ():
            if os.path.isdir(os.path.join(wo, unter)):
                for name in sorted(os.listdir(os.path.join(wo, unter))):
                    pfad = os.path.join(wo, unter, name)
                    if muster.match(unter + "/" + name) and os.path.isfile(pfad):
                        yield vorn + unter + "/" + name, pfad

    yield from von(ordner, DATEIEN)
    for pid in _weitere(ordner)[1]:
        yield from von(os.path.join(ordner, profile_mod.ORDNER, pid), PROFIL_DATEIEN, "profile/%s/" % pid)


def _weitere(ordner):
    v = daten_mod.lies_json(os.path.join(ordner, profile_mod.DATEI)) or {}
    return v, [p["id"] for p in v.get("profile") or [] if not p["stamm"]]


def _zu_gross(mb):
    return SicherungsFehler("Die Sicherung wäre mit %d MB zu groß, um sie wieder einzuspielen. Bitte ältere Bilder löschen "
                            "oder die Sicherung ohne Bilder herunterladen." % mb)


def _packen(ziel, ordner, version, zeit, bilder=True, begrenzt=True):
    dateien = list(_dateien(ordner, bilder))
    summe = sum(os.path.getsize(p) for _, p in dateien)
    if begrenzt and summe > ENTPACKT_MAX - RESERVE:                # vorher rechnen, statt den Speicher vollzupacken
        raise _zu_gross(summe // 2 ** 20)
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        info = {"version": version, "zeit": zeit, "hinweis": "Ohne PIN und ohne Telegram-Token."}
        if not bilder:
            info["ohne_bilder"] = True
        z.writestr(INFO, json.dumps(info, ensure_ascii=False))
        v, weitere = _weitere(ordner)
        if weitere:
            z.writestr(profile_mod.DATEI, json.dumps(v, ensure_ascii=False, indent=1))
        for name, pfad in dateien:
            with open(pfad, "rb") as f:
                roh = f.read()
            fehler = _inhalt_fehler(name, roh)
            if fehler and name == "einstellungen.json" and begrenzt:
                raise SicherungsFehler(fehler)
            if fehler:                                           # beim Einspielen würde sie die ganze Sicherung ungültig machen
                log.warning("Nicht in der Sicherung: %s", fehler)
                continue
            z.writestr(name, _ohne_geheimes(roh) if name == "einstellungen.json" else roh)
            if begrenzt and ziel.tell() > ZIP_MAX - RESERVE:
                raise _zu_gross(summe // 2 ** 20)


def erstellen(ordner, version, zeit, bilder=True):
    """ZIP als Bytes. SicherungsFehler, wenn sie zu groß zum Einspielen wäre."""
    puffer = io.BytesIO()
    _packen(puffer, ordner, version, zeit, bilder)
    return puffer.getvalue()


def _inhalt_fehler(name, roh):
    """Warum diese Datei nicht in eine Sicherung gehört - "" heißt: in Ordnung. Gilt beim Erstellen und beim Einspielen."""
    if name.endswith(".json"):
        try:
            json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return "%s in der Sicherung ist beschädigt." % name
    elif not (roh.startswith(b"\x89PNG") or (ALBUM.match(_erlaubt(name)[1]) and roh.startswith(b"\xff\xd8"))):
        return "%s ist kein Bild." % name[:60]
    return ""


def _erlaubt(name):
    """(bekannter Name?, Name ohne Profil-Ordner)"""
    m = PROFIL.match(name)
    kurz, namen = (m.group(2), PROFIL_DATEIEN) if m else (name, DATEIEN + (INFO, profile_mod.DATEI))
    return kurz in namen or bool(ZEICHNUNG.match(kurz) or ALBUM.match(kurz) or ATELIER.match(kurz) or KAPSEL.match(kurz)), kurz


def _profile_pruefen(inhalt):
    ordner = {m.group(1) for m in map(PROFIL.match, inhalt) if m}
    roh = inhalt.get(profile_mod.DATEI)
    try:
        v = profile_mod.pruefe_verzeichnis(json.loads(roh.decode("utf-8"))) if roh is not None else {"profile": []}
    except ValueError as fehler:
        raise SicherungsFehler("Die Profile in der Sicherung stimmen nicht: %s" % fehler) from None
    if ordner - {p["id"] for p in v["profile"]}:
        raise SicherungsFehler("In der Sicherung liegen Dateien eines unbekannten Profils.")


def pruefen(daten):
    """ZIP-Bytes prüfen -> {name: bytes}. Wirft SicherungsFehler mit verständlichem Text."""
    if not daten or len(daten) > ZIP_MAX:
        raise SicherungsFehler("Die Datei ist leer oder zu groß.")
    try:
        z = zipfile.ZipFile(io.BytesIO(daten))
        eintraege = z.infolist()
    except zipfile.BadZipFile:
        raise SicherungsFehler("Das ist keine Sicherung von FernsehFranzi (keine ZIP-Datei).") from None
    namen = {e.filename for e in eintraege}
    if INFO not in namen or "einstellungen.json" not in namen:
        raise SicherungsFehler("Das ist keine Sicherung von FernsehFranzi.")
    if sum(e.file_size for e in eintraege) > ENTPACKT_MAX:
        raise SicherungsFehler("Die Sicherung ist zu groß.")
    inhalt = {}
    for e in eintraege:
        if e.is_dir():
            continue
        if not _erlaubt(e.filename)[0]:
            raise SicherungsFehler("Unbekannte Datei in der Sicherung: %s" % e.filename[:60])
        roh = z.read(e)
        fehler = _inhalt_fehler(e.filename, roh)
        if fehler:
            raise SicherungsFehler(fehler)
        inhalt[e.filename] = roh
    _profile_pruefen(inhalt)
    return inhalt


def _schreibe(pfad, roh):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    neu = pfad + ".ff-neu"
    with open(neu, "wb") as f:
        f.write(roh)
        f.flush()
        os.fsync(f.fileno())
    os.replace(neu, pfad)


def eigene_sicherung(ordner, version, zeit):
    """Vor dem Einspielen: alter Stand nach sicherungen/ (die letzten EIGENE_BEHALTEN bleiben)."""
    ziel = os.path.join(ordner, "sicherungen")
    os.makedirs(ziel, exist_ok=True)
    name = "vor-einspielen-%s.zip" % re.sub(r"[^0-9]", "", zeit)[:14]
    halb = os.path.join(ziel, name + ".ff-neu")
    try:
        with open(halb, "wb") as f:                              # direkt auf die Platte und ohne Grenze: Es ist die eigene Kopie
            _packen(f, ordner, version, zeit, begrenzt=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(halb, os.path.join(ziel, name))
    finally:
        if os.path.exists(halb):
            os.remove(halb)
    alte = sorted(n for n in os.listdir(ziel) if n.startswith("vor-einspielen-") and n.endswith(".zip"))
    for n in alte[:-EIGENE_BEHALTEN]:
        os.remove(os.path.join(ziel, n))
    return name


def einspielen(ordner, inhalt, telegram_token):
    """Geprüften Inhalt schreiben. PIN, Kiosk-Schlüssel und der Telegram-Token des Geräts bleiben."""
    einst = json.loads(inhalt["einstellungen.json"].decode("utf-8"))
    if isinstance(einst.get("telegram"), dict):
        einst["telegram"]["token"] = telegram_token or ""
        if not einst["telegram"]["token"]:
            einst["telegram"]["aktiv"] = False
    inhalt = dict(inhalt, **{"einstellungen.json": json.dumps(einst, ensure_ascii=False, indent=1).encode("utf-8")})
    v, hier = _profile_fuer(ordner, inhalt)
    if v:
        _profile_einspielen(ordner, v, hier)
    for name, roh in inhalt.items():
        if name not in (INFO, profile_mod.DATEI):
            _schreibe(os.path.join(ordner, name), roh)


def _profile_fuer(ordner, inhalt):
    """Verzeichnis aus der Sicherung, passend zu diesem Gerät - None, wenn die Sicherung nur das erste Profil enthält."""
    if profile_mod.DATEI not in inhalt:
        return None, {}
    v = json.loads(inhalt[profile_mod.DATEI].decode("utf-8"))
    hier = daten_mod.lies_json(os.path.join(ordner, profile_mod.DATEI)) or {}
    v["kindergeraet"] = hier.get("kindergeraet") is not False
    v["naechste"] = max(v["naechste"], hier.get("naechste") or 0)
    v["profile"] += _bleiben(v, hier)
    try:
        return profile_mod.pruefe_verzeichnis(v), hier
    except ValueError as fehler:
        raise SicherungsFehler("Diese Sicherung passt nicht zu diesem Gerät: %s" % fehler) from None


def _bleiben(v, hier):
    """Profile dieses Geräts, die es in der Sicherung noch nicht gab: Sie bleiben, wie sie sind."""
    da = {p["id"] for p in v["profile"]}
    return [p for p in hier.get("profile") or [] if p["id"] not in da]


def passt(ordner, inhalt):
    """Vor dem Einspielen, solange noch nichts geschrieben ist. Wirft SicherungsFehler. Rückgabe: Kennungen der Profile,
    die nicht in der Sicherung stehen und unverändert bleiben."""
    hier = daten_mod.lies_json(os.path.join(ordner, profile_mod.DATEI)) or {}
    v = json.loads(inhalt[profile_mod.DATEI].decode("utf-8")) if profile_mod.DATEI in inhalt else {"profile": [{"id": profile_mod.STAMM_ID}]}
    _profile_fuer(ordner, inhalt)
    return [p["id"] for p in _bleiben(v, hier)]


def _profile_einspielen(ordner, v, hier):
    """Verzeichnis der Profile übernehmen. Gleiche Kennung, aber andere Person: deren Ordner wandert nach sicherungen/,
    damit sich nichts mischt. „Kindergerät“ bleibt, wie es am Gerät steht."""
    seit = {p["id"]: p.get("angelegt") for p in hier.get("profile") or []}
    for p in v["profile"]:
        wo = os.path.join(ordner, profile_mod.ORDNER, p["id"])
        if not p["stamm"] and os.path.isdir(wo) and seit.get(p["id"]) != p.get("angelegt"):
            ziel = os.path.join(ordner, "sicherungen", "profil-%s-%s" % (p["id"], datetime.now().strftime("%Y%m%d%H%M%S")))
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            os.replace(wo, ziel)
    profile_mod._speichern(ordner, v)
