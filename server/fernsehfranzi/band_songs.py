"""8.0.281: Band-Songs für die Bass-Bühne - eine echte Aufnahme spielt, das Kind spielt die Bass-Linie mit.

Die Eltern laden eine Aufnahme hoch (Elternbereich → Bass-Abenteuer → 🎤 Band-Songs) und sagen, welche Linie aus
„Meine Songs“ (z. B. das Kinderlied „Morgen kommt der Weihnachtsmann“) dazu gehört: Tempo, wann Takt 1 der Aufnahme
beginnt (Sekunden) und in welchen Takten die Linie einsetzt. Am Fernseher spielt die Bühne die Aufnahme (unten herum
gefiltert, damit das Mikrofon den Bass des Kindes hört) und zeigt die Noten-Bahn genau dazu.

Auch als Paket: ZIP mit ``song.json`` (die Felder unten) und einer Audiodatei - so lassen sich fertig eingestellte Songs
weitergeben. 8.0.283: ein ZIP darf viele Songs enthalten (je Ordner song.json + Aufnahme, z. B. FernsehFranzi-Bandsongs.zip). Gespeichert im Datenordner (``band-songs/``) – nie im Repository: die Aufnahmen gehören der Familie.

Song: {"id": "b1a2…", "titel": ≤ 40, "linie": Kennung aus Meine Songs, "tempo": 40–200, "start": 0–60 s (Takt 1),
       "einsaetze": [Takt, …] (1–16 Einsätze, Takt ab 0, 8.0.284: auf Viertel genau), "spass": bool,
       "datei": "<id>.<endung>", "groesse": Bytes, "zeit": ISO}

8.0.291: ``text`` = Liedtext für Karaoke (Strophen durch eine Leerzeile getrennt, je Einsatz eine Strophe; höchstens
TEXT_MAX Zeichen). Daraus rechnet karaoke_marken() die Zeitmarken je Zeile (gleichmäßig über die Länge der Linie).

8.1: ``stufen`` = bis zu drei eigene Bass-Linien zur Aufnahme, vom leichten Grundton bis zur Profi-Linie
(werkzeuge/yue_bass.py baut sie aus YuE2-Songs): [{"name": "🌱 Grundton", "linie": {"tempo", "teilung", "schritte"}}, …].
Dann braucht der Song keine Linie aus „Meine Songs“; jede Stufe ist eine eigene Linie mit der Kennung „bs-<song>-<nr>“ und
am Fernseher eine eigene Karte (Stufe 2 frei ab ⭐⭐ in Stufe 1 usw.). ``gruppe`` = Song-Familie (Spaß-Fassungen hängen an ihr).

8.0.285: ``spass`` = Spaß-Fassung (z. B. eine Stil-Variante wie NDH oder Soul). Sie läuft auf der Bühne ohne Sterne und ohne
Wertung, steht außerhalb der Freischalt-Reihe und ist frei, sobald das Kind den normalen Song mit derselben Linie kann (⭐⭐).

9.3: ``aus`` = von den Eltern ausgeschaltet (bleibt gespeichert, am Fernseher nirgends zu sehen). ``leicht`` = leichter Song mit leeren Saiten:
eigene Gruppe vorn auf der Bühne und eine eigene Freischalt-Reihe.
"""
import json
import os
import re
import secrets
import zipfile

from . import bass_linien as bass_linien_mod
from . import daten

ORDNER = "band-songs"
LISTE = "songs.json"
MAX_BYTES = 40 * 1024 * 1024
SONGS_MAX = 60                                          # 8.0.283: Extras-Paket (8) + eigene; 9.3: 60
TEMPO = (40, 200)
TEXT_MAX = 3000
STUFEN_MAX = 3
# Dateikopf -> (Endung, MIME); was Chromium ohne Zusatz-Codecs abspielt
ARTEN = ((b"OggS", "ogg", "audio/ogg"), (b"fLaC", "flac", "audio/flac"), (b"ID3", "mp3", "audio/mpeg"),
         (b"\xff\xfb", "mp3", "audio/mpeg"), (b"\xff\xf3", "mp3", "audio/mpeg"), (b"\xff\xf2", "mp3", "audio/mpeg"),
         (b"RIFF", "wav", "audio/wav"), (b"\x1aE\xdf\xa3", "webm", "audio/webm"))
