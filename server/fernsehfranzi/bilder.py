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



_HEIL = {}                                     # Pfad -> (Änderungszeit, Größe, heil): jede Datei nur einmal prüfen


def heil(pfad):
    """v9 P19: Lässt sich ein eigenes Bild noch zeigen? Leere, fremde oder abgebrochene Dateien nicht - dann gilt die mitgelieferte Grafik."""
    try:
        s = os.stat(pfad)
        alt = _HEIL.get(pfad)
        if alt and alt[:2] == (s.st_mtime_ns, s.st_size):
            return alt[2]
        with open(pfad, "rb") as f:
            daten = f.read()
    except OSError:
        return False
    try:
        art, b, h = art_und_groesse(daten)
        ganz = {"png": b"IEND" in daten[-4096:], "jpg": b"\xff\xd9" in daten[-65536:],
                "webp": len(daten) >= int.from_bytes(daten[4:8], "little") + 8}[art]
        gut = ganz and b > 0 and h > 0
    except (ValueError, struct.error, IndexError):
        gut = False
    _HEIL[pfad] = (s.st_mtime_ns, s.st_size, gut)
    return gut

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

# 8.0.68: Texturen für „Franzi hüpft“ - mitgeliefert sind einfache eigene Beispiele (werkzeuge/spielgrafik.py);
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
    ("igel", "Gegner: Igel mit Stacheln (schaut nach links)", "gegner", 32, True),          # 8.0.152
    ("spuckblume", "Gegner: Spuckblume (schaut nach links)", "gegner", 32, True),
    ("samen", "Samen der Spuckblume (fliegt)", "gegner", 16, True),
    ("kiste", "Kiste (zerbricht von unten)", "boden", 32, False), ("wunderblock", "Wunderblock (von unten anspringen)", "boden", 32, False),   # 8.0.155
    ("block-leer", "Leerer Block (nach dem Anspringen)", "boden", 32, False), ("erdloch", "Erdloch (in die Erde-Ebene)", "boden", 32, True),
    ("skateboard", "Skateboard", "sammeln", 32, True), ("batterie", "Batterie (Blitze)", "sammeln", 32, True),
    ("blitz", "Blitz (fliegt nach rechts)", "sammeln", 16, True),                                                # 8.0.158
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

# 8.0.148: Handyspiele mit Neige-Steuerung - Vorgaben selbst gezeichnet (werkzeuge/spielgrafik.py), Eltern ersetzen sie
# hier wie alle Bild-Plätze. (Name, Titel, Mindestgröße, Seitenverhältnis, durchsichtig nötig)
LENKSPIEL_GRUPPEN = {"murmel": "Murmel-Labyrinth", "rennen": "RC-Wettrennen", "bass": "Bass-Spiele",   # 8.0.193: Bass-Spiele
                     "bass-ampel": "Bass: Enten-Ampel", "bass-zauber": "Bass: Zauberin",           # 8.0.195, 8.0.196
                     "bass-frosch": "Bass: Hüpf-Frosch", "bass-huhn": "Bass: Hühner-Hof"}        # 8.0.197, 8.0.198
