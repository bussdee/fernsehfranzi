"""8.0.173: Bass-Abenteuer - Lernstand, Missionen und Fähigkeiten (Datei ``bass_lernen.json`` im Datenordner).

Die Missionen stehen nur hier (eine Quelle). Die Seite bekommt sie mit ``stand()`` und spielt sie ab; das Ergebnis
prüft der Server selbst: nur bekannte, freigeschaltete Missionen, nur deren Fähigkeiten, Zahlen in festen Grenzen.
Übungszeit und Sticker bleiben in ``familie.py`` (Bass-Tagebuch); hier steht, *was* schon gelernt ist.

Schema (Version 1):
    {"version": 1,
     "faehigkeiten": {"saite_e": {"versuche": 12, "treffer": 10, "runden": 3, "zuletzt": "2026-12-11"}, ...},
     "missionen": {"saite-e": {"abschluesse": 1, "zuletzt": "2026-12-11", "beste": 1.0, "punkte_tag": "2026-12-11"}},
     "punkte": 20,
     "mikro": {"grund": 0.004, "anschlag": 0.08, "zeit": "2026-12-11T17:00"}}
"""
import logging
import math
import os

from . import bass_linien, daten

log = logging.getLogger("fernsehfranzi.bass")

DATEI = "bass_lernen.json"
VERSION = 2                     # 2 (8.0.179): Lernstand aus dem Test am Fernseher einmal zurückgesetzt

# Eine Fähigkeit gilt als gelernt: genug Treffer, aus mindestens zwei Runden, und meistens richtig (Doc 9.5, vorläufig)
REGEL = {"treffer": 5, "runden": 2, "quote": 0.6}
GRUND_MIN = 0.00002                    # Einmessen: darunter liefert das Mikro nur Nullen (läuft noch an)

REGIONEN = [
    {"id": "instrument", "name": "Der Instrumenten-Start", "symbol": "🎸"},
    {"id": "saiten", "name": "Die Saiten-Werkstatt", "symbol": "🧰"},
    {"id": "rhythmus", "name": "Das Rhythmus-Studio", "symbol": "🥁"},
    {"id": "takt", "name": "Die Takt-Schule", "symbol": "⏱️"},                                 # 9.1
    {"id": "griffbrett", "name": "Der Griffbrett-Dschungel", "symbol": "🌴"},                  # 8.0.178
    {"id": "basslinien", "name": "Die Basslinien-Arena", "symbol": "🏟️"},                    # 8.0.183
    {"id": "groove", "name": "Der Groove-Keller", "symbol": "🕺"},                             # 9.1: mit Schlagzeug
    {"id": "stile", "name": "Die Musik-Weltreise", "symbol": "🌍"},                            # 9.1: Rock, Reggae, Blues …
    {"id": "klassik", "name": "Die Konzerthalle", "symbol": "🎻"},                             # 10.0: berühmte Melodien
    {"id": "solo", "name": "Das Solo-Dach", "symbol": "🎆"},                                   # 10.0: Läufe, Füller, eigene Soli
]

FAEHIGKEITEN = {
    "instrument": "Den Bass kennen",
    "saite_e": "Leere E-Saite", "saite_a": "Leere A-Saite", "saite_d": "Leere D-Saite", "saite_g": "Leere G-Saite",
    "saiten_erkennen": "Alle Saiten erkennen",
    "gleichmaessig": "Gleichmäßig anschlagen", "pausen": "Pausen", "viertel": "Viertelnoten", "rhythmus_folge": "Rhythmus-Folgen",
    "griff_e": "Greifen auf der E-Saite", "griff_a": "Greifen auf der A-Saite", "tonleiter": "Erste Ton-Treppe",   # 8.0.178
    "linie_lernen": "Basslinien lernen", "linie_takt": "Basslinien im Takt",                                      # 8.0.183
    "griff_d": "Greifen auf der D-Saite", "saiten_wechsel": "Saiten wechseln", "tempo": "Schneller spielen",    # 8.0.256
    "puls": "Den Puls halten", "achtel": "Achtelnoten", "groove": "Mit dem Schlagzeug spielen", "sprung": "Quinten und Oktaven",
    "stile": "Musikstile spielen", "melodie": "Berühmte Melodien", "solo": "Soli und Füller",                                                                               # 9.1
}

# typ: kennenlernen (irgendein Ton) · ton (Saiten der Reihe nach) · mix (zufällige Reihenfolge) · rhythmus (Muster zum Metronom)
#      · griff (8.0.178: gegriffene Töne der Reihe nach; "griffe" sagt je Ton Saite und Bund).
# Die Erkennung vergleicht nur den Tonnamen (die Oktave ist über das Mikro unsicher). Gegriffene Ziele heißen deshalb
# nie wie eine leere Saite (F, H, C) - sonst zählte die leere Saite als richtig gegriffen.
GRIFFE = {"E": ["E", 0], "A": ["A", 0], "D": ["D", 0], "G": ["G", 0],          # leere Saiten (Bund 0)
          "F": ["E", 1], "F#": ["E", 2], "H": ["A", 2], "C": ["A", 3],
          "A#": ["A", 1], "D#": ["D", 1]}                                  # 8.0.256
