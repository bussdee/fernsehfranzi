#!/usr/bin/env python3
"""FernsehFranzi 3.0 - Kiosk (ersetzt kiosk.sh). Läuft in der labwc-Sitzung des Kiosk-Benutzers.

Besitzer von Chromium und Desktop-Apps (docs/ENTWICKLUNG.md, „Wer besitzt was“):
  * startet Chromium im Kiosk-Modus und steuert ihn über die DevTools-**Pipe**
    (--remote-debugging-pipe: kein offener Port, keine Erweiterung nötig)
  * holt Aufträge vom Server (lange Abfrage): Seite öffnen, zur Startseite, Hinweis einblenden,
    Desktop-App starten, Linux-Desktop (nur Eltern, nach PIN)
  * meldet die aktuelle Adresse an den Server (Zeitkonto: welche App läuft)
  * startet Chromium nach einem Absturz neu, lädt sich nach einem Update selbst neu
"""
import collections
import json
import logging
import logging.handlers
import os
import shlex
import signal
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
CACHE_AUFRAEUMEN_AB = 200 * 1024 * 1024
DESKTOP_MAX_S = 20 * 60
# 8.0.42: Anker, die die Test-Seite im Elternbereich am Fernseher öffnen darf (nichts anderes)
ANKER_ZURUECK = ("#spiel-kinderwelten",)       # 8.0.52: nach STOP zurück in diese Seite statt nach „Zuhause“
ANKER_TEST = ("#sonne-1-huegel", "#sonne-1-ostsee", "#sonne-1-wald", "#nacht", "#gute-nacht", "#pause-60", "#schoner",
              "#spiel-franzi")
LABWC_RC = os.path.expanduser("~/.config/labwc/rc.xml")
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
        programm = next((p for p in ("/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), "chromium")
        return [programm, "--kiosk", "--start-fullscreen", "--noerrdialogs", "--disable-infobars", "--no-first-run",
                "--hide-crash-restore-bubble", "--password-store=basic", "--check-for-update-interval=31536000",
                "--enable-spatial-navigation", "--remote-debugging-pipe",
                # Videos (Bass-Ecke, Hörspiele) starten ohne extra Tastendruck - sonst bleibt der Player stumm stehen
                "--autoplay-policy=no-user-gesture-required",
                "--disk-cache-size=%d" % CACHE_MAX,                                # 8.0.72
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

    def starte_chromium(self):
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

    def verbinde_seite(self):
        for _ in range(50):
            seiten = [t for t in self.pipe.senden("Target.getTargets")["targetInfos"] if t["type"] == "page"]
            if seiten:
                self.ziel = seiten[0]["targetId"]
                self.adresse = seiten[0].get("url", "")
                self.sitzung = self.pipe.senden("Target.attachToTarget",
                                                {"targetId": self.ziel, "flatten": True})["sessionId"]
                try:
                    self.pipe.senden("Network.enable", {}, sitzung=self.sitzung)
                except (RuntimeError, TimeoutError) as fehler:
                    log.warning("Netzwerk-Mitschnitt nicht verfügbar: %s", fehler)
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

    def dimmen(self, stufe):
        """Bildschirm abdunkeln (Gute-Nacht-Modus): schwarze, durchlässige Ebene über der Seite."""
        self.stufe = float(stufe or 0)
        self.pipe.senden("Runtime.evaluate", {"expression": DIMMEN_JS.replace("__STUFE__", json.dumps(self.stufe))},
                         sitzung=self.sitzung, warten=2)

    def fenster(self, zustand):
        try:
            fenster = self.pipe.senden("Browser.getWindowForTarget", {"targetId": self.ziel})["windowId"]
            self.pipe.senden("Browser.setWindowBounds", {"windowId": fenster, "bounds": {"windowState": zustand}})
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
        self.fenster("minimized")

    def beende_desktop(self):
        for prozess in [self.desktop_app] + self.desktop_modus:
            if prozess and prozess.poll() is None:
                try:
                    os.killpg(prozess.pid, signal.SIGTERM)
                except OSError:
                    pass
        self.desktop_app, self.desktop_modus = None, []
        self.fensterregel([])

    def fensterregel(self, kennungen):
        """8.0.34: Kiosk-Programme im Vollbild (labwc-Fensterregel, nur für das laufende Programm). Fehler werden geloggt,
        das Programm startet trotzdem (dann eben im normalen Fenster)."""
        if not kennungen and not self.regel_aktiv:
            return
        try:
            with open(LABWC_RC, encoding="utf-8") as f:
                alt = f.read()
            neu = rc_mit_regeln(alt, kennungen)
            if neu != alt:
                with open(LABWC_RC + ".neu", "w", encoding="utf-8") as f:
                    f.write(neu)
                os.replace(LABWC_RC + ".neu", LABWC_RC)
                pid = int(os.environ.get("LABWC_PID") or 0)
                if pid <= 0:
                    raise OSError("LABWC_PID fehlt - labwc lädt die Regel erst beim nächsten Start")
                os.kill(pid, signal.SIGHUP)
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
        self.fenster("minimized")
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
        except (RuntimeError, TimeoutError, KeyError, TypeError, AttributeError) as fehler:
            daten["fehler"] = "Anmeldung nicht lesbar (%s)." % fehler
        try:
            self.server("/api/kiosk/kk-anmeldung", daten, timeout=10)
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Klassenkiste-Anmeldung nicht übergeben: %s", fehler)

    def zur_startseite(self, eltern=False, pause=0, anker=""):
        self.beende_desktop()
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
        elif art == "hinweis":
            self.hinweis(a.get("text", ""))
        elif art == "desktop":
            self.starte_desktop_app(a["befehl"])
        elif art == "desktop_modus":
            self.eltern_desktop()
        elif art == "kk_anmeldung":       # 4.4: Karaoke mit den Liedern der Klassenkiste
            threading.Thread(target=self.kk_anmeldung, args=(int(a.get("kk") or 0), str(a.get("adresse") or "")), daemon=True).start()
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

    def aufpassen(self):
        """Desktop-App beendet -> Startseite. Eltern-Desktop nach 20 min -> zurück in den Kiosk."""
        while True:
            time.sleep(1)
            if self.desktop_app and self.desktop_app.poll() is not None:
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
        threading.Thread(target=self.auftrags_schleife, daemon=True).start()
        threading.Thread(target=self.aufpassen, daemon=True).start()
        threading.Thread(target=self.domains_melden, daemon=True).start()
        threading.Thread(target=self.retro_wache, daemon=True).start()
        threading.Thread(target=self.bildschirm_wache, daemon=True).start()          # 8.0.81
        while True:
            try:
                self.bildschirm_einstellen()
                self.starte_chromium()
                self.chromium.wait()
                log.warning("Chromium beendet (Code %s).", self.chromium.returncode)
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


def main():
    daten = os.environ.get("FERNSEHFRANZI_DATEN") or os.path.expanduser("~/fernsehfranzi-daten")
    os.makedirs(os.path.join(daten, "logs"), exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.handlers.RotatingFileHandler(os.path.join(daten, "logs", "kiosk.log"), maxBytes=2_000_000, backupCount=2, encoding="utf-8")])
    Kiosk(daten).laufen()


if __name__ == "__main__":
    main()
