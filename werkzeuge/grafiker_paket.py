#!/usr/bin/env python3
"""Grafiker-Paket: alle Bilder von FernsehFranzi als ZIP, sortiert, mit Erklärung (LIESMICH.md) und Übersicht je Ordner.

Für einen Grafiker, der alles in einem einheitlichen Stil neu zeichnet. Die Dateinamen und Bildgrößen im Paket sind genau
die des Programms - fertige Bilder können 1:1 zurückgegeben werden (Spalte „Pfad im Programm“ in jeder LIESMICH.md).

Nicht im Paket: web/bilder/privat/ (nicht im Repo, Lizenzbilder), Fotos/Daten der Familie.
Aufruf:  .venv/bin/python werkzeuge/grafiker_paket.py      -> .local/grafiker/FernsehFranzi-Grafiken-<Datum>.zip
(Pillow aus der Entwicklungsumgebung.)
"""
import csv
import datetime
import io
import os
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(REPO, "web", "bilder")
LOKAL = os.path.join(REPO, ".local", "bilder", "schablonen")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import bilder as bilder_mod, franzi as franzi_mod  # noqa: E402

FARBEN = ("grau", "blau", "gruen", "lila", "orange", "gold")
KATALOG = {k[0]: k[2] for k in franzi_mod.KATALOG}
STIMMUNG = {"offen": "normal", "zu": "geschlossen (Schlaf)", "bogen": "Lachbögen (Freude)", "gross": "groß (Staunen)",
            "herz": "Herzchen (verliebt)", "dizzy": "Spiralen (schwindelig)", "muede": "halb zu (müde)", "sauer": "böse",
            "laecheln": "Lächeln", "lachen": "lacht offen", "klein": "kleiner Mund", "staunen": "„O“ (Staunen)",
            "grimmig": "grimmig", "zunge-raus": "Zunge raus"}

# ------------------------------------------------------------------ Texte
STIL = """# FernsehFranzi – Grafiken zum Neuzeichnen

Hallo! Dieses Paket enthält **alle Bilder** von FernsehFranzi, einer Kinder-Fernseh-Oberfläche (Raspberry Pi am
Fernseher, bedient mit Fernbedienung und Controller). Die Hauptfigur ist **Franzi**, ein kleiner Fernseher mit Gesicht,
Armen und Antennen. Ziel: **alles in einem einheitlichen Stil neu zeichnen.**

## Stil

- **Comic-Stil**, fröhlich, für Kinder (Zielgruppe ca. 6–10 Jahre).
- **Knallige, satte Farben.**
- **Schwarze Outlines** überall, einheitlich dick. Richtwert: etwa **6–8 px bei 512 × 512**, bei kleinen Bildern
  (32–128 px) entsprechend dünner, aber immer klar sichtbar. Innenlinien dünner als die Außenkontur.
- Einfache Formen, wenig Verläufe, klare Schatten (Cel-Shading) – der Fernseher zeigt die Bilder aus 2–3 m Entfernung.
- Alle Bilder sollen aussehen, als kämen sie aus **einem** Comic: gleiche Linienstärke, gleiche Lichtrichtung
  (Licht von **oben links**), gleiche Farbwelt.

## Technische Regeln (wichtig, sonst passt es im Programm nicht)

1. **Dateiname bleibt genau gleich** (klein, ohne Umlaute, mit Bindestrich). Jede LIESMICH.md nennt auch den
   „Pfad im Programm“ – dorthin kommt das Bild später.
2. **Bildgröße bleibt genau gleich** (steht in jeder Tabelle). Größer zeichnen ist ok (z. B. doppelt), dann bitte im
   gleichen Seitenverhältnis – wir verkleinern.
3. **Durchsichtig = PNG mit Alpha.** Steht „ja“ in der Spalte „durchsichtig“, ist alles außer dem Motiv transparent.
   Hintergründe/Räume/Postkarten sind randlos voll (JPG oder PNG ohne Transparenz).
4. **Lage im Bild beibehalten.** Viele Teile werden übereinandergelegt (Franzi besteht aus Körper, Armen, Augen, Mund,
   Antennen …). Darum bitte jedes neue Bild **genau an die Stelle** des alten zeichnen – am besten das alte Bild als
   unterste Ebene einblenden und darüber zeichnen. Die Schablonen in `00-Schablonen` helfen dabei.
5. **Nichts Wichtiges an den Rand** von Hintergründen – der Fernseher schneidet je nach Gerät etwas ab.
6. Dateien bitte nicht größer als nötig (PNG gern optimiert, JPG Qualität ~85).

## Aufbau des Pakets

Jeder Ordner hat eine **LIESMICH.md** (was, wo es erscheint, Größe, Transparenz) und eine **UEBERSICHT.png**
(alle Bilder des Ordners auf einen Blick). `ALLE-BILDER.csv` listet alles in einer Tabelle.

| Ordner | Inhalt |
|---|---|
| 00-Schablonen | Hilfsbilder zum Ausrichten, Zeichenbögen der Spiele, ganze Bildschirme |
| 01-Franzi | die Figur – aus Ebenen zusammengesetzt, in 6 Farben |
| 02-Franzi-gross | Arme und Beine der „gewachsenen“ Franzi |
| 03-Raeume | Franzis Zimmer (Hintergründe) |
| 04-Gegenstaende | Möbel, Spielzeug, Deko für die Zimmer |
| 05-Postkarten | Postkarten von Franzis Reisen und Briefmarken |
| 06-Startseite-Hintergruende | Hintergründe der Startseite (Themes, Tag und Nacht) |
| 07-Spiele | Grafiken jedes Spiels, je Spiel ein Ordner |

**Reihenfolge-Vorschlag:** zuerst `01-Franzi` (sie ist überall zu sehen), dann `03-Raeume` und `04-Gegenstaende`,
dann die Spiele.

Fertige Bilder bitte in **derselben Ordnerstruktur** zurückgeben.
"""

