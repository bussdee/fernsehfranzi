"""„Franzi hüpft“: Teile (huepfen.txt), Boden-Kacheln und Hintergründe je Welt.

Ziel web/bilder/spiele/huepfen/: <teil>.png (80 × 80), gemalt/<welt>.png (Streifen mit 12 Kacheln je 80 × 80, Reihenfolge KACHELN),
gemalt/<welt>-himmel.jpg (1200 × 480), gemalt/<welt>-fern.png und -nah.png (durchsichtig, setzen sich seitlich nahtlos fort).
"""
import math
import os

from zeichner import KONTUR, Zeichner, dunkler, heller

KANTE = 80
KACHELN = ("gras", "erde", "block", "gras-links", "gras-rechts", "erde-links", "erde-rechts", "steg", "steg-links", "steg-rechts", "hang-hoch", "hang-runter")
# welt: (Erde, Decke, Art der Decke, Block, Art des Blocks, Holz des Stegs)
WELTEN = {
    "wiese": ("#a8703c", "#6fcf52", "gras", "#d99a55", "holz", "#d99a55"), "wald": ("#8a5a34", "#4faa48", "gras", "#b87c44", "holz", "#b87c44"),
    "blumen": ("#a8703c", "#86d85a", "blumen", "#f09ac8", "kissen", "#e8a06a"), "strand": ("#e8c078", "#fbe4a0", "sand", "#dca060", "holz", "#c98a4c"),
    "wolken": ("#f4ddf0", "#ffffff", "wolke", "#ffc4e2", "kissen", "#ffc4e2"), "zucker": ("#d8885c", "#ff9ccf", "guss", "#ffd36e", "bonbon", "#ff9ccf"),
    "nacht": ("#4a3c5a", "#3f8f6a", "gras", "#7a5a8a", "holz", "#7a5a8a"), "hoehle": ("#6e5c8c", "#a490cc", "stein", "#8a74b4", "kristall", "#8a74b4"),
    "vulkan": ("#5c3c40", "#8a4a40", "lava", "#a85040", "ziegel", "#8a5a4c"), "eis": ("#8cc8ec", "#ffffff", "schnee", "#b4e4fa", "eis", "#b4e4fa"),
    "burg": ("#8e8a94", "#7cc05c", "moos", "#b0aab4", "ziegel", "#a8845c"),
}


def _wellen(tiefe, n=4, y=0):
    """Unterkante der Decke: n Bögen, setzt sich nahtlos fort"""
    b = 200 / n
    return "".join("Q%.1f %.1f %.1f %.1f" % (200 - b * i - b / 2, y + tiefe * (1 if i % 2 else .62), 200 - b * (i + 1), y) for i in range(n))


def _erde(farbe, art):
    d, h = dunkler(farbe, .2), heller(farbe, .28)
    s = '<rect x="-2" y="-2" width="204" height="204" fill="%s"/>' % farbe
    if art in ("stein", "moos", "lava"):                      # Mauerwerk bzw. Felsplatten
        for x, y, b in ((4, 4, 92), (104, 4, 92), (-46, 104, 92), (54, 104, 92), (154, 104, 92)):
            s += '<rect x="%d" y="%d" width="%d" height="92" rx="14" fill="%s" opacity=".55"/><path d="M%d %dh%d" stroke="%s" stroke-width="7" stroke-linecap="round" opacity=".5"/>' % (x, y, b, d, x + 16, y + 14, b - 40, h)
        if art == "lava":
            s += '<path d="M100 0V100M50 100V200M150 100V200M0 100H200" stroke="#ff8a2e" stroke-width="7" opacity=".75"/>'
        return s
    if art in ("wolke",):
        for x, y, r in ((40, 60, 34), (130, 40, 26), (160, 130, 36), (70, 150, 28)):
            s += '<circle cx="%d" cy="%d" r="%d" fill="#ffffff" opacity=".6"/>' % (x, y, r)
        return s
    if art == "schnee":
        return s + '<path d="M20 60L70 20M34 90L110 20M120 180L180 120M100 120L130 92" stroke="#ffffff" stroke-width="12" stroke-linecap="round" opacity=".5"/>'
    for x, y, rx, ry in ((36, 44, 17, 12), (120, 30, 11, 8), (166, 84, 18, 13), (76, 104, 13, 9), (30, 150, 12, 9), (128, 152, 19, 13), (178, 178, 9, 7), (80, 180, 9, 6)):
        s += '<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="%s"/><ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="%s" opacity=".7"/>' % (x, y, rx, ry, d, x - 3, y - 3, rx * .6, ry * .5, h)
    if art == "guss":
        for x, y, f in ((60, 60, "#ffffff"), (150, 120, "#ffe27a"), (100, 170, "#8fe0ff"), (20, 100, "#8fe0ff")):
            s += '<rect x="%d" y="%d" width="26" height="10" rx="5" fill="%s" transform="rotate(35 %d %d)"/>' % (x, y, f, x, y)
    return s


