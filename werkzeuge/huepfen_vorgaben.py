"""FernsehFranzi 8.0.136/137 - Vorgabe-Bilder für die übrigen Texturen von „Franzi hüpft“ (web/bilder/spiele/huepfen/).

Sie zeigen den Eltern Größe und Stil (64 × 64, durchsichtig); das Spiel nutzt eine solche Textur nur, wenn die Eltern ein
eigenes Bild hochladen - sonst zeichnet es wie bisher selbst. 8.0.137: alles selbst gezeichnet (einfache Formen), keine
fremden Grafiken und keine Schrift-Bilder - Bilder mit Lizenz kommen nur als Upload der Eltern.
Aufruf: .venv/bin/python werkzeuge/huepfen_vorgaben.py
"""
import math
import os

from PIL import Image, ImageDraw

ZIEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "spiele", "huepfen")
G = 64


def leer():
    b = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    return b, ImageDraw.Draw(b)


def formen():
    bilder = {}
    b, d = leer()                                    # Eis
    d.rounded_rectangle((1, 1, 62, 62), 8, fill=(191, 230, 255, 255), outline=(111, 180, 224, 255), width=3)
    d.rectangle((8, 8, 54, 14), fill=(255, 255, 255, 200)); d.rectangle((14, 20, 20, 44), fill=(255, 255, 255, 190))
    bilder["eis"] = b
    b, d = leer()                                    # Sprungfeder
    d.line([(14 if i % 2 == 0 else 50, 58 - i * 8) for i in range(6)], fill=(138, 147, 166, 255), width=5)
    d.rounded_rectangle((6, 10, 58, 18), 4, fill=(230, 80, 80, 255)); d.rectangle((6, 56, 58, 62), fill=(90, 96, 112, 255))
    bilder["feder"] = b
    b, d = leer()                                    # Bröckelblock
    d.rectangle((0, 0, 63, 63), fill=(150, 120, 96, 255))
    for x0, y0, x1, y1 in ((4, 4, 28, 28), (34, 4, 59, 24), (4, 34, 22, 59), (28, 30, 59, 59)):
        d.rectangle((x0, y0, x1, y1), fill=(176, 146, 118, 255))
    d.line([(10, 0), (30, 30), (22, 63)], fill=(96, 72, 56, 255), width=3); d.line([(30, 30), (63, 40)], fill=(96, 72, 56, 255), width=3)
    bilder["broeckel"] = b
    for name, punkte in (("hang-hoch", [(0, 63), (63, 0), (63, 63)]), ("hang-runter", [(0, 0), (63, 63), (0, 63)])):
        b, d = leer()
        d.polygon(punkte, fill=(150, 98, 58, 255))
        oben = [(0, 63), (63, 0)] if name == "hang-hoch" else [(0, 0), (63, 63)]
        d.line(oben, fill=(91, 191, 106, 255), width=10)
        bilder[name] = b
    b, d = leer()                                    # fahrende Plattform
    d.rounded_rectangle((0, 2, 63, 28), 10, fill=(59, 91, 219, 255)); d.rectangle((8, 8, 55, 13), fill=(255, 255, 255, 110))
    bilder["plattform"] = b
    b, d = leer()                                    # Leiter
    d.rectangle((14, 0, 22, 63), fill=(138, 90, 43, 255)); d.rectangle((42, 0, 50, 63), fill=(138, 90, 43, 255))
    for y in (8, 28, 48):
        d.rectangle((14, y, 50, y + 7), fill=(176, 122, 58, 255))
    bilder["leiter"] = b
    b, d = leer()                                    # Schwimm-Wasser
    d.rectangle((0, 0, 63, 63), fill=(70, 160, 230, 140))
    d.line([(x, 6 + (3 if (x // 8) % 2 else -3)) for x in range(0, 65, 8)], fill=(220, 245, 255, 230), width=4)
    bilder["schwimmwasser"] = b
    b, d = leer()                                    # Wind
    for x, y in ((14, 40), (32, 14), (50, 34)):
        d.line([(x, y), (x, y - 20)], fill=(255, 255, 255, 170), width=4)
        d.polygon([(x - 6, y - 16), (x + 6, y - 16), (x, y - 26)], fill=(255, 255, 255, 170))
    bilder["wind"] = b
    b, d = leer()                                    # Tür
    d.rounded_rectangle((8, 2, 56, 63), 10, fill=(128, 62, 40, 255)); d.rounded_rectangle((14, 8, 50, 63), 8, fill=(170, 96, 60, 255))
    d.ellipse((40, 34, 46, 40), fill=(255, 214, 79, 255))
    bilder["tuer"] = b
    for name, an in (("schalter", False), ("schalter-an", True)):
        b, d = leer()
        d.rounded_rectangle((12, 50, 52, 62), 4, fill=(122, 128, 144, 255))
        farbe = (76, 217, 100, 255) if an else (255, 90, 90, 255)
        spitze = (44, 18) if an else (20, 18)
        d.line([(32, 52), spitze], fill=farbe, width=6); d.ellipse((spitze[0] - 7, spitze[1] - 7, spitze[0] + 7, spitze[1] + 7), fill=farbe)
        bilder[name] = b
    b, d = leer()                                    # Tor
    d.rectangle((0, 0, 63, 63), fill=(89, 97, 122, 255))
    for x in (8, 24, 40, 56):
        d.rectangle((x - 3, 0, x + 3, 63), fill=(150, 158, 180, 255))
    bilder["tor"] = b
    b, d = leer()                                    # Ausgang
    d.rounded_rectangle((6, 0, 58, 63), 18, fill=(106, 75, 196, 255)); d.rounded_rectangle((14, 8, 50, 63), 14, fill=(201, 182, 255, 255))
    d.polygon([(22, 28), (36, 28), (36, 20), (48, 34), (36, 48), (36, 40), (22, 40)], fill=(58, 42, 122, 255))
    bilder["ausgang"] = b
    for name, farbe in (("portal-blau", (61, 165, 255)), ("portal-orange", (255, 155, 61))):
        b, d = leer()
        d.ellipse((6, 0, 58, 63), fill=farbe + (90,)); d.ellipse((10, 4, 54, 59), outline=farbe + (255,), width=6)
        bilder[name] = b
    return bilder


def figuren():
    """Gegenstände, Gegner und Fahnen - einfache Formen, selbst gezeichnet."""
    bilder = {}
    schwarz = (40, 36, 52, 255)
    b, d = leer()                                    # Stern
    pkt = [(32 + (28 if i % 2 == 0 else 12) * math.sin(i * math.pi / 5), 34 - (28 if i % 2 == 0 else 12) * math.cos(i * math.pi / 5)) for i in range(10)]
    d.polygon(pkt, fill=(255, 205, 60, 255), outline=(214, 150, 20, 255), width=3)
    bilder["stern"] = b
    b, d = leer()                                    # Münze
    d.ellipse((8, 6, 56, 58), fill=(240, 186, 50, 255), outline=(190, 130, 20, 255), width=4)
    d.ellipse((18, 16, 46, 48), outline=(255, 226, 120, 255), width=3)
    bilder["muenze"] = b
    b, d = leer()                                    # Herz
    d.ellipse((6, 10, 34, 38), fill=(232, 64, 88, 255)); d.ellipse((30, 10, 58, 38), fill=(232, 64, 88, 255))
    d.polygon([(8, 30), (56, 30), (32, 58)], fill=(232, 64, 88, 255)); d.ellipse((14, 16, 22, 24), fill=(255, 170, 180, 255))
    bilder["herz"] = b
    b, d = leer()                                    # Schlüssel
    d.ellipse((6, 18, 30, 42), outline=(230, 176, 40, 255), width=7)
    d.rectangle((28, 27, 58, 33), fill=(230, 176, 40, 255)); d.rectangle((46, 33, 52, 42), fill=(230, 176, 40, 255)); d.rectangle((38, 33, 43, 40), fill=(230, 176, 40, 255))
    bilder["schluessel"] = b
    b, d = leer()                                    # Flügel
    for k in range(4):
        d.ellipse((10 + k * 4, 14 + k * 8, 56 - k * 6, 30 + k * 8), fill=(240, 246, 255, 255), outline=(170, 190, 220, 255), width=2)
    bilder["fluegel"] = b
    b, d = leer()                                    # Portalkanone
    d.rounded_rectangle((8, 20, 52, 36), 6, fill=(91, 108, 255, 255)); d.rectangle((52, 24, 60, 32), fill=(255, 155, 61, 255))
    d.rounded_rectangle((14, 34, 26, 54), 4, fill=(60, 70, 160, 255))
    bilder["portalkanone"] = b
    b, d = leer()                                    # Seifenblase
    d.ellipse((6, 6, 58, 58), fill=(200, 240, 255, 70), outline=(150, 210, 250, 255), width=3); d.ellipse((16, 14, 28, 24), fill=(255, 255, 255, 200))
    bilder["seifenblase"] = b
    b, d = leer()                                    # Magnet
    d.arc((8, 8, 56, 56), 180, 360, fill=(224, 72, 72, 255), width=14)
    d.rectangle((8, 30, 22, 56), fill=(224, 72, 72, 255)); d.rectangle((42, 30, 56, 56), fill=(224, 72, 72, 255))
    d.rectangle((8, 46, 22, 56), fill=(220, 224, 232, 255)); d.rectangle((42, 46, 56, 56), fill=(220, 224, 232, 255))
    bilder["magnet"] = b
    b, d = leer()                                    # Riesenpilz
    d.rounded_rectangle((22, 34, 42, 60), 6, fill=(250, 236, 214, 255))
    d.pieslice((4, 6, 60, 62), 180, 360, fill=(230, 70, 60, 255))
    for x, y, r in ((18, 20, 5), (34, 14, 4), (46, 24, 5)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
    bilder["pilz"] = b
    b, d = leer()                                    # Schnecke (schaut nach links)
    d.rounded_rectangle((4, 44, 58, 56), 6, fill=(155, 208, 122, 255)); d.line([(10, 46), (6, 30)], fill=(155, 208, 122, 255), width=4)
    d.ellipse((2, 26, 10, 34), fill=schwarz); d.ellipse((22, 14, 56, 48), fill=(224, 160, 64, 255), outline=(184, 116, 42, 255), width=3)
    d.arc((30, 22, 48, 40), 0, 300, fill=(184, 116, 42, 255), width=3)
    bilder["schnecke"] = b
    b, d = leer()                                    # Biene
    d.ellipse((14, 4, 34, 22), fill=(220, 240, 255, 220)); d.ellipse((30, 4, 50, 22), fill=(220, 240, 255, 220))
    d.ellipse((8, 18, 56, 52), fill=(255, 200, 40, 255))
    for x in (22, 34, 46):
        d.rectangle((x - 3, 20, x + 3, 50), fill=schwarz)
    d.ellipse((12, 28, 18, 34), fill=schwarz)
    bilder["biene"] = b
    b, d = leer()                                    # Frosch (schaut nach links)
    d.ellipse((6, 24, 58, 58), fill=(110, 200, 90, 255)); d.ellipse((8, 12, 26, 30), fill=(110, 200, 90, 255)); d.ellipse((38, 12, 56, 30), fill=(110, 200, 90, 255))
    d.ellipse((12, 16, 22, 26), fill=(255, 255, 255, 255)); d.ellipse((42, 16, 52, 26), fill=(255, 255, 255, 255))
    d.ellipse((14, 19, 19, 24), fill=schwarz); d.ellipse((44, 19, 49, 24), fill=schwarz); d.arc((18, 34, 46, 50), 20, 160, fill=schwarz, width=3)
    bilder["frosch"] = b
    b, d = leer()                                    # 8.0.152: Igel (schaut nach links, Stacheln oben)
    d.polygon([(8 + i * 8 + (4 if k else 0), 30 if k else 14 + (i % 2) * 4) for i in range(7) for k in (0, 1)] + [(60, 44), (8, 44)],
              fill=(107, 79, 58, 255))
    d.ellipse((4, 30, 60, 58), fill=(201, 162, 122, 255)); d.ellipse((2, 40, 10, 48), fill=schwarz)
    d.ellipse((12, 36, 18, 42), fill=schwarz); d.rectangle((16, 54, 24, 60), fill=(120, 90, 64, 255)); d.rectangle((40, 54, 48, 60), fill=(120, 90, 64, 255))
    bilder["igel"] = b
    b, d = leer()                                    # 8.0.152: Spuckblume (schaut nach links)
    d.rectangle((29, 30, 35, 63), fill=(63, 154, 74, 255))
    d.ellipse((10, 44, 30, 54), fill=(63, 154, 74, 255)); d.ellipse((34, 40, 54, 50), fill=(63, 154, 74, 255))
    for i in range(8):
        w = i * math.pi / 4
        cx, cy = 32 + math.cos(w) * 16, 22 + math.sin(w) * 16
        d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(255, 207, 51, 255))
    d.ellipse((20, 10, 44, 34), fill=(138, 90, 43, 255)); d.ellipse((20, 18, 30, 26), fill=(58, 36, 16, 255))
    bilder["spuckblume"] = b
    b, d = leer()                                    # 8.0.152: Samen (Geschoss der Spuckblume)
    d.ellipse((14, 22, 50, 42), fill=(107, 66, 38, 255)); d.ellipse((20, 26, 30, 32), fill=(255, 255, 255, 140))
    bilder["samen"] = b
    for name, farbe in (("faehnchen", (245, 245, 245, 255)), ("faehnchen-an", (230, 64, 60, 255))):
        b, d = leer()
        d.rectangle((14, 6, 18, 60), fill=(120, 120, 130, 255)); d.polygon([(18, 8), (54, 18), (18, 30)], fill=farbe, outline=(90, 90, 100, 255))
        bilder[name] = b
    b, d = leer()                                    # Ziel (Karo-Fahne)
    d.rectangle((10, 4, 14, 60), fill=(120, 120, 130, 255))
    for i in range(5):
        for j in range(3):
            d.rectangle((14 + i * 8, 6 + j * 8, 21 + i * 8, 13 + j * 8), fill=schwarz if (i + j) % 2 else (255, 255, 255, 255))
    bilder["ziel"] = b
    # 8.0.155/156: Kiste, Wunderblock, leerer Block, Skateboard, Batterie, Erdloch
    b, d = leer()                                    # Kiste
    d.rectangle((2, 2, 61, 61), fill=(201, 138, 75, 255), outline=(122, 79, 36, 255), width=4)
    d.line([(6, 6), (57, 57)], fill=(122, 79, 36, 255), width=5); d.line([(57, 6), (6, 57)], fill=(122, 79, 36, 255), width=5)
    bilder["kiste"] = b
    b, d = leer()                                    # Wunderblock (das Spiel setzt ? ! ⚡ darüber)
    d.rounded_rectangle((1, 1, 62, 62), 10, fill=(255, 201, 51, 255), outline=(150, 90, 20, 255), width=3)
    d.rectangle((8, 7, 55, 13), fill=(255, 240, 180, 255))
    for x, y in ((8, 52), (52, 52), (8, 20), (52, 20)):
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(150, 90, 20, 255))
    bilder["wunderblock"] = b
    b, d = leer()                                    # leerer Block
    d.rounded_rectangle((1, 1, 62, 62), 10, fill=(160, 128, 96, 255), outline=(110, 84, 60, 255), width=3)
    for x, y in ((10, 10), (53, 10), (10, 53), (53, 53)):
        d.rectangle((x - 3, y - 3, x + 3, y + 3), fill=(110, 84, 60, 255))
    bilder["block-leer"] = b
    b, d = leer()                                    # Skateboard
    d.rounded_rectangle((3, 34, 60, 46), 6, fill=(232, 96, 63, 255)); d.rectangle((10, 36, 53, 38), fill=(255, 170, 140, 255))
    d.ellipse((10, 46, 22, 58), fill=(43, 43, 43, 255)); d.ellipse((41, 46, 53, 58), fill=(43, 43, 43, 255))
    bilder["skateboard"] = b
    b, d = leer()                                    # Batterie mit Blitz
    d.rounded_rectangle((16, 10, 48, 60), 6, fill=(58, 63, 85, 255)); d.rectangle((26, 4, 38, 10), fill=(201, 206, 216, 255))
    d.rectangle((20, 34, 44, 56), fill=(123, 224, 90, 255))
    d.polygon([(36, 14), (22, 36), (31, 36), (26, 56), (42, 30), (33, 30)], fill=(255, 225, 77, 255))
    bilder["batterie"] = b
    b, d = leer()                                    # Erdloch
    d.ellipse((2, 4, 61, 30), fill=(42, 29, 20, 255)); d.rectangle((4, 17, 59, 63), fill=(42, 29, 20, 170))
    d.polygon([(32, 56), (20, 40), (28, 40), (28, 28), (36, 28), (36, 40), (44, 40)], fill=(255, 255, 255, 190))
    bilder["erdloch"] = b
    b, d = leer()                                    # 8.0.158: Blitz (fliegt nach rechts - das Spiel spiegelt ihn)
    d.ellipse((20, 18, 60, 46), fill=(255, 240, 150, 110))
    d.line([(4, 32), (16, 22), (26, 40), (38, 22), (48, 40), (60, 32)], fill=(255, 225, 77, 255), width=6, joint="curve")
    bilder["blitz"] = b
    return bilder


def main():
    os.makedirs(ZIEL, exist_ok=True)
    bilder = formen()
    bilder.update(figuren())
    for name, bild in bilder.items():
        bild.save(os.path.join(ZIEL, name + ".png"), optimize=True)
    # Hintergrund: einfacher Himmel mit Hügeln (960 × 540, ohne Durchsicht)
    h = Image.new("RGB", (960, 540))
    d = ImageDraw.Draw(h)
    for y in range(540):
        t = y / 539
        d.line([(0, y), (959, y)], fill=(round(143 + (230 - 143) * t), round(211 + (247 - 211) * t), 255))
    for cx, r, farbe in ((150, 260, (160, 214, 170)), (520, 320, (140, 200, 150)), (860, 240, (160, 214, 170))):
        d.ellipse((cx - r, 540 - r * 0.55, cx + r, 540 + r), fill=farbe)
    for cx, cy in ((180, 90), (620, 140), (840, 70)):
        for dx, rr in ((-34, 26), (0, 36), (36, 28)):
            d.ellipse((cx + dx - rr, cy - rr, cx + dx + rr, cy + rr), fill=(255, 255, 255))
    h.save(os.path.join(ZIEL, "hintergrund.png"), optimize=True)
    print("%d Vorgaben -> %s" % (len(bilder) + 1, ZIEL))


if __name__ == "__main__":
    raise SystemExit("v9 P19: abgelöst durch werkzeuge/spielgrafik.py - dieses Skript würde die neuen Bilder überschreiben.")
    main()
