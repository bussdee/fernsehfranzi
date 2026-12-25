"""FernsehFranzi 8.0.193 - selbst gezeichnete Vorgaben für die Bass-Spiele (web/bilder/spiele/bass/...).

Per Programm gezeichnet (flacher, runder Stil wie Franzi, 4-fach gezeichnet und weich verkleinert) - keine fremden Grafiken.
Eltern ersetzen jedes Bild unter Aussehen → Bild-Plätze → „Bass-Spiele“ durch ein eigenes (ZIP mit allen Vorlagen dort).
Farben je Saite wie überall im Bass-Abenteuer: E rot, A gelb, D grün, G blau.
Aufruf: .venv/bin/python werkzeuge/bass_spiele_bilder.py
"""
import math
import os
import random

from PIL import Image, ImageDraw

SPIELE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "spiele")
WEB = os.path.join(SPIELE, "bass")
F = 4
SAITEN = {"e": (229, 83, 75), "a": (242, 182, 50), "d": (69, 179, 107), "g": (74, 143, 224)}


def leinwand(b, h=None, farbe=(0, 0, 0, 0)):
    bild = Image.new("RGBA", (b * F, (h or b) * F), farbe)
    return bild, ImageDraw.Draw(bild)


def fertig(bild, name, b, h=None, rgb=False, ordner="bass"):
    ziel = os.path.join(SPIELE, ordner)
    os.makedirs(ziel, exist_ok=True)
    klein = bild.resize((b, h or b), Image.LANCZOS)
    (klein.convert("RGB") if rgb else klein).save(os.path.join(ziel, name + ".png"), optimize=True)


def k(x):
    return int(round(x * F))


def kreis(d, cx, cy, r, **kw):
    d.ellipse((k(cx - r), k(cy - r), k(cx + r), k(cy + r)), **kw)


def dunkler(f, a=0.7):
    return tuple(int(c * a) for c in f) + (255,)


def heller(f, a=0.5):
    return tuple(int(c + (255 - c) * a) for c in f) + (255,)


def stern():
    b, d = leinwand(64)
    pkt = []
    for i in range(10):
        w = -math.pi / 2 + i * math.pi / 5
        r = 28 if i % 2 == 0 else 12.5
        pkt.append((k(32 + r * math.cos(w)), k(34 + r * math.sin(w))))
    d.polygon(pkt, fill=(255, 200, 50, 255), outline=(200, 130, 20, 255), width=k(2.5))
    kreis(d, 27, 27, 3.5, fill=(40, 30, 20, 255))                 # freundliche Augen
    kreis(d, 37, 27, 3.5, fill=(40, 30, 20, 255))
    d.arc((k(26), k(29), k(38), k(40)), 20, 160, fill=(40, 30, 20, 255), width=k(2.2))
    return b


def stein():
    b, d = leinwand(64)
    pkt = [(8, 44), (12, 24), (24, 12), (42, 10), (56, 22), (58, 44), (46, 56), (20, 56)]
    d.polygon([(k(x), k(y)) for x, y in pkt], fill=(128, 118, 112, 255), outline=(74, 66, 62, 255), width=k(2.5))
    d.polygon([(k(x), k(y)) for x, y in [(14, 26), (24, 16), (40, 14), (30, 26)]], fill=(160, 150, 144, 255))
    d.line([(k(34), k(32)), (k(44), k(40)), (k(42), k(48))], fill=(84, 76, 72, 255), width=k(2))
    return b


def ballon(farbe):
    b, d = leinwand(64, 80)
    d.line([(k(32), k(58)), (k(30), k(66)), (k(34), k(72)), (k(31), k(79))], fill=(230, 230, 230, 255), width=k(1.6))
    d.ellipse((k(10), k(4), k(54), k(56)), fill=farbe + (255,), outline=dunkler(farbe), width=k(2.2))
    d.polygon([(k(28), k(55)), (k(36), k(55)), (k(32), k(61))], fill=dunkler(farbe))
    d.ellipse((k(18), k(12), k(28), k(26)), fill=heller(farbe, 0.6))
    return b


