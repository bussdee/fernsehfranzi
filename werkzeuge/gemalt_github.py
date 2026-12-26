"""Vergleichsbild „mitgeliefert / selbst gemalt“ (docs/bilder/selbst-gemalt.png) für README und Handbuch.

Dasselbe Level von „Franzi hüpft“ zweimal: klein die mitgelieferte Grafik, groß eigene Bilder auf den Bild-Plätzen, wie sie Eltern auf der
Eltern-Seite hochladen. Das HaarKeks-Monster (docs/bilder/haarkeks-monster.png, zwei Laufbilder nebeneinander) ist gemeinsam
mit Kind auf Papier gemalt und am PC nachgezogen; die Landschaft kritzelt dieses Skript.

    .venv/bin/python werkzeuge/gemalt_github.py
"""
import base64
import io
import math
import os
import random
import sys

from PIL import Image, ImageDraw

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests"), os.path.join(REPO, "werkzeuge")]

from bildschirmfotos_v9 import Szene, geh, setze  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

Z = random.Random(7)
MONSTER = os.path.join(REPO, "docs", "bilder", "haarkeks-monster.png")
PAPIER = (252, 248, 236, 255)
STRICH = (52, 48, 70, 255)


def krakel(d, punkte, farbe, breite=5, zu=False):
    """Linie mit zittriger Hand, zweimal nachgezogen."""
    if zu:
        punkte = list(punkte) + [punkte[0]]
    for _ in range(2):
        weg = []
        for (x1, y1), (x2, y2) in zip(punkte, punkte[1:]):
            n = max(2, int(math.dist((x1, y1), (x2, y2)) // 9))
            weg += [(x1 + (x2 - x1) * i / n + Z.uniform(-1.6, 1.6), y1 + (y2 - y1) * i / n + Z.uniform(-1.6, 1.6)) for i in range(n)]
        d.line(weg + [punkte[-1]], fill=farbe, width=breite, joint="curve")


def oval(x, y, rx, ry):
    return [(x + rx * math.cos(a / 9 * math.pi), y + ry * math.sin(a / 9 * math.pi)) for a in range(18)]


def ausmalen(bild, form, farbe, abstand=7, breite=6):
    """Fläche mit Buntstift: schräge Striche in leicht wechselnder Farbe, etwas Papier schaut durch."""
    b, h = bild.size
    maske = Image.new("L", bild.size, 0)
    ImageDraw.Draw(maske).polygon(form, fill=255)
    lage = Image.new("RGBA", bild.size, tuple(int(c * .45 + 252 * .55) for c in farbe[:3]) + (255,))
    d = ImageDraw.Draw(lage)
    for x in range(-h, b + h, abstand):
        ton = Z.randint(-16, 16)
        d.line([(x + Z.uniform(-3, 3), h), (x + h + Z.uniform(-3, 3), 0)], fill=tuple(max(0, min(255, c + ton)) for c in farbe[:3]) + (255,), width=breite)
    bild.paste(lage, (0, 0), maske)


def blatt(b=128, h=128, papier=False):
    return Image.new("RGBA", (b, h), PAPIER if papier else (0, 0, 0, 0))


def figur(*teile, b=128, h=128, papier=False):
    """teile: (Punkte, Farbe) – ausgemalt und umrandet."""
    bild = blatt(b, h, papier)
    for form, farbe in teile:
        ausmalen(bild, form, farbe)
        krakel(ImageDraw.Draw(bild), form, STRICH, 5, True)
    return bild


def rechteck(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def stern(x, y, r):
    return [(x + (r if i % 2 == 0 else r * .45) * math.sin(i * math.pi / 5), y - (r if i % 2 == 0 else r * .45) * math.cos(i * math.pi / 5)) for i in range(10)]


def zeichnungen():
    gruen, braun, blau, gelb, rot, lila = (86, 178, 74), (176, 120, 66), (84, 160, 226), (250, 200, 50), (232, 84, 76), (156, 104, 206)
    aus = {}
    erde = blatt(papier=True)
    ausmalen(erde, rechteck(0, 0, 128, 128), braun)
    d = ImageDraw.Draw(erde)
    for x, y in ((30, 40), (88, 84), (96, 24)):
        krakel(d, oval(x, y, 9, 6), (116, 74, 40, 255), 4, True)
    aus["erde"] = erde
    for n in ("gras", "gras-links", "gras-rechts"):
        g = erde.copy()
        ausmalen(g, rechteck(0, 0, 128, 44), gruen)
        krakel(ImageDraw.Draw(g), [(x, 40 + (12 if x // 16 % 2 else 0)) for x in range(0, 129, 16)], (40, 110, 44, 255), 6)
        aus[n] = g
    for n in ("steg", "steg-links", "steg-rechts"):
        aus[n] = figur((rechteck(0, 4, 127, 52), lila))
    aus["block"] = figur((rechteck(4, 4, 123, 123), rot), papier=True)
    aus["kiste"] = figur((rechteck(4, 4, 123, 123), braun), (rechteck(4, 50, 123, 78), gelb), papier=True)
    aus["wunderblock"] = figur((rechteck(4, 4, 123, 123), gelb), (stern(64, 66, 42), rot), papier=True)
    aus["block-leer"] = figur((rechteck(4, 4, 123, 123), (190, 184, 170)), papier=True)
    aus["baum"] = figur((rechteck(52, 70, 76, 126), braun), (oval(64, 44, 48, 40), gruen), (oval(44, 40, 7, 7), rot), (oval(80, 54, 7, 7), rot))
    aus["baum2"] = figur((rechteck(54, 96, 74, 126), braun), ([(64, 4), (112, 98), (16, 98)], (50, 146, 92)))
    aus["busch"] = figur((oval(38, 92, 32, 30), gruen), (oval(86, 88, 36, 34), (120, 196, 84)))
    aus["stein"] = figur((oval(64, 92, 50, 32), (164, 166, 178)))
    aus["stern"] = figur((stern(64, 68, 56), gelb))
    aus["muenze"] = figur((oval(64, 64, 48, 52), gelb))
    aus["herz"] = figur(([(64, 118), (12, 58), (24, 22), (48, 18), (64, 40), (80, 18), (104, 22), (116, 58)], rot))
    aus["ziel"] = figur((rechteck(24, 6, 34, 126), braun), ([(34, 8), (116, 34), (34, 62)], rot))
    aus["stacheln"] = figur(*(([(x, 126), (x + 20, 50), (x + 40, 126)], (150, 154, 172)) for x in (2, 44, 84)))
    for n in ("huegel", "huegel2"):
        aus[n] = figur((oval(64, 128, 60, 80), (150, 208, 120)))
    h = blatt(2400, 900, True)
    ausmalen(h, rechteck(0, 0, 2400, 900), (170, 214, 244), 15, 9)
    sonne = oval(1330, 170, 92, 92)
    ausmalen(h, sonne, gelb)
    d = ImageDraw.Draw(h)
    krakel(d, sonne, (236, 150, 30, 255), 8, True)
    for i in range(12):
        a = i * math.pi / 6
        krakel(d, [(1330 + 116 * math.cos(a), 170 + 116 * math.sin(a)), (1330 + 170 * math.cos(a), 170 + 170 * math.sin(a))], (240, 170, 40, 255), 9)
    for i, f in enumerate((rot, (244, 150, 50), gelb, gruen, blau, lila)):
        krakel(d, [(560 + (430 - i * 24) * math.cos(math.pi + t * math.pi / 24), 700 + (430 - i * 24) * math.sin(math.pi + t * math.pi / 24)) for t in range(25)], f + (255,), 20)
    for x, y in ((250, 170), (1080, 130), (1700, 190)):
        for dx, dy, r in ((-70, 14, 48), (0, -14, 66), (74, 12, 50)):
            w = oval(x + dx, y + dy, r, r * .7)
            d.polygon(w, fill=(255, 255, 255, 255))
            krakel(d, w, (120, 150, 190, 255), 5, True)
    for x, r, f in ((240, 420, (138, 204, 112)), (820, 520, (116, 190, 98)), (1420, 440, (148, 210, 120)), (2100, 560, (126, 198, 106))):
        w = oval(x, 960, r, 360)
        ausmalen(h, w, f, 14, 9)
        krakel(d, w, (64, 128, 64, 255), 7, True)
    aus["hintergrund"] = h
    return aus


def aufnahme(browser, eigene):
    with Szene(browser, None) as z:
        z.name()
        z.franzi()
        setze(z.hub, 65)
        for n, bild in eigene.items():
            puffer = io.BytesIO()
            bild.save(puffer, "PNG")
            z.hub.bildplatz_speichern("spiele/huepfen/%s.png" % n, puffer.getvalue())
        if eigene:
            with open(MONSTER, "rb") as f:
                z.hub.bildplatz_speichern("spiele/huepfen/schnecke.png", f.read(), 2)
        s = z.tv()
        geh(s, "spiel-huepfen")
        for _ in range(int(os.environ.get("OK", "2"))):
            s.keyboard.press("Enter")
            s.wait_for_timeout(1300)
        return Image.open(io.BytesIO(s.screenshot())).convert("RGB")


SEITE = """<style>* { box-sizing: border-box; margin: 0; } body { width: 1600px; height: 640px; position: relative; font: 700 27px "Noto Sans", sans-serif; color: #2b2438; background: #fff3dd; }
div { position: absolute; border: 7px solid #2b2438; border-radius: 18px; background: #fff; overflow: hidden; } b { position: absolute; padding: 4px 18px 6px; border-radius: 22px; background: #2b2438; color: #fff3dd; }
img { display: block; } .m img { height: 236px; margin: 14px auto; } .m i { display: block; width: 236px; height: 236px; margin: 10px auto; background: url(%s) 0 0 / 472px 236px; }</style>
<div class="m" style="left:24px;top:40px;width:470px;height:272px"><i></i></div><b style="left:44px;top:18px">1. Zusammen malen</b>
<div style="left:24px;top:372px;width:470px;height:244px"><img src="%s" width="456"></div><b style="left:44px;top:350px">So sieht es ab Werk aus</b>
<div style="left:524px;top:40px;width:1052px;height:576px"><img src="%s" width="1038"></div><b style="left:544px;top:18px">2. Hochladen und spielen</b>"""


def url(bild):
    puffer = io.BytesIO()
    bild.save(puffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(puffer.getvalue()).decode()


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ecke = (66, 206, 1132, 790)
        vorher, nachher = aufnahme(b, {}).crop((66, 206, 1166, 790)), aufnahme(b, zeichnungen()).crop(ecke)
        s = b.new_page(viewport={"width": 1600, "height": 640})
        s.set_content(SEITE % (url(Image.open(MONSTER)), url(vorher), url(nachher)))
        s.wait_for_timeout(300)
        ziel = os.path.join(REPO, "docs", "bilder", "selbst-gemalt.png")
        s.screenshot(path=ziel)
        b.close()
    print("✓ docs/bilder/selbst-gemalt.png (%d KB)" % (os.path.getsize(ziel) // 1024))


if __name__ == "__main__":
    main()
