#!/usr/bin/env python3
"""FernsehFranzi 3.0 - Kiosk (ersetzt kiosk.sh). Läuft in der labwc-Sitzung des Kiosk-Benutzers.

Besitzer von Chromium und Desktop-Apps (docs/ENTWICKLUNG.md, „Wer besitzt was“):
  * startet Chromium im Kiosk-Modus und steuert ihn über die DevTools-**Pipe**
    (--remote-debugging-pipe: kein offener Port, keine Erweiterung nötig)
  * holt Aufträge vom Server (lange Abfrage): Seite öffnen, zur Startseite, Hinweis einblenden,
    Desktop-App starten, Linux-Desktop (nur Eltern, nach PIN)
  * meldet die aktuelle Adresse an den Server (Zeitkonto: welche App läuft)
  * startet Chromium nach einem Absturz neu, lädt sich nach einem Update selbst neu
  * v9: startet für YouTube ein zweites, normales Chromium-Fenster (ohne Pipe und Erweiterung) und schließt es wieder
"""
import collections
import json
import logging
import logging.handlers
import os
import shlex
import signal
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

SERVER = "http://127.0.0.1:8765"
START = SERVER + "/"
RETRO_SEITE = SERVER + "/retro.html"     # 4.1: leichte Seite, solange ein Retro-Spiel läuft
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 8.0.72: Chromium-Cache auf der SD-Karte begrenzen (am Gerät waren es 1,2 GB). Anmeldungen liegen nicht im Cache.
CACHE_MAX = 100 * 1024 * 1024
GPU_SPEICHER_MB = 96              # 8.0.169: von 256 MB Grafikspeicher (CMA) bleibt Luft für Bildausgabe und Videos
# v9: YouTube-Fenster. Nur diese Seite darf es öffnen; Profil und Zwischenspeicher sind jedes Mal frisch.
YT_SEITE = "http://localhost:8765/yt-rahmen.html"
YT_ORDNER, YT_PROTOKOLL, YT_PROTOKOLL_MAX = "youtube-fenster", "youtube-fenster.log", 2_000_000
CACHE_AUFRAEUMEN_AB = 200 * 1024 * 1024
DESKTOP_MAX_S = 20 * 60
# 8.0.42: Anker, die die Test-Seite im Elternbereich am Fernseher öffnen darf (nichts anderes)
ANKER_ZURUECK = ("#spiel-kinderwelten", "#spiel-musikstudio/songbuch", "#spiel-bassabenteuer/songbuch")   # 8.0.52/8.1: nach STOP zurück in diese Seite statt nach „Zuhause“
ANKER_TEST = ("#sonne-1-huegel", "#sonne-1-ostsee", "#sonne-1-wald", "#nacht", "#gute-nacht", "#pause-60", "#schoner",
              "#spiel-franzi", "#bildrand", "#nachtbitte")                                        # 8.0.200: Prüfbild Bildrand
LABWC_RC = os.path.expanduser("~/.config/labwc/rc.xml")
STARTBILD_FERTIG = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "fernsehfranzi-startseite-da")      # 9.3.2: wie in startbild.py
REGEL_ANFANG, REGEL_ENDE = "<!-- KIOSK-PROGRAMM ANFANG -->", "<!-- KIOSK-PROGRAMM ENDE -->"

log = logging.getLogger("kiosk")


def programm_kennungen(befehl):
    """8.0.34: Fenster-Kennungen (app_id), unter denen ein Kiosk-Programm in labwc erscheint: Programmname ohne Pfad,
    bei „flatpak run …“ die Flatpak-Kennung. Leer, wenn nichts Sinnvolles zu finden ist."""
    try:
        teile = [t for t in shlex.split(befehl or "") if "=" not in t.split("/")[0] or t.startswith("-")]
    except ValueError:
        return []
    if teile and os.path.basename(teile[0]) == "env":
        teile = teile[1:]
    if not teile:
        return []
    name = os.path.basename(teile[0])
    if name == "flatpak" and "run" in teile:
        rest = [t for t in teile[teile.index("run") + 1:] if not t.startswith("-")]
        return rest[:1]
    kennungen = [name]
    if name.endswith("-browser"):
        kennungen.append(name[:-len("-browser")])
    return [k for k in kennungen if k and all(z.isalnum() or z in "._-" for z in k)]


# 8.0.245: Was in der Programm-Sandbox nicht startbar sein darf (Weg nach Linux): Terminals, Dateimanager, Browser, Hilfe.
SANDBOX_SPERREN = ("lxterminal", "x-terminal-emulator", "xterm", "uxterm", "foot", "qterminal", "konsole",
                   "gnome-terminal", "kitty", "alacritty", "pcmanfm", "pcmanfm-qt", "dolphin", "nautilus", "thunar",
                   "chromium", "chromium-browser", "firefox", "firefox-esr", "x-www-browser", "www-browser",
                   "xdg-open", "gio", "kioclient5", "kde-open5", "khelpcenter", "wf-panel-pi", "lxsession", "sudo",
                   "su", "pkexec", "systemctl", "raspi-config", "rp-prefapps", "pi-gpk-update-viewer")
SANDBOX_VERSTECKT = ("/home", "/root", "/media", "/mnt", "/srv", "/boot", "/tmp")


