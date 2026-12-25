"""FernsehFranzi 8.0.68 - einfache eigene Beispiel-Texturen für „Franzi hüpft“ (web/bilder/spiele/huepfen/).

Selbst gezeichnet per Programm (Pixel-Stil, 16er-Raster vergrößert) - frei, keine fremden Grafiken. Eltern können jede
Textur unter Aussehen → Bild-Plätze → „Franzi hüpft“ durch ein eigenes Bild ersetzen.
Aufruf: .venv/bin/python werkzeuge/huepfen_beispiele.py
"""
import os
import random

from PIL import Image, ImageDraw

ZIEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "spiele", "huepfen")


def raster(n=16):
    b = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    return b, ImageDraw.Draw(b)


def speichern(bild, name, groesse):
    bild.resize((groesse, groesse), Image.NEAREST).save(os.path.join(ZIEL, name + ".png"), optimize=True)


def tupfen(d, farbe, anzahl, zufall, y0=0, y1=15):
    for _ in range(anzahl):
        x, y = zufall.randint(0, 15), zufall.randint(y0, y1)
        d.point((x, y), farbe)


def main():
    os.makedirs(ZIEL, exist_ok=True)
    z = random.Random(7)
    # Erde und Gras
    b, d = raster()
    d.rectangle((0, 0, 15, 15), (150, 98, 58, 255))
    tupfen(d, (120, 76, 44, 255), 22, z)
    tupfen(d, (178, 124, 80, 255), 10, z)
    speichern(b.convert("RGB"), "erde", 48)
    g = b.copy()
    d = ImageDraw.Draw(g)
    d.rectangle((0, 0, 15, 4), (92, 190, 92, 255))
    d.line((0, 0, 15, 0), (150, 230, 120, 255))
    for x in range(0, 16, 2):
        d.point((x, 5 + (x // 2) % 2), (92, 190, 92, 255))
    tupfen(d, (60, 150, 70, 255), 6, z, 1, 4)
    speichern(g.convert("RGB"), "gras", 48)
    # Block (Holzkiste)
    b, d = raster()
    d.rectangle((0, 0, 15, 15), (110, 64, 34, 255))
    d.rectangle((1, 1, 14, 14), (201, 138, 75, 255))
    d.line((1, 1, 14, 1), (235, 180, 110, 255))
    d.line((1, 14, 14, 14), (150, 95, 50, 255))
    for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
        d.point((x, y), (110, 64, 34, 255))
    d.line((3, 7, 12, 8), (150, 95, 50, 255))
    speichern(b.convert("RGB"), "block", 48)
    # Stacheln
    b, d = raster()
    for i in range(4):
        x = i * 4
        d.polygon([(x, 15), (x + 2, 6), (x + 3, 15)], (190, 196, 208, 255))
        d.line((x + 2, 6, x + 2, 14), (240, 244, 250, 255))
    d.rectangle((0, 14, 15, 15), (110, 116, 128, 255))
    speichern(b, "stacheln", 48)
    # Wasser
    b, d = raster()
    d.rectangle((0, 0, 15, 15), (40, 120, 220, 255))
    tupfen(d, (70, 150, 240, 255), 12, z)
    speichern(b.convert("RGB"), "wasser", 48)
    w = b.copy()
    d = ImageDraw.Draw(w)
    d.rectangle((0, 0, 15, 3), (120, 190, 255, 255))
    for x in range(0, 16, 4):
        d.line((x, 0, x + 1, 0), (230, 245, 255, 255))
    speichern(w.convert("RGB"), "wasser-oben", 48)
    # Baum (Laub) und Tanne
    b, d = raster()
    d.rectangle((7, 10, 8, 15), (120, 76, 44, 255))
    d.ellipse((2, 1, 13, 11), (60, 160, 70, 255))
    d.ellipse((4, 2, 9, 6), (110, 200, 100, 255))
    tupfen(d, (40, 120, 55, 255), 6, z, 5, 9)
    speichern(b, "baum", 64)
    b, d = raster()
    d.rectangle((7, 12, 8, 15), (120, 76, 44, 255))
    for i, (y, breite) in enumerate(((1, 2), (4, 4), (7, 5), (10, 6))):
        d.polygon([(7.5 - breite, y + 3), (7.5, y - 1 if i else y), (7.5 + breite, y + 3)], (40, 130, 80, 255))
    d.line((7, 1, 7, 12), (70, 165, 105, 255))
    speichern(b, "baum2", 64)
    # Stein
    b, d = raster()
    d.ellipse((2, 7, 14, 15), (128, 132, 140, 255))
    d.ellipse((4, 8, 9, 11), (170, 174, 182, 255))
    d.point((10, 12), (95, 98, 105, 255))
    speichern(b, "stein", 64)
    # Busch mit Blüten
    b, d = raster()
    d.ellipse((1, 6, 9, 15), (70, 170, 80, 255))
    d.ellipse((6, 5, 15, 15), (60, 155, 72, 255))
    for x, y in ((4, 9), (9, 8), (12, 11), (6, 12)):
        d.point((x, y), (255, 120, 170, 255))
    speichern(b, "busch", 32)
    # Zaun
    b, d = raster()
    for x in (2, 7, 12):
        d.rectangle((x, 6, x + 1, 15), (200, 150, 95, 255))
        d.point((x, 5), (200, 150, 95, 255))
    d.rectangle((0, 8, 15, 9), (170, 120, 70, 255))
    d.rectangle((0, 12, 15, 13), (170, 120, 70, 255))
    speichern(b, "zaun", 64)
    # Schild mit Pfeil
    b, d = raster()
    d.rectangle((7, 9, 8, 15), (120, 76, 44, 255))
    d.rectangle((2, 3, 13, 9), (201, 138, 75, 255))
    d.rectangle((2, 3, 13, 9), outline=(120, 76, 44, 255))
    d.line((5, 6, 10, 6), (90, 55, 30, 255))
    d.polygon([(10, 4), (12, 6), (10, 8)], (90, 55, 30, 255))
    speichern(b, "schild", 64)
    # Hügel (hinten, bläulich) - das Spiel zieht sie breit
    b, d = raster()
    d.ellipse((-4, 6, 20, 26), (150, 200, 225, 255))
    d.ellipse((2, 8, 8, 12), (180, 220, 240, 255))
    speichern(b, "huegel", 64)
    b, d = raster()
    d.ellipse((-6, 4, 22, 30), (175, 215, 235, 255))
    speichern(b, "huegel2", 128)
    # Grashalm
    b, d = raster()
    for x, h in ((4, 8), (7, 12), (10, 9), (12, 6)):
        d.line((x, 15, x + (1 if x % 2 else -1), 15 - h), (70, 170, 80, 255))
    speichern(b, "halm", 16)
    # 8.0.106: Grasränder (links, gespiegelt rechts) und Steg (dünne Plattform, links/Mitte/rechts)
    rand = g.copy()
    d = ImageDraw.Draw(rand)
    d.rectangle((0, 0, 1, 15), (0, 0, 0, 0))
    d.rectangle((0, 0, 3, 0), (0, 0, 0, 0))
    d.line((2, 1, 2, 15), (110, 64, 34, 255))
    d.line((2, 1, 2, 5), (60, 150, 70, 255))
    speichern(rand, "gras-links", 48)
    speichern(rand.transpose(Image.FLIP_LEFT_RIGHT), "gras-rechts", 48)
    b, d = raster()
    d.rectangle((0, 0, 15, 2), (92, 190, 92, 255))
    d.line((0, 0, 15, 0), (150, 230, 120, 255))
    d.rectangle((0, 3, 15, 6), (150, 98, 58, 255))
    d.line((0, 6, 15, 6), (110, 64, 34, 255))
    speichern(b, "steg", 48)
    s = b.copy()
    d = ImageDraw.Draw(s)
    d.rectangle((0, 0, 0, 6), (0, 0, 0, 0))
    d.point((1, 6), (0, 0, 0, 0))
    speichern(s, "steg-links", 48)
    speichern(s.transpose(Image.FLIP_LEFT_RIGHT), "steg-rechts", 48)
    print("Beispiel-Texturen ->", ZIEL)


if __name__ == "__main__":
    raise SystemExit("v9 P19: abgelöst durch werkzeuge/spielgrafik.py - dieses Skript würde die neuen Bilder überschreiben.")
    main()
