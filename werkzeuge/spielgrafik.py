#!/usr/bin/env python3
"""Spielgrafik bauen: alle Motive der eigenen Spiele (nur am Entwicklungsrechner: Playwright, Pillow, fonttools).

Selbst gezeichnet in werkzeuge/spielgrafik/motive-*.txt, ohne fremde Vorlagen. Daraus entstehen
  web/fonts/spiel-<gruppe>.ttf   Farbschrift „FF Spiel“ (die Spiele schreiben ihre Zeichen wie bisher, nur schöner)
  web/bilder/spiele/gemalt/*     Hintergründe und Puzzle-Bilder (werkzeuge/spielgrafik/szenen.py)
  web/css/spielgrafik.css        der Abschnitt mit den @font-face-Regeln (welche Datei welche Zeichen hat)

    .venv/bin/python werkzeuge/spielgrafik.py [schrift] [szenen] [huepfen] [bilder]      (ohne Wahl: alles)
Danach werkzeuge/spielbilder_vorgaben.py: Vorlagen der Eltern-Seite.
"""
import glob
import io
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(HIER, "spielgrafik"))

import schrift  # noqa: E402
from zeichner import Zeichner, lies  # noqa: E402

GRUPPEN = {"tiere": ("tiere", "meer", "fabel"), "natur": ("essen", "garten"), "dinge": ("musik", "fahrt", "pflege"), "zeichen": ("zeichen",)}


def dateien(*namen):
    return [os.path.join(HIER, "spielgrafik", "motive-%s.txt" % n) for n in namen]


def alle_motive():
    return lies(*sorted(glob.glob(os.path.join(HIER, "spielgrafik", "motive-*.txt"))))


def rastern(seite, auftraege, spalten=12):
    """[(name, svg-Funktion(breite) -> svg, breite, hoehe)] -> {name: PIL-Bild}; alles durchsichtig, in einem Rutsch."""
    from PIL import Image
    aus = {}
    for start in range(0, len(auftraege), 48):
        teil, html, orte, x, y, zeile = auftraege[start:start + 48], "", [], 0, 0, 0
        for i, (name, svg, b, h) in enumerate(teil):
            if x + b > 2000:
                x, y, zeile = 0, y + zeile, 0
            s = re.sub(r'id="', 'id="m%d-' % i, svg).replace("url(#", "url(#m%d-" % i)
            html += '<div style="position:absolute;left:%dpx;top:%dpx">%s</div>' % (x, y, s)
            orte.append((name, x, y, b, h))
            x, zeile = x + b, max(zeile, h)
        seite.set_viewport_size({"width": 2000, "height": max(100, y + zeile)})
        seite.set_content('<body style="margin:0;background:transparent">' + html)
        blatt = Image.open(io.BytesIO(seite.screenshot(omit_background=True))).convert("RGBA")
        for name, x, y, b, h in orte:
            aus[name] = blatt.crop((x, y, x + b, y + h))
    return aus


