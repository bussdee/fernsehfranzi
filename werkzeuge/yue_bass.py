#!/usr/bin/env python3
"""Band-Songs mit drei Bass-Stufen aus YuE2-Ausgaben bauen (für die Bass-Bühne und Karaoke).

    python3 werkzeuge/yue_bass.py "<Ordner mit Songs>" [--einzeln] [--haupt Ordnername] [--ziel ZIP] [--proben ORDNER]

Erwartet je Song einen Ordner (Name = Titel), darin je Fassung einen YuE2-Ausgabe-Ordner mit audio.flac, score.abc,
request.json (Liedtext, Stil). Beispiel: „Du bist gut genug/20261221-180314-Dbgg/…“.
9.3.2: Bei nur einer Fassung dürfen die Dateien auch direkt im Song-Ordner liegen. --einzeln schreibt je Song ein ZIP
(.local/band-songs/einzeln/). 4/4 und 2/4 gehen; andere Taktarten nicht.

Ablauf je Fassung:
  1. score.abc lesen: Takt, Tempo, Tonart, Liedteile (% intro/verse/chorus …) mit ihrer Länge in Takten, Gesangsmelodie.
  2. Aufnahme: Tempo und Schlagbeginn aus den Anschlägen (wie band_song_yue), dann den Takt 0 der Partitur in der
     Aufnahme finden (Gesangsmelodie der Partitur gegen das Klangbild je Schlag).
  3. Grundton je Takt aus dem Tiefen-Bereich (35–260 Hz) der Aufnahme, nur Töne der Tonart (I, ii, iii, IV, V, vi bzw. in
     Moll i, III, iv, v, VI, VII); wechselt der Ton in der Taktmitte deutlich, zählt auch die zweite Hälfte.
     Für den Refrain (meist wiederholter Teil) werden alle Wiederholungen zusammengezählt - das macht die Linie sicher.
  4. Drei Linien für den Refrain:
       🌱 Grundton   ein Ton je Takt (bzw. halbem Takt), Viertel-Raster
       🎸 Groove     Viertel auf dem Grundton
       🔥 Profi      Achtel: Grundton, Quinte, Oktave und ein Durchgangston zum nächsten Grundton
     Griffe tief am Hals (Bund 0–7, leere Saiten bevorzugt), Quinte und Oktave nahe am Grundton.
  5. song.json: Titel, Tempo, Takt 0 (Sekunden), Einsätze (jeder Refrain), Stufen, Gruppe, Liedtext des Refrains (Karaoke).
     Hauptfassung: alle drei Stufen. Weitere Fassungen: Spaß-Fassung (Stil im Titel) mit der Groove-Linie.
  6. Hörprobe je Song (--proben): erster Refrain der Aufnahme mit der Groove-Linie als Sinus-Bass darüber - zum Nachhören.

Die Liedtexte gehören den Urhebern: das Paket bleibt in .local/ (Familien-Paket), nie im Repository.
Braucht numpy/scipy (Entwicklungsrechner) und ffmpeg.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))

from band_song_yue import chroma_je_schlag, lade_wav, tempo_und_start  # noqa: E402
from fernsehfranzi import bass_linien  # noqa: E402

NAMEN = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
STAMM = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SAITE_MIDI = {"E": 28, "A": 33, "D": 38, "G": 43}
DUR, MOLL = [0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10]
STUFEN_NAMEN = ("🌱 Grundton", "🎸 Groove", "🔥 Profi-Linie")
TAKTE_MAX = 8
REFRAIN = ("chorus", "hook", "refrain")
STILE = [("shanty", "Shanty"), ("blues", "Blues"), ("neue deutsche härte", "NDH"), ("hip-hop", "Hip-Hop"), ("hip hop", "Hip-Hop"),
         ("electronicore", "Electronicore"), ("nu metal", "Nu Metal"), ("rap metal", "Rap Metal"), ("power metal", "Heavy Metal"),
         ("heavy metal", "Heavy Metal"), ("funk", "Funk & Soul"), ("soul", "Funk & Soul"), ("country", "Country Rock"),
         ("punk", "Punk"), ("pop", "Pop"), ("rock", "Rock"), ("metal", "Metal")]


# ------------------------------------------------------------------ 1. Partitur
def tonart(k):
    """„G“, „Gm“, „F#m“, „Bb“ -> (Grundton 0–11, moll?)."""
    m = re.match(r"\s*([A-Ga-g])([#b]?)(m|min|minor)?", k)
    if not m:
        raise ValueError("Tonart unbekannt: %s" % k)
    pc = (STAMM[m.group(1).upper()] + {"#": 1, "b": -1, "": 0}[m.group(2)]) % 12
    return pc, bool(m.group(3))


def vorzeichen(grund, moll):
    """Tonart -> {Stammton: Versetzung} (Kreuze/Bs der Tonart)."""
    dur = (grund + 3) % 12 if moll else grund
    kreuze = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: 7}
    bs = {5: 1, 10: 2, 3: 3, 8: 4, 1: 5, 6: 6}
    if dur in kreuze and kreuze[dur] <= 6:
        return {t: 1 for t in "FCGDAEB"[:kreuze[dur]]}
    return {t: -1 for t in "BEADGCF"[:bs.get(dur, 0)]}


TOKEN = re.compile(r'"([^"]*)"|([_^=]*)([A-Ga-gzx])([,\']*)(\d*)(/?)(\d*)')


