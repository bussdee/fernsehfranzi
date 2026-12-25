"""FernsehFranzi 8.0.243 - englische Wörter vorsprechen: Tondateien mit Piper erzeugen (nur am Entwicklungsrechner).

Der Fernseher hat keine Sprachausgabe. Deshalb werden alle englischen Wörter und Sätze der Aufgaben-Pakete
(server/fernsehfranzi/lernpakete) hier einmal mit Piper gesprochen und als kleine Opus-Dateien mitgeliefert:
  web/klang/englisch/<name>.ogg   (Name = englisches Wort, klein, nur a–z, 0–9 und Bindestrich)
  web/klang/englisch/liste.json   {"wort": "name", …} - welche Wörter einen Ton haben
Vorhandene Dateien bleiben (nur Neues wird erzeugt); --neu erzeugt alles neu.

Voraussetzung (privat, nicht versioniert): .local/piper/venv mit piper-tts und eine Stimme in .local/piper/stimmen/.
Aufruf aus dem Projektordner:
  .venv/bin/python werkzeuge/englisch_ton.py [--neu] [--stimme en_GB-cori-medium]
"""
import json
import os
import re
import subprocess
import sys
import tempfile

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUELLE = os.path.join(WURZEL, "server", "fernsehfranzi", "lernpakete")
ZIEL = os.path.join(WURZEL, "web", "klang", "englisch")
LOKAL = os.environ.get("FF_LOKAL") or os.path.join(WURZEL, ".local")          # in einem Arbeitsbaum: der Hauptordner
PIPER = os.path.join(LOKAL, "piper", "venv", "bin", "python")
STIMMEN = os.path.join(LOKAL, "piper", "stimmen")


def name_fuer(wort):
    """Dateiname zum Wort: klein, nur a-z, 0-9 und Bindestrich."""
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", wort.lower())).strip("-")


def texte():
    """Alles, was der Lernort auf Englisch vorspricht: Wörter, Hör-Aufgaben („en:…“) und Sätze nach der Antwort („sprich“)."""
    aus = []
    for name in sorted(os.listdir(QUELLE)):
        with open(os.path.join(QUELLE, name), encoding="utf-8") as f:
            paket = json.load(f)
        if paket["fach"] != "englisch":
            continue
        for s in paket["stationen"]:
            aus += [w[1] for w in s.get("woerter", [])]
            for a in s.get("aufgaben", []) + [x for t in s.get("texte", []) for x in t["fragen"]]:
                aus += [a["ton"][3:]] if a.get("ton", "").startswith("en:") else []
                aus += [a["sprich"]] if a.get("sprich") else []
    return list(dict.fromkeys(aus))


def sprechen(wort, datei, stimme):
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "w.wav")
        subprocess.run([PIPER, "-m", "piper", "-m", stimme, "--data-dir", STIMMEN, "-f", wav, "--", wort],
                       check=True, capture_output=True)
        # leise Ränder weg, auf -16 LUFS angeglichen, Opus mono 32 kbit/s (eine Datei ≈ 3–6 KB)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af",
                        "silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-50dB,areverse,loudnorm=I=-16:TP=-2",
                        "-ac", "1", "-c:a", "libopus", "-b:a", "32k", datei], check=True)


def main(argumente):
    neu = "--neu" in argumente
    stimme = argumente[argumente.index("--stimme") + 1] if "--stimme" in argumente else "en_GB-cori-medium"
    if not os.path.exists(PIPER):
        raise SystemExit("Piper fehlt: .local/piper/venv (siehe Kopf dieser Datei)")
    os.makedirs(ZIEL, exist_ok=True)
    liste, neu_n = {}, 0
    for wort in texte():
        name = name_fuer(wort)
        datei = os.path.join(ZIEL, name + ".ogg")
        if neu or not os.path.exists(datei):
            sprechen(wort, datei, stimme)
            neu_n += 1
        liste[wort] = name
    with open(os.path.join(ZIEL, "liste.json"), "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=0, sort_keys=True)
    groesse = sum(os.path.getsize(os.path.join(ZIEL, n)) for n in os.listdir(ZIEL))
    print("%d Wörter, %d neu gesprochen, zusammen %d KB -> web/klang/englisch/" % (len(liste), neu_n, groesse // 1024))


if __name__ == "__main__":
    main(sys.argv[1:])
