"""8.0.129: Lied-Bastler - eigene Lieder aus Klängen bauen (Step-Sequencer am Fernseher).

Ablage im Datenordner ``lieder/``:
- ``lieder.json``: [{"id": "l1", "name", "tempo": 60..180, "spuren": [{"klang": "<Quelle>", "schritte": "x...x..."}], "zeit"}]
- ``aufnahmen/aN.wav`` + ``aufnahmen.json``: kurze Aufnahmen vom USB-Mikro am Fernseher (WAV, höchstens 4 s).

Klang-Quellen einer Spur:
- ``ein:<name>``  eingebaute Klänge (im Browser erzeugt: trommel, klatschen, hihat, bass, glocke, piep, …)
- ``auf:<id>``    eine Aufnahme
- ``smp:<pfad>``  ein Sample aus dem Klang-Ordner „Samples“ der Eltern (Pfad in der Freigabe, Unterordner = Kategorie)
- ``arc:<id>``    ein Klang aus dem Sound-Archiv der Eltern (8.0.156, hochgeladen auf der Eltern-Seite)

8.0.156 Tonstudio:
- Aufnahmen haben Name, Bild (Emoji) und „fest“ (wird nie automatisch ersetzt); Reihenfolge = Reihenfolge in aufnahmen.json.
  Am Fernseher beschriften, sortieren und löschen. Bis 10 Sekunden lang.
- ``songs.json``: [{"id": "s1", "name", "folge": ["l3", "l3", "l5", …], "zeit"}] - Takte (Lieder) hintereinander.
- ``archiv/kN.<endung>`` + ``archiv.json``: Sound-Archiv der Eltern [{"id", "name", "kategorie", "endung", "an", "zeit"}].
- ``soundboard.json``: 12 Felder [{"klang": "<Quelle>"|"lied:lN"|"song:sN", "bild": "🥁"} oder null].
"""
import json
import os
import re
import struct
from datetime import datetime

SPUREN_MAX = 6
SCHRITTE = (8, 16, 32)
TEMPO = (60, 180)
LIEDER_MAX = 40
AUFNAHMEN_MAX = 60                                          # 8.0.156: 60 statt 40 (feste werden nie ersetzt)
AUFNAHMEN_GRENZEN = (5, 100)                                # 8.0.168: Eltern stellen die Höchstzahl ein (Vorgabe AUFNAHMEN_MAX)
AUFNAHME_MAX_BYTES = 600 * 1024
AUFNAHME_MAX_S = 10.5                                       # 8.0.156: bis 10 Sekunden (22 kHz mono ≈ 440 KB)
ID_LIED = re.compile(r"^l[0-9]{1,4}$")
ID_AUF = re.compile(r"^a[0-9]{1,4}$")
ID_SONG = re.compile(r"^s[0-9]{1,4}$")
ID_ARC = re.compile(r"^k[0-9]{1,4}$")
EINGEBAUT = ("trommel", "klatschen", "hihat", "bass", "glocke", "piep", "tom", "rassel", "pups", "miau")
KLANG = re.compile(r"^(ein:(%s)|auf:a[0-9]{1,4}|arc:k[0-9]{1,4}|smp:[^\x00-\x1f]{1,300})$" % "|".join(EINGEBAUT))
SONGS_MAX = 40
FOLGE_MAX = 64
BOARD_FELDER = 12
ARCHIV_MAX = 300
ARCHIV_MAX_BYTES = 4 * 1024 * 1024
ARCHIV_ARTEN = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "wav": "audio/wav", "m4a": "audio/mp4", "webm": "audio/webm"}
BILDER = ("🎙", "🗣️", "😂", "🎵", "🥁", "🐶", "🐱", "🦁", "🚂", "👻", "💥", "⭐", "❤️", "🌈", "🍕", "💨")


def _lies(pfad, vorgabe):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return vorgabe


def _schreibe(pfad, inhalt):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    _sicher(pfad, json.dumps(inhalt, ensure_ascii=False, indent=1).encode("utf-8"))


