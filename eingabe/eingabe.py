#!/usr/bin/env python3
"""FernsehFranzi 3.0 - Eingabe (ersetzt cec_keys.py). Läuft als root (fernsehfranzi-eingabe.service).

Ein Besitzer für alle Eingabegeräte (docs/ENTWICKLUNG.md, „Wer besitzt was“):
  * TV-Fernbedienung über HDMI-CEC (genau ein cec-client)
  * Controller (Xbox-360 per Kabel, 8BitDo per Bluetooth, jeder Linux-Gamepad)
und ein virtuelles Tastaturgerät (uinput), das Chromium, EmulationStation und Desktop-Apps sehen.

Modi (aus GET /api/status des Servers):
  Hub       Franzis eigene Seiten: Controller -> Tasten (Pfeile, OK, Zurück ...), Fernbedienung -> Tasten
  Frei      8.0.311: RetroPie (Spieleliste und Spiele) oder eine fremde App (Tux Paint, LMMS …) läuft:
            Controller und Tastatur gehören ganz dem Programm - eingabe.py wertet sie nicht aus (keine Umbelegung,
            keine Maus, keine Home-/Guide-Taste, keine Lautstärke). Nur die Fernbedienung bleibt bei FernsehFranzi.

Immer:
  EXIT (auf Webseiten schon kurz), EXIT lang (>= 1,5 s) -> Zur Startseite (Guide-Taste nur auf Franzis Seiten)
  STOP lang (>= 1,5 s), in fremden Apps auch dreimal kurz -> Zur Startseite aus RetroPie und Apps (9.0.3: manche Fernseher
                                            geben EXIT nicht weiter); STOP kurz bleibt Esc
  BLAU                                   -> 8.0.18: Bild vom Fernseher (das Kind kann es im Messenger verschicken)
  GELB, dann BLAU (innerhalb 3 s) oder Back+Start lang -> Elternbereich (das „lauter“ von GELB wird zurückgenommen)
  8.0.33: ↑ ↓ ↑ ↓ ← → ← → (innerhalb 5 s)  -> Elternbereich (Ausweg, falls die Farbtasten am Fernseher nicht gehen;
                                            die Pfeile navigieren dabei ganz normal weiter)
  ROT / GRÜN                             -> Ton Fernseher / Klinke (im Farben-Echo: Farbtasten F9/F10)
  GELB, dann ↑ ↓ (4 s lang)              -> Lautstärke lauter/leiser (seit 3.2.1; die TV-Tasten regeln nur den Fernseher)
  Controller: Back halten + ↑ ↓          -> Lautstärke
  Pfeiltasten                            -> immer Navigation (nie Lautstärke/Spulen, so gewünscht)
  6.8.6: Ist gerade eine Seite gesperrt (Status „fragen_host“): ROT, Controller Y oder Tastatur Suche (F21)
         -> „Mama/Papa fragen“ (POST /api/frage) statt ihrer sonstigen Aufgabe

Seit 3.1:
  * Fernseher aus per CEC ("standby"), wenn der Server es verlangt (Schlafenszeit, Gute-Nacht, Eltern);
    an ("an": "on 0" + "as" = unser Eingang) für den Wecker (3.5)
  * 6.1: "test" = Fernseher aus, nach 15 s wieder an; mit "pow 0" wird jeweils der Zustand abgefragt und dem Server
    gemeldet (POST /api/geraet/cec-test). Beim Wecker wird es nebenbei gelernt, wenn der Fernseher vorher aus war.
  * Zweiter Controller (Spiele zu zweit): Steuerkreuz -> W A S D, A -> F, B -> G, Start -> P
  * Joypad überall: Steuerkreuz/linker Stick -> Pfeile, A -> Enter (OK), B -> Escape (zurück), X -> Leertaste,
    Y -> M, Start -> P (Pause), LB/RB -> Spulen. In Spielen meldet F16/F15, dass eine Richtung gehalten/losgelassen
    wird (web/js/spiele/kern.js gehalten()).

Seit 4.1 (Tastaturen, z. B. iPazzPort per Bluetooth - gelesen ohne exklusiven Zugriff, Tasten gehen normal weiter),
nur auf Franzis eigenen Seiten (8.0.311: die Tasten werden nicht mehr per hwdb umgelegt, sie kommen als sie selbst an):
  Lautstärke +/- und Stumm -> Server (mit der Höchstgrenze der Eltern)
  Home (KEY_HOMEPAGE)      -> Startseite
  Menü dreimal (KEY_COMPOSE) -> Elternbereich (PIN); einmal öffnet die Startseite selbst ihre Benachrichtigungen (v9)
  Zurück (BrowserBack) und Suche (BrowserSearch, Nachrichten) wertet die Startseite selbst aus.
"""
import fcntl
import json
import logging
import os
import re
import select
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.request

SERVER = "http://127.0.0.1:8765"
# 8.0.151: im Jump'n'Run meldet der Controller Halten und Loslassen von ← → mit zwei sonst unbenutzten Tasten
HALTE_SPIELE = ("spiel-huepfen", "spiel-franzi")
PAD_GEDRUECKT, PAD_LOS, PAD_A_LOS = "F16", "F15", "F17"
LANG_S = 1.5
SPRECH_TASTE_S = 1.2          # 8.0.286: BACK allein höchstens so lange gedrückt = Sprechtaste
WIEDERHOLUNG_ERST_S, WIEDERHOLUNG_S = 0.40, 0.12
STICK_SCHWELLE = 0.55

log = logging.getLogger("eingabe")

# ---------------------------------------------------------------- Fernbedienung (CEC)
# TV (Adresse 0) -> wir (4): Tastendruck 04:44:xx, Loslassen 04:45 (cec-client -d 8)
DRUCK = re.compile(r">>\s*04:44:([0-9a-fA-F]{2})")
LOS = re.compile(r">>\s*04:45")
STROM = re.compile(r"power status:\s*(.+?)\s*$", re.IGNORECASE)      # Antwort auf "pow 0"
# 8.0.140: Selbsttest und Notnagel - ändert ein libcec-Update das Ausgabeformat, soll die Fernbedienung nicht lautlos ausfallen.
# WEIT erkennt einen Tastendruck an „44:xx“ irgendwo in einer Verkehrszeile; passt nur WEIT, wird einmal gewarnt und WEIT benutzt.
WEIT_DRUCK = re.compile(r"(?:^|[^0-9a-fA-F])[0-9a-fA-F]4:44:([0-9a-fA-F]{2})(?![0-9a-fA-F])")
WEIT_LOS = re.compile(r"(?:^|[^0-9a-fA-F])[0-9a-fA-F]4:45(?![:0-9a-fA-F])")
BEISPIELE = (("TRAFFIC: [  1234]\t>> 04:44:01", ("druck", 0x01)), ("TRAFFIC: [  1240]\t>> 04:45", ("los", None)),
             ("power status: on", ("strom", "on")), ("DEBUG: [  1250]\t<< 40:04", (None, None)))


