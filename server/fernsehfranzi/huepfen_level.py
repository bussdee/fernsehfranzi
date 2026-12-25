"""FernsehFranzi 8.0.104 - eigene Level für „Franzi hüpft“ als Farbkarte (PNG).

1 Pixel = 1 Kachel (8.0.106: 21 Farben), Höhe 12 Pixel, Länge frei (20 bis 1000). Jede Farbe ist eine Kachelart; das Spiel zeichnet sie mit
seinen Texturen (Bild-Plätze → Franzi hüpft). Kleine Abweichungen der Farbe (z. B. durch Kantenglättung) werden der
nächsten Farbe zugeordnet; ganz andere Farben meldet die Prüfung mit Stelle.

Das Prüfwerkzeug (pruefe) meldet Fehler (kein oder mehrere Starts, kein Ziel, falsche Größe, unbekannte Farben) und
Hinweise (keine Sterne, kein Boden unter dem Start, Ziel schwebt). Gelesen wird PNG ohne fremde Bibliotheken (zlib).
"""
import json
import os
import re
import struct
import zlib

HOEHE = 12
LAENGE = (20, 1000)
MAX_BYTES = 512 * 1024
ANZAHL_MAX = 30
NAME = re.compile(r"\A\d{2}-[a-z0-9-]{1,40}\.(png|json)\Z")       # 8.0.126: .json aus dem Level-Editor

# Farbe → (Zeichen in der Spielkarte, Name für die Anleitung)
FARBEN = [
    ((0, 0, 0), "#", "Schwarz", "Boden"),
    ((139, 69, 19), "=", "Braun", "Plattform"),
    ((128, 128, 128), "=", "Grau", "Stein / Block"),
    ((255, 0, 0), "^", "Rot", "Stacheln"),
    ((0, 0, 255), "~", "Blau", "Wasser"),
    ((255, 255, 0), "*", "Gelb", "Stern"),
    ((0, 255, 0), "S", "Grün", "Start (genau einer)"),
    ((255, 0, 255), "Z", "Magenta", "Ziel"),
    ((255, 128, 0), "s", "Orange", "Gegner (Schnecke)"),
    ((0, 255, 255), "f", "Türkis", "Fähnchen (Zwischenstand)"),
    # 8.0.106: mehr Elemente (Farben weit auseinander, damit nichts verwechselt wird)
    ((128, 200, 255), "I", "Hellblau", "Eis (rutschig)"),
    ((200, 200, 200), "-", "Hellgrau", "Steg (von unten durchspringbar)"),
    ((0, 128, 0), "J", "Dunkelgrün", "Sprungfeder"),
    ((64, 64, 64), "x", "Dunkelgrau", "Bröckelblock (fällt kurz nach dem Betreten)"),
    ((0, 0, 128), "m", "Dunkelblau", "Fahrende Plattform"),
    ((255, 105, 180), "h", "Pink", "Herz (schützt einmal)"),
    ((0, 128, 128), "k", "Petrol", "Schlüssel"),
    ((128, 0, 128), "D", "Weinrot", "Tür (geht mit Schlüssel auf)"),
    ((255, 255, 128), "M", "Hellgelb", "Münze (5 Sterne)"),
    ((128, 0, 255), "B", "Lila", "Biene (fliegt auf und ab)"),
    ((128, 255, 0), "g", "Hellgrün", "Frosch (hüpft)"),
    ((64, 128, 255), "W", "Himmelblau", "Flügel – danach kann Franzi doppelt springen"),   # 8.0.114
    ((255, 255, 255), " ", "Weiß oder durchsichtig", "Luft"),
]
FEST = "#=IJxDE-/\\K?!%u"                                 # 8.0.155: Kiste, Wunderblöcke, leerer Block                                        # darauf kann man stehen (8.0.118: Schrägen / und \\)

