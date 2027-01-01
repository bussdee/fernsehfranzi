"""FernsehFranzi – Retro-Bereich: Spiele aus RetroPie als eigener Bereich der Startseite.

- **Katalog** (``Katalog``): Systeme und Spiele aus ``es_systems.cfg``, den Spielelisten von EmulationStation
  (``gamelist.xml``) und den ROM-Ordnern, mit Cover aus den Scraper-Bildern. Gelesen wird nur, wenn sich eine Datei
  geändert hat (Änderungszeiten), und das höchstens alle ``PRUEF_S`` Sekunden – am Pi 3 wird nicht bei jedem Aufruf
  geparst.
- **Spielzeit** (``Spielzeit``): Der Server sieht alle 5 s nach, welches Spiel läuft (``runcommand`` schreibt bei
  jedem Start ``/dev/shm/runcommand.info``; ein Emulator-Prozess zeigt, dass es noch läuft) und zählt die Sekunden je
  Spiel und Tag (62 Tage). Daraus: heute, Woche, Lieblingsspiel, längste Runde, Rekorde. Datei ``retro.json``.
- **Auswahl der Eltern** (``einstellungen["retro"]``): ausgeblendete Systeme und Spiele, Lieblingsspiele, Rekorde-Kachel.

Reine Bausteine ohne HTTP; Systemzugriffe (Prozesse, RetroArch) macht ``system.py``.
"""
import logging
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from . import daten

log = logging.getLogger("fernsehfranzi.retro")

ES_SYSTEME = (os.path.expanduser("~/.emulationstation/es_systems.cfg"), "/etc/emulationstation/es_systems.cfg")
BILD_TYPEN = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}
BILD_MAX = 6 * 1024 * 1024
# Keine Spiele: Menüs von RetroPie und Ports (die startet runcommand anders, nicht mit _SYS_)
KEINE_SPIELE = frozenset(("retropie", "ports", "kodi", "steam", "desktop", "pi"))
# Dateien neben den ROMs, die keine Spiele sind (Spielstände, Bilder, Notizen …)
NEBENDATEI = re.compile(r".*\.(srm|sav|state\d*|auto|cfg|txt|xml|png|jpe?g|gif|nfo|pdf|db|bak|ips|bps|ups|cht|rtc|eep|"
                        r"fla|mpk|sra|ldci|bin\.bak|sh~|ini|log|json)\Z", re.I)
SYSTEM_ID = re.compile(r"[a-z0-9_+-]{1,32}\Z")
SPIEL_ID = re.compile(r"[a-z0-9_+-]{1,32}/[^\x00]{1,400}\Z")
SHOP_PREIS = 40                                       # 9.2: Vorgabe im Spiele-Shop, in Diamanten