LENKSPIEL_SYMBOL = {"murmel": "🔵", "rennen": "🏎️", "bass": "🎸", "bass-ampel": "🦆", "bass-zauber": "🧙", "bass-frosch": "🐸", "bass-huhn": "🐣"}
LENKSPIEL_BILDER = (
    ("murmel", "brett", "Brett (Boden, nahtlos kachelbar)", (64, 64), 1.0, False),
    ("murmel", "wand", "Wand (nahtlos kachelbar)", (64, 64), 1.0, False),
    ("murmel", "loch", "Loch", (64, 64), 1.0, True),
    ("murmel", "ziel", "Ziel", (64, 64), 1.0, True),
    ("murmel", "stern", "Stern zum Sammeln", (64, 64), 1.0, True),
    ("murmel", "murmel", "Murmel (hell – das Spiel färbt sie je Spieler ein)", (64, 64), 1.0, True),
    ("rennen", "gras", "Gras neben der Strecke (nahtlos kachelbar)", (64, 64), 1.0, False),
    ("rennen", "strasse", "Straße (nahtlos kachelbar)", (64, 64), 1.0, False),
    ("rennen", "auto", "Auto von oben, Spitze nach rechts (hell – wird je Spieler eingefärbt)", (96, 64), 1.5, True),
    ("rennen", "ziellinie", "Start-/Ziellinie", (64, 16), 4.0, False),
    ("rennen", "reifen", "Reifenstapel am Rand", (64, 64), 1.0, True),
    ("rennen", "baum", "Baum von oben", (64, 64), 1.0, True),
    # 8.0.193: Bass-Spiele (werkzeuge/spielgrafik.py) - Farben je Saite: E rot, A gelb, D grün, G blau
    ("bass", "hintergrund", "Bühne (Hintergrund, wird gestreckt)", (480, 270), None, False),
    ("bass", "stern", "Stern zum Sammeln", (64, 64), 1.0, True),
    ("bass", "stein", "Stein zum Ausweichen", (64, 64), 1.0, True),
    *(("bass", "ballon-%s" % _s, "Ballon %s-Saite" % _s.upper(), (64, 80), 0.8, True) for _s in "eadg"),
    *(("bass", "block-%s" % _s, "Baustein %s-Saite" % _s.upper(), (64, 64), 1.0, True) for _s in "eadg"),
    # 8.0.195: Enten-Ampel - Straße von schräg oben (Straße 38–68 % der Höhe, Zebrastreifen bei 20/40/60/80 % der Breite)
    ("bass-ampel", "hintergrund", "Straße mit vier Zebrastreifen (wird gestreckt)", (480, 270), None, False),
    ("bass-ampel", "ente", "Ente (schaut nach rechts)", (64, 64), 1.0, True),
    ("bass-ampel", "auto", "Auto (fährt nach rechts)", (96, 64), 1.5, True),
    ("bass-ampel", "ampel-rot", "Ampel rot", (32, 64), 0.5, True),
    ("bass-ampel", "ampel-gruen", "Ampel grün", (32, 64), 0.5, True),
    # 8.0.196: Bass-Zauberin - Weg bei 76–86 % der Höhe; Schleimis je Saite in deren Farbe, Zauber fliegen nach rechts
    ("bass-zauber", "hintergrund", "Zauberwald (wird gestreckt)", (480, 270), None, False),
    ("bass-zauber", "zauberin", "Zauberin (schaut nach rechts)", (96, 128), 0.75, True),
    *(("bass-zauber", "schleimi-%s" % _s, "Schleimi %s-Saite" % _s.upper(), (64, 64), 1.0, True) for _s in "eadg"),
    *(("bass-zauber", "zauber-%s" % _s, "Zauber %s-Saite (%s)" % (_s.upper(), _n), (48, 48), 1.0, True)
      for _s, _n in zip("eadg", ("Feuer", "Stern", "Blatt", "Eis"))),
    # 8.0.197: Hüpf-Frosch - Boden ab 80 % der Höhe; der Hintergrund wird waagerecht wiederholt (rechts passt an links)
    ("bass-frosch", "hintergrund", "Teichwiese (läuft endlos nach links – Ränder passend zeichnen)", (480, 270), None, False),
    ("bass-frosch", "frosch", "Frosch (schaut nach vorn/rechts)", (64, 64), 1.0, True),
    ("bass-frosch", "stamm", "Baumstamm (einmal springen)", (64, 40), 1.6, True),
    ("bass-frosch", "busch", "Hoher Busch (doppelt springen)", (64, 96), 0.6667, True),
    ("bass-frosch", "fliege", "Fliege zum Fangen", (32, 32), 1.0, True),
    # 8.0.198: Hühner-Hof - vier Nester bei 20/40/60/80 % der Breite und 78 % der Höhe
    ("bass-huhn", "hintergrund", "Bauernhof (wird gestreckt)", (480, 270), None, False),
    ("bass-huhn", "nest", "Nest", (64, 40), 1.6, True),
    ("bass-huhn", "kueken", "Hungriges Küken", (64, 64), 1.0, True),
    ("bass-huhn", "mama", "Schlafendes Mama-Huhn", (64, 64), 1.0, True),
    ("bass-huhn", "korn", "Körner", (32, 32), 1.0, True),
)
for _o, _n, _t, _m, _v, _a in LENKSPIEL_BILDER:
    BILDPLAETZE["spiele/%s/%s.png" % (_o, _n)] = (_t, LENKSPIEL_GRUPPEN[_o], _m, _v, _a)