def block(farbe):
    b, d = leinwand(64)
    d.rounded_rectangle((k(2), k(2), k(62), k(62)), radius=k(10), fill=dunkler(farbe, 0.75))
    d.rounded_rectangle((k(2), k(2), k(62), k(56)), radius=k(10), fill=farbe + (255,))
    d.rounded_rectangle((k(9), k(8), k(55), k(20)), radius=k(6), fill=heller(farbe, 0.35))
    return b


def hintergrund(z):
    """Kleine Bühne bei Nacht: Vorhang links/rechts, Lichtkegel, Bretterboden. 480 × 270, wird gestreckt."""
    b, d = leinwand(480, 270, (24, 30, 52, 255))
    licht, dl = leinwand(480, 270)                               # halbdurchsichtig: eigene Ebene, danach darübergelegt
    for i in range(40):                                          # Lichtpunkte hinten
        kreis(dl, z.uniform(70, 410), z.uniform(10, 120), z.uniform(0.6, 1.4), fill=(255, 240, 200, z.randint(60, 140)))
    for x in (130, 240, 350):                                    # Lichtkegel
        dl.polygon([(k(x - 10), 0), (k(x + 10), 0), (k(x + 60), k(205)), (k(x - 60), k(205))], fill=(255, 236, 170, 26))
    b = Image.alpha_composite(b, licht)
    d = ImageDraw.Draw(b)
    d.rectangle((0, k(205), k(480), k(270)), fill=(120, 78, 46, 255))         # Bühnenboden
    for y in (220, 238, 256):
        d.line([(0, k(y)), (k(480), k(y))], fill=(96, 60, 34, 255), width=k(1.5))
    for seite in (0, 1):                                         # Vorhang
        for i in range(5):
            x0 = i * 12 if seite == 0 else 480 - (i + 1) * 12
            rot = (150 - i * 8, 30, 46, 255)
            d.rectangle((k(x0), 0, k(x0 + 12), k(205)), fill=rot)
            d.line([(k(x0 + 6), 0), (k(x0 + 6), k(205))], fill=(110, 20, 34, 255), width=k(1.2))
    return b


# ------------------------------------------------------------ 8.0.195: Enten-Ampel (spiele/bass-ampel)
def strasse(z):
    """Von schräg oben: Wiese oben und unten, Straße in der Mitte (38–68 %), vier Zebrastreifen bei 20/40/60/80 %."""
    b, d = leinwand(480, 270, (120, 190, 96, 255))
    for _ in range(120):                                         # Grashalme
        x, y = z.uniform(0, 480), z.choice([z.uniform(0, 96), z.uniform(190, 270)])
        d.line([(k(x), k(y)), (k(x + z.uniform(-1.5, 1.5)), k(y - 4))], fill=(92, 160, 74, 255), width=k(1))
    d.rectangle((0, k(98), k(480), k(186)), fill=(92, 96, 108, 255))                       # Straße
    d.rectangle((0, k(98), k(480), k(102)), fill=(200, 200, 200, 255))                     # Bordsteine
    d.rectangle((0, k(182), k(480), k(186)), fill=(200, 200, 200, 255))
    for x in range(0, 480, 32):                                  # Mittellinie
        d.rectangle((k(x + 4), k(141), k(x + 20), k(143)), fill=(240, 220, 120, 255))
    for cx in (96, 192, 288, 384):                               # Zebrastreifen
        for y in range(106, 180, 12):
            d.rectangle((k(cx - 18), k(y), k(cx + 18), k(y + 6)), fill=(245, 245, 245, 255))
    for _ in range(14):                                          # Blumen
        x, y = z.uniform(10, 470), z.choice([z.uniform(10, 85), z.uniform(200, 260)])
        kreis(d, x, y, 2.2, fill=z.choice([(255, 220, 80, 255), (255, 140, 170, 255), (255, 255, 255, 255)]))
    return b


