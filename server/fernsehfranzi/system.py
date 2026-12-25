"""Systemaufrufe des Servers (RetroPie, Ton, RetroArch, Neustart).

Alles, was das Gerät verändert, läuft hier durch - geprüft und geloggt (Grundsatz 15, docs/ENTWICKLUNG.md).
Die Klasse lässt sich in Tests durch eine Attrappe ersetzen.
"""
import logging
import math
import os
import re
import socket
import struct
import subprocess
import threading
import tempfile
import time
import wave

log = logging.getLogger("fernsehfranzi.system")

SYSTEMCTL = "/usr/bin/systemctl"
RETROPIE_UNIT = "fernsehfranzi-retropie.service"
SPIEL_UNIT = "fernsehfranzi-spiel.service"          # 3.1: ein bestimmtes Spiel direkt starten
RETROARCH_PORT = 55355          # Netzwerkbefehle, nur localhost (network_cmd_enable)
LAUTSTAERKE = re.compile(r"(\d+)%")


def sitzungs_umgebung():
    runtime = "/run/user/%d" % os.getuid()
    if not os.path.isdir(runtime):
        return {}
    return {"XDG_RUNTIME_DIR": runtime, "DBUS_SESSION_BUS_ADDRESS": "unix:path=%s/bus" % runtime}


def ton_datei(name="ton", toene=((660, 0.15), (990, 0.2))):
    """Kurze Tonfolge als WAV, einmal erzeugt. Vorgabe: Zweiklang (Bestätigung beim Umschalten)."""
    pfad = os.path.join(tempfile.gettempdir(), "fernsehfranzi-%s-%d.wav" % (name, os.getuid()))
    if os.path.exists(pfad):
        return pfad
    rate, proben = 22050, bytearray()
    for frequenz, dauer in toene:
        anzahl = int(rate * dauer)
        for i in range(anzahl):
            huelle = min(1.0, i / 400.0, (anzahl - i) / 400.0)
            # weicher Ausklang (Gong), damit Nachrichten freundlich klingen
            ausklang = max(0.0, 1.0 - i / anzahl) ** 1.5 if name == "gong" else 1.0
            proben += struct.pack("<h", int(14000 * huelle * ausklang * math.sin(2 * math.pi * frequenz * i / rate)))
    with wave.open(pfad, "wb") as datei:
        datei.setnchannels(1)
        datei.setsampwidth(2)
        datei.setframerate(rate)
        datei.writeframes(bytes(proben))
    return pfad


def waehle_ausgang(senken, ziel):
    """HDMI oder die eingebaute Klinke des Pi (bcm2835, Name mit "mailbox"/"headphones").
    Eine USB-Soundkarte (3.1.1: fürs Mikrofon der Bass-Ecke) wird nie als „Klinke“ gewählt.
    4.3: "kopfhoerer" = ein verbundener Bluetooth-Kopfhörer (PipeWire-Senke "bluez_output.…")."""
    if ziel == "kopfhoerer":
        return [s for s in senken if s.lower().startswith("bluez")]
    if ziel == "hdmi":
        return [s for s in senken if "hdmi" in s.lower()]
    eingebaut = [s for s in senken if "hdmi" not in s.lower() and "usb" not in s.lower()
                 and any(k in s.lower() for k in ("mailbox", "headphones", "bcm2835", "analog"))]
    return eingebaut or [s for s in senken if "hdmi" not in s.lower() and "usb" not in s.lower()]


