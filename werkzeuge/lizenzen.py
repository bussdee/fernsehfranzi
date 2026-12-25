#!/usr/bin/env python3
"""Lizenzprüfung (v9, P15): Jede mitgelieferte Bild-, Ton-, Video-, Schrift- und PDF-Datei braucht einen Eintrag.

    python3 werkzeuge/lizenzen.py                          prüfen (läuft in ``make check``)
    python3 werkzeuge/lizenzen.py zuordnen ID DATEI …      neue Dateien einem Eintrag aus web/lizenzen.json zuordnen
    python3 werkzeuge/lizenzen.py aufraeumen               Zeilen gelöschter Dateien entfernen
    python3 werkzeuge/lizenzen.py freigabe                 offene Punkte vor einer Veröffentlichung (Rückgabewert 1, solange es welche gibt)

``web/lizenzen.json`` beschreibt Herkunft, Lizenz und Pflichten (die Eltern-Seite „Über und Lizenzen“ zeigt dieselbe Datei).
``werkzeuge/lizenz_dateien.txt`` nennt je Datei den Eintrag - bewusst jede einzeln, damit nichts Neues still durchrutscht.
Grenze: Wird eine Datei unter gleichem Namen durch eine fremde ersetzt, merkt das diese Prüfung nicht.
"""
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTE = os.path.join("web", "lizenzen.json")
DATEIEN = os.path.join("werkzeuge", "lizenz_dateien.txt")
ENDUNGEN = frozenset((
    "png jpg jpeg jfif webp gif svg bmp ico avif heic tif tiff psd kra xcf ai eps "
    "mp3 ogg oga opus wav flac m4a aac mid midi sf2 sfz mp4 m4v webm mkv mov avi "
    "ttf otf ttc woff woff2 eot pdf epub onnx zip").split())
# Private Bereiche: dürfen nie versioniert sein (.gitignore schützt nicht vor „git add -f“)
PRIVAT = re.compile(r"(^|/)(privat|band-songs|\.local|\.kiosk-profile)/|^(daten|logs|zeichnungen)/|^config/(?!beispiel/)"
                    r"|(^|/)(post-konto|pin)\.json$|craftpix", re.I)
STATUS = ("belegt", "eigen", "ungeklaert")
PFLICHT = ("id", "titel", "gruppe", "status", "quelle", "lizenz", "pflichten", "beleg")
KOPF = "# Jede mitgelieferte Mediendatei und ihr Eintrag in web/lizenzen.json. Pflege: python3 werkzeuge/lizenzen.py zuordnen ID DATEI …\n"


def versionierte(basis=REPO):
    r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=basis,
                       capture_output=True, text=True, check=True)
    return sorted({p for p in r.stdout.split("\0") if p and os.path.isfile(os.path.join(basis, p))})


def ist_medium(pfad, basis=REPO):
    """Bekannte Endung, oder binärer Inhalt (z. B. ein Bild ohne oder mit falscher Endung)."""
    if pfad.rsplit("/", 1)[-1].rpartition(".")[2].lower() in ENDUNGEN:
        return True
    with open(os.path.join(basis, pfad), "rb") as f:
        return b"\0" in f.read(8192)


def medien(pfade, basis=REPO):
    return [p for p in pfade if ist_medium(p, basis)]


def lies_liste(basis=REPO):
    with open(os.path.join(basis, LISTE), encoding="utf-8") as f:
        return json.load(f)["eintraege"]


def lies_dateien(basis=REPO):
    with open(os.path.join(basis, DATEIEN), encoding="utf-8") as f:
        return {p: i for i, p in (z.rstrip("\n").split("\t", 1) for z in f if z.strip() and not z.startswith("#"))}


def schreibe(zuordnung, basis=REPO):
    with open(os.path.join(basis, DATEIEN), "w", encoding="utf-8") as f:
        f.write(KOPF + "".join("%s\t%s\n" % (zuordnung[p], p) for p in sorted(zuordnung)))


