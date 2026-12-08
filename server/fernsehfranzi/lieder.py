"""8.0.129: Lied-Bastler - eigene Lieder aus Klängen bauen (Step-Sequencer am Fernseher).

Ablage im Datenordner ``lieder/``:
- ``lieder.json``: [{"id": "l1", "name", "tempo": 60..180, "spuren": [{"klang": "<Quelle>", "schritte": "x...x..."}], "zeit"}]
- ``aufnahmen/aN.wav`` + ``aufnahmen.json``: kurze Aufnahmen vom USB-Mikro am Fernseher (WAV, höchstens 4 s).

Klang-Quellen einer Spur:
- ``ein:<name>``  eingebaute Klänge (im Browser erzeugt: trommel, klatschen, hihat, bass, glocke, piep, …)
- ``auf:<id>``    eine Aufnahme
- ``smp:<pfad>``  ein Sample aus dem Klang-Ordner „Samples“ der Eltern (Pfad in der Freigabe, Unterordner = Kategorie)
"""
import json
import os
import re
import struct

SPUREN_MAX = 6
SCHRITTE = (8, 16, 32)
TEMPO = (60, 180)
LIEDER_MAX = 40
AUFNAHMEN_MAX = 40
AUFNAHME_MAX_BYTES = 600 * 1024
AUFNAHME_MAX_S = 4.5
ID_LIED = re.compile(r"^l[0-9]{1,4}$")
ID_AUF = re.compile(r"^a[0-9]{1,4}$")
EINGEBAUT = ("trommel", "klatschen", "hihat", "bass", "glocke", "piep", "tom", "rassel", "pups", "miau")
KLANG = re.compile(r"^(ein:(%s)|auf:a[0-9]{1,4}|smp:[^\x00-\x1f]{1,300})$" % "|".join(EINGEBAUT))


def _lies(pfad, vorgabe):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return vorgabe


def _schreibe(pfad, inhalt):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad + ".neu", "w", encoding="utf-8") as f:
        json.dump(inhalt, f, ensure_ascii=False, indent=1)
    os.replace(pfad + ".neu", pfad)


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


def aufnahme_speichern(ordner, daten, name, jetzt):
    if len(daten) > AUFNAHME_MAX_BYTES:
        raise ValueError("Die Aufnahme ist zu groß.")
    if wav_dauer(daten) > AUFNAHME_MAX_S:
        raise ValueError("Die Aufnahme ist zu lang (höchstens 4 Sekunden).")
    alle = aufnahmen(ordner)
    if len(alle) >= AUFNAHMEN_MAX:                              # die älteste geht, damit das Kind immer aufnehmen kann
        alt = alle.pop(0)
        try:
            os.remove(os.path.join(ordner, "aufnahmen", alt["id"] + ".wav"))
        except OSError:
            pass
    nr = max([int(x["id"][1:]) for x in _lies(os.path.join(ordner, "aufnahmen.json"), []) if isinstance(x, dict)
              and ID_AUF.match(str(x.get("id", "")))] + [0]) + 1
    aid = "a%d" % nr
    os.makedirs(os.path.join(ordner, "aufnahmen"), exist_ok=True)
    with open(os.path.join(ordner, "aufnahmen", aid + ".wav"), "wb") as f:
        f.write(daten)
    eintrag = {"id": aid, "name": str(name or "").strip()[:30] or "Aufnahme %d" % nr, "zeit": jetzt.isoformat(timespec="seconds")}
    alle.append(eintrag)
    _schreibe(os.path.join(ordner, "aufnahmen.json"), alle)
    return eintrag


def aufnahme_pfad(ordner, aid):
    if not ID_AUF.match(str(aid or "")) or not any(x["id"] == aid for x in aufnahmen(ordner)):
        return None
    return os.path.join(ordner, "aufnahmen", aid + ".wav")


def aufnahme_loeschen(ordner, aid):
    pfad = aufnahme_pfad(ordner, aid)
    if not pfad:
        raise ValueError("Diese Aufnahme gibt es nicht.")
    os.remove(pfad)
    _schreibe(os.path.join(ordner, "aufnahmen.json"), [x for x in aufnahmen(ordner) if x["id"] != aid])


def aufnahme_umbenennen(ordner, aid, name):
    alle = aufnahmen(ordner)
    e = next((x for x in alle if x["id"] == aid), None)
    if not e:
        raise ValueError("Diese Aufnahme gibt es nicht.")
    e["name"] = str(name or "").strip()[:30] or e["name"]
    _schreibe(os.path.join(ordner, "aufnahmen.json"), alle)
    return e