def png(bild, farben=200):
    from PIL import Image
    p = io.BytesIO()
    bild.quantize(farben, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(p, "PNG", optimize=True)
    return p.getvalue()


def motiv_svg(motive, name, kante, rand=0):
    z = Zeichner(motive)
    inhalt = z.motiv(name)
    return z.svg(inhalt, kante, sicht="%s %s %s %s" % (-rand, -rand, 200 + 2 * rand, 200 + 2 * rand))


def himmel_png(bild):
    """Deckender Hintergrund als PNG (der Bild-Platz verlangt PNG): 256 Farben, gestreut - sonst hat der Himmel Streifen"""
    from PIL import Image
    p, voll = io.BytesIO(), bild.convert("RGB")
    # Palette aus den vorkommenden Farben, große Flächen nur gedämpft gewichtet: sonst verliert die kleine gelbe Sonne ihr Gelb
    grob = voll.quantize(256, method=Image.Quantize.FASTOCTREE).convert("RGB")
    muster = [f for paar in (voll.getcolors(1 << 24), grob.getcolors(1 << 24)) for n, f in paar for _ in range(max(1, round(n ** 0.35)))]
    probe = Image.new("RGB", (512, len(muster) // 512 + 1), muster[0])
    probe.putdata(muster)
    palette = probe.quantize(256, method=Image.Quantize.MEDIANCUT, kmeans=3)
    voll.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG).save(p, "PNG", optimize=True)
    return p.getvalue()


def bilder_bauen(seite, motive):
    """Einzelbilder der Spiele aus bilder.txt: ein Ordner je Spiel, feste Namen und Maße (web/bilder/spiele/<spiel>/)"""
    from huepfen import szenen_teile
    alle = szenen_teile(os.path.join(HIER, "spielgrafik", "bilder.txt"))
    teile = {**motive, **{n: ("", b) for n, b in alle.items() if "/" not in n}}
    klein, gross = [], []
    for kopf, befehle in alle.items():
        if "/" not in kopf:
            continue
        name, masse, *sicht = kopf.split()
        b, h = map(int, masse.split("x"))
        sb, sh = map(int, sicht[0].split("x")) if sicht else (b, h) if h >= 540 else (b * 200 // h, 200)
        z = Zeichner(teile)
        (gross if h >= 540 else klein).append((name, z.svg("".join(z.befehl(x) for x in befehle), b, h, "0 0 %d %d" % (sb, sh)), b, h))
    summe = 0
    for name, bild in {**rastern(seite, klein), **rastern(seite, gross)}.items():
        ziel = os.path.join(REPO, "web", "bilder", "spiele", name)
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        deckend = bild.getchannel("A").getextrema()[0] == 255
        if name.endswith(".jpg"):
            bild.convert("RGB").save(ziel, quality=88 if bild.height < 540 else 84, optimize=True)
        elif deckend and bild.height < 540:
            bild.convert("RGB").save(ziel, optimize=True)
        else:
            with open(ziel, "wb") as f:
                f.write(himmel_png(bild) if deckend else png(bild))
        summe += os.path.getsize(ziel)
    print("Einzelbilder: %d  %d KB" % (len(klein) + len(gross), summe // 1024))


def schriften_bauen(seite, motive):
    regeln = []
    for gruppe, teile in GRUPPEN.items():
        namen = [n for n in lies(*dateien(*teile))]
        bilder = rastern(seite, [(n, motiv_svg(motive, n, schrift.BILD), schrift.BILD, schrift.BILD) for n in namen])
        nach_code = {}
        for n in namen:
            code = ord(motive[n][0][0])
            if code in nach_code:
                raise ValueError("Zeichen doppelt: %s (%s)" % (motive[n][0], n))
            nach_code[code] = png(bilder[n])
        ziel = os.path.join(REPO, "web", "fonts", "spiel-%s.ttf" % gruppe)
        schrift.bauen(nach_code, ziel, "FF Spiel")
        regeln.append('@font-face { font-family: "FF Spiel"; src: url("/fonts/spiel-%s.ttf") format("truetype"); font-display: block;\n  unicode-range: %s; }'
                      % (gruppe, ", ".join("U+%X" % c for c in sorted(nach_code)) + ", U+FE0F"))
        print("%-8s %3d Motive  %4d KB" % (gruppe, len(namen), os.path.getsize(ziel) // 1024))
    css = os.path.join(REPO, "web", "css", "spielgrafik.css")
    with open(css, encoding="utf-8") as f:
        text = f.read()
    a, b = "/* <schrift> */", "/* </schrift> */"
    text = text[:text.index(a) + len(a)] + "\n" + "\n".join(regeln) + "\n" + text[text.index(b):]
    with open(css, "w", encoding="utf-8") as f:
        f.write(text)


def main(wahl):
    from playwright.sync_api import sync_playwright
    motive = alle_motive()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        seite = browser.new_page()
        if not wahl or "schrift" in wahl:
            schriften_bauen(seite, motive)
        if not wahl or "szenen" in wahl:
            import szenen
            szenen.bauen(seite, motive, os.path.join(REPO, "web", "bilder", "spiele", "gemalt"), rastern)
        if not wahl or "bilder" in wahl:
            bilder_bauen(seite, motive)
        if not wahl or "huepfen" in wahl:
            import huepfen
            huepfen.bauen(seite, motive, os.path.join(REPO, "web", "bilder", "spiele", "huepfen"), rastern)
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