def _decke(farbe, art):
    hoch = {"gras": 52, "blumen": 52, "sand": 40, "wolke": 66, "guss": 62, "stein": 34, "lava": 30, "schnee": 56, "moos": 40}[art]
    unten = "M-10 -10H210V%dH200%sH-10Z" % (hoch, _wellen(30, 4, hoch))
    s = '<path d="%s" transform="translate(0 9)" fill="#2a0c04" opacity=".22"/>' % unten
    s += '<path d="%s" fill="%s"/>' % (unten, farbe)
    s += '<path d="M0 %d%s" fill="none" stroke="%s" stroke-width="6" stroke-linejoin="round"/>' % (hoch, "".join("Q%.1f %.1f %.1f %.1f" % (50 * i + 25, hoch + 30 * (.62 if i % 2 else 1), 50 * i + 50, hoch) for i in range(4)), KONTUR)
    s += '<path d="M0 22H200" stroke="%s" stroke-width="13" opacity=".85"/><path d="M0 4H200" stroke="%s" stroke-width="9"/>' % (heller(farbe, .55), KONTUR)
    if art in ("gras", "blumen", "moos"):
        s += '<path d="M30 36v14M80 34v16M126 38v12M174 34v14" stroke="%s" stroke-width="7" stroke-linecap="round" opacity=".7"/>' % dunkler(farbe, .22)
    if art == "blumen":
        for x, y, f in ((52, 44, "#ff8fc0"), (152, 42, "#fff3dc")):
            s += "".join('<circle cx="%.1f" cy="%.1f" r="8" fill="%s"/>' % (x + 10 * math.cos(w), y + 10 * math.sin(w), f) for w in [i * 1.2566 for i in range(5)]) + '<circle cx="%d" cy="%d" r="6" fill="#ffc42e"/>' % (x, y)
    if art == "guss":
        for x, y, f in ((30, 44, "#ffffff"), (90, 38, "#ffe27a"), (150, 48, "#8fe0ff")):
            s += '<rect x="%d" y="%d" width="24" height="9" rx="4" fill="%s" transform="rotate(-25 %d %d)"/>' % (x, y, f, x, y)
    if art == "lava":
        s += '<path d="M0 24H200" stroke="#ffb03c" stroke-width="9"/>'
    return s


def _rand(inhalt, links, oben):
    """linke Kante mit Kontur, oben rund"""
    form = "M0 210V%sH210V210Z" % ("40Q0 0 40 0" if oben else "-10")
    linie = "M4 210V%s" % ("40Q4 4 40 4" if oben else "-10")
    nr = "r%d" % oben
    s = '<clipPath id="%s"><path d="%s"/></clipPath><g clip-path="url(#%s)">%s<path d="M14 210V44" stroke="#fffbe8" stroke-width="7" opacity=".35"/></g><path d="%s" fill="none" stroke="%s" stroke-width="9"/>' % (nr, form, nr, inhalt, linie, KONTUR)
    return s if links else '<g transform="translate(200 0) scale(-1 1)">%s</g>' % s