def cec_zeile(zeile):
    """Eine Zeile von cec-client deuten: ("druck", code) · ("los", None) · ("strom", wert) · (None, None).
    Dritter Wert: True, wenn nur das weite Muster passte (Format hat sich geändert)."""
    strom = STROM.search(zeile)
    if strom:
        return "strom", strom.group(1), False
    t = DRUCK.search(zeile)
    if t:
        return "druck", int(t.group(1), 16), False
    if LOS.search(zeile):
        return "los", None, False
    if ">>" in zeile or "TRAFFIC" in zeile:
        t = WEIT_DRUCK.search(zeile)
        if t:
            return "druck", int(t.group(1), 16), True
        if WEIT_LOS.search(zeile):
            return "los", None, True
    return None, None, False


def cec_selbsttest():
    """Beim Start: erkennt die Deutung die bekannten Beispielzeilen? Rückgabe Liste der Fehler (leer = gut)."""
    return [z for z, erwartet in BEISPIELE if cec_zeile(z)[:2] != erwartet]
CEC_WARTEN_S = 15
CEC_TASTEN = {
    0x00: "ENTER", 0x01: "UP", 0x02: "DOWN", 0x03: "LEFT", 0x04: "RIGHT",
    0x20: "0", 0x21: "1", 0x22: "2", 0x23: "3", 0x24: "4", 0x25: "5", 0x26: "6", 0x27: "7", 0x28: "8", 0x29: "9",
    0x44: "PLAY", 0x45: "ESC", 0x46: "P", 0x48: "REWIND", 0x49: "FASTFORWARD",
}
CEC_INFO = 0x35
CEC_STOP = 0x45
STOP_DREIMAL_S = 3.0
CEC_EXIT, CEC_BLAU, CEC_ROT, CEC_GRUEN, CEC_GELB = 0x0D, 0x71, 0x72, 0x73, 0x74
FB_FEST = (0x00, 0x01, 0x02, 0x03, 0x04, CEC_EXIT)                # 8.0.312: Pfeile, OK, EXIT sind nie umgelegt
ELTERN_FOLGE = (0x01, 0x02, 0x01, 0x02, 0x03, 0x04, 0x03, 0x04)   # 8.0.33: ↑ ↓ ↑ ↓ ← → ← → = Elternbereich
ELTERN_FOLGE_S = 5
# 9.0.4: Tasten am Stift des Zeichentabletts. Tux Paint 0.9.28 zeichnet seine Leiste immer mit 48-Pixel-Knöpfen ab (0, 40).
STIFT_TASTEN = {1: "F18", 2: "F19"}
TUXPAINT, TUX_MALEN, TUX_RADIERER = "prog-tuxpaint", (24, 64), (24, 304)


