#!/usr/bin/env python3
"""Volle Tests mit Wiederholung und Test-Stempel (seit 8.0.33).

  tests_laufen.py voll      alle Tests; 8.0.51: parallel in mehreren Arbeitern (je Testdatei ein Prozess, jeder Arbeiter
                            mit eigenem Server-Port FF_TESTPORT), die längsten Dateien zuerst (Zeiten vom letzten Lauf
                            in .local/test-zeiten.json). Was fehlschlägt, läuft danach EINZELN noch einmal (ohne Last).
                            Grün nur, wenn jeder Fehlschlag einzeln besteht – echte Fehler scheitern auch einzeln.
                            Ein Test, der wegen „Port belegt“ übersprungen wird, zählt als Fehler (nichts still auslassen).
                            Arbeiter: FF_ARBEITER (Vorgabe: Hälfte der Kerne, höchstens 6); FF_ARBEITER=1 = wie früher.
  tests_laufen.py stempeln  merkt sich den getesteten Stand (.local/test-stempel)
  tests_laufen.py pruefen   Exit 0, wenn genau dieser Stand schon vollständig getestet ist (dann darf
                            make v3-deploy die Tests überspringen); sonst Exit 1

Der Stand = Inhalt aller versionierten Dateien in den Teilen, die aufs Gerät gehen, und den Tests. Nur ein
sauberer Stand (nichts geändert, nichts uncommittet) bekommt einen Stempel.
"""
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEILE = ["VERSION", "server", "web", "kiosk", "eingabe", "fernbedienung", "system", "install", "tests", "familyhub"]
STEMPEL = os.path.join(REPO, ".local", "test-stempel")
ZEITEN = os.path.join(REPO, ".local", "test-zeiten.json")
PORT_ERSTER = 8801                                   # Arbeiter 1 = 8801, 2 = 8811 … (8765 bleibt frei für make v3-lokal)


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout


def stand():
    """Prüfsumme des Stands oder None, wenn etwas geändert/uncommittet ist."""
    if git("status", "--porcelain", "--", *TEILE).strip():
        return None
    return hashlib.sha256(git("ls-files", "-s", "--", *TEILE).encode()).hexdigest()


def module():
    muster = re.compile(os.environ.get("FF_TESTMUSTER", "test_*.py").replace(".", r"\.").replace("*", ".*") + r"\Z")
    return sorted(n[:-3] for n in os.listdir(os.path.join(REPO, "tests")) if muster.match(n))


def ein_modul(name, port):
    """Eine Testdatei in eigenem Prozess. Rückgabe (ok, sekunden, anzahl, ausgabe)."""
    anfang = time.monotonic()
    umgebung = dict(os.environ, FF_TESTPORT=str(port), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-m", "unittest", "-v", name], cwd=os.path.join(REPO, "tests"),
                       capture_output=True, text=True, env=umgebung)
    text = r.stdout + r.stderr
    m = re.search(r"^Ran (\d+) tests?", text, re.M)
    belegt = re.findall(r"skipped '([^']*belegt[^']*)'", text)
    return r.returncode == 0 and not belegt, time.monotonic() - anfang, int(m.group(1)) if m else 0, text


def voll():
    os.chdir(REPO)
    try:
        zeiten = json.load(open(ZEITEN))
    except (OSError, ValueError):
        zeiten = {}
    liste = sorted(module(), key=lambda n: -zeiten.get(n, 60))          # Unbekannte mittig, Lange zuerst
    arbeiter = max(1, int(os.environ.get("FF_ARBEITER") or min(6, max(1, (os.cpu_count() or 2) // 2))))
    print("▶ %d Testdateien, %d Arbeiter parallel" % (len(liste), arbeiter), flush=True)
    aufgaben = queue.Queue()
    for n in liste:
        aufgaben.put(n)
    ergebnisse, sperre, anfang = {}, threading.Lock(), time.monotonic()

    def arbeite(nr):
        port = PORT_ERSTER + 10 * nr
        while True:
            try:
                n = aufgaben.get_nowait()
            except queue.Empty:
                return
            ok, dauer, anzahl, text = ein_modul(n, port)
            with sperre:
                ergebnisse[n] = (ok, dauer, anzahl, text)
                fertig = len(ergebnisse)
                print("  %s %-34s %5.0f s  (%d/%d)" % ("✓" if ok else "✗", n, dauer, fertig, len(liste)), flush=True)

    faeden = [threading.Thread(target=arbeite, args=(i,), daemon=True) for i in range(arbeiter)]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    zeiten.update({n: round(e[1], 1) for n, e in ergebnisse.items()})
    os.makedirs(os.path.dirname(ZEITEN), exist_ok=True)
    with open(ZEITEN, "w") as f:
        json.dump(zeiten, f, indent=1, sort_keys=True)
    summe = sum(e[2] for e in ergebnisse.values())
    print("▶ %d Tests in %.1f Minuten (nacheinander wären es %.1f Minuten)" %
          (summe, (time.monotonic() - anfang) / 60, sum(e[1] for e in ergebnisse.values()) / 60), flush=True)
    kaputt = sorted(n for n, e in ergebnisse.items() if not e[0])
    if not kaputt:
        return 0
    print("\n▶ %d Testdateien mit Fehlschlägen – jede läuft jetzt einzeln noch einmal (ohne Last):" % len(kaputt), flush=True)
    echt = []
    for n in kaputt:
        ok, _, _, text = ein_modul(n, PORT_ERSTER)
        print("  %s %s" % ("✓ einzeln grün (Ausreißer unter Last)" if ok else "✗ scheitert auch einzeln", n), flush=True)
        if not ok:
            echt.append((n, text))
    for n, text in echt:
        print("\n=== %s ===\n%s" % (n, text[-4000:]))
    # 8.0.140: Ausreißer am Ende noch einmal gesammelt - wer öfter auftaucht, verdient einen Blick (Zeitabhängigkeit, Port).
    ausreisser = [n for n in kaputt if n not in {e[0] for e in echt}]
    if ausreisser:
        print("\n▶ Ausreißer unter Last (einzeln grün): " + ", ".join(ausreisser), flush=True)
    return 1 if echt else 0


def main():
    art = sys.argv[1] if len(sys.argv) > 1 else "voll"
    if art == "voll":
        sys.exit(voll())
    if art == "stempeln":
        s = stand()
        if not s:
            print("  – kein Test-Stempel: es gibt uncommittete Änderungen")
            return
        os.makedirs(os.path.dirname(STEMPEL), exist_ok=True)
        with open(STEMPEL, "w") as f:
            f.write(s + "\n")
        print("  ✓ Test-Stempel gesetzt (%s) – make v3-deploy überspringt für genau diesen Stand die Tests" % git("rev-parse", "--short", "HEAD").strip())
        return
    if art == "pruefen":
        s = stand()
        try:
            alt = open(STEMPEL).read().strip()
        except OSError:
            alt = ""
        sys.exit(0 if s and s == alt else 1)
    sys.exit("unbekannt: " + art)


if __name__ == "__main__":
    main()