def _block(z, farbe, art):
    b = z.befehl
    if art == "holz":
        return (b("R %s 5 5 190 190 14" % farbe) + b("S %s 7 M8 68H192M8 132H192" % dunkler(farbe, .35)) +
                b("S %s/0.6 5 M36 34H96M120 100H168M34 164H82" % dunkler(farbe, .25)) + "".join(b("C #8a93a6 %d %d 6" % p) for p in ((24, 24), (176, 24), (24, 176), (176, 176))) + b("G M44 20H150"))
    if art == "kissen":
        return b("R %s 5 12 190 176 60" % farbe) + b("c %s/0.8 100 104 10" % dunkler(farbe, .3)) + b("S %s/0.6 6 M100 104L62 74M100 104L138 74M100 104L62 138M100 104L138 138" % dunkler(farbe, .2)) + b("G M36 58Q44 32 80 30")
    if art == "bonbon":
        return b("R %s 5 5 190 190 34" % farbe) + b("F #ffffff/0.65 M8 96L96 8H140L8 140ZM60 192L192 60V104L104 192Z") + b("G M26 60Q26 28 56 26")
    if art == "kristall":
        return b("R %s 5 5 190 190 16" % farbe) + b("P #7fe0ff M64 150L52 96L76 54L98 98L92 150Z") + b("P #d0a4ff M104 150L98 112L122 78L146 114L138 150Z") + b("G M22 48Q24 22 52 22")
    if art == "eis":
        return b("R %s 5 5 190 190 26" % farbe) + b("F #ffffff/0.6 M20 120L120 20H150L20 150Z") + b("F #ffffff/0.4 M20 176L176 20V38L38 176Z") + b("G M24 60Q24 26 58 24")
    d = dunkler(farbe, .35)
    return b("R %s 5 5 190 190 10" % farbe) + b("S %s 8 M8 68H192M8 132H192M100 8V68M56 68V132M146 68V132M100 132V192" % d) + b("G M20 24H80") + b("S #fffbe8/0.35 6 M112 24H180M68 84H130M20 148H86")


def _steg(z, farbe, ende):
    b = z.befehl
    s = b("s 100 84 110 10 .25") if False else ""
    links = {"": "-20", "links": "6", "rechts": "-20"}[ende]
    breite = {"": 240, "links": 220, "rechts": 214}[ende]
    s += b("R %s %s 5 %d 52 14" % (farbe, links, breite)) + b("S %s/0.7 6 M%s 40H%s" % (dunkler(farbe, .3), 30 if ende == "links" else 0, 170 if ende == "rechts" else 200))
    s += b("S %s 6 M100 8V54" % dunkler(farbe, .4)) + b("S #fffbe8/0.7 6 M%s 18H%s" % (28 if ende == "links" else 0, 172 if ende == "rechts" else 200))
    if ende:
        s += b("C #8a93a6 %d 31 7" % (30 if ende == "links" else 170))
    return s


def _hang(erde, farbe, art):
    s = ('<clipPath id="hg"><path d="M0 200L200 0V210H0Z"/></clipPath><g clip-path="url(#hg)">%s'
         '<path d="M-20 220L220 -20" stroke="#2a0c04" stroke-width="116" opacity=".22"/><path d="M-20 220L220 -20" stroke="%s" stroke-width="98"/>'
         '<path d="M-20 254L220 14" stroke="%s" stroke-width="6" transform="translate(17 18)"/>'
         '<path d="M-20 220L220 -20" stroke="%s" stroke-width="38" opacity=".85"/><path d="M-20 220L220 -20" stroke="%s" stroke-width="17"/></g>') % (erde, farbe, KONTUR, heller(farbe, .55), KONTUR)
    return s


def kacheln(motive, welt):
    erde, decke, dart, block, bart, steg = WELTEN[welt]
    z = Zeichner(motive)
    e, d = _erde(erde, dart), _decke(decke, dart)
    h = _hang(e, decke, dart)
    teile = {"gras": e + d, "erde": e, "block": _block(z, block, bart), "gras-links": _rand(e + d, True, True), "gras-rechts": _rand(e + d, False, True),
             "erde-links": _rand(e, True, False), "erde-rechts": _rand(e, False, False), "steg": _steg(z, steg, ""), "steg-links": _steg(z, steg, "links"),
             "steg-rechts": _steg(z, steg, "rechts"), "hang-hoch": h, "hang-runter": '<g transform="translate(200 0) scale(-1 1)">%s</g>' % h}
    return [(n, z.svg(teile[n], KANTE), KANTE, KANTE) for n in KACHELN]