ORDNER_TEXT = {
    "01-Franzi": """Franzi ist **aus Ebenen zusammengesetzt**, alle **512 × 512**, durchsichtig, exakt übereinander:

1. Arme (hinter dem Körper) – `arm-<seite>-<oben|unten>-<farbe>.png`
2. Körper – `koerper-<farbe>.png` (der Fernseher mit Bildschirm, Füßchen)
3. Antennen – `antenne-<gruen|rot>-<a|b>-<farbe>.png` (zwei Antennen a/b, Lämpchen grün = alles gut, rot = braucht was;
   im Programm blinken sie abwechselnd)
4. Augen – `augen-<stimmung>.png` (für alle Farben gleich, sitzen im Bildschirm)
5. Mund – `mund-<stimmung>.png`
6. Kleidung/Extras – `kleid-*.png` (Hüte, Brillen, Schleife … sitzen auf derselben Schablone; oben über dem Kopf ist
   Platz für Hüte)
7. Gitarre – `gitarre-*.png` (Franzi spielt Gitarre: Grundhaltung `fest`, Anschlag `ab`/`auf`, Griff `bund-1..4`)

**Farben:** Körper, Arme und Antennen gibt es in 6 Farben: grau (Standard), blau, grün, lila, orange, gold.
Bitte alle 6 Farbvarianten liefern – oder nur **grau** plus eine kurze Notiz, dann färben wir selbst um.
Augen und Mund sind für alle Farben gleich.

**Tipp:** `00-Schablonen/franzi-schablone-zeichnen.png` als unterste Ebene; `ZUSAMMENGESETZT-froh.png` zeigt, wie die
Ebenen zusammen aussehen.""",
    "02-Franzi-gross": """Die „gewachsene“ Franzi (ab Level 20/25) hat lange Arme und Beine. Kopf/Körper, Augen, Mund und Antennen kommen
aus `01-Franzi`. Hier liegen nur die Gliedmaßen als **einzelne Teile** (Oberarm, Unterarm, Hand, Oberschenkel,
Unterschenkel, Fuß – je links/rechts). Das Programm bewegt sie (Gelenke an den Enden der Teile).
Größe der Teile bitte beibehalten; Gelenkpunkte liegen an den schmalen Enden.
Schablone: `00-Schablonen/franzi-schablone-V2*.png` (512 × 815).""",
    "03-Raeume": """Franzis Zimmer, **1600 × 1320**, randlos (keine Transparenz). **Ohne Franzi und ohne Möbel** – die setzt das
Programm drauf. Der Boden beginnt etwa bei **zwei Dritteln der Höhe** (dort stehen Möbel und Franzi). Wichtiges eher
unten und mittig, oben einfach Wand weiterzeichnen (der Fernseher schneidet oben/seitlich etwas ab). Nachts dunkelt
das Programm den Raum selbst ab. Schablone: `00-Schablonen/raum-schablone-*.png`.""",
    "04-Gegenstaende": """Möbel, Spielzeug und Deko, die das Kind für Franzis Zimmer kauft. Meist **512 × 512**, durchsichtig,
**der Gegenstand steht unten auf der Bildkante** (dort ist im Zimmer der Boden). Wandsachen (Bild, Girlande, Gitarre an
der Wand) hängen oben. Varianten wie `-schlaf`, `-aus`, `-1..4` sind Zustände (z. B. Bett mit schlafender Franzi,
Lampe aus, Hochbeet wächst in 4 Stufen). Schablone: `00-Schablonen/gegenstand-schablone-*.png`.""",
    "05-Postkarten": """Franzi verschickt Postkarten von ihren Reisen. Vorderseiten **900 × 600** (3:2), randlos, ein Urlaubsort je Karte.
`rueckseite.png` ist die Rückseite für alle Karten (Text und Adresse schreibt das Programm darauf – Linien/Feld frei
lassen, siehe Schablone). `marke-1/2.png` sind Briefmarken (klein, durchsichtig, gezackter Rand).""",
    "06-Startseite-Hintergruende": """Hintergründe der Startseite (Themes), **1920 × 1080**, randlos. Einige gibt es als Tag- und Nachtbild
(`-nacht`). Über dem Bild liegen Uhr, Begrüßung, Franzi und Kacheln – die Mitte und unten nicht zu unruhig zeichnen,
etwas dunkler ist besser lesbar. Schablone: `00-Schablonen/hintergrund-schablone-*.png`.""",
    "00-Schablonen": """Hilfsbilder – **nicht neu zeichnen**, nur zum Ausrichten:

- `*-schablone-beschriftet.png` – zum Ansehen: wo liegt was (Kopf, Augenlinie, Boden, freie Bereiche).
- `*-schablone-zeichnen.png` – als unterste Ebene im Zeichenprogramm (beim Speichern ausblenden).
- `jetzt-franzi-*.png` – so sieht Franzi heute aus.
- `*.kra` – Krita-Dateien der Schablonen.
- `spiele/` – Zeichenbögen der Spiele: alle Teile eines Spiels auf einem Bogen (beschriftet + zum Zeichnen), die
  `*-felder.json` sagen dem Programm, wo jedes Teil auf dem Bogen liegt. Man kann ein Spiel **entweder** auf dem Bogen
  **oder** als einzelne Dateien (07-Spiele) zeichnen.
- `bildschirme/` – ganze Bildschirme (Gute Nacht, Nachtruhe, Aufwachen, Pause, Sperre, Schoner, Wecker, Startseite):
  `*-so-sieht-es-aus.png` (heute), `*-schablone-beschriftet.png` (farbige Kästen = dort legt das Programm Uhr, Text,
  Knöpfe, Franzi darüber), `*-schablone-zeichnen.png`. Neue Bildschirme: **1920 × 1080**; bei „Aufwachen“ den Himmel
  durchsichtig lassen (das Programm färbt ihn).""",
    "07-Spiele": """Grafiken aller Spiele, je Spiel ein Ordner. Die Tabelle nennt bei jedem Bild Größe und Transparenz.
**Platzhalter:** Bilder in Unterordnern `platzhalter/` sind heute nur aus Emojis erzeugte Vorlagen – das Spiel braucht
dort neue Zeichnungen. Kacheln/Texturen (z. B. bei „Franzi hüpft“) müssen **nahtlos** aneinander passen.
Bildstreifen (mehrere Bilder nebeneinander) sind Animationen.""",
}
DINGE_TEXT = {"deko-wanne": "Badewanne (Deko im Badezimmer)", "deko-spiegel": "Spiegel (Deko im Badezimmer)",
              "deko-seife": "Seife (Deko im Badezimmer)", "deko-tannenbaum": "Tannenbaum (Weihnachten, Deko)",
              "deko-adventskranz": "Adventskranz (Advent, Deko)", "deko-thermometer": "Thermometer (Deko, z. B. Doktor)",
              "deko-teekanne": "Teekanne (Deko in der Küche)", "deko-apfel": "Apfel (Franzi füttern, Pflege)",
              "fisch-blau": "Fisch blau – schwimmt im Aquarium (animiert)", "fisch-gruen": "Fisch grün – schwimmt im Aquarium (animiert)",
              "fisch-orange": "Fisch orange – schwimmt im Aquarium (animiert)"}
