"""8.0.186: Hardware-Infos für den Elternbereich (Gerät → 📊 Hardware) - nur auf Knopfdruck.

Liest ausschließlich kleine Dateien aus /proc und /sys (kein Dauer-Messen, kein Hintergrund-Thread). Die CPU-Auslastung
wird aus zwei Blicken auf /proc/stat im Abstand von ``pause`` Sekunden berechnet. ``vcgencmd`` (nur am Raspberry Pi)
fragt einmal nach Unterspannung/Drosselung. Fehlt eine Angabe (anderer Rechner, Test), bleibt sie einfach leer.
"""
import logging
import os
import shutil
import subprocess
import time

log = logging.getLogger("fernsehfranzi.hardware")

PROZESSE_MAX = 5


def _lies(pfad):
    try:
        with open(pfad, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _cpu_zeiten(proc):
    """(gesamt, leerlauf) aus der ersten Zeile von /proc/stat."""
    text = _lies(os.path.join(proc, "stat"))
    if not text or not text.startswith("cpu "):
        return None
    werte = [int(x) for x in text.splitlines()[0].split()[1:]]
    leer = werte[3] + (werte[4] if len(werte) > 4 else 0)               # idle + iowait
    return sum(werte[:8]), leer


def _meminfo(proc):
    text = _lies(os.path.join(proc, "meminfo")) or ""
    aus = {}
    for zeile in text.splitlines():
        teile = zeile.split()
        if len(teile) >= 2 and teile[1].isdigit():
            aus[teile[0].rstrip(":")] = int(teile[1]) * 1024
    return aus


def _prozesse(proc, seite):
    """Die größten Programme nach Arbeitsspeicher (Name, Bytes) - Namen gleicher Programme zusammengezählt."""
    summen = {}
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return []
    for pid in pids:
        statm, name = _lies(os.path.join(proc, pid, "statm")), _lies(os.path.join(proc, pid, "comm"))
        if not statm or not name:
            continue
        try:
            rss = int(statm.split()[1]) * seite
        except (IndexError, ValueError):
            continue
        name = name.strip()[:30]
        if rss:
            summen[name] = summen.get(name, 0) + rss
    return [{"name": n, "bytes": b} for n, b in sorted(summen.items(), key=lambda x: -x[1])[:PROZESSE_MAX]]


def _gedrosselt():
    """vcgencmd get_throttled → Text oder None (kein Pi). Bits: 0 Unterspannung jetzt, 2 gedrosselt jetzt, 16/18 seit dem Start."""
    if not shutil.which("vcgencmd"):
        return None
    try:
        aus = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2, check=False).stdout
        wert = int(aus.strip().split("=")[1], 16)
    except (OSError, subprocess.SubprocessError, IndexError, ValueError) as fehler:
        log.warning("Hardware: vcgencmd ging nicht (%s).", fehler)
        return None
    teile = []
    if wert & 0x1:
        teile.append("⚡ Unterspannung jetzt – Netzteil prüfen")
    elif wert & 0x10000:
        teile.append("⚡ Seit dem Start einmal Unterspannung")
    if wert & 0x4:
        teile.append("🔥 gerade gedrosselt")
    elif wert & 0x40000:
        teile.append("Seit dem Start einmal gedrosselt")
    return " · ".join(teile) or "✔ Strom und Takt in Ordnung"


def abfragen(daten_ordner, proc="/proc", sys_="/sys", pause=0.5, drossel=_gedrosselt):
    """Ein Blick auf die Hardware. Dauert etwa ``pause`` Sekunden (für die CPU-Auslastung)."""
    vorher = _cpu_zeiten(proc)
    time.sleep(pause)
    nachher = _cpu_zeiten(proc)
    cpu = None
    if vorher and nachher and nachher[0] > vorher[0]:
        cpu = round(100 * (1 - (nachher[1] - vorher[1]) / (nachher[0] - vorher[0])))
    mem = _meminfo(proc)
    last = (_lies(os.path.join(proc, "loadavg")) or "").split()[:3]
    uptime = (_lies(os.path.join(proc, "uptime")) or "").split()
    temp = _lies(os.path.join(sys_, "class", "thermal", "thermal_zone0", "temp"))
    takt = _lies(os.path.join(sys_, "devices", "system", "cpu", "cpu0", "cpufreq", "scaling_cur_freq"))
    modell = (_lies(os.path.join(proc, "device-tree", "model")) or "").strip("\x00\n ")
    if not modell:
        modell = next((z.split(":", 1)[1].strip() for z in (_lies(os.path.join(proc, "cpuinfo")) or "").splitlines()
                       if z.startswith("model name")), "")
    platz = []
    for name, pfad in (("System", "/"), ("Daten", daten_ordner)):
        try:
            u = shutil.disk_usage(pfad)
            platz.append({"name": name, "gesamt": u.total, "frei": u.free})
        except OSError:
            pass
    try:
        seite = os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError):
        seite = 4096
    return {
        "modell": modell,
        "kerne": os.cpu_count() or 0,
        "cpu_prozent": cpu,
        "last": [float(x) for x in last] if len(last) == 3 else [],
        "takt_mhz": int(takt) // 1000 if takt and takt.strip().isdigit() else None,
        "temperatur": round(int(temp) / 1000, 1) if temp and temp.strip().lstrip("-").isdigit() else None,
        "ram_gesamt": mem.get("MemTotal"), "ram_frei": mem.get("MemAvailable"),
        "swap_gesamt": mem.get("SwapTotal"), "swap_frei": mem.get("SwapFree"),
        "laufzeit_s": int(float(uptime[0])) if uptime else None,
        "platz": platz,
        "prozesse": _prozesse(proc, seite),
        "strom": drossel(),
    }
