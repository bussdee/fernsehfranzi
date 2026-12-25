"""FernsehFranzi 8.0.239 - Zeichenbögen für eigene Spielgrafiken (nur am Entwicklungsrechner, braucht Pillow).

Je Spiel ein Bogen mit allen Teilen in echter Pixelgröße, wie seit 6.9.58 (Hüpfen, Labyrinth, Snake …):
  <spiel>-bogen-beschriftet.png  Namen, Größe, Hinweis (als untere Ebene ins Malprogramm)
  <spiel>-bogen-zeichnen.png     durchsichtig, nur pinke Eckmarken (darauf zeichnen)
  <spiel>-felder.json            Lage jedes Teils (zum Ausschneiden)
  <spiel>-<name>-schablone.png   große Hintergründe einzeln (Raster und Hinweise)
Abgabe: die ganze Zeichen-Ebene als abgabe/spiele/<spiel>-bogen.png, große Bilder als abgabe/spiele/<spiel>-<name>.png.

Aufruf aus dem Projektordner:
  .venv/bin/python werkzeuge/zeichenboegen.py                      alle Bögen nach .local/bilder/schablonen/spiele/
  .venv/bin/python werkzeuge/zeichenboegen.py garten keks          nur diese
  .venv/bin/python werkzeuge/zeichenboegen.py --schneiden garten   abgegebenen Bogen in Einzelteile schneiden
                                                                   (nach .local/bilder/abgabe/spiele/<spiel>/<name>.png)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIEL = os.path.join(WURZEL, ".local", "bilder", "schablonen", "spiele")
ABGABE = os.path.join(WURZEL, ".local", "bilder", "abgabe", "spiele")
SCHRIFT = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf"
BREITE, RAND, ABSTAND_X, TEXT_H = 2020, 60, 90, 120
PINK, BLAU, DUNKEL, GRAU = (255, 0, 160, 255), (80, 140, 240, 255), (40, 44, 68, 255), (100, 104, 120, 255)

# (Name, Breite, Höhe, Hinweis) - Namen = spätere Dateinamen (a–z, 0–9, Bindestrich)
BOEGEN = {
    "garten": ("Franzis Garten", [
        ("saat", 128, 128, "Samenkorn in der Erde (Stufe 1)"), ("keimling", 128, 128, "kleiner Keimling (Stufe 2)"),
        ("jungpflanze", 128, 128, "junge Pflanze (Stufe 3)"),
        ("salat", 128, 128, "reifer Salat"), ("karotte", 128, 128, "reife Karotte"), ("erdbeere", 128, 128, "reife Erdbeeren"),
        ("tomate", 128, 128, "reife Tomaten"), ("sonnenblume", 128, 128, "Sonnenblume"), ("kuerbis", 128, 128, "Kürbis"),
        ("beet-trocken", 192, 128, "leeres Beet, trockene Erde"), ("beet-nass", 192, 128, "Beet, frisch gegossen"),
        ("giesskanne", 128, 128, "Gießkanne"), ("unkraut", 96, 96, "Unkraut zum Zupfen"), ("schnecke", 96, 96, "Schnecke (schaut nach rechts)"),
        ("taler", 64, 64, "Taler (Münze)"),
        ("igel", 192, 192, "Deko: Igel"), ("vogelhaus", 192, 192, "Deko: Vogelhaus"), ("frosch", 192, 192, "Deko: Teich mit Frosch"),
        ("apfelbaum", 192, 192, "Deko: Apfelbaum"), ("brunnen", 192, 192, "Deko: Brunnen"), ("regenbogen", 192, 192, "Deko: Regenbogen"),
        ("laden", 128, 128, "Laden (Einkaufswagen, letztes Feld)"), ("funkeln", 96, 96, "Funkeln über reifen Pflanzen"),   # finale Runde
    ], [("hintergrund", 1920, 1080, "Garten mit Zaun, Himmel oben – die Beete liegen unten in der Mitte (ca. 15–85 % Breite, 45–90 % Höhe)")]),
    "keks": ("Keks-Wache", [
        ("puster", 128, 128, "Helfer: Puster (bläst Krabbler weg)"), ("spritze", 128, 128, "Helfer: Wasserspritze"),
        ("sternwerfer", 128, 128, "Helfer: Sternwerfer"),
        ("wurf-puster", 48, 48, "Windstoß (fliegt)"), ("wurf-wasser", 48, 48, "Wassertropfen (fliegt)"), ("wurf-stern", 48, 48, "Stern (fliegt)"),
        ("ameise", 96, 96, "Ameise, läuft nach RECHTS"), ("kaefer", 96, 96, "Marienkäfer, läuft nach RECHTS"),
        ("huepfer", 96, 96, "Grashüpfer, nach RECHTS"), ("schnecke", 96, 96, "Schnecke, kriecht nach RECHTS"),
        ("waschbaer", 128, 128, "Waschbär (Ende jeder Karte), nach RECHTS"),
        ("keksdose", 128, 128, "Franzis Keksdose (Ziel des Wegs)"), ("keks", 48, 48, "Keks (Leben)"), ("bonbon", 48, 48, "Bonbon (Geld)"),
        ("boden-wiese", 64, 64, "Wiese, nahtlos kachelbar"), ("weg-wiese", 64, 64, "Sandweg, nahtlos"),
        ("boden-kueche", 64, 64, "Küchenfliesen, nahtlos"), ("weg-kueche", 64, 64, "Holzbrett-Weg, nahtlos"),
        ("boden-nacht", 64, 64, "Gras bei Nacht, nahtlos"), ("weg-nacht", 64, 64, "Kiesweg bei Nacht, nahtlos"),
        ("wolke", 64, 64, "Schreck-Wölkchen (über erschreckten Krabblern)"),                         # finale Runde
    ], []),
    "vier": ("Vier in einer Reihe", [
        ("stein-du", 128, 128, "Stein des Kindes (gelb)"), ("stein-tv", 128, 128, "Stein des Fernsehers / 2. Spieler (rot)"),
        ("loch", 128, 128, "ein Feld des Bretts: Rahmen mit rundem Loch (Mitte durchsichtig)"),
        ("zeiger", 128, 64, "Pfeil über der gewählten Spalte"), ("sieg", 128, 128, "Glanz um die vier Gewinnersteine"),
    ], [("hintergrund", 1920, 1080, "Tisch / Spielzimmer – das Brett steht in der Mitte")]),
    # Finale Runde (18.12.2026): Franzis Füttern ist jetzt das große Korb-Fangen mit Franzi
    "fuettern": ("Franzi: Füttern", [
        ("korb", 300, 194, "Korb, den Franzi vor dem Bauch hält"), ("apfel", 128, 128, "Apfel"), ("banane", 128, 128, "Banane"),
        ("karotte", 128, 128, "Karotte"), ("birne", 128, 128, "Birne"), ("brokkoli", 128, 128, "Brokkoli"), ("trauben", 128, 128, "Trauben"),
        ("erdbeere", 128, 128, "Erdbeere"), ("donut", 128, 128, "Donut (zu süß)"), ("pizza", 128, 128, "Pizza (zu fettig)"),
        ("eis", 128, 128, "Eis (zu süß)"), ("lolli", 128, 128, "Lolli (zu süß)"), ("socke", 128, 128, "Socke (nicht essbar)"),
        ("schuh", 128, 128, "Schuh (nicht essbar)"), ("stein", 128, 128, "Stein (nicht essbar)"), ("goldstern", 128, 128, "Goldstern (5 Punkte)"),
        ("herz", 128, 128, "Herz (Leben zurück)"), ("funkeln", 128, 128, "Funkeln beim Fangen"),
        ("treffer", 128, 128, "Zusammenstoß (Süßes oder Ungenießbares gefangen)"),                 # 8.1: aus Korb-Fangen
    ], [("hintergrund", 1280, 720, "Vorratskeller – unten (ca. 15 %) läuft Franzi mit dem Korb hin und her")]),
}


def schrift(groesse, fett=False):
    return ImageFont.truetype(SCHRIFT % ("-Bold" if fett else ""), groesse)


def umbrechen(zeichner, text, font, breite):
    zeilen, zeile = [], ""
    for wort in text.split():
        probe = (zeile + " " + wort).strip()
        if zeichner.textlength(probe, font=font) <= breite or not zeile:
            zeile = probe
        else:
            zeilen.append(zeile)
            zeile = wort
    return zeilen + ([zeile] if zeile else [])


def anordnen(teile):
    """Felder zeilenweise von links nach rechts; Rückgabe (felder, Gesamthöhe)."""
    felder, x, y, zeile_h = [], RAND, 120, 0
    for name, b, h, hinweis in teile:
        spalte = max(b, 300) + ABSTAND_X
        if x + max(b, 300) > BREITE - RAND:
            x, y, zeile_h = RAND, y + zeile_h + TEXT_H + 60, 0
        felder.append({"name": name, "x": x, "y": y, "b": b, "h": h, "hinweis": hinweis})
        x += spalte
        zeile_h = max(zeile_h, h)
    return felder, y + zeile_h + TEXT_H + 80


def karo(zeichner, x, y, b, h, schritt=16):
    for j in range(0, h, schritt):
        for i in range(0, b, schritt):
            if (i // schritt + j // schritt) % 2:
                zeichner.rectangle([x + i, y + j, min(x + i + schritt, x + b) - 1, min(y + j + schritt, y + h) - 1], fill=(228, 230, 240, 255))


def ecken(zeichner, x, y, b, h, laenge=12, abstand=6):
    for ex, ey, sx, sy in ((x, y, -1, -1), (x + b, y, 1, -1), (x, y + h, -1, 1), (x + b, y + h, 1, 1)):
        px, py = ex + sx * abstand, ey + sy * abstand
        zeichner.line([px, py, px - sx * laenge, py], fill=PINK, width=2)
        zeichner.line([px, py, px, py - sy * laenge], fill=PINK, width=2)


def bogen(spiel):
    titel, teile, gross = BOEGEN[spiel]
    felder, hoehe = anordnen(teile)
    beschr = Image.new("RGBA", (BREITE, hoehe), (244, 245, 250, 255))
    zeichnen = Image.new("RGBA", (BREITE, hoehe), (0, 0, 0, 0))
    d, z = ImageDraw.Draw(beschr), ImageDraw.Draw(zeichnen)
    d.text((RAND, 30), "%s – Zeichenbogen" % titel, font=schrift(44, True), fill=DUNKEL)
    for f in felder:
        x, y, b, h = f["x"], f["y"], f["b"], f["h"]
        karo(d, x, y, b, h)
        d.rectangle([x, y, x + b - 1, y + h - 1], outline=BLAU, width=2)
        d.line([x + b // 2, y + h - 12, x + b // 2, y + h - 2], fill=(230, 60, 90, 255), width=2)
        d.text((x, y + h + 10), f["name"], font=schrift(22, True), fill=DUNKEL)
        d.text((x, y + h + 38), "%d × %d px" % (b, h), font=schrift(16), fill=BLAU)
        for i, zeile in enumerate(umbrechen(d, f["hinweis"], schrift(16), max(b, 300) + ABSTAND_X - 30)):
            d.text((x, y + h + 62 + i * 20), zeile, font=schrift(16), fill=GRAU)
        ecken(z, x, y, b, h)
    d.text((RAND, hoehe - 50), "Durchsichtiger Hintergrund · rote Marke = Mitte unten (Standfläche) · ganze Datei als PNG abgeben: "
           "abgabe/spiele/%s-bogen.png" % spiel, font=schrift(16), fill=GRAU)
    os.makedirs(ZIEL, exist_ok=True)
    beschr.save(os.path.join(ZIEL, "%s-bogen-beschriftet.png" % spiel), optimize=True)
    zeichnen.save(os.path.join(ZIEL, "%s-bogen-zeichnen.png" % spiel), optimize=True)
    with open(os.path.join(ZIEL, "%s-felder.json" % spiel), "w", encoding="utf-8") as f:
        json.dump({"spiel": spiel, "groesse": [BREITE, hoehe], "felder": felder}, f, ensure_ascii=False, indent=1)
    for name, b, h, hinweis in gross:
        hinten = Image.new("RGBA", (b, h), (244, 245, 250, 255))
        g = ImageDraw.Draw(hinten)
        for i in range(0, b, b // 10):
            g.line([i, 0, i, h], fill=(220, 222, 235, 255), width=1)
        for j in range(0, h, h // 10):
            g.line([0, j, b, j], fill=(220, 222, 235, 255), width=1)
        g.rectangle([0, 0, b - 1, h - 1], outline=BLAU, width=3)
        g.text((40, 30), "%s – %s (%d × %d px)" % (titel, name, b, h), font=schrift(40, True), fill=DUNKEL)
        for i, zeile in enumerate(umbrechen(g, hinweis, schrift(26), b - 80)):
            g.text((40, 90 + i * 34), zeile, font=schrift(26), fill=GRAU)
        g.text((40, h - 60), "Raster = 10 %% · abgeben als abgabe/spiele/%s-%s.png (ohne Raster und Text)" % (spiel, name),
               font=schrift(22), fill=GRAU)
        hinten.save(os.path.join(ZIEL, "%s-%s-schablone.png" % (spiel, name)), optimize=True)
    return len(felder), len(gross)


def schneiden(spiel):
    """Abgegebenen Bogen in Einzelteile schneiden (Größe muss stimmen)."""
    with open(os.path.join(ZIEL, "%s-felder.json" % spiel), encoding="utf-8") as f:
        plan = json.load(f)
    quelle = os.path.join(ABGABE, "%s-bogen.png" % spiel)
    im = Image.open(quelle).convert("RGBA")
    if list(im.size) != plan["groesse"]:
        raise SystemExit("%s ist %d × %d, erwartet %d × %d" % (quelle, *im.size, *plan["groesse"]))
    ziel = os.path.join(ABGABE, spiel)
    os.makedirs(ziel, exist_ok=True)
    fertig = []
    for f in plan["felder"]:
        teil = im.crop((f["x"], f["y"], f["x"] + f["b"], f["y"] + f["h"]))
        if teil.getbbox() is None or teil.getchannel("A").getextrema()[1] == 0:
            continue                                                   # leer gelassen: bleibt wie bisher
        teil.save(os.path.join(ziel, f["name"] + ".png"), optimize=True)
        fertig.append(f["name"])
    return fertig


def main(argumente):
    if argumente[:1] == ["--schneiden"]:
        for spiel in argumente[1:]:
            print("%s: %s" % (spiel, ", ".join(schneiden(spiel)) or "nichts gezeichnet"))
        return
    for spiel in argumente or BOEGEN:
        if spiel not in BOEGEN:
            raise SystemExit("Unbekannt: %s (bekannt: %s)" % (spiel, ", ".join(BOEGEN)))
        teile, gross = bogen(spiel)
        print("%s: %d Teile, %d große Bilder -> %s" % (spiel, teile, gross, os.path.relpath(ZIEL, WURZEL)))


if __name__ == "__main__":
    main(sys.argv[1:])