def pruefe(pfade, eintraege, zuordnung, basis=REPO):
    fehler = ["%s: privater Bereich, gehört nicht ins Repository" % p for p in pfade if PRIVAT.search(p)]
    ids = [e.get("id") for e in eintraege]
    fehler += ["web/lizenzen.json: Kennung „%s“ doppelt" % i for i in sorted({i for i in ids if ids.count(i) > 1}, key=str)]
    for e in eintraege:
        fehlt = [f for f in PFLICHT if not e.get(f)]
        if fehlt:
            fehler.append("web/lizenzen.json: „%s“ ohne %s" % (e.get("id"), ", ".join(fehlt)))
        if e.get("status") not in STATUS:
            fehler.append("web/lizenzen.json: „%s“ hat einen unbekannten Status" % e.get("id"))
        if e.get("status") == "ungeklaert" and not e.get("vorschlag"):
            fehler.append("web/lizenzen.json: „%s“ ist ungeklärt und braucht einen Vorschlag" % e.get("id"))
        if e.get("lizenztext") and not os.path.isfile(os.path.join(basis, "web", e["lizenztext"].lstrip("/"))):
            fehler.append("web/lizenzen.json: Lizenztext %s fehlt" % e["lizenztext"])
    da = set(medien(pfade, basis))
    fehler += ["%s: kein Eintrag. Herkunft klären, dann: python3 werkzeuge/lizenzen.py zuordnen ID %s" % (p, p)
               for p in sorted(da - set(zuordnung))]
    fehler += ["%s: steht in der Liste, ist aber weg. python3 werkzeuge/lizenzen.py aufraeumen" % p for p in sorted(set(zuordnung) - da)]
    mitgeliefert = {e.get("id") for e in eintraege if e.get("mitgeliefert")}
    fehler += ["%s: Eintrag „%s“ gibt es nicht oder er gilt als nicht mitgeliefert" % (p, i)
               for p, i in sorted(zuordnung.items()) if i not in mitgeliefert]
    return fehler


def offene(eintraege):
    """Alles mit Vorschlag, das Dringendste zuerst."""
    return sorted((e for e in eintraege if e.get("vorschlag")), key=lambda e: e.get("dringlich", 9))


def main(argumente):
    befehl = argumente[0] if argumente else "pruefen"
    eintraege, zuordnung = lies_liste(), lies_dateien()
    if befehl == "zuordnen" and len(argumente) > 2:
        if argumente[1] not in {e["id"] for e in eintraege if e.get("mitgeliefert")}:
            raise SystemExit("Eintrag „%s“ gibt es nicht. Zuerst in web/lizenzen.json anlegen." % argumente[1])
        neu = [os.path.relpath(os.path.abspath(p), REPO) for p in argumente[2:]]
        fehlt = [p for p in neu if not os.path.isfile(os.path.join(REPO, p))]
        if fehlt:
            raise SystemExit("Nicht gefunden: " + ", ".join(fehlt))
        schreibe(dict(zuordnung, **{p: argumente[1] for p in neu}))
        print("  ✓ %d Datei(en) zugeordnet" % len(neu))
        return 0
    if befehl == "aufraeumen":
        bleibt = {p: i for p, i in zuordnung.items() if os.path.isfile(os.path.join(REPO, p))}
        schreibe(bleibt)
        print("  ✓ %d Zeile(n) entfernt" % (len(zuordnung) - len(bleibt)))
        return 0
    if befehl == "freigabe":
        for e in offene(eintraege):
            print("  %d  %s: %s" % (e.get("dringlich", 9), e["titel"], e["vorschlag"]))
        return 1 if offene(eintraege) else 0
    if befehl != "pruefen":
        raise SystemExit(__doc__)
    fehler = pruefe(versionierte(), eintraege, zuordnung)
    for f in fehler:
        print("  ✗ " + f)
    if fehler:
        return 1
    print("  ✓ %d Mediendateien zugeordnet, %d Einträge, davon %d ungeklärt (vor einer Veröffentlichung: werkzeuge/lizenzen.py freigabe)"
          % (len(zuordnung), len(eintraege), sum(e["status"] == "ungeklaert" for e in eintraege)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
