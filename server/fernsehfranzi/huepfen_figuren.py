"""8.0.127: austauschbare Spielfigur für „Franzi hüpft“.

Eine Figur ist ein Ordner im Datenordner: spiele/huepfen/figuren/<id>/ mit den Bildern (001.png …) und figur.json:
  {"id": "f1", "name": "Ritterin", "dateien": {"001.png": "Idle.png", …}, "groessen": {"001.png": [768, 128]},
   "posen": {"stehen": {"dateien": ["001.png"], "bilder": 6}, "laufen": {...}, "springen": …, "fallen": …, "jubeln": …},
   "groesse": 1.0}

Eine Pose ist entweder EIN Bildstreifen (mehrere gleich breite Bilder nebeneinander, ``bilder`` = Anzahl) oder mehrere
Einzelbilder (``dateien`` mit mehreren Einträgen, je ein Bild). Die Eltern laden ein ZIP mit eigenen Bildern hoch
(z. B. Idle.png, Run.png, Jump.png …); die Posen werden an den Dateinamen erkannt und lassen sich danach von
Hand zuordnen. Ohne eigene Figur hüpft wie bisher Franzi (gezeichnet). Die Bilder bleiben am Gerät - nie im Repository.

8.0.157: Pakete mit mehreren Figuren (je Figur ein Ordner, z. B. Blue_Slime/, Green_Slime/ mit gleichen Dateinamen) werden
zu mehreren Figuren. Je Pose gewinnt die passendste Datei (Run.png vor Run+Attack.png, Bildstreifen vor Einzelbild);
eine Bildfolge aus Einzelbildern gibt es nur bei gleichem Namen mit Nummer (run1.png, run2.png …).
"""
import json
import os
import re
import shutil
import zipfile

from .huepfen_sets import png_groesse, kurzpfad, BILD_MAX, KANTE_MAX

POSEN = {"stehen": "Stehen", "laufen": "Laufen", "springen": "Springen (hoch)", "fallen": "Fallen (runter)", "jubeln": "Jubeln (am Ziel)"}
# Wörter in Dateinamen (klein, ohne Endung) → Pose; die erste passende Pose gewinnt
ERKENNEN = [("springen", ("jump", "spring", "hops")), ("fallen", ("fall",)), ("jubeln", ("win", "victory", "jubel", "happy", "cheer", "dance")),
            ("laufen", ("run", "walk", "lauf", "renn", "geh")), ("stehen", ("idle", "stand", "steh", "ruhe"))]
NEBEN = ("attack", "angriff", "hurt", "hit", "dead", "death", "die", "tot", "shot", "shoot", "throw", "kick", "punch", "slash",
         "block", "climb", "push", "crouch", "duck", "roll", "dash", "slide", "special", "skill", "cast")   # 8.0.157: Beiwörter → schlechter
ID = re.compile(r"^f[0-9]{1,3}$")
DATEI = re.compile(r"^[0-9]{3}\.png$")
FIGUREN_MAX = 12
BILDER_MAX = 200
ENTPACKT_MAX = 30 * 1024 * 1024
ZIP_MAX = 60 * 1024 * 1024
STREIFEN_MAX = 24


def _lies(ordner):
    try:
        with open(os.path.join(ordner, "figur.json"), encoding="utf-8") as f:
            s = json.load(f)
    except (OSError, ValueError):
        return None
    return s if isinstance(s, dict) and ID.match(str(s.get("id", ""))) else None


def _schreibe(ordner, s):
    with open(os.path.join(ordner, "figur.json.neu"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(os.path.join(ordner, "figur.json.neu"), os.path.join(ordner, "figur.json"))


def liste(wurzel):
    try:
        namen = sorted((n for n in os.listdir(wurzel) if ID.match(n)), key=lambda n: int(n[1:]))
    except FileNotFoundError:
        return []
    return [s for s in (_lies(os.path.join(wurzel, n)) for n in namen) if s]


def holen(wurzel, fid):
    return _lies(os.path.join(wurzel, fid)) if ID.match(str(fid or "")) else None


def streifen(groesse):
    """Wie viele gleich große Bilder liegen nebeneinander? (Breite ein Vielfaches der Höhe, 2–24) - sonst 1."""
    b, h = groesse
    n = b // h if h else 1
    return n if h and b % h == 0 and 2 <= n <= STREIFEN_MAX else 1


def _natuerlich(name):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name.lower())]


