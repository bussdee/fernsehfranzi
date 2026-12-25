"""8.0.245: Freie Programme (Debian-Pakete) als Kacheln - Tux Paint, KolourPaint, Sonic Pi, LMMS, GCompris …

Jedes Programm ist eine Katalog-Kachel vom Typ „desktop“ mit ``start = "programm:<id>"``. Ab Werk ausgeschaltet
(CONTRACT 6: strengster Zustand); die Eltern schalten es im Elternbereich (Apps) ein. Gestartet wird nie ein freier Befehl,
sondern nur, was hier steht - und das in einer Sandbox (bubblewrap, gebaut von kiosk.py): eigenes Home im Datenordner,
Dateisystem nur lesbar, kein Netz, Terminals/Browser/Dateimanager unbrauchbar gemacht.

Installiert werden die Pakete nicht von FernsehFranzi, sondern von den Eltern (apt, Befehl steht im Elternbereich).
Fehlt ein Programm, sagt die Kachel das kindgerecht, und der Elternbereich zeigt den apt-Befehl.
"""
import shutil

PRAEFIX = "programm:"

# pi3: "gut" = flüssig auf dem Pi 3B+ · "geht" = brauchbar, startet langsam · "schwer" = nur Pi 4/5 empfohlen
# argv[0] ist das Programm, das installiert sein muss (shutil.which). kennungen = app_id/Fensterklasse in labwc.
PROGRAMME = {
    "tuxpaint": {
        "name": "Tux Paint", "paket": "tuxpaint", "symbol": "malen", "bereich": "spiele", "lernen": False,
        "argv": ["tuxpaint", "--fullscreen=yes", "--native", "--noprint", "--nolockfile",   # 8.0.250: =yes · 9.0.3: „Beenden“ geht
                 "--savedir", "{home}/bilder"],
        "kennungen": ["tuxpaint", "TuxPaint"], "netz": False, "pi3": "gut",
        "text": "Malprogramm für Kinder mit Stempeln, Zauberpinseln und Tönen. Läuft flüssig auf dem Pi 3.",
    },
    "kolourpaint": {
        "name": "KolourPaint", "paket": "kolourpaint", "symbol": "malen", "bereich": "spiele", "lernen": False,
        "argv": ["kolourpaint"], "kennungen": ["kolourpaint", "org.kde.kolourpaint"], "netz": False, "pi3": "geht",
        "text": "Einfaches Malprogramm wie Paint (für Größere). Startet auf dem Pi 3 in etwa 10 Sekunden.",
    },
    "gcompris": {
        "name": "GCompris", "paket": "gcompris-qt", "symbol": "lernen", "bereich": "lernen", "lernen": True,
        "argv": ["gcompris-qt", "--fullscreen"],
        "kennungen": ["gcompris-qt", "org.kde.gcompris"], "netz": False, "pi3": "geht",
        "text": "Über 180 Lernspiele (Rechnen, Lesen, Uhr, Logik) für 2 bis 10 Jahre.",
    },
    "tuxmath": {
        "name": "Tux Mathe", "paket": "tuxmath", "symbol": "lernen", "bereich": "lernen", "lernen": True,
        "argv": ["tuxmath", "--fullscreen"], "kennungen": ["tuxmath"], "netz": False, "pi3": "gut",
        "text": "Rechenaufgaben abschießen, bevor sie landen (Einmaleins, Plus, Minus).",
    },
    "tuxtype": {
        "name": "Tux Tippen", "paket": "tuxtype", "symbol": "lernen", "bereich": "lernen", "lernen": True,
        "argv": ["tuxtype", "--fullscreen"], "kennungen": ["tuxtype"], "netz": False, "pi3": "gut",
        "text": "Zehn-Finger-Tippen lernen mit Fisch-Spielen. Braucht eine Tastatur.",
    },
    "kturtle": {
        "name": "KTurtle", "paket": "kturtle", "symbol": "lernen", "bereich": "lernen", "lernen": True,
        "argv": ["kturtle"], "kennungen": ["kturtle", "org.kde.kturtle"], "netz": False, "pi3": "geht",
        "text": "Programmieren lernen: Befehle auf Deutsch lassen eine Schildkröte malen. Braucht eine Tastatur.",
    },
    "sonicpi": {
        "name": "Sonic Pi", "paket": "sonic-pi pipewire-jack", "symbol": "musik", "bereich": "musik", "lernen": True,
        "argv": ["pw-jack", "sonic-pi"], "pruefen": "sonic-pi", "kennungen": ["sonic-pi", "sonic-pi-gui"],
        "jack_ausgaenge": "SuperCollider:out_",      # 8.0.248: PipeWire verbindet JACK-Ausgänge nicht selbst
        "netz": False, "pi3": "geht",
        "text": "Musik programmieren mit Code. Startet auf dem Pi 3 in 30–60 Sekunden, braucht eine Tastatur.",
    },
    "lmms": {
        "name": "LMMS", "paket": "lmms", "symbol": "musik", "bereich": "musik", "lernen": False,
        "argv": ["lmms"], "kennungen": ["lmms"], "netz": False, "pi3": "geht",
        # 8.0.272: LMMS wählte „SDL“ und öffnete damit auch das Mikro - am 18.12. lief das Mikro danach über den
        # Lautsprecher (Rückkopplung). Vor jedem Start fest auf PulseAudio (nur Ausgabe).
        "einstellung": {"datei": ".lmmsrc.xml", "suchen": r'audiodev="[^"]*"', "ersetzen": 'audiodev="PulseAudio"'},
        "text": "Musik-Studio mit Beat-Raster und Instrumenten. Am besten mit Maus; nur kleine Projekte auf dem Pi 3.",
    },
    "hydrogen": {                                     # 8.0.262: Wunsch Sebastian 17.12. - Schlagzeug zum Bass-Üben
        "name": "Hydrogen", "paket": "hydrogen pipewire-jack", "symbol": "musik", "bereich": "musik", "lernen": True,
        "argv": ["pw-jack", "hydrogen"], "pruefen": "hydrogen", "kennungen": ["hydrogen", "org.hydrogenmusic.Hydrogen"],
        "jack_ausgaenge": "Hydrogen:out_",            # wie Sonic Pi: Ausgänge per pw-link an den Standard-Ton
        "netz": False, "pi3": "geht",
        "text": "Drumcomputer: Schlagzeug-Muster im Raster bauen und dazu Bass üben. Am besten mit Maus.",
    },
}
VERSION = "8.0.245"


