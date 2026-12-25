"""FernsehFranzi 8.0.292 - Franzi spricht: deutsche Sätze mit Piper auf dem Gerät (ohne Netz).

Gebraucht wird dasselbe Piper-Programm wie für die Englisch-Wörter (sprechen.py) und eine deutsche Stimme:
    <daten>/piper/piper/piper          das Programm
    <daten>/piper/de/*.onnx (+ .json)  eine deutsche Stimme (die erste nach Namen) - Sebastian legt sie selbst dort ab
Fertige Sätze liegen in <daten>/franzi-stimme/<sha1>.wav (höchstens CACHE_MAX Dateien; die ältesten gehen zuerst).
Es wird immer nur ein Satz auf einmal erzeugt (Pi 3); vorab() bereitet Sätze im Hintergrund vor (z. B. alle Fragen
eines Gesprächs, während Franzi die erste noch sagt). Emojis und Sonderzeichen werden vor dem Sprechen entfernt.
8.0.303: Klang (Eltern wählen): Piper spricht etwas flotter, ffmpeg hebt die Tonhöhe ohne das Tempo zu ändern -
„kindlich“ (ab Werk), „hell“, „cartoon“ oder „natuerlich“ (Piper pur). Jeder Klang hat eigene Dateien im Zwischenspeicher.
"""
import glob
import hashlib
import logging
import os
import re
import subprocess
import threading
import wave

log = logging.getLogger("fernsehfranzi.stimme")

ORDNER = "franzi-stimme"
TEXT_MAX = 240
CACHE_MAX = 600
ZEIT_S = 45
VORAB_MAX = 40
# Klang: (Piper length_scale, Tonhöhen-Faktor, Tempo-Ausgleich) - Faktor × Ausgleich ≈ 1 hält das Tempo; length_scale 0,9 macht
# Franzi etwas flotter, beim Cartoon ist sie dazu noch ein bisschen schneller
KLAENGE = {"natuerlich": (1.0, 1.0, 1.0), "kindlich": (0.9, 1.22, 0.82), "hell": (0.9, 1.33, 0.76), "cartoon": (0.9, 1.5, 0.72)}
KLANG = "kindlich"
PROBE = "Hallo! Ich bin Franzi. Magst du heute mit mir reden? Das wird lustig!"
NAME = re.compile(r"[0-9a-f]{20}")


def stimme(daten):
    """(programm, stimme) oder None."""
    prog = os.path.join(daten, "piper", "piper", "piper")
    stimmen = sorted(glob.glob(os.path.join(daten, "piper", "de", "*.onnx")))
    if os.path.isfile(prog) and os.access(prog, os.X_OK) and stimmen:
        return prog, stimmen[0]
    return None


def sprechbar(text):
    """Nur Buchstaben, Ziffern und Satzzeichen - Emojis, Pfeile, Sternchen fallen weg; Leerraum zusammengezogen."""
    t = re.sub(r"\*[^*]*\*", " ", str(text or ""))           # *gähn* nicht vorlesen
    t = re.sub(r"[^\w\s.,!?;:'„“\"()\-–…]", " ", t)
    return " ".join(t.replace("_", " ").split())[:TEXT_MAX].strip()


def name_fuer(text):
    return hashlib.sha1(sprechbar(text).encode("utf-8")).hexdigest()[:20]


def abtastrate(wav):
    """Abtastrate der fertigen Piper-Datei (Stimmen „low“ 16000, „medium“ 22050)."""
    try:
        with wave.open(wav) as w:
            return w.getframerate()
    except (OSError, wave.Error, EOFError):
        return 22050


