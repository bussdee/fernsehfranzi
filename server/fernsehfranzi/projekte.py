"""FernsehFranzi 9 - Meine Musik als Bibliothek aus Projekten.

Ein Projekt ist ein Lied mit allem, was dazugehört: Text, Takte, Spuren, Mischungen, Auftritte. Die Bibliothek legt sich über
die alten Ablagen (``lieder/``, ``auftritte/``, ``liederbuch.json``) und verweist nur auf sie. Dort bleibt jede Datei, wo sie ist:
Der Umzug kann deshalb nichts verlieren, darf jederzeit abbrechen, und 8.x findet nach einem Rückweg alles wie vorher.

Ablage im Ordner der Person:

    projekte/projekte.json          {"schema": 1, "naechste": 4, "projekte": [Projekt …], "papierkorb": [Spur …]}
    projekte/projekte.json.sicher   der vorige Stand
    projekte/p3/w0123456789.wav     Spuren (w…) und Mischungen (m…), 16 Bit mono
    projekte/papierkorb/…           gelöschte Spuren und Mischungen, PAPIERKORB_TAGE lang

Projekt: {"id", "titel", "bild", "angelegt", "zeit", "text", "tempo", "teile": [{"art", "id"}], "spuren": [Spur], "mischungen": [Mischung]}
Spur:    {"id", "name", "art": "begleitung"|"mikro", "zeit", "sekunden", "laut", "stumm", "versatz_ms", "von", "bis", "effekt"}

Reihenfolge beim Schreiben: erst die Tondatei (fsync, umbenennen), dann das Verzeichnis. Bricht der Strom dazwischen ab, liegt eine
Datei ohne Eintrag da - ``abgleichen`` nimmt sie beim nächsten Öffnen als „Wiedergefunden“ auf. Die Kennung einer Spur vergibt der
Fernseher; „Noch mal speichern“ legt dieselbe Spur deshalb nie doppelt an.
"""
import copy
import logging
import os
import re
import shutil
import struct
from datetime import datetime, timedelta

from . import daten as daten_mod

log = logging.getLogger("fernsehfranzi.projekte")

ORDNER = "projekte"
SCHEMA = 1
PROJEKTE_MAX = 200
TEXT_MAX = 4000
TITEL_MAX = 40
EIGENE_SPUREN_MAX = 4                       # dazu eine Begleitung; für den Pi 3 geschätzt, das Gerät misst selbst nach (ton-mischer.js: schafft)
SEKUNDEN_MAX = 180
RATE = 32000
SPUR_MAX_BYTES = 44 + (SEKUNDEN_MAX + 2) * RATE * 2
MISCHUNGEN_MAX = 6
RESERVE_BYTES = 200 * 1024 * 1024            # so viel bleibt auf der Karte immer frei
PAPIERKORB_TAGE = 30
VERSATZ_MS = 1000
EFFEKTE = ("ohne", "warm", "hall", "echo", "radio")
BILDER = ("musik", "gitarre", "mikro", "trommel", "stern", "herz", "blitz", "mond")
ARTEN = ("auftritt", "lied", "takt", "song", "aufnahme")
SAMMEL = "Meine Klänge"
GEFUNDEN = "Wiedergefunden"
ID_PROJEKT = re.compile(r"p[0-9]{1,6}")
ID_SPUR = re.compile(r"w[0-9a-f]{10}")
ID_MISCHUNG = re.compile(r"m[0-9a-f]{10}")
_DATEI = re.compile(r"([wm][0-9a-f]{10})\.wav")
_VORSATZ = re.compile(r"^\W+", re.U)


class VollFehler(ValueError):
    """Zu wenig Platz auf der Karte. Der Fernseher behält die Aufnahme und bietet „Noch mal speichern“ an."""


def ordner(wurzel):
    return os.path.join(wurzel, ORDNER)


