#!/usr/bin/env python3
"""Vier Möbel für Franzis Wohnung (Fernseher, Staffelei, Kalender, Briefkasten) zeichnen (nur am Entwicklungsrechner).

Selbst gezeichnet als SVG in diesem Skript, ohne fremde Vorlagen; im Stil der vorhandenen Möbel (web/bilder/dinge): warme
dunkle Kontur, Farbverläufe, Glanzkanten, Holzmaserung, Licht vom Fenster (links oben), Seitenflächen rechts im Schatten.
Chromium (Playwright) macht daraus durchsichtige PNG in web/bilder/start/.

    .venv/bin/python werkzeuge/wohnung_moebel.py [zielordner]
"""
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = "#4a1808"                                                                # Kontur
S = 'stroke="%s" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"' % K
F = 'stroke="%s" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"' % K

DEFS = """<defs>
<linearGradient id="holz" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#efa254"/><stop offset=".5" stop-color="#d97f38"/><stop offset="1" stop-color="#bd6227"/></linearGradient>
<linearGradient id="holzhell" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#f9b968"/><stop offset="1" stop-color="#dc8439"/></linearGradient>
<linearGradient id="holzdunkel" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#b75d27"/><stop offset="1" stop-color="#93421a"/></linearGradient>
<linearGradient id="latte" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffd08a"/><stop offset=".45" stop-color="#e2934a"/><stop offset="1" stop-color="#a9551f"/></linearGradient>
<linearGradient id="rot" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#ff8a5c"/><stop offset=".45" stop-color="#ea5a35"/><stop offset="1" stop-color="#b8341c"/></linearGradient>
<linearGradient id="rotdunkel" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a83018"/><stop offset="1" stop-color="#7d1f10"/></linearGradient>
<linearGradient id="gelb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe184"/><stop offset=".45" stop-color="#ffc53a"/><stop offset="1" stop-color="#dc8a1c"/></linearGradient>
<linearGradient id="gelbtuer" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffefb0"/><stop offset=".6" stop-color="#ffcf55"/><stop offset="1" stop-color="#e89c28"/></linearGradient>
<linearGradient id="papier" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffdf3"/><stop offset="1" stop-color="#f5dfb6"/></linearGradient>
<linearGradient id="metall" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff"/><stop offset=".5" stop-color="#cfc6bd"/><stop offset="1" stop-color="#82756b"/></linearGradient>
<radialGradient id="glas" cx=".32" cy=".25" r="1"><stop offset="0" stop-color="#5fa3b8"/><stop offset=".5" stop-color="#2c5c7c"/><stop offset="1" stop-color="#15304d"/></radialGradient>
<radialGradient id="knopf" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#fffbe8"/><stop offset=".6" stop-color="#f0cf8e"/><stop offset="1" stop-color="#b98440"/></radialGradient>
<linearGradient id="himmel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7fd0f2"/><stop offset="1" stop-color="#fdf0cf"/></linearGradient>
<linearGradient id="wiese" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a5dc63"/><stop offset="1" stop-color="#4f9f47"/></linearGradient>
<linearGradient id="wiese2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7cc45a"/><stop offset="1" stop-color="#37803f"/></linearGradient>
<radialGradient id="sonne" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#fff3a6"/><stop offset=".6" stop-color="#ffd046"/><stop offset="1" stop-color="#f7a72d"/></radialGradient>
<filter id="quer" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency=".006 .11" numOctaves="3" seed="7"/><feColorMatrix values="0 0 0 0 .42  0 0 0 0 .16  0 0 0 0 .04  0 0 0 -3.6 2.02"/><feComposite operator="in" in2="SourceGraphic"/></filter>
<filter id="hoch" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency=".11 .006" numOctaves="3" seed="4"/><feColorMatrix values="0 0 0 0 .42  0 0 0 0 .16  0 0 0 0 .04  0 0 0 -3.6 2.02"/><feComposite operator="in" in2="SourceGraphic"/></filter>
<filter id="weich" x="-.3" y="-.3" width="1.6" height="1.6"><feGaussianBlur stdDeviation="6"/></filter>
<filter id="pinsel"><feTurbulence type="fractalNoise" baseFrequency=".03" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="9"/></filter>
</defs>"""


def holz(d, fuellung="holz", maser="quer", staerke=.5, kontur=S):
    """Fläche mit Verlauf, Maserung und Kontur."""
    staerke *= .6
    return ('<path d="%s" fill="url(#%s)"/><path d="%s" fill="#000" filter="url(#%s)" opacity="%s"/><path d="%s" fill="none" %s/>' % (d, fuellung, d, maser, staerke, d, kontur))


def glanz(d, b=6, o=.75):
    return '<path d="%s" fill="none" stroke="#fff6d8" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" opacity="%s"/>' % (d, b, o)