class Stimme:
    def __init__(self, daten, ausfuehren=subprocess.run, klang=lambda: KLANG):
        self.daten, self.ausfuehren, self.klang = daten, ausfuehren, klang
        self.lock = threading.Lock()              # ein Satz nach dem anderen
        self.warte, self.warte_lock, self.laeuft = [], threading.Lock(), False

    def bereit(self):
        return bool(stimme(self.daten))

    def _klang(self):
        k = self.klang()
        return k if k in KLAENGE else KLANG

    def pfad(self, text):
        k = self._klang()
        return os.path.join(self.daten, ORDNER, name_fuer(text) + ("" if k == "natuerlich" else "-" + k) + ".wav")

    def datei(self, text):
        """Pfad der fertigen Datei (erzeugt sie bei Bedarf) oder None (keine Stimme, leerer Text, Fehler)."""
        if not sprechbar(text) or not self.bereit():
            return None
        ziel = self.pfad(text)
        if os.path.isfile(ziel):
            return ziel
        with self.lock:
            if not os.path.isfile(ziel):
                self._erzeuge(sprechbar(text), ziel)
        return ziel if os.path.isfile(ziel) else None

    def _erzeuge(self, text, ziel):
        p = stimme(self.daten)
        if not p:
            return
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        tmp, hoch = ziel + ".neu", ziel + ".hoch.wav"
        laenge, faktor, tempo = KLAENGE[self._klang()]
        try:
            befehl = ["nice", "-n", "10", p[0], "--model", p[1], "--output_file", tmp]
            if laenge != 1.0:
                befehl += ["--length_scale", str(laenge)]
            r = self.ausfuehren(befehl, input=text.encode("utf-8"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=ZEIT_S, check=False)
            if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 500:
                if faktor != 1.0 and self._hoeher(tmp, hoch, abtastrate(tmp), faktor, tempo):
                    os.replace(hoch, tmp)
                os.replace(tmp, ziel)
                self._aufraeumen()
            else:
                log.warning("Franzis Stimme: %s", ((getattr(r, "stderr", b"") or b"").decode("utf-8", "replace").strip()[-200:]
                                                   or "Piper lieferte keinen Ton."))
        except (OSError, subprocess.TimeoutExpired) as e:
            log.warning("Franzis Stimme: %s", e)
        finally:
            for rest in (tmp, hoch):
                if os.path.exists(rest):
                    os.remove(rest)

    def _hoeher(self, quelle, ziel, rate, faktor, tempo):
        """Tonhöhe heben (ffmpeg: schneller abspielen, dann Tempo zurück). Klappt es nicht, bleibt der natürliche Klang."""
        try:
            r = self.ausfuehren(["nice", "-n", "10", "ffmpeg", "-loglevel", "error", "-y", "-i", quelle, "-af",
                                 "asetrate=%d,aresample=%d,atempo=%.3f" % (round(rate * faktor), rate, tempo), ziel],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=ZEIT_S, check=False)
            if r.returncode == 0 and os.path.isfile(ziel) and os.path.getsize(ziel) > 500:
                return True
            log.warning("Franzis Stimme (Klang): %s", (getattr(r, "stderr", b"") or b"").decode("utf-8", "replace").strip()[-200:])
        except (OSError, subprocess.TimeoutExpired) as e:
            log.warning("Franzis Stimme (Klang): %s", e)
        return False

    def _aufraeumen(self):
        dateien = sorted(glob.glob(os.path.join(self.daten, ORDNER, "*.wav")), key=os.path.getmtime)   # alle Klänge zusammen
        for alt in dateien[:max(0, len(dateien) - CACHE_MAX)]:
            try:
                os.remove(alt)
            except OSError:
                pass

    def vorab(self, texte):
        """Sätze im Hintergrund vorbereiten (höchstens VORAB_MAX auf einmal). Gibt zurück, wie viele noch fehlen."""
        if not self.bereit():
            return 0
        neu = [t for t in dict.fromkeys(sprechbar(t) for t in (texte or [])[:VORAB_MAX]) if t and not os.path.isfile(self.pfad(t))]
        with self.warte_lock:
            self.warte = list(dict.fromkeys(self.warte + neu))[:VORAB_MAX]
            if self.laeuft or not self.warte:
                return len(self.warte)
            self.laeuft = True

        def arbeiten():
            try:
                while True:
                    with self.warte_lock:
                        if not self.warte:
                            self.laeuft = False
                            return
                        t = self.warte.pop(0)
                    self.datei(t)
            except Exception as e:                       # noqa: BLE001 - nie den Server stören
                log.warning("Franzis Stimme (vorab): %s", e)
                with self.warte_lock:
                    self.laeuft, self.warte = False, []
        threading.Thread(target=arbeiten, name="franzi-stimme", daemon=True).start()
        return len(neu)