def _pfad(wurzel):
    return os.path.join(ordner(wurzel), "projekte.json")


def _leer():
    return {"schema": SCHEMA, "naechste": 1, "projekte": [], "papierkorb": []}


def _gueltig(d):
    return isinstance(d, dict) and d.get("schema") == SCHEMA and isinstance(d.get("projekte"), list) and isinstance(d.get("papierkorb"), list) \
        and all(isinstance(p, dict) and ID_PROJEKT.fullmatch(str(p.get("id", ""))) and all(isinstance(p.get(k), list) for k in ("teile", "spuren", "mischungen"))
                for p in d["projekte"])


def _lies(wurzel):
    """(Stand, war etwas zu retten?) - erst das Verzeichnis, dann der vorige Stand. Beides kaputt: leer, der Abgleich baut neu auf."""
    pfad = _pfad(wurzel)
    da = os.path.exists(pfad) or os.path.exists(pfad + ".sicher")
    for versuch in (pfad, pfad + ".sicher"):
        d = daten_mod.lies_json(versuch)
        if _gueltig(d):
            return d, versuch != pfad
        if isinstance(d, dict) and isinstance(d.get("schema"), int) and d["schema"] > SCHEMA:
            raise ValueError("Deine Musik wurde mit einer neueren Version gespeichert.")
        if d is not None:
            log.error("%s ist beschädigt und wird zur Seite gelegt.", versuch)
            os.replace(versuch, versuch + ".kaputt")
    return _leer(), da


def _schreibe(wurzel, d):
    pfad = _pfad(wurzel)
    os.makedirs(ordner(wurzel), exist_ok=True)
    if os.path.exists(pfad):                       # den vorigen Stand als harten Verweis behalten: kostet weder Platz noch Schreibzeit
        try:
            if os.path.exists(pfad + ".sicher"):
                os.remove(pfad + ".sicher")
            os.link(pfad, pfad + ".sicher")
        except OSError:
            try:
                shutil.copyfile(pfad, pfad + ".sicher")
            except OSError:
                pass
    daten_mod.schreibe_json(pfad, d)


def _zeit(jetzt):
    return jetzt.isoformat(timespec="seconds")


def _schluessel(titel):
    return " ".join(_VORSATZ.sub("", str(titel or "")).casefold().split())


def _projekt(d, titel, zeit, **mehr):
    p = {"id": "p%d" % d["naechste"], "titel": " ".join(str(titel or "").split())[:TITEL_MAX] or "Mein Lied", "bild": BILDER[(d["naechste"] - 1) % len(BILDER)],
         "angelegt": zeit, "zeit": zeit, "text": "", "tempo": 90, "teile": [], "spuren": [], "mischungen": []}
    p.update(mehr)
    d["naechste"] += 1
    d["projekte"].append(p)
    return p


# ------------------------------------------------------------ Umzug und Abgleich
def _einordnen(d, stuecke):
    """Jedes alte Stück gehört zu mindestens einem Projekt. Schon Eingeordnetes bleibt, wo es ist."""
    nach = {(s["art"], s["id"]): s for s in stuecke}
    drin = {(t["art"], t["id"]) for p in d["projekte"] for t in p["teile"]}

    def dazu(p, s):
        ref = {"art": s["art"], "id": s["id"]}
        if ref not in p["teile"]:
            p["teile"].append(ref)
            p["zeit"] = max(p["zeit"], s.get("zeit") or "")
        drin.add((s["art"], s["id"]))

    for s in stuecke:                                              # große Lieder bringen ihre Takte mit
        if s["art"] != "song":
            continue
        ziele = [p for p in d["projekte"] if {"art": "song", "id": s["id"]} in p["teile"]] or [_projekt(d, s["titel"], s.get("zeit") or "")]
        for p in ziele:
            dazu(p, s)
            for t in s.get("folge") or []:
                if ("takt", t) in nach:
                    dazu(p, nach["takt", t])
    for art in ("lied", "auftritt"):                               # eigener Text und Auftritte mit demselben Titel gehören zusammen
        for s in stuecke:
            if s["art"] != art or (art, s["id"]) in drin:
                continue
            k = _schluessel(s["titel"])
            p = next((p for p in d["projekte"] if _schluessel(p["titel"]) == k and not p.get("sammel")
                      and any(t["art"] in ("lied", "auftritt") for t in p["teile"])), None)
            dazu(p or _projekt(d, _VORSATZ.sub("", s["titel"]) or s["titel"], s.get("zeit") or ""), s)
    for s in stuecke:
        if (s["art"], s["id"]) in drin:
            continue
        if s["art"] == "aufnahme":
            dazu(next((p for p in d["projekte"] if p.get("sammel")), None) or _projekt(d, SAMMEL, s.get("zeit") or "", sammel=True, bild="mikro"), s)
        else:
            dazu(_projekt(d, s["titel"], s.get("zeit") or ""), s)


