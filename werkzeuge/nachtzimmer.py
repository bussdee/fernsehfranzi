#!/usr/bin/env python3
"""Nachtbild von Franzis Zimmer vorbereiten (10.0): aus den Raumbildern werden breite Bilder mit ausgeschnittenen
Fensterscheiben. Am Fernseher kommen nur noch ihre Möbel dazu, dahinter steht der Nachthimmel (web/js/nachtzimmer.js).

    .venv/bin/python werkzeuge/nachtzimmer.py        -> web/bilder/raeume/nacht/<raum>.webp, Scheiben-Lage auf der Ausgabe
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HIER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "raeume")
BREIT, HOCH = 1600, 900
RAUM = 1125                                         # so breit ist der Raum darin (1,25 : 1 wie in „Franzi“), daneben nur Dunkel
SCHEIBE = (595, 172, 1000, 700)                     # darin liegen die Scheiben im Bild 1600 x 1320


def scheiben(b):
    """Maske der Scheiben: große Flächen in Himmel- und Blattfarben, von dunklen Linien umgeben."""
    roh = Image.new("L", b.size, 0)
    h, s, v = b.crop(SCHEIBE).convert("HSV").split()
    farbe = h.point(lambda x: 255 if 48 <= x <= 150 else 0)
    satt = s.point(lambda x: 255 if x > 70 else 0)
    weiss = ImageChops.multiply(s.point(lambda x: 255 if x <= 70 else 0), v.point(lambda x: 255 if x > 215 else 0))
    teil = ImageChops.lighter(ImageChops.multiply(farbe, satt), weiss)
    teil = teil.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    # nur zusammenhängende große Flächen: kleine blaue oder weiße Teile (Spielzeug-Zug, Vorhang) bleiben Bild
    px, fertig = teil.load(), Image.new("L", teil.size, 0)
    for y in range(0, teil.height, 6):
        for x in range(0, teil.width, 6):
            if px[x, y] != 255:
                continue
            ImageDraw.floodfill(teil, (x, y), 128)
            fleck = teil.point(lambda w: 255 if w == 128 else 0)
            k = fleck.getbbox()
            if sum(fleck.histogram()[255:]) > 4000 and k[2] - k[0] < 200:
                fertig = ImageChops.lighter(fertig, fleck)
            teil = teil.point(lambda w: 0 if w == 128 else w)
            px = teil.load()
    roh.paste(fertig.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MaxFilter(3)), SCHEIBE[:2])
    return roh


def breit(b, maske):
    """Ausschnitt 1,25 : 1 unten bündig, an den Seiten gespiegelt fortgesetzt."""
    b = b.copy()
    b.putalpha(ImageChops.invert(maske).filter(ImageFilter.GaussianBlur(.8)))
    b = b.crop((0, b.height - round(b.width / 1.25), b.width, b.height)).resize((RAUM, HOCH), Image.LANCZOS)
    aus = Image.new("RGBA", (BREIT, HOCH), (0, 0, 0, 255))
    rand = (BREIT - RAUM) // 2 + 1
    gespiegelt = b.transpose(Image.FLIP_LEFT_RIGHT)
    aus.paste(gespiegelt.crop((RAUM - rand, 0, RAUM, HOCH)), (0, 0))
    aus.paste(gespiegelt.crop((0, 0, rand, HOCH)), (BREIT - rand, 0))
    aus.paste(b, ((BREIT - RAUM) // 2, 0))
    return aus


def main():
    ziel = os.path.join(HIER, "nacht")
    os.makedirs(ziel, exist_ok=True)
    hell = Image.open(os.path.join(HIER, "raum-2.jpg")).convert("RGB")
    ecken = [(588, 187), (1035, 187), (1031, 776), (600, 776)]      # Rahmen mit Fensterbank; kommt auch ins Kinderzimmer, das keins hat
    for name, datei in (("raum-hell", "raum-2.jpg"), ("raum-spiel", "raum-spiel.jpg"), ("raum-zimmer", "raum-1.jpg")):
        b = Image.open(os.path.join(HIER, datei)).convert("RGB")
        if name == "raum-zimmer":
            form = Image.new("L", b.size, 0)
            ImageDraw.Draw(form).polygon(ecken, fill=255)
            b.paste((46, 24, 14), (0, 0), form.filter(ImageFilter.MaxFilter(7)))        # Kontur wie bei allen Zeichnungen
            b.paste(hell, (0, 0), form)
        m = scheiben(b)
        bild = breit(b, m)
        loecher = bild.getchannel("A").point(lambda w: 255 if w < 128 else 0)
        pfad = os.path.join(ziel, name + ".webp")
        bild.save(pfad, quality=72, alpha_quality=80, method=6)
        print(name, os.path.getsize(pfad) // 1024, "KB, Scheiben", [round(w / n, 4) for w, n in zip(loecher.getbbox(), (BREIT, HOCH) * 2)])


if __name__ == "__main__":
    sys.exit(main())
