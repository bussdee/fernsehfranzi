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

from . import bilder as bilder_mod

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
# 8.0.158: alle übrigen Teile (Gegenstände, Gegner, Ziel, Türen …) - dieselben Namen wie die Bild-Plätze; ein Set geht im Spiel vor
for _n, _t, _teil, _m, _a in bilder_mod.HUEPFEN_NEU:
    if _n != "hintergrund" and _n not in ROLLEN:
        ROLLEN[_n] = (_t, "ding")

# 8.0.158: Zuordnung nach Dateinamen (deutsch wie die Rollen und Bild-Plätze, dazu gängige englische Namen aus Grafik-Paketen)
SYNONYME = {
    "grass": "gras", "ground": "erde", "dirt": "erde", "soil": "erde", "earth": "erde", "blockinderluft": "block", "box": "kiste", "crate": "kiste",
    "spike": "stacheln", "spikes": "stacheln", "stachel": "stacheln", "water": "wasser", "ice": "eis", "spring": "feder", "trampoline": "feder",
    "ladder": "leiter", "vine": "leiter", "tree": "baum", "pine": "baum2", "tanne": "baum2", "rock": "stein", "stone": "stein", "bush": "busch",
    "fence": "zaun", "sign": "schild", "grashalm": "halm", "star": "stern", "coin": "muenze", "heart": "herz", "key": "schluessel", "goldenkey": "schluessel",
    "silverkey": "schluessel", "wings": "fluegel", "wing": "fluegel", "magnet": "magnet", "mushroom": "pilz", "bubble": "seifenblase",
    "snail": "schnecke", "bee": "biene", "frog": "frosch", "hedgehog": "igel", "flag": "faehnchen", "checkpoint": "faehnchen", "goal": "ziel",
    "finish": "ziel", "door": "tuer", "switch": "schalter", "lever": "schalter", "gate": "tor", "exit": "ausgang", "chest": "kiste",
    "skateboard": "skateboard", "battery": "batterie", "platform": "plattform", "bridge": "steg", "wind": "wind",
}


def _norm(text):
    text = str(text).lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = re.sub(r"\(.*?\)", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def _namen_zu_rollen():
    """normierter Name → Rolle (Rollen-Schlüssel, Rollen-Titel, Titel der Bild-Plätze, Synonyme)."""
    aus = {}
    for r, (titel, _) in ROLLEN.items():
        aus.setdefault(_norm(r), r)
        aus.setdefault(_norm(titel), r)
        platz = bilder_mod.BILDPLAETZE.get("spiele/huepfen/%s.png" % r)
        if platz:
            aus.setdefault(_norm(platz[0]), r)
    for k, r in SYNONYME.items():
        if r in ROLLEN:
            aus.setdefault(k, r)
    return aus


def rollen_raten(dateien):
    """8.0.158: {datei: Pfad im ZIP} → {rolle: datei} nach Dateinamen (Gras.png → gras, Block_in_der_Luft.png → block,
    „… - Golden Key.png“ → schluessel). Genaue Treffer gehen vor; je Rolle das erste Bild (sortiert)."""
    namen = _namen_zu_rollen()
    aus, gut = {}, {}
    for datei, pfad in sorted(dateien.items(), key=lambda e: str(e[1]).lower()):
        basis = os.path.splitext(os.path.basename(str(pfad)))[0]
        if basis.startswith("eigen/"):
            continue
        kandidaten = [(_norm(basis), 0), (_norm(re.sub(r"[\s_-]*\d+$", "", basis)), 1), (_norm(basis.rsplit(" - ", 1)[-1]), 1),
                      (_norm(re.sub(r"[\s_-]*\d+$", "", basis.rsplit(" - ", 1)[-1])), 2)]
        for name, guete in kandidaten:
            r = namen.get(name)
            if r and (r not in aus or guete < gut[r]):
                aus[r], gut[r] = datei, guete
                break
    return aus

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
    if not isinstance(s, dict) or not ID.match(str(s.get("id", ""))):
        return None
    if not s.get("rollen") and s.get("dateien"):                   # 8.0.158: alte ZIP-Sets ohne Zuordnung → nach Dateinamen
        s["rollen"] = rollen_raten(s["dateien"])
    return s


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
         "groesse": max(groessen, key=groessen.get) if groessen else 0, "dateien": dateien, "rollen": rollen_raten(dateien),   # 8.0.158
         "himmel": ["#8fd3ff", "#e6f7ff"]}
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


def rollen_bild(wurzel, sid, rolle, daten, bilder=None):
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
    if bilder is not None:
        _bilder_setzen(s, wurzel, {datei: bilder})
    if alt and alt not in s["rollen"].values() and str(s["dateien"].get(alt, "")).startswith("eigen/"):   # altes Einzelbild aufräumen
        s["dateien"].pop(alt, None)
        try:
            os.remove(os.path.join(wurzel, sid, alt))
        except OSError:
            pass
    _schreibe(os.path.join(wurzel, sid), s)
    return s


def _bilder_setzen(s, wurzel, bilder):
    """8.0.158: Bilder im Streifen je Datei (Animation) - 1 = Einzelbild; die Breite muss sich glatt teilen lassen.
    Ohne Eintrag erkennt das Spiel selbst, ob ein Bild ein Streifen ist."""
    if not isinstance(bilder, dict):
        raise ValueError("Bilder im Streifen: ungültig.")
    alle = dict(s.get("bilder") or {})
    for datei, n in bilder.items():
        if datei not in s["dateien"]:
            raise ValueError("Unbekanntes Bild.")
        if n in (None, "", 0):                 # wieder automatisch erkennen
            alle.pop(datei, None)
            continue
        n = bilder_mod.streifen_zahl(n)
        with open(os.path.join(wurzel, s["id"], datei), "rb") as f:
            g = png_groesse(f.read(24))
        if not g or g[0] % n:
            raise ValueError("%d Bilder passen nicht in diesen Streifen (Breite %d)." % (n, g[0] if g else 0))
        alle[datei] = n                     # auch 1: dann zählt die Wahl der Eltern, nicht die Erkennung im Spiel
    s["bilder"] = alle


def aendern(wurzel, sid, rollen=None, himmel=None, name=None, bilder=None):
    s = holen(wurzel, sid)
    if not s:
        raise ValueError("Dieses Kachel-Set gibt es nicht.")
    if bilder is not None:
        _bilder_setzen(s, wurzel, bilder)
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
    # 8.0.158: ein Set ganz ohne Zuordnung (ZIP vor 8.0.158) bekommt sie nach Dateinamen - sonst zeigte das Spiel nur die Vorgaben
    rollen = (s.get("rollen") or {}) or rollen_raten(s.get("dateien") or {})
    bilder = s.get("bilder") or {}
    return {"id": s["id"], "name": s["name"], "vorlage": s.get("vorlage", ""), "himmel": s.get("himmel") or ["#8fd3ff", "#e6f7ff"],
            "rollen": {r: url(d) for r, d in rollen.items() if r in ROLLEN},
            "bilder": {r: bilder[d] for r, d in rollen.items() if r in ROLLEN and d in bilder}}