def huegel(farbe, hoehe, amp, wellen, phase=0.0, spitz=False):
    """Hügelkette über 1200 Breite, links und rechts gleich hoch (nahtlos)"""
    def y(x):
        w = 2 * math.pi * x / 1200
        s = math.sin(w * wellen + phase) * .7 + math.sin(w * (wellen * 2 + 1) + phase * 2) * .3
        return hoehe - amp * (abs(s) * 1.6 - .5 if spitz else s)
    pfad = "M0 480V%.0f" % y(0) + "".join("L%d %.1f" % (x, y(x)) for x in range(0, 1201, 12)) + "V480Z"
    f, _, a = farbe.partition("/")
    linie = "M" + "L".join("%d %.1f" % (x, y(x) + 7) for x in range(0, 1201, 12))
    return y, '<path d="%s" fill="%s" opacity="%s"/><path d="%s" fill="none" stroke="%s" stroke-width="7" opacity=".5"/>' % (pfad, f, a or 1, linie, heller(f, .5))


# welt: (Himmel oben, unten, feste Dinge im Himmel, fern [Farbe, Höhe, Schwung, Wellen, Motive], nah [ebenso], Dunst-Farbe)
HINTEN = {
    "wiese": ("#62bff8", "#e8f8ff", "w #fff4c0/0.8 1010 90 120 100;U sonne-schlicht 1010 92 130;U wolke 170 90 170;U wolke 520 60 120;U wolke 780 130 140", ("#a8dc88", 330, 38, 2, "baum 90;baum 70;baum 84"), ("#7ccc62", 392, 26, 3, "baum 130;busch 70;baum 120;busch 66;baum 140"), "#c8ecff"),
    "wald": ("#7cc4e8", "#e4f6e8", "U wolke 240 80 150;U wolke 700 60 120;U wolke 1040 110 140", ("#8cc49a", 300, 34, 2, "tannenbaum 120;tannenbaum 90;tannenbaum 130;tannenbaum 100;tannenbaum 116;tannenbaum 94;tannenbaum 126"), ("#5aa464", 388, 24, 3, "tannenbaum 180;pilz 54;tannenbaum 200;busch 70;tannenbaum 170;tannenbaum 190"), "#c4e8e4"),
    "blumen": ("#7ad0f8", "#fff4d8", "w #fff4c0/0.8 220 90 120 100;U sonne-schlicht 220 92 130;U wolke 560 80 150;U wolke 960 110 170", ("#c4e890", 326, 34, 2, "sonnenblume 70;baum 80;sonnenblume 76;sonnenblume 64"), ("#98d86a", 392, 24, 3, "tulpe 90;gaensebluemchen 60;sonnenblume 130;bluete 64;tulpe 96;gaensebluemchen 66;sonnenblume 120"), "#e4f4e0"),
    "strand": ("#58c0f8", "#fff4d4", "w #fff4c0/0.9 900 100 130 110;U sonne-schlicht 900 100 130;U wolke 240 80 160;U wolke 600 120 110;F #3fb4dc M0 300H1200V480H0Z;F #a8ecf8 M0 298H1200V306H0Z;F #ffffff/0.35 M80 336H200V341H80ZM420 356H560V361H420ZM760 330H880V335H760ZM980 366H1100V371H980Z;U segelboot 420 272 90", ("#e8d090", 366, 24, 2, "palme 120;strand 76;palme 104"), ("#f4dc9c", 410, 18, 3, "palme 200;muschel 44;palme 180;krabbe 56"), "#c8ecf8"),
    "wolken": ("#ffb4dc", "#fff4fa", "U regenbogen 600 230 460;U funkeln 200 110 70;U funkeln 1000 90 60", ("#ffffff/0.85", 344, 30, 4, "wolke 150;wolke 180;wolke 140"), ("#ffe8f4", 408, 26, 5, "wolke 200;burg 170;wolke 180"), "#ffe4f2"),
    "zucker": ("#ffb8e0", "#fff6e4", "U wolke 220 90 170;U wolke 660 70 130;U wolke 1010 110 170;N #ffffff 60 4 0 0 1200 300 4", ("#f8b0d8", 330, 36, 2, "lolli 110;muffin 90;lolli 96;torte 100"), ("#f090c4", 396, 26, 3, "lolli 170;bonbon 70;muffin 110;lolli 150;donut 80"), "#ffe4f0"),
    "nacht": ("#0c1040", "#4a4a94", "N #ffffff 150 3 0 0 1200 330 2;N #ffe9a8 20 5 0 0 1200 280 3.4;w #ffe9a8/0.35 950 100 130 110;U mond 950 100 120", ("#2c3a70", 320, 36, 2, "tannenbaum 110;tannenbaum 90;tannenbaum 120;tannenbaum 100;tannenbaum 112"), ("#24505a", 392, 24, 3, "tannenbaum 180;pilz 60;tannenbaum 190;eule 70;tannenbaum 170"), "#2a3070"),
    "hoehle": ("#2a1f4c", "#5c4a8c", "w #8a70d0/0.5 600 260 420 170;F #221840 M0 0H1200V60Q1130 40 1100 130L1070 50Q980 30 940 90L910 170L880 70Q760 30 690 60L660 120L630 50Q520 30 450 70L410 190L370 70Q280 30 220 80L190 140L160 60Q80 30 0 60Z", ("#4a3c78", 340, 40, 3, "stein 70;stein 90;stein 60"), ("#5e4e94", 402, 28, 3, "!P #7fe0ff M-22 0L-30 -60L-6 -104L18 -62L12 0Z;!P #d0a4ff M-14 0L-24 -50L0 -90L24 -48L16 0Z;pilz 60;!P #ff9cd0 M-16 0L-24 -44L2 -84L22 -40L14 0Z"), "#4c3e7c"),
    "vulkan": ("#3a0f1c", "#d85a30", "w #ffb03c/0.7 640 250 300 150;P #6a3438 M330 480L560 150H720L950 480Z;P #ff7a2e M560 150H720L700 210L676 180L650 270L620 190L600 240L584 180Z;c #7a4a50 600 110 44;c #6a3c44 660 84 56;c #7a4a50 730 60 48;c #6a3c44 800 40 60;U funkeln 640 110 60", ("#6e3438", 360, 40, 3, "stein 90;stein 70;feuer 60", True), ("#54282e", 410, 26, 4, "stein 100;feuer 80;stein 80;feuer 70"), "#a8483a"),
    "eis": ("#84c4f4", "#f4fbff", "U wolke 260 80 150;U wolke 880 100 170;P #b4d4ee M-40 480L160 190L330 420L520 150L760 440L960 200L1240 480Z;F #ffffff M160 190L206 250L176 244L150 268L118 250ZM520 150L584 226L548 216L516 246L480 214ZM960 200L1010 260L978 254L950 276L914 256Z;N #ffffff 80 3 0 0 1200 440 4", ("#d8eafa", 350, 30, 2, "tannenbaum 100;tannenbaum 80;tannenbaum 110"), ("#f4faff", 404, 22, 3, "tannenbaum 170;schneemann 120;tannenbaum 150;tannenbaum 180"), "#dceefa"),
    "burg": ("#f8b070", "#fff0d4", "w #fff4c0/0.8 900 150 150 120;U wolke 200 90 160;U wolke 560 60 120;U wolke 1030 110 150", ("#c8a8b8", 326, 32, 2, "burg 220;baum 80;burg 170"), ("#8cb06a", 398, 22, 3, "baum 120;fahne-rot 90;busch 66;baum 130;fahne-rot 84"), "#f8dcc0"),
}


