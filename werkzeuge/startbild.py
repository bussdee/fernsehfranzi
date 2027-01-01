"""9.3.2: Bilder für den Startbildschirm zeichnen (web/bilder/startbild/). Aufruf: .venv/bin/python werkzeuge/startbild.py

Dieselben Bilder zeigen nacheinander Plymouth (system/plymouth/), kiosk/startbild.py und die Startseite, solange sie lädt.
Alle Maße gelten für 1920 x 1080 und stehen in web/bilder/startbild/masse.json; ein Test vergleicht sie mit dem Plymouth-Skript.
"""
import base64
import io
import json
import os

from PIL import Image
from playwright.sync_api import sync_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(REPO, "web")
ZIEL = os.path.join(WEB, "bilder", "startbild")
MASSE = {"breite": 1920, "hoehe": 1080, "franzi": [625, 96], "punkte": [[804 + 68 * i, 852] for i in range(5)],
         "sterne": [[150, 130], [330, 300], [540, 90], [1330, 150], [1530, 330], [1740, 110], [1250, 380], [110, 420], [1830, 470], [610, 330]]}
ARM = {"franzi-1": -12, "franzi-2": 2, "franzi-3": 16}                 # Winkel des winkenden Arms


def daten(pfad, art):
    with open(os.path.join(WEB, pfad), "rb") as f:
        return "data:%s;base64,%s" % (art, base64.b64encode(f.read()).decode())


def teil(name, zusatz=""):
    return '<image href="%s" width="512" height="512" %s/>' % (daten("bilder/franzi/%s.png" % name, "image/png"), zusatz)


def franzi(winkel, augen="offen"):
    return ('<svg viewBox="-4 93 520 391" width="671" height="505" xmlns="http://www.w3.org/2000/svg">'
            + teil("arm-links-unten-grau") + '<g transform="rotate(%s 100 318)">' % winkel + teil("arm-rechts-oben-grau") + "</g>"
            + teil("koerper-grau") + teil("antenne-gruen-a-grau") + teil("augen-" + augen) + teil("mund-lachen") + "</svg>")


def seite():
    schrift = "".join('@font-face{font-family:T;font-weight:%s;src:url(%s)}' % (w, daten("fonts/noto-sans-%s.woff2" % w, "font/woff2")) for w in (600, 800))
    return """<!doctype html><style>%s*{margin:0}body{width:1920px;height:1080px;overflow:hidden;font-family:T;text-align:center;color:#fff;
      background:linear-gradient(#0a0b22e6,#16123ecc 45%%,#0a0b22d9),url(%s) center/cover}
      .schein{position:absolute;left:560px;top:-20px;width:800px;height:740px;background:radial-gradient(closest-side,#6f5cff66,#6f5cff00)}
      h1{position:absolute;left:0;right:0;top:640px;font-size:124px;font-weight:800;line-height:1.2;letter-spacing:-2px} h1 b{color:#ffd76a;font-weight:800}
      p{position:absolute;left:0;right:0;top:944px;font-size:38px;font-weight:600;line-height:1.3;color:#e6e2ff} p b{color:#ffd76a;font-weight:800}
      </style><div class=schein></div><h1>Fernseh<b>Franzi</b></h1><p>Entwickelt von <b>BussDee</b> &nbsp;·&nbsp; <b>familienfabrik.at</b></p>""" % (
        schrift, daten("bilder/start/huegel.jpg", "image/jpeg"))


def main():
    os.makedirs(ZIEL, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        s = b.new_page(viewport={"width": 1920, "height": 1080})

        def bild(html, name, breite, hoehe, durchsichtig=True):
            s.set_viewport_size({"width": breite, "height": hoehe})
            s.set_content(html)
            s.evaluate("document.fonts.ready")
            s.wait_for_timeout(300)
            roh = Image.open(io.BytesIO(s.screenshot(omit_background=durchsichtig)))
            if not durchsichtig:
                roh = roh.convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
            roh.save(os.path.join(ZIEL, name + ".png"), optimize=True)

        bild(seite(), "hintergrund", 1920, 1080, False)
        frei = "<!doctype html><style>*{margin:0;background:none}svg,i{display:block}</style>"
        for name, winkel in ARM.items():
            bild(frei + franzi(winkel), name, 671, 505)
        bild(frei + franzi(2, "zu"), "franzi-zu", 671, 505)
        kreis = frei + '<svg width="%d" height="%d" viewBox="-1 -1 2 2">%s</svg>'
        bild(kreis % (40, 40, '<circle r=".8" fill="#ffd76a"/>'), "punkt", 40, 40)
        bild(kreis % (36, 36, '<path d="M0-1Q.1-.1 1 0 .1.1 0 1-.1.1-1 0-.1-.1 0-1" fill="#fff"/>'), "stern", 36, 36)
        b.close()
    with open(os.path.join(ZIEL, "masse.json"), "w", encoding="utf-8") as f:
        json.dump(MASSE, f)
    for n in sorted(os.listdir(ZIEL)):
        print(n, os.path.getsize(os.path.join(ZIEL, n)) // 1024, "KB")


if __name__ == "__main__":
    main()