def wav_info(kopf, groesse):
    """(Rate, Sekunden) einer PCM-WAV (mono, 16 Bit). ``kopf``: die ersten Bytes, ``groesse``: Länge der Datei."""
    if len(kopf) < 44 or kopf[:4] != b"RIFF" or kopf[8:12] != b"WAVE" or kopf[12:16] != b"fmt " or kopf[36:40] != b"data":
        raise ValueError("Die Aufnahme ist keine WAV-Datei.")
    fmt, kanaele, rate, _, _, bits = struct.unpack("<HHIIHH", kopf[20:36])
    if (fmt, kanaele, bits) != (1, 1, 16) or not 8000 <= rate <= 48000:
        raise ValueError("Die Aufnahme muss eine Mono-WAV mit 16 Bit sein.")
    laenge = struct.unpack("<I", kopf[40:44])[0]
    if laenge != groesse - 44 or laenge % 2:
        raise ValueError("Die Aufnahme ist unvollständig angekommen.")
    if not laenge:
        raise ValueError("Die Aufnahme ist leer.")
    return rate, laenge / 2 / rate


def _waisen(wurzel, d, jetzt):
    """Tondateien ohne Eintrag (Strom weg zwischen Datei und Verzeichnis, Verzeichnis verloren) wieder aufnehmen."""
    bekannt = {s["id"] for p in d["projekte"] for s in p["spuren"] + p["mischungen"]} | {s.get("id") for s in d["papierkorb"]}
    try:
        namen = sorted(n for n in os.listdir(ordner(wurzel)) if ID_PROJEKT.fullmatch(n))
    except OSError:
        return
    for pid in namen:
        d["naechste"] = max(d["naechste"], int(pid[1:]) + 1)
        for datei in sorted(os.listdir(os.path.join(ordner(wurzel), pid))):
            m = _DATEI.fullmatch(datei)
            if not m or m.group(1) in bekannt:
                continue
            pfad = os.path.join(ordner(wurzel), pid, datei)
            try:
                with open(pfad, "rb") as f:
                    _, sekunden = wav_info(f.read(44), os.path.getsize(pfad))
            except (OSError, ValueError):
                continue
            p = next((p for p in d["projekte"] if p["id"] == pid), None)
            if not p:
                p = _projekt(d, GEFUNDEN, _zeit(jetzt))
                p["id"] = pid
            zeit = _zeit(datetime.fromtimestamp(os.path.getmtime(pfad)))
            if m.group(1)[0] == "w":
                p["spuren"].append(_spur(m.group(1), GEFUNDEN, "mikro", zeit, sekunden))
            else:
                p["mischungen"].append({"id": m.group(1), "name": GEFUNDEN, "zeit": zeit, "sekunden": round(sekunden, 1)})
            log.warning("Meine Musik: Spur %s in %s wiedergefunden.", m.group(1), pid)