def _sicher(pfad, roh):
    """v9: Daneben schreiben, auf die Karte bringen, umbenennen - ein Stromausfall hinterlässt nie eine halbe Datei."""
    try:
        with open(pfad + ".neu", "wb") as f:
            f.write(roh)
            f.flush()
            os.fsync(f.fileno())
        os.replace(pfad + ".neu", pfad)
    except OSError:
        try:
            os.remove(pfad + ".neu")
        except OSError:
            pass
        raise


def lieder(ordner):
    l = _lies(os.path.join(ordner, "lieder.json"), [])
    return [x for x in l if isinstance(x, dict) and ID_LIED.match(str(x.get("id", "")))] if isinstance(l, list) else []


def pruefe_lied(d):
    """Lied vom Fernseher prüfen. Rückgabe: sauberes Lied ohne id/zeit. Wirft ValueError."""
    if not isinstance(d, dict):
        raise ValueError("Lied: falsche Angabe.")
    name = str(d.get("name") or "").strip()[:40] or "Mein Lied"
    tempo = d.get("tempo")
    if not isinstance(tempo, int) or isinstance(tempo, bool) or not TEMPO[0] <= tempo <= TEMPO[1]:
        raise ValueError("Tempo %d bis %d." % TEMPO)
    spuren = d.get("spuren")
    if not isinstance(spuren, list) or not 1 <= len(spuren) <= SPUREN_MAX:
        raise ValueError("1 bis %d Spuren." % SPUREN_MAX)
    laenge = None
    sauber = []
    for s in spuren:
        if not isinstance(s, dict):
            raise ValueError("Spur: falsche Angabe.")
        klang, schritte = str(s.get("klang") or ""), str(s.get("schritte") or "")
        if not KLANG.match(klang) or ".." in klang:
            raise ValueError("Unbekannter Klang: %s" % klang[:40])
        if len(schritte) not in SCHRITTE or set(schritte) - {"x", "."}:
            raise ValueError("Schritte: %s Felder aus x und Punkt." % "/".join(map(str, SCHRITTE)))
        if laenge is not None and len(schritte) != laenge:
            raise ValueError("Alle Spuren gleich lang.")
        laenge = len(schritte)
        lautst = s.get("laut", 1)
        if not isinstance(lautst, (int, float)) or isinstance(lautst, bool) or not 0 <= lautst <= 1:
            lautst = 1
        sauber.append({"klang": klang, "schritte": schritte, "laut": round(float(lautst), 2)})
    return {"name": name, "tempo": tempo, "spuren": sauber}


def lied_speichern(ordner, d, jetzt):
    neu = pruefe_lied(d)
    alle = lieder(ordner)
    lid = str(d.get("id") or "")
    if lid:
        alt = next((x for x in alle if x["id"] == lid), None)
        if not alt:
            raise ValueError("Dieses Lied gibt es nicht.")
        alt.update(neu, zeit=jetzt.isoformat(timespec="seconds"))
        lied = alt
    else:
        if len(alle) >= LIEDER_MAX:
            raise ValueError("Es sind schon %d Lieder da – bitte erst eins löschen." % LIEDER_MAX)
        nr = max([int(x["id"][1:]) for x in alle] + [0]) + 1
        lied = dict(neu, id="l%d" % nr, zeit=jetzt.isoformat(timespec="seconds"))
        alle.append(lied)
    _schreibe(os.path.join(ordner, "lieder.json"), alle)
    return lied


def lied_loeschen(ordner, lid):
    alle = lieder(ordner)
    rest = [x for x in alle if x["id"] != lid]
    if len(rest) == len(alle):
        raise ValueError("Dieses Lied gibt es nicht.")
    _schreibe(os.path.join(ordner, "lieder.json"), rest)


# ------------------------------------------------------------ Aufnahmen
def aufnahmen(ordner):
    l = _lies(os.path.join(ordner, "aufnahmen.json"), [])
    return [x for x in l if isinstance(x, dict) and ID_AUF.match(str(x.get("id", "")))
            and os.path.isfile(os.path.join(ordner, "aufnahmen", x["id"] + ".wav"))] if isinstance(l, list) else []


