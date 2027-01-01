"""8.1: werkzeuge/yue_bass.py - aus einer YuE2-Ausgabe (audio.flac, score.abc, request.json) einen Band-Song mit drei
Bass-Stufen bauen. Künstliche Aufnahme mit bekannter Bass-Schleife, Schlagzeug, Gesang und zwei Takten Vorspiel vor
Takt 0 (wie YuE2): das Werkzeug muss Takt 0, die Schleife und ihre Einsätze finden.

Das Werkzeug braucht numpy/scipy (Entwicklungsrechner, System-Python) - ohne die wird übersprungen.
Historie: entstanden mit 8.1.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import band_songs, bass_linien  # noqa: E402

HAT_NUMPY = subprocess.run(["python3", "-c", "import numpy, scipy"], capture_output=True).returncode == 0
BPM, VORSPIEL = 120, 2                                     # zwei Takte vor Takt 0
STROPHE = ["G", "G", "C", "D"] * 2
REFRAIN = ["E", "C", "D", "G"] * 2
MIDI = {"G": 43, "C": 36, "D": 38, "E": 40, "A": 45}       # Bass-Lage
ABC = """X:1
M:4/4
L:1/16
Q:1/4=120
V: Vocal clef=treble
V: Ins clef=treble
K:G
% intro
V: Vocal
Z|
% verse
V: Vocal
B4A4G8|B4A4G8|c4B4A8|d4c4B8|B4A4G8|B4A4G8|c4B4A8|d4c4B8|
% chorus
V: Vocal
e4d4B8|e4d4c8|d4c4A8|d4B4G8|e4d4B8|e4d4c8|d4c4A8|d4B4G8|
% verse
V: Vocal
B4A4G8|B4A4G8|c4B4A8|d4c4B8|B4A4G8|B4A4G8|c4B4A8|d4c4B8|
% chorus
V: Vocal
e4d4B8|e4d4c8|d4c4A8|d4B4G8|e4d4B8|e4d4c8|d4c4A8|d4B4G8|
% outro
V: Vocal
Z2|
"""
LYRICS = """[Intro]

[Verse]
Strophe eins
zweite Zeile

[Chorus]
Refrain singen
alle mit

[Verse]
Strophe zwei
noch eine Zeile