def _papierkorb_leeren(wurzel, d, jetzt):
    grenze = _zeit(jetzt - timedelta(days=PAPIERKORB_TAGE))
    alt = [s for s in d["papierkorb"] if str(s.get("weg") or "") < grenze]
    for s in alt:
        try:
            os.remove(_papierkorb_pfad(wurzel, s["id"]))
        except OSError:
            pass
    d["papierkorb"] = [s for s in d["papierkorb"] if s not in alt]


def abgleichen(wurzel, stuecke, jetzt):
    """Stand laden und mit den alten Ablagen abgleichen (beim ersten Mal: der Umzug). Beliebig oft wiederholbar.
    Rückgabe (Stand, gespeichert?) - bei voller Karte gilt der Stand im Speicher, der nächste Aufruf versucht es erneut."""
    d, gerettet = _lies(wurzel)
    vorher = copy.deepcopy(d)
    _waisen(wurzel, d, jetzt)
    _einordnen(d, stuecke)
    _papierkorb_leeren(wurzel, d, jetzt)
    if d == vorher and not gerettet:
        return d, True
    try:
        _schreibe(wurzel, d)
    except OSError as fehler:
        log.error("Meine Musik lässt sich gerade nicht speichern: %s", fehler)
        return d, False
    return d, True


# ------------------------------------------------------------ Projekte
def finde(d, pid):
    p = next((p for p in d["projekte"] if p["id"] == str(pid or "")), None)
    if not p:
        raise ValueError("Dieses Lied gibt es nicht mehr.")
    return p


def _titel(wert):
    t = " ".join(str(wert or "").split())[:TITEL_MAX]
    if not t:
        raise ValueError("Bitte gib deinem Lied einen Namen.")
    return t


def neu(wurzel, d, titel, jetzt):
    if len(d["projekte"]) >= PROJEKTE_MAX:
        raise ValueError("Deine Musik ist voll (%d Lieder)." % PROJEKTE_MAX)
    p = _projekt(d, _titel(titel), _zeit(jetzt))
    _schreibe(wurzel, d)
    return p


def aendern(wurzel, d, pid, angaben, jetzt):
    p = finde(d, pid)
    if "titel" in angaben:
        p["titel"] = _titel(angaben["titel"])
    if "text" in angaben:
        zeilen = [" ".join(z.split())[:80] for z in str(angaben["text"] or "")[:TEXT_MAX].replace("\r\n", "\n").split("\n")]
        p["text"] = "\n".join(zeilen).strip("\n")
    if "bild" in angaben:
        if angaben["bild"] not in BILDER:
            raise ValueError("Unbekanntes Bild.")
        p["bild"] = angaben["bild"]
    if "tempo" in angaben:
        p["tempo"] = _zahl(angaben["tempo"], 40, 220, "Tempo")
    p["zeit"] = _zeit(jetzt)
    _schreibe(wurzel, d)
    return p


def verknuepfen(wurzel, d, pid, art, kennung, jetzt):
    """Ein neues Stück (Takt, großes Lied, Auftritt …) gehört zu diesem Projekt."""
    p = finde(d, pid)
    if art not in ARTEN:
        raise ValueError("Das passt in kein Lied.")
    ref = {"art": art, "id": kennung}
    if ref not in p["teile"]:
        p["teile"].append(ref)
    p["zeit"] = _zeit(jetzt)
    _schreibe(wurzel, d)
    return p


def vergessen(wurzel, d, art, kennung):
    """Ein altes Stück ist gelöscht: Verweise entfernen (die kurzen Kennungen der Takte vergibt 8.x später neu)."""
    ref = {"art": art, "id": kennung}
    betroffen = [p for p in d["projekte"] if ref in p["teile"]]
    for p in betroffen:
        p["teile"].remove(ref)
        if _verwaist(p):
            d["projekte"].remove(p)
    if betroffen:
        _schreibe(wurzel, d)