# Kurze, kindgerechte Namen und Farben je System (sonst der Name aus es_systems.cfg)
SYSTEME = {
    "nes": ("NES", "#c0392b"), "fds": ("Famicom Disk", "#b03a2e"), "snes": ("Super Nintendo", "#6c4fb3"),
    "n64": ("Nintendo 64", "#2f8a3e"), "gb": ("Game Boy", "#6b7a2f"), "gbc": ("Game Boy Color", "#8a3fa8"),
    "gba": ("Game Boy Advance", "#3b4fb3"), "nds": ("Nintendo DS", "#5a6b7a"),
    "megadrive": ("Mega Drive", "#1f3f8f"), "genesis": ("Mega Drive", "#1f3f8f"), "mastersystem": ("Master System", "#2a5f9e"),
    "gamegear": ("Game Gear", "#2f2f3f"), "segacd": ("Mega CD", "#2f4f6f"), "sega32x": ("Sega 32X", "#7a2f2f"),
    "sg-1000": ("SG-1000", "#4a4a5a"), "psx": ("PlayStation", "#3f4f6f"), "pcengine": ("PC Engine", "#b0472f"),
    "c64": ("C64", "#6b5a2f"), "amiga": ("Amiga", "#c26a2f"), "zxspectrum": ("ZX Spectrum", "#2f2f2f"),
    "amstradcpc": ("Amstrad CPC", "#2f6b5a"), "msx": ("MSX", "#5a2f6b"), "atari2600": ("Atari 2600", "#8a5a2f"),
    "atari7800": ("Atari 7800", "#7a4a2f"), "atari800": ("Atari 800", "#6a4a2f"), "atarilynx": ("Atari Lynx", "#5a3a2f"),
    "arcade": ("Spielhalle", "#a8326b"), "mame-libretro": ("Spielhalle", "#a8326b"), "fba": ("Spielhalle", "#a8326b"),
    "neogeo": ("Neo Geo", "#8a2f2f"), "ngp": ("Neo Geo Pocket", "#4a4a6a"), "ngpc": ("Neo Geo Pocket Color", "#4a4a6a"),
    "scummvm": ("Abenteuer (ScummVM)", "#2f7a6b"), "vectrex": ("Vectrex", "#3a3a3a"), "coleco": ("ColecoVision", "#3a3a4a"),
}
FARBE_SONST = "#4a2b6b"
TAGE_MAX = 62
LAUFEND_VERGESSEN_S = 600        # Server war länger weg: die Runde endete beim letzten Takt
SPEICHERN_S = 60                 # beim Spielen höchstens einmal je Minute schreiben (SD-Karte)
STAND_TOLERANZ_S = 240           # Spielstand gilt als „von der letzten Runde“, wenn er höchstens so alt ist


def es_zeit(dt):
    """datetime -> Zeitformat von EmulationStation (20261120T151347), damit beide Quellen vergleichbar sind."""
    return dt.strftime("%Y%m%dT%H%M%S")


def aus_es_zeit(text):
    try:
        return datetime.strptime(text[:15], "%Y%m%dT%H%M%S")
    except (TypeError, ValueError):
        return None


def name_aus_datei(datei):
    """„Super Mario World (Europe) (Rev 1).sfc“ -> „Super Mario World“."""
    name = os.path.splitext(os.path.basename(datei))[0]
    name = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", name).replace("_", " ").strip()
    return name or os.path.basename(datei)


def scummvm_name(ordner):
    """„Zak McKracken [CD-…v1.2-1988]“ -> „Zak McKracken“ (gleich wie in system/retro-vorher)."""
    return re.sub(r"\s*\[[^\]]*\]|\s*\([^)]*\)", "", ordner).strip() or ordner


def _scummvm_ordner(basis):
    """Spielordner ohne Startdatei: [„<Ordner>/<Name>.svm“]. system/retro-vorher legt die Datei kurz vor dem Start an."""
    aus = []
    for ordner in sorted(os.listdir(basis)):
        pfad = os.path.join(basis, ordner)
        if ordner.startswith(".") or ordner.lower() in ("media", "images", "downloaded_images") or not os.path.isdir(pfad):
            continue
        dateien = [d.lower() for d in os.listdir(pfad) if not d.startswith(".")]
        if dateien and not any(d.endswith((".svm", ".sh")) for d in dateien):
            aus.append("%s/%s.svm" % (ordner, scummvm_name(ordner)))
    return aus


def _text(knoten, feld, laenge=80):
    return re.sub(r"\s+", " ", (knoten.findtext(feld) or "")).strip()[:laenge]


