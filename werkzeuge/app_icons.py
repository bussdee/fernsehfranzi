#!/usr/bin/env python3
"""8.0.280: App-Symbole der Eltern-App (PWA) aus Franzis eigenen Bildteilen (web/bilder/franzi, selbst gezeichnet).

Franzi winkt (hallo) vor einem runden Farbverlauf. Ausgabe in web/icons/app/:
  icon-192.png, icon-512.png    - "any": Franzi füllt fast das ganze Feld
  maskable-512.png              - "maskable": Franzi in der sicheren Mitte (80 %), Hintergrund randlos
  apple-180.png, favicon-32.png - Startbildschirm-Symbol und Tab-Symbol
Aufruf: .venv/bin/python werkzeuge/app_icons.py   (Pillow aus der Entwicklungsumgebung, nicht auf dem Pi nötig)
"""
import os

from PIL import Image, ImageDraw

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEILE = os.path.join(REPO, "web", "bilder", "franzi")
ZIEL = os.path.join(REPO, "web", "icons", "app")
FARBE = "lila"
OBEN, UNTEN = (124, 92, 255), (46, 160, 255)       # Verlauf wie das Logo „FernsehFranzi“


def franzi():
    """Franzi „hallo“ (512x512, durchsichtig), wie gemeinsam.js franzi() sie aus den Teilen legt."""
    bild = Image.new("RGBA", (512, 512))
    for name in ("arm-links-unten-%s" % FARBE, "arm-rechts-oben-%s" % FARBE, "koerper-%s" % FARBE,
                 "antenne-gruen-a-%s" % FARBE, "augen-offen", "mund-laecheln"):
        teil = Image.open(os.path.join(TEILE, name + ".png")).convert("RGBA")
        bild.alpha_composite(teil)
    return bild.crop(bild.getbbox())


def verlauf(groesse):
    v = Image.new("RGBA", (groesse, groesse))
    zeichne = ImageDraw.Draw(v)
    for y in range(groesse):
        a = y / max(1, groesse - 1)
        zeichne.line([(0, y), (groesse, y)], fill=tuple(round(o + (u - o) * a) for o, u in zip(OBEN, UNTEN)) + (255,))
    return v


def symbol(groesse, anteil, rund):
    hinten = verlauf(groesse)
    if rund:                                         # "any": abgerundetes Quadrat, Ecken durchsichtig
        maske = Image.new("L", (groesse, groesse))
        ImageDraw.Draw(maske).rounded_rectangle([0, 0, groesse - 1, groesse - 1], radius=round(groesse * 0.22), fill=255)
        hinten.putalpha(maske)
    f = franzi()
    k = groesse * anteil / max(f.size)
    f = f.resize((round(f.width * k), round(f.height * k)), Image.LANCZOS)
    hinten.alpha_composite(f, ((groesse - f.width) // 2, (groesse - f.height) // 2 + round(groesse * 0.02)))
    return hinten


def main():
    os.makedirs(ZIEL, exist_ok=True)
    for name, groesse, anteil, rund in (("icon-192", 192, 0.78, True), ("icon-512", 512, 0.78, True),
                                        ("maskable-512", 512, 0.58, False), ("apple-180", 180, 0.72, False),
                                        ("favicon-32", 32, 0.9, True)):
        symbol(groesse, anteil, rund).save(os.path.join(ZIEL, name + ".png"), optimize=True)
        print("web/icons/app/%s.png" % name)


if __name__ == "__main__":
    main()