class System:
    """Echte Systemaufrufe. Jede Methode gibt (ok, meldung) oder einen Wert zurück."""

    def _run(self, befehl, timeout=10, sitzung=False):
        env = dict(os.environ, LC_ALL="C", **(sitzungs_umgebung() if sitzung else {}))
        try:
            return subprocess.run(befehl, capture_output=True, text=True, timeout=timeout, env=env)
        except (OSError, subprocess.TimeoutExpired) as fehler:
            log.error("%s: %s", " ".join(befehl), fehler)
            return subprocess.CompletedProcess(befehl, 127, "", str(fehler))

    # ------------------------------------------------------------ RetroPie
    UNITS = "/run/systemd/units"        # systemd legt hier je aktiver Unit „invocation:<unit>“ an (Ziel = Aufruf-ID)
    ZUSTAND_GUELTIG_S = 2.0

    def retropie_zustand(self):
        """(laeuft, startmarke) - Startmarke wechselt bei jedem Start.
        8.0.93: aus den Zustandsdateien von systemd (/run/systemd/units/invocation:<unit>), ohne Prozessstart.
        8.0.80 las die cgroup der Unit - die ist bei RetroPie leer, weil PAMName=login die Prozesse in eine eigene
        Sitzung verschiebt: RetroPie galt als „aus“ (Sperrzeit beendete es nicht, Chromium blieb offen).
        Die Startmarke ist aus der Aufruf-ID (neu bei jedem Start). Ohne das Verzeichnis: systemctl, 2 s gemerkt."""
        if os.path.isdir(self.UNITS):
            laeuft, marke = False, getattr(self, "_marke", 0)
            for unit in (RETROPIE_UNIT, SPIEL_UNIT):
                try:
                    kennung = os.readlink(os.path.join(self.UNITS, "invocation:" + unit))
                except OSError:
                    continue
                laeuft = True
                try:
                    marke = int(kennung[:12], 16)
                except ValueError:
                    marke = abs(hash(kennung))
            self._marke = marke
            return laeuft, marke
        jetzt = time.monotonic()
        gemerkt = getattr(self, "_zustand", None)
        if gemerkt and jetzt - gemerkt[0] < self.ZUSTAND_GUELTIG_S:
            return gemerkt[1]
        self._zustand = (jetzt, self._retropie_zustand_systemctl())
        return self._zustand[1]

    def _retropie_zustand_systemctl(self):
        antwort = self._run([SYSTEMCTL, "show", RETROPIE_UNIT, SPIEL_UNIT, "-p", "ActiveState",
                             "-p", "ActiveEnterTimestampMonotonic"], timeout=5)
        laeuft, marke = False, 0
        for block in antwort.stdout.split("\n\n"):       # ein Block je Unit
            werte = dict(z.split("=", 1) for z in block.splitlines() if "=" in z)
            laeuft = laeuft or werte.get("ActiveState") in ("active", "activating", "reloading")
            try:
                marke = max(marke, int(werte.get("ActiveEnterTimestampMonotonic", "0")))
            except ValueError:
                pass
        return laeuft, marke

    def retropie(self, aktion):
        """aktion 'start' oder 'stop' - nur über die enge sudo-Regel."""
        if aktion not in ("start", "stop"):
            raise ValueError(aktion)
        antwort = self._run(["sudo", "-n", SYSTEMCTL, aktion, "--no-block", RETROPIE_UNIT], timeout=15)
        if antwort.returncode != 0:
            log.error("RetroPie %s fehlgeschlagen (%s): %s", aktion, antwort.returncode,
                      (antwort.stderr or antwort.stdout).strip())
            return False
        log.info("RetroPie %s angefordert.", aktion)
        return True

    def spiel(self, aktion):
        """Ein bestimmtes Spiel (spiel-start.json) auf tty8 starten/stoppen - enge sudo-Regel."""
        if aktion not in ("start", "stop"):
            raise ValueError(aktion)
        antwort = self._run(["sudo", "-n", SYSTEMCTL, aktion, "--no-block", SPIEL_UNIT], timeout=15)
        if antwort.returncode != 0 and aktion == "start":
            log.error("Spiel-Start fehlgeschlagen: %s", (antwort.stderr or antwort.stdout).strip())
            return False
        return True

    def scraper(self):
        """4.2: Bilder für Retro-Spiele holen (fernsehfranzi-scraper.service, enge sudo-Regel)."""
        antwort = self._run(["sudo", "-n", SYSTEMCTL, "start", "--no-block", "fernsehfranzi-scraper.service"], timeout=15)
        if antwort.returncode != 0:
            log.error("Scraper-Start fehlgeschlagen: %s", (antwort.stderr or antwort.stdout).strip())
        return antwort.returncode == 0

    def retroarch(self, befehl):
        """Netzwerkbefehl an RetroArch (SHOW_MSG ..., SAVE_STATE, QUIT). Fehler nur loggen."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.sendto(befehl.encode("utf-8"), ("127.0.0.1", RETROARCH_PORT))
            return True
        except OSError as fehler:
            log.warning("RetroArch-Befehl %r: %s", befehl, fehler)
            return False

    def retroarch_laeuft(self):
        return self._run(["pgrep", "-x", "retroarch"], timeout=5).returncode == 0

    # ------------------------------------------------------------ 8.1: Retro-Bereich
    RUNCOMMAND_INFO = "/dev/shm/runcommand.info"     # runcommand.sh schreibt sie bei jedem Spielstart (System, Emulator, ROM, Befehl)
    EMULATOREN = ("retroarch", "amiberry", "scummvm")
    PROC = "/proc"

    def _emulator_pid(self):
        """PID eines laufenden Emulators - ohne Prozessstart (wie eingabe.py: /proc/*/comm), gemerkte PID zuerst."""
        alt = getattr(self, "_emu_pid", None)
        if alt:
            try:
                with open(os.path.join(self.PROC, alt, "comm")) as f:
                    if f.read().strip() in self.EMULATOREN:
                        return alt
            except OSError:
                pass
        self._emu_pid = None
        try:
            nummern = [n for n in os.listdir(self.PROC) if n.isdigit()]
        except OSError:
            return None
        for nr in nummern:
            try:
                with open(os.path.join(self.PROC, nr, "comm")) as f:
                    if f.read().strip() in self.EMULATOREN:
                        self._emu_pid = nr
                        return nr
            except OSError:
                continue
        return None

    def retro_laufend(self, roms):
        """(system, rom relativ zu roms/system) des Spiels, das gerade läuft, sonst None.
        Nur aufrufen, wenn RetroPie läuft (der Takt prüft das vorher) - dann ist es ein Blick in /proc und eine kleine Datei."""
        if not self._emulator_pid():
            return None
        try:
            with open(self.RUNCOMMAND_INFO, encoding="utf-8", errors="replace") as f:
                zeilen = f.read().split("\n")
        except OSError:
            return None
        if len(zeilen) < 3:
            return None
        system, rom = zeilen[0].strip(), zeilen[2].strip()
        basis = os.path.join(os.path.normpath(roms), system)
        pfad = os.path.normpath(rom) if rom else ""
        if not system or not pfad.startswith(basis + os.sep):
            return None
        return system, os.path.relpath(pfad, basis)

    def retroarch_status(self):
        """8.1: „GET_STATUS PLAYING snes,Name,crc32=…“ von RetroArch (Netzwerkbefehl, Antwort per UDP) oder ""."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.6)
                s.sendto(b"GET_STATUS", ("127.0.0.1", RETROARCH_PORT))
                return s.recvfrom(4096)[0].decode("utf-8", "replace").strip()
        except OSError:
            return ""

    # ------------------------------------------------------------ Ton (pactl, nicht wpctl)
    def ton_ausgaenge(self):
        antwort = self._run(["pactl", "list", "short", "sinks"], timeout=5, sitzung=True)
        if antwort.returncode != 0:
            return []
        senken = []
        for zeile in antwort.stdout.splitlines():
            teile = zeile.split("\t")
            if len(teile) >= 2 and teile[0].strip().isdigit():
                senken.append(teile[1].strip())
        return senken

    def ton_aktuell(self):
        """Name des aktuellen Standard-Ausgangs (pactl), leer wenn nicht lesbar."""
        antwort = self._run(["pactl", "get-default-sink"], timeout=5, sitzung=True)
        return antwort.stdout.strip() if antwort.returncode == 0 else ""

    def ton_wache(self, ziel):
        """Liegt der Ton noch auf dem gewählten Ausgang? Sonst still zurückstellen (kein Zweiklang).
        Grund: Ein angestecktes USB-Gerät (z. B. Mikrofon) darf den Ausgang nie umstellen.
        8.0.3: Auch laufende Töne (Chromium) zurückholen - war der Fernseher aus, verschwand der HDMI-Ausgang, die Töne der
        Startseite wichen auf die Klinke aus und blieben dort, auch als HDMI wieder da war (kein Ton im Menü)."""
        soll = waehle_ausgang(self.ton_ausgaenge(), ziel)
        if not soll:
            return False
        ist = self.ton_aktuell()
        geaendert = False
        if ist and ist != soll[0]:
            log.warning("Ton: Standard war %s - zurück auf %s (%s).", ist, soll[0], ziel)
            self._run(["pactl", "set-default-sink", soll[0]], sitzung=True)
            geaendert = True
        return self.toene_verschieben(soll[0]) or geaendert

    PROGRAMM_ORDNER = ("/usr/share/applications", os.path.expanduser("~/.local/share/applications"))
    PROGRAMM_RAUS = re.compile(r"\s%[fFuUdDnNickvm]")

    def programme(self):
        """8.0.11: installierte Programme mit Fenster (aus .desktop-Dateien) - für „Programm einbinden“ im Elternbereich.
        Rückgabe [{"name", "befehl", "datei", "kategorie"}], ohne Terminal-, versteckte und Einstellungs-Programme."""
        gefunden = {}
        for ordner in self.PROGRAMM_ORDNER:
            try:
                dateien = sorted(os.listdir(ordner))
            except OSError:
                continue
            for datei in dateien:
                if not datei.endswith(".desktop"):
                    continue
                werte, abschnitt = {}, ""
                try:
                    with open(os.path.join(ordner, datei), encoding="utf-8", errors="replace") as f:
                        for zeile in f:
                            zeile = zeile.strip()
                            if zeile.startswith("["):
                                abschnitt = zeile
                            elif abschnitt == "[Desktop Entry]" and "=" in zeile:
                                k, v = zeile.split("=", 1)
                                werte.setdefault(k.strip(), v.strip())
                except OSError:
                    continue
                if werte.get("Type") != "Application" or werte.get("NoDisplay") == "true" or werte.get("Terminal") == "true" \
                        or werte.get("Hidden") == "true" or not werte.get("Exec") or "Settings" in werte.get("Categories", ""):
                    continue
                befehl = self.PROGRAMM_RAUS.sub("", werte["Exec"]).strip()
                if befehl.startswith("-") or "\n" in befehl:
                    continue
                name = werte.get("Name[de]") or werte.get("Name") or datei[:-8]
                gefunden[name] = {"name": name, "befehl": befehl, "datei": datei, "kategorie": (werte.get("Categories") or "").split(";")[0]}
        return sorted(gefunden.values(), key=lambda p: p["name"].lower())

    MIKRO_PROZENT = 100

    def mikro_wache(self):
        """8.0.5: USB-Mikrofone auf volle Lautstärke und nicht stumm (die Stimm-Spiele brauchen ein kräftiges Signal;
        ab Werk stand das Mikro auf 82 %). Rückgabe: Zahl der nachgestellten Mikros."""
        quellen = self._run(["pactl", "list", "short", "sources"], timeout=5, sitzung=True)
        if quellen.returncode != 0:
            return 0
        gestellt = 0
        for zeile in quellen.stdout.splitlines():
            teile = zeile.split("\t")
            if len(teile) < 2 or not teile[1].startswith("alsa_input.usb"):
                continue
            name = teile[1].strip()
            stand = self._run(["pactl", "get-source-volume", name], timeout=5, sitzung=True)
            werte = [int(w) for w in LAUTSTAERKE.findall(stand.stdout)] if stand.returncode == 0 else []
            if not werte or min(werte) < self.MIKRO_PROZENT:
                self._run(["pactl", "set-source-volume", name, "%d%%" % self.MIKRO_PROZENT], sitzung=True)
                self._run(["pactl", "set-source-mute", name, "0"], sitzung=True)
                log.info("Mikro %s auf %d %% gestellt.", name, self.MIKRO_PROZENT)
                gestellt += 1
        return gestellt

    def toene_verschieben(self, name):
        """Alle laufenden Ton-Ströme auf den Ausgang `name` legen (pactl move-sink-input). Rückgabe: etwas verschoben?"""
        senken = self._run(["pactl", "list", "short", "sinks"], timeout=5, sitzung=True)
        nr = next((z.split("\t")[0].strip() for z in senken.stdout.splitlines()
                   if len(z.split("\t")) >= 2 and z.split("\t")[1].strip() == name), None) if senken.returncode == 0 else None
        if nr is None:
            return False
        stroeme = self._run(["pactl", "list", "short", "sink-inputs"], timeout=5, sitzung=True)
        verschoben = False
        for zeile in stroeme.stdout.splitlines() if stroeme.returncode == 0 else []:
            teile = zeile.split("\t")
            if len(teile) >= 2 and teile[0].strip().isdigit() and teile[1].strip() != nr:
                self._run(["pactl", "move-sink-input", teile[0].strip(), name], sitzung=True)
                verschoben = True
        if verschoben:
            log.info("Ton: laufende Töne auf %s zurückgeholt.", name)
        return verschoben

    def ton_setzen(self, ziel):
        """ziel 'hdmi', 'klinke' oder 'kopfhoerer'. Rückgabe (ok, knotenname)."""
        senken = self.ton_ausgaenge()
        passend = waehle_ausgang(senken, ziel)
        if not passend:
            log.warning("Ton: kein Ausgang für %s in %s", ziel, senken)
            return False, ""
        name = passend[0]
        if self._run(["pactl", "set-default-sink", name], sitzung=True).returncode != 0:
            return False, name
        self.toene_verschieben(name)
        self._run(["pactl", "set-sink-mute", name, "0"], sitzung=True)
        antwort = self._run(["pactl", "get-sink-volume", name], sitzung=True)
        werte = [int(w) for w in LAUTSTAERKE.findall(antwort.stdout)]
        if werte and max(werte) < 15:
            self._run(["pactl", "set-sink-volume", name, "50%"], sitzung=True)
        return True, name

    def gong(self, klang=None):
        """Hinweiston für Nachrichten, Erinnerungen und Zeitwarnungen - auf dem aktuellen Ausgang, überall hörbar.
        5.2: klang = ein Klang aus dem Archiv (klaenge.py), "stumm" = kein Ton, None = Gong."""
        from . import klaenge
        if klang == klaenge.STUMM:
            return
        try:
            subprocess.Popen(["pw-play", klaenge.datei(klang or klaenge.STANDARD)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             env=dict(os.environ, **sitzungs_umgebung()))
        except OSError as fehler:
            log.warning("Gong: %s", fehler)

    KLANG_LANG_S = 600

    def gong_datei(self, pfad, hoechstens_s=KLANG_LANG_S):
        """6.0: eigener Klang (Datei aus dem Klang-Ordner). 6.8.11: so lang wie die Datei (vorher nach 10 s abgeschnitten),
        als Sicherung höchstens 10 Minuten; ein neuer eigener Klang beendet den vorigen, damit sich nichts überlagert."""
        alt = getattr(self, "_klang_prozess", None)
        if alt is not None and alt.poll() is None:
            alt.kill()
        try:
            prozess = subprocess.Popen(["pw-play", pfad], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       env=dict(os.environ, **sitzungs_umgebung()))
            self._klang_prozess = prozess
            timer = threading.Timer(hoechstens_s, lambda: prozess.poll() is None and prozess.kill())
            timer.daemon = True
            timer.start()
        except OSError as fehler:
            log.warning("Eigener Klang: %s", fehler)

    def lautstaerke_setzen(self, prozent):
        """Lautstärke des aktuellen Ausgangs fest setzen (Wecker). Rückgabe: vorheriger Wert oder None."""
        name = self.ton_aktuell()
        if not name:
            return None
        antwort = self._run(["pactl", "get-sink-volume", name], sitzung=True)
        werte = [int(w) for w in LAUTSTAERKE.findall(antwort.stdout)]
        self._run(["pactl", "set-sink-volume", name, "%d%%" % max(0, min(100, int(prozent)))], sitzung=True)
        self._run(["pactl", "set-sink-mute", name, "0"], sitzung=True)
        return max(werte) if werte else None

    def lautstaerke(self, schritt=0, hoechstens=100):
        """Lautstärke des aktuellen Ausgangs um schritt Prozent ändern (begrenzt). Rückgabe: neuer Wert oder None."""
        name = self.ton_aktuell()
        if not name:
            return None
        antwort = self._run(["pactl", "get-sink-volume", name], sitzung=True)
        werte = [int(w) for w in LAUTSTAERKE.findall(antwort.stdout)]
        if not werte:
            return None
        neu = max(0, min(int(hoechstens), max(werte) + int(schritt)))
        if neu != max(werte) or schritt == 0:
            self._run(["pactl", "set-sink-volume", name, "%d%%" % neu], sitzung=True)
            self._run(["pactl", "set-sink-mute", name, "0"], sitzung=True)
        return neu

    def stumm_umschalten(self):
        """4.1: Ton des aktuellen Ausgangs aus/an. Rückgabe: True = jetzt stumm, False = Ton an, None = nicht lesbar."""
        name = self.ton_aktuell()
        if not name or self._run(["pactl", "set-sink-mute", name, "toggle"], sitzung=True).returncode != 0:
            return None
        antwort = self._run(["pactl", "get-sink-mute", name], sitzung=True)
        return None if antwort.returncode != 0 else ("yes" in antwort.stdout or "ja" in antwort.stdout)

    def bestaetigungston(self, ziel_name):
        """Kurzer Zweiklang auf dem neuen Ausgang (im Hintergrund)."""
        try:
            subprocess.Popen(["pw-play", "--target", ziel_name, ton_datei()], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, env=dict(os.environ, **sitzungs_umgebung()))
        except OSError as fehler:
            log.warning("Bestätigungston: %s", fehler)

    # ------------------------------------------------------------ Browser-Whitelist
    def richtlinie(self):
        antwort = self._run(["sudo", "-n", "/usr/local/lib/fernsehfranzi/richtlinie"], timeout=15)
        if antwort.returncode != 0:
            log.error("Chromium-Richtlinie nicht gesetzt: %s", (antwort.stderr or antwort.stdout).strip())
            return False
        log.info("Chromium-Richtlinie: %s", antwort.stdout.strip())
        return True

    # ------------------------------------------------------------ 4.1: Bluetooth (nur Eltern)
    def bluetooth(self, aktion, mac=""):
        """bt-helfer über die enge sudo-Regel. Rückgabe (ok, Ausgabe)."""
        befehl = ["sudo", "-n", "/usr/local/lib/fernsehfranzi/bt-helfer", aktion] + ([mac] if mac else [])
        antwort = self._run(befehl, timeout=60)
        if antwort.returncode != 0:
            log.warning("Bluetooth %s %s: %s", aktion, mac, (antwort.stderr or antwort.stdout).strip()[-300:])
        return antwort.returncode == 0, antwort.stdout if antwort.returncode == 0 else (antwort.stderr or antwort.stdout)

    # ------------------------------------------------------------ Gerät (nur Eltern)
    def geraet(self, aktion):
        """'neustart' oder 'aus' - sudo-Regel erlaubt genau diese zwei Befehle."""
        befehl = {"neustart": "reboot", "aus": "poweroff"}[aktion]
        log.warning("Gerät: %s (vom Elternbereich).", befehl)
        time.sleep(1)
        return self._run(["sudo", "-n", SYSTEMCTL, befehl], timeout=15).returncode == 0

    # 8.0.18: Sprachnachricht vom Fernseher (WebM/Opus aus dem Browser) für Telegram in OGG/Opus umpacken - ohne Umrechnen
    def als_ogg(self, roh):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            return None
        try:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-vn", "-c:a", "copy", "-f", "ogg", "pipe:1"],
                               input=roh, capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 and r.stdout else None

    def als_m4a(self, quelle, ziel):
        """8.0.93: Ogg-Opus (Telegram-Sprachnachricht) in AAC/m4a umwandeln - iPhone/Safari spielen kein Ogg-Opus."""
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            return False
        try:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", quelle, "-vn", "-c:a", "aac", "-b:a", "64k",
                                "-f", "mp4", ziel + ".neu"], capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return False
        if r.returncode != 0 or not os.path.isfile(ziel + ".neu"):
            return False
        os.replace(ziel + ".neu", ziel)
        return True

    # 8.0.19: Wie stark ist das Gerät? "pi3" (YouTube ab Werk aus, 480p), "pi4", "pi5", "pc" (alles an)
    def leistung(self):
        if getattr(self, "_leistung", None):
            return self._leistung
        try:
            with open("/proc/device-tree/model", "rb") as f:
                modell = f.read().decode("utf-8", "replace").strip("\x00 ")
        except OSError:
            modell = ""
        m = re.search(r"Raspberry Pi (\d)", modell)
        self._leistung = ("pi%s" % m.group(1) if m.group(1) in "345" else "pi3") if m else ("pi3" if "Raspberry" in modell else "pc")
        if m and m.group(1) in "012":
            self._leistung = "pi3"
        return self._leistung