# ---------------------------------------------------------------------------------------------------- Katalog
class Katalog:
    """Systeme und Spiele von RetroPie, gemerkt, bis sich eine der Quellen ändert."""
    PRUEF_S = 15.0

    def __init__(self, monoton=time.monotonic):
        self.monoton = monoton
        self._lock = threading.Lock()
        self._stand = None          # (quellen, signatur, ergebnis)
        self._geprueft = -1e9

    # -------------------------------------------------------------- Quellen
    @staticmethod
    def _wurzeln(gamelists):
        gesehen, aus = set(), []
        for w in gamelists:
            echt = os.path.realpath(w)
            if os.path.isdir(echt) and echt not in gesehen:
                gesehen.add(echt)
                aus.append(echt)
        return aus

    @staticmethod
    def _mtime(pfad):
        try:
            return os.stat(pfad).st_mtime_ns
        except OSError:
            return 0

    def _signatur(self, roms, gamelists, es_dateien):
        """Änderungszeiten aller Quellen (Ordner ändern ihre Zeit, wenn eine Datei dazukommt oder geht)."""
        teile = [("es", p, self._mtime(p)) for p in es_dateien]
        teile.append(("roms", roms, self._mtime(roms)))
        try:
            systeme = sorted(os.listdir(roms))
        except OSError:
            systeme = []
        for s in systeme:
            teile.append(("r", s, self._mtime(os.path.join(roms, s))))
            if s == "scummvm":                           # 9.1.2: ein Ordner, der gerade erst kopiert wird, erscheint danach von selbst
                try:
                    teile += [("sv", o, self._mtime(os.path.join(roms, s, o))) for o in sorted(os.listdir(os.path.join(roms, s)))]
                except OSError:
                    pass
        for w in self._wurzeln(gamelists):
            teile.append(("g", w, self._mtime(w)))
            try:
                for s in sorted(os.listdir(w)):
                    teile.append(("gl", w, s, self._mtime(os.path.join(w, s, "gamelist.xml"))))
            except OSError:
                pass
        return tuple(teile)

    def lies(self, roms, gamelists, es_dateien=ES_SYSTEME, zwingen=False):
        """Katalog {"systeme": {id: {...}}, "spiele": {id: {...}}} – gemerkt, neu gelesen nur bei Änderungen."""
        quellen = (roms, tuple(gamelists), tuple(es_dateien))
        with self._lock:
            jetzt = self.monoton()
            if not zwingen and self._stand and self._stand[0] == quellen and jetzt - self._geprueft < self.PRUEF_S:
                return self._stand[2]
            self._geprueft = jetzt
            signatur = self._signatur(roms, gamelists, es_dateien)
            if not zwingen and self._stand and self._stand[0] == quellen and self._stand[1] == signatur:
                return self._stand[2]
            beginn = time.monotonic()
            ergebnis = lese_katalog(roms, gamelists, es_dateien)
            self._stand = (quellen, signatur, ergebnis)
            log.info("Retro-Katalog gelesen: %d Systeme, %d Spiele (%.0f ms).", len(ergebnis["systeme"]),
                     len(ergebnis["spiele"]), (time.monotonic() - beginn) * 1000)
            return ergebnis


def lese_es_systeme(es_dateien):
    """{system: {"voll": Name, "endungen": {".sfc", …}}} aus der ersten lesbaren es_systems.cfg."""
    for datei in es_dateien:
        if not os.path.isfile(datei):
            continue
        try:
            wurzel = ET.parse(datei).getroot()
        except (ET.ParseError, OSError) as fehler:
            log.warning("es_systems %s nicht lesbar: %s", datei, fehler)
            continue
        aus = {}
        for s in wurzel.iter("system"):
            name = (s.findtext("name") or "").strip()
            if SYSTEM_ID.fullmatch(name):
                endungen = {e.lower() for e in (s.findtext("extension") or "").split() if e.startswith(".")}
                aus[name] = {"voll": (s.findtext("fullname") or name).strip(), "endungen": endungen}
        return aus
    return {}


def _bild_pfad(text, roms, system):
    """<image> aus der Spieleliste: „~/…“, absolut oder relativ zum ROM-Ordner. Nur Bilddateien, die es gibt."""
    text = (text or "").strip()
    if not text:
        return ""
    if text.startswith("~"):
        pfad = os.path.expanduser(text)
    elif os.path.isabs(text):
        pfad = text
    else:
        pfad = os.path.join(roms, system, text)
    pfad = os.path.normpath(pfad)
    if pfad.rsplit(".", 1)[-1].lower() not in BILD_TYPEN or not os.path.isfile(pfad):
        return ""
    return pfad