# Finale Runde (18.12.2026): Spiel-Grafiken. Alles, was die Spiele bisher selbst zeichnen (Emoji, Canvas) oder als feste Datei
# mitbringen, bekommt einen Bild-Platz. Feste Dateien (fest=True) tauscht der Server einfach aus (gleiche Adresse). Bei allen
# anderen zeichnet das Spiel wie bisher, bis die Eltern ein eigenes Bild hochladen; es fragt beim Öffnen einmal
# /api/spielbilder?spiel=<ordner> und lädt nur diese Bilder (Pi 3). Die Vorgabe - so sieht es heute aus, gerendert mit
# werkzeuge/spielbilder_vorgaben.py - liegt unter web/bilder/vorgaben/<platz> (nur zum Ansehen und Übermalen).
SPIEL_GRUPPEN = {"fuettern": ("🍎", "Franzi: Füttern"),   # 8.1: Korb-Fangen gibt es nur noch als Füttern
                 "keks": ("🍪", "Keks-Wache"), "garten": ("🌻", "Franzis Garten"), "vier": ("🟡", "Vier in einer Reihe"),
                 "memory": ("🧠", "Memory"), "labyrinth": ("🏰", "Labyrinth"), "franzi": ("🩺", "Franzi: Doktor & Tricks")}