SPIEL_NAMEN = {"bass": "Bass-Spiele", "bass-ampel": "Bass – Enten-Ampel", "bass-frosch": "Bass – Hüpf-Frosch",
               "bass-huhn": "Bass – Hühner-Hof", "bass-zauber": "Bass – Zauberin", "franzi": "Franzi – Doktor und Tricks",
               "fuettern": "Franzi füttern", "huepfen": "Franzi hüpft (Jump'n'Run)", "labyrinth": "Labyrinth",
               "memory": "Memory", "murmel": "Murmel-Labyrinth", "rennen": "RC-Wettrennen",
               "garten": "Franzis Garten", "keks": "Keks-Wache", "vier": "Vier in einer Reihe"}


# ------------------------------------------------------------------ Helfer
def info(pfad):
    with Image.open(pfad) as im:
        alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
        if alpha and im.mode != "P":
            alpha = im.getchannel("A").getextrema()[0] < 255
        return im.size, alpha


def beschreibung(rel):
    """Text für eine Datei (Pfad relativ zu web/bilder)."""
    name = os.path.splitext(os.path.basename(rel))[0]
    platz = bilder_mod.BILDPLAETZE.get(rel) or bilder_mod.BILDPLAETZE.get(rel.replace("vorgaben/", "", 1))
    if platz:
        return platz[0]
    teile = name.split("-")
    if rel.startswith("franzi/"):
        if teile[-1] in FARBEN:
            farbe = teile[-1]
            if teile[0] == "koerper":
                return "Körper (Farbe %s)" % farbe
            if teile[0] == "arm":
                return "Arm %s, %s (Farbe %s)" % (teile[1], "erhoben" if teile[2] == "oben" else "hängt", farbe)
            if teile[0] == "antenne":
                return "Antenne %s, Lämpchen %s (Farbe %s)" % (teile[2].upper(), teile[1], farbe)
        if teile[0] == "kleid":
            return "Extra: %s" % KATALOG.get(name, name[6:].capitalize())
        if teile[0] == "gitarre":
            return {"fest": "Gitarre – Grundhaltung", "ab": "Gitarre – Anschlag nach unten", "auf": "Gitarre – Anschlag nach oben"}.get(
                "-".join(teile[1:]), "Gitarre – Griff Bund %s" % teile[-1])
        if name == "versteck":
            return "Franzi versteckt sich (Pst!-Spiel, Telegram-Bild)"
    if rel.startswith("franzi-v2/"):
        teil = {"oberarm": "Oberarm", "unterarm": "Unterarm", "hand": "Hand", "oberschenkel": "Oberschenkel",
                "unterschenkel": "Unterschenkel", "fuss": "Fuß"}[teile[0]]
        return "%s %s" % (teil, teile[1])
    if rel.startswith("dinge/") and name in DINGE_TEXT:
        return DINGE_TEXT[name]
    if rel.startswith("dinge/"):
        stamm = name
        for ende in ("-schlaf", "-aus", "-1", "-2", "-3", "-4"):
            if name.endswith(ende):
                stamm = name[: -len(ende)]
        text = KATALOG.get(stamm) or KATALOG.get(name) or name.replace("-", " ").capitalize()
        zusatz = {"-schlaf": " (mit schlafender Franzi)", "-aus": " (aus)", "-1": " (Stufe 1)", "-2": " (Stufe 2)",
                  "-3": " (Stufe 3)", "-4": " (Stufe 4)"}
        return text + next((z for e, z in zusatz.items() if name.endswith(e)), "")
    if rel.startswith("themes/"):
        return "Startseite „%s“%s" % (name.replace("-nacht", "").capitalize(), " – Nacht" if name.endswith("-nacht") else " – Tag")
    if rel.startswith("huepfen-vorlage"):
        return "Farbcode-Vorlage für eigene Hüpf-Level (nicht neu zeichnen)"
    return name.replace("-", " ")


