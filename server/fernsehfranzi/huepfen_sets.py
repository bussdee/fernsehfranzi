"""8.0.125: Kachel-Sets für „Franzi hüpft“ (Frühling, Wolken, Höhle …).

Ein Set ist ein Ordner im Datenordner: spiele/huepfen/sets/<id>/ mit den Bildern (001.png, 002.png …) und set.json:
  {"id", "name", "vorlage": "", "groesse": 48, "dateien": {"001.png": "Tiles/tile1.png", …},
   "rollen": {"gras": "046.png", …}, "himmel": ["#8fd3ff", "#e6f7ff"]}

Die Eltern laden eigene Bilder hoch: als ZIP (nur PNG) oder - 8.0.139 - ein leeres Set und je Rolle ein einzelnes Bild
(selbst gezeichnet). Die Eltern ordnen die Bilder den Rollen zu (Eltern-Seite → Franzi hüpft → Kachel-Sets). Die Bilder
bleiben im Datenordner am Gerät - nie im Repository. 8.0.139: keine fertigen Zuordnungen für fremde Grafik-Pakete mehr.

Jedes Level (auch die eingebauten) kann ein Set bekommen (level-info.json: {"<level>": {"set": "<id>"}}); ohne Set zeichnet das
Spiel wie bisher (eigene Bilder der Eltern, privater Ordner oder die einfachen Beispiele).
"""
import json
import os
import re
import shutil
import struct
import zipfile

# Rolle → (Anzeige, Gruppe). Gruppe: kachel (Spielfeld), deko (steht auf dem Boden), hinten (Hintergrund, von hinten nach vorn)
ROLLEN = {
    "gras": ("Boden oben (Gras)", "kachel"), "erde": ("Boden innen (Erde)", "kachel"),
    "gras-links": ("Boden-Kante links", "kachel"), "gras-rechts": ("Boden-Kante rechts", "kachel"),
    "block": ("Block", "kachel"), "steg": ("Steg Mitte", "kachel"), "steg-links": ("Steg links", "kachel"), "steg-rechts": ("Steg rechts", "kachel"),
    "hang-hoch": ("Schräge hinauf /", "kachel"), "hang-runter": ("Schräge hinunter \\", "kachel"),
    "stacheln": ("Stacheln", "kachel"), "wasser-oben": ("Wasser oben", "kachel"), "wasser": ("Wasser", "kachel"),
    "eis": ("Eis", "kachel"), "broeckel": ("Bröckelblock", "kachel"), "tuer": ("Tür", "kachel"), "feder": ("Sprungfeder", "kachel"),
    "baum": ("Baum (t)", "deko"), "baum2": ("Tanne (T)", "deko"), "stein": ("Stein (r)", "deko"), "busch": ("Busch (b)", "deko"),
    "zaun": ("Zaun (z)", "deko"), "schild": ("Schild (p)", "deko"), "halm": ("Grashalm", "deko"),
    "huegel": ("Hügel hinten 1", "hinten"), "huegel2": ("Hügel hinten 2", "hinten"),
    "hinten-1": ("Hintergrund ganz hinten", "hinten"), "hinten-2": ("Hintergrund Mitte", "hinten"), "hinten-3": ("Hintergrund vorn", "hinten"),
}