[Chorus]
Refrain singen
alle mit
"""
BAU = r'''
import sys, numpy as np, scipy.io.wavfile as w
sr, bpm, vor = 22050, %d, %d
takte = %s
melodie = %s
schlag = 60 / bpm
dauer = (vor + len(takte)) * 4 * schlag + 1
x = np.zeros(int(dauer * sr))
rng = np.random.default_rng(1)
for i in range(int(dauer / schlag)):                     # Schlagzeug: Bassdrum auf jedem Schlag, Rauschen
    a = int(i * schlag * sr); n = int(0.08 * sr); t = np.arange(n) / sr
    x[a:a + n] += 0.5 * np.sin(2 * np.pi * 55 * t * np.exp(-t * 30)) * np.exp(-t * 40) + 0.15 * rng.standard_normal(n) * np.exp(-t * 60)
for k, m in enumerate(takte):                            # Bass: Achtel auf dem Grundton, mit Obertönen
    if m is None: continue
    hz = 440 * 2 ** ((m - 69) / 12)
    for e in range(8):
        a = int(((vor + k) * 4 + e / 2) * schlag * sr); n = int(schlag / 2 * sr * 0.9); t = np.arange(n) / sr
        x[a:a + n] += 0.6 * sum(np.sin(2 * np.pi * hz * h * t) / h for h in (1, 2, 3)) * np.exp(-t * 4)
for s, m in enumerate(melodie):                          # Gesang je Viertel
    if m is None: continue
    hz = 440 * 2 ** ((m - 69) / 12)
    a = int((vor * 4 + s) * schlag * sr); n = int(schlag * sr * 0.95); t = np.arange(n) / sr
    x[a:a + n] += 0.35 * (np.sin(2 * np.pi * hz * t) + 0.3 * np.sin(4 * np.pi * hz * t))
w.write(sys.argv[1], sr, (x / np.abs(x).max() * 30000).astype(np.int16))
'''


def melodie_viertel():
    """Gesangston je Viertel passend zu ABC (Midi), Pausen None."""
    import re
    tonh = {"G": 67, "A": 69, "B": 71, "c": 72, "d": 74, "e": 76}
    aus = [None] * 4                                       # Intro
    for zeile in ABC.splitlines():
        if not re.match(r"^[A-Ga-g]", zeile) or ":" in zeile:
            continue
        for takt in [t for t in zeile.split("|") if t]:
            for ton, laenge in re.findall(r"([A-Ga-g])(\d+)", takt):
                aus += [tonh[ton]] * (int(laenge) // 4)
    return aus + [None] * 8


@unittest.skipUnless(HAT_NUMPY, "Werkzeug braucht numpy/scipy (System-Python am Entwicklungsrechner)")
class YueBass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-81-yue-")
        takte = [None] + [MIDI[r] for r in STROPHE + REFRAIN + STROPHE + REFRAIN] + [None, None]
        for name in ("20261222-120000-Probe", "20261222-120500-Probe_funk"):
            d = os.path.join(cls.ordner, "songs", "Probe-Song", name)
            os.makedirs(d)
            with open(os.path.join(d, "score.abc"), "w") as f:
                f.write(ABC)
            with open(os.path.join(d, "request.json"), "w") as f:
                json.dump({"style": "Upbeat funky soul" if "funk" in name else "Country Rock", "lyrics": LYRICS}, f)
            wav = os.path.join(cls.ordner, name + ".wav")
            subprocess.run(["python3", "-c", BAU % (BPM, VORSPIEL, takte, melodie_viertel()), wav], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, os.path.join(d, "audio.flac")], check=True)
        cls.zip = os.path.join(cls.ordner, "paket.zip")
        cls.lauf = subprocess.run(["python3", os.path.join(REPO, "werkzeuge", "yue_bass.py"), os.path.join(cls.ordner, "songs"),
                                   "--ziel", cls.zip, "--proben", os.path.join(cls.ordner, "proben")],
                                  capture_output=True, text=True, timeout=600)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ordner, True)

    def songs(self):
        self.assertEqual(self.lauf.returncode, 0, self.lauf.stderr[-2000:])
        with zipfile.ZipFile(self.zip) as z:
            return {n.split("/")[1]: json.loads(z.read(n)) for n in sorted(z.namelist()) if n.endswith("song.json")}

    def test_ein_klick(self):
        """9.3.2: songs_packen.sh - ZIP und Hörprobe in „Fertig“, zweiter Lauf überspringt, fehlende Dateien werden genannt."""
        ordner = os.path.join(self.ordner, "klick")
        shutil.copytree(os.path.join(self.ordner, "songs", "Probe-Song", "20261222-120000-Probe"), os.path.join(ordner, "Mein Lied"))
        os.makedirs(os.path.join(ordner, "Halb da"))
        open(os.path.join(ordner, "Halb da", "score.abc"), "w").close()
        lauf = lambda: subprocess.run(["bash", os.path.join(REPO, "werkzeuge", "songs_packen.sh"), ordner], stdin=subprocess.DEVNULL,  # noqa: E731
                                      env={**os.environ, "OHNE_FENSTER": "1"}, capture_output=True, text=True, timeout=600)
        eins, zwei = lauf(), lauf()
        self.assertIn("Neu gepackt:\n    Mein Lied", eins.stdout, eins.stderr[-1500:])
        self.assertIn("Halb da: Es fehlt audio.flac, request.json.", eins.stdout)
        self.assertIn("War schon fertig:\n    Mein Lied", zwei.stdout)
        self.assertEqual(sorted(os.listdir(os.path.join(ordner, "Fertig"))), ["Hörproben", "Mein Lied.zip"])

    def test_zwei_viertel_und_einfacher_ordner(self):
        """9.3.2: 2/4-Partitur, Dateien direkt im Song-Ordner, je Song ein ZIP - klingt wie die 4/4-Fassung."""
        halb = []
        for z in ABC.replace("M:4/4", "M:2/4").splitlines():
            if z[:1] in "ABCDEFGabcdefg" and ":" not in z:              # „B4A4G8“ -> „B4A4|G8“
                z = "|".join(x[:4] + "|" + x[4:] for x in z.split("|") if x) + "|"
            halb.append("Z2|" if z == "Z|" else "Z4|" if z == "Z2|" else z)
        quelle = os.path.join(self.ordner, "songs", "Probe-Song", "20261222-120000-Probe")
        ziel = os.path.join(self.ordner, "flach", "Halbe Takte")
        shutil.copytree(quelle, ziel)
        with open(os.path.join(ziel, "score.abc"), "w") as f:
            f.write("\n".join(halb) + "\n")
        lauf = subprocess.run(["python3", os.path.join(REPO, "werkzeuge", "yue_bass.py"), os.path.dirname(ziel), "--einzeln",
                               "--ziel", os.path.join(self.ordner, "einzeln"), "--proben", os.path.join(self.ordner, "proben2")],
                              capture_output=True, text=True, timeout=600)
        self.assertEqual(lauf.returncode, 0, lauf.stderr[-2000:])
        with zipfile.ZipFile(os.path.join(self.ordner, "einzeln", "Halbe Takte.zip")) as z:
            neu = json.loads(z.read(next(n for n in z.namelist() if n.endswith("song.json"))))
        alt = next(x for x in self.songs().values() if len(x["stufen"]) == 3)
        self.assertEqual(neu["titel"], "Halbe Takte")
        for feld in ("tempo", "start", "einsaetze", "stufen"):
            self.assertEqual(neu[feld], alt[feld], feld)

    def test_hauptfassung_drei_stufen(self):
        songs = self.songs()
        haupt = next(s for s in songs.values() if not s["spass"])
        self.assertEqual(haupt["titel"], "Probe-Song")
        self.assertEqual([st["name"] for st in haupt["stufen"]], ["🌱 Grundton", "🎸 Groove", "🔥 Profi-Linie"])
        self.assertAlmostEqual(haupt["tempo"], BPM, delta=0.6)
        self.assertAlmostEqual(haupt["start"], VORSPIEL * 4 * 60 / BPM, delta=0.15)      # Takt 0 nach dem Vorspiel
        grund = haupt["stufen"][0]["linie"]["schritte"]
        toene = [bass_linien.ton(*s) if s else None for s in grund[::4]]
        schleife = REFRAIN[:4] if len(toene) % 4 == 0 else REFRAIN
        self.assertEqual(toene, (schleife * 2)[:len(toene)], toene)                     # die Schleife des Refrains
        self.assertTrue(all(e in (9, 13, 25, 29) for e in haupt["einsaetze"]), haupt["einsaetze"])
        self.assertGreaterEqual(len(haupt["einsaetze"]), 2)
        profi = haupt["stufen"][2]["linie"]
        self.assertEqual(profi["teilung"], 2)
        self.assertGreater(len({tuple(s) for s in profi["schritte"] if s}), len({tuple(s) for s in grund if s}))   # mehr Töne
        self.assertIn("Refrain singen", haupt["text"])
        self.assertNotIn("Strophe", haupt["text"])
        for st in haupt["stufen"]:                                                       # dieselben Regeln wie am Fernseher
            bass_linien.pruefe(dict(st["linie"], titel="x", id=None))
        band_songs.pruefe(haupt, set())

    def test_spass_fassung_und_hoerprobe(self):
        songs = self.songs()
        spass = next(s for s in songs.values() if s["spass"])
        self.assertEqual(spass["titel"], "Probe-Song (Funk & Soul)")
        self.assertEqual([st["name"] for st in spass["stufen"]], ["🎸 Groove"])
        self.assertEqual(spass["gruppe"], "Probe-Song")
        self.assertTrue(os.path.getsize(os.path.join(self.ordner, "proben", "Probe-Song – Hauptfassung.ogg")) > 5000)
        with open(self.zip[:-4] + "-bericht.json", encoding="utf-8") as f:
            bericht = json.load(f)
        self.assertGreaterEqual(bericht["Probe-Song"][0]["treffer"], 0.9)



@unittest.skipUnless(HAT_NUMPY, "numpy/scipy fehlen")
class Liedtext(unittest.TestCase):
    """8.0.313: Liedteile wie „[Intro: Male]“, „[Part]“, „[Hook: Male & Female]“ (YuE-Texte von echten Songs) passen
    zu „% intro / verse / chorus“ der Partitur - vorher zeigte jeder Einsatz nur „♪ ♪ ♪“."""
    def lauf(self, code):
        r = subprocess.run(["python3", "-c", "import sys, json; sys.path.insert(0, %r); import yue_bass as y\n" % os.path.join(REPO, "werkzeuge") + code],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_teil_arten(self):
        arten = self.lauf('print(json.dumps([y.teil_art(n) for n in ["Intro: Male", "Hook: Male & Female", "Part", "Part 2", '
                          '"verse", "Chorus", "Strophe 1", "Outro", "Instrumental"]]))')
        self.assertEqual(arten, ["intro", "refrain", "verse", "verse", "verse", "refrain", "verse", "outro", "instrumental"])

    def test_text_mit_fremden_teilnamen(self):
        text = self.lauf(
            'lyrics = "[Intro: Male]\\nA eins\\n\\n[Hook: Male & Female]\\nH eins\\nH zwei\\n\\n[Part]\\nP eins\\nP zwei\\n'
            '\\n[Hook]\\nH drei\\nH vier\\n\\n[Instrumental]\\n\\n[Outro]\\nO eins"\n'
            'teile = [("verse", 0, 8), ("chorus", 8, 8), ("verse", 16, 8), ("chorus", 24, 8)]\n'
            'print(json.dumps(y.liedtext_bloecke(lyrics, teile, [8, 24], 8)))')
        self.assertIn("H eins", text)
        self.assertIn("H drei", text)
        self.assertNotIn("♪", text)

    def test_gar_nichts_passt(self):
        text = self.lauf('print(json.dumps(y.liedtext_bloecke("[Zzz]\\nX eins\\nX zwei", [("verse", 0, 8)], [0], 8)))')
        self.assertIn("X eins", text)


if __name__ == "__main__":
    unittest.main()