class Logik:
    """Reine Entscheidungslogik (ohne Geräte) - in Tests mit Testuhr und Attrappen prüfbar.

    ``aus`` bekommt Aktionen: ("taste", NAME) · ("kombi", [NAMEN]) · ("server", pfad, daten)
    · ("retroarch_beenden",).
    """

    def __init__(self, aus, uhr=time.monotonic):
        self.uhr = uhr
        self.aus = aus
        self.status = {"running": False, "aktuell": None}
        self.cec_nr = None            # zuletzt gesehener CEC-Befehl des Servers
        self.lautstaerke_bis = 0.0    # GELB gedrückt: so lange regeln ↑ ↓ die Lautstärke
        self.exit_seit = None
        self.stop_seit, self.stop_lang_erledigt, self.stops = None, False, []   # 9.0.3: STOP in RetroPie und Apps
        self.back_allein = None
        self.exit_lang_erledigt = False
        self.stift_app, self.stift_radiert = None, False          # 9.0.4: Radierer in Tux Paint an?
        self.pfeile = []              # 8.0.33: letzte Pfeiltasten mit Zeit (für die Eltern-Tastenfolge)

    # ---------------- Lage
    def retro(self):
        return bool(self.status.get("running"))

    def frei(self):
        """8.0.311: RetroPie oder eine fremde App läuft - Controller und Tastatur gehören ganz dem Programm."""
        return self.retro() or bool(self.status.get("app_extern"))

    # ---------------- Fernbedienung
    def cec_druck(self, code):
        # 8.0.312: „Meine Fernbedienung“ - im Lernmodus die Taste nur melden; sonst die eigene Belegung anwenden
        if code not in FB_FEST:
            if self.status.get("fb_lernen"):
                return self.aus(("server", "/api/fernbedienung/gelernt", {"code": code}))
            tabelle = self.status.get("fb_tabelle") or {}
            if str(code) in tabelle:
                code = tabelle[str(code)]
                if code is None:
                    return                   # die Funktion dieser Taste liegt jetzt auf einer anderen
        if code == CEC_EXIT:
            if self.exit_seit is None:
                self.exit_seit, self.exit_lang_erledigt = self.uhr(), False
            return
        if code == CEC_STOP and (self.frei() or self.stop_seit is not None):
            if self.stop_seit is None:              # gehalten kommt die Taste mehrmals
                self.stop_seit, self.stop_lang_erledigt = self.uhr(), False
            return
        if code == CEC_ROT and self.status.get("fragen_host") and not self.retro():
            return self.aus(("server", "/api/frage", {}))                    # 6.8.6: gesperrte Seite -> Eltern fragen
        # 8.0.217: GELB + BLAU öffnet den Elternbereich nicht mehr (zu leicht zu finden) - nur noch die geheime Pfeilfolge,
        # Controller Back+Start lang und dreimal die Menü-Taste der Tastatur (steht nur in der Anleitung)
        if code == CEC_GELB:
            self.lautstaerke_bis = self.uhr() + 4
            return self.aus(("server", "/api/lautstaerke", {"richtung": "lauter"}))   # GELB allein: einmal lauter
        if self.lautstaerke_bis > self.uhr() and code in (0x01, 0x02):
            self.lautstaerke_bis = self.uhr() + 4
            return self.aus(("server", "/api/lautstaerke", {"richtung": "lauter" if code == 0x01 else "leiser"}))
        self.lautstaerke_bis = 0.0
        if code == CEC_ROT:
            return self.aus(("server", "/api/audio", {"ziel": "hdmi"}))
        if code == CEC_GRUEN:
            return self.aus(("server", "/api/audio", {"ziel": "klinke"}))
        if code == CEC_BLAU:
            if self.retro():
                return None                                                     # im Retro-Spiel gibt es kein Foto (8.0.217: kein Eltern-Weg mehr)
            return self.aus(("server", "/api/kind-foto", {}))
        if code == CEC_INFO:                       # v9: Benachrichtigungen, nur auf den eigenen Seiten
            return None if self.frei() else self.aus(("taste", "F9"))
        name = CEC_TASTEN.get(code)
        if name:
            self.aus(("halte", name))
            self._pfeil_folge(code)
        else:
            log.info("Unbekannte CEC-Taste 0x%02x", code)

    def _pfeil_folge(self, code):
        """8.0.33: ↑ ↓ ↑ ↓ ← → ← → innerhalb von 5 s öffnet den Elternbereich (PIN) - die Pfeile wirken trotzdem normal."""
        if code not in (0x01, 0x02, 0x03, 0x04):
            self.pfeile = []
            return
        jetzt = self.uhr()
        self.pfeile = [(c, z) for c, z in self.pfeile if jetzt - z <= ELTERN_FOLGE_S][-(len(ELTERN_FOLGE) - 1):] + [(code, jetzt)]
        if tuple(c for c, _ in self.pfeile) == ELTERN_FOLGE:
            self.pfeile = []
            self.aus(("server", "/api/zurueck", {"eltern": True}))

    def cec_los(self):
        if self.exit_seit is not None:
            lang = self.exit_lang_erledigt or self.uhr() - self.exit_seit >= LANG_S
            self.exit_seit = None
            if not lang:
                self.exit_kurz()
            elif not self.exit_lang_erledigt:
                self.zur_startseite()
            return
        if self.stop_seit is not None:
            seit, self.stop_seit = self.stop_seit, None
            if not self.stop_lang_erledigt:
                self.zur_startseite() if self.uhr() - seit >= LANG_S else self.stop_kurz()
            return
        self.aus(("loslassen",))

    def stop_kurz(self):
        """STOP kurz in RetroPie oder einer App: Esc fürs Programm; in Apps führt das dritte Mal zur Startseite."""
        jetzt = self.uhr()
        self.stops = [z for z in self.stops if jetzt - z <= STOP_DREIMAL_S] + [jetzt]
        if len(self.stops) >= 3 and not self.retro():
            self.stops = []
            return self.zur_startseite()
        self.aus(("taste", "ESC"))

    def neuer_status(self, status):
        """Status vom Server übernehmen; einen neuen CEC-Befehl (z. B. Fernseher aus) weitergeben."""
        self.status = status
        cec = status.get("cec") or {}
        if self.cec_nr is not None and cec.get("nr", 0) > self.cec_nr and cec.get("befehl"):
            self.aus(("cec", cec["befehl"]))
        self.cec_nr = cec.get("nr", 0)

    def takt(self):
        """Regelmäßig aufrufen: EXIT lang auch ohne Loslassen erkennen (Fernseher schickt es spät)."""
        if self.exit_seit is not None and not self.exit_lang_erledigt and self.uhr() - self.exit_seit >= LANG_S:
            self.exit_lang_erledigt = True
            self.zur_startseite()
        if self.stop_seit is not None and not self.stop_lang_erledigt and self.uhr() - self.stop_seit >= LANG_S:
            self.stop_lang_erledigt, self.stops = True, []
            self.zur_startseite()

    def zur_startseite(self):
        log.info("Zur Startseite (EXIT / STOP lang / Guide).")
        self.aus(("server", "/api/zurueck", {}))

    def exit_kurz(self):
        """EXIT kurz - je nach Lage. Auf Webseiten (Plex …) wie in 2.x: zurück zum Launcher
        (seit 3.1.1; „eine Ebene zurück“ ist dort STOP)."""
        aktuell = self.status.get("aktuell")
        log.info("EXIT kurz (aktuell: %s).", aktuell)
        if self.retro():
            if self.status.get("retroarch"):
                return self.aus(("retroarch_beenden",))
            return self.zur_startseite()
        if aktuell in (None, "") or (str(aktuell).startswith("spiel-") and self.status.get("aktuell_typ") != "web"):   # 8.0.52
            return self.aus(("taste", "ESC"))          # Startseite/Spielzimmer: Spiel schließen
        return self.zur_startseite()                   # Webseite, Desktop-App: zurück zum Launcher

    # ---------------- Controller (nur Hub/App)
    def pad_knopf(self, knopf, gedrueckt, gehalten, spieler=1):
        """knopf: A B X Y START BACK GUIDE LB RB LT RT; gehalten = Menge aktuell gedrückter Knöpfe."""
        if self.frei():
            return                           # 8.0.311: in RetroPie und fremden Apps gehört der Controller dem Programm
        if knopf == "GUIDE" and gedrueckt:
            return self.zur_startseite()
        # 8.0.286: BACK allein kurz gedrückt = Sprechtaste (F8). Mit anderen Knöpfen (Lautstärke, Elternbereich) nicht.
        if spieler == 1 and knopf == "BACK":
            if gedrueckt:
                self.back_allein = self.uhr()
            elif self.back_allein is not None and self.uhr() - self.back_allein <= SPRECH_TASTE_S:
                self.back_allein = None
                return self.aus(("taste", "F8"))
            else:
                self.back_allein = None
            return
        if gedrueckt:
            self.back_allein = None
        if spieler == 2:                       # zweiter Controller: eigene Tasten (Spiele zu zweit)
            ziel = {"A": "F", "B": "G", "START": "P"}.get(knopf)
            if gedrueckt and ziel:
                self.aus(("taste", ziel))
            return
        if gedrueckt and {"BACK", "START"} <= gehalten:
            return       # Kombination läuft (Elternbereich nach LANG_S, siehe pad_takt)
        if not gedrueckt:
            if knopf == "A" and self.status.get("aktuell") in HALTE_SPIELE:
                self.aus(("taste", PAD_A_LOS))     # 8.0.151: A früh losgelassen = kleiner Sprung (wie bei Mario)
            return
        if knopf == "Y" and "BACK" in gehalten:
            return self.aus(("taste", "F9"))                                 # v9: BACK halten + Y = Benachrichtigungen
        if knopf == "Y" and self.status.get("fragen_host"):
            return self.aus(("server", "/api/frage", {}))                    # 6.8.6
        ziel = {"A": "ENTER", "B": "ESC", "X": "SPACE", "Y": "M", "START": "P",
                "LB": "REWIND", "RB": "FASTFORWARD",
                "LT": "PAGEUP", "RT": "PAGEDOWN"}.get(knopf)      # 8.0.278: LT/RT blättern; BACK allein: nichts
        if ziel:
            self.aus(("taste", ziel))

    # ---------------- Tastatur (4.1)
    def tastatur(self, name):
        """name: VOLUMEUP VOLUMEDOWN MUTE HOMEPAGE (Home) COMPOSE (Menü) SEARCH (Suche, nur auf einer Sperrseite).
        Nur Tastendruck, keine Wiederholung (außer Lautstärke). F20/F22/F21 = dieselben Tasten mit der alten hwdb-Umlegung.
        8.0.311: in RetroPie und fremden Apps gehört die Tastatur dem Programm - dann nichts."""
        if self.frei():
            return None
        name = {"F20": "HOMEPAGE", "F22": "COMPOSE", "F21": "SEARCH"}.get(name, name)
        if name in ("VOLUMEUP", "VOLUMEDOWN", "MUTE"):
            richtung = {"VOLUMEUP": "lauter", "VOLUMEDOWN": "leiser", "MUTE": "stumm"}[name]
            return self.aus(("server", "/api/lautstaerke", {"richtung": richtung}))
        if name == "HOMEPAGE":
            return self.zur_startseite()
        if name == "COMPOSE":                                   # 8.0.217: Menü-Taste dreimal in 2 s = Elternbereich (einmal tut nichts)
            jetzt = self.uhr()
            self.menue_druecke = [z for z in getattr(self, "menue_druecke", []) if jetzt - z <= 2] + [jetzt]
            if len(self.menue_druecke) >= 3:
                self.menue_druecke = []
                return self.aus(("server", "/api/zurueck", {"eltern": True}))
            return None
        if name == "SEARCH" and self.status.get("fragen_host"):
            return self.aus(("server", "/api/frage", {}))                    # 6.8.6: Suche-Taste auf der Sperrseite

    # ---------------- Zeichentablett (9.0.4)
    def stift_knopf(self, nr):
        """Taste 1 oder 2 am Stift. Auf den eigenen Seiten bekommt sie die Seite (F18/F19, nur Malen und die Prüfseite
        hören darauf); in fremden Programmen das Tastenkürzel der Funktion, die das Kind gewählt hat."""
        if self.retro():
            return None
        if not self.status.get("app_extern"):
            return self.aus(("taste", STIFT_TASTEN[nr]))
        app, tablett = self.status.get("aktuell"), self.status.get("tablett") or {}
        funktion = (tablett.get("tasten") or {}).get(str(nr))
        if app != self.stift_app:
            self.stift_app, self.stift_radiert = app, False
        if funktion == "rueckgaengig":
            return self.aus(("kombi", ["LEFTCTRL", "Z"]))
        if funktion == "wiederholen":
            return self.aus(("kombi", ["LEFTCTRL", "R"] if app == TUXPAINT else ["LEFTCTRL", "LEFTSHIFT", "Z"]))
        if funktion == "radierer" and app == TUXPAINT:      # hat dafür keine Taste: den Knopf in seiner Leiste anklicken
            self.stift_radiert = not self.stift_radiert
            return self.aus(("klick", TUX_RADIERER if self.stift_radiert else TUX_MALEN,
                             (1920, 1080) if tablett.get("aufloesung") == "1080p" else (1280, 720)))
        return None

    def halte_spiel(self, richtung, spieler):
        """8.0.151: Jump'n'Run läuft - am Controller soll Franzi nur laufen, solange ← → gehalten wird (wie bei Mario).
        Der Browser sieht sonst nur einzelne Tastendrücke und kann Controller und Fernbedienung nicht unterscheiden.
        Joypad überall: in jedem Spiel der Startseite gelten die Marken für alle vier Richtungen (Steine-Brecher,
        Möwenflug, Murmel …: weich bewegen, solange gehalten); im Jump'n'Run bleibt es bei ← →."""
        if spieler != 1 or not richtung or self.frei():
            return False
        aktuell = str(self.status.get("aktuell") or "")
        if aktuell in HALTE_SPIELE:
            return richtung in ("LEFT", "RIGHT")
        return aktuell.startswith("spiel-") and self.status.get("aktuell_typ") != "web"

    def pad_richtung(self, richtung, spieler=1, gehalten=frozenset(), neu=False):
        if self.frei():
            return                                                   # 8.0.311: auch Back + ↑ ↓ nicht
        if richtung and "BACK" in gehalten:
            self.back_allein = None                                  # 8.0.286: Back + Richtung ist keine Sprechtaste
        if richtung in ("UP", "DOWN") and "BACK" in gehalten:       # Back + ↑ ↓ = Lautstärke (auch im Spiel)
            return self.aus(("server", "/api/lautstaerke", {"richtung": "lauter" if richtung == "UP" else "leiser"}))
        if richtung:
            if neu and self.halte_spiel(richtung, spieler):
                self.aus(("taste", PAD_GEDRUECKT))                    # 8.0.151: „die nächste Richtung hält der Controller“
            if spieler == 2:
                richtung = {"UP": "W", "DOWN": "S", "LEFT": "A", "RIGHT": "D"}[richtung]
            self.aus(("taste", richtung))

    def pad_rechts(self, richtung, spieler=1):
        """8.0.278: rechter Stick. ← → spulen (wie LB/RB), ↑ ↓ Lautstärke."""
        if self.frei() or spieler != 1 or not richtung:
            return
        if richtung in ("UP", "DOWN"):
            return self.aus(("server", "/api/lautstaerke", {"richtung": "lauter" if richtung == "UP" else "leiser"}))
        self.aus(("taste", "REWIND" if richtung == "LEFT" else "FASTFORWARD"))

    def pad_los(self, richtung, spieler=1):
        """8.0.151: Controller-Richtung losgelassen (oder gewechselt) - im Jump'n'Run bleibt Franzi sofort stehen."""
        if self.halte_spiel(richtung, spieler):
            self.aus(("taste", PAD_LOS))