def ente():
    b, d = leinwand(64)
    d.ellipse((k(10), k(28), k(50), k(56)), fill=(255, 214, 60, 255), outline=(214, 160, 20, 255), width=k(2))   # Körper
    d.ellipse((k(30), k(10), k(54), k(34)), fill=(255, 214, 60, 255), outline=(214, 160, 20, 255), width=k(2))   # Kopf
    d.polygon([(k(52), k(20)), (k(62), k(24)), (k(52), k(28))], fill=(255, 140, 30, 255))                      # Schnabel
    kreis(d, 45, 19, 2.6, fill=(30, 30, 30, 255))
    d.chord((k(14), k(34), k(36), k(52)), 180, 360, fill=(240, 190, 40, 255))                                # Flügel
    d.line([(k(24), k(56)), (k(24), k(62))], fill=(255, 140, 30, 255), width=k(2.5))
    d.line([(k(36), k(56)), (k(36), k(62))], fill=(255, 140, 30, 255), width=k(2.5))
    return b


def auto():
    b, d = leinwand(96, 64)
    d.rounded_rectangle((k(4), k(24), k(92), k(50)), radius=k(10), fill=(90, 150, 230, 255), outline=(50, 100, 180, 255), width=k(2))
    d.rounded_rectangle((k(22), k(8), k(70), k(30)), radius=k(9), fill=(90, 150, 230, 255), outline=(50, 100, 180, 255), width=k(2))
    d.rounded_rectangle((k(28), k(12), k(44), k(26)), radius=k(3), fill=(200, 230, 255, 255))
    d.rounded_rectangle((k(48), k(12), k(64), k(26)), radius=k(3), fill=(200, 230, 255, 255))
    for cx in (24, 72):
        kreis(d, cx, 50, 9, fill=(40, 40, 46, 255)); kreis(d, cx, 50, 4, fill=(170, 170, 170, 255))
    kreis(d, 88, 34, 3, fill=(255, 240, 160, 255))                                                              # Licht vorne (rechts)
    return b


def ampel(an):
    b, d = leinwand(32, 64)
    d.rectangle((k(14), k(44), k(18), k(64)), fill=(70, 70, 70, 255))
    d.rounded_rectangle((k(4), k(2), k(28), k(46)), radius=k(6), fill=(40, 40, 46, 255))
    kreis(d, 16, 13, 8, fill=(240, 70, 60, 255) if an == "rot" else (90, 40, 40, 255))
    kreis(d, 16, 34, 8, fill=(70, 220, 110, 255) if an == "gruen" else (40, 80, 50, 255))
    return b


# ------------------------------------------------------------ 8.0.196: Bass-Zauberin (spiele/bass-zauber)
def zauberwald(z):
    """Lila Abendwald: Bäume hinten, Pilze, Weg unten (Figuren stehen bei 62 % der Höhe)."""
    b, d = leinwand(480, 270, (58, 40, 96, 255))
    licht, dl = leinwand(480, 270)
    for _ in range(50):
        kreis(dl, z.uniform(0, 480), z.uniform(0, 130), z.uniform(0.6, 1.6), fill=(255, 240, 200, z.randint(80, 180)))
    kreis(dl, 400, 40, 22, fill=(255, 246, 210, 220))                      # Mond
    b = Image.alpha_composite(b, licht); d = ImageDraw.Draw(b)
    for x in range(-10, 500, 46):                                          # Bäume hinten
        h = z.uniform(90, 140)
        d.rectangle((k(x + 18), k(200 - h * 0.4), k(x + 26), k(200)), fill=(50, 30, 60, 255))
        kreis(d, x + 22, 200 - h * 0.55, z.uniform(26, 34), fill=(46, 82, 90, 255))
    d.rectangle((0, k(190), k(480), k(270)), fill=(64, 110, 74, 255))       # Wiese
    d.rectangle((0, k(205), k(480), k(232)), fill=(150, 120, 90, 255))     # Weg
    for _ in range(8):                                                     # Pilze
        x, y = z.uniform(10, 470), z.choice([z.uniform(196, 202), z.uniform(240, 262)])
        d.rectangle((k(x - 1.5), k(y - 6), k(x + 1.5), k(y)), fill=(240, 230, 210, 255))
        d.chord((k(x - 7), k(y - 12), k(x + 7), k(y - 2)), 180, 360, fill=(220, 60, 70, 255))
    return b


