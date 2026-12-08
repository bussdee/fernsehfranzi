"""FernsehFranzi 6.9.42 - eigene Bilder der Eltern (zuerst: Hintergründe der Startseite).

Nur Standardbibliothek: Format und Größe werden aus dem Dateikopf gelesen (PNG, JPEG, WebP), nichts wird umgerechnet.
Die Bilder liegen in den Gerätedaten (``bilder/hintergruende/``) und überleben jedes Update. Hochladen geht nur über die
Eltern-Seite (PIN); der Fernseher liest sie nur.
"""
import os
import re
import struct

HINTERGRUND_MAX_BYTES = 6 * 1024 * 1024        # ein Foto vom Handy passt, der Pi 3 zeigt es ohne Mühe
HINTERGRUND_MIN = (800, 450)
HINTERGRUND_HOECHSTENS = 3000 * 3000           # Pixel - größere Bilder kosten den Pi 3 zu viel Speicher
HINTERGRUND_ANZAHL = 20
NAME = re.compile(r"\Ahg-[0-9a-f]{12}\.(png|jpg|webp)\Z")
TYPEN = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def art_und_groesse(daten):
    """(endung, breite, hoehe) aus dem Dateikopf, sonst ValueError."""
    if daten[:8] == b"\x89PNG\r\n\x1a\n" and daten[12:16] == b"IHDR":
        b, h = struct.unpack(">II", daten[16:24])
        return "png", b, h
    if daten[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(daten):
            if daten[i] != 0xFF:
                i += 1
                continue
            marke = daten[i + 1]
            if marke in (0xD8, 0x01) or 0xD0 <= marke <= 0xD7:
                i += 2
                continue
            laenge = struct.unpack(">H", daten[i + 2:i + 4])[0]
            if marke in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, b = struct.unpack(">HH", daten[i + 5:i + 9])
                return "jpg", b, h
            i += 2 + laenge
        raise ValueError("Das JPEG-Bild ist beschädigt.")
    if daten[:4] == b"RIFF" and daten[8:12] == b"WEBP":
        kopf = daten[12:16]
        if kopf == b"VP8X":
            b = 1 + int.from_bytes(daten[24:27], "little")
            h = 1 + int.from_bytes(daten[27:30], "little")
            return "webp", b, h
        if kopf == b"VP8 ":
            b, h = struct.unpack("<HH", daten[26:30])
            return "webp", b & 0x3FFF, h & 0x3FFF
        if kopf == b"VP8L":
            bits = int.from_bytes(daten[21:25], "little")
            return "webp", (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError("Bitte ein Bild als PNG, JPEG oder WebP.")


def pruefe_hintergrund(daten):
    """Endung oder ValueError mit verständlichem Text."""
    if len(daten) > HINTERGRUND_MAX_BYTES:
        raise ValueError("Das Bild ist zu groß (höchstens %d MB)." % (HINTERGRUND_MAX_BYTES // 1024 // 1024))
    endung, b, h = art_und_groesse(daten)
    if b < HINTERGRUND_MIN[0] or h < HINTERGRUND_MIN[1]:
        raise ValueError("Das Bild ist zu klein (mindestens %d × %d Pixel, am besten 1920 × 1080)." % HINTERGRUND_MIN)
    if b * h > HINTERGRUND_HOECHSTENS:
        raise ValueError("Das Bild hat zu viele Pixel (%d × %d) – bitte auf höchstens 1920 × 1080 verkleinern." % (b, h))
    return endung


def liste(ordner):
    try:
        return sorted(n for n in os.listdir(ordner) if NAME.match(n))
    except FileNotFoundError:
        return []


# ------------------------------------------------------------ 6.9.52: Bild-Plätze (eigene Bilder statt der Vorgaben)
# Platz = Datei unter web/bilder/ ; (Name, Gruppe, Mindestgröße, Seitenverhältnis, durchsichtig nötig)
BILDPLATZ_MAX_BYTES = 6 * 1024 * 1024
BILDPLAETZE = {
    "raeume/raum-1.jpg": ("Kinderzimmer (Raum 1)", "Räume", (1200, 990), 1600 / 1320, False),
    "raeume/raum-2.jpg": ("Sonnenzimmer (Raum 2)", "Räume", (1200, 990), 1600 / 1320, False),
    "raeume/raum-3.jpg": ("Proberaum (Raum 3)", "Räume", (1200, 990), 1600 / 1320, False),
    "raeume/raum-garten.jpg": ("Garten", "Räume", (1200, 990), 1600 / 1320, False),
    "raeume/raum-kueche.jpg": ("Küche (Raum 4)", "Räume", (1200, 990), 1600 / 1320, False),
    "raeume/raum-spiel.jpg": ("Spielzimmer", "Räume", (1200, 990), 1600 / 1320, False),
    "postkarten/rueckseite.png": ("Rückseite (für alle)", "Postkarten", (900, 600), 1.5, False),
    "postkarten/marke-1.png": ("Briefmarke 1", "Postkarten", (120, 150), None, True),
    "postkarten/marke-2.png": ("Briefmarke 2", "Postkarten", (120, 150), None, True),
}
for _k, _n in (("berge", "Berge"), ("billigurlaub", "Billigurlaub"), ("erholung", "Erholungsurlaub"), ("strand", "Strand"),
               ("thailand", "Thailand"), ("tirol", "Tirol"), ("wildwasser", "Wildwasser"), ("bergurlaub", "Bergurlaub"),
               ("daenemark", "Dänemark"), ("daenemark-2", "Dänemark 2"), ("frankreich", "Frankreich"), ("tirol-2", "Tirol 2")):
    BILDPLAETZE["postkarten/%s.jpg" % _k] = ("Postkarte %s" % _n, "Postkarten", (900, 600), 1.5, False)
for _t in ("offen", "zu", "bogen", "gross", "herz", "dizzy", "muede", "sauer"):
    BILDPLAETZE["franzi/augen-%s.png" % _t] = ("Augen „%s“" % _t, "Franzi (Augen und Münder)", (512, 512), 1.0, True)
for _t in ("laecheln", "lachen", "klein", "staunen", "grimmig", "sauer", "zunge-raus"):
    BILDPLAETZE["franzi/mund-%s.png" % _t] = ("Mund „%s“" % _t, "Franzi (Augen und Münder)", (512, 512), 1.0, True)

# 8.0.68: Texturen für „Franzi hüpft“ - mitgeliefert sind einfache eigene Beispiele (werkzeuge/huepfen_beispiele.py);
# Reihenfolge am TV: eigenes Bild der Eltern → selbst gezeichnetes Beispiel (8.0.139: kein privater Ordner mehr).
HUEPFEN_GRUPPE = "Franzi hüpft"
HUEPFEN_TEXTUREN = (("gras", "Boden oben (Gras)", 32, False), ("erde", "Boden innen (Erde)", 32, False),
                    ("block", "Block in der Luft", 32, False), ("stacheln", "Stacheln", 32, True),
                    ("wasser-oben", "Wasser oben", 32, False), ("wasser", "Wasser innen", 32, False),
                    ("baum", "Baum (t)", 32, True), ("baum2", "Tanne (T)", 32, True), ("stein", "Stein (r)", 32, True),
                    ("busch", "Busch (b)", 16, True), ("zaun", "Zaun (z)", 32, True), ("schild", "Schild (p)", 32, True),
                    ("huegel", "Hügel hinten", 32, True), ("huegel2", "Hügel weiter hinten", 32, True), ("halm", "Grashalm", 16, True),
                    # 8.0.106: Grasränder und Steg (dünne Plattform, von unten durchspringbar)
                    ("gras-links", "Boden oben, linker Rand", 32, True), ("gras-rechts", "Boden oben, rechter Rand", 32, True),
                    ("steg", "Steg (Mitte)", 32, True), ("steg-links", "Steg, linkes Ende", 32, True), ("steg-rechts", "Steg, rechtes Ende", 32, True))
for _n, _t, _m, _a in HUEPFEN_TEXTUREN:
    BILDPLAETZE["spiele/huepfen/%s.png" % _n] = (_t, HUEPFEN_GRUPPE, (_m, _m), 1.0, _a)

# 8.0.136: alle übrigen Teile eines Levels als eigenes Bild (Hintergrund, Ziel, Tür, Gegenstände, Gegner, Wege …).
# Ohne eigenes Bild zeichnet das Spiel sie wie bisher selbst; die Vorgaben in web/bilder/spiele/huepfen/ zeigen Größe und Stil.
HUEPFEN_NEU = (
    ("hintergrund", "Hintergrund (ganz hinten, ersetzt Himmel und Hügel)", "hintergrund", 0, False),
    ("eis", "Eis (rutschig)", "boden", 32, False), ("feder", "Sprungfeder", "boden", 32, True),
    ("broeckel", "Bröckelblock", "boden", 32, False), ("hang-hoch", "Schräge hinauf /", "boden", 32, True),
    ("hang-runter", "Schräge hinunter \\", "boden", 32, True), ("plattform", "Fahrende Plattform", "boden", 32, True),
    ("leiter", "Leiter / Ranke", "boden", 32, True), ("schwimmwasser", "Wasser zum Schwimmen", "boden", 32, True),
    ("wind", "Wind nach oben", "boden", 32, True),
    ("stern", "Stern", "sammeln", 32, True), ("muenze", "Münze", "sammeln", 32, True), ("herz", "Herz", "sammeln", 32, True),
    ("schluessel", "Schlüssel", "sammeln", 32, True), ("fluegel", "Flügel (Doppelsprung)", "sammeln", 32, True),
    ("portalkanone", "Portalkanone", "sammeln", 32, True), ("seifenblase", "Seifenblase", "sammeln", 32, True),
    ("magnet", "Magnet", "sammeln", 32, True), ("pilz", "Riesenpilz", "sammeln", 32, True),
    ("schnecke", "Gegner: Schnecke (schaut nach links)", "gegner", 32, True), ("biene", "Gegner: Biene", "gegner", 32, True),
    ("frosch", "Gegner: Frosch (schaut nach links)", "gegner", 32, True),
    ("faehnchen", "Fähnchen (Zwischenstand)", "ablauf", 32, True), ("faehnchen-an", "Fähnchen erreicht", "ablauf", 32, True),
    ("ziel", "Ziel", "ablauf", 32, True), ("tuer", "Tür (Schlüssel öffnet)", "ablauf", 32, True),
    ("schalter", "Schalter", "ablauf", 32, True), ("schalter-an", "Schalter umgelegt", "ablauf", 32, True),
    ("tor", "Tor (Schalter öffnet)", "ablauf", 32, True), ("ausgang", "Ausgang in ein anderes Level", "ablauf", 32, True),
    ("portal-blau", "Portal blau", "ablauf", 32, True), ("portal-orange", "Portal orange", "ablauf", 32, True),
)
for _n, _t, _teil, _m, _a in HUEPFEN_NEU:
    BILDPLAETZE["spiele/huepfen/%s.png" % _n] = (_t, HUEPFEN_GRUPPE, (480, 270) if _n == "hintergrund" else (_m, _m),
                                                  None if _n == "hintergrund" else 1.0, _a)
# Untergruppen für die Eltern-Seite (Reihenfolge = Reihenfolge der Karten)
HUEPFEN_TEILE = (("hintergrund", "🌄 Hintergrund"), ("boden", "🧱 Boden & Wege"), ("gefahr", "⚠️ Gefahr"), ("sammeln", "⭐ Sammeln & Extras"),
                 ("gegner", "🐌 Gegner"), ("ablauf", "🏁 Start, Ziel & Türen"), ("deko", "🌳 Deko"))
HUEPFEN_TEIL = {"spiele/huepfen/%s.png" % n: t for n, _, t, _, _ in HUEPFEN_NEU}
for _n in ("gras", "erde", "block", "gras-links", "gras-rechts", "steg", "steg-links", "steg-rechts"):
    HUEPFEN_TEIL["spiele/huepfen/%s.png" % _n] = "boden"
for _n in ("stacheln", "wasser-oben", "wasser"):
    HUEPFEN_TEIL["spiele/huepfen/%s.png" % _n] = "gefahr"
for _n in ("baum", "baum2", "stein", "busch", "zaun", "schild", "huegel", "huegel2", "halm"):
    HUEPFEN_TEIL["spiele/huepfen/%s.png" % _n] = "deko"
HUEPFEN_NUR_EIGEN = tuple(n for n, *_ in HUEPFEN_NEU)       # diese zeichnet das Spiel nur, wenn es ein eigenes Bild gibt


def durchsichtig(daten):
    """PNG mit Alpha-Kanal (Farbtyp 4/6) oder tRNS-Block."""
    return daten[:8] == b"\x89PNG\r\n\x1a\n" and (daten[25] in (4, 6) or b"tRNS" in daten[:4096])


def pruefe_bildplatz(platz, daten):
    """Endung des Bildes oder ValueError mit verständlichem Text."""
    if platz not in BILDPLAETZE:
        raise ValueError("Diesen Bild-Platz gibt es nicht.")
    name, _, (mb, mh), verhaeltnis, alpha = BILDPLAETZE[platz]
    if len(daten) > BILDPLATZ_MAX_BYTES:
        raise ValueError("Das Bild ist zu groß (höchstens 6 MB).")
    endung, b, h = art_und_groesse(daten)
    if b < mb or h < mh:
        raise ValueError("Das Bild ist zu klein: mindestens %d × %d Pixel." % (mb, mh))
    if b * h > HINTERGRUND_HOECHSTENS:
        raise ValueError("Das Bild hat zu viele Pixel – bitte verkleinern.")
    if verhaeltnis and abs(b / h - verhaeltnis) / verhaeltnis > 0.06:
        raise ValueError("Das Seitenverhältnis passt nicht (wie die Schablone: %s)." %
                         ("quadratisch" if verhaeltnis == 1.0 else "%d × %d" % (mb, mh)))
    if alpha and not (endung == "png" and durchsichtig(daten)):
        raise ValueError("Hier braucht es ein PNG mit durchsichtigem Hintergrund.")
    return endung


# ------------------------------------------------------------ 8.0.66: eigene Ausmalbilder der Eltern (Malen am TV)
# Schwarze Linien auf Weiß (PNG/JPEG/WebP); der Fernseher macht das Weiß beim Laden durchsichtig.
AUSMAL_MAX_BYTES = 6 * 1024 * 1024
AUSMAL_MIN = (400, 300)
AUSMAL_HOECHSTENS = 3000 * 3000
AUSMAL_ANZAHL = 60
AUSMAL_NAME = re.compile(r"\Aam-[0-9a-f]{12}\.(png|jpg|webp)\Z")
AUSMAL_MITGELIEFERT = re.compile(r"\A[a-z0-9][a-z0-9-]{0,60}\.(png|jpg|webp)\Z")   # web/bilder/ausmalbilder/


def pruefe_ausmalbild(daten):
    """Endung oder ValueError mit verständlichem Text."""
    if len(daten) > AUSMAL_MAX_BYTES:
        raise ValueError("Das Bild ist zu groß (höchstens %d MB)." % (AUSMAL_MAX_BYTES // 1024 // 1024))
    endung, b, h = art_und_groesse(daten)
    if b < AUSMAL_MIN[0] or h < AUSMAL_MIN[1]:
        raise ValueError("Das Bild ist zu klein (mindestens %d × %d Pixel)." % AUSMAL_MIN)
    if b * h > AUSMAL_HOECHSTENS:
        raise ValueError("Das Bild hat zu viele Pixel (%d × %d) – bitte auf höchstens 2000 Pixel Breite verkleinern." % (b, h))
    return endung


def ausmal_liste(ordner, muster=AUSMAL_NAME):
    try:
        return sorted(n for n in os.listdir(ordner) if muster.match(n))
    except FileNotFoundError:
        return []