# ---------------------------------------------------------------- Geräte (nur auf dem Pi)
class Ausgabe:
    """uinput-Tastatur + Server-Aufrufe."""

    def __init__(self, token_datei):
        from evdev import UInput, ecodes
        self.e = ecodes
        self.ui = UInput(name="FernsehFranzi Eingabe", version=3)
        # 8.0.311: keine Controller-Maus mehr („FernsehFranzi Maus“) - Programme nehmen die echte Maus / das Touchpad
        self.token_datei = token_datei
        self.zeiger = None            # 9.0.4: siehe klicker_bereit
        self.gehalten = None
        self.letzte_meldung = 0.0
        self.gedrueckt = []           # Tastennamen seit der letzten Meldung (Lern-Check, aktive Minuten)
        self.lock = threading.Lock()
        self.cec_client = None        # laufender cec-client (stdin für Befehle)
        self.strom = None             # 6.1: letzte Antwort auf "pow 0" (on / standby / ...)
        self.strom_neu = threading.Event()
        self.cec_pruefung = False

    def code(self, name):
        return getattr(self.e, "KEY_" + name)

    def __call__(self, aktion):
        art = aktion[0]
        if art in ("taste", "halte"):
            with self.lock:
                self.gedrueckt.append(aktion[1])
        try:
            if art == "taste":
                self._druck([self.code(aktion[1])])
            elif art == "kombi":
                self._druck([self.code(n) for n in aktion[1]])
            elif art == "halte":
                self._loslassen()
                self.ui.write(self.e.EV_KEY, self.code(aktion[1]), 1)
                self.ui.syn()
                self.gehalten = self.code(aktion[1])
            elif art == "loslassen":
                self._loslassen()
            elif art == "klick":
                self._klick(*aktion[1:])
            elif art == "server":
                threading.Thread(target=self.server, args=aktion[1:], daemon=True).start()
            elif art == "retroarch_beenden":
                for name in EMULATOREN:
                    subprocess.run(["pkill", "-x", name], check=False)
            elif art == "cec" and aktion[1] == "an" and self.cec_client and self.cec_client.stdin:
                log.info("CEC: Fernseher an (Wecker/Routine).")
                threading.Thread(target=self._an_und_lernen, daemon=True).start()
            elif art == "cec" and aktion[1] == "test" and self.cec_client and self.cec_client.stdin:
                threading.Thread(target=self._cec_test, daemon=True).start()
            elif art == "cec" and aktion[1] == "standby" and self.cec_client and self.cec_client.stdin:
                log.info("CEC: Fernseher aus (standby).")
                self.cec_client.stdin.write("standby 0\n")
                self.cec_client.stdin.flush()
        except Exception:   # noqa: BLE001 - eine Taste darf die Eingabe nie beenden
            log.exception("Aktion %s fehlgeschlagen", aktion)
        self.eingabe_melden()

    # ------------------------------------------------ 6.1: Zustand des Fernsehers per CEC
    def _cec(self, *befehle):
        for b in befehle:
            self.cec_client.stdin.write(b + "\n")
        self.cec_client.stdin.flush()

    def strom_gemeldet(self, wert):
        self.strom = wert.lower()
        self.strom_neu.set()

    def _strom_fragen(self):
        """'on', 'standby', 'in transition ...' oder None (keine Antwort)."""
        self.strom = None
        self.strom_neu.clear()
        self._cec("pow 0")
        self.strom_neu.wait(6)
        return self.strom

    def _strom_abwarten(self):
        """9.2: nach „an“ alle 3 s fragen, höchstens CEC_WARTEN_S lang - so ist früh bekannt, wann der Fernseher wirklich an ist"""
        ende = time.monotonic() + CEC_WARTEN_S
        while True:
            time.sleep(min(3, CEC_WARTEN_S))
            stand = self._strom_fragen()
            if stand == "on" or time.monotonic() >= ende:
                return stand

    def _an(self):
        self._cec("on 0", "as")                       # einschalten und auf unseren HDMI-Eingang schalten

    def _an_und_lernen(self):
        """Wecker: einschalten. War der Fernseher vorher aus, wird nebenbei gelernt, ob CEC-Einschalten klappt."""
        if self.cec_pruefung:
            return self._an()
        self.cec_pruefung = True
        try:
            vorher = nachher = self._strom_fragen()
            self._an()
            if vorher and "standby" in vorher:
                nachher = self._strom_abwarten()
                # 8.0.6: Manche Fernseher überhören das erste „an“ im Tiefschlaf - bis zu dreimal nachfassen
                for versuch in range(3):
                    if nachher == "on":
                        break
                    log.info("CEC: Fernseher noch nicht an (%s) - Versuch %d.", nachher, versuch + 2)
                    self._an()
                    nachher = self._strom_abwarten()
                self.server("/api/geraet/cec-test", {"aus": True, "an": nachher == "on"})
            self.server("/api/geraet/fernseher", {"an": nachher == "on"})      # 9.2: Franzis Nachtbitte wartet darauf
        finally:
            self.cec_pruefung = False

    def _cec_test(self):
        """Eltern-Seite: aus, warten, Zustand; an, warten, Zustand -> Server."""
        if self.cec_pruefung:
            return
        self.cec_pruefung = True
        try:
            log.info("CEC-Test: Fernseher aus ...")
            self._cec("standby 0")
            time.sleep(CEC_WARTEN_S)
            aus = self._strom_fragen()
            log.info("CEC-Test: Zustand nach standby: %s - jetzt an ...", aus)
            self._an()
            time.sleep(CEC_WARTEN_S)
            an = self._strom_fragen()
            log.info("CEC-Test: Zustand nach on: %s", an)
            self.server("/api/geraet/cec-test", {"aus": bool(aus and "standby" in aus), "an": an == "on"})
        finally:
            self.cec_pruefung = False

    def _druck(self, codes):
        for c in codes:
            self.ui.write(self.e.EV_KEY, c, 1)
        self.ui.syn()
        for c in reversed(codes):
            self.ui.write(self.e.EV_KEY, c, 0)
        self.ui.syn()

    def klicker_bereit(self):
        """9.0.4: unsichtbarer Zeiger für Klicks an feste Stellen. Erst wenn ein Zeichentablett steckt - und dann gleich,
        damit der Fenster-Verwalter das Gerät kennt, bevor der erste Klick kommt."""
        if self.zeiger is None:
            from evdev import AbsInfo, UInput
            e, achse = self.e, AbsInfo(value=0, min=0, max=KLICK_MAX, fuzz=0, flat=0, resolution=0)
            self.zeiger = UInput({e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT], e.EV_ABS: [(e.ABS_X, achse), (e.ABS_Y, achse)]},
                                 name="FernsehFranzi Zeiger", version=1)

    def _klick(self, ziel, bild):
        self.klicker_bereit()
        z, e = self.zeiger, self.e
        for code, wert, ganz in ((e.ABS_X, ziel[0], bild[0]), (e.ABS_Y, ziel[1], bild[1])):
            z.write(e.EV_ABS, code, round(wert * KLICK_MAX / ganz))
        z.write(e.EV_KEY, e.BTN_LEFT, 1)      # Ort und Druck in einem Rutsch: der Stift kann nicht dazwischenfahren
        z.syn()
        time.sleep(0.04)
        z.write(e.EV_KEY, e.BTN_LEFT, 0)
        z.syn()

    def _loslassen(self):
        if self.gehalten is not None:
            self.ui.write(self.e.EV_KEY, self.gehalten, 0)
            self.ui.syn()
            self.gehalten = None

    def token(self):
        try:
            with open(self.token_datei) as f:
                return f.read().strip()
        except OSError:
            return ""

    def server(self, pfad, daten=None, methode="POST"):
        anfrage = urllib.request.Request(SERVER + pfad, method=methode,
                                         data=None if methode == "GET" else json.dumps(daten or {}).encode(),
                                         headers={"Content-Type": "application/json", "X-FF-Token": self.token()})
        try:
            with urllib.request.urlopen(anfrage, timeout=5) as antwort:
                return json.loads(antwort.read() or b"{}")
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            log.warning("Server %s %s: %s", methode, pfad, fehler)
            return None

    def eingabe_melden(self):
        """Höchstens alle 5 s: welche Tasten gedrückt wurden (Server zählt aktive Minuten, Lern-Check)."""
        jetzt = time.monotonic()
        if jetzt - self.letzte_meldung > 5:
            self.letzte_meldung = jetzt
            with self.lock:
                tasten, self.gedrueckt = self.gedrueckt[:60], []
            threading.Thread(target=self.server, args=("/api/eingabe", {"tasten": tasten}), daemon=True).start()