def zauberin():
    b, d = leinwand(96, 128)
    d.polygon([(k(48), k(52)), (k(16), k(124)), (k(80), k(124))], fill=(140, 80, 200, 255), outline=(96, 50, 150, 255))   # Kleid
    for x, y in ((36, 96), (56, 110), (50, 80)):
        kreis(d, x, y, 3, fill=(255, 220, 90, 255))                                                     # Sterne aufs Kleid
    kreis(d, 48, 50, 18, fill=(255, 214, 184, 255))                                                        # Gesicht
    kreis(d, 42, 48, 2.6, fill=(40, 30, 30, 255)); kreis(d, 54, 48, 2.6, fill=(40, 30, 30, 255))
    d.arc((k(41), k(50), k(55), k(60)), 20, 160, fill=(160, 60, 60, 255), width=k(2))
    d.polygon([(k(24), k(38)), (k(72), k(38)), (k(52), k(2))], fill=(110, 60, 180, 255))                  # Hut
    d.rectangle((k(20), k(34), k(76), k(40)), fill=(90, 50, 150, 255))
    kreis(d, 52, 4, 4, fill=(255, 220, 90, 255))
    d.line([(k(76), k(70)), (k(92), k(50))], fill=(130, 90, 50, 255), width=k(4))                          # Zauberstab
    kreis(d, 92, 48, 5, fill=(255, 240, 140, 255))
    return b


def schleimi(farbe):
    b, d = leinwand(64)
    d.pieslice((k(6), k(10), k(58), k(86)), 180, 360, fill=farbe + (255,))
    d.rectangle((k(6), k(46), k(58), k(56)), fill=farbe + (255,))
    for x in (12, 26, 40, 52):                                             # Tropfen unten
        kreis(d, x, 56, 5, fill=farbe + (255,))
    d.ellipse((k(16), k(20), k(26), k(34)), fill=heller(farbe, 0.5))
    kreis(d, 24, 34, 6, fill=(255, 255, 255, 255)); kreis(d, 40, 34, 6, fill=(255, 255, 255, 255))
    kreis(d, 25, 35, 3, fill=(30, 30, 30, 255)); kreis(d, 41, 35, 3, fill=(30, 30, 30, 255))
    d.arc((k(26), k(38), k(38), k(48)), 20, 160, fill=dunkler(farbe, 0.5), width=k(2))
    return b


def zauber(art):
    b, d = leinwand(48)
    if art == "e":                                                         # Feuerball
        d.polygon([(k(4), k(18)), (k(28), k(14)), (k(28), k(34)), (k(4), k(30))], fill=(255, 170, 60, 200))
        kreis(d, 30, 24, 13, fill=(229, 83, 75, 255)); kreis(d, 32, 22, 7, fill=(255, 200, 80, 255))
    elif art == "a":                                                       # Stern
        pkt = []
        for i in range(10):
            w = -math.pi / 2 + i * math.pi / 5
            r = 20 if i % 2 == 0 else 8.5
            pkt.append((k(24 + r * math.cos(w)), k(25 + r * math.sin(w))))
        d.polygon(pkt, fill=(242, 182, 50, 255), outline=(200, 130, 20, 255))
    elif art == "d":                                                       # Blatt
        d.ellipse((k(6), k(12), k(42), k(36)), fill=(69, 179, 107, 255), outline=(40, 120, 70, 255), width=k(2))
        d.line([(k(8), k(24)), (k(40), k(24))], fill=(40, 120, 70, 255), width=k(2))
    else:                                                                  # Eiskristall
        for w in range(0, 180, 60):
            dx, dy = 20 * math.cos(math.radians(w)), 20 * math.sin(math.radians(w))
            d.line([(k(24 - dx), k(24 - dy)), (k(24 + dx), k(24 + dy))], fill=(74, 143, 224, 255), width=k(4))
        kreis(d, 24, 24, 6, fill=(200, 230, 255, 255))
    return b