MISSIONEN = [
    {"id": "willkommen", "titel": "Willkommen am Bass", "region": "instrument", "typ": "kennenlernen", "voraus": [],
     "faehigkeiten": ["instrument"], "ziele": ["*"], "punkte": 10, "sticker": "bass-erste-saite",
     "franzi": "Hallo! Heute lernen wir deinen Bass kennen."},
    {"id": "saite-e", "titel": "Die E-Saite", "region": "saiten", "typ": "ton", "voraus": ["willkommen"],
     "faehigkeiten": [], "ziele": ["E", "E", "E"], "punkte": 20,
     "franzi": "Die dickste Saite ist die E-Saite. Sie klingt ganz tief!"},
    {"id": "saite-a", "titel": "Die A-Saite", "region": "saiten", "typ": "ton", "voraus": ["saite-e"],
     "faehigkeiten": [], "ziele": ["A", "A", "A"], "punkte": 20,
     "franzi": "Gleich neben der E-Saite wohnt die A-Saite."},
    {"id": "saite-dg", "titel": "Die D- und G-Saite", "region": "saiten", "typ": "ton", "voraus": ["saite-a"],
     "faehigkeiten": [], "ziele": ["D", "D", "G", "G"], "punkte": 20,
     "franzi": "Jetzt die zwei dünnen Saiten: D und G. Sie klingen heller."},
    {"id": "saiten-mix", "titel": "Saiten-Mix", "region": "saiten", "typ": "mix", "voraus": ["saite-dg"],
     "faehigkeiten": ["saiten_erkennen"], "ziele": ["E", "A", "D", "G", "E", "A", "D", "G"], "punkte": 30,
     "sticker": "bass-saiten", "franzi": "Jetzt mische ich! Ich sage dir die Saite, du spielst sie."},
    {"id": "takt-1", "titel": "Im Takt", "region": "rhythmus", "typ": "rhythmus", "voraus": ["saiten-mix"],
     "faehigkeiten": ["gleichmaessig"], "tempo": 60, "muster": "xxxx" * 2, "ziel": "*", "punkte": 20, "sticker": "bass-im-takt",
     "franzi": "Hör auf den Klick: Bei jedem Klick zupfst du eine Saite."},
    {"id": "takt-2", "titel": "Jeder zweite Schlag", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-1"],
     "faehigkeiten": ["pausen"], "tempo": 60, "muster": "x.x." * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt nur bei 1 und 3 zupfen. Bei 2 und 4 machst du Pause."},
    {"id": "takt-3", "titel": "Viertel auf der E-Saite", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-2"],
     "faehigkeiten": ["viertel", "saite_e"], "tempo": 70, "muster": "xxxx" * 2, "ziel": "E", "punkte": 20,
     "franzi": "Jetzt im Takt – und immer die E-Saite!"},
    {"id": "takt-4", "titel": "Kleine Rhythmus-Folge", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-3"],
     "faehigkeiten": ["rhythmus_folge"], "tempo": 70, "muster": "xx.x" * 2, "ziel": "*", "punkte": 30, "sticker": "bass-rhythmus-profi",
     "franzi": "Ein richtiges Muster: zupf, zupf, Pause, zupf!"},
]
MISSIONEN += [                                                                   # 8.0.178: Griffbrett-Dschungel
    {"id": "bund-f", "titel": "Der erste Bund", "region": "griffbrett", "typ": "griff", "voraus": ["saiten-mix"],
     "faehigkeiten": ["griff_e"], "ziele": ["F", "F", "F"], "punkte": 20,
     "franzi": "Jetzt drückst du eine Saite mit dem Finger herunter. Dann klingt sie ein bisschen höher!"},
    {"id": "bund-h", "titel": "Zwei Bünde auf der A-Saite", "region": "griffbrett", "typ": "griff", "voraus": ["bund-f"],
     "faehigkeiten": ["griff_a"], "ziele": ["H", "H", "H"], "punkte": 20,
     "franzi": "Auf der A-Saite rutschen wir zum zweiten Bund."},
    {"id": "bund-c", "titel": "Der dritte Bund", "region": "griffbrett", "typ": "griff", "voraus": ["bund-h"],
     "faehigkeiten": ["griff_a"], "ziele": ["C", "C", "C"], "punkte": 20,
     "franzi": "Noch einen Bund weiter – dann klingt ein C!"},
    {"id": "treppe-a", "titel": "Die Ton-Treppe", "region": "griffbrett", "typ": "griff", "voraus": ["bund-c"],
     "faehigkeiten": ["tonleiter"], "ziele": ["A", "H", "C", "H", "A"], "punkte": 30, "sticker": "bass-griffbrett",
     "franzi": "Hoch und wieder runter: A, H, C, H, A – deine erste Ton-Treppe!"},
]
MISSIONEN += [                                                                   # 8.0.183: Basslinien-Arena
    # Erst die Linie langsam Ton für Ton („griff“), dann dieselbe Linie zum Metronom („rhythmus“ mit einem Ton je Schlag:
    # toene steht Zeichen für Zeichen unter muster, "-" in den Pausen). Eigene kurze Muster, keine fremden Lieder.
    {"id": "linie-1", "titel": "Die Hüpf-Linie", "region": "basslinien", "typ": "griff", "voraus": ["treppe-a", "takt-3"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["E", "E", "A", "A"], "punkte": 20,
     "franzi": "Eine Basslinie ist wie ein kleines Lied für den Bass. Erst lernen wir die Töne!"},
    {"id": "linie-1-takt", "titel": "Die Hüpf-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-1"],
     "faehigkeiten": ["linie_takt"], "tempo": 60, "muster": "xxxx" * 2, "toene": ["E", "E", "A", "A"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt spielen wir die Hüpf-Linie mit dem Metronom – wie in einer richtigen Band!"},
    {"id": "linie-2", "titel": "Die Treppen-Linie", "region": "basslinien", "typ": "griff", "voraus": ["linie-1-takt"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["A", "H", "C", "H"], "punkte": 20,
     "franzi": "Rauf und runter auf der A-Saite – das kennst du schon von der Ton-Treppe!"},
    {"id": "linie-2-takt", "titel": "Die Treppen-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-2"],
     "faehigkeiten": ["linie_takt"], "tempo": 60, "muster": "xxxx" * 2, "toene": ["A", "H", "C", "H"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Die Treppen-Linie im Takt. Hör auf den Klick!"},
    {"id": "linie-3", "titel": "Die Band-Linie", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-2-takt"],
     "faehigkeiten": ["linie_takt"], "tempo": 66, "muster": "xx.x" * 2, "toene": ["E", "F#", "-", "A", "E", "F#", "-", "H"],
     "ziel": "*", "punkte": 30, "sticker": "bass-basslinie",
     "franzi": "Deine erste Band-Linie: zwei Töne, Pause, ein Ton. Das klingt schon richtig nach Rock!"},
]
MISSIONEN += [                                                                   # 8.0.256: mehr Inhalte (Wunsch Sebastian 17.12.)
    # Rhythmus-Studio: schneller, Pausen-Rätsel, andere Saite
    {"id": "takt-5", "titel": "Pausen-Rätsel", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-4"],
     "faehigkeiten": ["pausen"], "tempo": 66, "muster": "x..x" + "x.x." + "x..x" + "xxx.", "ziel": "*", "punkte": 20,
     "franzi": "Jetzt wird's knifflig: Wo ist die Pause? Hör genau auf den Klick!"},
    {"id": "takt-6", "titel": "A-Saite im Takt", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-4"],
     "faehigkeiten": ["viertel", "saite_a"], "tempo": 70, "muster": "xxxx" * 2, "ziel": "A", "punkte": 20,
     "franzi": "Diesmal spielst du die A-Saite – bei jedem Klick einmal."},
    {"id": "takt-7", "titel": "Ein bisschen schneller", "region": "rhythmus", "typ": "rhythmus", "voraus": ["takt-5", "takt-6"],
     "faehigkeiten": ["tempo"], "tempo": 84, "muster": "xxxx" * 2, "ziel": "*", "punkte": 30, "sticker": "bass-tempo",
     "franzi": "Jetzt drehen wir das Tempo hoch! Bleib locker, nicht hetzen."},
    # Griffbrett-Dschungel: E-Saiten-Treppe, D-Saite, Saiten springen
    {"id": "treppe-e", "titel": "Die E-Treppe", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_e", "tonleiter"], "ziele": ["E", "F", "F#", "F", "E"], "punkte": 20,
     "franzi": "Auf der dicken E-Saite: leer, erster Bund, zweiter Bund – und wieder zurück!"},
    {"id": "bund-dis", "titel": "Die D-Saite greifen", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_d"], "ziele": ["D#", "D#", "D#"], "punkte": 20,
     "franzi": "Jetzt die D-Saite: erster Bund. Das klingt D#, ein kleines bisschen höher als D."},
    {"id": "bund-ais", "titel": "Ganz nah am Kopf", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-a"],
     "faehigkeiten": ["griff_a"], "ziele": ["A#", "A#", "H", "C"], "punkte": 20,
     "franzi": "Auf der A-Saite: erster Bund, dann zweiter, dann dritter. Ein Finger für jeden Bund!"},
    {"id": "springer", "titel": "Saiten-Springer", "region": "griffbrett", "typ": "griff", "voraus": ["treppe-e", "bund-ais"],
     "faehigkeiten": ["saiten_wechsel"], "ziele": ["E", "A", "F", "H", "F#", "C"], "punkte": 30, "sticker": "bass-springer",
     "franzi": "Jetzt hüpfen wir hin und her: E-Saite, A-Saite, E-Saite … wie ein Frosch!"},
    # Basslinien-Arena: zwei neue Linien
    {"id": "linie-4", "titel": "Die Wellen-Linie", "region": "basslinien", "typ": "griff", "voraus": ["linie-3"],
     "faehigkeiten": ["linie_lernen"], "ziele": ["E", "F#", "A", "F#"], "punkte": 20,
     "franzi": "Die Wellen-Linie geht rauf und runter wie das Meer. Erst die Töne!"},
    {"id": "linie-4-takt", "titel": "Die Wellen-Linie im Takt", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-4"],
     "faehigkeiten": ["linie_takt"], "tempo": 66, "muster": "xxxx" * 2, "toene": ["E", "F#", "A", "F#"] * 2, "ziel": "*", "punkte": 20,
     "franzi": "Jetzt surfen wir im Takt über die Wellen!"},
    {"id": "linie-5", "titel": "Die Rock-Linie", "region": "basslinien", "typ": "rhythmus", "voraus": ["linie-4-takt"],
     "faehigkeiten": ["linie_takt"], "tempo": 72, "muster": "x.xx" * 2, "toene": ["E", "-", "E", "H", "A", "-", "A", "C"],
     "ziel": "*", "punkte": 30, "sticker": "bass-rock",
     "franzi": "Jetzt wird's laut: die Rock-Linie! Ton, Pause, zwei Töne – Haare schütteln erlaubt!"},
]


def _uebung(mid, titel, region, voraus, faehig, tempo, noten, franzi, teilung=1, punkte=20, **mehr):
    """9.1: Rhythmus-Mission aus einer Kurzschrift. Je Schritt ein Zeichen: "*" = irgendeine Saite, "." = Pause, "E" = leere Saite,
    "A2" = A-Saite, 2. Bund. ``band``: mit Schlagzeug · ``leise``: Takte ohne Klick (ab 0) · ``takt``: Schläge je Takt."""
    schritte = [None if z in ".*" else [z[0], int(z[1:] or 0)] for z in noten.split()]
    muster = "".join("." if z == "." else "x" for z in noten.split())
    m = {"id": mid, "titel": titel, "region": region, "typ": "rhythmus", "voraus": [voraus], "faehigkeiten": faehig.split(), "tempo": tempo,
         "teilung": teilung, "muster": muster, "ziel": "*", "punkte": punkte, "franzi": franzi, **mehr}
    if any(schritte):
        m.update(schritte=schritte, toene=[bass_linien.ton(*s) if s else "-" for s in schritte])
    return m


MISSIONEN += [                                                                   # 9.1: Takt-Schule - nur der Takt zählt
    _uebung("puls-1", "Der Herzschlag", "takt", "takt-1", "puls", 60, "* * * * " * 4,
            "Musik hat einen Herzschlag. Zähl laut mit: 1, 2, 3, 4! Schau, wie die Knöpfe leuchten."),
    _uebung("puls-2", "Nur die Eins", "takt", "puls-1", "puls pausen", 70, "* . . . " * 4,
            "Die Eins ist der wichtigste Schlag. Zupf nur bei der Eins und zähl leise weiter."),
    _uebung("puls-3", "Eins und drei", "takt", "puls-2", "puls pausen", 76, "* . * . " * 4,
            "Fuß tippen hilft! Dein Fuß geht immer, die Finger nur bei 1 und 3."),
    _uebung("puls-4", "Zwei und vier", "takt", "puls-3", "puls pausen", 70, ". * . * " * 4,
            "Jetzt andersherum: Bei 2 und 4 klatscht das Publikum. Da zupfst du!"),
    _uebung("puls-5", "Klick-Versteck", "takt", "puls-3", "puls", 70, "* * * * " * 4,
            "Im dritten Takt versteckt sich der Klick. Spiel einfach weiter. Die Lampen helfen dir!", leise=[2], sticker="bass-puls", punkte=30),
    _uebung("achtel-1", "Eins und zwei und", "takt", "puls-4", "achtel", 60, "* . * . * * * . " * 2,
            "Zwischen zwei Schlägen ist Platz für ein „und“. Zähl: eins, zwei, drei-und-vier!", teilung=2),
    _uebung("achtel-2", "Regentropfen", "takt", "achtel-1", "achtel", 56, "* * * * * * * * " * 2,
            "Lauter Achtel, wie Regentropfen: eins-und-zwei-und-drei-und-vier-und. Nimm zwei Finger abwechselnd!", teilung=2),
    _uebung("walzer-1", "Drei statt vier", "takt", "puls-4", "puls", 84, "* . . * . . * * * * . . ",
            "Ein Walzer zählt nur bis drei: EINS, zwei, drei. Dazu kann man sich im Kreis drehen!", takt=3),
    _uebung("puls-6", "Großes Klick-Versteck", "takt", "puls-5", "puls", 76, "* * * * " * 5,
            "Jetzt versteckt sich der Klick zweimal. Bleib ganz ruhig in deinem Puls.", leise=[1, 3]),
    _uebung("puls-7", "Flotter Puls", "takt", "puls-6", "puls tempo", 96, "* * * * " * 4,
            "Schneller, aber locker. Kleine Bewegungen, die Hand bleibt nah an der Saite."),
    _uebung("achtel-3", "Dazwischen", "takt", "achtel-2", "achtel pausen", 56, ". * . * . * . * " * 2,
            "Das ist knifflig: Zupf nur beim „und“! Der Klick kommt immer kurz vor dir.", teilung=2),
    _uebung("takt-meister", "Takt-Meister-Prüfung", "takt", "achtel-3", "puls achtel pausen", 66, "* . * . * * * . * . . . * * * . " * 2,
            "Die große Prüfung mit Schlagzeug! Viertel, Achtel und Pausen, alles dabei.", teilung=2, band=True, punkte=40, sticker="bass-takt-meister"),
]
MISSIONEN += [                                                                   # 9.1: Groove-Keller - Töne zum Schlagzeug
    _uebung("groove-1", "Deine erste Band-Probe", "groove", "takt-3", "groove", 70, "E E E E " * 4,
            "Heute spielt ein Schlagzeug mit! Bleib auf der E-Saite. Bass und Schlagzeug sind beste Freunde.", band=True),
    _uebung("groove-2", "Wechsel auf der Eins", "groove", "groove-1", "groove saiten_wechsel", 72, "E E E E A A A A " * 2,
            "Auf der Eins wechselst du die Saite. Schau schon vorher auf den Ring!", band=True),
    _uebung("groove-3", "Luft im Groove", "groove", "groove-2", "groove pausen", 72, "E . E E A . A A " * 2,
            "Pausen machen einen Groove erst cool. Leg den Finger kurz auf die Saite, dann ist sie still.", band=True),
    _uebung("groove-4", "Runde durch drei Saiten", "groove", "groove-2", "groove saiten_wechsel", 76, "E E E E A A A A D D D D A A A A",
            "E, A, D und zurück: So sind viele Lieder gebaut.", band=True),
    _uebung("groove-5", "Der gute Nachbar", "groove", "groove-3", "groove sprung", 66, "E E A2 A2 A A D2 D2 " * 2,
            "Zu jedem Grundton gibt es einen Nachbarn, der immer passt: eine Saite höher, zwei Bünde weiter. Er heißt Quinte.", band=True),
    _uebung("groove-6", "Oktav-Sprung", "groove", "groove-5", "groove sprung", 66, "E D2 E D2 A G2 A G2 " * 2,
            "Tief und hoch, derselbe Ton! Von der E-Saite zur D-Saite, zweiter Bund.", band=True),
    _uebung("groove-7", "Achtel-Motor", "groove", "groove-4", "groove achtel", 58, "E E E E E E E E A A A A A A A A",
            "Jetzt brummt der Motor: Achtel auf einem Ton. Ganz gleichmäßig!", teilung=2, band=True),
    _uebung("groove-8", "Vier Akkorde für tausend Lieder", "groove", "groove-5", "groove griff_e griff_a", 72,
            "A A A A E1 E1 E1 E1 A3 A3 A3 A3 E3 E3 E3 E3", "A, F, C, G: Mit diesen vier Tönen kannst du unglaublich viele Lieder begleiten.", band=True),
    _uebung("groove-9", "Anschub", "groove", "groove-7", "groove achtel pausen", 62, "E . E E . E E . A . A A . A A . ",
            "Ein Groove zum Kopfnicken. Hör ihn dir erst an!", teilung=2, band=True),
    _uebung("groove-10", "Der Spaziergang", "groove", "groove-8", "groove tonleiter", 72, "E E3 A A2 A A3 D D2 " * 2,
            "Der Bass geht spazieren: Jeder Schritt ist ein neuer Ton.", band=True, punkte=40, sticker="bass-groove"),
]
MISSIONEN += [                                                                   # 9.1: Musik-Weltreise - eigene Muster je Stil
    _uebung("stil-rock", "Rock", "stile", "groove-7", "stile achtel", 66, "E E E E E E E3 E3 A A A A A A E3 E3 " * 2,
            "Rock! Kräftige Achtel, immer nach vorn.", teilung=2, band=True),
    _uebung("stil-reggae", "Reggae", "stile", "groove-5", "stile pausen", 60, ". . E . A2 . E . . . A . D2 . A . " * 2,
            "Auf Jamaika lässt der Bass die Eins oft frei. Lehn dich zurück und genieß die Pause.", teilung=2, band=True),
    _uebung("stil-country", "Country", "stile", "groove-5", "stile sprung", 88, "E . A2 . E . A2 . A . D2 . A . D2 . ",
            "Yippie! Der Bass wippt wie ein Pferd: Grundton, Quinte, Grundton, Quinte.", band=True),
    _uebung("stil-disco", "Disco", "stile", "groove-6", "stile sprung achtel", 56, "E D2 E D2 E D2 E D2 A G2 A G2 A G2 A G2 ",
            "Unter der Glitzerkugel hüpft der Bass in Oktaven.", teilung=2, band=True),
    _uebung("stil-walzer", "Walzer", "stile", "walzer-1", "stile", 92, "E . . A2 . . E . . A2 . . A . . D2 . . A . . E . . ",
            "Willkommen in Wien! Eins, zwei, drei. Du spielst nur die Eins.", takt=3, band=True),
    _uebung("stil-ballade", "Ballade", "stile", "groove-8", "stile", 60, "A . . A3 E1 . . E3 A3 . . A2 E3 . . E3 ",
            "Ein langsames Lied für Kerzenlicht. Lass die Töne lange klingen.", band=True),
    _uebung("stil-funk", "Funk", "stile", "groove-9", "stile achtel pausen", 58, "E . . E . E3 E . " * 4,
            "Funk ist wie Verstecken spielen: Die Töne kommen da, wo man sie nicht erwartet.", teilung=2, band=True),
    _uebung("stil-latin", "Latin", "stile", "groove-9", "stile achtel pausen", 58, "A . . A3 . . E . E . . A2 . . A . " * 2,
            "Sonne, Strand und Trommeln: drei Töne, die tanzen wollen.", teilung=2, band=True),
    _uebung("stil-blues", "Der zwölftaktige Blues", "stile", "groove-10", "stile groove", 84,
            "E E E E " * 4 + "A A A A " * 2 + "E E E E " * 2 + "A2 A2 A2 A2 A A A A E E E E A2 A2 A2 A2",
            "Zwölf Takte, drei Töne: Damit hat fast die ganze Rockmusik angefangen. Du schaffst das!", band=True, punkte=40, sticker="bass-blues"),
    _uebung("stil-finale", "Weltreise-Finale", "stile", "stil-blues", "stile groove achtel", 64,
            "E . E E A2 . E . A . A A D2 . A . E D2 E D2 A G2 A G2 A2 . A2 . E . . . ",
            "Das Finale: ein bisschen Rock, ein bisschen Disco und ein großer Schlusston. Bühne frei!", teilung=2, band=True, punkte=50, sticker="bass-weltreise"),
]
MISSIONEN += [                                                                   # 9.1: Griffbrett - Tonleitern zum Klick
    _uebung("leiter-1", "Die C-Leiter hinauf", "griffbrett", "springer", "tonleiter", 50, "A3 . D . D2 . D3 . G . G2 . G4 . G5 . ",
            "C, D, E, F, G, A, H, C: Das ist eine ganze Tonleiter! Zwischen den Tönen hast du Zeit zum Greifen."),
    _uebung("leiter-2", "Die C-Leiter hinunter", "griffbrett", "leiter-1", "tonleiter", 50, "G5 . G4 . G2 . G . D3 . D2 . D . A3 . ",
            "Und wieder herunter, Stufe für Stufe."),
    _uebung("leiter-3", "Die Rock-Leiter", "griffbrett", "leiter-1", "tonleiter saiten_wechsel", 60, "E E3 A A2 D D2 D A2 A E3 E . ",
            "Fünf Töne, die immer nach Rock klingen. Damit kannst du dir eigene Soli ausdenken.", punkte=30, sticker="bass-leiter"),
]
# 10.0: Konzerthalle - berühmte Melodien, alle gemeinfrei (Pachelbel, Bach, Mozart, Beethoven, Offenbach, Grieg, Volkslied)
_BERGKOENIG = "E E2 E3 A A2 E3 A2 . A1 E2 A1 . A E1 A . E E2 E3 A A2 E3 A2 D2 D A2 E3 A2 D . . . "
_BEETHOVEN = ". G G G D1 . . . . D3 D3 D3 D . . . "
_NACHTMUSIK = "D . . A D . . A D A D D4 G2 . . . "
MISSIONEN += [
    _uebung("klassik-kanon", "Der Kanon mit acht Tönen", "klassik", "groove-8", "melodie griff_a", 84, "D . A . A2 . E2 . E3 . D . E3 . A . " * 2,
            "Der Bass in Pachelbels Kanon spielt nur acht Töne, immer wieder im Kreis. Das ganze Orchester verlässt sich auf ihn!"),
    _uebung("klassik-schicksal", "Da-da-da-daaa!", "klassik", "klassik-kanon", "melodie pausen", 60, _BEETHOVEN * 2,
            "So klopft das Schicksal an die Tür, hat Beethoven gesagt. Erst Luft holen, dann drei schnelle Töne und ein langer.", teilung=2),
    _uebung("klassik-nacht", "Eine kleine Nachtmusik", "klassik", "klassik-schicksal", "melodie saiten_wechsel", 60,
            _NACHTMUSIK + "G . . D2 G . . D2 G D2 A4 D2 A . . . ", "Mozart schrieb das für ein Fest im Garten. Frage und Antwort: zuerst geht es hinauf, dann hinunter.", teilung=2),
    _uebung("klassik-orgel", "Die Gruselorgel", "klassik", "klassik-schicksal", "melodie tonleiter", 52, "G2 G G2 . . . . . G D3 D2 D A4 . D . " * 2,
            "Huuu! Bachs Orgelstück kennst du aus jedem Gruselschloss. Lass den langen Ton richtig stehen.", teilung=2, band=True),
    _uebung("klassik-koenig", "Der Bergkönig schleicht", "klassik", "klassik-nacht", "melodie tonleiter griff_e", 52, _BERGKOENIG,
            "Der König der Trolle schleicht durch seine Halle. Ganz leise und gleichmäßig, auf Zehenspitzen!", teilung=2),
    _uebung("klassik-tanz", "Der Kosakentanz", "klassik", "klassik-koenig", "melodie griff_a", 60, "D2 . A2 A3 D . A3 A2 A . A A3 D2 . D A3 A2 . . A3 D . D2 . A3 . A . A . . . ",
            "Ein altes russisches Lied über einen Händler mit vollem Korb. Viele kennen es aus einem Spiel mit Klötzchen.", teilung=2, band=True),
    _uebung("klassik-cancan", "Can-Can", "klassik", "klassik-tanz", "melodie achtel tonleiter", 56,
            "A . . . A2 D A4 A2 D2 . D2 . D2 D4 A4 D A2 . A2 . A2 D A4 A2 A G2 G1 D4 D2 D A4 A2 A . . . . . . . ",
            "Beine hoch! In Paris tanzt dazu eine ganze Reihe Tänzerinnen. Fang gemütlich an.", teilung=2, band=True, punkte=30),
    _uebung("klassik-rennt", "Der Bergkönig rennt", "klassik", "klassik-koenig", "melodie tempo", 70, _BERGKOENIG * 2,
            "Erwischt! Jetzt rennen alle Trolle los. Dieselben Töne wie vorher, nur schneller und mit Schlagzeug.", teilung=2, band=True, punkte=30),
    _uebung("klassik-gala", "Die große Gala", "klassik", "klassik-rennt", "melodie groove", 60,
            _BEETHOVEN + _NACHTMUSIK + _BERGKOENIG, "Alle Stars auf einer Bühne: Beethoven, Mozart und der Bergkönig. Verbeugen nicht vergessen!", teilung=2, band=True, punkte=50, sticker="bass-klassik"),
]
MISSIONEN += [                                                                   # 10.0: Solo-Dach - eigene Muster
    _uebung("solo-frage", "Frage und Antwort", "solo", "leiter-3", "solo pausen", 58, "E E3 A . . . . . A A2 E . . . . . " * 2,
            "Ein Solo ist wie ein Gespräch: Erst fragst du, dann wartest du, dann kommt die Antwort.", teilung=2, band=True),
    _uebung("solo-treppe", "Die Rock-Treppe", "solo", "solo-frage", "solo tonleiter", 52, "E E3 A A2 D D2 G G2 G D2 D A2 A E3 E . ",
            "Die Rock-Leiter über alle vier Saiten, hinauf und wieder hinunter.", teilung=2, band=True),
    _uebung("solo-blau", "Der blaue Ton", "solo", "solo-treppe", "solo stile", 54, "E E3 A A1 A E3 E . E E3 A A1 A2 . E . ",
            "Zwischen zwei Tönen wohnt ein schräger: der blaue Ton. Er klingt falsch und gerade deshalb cool.", teilung=2, band=True),
    _uebung("solo-schleicher", "Der Schleicher", "solo", "solo-blau", "solo griff_e griff_a", 50, "E E1 E2 E3 E4 . A . A A1 A2 A3 A4 . D . ",
            "Bund für Bund, jeder Finger einmal: eins, zwei, drei, vier. So schleicht sich der Bass an.", teilung=2),
    _uebung("solo-galopp", "Oktav-Galopp", "solo", "solo-treppe", "solo sprung achtel", 56, "E E D2 . E E D2 . A A G2 . A A G2 . " * 2,
            "Da-da-dum, da-da-dum: Dein Bass galoppiert davon!", teilung=2, band=True),
    _uebung("solo-fuell", "Der Füller", "solo", "solo-galopp", "solo groove", 60, "E . E . E . E . E . E . A2 A E3 . " * 2,
            "Erst Groove, dann ein kurzer Lauf am Ende. Das nennt man Fill. Danach landest du wieder auf der Eins.", teilung=2, band=True),
    _uebung("solo-rakete", "Die Raketen-Linie", "solo", "solo-fuell", "solo tempo achtel", 66, "E E E3 E A E E3 E A A D A D2 A D A " * 2,
            "Tiefer Ton als Startrampe, darüber fliegen die anderen. Schön locker bleiben!", teilung=2, band=True, punkte=30),
    _uebung("solo-finale", "Dein großes Solo", "solo", "solo-rakete", "solo groove sprung", 62,
            "E E3 A . A2 A E3 E D2 . D A2 . A E3 . E E D2 . E E D2 . A A G2 . A2 A E3 . E E1 E2 E3 E4 A A1 A2 E . D2 . E . . . ",
            "Scheinwerfer an! Alles, was du auf dem Dach gelernt hast, in einem Solo.", teilung=2, band=True, punkte=50, sticker="bass-solo"),
]
for _m in MISSIONEN:
    if _m["typ"] == "rhythmus" and "toene" in _m:
        assert len(_m["toene"]) == len(_m["muster"]) and all((t == "-") == (z == ".") for t, z in zip(_m["toene"], _m["muster"]))
        _m["griffe"] = {z: s for z, s in zip(_m["toene"], _m["schritte"]) if s} if "schritte" in _m else {z: GRIFFE.get(z, [z, 0]) for z in _m["toene"] if z != "-"}
for _m in MISSIONEN:
    if _m["typ"] == "griff":
        _m["griffe"] = {z: GRIFFE[z] for z in _m["ziele"]}

MISSION = {m["id"]: m for m in MISSIONEN}
ZIEL_FAEHIGKEIT = {"E": "saite_e", "A": "saite_a", "D": "saite_d", "G": "saite_g"}


def aufgaben(m):
    """Wie viele Treffer eine Mission höchstens kennt (Ton: Ziele, Rhythmus: Schläge im Muster)."""
    return m["muster"].count("x") if m["typ"] == "rhythmus" else len(m["ziele"])


def bestehen(m):
    """Ton-Missionen enden erst, wenn jedes Ziel getroffen ist; beim Rhythmus reichen drei Viertel der Schläge."""
    return math.ceil(aufgaben(m) * 0.75) if m["typ"] == "rhythmus" else aufgaben(m)


def _leer():
    return {"version": VERSION, "faehigkeiten": {}, "missionen": {}, "punkte": 0, "mikro": None}


def _migriere(d):
    """Fehlende Felder ergänzen, Fremdes verwerfen (idempotent). Spätere Versionen hängen hier ihre Schritte an."""
    if not isinstance(d, dict):
        return _leer()
    neu = _leer()
    neu["punkte"] = d["punkte"] if isinstance(d.get("punkte"), int) and d["punkte"] >= 0 else 0
    for k, v in (d.get("faehigkeiten") or {}).items() if isinstance(d.get("faehigkeiten"), dict) else []:
        if k in FAEHIGKEITEN and isinstance(v, dict):
            neu["faehigkeiten"][k] = {f: v[f] for f in ("versuche", "treffer", "runden") if isinstance(v.get(f), int) and v[f] >= 0}
            if isinstance(v.get("zuletzt"), str):
                neu["faehigkeiten"][k]["zuletzt"] = v["zuletzt"]
    for k, v in (d.get("missionen") or {}).items() if isinstance(d.get("missionen"), dict) else []:
        if k in MISSION and isinstance(v, dict) and isinstance(v.get("abschluesse"), int):
            neu["missionen"][k] = {f: v[f] for f in ("abschluesse", "zuletzt", "beste", "punkte_tag") if f in v}
    m = d.get("mikro")
    if isinstance(m, dict) and all(isinstance(m.get(f), (int, float)) for f in ("grund", "anschlag")):
        neu["mikro"] = {f: m[f] for f in ("grund", "anschlag", "zeit") if f in m}
    q = d.get("tagesmission")                              # 9.0.6
    if isinstance(q, dict) and q.get("id") in MISSION and isinstance(q.get("tag"), str):
        neu["tagesmission"] = {f: q[f] for f in ("tag", "id", "neu", "geschafft") if f in q}
    return neu


def einmal_zuruecksetzen(ordner):
    """8.0.179: Der erste Deploy war ein Test (Sebastian hat am Fernseher durchgespielt). Ein Lernstand der Version 1
    wird genau einmal geleert: Missionen, Fähigkeiten, Punkte weg, die Mikro-Einstellung bleibt.
    Rückgabe: die Sticker-IDs, die der Hub danach aus dem Album nimmt (nur Missions-Sticker), sonst ()."""
    roh = daten.lies_json(os.path.join(ordner, DATEI), None)
    if not isinstance(roh, dict) or roh.get("version", 1) >= 2:
        return ()
    neu = _leer()
    neu["mikro"] = _migriere(roh)["mikro"]
    _speichere(ordner, neu)
    log.info("Bass-Abenteuer: Lernstand einmal zurückgesetzt (Version 1 → 2), Mikro-Einstellung behalten")
    return tuple(m["sticker"] for m in MISSIONEN if m.get("sticker"))


def lade(ordner):
    roh = daten.lies_json(os.path.join(ordner, DATEI), None)
    return _migriere(roh) if roh is not None else _leer()


def _speichere(ordner, d):
    daten.schreibe_json(os.path.join(ordner, DATEI), d)


def status(f):
    """offen · in_uebung · gelernt"""
    if not f or not f.get("versuche"):
        return "offen"
    ok = (f.get("treffer", 0) >= REGEL["treffer"] and f.get("runden", 0) >= REGEL["runden"]
          and f["treffer"] / f["versuche"] >= REGEL["quote"])
    return "gelernt" if ok else "in_uebung"


def frei(d, m):
    return all(v in d["missionen"] for v in m["voraus"])


def naechste(d):
    """Weiterlernen: die erste offene, freigeschaltete Mission; sonst eine Wiederholung für eine noch unsichere
    Fähigkeit; sonst die letzte. Rückgabe {id, grund}."""
    for m in MISSIONEN:
        if frei(d, m) and m["id"] not in d["missionen"]:
            return {"id": m["id"], "grund": "neu"}
    unsicher = [k for k, f in d["faehigkeiten"].items() if status(f) == "in_uebung"]
    for m in MISSIONEN:
        betroffen = set(m["faehigkeiten"]) | {ZIEL_FAEHIGKEIT[z] for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT}
        if betroffen & set(unsicher):
            return {"id": m["id"], "grund": "wiederholen"}
    return {"id": MISSIONEN[-1]["id"], "grund": "alles"}


def _faehigkeit_region():
    """8.0.181: zu welchem Bereich eine Fähigkeit gehört (der erste, in dem sie geübt wird) - für „Meine Erfolge“."""
    aus = {}
    for m in MISSIONEN:
        for k in m["faehigkeiten"] + [ZIEL_FAEHIGKEIT[z] for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT and m["typ"] in ("ton", "mix")]:
            aus.setdefault(k, m["region"])
    return aus


FAEHIGKEIT_REGION = _faehigkeit_region()


def stand(ordner):
    d = lade(ordner)
    return {
        "regionen": REGIONEN,
        "missionen": [dict(m, frei=frei(d, m), geschafft=m["id"] in d["missionen"], bestehen=bestehen(m),
                           abschluesse=d["missionen"].get(m["id"], {}).get("abschluesse", 0)) for m in MISSIONEN],
        "faehigkeiten": [{"id": k, "name": n, "status": status(d["faehigkeiten"].get(k)), "region": FAEHIGKEIT_REGION.get(k),
                          **{f: d["faehigkeiten"].get(k, {}).get(f, 0) for f in ("versuche", "treffer", "runden")}}
                         for k, n in FAEHIGKEITEN.items()],
        "punkte": d["punkte"], "mikro": d["mikro"], "naechste": naechste(d), "regel": REGEL,     # 8.0.181: regel für Balken
        "zuletzt": max([x["zuletzt"] for x in list(d["faehigkeiten"].values()) + list(d["missionen"].values()) if isinstance(x.get("zuletzt"), str)],
                       default=None),                                    # 8.0.176: letzte Übung (Elternbereich)
    }


def _zahl(x, hoechst):
    if not isinstance(x, int) or isinstance(x, bool) or not 0 <= x <= hoechst:
        raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
    return x


def tagesmission(ordner, tag):
    """9.0.6: die Mission des Tages. An geraden Tagen die nächste neue, sonst eine geschaffte zum Auffrischen (aus dem Datum
    berechnet, kein Zufall). Einmal festgelegt, bleibt sie den ganzen Tag; ``ergebnis`` merkt, wenn sie geschafft ist."""
    d = lade(ordner)
    q = d.get("tagesmission") or {}
    if q.get("tag") != tag.isoformat() or q.get("id") not in MISSION:
        fertig = [m for m in MISSIONEN if m["id"] in d["missionen"]]
        neu = next((m for m in MISSIONEN if m["id"] not in d["missionen"] and frei(d, m)), None)
        n = tag.toordinal()
        m = neu if neu and (n % 2 == 0 or not fertig) else fertig[n % len(fertig)]
        q = d["tagesmission"] = {"tag": tag.isoformat(), "id": m["id"], "neu": m is neu, "geschafft": False}
        try:
            _speichere(ordner, d)
        except OSError as fehler:                      # Karte voll: Anzeigen geht trotzdem
            log.warning("Bass-Mission des Tages nicht gemerkt: %s", fehler)
    return {"id": q["id"], "titel": MISSION[q["id"]]["titel"], "neu": bool(q.get("neu")), "geschafft": bool(q.get("geschafft"))}


def ergebnis(ordner, mission_id, treffer, versuche, je_ziel, heute):
    """Eine gespielte Runde eintragen. je_ziel = {"E": [treffer, versuche], ...} (nur Ton-Missionen).
    Rückgabe (geschafft, erstes_mal, punkte_neu, sticker_id oder None)."""
    m = MISSION.get(mission_id) if isinstance(mission_id, str) else None
    if not m:
        raise ValueError("Diese Mission gibt es nicht.")
    d = lade(ordner)
    if not frei(d, m):
        raise ValueError("Diese Mission ist noch nicht freigeschaltet.")
    hoechst = aufgaben(m) * 6                          # Fehlversuche sind erlaubt, aber nicht beliebig viele
    versuche = _zahl(versuche, hoechst)
    treffer = _zahl(treffer, min(versuche, aufgaben(m)))
    ziele = {z for z in m.get("ziele", []) if z in ZIEL_FAEHIGKEIT}
    if m["typ"] == "rhythmus" and m.get("ziel") in ZIEL_FAEHIGKEIT:
        ziele = set()                                  # Rhythmus: die Saite steckt in den Fähigkeiten der Mission
    je = {}
    if not isinstance(je_ziel, dict) or set(je_ziel) - ziele:
        raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
    for z, paar in je_ziel.items():
        if not isinstance(paar, list) or len(paar) != 2:
            raise ValueError("Bass-Abenteuer: Ergebnis ungültig.")
        v = _zahl(paar[1], versuche)
        je[z] = (_zahl(paar[0], min(v, m["ziele"].count(z))), v)
    tag = heute.isoformat()

    def zaehle(k, t, v):
        f = d["faehigkeiten"].setdefault(k, {"versuche": 0, "treffer": 0, "runden": 0})
        f["versuche"] = min(10 ** 6, f.get("versuche", 0) + v)
        f["treffer"] = min(10 ** 6, f.get("treffer", 0) + t)
        if t > 0:
            f["runden"] = f.get("runden", 0) + 1
        f["zuletzt"] = tag

    for k in m["faehigkeiten"]:
        zaehle(k, treffer, versuche)
    for z, (t, v) in je.items():
        zaehle(ZIEL_FAEHIGKEIT[z], t, v)

    geschafft = treffer >= bestehen(m)
    erstes, punkte_neu, sticker = False, 0, None
    if geschafft:
        e = d["missionen"].get(m["id"])
        erstes = e is None
        e = d["missionen"].setdefault(m["id"], {"abschluesse": 0})
        e["abschluesse"] += 1
        e["zuletzt"] = tag
        e["beste"] = round(max(e.get("beste", 0), treffer / max(1, versuche)), 2)
        if erstes:
            punkte_neu = m["punkte"]
        elif e.get("punkte_tag") != tag:
            punkte_neu = 2                             # Wiederholen lohnt sich ein bisschen - einmal am Tag
        if punkte_neu:
            e["punkte_tag"] = tag
            d["punkte"] += punkte_neu
        sticker = m.get("sticker")
        q = d.get("tagesmission") or {}
        if q.get("tag") == tag and q.get("id") == m["id"]:
            q["geschafft"] = True
    _speichere(ordner, d)
    log.info("Bass-Abenteuer: %s %d/%d%s", m["id"], treffer, versuche, " geschafft" if geschafft else "")
    return geschafft, erstes, punkte_neu, sticker


def mikro_einmessen(ordner, grund, anschlag, jetzt):
    zahl = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not zahl(grund) or not zahl(anschlag) or not 0 <= grund < 1 or not 0 < anschlag <= 4:
        raise ValueError("Mikro: Messwerte ungültig.")
    if grund <= GRUND_MIN:                             # nach dem Bass-Filter (unter 1 kHz) ist ein ruhiges Zimmer sehr leise
        raise ValueError("In der Stille kam vom Mikro gar nichts an – kurz warten und nochmal.")
    if anschlag < grund * 2 + 0.003:
        raise ValueError("Der Bass war kaum lauter als die Stille. Stell das Mikro näher an den Bass und probier es nochmal.")
    d = lade(ordner)
    d["mikro"] = {"grund": round(float(grund), 5), "anschlag": round(float(anschlag), 5), "zeit": jetzt.isoformat(timespec="minutes")}
    _speichere(ordner, d)
    return d["mikro"]