def cec_schleife(logik, ausgabe):
    fehler = cec_selbsttest()
    if fehler:
        log.error("Fernbedienung: Selbsttest der CEC-Deutung fehlgeschlagen für %r.", fehler)
    gewarnt = False
    while True:
        prozess = subprocess.Popen(["cec-client", "-d", "8", "-t", "p", "-o", "FernsehFranzi"],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, bufsize=1)
        ausgabe.cec_client = prozess
        log.info("Fernbedienung: cec-client gestartet (PID %s).", prozess.pid)
        for zeile in prozess.stdout:
            art, wert, nur_weit = cec_zeile(zeile)
            if nur_weit and not gewarnt:
                gewarnt = True
                log.warning("Fernbedienung: cec-client meldet Tasten in einem neuen Format (%r) - Notnagel aktiv.", zeile.strip()[:80])
            if art == "strom":
                ausgabe.strom_gemeldet(wert)
            elif art == "druck":
                logik.cec_druck(wert)
            elif art == "los":
                logik.cec_los()
        log.warning("cec-client beendet (Code %s) - Neustart in 3 s.", prozess.wait())
        time.sleep(3)


def ist_controller(geraet, ecodes):
    if geraet.name.startswith(("FernsehFranzi", "FamilyHub")):
        return False
    faehig = geraet.capabilities()
    tasten = faehig.get(ecodes.EV_KEY, [])
    # 8.0.282: Grafik-Tablets sind keine Controller - ihre Tastenleiste (XP-Pen/Huion über hid-uclogic) meldet ab der
    # 11. Taste BTN_A (= BTN_SOUTH). Stift, Druckstufen oder BTN_0… erkennen sie; das Tablet bleibt Zeiger der Oberfläche.
    achsen = [a[0] if isinstance(a, tuple) else a for a in faehig.get(ecodes.EV_ABS, [])]
    if (ecodes.BTN_TOOL_PEN in tasten or ecodes.BTN_STYLUS in tasten or ecodes.BTN_0 in tasten
            or ecodes.ABS_PRESSURE in achsen or "tablet" in geraet.name.lower()):
        return False
    return ecodes.BTN_SOUTH in tasten or ecodes.BTN_GAMEPAD in tasten