ID = re.compile(r"^s[0-9]{1,3}$")
DATEI = re.compile(r"^[0-9]{3}\.png$")
SETS_MAX = 20
BILDER_MAX = 600
BILD_MAX = 1024 * 1024            # je PNG
ENTPACKT_MAX = 80 * 1024 * 1024   # alle PNG zusammen
ZIP_MAX = 150 * 1024 * 1024       # hochgeladene Datei
KANTE_MAX = 4096
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def png_groesse(kopf):
    """(breite, hoehe) aus den ersten 24 Bytes einer PNG-Datei oder None."""
    if len(kopf) < 24 or kopf[:8] != b"\x89PNG\r\n\x1a\n" or kopf[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", kopf[16:24])


def kurzpfad(name):
    """Pfad im ZIP ohne Oberordner: „Paket/PNG/Tiles/tile1.png“ → „Tiles/tile1.png“ (die letzten zwei Teile)."""
    teile = [t for t in name.replace("\\", "/").split("/") if t]
    return "/".join(teile[-2:])


def _lies(ordner):
    try:
        with open(os.path.join(ordner, "set.json"), encoding="utf-8") as f:
            s = json.load(f)
    except (OSError, ValueError):
        return None
    return s if isinstance(s, dict) and ID.match(str(s.get("id", ""))) else None


def _schreibe(ordner, s):
    with open(os.path.join(ordner, "set.json.neu"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(os.path.join(ordner, "set.json.neu"), os.path.join(ordner, "set.json"))


def liste(wurzel):
    try:
        namen = sorted(os.listdir(wurzel), key=lambda n: int(n[1:]) if ID.match(n) else 0)
    except FileNotFoundError:
        return []
    return [s for s in (_lies(os.path.join(wurzel, n)) for n in namen if ID.match(n)) if s]


def holen(wurzel, sid):
    if not ID.match(str(sid or "")):
        return None
    return _lies(os.path.join(wurzel, sid))


def anlegen(wurzel, name, zip_pfad):
    """ZIP auspacken (nur PNG), Vorlage erkennen, set.json schreiben. Rückgabe: das neue Set. Wirft ValueError."""
    vorhanden = liste(wurzel)
    if len(vorhanden) >= SETS_MAX:
        raise ValueError("Es sind schon %d Kachel-Sets da – bitte erst eins löschen." % SETS_MAX)
    try:
        z = zipfile.ZipFile(zip_pfad)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("Das ist keine ZIP-Datei.") from None
    eintraege = [i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(".png")
                 and "__MACOSX" not in i.filename and not os.path.basename(i.filename).startswith(".")]
    if not eintraege:
        raise ValueError("Im ZIP sind keine PNG-Bilder.")
    if len(eintraege) > BILDER_MAX:
        raise ValueError("Zu viele Bilder im ZIP (höchstens %d)." % BILDER_MAX)
    if sum(i.file_size for i in eintraege) > ENTPACKT_MAX:
        raise ValueError("Die Bilder sind zusammen zu groß (höchstens 80 MB).")
    nr = max([int(s["id"][1:]) for s in vorhanden] + [0]) + 1
    sid = "s%d" % nr
    ordner = os.path.join(wurzel, sid)
    os.makedirs(ordner, exist_ok=False)
    dateien, groessen = {}, {}
    try:
        for i in sorted(eintraege, key=lambda i: i.filename):
            if i.file_size > BILD_MAX:
                continue
            daten = z.read(i)
            g = png_groesse(daten[:24])
            if not g or not 0 < g[0] <= KANTE_MAX or not 0 < g[1] <= KANTE_MAX:
                continue
            datei = "%03d.png" % (len(dateien) + 1)
            with open(os.path.join(ordner, datei), "wb") as f:
                f.write(daten)
            dateien[datei] = kurzpfad(i.filename)
            if g[0] == g[1] and g[0] <= 128:
                groessen[g[0]] = groessen.get(g[0], 0) + 1
        if not dateien:
            raise ValueError("Keins der Bilder ließ sich lesen.")
    except Exception:
        shutil.rmtree(ordner, ignore_errors=True)
        raise
    s = {"id": sid, "name": str(name or "").strip()[:40] or "Kachel-Set %d" % nr, "vorlage": "",
         "groesse": max(groessen, key=groessen.get) if groessen else 0, "dateien": dateien, "rollen": {}, "himmel": ["#8fd3ff", "#e6f7ff"]}
    _schreibe(ordner, s)
    return s


def _neue_id(wurzel):
    vorhanden = liste(wurzel)
    if len(vorhanden) >= SETS_MAX:
        raise ValueError("Es sind schon %d Kachel-Sets da – bitte erst eins löschen." % SETS_MAX)
    return max([int(s["id"][1:]) for s in vorhanden] + [0]) + 1


def leer_anlegen(wurzel, name):
    """8.0.139: Set ohne Bilder - die Eltern laden danach je Rolle ein eigenes Bild hoch."""
    nr = _neue_id(wurzel)
    sid = "s%d" % nr
    ordner = os.path.join(wurzel, sid)
    os.makedirs(ordner, exist_ok=False)
    s = {"id": sid, "name": str(name or "").strip()[:40] or "Meine Welt %d" % nr, "vorlage": "", "groesse": 0,
         "dateien": {}, "rollen": {}, "himmel": ["#8fd3ff", "#e6f7ff"]}
    _schreibe(ordner, s)
    return s


def rollen_bild(wurzel, sid, rolle, daten):
    """8.0.139: ein einzelnes eigenes PNG für eine Rolle - wird als nächste Datei gespeichert und gleich zugeordnet."""
    s = holen(wurzel, sid)
    if not s:
        raise ValueError("Dieses Kachel-Set gibt es nicht.")
    if rolle not in ROLLEN:
        raise ValueError("Unbekannte Rolle.")
    if not daten or len(daten) > BILD_MAX:
        raise ValueError("Das Bild ist zu groß (höchstens 1 MB).")
    g = png_groesse(daten[:24])
    if not g or not 0 < g[0] <= KANTE_MAX or not 0 < g[1] <= KANTE_MAX:
        raise ValueError("Das ist kein PNG-Bild.")
    if len(s["dateien"]) >= BILDER_MAX:
        raise ValueError("Das Set hat schon zu viele Bilder.")
    nr = max([int(d[:3]) for d in s["dateien"]] + [0]) + 1
    datei = "%03d.png" % nr
    with open(os.path.join(wurzel, sid, datei), "wb") as f:
        f.write(daten)
    alt = s["rollen"].get(rolle)
    s["dateien"][datei] = "eigen/%s.png" % rolle
    s["rollen"][rolle] = datei
    if alt and alt not in s["rollen"].values() and str(s["dateien"].get(alt, "")).startswith("eigen/"):   # altes Einzelbild aufräumen
        s["dateien"].pop(alt, None)
        try:
            os.remove(os.path.join(wurzel, sid, alt))
        except OSError:
            pass
    _schreibe(os.path.join(wurzel, sid), s)
    return s


def aendern(wurzel, sid, rollen=None, himmel=None, name=None):
    s = holen(wurzel, sid)
    if not s:
        raise ValueError("Dieses Kachel-Set gibt es nicht.")
    if rollen is not None:
        if not isinstance(rollen, dict) or any(r not in ROLLEN for r in rollen) or \
                any(d not in s["dateien"] for d in rollen.values() if d):
            raise ValueError("Unbekannte Rolle oder Bild.")
        s["rollen"] = {r: d for r, d in rollen.items() if d}
    if himmel is not None:
        if not isinstance(himmel, list) or len(himmel) != 2 or not all(isinstance(h, str) and HEX.match(h) for h in himmel):
            raise ValueError("Himmel: zwei Farben wie #8fd3ff.")
        s["himmel"] = himmel
    if name is not None:
        s["name"] = str(name).strip()[:40] or s["name"]
    _schreibe(os.path.join(wurzel, sid), s)
    return s


def loeschen(wurzel, sid):
    if not holen(wurzel, sid):
        raise ValueError("Dieses Kachel-Set gibt es nicht.")
    shutil.rmtree(os.path.join(wurzel, sid))


def bild_pfad(wurzel, sid, datei):
    s = holen(wurzel, sid)
    if not s or not DATEI.match(str(datei or "")) or datei not in s["dateien"]:
        return None
    p = os.path.join(wurzel, sid, datei)
    return p if os.path.isfile(p) else None


def fuer_spiel(s):
    """Für den Fernseher: Rollen als Adressen der Bilder."""
    url = lambda d: "/api/huepfen/set-bild?set=%s&datei=%s" % (s["id"], d)
    return {"id": s["id"], "name": s["name"], "vorlage": s.get("vorlage", ""), "himmel": s.get("himmel") or ["#8fd3ff", "#e6f7ff"],
            "rollen": {r: url(d) for r, d in (s.get("rollen") or {}).items() if r in ROLLEN}}