def _verwaist(p):
    return not (p["teile"] or p["spuren"] or p["mischungen"] or p["text"])


def loeschen(wurzel, d, pid, jetzt):
    """Das Projekt geht, seine Spuren und Mischungen liegen noch PAPIERKORB_TAGE im Papierkorb."""
    p = finde(d, pid)
    for s in p["spuren"] + p["mischungen"]:
        _wegwerfen(wurzel, d, p, s, jetzt)
    d["projekte"].remove(p)
    _schreibe(wurzel, d)
    for s in p["spuren"] + p["mischungen"]:
        _verschieben(_ton(wurzel, pid, s["id"]), _papierkorb_pfad(wurzel, s["id"]))
    try:
        os.rmdir(os.path.join(ordner(wurzel), pid))
    except OSError:
        pass


# ------------------------------------------------------------ Spuren und Mischungen
def _zahl(wert, von, bis, was):
    if not isinstance(wert, (int, float)) or isinstance(wert, bool) or not von <= wert <= bis:
        raise ValueError("%s: %s bis %s." % (was, von, bis))
    return wert


def _spur(sid, name, art, zeit, sekunden):
    return {"id": sid, "name": " ".join(str(name or "").split())[:24] or "Spur", "art": art, "zeit": zeit, "sekunden": round(sekunden, 2),
            "laut": 0.8 if art == "begleitung" else 1.0, "stumm": False, "versatz_ms": 0, "von": 0, "bis": round(sekunden, 2), "effekt": "ohne"}


def _ton(wurzel, pid, sid):
    return os.path.join(ordner(wurzel), pid, sid + ".wav")


def _papierkorb_pfad(wurzel, sid):
    return os.path.join(ordner(wurzel), "papierkorb", str(sid) + ".wav")


def platz_pruefen(wurzel, groesse):
    ort = wurzel
    while not os.path.isdir(ort):
        ort = os.path.dirname(ort)
    if shutil.disk_usage(ort).free - groesse < RESERVE_BYTES:
        raise VollFehler("Die Speicherkarte ist fast voll. Deine Aufnahme bleibt hier, bis Platz ist – sag bitte Mama oder Papa Bescheid.")


