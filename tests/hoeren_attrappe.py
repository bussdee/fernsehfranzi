"""Nachbau des Erkennungs-Prozesses (hoeren_dienst.py) für Tests - gleiches Protokoll, ohne Vosk.
Die „Aufnahme“ beginnt mit b"TEXT:" und dem Satz (bis zum Null-Byte); b"ABSTURZ" beendet den Prozess.
Echte Aufnahmen (Browser-Test mit Test-Mikrofon): dann gilt der Satz aus HOEREN_ATTRAPPE_TEXT."""
import json
import os
import sys


def main():
    print(json.dumps({"bereit": True}), flush=True)
    rein = sys.stdin.buffer
    while True:
        zeile = rein.readline()
        if not zeile:
            return
        auftrag = json.loads(zeile)
        pcm = rein.read(auftrag["laenge"])
        if pcm.startswith(b"ABSTURZ"):
            sys.exit(3)
        text = pcm[5:].split(b"\0")[0].decode("utf-8") if pcm.startswith(b"TEXT:") else os.environ.get("HOEREN_ATTRAPPE_TEXT", "")
        saetze = auftrag["saetze"]
        unbekannt = [s for s in saetze if "xyzzy" in s]
        if auftrag.get("frei"):                              # Diktat: alles, was gesagt wurde
            print(json.dumps({"text": text, "sicher": 0.9, "unbekannt": []}, ensure_ascii=False), flush=True)
            continue
        print(json.dumps({"text": text if text in saetze else "", "sicher": 0.9 if text in saetze else 0,
                          "unbekannt": unbekannt}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