def lese_katalog(roms, gamelists, es_dateien=ES_SYSTEME):
    es = lese_es_systeme(es_dateien)
    spiele, systeme = {}, {}
    try:
        ordner = sorted(os.listdir(roms))
    except OSError:
        ordner = []
    echte_ordner = {}
    for system in ordner:
        pfad = os.path.join(roms, system)
        if not SYSTEM_ID.fullmatch(system) or system in KEINE_SPIELE or not os.path.isdir(pfad):
            continue
        if os.path.islink(pfad):          # z. B. genesis -> megadrive: das Spiel gehört zum echten Ordner
            continue
        echte_ordner[system] = pfad
    # 1) Spielelisten (Name, Cover, Favorit, zuletzt gespielt …)
    for wurzel in Katalog._wurzeln(gamelists):
        for system in sorted(os.listdir(wurzel)):
            if system not in echte_ordner:
                continue
            datei = os.path.join(wurzel, system, "gamelist.xml")
            if not os.path.isfile(datei):
                continue
            try:
                baum = ET.parse(datei)
            except (ET.ParseError, OSError) as fehler:
                log.warning("Spieleliste %s nicht lesbar: %s", datei, fehler)
                continue
            basis = echte_ordner[system]
            for spiel in baum.getroot().iter("game"):
                pfad = (spiel.findtext("path") or "").strip()
                rom = os.path.normpath(os.path.join(basis, pfad))
                if not rom.startswith(basis + os.sep) or not os.path.isfile(rom):
                    continue
                rel = os.path.relpath(rom, basis)
                schluessel = system + "/" + rel
                e = spiele.setdefault(schluessel, _neues_spiel(system, rel))
                e["name"] = _text(spiel, "name") or e["name"]
                e["bild"] = e["bild"] or _bild_pfad(spiel.findtext("image") or spiel.findtext("thumbnail"), roms, system)
                e["zuletzt"] = max(e["zuletzt"], (spiel.findtext("lastplayed") or "").strip()[:15])
                try:
                    e["anzahl"] = max(e["anzahl"], int((spiel.findtext("playcount") or "0").strip() or 0))
                except ValueError:
                    pass
                e["favorit"] = e["favorit"] or (spiel.findtext("favorite") or "").strip() == "true"
                e["genre"] = e["genre"] or _text(spiel, "genre", 40)
                e["jahr"] = e["jahr"] or (spiel.findtext("releasedate") or "").strip()[:4]
                e["spieler"] = e["spieler"] or _text(spiel, "players", 8)
                e["text"] = e["text"] or _text(spiel, "desc", 280)
    # 2) ROM-Dateien ohne Eintrag in der Spieleliste (zeigt EmulationStation auch)
    for system, basis in echte_ordner.items():
        endungen = (es.get(system) or {}).get("endungen") or set()
        for wurzel, unter, dateien in os.walk(basis):
            if wurzel != basis:                   # eine Ebene Unterordner (z. B. Mehrfach-Disks), nicht tiefer
                unter[:] = []
            unter[:] = [u for u in unter if not u.startswith(".") and u.lower() not in ("media", "images", "downloaded_images")]
            for datei in dateien:
                if datei.startswith(".") or NEBENDATEI.fullmatch(datei):
                    continue
                if endungen and os.path.splitext(datei)[1].lower() not in endungen:
                    continue
                rel = os.path.relpath(os.path.join(wurzel, datei), basis)
                spiele.setdefault(system + "/" + rel, _neues_spiel(system, rel))
        if system == "scummvm":                          # 9.1.2: kopierte Spielordner ohne Startdatei
            for rel in _scummvm_ordner(basis):
                spiele.setdefault(system + "/" + rel, dict(_neues_spiel(system, rel), name=rel.rsplit("/", 1)[1][:-4]))
    # 3) Systeme mit mindestens einem Spiel
    for e in spiele.values():
        s = systeme.get(e["system"])
        if s is None:
            kurz, farbe = SYSTEME.get(e["system"], (None, FARBE_SONST))
            voll = (es.get(e["system"]) or {}).get("voll") or e["system"].upper()
            s = systeme[e["system"]] = {"id": e["system"], "name": kurz or voll, "voll": voll, "farbe": farbe, "anzahl": 0}
        s["anzahl"] += 1
    return {"systeme": systeme, "spiele": spiele}