def hintergruende(motive, welt):
    oben, unten, fest, fern, nah, dunst = HINTEN[welt]
    z = Zeichner(motive)
    aus = [(welt + "-himmel", z.svg(z.befehl("V %s %s 0 480" % (oben, unten)) + "".join(z.befehl(x) for x in fest.split(";")), 1200, 480, "0 0 1200 480"), 1200, 480, None)]
    for name, (farbe, hoehe, amp, wellen, dinge, *spitz), nebel in ((welt + "-fern", fern, .5), (welt + "-nah", nah, .26)):
        z = Zeichner({**motive, **TEILE})
        y, s = huegel(farbe, hoehe, amp, wellen, .6 if name.endswith("nah") else 2.0, bool(spitz))
        liste = dinge.split(";")
        for i, ding in enumerate(liste):
            x = 1200 * (i + .5) / len(liste) + (37 * i % 50 - 25)
            if ding[0] == "!":
                s += '<g transform="translate(%.0f %.0f)">%s</g>' % (x, y(x) + 8, z.befehl(ding[1:]))
                continue
            motiv, gr = ding.split()
            gr = float(gr)
            unterkante = {"wolke": .3, "burg": .44, "funkeln": .5}.get(motiv, .46)
            s = z.befehl("U %s %.0f %.0f %.0f" % (motiv, x, y(x) - gr * unterkante + (10 if motiv != "wolke" else 6), gr)) + s if motiv == "burg" else s + z.befehl("U %s %.0f %.0f %.0f" % (motiv, x, y(x) - gr * unterkante + 6, gr))
        aus.append((name, z.svg(s, 1200, 480, "0 0 1200 480"), 1200, 480, (dunst, nebel)))
    return aus