def uebersicht(dateien, titel):
    """Kontaktbogen: Vorschaubilder mit Dateinamen, Karomuster hinter durchsichtigen Bildern."""
    zelle, spalten = 200, 6
    zeilen = (len(dateien) + spalten - 1) // spalten
    bogen = Image.new("RGB", (spalten * zelle, 60 + zeilen * (zelle + 30)), "white")
    z = ImageDraw.Draw(bogen)
    try:
        schrift = ImageFont.truetype("DejaVuSans.ttf", 13)
        gross = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
    except OSError:
        schrift = gross = ImageFont.load_default()
    z.text((12, 16), titel, fill="black", font=gross)
    karo = Image.new("RGB", (zelle - 16, zelle - 16), "white")
    kd = ImageDraw.Draw(karo)
    for y in range(0, zelle, 12):
        for x in range(0, zelle, 12):
            if (x // 12 + y // 12) % 2:
                kd.rectangle([x, y, x + 11, y + 11], fill=(225, 225, 225))
    for i, (pfad, name) in enumerate(dateien):
        x, y = (i % spalten) * zelle, 60 + (i // spalten) * (zelle + 30)
        bogen.paste(karo, (x + 8, y + 8))
        try:
            with Image.open(pfad) as im:
                im = im.convert("RGBA")
                im.thumbnail((zelle - 16, zelle - 16))
                bogen.paste(im, (x + 8 + (zelle - 16 - im.width) // 2, y + 8 + (zelle - 16 - im.height) // 2), im)
        except OSError:
            pass
        kurz = name if len(name) <= 28 else name[:26] + "…"
        z.text((x + 8, y + zelle - 4), kurz, fill="black", font=schrift)
    puffer = io.BytesIO()
    bogen.save(puffer, "PNG", optimize=True)
    return puffer.getvalue()


def liesmich(titel, text, zeilen):
    aus = ["# %s" % titel, "", text, ""]
    if zeilen:
        aus += ["| Datei | Größe (px) | durchsichtig | Was / wo | Pfad im Programm |", "|---|---|---|---|---|"]
        for z in zeilen:
            aus.append("| `%s` | %s | %s | %s | `%s` |" % (z["datei"], z["groesse"], z["alpha"], z["was"], z["pfad"]))
    return "\n".join(aus) + "\n"


# ------------------------------------------------------------------ Zusammenstellen
def ordner_plan():
    """{Zielordner: [(Quelle, Pfad im Programm)]}"""
    plan = {}

    def dazu(ziel, quelle, programm):
        plan.setdefault(ziel, []).append((quelle, programm))

    for wurzel, _, dateien in os.walk(WEB):
        rel_ordner = os.path.relpath(wurzel, WEB)
        if rel_ordner.split(os.sep)[0] in ("privat", "schablonen"):
            continue
        for d in sorted(dateien):
            if not d.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                continue
            rel = os.path.normpath(os.path.join(rel_ordner, d)).replace(os.sep, "/")
            programm = "web/bilder/" + rel
            teil = rel.split("/")
            q = os.path.join(wurzel, d)
            if teil[0] == "franzi":
                n = d.split("-")[0]
                unter = {"koerper": "koerper", "arm": "arme", "antenne": "antennen", "augen": "augen", "mund": "muender",
                         "kleid": "kleidung", "gitarre": "gitarre"}.get(n, "sonstiges")
                dazu("01-Franzi/" + unter, q, programm)
            elif teil[0] == "franzi-v2":
                dazu("02-Franzi-gross", q, programm)
            elif teil[0] == "raeume":
                dazu("03-Raeume", q, programm)
            elif teil[0] == "dinge":
                dazu("04-Gegenstaende", q, programm)
            elif teil[0] == "postkarten":
                dazu("05-Postkarten", q, programm)
            elif teil[0] == "themes":
                dazu("06-Startseite-Hintergruende", q, programm)
            elif teil[0] == "spiele":
                dazu("07-Spiele/%s" % teil[1], q, programm)
            elif teil[0] == "vorgaben":
                dazu("07-Spiele/%s/platzhalter" % teil[2], q, "web/bilder/" + rel[len("vorgaben/"):])
            elif rel.startswith("huepfen-vorlage"):
                dazu("07-Spiele/huepfen", q, programm)
    return plan


def franzi_zusammen():
    bild = Image.new("RGBA", (512, 512))
    for name in ("arm-rechts-unten-grau", "arm-links-unten-grau", "koerper-grau", "antenne-gruen-a-grau",
                 "antenne-gruen-b-grau", "augen-offen", "mund-laecheln"):
        bild.alpha_composite(Image.open(os.path.join(WEB, "franzi", name + ".png")).convert("RGBA"))
    p = io.BytesIO()
    bild.save(p, "PNG")
    return p.getvalue()


def main():
    datum = datetime.date.today().isoformat()
    ziel = os.path.join(REPO, ".local", "grafiker")
    os.makedirs(ziel, exist_ok=True)
    zip_pfad = os.path.join(ziel, "FernsehFranzi-Grafiken-%s.zip" % datum)
    plan = ordner_plan()
    alle = []
    with zipfile.ZipFile(zip_pfad, "w", zipfile.ZIP_DEFLATED) as z:
        wurzel = "FernsehFranzi-Grafiken/"
        z.writestr(wurzel + "LIESMICH.md", STIL)
        # 00-Schablonen (aus .local, sonst web/bilder/schablonen)
        quelle = LOKAL if os.path.isdir(LOKAL) else os.path.join(WEB, "schablonen")
        anzahl = 0
        for w, _, dateien in os.walk(quelle):
            for d in sorted(dateien):
                if d.endswith((".png", ".kra", ".json")):
                    rel = os.path.relpath(os.path.join(w, d), quelle).replace(os.sep, "/")
                    z.write(os.path.join(w, d), wurzel + "00-Schablonen/" + rel)
                    anzahl += 1
        z.writestr(wurzel + "00-Schablonen/LIESMICH.md", "# 00-Schablonen\n\n" + ORDNER_TEXT["00-Schablonen"] + "\n")
        z.writestr(wurzel + "01-Franzi/ZUSAMMENGESETZT-froh.png", franzi_zusammen())
        # Bildordner
        for ordner in sorted(plan):
            zeilen, vorschau = [], []
            for q, programm in plan[ordner]:
                (b, h), alpha = info(q)
                d = os.path.basename(q)
                rel = programm[len("web/bilder/"):]
                zeile = {"ordner": ordner, "datei": d, "groesse": "%d × %d" % (b, h), "alpha": "ja" if alpha else "nein",
                         "was": beschreibung(("vorgaben/" + rel) if "/platzhalter" in ordner else rel), "pfad": programm}
                if rel in bilder_mod.EMPFOHLEN:
                    eb, eh = bilder_mod.EMPFOHLEN[rel]
                    if (eb, eh) != (b, h):
                        zeile["was"] += " – empfohlen %d × %d" % (eb, eh)
                if "/platzhalter" in ordner:
                    zeile["was"] += " (Platzhalter, bitte neu zeichnen)"
                zeilen.append(zeile)
                alle.append(zeile)
                vorschau.append((q, d))
                z.write(q, wurzel + ordner + "/" + d)
            haupt = ordner.split("/")[0]
            if haupt == "07-Spiele":
                spiel = ordner.split("/")[1]
                titel = "Spiel: " + SPIEL_NAMEN.get(spiel, spiel) + (" – Platzhalter" if ordner.endswith("platzhalter") else "")
                text = ("Diese Bilder sind heute nur Platzhalter aus Emojis – das Spiel braucht hier neue Zeichnungen. "
                        "Größe = empfohlene Größe.") if ordner.endswith("platzhalter") else ORDNER_TEXT["07-Spiele"]
            elif haupt == "01-Franzi":
                titel, text = "Franzi – " + ordner.split("/")[1], ORDNER_TEXT["01-Franzi"]
            else:
                titel, text = haupt, ORDNER_TEXT.get(haupt, "")
            z.writestr(wurzel + ordner + "/LIESMICH.md", liesmich(titel, text, zeilen))
            z.writestr(wurzel + ordner + "/UEBERSICHT.png", uebersicht(vorschau, titel))
        # Spiele, die bisher nur Platzhalter haben: Erklärung auch im Spiel-Ordner selbst
        for spiel in sorted({o.split("/")[1] for o in plan if o.startswith("07-Spiele/")}):
            if "07-Spiele/" + spiel not in plan:
                z.writestr(wurzel + "07-Spiele/%s/LIESMICH.md" % spiel,
                           "# Spiel: %s\n\nFür dieses Spiel gibt es noch keine gezeichneten Bilder – das Spiel malt heute selbst oder "
                           "nimmt Emojis. Im Unterordner `platzhalter/` liegt je Bild eine Vorlage in der empfohlenen Größe, "
                           "dazu die LIESMICH mit allen Teilen. Bitte jedes Teil neu zeichnen (gleicher Dateiname, gleiche Größe). "
                           "Alternativ alle Teile auf dem Zeichenbogen `00-Schablonen/spiele/%s-bogen-zeichnen.png`.\n"
                           % (SPIEL_NAMEN.get(spiel, spiel), spiel))
        for unter, text in (("spiele", "# Zeichenbögen der Spiele\n\nJe Spiel: `<spiel>-bogen-beschriftet.png` (welches Teil wohin), "
                             "`<spiel>-bogen-zeichnen.png` (zum Draufzeichnen), Hintergrund-/Himmel-Schablonen und `<spiel>-felder.json` "
                             "(technische Lage der Felder, nicht ändern). Einen ausgefüllten Bogen schneiden wir selbst in Einzelbilder.\n"),
                            ("bildschirme", "# Ganze Bildschirme\n\nJe Bildschirm: `*-so-sieht-es-aus.png` (heute), "
                             "`*-schablone-beschriftet.png` (farbige Kästen: dort legt das Programm Uhr, Text, Knöpfe, Franzi darüber – "
                             "dort ruhig zeichnen) und `*-schablone-zeichnen.png` (durchsichtig, Eckmarken). Neue Bildschirme: "
                             "**1920 × 1080**, abgeben als `<name>.png`. Bei „Aufwachen“ den Himmel durchsichtig lassen – das Programm "
                             "färbt ihn und lässt die Sonne aufgehen. `felder.json` ist technisch, nicht ändern.\n")):
            z.writestr(wurzel + "00-Schablonen/%s/LIESMICH.md" % unter, text)
        for haupt in ("01-Franzi", "07-Spiele"):
            unter = sorted({o.split("/")[1] for o in plan if o.startswith(haupt + "/")})
            z.writestr(wurzel + haupt + "/LIESMICH.md", "# %s\n\n%s\n\nUnterordner: %s\n" % (haupt, ORDNER_TEXT[haupt], ", ".join(unter)))
        puffer = io.StringIO()
        w = csv.DictWriter(puffer, fieldnames=["ordner", "datei", "groesse", "alpha", "was", "pfad"], delimiter=";")
        w.writeheader()
        w.writerows(alle)
        z.writestr(wurzel + "ALLE-BILDER.csv", "\ufeff" + puffer.getvalue())
    print("%s – %d Bilder, %d Schablonen, %.1f MB" % (os.path.relpath(zip_pfad, REPO), len(alle), anzahl,
                                                      os.path.getsize(zip_pfad) / 1e6))


if __name__ == "__main__":
    main()