def _ton_schreiben(wurzel, pid, sid, roh):
    if len(roh) > SPUR_MAX_BYTES:
        raise ValueError("Die Aufnahme ist zu lang (höchstens %d Minuten)." % (SEKUNDEN_MAX // 60))
    _, sekunden = wav_info(roh[:44], len(roh))
    platz_pruefen(wurzel, len(roh))
    pfad = _ton(wurzel, pid, sid)
    try:
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad + ".neu", "wb") as f:
            f.write(roh)
            f.flush()
            os.fsync(f.fileno())
        os.replace(pfad + ".neu", pfad)
    except OSError as fehler:
        log.error("Meine Musik: %s nicht gespeichert: %s", pfad, fehler)
        try:
            os.remove(pfad + ".neu")
        except OSError:
            pass
        raise VollFehler("Die Aufnahme ließ sich nicht speichern. Sie bleibt hier – probier es gleich noch mal.") from None
    return sekunden


def _verzeichnis(wurzel, d):
    try:
        _schreibe(wurzel, d)
    except OSError as fehler:
        log.error("Meine Musik: Verzeichnis nicht gespeichert: %s", fehler)
        raise VollFehler("Die Aufnahme ließ sich nicht speichern. Sie bleibt hier – probier es gleich noch mal.") from None


def spur_speichern(wurzel, d, pid, sid, roh, name, art, versatz_ms, jetzt):
    p = finde(d, pid)
    if not ID_SPUR.fullmatch(str(sid or "")) or art not in ("mikro", "begleitung"):
        raise ValueError("Spur: falsche Angabe.")
    da = next((s for s in p["spuren"] if s["id"] == sid), None)
    if da:                                                       # zweiter Versuch nach verlorener Antwort
        return da
    eigene = [s for s in p["spuren"] if s["art"] == "mikro"]
    if art == "mikro" and len(eigene) >= EIGENE_SPUREN_MAX:
        raise ValueError("Mehr als %d eigene Spuren schafft der Fernseher nicht. Nimm erst eine heraus." % EIGENE_SPUREN_MAX)
    _zahl(versatz_ms, -VERSATZ_MS, VERSATZ_MS, "Versatz")
    sekunden = _ton_schreiben(wurzel, pid, sid, roh)
    s = _spur(sid, name, art, _zeit(jetzt), sekunden)
    s["versatz_ms"] = round(versatz_ms, 1)
    weg = [x for x in p["spuren"] if x["art"] == "begleitung"] if art == "begleitung" else []
    for x in weg:                                                # es gibt genau eine Begleitung, die alte liegt im Papierkorb
        _wegwerfen(wurzel, d, p, x, jetzt)
    p["spuren"] = ([s] if art == "begleitung" else []) + [x for x in p["spuren"] if x not in weg] + ([s] if art == "mikro" else [])
    p["zeit"] = _zeit(jetzt)
    _verzeichnis(wurzel, d)
    for x in weg:
        _verschieben(_ton(wurzel, pid, x["id"]), _papierkorb_pfad(wurzel, x["id"]))
    return s


def spur_aendern(wurzel, d, pid, sid, angaben, jetzt):
    p = finde(d, pid)
    s = next((s for s in p["spuren"] if s["id"] == sid), None)
    if not s:
        raise ValueError("Diese Spur gibt es nicht mehr.")
    neu_ = dict(s)
    if "name" in angaben:
        neu_["name"] = " ".join(str(angaben["name"] or "").split())[:24] or s["name"]
    if "laut" in angaben:
        neu_["laut"] = round(_zahl(angaben["laut"], 0, 1.5, "Lautstärke"), 2)
    if "stumm" in angaben:
        neu_["stumm"] = bool(angaben["stumm"])
    if "versatz_ms" in angaben:
        neu_["versatz_ms"] = round(_zahl(angaben["versatz_ms"], -VERSATZ_MS, VERSATZ_MS, "Versatz"), 1)
    if "effekt" in angaben:
        if angaben["effekt"] not in EFFEKTE:
            raise ValueError("Diesen Effekt gibt es nicht.")
        neu_["effekt"] = angaben["effekt"]
    if "von" in angaben or "bis" in angaben:
        von, bis = _zahl(angaben.get("von", s["von"]), 0, s["sekunden"], "Anfang"), _zahl(angaben.get("bis", s["bis"]), 0, s["sekunden"], "Ende")
        if bis - von < 0.2:
            raise ValueError("Dann bleibt von der Spur nichts übrig.")
        neu_["von"], neu_["bis"] = round(von, 2), round(bis, 2)
    if neu_ != s:
        s.update(neu_)
        p["zeit"] = _zeit(jetzt)
        _schreibe(wurzel, d)
    return s


def _wegwerfen(wurzel, d, p, s, jetzt):
    d["papierkorb"].append(dict(s, projekt=p["id"], projekt_titel=p["titel"], weg=_zeit(jetzt)))


def _verschieben(von, nach):
    try:
        os.makedirs(os.path.dirname(nach), exist_ok=True)
        os.replace(von, nach)
    except OSError as fehler:                                    # bleibt liegen; der Papierkorb kennt beide Orte
        log.warning("Meine Musik: %s nicht verschoben: %s", von, fehler)


def ton_loeschen(wurzel, d, pid, sid, jetzt):
    """Spur oder Mischung in den Papierkorb legen."""
    p = finde(d, pid)
    for feld in ("spuren", "mischungen"):
        s = next((s for s in p[feld] if s["id"] == sid), None)
        if s:
            _wegwerfen(wurzel, d, p, s, jetzt)
            p[feld].remove(s)
            _schreibe(wurzel, d)
            _verschieben(_ton(wurzel, pid, sid), _papierkorb_pfad(wurzel, sid))
            return s
    raise ValueError("Diese Spur gibt es nicht mehr.")


def zurueckholen(wurzel, d, sid, jetzt):
    """Aus dem Papierkorb zurück in sein Lied (gibt es das nicht mehr, entsteht eins mit demselben Namen)."""
    s = next((s for s in d["papierkorb"] if s["id"] == sid), None)
    if not s:
        raise ValueError("Diese Spur gibt es nicht mehr.")
    p = next((p for p in d["projekte"] if p["id"] == s.get("projekt")), None) or _projekt(d, s.get("projekt_titel"), _zeit(jetzt))
    mischung = sid[0] == "m"
    if mischung and len(p["mischungen"]) >= MISCHUNGEN_MAX:
        raise ValueError("Dieses Lied hat schon %d Mischungen. Nimm erst eine heraus." % MISCHUNGEN_MAX)
    if not mischung:
        gleich = [x for x in p["spuren"] if x["art"] == s["art"]]
        if s["art"] == "begleitung" and gleich:
            raise ValueError("Dieses Lied hat schon eine Begleitung. Nimm sie erst heraus.")
        if s["art"] == "mikro" and len(gleich) >= EIGENE_SPUREN_MAX:
            raise ValueError("Dieses Lied hat schon %d eigene Spuren. Nimm erst eine heraus." % EIGENE_SPUREN_MAX)
    quelle = next((q for q in (_papierkorb_pfad(wurzel, sid), _ton(wurzel, str(s.get("projekt")), sid)) if os.path.isfile(q)), None)
    if not quelle:
        raise ValueError("Die Tondatei dieser Spur fehlt.")
    ziel = _ton(wurzel, p["id"], sid)
    if quelle != ziel:
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        os.replace(quelle, ziel)                                 # bricht es hier ab, findet der Abgleich beide Orte wieder
    d["papierkorb"].remove(s)
    s = {k: v for k, v in s.items() if k not in ("projekt", "projekt_titel", "weg")}
    if mischung:
        p["mischungen"].append(s)
    elif s["art"] == "begleitung":
        p["spuren"].insert(0, s)
    else:
        p["spuren"].append(s)
    _schreibe(wurzel, d)
    return s


def mischung_speichern(wurzel, d, pid, mid, roh, jetzt):
    p = finde(d, pid)
    if not ID_MISCHUNG.fullmatch(str(mid or "")):
        raise ValueError("Mischung: falsche Angabe.")
    da = next((m for m in p["mischungen"] if m["id"] == mid), None)
    if da:
        return da
    if len(p["mischungen"]) >= MISCHUNGEN_MAX:
        raise ValueError("Dieses Lied hat schon %d Mischungen. Nimm erst eine heraus." % MISCHUNGEN_MAX)
    sekunden = _ton_schreiben(wurzel, pid, mid, roh)
    nr = max([int(m["name"].split()[-1]) for m in p["mischungen"] if m["name"].split()[-1].isdigit()] + [0]) + 1
    m = {"id": mid, "name": "Mischung %d" % nr, "zeit": _zeit(jetzt), "sekunden": round(sekunden, 1)}
    p["mischungen"].append(m)
    p["zeit"] = _zeit(jetzt)
    _verzeichnis(wurzel, d)
    return m


def ton_pfad(wurzel, d, pid, sid):
    """Pfad einer Spur oder Mischung - oder None."""
    p = next((p for p in d["projekte"] if p["id"] == str(pid or "")), None)
    if not p or not any(s["id"] == sid for s in p["spuren"] + p["mischungen"]):
        return None
    pfad = _ton(wurzel, p["id"], sid)
    return pfad if os.path.isfile(pfad) else None