RECHTS_WIEDERHOLUNG_S = 0.35   # 8.0.278: rechter Stick gehalten = spulen/lauter in diesem Abstand


def rechte_achsen(g, ecodes):
    """8.0.278: Achsen des rechten Sticks und der analogen LT/RT.
    XInput-Pads (8BitDo im X-Modus, Xbox): rechter Stick ABS_RX/ABS_RY, LT/RT ABS_Z/ABS_RZ (0…max).
    Andere (DInput/Switch-Modus): rechter Stick ABS_Z/ABS_RZ, LT/RT sind Knöpfe (BTN_TL2/BTN_TR2).
    ABS_BRAKE/ABS_GAS sind bei manchen Pads die Schultertasten."""
    try:
        vorhanden = dict(g.capabilities().get(ecodes.EV_ABS, []))
    except Exception:  # noqa: BLE001 - Attrappen ohne Fähigkeiten
        vorhanden = {}
    info = lambda c: g.absinfo(c)   # noqa: E731
    if ecodes.ABS_RX in vorhanden:
        stick = {ecodes.ABS_RX: "x", ecodes.ABS_RY: "y"}
        schulter = {ecodes.ABS_Z: "LT", ecodes.ABS_RZ: "RT"}
    else:
        stick = {ecodes.ABS_Z: "x", ecodes.ABS_RZ: "y"}
        schulter = {}
    schulter.update({ecodes.ABS_BRAKE: "LT", ecodes.ABS_GAS: "RT"})
    stick = {c: n for c, n in stick.items() if c in vorhanden}
    schulter = {c: n for c, n in schulter.items() if c in vorhanden}
    return {"r_abs": {c: info(c) for c in stick}, "r_name": stick,
            "t_abs": {c: info(c) for c in schulter}, "t_name": schulter}


def controller_schleife(logik, ausgabe):
    """Alle Controller lesen (ohne exklusiven Zugriff - ES/RetroArch lesen parallel)."""
    from evdev import InputDevice, ecodes, list_devices
    knoepfe = {ecodes.BTN_SOUTH: "A", ecodes.BTN_EAST: "B", ecodes.BTN_NORTH: "X", ecodes.BTN_WEST: "Y",
               ecodes.BTN_START: "START", ecodes.BTN_SELECT: "BACK", ecodes.BTN_MODE: "GUIDE",
               ecodes.BTN_TL: "LB", ecodes.BTN_TR: "RB", ecodes.BTN_TL2: "LT", ecodes.BTN_TR2: "RT"}
    dpad_knoepfe = {ecodes.BTN_DPAD_UP: "UP", ecodes.BTN_DPAD_DOWN: "DOWN",
                    ecodes.BTN_DPAD_LEFT: "LEFT", ecodes.BTN_DPAD_RIGHT: "RIGHT"}
    geraete, gesehen = {}, 0.0
    zustand = {}   # fd -> {"gehalten": set, "achsen": {}, "richtung": None, "naechste": 0, "kombi_seit": None}

    def richtung_aus(z):
        a = z["achsen"]
        x = a.get("hx", 0) or (a.get("x", 0) if abs(a.get("x", 0)) > STICK_SCHWELLE else 0)
        y = a.get("hy", 0) or (a.get("y", 0) if abs(a.get("y", 0)) > STICK_SCHWELLE else 0)
        for k in ("UP", "DOWN", "LEFT", "RIGHT"):
            if k in z["gehalten"]:
                return k
        if abs(x) >= abs(y) and x:
            return "RIGHT" if x > 0 else "LEFT"
        if y:
            return "DOWN" if y > 0 else "UP"
        return None

    while True:
        if time.monotonic() - gesehen > 3:          # neue Controller (z. B. Bluetooth) finden
            gesehen = time.monotonic()
            for pfad in list_devices():
                if pfad in (g.path for g in geraete.values()):
                    continue
                try:
                    g = InputDevice(pfad)
                    if ist_controller(g, ecodes):
                        geraete[g.fd] = g
                        belegt = {z["spieler"] for z in zustand.values()}
                        zustand[g.fd] = {"gehalten": set(), "achsen": {}, "richtung": None, "naechste": 0.0,
                                         "kombi_seit": None, "spieler": 1 if 1 not in belegt else 2,
                                         "abs": {c: g.absinfo(c) for c in (ecodes.ABS_X, ecodes.ABS_Y)
                                                 if c in dict(g.capabilities().get(ecodes.EV_ABS, []))},
                                         "rechts": None, "rechts_naechste": 0.0,
                                         **rechte_achsen(g, ecodes)}
                        log.info("Controller erkannt: %s (%s)", g.name, pfad)
                    else:
                        g.close()
                except OSError:
                    pass
        bereit, _, _ = select.select(list(geraete.values()), [], [], 0.05)
        jetzt = time.monotonic()
        for g in bereit:
            z = zustand[g.fd]
            try:
                ereignisse = list(g.read())
            except OSError:
                log.info("Controller getrennt: %s", g.name)
                del geraete[g.fd], zustand[g.fd]
                continue
            for ev in ereignisse:
                if ev.type == ecodes.EV_KEY and ev.code in knoepfe:
                    k = knoepfe[ev.code]
                    (z["gehalten"].add if ev.value else z["gehalten"].discard)(k)
                    z["kombi_seit"] = jetzt if {"BACK", "START"} <= z["gehalten"] else None
                    logik.pad_knopf(k, bool(ev.value), z["gehalten"], z["spieler"])
                    ausgabe.eingabe_melden()
                elif ev.type == ecodes.EV_KEY and ev.code in dpad_knoepfe:
                    (z["gehalten"].add if ev.value else z["gehalten"].discard)(dpad_knoepfe[ev.code])
                elif ev.type == ecodes.EV_ABS:
                    if ev.code == ecodes.ABS_HAT0X:
                        z["achsen"]["hx"] = ev.value
                    elif ev.code == ecodes.ABS_HAT0Y:
                        z["achsen"]["hy"] = ev.value
                    elif ev.code in z["r_abs"]:                 # 8.0.278: rechter Stick
                        info = z["r_abs"][ev.code]
                        mitte = (info.max + info.min) / 2
                        z["achsen"]["r" + z["r_name"][ev.code]] = (ev.value - mitte) / max(1, (info.max - info.min) / 2)
                    elif ev.code in z["t_abs"]:                 # 8.0.278: analoge Schultertasten LT/RT
                        info = z["t_abs"][ev.code]
                        k = z["t_name"][ev.code]
                        an = ev.value - info.min > (info.max - info.min) * 0.5
                        if an != (k in z["gehalten"]):
                            (z["gehalten"].add if an else z["gehalten"].discard)(k)
                            logik.pad_knopf(k, an, z["gehalten"], z["spieler"])
                            ausgabe.eingabe_melden()
                    elif ev.code in z["abs"]:
                        info = z["abs"][ev.code]
                        mitte = (info.max + info.min) / 2
                        wert = (ev.value - mitte) / max(1, (info.max - info.min) / 2)
                        z["achsen"]["x" if ev.code == ecodes.ABS_X else "y"] = wert
        for z in zustand.values():
            r = richtung_aus(z)
            if r != z["richtung"]:
                if z["richtung"]:
                    logik.pad_los(z["richtung"], z["spieler"])
                z["richtung"] = r
                if r:
                    logik.pad_richtung(r, z["spieler"], z["gehalten"], neu=True)
                    ausgabe.eingabe_melden()
                    z["naechste"] = jetzt + WIEDERHOLUNG_ERST_S
            elif r and jetzt >= z["naechste"]:
                logik.pad_richtung(r, z["spieler"], z["gehalten"])
                z["naechste"] = jetzt + WIEDERHOLUNG_S
            rx, ry = z["achsen"].get("rx", 0.0), z["achsen"].get("ry", 0.0)
            rr = None
            if max(abs(rx), abs(ry)) > STICK_SCHWELLE:
                rr = ("RIGHT" if rx > 0 else "LEFT") if abs(rx) >= abs(ry) else ("DOWN" if ry > 0 else "UP")
            if rr != z.get("rechts"):
                z["rechts"] = rr
                if rr:
                    logik.pad_rechts(rr, z["spieler"])
                    ausgabe.eingabe_melden()
                    z["rechts_naechste"] = jetzt + RECHTS_WIEDERHOLUNG_S
            elif rr and jetzt >= z["rechts_naechste"]:
                logik.pad_rechts(rr, z["spieler"])
                z["rechts_naechste"] = jetzt + RECHTS_WIEDERHOLUNG_S
            if z["kombi_seit"] and jetzt - z["kombi_seit"] >= LANG_S:
                z["kombi_seit"] = None
                if logik.frei():
                    continue                         # 8.0.311: im Spiel / in der App gehört Back+Start dem Programm
                log.info("Back+Start lang: Elternbereich.")
                ausgabe(("server", "/api/zurueck", {"eltern": True}))


