"""Farbschrift aus PNG-Bildern bauen (CBDT/CBLC, wie Farb-Emojis) - ohne fremde Schrift als Grundlage.

Maße wie übliche Emoji-Schriften (Vorschub 1,245 em), damit Zeilen und Knöpfe der Spiele gleich groß bleiben.
"""
import struct

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import newTable
from fontTools.ttLib.tables._g_l_y_f import Glyph

EM, VORSCHUB, OBEN, UNTEN = 2048, 2550, 1900, -500
BILD, PPEM = 160, 136                        # Kantenlänge der Bilder; Schriftgrad, zu dem sie gehören


def bauen(bilder, ziel, name):
    """bilder: {codepunkt: PNG-Bytes (BILD × BILD)} -> TrueType-Datei."""
    codes = sorted(bilder)
    namen = [".notdef", "leer"] + ["u%04X" % c for c in codes]
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(namen)
    fb.setupCharacterMap({0xFE0F: "leer", 0x200D: "leer", **{c: "u%04X" % c for c in codes}})
    fb.setupGlyf({n: Glyph() for n in namen})
    fb.setupHorizontalMetrics({n: (0 if n == "leer" else VORSCHUB, 0) for n in namen})
    fb.setupHorizontalHeader(ascent=OBEN, descent=UNTEN)
    fb.setupNameTable({"familyName": name, "styleName": "Regular", "copyright": "FernsehFranzi, selbst gezeichnet (werkzeuge/spielgrafik)"})
    fb.setupOS2(sTypoAscender=OBEN, sTypoDescender=UNTEN, sTypoLineGap=0, usWinAscent=OBEN, usWinDescent=-UNTEN)
    fb.setupPost()
    fb.font["head"].created = fb.font["head"].modified = 3800000000   # fester Stempel: gleiche Bilder, gleiche Datei
    fb.font.recalcTimestamp = False
    vor = round(VORSCHUB / EM * PPEM)
    links, hoch = (vor - BILD) // 2, 126
    cbdt, orte = struct.pack(">HH", 3, 0), []
    for c in codes:                          # Format 17: kleine Maße + PNG
        orte.append(len(cbdt))
        cbdt += struct.pack(">BBbbBI", BILD, BILD, links, hoch, vor, len(bilder[c])) + bilder[c]
    orte.append(len(cbdt))
    erstes, letztes = 2, 1 + len(codes)
    unter = struct.pack(">HHI", 1, 17, 4) + b"".join(struct.pack(">I", o - 4) for o in orte)
    feld = struct.pack(">HHI", erstes, letztes, 8)
    linie = struct.pack(">bbBbbbbbbbbb", hoch, hoch - BILD, vor, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    groesse = struct.pack(">IIII", 56, len(feld) + len(unter), 1, 0) + linie + linie + struct.pack(">HHBBBb", erstes, letztes, PPEM, PPEM, 32, 1)
    for tag, d in (("CBDT", cbdt), ("CBLC", struct.pack(">HHI", 3, 0, 1) + groesse + feld + unter)):
        t = newTable(tag)
        t.__class__ = type("Roh", (), {"dependencies": [], "compile": lambda s, f: s.data, "decompile": lambda s, x, f: None})
        t.tableTag, t.data = tag, d
        fb.font[tag] = t
    fb.save(ziel)