def akkord_grund(name):
    """„Bbm“, „F7“, „Gb/Db“, „C#dim“ -> Grundton 0–11 (oder None)."""
    m = re.match(r"\s*([A-G])([#b]?)", name)
    return None if not m else (STAMM[m.group(1)] + {"#": 1, "b": -1, "": 0}[m.group(2)]) % 12


def lies_abc(text):
    """Partitur -> {tempo, grund, moll, einheit, teile: [(name, ab_takt, takte)], takte: [{gesang, ins, akkorde, grund, moll}]}.
    gesang/ins: [(pc|None, midi|None, dauer_in_L)]; akkorde: [(position_in_L, pc)]; Tonart je Takt (sie kann wechseln)."""
    kopf = {}
    for k, v in re.findall(r"^([MLQ]):(.*)$", text, re.M):
        kopf.setdefault(k, v.strip())
    halbe = kopf.get("M", "4/4") == "2/4"
    if not halbe and kopf.get("M", "4/4") not in ("4/4", "C"):
        raise ValueError("Nur 4/4- und 2/4-Takt (Partitur hat %s)." % kopf.get("M"))
    einheit = int(kopf.get("L", "1/8").split("/")[1])
    tempo = int(re.search(r"=(\d+)", kopf.get("Q", "1/4=120")).group(1))
    k0 = re.search(r"^K:(.*)$", text, re.M)
    start_tonart = tonart(k0.group(1) if k0 else "C")
    teile, stimme = [], None
    tonart_von = {"Vocal": start_tonart, "Ins": start_tonart}
    takte = {"Vocal": [], "Ins": []}
    zaehler = {"Vocal": 0, "Ins": 0}
    for zeile in text.splitlines():
        z = zeile.strip()
        if z.startswith("%"):
            teile.append([z[1:].strip().lower(), len(takte["Vocal"])])
            continue
        if z.startswith("V:"):
            stimme = z[2:].split()[0]
            continue
        if z.startswith("K:"):
            if stimme in tonart_von:
                tonart_von[stimme] = tonart(z[2:])
            elif takte["Vocal"] == [] and stimme is None:
                pass
            continue
        if not z or re.match(r"^[A-Za-z]:", z) or stimme not in takte:
            continue
        grund, moll = tonart_von[stimme]
        vz = vorzeichen(grund, moll)
        for stueck in [x for x in z.split("|") if x.strip()]:
            st = stueck.strip()
            if re.fullmatch(r"Z\d*", st):
                for _ in range(int(st[1:] or 1)):
                    takte[stimme].append({"noten": [], "akkorde": [], "grund": grund, "moll": moll})
                continue
            takt = {"noten": [], "akkorde": [], "grund": grund, "moll": moll}
            pos, gebunden = 0.0, {}
            for m in TOKEN.finditer(st):
                akk, vor, buchstabe, okt, zahl, schraeg, nenner = m.groups()
                if akk is not None:
                    pc = akkord_grund(akk)
                    if pc is not None:
                        takt["akkorde"].append((pos, pc))
                        takt.setdefault("namen", []).append(akk)
                    continue
                dauer = (int(zahl) if zahl else 1) / ((int(nenner) if nenner else 2) if schraeg else 1)
                if buchstabe in "zx":
                    takt["noten"].append((None, None, dauer))
                else:
                    gross = buchstabe.upper()
                    if "=" in vor:
                        vers = 0
                    elif vor:
                        vers = vor.count("^") - vor.count("_")
                    else:
                        vers = gebunden.get(gross, vz.get(gross, 0))
                    if vor:
                        gebunden[gross] = vers               # Versetzung gilt bis zum Taktende
                    midi = 60 + STAMM[gross] + vers + (12 if buchstabe.islower() else 0) + 12 * (okt.count("'") - okt.count(","))
                    takt["noten"].append((midi % 12, midi, dauer))
                pos += dauer
            takte[stimme].append(takt)
            zaehler[stimme] += 1
    if halbe:
        takte, teile = zwei_zu_vier(takte, teile, einheit)
    n = len(takte["Vocal"])
    leer = {"noten": [], "akkorde": [], "grund": start_tonart[0], "moll": start_tonart[1]}
    aus = []
    for i in range(n):
        v = takte["Vocal"][i]
        ins = takte["Ins"][i] if i < len(takte["Ins"]) else leer
        aus.append({"gesang": v["noten"], "ins": ins["noten"], "akkorde": v["akkorde"] or ins["akkorde"],
                    "akkord_namen": v.get("namen") or ins.get("namen") or [], "grund": v["grund"], "moll": v["moll"]})
    namen = [[nm, ab] for nm, ab in teile if nm]
    t = [(nm, ab, (namen[i + 1][1] if i + 1 < len(namen) else n) - ab) for i, (nm, ab) in enumerate(namen)]
    return {"tempo": tempo, "grund": start_tonart[0], "moll": start_tonart[1], "teile": [x for x in t if x[2] > 0], "takte": aus, "einheit": einheit}


