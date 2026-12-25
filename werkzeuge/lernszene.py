#!/usr/bin/env python3
"""Zerlegt die Lernszene (web/bilder/spiele/gemalt/lernen.jpg, P19) für die Runden im Lernort: Zimmer ohne Tafel und Tafel mit
durchsichtigen Ecken (als border-image, so passt sie sich jeder Aufgabe an). Nach einer neuen Szene noch einmal ausführen (braucht Pillow)."""
import os

from PIL import Image, ImageDraw

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder")
TAFEL = (246, 66, 1034, 474)


def main():
    bild = Image.open(os.path.join(WEB, "spiele", "gemalt", "lernen.jpg")).convert("RGB")
    ziel = os.path.join(WEB, "lernen")
    os.makedirs(ziel, exist_ok=True)
    tafel = bild.crop(TAFEL)
    maske = Image.new("L", (tafel.width * 4, tafel.height * 4), 0)
    ImageDraw.Draw(maske).rounded_rectangle((4, 4, maske.width - 5, maske.height - 5), radius=100, fill=255)
    tafel.putalpha(maske.resize(tafel.size, Image.LANCZOS))
    tafel.save(os.path.join(ziel, "tafel.webp"), quality=90, method=6)
    zimmer, (x0, y0, x1, y1) = bild.copy(), TAFEL
    x0, y0, x1, y1 = x0 - 4, y0 - 3, x1 + 4, y1 + 5
    links = bild.crop((x0 - 6, y0, x0, y1)).resize((1, y1 - y0), Image.BOX).resize((x1 - x0, y1 - y0))
    rechts = bild.crop((x1, y0, x1 + 6, y1)).resize((1, y1 - y0), Image.BOX).resize((x1 - x0, y1 - y0))
    verlauf = Image.linear_gradient("L").rotate(90).resize((x1 - x0, y1 - y0))         # links 0, rechts 255
    zimmer.paste(Image.composite(rechts, links, verlauf), (x0, y0))
    zimmer.save(os.path.join(ziel, "zimmer.jpg"), quality=88, optimize=True)


if __name__ == "__main__":
    main()
