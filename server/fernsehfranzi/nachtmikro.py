"""9.0.11: Nachts misst der Server selbst am USB-Mikro, wie laut es ist (Lärm-Wache, laerm.py).

Vorher tat das die Seite im Browser. Ging der Fernseher nach 15 Minuten ohne Eingabe aus, lud der Kiosk die Schlafseite, und dort
bekam der Browser das Mikro nicht mehr auf: Die Messung endete fast jede Nacht nach einer Viertelstunde (Protokolle 16. bis 25.12.2026).
Jetzt liest ``parec`` das Mikro, unabhängig davon, was der Bildschirm zeigt. Es wird nichts gespeichert: Je Sekunde fünf kurze
Ausschnitte (43 ms) werden zu einer Zahl, die Töne selbst fallen sofort weg. Gibt es kein ``parec``, misst weiter die Seite."""
import array
import logging
import math
import os
import select
import shutil
import subprocess
import sys
import threading
import time

from .system import sitzungs_umgebung

log = logging.getLogger("fernsehfranzi.hub")

RATE, STUECK, FENSTER = 16000, 3200, 683          # 0,2 s Ton, davon 43 ms (wie 2048 Werte bei 48 kHz im Browser)
VERSTAERKUNG = 4                                  # wie web/js/spiele/mikro.js, damit das Einmessen weiter gilt
MINUTE = 300                                      # 5 Werte je Sekunde
WARTEN_S, PAUSE_S = 5, 30                         # so lange auf Ton warten; Abstand zwischen zwei Versuchen
FAKTOR = {"niedrig": 0.35, "mittel": 0.2, "hoch": 0.1}
STILLE = 1e-6
A = math.exp(-2 * math.pi * 85 / RATE)            # Hochpass 85 Hz: Brummen und Trittschall weg


def schwelle(messung, stufe="mittel"):
    """Ab hier zählt ein Wert als laut. Eingemessen wird nah am Mikro; aus dem Bett kommt davon nur ein Teil an."""
    grund, sprechen = messung.get("grund") or 0.02, messung.get("sprechen") or 0.15
    return max(grund * 2.5, grund + (sprechen - grund) * FAKTOR.get(stufe, FAKTOR["mittel"]))


def lautheit(roh):
    """Lautstärke (RMS, 0..4) der letzten 43 ms eines Stücks (16 bit, mono)."""
    w = array.array("h")
    w.frombytes(roh[-FENSTER * 2:])
    if sys.byteorder == "big":
        w.byteswap()
    if not w:
        return 0.0
    mittel = sum(w) / len(w)
    y, vorher, summe = 0.0, w[0] - mittel, 0.0
    for x in w:
        x -= mittel
        y = A * (y + x - vorher)
        vorher = x
        summe += y * y
    return VERSTAERKUNG * math.sqrt(summe / len(w)) / 32768


class Nachtmikro:
    def __init__(self, hub, schlaf=time.sleep, starten=None):
        self.hub, self.schlaf, self._starten = hub, schlaf, starten or self._parec
        self.misst = False

    # ------------------------------------------------------------ Mikro
    @staticmethod
    def _parec():
        """Prozess, der den Ton des USB-Mikros liefert, oder None."""
        umgebung = sitzungs_umgebung()
        if not umgebung or not shutil.which("parec") or not shutil.which("pactl"):
            return None
        env = dict(os.environ, LC_ALL="C", **umgebung)
        try:
            quellen = subprocess.run(["pactl", "list", "short", "sources"], capture_output=True, text=True, timeout=5, env=env).stdout
            name = next((z.split("\t")[1] for z in quellen.splitlines() if "\talsa_input.usb" in z), None)
            if not name:
                return None
            return subprocess.Popen(["parec", "--device=" + name, "--rate=%d" % RATE, "--channels=1", "--format=s16le", "--latency-msec=200",
                                     "--client-name=FernsehFranzi"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        except (OSError, subprocess.SubprocessError) as fehler:
            log.warning("Nacht-Mikro: %s", fehler)
            return None

    @staticmethod
    def _lies(p):
        """Ein Stück von 0,2 s oder b"", wenn nichts mehr kommt."""
        roh, fd = b"", p.stdout.fileno()
        while len(roh) < STUECK * 2:
            if not select.select([fd], [], [], WARTEN_S)[0]:
                return b""
            teil = os.read(fd, STUECK * 2 - len(roh))
            if not teil:
                return b""
            roh += teil
        return roh

    # ------------------------------------------------------------ Messen
    def messen(self):
        """Misst, solange die Lärm-Wache an ist und Franzi schläft. Rückgabe: False, wenn das Mikro nichts liefert."""
        p = self._starten()
        if p is None:
            return False
        geliefert = False
        try:
            while self.hub.franzi_laerm_an():
                grenze = schwelle(self.hub.mikro_messung(), self.hub.franzi()["laerm_stufe"])
                werte = []
                while len(werte) < MINUTE:
                    roh = self._lies(p)
                    if not roh:
                        log.warning("Nacht-Mikro: Es kommt kein Ton mehr an.")
                        return False
                    werte.append(lautheit(roh))
                    if not geliefert:
                        geliefert = self.misst = True
                        log.info("Nacht-Mikro: misst (Schwelle %.3f).", grenze)
                if max(werte) < STILLE:
                    self.hub.franzi_laerm_melden(None, None, True)
                    return False                                   # neu öffnen hilft manchmal
                self.hub.franzi_laerm_melden(min(1.0, sum(werte) / len(werte)), sum(w > grenze for w in werte) / len(werte))
            return True
        finally:
            self.misst = False
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()

    def schleife(self):
        while True:
            try:
                if self.hub.franzi_laerm_an():
                    self.messen()
            except Exception:   # noqa: BLE001 - die Wache darf nie ganz aufhören
                log.exception("Nacht-Mikro")
            self.schlaf(PAUSE_S)

    def starten(self):
        threading.Thread(target=self.schleife, daemon=True, name="nachtmikro").start()