# 8.0.118: Kachel-Baukasten - eigene Kacheln (Bild + Farbe + Art). Jede Art verhält sich wie eine eingebaute Kachel;
# neu sind Hintergrund (nur Bild, keine Wirkung) und Schrägen. In der Karte stehen eigene Kacheln als Zeichen ab U+E000.
ARTEN = {
    "hintergrund": (" ", "Hintergrund (nur Bild, Franzi läuft davor)"),
    "boden": ("#", "Boden / Wand (fest)"), "block": ("=", "Block (fest)"),
    "steg": ("-", "Weg / Steg (nur von oben begehbar)"), "eis": ("I", "Eis (fest, rutschig)"),
    "hang-hoch": ("/", "Schräge nach rechts oben"), "hang-runter": ("\\", "Schräge nach rechts unten"),
    "feder": ("J", "Sprungfeder"), "broeckel": ("x", "Bröckelblock"), "tuer": ("D", "Tür (Schlüssel öffnet)"),
    "stacheln": ("^", "Gefahr (zurück zum Fähnchen)"), "wasser": ("~", "Wasser (zurück zum Fähnchen)"),
    "stern": ("*", "Stern (1 Punkt)"), "muenze": ("M", "Münze (5 Punkte)"), "herz": ("h", "Herz (schützt einmal)"),
    "schluessel": ("k", "Schlüssel"), "fluegel": ("W", "Flügel (Doppelsprung)"), "faehnchen": ("f", "Fähnchen (Zwischenstand)"),
    "ziel": ("Z", "Ziel"),
    "gegner-laufen": ("s", "Gegner läuft hin und her"), "gegner-fliegen": ("B", "Gegner fliegt auf und ab"),
    "gegner-huepfen": ("g", "Gegner hüpft"),
    "gegner-stacheln": ("i", "Gegner mit Stacheln (nicht draufspringen)"), "gegner-schiessen": ("Y", "Gegner schießt"),   # 8.0.152
    # 8.0.158: alle Gegenstände und Wege, die nur an ihrem Platz stehen (Schalter, Tor, Portale, Ausgang und fahrende Plattform
    # wechseln ihr Aussehen oder bewegen sich - die bekommen ihr Bild über die Texturen bzw. ein Kachel-Set)
    "kiste": ("K", "Kiste (von unten zerschlagen)"), "wunderblock-muenze": ("?", "Wunderblock: Münze"),
    "wunderblock-pilz": ("!", "Wunderblock: Riesenpilz"), "wunderblock-batterie": ("%", "Wunderblock: Batterie"),
    "block-leer": ("u", "Leerer Block (fest)"), "leiter": ("H", "Leiter / Ranke (klettern)"), "schwimmwasser": ("A", "Wasser zum Schwimmen"),
    "wind": ("V", "Wind nach oben"), "erdloch": ("d", "Erdloch (in die Erde-Ebene)"), "skateboard": ("R", "Skateboard"),
    "batterie": ("C", "Batterie (Blitze)"), "magnet": ("U", "Magnet"), "pilz": ("P", "Riesenpilz"), "seifenblase": ("Q", "Seifenblase"),
    "portalkanone": ("G", "Portalkanone"),
}
EIGEN_MAX = 40
FREI_ABSTAND = 30 * 30 * 3                                  # ≈ 52: so viel Abstand braucht eine eigene Farbe
EIGEN_START = 0xE000
EIGEN_ID = re.compile(r"\Ak[0-9]{1,3}\Z")