def aeltere(ordner):
    """v9: Aufnahmen über der Höchstzahl. Sie werden nicht mehr gelöscht, sondern liegen in ``alt/`` (Liste ``alt.json``).
    Takte spielen sie weiter; 8.x sieht nur die Liste ``aufnahmen.json`` und kommt so nie über seine Grenze."""
    l = _lies(os.path.join(ordner, "alt.json"), [])
    da = {x["id"] for x in aufnahmen(ordner)}
    return [x for x in l if isinstance(x, dict) and ID_AUF.match(str(x.get("id", ""))) and x["id"] not in da
            and os.path.isfile(os.path.join(ordner, "alt", x["id"] + ".wav"))] if isinstance(l, list) else []


def _zu_den_aelteren(ordner, weg):
    """Reihenfolge für einen Abbruch an jeder Stelle: erst die Liste, dann die Datei, zuletzt (beim Aufrufer) aufnahmen.json."""
    liste = _lies(os.path.join(ordner, "alt.json"), [])
    liste = [x for x in (liste if isinstance(liste, list) else []) if isinstance(x, dict) and x.get("id") != weg["id"]]
    _schreibe(os.path.join(ordner, "alt.json"), liste + [weg])
    os.makedirs(os.path.join(ordner, "alt"), exist_ok=True)
    os.replace(os.path.join(ordner, "aufnahmen", weg["id"] + ".wav"), os.path.join(ordner, "alt", weg["id"] + ".wav"))


def waisen_aufnehmen(ordner):
    """v9: Aufnahmen ohne Eintrag (Strom weg zwischen Tondatei und Liste) wieder in die Liste. Rückgabe: wie viele."""
    bekannt = {x["id"] for x in aufnahmen(ordner) + aeltere(ordner)}
    neu = []
    try:
        namen = sorted(os.listdir(os.path.join(ordner, "aufnahmen")))
    except OSError:
        return 0
    for name in namen:
        if not name.endswith(".wav") or not ID_AUF.match(name[:-4]) or name[:-4] in bekannt:
            continue
        pfad = os.path.join(ordner, "aufnahmen", name)
        try:
            with open(pfad, "rb") as f:
                sekunden = wav_dauer(f.read())
        except (OSError, ValueError):
            continue
        zeit = datetime.fromtimestamp(os.path.getmtime(pfad)).isoformat(timespec="seconds")
        neu.append({"id": name[:-4], "name": "Wiedergefunden", "zeit": zeit, "bild": "🎙", "sekunden": round(sekunden, 1)})
    if neu:
        _schreibe(os.path.join(ordner, "aufnahmen.json"), aufnahmen(ordner) + neu)
    return len(neu)


def wav_dauer(daten):
    """Sekunden einer einfachen WAV-Datei (PCM, RIFF) oder ValueError."""
    if len(daten) < 44 or daten[:4] != b"RIFF" or daten[8:12] != b"WAVE":
        raise ValueError("Die Aufnahme ist keine WAV-Datei.")
    pos, rate, kanaele, bits, laenge = 12, None, None, None, None
    while pos + 8 <= len(daten):
        art, groesse = daten[pos:pos + 4], struct.unpack("<I", daten[pos + 4:pos + 8])[0]
        if art == b"fmt ":
            fmt, kanaele, rate, _, _, bits = struct.unpack("<HHIIHH", daten[pos + 8:pos + 24])
            if fmt != 1:
                raise ValueError("Die Aufnahme muss PCM sein.")
        elif art == b"data":
            laenge = min(groesse, len(daten) - pos - 8)
            break
        pos += 8 + groesse + (groesse % 2)
    if not rate or not kanaele or not bits or laenge is None:
        raise ValueError("Die WAV-Datei ist unvollständig.")
    return laenge / (rate * kanaele * bits / 8)


