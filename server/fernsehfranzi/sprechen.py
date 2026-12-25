"""FernsehFranzi 8.0.263 - eigene Englisch-Wörter der Eltern mit Piper auf dem Gerät vorsprechen lassen.

Die eingebauten Wörter liegen als fertige Dateien in web/klang/englisch/ (am Entwicklungsrechner erzeugt). Für die
Schulwörter, die die Eltern selbst eintragen, spricht der Fernseher selbst - wenn Piper im Datenordner liegt:

    <daten>/piper/piper/piper        das Programm (Release „piper_linux_armv7l.tar.gz“ dort entpackt)
    <daten>/piper/*.onnx (+ .json)   eine englische Stimme, z. B. en_GB-cori-medium

Fehlt das, bleibt alles wie bisher (Wörter ohne Ton). Erzeugt wird im Hintergrund, ein Wort nach dem anderen, mit
niedriger Priorität (nice); fertige Dateien: <daten>/englisch-ton/<name>.wav. Nichts geht ins Netz.
"""
import glob
import logging
import os
import re
import subprocess
import threading

log = logging.getLogger("fernsehfranzi.sprechen")

ORDNER = "englisch-ton"
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
ZEIT_S = 60                                  # je Wort höchstens (Pi 3, erster Start lädt die Stimme)


def name_fuer(wort):
    """Dateiname - gleiche Regel wie tonName() in englisch.js und werkzeuge/englisch_ton.py."""
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(wort).lower())).strip("-")


def piper(daten):
    """(programm, stimme) oder None."""
    prog = os.path.join(daten, "piper", "piper", "piper")
    stimmen = sorted(glob.glob(os.path.join(daten, "piper", "*.onnx")))
    if os.path.isfile(prog) and os.access(prog, os.X_OK) and stimmen:
        return prog, stimmen[0]
    return None


def liste(daten, woerter):
    """{wort: name} für alle Wörter, deren Datei schon fertig ist."""
    aus = {}
    for w in woerter:
        n = name_fuer(w)
        if n and os.path.isfile(os.path.join(daten, ORDNER, n + ".wav")):
            aus[w] = n
    return aus


def datei(daten, name):
    if not isinstance(name, str) or not NAME.fullmatch(name) or len(name) > 80:
        return None
    p = os.path.join(daten, ORDNER, name + ".wav")
    return p if os.path.isfile(p) else None


class Sprecher:
    """Erzeugt fehlende Tondateien im Hintergrund. starte(woerter) darf oft gerufen werden."""

    def __init__(self, daten, ausfuehren=subprocess.run):
        self.daten, self.ausfuehren = daten, ausfuehren
        self.lock = threading.Lock()
        self.offen, self.laeuft, self.fehler = [], False, ""

    def stand(self, woerter):
        p = piper(self.daten)
        fertig = len(liste(self.daten, woerter))
        return {"piper": bool(p), "fertig": fertig, "gesamt": len({name_fuer(w) for w in woerter if name_fuer(w)}),
                "laeuft": self.laeuft, "fehler": self.fehler}

    def starte(self, woerter, warten=False):
        if not piper(self.daten):
            return False
        with self.lock:
            neu = [w for w in woerter if name_fuer(w) and w not in self.offen and not liste(self.daten, [w])]
            self.offen += neu
            if self.laeuft or not self.offen:
                return bool(self.offen)
            self.laeuft = True
        t = threading.Thread(target=self._arbeite, name="piper", daemon=True)
        t.start()
        if warten:
            t.join()
        return True

    def _arbeite(self):
        try:
            while True:
                with self.lock:
                    if not self.offen:
                        self.laeuft = False
                        return
                    wort = self.offen.pop(0)
                self._sprich(wort)
        except Exception as e:                          # nie den Server stören
            log.warning("Piper: %s", e)
            with self.lock:
                self.laeuft, self.offen = False, []

    def _sprich(self, wort):
        p = piper(self.daten)
        if not p:
            return
        ziel = os.path.join(self.daten, ORDNER)
        os.makedirs(ziel, exist_ok=True)
        name = name_fuer(wort)
        tmp = os.path.join(ziel, name + ".neu.wav")
        try:
            r = self.ausfuehren(["nice", "-n", "15", p[0], "--model", p[1], "--output_file", tmp], input=wort.encode("utf-8"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=ZEIT_S, check=False)
            if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 1000:
                os.replace(tmp, os.path.join(ziel, name + ".wav"))
                self.fehler = ""
            else:
                self.fehler = (getattr(r, "stderr", b"") or b"").decode("utf-8", "replace").strip()[-200:] or "Piper lieferte keinen Ton."
                log.warning("Piper „%s“: %s", wort, self.fehler)
        except (OSError, subprocess.TimeoutExpired) as e:
            self.fehler = str(e)[:200]
            log.warning("Piper „%s“: %s", wort, e)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