def zu_zweit(spieler):
    """Angabe der Spieleliste („1-4“, „2“, „1 - 2“): können zwei zusammen spielen?"""
    return any(int(z) >= 2 for z in re.findall(r"\d+", spieler or ""))


def _neues_spiel(system, rel):
    return {"id": system + "/" + rel, "system": system, "rom": rel, "name": name_aus_datei(rel), "bild": "",
            "zuletzt": "", "anzahl": 0, "favorit": False, "genre": "", "jahr": "", "spieler": "", "text": ""}


def bild_version(e):
    """Änderungszeit des Covers (für die Adresse ?v=, damit der Browser es zwischenspeichern darf) oder 0."""
    if not (e or {}).get("bild"):
        return 0
    try:
        return int(os.stat(e["bild"]).st_mtime)
    except OSError:
        return 0


def stand_datei(roms, system, rom):
    """Spielstand, den RetroArch beim Beenden (SAVE_STATE, Platz 0) neben das Spiel legt: „<name ohne Endung>.state“."""
    return os.path.join(roms, system, os.path.splitext(rom)[0] + ".state")


# ---------------------------------------------------------------------------------------------------- Auswahl der Eltern
def einstellungen(einst):
    r = (einst or {}).get("retro") or {}
    return {"systeme_aus": [x for x in r.get("systeme_aus") or [] if isinstance(x, str)],
            "spiele_aus": [x for x in r.get("spiele_aus") or [] if isinstance(x, str)],
            "lieblinge": [x for x in r.get("lieblinge") or [] if isinstance(x, str)],
            "rekorde": r.get("rekorde", True) is not False,
            "franzi": r.get("franzi", True) is not False, "shop": _shop(r.get("shop"))}


def _shop(roh):
    """9.2: Spiele-Shop (retroshop.py) - ab Werk aus."""
    s = roh if isinstance(roh, dict) else {}
    preis = s.get("preis", SHOP_PREIS)
    return {"an": s.get("an") is True, "preis": preis if isinstance(preis, int) and not isinstance(preis, bool) else SHOP_PREIS,
            "preise": {k: v for k, v in (s.get("preise") if isinstance(s.get("preise"), dict) else {}).items() if isinstance(v, int) and not isinstance(v, bool)},
            "gratis": [x for x in s.get("gratis") or [] if isinstance(x, str)]}


def pruefe(neu):
    """Auswahl der Eltern prüfen – wirft ValueError mit verständlichem Text."""
    if not isinstance(neu, dict):
        raise ValueError("Die Retro-Auswahl muss ein Objekt sein.")
    aus = {}
    for feld, muster, hoechstens in (("systeme_aus", SYSTEM_ID, 60), ("spiele_aus", SPIEL_ID, 3000), ("lieblinge", SPIEL_ID, 24)):
        wert = neu.get(feld, [])
        if not isinstance(wert, list) or len(wert) > hoechstens or not all(isinstance(x, str) and muster.fullmatch(x) for x in wert):
            raise ValueError("Ungültige Auswahl bei „%s“ (höchstens %d Einträge)." % (feld, hoechstens))
        aus[feld] = list(dict.fromkeys(wert))
    for feld in ("rekorde", "franzi"):
        if not isinstance(neu.get(feld, True), bool):
            raise ValueError("„%s“ muss an oder aus sein." % feld)
        aus[feld] = neu.get(feld, True)
    s = neu.get("shop", {})
    if not isinstance(s, dict) or set(s) - {"an", "preis", "preise", "gratis"} or not isinstance(s.get("an", False), bool):
        raise ValueError("Spiele-Shop: ungültige Angaben.")
    preis, gratis = s.get("preis", SHOP_PREIS), s.get("gratis", [])
    if isinstance(preis, bool) or not isinstance(preis, int) or not 0 <= preis <= 1000:
        raise ValueError("Spiele-Shop: Der Preis muss zwischen 0 und 1000 liegen.")
    preise = s.get("preise", {})                                             # 9.3.2: {Spiel oder Konsole: Diamanten}, sonst gilt „preis“
    if not isinstance(preise, dict) or len(preise) > 3000 or not all(isinstance(k, str) and (SPIEL_ID.fullmatch(k) or SYSTEM_ID.fullmatch(k)) for k in preise):
        raise ValueError("Spiele-Shop: ungültige Preise.")
    if any(isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 1000 for v in preise.values()):
        raise ValueError("Spiele-Shop: Der Preis muss zwischen 0 und 1000 liegen.")
    if not isinstance(gratis, list) or len(gratis) > 3000 or not all(isinstance(x, str) and SPIEL_ID.fullmatch(x) for x in gratis):
        raise ValueError("Spiele-Shop: ungültige Auswahl.")
    aus["shop"] = {"an": s.get("an", False), "preis": preis, "preise": dict(preise), "gratis": list(dict.fromkeys(gratis))}
    return aus