def aufnahme_speichern(ordner, daten, name, jetzt, bild="", grenze=AUFNAHMEN_MAX):
    if len(daten) > AUFNAHME_MAX_BYTES:
        raise ValueError("Die Aufnahme ist zu groß.")
    if wav_dauer(daten) > AUFNAHME_MAX_S:
        raise ValueError("Die Aufnahme ist zu lang (höchstens 10 Sekunden).")
    alle = aufnahmen(ordner)
    zuviel = [x for x in sorted(alle, key=lambda x: x.get("zeit", "")) if not x.get("fest")][:max(0, len(alle) - grenze + 1)]   # 8.0.168
    if len(alle) - len(zuviel) >= grenze:
        raise ValueError("Alle %d Aufnahmen sind mit ⭐ geschützt – bitte erst eine löschen." % len(alle))
    bekannt = [x for datei in ("aufnahmen.json", "alt.json") for x in (_lies(os.path.join(ordner, datei), []) or [])]
    os.makedirs(os.path.join(ordner, "aufnahmen"), exist_ok=True)
    bekannt += [{"id": n[:-4]} for n in os.listdir(os.path.join(ordner, "aufnahmen")) if n.endswith(".wav")]      # auch ohne Eintrag nie überschreiben
    nr = max([int(x["id"][1:]) for x in bekannt if isinstance(x, dict) and ID_AUF.match(str(x.get("id", "")))] + [0]) + 1
    aid = "a%d" % nr
    _sicher(os.path.join(ordner, "aufnahmen", aid + ".wav"), daten)
    eintrag = {"id": aid, "name": str(name or "").strip()[:30] or "Aufnahme %d" % nr, "zeit": jetzt.isoformat(timespec="seconds"),
               "bild": bild if bild in BILDER else "🎙", "sekunden": round(wav_dauer(daten), 1)}
    _schreibe(os.path.join(ordner, "aufnahmen.json"), alle + [eintrag])     # v9: erst die neue sichern, dann Platz machen
    for weg in zuviel:
        _zu_den_aelteren(ordner, weg)
    if zuviel:
        _schreibe(os.path.join(ordner, "aufnahmen.json"), [x for x in alle if x not in zuviel] + [eintrag])
    return eintrag


def aufnahme_pfad(ordner, aid):
    if not ID_AUF.match(str(aid or "")):
        return None
    if any(x["id"] == aid for x in aufnahmen(ordner)):
        return os.path.join(ordner, "aufnahmen", aid + ".wav")
    return os.path.join(ordner, "alt", aid + ".wav") if any(x["id"] == aid for x in aeltere(ordner)) else None


def aufnahme_loeschen(ordner, aid):
    pfad = aufnahme_pfad(ordner, aid)
    if not pfad:
        raise ValueError("Diese Aufnahme gibt es nicht.")
    os.remove(pfad)
    if os.path.basename(os.path.dirname(pfad)) == "alt":
        _schreibe(os.path.join(ordner, "alt.json"), [x for x in aeltere(ordner) if x["id"] != aid])
    else:
        _schreibe(os.path.join(ordner, "aufnahmen.json"), [x for x in aufnahmen(ordner) if x["id"] != aid])


def aufnahme_umbenennen(ordner, aid, name):
    alle = aufnahmen(ordner)
    e = next((x for x in alle if x["id"] == aid), None)
    if not e:
        raise ValueError("Diese Aufnahme gibt es nicht.")
    e["name"] = str(name or "").strip()[:30] or e["name"]
    _schreibe(os.path.join(ordner, "aufnahmen.json"), alle)
    return e



def aufnahme_aendern(ordner, aid, name=None, bild=None, fest=None):
    """8.0.156: beschriften (Name, Bild) und schützen (fest) - auch vom Fernseher."""
    alle = aufnahmen(ordner)
    e = next((x for x in alle if x["id"] == aid), None)
    if not e:
        raise ValueError("Diese Aufnahme gibt es nicht.")
    if name is not None:
        e["name"] = " ".join(str(name).split())[:30] or e["name"]
    if bild is not None:
        if bild not in BILDER:
            raise ValueError("Unbekanntes Bild.")
        e["bild"] = bild
    if fest is not None:
        e["fest"] = bool(fest)
    _schreibe(os.path.join(ordner, "aufnahmen.json"), alle)
    return e