# ------------------------------------------------------------ 8.0.197: Hüpf-Frosch (spiele/bass-frosch)
def teich(z):
    """Sonnige Teichwiese, Boden ab 80 % der Höhe (dort läuft der Frosch). Wird waagerecht gekachelt."""
    b, d = leinwand(480, 270, (150, 210, 245, 255))
    kreis(d, 60, 50, 24, fill=(255, 230, 120, 255))                                    # Sonne
    for x, y in ((180, 50), (330, 70), (430, 40)):                                     # Wolken
        for dx, r in ((-14, 12), (0, 17), (16, 12)):
            kreis(d, x + dx, y, r, fill=(255, 255, 255, 255))
    for i, x in enumerate(range(-20, 500, 60)):                                        # Hügel - nahtlos: Abstand 60, Breite 480
        kreis(d, x + 30, 230, (62, 72, 58, 68)[i % 4], fill=(120, 190, 100, 255))
    d.rectangle((0, k(216), k(480), k(270)), fill=(96, 170, 80, 255))                  # Boden
    d.rectangle((0, k(216), k(480), k(220)), fill=(80, 150, 66, 255))
    for x in range(0, 480, 120):                                                       # Teich-Streifen vorn
        d.ellipse((k(x + 20), k(240), k(x + 100), k(262)), fill=(90, 160, 220, 255))
        d.ellipse((k(x + 44), k(246), k(x + 60), k(252)), fill=(80, 170, 90, 255))   # Seerose
    return b


def frosch():
    b, d = leinwand(64)
    d.ellipse((k(8), k(26), k(56), k(58)), fill=(90, 190, 90, 255), outline=(50, 130, 60, 255), width=k(2))   # Körper
    for cx in (22, 42):                                                                                           # Glubschaugen
        kreis(d, cx, 24, 9, fill=(90, 190, 90, 255)); kreis(d, cx, 24, 6, fill=(255, 255, 255, 255)); kreis(d, cx + 1.5, 24, 3, fill=(20, 20, 20, 255))
    d.arc((k(20), k(36), k(44), k(50)), 20, 160, fill=(40, 100, 50, 255), width=k(2.5))                         # Lächeln
    d.ellipse((k(4), k(50), k(22), k(60)), fill=(70, 160, 70, 255)); d.ellipse((k(42), k(50), k(60), k(60)), fill=(70, 160, 70, 255))
    kreis(d, 16, 42, 3, fill=(255, 150, 160, 255)); kreis(d, 48, 42, 3, fill=(255, 150, 160, 255))           # Bäckchen
    return b


def stamm():
    b, d = leinwand(64, 40)
    d.rounded_rectangle((k(2), k(8), k(62), k(38)), radius=k(12), fill=(150, 100, 60, 255), outline=(100, 64, 36, 255), width=k(2))
    d.ellipse((k(46), k(8), k(62), k(38)), fill=(210, 170, 110, 255), outline=(100, 64, 36, 255), width=k(2))
    d.ellipse((k(51), k(16), k(57), k(30)), outline=(150, 110, 60, 255), width=k(1.5))
    return b