def _stamm(pfad):
    """Dateiname klein, ohne Endung und ohne Nummer am Ende: „Run_03.png“ → „run“; 8.0.258 auch „Idle (5).png“ → „idle“."""
    return re.sub(r"[\s_\-.]*[(\[]?\d+[)\]]?$", "", os.path.splitext(os.path.basename(pfad))[0].lower())


def posen_erkennen(dateien, groessen):
    """{datei: kurzpfad} → Posen nach Dateinamen.

    8.0.157: Je Pose zählt nur der beste Name (genau das Wort > Wort mit Zusatz > Wort mit Angriff/Treffer …); Dateien mit
    diesem Namen und einer Nummer (run1, run2 …) werden eine Folge aus Einzelbildern, sonst nimmt die Pose EINE Datei
    (lieber einen Bildstreifen)."""
    gefunden = {}
    for datei, pfad in sorted(dateien.items(), key=lambda x: _natuerlich(x[1])):
        wort = _stamm(pfad)
        for pose, woerter in ERKENNEN:
            treffer = [w for w in woerter if w in wort]
            if treffer:
                rest = wort
                for w in treffer:
                    rest = rest.replace(w, "")
                rest = re.sub(r"[^a-zäöüß]", "", rest)
                guete = 0 if not rest else (2 if any(n in wort for n in NEBEN) else 1)
                gefunden.setdefault(pose, []).append((guete, woerter.index(treffer[0]), datei))
                break
    posen = {}
    for pose, kandidaten in gefunden.items():
        bester = min((g, i) for g, i, _ in kandidaten)
        beste = [d for g, i, d in kandidaten if (g, i) == bester]
        staemme = {}
        for d in beste:
            staemme.setdefault(_stamm(dateien[d]), []).append(d)
        folge = max(staemme.values(), key=len)
        if len(folge) > 1 and all(streifen(groessen[d]) == 1 for d in folge):
            posen[pose] = {"dateien": folge[:STREIFEN_MAX], "bilder": 1}
        else:
            d = max(beste, key=lambda d: (streifen(groessen[d]), -beste.index(d)))
            posen[pose] = {"dateien": [d], "bilder": streifen(groessen[d])}
    if "stehen" not in posen and dateien:                       # ohne Treffer: das erste Bild steht
        erstes = sorted(dateien)[0]
        posen["stehen"] = {"dateien": [erstes], "bilder": streifen(groessen[erstes])}
    return posen


def _gruppen(eintraege):
    """8.0.157: mehrere Figuren in einem Paket? Ordner, in denen eine Steh- oder Lauf-Pose steckt, sind je eine Figur.
    Rückgabe: [(Ordnername oder "", [Einträge])] - bei nur einer Figur alles zusammen."""
    ordner = {}
    for i in eintraege:
        ordner.setdefault(os.path.dirname(i.filename), []).append(i)
    def figur(liste_):
        staemme = {_stamm(i.filename) for i in liste_}
        return any(any(w in st for w in woerter) for st in staemme for pose, woerter in ERKENNEN if pose in ("stehen", "laufen"))
    figuren = [(o, l) for o, l in sorted(ordner.items(), key=lambda x: _natuerlich(x[0])) if figur(l)]
    if len(figuren) < 2:
        return [("", eintraege)]
    return figuren


def _ordner_name(o):
    return re.sub(r"[_\-]+", " ", os.path.basename(o.rstrip("/"))).strip()[:30]


def anlegen(wurzel, name, zip_pfad):
    """Eine Figur aus dem ZIP (die erste, falls das Paket mehrere hat) - siehe anlegen_alle."""
    return anlegen_alle(wurzel, name, zip_pfad)[0]


def anlegen_alle(wurzel, name, zip_pfad):
    """8.0.157: alle Figuren aus dem ZIP anlegen (höchstens so viele, wie noch Platz ist). Rückgabe: Liste der Figuren."""
    vorhanden = liste(wurzel)
    if len(vorhanden) >= FIGUREN_MAX:
        raise ValueError("Es sind schon %d Figuren da – bitte erst eine löschen." % FIGUREN_MAX)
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
        raise ValueError("Die Bilder sind zusammen zu groß (höchstens 30 MB).")
    gruppen = _gruppen(eintraege)[:FIGUREN_MAX - len(vorhanden)]
    name = str(name or "").strip()
    neu = []
    try:
        for o, teil in gruppen:
            n = (name + " – " + _ordner_name(o)) if name and o else (_ordner_name(o) if o else name)
            neu.append(_eine(wurzel, n, z, teil, liste(wurzel)))
    except Exception:
        for f in neu:
            shutil.rmtree(os.path.join(wurzel, f["id"]), ignore_errors=True)
        raise
    return neu