def aufnahmen_ordnen(ordner, ids):
    """8.0.156: neue Reihenfolge (Liste der ids; fehlende bleiben hinten in alter Reihenfolge)."""
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ValueError("Reihenfolge: falsche Angabe.")
    alle = aufnahmen(ordner)
    nach = {x["id"]: x for x in alle}
    neu = [nach.pop(i) for i in dict.fromkeys(ids) if i in nach]
    neu += [x for x in alle if x["id"] in nach]
    _schreibe(os.path.join(ordner, "aufnahmen.json"), neu)
    return neu


# ------------------------------------------------------------ 8.0.156: Songs (Takte hintereinander)
def songs(ordner):
    l = _lies(os.path.join(ordner, "songs.json"), [])
    return [x for x in l if isinstance(x, dict) and ID_SONG.match(str(x.get("id", ""))) and isinstance(x.get("folge"), list)] if isinstance(l, list) else []


def song_speichern(ordner, d, jetzt):
    if not isinstance(d, dict):
        raise ValueError("Lied: falsche Angabe.")
    folge = d.get("folge")
    bekannt = {x["id"] for x in lieder(ordner)}
    if not isinstance(folge, list) or not 1 <= len(folge) <= FOLGE_MAX:
        raise ValueError("Ein Lied hat 1 bis %d Takte." % FOLGE_MAX)
    for t in folge:
        if not isinstance(t, str) or t not in bekannt:
            raise ValueError("Diesen Takt gibt es nicht mehr.")
    name = " ".join(str(d.get("name") or "").split())[:40] or "Mein Lied"
    alle = songs(ordner)
    sid = str(d.get("id") or "")
    if sid:
        song = next((x for x in alle if x["id"] == sid), None)
        if not song:
            raise ValueError("Dieses Lied gibt es nicht.")
        song.update(name=name, folge=folge, zeit=jetzt.isoformat(timespec="seconds"))
    else:
        if len(alle) >= SONGS_MAX:
            raise ValueError("Es sind schon %d Lieder da – bitte erst eins löschen." % SONGS_MAX)
        nr = max([int(x["id"][1:]) for x in alle] + [0]) + 1
        song = {"id": "s%d" % nr, "name": name, "folge": folge, "zeit": jetzt.isoformat(timespec="seconds")}
        alle.append(song)
    _schreibe(os.path.join(ordner, "songs.json"), alle)
    return song


def song_loeschen(ordner, sid):
    alle = songs(ordner)
    rest = [x for x in alle if x["id"] != sid]
    if len(rest) == len(alle):
        raise ValueError("Dieses Lied gibt es nicht.")
    _schreibe(os.path.join(ordner, "songs.json"), rest)


def takt_in_songs(ordner, lid):
    """Namen der Songs, die einen Takt benutzen (vor dem Löschen eines Takts)."""
    return [x["name"] for x in songs(ordner) if lid in x["folge"]]


# ------------------------------------------------------------ 8.0.156: Sound-Archiv der Eltern
def archiv(ordner, nur_an=False):
    l = _lies(os.path.join(ordner, "archiv.json"), [])
    if not isinstance(l, list):
        return []
    return [x for x in l if isinstance(x, dict) and ID_ARC.match(str(x.get("id", ""))) and x.get("endung") in ARCHIV_ARTEN
            and os.path.isfile(os.path.join(ordner, "archiv", x["id"] + "." + x["endung"])) and (x.get("an", True) or not nur_an)]