MIME = {e: m for _, e, m in ARTEN}


def _ordner(wurzel):
    return os.path.join(wurzel, ORDNER)


def lade(wurzel):
    roh = daten.lies_json(os.path.join(_ordner(wurzel), LISTE), None)
    return roh.get("songs", []) if isinstance(roh, dict) else []


def _schreibe(wurzel, songs):
    os.makedirs(_ordner(wurzel), exist_ok=True)
    daten.schreibe_json(os.path.join(_ordner(wurzel), LISTE), {"songs": songs})


def art(kopf):
    for magie, endung, _ in ARTEN:
        if kopf.startswith(magie):
            if magie == b"RIFF" and kopf[8:12] != b"WAVE":
                continue
            return endung
    raise ValueError("Bitte eine Aufnahme als OGG, MP3, FLAC, WAV oder WebM (oder ein Band-Song-Paket als ZIP).")


def pruefe(angaben, linien_ids):
    """Prüft die Angaben zu einem Song und gibt sie bereinigt zurück (ValueError mit verständlichem Text)."""
    titel = " ".join(str(angaben.get("titel") or "").split())[:40]
    if not titel:
        raise ValueError("Bitte einen Titel eintragen.")
    stufen = _pruefe_stufen(angaben.get("stufen"), titel)
    linie = "" if stufen else str(angaben.get("linie") or "")
    if not stufen and linie not in linien_ids:
        raise ValueError("Bitte die Bass-Linie aus „Meine Songs“ wählen, die zur Aufnahme gehört.")
    gruppe = " ".join(str(angaben.get("gruppe") or "").split())[:40]
    try:
        tempo = round(float(angaben.get("tempo")), 2)
        start = round(float(angaben.get("start") or 0), 3)
    except (TypeError, ValueError):
        raise ValueError("Tempo und Start müssen Zahlen sein.") from None
    if not TEMPO[0] <= tempo <= TEMPO[1]:
        raise ValueError("Das Tempo muss zwischen %d und %d Schlägen pro Minute liegen." % TEMPO)
    if not 0 <= start <= 60:
        raise ValueError("Takt 1 muss in den ersten 60 Sekunden der Aufnahme beginnen.")
    roh = angaben.get("einsaetze")
    if isinstance(roh, str):
        roh = [t for t in re.split(r"[\s,;]+", roh) if t]
    try:
        # 8.0.284: auf den Viertel genau (16.25 = Takt 16, zweiter Schlag) - KI-Bands spielen Zwischenspiele nicht immer taktgenau
        viertel = {round(float(str(t).replace(",", ".")) * 4) / 4 for t in (roh or [])}
        einsaetze = sorted(int(t) if float(t).is_integer() else t for t in viertel)
    except (TypeError, ValueError):
        raise ValueError("Einsätze bitte als Taktzahlen, z. B. „4, 20, 36“.") from None
    if not einsaetze or len(einsaetze) > 16 or einsaetze[0] < 0 or einsaetze[-1] > 400:
        raise ValueError("Bitte 1 bis 16 Einsätze (Takte 0 bis 400) angeben.")
    ja = lambda w: w.strip().lower() in ("1", "true", "ja", "an", "on") if isinstance(w, str) else bool(w)  # noqa: E731
    spass = ja(angaben.get("spass"))
    text = "\n".join(z.rstrip() for z in str(angaben.get("text") or "").replace("\r\n", "\n").split("\n")).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)[:TEXT_MAX]
    aus = {"titel": titel, "linie": linie, "tempo": tempo, "start": start, "einsaetze": einsaetze, "spass": spass, "text": text}
    if stufen:
        aus["stufen"] = stufen
    if gruppe:
        aus["gruppe"] = gruppe
    aus.update({k: True for k in ("aus", "leicht") if ja(angaben.get(k))})
    return aus


