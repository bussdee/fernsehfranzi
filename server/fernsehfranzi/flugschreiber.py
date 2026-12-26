"""9.0.12: Flugschreiber - alle 20 Sekunden eine Zeile über den Zustand des Geräts nach <daten>/logs/geraet.log.

Am 26.12.2026 blieb der Pi mitten in einer Lernrunde ganz stehen, und nichts verriet, warum. Jede Zeile geht deshalb sofort auf die
Karte (fsync), damit die letzten Sekunden vor einem Stillstand erhalten bleiben. Es stehen nur Gerätewerte und die Kennung der
offenen App darin, keine Inhalte."""
import logging
import os
import shutil
import subprocess
import threading
import time

from . import hardware

log = logging.getLogger("fernsehfranzi.hub")

ABSTAND_S, GROESSE_MAX = 20, 1_000_000             # rund drei Tage, dazu eine ältere Datei


def _strom():
    """Rohwert von vcgencmd get_throttled (0x0 = alles gut) oder "-"."""
    try:
        return subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3, check=False).stdout.strip().split("=")[1]
    except (OSError, subprocess.SubprocessError, IndexError):
        return "-"


class Flugschreiber:
    def __init__(self, hub, ordner, proc="/proc", sys_="/sys", strom=_strom):
        self.hub, self.pfad, self.proc, self.sys, self.strom = hub, os.path.join(ordner, "logs", "geraet.log"), proc, sys_, strom

    def zeile(self):
        m = hardware._meminfo(self.proc)
        try:
            grad = "%.0f" % (int(hardware._lies(os.path.join(self.sys, "class", "thermal", "thermal_zone0", "temp"))) / 1000)
        except (TypeError, ValueError):
            grad = "-"
        app = self.hub.aktuell
        return "%s strom=%s grad=%s frei=%d auslagern=%d last=%s mikro=%d app=%s" % (
            self.hub.uhr().isoformat(sep=" ", timespec="seconds"), self.strom(), grad, m.get("MemAvailable", 0) >> 20, m.get("SwapFree", 0) >> 20,
            (hardware._lies(os.path.join(self.proc, "loadavg")) or "-").split()[0], bool(self.hub.nachtmikro and self.hub.nachtmikro.misst),
            app.get("id") if isinstance(app, dict) else app or "-")

    def schreiben(self, text):
        if os.path.exists(self.pfad) and os.path.getsize(self.pfad) > GROESSE_MAX:
            os.replace(self.pfad, self.pfad + ".1")
        with open(self.pfad, "a", encoding="utf-8") as f:
            f.write(text + "\n")
            f.flush()
            os.fsync(f.fileno())

    def schleife(self):
        pannen = 0
        while pannen < 5:                          # volle oder kaputte Karte: aufhören statt das Protokoll zu füllen
            try:
                self.schreiben(self.zeile())
                pannen = 0
            except Exception:   # noqa: BLE001 - darf den Server nie stören
                pannen += 1
                log.exception("Flugschreiber")
            time.sleep(ABSTAND_S)

    def starten(self):
        if not shutil.which("vcgencmd"):           # nur am Pi
            return
        self.schreiben("== Start von FernsehFranzi %s" % self.hub.version)
        threading.Thread(target=self.schleife, daemon=True, name="flugschreiber").start()