def _art_erkennen(daten):
    if daten[:3] == b"ID3" or (len(daten) > 1 and daten[0] == 0xFF and daten[1] & 0xE0 == 0xE0):
        return "mp3"
    if daten[:4] == b"OggS":
        return "ogg"
    if daten[:4] == b"RIFF" and daten[8:12] == b"WAVE":
        return "wav"
    if daten[4:8] == b"ftyp":
        return "m4a"
    if daten[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    return None


def archiv_speichern(ordner, daten, name, kategorie, jetzt):
    if not daten or len(daten) > ARCHIV_MAX_BYTES:
        raise ValueError("Die Datei ist leer oder zu groß (höchstens 4 MB).")
    endung = _art_erkennen(daten)
    if not endung:
        raise ValueError("Bitte eine mp3-, ogg-, wav- oder m4a-Datei.")
    alle = archiv(ordner)
    if len(alle) >= ARCHIV_MAX:
        raise ValueError("Das Archiv ist voll (%d Klänge)." % ARCHIV_MAX)
    roh = _lies(os.path.join(ordner, "archiv.json"), [])
    nr = max([int(x["id"][1:]) for x in (roh if isinstance(roh, list) else []) if isinstance(x, dict) and ID_ARC.match(str(x.get("id", "")))] + [0]) + 1
    kid = "k%d" % nr
    os.makedirs(os.path.join(ordner, "archiv"), exist_ok=True)
    with open(os.path.join(ordner, "archiv", kid + "." + endung), "wb") as f:
        f.write(daten)
    name = " ".join(str(name or "").split())
    name = re.sub(r"\.(mp3|ogg|wav|m4a|webm)$", "", name, flags=re.I)[:40] or "Klang %d" % nr
    e = {"id": kid, "name": name, "kategorie": " ".join(str(kategorie or "").split())[:30], "endung": endung, "an": True,
         "zeit": jetzt.isoformat(timespec="seconds")}
    alle.append(e)
    _schreibe(os.path.join(ordner, "archiv.json"), alle)
    return e


def archiv_aendern(ordner, kid, name=None, kategorie=None, an=None):
    alle = archiv(ordner)
    e = next((x for x in alle if x["id"] == kid), None)
    if not e:
        raise ValueError("Diesen Klang gibt es nicht.")
    if name is not None:
        e["name"] = " ".join(str(name).split())[:40] or e["name"]
    if kategorie is not None:
        e["kategorie"] = " ".join(str(kategorie).split())[:30]
    if an is not None:
        e["an"] = bool(an)
    _schreibe(os.path.join(ordner, "archiv.json"), alle)
    return e


def archiv_pfad(ordner, kid, nur_an=True):
    e = next((x for x in archiv(ordner, nur_an) if x["id"] == str(kid or "")), None)
    return (os.path.join(ordner, "archiv", e["id"] + "." + e["endung"]), ARCHIV_ARTEN[e["endung"]]) if e else (None, None)


def archiv_loeschen(ordner, kid):
    pfad, _ = archiv_pfad(ordner, kid, False)
    if not pfad:
        raise ValueError("Diesen Klang gibt es nicht.")
    os.remove(pfad)
    _schreibe(os.path.join(ordner, "archiv.json"), [x for x in archiv(ordner) if x["id"] != kid])


# ------------------------------------------------------------ 8.0.156: Soundboard
BOARD_QUELLE = re.compile(r"^(lied:l[0-9]{1,4}|song:s[0-9]{1,4})$")


def soundboard(ordner):
    l = _lies(os.path.join(ordner, "soundboard.json"), [])
    l = l if isinstance(l, list) else []
    l = (l + [None] * BOARD_FELDER)[:BOARD_FELDER]
    return [x if isinstance(x, dict) and isinstance(x.get("klang"), str) else None for x in l]


def soundboard_speichern(ordner, felder):
    if not isinstance(felder, list) or len(felder) != BOARD_FELDER:
        raise ValueError("Es gibt %d Klang-Tasten." % BOARD_FELDER)
    sauber = []
    for f in felder:
        if f is None:
            sauber.append(None)
            continue
        if not isinstance(f, dict):
            raise ValueError("Feld: falsche Angabe.")
        k = str(f.get("klang") or "")
        if not (KLANG.match(k) or BOARD_QUELLE.match(k)) or ".." in k:
            raise ValueError("Unbekannter Klang: %s" % k[:40])
        bild = str(f.get("bild") or "")[:8]
        sauber.append({"klang": k, "bild": bild or "🔊"})
    _schreibe(os.path.join(ordner, "soundboard.json"), sauber)
    return sauber