def sandbox_befehl(prog, umgebung, gibt_es=os.path.exists):
    """8.0.245: bubblewrap-Befehl für ein freies Programm (Tux Paint, Sonic Pi …). Das Programm sieht das System nur
    lesend, statt /home nur seinen eigenen Ordner (dort speichert es), hat kein Netz (außer netz=True) und kann weder
    ein Terminal noch einen Browser, Dateimanager oder sudo starten. Fenster (Wayland/XWayland) und Ton (PipeWire,
    Pulse) gehen über die durchgereichten Sockets; der Sitzungs-D-Bus nicht (sonst öffnet xdg-open Dinge außerhalb)."""
    home = prog["home"]
    lauf = umgebung.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid()
    b = ["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--proc", "/proc", "--die-with-parent",
         "--unshare-pid", "--unshare-ipc"]
    if not prog.get("netz"):
        b.append("--unshare-net")
    for ordner in SANDBOX_VERSTECKT:
        if gibt_es(ordner):
            b += ["--tmpfs", ordner]
    b += ["--bind", home, home, "--perms", "0700", "--tmpfs", lauf]          # 8.0.247: 0700 wie das Original (Qt prüft das)
    sockets = [umgebung.get("WAYLAND_DISPLAY") or "wayland-0", "pipewire-0", "pulse/native"]
    for name in sockets:
        pfad = os.path.join(lauf, name)
        if gibt_es(pfad):
            b += ["--bind", pfad, pfad]
    if gibt_es("/tmp/.X11-unix"):
        b += ["--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    xauth = umgebung.get("XAUTHORITY")              # 8.0.247: liegt unter /home (versteckt) - ohne sie kein X11-Fenster
    if xauth and gibt_es(xauth):
        b += ["--ro-bind", xauth, home + "/.Xauthority"]
    gesperrt = []
    # echte Datei sperren (Links wie x-terminal-emulator -> /etc/alternatives -> …)
    for ordner in ("/usr/bin", "/usr/local/bin", "/usr/sbin", "/bin", "/sbin"):
        for name in SANDBOX_SPERREN:
            pfad = os.path.realpath(os.path.join(ordner, name))
            if gibt_es(pfad) and pfad not in gesperrt and not pfad.startswith(SANDBOX_VERSTECKT):
                gesperrt.append(pfad)
                b += ["--ro-bind", "/dev/null", pfad]
    b += ["--setenv", "HOME", home, "--setenv", "XDG_CONFIG_HOME", home + "/.config",
          "--setenv", "XDG_DATA_HOME", home + "/.local/share", "--setenv", "XDG_CACHE_HOME", home + "/.cache",
          "--setenv", "XDG_RUNTIME_DIR", lauf, "--setenv", "QT_QPA_PLATFORM", "wayland;xcb",
          "--setenv", "XAUTHORITY", home + "/.Xauthority",
          "--setenv", "SDL_VIDEO_WAYLAND_WMCLASS", (prog.get("kennungen") or ["programm"])[0],
          "--unsetenv", "DBUS_SESSION_BUS_ADDRESS", "--unsetenv", "BROWSER", "--chdir", home, "--"]
    return b + list(prog["argv"])


def chromium_programm():
    return next((p for p in ("/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), "chromium")


def youtube_befehl(profil, url):
    """v9: normales Chromium-Fenster für YouTube, Schalter wie in der am Gerät bestandenen Probe (23.12.2026: 295 s ohne
    Fehler). Dazu nur --password-store=basic, sonst kann ein Passwort-Fenster aufgehen. Bewusst ohne Steuer-Pipe,
    Erweiterung und die übrigen Kiosk-Schalter: Mit ihnen brach YouTube nach etwa 44 s ab (Fehler 5)."""
    return [chromium_programm(), "--user-data-dir=" + profil, "--no-first-run", "--kiosk", "--noerrdialogs",
            "--autoplay-policy=no-user-gesture-required", "--enable-logging=stderr", "--v=0", "--password-store=basic", url]


def prozesse_mit_profil(profil, proc="/proc"):
    """PIDs, die genau dieses Chromium-Profil benutzen (Reste nach einem Absturz des Kiosks)."""
    gesucht, aus = ("--user-data-dir=" + profil).encode(), []
    for name in os.listdir(proc):
        if name.isdigit() and int(name) != os.getpid():
            try:
                with open(os.path.join(proc, name, "cmdline"), "rb") as f:
                    if gesucht in f.read().split(b"\0"):
                        aus.append(int(name))
            except OSError:
                continue                         # inzwischen beendet oder fremd
    return aus


def standard_ausgang(lauf=subprocess.run):
    """8.0.248: node.name des aktuellen Tonausgangs (HDMI, Kopfhörer …) oder "" bei Fehler."""
    try:
        r = lauf(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as fehler:
        log.warning("Tonausgang nicht lesbar: %s", fehler)
        return ""
    for zeile in (r.stdout or "").splitlines():
        teile = zeile.replace("*", " ").strip().split("=", 1)
        if len(teile) == 2 and teile[0].strip() == "node.name":
            return teile[1].strip().strip('"')
    return ""


def jack_verbindungen(ausgaenge, eingaenge, praefix, ziel):
    """8.0.248: Paare (Ausgang, Eingang) - out_1 -> playback_FL, out_2 -> playback_FR des Ziel-Ausgangs."""
    quellen = sorted(a for a in ausgaenge if a.startswith(praefix))[:2]
    senken = [ziel + ":playback_FL", ziel + ":playback_FR"]
    return [(q, z) for q, z in zip(quellen, senken) if z in eingaenge]


def einstellung_setzen(home, e):
    """8.0.272: Einstellung eines Programms vor dem Start festlegen (z. B. LMMS-Tonweg). Fehlt die Datei, legt das
    Programm sie beim ersten Start selbst an - dann gilt die Einstellung ab dem zweiten Start. Rückgabe: geändert?"""
    import re
    if not e:
        return False
    pfad = os.path.join(home, e["datei"])
    try:
        with open(pfad, encoding="utf-8") as f:
            alt = f.read()
    except OSError:
        return False
    neu = re.sub(e["suchen"], e["ersetzen"], alt)
    if neu == alt:
        return False
    with open(pfad, "w", encoding="utf-8") as f:
        f.write(neu)
    return True


def mikro_schleifen(text):
    """8.0.272: aus `pw-link -l` alle Verbindungen Mikro -> Lautsprecher (alsa_input…:capture -> …:playback).
    So eine Verbindung will der Fernseher nie (Rückkopplung) - nach jedem Programm wird sie getrennt."""
    paare, quelle = [], None
    for zeile in text.splitlines():
        if not zeile.strip():
            continue
        if not zeile.startswith(" "):
            quelle = zeile.strip()
            continue
        ziel = zeile.strip()
        if ziel.startswith("|->") and quelle and quelle.startswith("alsa_input.") and ":playback_" in ziel:
            paare.append((quelle, ziel[3:].strip()))
    return paare


def rc_mit_regeln(text, kennungen):
    """rc.xml mit (kennungen) oder ohne (leer) Fensterregel für Kiosk-Programme: Vollbild-groß und ohne Titelleiste.
    Nur diese Programme, nur solange sie laufen - der Eltern-Desktop bleibt unberührt. Idempotent."""
    if REGEL_ANFANG in text and REGEL_ENDE in text:
        vor, rest = text.split(REGEL_ANFANG, 1)
        text = vor.rstrip(" ") + rest.split(REGEL_ENDE, 1)[1].lstrip("\n")
    if not kennungen:
        return text
    regeln = "".join('    <windowRule identifier="%s" serverDecoration="no" skipTaskbar="yes">\n'
                     '      <action name="Maximize" />\n      <action name="Focus" />\n    </windowRule>\n' % k
                     for k in kennungen)
    block = "  %s\n  <windowRules>\n%s  </windowRules>\n  %s\n" % (REGEL_ANFANG, regeln, REGEL_ENDE)
    return text.replace("</openbox_config>", block + "</openbox_config>", 1)


TABLETT_ANFANG, TABLETT_ENDE = "<!-- ZEICHENTABLETT ANFANG -->", "<!-- ZEICHENTABLETT ENDE -->"


def rc_mit_tablett(text, drehen):
    """9.0.4: Zeichentablett andersherum (180 Grad) - labwc dreht die Stift-Fläche. 0 = Eintrag weg. Idempotent."""
    if TABLETT_ANFANG in text and TABLETT_ENDE in text:
        vor, rest = text.split(TABLETT_ANFANG, 1)
        text = vor.rstrip(" ") + rest.split(TABLETT_ENDE, 1)[1].lstrip("\n")
    if drehen != 180:
        return text
    block = "  %s\n  <tablet rotate=\"180\" />\n  %s\n" % (TABLETT_ANFANG, TABLETT_ENDE)
    return text.replace("</openbox_config>", block + "</openbox_config>", 1)


class Pipe:
    """DevTools-Protokoll über zwei Pipes (Chromium liest fd 3, schreibt fd 4; Nachrichten mit \\0)."""

    def __init__(self, schreiben, lesen):
        self.w, self.r = schreiben, lesen
        self.nr = 0
        self.lock = threading.Lock()
        self.antworten, self.warte = {}, threading.Condition()
        self.ereignisse = []                     # (methode, params, sessionId) an Abonnenten
        self.abonnenten = []
        threading.Thread(target=self._lesen, daemon=True).start()

    def senden(self, methode, params=None, sitzung=None, warten=5.0):
        with self.lock:
            self.nr += 1
            nr = self.nr
            nachricht = {"id": nr, "method": methode, "params": params or {}}
            if sitzung:
                nachricht["sessionId"] = sitzung
            os.write(self.w, json.dumps(nachricht).encode() + b"\0")
        if not warten:
            return None
        frist = time.monotonic() + warten
        with self.warte:
            while nr not in self.antworten:
                rest = frist - time.monotonic()
                if rest <= 0:
                    raise TimeoutError(methode)
                self.warte.wait(rest)
            antwort = self.antworten.pop(nr)
        if "error" in antwort:
            raise RuntimeError("%s: %s" % (methode, antwort["error"].get("message")))
        return antwort.get("result", {})

    def _lesen(self):
        puffer = b""
        while True:
            try:
                stueck = os.read(self.r, 65536)
            except OSError:
                stueck = b""
            if not stueck:
                with self.warte:
                    self.antworten[-1] = {"error": {"message": "Pipe geschlossen"}}
                    self.warte.notify_all()
                return
            puffer += stueck
            while b"\0" in puffer:
                roh, puffer = puffer.split(b"\0", 1)
                try:
                    nachricht = json.loads(roh)
                except ValueError:
                    continue
                if "id" in nachricht:
                    with self.warte:
                        self.antworten[nachricht["id"]] = nachricht
                        self.warte.notify_all()
                else:
                    for abo in self.abonnenten:
                        abo(nachricht.get("method"), nachricht.get("params", {}), nachricht.get("sessionId"))


HINWEIS_JS = """(() => {
  const id = "fernsehfranzi-hinweis";
  let box = document.getElementById(id);
  if (!box) {
    box = document.createElement("div");
    box.id = id;
    box.style.cssText = "position:fixed;left:50%;bottom:8vh;transform:translateX(-50%);z-index:2147483647;" +
      "background:#1f2a3d;color:#fff;border:2px solid rgba(255,255,255,.3);border-radius:18px;padding:16px 28px;" +
      "font:700 26px system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.5);pointer-events:none";
    document.documentElement.appendChild(box);
  }
  box.textContent = __TEXT__;
  clearTimeout(window.__ffHinweis);
  window.__ffHinweis = setTimeout(() => box.remove(), 30000);   /* 3.4: länger stehen lassen (Erinnerungen) */
})()"""


# 4.0: Plex mit dem Kinderprofil - in der Profilauswahl das Profil mit genau diesem Namen anklicken.
# Gesucht wird nur ein Element mit exakt diesem Text, das anklickbar ist; kein Treffer = nichts passiert.
PROFIL_JS = """(() => {
  const name = __NAME__;
  const kandidaten = [...document.querySelectorAll('button, a, [role="button"], [tabindex], [class*="User"], [class*="user"]')];
  for (const k of kandidaten) {
    const text = (k.innerText || k.textContent || '').trim();
    if (text === name) { k.click(); return true; }
  }
  return false;
})()"""


# 8.0.200: Bildrand-Ausgleich - viele Fernseher zeigen das Bild leicht vergrößert und schneiden die Ränder ab (Overscan).
# Der Kiosk verkleinert jede Seite (eigene und fremde) um __P__ % je Rand, mittig; am Rand bleibt der Seitenhintergrund.
RAND_JS = """(() => {
  const p = __P__, id = "fernsehfranzi-rand";
  const setze = () => {
    const wurzel = document.documentElement;
    if (!wurzel) return;
    let st = document.getElementById(id);
    if (!p) { if (st) st.remove(); return; }
    if (!st) { st = document.createElement("style"); st.id = id; wurzel.appendChild(st); }
    const s = (1 - p / 50).toFixed(3);
    st.textContent = "html{transform:scale(" + s + ")!important;transform-origin:50% 50%!important;" +
      "min-height:100vh}";
  };
  if (document.documentElement) setze(); else document.addEventListener("readystatechange", setze, { once: true });
})()"""


DIMMEN_JS = """(() => {
  const id = "fernsehfranzi-dimmen";
  let box = document.getElementById(id);
  const stufe = __STUFE__;
  if (!stufe) { if (box) box.remove(); return; }
  if (!box) {
    box = document.createElement("div");
    box.id = id;
    box.style.cssText = "position:fixed;inset:0;background:#000;pointer-events:none;z-index:2147483646";
    document.documentElement.appendChild(box);
  }
  box.style.opacity = stufe;
})()"""


class Kiosk:
    yt = None                        # v9: Nummer des offenen YouTube-Fensters (sein Prozess ist desktop_app)

    def __init__(self, daten):
        self.daten = daten
        self.chromium = None
        self.pipe = None
        self.ziel = None            # targetId der Seite
        self.sitzung = None         # sessionId (flatten)
        self.adresse = ""
        self.desktop_app = None
        self.desktop_modus = []     # Prozesse im Eltern-Desktop
        self.desktop_seit = 0.0
        self.regel_aktiv = True      # beim Start einmal aufräumen (Rest nach einem Absturz)
        self.letzter_auftrag = 0
        # 3.2: welche Hosts Chromium lädt bzw. die Whitelist blockiert (für die Eltern-Seite)
        self.domains = collections.defaultdict(lambda: {"anzahl": 0, "blockiert": 0})
        self.anfragen = {}           # requestId -> host
        self.domains_lock = threading.Lock()
        # 4.2: Während eines Retro-Spiels ist Chromium ganz aus (gibt ~400-600 MiB frei, Zelda/N64 brauchte das)
        self.retro_pause = threading.Event()
        self.start_anker = ""

    # ------------------------------------------------------------ Server
    def token(self):
        try:
            with open(os.path.join(self.daten, "kiosk-token")) as f:
                return f.read().strip()
        except OSError:
            return ""

    def server(self, pfad, daten=None, timeout=5):
        anfrage = urllib.request.Request(SERVER + pfad, headers={"X-FF-Token": self.token(),
                                                                 "Content-Type": "application/json"},
                                         data=None if daten is None else json.dumps(daten).encode(),
                                         method="GET" if daten is None else "POST")
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            return json.loads(antwort.read() or b"{}")

    # ------------------------------------------------------------ Chromium
    def chromium_befehl(self):
        return [chromium_programm(), "--kiosk", "--start-fullscreen", "--noerrdialogs", "--disable-infobars", "--no-first-run",
                "--hide-crash-restore-bubble", "--password-store=basic", "--check-for-update-interval=31536000",
                "--enable-spatial-navigation", "--remote-debugging-pipe",
                # Videos (Bass-Ecke, Hörspiele) starten ohne extra Tastendruck - sonst bleibt der Player stumm stehen
                "--autoplay-policy=no-user-gesture-required",
                "--disk-cache-size=%d" % CACHE_MAX,                                # 8.0.72
                # 8.0.169: Grafikspeicher begrenzen - lief er auf dem Pi 3 voll, setzte sich der Grafikchip zurück
                # (Fernseher sekundenlang schwarz, Kernel: „Failed to allocate from GEM DMA helper“, „Resetting GPU“)
                "--force-gpu-mem-available-mb=%d" % GPU_SPEICHER_MB,
                "--load-extension=" + os.path.join(CODE, "fernbedienung"),
                "--user-data-dir=" + os.path.join(self.daten, "chromium-profil")] + self.zusatz_schalter() + [START + self.start_anker]

    def chromium_einstellungen(self):
        """8.0.74: Schalter der Eltern (Erweiterte Einstellungen) aus einstellungen.json - nur lesen."""
        try:
            with open(os.path.join(self.daten, "einstellungen.json"), encoding="utf-8") as f:
                wert = json.load(f).get("chromium") or {}
            return wert if isinstance(wert, dict) else {}
        except (OSError, ValueError):
            return {}

    def aufloesung_soll(self):
        wahl = self.chromium_einstellungen().get("aufloesung", "720p")
        return wahl if wahl in AUFLOESUNGEN else "720p"

    def bildschirm_einstellen(self, lauf=subprocess.run):
        """8.0.81: Ausgabe auf die gewählte Auflösung stellen (wlr-randr, nur wenn sie abweicht). Rückgabe: geändert?"""
        try:
            r = lauf(["wlr-randr"], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as fehler:
            log.warning("Bildschirm: wlr-randr nicht nutzbar (%s).", fehler)
            return False
        if r.returncode != 0:
            return False
        ausgang, aktuell, modi = randr_lesen(r.stdout)
        ziel = AUFLOESUNGEN[self.aufloesung_soll()]
        if not ausgang or not aktuell or aktuell == ziel:
            return False
        if ziel not in modi:
            log.warning("Bildschirm: %s bietet %s nicht an - bleibt bei %s.", ausgang, ziel, aktuell)
            return False
        befehl = ["wlr-randr", "--output", ausgang, "--mode", ziel + "@60"] if ziel != "1920x1080" else \
                 ["wlr-randr", "--output", ausgang, "--preferred"]
        try:
            ok = lauf(befehl, capture_output=True, text=True, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        log.info("Bildschirm: %s von %s auf %s %s.", ausgang, aktuell, ziel, "gestellt" if ok else "NICHT gestellt (Fehler)")
        return ok

    def bildschirm_wache(self):
        while True:
            time.sleep(BILDSCHIRM_PRUEFEN_S)
            if not self.retro_pause.is_set():
                try:
                    self.bildschirm_einstellen()
                except Exception:   # noqa: BLE001 - darf den Kiosk nie stören
                    log.exception("Bildschirm-Wache")

    def zusatz_schalter(self):
        """8.0.74: Raspberry Pi OS setzt in /etc/chromium.d --force-renderer-accessibility (Verdacht: hohe Leerlauf-CPU).
        Mit dem Schalter der Eltern wird es für den Kiosk aufgehoben."""
        # 8.0.80: ab Werk aus (der Kinder-Fernseher braucht keinen Bildschirmleser); nur ein ausdrückliches false schaltet sie ein
        schalter = []
        if self.chromium_einstellungen().get("barrierefreiheit_aus", True) is not False:
            schalter.append("--disable-renderer-accessibility")
        # 8.0.91: Bei 720p ordnet Chromium die Seiten weiter wie bei 1920x1080 an (Faktor 2/3) und zeichnet nur 1280x720
        # Pixel. Ohne das wirkten Seiten mit festen Größen (Plex, Kavita, Lernseiten, eigene Seiten) „hineingezoomt“.
        if self.aufloesung_soll() == "720p":
            schalter.append("--force-device-scale-factor=0.6667")
        return schalter

    @staticmethod
    def startbild_beenden():
        """9.3.2: Chromium ist da - kiosk/startbild.py darf gehen."""
        try:
            with open(STARTBILD_FERTIG, "w"):
                pass
        except OSError as fehler:
            log.warning("Startbild: %s", fehler)

    def starte_chromium(self):
        zoom_zuruecksetzen(os.path.join(self.daten, "chromium-profil"))       # 8.0.159
        befehl_r, befehl_w = os.pipe()       # wir schreiben -> Chromium liest (fd 3)
        antwort_r, antwort_w = os.pipe()     # Chromium schreibt (fd 4) -> wir lesen

        def kind():
            # erst auf freie hohe Nummern, dann auf 3/4 (sonst überschreibt dup2 evtl. die andere Pipe)
            a, b = os.dup(befehl_r), os.dup(antwort_w)
            os.dup2(a, 3)
            os.dup2(b, 4)
        # 3 und 4 bleiben offen (subprocess schließt nach preexec_fn alle nicht genannten fds)
        self.chromium = subprocess.Popen(self.chromium_befehl(), pass_fds=(befehl_r, antwort_w, 3, 4),
                                         preexec_fn=kind, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(befehl_r)
        os.close(antwort_w)
        self.pipe = Pipe(befehl_w, antwort_r)
        self.pipe.abonnenten.append(self.ereignis)
        # Chromium braucht auf dem Pi 3 nach dem Hochfahren deutlich länger als 5 s bis zur ersten Antwort
        self.pipe.senden("Target.setDiscoverTargets", {"discover": True}, warten=45)
        self.verbinde_seite()
        log.info("Chromium gestartet (PID %s).", self.chromium.pid)
        self.start_anker = ""

    @staticmethod
    def waehle_seite(ziele):
        """8.0.140: die Kiosk-Seite unter den Chromium-Zielen - bevorzugt die eigene Startseite, nie Erweiterungs- oder
        DevTools-Seiten (eine Fernbedienungs-Erweiterung darf Hinweise und Dimmen nicht ins Leere laufen lassen)."""
        seiten = [t for t in ziele if t.get("type") == "page"
                  and not str(t.get("url", "")).startswith(("chrome-extension://", "devtools://", "chrome://extensions"))]
        eigene = [t for t in seiten if str(t.get("url", "")).startswith(SERVER)]
        return (eigene or seiten or [None])[0]

    def verbinde_seite(self):
        for _ in range(50):
            seite = self.waehle_seite(self.pipe.senden("Target.getTargets")["targetInfos"])
            if seite:
                self.ziel = seite["targetId"]
                self.adresse = seite.get("url", "")
                self.sitzung = self.pipe.senden("Target.attachToTarget",
                                                {"targetId": self.ziel, "flatten": True})["sessionId"]
                try:
                    self.pipe.senden("Network.enable", {}, sitzung=self.sitzung)
                except (RuntimeError, TimeoutError) as fehler:
                    log.warning("Netzwerk-Mitschnitt nicht verfügbar: %s", fehler)
                self.rand_skript = None
                self.bildrand()                                                   # 8.0.200
                return
            time.sleep(0.2)
        raise RuntimeError("Keine Chromium-Seite gefunden")

    def ereignis(self, methode, params, _sitzung):
        if methode == "Network.requestWillBeSent":
            host = urlsplit(params.get("request", {}).get("url", "")).hostname
            if host:
                with self.domains_lock:
                    self.anfragen[params.get("requestId")] = host
                    if len(self.anfragen) > 2000:
                        self.anfragen.clear()
                    self.domains[host]["anzahl"] += 1
            return
        if methode == "Network.loadingFailed":
            if "BLOCKED_BY_ADMINISTRATOR" in params.get("errorText", ""):
                with self.domains_lock:
                    host = self.anfragen.get(params.get("requestId"))
                    if host:
                        self.domains[host]["blockiert"] += 1
                if host and params.get("type") == "Document":      # 6.8.6: die Seite selbst ist gesperrt
                    threading.Thread(target=self.gesperrt_melden, args=(host,), daemon=True).start()
            return
        if methode == "Target.targetInfoChanged":
            info = params.get("targetInfo", {})
            if info.get("targetId") == self.ziel and info.get("url") != self.adresse:
                self.adresse = info.get("url", "")
                threading.Thread(target=self.melde_adresse, daemon=True).start()
                if getattr(self, "stufe", 0):
                    threading.Timer(2.0, lambda: self.dimmen(self.stufe)).start()

    def gesperrt_melden(self, host):
        """6.8.6: Sperre melden; dürfen die Eltern gefragt werden, steht auf der Sperrseite, wie es geht."""
        try:
            frage = self.server("/api/kiosk/gesperrt", {"host": host}).get("frage")
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Sperre nicht gemeldet: %s", fehler)
            return
        if frage:
            time.sleep(1.0)                    # die Sperrseite von Chromium erst fertig laden lassen
            try:
                self.hinweis("Diese Seite ist gesperrt. Drück ROT (Controller: Y), dann fragen wir Mama oder Papa.")
            except Exception as fehler:        # noqa: BLE001 - ein fehlender Hinweis darf nichts stören
                log.warning("Hinweis auf der Sperrseite: %s", fehler)

    def melde_adresse(self):
        try:
            self.server("/api/kiosk/ort", {"url": self.adresse})
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Adresse nicht gemeldet: %s", fehler)

    def oeffne(self, url):
        self.pipe.senden("Page.navigate", {"url": url}, sitzung=self.sitzung)
        self.fenster("fullscreen")

    def profil_waehlen(self, name, dauer_s=20):
        """Plex: Profilauswahl überspringen - höchstens dauer_s Sekunden lang nach dem Profil suchen."""
        ende = time.monotonic() + dauer_s
        while time.monotonic() < ende:
            time.sleep(1)
            try:
                antwort = self.pipe.senden("Runtime.evaluate", {"expression": PROFIL_JS.replace("__NAME__", json.dumps(name)),
                                                                "returnByValue": True}, sitzung=self.sitzung, warten=2)
            except (RuntimeError, TimeoutError):
                continue
            if (antwort or {}).get("result", {}).get("value") is True:
                log.info("Plex: Profil „%s“ gewählt.", name)
                return

    def hinweis(self, text):
        if self.adresse.startswith(START):
            return        # die Startseite zeigt Meldungen selbst
        self.pipe.senden("Runtime.evaluate", {"expression": HINWEIS_JS.replace("__TEXT__", json.dumps(text))},
                         sitzung=self.sitzung, warten=2)

    def rand_prozent(self):
        """8.0.200: Bildrand aus einstellungen.json (nur lesen)."""
        try:
            with open(os.path.join(self.daten, "einstellungen.json"), encoding="utf-8") as f:
                wert = (json.load(f).get("bildschirm") or {}).get("rand_prozent", 0)
        except (OSError, ValueError, AttributeError):
            return 0
        return wert if isinstance(wert, int) and not isinstance(wert, bool) and 0 <= wert <= 8 else 0

    def bildrand(self, prozent=None):
        """8.0.200: Ausgleich für jedes neue Dokument festlegen und sofort auf die offene Seite anwenden."""
        p = self.rand_prozent() if prozent is None else max(0, min(8, int(prozent)))
        js = RAND_JS.replace("__P__", json.dumps(p))
        try:
            if getattr(self, "rand_skript", None):
                self.pipe.senden("Page.removeScriptToEvaluateOnNewDocument", {"identifier": self.rand_skript}, sitzung=self.sitzung, warten=2)
                self.rand_skript = None
            if p:
                self.rand_skript = (self.pipe.senden("Page.addScriptToEvaluateOnNewDocument", {"source": js},
                                                     sitzung=self.sitzung, warten=2) or {}).get("identifier")
            self.pipe.senden("Runtime.evaluate", {"expression": js}, sitzung=self.sitzung, warten=2)
        except (RuntimeError, TimeoutError) as fehler:
            log.warning("Bildrand nicht gesetzt: %s", fehler)

    def dimmen(self, stufe):
        """Bildschirm abdunkeln (Gute-Nacht-Modus): schwarze, durchlässige Ebene über der Seite."""
        self.stufe = float(stufe or 0)
        self.pipe.senden("Runtime.evaluate", {"expression": DIMMEN_JS.replace("__STUFE__", json.dumps(self.stufe))},
                         sitzung=self.sitzung, warten=2)

    def fenster(self, zustand):
        """Chromium-Fenster: "fullscreen" oder "beiseite".
        8.0.253: Nie mehr minimieren. Unter Wayland darf sich ein Programm selbst minimieren, aber nicht wieder
        hervorholen - das darf nur labwc. Chromium nahm „wieder Vollbild“ an, blieb aber unsichtbar: schwarzer
        Bildschirm nach jedem Programm und nach dem Eltern-Desktop (am TV per grim-Bildschirmfoto nachgewiesen).
        „beiseite“ = kleines normales Fenster hinter dem maximierten Programm; zurück auf Vollbild darf Chromium selbst."""
        try:
            fenster = self.pipe.senden("Browser.getWindowForTarget", {"targetId": self.ziel})["windowId"]
            if zustand == "beiseite":
                self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"windowState": "normal"}})
                self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"width": 320, "height": 180}})
            elif getattr(self, "fenster_zustand", "fullscreen") != "fullscreen":
                self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"windowState": "normal"}})
                self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"windowState": "fullscreen"}})
            else:
                self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"windowState": zustand}})
            self.fenster_zustand = zustand
        except (RuntimeError, TimeoutError) as fehler:
            log.warning("Fenster %s: %s", zustand, fehler)

    # ------------------------------------------------------------ Desktop-Apps und Eltern-Desktop
    def starte_desktop_app(self, befehl):
        self.beende_desktop()
        teile = shlex.split(befehl)
        log.info("Desktop-App: %s", teile)
        self.fensterregel(programm_kennungen(befehl))
        self.desktop_app = subprocess.Popen(teile, start_new_session=True,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.fenster("beiseite")

    def starte_programm(self, prog):
        """8.0.245: freies Programm in der Sandbox (Auftrag vom Server, nur Programme aus programme.py)."""
        self.beende_desktop()
        try:
            if einstellung_setzen(prog["home"], prog.get("einstellung")):
                log.info("Programm %s: Einstellung %s festgelegt.", prog.get("id"), prog["einstellung"]["datei"])
        except (OSError, KeyError) as fehler:
            log.warning("Programm %s: Einstellung nicht gesetzt: %s", prog.get("id"), fehler)
        befehl = sandbox_befehl(prog, os.environ)
        log.info("Programm %s in der Sandbox: %s", prog.get("id"), prog.get("argv"))
        self.fensterregel([k for k in prog.get("kennungen") or [] if k and all(z.isalnum() or z in "._-" for z in k)])
        try:                               # 8.0.247: Ausgaben ins Protokoll des Programms (Fehlersuche ohne Pi-Eingriff)
            with open(os.path.join(prog["home"], "programm.log"), "w", encoding="utf-8") as protokoll:
                protokoll.write(" ".join(befehl) + "\n\n")
                protokoll.flush()
                self.desktop_app = subprocess.Popen(befehl, start_new_session=True,
                                                    stdout=protokoll, stderr=subprocess.STDOUT)
            self.programm_start = (prog.get("id"), time.monotonic())
        except OSError as fehler:          # CONTRACT 15: nicht still - melden, Startseite bleibt
            log.error("Programm %s nicht startbar: %s", prog.get("id"), fehler)
            self.fensterregel([])
            self.hinweis("Das Programm startet gerade nicht. Bitte Mama oder Papa holen.")
            try:
                self.server("/api/ort", {"app": None})
            except (urllib.error.URLError, OSError, ValueError):
                pass
            return
        self.fenster("beiseite")
        if prog.get("jack_ausgaenge"):
            threading.Thread(target=self.ton_verbinden, args=(prog["jack_ausgaenge"], self.desktop_app), daemon=True).start()

    # ------------------------------------------------------------ v9: YouTube im eigenen Fenster
    def yt_profil(self):
        return os.path.join(self.daten, YT_ORDNER)

    def youtube_reste(self):
        """Übrig gebliebenes YouTube-Fenster beenden und sein Profil löschen (vor jedem Start, nach jedem Ende)."""
        for sig, frist in ((signal.SIGTERM, 3.0), (signal.SIGKILL, 2.0)):
            pids = prozesse_mit_profil(self.yt_profil())
            for pid in pids:
                try:
                    os.kill(pid, sig)
                except OSError:
                    pass
            ende = time.monotonic() + frist
            while pids and time.monotonic() < ende:
                time.sleep(0.1)
                pids = prozesse_mit_profil(self.yt_profil())
            if not pids:
                break
            log.warning("YouTube-Fenster: Prozesse %s enden nicht von selbst.", pids)
        shutil.rmtree(self.yt_profil(), ignore_errors=True)

    def starte_youtube(self, url, nr):
        """Das Fenster legt sich vor den Kiosk und bekommt die Tasten von selbst: eingabe.py ist eine normale Tastatur, und
        die schreibt immer ins vorderste Fenster. Der Kiosk dahinter bleibt, wie er ist (dort steht die Liste)."""
        self.beende_desktop()
        if url.split("#")[0] != YT_SEITE:
            log.error("YouTube-Fenster: Adresse nicht erlaubt.")
            return self.youtube_zu_melden(nr)
        self.youtube_reste()
        self.yt = nr
        try:
            with open(os.path.join(self.daten, "logs", YT_PROTOKOLL), "wb"):
                pass                             # nur das letzte Fenster aufheben
            with open(os.path.join(self.daten, "logs", YT_PROTOKOLL), "ab") as protokoll:
                self.desktop_app = subprocess.Popen(youtube_befehl(self.yt_profil(), url), start_new_session=True,
                                                    stdin=subprocess.DEVNULL, stdout=protokoll, stderr=subprocess.STDOUT)
        except OSError as fehler:                # CONTRACT 15: melden statt still scheitern
            self.yt = None
            log.error("YouTube-Fenster nicht startbar: %s", fehler)
            return self.youtube_zu_melden(nr)
        log.info("YouTube-Fenster %s offen (PID %s).", nr, self.desktop_app.pid)

    def youtube_zu_melden(self, nr, von_selbst=True):
        try:
            self.server("/api/kiosk/youtube", {"fenster": nr, "von_selbst": von_selbst})
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("YouTube-Fenster zu, nicht gemeldet: %s", fehler)

    def ton_verbinden(self, praefix, prozess, warten_s=180):
        """8.0.248: Sonic Pi (SuperCollider über pw-jack) verbindet sich unter PipeWire mit keinem Lautsprecher.
        Sobald die Ausgänge da sind, mit dem aktuellen Tonausgang verbinden (pw-link). Fehler werden geloggt."""
        ende = time.monotonic() + warten_s
        while time.monotonic() < ende and prozess.poll() is None:
            time.sleep(2)
            try:
                aus = subprocess.run(["pw-link", "-o"], capture_output=True, text=True, timeout=5).stdout.split("\n")
                ein = subprocess.run(["pw-link", "-i"], capture_output=True, text=True, timeout=5).stdout.split("\n")
            except (OSError, subprocess.SubprocessError) as fehler:
                log.warning("pw-link nicht nutzbar: %s", fehler)
                return
            ziel = standard_ausgang()
            paare = jack_verbindungen([a.strip() for a in aus], {e.strip() for e in ein}, praefix, ziel)
            if len(paare) == 2:
                for q, z in paare:
                    r = subprocess.run(["pw-link", q, z], capture_output=True, text=True, timeout=5)
                    if r.returncode != 0 and "exist" not in (r.stderr or ""):
                        log.error("Ton %s -> %s nicht verbunden: %s", q, z, (r.stderr or "").strip())
                log.info("Ton von %s verbunden mit %s.", praefix, ziel)
                return
        if prozess.poll() is None:
            log.error("Ton für %s nach %d s nicht verbunden (Ausgänge oder Tonausgang fehlen).", praefix, warten_s)

    def beende_desktop(self, frist_s=3.0, von_selbst=False):
        yt, self.yt = self.yt, None
        laufend = [p for p in [self.desktop_app] + self.desktop_modus if p and p.poll() is None]
        for prozess in laufend:
            try:
                os.killpg(prozess.pid, signal.SIGTERM)
            except OSError:
                pass
        # 8.0.252: Tux Paint fängt SIGTERM ab (will speichern) und blieb unsichtbar im Vollbild - schwarzer Bildschirm.
        ende = time.monotonic() + frist_s
        for prozess in laufend:
            try:
                prozess.wait(max(0.1, ende - time.monotonic()))
            except subprocess.TimeoutExpired:
                log.warning("Programm (PID %s) endet nicht von selbst - hart beendet.", prozess.pid)
                try:
                    os.killpg(prozess.pid, signal.SIGKILL)
                    prozess.wait(2)
                except (OSError, subprocess.TimeoutExpired) as fehler:
                    log.error("Programm (PID %s) lässt sich nicht beenden: %s", prozess.pid, fehler)
        self.desktop_app, self.desktop_modus = None, []
        self.fensterregel([])
        if yt is not None:                       # v9: der Server weiß es meist schon, sonst (Wecker, Gute Nacht) erfährt er es hier
            self.youtube_reste()
            self.youtube_zu_melden(yt, von_selbst)
        elif laufend:
            self.mikro_schleifen_trennen()

    def mikro_schleifen_trennen(self):
        """8.0.272: nach einem Programm jede Verbindung Mikro -> Lautsprecher trennen (Rückkopplung 18.12. nach LMMS)."""
        try:
            text = subprocess.run(["pw-link", "-l"], capture_output=True, text=True, timeout=5).stdout
            for q, z in mikro_schleifen(text):
                r = subprocess.run(["pw-link", "-d", q, z], capture_output=True, text=True, timeout=5)
                log.warning("Mikro-Schleife %s -> %s %s.", q, z, "getrennt" if r.returncode == 0 else "NICHT getrennt: " + (r.stderr or "").strip())
        except (OSError, subprocess.SubprocessError) as fehler:
            log.warning("pw-link nicht nutzbar: %s", fehler)

    @staticmethod
    def rc_schreiben(alt, neu):
        if neu == alt:
            return
        with open(LABWC_RC + ".neu", "w", encoding="utf-8") as f:
            f.write(neu)
        os.replace(LABWC_RC + ".neu", LABWC_RC)
        pid = int(os.environ.get("LABWC_PID") or 0)
        if pid <= 0:
            raise OSError("LABWC_PID fehlt - labwc lädt die Regel erst beim nächsten Start")
        os.kill(pid, signal.SIGHUP)

    def tablett(self, drehen=None):
        """9.0.4: Zeichentablett drehen. Ohne Angabe aus einstellungen.json (nach einem Update ist rc.xml wieder die Vorlage)."""
        try:
            if drehen is None:
                with open(os.path.join(self.daten, "einstellungen.json"), encoding="utf-8") as f:
                    drehen = (json.load(f).get("tablett") or {}).get("drehen", 0)
            with open(LABWC_RC, encoding="utf-8") as f:
                alt = f.read()
            self.rc_schreiben(alt, rc_mit_tablett(alt, drehen))
        except (OSError, ValueError, AttributeError) as fehler:
            log.warning("Zeichentablett drehen (%s) nicht gesetzt: %s", drehen, fehler)

    def fensterregel(self, kennungen):
        """8.0.34: Kiosk-Programme im Vollbild (labwc-Fensterregel, nur für das laufende Programm). Fehler werden geloggt,
        das Programm startet trotzdem (dann eben im normalen Fenster)."""
        if not kennungen and not self.regel_aktiv:
            return
        try:
            with open(LABWC_RC, encoding="utf-8") as f:
                alt = f.read()
            self.rc_schreiben(alt, rc_mit_regeln(alt, kennungen))
            self.regel_aktiv = bool(kennungen)
            if kennungen:
                log.info("Vollbild-Regel für %s gesetzt.", ", ".join(kennungen))
        except (OSError, ValueError) as fehler:
            log.warning("Vollbild-Regel (%s) nicht gesetzt: %s", ", ".join(kennungen) or "entfernen", fehler)

    def eltern_desktop(self):
        try:
            einstellungen = json.load(open(os.path.join(self.daten, "einstellungen.json")))
            befehle = (einstellungen.get("desktop") or {}).get("befehle") or []
        except (OSError, ValueError):
            befehle = []
        if not befehle:
            befehle = ["/usr/bin/wf-panel-pi", "/usr/bin/pcmanfm --desktop --profile LXDE-pi"]
        self.beende_desktop()
        for befehl in befehle:
            try:
                self.desktop_modus.append(subprocess.Popen(shlex.split(befehl), start_new_session=True,
                                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            except OSError as fehler:
                log.warning("Desktop: %s nicht startbar: %s", befehl, fehler)
        self.desktop_seit = time.monotonic()
        self.fenster("beiseite")
        log.info("Eltern-Desktop geöffnet (zurück nach %d min oder über „Zur Startseite“).", DESKTOP_MAX_S // 60)

    def foto(self, nr):
        daten = {"nr": nr}
        if self.desktop_app or self.desktop_modus:
            daten["fehler"] = "Gerade läuft eine Desktop-App – davon gibt es kein Foto."
        else:
            try:
                daten["bild"] = self.pipe.senden("Page.captureScreenshot", {"format": "jpeg", "quality": 60},
                                                 sitzung=self.sitzung, warten=6)["data"]
            except (RuntimeError, TimeoutError, KeyError, TypeError, AttributeError) as fehler:
                daten["fehler"] = "Foto ging nicht (%s)." % fehler
        try:
            self.server("/api/kiosk/foto", daten, timeout=10)
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Foto nicht übergeben: %s", fehler)

    def kk_anmeldung(self, nr, adresse):
        """4.4: Anmelde-Cookie der Klassenkiste aus dem Kiosk-Profil (DevTools, Browser-Ebene) für den Karaoke-Player.
        Geht nur an den eigenen Server (127.0.0.1); der Server liest damit nur Liedliste und Musik."""
        daten = {"nr": nr}
        try:
            host = urlsplit(adresse).hostname or ""
            cookies = self.pipe.senden("Storage.getCookies", {}, warten=5).get("cookies", [])
            passend = [c for c in cookies if host and (c.get("domain", "").lstrip(".") == host or host.endswith("." + c.get("domain", "").lstrip(".")))]
            daten["cookie"] = "; ".join("%s=%s" % (c["name"], c["value"]) for c in passend if c.get("name"))
        except TimeoutError:
            # 8.0.179: Browser beschäftigt (Pi 3 kurz nach dem Hochfahren) - so melden, dass der Server nachfasst
            daten["fehler"] = "Der Fernseher antwortet gerade nicht. Bitte nochmal versuchen."
        except (RuntimeError, KeyError, TypeError, AttributeError) as fehler:
            daten["fehler"] = "Anmeldung nicht lesbar (%s)." % fehler
        try:
            self.server("/api/kiosk/kk-anmeldung", daten, timeout=10)
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Klassenkiste-Anmeldung nicht übergeben: %s", fehler)

    def kk_abmelden(self, adresse):
        """9.0.6: Anmeldung eines Erwachsenen bei der Klassenkiste vergessen (Cookies, Zwischenspeicher, Service Worker dieser Seite)."""
        teile = urlsplit(adresse)
        host = teile.hostname or ""
        if not host:
            return
        try:
            for c in self.pipe.senden("Storage.getCookies", {}, warten=5).get("cookies", []):
                domain = c.get("domain", "").lstrip(".")
                if c.get("name") and domain and (domain == host or host.endswith("." + domain)):
                    self.pipe.senden("Network.deleteCookies", {"name": c["name"], "domain": c["domain"], "path": c.get("path") or "/"}, sitzung=self.sitzung)
            self.pipe.senden("Storage.clearDataForOrigin", {"origin": "%s://%s" % (teile.scheme, teile.netloc), "storageTypes": "all"}, sitzung=self.sitzung)
        except (RuntimeError, TimeoutError, OSError, AttributeError) as fehler:
            log.warning("Klassenkiste: Anmeldung am Fernseher nicht entfernt (%s).", fehler)

    def zur_startseite(self, eltern=False, pause=0, anker=""):
        self.beende_desktop()
        if getattr(self, "fenster_zustand", "fullscreen") != "fullscreen":   # 8.0.250: Home holt die Startseite immer zurück
            self.fenster("fullscreen")
        anker = anker or ("#eltern" if eltern else ("#pause-%d" % int(pause) if pause else ""))
        self.oeffne(START + anker)

    # ------------------------------------------------------------ Aufträge
    def auftrag(self, a):
        art = a.get("art")
        log.info("Auftrag %s: %s", a.get("nr"), art)
        if art == "oeffne":
            self.beende_desktop()
            self.oeffne(a["url"])
            if a.get("profil"):
                threading.Thread(target=self.profil_waehlen, args=(a["profil"],), daemon=True).start()
        elif art == "schlafseite":        # 8.0.12: Fernseher aus - schwarze Seite, die (fast) nichts tut
            self.beende_desktop()
            self.oeffne(SERVER + "/schlaf.html")
        elif art == "startseite":
            anker = a.get("anker") if a.get("anker") in ANKER_ZURUECK else ""          # 8.0.52: zurück in die Seite
            self.zur_startseite(bool(a.get("eltern")), int(a.get("pause") or 0), anker=anker)
        elif art == "gute_nacht":         # 3.4: Gute-Nacht-Player auf der Startseite (automatisch = mit Alarmen)
            self.zur_startseite(anker="#gute-nacht-auto" if a.get("automatisch") else "#gute-nacht")
        elif art == "sonne":              # 4.0: Sonnenaufgang vor dem Wecken
            szene = a.get("szene") if a.get("szene") in ("huegel", "ostsee", "wald") else "huegel"     # 6.6: Weckszene
            self.zur_startseite(anker="#sonne-%d-%s" % (int(a.get("minuten") or 10), szene))
        elif art == "anker" and a.get("anker") in ANKER_TEST:      # 8.0.42: Test-Seite der Eltern
            self.zur_startseite(anker=a["anker"])
        elif art == "wecker":             # 3.5: Weckbildschirm
            self.zur_startseite(anker="#wecker")
        elif art == "nacht":              # 3.4: Countdown zu Beginn der Nachtruhe
            self.zur_startseite(anker="#nacht")
        elif art == "dimmen":
            self.dimmen(a.get("stufe", 0))
        elif art == "bildrand":           # 8.0.200: Eltern haben den Bildrand geändert
            self.bildrand(a.get("prozent", 0))
        elif art == "tablett":            # 9.0.4
            self.tablett(a.get("drehen", 0))
        elif art == "hinweis":
            self.hinweis(a.get("text", ""))
        elif art == "desktop" and isinstance(a.get("programm"), dict):     # 8.0.245
            self.starte_programm(a["programm"])
        elif art == "desktop":
            self.starte_desktop_app(a["befehl"])
        elif art == "youtube":            # v9: eigenes Fenster
            self.starte_youtube(str(a.get("url") or ""), a.get("fenster"))
        elif art == "youtube_zu":         # nur dieses Fenster - inzwischen kann schon das nächste offen sein
            if self.yt is not None and self.yt == a.get("fenster"):
                self.beende_desktop()
        elif art == "desktop_modus":
            self.eltern_desktop()
        elif art == "kk_anmeldung":       # 4.4: Karaoke mit den Liedern der Klassenkiste
            threading.Thread(target=self.kk_anmeldung, args=(int(a.get("kk") or 0), str(a.get("adresse") or "")), daemon=True).start()
        elif art == "kk_abmelden":        # 9.0.6: Eltern-Konto am Fernseher vergessen
            self.kk_abmelden(str(a.get("adresse") or ""))
        elif art == "neu_starten":        # 8.0.74: Chromium mit geänderten Schaltern neu starten (Startseite kommt wieder)
            if not self.retro_pause.is_set() and not self.desktop_modus and not self.desktop_app:
                try:
                    self.pipe.senden("Browser.close", {}, warten=5)
                except (RuntimeError, TimeoutError, OSError, AttributeError) as fehler:
                    log.warning("Chromium-Neustart ging nicht: %s", fehler)
        elif art == "leistung":           # 8.0.74: Leistung messen (Test-Seite der Eltern)
            threading.Thread(target=self.leistung_messen, args=(int(a.get("sekunden") or 30),), daemon=True).start()
        elif art == "foto":               # 4.1: Bildschirmfoto für die Eltern-Seite
            threading.Thread(target=self.foto, args=(int(a.get("foto") or 0),), daemon=True).start()

    def seiten_metriken(self):
        werte = self.pipe.senden("Performance.getMetrics", {}, sitzung=self.sitzung).get("metrics", [])
        return {m["name"]: m["value"] for m in werte if isinstance(m, dict) and "name" in m}

    def leistung_messen(self, sekunden=30):
        """8.0.74: CPU je Chromium-Prozess (aus /proc), dazu Layout-, Stil- und Skriptzeit der Seite über die Pipe."""
        sekunden = max(5, min(120, sekunden))
        ergebnis = {"sekunden": sekunden, "adresse": self.adresse[:200],
                    "barrierefreiheit_aus": "--disable-renderer-accessibility" in self.zusatz_schalter()}
        vorher_seite, vorher_cpu = {}, {}
        try:
            self.pipe.senden("Performance.enable", {}, sitzung=self.sitzung)
            vorher_seite = self.seiten_metriken()
        except (RuntimeError, TimeoutError, AttributeError) as fehler:
            ergebnis["fehler"] = "Seitenwerte nicht lesbar (%s)" % fehler
        pid = self.chromium.pid if self.chromium else 0
        vorher_cpu = prozess_ticks(pid)
        time.sleep(sekunden)
        nachher_cpu = prozess_ticks(pid)
        ticks = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        ergebnis["cpu"] = {art: round(100.0 * (nachher_cpu.get(art, 0) - vorher_cpu.get(art, 0)) / (ticks * sekunden), 1)
                           for art in nachher_cpu}
        if vorher_seite:
            try:
                nachher = self.seiten_metriken()
                ergebnis["seite"] = {k: round(nachher.get(k, 0) - vorher_seite.get(k, 0), 3) for k in
                                     ("TaskDuration", "ScriptDuration", "LayoutDuration", "RecalcStyleDuration",
                                      "LayoutCount", "RecalcStyleCount")}
                start = self.pipe.senden("Runtime.evaluate", {"expression": "window.FernsehFranzi && FernsehFranzi.startMs || null",
                                                              "returnByValue": True}, sitzung=self.sitzung)
                ergebnis["start_ms"] = start.get("result", {}).get("value")
            except (RuntimeError, TimeoutError, AttributeError) as fehler:
                ergebnis["fehler"] = "Seitenwerte nicht lesbar (%s)" % fehler
        try:
            ergebnis["last"] = [float(x) for x in open("/proc/loadavg").read().split()[:3]]
        except (OSError, ValueError):
            ergebnis["last"] = []
        try:
            ergebnis["temperatur"] = round(int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000, 1)
        except (OSError, ValueError):
            ergebnis["temperatur"] = None
        if not isinstance(ergebnis.get("start_ms"), (int, float)):
            ergebnis["start_ms"] = None
        try:
            self.server("/api/kiosk/leistung", ergebnis)
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Leistung nicht gemeldet: %s", fehler)
        return ergebnis

    def auftrags_schleife(self):
        try:
            self.letzter_auftrag = self.server("/api/kiosk/auftraege?nach=999999999")["letzte"]
        except (urllib.error.URLError, OSError, ValueError, KeyError):
            pass
        while True:
            try:
                antwort = self.server("/api/kiosk/auftraege?nach=%d&warten=20" % self.letzter_auftrag, timeout=30)
                for a in antwort.get("auftraege", []):
                    self.letzter_auftrag = max(self.letzter_auftrag, a["nr"])
                    try:
                        self.auftrag(a)
                    except Exception:   # noqa: BLE001
                        log.exception("Auftrag fehlgeschlagen: %s", a)
            except (urllib.error.URLError, OSError, ValueError):
                time.sleep(2)           # Server startet gerade

    def domains_melden(self):
        """Alle 30 s die gesammelten Hosts an den Server (der speichert sie für die Eltern-Seite)."""
        while True:
            time.sleep(30)
            with self.domains_lock:
                liste = [dict(host=h, **w) for h, w in self.domains.items()]
                self.domains.clear()
            if liste:
                try:
                    self.server("/api/kiosk/domains", {"domains": liste[:200]})
                except (urllib.error.URLError, OSError, ValueError) as fehler:
                    log.warning("Domains nicht gemeldet: %s", fehler)

    # ------------------------------------------------------------ 4.1: Retro-Spiel läuft -> Chromium entlasten
    def retro_wechsel(self, laeuft):
        """RetroPie gestartet: Chromium ganz beenden (4.2 - die leere Seite aus 4.1 sparte zu wenig; Chromium belegte
        weiter 400-600 MiB, Zelda/N64 ruckelte). Beendet: Chromium mit der Startseite wieder starten.
        Klappt das Beenden nicht, bleibt der Weg aus 4.1: leere, skriptlose Seite und Speicher freigeben."""
        if laeuft and not self.retro_pause.is_set() and self.adresse.startswith(START) and not self.desktop_modus:
            log.info("Retro-Spiel läuft: Chromium wird für das Spiel beendet.")
            self.retro_pause.set()
            try:
                self.pipe.senden("Browser.close", {}, warten=5)
            except (RuntimeError, TimeoutError, OSError) as fehler:
                log.warning("Chromium beenden ging nicht (%s) - nur leere Seite.", fehler)
                self.retro_pause.clear()
                self.pipe.senden("Page.navigate", {"url": RETRO_SEITE}, sitzung=self.sitzung)
                try:
                    self.pipe.senden("Memory.simulatePressureNotification", {"level": "critical"}, warten=5)
                except (RuntimeError, TimeoutError) as fehler2:
                    log.warning("Speicher freigeben: %s", fehler2)
                return
            if self.chromium:
                try:
                    self.chromium.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.chromium.terminate()
        elif not laeuft and self.retro_pause.is_set():
            log.info("Retro-Spiel beendet: Chromium startet wieder mit der Startseite.")
            self.start_anker = "#zurueck"
            self.retro_pause.clear()
        elif not laeuft and self.adresse.startswith(RETRO_SEITE):
            log.info("Retro-Spiel beendet: zurück zur Startseite.")
            self.zur_startseite(anker="#zurueck")

    def retro_wache(self):
        vorher = False
        while True:
            time.sleep(3)
            try:
                laeuft = bool(self.server("/api/status").get("running"))
            except (urllib.error.URLError, OSError, ValueError, AttributeError):
                continue
            if laeuft != vorher or (not laeuft and (self.retro_pause.is_set() or self.adresse.startswith(RETRO_SEITE))):
                try:
                    self.retro_wechsel(laeuft)
                    vorher = laeuft
                except (RuntimeError, TimeoutError, AttributeError) as fehler:
                    log.warning("Retro-Wechsel: %s", fehler)

    def youtube_aufpassen(self):
        """v9: Fenster von selbst zugegangen -> aufräumen und dem Server sagen. Das Protokoll bleibt klein."""
        nr, prozess = self.yt, self.desktop_app
        if prozess is not None and prozess.poll() is not None and nr is not None and self.yt == nr:
            log.warning("YouTube-Fenster %s von selbst zu (Code %s).", nr, prozess.returncode)
            self.beende_desktop(von_selbst=True)
            return
        try:
            pfad = os.path.join(self.daten, "logs", YT_PROTOKOLL)
            if os.path.getsize(pfad) > YT_PROTOKOLL_MAX:
                os.truncate(pfad, 0)
        except OSError:
            pass

    # 9.0.13: Stürzt die Seite ab, beendet sich ihr Prozess auf dem Pi 3 (32 Bit) nicht, sondern dreht sich endlos im Not-Aus-Befehl.
    # Chromium merkt davon nichts, das Bild steht, und keine Taste hilft (26.12.2026, 19:04 Uhr im Tonstudio).
    HERZSCHLAG_S, HAENGT_NACH_S = 10, 30

    def seite_lebt(self, warten=4):
        try:
            self.pipe.senden("Runtime.evaluate", {"expression": "1", "returnByValue": True}, sitzung=self.sitzung, warten=warten)
        except TimeoutError:
            return False
        except (RuntimeError, OSError, AttributeError):
            return True                           # antwortet noch (z. B. Seite wechselt gerade) oder startet gerade neu
        return True

    def haengt(self, takt=2.0):
        """True, wenn die Seite HAENGT_NACH_S lang nicht antwortet und ihr Prozess dabei rechnet. Nur warten (eine offene
        Rückfrage auf einer fremden Seite) zählt nicht."""
        chromium = self.chromium
        if chromium is None or chromium.poll() is not None or self.seite_lebt():
            return False
        rechnet = lambda: prozess_ticks(chromium.pid).get("renderer", 0)
        start, vorher = time.monotonic(), rechnet()
        while time.monotonic() - start < self.HAENGT_NACH_S:
            time.sleep(takt)
            if self.retro_pause.is_set() or self.chromium is not chromium or chromium.poll() is not None or self.seite_lebt():
                return False
        return rechnet() - vorher > 0.6 * (time.monotonic() - start) * os.sysconf("SC_CLK_TCK")

    def neu_nach_haenger(self):
        """Chromium samt Seitenprozessen hart beenden; laufen() startet es gleich neu."""
        chromium = self.chromium
        log.error("Die Seite antwortet nicht mehr und rechnet nur noch: Chromium wird neu gestartet (%s).", self.adresse.split("?")[0][:120])
        pids = prozess_kinder(chromium.pid)
        chromium.kill()
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        try:
            self.server("/api/ort", {"app": None})
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Server nach dem Hänger: %s", fehler)

    def herzschlag(self):
        while True:
            time.sleep(self.HERZSCHLAG_S)
            try:
                if self.sitzung and not self.retro_pause.is_set() and self.haengt():
                    self.neu_nach_haenger()
                    time.sleep(60)                 # in Ruhe starten lassen
            except Exception:   # noqa: BLE001 - die Wache darf nie ganz aufhören
                log.exception("Herzschlag")

    def aufpassen(self):
        """Desktop-App beendet -> Startseite. Eltern-Desktop nach 20 min -> zurück in den Kiosk."""
        while True:
            time.sleep(1)
            if self.yt is not None:
                self.youtube_aufpassen()
                continue
            if self.desktop_app and self.desktop_app.poll() is not None:
                pid_, seit = getattr(self, "programm_start", (None, 0.0))
                if pid_ and time.monotonic() - seit < 15:      # 8.0.247: sofort beendet = Startfehler, nicht still
                    log.error("Programm %s nach %.0f s beendet (Code %s) - siehe programme/%s/programm.log",
                              pid_, time.monotonic() - seit, self.desktop_app.returncode, pid_)
                self.programm_start = (None, 0.0)
                self.desktop_app = None
                self.fensterregel([])
                try:
                    self.server("/api/ort", {"app": None})
                except (urllib.error.URLError, OSError, ValueError):
                    pass
                self.fenster("fullscreen")
            if self.desktop_modus and time.monotonic() - self.desktop_seit > DESKTOP_MAX_S:
                log.info("Eltern-Desktop: Zeit abgelaufen, zurück in den Kiosk.")
                self.zur_startseite()

    def laufen(self):
        stand = os.path.getmtime(os.path.abspath(__file__))
        cache_aufraeumen(os.path.join(self.daten, "chromium-profil"))
        self.fensterregel([])
        self.tablett()                           # 9.0.4
        self.youtube_reste()                     # v9: nach einem Absturz des Kiosks kann noch ein Fenster offen sein
        threading.Thread(target=self.auftrags_schleife, daemon=True).start()
        threading.Thread(target=self.aufpassen, daemon=True).start()
        threading.Thread(target=self.domains_melden, daemon=True).start()
        threading.Thread(target=self.retro_wache, daemon=True).start()
        threading.Thread(target=self.bildschirm_wache, daemon=True).start()          # 8.0.81
        threading.Thread(target=self.herzschlag, daemon=True).start()                # 9.0.13
        while True:
            try:
                self.bildschirm_einstellen()
                self.starte_chromium()
                self.startbild_beenden()
                self.chromium.wait()
                log.warning("Chromium beendet (Code %s).", self.chromium.returncode)
                if self.yt is not None:          # v9: die Liste dahinter ist weg - mit der Startseite neu anfangen
                    self.beende_desktop()
                    self.server("/api/ort", {"app": None})
            except Exception:   # noqa: BLE001
                log.exception("Chromium-Start fehlgeschlagen")
                if self.chromium and self.chromium.poll() is None:
                    self.chromium.kill()
            while self.retro_pause.is_set():          # 4.2: Retro-Spiel läuft - Chromium bleibt aus
                time.sleep(1)
            if os.path.getmtime(os.path.abspath(__file__)) != stand:
                log.info("kiosk.py wurde aktualisiert - lade neu.")
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])
            time.sleep(2)


# 8.0.81: Bildausgabe. Am Pi 3 zeichnet Chromium in 1920x1080 jedes Bild mit gut 2 Millionen Pixeln - das war in den
# Messungen der größte Posten (Zeichnen, Grafik, labwc). In 1280x720 sind es 2,25-mal weniger; der Fernseher skaliert hoch.
AUFLOESUNGEN = {"720p": "1280x720", "1080p": "1920x1080"}
BILDSCHIRM_PRUEFEN_S = 60       # kanshi stellt nach dem Aus-/Einschalten des Fernsehers wieder seine Vorgabe ein


def randr_lesen(text):
    """wlr-randr-Ausgabe -> (Ausgang, aktueller Modus "BxH", angebotene Modi {"BxH"})."""
    ausgang, aktuell, modi = "", "", set()
    for zeile in text.splitlines():
        if zeile and not zeile.startswith(" "):
            if ausgang:
                break                                   # nur der erste Ausgang (der Fernseher)
            ausgang = zeile.split()[0]
            continue
        teile = zeile.split()
        if len(teile) >= 2 and teile[1].startswith("px") and "x" in teile[0]:
            modi.add(teile[0])
            if "current" in zeile:
                aktuell = teile[0]
    return ausgang, aktuell, modi


def prozess_ticks(wurzel, proc="/proc"):
    """8.0.74: CPU-Zeit (utime+stime in Ticks) aller Prozesse unter `wurzel`, nach Art (browser, renderer, gpu, andere)."""
    eltern, zeiten, arten = {}, {}, {}
    try:
        namen = [n for n in os.listdir(proc) if n.isdigit()]
    except OSError:
        return {}
    for name in namen:
        try:
            with open(os.path.join(proc, name, "stat")) as f:
                rest = f.read().rsplit(")", 1)[1].split()
            with open(os.path.join(proc, name, "cmdline"), "rb") as f:
                befehl = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except (OSError, IndexError):
            continue
        pid = int(name)
        eltern[pid] = int(rest[1])
        zeiten[pid] = int(rest[11]) + int(rest[12])
        arten[pid] = ("renderer" if "--type=renderer" in befehl else "gpu" if "--type=gpu-process" in befehl
                      else "andere" if "--type=" in befehl else "browser")
    summe = {}
    for pid in zeiten:
        p, tiefe = pid, 0
        while p and p != wurzel and tiefe < 20:
            p, tiefe = eltern.get(p, 0), tiefe + 1
        if p == wurzel and wurzel:
            summe[arten[pid]] = summe.get(arten[pid], 0) + zeiten[pid]
    return summe


def prozess_kinder(wurzel, proc="/proc"):
    """9.0.13: PIDs aller Prozesse unter `wurzel` (ohne sie selbst)."""
    eltern = {}
    for name in os.listdir(proc):
        if name.isdigit():
            try:
                with open(os.path.join(proc, name, "stat")) as f:
                    eltern[int(name)] = int(f.read().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                continue
    aus, reihe = [], [wurzel]
    while reihe:
        p = reihe.pop()
        neu = [k for k, v in eltern.items() if v == p]
        aus += neu
        reihe += neu
    return aus


def ordner_groesse(pfad):
    gesamt = 0
    for wurzel, _ordner, dateien in os.walk(pfad):
        for name in dateien:
            try:
                gesamt += os.path.getsize(os.path.join(wurzel, name))
            except OSError:
                pass
    return gesamt


def cache_aufraeumen(profil, grenze=CACHE_AUFRAEUMEN_AB):
    """8.0.72: Vor dem Chromium-Start nur den HTTP-Cache leeren, wenn er zu groß ist.
    Nie das Profil selbst (Anmeldungen, Cookies, Local Storage), nie Code Cache oder Service Worker."""
    cache = os.path.join(profil, "Default", "Cache")
    if not os.path.isdir(cache):
        return False
    groesse = ordner_groesse(cache)
    if groesse <= grenze:
        return False
    import shutil
    shutil.rmtree(cache, ignore_errors=True)
    log.info("Chromium-Cache geleert (%d MB).", groesse // (1024 * 1024))
    return True


def zoom_zuruecksetzen(profil):
    """8.0.159: Chromium merkt sich einen Zoom je Adresse (Strg+Plus, Strg+Mausrad an einer Tastatur). Am Fernseher stand
    127.0.0.1 so auf 150 % - das hob den Faktor 0.6667 wieder auf, die Seiten hatten nur 1280x720 Platz und wurden
    abgeschnitten. Vor jedem Start (Chromium läuft dann nicht) alle gemerkten Zoom-Stufen löschen: jede Seite in 100 %."""
    datei = os.path.join(profil, "Default", "Preferences")
    try:
        with open(datei, encoding="utf-8") as f:
            daten = json.load(f)
    except (OSError, ValueError):
        return False
    partition = daten.get("partition")
    if not isinstance(partition, dict):
        return False
    geaendert = False
    for schluessel in ("per_host_zoom_levels", "default_zoom_level"):
        if partition.pop(schluessel, None) is not None:
            geaendert = True
    if not geaendert:
        return False
    neu = datei + ".neu"
    try:
        with open(neu, "w", encoding="utf-8") as f:
            json.dump(daten, f, separators=(",", ":"))
        os.replace(neu, datei)
    except OSError as fehler:
        log.warning("Zoom-Stufen nicht gelöscht (%s).", fehler)
        return False
    log.info("Gemerkte Zoom-Stufen gelöscht - alle Seiten in 100 %%.")
    return True


def main():
    daten = os.environ.get("FERNSEHFRANZI_DATEN") or os.path.expanduser("~/fernsehfranzi-daten")
    os.makedirs(os.path.join(daten, "logs"), exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.handlers.RotatingFileHandler(os.path.join(daten, "logs", "kiosk.log"), maxBytes=2_000_000, backupCount=2, encoding="utf-8")])
    Kiosk(daten).laufen()


if __name__ == "__main__":
    main()