def zwei_zu_vier(takte, teile, einheit):
    """9.3.2: 2/4-Partitur -> je zwei Takte ergeben einen 4/4-Takt (die Bass-Bühne rechnet in 4/4). Beginnen die meisten
    Liedteile auf einem ungeraden Takt, fällt der erste Takt weg, damit Strophe und Refrain auf einem Taktanfang liegen."""
    anfaenge = [ab for _, ab in teile if ab]
    weg = 1 if sum(ab % 2 for ab in anfaenge) * 2 > len(anfaenge) else 0
    halb = einheit / 2

    def paar(a, b):
        voll = sum(d for _, _, d in a["noten"])
        noten = a["noten"] + ([(None, None, halb - voll)] if voll < halb else []) + b["noten"]
        aus = dict(a, noten=noten if any(pc is not None for pc, _, _ in noten) else [],
                   akkorde=a["akkorde"] + [(pos + halb, pc) for pos, pc in b["akkorde"]])
        namen = a.get("namen", []) + b.get("namen", [])
        return dict(aus, namen=namen) if namen else aus
    neu = {}
    for stimme, liste in takte.items():
        rest = liste[weg:]
        if len(rest) % 2:
            rest = rest + [dict(rest[-1], noten=[], akkorde=[], namen=[])]
        neu[stimme] = [paar(rest[i], rest[i + 1]) for i in range(0, len(rest), 2)]
    return neu, [[nm, max(0, ab - weg) // 2] for nm, ab in teile]


def akkord_basstoene(p):
    """Je Takt die Töne, die ein Bass zu den Akkorden spielen darf (Grundton und Basston eines Slash-Akkords wie „Gb/Db“)."""
    aus, zuletzt = [], set()
    for t in p["takte"]:
        toene = set()
        for _, pc in t["akkorde"]:
            toene.add(pc)
        for name in t.get("akkord_namen", []):
            if "/" in name:
                b = akkord_grund(name.split("/", 1)[1])
                if b is not None:
                    toene.add(b)
        toene = toene or zuletzt
        aus.append(toene)
        zuletzt = toene
    return aus


def akkord_paare(p):
    """Grundton je Takthälfte aus den Akkordsymbolen (ein Akkord gilt, bis der nächste kommt). None, wenn die Partitur keine hat."""
    if not any(t["akkorde"] for t in p["takte"]):
        return None
    halb = p["einheit"] / 2
    aus, zuletzt = [], None
    for t in p["takte"]:
        h = [None, None]
        for pos, pc in t["akkorde"]:
            k = 0 if pos < halb else 1
            if h[k] is None:
                h[k] = pc
        erste = h[0] if h[0] is not None else zuletzt
        zweite = h[1] if h[1] is not None else erste
        if erste is None:
            erste = zweite = t["grund"]
        aus.append((erste, zweite))
        zuletzt = zweite
    return aus


def melodie_je_schlag(p, stimme="gesang"):
    """Ton je Viertel (pc oder None) über die ganze Partitur."""
    pro_schlag = p["einheit"] / 4
    aus = []
    for takt in p["takte"]:
        schlaege = [None] * 4
        pos = 0.0
        for pc, _, dauer in takt[stimme]:
            s = int(pos // pro_schlag)
            if pc is not None and s < 4 and schlaege[s] is None:
                schlaege[s] = pc
            pos += dauer
        aus.extend(schlaege)
    return aus


def riff_achtel(p, takt):
    """Ins-Stimme eines Taktes auf Achtel-Raster: [midi|None] × 8 (None, wenn die Stimme in dem Takt schweigt)."""
    noten = p["takte"][takt]["ins"]
    if not any(pc is not None for pc, _, _ in noten):
        return None
    achtel = p["einheit"] / 8
    aus, pos = [None] * 8, 0.0
    for _, midi, dauer in noten:
        k = int(round(pos / achtel))
        if midi is not None and k < 8 and (pos / achtel) - k < 0.26:
            aus[k] = midi
        pos += dauer
    return aus


# ------------------------------------------------------------------ 2. Aufnahme
_SPEKTRUM = {}


def harmonisch(sr, x):
    """Spektrogramm ohne Schlagzeug (harmonisch/perkussiv getrennt über Medianfilter), fein genug für Bass-Töne."""
    # Die Aufnahme selbst merken, nicht id(x): Python vergibt die Adresse beim nächsten Song neu, dann gälte das Klangbild des vorigen.
    if _SPEKTRUM.get("x") is not x or _SPEKTRUM.get("sr") != sr:
        from scipy.ndimage import median_filter
        import scipy.signal as sg
        n, hop = 8192, 1024
        f, t, Z = sg.stft(x, sr, nperseg=n, noverlap=n - hop)
        m = (f > 30) & (f < 420)
        S = np.abs(Z[m])
        H = median_filter(S, size=(1, 17))
        P = median_filter(S, size=(9, 1))
        _SPEKTRUM.clear()
        _SPEKTRUM.update(x=x, sr=sr, bild=(f[m], t, S * (H ** 2 / (H ** 2 + P ** 2 + 1e-12))))
    return _SPEKTRUM["bild"]


def bass_salienz(sr, x, bpm, start, schlaege):
    """Je Schlag: Gewicht je Bass-Ton (MIDI 28–55, also E1 bis G3) aus Grundton + Obertönen im schlagzeugfreien Spektrum."""
    f, t, S = harmonisch(sr, x)
    p = 60 / bpm
    toene = np.arange(28, 56)
    hz = 440 * 2 ** ((toene - 69) / 12)
    bins = [[int(np.argmin(np.abs(f - h * k))) for k in (1, 2, 3)] for h in hz]
    aus = np.zeros((schlaege, len(toene)))
    for i in range(schlaege):
        a, b = start + i * p + 0.12 * p, start + (i + 1) * p - 0.05 * p
        j = (t >= a) & (t < b)
        if not j.any():
            continue
        spek = np.sqrt(S[:, j].mean(1))
        for k, (b1, b2, b3) in enumerate(bins):
            aus[i, k] = spek[b1] + 0.5 * spek[b2] + 0.33 * spek[b3]
        aus[i] -= aus[i].min()
    return aus


def chroma_tief(sr, x, bpm, start, schlaege):
    """Bass-Gewicht je Tonklasse und Schlag (aus bass_salienz, Oktaven zusammengelegt)."""
    sal = bass_salienz(sr, x, bpm, start, schlaege)
    aus = np.zeros((schlaege, 12))
    for k in range(sal.shape[1]):
        aus[:, (28 + k) % 12] += sal[:, k] ** 2
    return aus


VORLAUF_SCHLAEGE = 64          # YuE2 setzt gern ein paar Takte Vorspiel vor Takt 0 der Partitur


def takt_null(sr, x, bpm, phase, melodie, basstoene):
    """Wo liegt Takt 0 der Partitur? Kandidaten: Schlagbeginn + k Schläge (bis 16 Takte Vorlauf).
    Mit Akkorden: Anteil der Takte, deren gemessener Basston zu den Akkorden passt (sicher, auch bei Rap ohne Melodie).
    Ohne: Gesangsmelodie gegen das Klangbild über 150 Hz. -> (Sekunden, Wertung)"""
    p = 60 / bpm
    kmin = -min(4, int(phase // p))
    basis = phase + kmin * p
    beste = (-1.0, phase)
    if basstoene and any(basstoene):
        T = chroma_tief(sr, x, bpm, basis, int((len(x) / sr - basis) / p))
        for k in range(kmin, VORLAUF_SCHLAEGE):
            j = k - kmin
            n = min(len(basstoene), (len(T) - j) // 4)
            if n < 8:
                break
            gemessen = [int(np.argmax(T[j + 4 * i:j + 4 * i + 2].sum(0))) for i in range(n)]
            wert = float(np.mean([g in b for g, b in zip(gemessen, basstoene[:n]) if b]))
            if wert > beste[0] + 1e-9:
                beste = (wert, basis + j * p)
        return beste[1], beste[0]
    C = chroma_je_schlag(sr, x, bpm, basis)
    gesungen = [(i, pc) for i, pc in enumerate(melodie) if pc is not None]
    for k in range(kmin, VORLAUF_SCHLAEGE):
        j = k - kmin
        m = [C[j + i, pc] for i, pc in gesungen if j + i < len(C)]
        if len(m) < len(gesungen) * 0.8:
            break
        if np.mean(m) > beste[0]:
            beste = (float(np.mean(m)), basis + j * p)
    return beste[1], beste[0]


# ------------------------------------------------------------------ 3. Grundtöne
def grundtoene(energie_takt, grund, moll):
    """energie_takt: [4 Schläge × 12] (über alle Wiederholungen summiert) -> ((pc erste Hälfte, pc zweite Hälfte), Anteil 0–1).
    Leitertöne der Tonart; ein leiterfremder Ton nur, wenn er klar vorn liegt (Ausweichung, geliehener Akkord)."""
    leiter = {(grund + s) % 12 for s in (MOLL if moll else DUR)}

    def bester(e):
        drin = max((e[pc], pc) for pc in leiter)
        fremd = max((e[pc], pc) for pc in range(12) if pc not in leiter)
        return fremd[1] if fremd[0] > 1.5 * drin[0] else drin[1]
    erste, zweite = energie_takt[:2].sum(0), energie_takt[2:].sum(0)
    a, b = bester(erste), bester(zweite)
    if b != a and zweite[b] < 1.35 * zweite[a]:
        b = a
    ganz = energie_takt.sum(0)
    return (a, b), float((erste[a] + zweite[b]) / (ganz.sum() + 1e-12))


# ------------------------------------------------------------------ 4. Linien
def lagen(midi):
    return [(s, midi - o) for s, o in SAITE_MIDI.items() if 0 <= midi - o <= 12]


def grundton_lage(pc):
    """Tiefe Lage für den Grundton: leere Saite, wenn es eine ist, sonst kleinster Bund auf E oder A."""
    for s in ("E", "A", "D", "G"):
        if (SAITE_MIDI[s] % 12) == pc:
            return s, 0
    beste = min(((f, s) for s in ("E", "A") for f in range(1, 8) if (SAITE_MIDI[s] + f) % 12 == pc))
    return beste[1], beste[0]


def nah(midi, anker):
    """Lage für einen Ton nahe am Bund des Grundtons."""
    l = lagen(midi)
    if not l:
        return None
    return min(l, key=lambda sf: (abs(sf[1] - anker[1]), list(SAITE_MIDI).index(sf[0])))


def riff_griffe(riff, anker):
    """Riff (midi je Achtel) in die Bass-Lage legen: Oktave so, dass der erste Ton beim Grundton liegt, jeder Ton nah am Bund."""
    erster = next(m for m in riff if m is not None)
    ziel = SAITE_MIDI[anker[0]] + anker[1]
    schub = 12 * round((ziel - erster) / 12)
    aus = []
    for m in riff:
        if m is None:
            aus.append(None)
            continue
        t = m + schub
        while t < 28:
            t += 12
        while t > 43 + 7:
            t -= 12
        g = nah(t, anker)
        aus.append(list(g) if g else None)
    return aus


def linien(paare, tempo, riffs=None):
    """paare: [(pc1, pc2)] je Takt -> die drei Linien (bass_linien-Format). riffs: Ins-Stimme je Takt (Achtel) - dann ist
    die Profi-Linie der Riff der Partitur."""
    grund, groove, profi = [], [], []
    for i, (p1, p2) in enumerate(paare):
        r1, r2 = grundton_lage(p1), grundton_lage(p2)
        m1, m2 = SAITE_MIDI[r1[0]] + r1[1], SAITE_MIDI[r2[0]] + r2[1]
        naechster = grundton_lage(paare[(i + 1) % len(paare)][0])
        m_next = SAITE_MIDI[naechster[0]] + naechster[1]
        grund += [list(r1), None, list(r2), None] if p1 != p2 else [list(r1), None, None, None]
        groove += [list(r1), list(r1), list(r2), list(r2)]
        q1, o1 = nah(m1 + 7, r1), nah(m1 + 12, r1)
        q2 = nah(m2 + 7, r2)
        weg = nah(m_next - 1 if m_next - 1 >= 28 else m_next + 1, naechster) or list(r2)
        if riffs:
            profi += riff_griffe(riffs[i], r1)
        elif p1 == p2:
            profi += [list(r1), None, list(r1), list(q1 or r1), list(o1 or r1), None, list(q1 or r1), list(weg)]
        else:
            profi += [list(r1), None, list(r1), list(q1 or r1), list(r2), None, list(q2 or r2), list(weg)]
    t = max(bass_linien.TEMPO[0], min(bass_linien.TEMPO[1], int(round(tempo))))
    roh = [{"tempo": t, "teilung": 1, "schritte": grund}, {"tempo": t, "teilung": 1, "schritte": groove},
           {"tempo": t, "teilung": 2, "schritte": profi}]
    for l in roh:                                     # dieselben Regeln wie am Fernseher
        bass_linien.pruefe(dict(l, titel="Probe", id=None))
    return roh


# ------------------------------------------------------------------ 5. Text, Stil
def stil(request):
    s = (request.get("style") or "").lower()
    funde = [(s.find(k), name) for k, name in STILE if k in s]
    return min(funde)[1] if funde else "Version"


# ------------------------------------------------------------------ Muster und Liedtext
def muster_suchen(gleich, n, teile, laengen=(8, 4)):
    """Häufigstes wiederkehrendes Stück (Länge 8, sonst 4 Takte) unter den ersten n Takten. gleich(i, j, L) sagt, ob die
    Stücke ab Takt i und j gleich klingen. Refrain zählt bei Gleichstand mehr. -> (L, [Anfänge]) ohne Überlappung."""
    refrain = {t for nm, ab, la in teile if any(w in nm for w in REFRAIN) for t in range(ab, ab + la)}
    phrase = {t for nm, ab, la in teile for t in range(ab, ab + la, 4)}       # Phrasenanfänge (alle 4 Takte ab Teilbeginn)
    best = None
    for L in laengen:
        for i in range(0, n - L + 1):
            anf, frei = [], 0
            for j in range(i, n - L + 1):
                if j >= frei and gleich(i, j, L):
                    anf.append(j)
                    frei = j + L
            anf = anf[:16]
            wert = (len(anf) * L + 2 * sum(a in phrase for a in anf) + 0.5 * sum(a in refrain for a in anf), -i)
            if len(anf) >= 2 and (best is None or wert > best[0]):
                best = (wert, L, anf)
    if best:
        return best[1], best[2]
    L = min(laengen[0], n)
    start = next((ab for nm, ab, la in teile if any(w in nm for w in REFRAIN) and ab + L <= n), 0)
    return L, [start]


TEIL_GLEICH = {"part": "verse", "strophe": "verse", "vers": "verse", "rap": "verse", "parta": "verse", "partb": "verse",
               "intro": "intro", "outro": "outro", "bridge": "bridge", "bruecke": "bridge"}


def teil_art(nm):
    """8.0.313: Art eines Liedteils aus Liedtext („[Intro: Male]“, „[Part 2]“, „[Hook: Male & Female]“) oder Partitur
    („% verse“) - nur der Teil vor dem Doppelpunkt, ohne Ziffern; Hook/Chorus/Refrain = refrain, Part/Strophe = verse."""
    nm = str(nm).split(":")[0].strip().lower()
    if any(w in nm for w in REFRAIN):
        return "refrain"
    nm = re.sub(r"[^a-z]", "", nm)
    return TEIL_GLEICH.get(nm, nm)


def liedtext_bloecke(lyrics, teile, einsaetze, L):
    """Je Einsatz die Zeilen, die in diesen Takten gesungen werden: Textteile ([Verse], [Chorus] …) der Reihe nach auf die
    Liedteile der Partitur mit demselben Namen verteilen, die Zeilen gleichmäßig über die Takte des Teils."""
    roh = re.split(r"^\[([^\]]+)\]\s*$", lyrics or "", flags=re.M)
    text = [(roh[i].strip().lower(), [re.sub(r"\s*\([^)]*\)\s*$", "", z).strip() for z in roh[i + 1].splitlines()])
            for i in range(1, len(roh), 2)]
    text = [(nm, [z for z in zl if z]) for nm, zl in text]
    art = teil_art
    zeilen_an = []                                                     # (takt, zeile)
    t = 0
    for i, (nm, ab, la) in enumerate(teile):
        # 8.0.313: Textteile, deren Art in der restlichen Partitur gar nicht mehr vorkommt, überspringen - sonst blieb
        # alles hängen („[Intro: Male]“ vor einer Partitur ohne passendes Intro) und jeder Einsatz zeigte nur „♪ ♪ ♪“
        rest = {art(n) for n, _, _ in teile[i:]}
        while t < len(text) and art(text[t][0]) not in rest:
            t += 1
        zl = []
        while t < len(text) and art(text[t][0]) == art(nm):              # gleichnamige Textteile hintereinander gehören zusammen
            zl += text[t][1]
            t += 1
        for k, z in enumerate(zl):
            zeilen_an.append((ab + la * k / len(zl), z))
    if not zeilen_an and teile:                                        # gar nichts passt: alle Zeilen gleichmäßig über das Lied
        alle = [z for _, zl in text for z in zl]
        ab0, ende = teile[0][1], teile[-1][1] + teile[-1][2]
        zeilen_an = [(ab0 + (ende - ab0) * k / len(alle), z) for k, z in enumerate(alle)] if alle else []
    bloecke = []
    for e in einsaetze:
        zl = [z for takt, z in zeilen_an if e - 0.25 <= takt < e + L - 0.25]
        bloecke.append("\n".join(zl) if zl else "♪ ♪ ♪")
    return "\n\n".join(bloecke)[:3000]


# ------------------------------------------------------------------ Ablauf je Fassung
def fassung(ordner, arbeit):
    with open(os.path.join(ordner, "score.abc"), encoding="utf-8") as f:
        p = lies_abc(f.read())
    with open(os.path.join(ordner, "request.json"), encoding="utf-8") as f:
        req = json.load(f)
    sr, x = lade_wav(os.path.join(ordner, "audio.flac"), arbeit)
    bpm, phase = tempo_und_start(sr, x, p["tempo"])
    basstoene = akkord_basstoene(p) if any(t["akkorde"] for t in p["takte"]) else None
    start, sicher = takt_null(sr, x, bpm, phase, melodie_je_schlag(p), basstoene)
    takt_s = 4 * 60 / bpm
    n = min(len(p["takte"]), int((len(x) / sr - start) / takt_s))      # nur Takte, die in der Aufnahme ganz drin sind
    T = chroma_tief(sr, x, bpm, start, n * 4)
    T = T / (T.sum(1, keepdims=True) + 1e-12)
    folge = [int(np.argmax(T[4 * i:4 * i + 2].sum(0))) for i in range(n)]   # gemessener Basston je Takt (erste Hälfte)

    def gleich(i, j, L):
        return sum(folge[i + t] == folge[j + t] for t in range(L)) >= (L - 1 if L >= 8 else L)
    L, einsaetze = muster_suchen(gleich, n, p["teile"])
    summe = np.zeros((L, 4, 12))
    for e in einsaetze:                                                 # alle Wiederholungen zusammen
        for j in range(L):
            summe[j] += T[(e + j) * 4:(e + j) * 4 + 4]
    paare, anteil = zip(*[grundtoene(summe[j], p["takte"][einsaetze[0] + j]["grund"], p["takte"][einsaetze[0] + j]["moll"])
                          for j in range(L)])
    treffer = np.mean([folge[e + j] == paare[j][0] for e in einsaetze for j in range(L)])   # wie gleich die Wiederholungen sind
    e0 = einsaetze[0]
    riffs = [riff_achtel(p, e0 + j) for j in range(L)]
    passt_riff = all(riffs) and all(next(m for m in r if m is not None) % 12 == paare[j][0] for j, r in enumerate(riffs))
    return {"bpm": round(float(bpm), 2), "start": round(float(start), 3), "sicher": round(sicher, 3), "einsaetze": einsaetze,
            "paare": list(paare), "passung": round(float(np.mean(anteil)), 3), "treffer": round(float(treffer), 3),
            "quelle": "Akkorde+Messung" if basstoene else "Messung",
            "linien": linien(list(paare), bpm, riffs if passt_riff else None), "riff": passt_riff,
            "text": liedtext_bloecke(req.get("lyrics"), p["teile"], einsaetze, L), "stil": stil(req),
            "tonart": NAMEN[p["takte"][e0]["grund"]] + ("m" if p["takte"][e0]["moll"] else ""), "laenge": L, "sr": sr, "x": x}


def als_ogg(quelle, ziel):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", quelle, "-ac", "2", "-c:a", "libopus", "-b:a", "128k", ziel], check=True)


def hoerprobe(f, ziel):
    """Erster Refrain mit der Groove-Linie als Sinus-Bass (zum Nachhören, ob die Grundtöne passen)."""
    sr, x = f["sr"], f["x"]
    schlag = 60 / f["bpm"]
    a = f["start"] + f["einsaetze"][0] * 4 * schlag
    b = a + f["laenge"] * 4 * schlag
    stueck = x[int(a * sr):int(b * sr)].copy()
    if len(stueck) < sr:
        return
    bass = np.zeros_like(stueck)
    for i, s in enumerate(f["linien"][1]["schritte"]):
        if not s:
            continue
        hz = 440 * 2 ** ((SAITE_MIDI[s[0]] + s[1] + 12 - 69) / 12)        # eine Oktave höher, damit man es hört
        t0, n = int(i * schlag * sr), int(schlag * sr * 0.9)
        t = np.arange(n) / sr
        ton = np.sin(2 * np.pi * hz * t) * np.exp(-t * 3)
        bass[t0:t0 + n] += ton[:max(0, len(bass) - t0)]
    mix = 0.7 * stueck / (np.abs(stueck).max() + 1e-9) + 0.45 * bass
    wav = ziel + ".wav"
    import scipy.io.wavfile as wavfile
    wavfile.write(wav, sr, (mix / max(1.0, np.abs(mix).max()) * 32000).astype(np.int16))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "libopus", "-b:a", "96k", ziel], check=True)
    os.remove(wav)


def song(ordner_song, haupt=None, proben=None, arbeit=None):
    """Alle Fassungen eines Songs -> [(ordnername, song.json, audio)], Bericht. Hauptfassung (drei Stufen): --haupt, sonst die
    am sichersten vermessene; die anderen werden Spaß-Fassungen mit der Groove-Linie."""
    titel = os.path.basename(ordner_song.rstrip("/"))[:40]
    fassungen = sorted(d for d in glob.glob(os.path.join(ordner_song, "*")) if os.path.isfile(os.path.join(d, "score.abc")))
    if os.path.isfile(os.path.join(ordner_song, "score.abc")):           # 9.3.2: der YuE2-Ordner selbst, nur in den Titel umbenannt
        fassungen.insert(0, ordner_song)
    gemessen = []
    for d in fassungen:
        f = fassung(d, arbeit)
        gemessen.append((d, f))
        print("  · %-40s %s" % (os.path.basename(d), f["stil"]), flush=True)
    if not gemessen:
        return [], []
    guete = lambda df: df[1]["treffer"] + df[1]["passung"]  # noqa: E731
    beste = max(gemessen, key=guete)
    grund = [df for df in gemessen if not re.search(r"_[A-Za-z]+$", os.path.basename(df[0]))]
    wahl = next((d for d, _ in gemessen if os.path.basename(d) == haupt), None) or \
        (grund[0][0] if len(grund) == 1 and guete(grund[0]) >= guete(beste) - 0.1 else beste[0])
    gemessen.sort(key=lambda df: df[0] != wahl)
    aus, bericht, namen = [], [], set()
    for d, f in gemessen:
        ist_haupt = d == wahl
        name, nr = f["stil"], 2
        while not ist_haupt and name in namen:
            name, nr = "%s %d" % (f["stil"], nr), nr + 1
        namen.add(name)
        stufen = [{"name": STUFEN_NAMEN[i], "linie": f["linien"][i]} for i in range(3)] if ist_haupt \
            else [{"name": STUFEN_NAMEN[1], "linie": f["linien"][1]}]
        daten = {"titel": titel if ist_haupt else ("%s (%s)" % (titel, name))[:40], "tempo": f["bpm"], "start": f["start"],
                 "einsaetze": f["einsaetze"], "stufen": stufen, "gruppe": titel, "spass": not ist_haupt, "text": f["text"]}
        aus.append((os.path.basename(d), daten, os.path.join(d, "audio.flac")))
        bericht.append({"fassung": os.path.basename(d), "haupt": ist_haupt, "stil": f["stil"], "tonart": f["tonart"], "tempo": f["bpm"],
                        "start": f["start"], "sicher": f["sicher"], "einsaetze": f["einsaetze"], "passung": f["passung"],
                        "quelle": f["quelle"], "riff": f["riff"], "takte": f["laenge"], "treffer": f["treffer"],
                        "grundtoene": " ".join(NAMEN[a] if a == b else "%s/%s" % (NAMEN[a], NAMEN[b]) for a, b in f["paare"])})
        if proben:
            os.makedirs(proben, exist_ok=True)
            hoerprobe(f, os.path.join(proben, "%s – %s.ogg" % (titel, name if not ist_haupt else "Hauptfassung")))
    return aus, bericht


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("ordner", help="Ordner mit je einem Unterordner pro Song")
    a.add_argument("--haupt", action="append", default=[], help="Hauptfassung festlegen: Ordnername der Fassung")
    a.add_argument("--ziel", default=os.path.join(REPO, ".local", "band-songs", "FernsehFranzi-Bandsongs-YuE.zip"))
    a.add_argument("--einzeln", action="store_true", help="je Song ein eigenes ZIP (--ziel ist dann ein Ordner)")
    a.add_argument("--fertig", action="store_true", help="wie --einzeln, alles landet im Unterordner „Fertig“ des Song-Ordners; "
                                                         "schon gepackte Songs werden übersprungen (für songs_packen.sh)")
    a.add_argument("--proben", default=os.path.join(REPO, ".local", "band-songs", "proben"))
    arg = a.parse_args()
    if arg.fertig:
        return alles_fertig(arg)
    songs = sorted(d for d in glob.glob(os.path.join(arg.ordner, "*")) if os.path.isdir(d)
                   and (os.path.isfile(os.path.join(d, "score.abc")) or glob.glob(os.path.join(d, "*", "score.abc"))))
    if not songs:
        raise SystemExit("Kein Song gefunden: Erwartet wird je Song ein Ordner mit audio.flac, score.abc und request.json.")
    if arg.einzeln:                                                      # 9.3.2: je Song ein eigenes ZIP
        ziel = os.path.join(REPO, ".local", "band-songs", "einzeln") if arg.ziel == a.get_default("ziel") else arg.ziel
        schlecht = []
        for s in songs:
            try:
                packen([s], arg, os.path.join(ziel, os.path.basename(s) + ".zip"))
            except (ValueError, KeyError, OSError, IndexError) as e:
                schlecht.append("%s: %s" % (os.path.basename(s), e))
        if schlecht:
            raise SystemExit("\n✗ Nicht gepackt:\n  " + "\n  ".join(schlecht))
        return
    packen(songs, arg, arg.ziel)


DATEIEN = ("audio.flac", "score.abc", "request.json")


def alles_fertig(arg):
    """9.3.2: ein Klick - jeder Ordner neben „Fertig“ wird ein ZIP in „Fertig“, dazu die Hörprobe; am Ende eine kurze Liste."""
    ziel = os.path.join(arg.ordner, "Fertig")
    arg.proben = os.path.join(ziel, "Hörproben")
    neu, alt, schlecht = [], [], []
    for s in sorted(d for d in glob.glob(os.path.join(arg.ordner, "*")) if os.path.isdir(d) and os.path.basename(d) != "Fertig"):
        name = os.path.basename(s)
        fassungen = [s] if any(os.path.isfile(os.path.join(s, d)) for d in DATEIEN) else \
            [f for f in glob.glob(os.path.join(s, "*")) if os.path.isdir(f)]
        fehlt = [d for d in DATEIEN if not fassungen or any(not os.path.isfile(os.path.join(f, d)) for f in fassungen)]
        if fehlt:
            schlecht.append("%s: Es fehlt %s." % (name, ", ".join(fehlt)))
            continue
        paket = os.path.join(ziel, name + ".zip")
        if os.path.isfile(paket) and os.path.getmtime(paket) > max(os.path.getctime(os.path.join(f, d)) for f in fassungen for d in DATEIEN):
            alt.append(name)
            continue
        print("\n▶ %s wird gepackt …" % name, flush=True)
        try:
            packen([s], arg, paket)
            os.remove(os.path.splitext(paket)[0] + "-bericht.json")
            neu.append(name)
        except (ValueError, KeyError, OSError, IndexError, subprocess.CalledProcessError) as e:
            if os.path.isfile(paket + ".neu"):
                os.remove(paket + ".neu")
            schlecht.append("%s: %s" % (name, e))
    print("\n" + "=" * 60)
    for titel, liste in (("✓ Neu gepackt", neu), ("– War schon fertig", alt), ("✗ Nicht gepackt", schlecht)):
        if liste:
            print("%s:" % titel)
            print("".join("    %s\n" % x for x in liste), end="")
    if not (neu or alt or schlecht):
        print("Hier liegt noch kein Song. Lege je Song einen Ordner neben die Start-Datei.")
    if schlecht:
        raise SystemExit(1)


def packen(songs, arg, zieldatei):
    os.makedirs(os.path.dirname(os.path.abspath(zieldatei)), exist_ok=True)
    alle_berichte = {}
    with tempfile.TemporaryDirectory() as arbeit, zipfile.ZipFile(zieldatei + ".neu", "w") as z:
        for s in songs:
            haupt = next((h for h in arg.haupt if os.path.isdir(os.path.join(s, h))), None)
            teile, bericht = song(s, haupt, arg.proben, arbeit)
            alle_berichte[os.path.basename(s)] = bericht
            for nr, (name, daten, audio) in enumerate(teile, 1):
                ogg = os.path.join(arbeit, "%02d.ogg" % nr)
                als_ogg(audio, ogg)
                ordner = "%s/%02d-%s" % (os.path.basename(s), nr, name)
                z.writestr(ordner + "/song.json", json.dumps(daten, ensure_ascii=False, indent=1))
                z.write(ogg, ordner + "/aufnahme.ogg")
                print("  ✓ %-44s %s" % (daten["titel"], "3 Stufen" if not daten["spass"] else "Spaß-Fassung"))
    os.replace(zieldatei + ".neu", zieldatei)
    with open(os.path.splitext(zieldatei)[0] + "-bericht.json", "w", encoding="utf-8") as f:
        json.dump(alle_berichte, f, ensure_ascii=False, indent=1)
    for s, bericht in alle_berichte.items():
        print("\n%s" % s)
        for b in bericht:
            print("  %s %-34s %-4s %6.2f bpm, Takt 0 bei %5.2f s, %d Takte ab %s, Wiederholungen gleich %.0f %%, Bass-Anteil %.0f %% (%s), Takt 0 %.2f%s\n      Grundtöne: %s"
                  % ("★" if b["haupt"] else " ", b["fassung"], b["tonart"], b["tempo"], b["start"], b["takte"], b["einsaetze"],
                     100 * b["treffer"], 100 * b["passung"], b["quelle"], b["sicher"], ", Profi = Riff" if b["riff"] else "", b["grundtoene"]))
    print("\n✅ %s (%d MB)" % (zieldatei, os.path.getsize(zieldatei) // 1_000_000))


if __name__ == "__main__":
    main()