def kennung(prog_id):
    return "prog-" + prog_id


def aus_start(start):
    """``programm:<id>`` -> (id, Eintrag) oder (None, None)."""
    if isinstance(start, str) and start.startswith(PRAEFIX):
        pid = start[len(PRAEFIX):]
        if pid in PROGRAMME:
            return pid, PROGRAMME[pid]
    return None, None


# 8.0.246: Der Server-Dienst hat /usr/games nicht im PATH (systemd), die Kiosk-Sitzung schon. GCompris, Tux Mathe und
# Tux Tippen liegen dort - deshalb fest diesen Suchpfad nehmen.
SUCHPFAD = "/usr/local/bin:/usr/bin:/bin:/usr/local/games:/usr/games"


def finde(name):
    return shutil.which(name, path=SUCHPFAD)


def installiert(prog, which=finde):
    return bool(which(prog.get("pruefen") or prog["argv"][0])) and \
        (prog["argv"][0] != "pw-jack" or bool(which("pw-jack")))


def apt_befehl(prog):
    return "sudo apt install --no-install-recommends " + prog["paket"]


def katalog_eintraege():
    """Vorgabe-Kacheln: ab Werk aus (CONTRACT 6), Zeit zählt. eingabe „maus“ ist nur noch Kennzeichen (8.0.311: Controller
    und Tastatur gehören in der App ganz dem Programm, keine Controller-Maus mehr)."""
    eintraege = []
    for nr, (pid, p) in enumerate(PROGRAMME.items()):
        eintraege.append({
            "id": kennung(pid), "name": p["name"], "typ": "desktop", "start": PRAEFIX + pid,
            "zeit": "zaehlt", "sperr_erlaubt": [], "eingabe": "maus", "domains": [], "aktiv": False,
            "lernen": p["lernen"], "bereich": p["bereich"], "symbol": p["symbol"], "farbe": "#5e35b1",
            "reihenfolge": 200 + nr})
    return eintraege


def auftrag(prog_id, home):
    """Was kiosk.py zum Starten bekommt (es baut daraus die Sandbox)."""
    p = PROGRAMME[prog_id]
    return {"id": prog_id, "argv": [a.replace("{home}", home) for a in p["argv"]], "home": home,
            "kennungen": list(p["kennungen"]), "netz": bool(p["netz"]), "jack_ausgaenge": p.get("jack_ausgaenge", ""),
            "einstellung": dict(p["einstellung"]) if p.get("einstellung") else None}


def uebersicht(which=finde):
    """Für den Elternbereich: Name, installiert?, apt-Befehl, Pi-3-Bewertung, Text."""
    return [{"id": kennung(pid), "name": p["name"], "installiert": installiert(p, which), "befehl": apt_befehl(p),
             "pi3": p["pi3"], "text": p["text"]} for pid, p in PROGRAMME.items()]