def _pruefe_stufen(roh, titel):
    """8.1: eingebettete Linien je Stufe (bass_linien.pruefe - gleiche Regeln wie die Linien der Eltern)."""
    if not roh:
        return []
    if not isinstance(roh, list) or len(roh) > STUFEN_MAX:
        raise ValueError("Ein Band-Song hat höchstens %d Stufen." % STUFEN_MAX)
    aus = []
    for nr, st in enumerate(roh, 1):
        if not isinstance(st, dict):
            raise ValueError("Stufe %d ist ungültig." % nr)
        name = " ".join(str(st.get("name") or "Stufe %d" % nr).split())[:24]
        l = bass_linien_mod.pruefe(dict(st.get("linie") or {}, titel=titel, id=None))
        aus.append({"name": name, "linie": {"tempo": l["tempo"], "teilung": l["teilung"], "schritte": l["schritte"]}})
    return aus


def stufen_id(sid, nr):
    return "bs-%s-%d" % (sid, nr)


def stufen_linien(wurzel):
    """8.1: die eingebetteten Linien aller Band-Songs (für das Bass-Abenteuer und die Karaoke-Zeiten)."""
    aus = []
    for s in lade(wurzel):
        for nr, st in enumerate(s.get("stufen") or []):
            aus.append(dict(st["linie"], id=stufen_id(s["id"], nr), titel="%s · %s" % (s["titel"], st["name"]), band=True))
    return aus


def karaoke_marken(song, takte):
    """8.0.291: Liedtext + Zeitmarken für Karaoke. takte = Länge der Linie in Takten. Je Einsatz eine Strophe (fehlen
    Strophen, wird die letzte wiederholt); die Zeilen einer Strophe verteilen sich gleichmäßig über die Länge der Linie.
    Gibt (text, marken) zurück - text mit Leerzeile zwischen den Strophen, marken je gesungener Zeile in Sekunden."""
    strophen = [[z.strip() for z in s.split("\n") if z.strip()] for s in str(song.get("text") or "").split("\n\n")]
    strophen = [s for s in strophen if s]
    if not strophen or not song.get("einsaetze"):
        return "", None
    schlag = 60.0 / float(song["tempo"])
    zeilen, marken = [], []
    for i, einsatz in enumerate(song["einsaetze"]):
        s = strophen[min(i, len(strophen) - 1)]
        beginn = float(song.get("start", 0)) + float(einsatz) * 4 * schlag
        dauer = float(takte) * 4 * schlag
        if zeilen:
            zeilen.append("")
        for j, z in enumerate(s):
            zeilen.append(z)
            marken.append(round(beginn + dauer * j / len(s), 2))
    return "\n".join(zeilen), marken


def _kopiere(quelle, ziel):
    with open(ziel + ".neu", "wb") as aus:
        while True:
            stueck = quelle.read(1024 * 1024)
            if not stueck:
                break
            aus.write(stueck)


def _anlegen(wurzel, songs, angaben, linien_ids, jetzt, oeffne):
    """Ein Song: oeffne() liefert die Aufnahme als Datei-Objekt. Prüft erst, schreibt dann."""
    if len(songs) >= SONGS_MAX:
        raise ValueError("Höchstens %d Band-Songs – bitte erst einen löschen." % SONGS_MAX)
    song = pruefe(angaben, linien_ids)
    with oeffne() as quelle:
        endung = art(quelle.read(16))
    sid = "b" + secrets.token_hex(5)
    ziel = os.path.join(_ordner(wurzel), "%s.%s" % (sid, endung))
    with oeffne() as quelle:
        _kopiere(quelle, ziel)
    os.replace(ziel + ".neu", ziel)
    song.update(id=sid, datei=os.path.basename(ziel), groesse=os.path.getsize(ziel), zeit=jetzt.isoformat(timespec="seconds"))
    songs.append(song)
    return song