# 8.0.311: Sondertasten, die Chromium selbst ausführen würde (Verlauf zurück, leere Seite, Suche, Kontextmenü). Auf
# Franzis eigenen Seiten legt eingabe.py sie im Kernel um (wie früher die hwdb-Datei, aber nur solange die Startseite
# vorn ist); in RetroPie und fremden Apps bekommen sie ihre eigene Belegung zurück - die Tastatur ist dann eine Tastatur.
UMLEGEN = {"BACK": "ESC", "HOMEPAGE": "F20", "SEARCH": "F21", "COMPOSE": "F22"}
_KEYMAP = struct.Struct("=BBHI32s")                               # struct input_keymap_entry
_EVIOCGKEYCODE_V2 = (2 << 30) | (_KEYMAP.size << 16) | (ord("E") << 8) | 0x04
_EVIOCSKEYCODE_V2 = (1 << 30) | (_KEYMAP.size << 16) | (ord("E") << 8) | 0x04
_NACH_INDEX = 1


def keymap_lesen(fd, ioctl=fcntl.ioctl, hoechstens=4096):
    """Alle Einträge der Tastenbelegung eines Geräts: [(scancode-bytes, keycode)] (EVIOCGKEYCODE_V2 nach Index, nur lesen)."""
    eintraege = []
    for i in range(hoechstens):
        puffer = bytearray(_KEYMAP.pack(_NACH_INDEX, 0, i, 0, b""))
        try:
            ioctl(fd, _EVIOCGKEYCODE_V2, puffer, True)
        except OSError:
            break
        _, laenge, _, keycode, scancode = _KEYMAP.unpack(puffer)
        eintraege.append((bytes(scancode[:laenge]), keycode))
    return eintraege


def keymap_setzen(fd, scancode, keycode, ioctl=fcntl.ioctl):
    ioctl(fd, _EVIOCSKEYCODE_V2, bytearray(_KEYMAP.pack(0, len(scancode), 0, keycode, scancode)), True)


def ist_verbraucher_taste(scancode):
    """HID-Seite „Consumer“ (0x0C, z. B. 0xc0224 = AC Back) - die echte Esc-Taste (0x70029) ist es nie."""
    return len(scancode) == 4 and int.from_bytes(scancode, "little") >> 16 == 0x0C


class TastenUmleger:
    """8.0.311: je Tastatur die Sondertasten umlegen (Franzis Seiten) oder ihre eigene Belegung zurückgeben (Spiel/App)."""

    def __init__(self, ecodes, ioctl=fcntl.ioctl):
        self.e, self.ioctl = ecodes, ioctl
        self.geraete = {}             # fd -> {scancode: (eigener keycode, umgelegter keycode)}
        self.umgelegt = None

    def neu(self, fd):
        ziel = {getattr(self.e, "KEY_" + a): getattr(self.e, "KEY_" + b) for a, b in UMLEGEN.items()}
        zurueck = {v: k for k, v in ziel.items()}
        tabelle = {}
        try:
            for scancode, keycode in keymap_lesen(fd, self.ioctl):
                if keycode in ziel:
                    tabelle[scancode] = (keycode, ziel[keycode])
                elif keycode in zurueck and (keycode != self.e.KEY_ESC or ist_verbraucher_taste(scancode)):
                    tabelle[scancode] = (zurueck[keycode], keycode)   # von der alten hwdb-Datei / einem früheren Lauf umgelegt
        except OSError:
            pass
        self.geraete[fd] = tabelle
        if self.umgelegt is not None:
            self._setzen(fd, self.umgelegt)

    def weg(self, fd):
        self.geraete.pop(fd, None)

    def stellen(self, umlegen):
        if umlegen == self.umgelegt:
            return
        self.umgelegt = umlegen
        for fd in list(self.geraete):
            self._setzen(fd, umlegen)
        log.info("Tastatur-Sondertasten: %s", "umgelegt (Startseite)" if umlegen else "eigene Belegung (Spiel/App)")

    def _setzen(self, fd, umlegen):
        for scancode, (eigen, umgelegt) in self.geraete.get(fd, {}).items():
            try:
                keymap_setzen(fd, scancode, umgelegt if umlegen else eigen, self.ioctl)
            except OSError as fehler:
                log.warning("Taste nicht umgelegt (%s): %s", scancode.hex(), fehler)


TASTATUR_TASTEN = ("VOLUMEUP", "VOLUMEDOWN", "MUTE", "HOMEPAGE", "COMPOSE", "SEARCH", "F20", "F22", "F21")
LAUT_WIEDERHOLUNG_S = 0.25