def busch():
    b, d = leinwand(64, 96)
    for cx, cy, r in ((32, 70, 26), (18, 52, 18), (46, 50, 18), (32, 30, 20)):
        kreis(d, cx, cy, r, fill=(50, 140, 70, 255))
    for cx, cy in ((20, 40), (40, 26), (46, 64), (24, 74)):
        kreis(d, cx, cy, 3.5, fill=(230, 70, 90, 255))                                # Beeren
    return b


def fliege():
    b, d = leinwand(32)
    d.ellipse((k(4), k(4), k(16), k(14)), fill=(220, 240, 255, 200)); d.ellipse((k(16), k(4), k(28), k(14)), fill=(220, 240, 255, 200))
    kreis(d, 16, 19, 7, fill=(60, 60, 70, 255)); kreis(d, 13, 17, 2, fill=(255, 255, 255, 255)); kreis(d, 19, 17, 2, fill=(255, 255, 255, 255))
    return b


# ------------------------------------------------------------ 8.0.198: Hühner-Hof (spiele/bass-huhn)
def hof(z):
    """Bauernhof: Scheune hinten, Zaun, Wiese; die vier Nester stehen bei 20/40/60/80 % und 78 % der Höhe."""
    b, d = leinwand(480, 270, (170, 220, 250, 255))
    for x, y in ((90, 40), (300, 30)):
        for dx, r in ((-14, 12), (0, 17), (16, 12)):
            kreis(d, x + dx, y, r, fill=(255, 255, 255, 255))
    d.rectangle((0, k(130), k(480), k(270)), fill=(140, 200, 100, 255))
    d.rectangle((k(330), k(60), k(450), k(140)), fill=(200, 60, 50, 255))                 # Scheune
    d.polygon([(k(320), k(64)), (k(390), k(20)), (k(460), k(64))], fill=(150, 40, 40, 255))
    d.rectangle((k(372), k(96), k(408), k(140)), fill=(250, 240, 220, 255))
    d.line([(k(372), k(96)), (k(408), k(140))], fill=(200, 60, 50, 255), width=k(3)); d.line([(k(408), k(96)), (k(372), k(140))], fill=(200, 60, 50, 255), width=k(3))
    for x in range(0, 480, 24):                                                            # Zaun
        d.rectangle((k(x + 4), k(118), k(x + 10), k(150)), fill=(230, 210, 170, 255))
    d.rectangle((0, k(126), k(480), k(131)), fill=(210, 190, 150, 255)); d.rectangle((0, k(140), k(480), k(145)), fill=(210, 190, 150, 255))
    for _ in range(90):
        x, y = z.uniform(0, 480), z.uniform(155, 270)
        d.line([(k(x), k(y)), (k(x + z.uniform(-1.5, 1.5)), k(y - 4))], fill=(110, 175, 80, 255), width=k(1))
    return b


def nest():
    b, d = leinwand(64, 40)
    d.ellipse((k(2), k(8), k(62), k(38)), fill=(170, 120, 60, 255), outline=(120, 80, 36, 255), width=k(2))
    for x in range(8, 58, 7):
        d.line([(k(x), k(12)), (k(x + 6), k(30))], fill=(210, 170, 100, 255), width=k(1.6))
    d.ellipse((k(12), k(8), k(52), k(18)), fill=(90, 60, 30, 255))
    return b


def kueken():
    b, d = leinwand(64)
    kreis(d, 32, 38, 20, fill=(255, 225, 80, 255))
    kreis(d, 32, 22, 13, fill=(255, 225, 80, 255))
    kreis(d, 27, 20, 2.6, fill=(30, 30, 30, 255)); kreis(d, 37, 20, 2.6, fill=(30, 30, 30, 255))
    d.polygon([(k(28), k(25)), (k(36), k(25)), (k(32), k(32))], fill=(255, 140, 30, 255))   # offener Schnabel: Hunger!
    d.line([(k(30), k(9)), (k(32), k(4)), (k(34), k(9))], fill=(255, 210, 60, 255), width=k(2))
    d.chord((k(12), k(30), k(28), k(48)), 90, 270, fill=(245, 205, 60, 255))
    return b