def speichern(wurzel, angaben, pfad, linien_ids, jetzt):
    """Neue Songs aus einer hochgeladenen Datei: eine Aufnahme (mit den Angaben) oder ein ZIP-Paket mit einem oder
    mehreren Songs (je Ordner song.json + Aufnahme, 8.0.283). Gibt die Liste der neuen Songs zurück."""
    songs = lade(wurzel)
    os.makedirs(_ordner(wurzel), exist_ok=True)
    with open(pfad, "rb") as f:
        kopf = f.read(16)
    neu = []
    if not kopf.startswith(b"PK"):
        neu.append(_anlegen(wurzel, songs, angaben, linien_ids, jetzt, lambda: open(pfad, "rb")))
    else:
        try:
            with zipfile.ZipFile(pfad) as z:
                namen = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n]
                infos = sorted(n for n in namen if os.path.basename(n) == "song.json")
                if not infos:
                    raise ValueError("Im Paket fehlt die Datei song.json.")
                eigene = {k: v for k, v in (angaben or {}).items() if v not in (None, "")} if len(infos) == 1 else {}
                for info in infos:
                    ordner = os.path.dirname(info)
                    paket = json.loads(z.read(info).decode("utf-8"))
                    audio = next((n for n in namen if os.path.dirname(n) == ordner and n != info
                                  and n.lower().endswith((".ogg", ".opus", ".mp3", ".flac", ".wav", ".webm"))
                                  and z.getinfo(n).file_size <= MAX_BYTES), None)
                    if not audio:
                        raise ValueError("Im Paket fehlt die Aufnahme zu %s." % (paket.get("titel") or ordner or "song.json"))
                    neu.append(_anlegen(wurzel, songs, {**paket, **eigene}, linien_ids, jetzt, lambda n=audio: z.open(n)))
        except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError):
            raise ValueError("Das Band-Song-Paket ist beschädigt.") from None
        except ValueError:
            for song in neu:                                  # alles oder nichts
                try:
                    os.remove(os.path.join(_ordner(wurzel), song["datei"]))
                except OSError:
                    pass
            raise
    _schreibe(wurzel, songs)
    return neu


def aendern(wurzel, sid, angaben, linien_ids):
    songs = lade(wurzel)
    song = next((s for s in songs if s.get("id") == sid), None)
    if not song:
        raise ValueError("Diesen Band-Song gibt es nicht mehr.")
    neu = pruefe({**song, **angaben}, linien_ids)
    for k in ("aus", "leicht"):
        song.pop(k, None)
    song.update(neu)
    _schreibe(wurzel, songs)
    return song


def schalten(wurzel, ids, an):
    """9.3: Songs am Fernseher zeigen oder weglassen. Gibt die Zahl der betroffenen Songs zurück."""
    if not isinstance(ids, list) or not isinstance(an, bool) or not all(isinstance(i, str) for i in ids):
        raise ValueError("Welche Songs?")
    songs = lade(wurzel)
    treffer = [s for s in songs if s.get("id") in ids]
    if not treffer:
        raise ValueError("Diesen Band-Song gibt es nicht mehr.")
    for s in treffer:
        s.pop("aus", None)
        if not an:
            s["aus"] = True
    _schreibe(wurzel, songs)
    return len(treffer)


def loeschen(wurzel, sid):
    songs = lade(wurzel)
    rest = [s for s in songs if s.get("id") != sid]
    for s in songs:
        if s.get("id") == sid:
            try:
                os.remove(os.path.join(_ordner(wurzel), os.path.basename(s.get("datei", ""))))
            except OSError:
                pass
    _schreibe(wurzel, rest)
    return len(rest) != len(songs)


def datei(wurzel, sid):
    """(Pfad, MIME) der Aufnahme oder None."""
    song = next((s for s in lade(wurzel) if s.get("id") == sid), None)
    if not song:
        return None
    pfad = os.path.join(_ordner(wurzel), os.path.basename(song.get("datei", "")))
    endung = pfad.rsplit(".", 1)[-1]
    return (pfad, MIME.get(endung, "application/octet-stream")) if os.path.isfile(pfad) else None


def fuer_tv(wurzel):
    """Je Song ein Eintrag; 8.1: Songs mit Stufen als ein Eintrag je Stufe (Stufe 0 behält die Kennung des Songs)."""
    aus = []
    for s in sorted((x for x in lade(wurzel) if not x.get("aus")), key=lambda x: not x.get("leicht")):      # leichte zuerst
        url = "/api/band-song-audio?id=%s&v=%s" % (s["id"], s.get("groesse", 0))
        stufen = s.get("stufen") or []
        if not stufen:
            aus.append({**s, "url": url})
            continue
        basis = {k: v for k, v in s.items() if k != "stufen"}
        for nr, st in enumerate(stufen):
            aus.append({**basis, "id": s["id"] if nr == 0 else "%ss%d" % (s["id"], nr), "song": s["id"], "linie": stufen_id(s["id"], nr),
                        "stufe": nr, "stufe_name": st["name"], "stufen": len(stufen), "gruppe": s.get("gruppe") or s["titel"], "url": url})
    return aus