def punkte(*p):
    return "".join('<ellipse cx="%s" cy="%s" rx="7" ry="5" fill="#fff6d8" opacity=".9"/>' % x for x in p)


FERNSEHER = "".join([
    # Schrank: Seite, Platte, Front mit zwei Türen, Füße
    holz("M52 640h38l-6 34H60ZM446 640h40l-6 34h-26ZM556 598h26l-5 32h-17Z", "holzdunkel", "hoch", .3),
    holz("M500 464L590 428V606L500 648Z", "holzdunkel", "hoch", .55),
    holz("M40 464H500V648H40Z"),
    '<path d="M44 468H496V486H44Z" fill="#6b2a0e" opacity=".35"/>',
    holz("M64 496H262V628H64ZM278 496H476V628H278Z", "holzhell", "quer", .5, F),
    '<path d="M78 614V510H248M292 614V510H462" fill="none" stroke="#fff0c4" stroke-width="5" opacity=".75" stroke-linecap="round"/><path d="M80 616H250V512M294 616H464V512" fill="none" stroke="#8a3d15" stroke-width="5" opacity=".45" stroke-linecap="round"/>',
    '<circle cx="240" cy="562" r="10" fill="url(#knopf)" %s/><circle cx="300" cy="562" r="10" fill="url(#knopf)" %s/>' % (F, F),
    holz("M24 436L118 396H606L512 436ZM24 436H512V466H24Z", "holzhell", "quer", .45),
    holz("M512 436L606 396V424L512 466Z", "holzdunkel", "quer", .4),
    glanz("M40 445H300", 6), punkte((40, 456), (494, 456)),
    # Schatten des Geräts auf der Platte
    '<ellipse cx="322" cy="418" rx="236" ry="13" fill="#4a1808" opacity=".5" filter="url(#weich)"/>',
    # Antenne
    '<path d="M262 128L176 24M292 128L392 14" fill="none" stroke="%s" stroke-width="15" stroke-linecap="round"/><path d="M262 128L176 24M292 128L392 14" fill="none" stroke="#d9cbbd" stroke-width="6" stroke-linecap="round"/>' % K,
    '<circle cx="174" cy="22" r="13" fill="url(#rot)" %s/><circle cx="394" cy="14" r="11" fill="url(#rot)" %s/>' % (F, F),
    '<path d="M226 138a52 34 0 0 1 104 0Z" fill="url(#holzdunkel)" %s/>' % S,
    # Gehäuse: Füße, Seite, Front
    '<path d="M126 398h44l-8 20h-30ZM404 398h44l-6 20h-30Z" fill="#7d1f10" %s/>' % F,
    '<path d="M470 144L520 124Q540 122 540 142V366Q540 380 526 386L470 404Z" fill="url(#rotdunkel)" %s/>' % S,
    '<path d="M120 136H456Q486 136 486 166V374Q486 404 456 404H120Q90 404 90 374V166Q90 136 120 136Z" fill="url(#rot)" %s/>' % S,
    '<path d="M94 374Q94 400 120 400H456Q482 400 482 374V350Q470 380 440 380H140Q104 380 94 350Z" fill="#7d1f10" opacity=".35"/>',
    glanz("M104 220V172Q104 150 128 150H300", 8), glanz("M326 150H346", 8),
    # Bildröhre
    '<path d="M134 164H342Q372 164 372 194V346Q372 376 342 376H134Q108 376 108 346V194Q108 164 134 164Z" fill="#f3d9a4" %s/>' % F,
    '<path d="M150 180Q240 170 330 180Q354 183 356 206Q362 270 356 334Q354 357 330 360Q240 370 150 360Q126 357 124 334Q118 270 124 206Q126 183 150 180Z" fill="url(#glas)" %s/>' % S,
    '<circle cx="242" cy="270" r="56" fill="#ffe7a8" opacity=".22" filter="url(#weich)"/><path d="M220 232Q216 230 216 236V304Q216 311 222 307L278 275Q283 271 278 267Z" fill="#fff3d0" stroke="#f0bb5c" stroke-width="4" stroke-linejoin="round"/>',
    '<path d="M138 232Q140 198 168 195L226 191Q160 214 146 262Q138 262 138 232Z" fill="#fff" opacity=".38"/><path d="M340 300Q338 340 304 346" fill="none" stroke="#fff" stroke-width="6" opacity=".22" stroke-linecap="round"/>',
    # Bedienfeld
    "".join('<circle cx="428" cy="%d" r="24" fill="url(#knopf)" %s/><path d="M%d %dL%d %d" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % (y, F, 428 - dx, y - dy, 428 + dx, y + dy, K) for y, dx, dy in ((200, 9, 11), (264, 13, -4))),
    "".join('<path d="M404 %dH452" stroke="#7d1f10" stroke-width="7" stroke-linecap="round"/><path d="M405 %dH451" stroke="#ffad85" stroke-width="3" stroke-linecap="round" opacity=".7"/>' % (y, y + 5) for y in (316, 334, 352, 370)),
])

STAFFELEI = "".join([
    # hinteres Bein, Seitenbeine, Mittelholm
    holz("M214 60H236L262 640H242Z", "holzdunkel", "hoch", .4),
    holz("M118 440H148L62 692H34ZM300 440H328L412 692H384Z", "latte", "hoch", .45),
    holz("M208 14Q208 6 216 6H232Q240 6 240 14V470H208Z", "latte", "hoch", .45),
    glanz("M216 20V62", 5),
    # Leinwand mit Kante
    '<path d="M398 84L416 74V426L398 440Z" fill="#c9a878" %s/><path d="M48 84L66 74H416L398 84Z" fill="#fff8e2" %s/>' % (F, F),
    '<path d="M48 84H398V440H48Z" fill="url(#papier)" %s/>' % S,
    '<clipPath id="bild"><path d="M68 104H378V420H68Z"/></clipPath><g clip-path="url(#bild)"><g filter="url(#pinsel)"><path d="M50 80H400V440H50Z" fill="url(#himmel)"/>'
    '<path d="M80 150Q120 128 160 146T240 138" fill="none" stroke="#fff" stroke-width="20" stroke-linecap="round" opacity=".8"/>'
    '<circle cx="306" cy="172" r="42" fill="url(#sonne)"/><path d="M306 108v-14M352 126l12-12M370 172h16M260 126l-12-12" stroke="#ffc53a" stroke-width="9" stroke-linecap="round"/>'
    '<path d="M50 330Q130 250 230 312T410 280V450H50Z" fill="url(#wiese2)"/><path d="M50 372Q160 300 270 360T410 344V450H50Z" fill="url(#wiese)"/>'
    '<path d="M80 392q30-20 60-8M220 404q40-22 80-6" fill="none" stroke="#d9f09a" stroke-width="7" stroke-linecap="round" opacity=".7"/></g>'
    '<path d="M132 268H208V338H132Z" fill="#fff0cf" stroke="#7a3a1c" stroke-width="5" stroke-linejoin="round"/><path d="M190 268H208V338H190Z" fill="#c98a54" opacity=".35"/><path d="M118 272L170 222L222 272Z" fill="url(#rot)" stroke="#7a2412" stroke-width="5" stroke-linejoin="round"/>'
    '<path d="M160 298H182V338H160Z" fill="#a9551f" stroke="#7a3a1c" stroke-width="4"/></g>',
    '<path d="M48 84H398V440H48Z" fill="none" stroke="#fff" stroke-width="0"/>',
    holz("M196 66H252V98H196Z", "holzhell", "quer", .4, F), '<circle cx="224" cy="82" r="6" fill="url(#knopf)" %s/>' % F,
    # Ablage mit Pinsel und Farbtuben
    '<path d="M40 440H406V452H40Z" fill="#4a1808" opacity=".35"/>',
    holz("M404 446L430 434V464L404 478Z", "holzdunkel", "quer", .4), holz("M22 446H404V478H22Z", "holzhell", "quer", .5),
    glanz("M36 454H210", 5), punkte((36, 468), (392, 468)),
    '<path d="M268 440L352 424" stroke="%s" stroke-width="15" stroke-linecap="round"/><path d="M268 440L340 426" stroke="#5aa7e6" stroke-width="7" stroke-linecap="round"/><path d="M342 418l28-2q10 2 0 9l-26 6Z" fill="#ffd046" %s/>' % (K, F),
    '<path d="M92 420h50v22H92Z" fill="url(#rot)" %s/><path d="M142 424h14v14h-14Z" fill="url(#metall)" %s/>' % (F, F), glanz("M100 427h28", 4),
])

KALENDER = "".join([
    '<path d="M166 22L78 82M166 22L254 82" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round"/><path d="M166 22L78 82M166 22L254 82" fill="none" stroke="#e9c79a" stroke-width="4" stroke-linecap="round"/>' % K,
    '<circle cx="166" cy="20" r="13" fill="url(#metall)" %s/>' % F,
    '<path d="M30 88H314V366H30Z" fill="#d8b884" %s/><path d="M24 80H308V358H24Z" fill="#efd9ae" %s/>' % (F, F),
    '<path d="M18 86Q18 72 32 72H288Q302 72 302 86V310L254 350H32Q18 350 18 336Z" fill="url(#papier)" %s/>' % S,
    '<path d="M302 310L254 350Q262 326 250 308Q276 318 302 310Z" fill="#fffdf3" %s/><path d="M250 340Q256 326 250 312" fill="none" stroke="#c9a878" stroke-width="7" opacity=".6"/>' % F,
    '<path d="M18 86Q18 72 32 72H288Q302 72 302 86V146H18Z" fill="url(#rot)" %s/><path d="M22 132H298V143H22Z" fill="#7d1f10" opacity=".4"/>' % S,
    glanz("M34 88H190", 7), glanz("M210 88H224", 7),
    "".join('<path d="M%d 54V94" stroke="%s" stroke-width="17" stroke-linecap="round"/><path d="M%d 56V92" stroke="url(#metall)" stroke-width="9" stroke-linecap="round"/><path d="M%d 58V88" stroke="#e8ded4" stroke-width="7" stroke-linecap="round"/>' % (x, K, x, x) for x in (76, 160, 244)),
    '<path d="M22 146H298V160H22Z" fill="#b98a55" opacity=".28"/>',
    "".join('<rect x="%d" y="%d" width="36" height="28" rx="5" fill="%s"/>' % (40 + 50 * s, 172 + 42 * z, "#f3a27c" if s == 4 else "#dcc09a")
            for z in range(4) for s in range(5) if not (z == 3 and s > 3) and (z, s) != (2, 2)),
    '<path d="M150 270q12 20 16 4q4-14 16 0q8 12-16 30q-18-12-16-34Z" fill="#ea5a35" opacity="0"/><circle cx="158" cy="270" r="25" fill="none" stroke="#d8432a" stroke-width="8"/><path d="M147 270l8 9 15-18" fill="none" stroke="#3f8f4a" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>',
])

BRIEFKASTEN = "".join([
    holz("M26 268H330V312H26Z", "holz", "quer", .5), glanz("M40 279H150", 5), punkte((40, 298), (316, 298)),
    # Korpus nach hinten, Tür vorn
    '<path d="M100 44H282Q346 46 346 128V270H100Z" fill="url(#gelb)" %s/>' % S,
    '<path d="M104 200H342V266H104Z" fill="#a85c10" opacity=".28"/><path d="M196 62H284Q318 64 326 96" fill="none" stroke="#fff6d0" stroke-width="10" stroke-linecap="round" opacity=".85"/>',
    '<path d="M24 270V132A80 88 0 0 1 184 132V270Z" fill="#c67a18" %s/>' % S,
    '<path d="M34 262V134A70 78 0 0 1 174 134V262Z" fill="url(#gelbtuer)"/><path d="M46 200V136Q48 78 98 68" fill="none" stroke="#fffbe6" stroke-width="9" stroke-linecap="round" opacity=".9"/>',
    # Schlitz mit Brief
    '<path d="M58 172H150V186H58Z" fill="#5b2208" %s/>' % F,
    '<g transform="rotate(-7 104 130)"><path d="M62 92H150V176H62Z" fill="url(#papier)" %s/><path d="M62 92L106 134L150 92" fill="#fff8e4" %s/><path d="M106 146q-12-15-18-4q-3 9 18 22q21-13 18-22q-6-11-18 4Z" fill="#ea5a35"/></g>' % (F, F),
    '<path d="M52 176H156V192H52Z" fill="url(#gelb)" %s/>' % F,
    '<circle cx="104" cy="226" r="15" fill="url(#knopf)" %s/><path d="M104 222v9" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % (F, K),
    # Fahne
    '<path d="M286 206V92" stroke="%s" stroke-width="18" stroke-linecap="round"/><path d="M286 206V92" stroke="#e8512f" stroke-width="8" stroke-linecap="round"/>' % K,
    '<path d="M286 66H344V108H286Z" fill="url(#rot)" %s/>' % F, glanz("M294 76H322", 5),
    '<circle cx="286" cy="206" r="12" fill="url(#metall)" %s/>' % F,
])

BILDER = {"moebel-fernseher": ((620, 684), FERNSEHER), "moebel-staffelei": ((446, 700), STAFFELEI),
          "moebel-kalender": ((326, 376), KALENDER), "moebel-briefkasten": ((360, 324), BRIEFKASTEN)}


def main(ziel):
    os.makedirs(ziel, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, ((w, h), inhalt) in BILDER.items():
            s = b.new_page(viewport={"width": w, "height": h})
            s.set_content('<style>body{margin:0}svg{display:block}</style><svg width="%d" height="%d" viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg">%s%s</svg>' % (w, h, w, h, DEFS, inhalt))
            pfad = os.path.join(ziel, name + ".png")
            s.screenshot(path=pfad, omit_background=True)
            Image.open(pfad).quantize(255, method=Image.Quantize.FASTOCTREE).save(pfad, optimize=True)      # 4- bis 7-mal kleiner
            s.close()
        b.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "web", "bilder", "start"))
