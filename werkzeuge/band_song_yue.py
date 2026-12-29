#!/usr/bin/env python3
"""8.0.283: Band-Songs mit YuE2 (YUE2 // GROOVE) bauen - Backing-Track zu einer Linie aus „Meine Songs“, fertig als Paket.

Läuft auf dem Entwicklungsrechner (nicht auf dem Pi). Ablauf:
  1. Notenplan (ABC) aus der Linie bauen: Intro, die Melodie N-mal, Zwischenspiele, Outro - Tempo und Tonart wie die Linie.
  2. YuE2 rendert den Song (``python -m yue2.cli generate`` aus der Groove-Umgebung) mit Stil und Text.
  3. Das fertige Audio nachmessen: Tempo, Beginn von Takt 0, wo die Melodie wirklich einsetzt, Tonart, Stimmung.
  4. Paket schreiben: ``song.json`` + ``aufnahme.ogg`` -> im Elternbereich unter 🤘 Band-Songs hochladen.

Aufruf (python3 mit numpy/scipy; ffmpeg):
  python3 werkzeuge/band_song_yue.py k3 --titel "Weihnachts-Rock" --stil "..." [--ohne-gesang] [--seed 7] [--runden 3]
  python3 werkzeuge/band_song_yue.py k3 --pruefen pfad/audio.flac          # nur nachmessen und packen
  python3 werkzeuge/band_song_yue.py --alle      # alle Ordner in .local/band-songs/eingang/ -> Extras-Pakete (siehe alle())
Groove-Ordner: $YUE2_GROOVE_APP oder ~/pinokio/api/yue2-groove-pinokio.git/app.
Ausgabe: .local/band-songs/<name>/ (nicht im Repository - Aufnahmen gehören der Familie).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import zipfile

import numpy as np
import scipy.io.wavfile as wavfile
import scipy.signal as sg

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import bass_linien  # noqa: E402

GROOVE = os.environ.get("YUE2_GROOVE_APP") or os.path.expanduser("~/pinokio/api/yue2-groove-pinokio.git/app")
ZIEL = os.path.join(REPO, ".local", "band-songs")
TON = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "H": 11}
ABC_TON = {0: "C", 1: "^C", 2: "D", 3: "^D", 4: "E", 5: "F", 6: "^F", 7: "G", 8: "^G", 9: "A", 10: "^A", 11: "B"}

# Texte der gemeinfreien Kinderlieder (eine Strophe; YuE2 verteilt sie selbst auf die Melodie)
TEXTE = {
    "k1": "Alle meine Entchen\nschwimmen auf dem See,\nschwimmen auf dem See,\nKöpfchen in das Wasser,\nSchwänzchen in die Höh.",
    "k2": "Hänschen klein\nging allein\nin die weite Welt hinein.\nStock und Hut\nsteht ihm gut,\nist gar wohlgemut.",
    "k3": "Morgen kommt der Weihnachtsmann,\nkommt mit seinen Gaben.\nBall und Buch und Puppenhaus,\nTrommel, Bass und Kuschelmaus\npackt er alle für uns aus,\ndie wir gerne haben.",
    "k4": "Bruder Jakob, Bruder Jakob,\nschläfst du noch? Schläfst du noch?\nHörst du nicht die Glocken?\nHörst du nicht die Glocken?\nDing dang dong, ding dang dong.",
}
STIL = ("Fröhlicher Kinder-Pop-Rock, Live-Band, klares Schlagzeug, warmer E-Bass, helle E-Gitarren, freundlicher "
        "Kindergesang auf Deutsch, gut zum Mitspielen, gleichmäßiges Tempo, sauber gestimmt.")
STIL_INSTRUMENTAL = ("Fröhlicher Kinder-Pop-Rock, instrumental, Live-Band, klares Schlagzeug, helle E-Gitarren spielen die "
                     "Melodie, kein Gesang, gleichmäßiges Tempo, sauber gestimmt.")


# ------------------------------------------------------------------ 1. Notenplan
def linie(lid):
    alle = {x["id"]: x for x in bass_linien.LIEDER}
    if lid not in alle:
        raise SystemExit("Linie %s unbekannt - eingebaut sind %s (eigene Linien: --pruefen mit Werten)" % (lid, ", ".join(alle)))
    x = alle[lid]
    noten = [bass_linien.ton(*s) if s else None for s in x["schritte"]]
    return x, noten


def melodie_abc(noten, teilung):
    """Schritte -> ABC (L:1/16). Eine Pause hinter einem Ton verlängert ihn (gesungen klingt das besser)."""
    einheit = 16 // (4 * teilung)                       # Sechzehntel je Schritt
    proTakt = 4 * teilung
    takte = -(-len(noten) // proTakt)
    noten = noten + [None] * (takte * proTakt - len(noten))
    aus = []
    for t in range(takte):
        teil = noten[t * proTakt:(t + 1) * proTakt]
        takt, i = "", 0
        while i < len(teil):
            n, laenge = teil[i], 1
            while i + laenge < len(teil) and teil[i + laenge] is None and n is not None:
                laenge += 1
            takt += ("z" if n is None else ABC_TON[TON[n]]) + str(laenge * einheit)
            i += laenge
        aus.append(takt)
    return aus, takte


def plan(lid, runden, zwischen, mit_gesang):
    x, noten = linie(lid)
    takte_melodie, takte = melodie_abc(noten, x.get("teilung", 1))
    kopf = ["X:1", "T:", "M:4/4", "L:1/16", "Q:1/4=%d" % x["tempo"],
            'V: Vocal clef=treble name="Vocal Melody" snm="Vocal"', 'V: Ins clef=treble name="Ins Melody" snm="Inst."', "K:C"]
    koerper, einsaetze, takt = [], [], 0

    def block(stimme_vocal, stimme_ins):
        koerper.extend(["V: Vocal", stimme_vocal, "V: Ins", stimme_ins])

    koerper.append("% intro")
    block("Z%d|" % zwischen, "Z%d|" % zwischen)
    takt += zwischen
    for r in range(runden):
        koerper.append("% verse" if mit_gesang else "% theme")
        zeilen = ["".join(t + "|" for t in takte_melodie[i:i + 4]) for i in range(0, takte, 4)]
        for z in zeilen:
            block(z if mit_gesang else "Z%d|" % z.count("|"), z)
        einsaetze.append(takt)
        takt += takte
        koerper.append("% outro" if r == runden - 1 else "% interlude")
        block("Z%d|" % zwischen, "Z%d|" % zwischen)
        takt += zwischen
    return "\n".join(kopf + koerper) + "\n", einsaetze, x, noten, takt


# ------------------------------------------------------------------ 3. Nachmessen
def lade_wav(audio, ordner):
    wav = os.path.join(ordner, "mono.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-ac", "1", "-ar", "22050", wav], check=True)
    sr, x = wavfile.read(wav)
    x = x.astype(np.float32)
    return sr, x / max(1e-9, float(np.abs(x).max()))


def schlag_fluss(sr, x):
    """Anschlags-Kurve (spektraler Fluss), normiert; dazu Bilder je Sekunde."""
    hop, n = 512, 2048
    _, _, Z = sg.stft(x, sr, nperseg=n, noverlap=n - hop)
    S = np.log1p(np.abs(Z) * 100)
    fluss = np.maximum(0, np.diff(S, axis=1)).sum(0)
    return (fluss - fluss.mean()) / (fluss.std() + 1e-9), sr / hop


def schlag_phase(fluss, fps, dauer, bpm):
    """Bester Schlagbeginn (s) bei festem Tempo und seine Wertung."""
    p, best = 60 / bpm, (-1e9, 0.0)
    for o in np.linspace(0, p, 120, endpoint=False):
        idx = (np.arange(o, dauer, p) * fps).astype(int)
        w = fluss[idx[idx < len(fluss)]].mean()
        if w > best[0]:
            best = (float(w), float(o))
    return best


def tempo_und_start(sr, x, soll):
    fluss, fps = schlag_fluss(sr, x)
    dauer = len(x) / sr
    best = max((schlag_phase(fluss, fps, dauer, bpm) + (float(bpm),) for bpm in np.arange(soll - 3, soll + 3.01, 0.25)))
    return best[2], best[1]


def verfeinern(sr, x, bpm, noten, teilung, runden, pro_takt=4):
    """8.0.284: Liegen die Strophen beim Schlagzeug-Tempo nicht alle auf vollen Takten, ein Tempo in der Nähe (±1) suchen, bei
    dem sie es tun - die Anschlags-Messung liegt bei KI-Bands manchmal leicht daneben, was sich über Minuten zu einem
    Viertelschlag aufsummiert. Den genauen Schlagbeginn liefern weiter die Anschläge (die Tonhöhen-Messung ist zu grob)."""
    fluss, fps = schlag_fluss(sr, x)
    dauer = len(x) / sr

    def pruefe(b):
        _, o = schlag_phase(fluss, fps, dauer, b)
        f = [g for g in melodie_finden(chroma_je_schlag(sr, x, b, o), noten, teilung, runden) if g[2] == 0 and g[0] > 0.3]
        return len({i % pro_takt for _, i, _ in f}) <= 1 and len(f) > 0, sum(w for w, _, _ in f), o

    passt, _, o = pruefe(bpm)
    if passt:
        return bpm, o
    kandidaten = [(wert, float(b), o) for b in np.arange(bpm - 1, bpm + 1.01, 0.25)
                  for ok, wert, o in [pruefe(b)] if ok]
    if not kandidaten:
        return bpm, o
    _, b, o = max(kandidaten)
    return b, o


def chroma_je_schlag(sr, x, bpm, start):
    p = 60 / bpm
    schlaege = np.arange(start, len(x) / sr - p, p)
    aus = []
    for b in schlaege:
        a = x[int((b + 0.05) * sr):int((b + p * 0.85) * sr)]
        n = max(8192, len(a))
        spec = np.abs(np.fft.rfft(a * np.hanning(len(a)), n))
        fr = np.fft.rfftfreq(n, 1 / sr)
        m = (fr > 150) & (fr < 1200)
        c = np.zeros(12)
        np.add.at(c, np.round(69 + 12 * np.log2(fr[m] / 440)).astype(int) % 12, spec[m] ** 2)
        aus.append(c / (c.sum() + 1e-9))
    return np.array(aus)


def melodie_finden(C, noten, teilung, anzahl):
    """Wo setzt die Melodie ein (Schlag, Transposition)? Bewertet nur volle Takte."""
    schritte_je_schlag = teilung
    vorlage = []
    for i in range(0, len(noten), schritte_je_schlag):
        teil = [n for n in noten[i:i + schritte_je_schlag] if n]
        vorlage.append(TON[teil[0]] if teil else None)
    zuletzt = None
    for i, v in enumerate(vorlage):                       # Pausen tragen den gehaltenen Ton
        vorlage[i] = v if v is not None else zuletzt
        zuletzt = vorlage[i]
    vorlage = np.array([v if v is not None else 0 for v in vorlage])
    erg = []
    for i in range(0, len(C) - len(vorlage)):
        for tr in range(12):
            erg.append((float(np.mean(C[i + np.arange(len(vorlage)), (vorlage + tr) % 12])), i, tr))
    erg.sort(reverse=True)
    funde = []
    for w, i, tr in erg:
        if any(abs(i - j) < len(vorlage) - 2 for _, j, _ in funde):     # 8.0.284: Einsätze überlappen nie (A-B-A-Lieder)
            continue
        funde.append((w, i, tr))
        if len(funde) >= anzahl:
            break
    return sorted(funde, key=lambda f: f[1])


def stimmung_cent(sr, x, start, ende):
    abw = []
    for t0 in np.arange(start, ende, 0.5):
        a = x[int(t0 * sr):int((t0 + 0.5) * sr)]
        if len(a) < 2048:
            break
        n = 1 << 16
        sp = np.abs(np.fft.rfft(a * np.hanning(len(a)), n))
        fr = np.fft.rfftfreq(n, 1 / sr)
        m = np.where((fr > 60) & (fr < 1000))[0]
        j = m[np.argmax(sp[m])]
        y0, y1, y2 = np.log(sp[j - 1:j + 2] + 1e-9)
        nenner = y0 - 2 * y1 + y2
        f = (j + (0.5 * (y0 - y2) / nenner if nenner else 0)) * sr / n
        if not np.isfinite(f) or f <= 0:                  # Stille oder Rand des Bereichs: nichts zu messen
            continue
        midi = 69 + 12 * np.log2(f / 440)
        abw.append((midi - round(midi)) * 100)
    return float(np.median(abw)) if abw else 0.0


def pruefen_und_packen(audio, lid, titel, ordner, erwartet=None, runden=3):
    x_l, noten = linie(lid)
    tl = x_l.get("teilung", 1)
    sr, x = lade_wav(audio, ordner)
    bpm, start = tempo_und_start(sr, x, x_l["tempo"])
    bpm, start = verfeinern(sr, x, bpm, noten, tl, runden)
    C = chroma_je_schlag(sr, x, bpm, start)
    funde = melodie_finden(C, noten, tl, runden + 2)     # Groove spielt manchmal eine Strophe mehr
    proTakt = 4                                            # Schläge je Takt
    bericht = {"tempo_gemessen": round(bpm, 2), "start": round(start, 3), "funde": []}
    einsaetze, verschoben = [], []
    # Groove hält die Intro-Länge nicht immer ein: Takt 0 an den sichersten Melodie-Einsatz legen.
    schwelle = max([0.3] + [0.6 * f[0] for f in funde if f[2] == 0])
    gute = [f for f in funde if f[2] == 0 and f[0] > schwelle]
    phase = max(gute)[1] % proTakt if gute else 0
    start += phase * 60 / bpm
    bericht["start"] = round(start, 3)
    for w, i, tr in funde:
        takt = (i - phase) / proTakt
        bericht["funde"].append({"schlag": i, "takt": takt, "transposition": tr, "wert": round(w, 3)})
        if tr == 0 and w > schwelle:
            einsaetze.append(int(takt) if float(takt).is_integer() else takt)   # 8.0.284: auch auf Viertel genau
            if not float(takt).is_integer():
                verschoben.append(takt)
    cent = stimmung_cent(sr, x, start + (einsaetze[0] if einsaetze else 0) * 4 * 60 / bpm, len(x) / sr - 5)
    bericht["stimmung_cent"] = round(cent, 1)
    warnungen = []
    if abs(bpm - x_l["tempo"]) > 1:
        warnungen.append("Tempo %.1f statt %d - die Noten-Bahn läuft mit dem gemessenen Tempo." % (bpm, x_l["tempo"]))
    if any(f["transposition"] and f["wert"] > schwelle for f in bericht["funde"]):
        warnungen.append("Ein Teil steht in einer anderen Tonart - dort passt die Bass-Linie nicht (nicht übernommen).")
    if verschoben:
        warnungen.append("Melodie bei Takt %s beginnt mitten im Takt (Zwischenspiel ungleich lang) - bitte am TV gegenhören." %
                         ", ".join("%.2f" % t for t in verschoben))
    if abs(cent) > 25:
        warnungen.append("Die Aufnahme ist %.0f Cent verstimmt - die Ton-Erkennung kann danebenliegen." % cent)
    if erwartet is not None and sorted(einsaetze) != sorted(erwartet):
        warnungen.append("Einsätze laut Plan %s, gemessen %s - gemessen wird übernommen." % (erwartet, einsaetze))
    if not einsaetze:
        raise SystemExit("Keine Stelle gefunden, an der die Melodie sicher erkennbar ist - Aufnahme passt nicht zur Linie.\n%s" % json.dumps(bericht, indent=1))
    bericht["warnungen"] = warnungen
    song = {"titel": titel, "linie": lid, "tempo": round(bpm, 2), "start": round(start, 3), "einsaetze": sorted(einsaetze)}
    ogg = os.path.join(ordner, "aufnahme.ogg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-c:a", "libopus", "-b:a", "128k", "-ar", "48000", ogg], check=True)
    with open(os.path.join(ordner, "song.json"), "w", encoding="utf-8") as f:
        json.dump(song, f, ensure_ascii=False, indent=1)
    with open(os.path.join(ordner, "bericht.json"), "w", encoding="utf-8") as f:
        json.dump(bericht, f, ensure_ascii=False, indent=1)
    paket = os.path.join(ordner, "%s-band.zip" % os.path.basename(ordner))
    with zipfile.ZipFile(paket, "w") as z:
        z.write(os.path.join(ordner, "song.json"), "song.json")
        z.write(ogg, "aufnahme.ogg")
    return paket, song, bericht


# ------------------------------------------------------------------ 2. Rendern
def rendern(abc, lyrics, stil, seed, ordner):
    with open(os.path.join(ordner, "score.abc"), "w", encoding="utf-8") as f:
        f.write(abc)
    with open(os.path.join(ordner, "lyrics.txt"), "w", encoding="utf-8") as f:
        f.write(lyrics)
    python = os.path.join(GROOVE, "env", "bin", "python")
    if not os.path.isfile(python):
        raise SystemExit("YuE2 // GROOVE nicht gefunden (%s) - Pfad mit YUE2_GROOVE_APP angeben." % GROOVE)
    befehl = [python, "-m", "yue2.cli", "generate", "--style", stil, "--lyrics-file", os.path.join(ordner, "lyrics.txt"),
              "--abc-file", os.path.join(ordner, "score.abc"), "--seed", str(seed), "--cfg-scale", "1.0",
              "--output", os.path.join(ordner, "yue2"), "--offline"]
    print("YuE2 rendert … (einige Minuten)", flush=True)
    subprocess.run(befehl, cwd=GROOVE, check=True)
    for wurzel, _, dateien in os.walk(os.path.join(ordner, "yue2")):
        for d in dateien:
            if d.endswith((".flac", ".wav", ".mp3")):
                return os.path.join(wurzel, d)
    raise SystemExit("YuE2 hat keine Audiodatei geschrieben.")


EINGANG = os.path.join(ZIEL, "eingang")
AUDIO = (".flac", ".wav", ".mp3", ".ogg", ".opus")
ART_TITEL = {"gesang": "%s (mit Band)", "band": "%s (zum Singen)"}
KURZ = {"k1": "Entchen", "k2": "Hänschen klein", "k3": "Weihnachtsmann", "k4": "Bruder Jakob"}   # Titel höchstens 40 Zeichen


def strophen_aus_lyrics(text):
    """8.0.291: Gesungene Abschnitte aus einer Groove-lyrics.txt ([Verse], [Chorus] …; Instrumentales und leere Teile
    fallen weg) - eine Liste von Strophen (je Strophe die Zeilen mit Zeilenumbruch)."""
    bloecke, jetzt, mitzaehlen = [], [], True
    for zeile in str(text or "").splitlines():
        z = zeile.strip()
        if z.startswith("[") and z.endswith("]"):
            if jetzt and mitzaehlen:
                bloecke.append(jetzt)
            jetzt = []
            mitzaehlen = not re.search(r"intro|outro|instrumental|solo|break|spoken", z, re.I)   # nicht zur Melodie gesungen
            continue
        z = z.lstrip(".…").strip('"').strip()
        if z:
            jetzt.append(z)
    if jetzt and mitzaehlen:
        bloecke.append(jetzt)
    return ["\n".join(b) for b in bloecke if b]


def liedtext(lid, art, ordner, anzahl):
    """Liedtext für Karaoke: je Einsatz eine Strophe. Gesang: Abschnitte aus lyrics.txt, wenn es genau so viele sind wie
    Einsätze; sonst (und bei „zum Singen“) der gemeinfreie Text der Linie für jede Strophe."""
    standard = TEXTE.get(lid, "")
    pfad = os.path.join(ordner, "lyrics.txt")
    if art != "band" and os.path.isfile(pfad):
        with open(pfad, encoding="utf-8") as f:
            strophen = strophen_aus_lyrics(f.read())
        if 0 < len(strophen) <= anzahl:                   # fehlt eine Strophe (Groove singt eine mehr): die letzte nochmal
            return "\n\n".join(strophen + strophen[-1:] * (anzahl - len(strophen)))
    return "\n\n".join([standard] * anzahl) if standard else ""


def passende_linie(audio, ordner):
    """Welches Kinderlied steckt in der Aufnahme? Bester mittlerer Melodie-Treffer (ohne Transposition) über alle Linien."""
    sr, x = lade_wav(audio, ordner)
    wertung = {}
    for l in bass_linien.LIEDER:
        x_l, noten = linie(l["id"])
        bpm, start = tempo_und_start(sr, x, x_l["tempo"])
        funde = [f for f in melodie_finden(chroma_je_schlag(sr, x, bpm, start), noten, x_l.get("teilung", 1), 3) if f[2] == 0]
        wertung[l["id"]] = float(np.mean([f[0] for f in funde])) if funde else 0.0
    return max(wertung, key=wertung.get), wertung


def alle():
    """Jeden Ordner in .local/band-songs/eingang/ mit einer Audiodatei nachmessen und packen (8.0.283/284).

    Ordnername ``<linie>-<art> (<Variante>)``: art = gesang (mit Band) oder band (zum Singen, ohne Gesang); eine Variante in
    Klammern (z. B. NDH, Soul, Metal) wird zur 🎉 Spaß-Fassung (ohne Sterne). Welche Melodie wirklich drin ist, misst das
    Werkzeug selbst nach (Ordner im falschen Lied werden gemeldet und richtig zugeordnet). ``titel.txt`` = eigener Titel,
    ``privat.txt`` = nur ins Familien-Paket (persönliche Zeilen, Kraftausdrücke …).
    Ergebnis: FernsehFranzi-Bandsongs.zip (zum Weitergeben) und FernsehFranzi-Bandsongs-Familie.zip (alles, für zu Hause)."""
    import shutil
    fertig, fehler = [], []
    arbeit = os.path.join(ZIEL, "arbeit")
    shutil.rmtree(arbeit, True)
    for name in sorted(os.listdir(EINGANG)):
        ordner = os.path.join(EINGANG, name)
        if not os.path.isdir(ordner):
            continue
        audio = sorted(f for f in os.listdir(ordner) if f.lower().endswith(AUDIO))
        if not audio:
            continue
        lid, _, art = name.partition("-")
        art, _, variante = art.partition("(")     # "gesang (NDH)" -> Stil-Variante "NDH"
        art, variante = art.strip(), variante.rstrip(")").strip()
        sicher = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")   # sicherer Ordnername im ZIP
        ziel = os.path.join(arbeit, sicher)
        os.makedirs(ziel, exist_ok=True)
        hinweise = []
        gemessen, wertung = passende_linie(os.path.join(ordner, audio[-1]), ziel)
        if gemessen != lid:
            hinweise.append("Ordner heißt %s, die Aufnahme ist aber %s (%s) - als %s übernommen." % (
                lid, gemessen, linie(gemessen)[0]["titel"], gemessen))
            lid = gemessen
        x, _ = linie(lid)
        titel_datei = os.path.join(ordner, "titel.txt")
        titel = open(titel_datei, encoding="utf-8").read().strip() if os.path.isfile(titel_datei) else \
            ("%s (" + variante + ")" if variante else ART_TITEL.get(art, "%s – " + art))
        if "%s" in titel:
            titel = titel % x["titel"] if len(titel % x["titel"]) <= 40 else titel % KURZ.get(lid, x["titel"][:20])
        privat = os.path.isfile(os.path.join(ordner, "privat.txt"))
        runden = 3
        if os.path.isfile(os.path.join(ordner, "score.abc")):
            with open(os.path.join(ordner, "score.abc"), encoding="utf-8") as f:
                plan_text = f.read()
            runden = max(1, plan_text.count("% verse") + plan_text.count("% theme"))
        try:
            _, song, bericht = pruefen_und_packen(os.path.join(ordner, audio[-1]), lid, titel, ziel, None, runden)
        except SystemExit as e:
            fehler.append("%s: %s" % (name, str(e).splitlines()[0]))
            continue
        if variante:                                       # 8.0.284: Stil-Varianten = Spaß-Fassung ohne Wertung
            song["spass"] = True
        song["text"] = liedtext(lid, art, ordner, len(song["einsaetze"]))     # 8.0.291: Karaoke
        with open(os.path.join(ziel, "song.json"), "w", encoding="utf-8") as f:
            json.dump(song, f, ensure_ascii=False, indent=1)
        bericht["warnungen"] = hinweise + bericht["warnungen"]
        # Reihenfolge = Freischalt-Reihenfolge auf der Bühne (der Server legt die Ordner sortiert an):
        # je Lied erst die normale Fassung, dann die Spaß-Fassungen, zuletzt „zum Singen“.
        fertig.append(((list(TEXTE).index(lid) if lid in TEXTE else 9, 2 if art == "band" else 1 if variante else 0, sicher),
                       sicher, song, bericht, privat))
    if not fertig:
        raise SystemExit("Keine Songs mit Audio in %s.\n%s" % (EINGANG, "\n".join(fehler)))
    fertig.sort(key=lambda f: f[0])
    pakete = (("FernsehFranzi-Bandsongs.zip", False), ("FernsehFranzi-Bandsongs-Familie.zip", True))
    for datei, mit_privat in pakete:
        auswahl = [f for f in fertig if mit_privat or not f[4]]
        pfad = os.path.join(ZIEL, datei)
        if not auswahl:
            if os.path.exists(pfad):
                os.remove(pfad)
            continue
        with zipfile.ZipFile(pfad, "w") as z:
            z.writestr("LIESMICH.txt", "FernsehFranzi – Band-Songs (selbst gemacht mit YuE2%s).\n"
                       "Im Elternbereich unter Bass-Abenteuer → 🤘 Band-Songs dieses ZIP hochladen – alle Songs werden auf einmal angelegt.\n"
                       "Reihenfolge = Freischalt-Reihenfolge; 🎉 Spaß-Fassungen laufen ohne Sterne.\n"
                       % (", nur für die Familie" if mit_privat else ", frei verwendbar"))
            for nr, (_, name, song, _, _) in enumerate(auswahl):
                for teil in ("song.json", "aufnahme.ogg"):
                    z.write(os.path.join(arbeit, name, teil), "%02d-%s/%s" % (nr + 1, name, teil))
        print("Paket: %s (%.1f MB, %d Songs)" % (os.path.relpath(pfad, REPO), os.path.getsize(pfad) / 1e6, len(auswahl)))
    shutil.rmtree(arbeit, True)
    for _, name, song, bericht, privat in fertig:
        print("  ✔ %-17s %-44s %s Tempo %s, Takt 0 bei %.2f s, Einsätze %s%s" % (
            name, song["titel"], ("🔒privat " if privat else "") + ("🎉 " if song.get("spass") else ""), song["tempo"], song["start"],
            song["einsaetze"], "".join("\n      ⚠ " + w for w in bericht["warnungen"])))
    for f in fehler:
        print("  ✗ " + f)


def main():
    if "--alle" in sys.argv:
        return alle()
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("linie", help="Kennung der Linie (k1 … k4)")
    a.add_argument("--titel")
    a.add_argument("--stil")
    a.add_argument("--text", help="eigener Text (Datei); sonst die Strophe des Kinderlieds")
    a.add_argument("--ohne-gesang", action="store_true", help="nur Band (für Singen/Karaoke)")
    a.add_argument("--runden", type=int, default=3, help="wie oft die Melodie kommt")
    a.add_argument("--zwischen", type=int, default=4, help="Takte Intro/Zwischenspiel/Outro")
    a.add_argument("--seed", type=int, default=7)
    a.add_argument("--name", help="Ordnername unter .local/band-songs/")
    a.add_argument("--pruefen", help="vorhandenes Audio nur nachmessen und packen")
    a.add_argument("--nur-plan", action="store_true", help="nur score.abc und lyrics.txt schreiben")
    o = a.parse_args()
    x, _ = linie(o.linie)
    titel = o.titel or x["titel"]
    name = o.name or "%s-%s%s-s%d" % (o.linie, "band" if o.ohne_gesang else "gesang", "", o.seed)
    ordner = os.path.join(ZIEL, name)
    os.makedirs(ordner, exist_ok=True)
    abc, einsaetze, _, _, takte = plan(o.linie, o.runden, o.zwischen, not o.ohne_gesang)
    if o.pruefen:
        audio = o.pruefen
    else:
        if o.text:
            with open(o.text, encoding="utf-8") as f:
                text = f.read().strip()
        else:
            text = TEXTE.get(o.linie, "")
        if o.ohne_gesang:
            lyrics = "[Instrumental Intro]\n\n" + "\n\n".join("[Instrumental]" for _ in range(o.runden)) + "\n\n[Outro]"
        else:
            lyrics = "[Intro]\n\n" + "\n\n".join("[Verse]\n" + text for _ in range(o.runden)) + "\n\n[Outro]"
        stil = o.stil or (STIL_INSTRUMENTAL if o.ohne_gesang else STIL)
        if o.nur_plan:
            for datei, inhalt in (("score.abc", abc), ("lyrics.txt", lyrics), ("stil.txt", stil)):
                with open(os.path.join(ordner, datei), "w", encoding="utf-8") as f:
                    f.write(inhalt)
            print("Plan: %s (Einsätze %s, %d Takte)" % (os.path.relpath(ordner, REPO), einsaetze, takte))
            return
        audio = rendern(abc, lyrics, stil, o.seed, ordner)
    paket, song, bericht = pruefen_und_packen(audio, o.linie, titel, ordner, einsaetze, o.runden)
    print(json.dumps({"paket": os.path.relpath(paket, REPO), "song": song, "bericht": bericht}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
