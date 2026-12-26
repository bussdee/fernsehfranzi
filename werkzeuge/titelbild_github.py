"""Titelbild fürs README und als „Social preview“ auf GitHub (docs/bilder/titel.png, 1280 × 640) aus den Bildschirmfotos des Handbuchs."""
import os

from playwright.sync_api import sync_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEITE = """<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: N; src: url(../web/fonts/noto-sans-500.woff2); font-weight: 500; } @font-face { font-family: N; src: url(../web/fonts/noto-sans-600.woff2); font-weight: 600; }
@font-face { font-family: N; src: url(../web/fonts/noto-sans-800.woff2); font-weight: 800; }
* { box-sizing: border-box; margin: 0; } body { width: 1280px; height: 640px; overflow: hidden; position: relative; color: #fff6e6; font-family: N, "Noto Sans", sans-serif;
  background: radial-gradient(circle at 82% 24%, #a94f58, transparent 52%), linear-gradient(120deg, #101c40, #2d2560 58%, #4d2a5c); }
h1 { position: absolute; left: 52px; top: 44px; font-size: 64px; font-weight: 800; letter-spacing: -1.8px; line-height: 1; }
p { position: absolute; left: 54px; top: 124px; font-size: 28px; line-height: 1.32; font-weight: 600; color: #ffe2bf; width: 620px; }
.tv { position: absolute; border: 9px solid #0c0e17; border-radius: 16px; box-shadow: 0 22px 50px #000a; background: #0c0e17; } .tv img { display: block; width: 100%; border-radius: 7px; }
.tv b { position: absolute; left: 16px; top: -34px; padding: 5px 14px 6px; border-radius: 20px; background: #ffb45e; color: #22160a; font-size: 18px; font-weight: 800; }
.a { left: 54px; top: 250px; width: 556px; } .b { left: 642px; top: 54px; width: 408px; } .c { left: 642px; top: 344px; width: 408px; }
.handy { position: absolute; right: 38px; top: 150px; width: 196px; border: 8px solid #0c0e17; border-radius: 28px; background: #0c0e17; box-shadow: 0 20px 44px #000b; } .handy img { display: block; width: 100%; border-radius: 20px; }
.handy b { position: absolute; left: 50%; transform: translateX(-50%); top: -36px; white-space: nowrap; padding: 5px 14px 6px; border-radius: 20px; background: #ffb45e; color: #22160a; font-size: 18px; font-weight: 800; }
.zeile { position: absolute; left: 54px; bottom: 26px; font-size: 21px; font-weight: 600; color: #fff6e6; }
</style><h1>FernsehFranzi</h1><p>Der Smart-TV für Kinder und Jugendliche.<br>Auf dem Raspberry Pi, unter eurer Regie.</p>
<div class="tv a"><img src="bilder/ansicht-klar.png"><b>Jugend</b></div><div class="tv b"><img src="bilder/ansicht-studio.png"><b>Kinder</b></div>
<div class="tv c"><img src="bilder/ansicht-franzis-welt.png"><b>Für die Kleinen</b></div><div class="handy"><img src="bilder/buch/eltern-menue.png"><b>Eltern</b></div>
<div class="zeile">Filme · Musik · Lernen · Spiele · Zeitlimits</div>"""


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