def hex_farbe(farbe):
    """„#a1b2c3“ → (161, 178, 195)."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(farbe or "").strip())
    if not m:
        raise ValueError("Die Farbe muss wie #12ab34 aussehen.")
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))


def farbe_frei(rgb, eigene, ausser=None):
    """Fehlertext, wenn die Farbe zu nah an einer eingebauten oder anderen eigenen Kachel liegt - sonst None."""
    def nah(a, b):                                          # die nächste Farbe gewinnt - eigene brauchen nur klaren Abstand
        return sum((x - y) ** 2 for x, y in zip(a, b)) <= FREI_ABSTAND
    for f, _, name, wofuer in FARBEN:
        if nah(rgb, f):
            return "Die Farbe ist zu nah an %s (%s) – bitte eine deutlich andere wählen." % (name, wofuer)
    for k in eigene:
        if k["id"] != ausser and nah(rgb, hex_farbe(k["farbe"])):
            return "Die Farbe ist zu nah an deiner Kachel „%s“." % k["name"]
    return None


def zeichen_eigen(nr):
    return chr(EIGEN_START + nr)
TOLERANZ = 40 * 40 * 3                                      # 8.0.106: ≈ 69 (vorher 104) - bei 21 Farben sonst kaum noch „unbekannt“


def _farbe_zu_zeichen(r, g, b, a, eigene=()):
    if a < 128:
        return " "
    bester, abstand = None, None
    for (fr, fg, fb), zeichen, *_ in list(FARBEN) + [(hex_farbe(k["farbe"]), zeichen_eigen(i)) for i, k in enumerate(eigene)]:
        d = (r - fr) ** 2 + (g - fg) ** 2 + (b - fb) ** 2
        if abstand is None or d < abstand:
            bester, abstand = zeichen, d
    return bester if abstand <= TOLERANZ else None


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def png_pixel(daten):
    """PNG → (breite, hoehe, [[(r, g, b, a), …], …]). Unterstützt 8 Bit RGB, RGBA, Graustufen(+Alpha) und Palette, ohne Interlace."""
    if daten[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Das ist keine PNG-Datei.")
    pos, idat, palette, trns = 8, b"", None, None
    breite = hoehe = tiefe = art = interlace = None
    while pos + 8 <= len(daten):
        laenge, typ = struct.unpack(">I4s", daten[pos:pos + 8])
        inhalt = daten[pos + 8:pos + 8 + laenge]
        pos += 12 + laenge
        if typ == b"IHDR":
            breite, hoehe, tiefe, art, _, _, interlace = struct.unpack(">IIBBBBB", inhalt)
        elif typ == b"PLTE":
            palette = [tuple(inhalt[i:i + 3]) for i in range(0, len(inhalt), 3)]
        elif typ == b"tRNS":
            trns = inhalt
        elif typ == b"IDAT":
            idat += inhalt
        elif typ == b"IEND":
            break
    if breite is None:
        raise ValueError("Die PNG-Datei ist unvollständig.")
    kanaele = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(art)
    if kanaele is None or (art == 3 and not palette):
        raise ValueError("Diese PNG-Farbart wird nicht unterstützt.")
    # 8 Bit für alle Farbarten; Palette und Graustufen auch mit 1, 2 oder 4 Bit (kleine Malprogramme speichern so)
    if interlace or not (tiefe == 8 or (art in (0, 3) and tiefe in (1, 2, 4))):
        raise ValueError("Bitte als normale PNG mit 8 Bit je Farbe speichern (ohne Interlace).")
    if breite * hoehe > 20000:
        raise ValueError("Die Farbkarte ist zu groß.")
    try:
        roh = zlib.decompress(idat)
    except zlib.error:
        raise ValueError("Die PNG-Datei ist beschädigt.") from None
    zeile_bytes = (breite * kanaele * tiefe + 7) // 8
    schritt = max(1, kanaele * tiefe // 8)                     # Bytes je Pixel für die Filter (mindestens 1)
    if len(roh) < (zeile_bytes + 1) * hoehe:
        raise ValueError("Die PNG-Datei ist unvollständig.")
    zeilen, vorher = [], bytearray(zeile_bytes)
    for y in range(hoehe):
        start = y * (zeile_bytes + 1)
        filt, z = roh[start], bytearray(roh[start + 1:start + 1 + zeile_bytes])
        for i in range(zeile_bytes):
            a = z[i - schritt] if i >= schritt else 0
            b = vorher[i]
            c = vorher[i - schritt] if i >= schritt else 0
            if filt == 1:
                z[i] = (z[i] + a) & 255
            elif filt == 2:
                z[i] = (z[i] + b) & 255
            elif filt == 3:
                z[i] = (z[i] + ((a + b) >> 1)) & 255
            elif filt == 4:
                z[i] = (z[i] + _paeth(a, b, c)) & 255
        vorher = z
        punkte = []
        if tiefe < 8:                                           # gepackte Werte auspacken (höchste Bits zuerst)
            maske, je_byte = (1 << tiefe) - 1, 8 // tiefe
            werte = [(z[x // je_byte] >> (8 - tiefe * (x % je_byte + 1))) & maske for x in range(breite)]
            if art == 0:
                werte = [v * 255 // maske for v in werte]
            z = bytearray(werte)
        for x in range(breite):
            p = z[x * kanaele:(x + 1) * kanaele]
            if art == 0:
                punkte.append((p[0], p[0], p[0], 255))
            elif art == 4:
                punkte.append((p[0], p[0], p[0], p[1]))
            elif art == 2:
                punkte.append((p[0], p[1], p[2], 255))
            elif art == 6:
                punkte.append(tuple(p))
            else:
                r, g, b_ = palette[p[0]] if p[0] < len(palette) else (255, 255, 255)
                punkte.append((r, g, b_, trns[p[0]] if trns and p[0] < len(trns) else 255))
        zeilen.append(punkte)
    return breite, hoehe, zeilen


def pruefe(daten, eigene=()):
    """Farbkarte prüfen. Rückgabe {karte: [12 Zeilen] oder None, fehler: [...], hinweise: [...], breite, hoehe, eigen}.
    8.0.118: eigene Kacheln ({id, name, farbe, art}) zählen mit; ``eigen`` = {Zeichen: {id, art, wie}} der benutzten."""
    fehler, hinweise = [], []
    try:
        breite, hoehe, pixel = png_pixel(daten)
    except ValueError as f:
        return {"karte": None, "fehler": [str(f)], "hinweise": [], "breite": 0, "hoehe": 0}
    if hoehe != HOEHE:
        fehler.append("Die Farbkarte muss genau %d Pixel hoch sein (ist %d)." % (HOEHE, hoehe))
    if not LAENGE[0] <= breite <= LAENGE[1]:
        fehler.append("Die Farbkarte muss %d bis %d Pixel lang sein (ist %d)." % (LAENGE[0], LAENGE[1], breite))
    if fehler:
        return {"karte": None, "fehler": fehler, "hinweise": [], "breite": breite, "hoehe": hoehe}
    karte_echt, falsch = [], []
    for y, zeile in enumerate(pixel):
        text = ""
        for x, (r, g, b, a) in enumerate(zeile):
            c = _farbe_zu_zeichen(r, g, b, a, eigene)
            if c is None:
                falsch.append("x %d, y %d (#%02x%02x%02x)" % (x + 1, y + 1, r, g, b))
                c = " "
            text += c
        karte_echt.append(text)
    if falsch:
        fehler.append("Unbekannte Farbe an %d Stelle(n), z. B. %s." % (len(falsch), ", ".join(falsch[:4])))
    erg = pruefe_karte(karte_echt, eigene, fehler)
    erg.update(breite=breite, hoehe=hoehe)
    return erg


def pruefe_karte(karte_echt, eigene=(), fehler=None, ebenen=None):
    """8.0.126: die Spiel-Prüfungen auf einer fertigen Karte (12 Zeilen aus Zeichen) - für Farbkarten und Editor-Level.
    Rückgabe wie pruefe; ``roh`` ist immer die Karte (auch mit Fehlern, für den Editor)."""
    fehler, hinweise = list(fehler or []), []
    # Prüfungen laufen mit dem Verhalten (eigene Kachel → Zeichen ihrer Art)
    eigen = {zeichen_eigen(i): {"id": k["id"], "art": k["art"], "wie": ARTEN[k["art"]][0], "bilder": k.get("bilder")} for i, k in enumerate(eigene)}
    eigen = {c: v for c, v in eigen.items() if any(c in z for z in karte_echt)}
    karte = ["".join(eigen[c]["wie"] if c in eigen else c for c in z) for z in karte_echt]
    starts = [(x, y) for y, z in enumerate(karte) for x, c in enumerate(z) if c == "S"]
    ziele = [(x, y) for y, z in enumerate(karte) for x, c in enumerate(z) if c == "Z"]
    if len(starts) != 1:
        fehler.append("Es braucht genau einen grünen Start-Pixel (gefunden: %d)." % len(starts))
    ausgaenge = [(x, y) for y, z in enumerate(karte) for x, c in enumerate(z) if c == "X"]      # 8.0.128: Ausgang zählt als Ziel
    if not ziele and not ausgaenge:
        fehler.append("Es fehlt das Ziel (ein magentafarbener Pixel oder ein Ausgang).")
    if len(starts) == 1:
        x, y = starts[0]
        if not any(karte[yy][x] in FEST for yy in range(y + 1, HOEHE)):
            hinweise.append("Unter dem Start ist kein Boden – Franzi fällt gleich hinunter.")
        if ziele and all(zx < x for zx, _ in ziele):
            hinweise.append("Das Ziel liegt links vom Start.")
    for zx, zy in ziele[:1]:
        if not any(karte[yy][zx] in FEST for yy in range(zy + 1, HOEHE)):
            hinweise.append("Unter dem Ziel ist kein Boden – kommt man dort hin?")
    if not any(c in z for z in karte for c in "*M"):
        hinweise.append("Es gibt keine Sterne (gelbe Pixel) zum Sammeln.")
    if not any(c in FEST for c in karte[-1]):
        hinweise.append("Die unterste Zeile hat keinen Boden.")
    # eine Tür = übereinanderliegende Weinrot-Felder (ein Schlüssel öffnet sie ganz).
    # 8.0.161: Schlüssel, Türen, Schalter und Tore zählen über alle Ebenen (Schalter im Himmel, Tor unten geht).
    wie = {zeichen_eigen(i): ARTEN[k["art"]][0] for i, k in enumerate(eigene)}
    alle = [karte] + [["".join(wie.get(c, c) for c in str(z)) for z in e] for e in (ebenen or {}).values() if isinstance(e, list)]
    tueren = sum(1 for k in alle for y, z in enumerate(k) for x, c in enumerate(z)
                 if c == "D" and (y == 0 or len(k[y - 1]) <= x or k[y - 1][x] != "D"))
    schluessel = sum(z.count("k") for k in alle for z in k)
    schalter = sum(z.count("L") for k in alle for z in k)
    tore = sum(z.count("E") for k in alle for z in k)
    if tueren > schluessel:
        if schalter and not tore:
            hinweise.append("Eine Tür öffnet nur ein Schlüssel. Der Schalter öffnet die Tore – nimm statt der Tür ein Tor.")
        else:
            hinweise.append("Es gibt %d Tür(en), aber nur %d Schlüssel – manche Tür bleibt zu." % (tueren, schluessel))
    if tore and not schalter:
        hinweise.append("Es gibt Tore, aber keinen Schalter – die Tore bleiben zu.")
    return {"karte": None if fehler else karte_echt, "roh": karte_echt, "fehler": fehler, "hinweise": hinweise,
            "breite": len(karte_echt[0]) if karte_echt else 0, "hoehe": len(karte_echt), "eigen": eigen}


def dateiname(nr, name, endung="png"):
    stamm = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-")
    return "%02d-%s.%s" % (nr, (stamm or "level")[:40], endung)


def liste(ordner):
    try:
        return sorted(n for n in os.listdir(ordner) if NAME.match(n))
    except FileNotFoundError:
        return []


def anzeigename(datei):
    return datei[3:].rsplit(".", 1)[0].replace("-", " ").strip().capitalize() or "Level"


# ------------------------------------------------------------ 8.0.126: Level aus dem Editor (JSON)
# Datei NN-name.json: {"format": 1, "name": "Gruselwald", "karte": [12 Zeilen], "eigen": {"<Zeichen>": "k3"}}
# Eigene Kacheln stehen als Zeichen ab U+E000 in der Karte; „eigen“ hält fest, welche Kachel (id) gemeint ist - so bleibt
# das Level richtig, auch wenn vorher eine andere eigene Kachel gelöscht wurde.
DEKO_ZEICHEN = "tTrbzp"                                    # Deko der eingebauten Level (nur im Editor, keine Farbe)
# 8.0.128: neue Gegenstände (nur im Editor, keine Farbe): Portalkanone, feste Portale, Seifenblase, Magnet, Riesenpilz,
# Schalter und Tor, Ausgang in ein anderes Level
NEU_ZEICHEN = {"G": "Portalkanone", "o": "Portal blau", "O": "Portal orange", "Q": "Seifenblase", "U": "Magnet", "P": "Riesenpilz",
               "L": "Schalter", "E": "Tor (Schalter öffnet)", "X": "Ausgang in ein anderes Level",
               "H": "Leiter / Ranke", "A": "Wasser zum Schwimmen", "V": "Wind nach oben",          # 8.0.133
               "i": "Igel (Stacheln – nicht draufspringen)", "Y": "Spuckblume (spuckt Samen)",      # 8.0.152
               # 8.0.155: Kiste (von unten zerschlagen), Wunderblöcke (von unten: Münze / Pilz / Batterie kommt heraus),
               # leerer Block, Skateboard, Batterie (Blitze); 8.0.156: Erdloch (führt in die Erde-Ebene)
               "K": "Kiste (von unten zerschlagen)", "?": "Wunderblock: Münze", "!": "Wunderblock: Riesenpilz",
               "%": "Wunderblock: Batterie", "u": "Leerer Block", "R": "Skateboard", "C": "Batterie (Blitze schießen)",
               "d": "Erdloch (in die Erde-Ebene)"}
EBENEN = ("himmel", "erde")                                 # 8.0.156: weitere Ebenen eines Levels (über und unter der Hauptkarte)
ZEICHEN = set(z for _, z, _, _ in FARBEN) | set(DEKO_ZEICHEN) | {"/", "\\"} | set(NEU_ZEICHEN)
LEVEL_SCHLUESSEL = re.compile(r"^(eingebaut-[0-9]{1,2}|[0-9]{2}-[a-z0-9-]{1,40}\.(png|json))$")
JSON_MAX = 192 * 1024                                       # 8.0.156: mit Himmel- und Erde-Ebene


def editor_karte(karte, eigene):
    """Karte vom Editor prüfen (nur Form und erlaubte Zeichen). Wirft ValueError."""
    if not isinstance(karte, list) or len(karte) != HOEHE or not all(isinstance(z, str) for z in karte):
        raise ValueError("Ein Level hat genau %d Zeilen." % HOEHE)
    breite = len(karte[0])
    if not LAENGE[0] <= breite <= LAENGE[1] or any(len(z) != breite for z in karte):
        raise ValueError("Alle Zeilen gleich lang, %d bis %d Felder." % LAENGE)
    erlaubt = ZEICHEN | {zeichen_eigen(i) for i in range(len(eigene))}
    falsch = sorted({c for z in karte for c in z if c not in erlaubt})
    if falsch:
        raise ValueError("Unbekannte Felder im Level: %s" % " ".join(repr(c) for c in falsch[:5]))
    return karte


def verknuepfungen(karte, ziele, weiter):
    """8.0.128: {"x,y": Level} für Ausgänge (X) und das Level nach dem Ziel prüfen. Wirft ValueError."""
    ziele = ziele or {}
    if not isinstance(ziele, dict) or len(ziele) > 50:
        raise ValueError("Ausgänge: falsche Angabe.")
    sauber = {}
    for k, v in ziele.items():
        m = re.fullmatch(r"(\d{1,4}),(\d{1,2})", str(k))
        if not m or not LEVEL_SCHLUESSEL.match(str(v or "")):
            raise ValueError("Ausgänge: falsche Angabe.")
        x, y = int(m.group(1)), int(m.group(2))
        if y < len(karte) and x < len(karte[y]) and karte[y][x] == "X":     # Ausgänge, die es nicht mehr gibt, fallen weg
            sauber["%d,%d" % (x, y)] = v
    weiter = str(weiter or "")
    if weiter and not LEVEL_SCHLUESSEL.match(weiter):
        raise ValueError("Weiter-Level: unbekannt.")
    return sauber, weiter


def ebenen_pruefen(ebenen, karte, eigene):
    """8.0.156: {"himmel": karte, "erde": karte} - gleiche Höhe wie die Hauptkarte, eigene Breite. Leere Ebenen fallen weg."""
    if not ebenen:
        return {}
    if not isinstance(ebenen, dict) or set(ebenen) - set(EBENEN):
        raise ValueError("Ebenen: nur Himmel und Erde.")
    sauber = {}
    for art in EBENEN:
        k = ebenen.get(art)
        if not k:
            continue
        k = editor_karte(k, eigene)
        if len(k) != len(karte):
            raise ValueError("Die Ebene „%s“ muss %d Zeilen haben." % (art, len(karte)))
        if any(c in z for z in k for c in "SX"):
            raise ValueError("Start und Ausgang gehören in die Hauptkarte, nicht in die Ebene „%s“." % art)
        if any(c.strip() for z in k for c in z):
            sauber[art] = k
    return sauber


def json_bauen(name, karte, eigene, ziele=None, weiter="", ebenen=None):
    """Level als JSON-Bytes (eigene Kacheln mit ihrer id; 8.0.128: Ausgänge und Weiter-Level; 8.0.156: Ebenen)."""
    karte = editor_karte(karte, eigene)
    ziele, weiter = verknuepfungen(karte, ziele, weiter)
    ebenen = ebenen_pruefen(ebenen, karte, eigene)
    benutzt = {c for k in [karte, *ebenen.values()] for z in k for c in z if ord(c) >= EIGEN_START}
    eigen = {c: eigene[ord(c) - EIGEN_START]["id"] for c in sorted(benutzt)}
    roh = json.dumps({"format": 1, "name": str(name or "").strip()[:40] or "Level", "karte": karte, "eigen": eigen,
                      "ziele": ziele, "weiter": weiter, **({"ebenen": ebenen} if ebenen else {})},
                     ensure_ascii=False, indent=0).encode("utf-8")
    if len(roh) > JSON_MAX:
        raise ValueError("Das Level ist zu groß.")
    return roh


def json_lesen(daten, eigene=()):
    """JSON-Level → wie pruefe, dazu ``name``. Eigene Kacheln werden über ihre id auf die heutigen Zeichen umgesetzt."""
    try:
        d = json.loads(daten.decode("utf-8"))
        karte, name = d["karte"], str(d.get("name") or "")[:40]
        zuordnung = d.get("eigen") or {}
        assert isinstance(karte, list) and isinstance(zuordnung, dict)
        ziele, weiter = d.get("ziele") or {}, str(d.get("weiter") or "")
        ebenen_roh = d.get("ebenen") or {}
        assert isinstance(ebenen_roh, dict)
    except (ValueError, KeyError, AssertionError, UnicodeDecodeError, AttributeError):
        return {"karte": None, "roh": None, "fehler": ["Die Level-Datei ist beschädigt."], "hinweise": [], "breite": 0, "hoehe": 0, "name": ""}
    nr_von = {k["id"]: i for i, k in enumerate(eigene)}
    fehlt = 0

    def umsetzen(k):
        nonlocal fehlt
        aus = []
        for z in k if isinstance(k, list) else []:
            zeile = ""
            for c in str(z):
                if ord(c) >= EIGEN_START:
                    kid = zuordnung.get(c)
                    if kid in nr_von:
                        c = zeichen_eigen(nr_von[kid])
                    else:
                        c, fehlt = " ", fehlt + 1
                zeile += c
            aus.append(zeile)
        return aus
    neu = umsetzen(karte)
    ebenen_neu = {a: umsetzen(ebenen_roh.get(a)) for a in EBENEN if ebenen_roh.get(a)}
    try:
        editor_karte(neu, eigene)
    except ValueError as f:
        return {"karte": None, "roh": None, "fehler": [str(f)], "hinweise": [], "breite": 0, "hoehe": 0, "name": name}
    erg = pruefe_karte(neu, eigene, ebenen=ebenen_neu)
    try:
        erg["ziele"], erg["weiter"] = verknuepfungen(neu, ziele, weiter)
    except ValueError:
        erg["ziele"], erg["weiter"] = {}, ""
    try:
        erg["ebenen"] = ebenen_pruefen(ebenen_neu, neu, eigene)
    except ValueError as f:
        erg["ebenen"] = {}
        erg["hinweise"].append("Ebene nicht geladen: %s" % f)
    if erg["ebenen"]:                                       # eigene Kacheln der Ebenen kennt der Fernseher auch
        for i, k in enumerate(eigene):
            c = zeichen_eigen(i)
            if c not in erg["eigen"] and any(c in z for e in erg["ebenen"].values() for z in e):
                erg["eigen"][c] = {"id": k["id"], "art": k["art"], "wie": ARTEN[k["art"]][0], "bilder": k.get("bilder")}
        if "erde" not in erg["ebenen"] and any("d" in z for z in neu):
            erg["hinweise"].append("Es gibt Erdlöcher, aber keine Erde-Ebene – dort fällt Franzi einfach hinunter.")
    elif any("d" in z for z in neu):
        erg["hinweise"].append("Es gibt Erdlöcher, aber keine Erde-Ebene – dort fällt Franzi einfach hinunter.")
    if fehlt:
        erg["hinweise"].insert(0, "%d Feld(er) mit einer gelöschten eigenen Kachel sind jetzt Luft." % fehlt)
    erg["name"] = name
    return erg