TEILE = {}


def bauen(seite, motive, ziel, rastern):
    from PIL import Image
    hier = os.path.dirname(os.path.abspath(__file__))
    TEILE.update({n: ("", b) for n, b in szenen_teile(os.path.join(hier, "huepfen.txt")).items() if n not in motive})
    gemalt = os.path.join(ziel, "gemalt")
    os.makedirs(gemalt, exist_ok=True)
    klein = lambda b, f=160: b.quantize(f, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)   # noqa: E731
    summe = 0

    def schreibe(bild, pfad, **k):
        nonlocal summe
        bild.save(pfad, optimize=True, **k)
        summe += os.path.getsize(pfad)

    auftraege = []
    for n, befehle in szenen_teile(os.path.join(hier, "huepfen.txt")).items():
        z = Zeichner(motive)
        auftraege.append((n, z.svg("".join(z.befehl(b) for b in befehle), KANTE), KANTE, KANTE))
    for n, bild in rastern(seite, auftraege).items():
        schreibe(klein(bild), os.path.join(ziel, n + ".png"))
    for welt in WELTEN:
        teile = rastern(seite, kacheln(motive, welt))
        blatt = Image.new("RGBA", (KANTE * len(KACHELN), KANTE))
        for i, n in enumerate(KACHELN):
            blatt.paste(teile[n], (i * KANTE, 0))
            if welt == "wiese" and not n.startswith("erde-"):
                schreibe(klein(teile[n]), os.path.join(ziel, n + ".png"))   # Vorlage der Eltern-Seite
        schreibe(klein(blatt, 220), os.path.join(gemalt, welt + ".png"))
        lagen = hintergruende(motive, welt)
        for (name, _, _, _, nebel), bild in zip(lagen, rastern(seite, [x[:4] for x in lagen]).values()):
            if nebel is None:
                schreibe(bild.convert("RGB"), os.path.join(gemalt, name + ".jpg"), quality=82)
                continue
            f = tuple(int(nebel[0][i:i + 2], 16) for i in (1, 3, 5))
            bunt = Image.blend(bild.convert("RGB"), Image.new("RGB", bild.size, f), nebel[1])
            bunt.putalpha(bild.getchannel("A"))
            schreibe(klein(bunt, 128), os.path.join(gemalt, name + ".png"))
    grund = Image.open(os.path.join(gemalt, "wiese-himmel.jpg")).convert("RGBA").crop((0, 0, 853, 480))
    for n in ("fern", "nah"):
        grund.alpha_composite(Image.open(os.path.join(gemalt, "wiese-%s.png" % n)).convert("RGBA").crop((0, 0, 853, 480)))
    schreibe(klein(grund.resize((960, 540), Image.LANCZOS), 200), os.path.join(ziel, "hintergrund.png"))
    for n in ("huegel", "huegel2"):                          # nur noch Vorlage: gezeichnete Hügel
        f = "#a8d4ec" if n == "huegel" else "#8cc4e4"
        z = Zeichner(motive)
        b = rastern(seite, [(n, z.svg(z.befehl("K %s M0 200C20 120 60 70 100 70S180 120 200 200Z" % f) + z.befehl("S %s 6 M30 140C44 106 68 86 96 82" % heller(f, .6)), 128), 128, 128)])[n]
        schreibe(klein(b), os.path.join(ziel, n + ".png"))
    print("Franzi hüpft: %d Teile, %d Welten  %d KB" % (len(auftraege), len(WELTEN), summe // 1024))


def szenen_teile(pfad):
    aus, jetzt = {}, None
    with open(pfad, encoding="utf-8") as f:
        for zeile in f:
            zeile = zeile.strip()
            if zeile.startswith("= "):
                jetzt = aus.setdefault(zeile[2:], [])
            elif zeile and not zeile.startswith("//"):
                jetzt.append(zeile)
    return aus