def mama():
    b, d = leinwand(64)
    d.ellipse((k(6), k(22), k(58), k(60)), fill=(255, 255, 255, 255), outline=(200, 200, 200, 255), width=k(2))
    kreis(d, 44, 22, 13, fill=(255, 255, 255, 255))
    d.polygon([(k(38), k(10)), (k(42), k(4)), (k(46), k(10)), (k(50), k(5)), (k(52), k(12))], fill=(230, 60, 60, 255))   # Kamm
    d.arc((k(38), k(18), k(46), k(24)), 0, 180, fill=(40, 40, 40, 255), width=k(2))                                    # Augen zu
    d.polygon([(k(56), k(22)), (k(63), k(25)), (k(56), k(28))], fill=(255, 160, 40, 255))
    d.chord((k(12), k(30), k(36), k(52)), 90, 270, fill=(235, 235, 235, 255))
    return b


def korn():
    b, d = leinwand(32)
    for x, y in ((10, 14), (18, 10), (22, 18), (12, 22), (20, 25)):
        d.ellipse((k(x - 3), k(y - 4), k(x + 3), k(y + 4)), fill=(240, 200, 70, 255), outline=(190, 140, 40, 255))
    return b


def main():
    z = random.Random(193)
    fertig(stern(), "stern", 64)
    fertig(stein(), "stein", 64)
    for n, f in SAITEN.items():
        fertig(ballon(f), "ballon-" + n, 64, 80)
        fertig(block(f), "block-" + n, 64)
    fertig(hintergrund(z), "hintergrund", 480, 270, rgb=True)
    fertig(strasse(z), "hintergrund", 480, 270, rgb=True, ordner="bass-ampel")
    fertig(ente(), "ente", 64, ordner="bass-ampel")
    fertig(auto(), "auto", 96, 64, ordner="bass-ampel")
    fertig(ampel("rot"), "ampel-rot", 32, 64, ordner="bass-ampel")
    fertig(ampel("gruen"), "ampel-gruen", 32, 64, ordner="bass-ampel")
    fertig(zauberwald(z), "hintergrund", 480, 270, rgb=True, ordner="bass-zauber")
    fertig(zauberin(), "zauberin", 96, 128, ordner="bass-zauber")
    for n, f in SAITEN.items():
        fertig(schleimi(f), "schleimi-" + n, 64, ordner="bass-zauber")
        fertig(zauber(n), "zauber-" + n, 48, ordner="bass-zauber")
    fertig(teich(z), "hintergrund", 480, 270, rgb=True, ordner="bass-frosch")
    fertig(frosch(), "frosch", 64, ordner="bass-frosch")
    fertig(stamm(), "stamm", 64, 40, ordner="bass-frosch")
    fertig(busch(), "busch", 64, 96, ordner="bass-frosch")
    fertig(fliege(), "fliege", 32, ordner="bass-frosch")
    fertig(hof(z), "hintergrund", 480, 270, rgb=True, ordner="bass-huhn")
    fertig(nest(), "nest", 64, 40, ordner="bass-huhn")
    fertig(kueken(), "kueken", 64, ordner="bass-huhn")
    fertig(mama(), "mama", 64, ordner="bass-huhn")
    fertig(korn(), "korn", 32, ordner="bass-huhn")
    for o in ("bass", "bass-ampel", "bass-zauber", "bass-frosch", "bass-huhn"):
        print(o, sorted(os.listdir(os.path.join(SPIELE, o))))


if __name__ == "__main__":
    raise SystemExit("v9 P19: abgelöst durch werkzeuge/spielgrafik.py - dieses Skript würde die neuen Bilder überschreiben.")
    main()
