"""Szenen aus szenen.txt (Puzzle-Bilder, Hintergründe) als JPEG in web/bilder/spiele/gemalt/."""
import os

from zeichner import Zeichner


def lies(pfad):
    aus, jetzt = {}, None
    with open(pfad, encoding="utf-8") as f:
        for zeile in f:
            zeile = zeile.strip()
            if not zeile or zeile.startswith("//"):
                continue
            if zeile.startswith("= "):
                _, masse, name = zeile.split()
                b, h = map(int, masse.split("x"))
                jetzt = aus.setdefault(name, (b, h, []))[2]
            else:
                jetzt.append(zeile)
    return aus


def bauen(seite, motive, ziel, rastern):
    os.makedirs(ziel, exist_ok=True)
    auftraege = []
    for name, (b, h, befehle) in lies(os.path.join(os.path.dirname(os.path.abspath(__file__)), "szenen.txt")).items():
        z = Zeichner(motive)
        auftraege.append((name, z.svg("".join(z.befehl(x) for x in befehle), b, h, "0 0 %d %d" % (b, h)), b, h))
    summe = 0
    for name, bild in rastern(seite, auftraege).items():
        pfad = os.path.join(ziel, name + ".jpg")
        bild.convert("RGB").save(pfad, quality=84, optimize=True, progressive=False)
        summe += os.path.getsize(pfad)
    print("%d Szenen  %d KB" % (len(auftraege), summe // 1024))
