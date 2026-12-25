"""FernsehFranzi 8.0.148 - selbst gezeichnete Vorgaben für Murmel-Labyrinth und RC-Wettrennen (web/bilder/spiele/...).

Per Programm gezeichnet (flacher, runder Stil wie Franzi, 4-fach gezeichnet und weich verkleinert) - keine fremden Grafiken.
Eltern ersetzen jedes Bild unter Aussehen → Bilder → „Murmel-Labyrinth“ bzw. „RC-Wettrennen“ durch ein eigenes.
Aufruf: .venv/bin/python werkzeuge/lenkspiele_bilder.py
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "spiele")
F = 4                                                    # Zeichenfaktor (glatte Kanten nach dem Verkleinern)


def leinwand(b, h=None, farbe=(0, 0, 0, 0)):
    h = h or b
    bild = Image.new("RGBA", (b * F, h * F), farbe)
    return bild, ImageDraw.Draw(bild)


def fertig(bild, ordner, name, b, h=None, rgb=False):
    os.makedirs(os.path.join(WEB, ordner), exist_ok=True)
    klein = bild.resize((b, h or b), Image.LANCZOS)
    (klein.convert("RGB") if rgb else klein).save(os.path.join(WEB, ordner, name + ".png"), optimize=True)


def k(x):
    return int(round(x * F))


def kreis(d, cx, cy, r, **kw):
    d.ellipse((k(cx - r), k(cy - r), k(cx + r), k(cy + r)), **kw)


# ------------------------------------------------------------------ Murmel-Labyrinth (Kacheln 64 × 64)
def holzbrett(z):
    """Helles Holz, kachelbar: Maserung läuft über den Rand durch."""
    b, d = leinwand(64, farbe=(222, 184, 132, 255))
    for i in range(9):
        y = z.uniform(0, 64)
        farbe = (z.randint(196, 210), z.randint(152, 166), z.randint(100, 112), 255)
        for dx in (-64, 0, 64):
            pkt = [(k(x + dx), k(y + 2.2 * math.sin((x + i * 7) / 64 * 2 * math.pi))) for x in range(0, 65, 4)]
            d.line(pkt, fill=farbe, width=k(z.uniform(0.6, 1.4)))
    for _ in range(2):                                   # Astloch
        x, y = z.uniform(10, 54), z.uniform(10, 54)
        d.ellipse((k(x - 3), k(y - 1.6), k(x + 3), k(y + 1.6)), outline=(176, 128, 78, 255), width=k(0.8))
    return b


def holzwand():
    """Dunkle Leiste mit Kante oben-links (Licht) und unten-rechts (Schatten)."""
    b, d = leinwand(64, farbe=(122, 78, 44, 255))
    d.rectangle((0, 0, k(64), k(6)), fill=(160, 110, 66, 255))
    d.rectangle((0, 0, k(6), k(64)), fill=(150, 102, 60, 255))
    d.rectangle((0, k(58), k(64), k(64)), fill=(88, 54, 30, 255))
    d.rectangle((k(58), 0, k(64), k(64)), fill=(96, 60, 34, 255))
    for y in (18, 34, 48):
        d.line((k(8), k(y), k(56), k(y + 2)), fill=(108, 68, 38, 255), width=k(1.2))
    return b


def loch():
    b, d = leinwand(64)
    kreis(d, 32, 32, 26, fill=(70, 44, 24, 255))
    kreis(d, 33, 34, 22, fill=(24, 14, 8, 255))
    kreis(d, 34, 36, 15, fill=(6, 4, 2, 255))
    d.arc((k(6), k(6), k(58), k(58)), 200, 340, fill=(150, 104, 62, 255), width=k(2.5))
    return b


def ziel():
    b, d = leinwand(64)
    kreis(d, 32, 32, 27, fill=(255, 214, 77, 255))
    kreis(d, 32, 32, 20, fill=(255, 245, 200, 255))
    kreis(d, 32, 32, 13, fill=(76, 175, 80, 255))
    pkt = []
    for i in range(10):                                  # Stern in der Mitte
        w = -math.pi / 2 + i * math.pi / 5
        r = 10 if i % 2 == 0 else 4.2
        pkt.append((k(32 + r * math.cos(w)), k(32 + r * math.sin(w))))
    d.polygon(pkt, fill=(255, 255, 255, 255))
    return b


def stern():
    b, d = leinwand(64)
    pkt = []
    for i in range(10):
        w = -math.pi / 2 + i * math.pi / 5
        r = 28 if i % 2 == 0 else 12.5
        pkt.append((k(32 + r * math.cos(w)), k(34 + r * math.sin(w))))
    d.polygon(pkt, fill=(255, 196, 40, 255), outline=(214, 140, 20, 255), width=k(2.5))
    kreis(d, 26, 28, 4, fill=(255, 240, 180, 255))
    return b


def murmel():
    """Glasmurmel in Weiß/Grau - das Spiel färbt sie je Spieler ein (Farbe kommt darunter, Glanz darüber)."""
    b, d = leinwand(64)
    kreis(d, 32, 32, 29, fill=(255, 255, 255, 70), outline=(0, 0, 0, 90), width=k(1.5))
    w, dw = leinwand(64)                                 # geschwungenes Band im Glas
    dw.arc((k(8), k(14), k(56), k(62)), 200, 340, fill=(255, 255, 255, 120), width=k(6))
    b.alpha_composite(w)
    kreis(d, 22, 20, 7, fill=(255, 255, 255, 220))       # Glanzpunkt
    kreis(d, 41, 44, 4, fill=(255, 255, 255, 90))
    return b


# ------------------------------------------------------------------ RC-Wettrennen
def gras(z):
    b, d = leinwand(64, farbe=(98, 172, 72, 255))
    for _ in range(140):
        x, y = z.uniform(0, 64), z.uniform(0, 64)
        farbe = z.choice([(84, 154, 60, 255), (116, 188, 84, 255), (78, 142, 56, 255)])
        for dx in (-64, 0, 64):
            for dy in (-64, 0, 64):
                d.line((k(x + dx), k(y + dy), k(x + dx + z.uniform(-1, 1)), k(y + dy - z.uniform(2, 4))), fill=farbe, width=k(0.8))
    return b


def strasse(z):
    b, d = leinwand(64, farbe=(92, 96, 104, 255))
    for _ in range(220):
        x, y = z.uniform(0, 64), z.uniform(0, 64)
        g = z.randint(80, 112)
        d.point((k(x), k(y)), fill=(g, g + 3, g + 8, 255))
        d.rectangle((k(x), k(y), k(x) + F, k(y) + F), fill=(g, g + 3, g + 8, 255))
    return b


def auto():
    """RC-Auto von oben, Spitze nach rechts (96 × 64). Weißer Lack - das Spiel färbt die Karosserie je Spieler."""
    b, d = leinwand(96, 64)
    for x in (22, 70):                                   # Räder
        for y in (8, 56):
            d.rounded_rectangle((k(x - 9), k(y - 6), k(x + 9), k(y + 6)), k(3), fill=(30, 30, 34, 255))
            d.line((k(x - 6), k(y), k(x + 6), k(y)), fill=(70, 70, 76, 255), width=k(1.5))
    d.rounded_rectangle((k(8), k(12), k(90), k(52)), k(16), fill=(250, 250, 250, 255), outline=(40, 40, 46, 255), width=k(2))
    d.polygon([(k(60), k(18)), (k(80), k(24)), (k(80), k(40)), (k(60), k(46))], fill=(120, 190, 240, 255))   # Scheibe
    d.rounded_rectangle((k(30), k(20), k(56), k(44)), k(6), fill=(230, 230, 230, 255))                     # Dach
    d.rectangle((k(4), k(16), k(10), k(48)), fill=(40, 40, 46, 255))                                         # Heckflügel
    kreis(d, 86, 20, 2.6, fill=(255, 240, 150, 255))                                                          # Scheinwerfer
    kreis(d, 86, 44, 2.6, fill=(255, 240, 150, 255))
    return b


def ziellinie():
    b, d = leinwand(64, 16)
    for i in range(16):
        for j in range(4):
            if (i + j) % 2 == 0:
                d.rectangle((k(i * 4), k(j * 4), k(i * 4 + 4), k(j * 4 + 4)), fill=(250, 250, 250, 255))
            else:
                d.rectangle((k(i * 4), k(j * 4), k(i * 4 + 4), k(j * 4 + 4)), fill=(28, 28, 32, 255))
    return b


def reifen():
    b, d = leinwand(64)
    for i, (x, y) in enumerate(((22, 40), (42, 40), (32, 24))):
        kreis(d, x, y, 13, fill=(34, 34, 38, 255), outline=(12, 12, 14, 255), width=k(1.5))
        kreis(d, x, y, 6, fill=(200, 60, 50, 255) if i % 2 else (240, 240, 240, 255))
    return b


def baum():
    b, d = leinwand(64)
    kreis(d, 34, 36, 26, fill=(0, 0, 0, 60))            # Schatten
    for cx, cy, r, farbe in ((32, 32, 26, (46, 120, 56, 255)), (26, 26, 15, (66, 150, 70, 255)), (38, 36, 12, (58, 138, 64, 255))):
        kreis(d, cx, cy, r, fill=farbe)
    kreis(d, 22, 22, 5, fill=(110, 190, 100, 255))
    return b


def main():
    z = random.Random(148)
    fertig(holzbrett(z), "murmel", "brett", 64, rgb=True)
    fertig(holzwand(), "murmel", "wand", 64, rgb=True)
    fertig(loch(), "murmel", "loch", 64)
    fertig(ziel(), "murmel", "ziel", 64)
    fertig(stern(), "murmel", "stern", 64)
    fertig(murmel(), "murmel", "murmel", 64)
    fertig(gras(z), "rennen", "gras", 64, rgb=True)
    fertig(strasse(z), "rennen", "strasse", 64, rgb=True)
    fertig(auto(), "rennen", "auto", 96, 64)
    fertig(ziellinie(), "rennen", "ziellinie", 64, 16)
    fertig(reifen(), "rennen", "reifen", 64)
    fertig(baum(), "rennen", "baum", 64)
    print("geschrieben:", sorted(os.listdir(os.path.join(WEB, "murmel"))), sorted(os.listdir(os.path.join(WEB, "rennen"))))


if __name__ == "__main__":
    raise SystemExit("v9 P19: abgelöst durch werkzeuge/spielgrafik.py - dieses Skript würde die neuen Bilder überschreiben.")
    main()