def sichtbar(katalog, einst, nur=None):
    """Katalog ohne die Systeme und Spiele, die die Eltern ausgeblendet haben. nur (9.2, Spiele-Shop): bloß diese Kennungen."""
    e = einstellungen(einst)
    sys_aus, spiele_aus = set(e["systeme_aus"]), set(e["spiele_aus"])
    spiele = {k: v for k, v in katalog["spiele"].items() if v["system"] not in sys_aus and k not in spiele_aus and (nur is None or k in nur)}
    systeme = {}
    for v in spiele.values():
        s = systeme.setdefault(v["system"], dict(katalog["systeme"][v["system"]], anzahl=0))
        s["anzahl"] += 1
    return {"systeme": systeme, "spiele": spiele}


# ---------------------------------------------------------------------------------------------------- Spielzeit
class Spielzeit:
    """Spielzeit je Spiel und Tag aus der Start/Ende-Erkennung (``takt`` alle 5 s), Datei ``retro.json``."""

    def __init__(self, pfad, monoton=time.monotonic):
        self.pfad = pfad
        self.monoton = monoton
        self.lock = threading.Lock()
        z = daten.lies_json(pfad, {}) or {}
        self.z = {"spiele": z.get("spiele") if isinstance(z.get("spiele"), dict) else {},
                  "laufend": z.get("laufend") if isinstance(z.get("laufend"), dict) else None,
                  "letzte": z.get("letzte") if isinstance(z.get("letzte"), dict) else None}
        self._gespeichert = -1e9

    def _speichern(self, sofort=False):
        if sofort or self.monoton() - self._gespeichert >= SPEICHERN_S:
            daten.schreibe_json(self.pfad, self.z)
            self._gespeichert = self.monoton()

    def _eintrag(self, schluessel):
        e = self.z["spiele"].setdefault(schluessel, {})
        e.setdefault("s", 0)
        e.setdefault("tage", {})
        e.setdefault("starts", 0)
        e.setdefault("laengste", 0)
        e.setdefault("zuletzt", "")
        return e

    def _ende(self, lauf, ende):
        """Runde abschließen: längste Runde merken, „gerade eben gespielt“ für Franzi."""
        e = self._eintrag(lauf["id"])
        e["laengste"] = max(e["laengste"], int(lauf.get("s", 0)))
        self.z["letzte"] = {"id": lauf["id"], "s": int(lauf.get("s", 0)), "ende": ende}
        self.z["laufend"] = None
        log.info("Retro-Runde zu Ende: %s (%d min).", lauf["id"], int(lauf.get("s", 0)) // 60)

    def takt(self, jetzt, laufend, sekunden):
        """laufend: Schlüssel „system/rom“ des Spiels, das gerade läuft, oder None. Zählt und schließt Runden ab."""
        with self.lock:
            lauf = self.z.get("laufend")
            if lauf:                                   # Server war lange weg: die alte Runde endete beim letzten Takt
                bis = aus_es_zeit(lauf.get("bis", ""))
                if bis is None or abs((jetzt - bis).total_seconds()) > LAUFEND_VERGESSEN_S:
                    self._ende(lauf, lauf.get("bis") or es_zeit(jetzt))
                    lauf = None
            if not laufend:
                if lauf:
                    self._ende(lauf, es_zeit(jetzt))
                    self._speichern(sofort=True)
                return
            neu = not lauf or lauf.get("id") != laufend
            if lauf and neu:
                self._ende(lauf, es_zeit(jetzt))
            e = self._eintrag(laufend)
            if neu:
                lauf = {"id": laufend, "seit": es_zeit(jetzt), "s": 0}
                e["starts"] += 1
                log.info("Retro-Spiel läuft: %s", laufend)
            sekunden = max(0, int(sekunden))
            lauf["s"] = int(lauf.get("s", 0)) + sekunden
            lauf["bis"] = es_zeit(jetzt)
            tag = jetzt.date().isoformat()
            e["s"] += sekunden
            e["tage"][tag] = int(e["tage"].get(tag, 0)) + sekunden
            e["zuletzt"] = es_zeit(jetzt)
            e["laengste"] = max(e["laengste"], lauf["s"])
            self.z["laufend"] = lauf
            if neu:
                self._aufraeumen(jetzt)
            self._speichern(sofort=neu)

    def _aufraeumen(self, jetzt):
        grenze = (jetzt.date() - timedelta(days=TAGE_MAX)).isoformat()
        for e in self.z["spiele"].values():
            for tag in [t for t in e.get("tage", {}) if t < grenze]:
                del e["tage"][tag]

    def ende_der_letzten_runde(self, schluessel):
        with self.lock:
            letzte = self.z.get("letzte") or {}
            if letzte.get("id") == schluessel:
                return aus_es_zeit(letzte.get("ende", ""))
            e = self.z["spiele"].get(schluessel) or {}
            return aus_es_zeit(e.get("zuletzt", ""))

    def schnappschuss(self):
        with self.lock:
            return {"spiele": {k: dict(v, tage=dict(v.get("tage", {}))) for k, v in self.z["spiele"].items()},
                    "laufend": dict(self.z["laufend"]) if self.z.get("laufend") else None,
                    "letzte": dict(self.z["letzte"]) if self.z.get("letzte") else None}


def summe(e, tage):
    """Sekunden eines Spiels an den genannten Tagen (ISO-Daten)."""
    t = e.get("tage", {})
    return sum(int(t.get(x, 0)) for x in tage)


def tage_bis(jetzt, anzahl):
    return [(jetzt.date() - timedelta(days=i)).isoformat() for i in range(anzahl)]


def rekorde(stat, katalog, jetzt):
    """Für das Kind: heute, diese Woche, Lieblingsspiel, längste Runde, meiste Zeit an einem Tag, entdeckt."""
    spiele = stat["spiele"]
    heute, woche = tage_bis(jetzt, 1), tage_bis(jetzt, 7)
    name = lambda k: (katalog["spiele"].get(k) or {}).get("name") or name_aus_datei(k.split("/", 1)[-1])   # noqa: E731
    bekannt = {k: e for k, e in spiele.items() if e.get("s", 0) > 0}

    def bestes(wert):
        if not bekannt:
            return None
        k = max(bekannt, key=lambda x: (wert(bekannt[x]), x))
        return {"id": k, "name": name(k), "s": int(wert(bekannt[k]))} if wert(bekannt[k]) > 0 else None
    tag_rekord = None
    for k, e in bekannt.items():
        for tag, s in e.get("tage", {}).items():
            if not tag_rekord or s > tag_rekord["s"]:
                tag_rekord = {"id": k, "name": name(k), "s": int(s), "tag": tag}
    systeme = {k.split("/", 1)[0] for k in bekannt}
    woche_liste = sorted(({"id": k, "name": name(k), "s": summe(e, woche), "bild": bild_version(katalog["spiele"].get(k))}
                          for k, e in bekannt.items() if summe(e, woche) > 0), key=lambda x: -x["s"])
    return {"heute_s": sum(summe(e, heute) for e in bekannt.values()),
            "woche_s": sum(summe(e, woche) for e in bekannt.values()),
            "liebling": bestes(lambda e: e.get("s", 0)),
            "laengste": bestes(lambda e: e.get("laengste", 0)),
            "meiste_starts": bestes(lambda e: e.get("starts", 0)),
            "tag": tag_rekord,
            "entdeckt": len(bekannt), "spiele_gesamt": len(katalog["spiele"]),
            "systeme_entdeckt": len(systeme), "systeme_gesamt": len(katalog["systeme"]),
            "woche": woche_liste[:6]}


def heute_bei(stat, katalog, jetzt, mindestens_s=300):
    """Für Franzi: das Spiel, bei dem das Kind heute am längsten war ({name, min}), oder None."""
    heute = jetzt.date().isoformat()
    beste = max(((k, int(e.get("tage", {}).get(heute, 0))) for k, e in stat["spiele"].items()), key=lambda x: x[1], default=None)
    if not beste or beste[1] < mindestens_s:
        return None
    k = beste[0]
    return {"name": ((katalog["spiele"].get(k) or {}).get("name") or name_aus_datei(k.split("/", 1)[-1]))[:60], "min": beste[1] // 60}


def eltern_statistik(stat, katalog, jetzt):
    """Für die Eltern: je Spiel heute/7/30 Tage/gesamt, Starts, längste Runde; je System; Minuten je Tag (14 Tage)."""
    t1, t7, t30 = tage_bis(jetzt, 1), tage_bis(jetzt, 7), tage_bis(jetzt, 30)
    liste, systeme = [], {}
    for k, e in stat["spiele"].items():
        if not e.get("s"):
            continue
        k_sys = k.split("/", 1)[0]
        info = katalog["spiele"].get(k) or {}
        zeile = {"id": k, "name": info.get("name") or name_aus_datei(k.split("/", 1)[-1]), "system": k_sys,
                 "system_name": (katalog["systeme"].get(k_sys) or {}).get("name") or SYSTEME.get(k_sys, (k_sys,))[0],
                 "heute_s": summe(e, t1), "woche_s": summe(e, t7), "monat_s": summe(e, t30), "gesamt_s": int(e.get("s", 0)),
                 "starts": int(e.get("starts", 0)), "laengste_s": int(e.get("laengste", 0)), "zuletzt": e.get("zuletzt", ""),
                 "da": k in katalog["spiele"]}
        liste.append(zeile)
        s = systeme.setdefault(k_sys, {"id": k_sys, "name": zeile["system_name"], "heute_s": 0, "woche_s": 0, "monat_s": 0, "gesamt_s": 0})
        for feld in ("heute_s", "woche_s", "monat_s", "gesamt_s"):
            s[feld] += zeile[feld]
    tage = {}
    for tag in reversed(tage_bis(jetzt, 14)):
        tage[tag] = sum(int(e.get("tage", {}).get(tag, 0)) for e in stat["spiele"].values())
    liste.sort(key=lambda z: (-z["monat_s"], -z["gesamt_s"], z["name"]))
    return {"spiele": liste, "systeme": sorted(systeme.values(), key=lambda s: -s["monat_s"]), "tage": tage,
            "laufend": stat.get("laufend")}


# ---------------------------------------------------------------------------------------------------- Weiter spielen
def stand_laden(status, befehl, versuche=40, warte=1.0, schlaf=time.sleep, nachher_s=1.5):
    """Nach dem Start: warten, bis RetroArch das Spiel geladen hat (GET_STATUS → PLAYING), dann den Spielstand laden.
    status() -> Antwort von RetroArch oder ""; befehl(text) schickt einen Netzwerkbefehl. Rückgabe: geladen?"""
    for _ in range(versuche):
        antwort = status() or ""
        if antwort.startswith("GET_STATUS PLAYING") or antwort.startswith("GET_STATUS PAUSED"):
            schlaf(nachher_s)
            befehl("LOAD_STATE")
            schlaf(0.5)
            befehl("SHOW_MSG Weiter geht's - genau da, wo du aufgehoert hast!")
            return True
        schlaf(warte)
    log.warning("Weiter spielen: RetroArch meldete kein laufendes Spiel - Spielstand nicht geladen.")
    return False