def ist_tastatur(geraet, ecodes):
    if geraet.name.startswith(("FernsehFranzi", "FamilyHub")):
        return False
    if getattr(getattr(geraet, "info", None), "bustype", ecodes.BUS_USB) not in (ecodes.BUS_USB, ecodes.BUS_BLUETOOTH):
        return False                  # 8.0.311: nur echte USB-/Bluetooth-Tastaturen (nicht CEC „vc4-hdmi“ des Kernels)
    tasten = geraet.capabilities().get(ecodes.EV_KEY, [])
    return ecodes.KEY_ENTER in tasten or ecodes.KEY_VOLUMEUP in tasten


def tastatur_schleife(logik, ausgabe):
    """4.1: Tastaturen mitlesen (nicht exklusiv) - nur Lautstärke, Stumm, Home, Menü wertet eingabe.py aus
    (8.0.311: nur auf Franzis eigenen Seiten, siehe Logik.tastatur)."""
    from evdev import InputDevice, ecodes, list_devices
    codes = {getattr(ecodes, "KEY_" + n): n for n in TASTATUR_TASTEN}
    geraete, gesehen, zuletzt = {}, 0.0, 0.0
    umleger = TastenUmleger(ecodes)
    while True:
        umleger.stellen(not logik.frei())
        if time.monotonic() - gesehen > 3:
            gesehen = time.monotonic()
            bekannt = {g.path for g in geraete.values()}
            for pfad in list_devices():
                if pfad in bekannt:
                    continue
                try:
                    g = InputDevice(pfad)
                    if ist_tastatur(g, ecodes) and not ist_controller(g, ecodes):
                        geraete[g.fd] = g
                        umleger.neu(g.fd)
                        log.info("Tastatur erkannt: %s (%s)", g.name, pfad)
                    else:
                        g.close()
                except OSError:
                    pass
        bereit, _, _ = select.select(list(geraete.values()), [], [], 0.2)
        for g in bereit:
            try:
                ereignisse = list(g.read())
            except OSError:
                log.info("Tastatur getrennt: %s", g.name)
                umleger.weg(g.fd)
                del geraete[g.fd]
                continue
            for ev in ereignisse:
                name = codes.get(ev.code) if ev.type == ecodes.EV_KEY else None
                if not name or ev.value == 0:
                    continue
                if ev.value == 2:              # gehalten: nur die Lautstärke wiederholt, gebremst
                    if name not in ("VOLUMEUP", "VOLUMEDOWN") or time.monotonic() - zuletzt < LAUT_WIEDERHOLUNG_S:
                        continue
                zuletzt = time.monotonic()
                logik.tastatur(name)
                ausgabe.eingabe_melden()


# ---------------------------------------------------------------- Zeichentablett (9.0.4)
KLICK_MAX = 32767


def ist_tablett(geraet, ecodes):
    """Der Stift-Teil eines Zeichentabletts (Tastenleiste und Maus-Teil sind eigene Geräte)."""
    tasten = geraet.capabilities().get(ecodes.EV_KEY, [])
    return ecodes.BTN_TOOL_PEN in tasten and ecodes.BTN_STYLUS in tasten


def tablett_schleife(logik, ausgabe):
    """Zeichentablett mitlesen (nicht exklusiv): nur die Tasten am Stift. Malen selbst macht das Programm bzw. die Seite."""
    from evdev import InputDevice, ecodes, list_devices
    knoepfe = {ecodes.BTN_STYLUS: 1, ecodes.BTN_STYLUS2: 2}
    geraet, gesehen = None, 0.0
    while True:
        if time.monotonic() - gesehen > 3:
            gesehen = time.monotonic()
            for pfad in list_devices() if geraet is None else ():
                try:
                    g = InputDevice(pfad)
                    if ist_tablett(g, ecodes):
                        geraet = g
                        ausgabe.klicker_bereit()
                        log.info("Zeichentablett erkannt: %s (%s)", g.name, pfad)
                        break
                    g.close()
                except OSError:
                    pass
            if bool(geraet) != bool((logik.status.get("tablett") or {}).get("da")) and logik.status.get("tablett"):
                achsen = dict(geraet.capabilities().get(ecodes.EV_ABS, [])) if geraet else {}
                druck = achsen.get(ecodes.ABS_PRESSURE)
                ausgabe.server("/api/tablett/gemeldet", {"name": geraet.name, "stufen": druck.max if druck else 0} if geraet else {})
        if geraet is None:
            time.sleep(1)
            continue
        if not select.select([geraet], [], [], 1)[0]:
            continue
        try:
            ereignisse = list(geraet.read())
        except OSError:
            log.info("Zeichentablett getrennt.")
            geraet = None
            continue
        for ev in ereignisse:
            if ev.type == ecodes.EV_KEY and ev.value == 1:
                if ev.code in knoepfe:
                    logik.stift_knopf(knoepfe[ev.code])
                ausgabe.eingabe_melden()         # Malen mit dem Stift zählt als aktive Zeit
        time.sleep(0.02)                         # der Stift meldet 200-mal je Sekunde - gesammelt lesen spart Rechenzeit


# Laufende Emulatoren (seit 3.2.2 auch Amiberry für den Amiga): EXIT beendet nur das Spiel, nicht RetroPie.
EMULATOREN = ("retroarch", "amiberry")


def emulator_laeuft(lauf=None, proc="/proc"):
    """8.0.80: ohne pgrep - die Prozessnamen direkt aus /proc lesen (vorher zwei pgrep je Sekunde)."""
    if lauf is not None:                       # Tests mit Attrappe wie früher
        return any(lauf(["pgrep", "-x", name], capture_output=True).returncode == 0 for name in EMULATOREN)
    try:
        nummern = [n for n in os.listdir(proc) if n.isdigit()]
    except OSError:
        return False
    for nr in nummern:
        try:
            with open(os.path.join(proc, nr, "comm")) as f:
                if f.read().strip() in EMULATOREN:
                    return True
        except OSError:
            continue
    return False


def status_schleife(logik, ausgabe):
    while True:
        status = ausgabe.server("/api/status", methode="GET")
        if status:
            # 8.0.80: ein Emulator kann nur laufen, wenn RetroPie läuft - sonst gar nicht erst nachsehen
            status["retroarch"] = emulator_laeuft() if status.get("running") else False
            logik.neuer_status(status)
        for _ in range(10):
            logik.takt()
            time.sleep(0.1)
        if ausgabe.gedrueckt:
            ausgabe.eingabe_melden()      # Rest der letzten Tastendrücke nicht liegen lassen


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    benutzer_home = os.environ.get("FERNSEHFRANZI_HOME", "/home/family")
    token = os.path.join(os.environ.get("FERNSEHFRANZI_DATEN", os.path.join(benutzer_home, "fernsehfranzi-daten")),
                         "kiosk-token")
    ausgabe = Ausgabe(token)
    logik = Logik(ausgabe)
    threading.Thread(target=status_schleife, args=(logik, ausgabe), daemon=True).start()
    threading.Thread(target=controller_schleife, args=(logik, ausgabe), daemon=True).start()
    threading.Thread(target=tastatur_schleife, args=(logik, ausgabe), daemon=True).start()
    threading.Thread(target=tablett_schleife, args=(logik, ausgabe), daemon=True).start()
    cec_schleife(logik, ausgabe)


if __name__ == "__main__":
    main()