def _eine(wurzel, name, z, eintraege, vorhanden):
    nr = max([int(s["id"][1:]) for s in vorhanden] + [0]) + 1
    fid = "f%d" % nr
    ordner = os.path.join(wurzel, fid)
    os.makedirs(ordner, exist_ok=False)
    dateien, groessen = {}, {}
    try:
        for i in sorted(eintraege, key=lambda i: _natuerlich(i.filename)):
            if i.file_size > BILD_MAX:
                continue
            daten = z.read(i)
            g = png_groesse(daten[:24])
            if not g or not 0 < g[0] <= KANTE_MAX or not 0 < g[1] <= KANTE_MAX:
                continue
            datei = "%03d.png" % (len(dateien) + 1)
            with open(os.path.join(ordner, datei), "wb") as f:
                f.write(daten)
            dateien[datei], groessen[datei] = kurzpfad(i.filename), list(g)
        if not dateien:
            raise ValueError("Keins der Bilder ließ sich lesen.")
    except Exception:
        shutil.rmtree(ordner, ignore_errors=True)
        raise
    s = {"id": fid, "name": str(name or "").strip()[:30] or "Figur %d" % nr, "dateien": dateien, "groessen": groessen,
         "posen": posen_erkennen(dateien, groessen), "groesse": 1.0}
    _schreibe(ordner, s)
    return s


def aendern(wurzel, fid, posen=None, name=None, groesse=None):
    s = holen(wurzel, fid)
    if not s:
        raise ValueError("Diese Figur gibt es nicht.")
    if posen is not None:
        if not isinstance(posen, dict) or any(p not in POSEN for p in posen):
            raise ValueError("Unbekannte Pose.")
        neu = {}
        for p, v in posen.items():
            if not v:
                continue
            dateien = v.get("dateien") if isinstance(v, dict) else None
            bilder = v.get("bilder", 1) if isinstance(v, dict) else 1
            if not isinstance(dateien, list) or not 1 <= len(dateien) <= STREIFEN_MAX or any(d not in s["dateien"] for d in dateien) \
                    or not isinstance(bilder, int) or isinstance(bilder, bool) or not 1 <= bilder <= STREIFEN_MAX:
                raise ValueError("Pose „%s“: Bilder passen nicht." % POSEN[p])
            neu[p] = {"dateien": dateien, "bilder": bilder if len(dateien) == 1 else 1}
        if "stehen" not in neu:
            raise ValueError("Die Pose „Stehen“ braucht ein Bild.")
        s["posen"] = neu
    if name is not None:
        s["name"] = str(name).strip()[:30] or s["name"]
    if groesse is not None:
        if not isinstance(groesse, (int, float)) or isinstance(groesse, bool) or not 0.4 <= groesse <= 3:
            raise ValueError("Größe 0,4 bis 3.")
        s["groesse"] = round(float(groesse), 2)
    _schreibe(os.path.join(wurzel, fid), s)
    return s


def loeschen(wurzel, fid):
    if not holen(wurzel, fid):
        raise ValueError("Diese Figur gibt es nicht.")
    shutil.rmtree(os.path.join(wurzel, fid))


def bild_pfad(wurzel, fid, datei):
    s = holen(wurzel, fid)
    if not s or not DATEI.match(str(datei or "")) or datei not in s["dateien"]:
        return None
    p = os.path.join(wurzel, fid, datei)
    return p if os.path.isfile(p) else None


def fuer_spiel(s):
    """Für den Fernseher: je Pose eine Liste von Bildern [Adresse, Nummer im Streifen, Bilder im Streifen]."""
    url = lambda d: "/api/huepfen/figur-bild?figur=%s&datei=%s" % (s["id"], d)
    posen = {}
    for p, v in (s.get("posen") or {}).items():
        if p not in POSEN:
            continue
        if len(v["dateien"]) > 1:
            posen[p] = [[url(d), 0, 1] for d in v["dateien"]]
        else:
            posen[p] = [[url(v["dateien"][0]), i, v["bilder"]] for i in range(v["bilder"])]
    return {"id": s["id"], "name": s["name"], "groesse": s.get("groesse", 1.0), "posen": posen}
