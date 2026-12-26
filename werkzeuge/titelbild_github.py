"""Titelbild fürs README und als „Social preview“ auf GitHub (docs/bilder/titel.png, 1280 × 640) aus den Bildschirmfotos des Handbuchs."""
import os

from playwright.sync_api import sync_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEITE = """<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: N; src: url(../web/fonts/noto-sans-500.woff2); font-weight: 500; } @font-face { font-family: N; src: url(../web/fonts/noto-sans-600.woff2); font-weight: 600; }
@font-face { font-family: N; src: url(../web/fonts/noto-sans-800.woff2); font-weight: 800; }
* { box-sizing: border-box; margin: 0; } body { width: 1280px; height: 640px; overflow: hidden; position: relative; color: #fff6e6; font-family: N, "Noto Sans", sans-serif;
  background: radial-gradient(circle at 78% 30%, #b9574f, transparent 55%), linear-gradient(120deg, #13224a, #3a2a6b 60%, #5b2f63); }
h1 { position: absolute; left: 56px; top: 128px; font-size: 58px; font-weight: 800; letter-spacing: -1.5px; } p { position: absolute; left: 58px; top: 222px; width: 400px; font-size: 29px; line-height: 1.35; font-weight: 500; color: #ffe2bf; }
ul { position: absolute; left: 58px; top: 340px; padding: 0; list-style: none; font-size: 21px; line-height: 1.75; font-weight: 600; } li::before { content: ""; display: inline-block; width: 10px; height: 10px; border-radius: 5px; background: #ffb45e; margin-right: 14px; vertical-align: 2px; }
.tv { position: absolute; left: 500px; top: 92px; width: 700px; border: 14px solid #11131d; border-radius: 22px; box-shadow: 0 26px 60px #0009; background: #11131d; } .tv img { display: block; width: 100%; border-radius: 9px; }
.fuss { position: absolute; left: 740px; top: 512px; width: 220px; height: 26px; background: #11131d; border-radius: 0 0 26px 26px; }
.handy { position: absolute; right: 34px; top: 226px; width: 184px; border: 8px solid #11131d; border-radius: 28px; overflow: hidden; box-shadow: 0 20px 44px #000b; } .handy img { display: block; width: 100%; }
</style><h1>FernsehFranzi</h1><p>Der Fernseher für Kinder auf dem Raspberry Pi</p>
<ul><li>Eltern bestimmen, was läuft</li><li>Franzi, das Haustier</li><li>Lernen, Musik, Filme, Spiele</li></ul>
<div class="tv"><img src="bilder/buch/franzis-welt.png"></div><div class="fuss"></div><div class="handy"><img src="bilder/buch/eltern-menue.png"></div>"""


def main():
    quelle, ziel = os.path.join(REPO, "docs/.titelbild.html"), os.path.join(REPO, "docs/bilder/titel.png")
    try:
        with open(quelle, "w", encoding="utf-8") as f:
            f.write(SEITE)
        with sync_playwright() as p:
            b = p.chromium.launch()
            s = b.new_page(viewport={"width": 1280, "height": 640})
            s.goto("file://" + quelle)
            s.evaluate("() => document.fonts.ready")
            s.wait_for_timeout(300)
            s.screenshot(path=ziel)
            b.close()
    finally:
        os.remove(quelle)
    print("✓ docs/bilder/titel.png (%d KB)" % (os.path.getsize(ziel) // 1024))


if __name__ == "__main__":
    main()