# (Ordner, Datei, Titel, empfohlene Größe, Art, fest) - Art: "teil" (PNG durchsichtig), "bild" (randlos, Seitenverhältnis fest),
# "kachel" (quadratisch, nahtlos)
_T, _B, _K = "teil", "bild", "kachel"
SPIEL_BILDER = (
    ("fuettern", "hintergrund.jpg", "Vorratskeller (Hintergrund)", (1280, 720), _B, True),
    ("fuettern", "korb.png", "Korb vor Franzis Bauch", (300, 194), _T, True),
    *(("fuettern", n + ".png", t, (128, 128), _T, True) for n, t in (
        ("banane", "Banane"), ("donut", "Donut (zu süß)"), ("pizza", "Pizza (zu fettig)"), ("eis", "Eis (zu süß)"))),
    *(("fuettern", n + ".png", t, (128, 128), _T, False) for n, t in (
        ("apfel", "Apfel"), ("karotte", "Karotte"), ("birne", "Birne"), ("brokkoli", "Brokkoli"), ("trauben", "Trauben"),
        ("erdbeere", "Erdbeere"), ("lolli", "Lolli (zu süß)"), ("socke", "Socke (nicht essbar)"), ("schuh", "Schuh (nicht essbar)"),
        ("stein", "Stein (nicht essbar)"), ("goldstern", "Goldstern (5 Punkte)"), ("herz", "Herz (Leben zurück)"),
        ("funkeln", "Funkeln beim Fangen"), ("treffer", "Zusammenstoß (Süßes oder Ungenießbares gefangen)"))),
    *(("keks", n + ".png", t, (128, 128), _T, False) for n, t in (
        ("puster", "Helfer: Puster"), ("spritze", "Helfer: Wasserspritze"), ("sternwerfer", "Helfer: Sternwerfer"))),
    *(("keks", n + ".png", t, (48, 48), _T, False) for n, t in (
        ("wurf-puster", "Wurf: Windstoß"), ("wurf-wasser", "Wurf: Wassertropfen"), ("wurf-stern", "Wurf: Stern"))),
    *(("keks", n + ".png", t, (96, 96), _T, False) for n, t in (
        ("ameise", "Krabbler: Ameise"), ("kaefer", "Krabbler: Marienkäfer"), ("huepfer", "Krabbler: Grashüpfer"),
        ("schnecke", "Krabbler: Schnecke"))),
    ("keks", "waschbaer.png", "Waschbär (letzte Welle)", (128, 128), _T, False),
    ("keks", "keksdose.png", "Franzis Keksdose (Ende des Wegs)", (128, 128), _T, False),
    ("keks", "wolke.png", "Schreck-Wölkchen", (64, 64), _T, False),
    *(("keks", "%s-%s.png" % (a, k), "%s %s (nahtlos)" % ("Boden" if a == "boden" else "Weg", t), (64, 64), _K, False)
      for k, t in (("wiese", "Wiese"), ("kueche", "Küche"), ("nacht", "Garten bei Nacht")) for a in ("boden", "weg")),
    *(("garten", n + ".png", t, (128, 128), _T, False) for n, t in (
        ("saat", "Samen in der Erde"), ("keimling", "Keimling"), ("jungpflanze", "Junge Pflanze"), ("salat", "Salat"),
        ("karotte", "Karotte"), ("erdbeere", "Erdbeere"), ("tomate", "Tomate"), ("sonnenblume", "Sonnenblume"),
        ("kuerbis", "Kürbis"), ("laden", "Laden (Einkaufswagen)"))),
    *(("garten", n + ".png", t, (96, 96), _T, False) for n, t in (
        ("unkraut", "Unkraut"), ("schnecke", "Schnecke am Beet"), ("funkeln", "Funkeln (reif)"))),
    *(("garten", n + ".png", "Deko: " + t, (192, 192), _T, False) for n, t in (
        ("igel", "Igel"), ("vogelhaus", "Vogelhaus"), ("frosch", "Teich-Frosch"), ("apfelbaum", "Apfelbaum"),
        ("brunnen", "Brunnen"), ("regenbogen", "Regenbogen"))),
    ("vier", "stein-du.png", "Stein des Kindes (gelb)", (128, 128), _T, False),
    ("vier", "stein-tv.png", "Stein des Fernsehers / 2. Spieler (rot)", (128, 128), _T, False),
    ("memory", "hintergrund.jpg", "Holztisch (Hintergrund)", (1280, 720), _B, True),
    *(("memory", "motiv-%s.png" % n, "Karte: " + t, (256, 256), _T, False) for n, t in (
        ("hund", "Hund"), ("katze", "Katze"), ("fuchs", "Fuchs"), ("panda", "Panda"), ("frosch", "Frosch"), ("loewe", "Löwe"),
        ("affe", "Affe"), ("pinguin", "Pinguin"), ("einhorn", "Einhorn"), ("schildkroete", "Schildkröte"), ("krake", "Krake"),
        ("schmetterling", "Schmetterling"), ("erdbeere", "Erdbeere"), ("banane", "Banane"), ("rakete", "Rakete"), ("ball", "Ball"))),
    *(("labyrinth", n + ".jpg", t, (256, 256), _K, True) for n, t in (
        ("wand", "Steinwand (nahtlos)"), ("ausgang", "Ausgang hinter dem Start"), ("franzi", "Franzi lugt hervor"),
        ("fackel", "Wand mit Fackel"), ("schild", "Wand mit Schild"), ("schatz", "Schatz-Wand am Ziel"))),
    ("labyrinth", "tuer.jpg", "Tür (Abenteuer)", (256, 256), _K, False),
    ("labyrinth", "tuer-raetsel.jpg", "Rätsel-Tür (Abenteuer)", (256, 256), _K, False),
    ("franzi", "doktor-hintergrund.jpg", "Arztzimmer (Doktor spielen)", (1600, 1320), _B, True),
    ("franzi", "trick-hintergrund.jpg", "Übungsbühne (Trick üben)", (1600, 1320), _B, True),
)
EMPFOHLEN = {}            # Platz -> empfohlene Größe (für die Eltern-Seite)
SPIEL_NUR_EIGEN = set()   # Plätze, deren Vorgabe unter web/bilder/vorgaben/ liegt (das Spiel zeichnet sie selbst)
for _o, _d, _t, (_b, _h), _art, _fest in SPIEL_BILDER:
    _p = "spiele/%s/%s" % (_o, _d)
    if _art == _B:
        BILDPLAETZE[_p] = (_t, SPIEL_GRUPPEN[_o][1], (_b // 4, _h // 4), _b / _h, False)
    elif _art == _K:
        BILDPLAETZE[_p] = (_t, SPIEL_GRUPPEN[_o][1], (max(32, _b // 2), max(32, _h // 2)), 1.0, False)
    else:
        BILDPLAETZE[_p] = (_t, SPIEL_GRUPPEN[_o][1], (max(16, _b // 4), max(16, _h // 4)), None, True)
    EMPFOHLEN[_p] = (_b, _h)
    if not _fest:
        SPIEL_NUR_EIGEN.add(_p)


def spiel_ordner(platz):
    """Ordner der Spiel-Grafik ("fuettern") oder None."""
    teile = platz.split("/")
    return teile[1] if len(teile) == 3 and teile[0] == "spiele" and teile[1] in SPIEL_GRUPPEN else None


def vorgabe_url(platz):
    """Wo die Eltern-Seite die Vorgabe zeigt (bei „nur eigen“ die gerenderte Vorlage)."""
    return "/bilder/vorgaben/" + platz if platz in SPIEL_NUR_EIGEN else "/bilder/" + platz


def nachmal_gruppen():
    """8.0.150: Spiel-Bilder zum Nachmalen am TV - (Gruppenname, [Plätze]) in der Reihenfolge der Spiele."""
    huepfen = ["spiele/huepfen/%s.png" % n for n, *_ in HUEPFEN_NEU if n != "hintergrund"] + \
              ["spiele/huepfen/%s.png" % n for n, *_ in HUEPFEN_TEXTUREN] + ["spiele/huepfen/hintergrund.png"]
    aus = [("🦘 " + HUEPFEN_GRUPPE, huepfen)]
    for schluessel, name in LENKSPIEL_GRUPPEN.items():
        aus.append((LENKSPIEL_SYMBOL[schluessel] + " " + name,
                    [p for p, v in BILDPLAETZE.items() if v[1] == name]))
    return aus


# 8.0.158: Bildstreifen (Animation) - Teile von „Franzi hüpft“ (außer Hintergrund und Hügeln) dürfen mehrere Bilder nebeneinander
# haben; ein Bild darf 0,4- bis 2,5-mal so breit wie hoch sein (das Spiel passt es ins Feld ein, unten bündig).
STREIFEN_MAX = 48
STREIFEN_PLAETZE = {"spiele/huepfen/%s.png" % n for n, *_ in HUEPFEN_TEXTUREN + HUEPFEN_NEU if n not in ("hintergrund", "huegel", "huegel2")}


def streifen_zahl(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise ValueError("Bilder im Streifen: bitte eine Zahl.") from None
    if not 1 <= n <= STREIFEN_MAX:
        raise ValueError("Bilder im Streifen: 1 bis %d." % STREIFEN_MAX)
    return n


def streifen_pruefen(b, h, n):
    """ValueError, wenn n Bilder nicht in einen Streifen b × h passen."""
    n = streifen_zahl(n)
    if b % n:
        raise ValueError("%d Bilder passen nicht in den Streifen (Breite %d lässt sich nicht teilen)." % (n, b))
    if not 0.4 <= (b / n) / h <= 2.5:
        raise ValueError("Mit %d Bildern wäre jedes Bild %d × %d Pixel – das passt nicht. Stimmt die Zahl?" % (n, b // n, h))
    return n


def durchsichtig(daten):
    """PNG mit Alpha-Kanal (Farbtyp 4/6) oder tRNS-Block."""
    return daten[:8] == b"\x89PNG\r\n\x1a\n" and (daten[25] in (4, 6) or b"tRNS" in daten[:4096])


def pruefe_bildplatz(platz, daten, bilder=1):
    """Endung des Bildes oder ValueError mit verständlichem Text. bilder (8.0.158): Bilder im Streifen."""
    if platz not in BILDPLAETZE:
        raise ValueError("Diesen Bild-Platz gibt es nicht.")
    name, _, (mb, mh), verhaeltnis, alpha = BILDPLAETZE[platz]
    if len(daten) > BILDPLATZ_MAX_BYTES:
        raise ValueError("Das Bild ist zu groß (höchstens 6 MB).")
    endung, b, h = art_und_groesse(daten)
    if platz in STREIFEN_PLAETZE:
        n = streifen_pruefen(b, h, bilder)
        if max(b // n, h) < mb:
            raise ValueError("Das Bild ist zu klein: mindestens %d Pixel hoch oder breit." % mb)
        if b * h > HINTERGRUND_HOECHSTENS:
            raise ValueError("Das Bild hat zu viele Pixel – bitte verkleinern.")
        if alpha and not (endung == "png" and durchsichtig(daten)):
            raise ValueError("Hier braucht es ein PNG mit durchsichtigem Hintergrund.")
        return endung
    if int(bilder or 1) != 1:
        raise ValueError("Dieser Bild-Platz kann keine Animation.")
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
