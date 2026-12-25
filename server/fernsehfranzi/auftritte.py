"""FernsehFranzi 8.0.295 - Meine Auftritte: Karaoke mit der Band aufnehmen, anhören, behalten.

Der Fernseher nimmt beim Karaoke Stimme und Musik zusammen auf (WebAudio-Mischung, MediaRecorder: WebM/Opus). Das Kind
entscheidet am Ende: anhören, behalten oder weg. Behaltene Auftritte liegen im Datenordner (auftritte/, als OGG, wenn
ffmpeg da ist - sonst WebM), in der Liste höchstens AUFTRITTE_MAX.
v9: Ist sie voll, geht der älteste nicht mehr verloren, er zieht nach ``alt/`` um (Liste ``alt.json``). auftritte.json bleibt bei
AUFTRITTE_MAX, damit auch 8.x nach einem Rückweg nichts löscht. Die Aufnahmen gehören der Familie:
sie bleiben auf dem Gerät (Eltern bekommen sie auf Wunsch per Telegram) und sind nicht in der Sicherung.
Liste: <daten>/auftritte/auftritte.json [{"id", "titel", "zeit", "sekunden", "datei"}]
"""
import os
import re
import secrets
from datetime import datetime

from . import daten as daten_mod

ORDNER = "auftritte"
AUFTRITTE_MAX = 12
GROESSE_MAX = 12 * 1024 * 1024
SEKUNDEN_MAX = 8 * 60
TITEL_MAX = 60
KENNUNG = re.compile(r"t[0-9a-f]{10}")
MIME = {"ogg": "audio/ogg", "webm": "audio/webm"}


def _ordner(wurzel):
    return os.path.join(wurzel, ORDNER)


def liste(wurzel):
    roh = daten_mod.lies_json(os.path.join(_ordner(wurzel), "auftritte.json"), None)
    return [x for x in roh if isinstance(x, dict) and KENNUNG.fullmatch(str(x.get("id", "")))] if isinstance(roh, list) else []


def aeltere(wurzel):
    roh = daten_mod.lies_json(os.path.join(_ordner(wurzel), "alt.json"), None)
    da = {x["id"] for x in liste(wurzel)}
    return [x for x in roh if isinstance(x, dict) and KENNUNG.fullmatch(str(x.get("id", ""))) and x["id"] not in da] if isinstance(roh, list) else []


def alle_auftritte(wurzel):
    return liste(wurzel) + aeltere(wurzel)


def _schreibe(wurzel, eintraege, name="auftritte.json"):
    os.makedirs(_ordner(wurzel), exist_ok=True)
    daten_mod.schreibe_json(os.path.join(_ordner(wurzel), name), eintraege)


def art(roh):
    if roh[:4] == b"OggS":
        return "ogg"
    if roh[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    raise ValueError("Die Aufnahme hat ein unbekanntes Format.")


def speichern(wurzel, roh, titel, sekunden, jetzt):
    if not roh or len(roh) > GROESSE_MAX:
        raise ValueError("Die Aufnahme ist leer oder zu groß.")
    endung = art(roh)
    try:
        sekunden = max(0, min(SEKUNDEN_MAX, int(float(sekunden or 0))))
    except (TypeError, ValueError):
        sekunden = 0
    kennung = "t" + secrets.token_hex(5)
    datei = "%s.%s" % (kennung, endung)
    os.makedirs(_ordner(wurzel), exist_ok=True)
    with open(os.path.join(_ordner(wurzel), datei + ".neu"), "wb") as f:
        f.write(roh)
        f.flush()
        os.fsync(f.fileno())
    os.replace(os.path.join(_ordner(wurzel), datei + ".neu"), os.path.join(_ordner(wurzel), datei))
    eintrag = {"id": kennung, "titel": " ".join(str(titel or "").split())[:TITEL_MAX] or "Mein Auftritt",
               "zeit": jetzt.isoformat(timespec="seconds"), "sekunden": sekunden, "datei": datei}
    alle = liste(wurzel) + [eintrag]
    _schreibe(wurzel, alle)                              # v9: erst ist der neue sicher, dann zieht der älteste um
    zuviel = sorted(alle[:-1], key=lambda x: x.get("zeit", ""))[:max(0, len(alle) - AUFTRITTE_MAX)]
    if zuviel:
        kennungen = {x["id"] for x in zuviel}
        _schreibe(wurzel, [x for x in aeltere(wurzel) if x["id"] not in kennungen] + zuviel, "alt.json")
        os.makedirs(os.path.join(_ordner(wurzel), "alt"), exist_ok=True)
        for x in zuviel:
            try:
                os.replace(_wo(wurzel, x), os.path.join(_ordner(wurzel), "alt", os.path.basename(x["datei"])))
            except OSError:
                pass                                     # bleibt liegen - _wo() findet ihn an beiden Orten
        _schreibe(wurzel, [x for x in alle if x["id"] not in kennungen])
    return eintrag


def waisen_aufnehmen(wurzel):
    """v9: Auftritte ohne Eintrag (Strom weg zwischen Tondatei und Liste) zu den älteren legen. Rückgabe: wie viele."""
    bekannt, neu = {x["id"] for x in alle_auftritte(wurzel)}, []
    try:
        namen = sorted(os.listdir(_ordner(wurzel)))
    except OSError:
        return 0
    for name in namen:
        kennung, _, endung = name.partition(".")
        pfad = os.path.join(_ordner(wurzel), name)
        if KENNUNG.fullmatch(kennung) and endung in MIME and kennung not in bekannt and os.path.getsize(pfad):
            zeit = datetime.fromtimestamp(os.path.getmtime(pfad)).isoformat(timespec="seconds")
            neu.append({"id": kennung, "titel": "Wiedergefunden", "zeit": zeit, "sekunden": 0, "datei": name})
    if neu:
        _schreibe(wurzel, aeltere(wurzel) + neu, "alt.json")
    return len(neu)


def _wo(wurzel, eintrag):
    name = os.path.basename(str(eintrag.get("datei") or ""))
    orte = [os.path.join(_ordner(wurzel), name), os.path.join(_ordner(wurzel), "alt", name)]
    return next((p for p in orte if os.path.isfile(p)), orte[0])


def _datei_weg(wurzel, eintrag):
    try:
        os.remove(_wo(wurzel, eintrag))
    except OSError:
        pass


def datei(wurzel, kennung):
    """(Pfad, MIME) oder None."""
    e = next((x for x in alle_auftritte(wurzel) if x["id"] == kennung), None)
    if not e:
        return None
    pfad = _wo(wurzel, e)
    return (pfad, MIME.get(pfad.rsplit(".", 1)[-1], "application/octet-stream")) if os.path.isfile(pfad) else None


def loeschen(wurzel, kennung):
    for name, alle in (("auftritte.json", liste(wurzel)), ("alt.json", aeltere(wurzel))):
        e = next((x for x in alle if x["id"] == kennung), None)
        if e:
            _datei_weg(wurzel, e)
            _schreibe(wurzel, [x for x in alle if x is not e], name)
            return True
    return False
