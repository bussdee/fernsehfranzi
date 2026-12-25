"""FernsehFranzi 8.0.286 - Erkennungs-Prozess der Sprachsteuerung (läuft in <daten>/sprache/venv mit vosk).

Wird von hoeren.Hoeren gestartet: ``python hoeren_dienst.py <modell-ordner>``. Nur Standardbibliothek + vosk, damit er
ohne den Server-Code auskommt. Protokoll über stdin/stdout:
  -> nach dem Laden eine Zeile {"bereit": true}
  <- je Auftrag eine JSON-Zeile {"saetze": [...], "laenge": N, "frei": true?}, danach N Bytes PCM (16 kHz, mono, s16le)
  -> {"text": "...", "sicher": 0..1, "unbekannt": [Sätze mit Wörtern, die das Modell nicht kennt]}
"""
import json
import sys

from vosk import KaldiRecognizer, Model, SetLogLevel

RATE = 16000


def wortsucher(modell):
    """Liefert wort -> bekannt?. vosk 0.3.45 nennt die Methode vosk_model_find_word, neuere find_word.
    Fehlen beide, gelten alle Wörter als bekannt (Vosk überspringt unbekannte Wörter der Grammatik selbst)."""
    suche = getattr(modell, "vosk_model_find_word", None) or getattr(modell, "find_word", None)
    if suche is None:
        return lambda w: True
    return lambda w: suche(w) >= 0


def main():
    SetLogLevel(-1)
    modell = Model(sys.argv[1])
    raus = sys.stdout
    raus.write(json.dumps({"bereit": True}) + "\n")
    raus.flush()
    rein = sys.stdin.buffer
    bekannt = {}
    kennt = wortsucher(modell)
    while True:
        zeile = rein.readline()
        if not zeile:
            return
        try:
            auftrag = json.loads(zeile.decode("utf-8"))
            pcm = rein.read(int(auftrag["laenge"]))
        except (ValueError, KeyError):
            raus.write(json.dumps({"text": "", "sicher": 0, "fehler": "Auftrag unlesbar"}) + "\n")
            raus.flush()
            continue
        try:
            saetze, unbekannt = [], []
            for s in auftrag.get("saetze") or []:
                ok = all(bekannt[w] if w in bekannt else bekannt.setdefault(w, kennt(w)) for w in s.split())
                (saetze if ok else unbekannt).append(s)
            erkenner = (KaldiRecognizer(modell, RATE) if auftrag.get("frei")            # v9: Diktat - alle Wörter des Modells
                        else KaldiRecognizer(modell, RATE, json.dumps(saetze + ["[unk]"], ensure_ascii=False)))
            erkenner.SetWords(True)
            erkenner.AcceptWaveform(pcm)
            ergebnis = json.loads(erkenner.FinalResult())
            worte = [w for w in ergebnis.get("result") or [] if w.get("word") != "[unk]"]
            text = " ".join(w["word"] for w in worte)
            sicher = min((float(w.get("conf", 0)) for w in worte), default=0.0)
            antwort = {"text": text, "sicher": round(sicher, 3), "unbekannt": unbekannt}
        except Exception as fehler:  # ein kaputter Auftrag darf den Dienst nicht beenden
            antwort = {"text": "", "sicher": 0, "fehler": f"{type(fehler).__name__}: {fehler}"}
        raus.write(json.dumps(antwort, ensure_ascii=False) + "\n")
        raus.flush()


if __name__ == "__main__":
    main()
