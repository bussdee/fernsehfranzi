"""FernsehFranzi 6.9 - Franzi als Haustier (eigener Entwurf) und der Sterne-Shop.

Ruhe im Alltag: Franzi stirbt nie, nichts geht verloren, sie macht kein schlechtes Gewissen und schreit nicht nach
Aufmerksamkeit. Ihre Werte sinken langsam (nachts kaum) und werden erst beim Anschauen berechnet - kein Takt im Hintergrund.

Einstellung (einstellungen["franzi"], Eltern): aktiv, abenteuer_tage, preise {item: sterne}, angebote [...].
Zustand (franzi.json, Server): werte, stand (Zeitpunkt der Werte), naehe, zuege, tagebuch, besitz, angezogen, zimmer,
raum, abenteuer, start, letzter_besuch, gekauft (Angebote je Woche).
Sterne liegen weiter im Mein-Tag-Zustand (verdient dort, ausgegeben hier).
"""
import re
from datetime import datetime, timedelta

WERTE = ("hunger", "sauber", "energie", "glueck", "ruhe")   # 100 = satt / sauber / ausgeschlafen / glücklich / entspannt (8.0.27)
# 6.9.59 („in ~1 Tag leer“): je wache Stunde - von 100 auf fast 0 an einem Tag (~14 wache Stunden)
ABBAU_STUNDE = {"hunger": 7.0, "sauber": 5.0, "energie": 6.0, "glueck": 5.5, "ruhe": -5.0}   # Ruhe kommt von selbst zurück
# Fernsehzeit des Kindes (Spiele, Filme, Musik) kostet Franzi zusätzlich - je Stunde
TV_STUNDE = {"hunger": 3.0, "sauber": 1.0, "energie": 5.0, "glueck": 0.0, "ruhe": 3.0}
# 8.0.27: je nach Art der App anders - Zocken stresst und macht müde, Lernen macht neugierig und ruhig
ART_STUNDE = {"gaming": {"energie": 4.0, "ruhe": 20.0, "glueck": -4.0},          # glueck -4 = Spaß (steigt)
              "lernen": {"ruhe": -8.0, "glueck": -3.0, "energie": -2.0},
              "tv": {}}
# 8.0.27: Gegenstände wirken dauerhaft (je Stunde, solange sie in einem ihrer Räume stehen) - positiv und auch nervig
DING_WIRKUNG = {"moebel-aquarium": {"ruhe": 3}, "moebel-pflanze": {"ruhe": 1.5}, "moebel-blumenbeet": {"ruhe": 1.5, "glueck": 1},
                "moebel-hochbeet": {"ruhe": 1}, "moebel-sessel": {"ruhe": 1.5}, "moebel-teppich": {"ruhe": 1}, "moebel-kissen": {"ruhe": 1, "energie": 1},
                "moebel-bett": {"energie": 1}, "moebel-stehlampe": {"ruhe": 0.5}, "moebel-lampe": {"ruhe": 0.5},
                "spielzeug-teddy": {"glueck": 1, "ruhe": 1}, "spielzeug-hase": {"glueck": 1, "ruhe": 1}, "spielzeug-buch": {"ruhe": 1},
                "moebel-bild": {"glueck": 0.5}, "moebel-rahmen": {"glueck": 0.5}, "moebel-tvbild": {"glueck": 0.5},
                "spielzeug-musikbox": {"glueck": 2, "ruhe": -1}, "moebel-discokugel": {"glueck": 2.5, "ruhe": -2.5, "energie": -1},
                "moebel-verstaerker": {"glueck": 1.5, "ruhe": -3}, "spielzeug-trommel": {"glueck": 1.5, "ruhe": -2.5},
                "moebel-girlande": {"glueck": 1}, "spielzeug-ballon": {"glueck": 1}, "spielzeug-kreisel": {"glueck": 0.5, "ruhe": -0.5},
                "moebel-obstkorb": {"hunger": 1}, "moebel-napf": {"hunger": 0.5}, "moebel-badeente": {"sauber": 0.5},
                "spielzeug-sandkasten": {"sauber": -1.5, "glueck": 1}, "spielzeug-planschbecken": {"sauber": 1, "glueck": 1},
                # 9.2
                "moebel-zahnputzbecher": {"sauber": 0.5}, "moebel-keksdose": {"hunger": 1}, "moebel-popcorn": {"hunger": 0.5, "glueck": 0.5}, "moebel-wecker": {"energie": 0.5, "ruhe": -0.5},
                "spielzeug-spielautomat": {"glueck": 2, "ruhe": -2}, "moebel-kristall": {"ruhe": 2}, "moebel-papagei": {"glueck": 1.5, "ruhe": -1}, "spielzeug-fuchs": {"glueck": 1, "ruhe": 1},
                "moebel-poster": {"glueck": 1}, "moebel-tierbild": {"glueck": 1}, "moebel-tierkorb": {"ruhe": 1}, "moebel-modepokal": {"glueck": 1}, "moebel-zauberpokal": {"glueck": 1},
                "moebel-schatztruhe": {"glueck": 1.5}, "moebel-leuchtturm": {"ruhe": 1},
                # 9.3
                "moebel-eule": {"ruhe": 1}, "moebel-kartenhaus": {"glueck": 1}, "moebel-viererspiel": {"glueck": 1}, "moebel-drachenei": {"glueck": 1.5},
                "moebel-zauberwuerfel": {"ruhe": 0.5}, "spielzeug-roboter": {"glueck": 1.5}, "moebel-sonnenblume": {"glueck": 1, "ruhe": 0.5},
                "moebel-schubkarre": {"hunger": 1}, "moebel-lebkuchenhaus": {"hunger": 0.5, "glueck": 1}, "moebel-bonbonmaschine": {"glueck": 1.5},
                "moebel-ritter": {"ruhe": 1}, "spielzeug-drache": {"glueck": 1.5}, "moebel-sternenglas": {"ruhe": 1.5}, "moebel-regenbogen": {"glueck": 1.5},
                "moebel-lupe": {"glueck": 0.5}, "moebel-detektivkoffer": {"glueck": 1}, "moebel-goldmikro": {"glueck": 1.5},
                "moebel-megafon": {"glueck": 1, "ruhe": -0.5}, "moebel-medaillen": {"glueck": 1}, "moebel-pinselglas": {"glueck": 0.5}, "moebel-konsole": {"glueck": 1},
                "moebel-pixelpokal": {"glueck": 1}, "moebel-pixelherz": {"glueck": 1.5}, "moebel-tourkoffer": {"glueck": 1}, "moebel-bandposter": {"glueck": 1.5},
                "moebel-goldplatte": {"glueck": 1.5}, "moebel-tourbus": {"glueck": 2}, "moebel-zeitkapsel": {"ruhe": 1}, "moebel-schneekugel": {"ruhe": 1.5}, "moebel-geschenkturm": {"glueck": 2},
                "spielzeug-huepfball": {"glueck": 1.5}, "moebel-trampolin": {"glueck": 1.5}, "moebel-fitpokal": {"glueck": 1.5}, "moebel-regenbogenkorb": {"hunger": 1.5},
                "moebel-zauberhut": {"glueck": 2}, "moebel-werkzeugkasten": {"glueck": 1}, "moebel-siegerboot": {"glueck": 1.5}, "spielzeug-panda": {"glueck": 1.5, "ruhe": 1}}
WIRKUNG_MAX = 6                                          # je Wert und Stunde höchstens so viel durch Gegenstände
ZU_VOLL = 14                                             # mehr Dinge in einem Raum: das Durcheinander nervt (Ruhe sinkt)
NACHT = (21, 7)                                         # nachts sinkt fast nichts (und die Energie steigt)
NACHT_FAKTOR = 0.25
MORGEN, ABEND = (7, 9), (19, 21)                         # 8.0.36: Tagesrhythmus (nur wenn sonst alles gut ist)
LANGWEILIG_STUNDEN = 8                                   # 8.0.36: so lange keiner da -> „Mir war langweilig!“
WUNSCH_TAGE = 7                                          # 8.0.36: so lange wünscht sie sich dasselbe, dann etwas anderes
WUNSCH_AUSWAHL = 6                                       # aus den günstigsten N Dingen, die sie noch nicht hat
ZUEGE = ("verschmust", "verspielt", "neugierig", "stolz", "wild")
TYP_AB_TAGEN = 14
TYPEN = {
    frozenset(("verschmust", "verspielt")): "Kuschel-Clown", frozenset(("verschmust", "neugierig")): "Träumerin",
    frozenset(("verschmust", "stolz")): "Prinzessin", frozenset(("verschmust", "wild")): "Wirbel-Kuschlerin",
    frozenset(("verspielt", "neugierig")): "Entdeckerin", frozenset(("verspielt", "stolz")): "Siegerin",
    frozenset(("verspielt", "wild")): "Wirbelwind", frozenset(("neugierig", "stolz")): "Professorin",
    frozenset(("neugierig", "wild")): "Abenteurerin", frozenset(("stolz", "wild")): "Rockstar",
}
TAGEBUCH_MAX = 200
VORGABE = {"aktiv": False, "abenteuer_tage": 4, "preise": {}, "angebote": [], "geburtstag": "",
           "sprueche": {},
           "aus": [], "faktor": 100, "woche_angebot": False,
           "laerm": False, "laerm_stufe": "mittel", "laerm_tv": True, "laerm_telegram": False, "schule": True, "schreck": False}   # 8.0.123: Lärm, während Franzi schläft (ab Werk aus)    # 8.0.16: Shop - Dinge ausblenden, alle Preise in %, Angebot der Woche                       # 6.9.61: was Franzi sagt (sprueche.py)   # 6.9.10: TT.MM. des Kindes (freiwillig)
ANGEBOT_ARTEN = ("frei",)                 # 9.0.6: Zeit gibt es nur noch direkt von den Eltern
ALTE_ARTEN = ("minuten", "wochenende", "sperrzeit")
ANGEBOTE_MAX = 12

# Katalog: id, art, name, symbol, Vorgabe-Preis (Sterne), von Anfang an da?
ARTEN = ("spiel", "raum", "kleidung", "spielzeug", "moebel")
KATALOG = [
    ("spiel-memory", "spiel", "Memory", "🃏", 8, False),
    ("spiel-stimme", "spiel", "Mit Franzi singen", "🎤", 10, False),      # 6.9.13: die Stimm-Spiele
    ("spiel-huepfen", "spiel", "Franzi hüpft", "🦘", 12, False),          # 6.9.14: Jump'n'Run
    ("raum-zimmer", "raum", "Kinderzimmer", "🛏️", 0, True),
    ("raum-hell", "raum", "Sonnenzimmer", "🌅", 0, False),                # 6.9.44: Raum 2 (gezeichnet)
    ("raum-probe", "raum", "Proberaum", "🥁", 0, False),                  # 6.9.53: Raum 3 (gezeichnet, Bühne mit Schlagzeug)
    ("raum-garten", "raum", "Garten", "🌻", 15, False),
    ("raum-kueche", "raum", "Küche", "🍳", 12, False),                    # 6.9.58: gezeichnet (Raum 4)
    ("raum-spiel", "raum", "Spielzimmer", "🧸", 0, False),                # 6.9.58: gezeichnet
    ("raum-bad", "raum", "Badezimmer", "🛁", 10, False),
    ("kleid-schleife", "kleidung", "Schleife", "🎀", 3, False),
    ("kleid-krone", "kleidung", "Krone", "👑", 12, False),
    ("kleid-zauberhut", "kleidung", "Zauberhut", "🎩", 6, False),
    ("kleid-schal", "kleidung", "Schal", "🧣", 4, False),
    ("kleid-brille", "kleidung", "Sonnenbrille", "🕶️", 4, False),
    ("kleid-muetze", "kleidung", "Bommelmütze", "🧢", 3, False),            # 6.9.12
    ("kleid-rundbrille", "kleidung", "Runde Brille", "👓", 3, False),
    ("kleid-taucher", "kleidung", "Taucherbrille", "🤿", 6, False),
    ("kleid-stern", "kleidung", "Sternchen", "⭐", 2, False),
    ("kleid-blume", "kleidung", "Blume im Haar", "🌸", 3, False),
    ("kleid-blau", "kleidung", "Farbe Blau", "🔵", 8, False),
    ("kleid-gruen", "kleidung", "Farbe Grün", "🟢", 8, False),
    ("kleid-lila", "kleidung", "Farbe Lila", "🟣", 8, False),
    ("kleid-gold", "kleidung", "Goldene Franzi", "🟡", 0, False),         # 6.9.59: nur Level 10
    ("franzi-wachsen-1", "kleidung", "Franzi wächst", "🌱", 0, False),     # 8.0.94: Level 25 - Körper mit Armen und Beinen
    ("spielzeug-ball", "spielzeug", "Ball", "⚽", 0, True),
    ("spielzeug-teddy", "spielzeug", "Teddy", "🧸", 5, False),
    ("spielzeug-drachen", "spielzeug", "Drachen", "🪁", 6, False),
    ("spielzeug-rakete", "spielzeug", "Rakete", "🚀", 9, False),
    ("moebel-bett", "moebel", "Bett", "🛏️", 0, True),
    ("moebel-pflanze", "moebel", "Pflanze", "🪴", 3, False),
    ("moebel-lampe", "moebel", "Sofa", "🛋️", 4, False),          # 6.9.36: das Symbol war immer ein Sofa
    ("moebel-bild", "moebel", "Bild", "🖼️", 3, False),
    ("moebel-aquarium", "moebel", "Aquarium", "🐠", 10, False),
    ("spielzeug-schaukel", "spielzeug", "Schaukel", "🎠", 8, False),       # 6.9.59: nicht mehr „Rutsche“ (die gibt es eigens)
    ("moebel-badeente", "moebel", "Badeente", "🦆", 3, False),             # 6.9.9: passt ins Bad
    ("spielzeug-ballon", "spielzeug", "Luftballon", "🎈", 2, False),        # 6.9.12
    ("spielzeug-puzzle", "spielzeug", "Puzzle", "🧩", 4, False),
    ("spielzeug-gitarre", "spielzeug", "Gitarre", "🎸", 7, False),
    ("moebel-regal", "moebel", "Bücherregal", "📚", 4, False),
    ("spielzeug-musikbox", "spielzeug", "Musikbox", "🎶", 15, False),     # 6.9.50: Musik aus dem Musik-Archiv, Franzi tanzt
    # 6.9.55: Gegenstände passend zu den Räumen (gezeichnet in dinge.js, nur im passenden Raum aufstellbar - NUR_IN)
    ("moebel-mikrofon", "moebel", "Mikrofon", "🎤", 8, False),
    ("spielzeug-keyboard", "spielzeug", "Keyboard", "🎹", 12, False),
    ("moebel-verstaerker", "moebel", "Verstärker", "🔊", 7, False),
    ("moebel-discokugel", "moebel", "Discokugel", "🪩", 9, False),
    ("moebel-gartenzwerg", "moebel", "Gartenzwerg", "🧙", 5, False),
    ("spielzeug-planschbecken", "spielzeug", "Planschbecken", "🏊", 10, False),
    ("moebel-blumenbeet", "moebel", "Blumenbeet", "🌷", 6, False),
    ("spielzeug-sandkasten", "spielzeug", "Sandkasten", "🏖️", 9, False),
    ("moebel-sessel", "moebel", "Sessel", "🛋️", 8, False),
    ("moebel-stehlampe", "moebel", "Stehlampe", "💡", 6, False),
    ("moebel-teppich", "moebel", "Teppich", "🟪", 5, False),
    ("moebel-spielkiste", "moebel", "Spielzeugkiste", "🧸", 6, False),
    ("moebel-nachttisch", "moebel", "Nachttisch", "🕯️", 5, False),
    # 6.9.58: Küche und Spielzimmer
    ("moebel-esstisch", "moebel", "Esstisch", "🪑", 8, False),
    ("moebel-obstkorb", "moebel", "Obstkorb", "🧺", 4, False),
    ("spielzeug-kuchen", "spielzeug", "Geburtstagskuchen", "🎂", 6, False),
    ("spielzeug-schaukelpferd", "spielzeug", "Schaukelpferd", "🐴", 10, False),
    ("spielzeug-zelt", "spielzeug", "Spielzelt", "⛺", 9, False),
    ("spielzeug-rutsche", "spielzeug", "Rutsche", "🛝", 12, False),
    # 6.9.59: neu gezeichnet
    ("spielzeug-trommel", "spielzeug", "Trommel", "🥁", 6, False),
    ("spielzeug-hase", "spielzeug", "Plüschhase", "🐰", 5, False),
    ("spielzeug-kreisel", "spielzeug", "Kreisel", "🌀", 3, False),
    ("spielzeug-zug", "spielzeug", "Holzeisenbahn", "🚂", 7, False),
    ("spielzeug-buch", "spielzeug", "Bilderbuch", "📖", 3, False),
    ("moebel-girlande", "moebel", "Girlande", "🎊", 4, False),
    ("moebel-rahmen", "moebel", "Bilderrahmen", "🖼️", 3, False),
    ("moebel-kissen", "moebel", "Kissen", "🛌", 3, False),
    ("moebel-hochbeet", "moebel", "Hochbeet", "🥕", 8, False),
    # 8.0.7: weitere gezeichnete Gegenstände
    ("moebel-gitarrenwand", "moebel", "Gitarre an der Wand", "🎸", 9, False),
    ("moebel-tvbild", "moebel", "Fernseh-Bild", "🖼️", 4, False),
    ("spielzeug-liederbox", "spielzeug", "Liederbox", "🎵", 12, False),   # 8.0.119: Routine-Lieder, wächst mit dem Hören
    # 8.0.116: neu gezeichnet (Sebastian)
    ("moebel-backofen", "moebel", "Backofen", "🥧", 9, False),
    ("moebel-dekobaum", "moebel", "Deko-Baum", "🌳", 6, False),
    ("moebel-rose", "moebel", "Rose im Topf", "🌹", 4, False),
    ("spielzeug-geschenk", "spielzeug", "Geschenkbox", "🎁", 5, False),
    ("moebel-napf", "moebel", "Wassernapf", "🥣", 3, False),
    # 9.2: zu jedem Teil von Franzis Welt, das noch kein eigenes Ding hatte
    ("moebel-arztkoffer", "moebel", "Arztkoffer", "🩺", 7, False),
    ("moebel-zahnputzbecher", "moebel", "Zahnputzbecher", "🪥", 4, False),
    ("moebel-schreibtisch", "moebel", "Schreibtisch", "✏️", 11, False),
    ("moebel-staffelei", "moebel", "Staffelei", "🎨", 9, False),
    ("spielzeug-giesskanne", "spielzeug", "Gießkanne", "🚿", 5, False),
    ("moebel-keksdose", "moebel", "Keksdose", "🍪", 6, False),
    ("moebel-wecker", "moebel", "Großer Wecker", "⏰", 5, False),
    ("moebel-wetterhaus", "moebel", "Wetterhäuschen", "🌦️", 8, False),
    ("moebel-briefkasten", "moebel", "Briefkasten", "📮", 7, False),
    ("spielzeug-spielautomat", "spielzeug", "Spielautomat", "🕹️", 18, False),
    ("moebel-popcorn", "moebel", "Popcornmaschine", "🍿", 12, False),
    ("moebel-naehmaschine", "moebel", "Nähmaschine", "🧵", 12, False),
    ("spielzeug-zaubertafel", "spielzeug", "Zaubertafel", "🪄", 12, False),
    ("moebel-globus", "moebel", "Globus", "🌍", 12, False),
    ("moebel-tierkorb", "moebel", "Tierkörbchen", "🧺", 12, False),
    # 9.2: Mitbringsel aus den großen Spielen (abenteuer.py) - nicht zu kaufen, siehe NUR_SPIEL
    ("moebel-poster", "moebel", "Mein Poster", "🖼️", 0, False),
    ("moebel-kleiderstange", "moebel", "Kleiderstange", "👗", 0, False),
    ("moebel-modepokal", "moebel", "Mode-Pokal", "🏆", 0, False),
    ("moebel-zauberpokal", "moebel", "Zauberstift-Pokal", "🏆", 0, False),
    ("moebel-kristall", "moebel", "Leuchtkristall", "💎", 0, False),
    ("moebel-buddelschiff", "moebel", "Flaschenschiff", "⛵", 0, False),
    ("moebel-leuchtturm", "moebel", "Kleiner Leuchtturm", "🗼", 0, False),
    ("moebel-papagei", "moebel", "Papagei Pepe", "🦜", 0, False),
    ("moebel-schatztruhe", "moebel", "Schatztruhe", "🧰", 0, False),
    ("spielzeug-fuchs", "spielzeug", "Plüschfuchs", "🦊", 0, False),
    ("moebel-tierbild", "moebel", "Bild der Waldtiere", "🖼️", 0, False),
    # 9.3: Andenken aus allen übrigen Spielen
    ("moebel-eule", "moebel", "Weise Eule", "🦉", 0, False),
    ("moebel-kartenhaus", "moebel", "Kartenhaus", "🃏", 0, False),
    ("moebel-viererspiel", "moebel", "Vier-gewinnt-Spiel", "🔴", 0, False),
    ("moebel-drachenei", "moebel", "Drachenei", "🥚", 0, False),
    ("moebel-zauberwuerfel", "moebel", "Zauberwürfel", "🧊", 0, False),
    ("spielzeug-roboter", "spielzeug", "Roboter Robbi", "🤖", 0, False),
    ("moebel-sonnenblume", "moebel", "Sonnenblume Susi", "🌻", 0, False),
    ("moebel-schubkarre", "moebel", "Volle Schubkarre", "🥕", 0, False),
    ("moebel-lebkuchenhaus", "moebel", "Lebkuchenhaus", "🏠", 0, False),
    ("moebel-bonbonmaschine", "moebel", "Bonbon-Automat", "🍬", 0, False),
    ("moebel-ritter", "moebel", "Ritter Rudi", "🛡️", 0, False),
    ("spielzeug-drache", "spielzeug", "Drache Dodo", "🐉", 0, False),
    ("moebel-sternenglas", "moebel", "Glas voller Sterne", "⭐", 0, False),
    ("moebel-regenbogen", "moebel", "Regenbogen", "🌈", 0, False),
    ("moebel-lupe", "moebel", "Große Lupe", "🔍", 0, False),
    ("moebel-detektivkoffer", "moebel", "Detektivkoffer", "💼", 0, False),
    ("moebel-goldmikro", "moebel", "Goldenes Mikrofon", "🎤", 0, False),
    ("moebel-megafon", "moebel", "Megafon", "📣", 0, False),
    ("moebel-medaillen", "moebel", "Medaillenwand", "🥇", 0, False),
    ("moebel-pinselglas", "moebel", "Pinselglas", "🖌️", 0, False),
    ("moebel-konsole", "moebel", "Alte Spielkonsole", "🎮", 0, False),
    ("moebel-pixelpokal", "moebel", "Pixel-Pokal", "🏆", 0, False),
    ("moebel-pixelherz", "moebel", "Pixel-Herz", "❤️", 0, False),
    ("moebel-tourkoffer", "moebel", "Tour-Koffer", "🧳", 0, False),
    ("moebel-bandposter", "moebel", "Band-Poster", "🖼️", 0, False),
    ("moebel-goldplatte", "moebel", "Goldene Schallplatte", "💿", 0, False),
    ("moebel-tourbus", "moebel", "Tourbus", "🚌", 0, False),
    ("moebel-kuschelkorb", "moebel", "Kuschelkorb", "🧺", 0, False),
    ("spielzeug-einhorn", "spielzeug", "Einhorn Emmi", "🦄", 0, False),
    ("moebel-zauberbuch", "moebel", "Zauberbuch", "📖", 0, False),
    ("moebel-wolkenlampe", "moebel", "Wolkenlampe", "☁️", 0, False),
    ("moebel-schneiderpuppe", "moebel", "Schneiderpuppe", "👗", 0, False),
    ("moebel-modekrone", "moebel", "Krone der Mode", "👑", 0, False),
    ("moebel-schatzvitrine", "moebel", "Schatzvitrine", "🗄️", 0, False),
    ("moebel-wal", "moebel", "Wal Walter", "🐋", 0, False),
    ("moebel-zeitkapsel", "moebel", "Zeitkapsel", "⏳", 0, False),
    ("moebel-schneekugel", "moebel", "Schneekugel", "🔮", 0, False),
    ("moebel-geschenkturm", "moebel", "Geschenkturm", "🎁", 0, False),
    ("spielzeug-huepfball", "spielzeug", "Hüpfball", "🟠", 0, False),
    ("moebel-trampolin", "moebel", "Trampolin", "🤸", 0, False),
    ("moebel-fitpokal", "moebel", "Fit-Pokal", "🏆", 0, False),
    ("moebel-regenbogenkorb", "moebel", "Regenbogenkorb", "🍎", 0, False),      # v10: hieß wie der Obstkorb aus dem Shop
    # 10.0
    ("moebel-zauberhut", "moebel", "Zauberhut", "🎩", 0, False),
    ("moebel-werkzeugkasten", "moebel", "Werkzeugkasten", "🧰", 0, False),
    ("moebel-siegerboot", "moebel", "Siegerboot", "⛵", 0, False),
    ("spielzeug-panda", "spielzeug", "Panda Pao", "🐼", 0, False),
]
KATALOG_IDS = {k[0] for k in KATALOG}
# 6.9.37: Franzis Level schalten nur bei Level 2-4 Gegenstände frei, danach je Level einen neuen Raum.
# Diese Dinge gibt es nur als Level-Belohnung (nicht im Shop); alles andere nur im Shop.
LEVEL_BELOHNUNG = [(2, "raum-hell"), (3, "raum-probe"), (4, "raum-garten"), (5, "raum-kueche"), (6, "raum-spiel"), (7, "raum-bad"),
                   (10, "kleid-gold"), (25, "franzi-wachsen-1")]     # 8.0.94: Franzi wächst nur EINMAL, bei Level 25
# 6.9.59: Level bringen nur noch Räume und die goldene Franzi, die bei Level 10 und 20 wächst - lange Ziel
# 6.9.44: Räume brauchen außer dem Level auch Sammeltage (Tage mit mindestens einem Stern) - Raum 3 dauert 1-2 Wochen,
# auch wenn an einem Tag viele Sterne kommen
MIN_TAGE = {"raum-hell": 4, "raum-probe": 10, "raum-garten": 15, "raum-kueche": 20, "raum-spiel": 25, "raum-bad": 30}
NUR_LEVEL = {item: lv for lv, item in LEVEL_BELOHNUNG}
# 9.2: gibt es nur in einem der großen Spiele
NACHT_RAEUME = ("raum-zimmer", "raum-hell", "raum-spiel")          # v10: davon gibt es Nachtbilder (werkzeuge/nachtzimmer.py)
NUR_SPIEL = {"moebel-poster": "Modeatelier", "moebel-kleiderstange": "Modeatelier", "moebel-modepokal": "Modeatelier", "moebel-zauberpokal": "Der Zauberstift",
             "moebel-kristall": "Der Zauberstift", "moebel-buddelschiff": "Inselreise", "moebel-leuchtturm": "Inselreise", "moebel-papagei": "Inselreise",
             "moebel-schatztruhe": "Inselreise", "spielzeug-fuchs": "Tierrettung", "moebel-tierbild": "Tierrettung",
             "moebel-eule": "Memory", "moebel-kartenhaus": "Memory", "moebel-viererspiel": "Vier in einer Reihe", "moebel-drachenei": "Vier in einer Reihe",
             "moebel-zauberwuerfel": "Schiebe-Puzzle", "spielzeug-roboter": "Schiebe-Puzzle", "moebel-sonnenblume": "Franzis Garten",
             "moebel-schubkarre": "Franzis Garten", "moebel-lebkuchenhaus": "Keks-Wache", "moebel-bonbonmaschine": "Keks-Wache", "moebel-ritter": "3D-Labyrinth",
             "spielzeug-drache": "3D-Labyrinth", "moebel-sternenglas": "Franzi hüpft", "moebel-regenbogen": "Franzi hüpft", "moebel-lupe": "Detektiv & Abenteuer",
             "moebel-detektivkoffer": "Detektiv & Abenteuer", "moebel-goldmikro": "Karaoke", "moebel-megafon": "Stimm-Spiele",
             "moebel-medaillen": "Mit Handys spielen", "moebel-pinselglas": "Malen", "moebel-konsole": "Retro-Spiele", "moebel-pixelpokal": "Retro-Spiele",
             "moebel-pixelherz": "Retro-Spiele", "moebel-tourkoffer": "Band-Tournee", "moebel-bandposter": "Band-Tournee", "moebel-goldplatte": "Band-Tournee",
             "moebel-tourbus": "Band-Tournee",
             "moebel-kuschelkorb": "Tierrettung", "spielzeug-einhorn": "Tierrettung", "moebel-zauberbuch": "Der Zauberstift", "moebel-wolkenlampe": "Der Zauberstift",
             "moebel-schneiderpuppe": "Modeatelier", "moebel-modekrone": "Modeatelier", "moebel-schatzvitrine": "Inselreise", "moebel-wal": "Inselreise",
             "moebel-zeitkapsel": "Meine Schatzkiste", "moebel-schneekugel": "Meine Schatzkiste", "moebel-geschenkturm": "Meine Schatzkiste",
             "spielzeug-huepfball": "Fit mit Franzi", "moebel-trampolin": "Fit mit Franzi", "moebel-fitpokal": "Fit mit Franzi", "moebel-regenbogenkorb": "Fit mit Franzi",
             "moebel-zauberhut": "Der Zauberstift", "moebel-werkzeugkasten": "Der Zauberstift", "moebel-siegerboot": "Inselreise", "spielzeug-panda": "Tierrettung"}
NICHT_KAUFBAR = set(NUR_LEVEL) | set(NUR_SPIEL)
KLEIDUNG_IDS = {k[0] for k in KATALOG if k[1] == "kleidung"}
# 6.9.12: an welcher Stelle ein Kleidungsstück sitzt - ein neues ersetzt das alte an derselben Stelle
KLEIDUNG_TEIL = {"kleid-krone": "hut", "kleid-zauberhut": "hut", "kleid-muetze": "hut", "kleid-brille": "brille",
                 "kleid-rundbrille": "brille", "kleid-taucher": "brille", "kleid-schleife": "extra", "kleid-schal": "extra",
                 "kleid-stern": "extra", "kleid-blume": "extra", "kleid-blau": "farbe", "kleid-gruen": "farbe",
                 "kleid-lila": "farbe", "kleid-gold": "farbe",
                 "franzi-wachsen-1": "groesse"}
PREIS_MAX = 999

AKTIONEN = {
    #            hunger sauber energie glueck  nähe  zug
    "fuettern":  (35, -4, 0, 4, 1, None),
    "waschen":   (0, 45, -3, 2, 1, "stolz"),
    "streicheln": (0, 0, 0, 12, 2, "verschmust"),
    "schlafen":  (-3, 0, 45, 3, 1, None),
    "ball":      (-6, -5, -10, 15, 1, "verspielt"),
}
AKTION_RUHE = {"streicheln": 12, "schlafen": 10, "waschen": 4, "fuettern": 2, "ball": -6}     # 8.0.27
SPIEL_ZUG = {"spiel-memory": "neugierig", "spiel-stimme": "verspielt", "spiel-huepfen": "wild",
             "spiel-bassabenteuer": "verspielt", "spiel-lieder": "verspielt"}   # 8.1: statt der Musik-Akademie (spiel-bass); ohne Snake & Co.
# 6.9.59: Spiele, die ein Gegenstand im Zimmer startet (Mikrofon, Gitarre)
SPIEL_DURCH = {"spiel-stimme": ("moebel-mikrofon",), "spiel-bassabenteuer": ("spielzeug-gitarre", "moebel-gitarrenwand"),
               "spiel-lieder": ("spielzeug-keyboard",), "spiel-memory": ("spielzeug-puzzle",)}
SPIEL_NAMEN = {"spiel-bassabenteuer": "Bass spielen", "spiel-lieder": "Musik machen im Musikstudio"}   # 8.1: Spiele ohne eigenes Ding im Katalog
ALTE_SPIELE = {"spiel-bass": "spiel-bassabenteuer"}       # 8.1: Musik-Akademie entfernt - Zähler und Rekorde ziehen um
# 6.9.60: Gegenstände im aktuellen Raum verstärken die Pflege (Obstkorb beim Füttern, Kuscheltiere beim Streicheln …)
DING_BONUS = {"fuettern": (("moebel-obstkorb", "moebel-regenbogenkorb", "moebel-esstisch", "spielzeug-kuchen", "moebel-napf"), "hunger", 8),
              "streicheln": (("spielzeug-teddy", "spielzeug-hase", "moebel-kissen"), "glueck", 6),
              "schlafen": (("moebel-bett", "moebel-kissen", "moebel-nachttisch"), "energie", 8),
              "waschen": (("moebel-badeente",), "sauber", 8),
              "ball": (("spielzeug-rutsche", "spielzeug-schaukel", "spielzeug-sandkasten"), "glueck", 6)}
# 6.9.13: diese Spielzimmer-Kacheln verschwinden aus dem Spiele-Bereich, solange Franzi eingeschaltet ist
# 8.1: Snake, Drei gewinnt, Farben-Echo und die Korb-Fangen-Kachel gibt es nicht mehr; die Stimm-Spiele haben gar keine
# Kachel mehr (SPIELZIMMER „nur_franzi“) - Korb-Fangen steckt weiter in Franzis Füttern.
UMGEZOGEN = ("spiel-memory", "spiel-stimme", "spiel-huepfen")


def _zahl(wert, von, bis):
    return isinstance(wert, int) and not isinstance(wert, bool) and von <= wert <= bis


def _tag_monat(text):
    """„07.03.“ oder „7.3.“ -> (7, 3), sonst None."""
    teile = [t for t in str(text).strip().split(".") if t]
    if len(teile) != 2 or not all(t.isdigit() for t in teile):
        return None
    tag, monat = int(teile[0]), int(teile[1])
    try:
        datetime(2024, monat, tag)                      # Schaltjahr: 29.02. ist erlaubt
    except ValueError:
        return None
    return tag, monat


def einstellungen(roh):
    d = dict(VORGABE, **{k: v for k, v in (roh or {}).items() if k in VORGABE})
    d["preise"] = {k: v for k, v in (d.get("preise") or {}).items() if k in KATALOG_IDS and _zahl(v, 0, PREIS_MAX)}
    d["aus"] = [k for k in (d.get("aus") if isinstance(d.get("aus"), list) else []) if k in KATALOG_IDS]
    if isinstance(d.get("angebote"), list):
        d["angebote"] = [a for a in d["angebote"] if not isinstance(a, dict) or a.get("art") not in ALTE_ARTEN]
    d["faktor"] = d["faktor"] if _zahl(d.get("faktor"), 25, 400) else 100
    d["woche_angebot"] = d.get("woche_angebot") is True
    d["laerm"] = d.get("laerm") is True
    d["laerm_tv"], d["laerm_telegram"] = d.get("laerm_tv") is not False, d.get("laerm_telegram") is True      # 9.0.11
    d["laerm_stufe"] = d.get("laerm_stufe") if d.get("laerm_stufe") in ("niedrig", "mittel", "hoch") else "mittel"
    return d


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - set(VORGABE):
        raise ValueError("Franzi: unbekannte Felder.")
    d = einstellungen(roh)
    if not isinstance(d["aktiv"], bool):
        raise ValueError("Franzi: an oder aus.")
    from . import sprueche
    sprueche.pruefe(roh.get("sprueche"))
    if not isinstance(d.get("schule", True), bool):          # 8.0.234: Franzi geht zur Schule
        raise ValueError("Franzi: Schule an oder aus.")
    if not isinstance(d.get("schreck", False), bool):        # 8.0.238: Franzi erschrickt bei lautem Krach (8.1: ab Werk aus)
        raise ValueError("Franzi: Erschrecken an oder aus.")
    if not _zahl(d["abenteuer_tage"], 1, 60):
        raise ValueError("Franzi: Abenteuer-Pause 1 bis 60 Tage.")
    g = d["geburtstag"]
    if not isinstance(g, str) or (g and not _tag_monat(g)):
        raise ValueError("Franzi: Geburtstag als TT.MM. (z. B. 07.03.) oder leer.")
    preise = roh.get("preise", {})
    if not isinstance(preise, dict) or any(k not in KATALOG_IDS or not _zahl(v, 0, PREIS_MAX) for k, v in preise.items()):
        raise ValueError("Franzi: Preise 0 bis %d Diamanten." % PREIS_MAX)
    aus = roh.get("aus", [])
    if not isinstance(aus, list) or any(k not in KATALOG_IDS for k in aus):
        raise ValueError("Franzi: unbekannte Dinge zum Ausblenden.")
    if not _zahl(roh.get("faktor", 100), 25, 400):
        raise ValueError("Franzi: alle Preise 25 bis 400 %.")
    if not isinstance(roh.get("woche_angebot", False), bool):
        raise ValueError("Franzi: Angebot der Woche an oder aus.")
    if not isinstance(roh.get("laerm", False), bool) or roh.get("laerm_stufe", "mittel") not in ("niedrig", "mittel", "hoch"):
        raise ValueError("Franzi: Lärm-Wache an/aus, Empfindlichkeit niedrig, mittel oder hoch.")
    if not isinstance(roh.get("laerm_tv", True), bool) or not isinstance(roh.get("laerm_telegram", False), bool):
        raise ValueError("Franzi: Bitte am Fernseher und Nachricht bei Lärm an oder aus.")
    if not isinstance(d["angebote"], list) or len(d["angebote"]) > ANGEBOTE_MAX:
        raise ValueError("Franzi: höchstens %d Angebote." % ANGEBOTE_MAX)
    nummern = set()
    for a in d["angebote"]:
        if not isinstance(a, dict) or set(a) - {"nr", "name", "symbol", "art", "minuten", "preis", "pro_woche", "aktiv", "von", "bis"}:
            raise ValueError("Franzi: Angebot unvollständig.")
        if not _zahl(a.get("nr"), 1, 9999) or a["nr"] in nummern:
            raise ValueError("Franzi: Angebot-Nummer doppelt.")
        nummern.add(a["nr"])
        if not isinstance(a.get("name"), str) or not 1 <= len(a["name"].strip()) <= 60:
            raise ValueError("Franzi: Angebot braucht einen Namen (bis 60 Zeichen).")
        if a.get("art") not in ANGEBOT_ARTEN:
            raise ValueError("Franzi: unbekannte Angebots-Art.")
        if not _zahl(a.get("preis"), 1, PREIS_MAX):
            raise ValueError("Franzi: Preis 1 bis %d Diamanten." % PREIS_MAX)
        if not _zahl(a.get("pro_woche", 1), 0, 50):
            raise ValueError("Franzi: höchstens 50 je Woche (0 = unbegrenzt).")
        if not isinstance(a.get("aktiv", True), bool) or not isinstance(a.get("symbol", "🎁"), str) or len(a.get("symbol", "🎁")) > 8:
            raise ValueError("Franzi: Angebot an/aus und Symbol prüfen.")
    return d


def grundpreis(einst, item):
    """Preis aus dem Katalog bzw. eigener Preis der Eltern - mit dem Faktor für alle Preise (8.0.16)."""
    if item in einst["preise"]:
        return einst["preise"][item]
    roh = next(k[4] for k in KATALOG if k[0] == item)
    return max(1, round(roh * einst.get("faktor", 100) / 100)) if roh else 0


def woche_angebot(einst, z, jetzt):
    """8.0.16: Angebot der Woche - ein Ding (nicht im Besitz, nicht ausgeblendet, kaufbar) zum halben Preis, je Woche anders."""
    if not einst.get("woche_angebot"):
        return None
    besitz = set((z or {}).get("besitz") or [])
    frei = [k[0] for k in KATALOG if k[4] and k[0] not in besitz and k[0] not in NICHT_KAUFBAR and k[0] not in einst.get("aus", [])
            and k[1] != "spiel" and not raum_fehlt(z or {"besitz": []}, k[0])]
    if not frei:
        return None
    j, w, _ = jetzt.isocalendar()
    return frei[(j * 53 + w) % len(frei)]


def preis(einst, item, z=None, jetzt=None):
    p = grundpreis(einst, item)
    if jetzt is not None and item == woche_angebot(einst, z, jetzt):
        p = max(1, p // 2)
    return p


# ------------------------------------------------------------------ Zustand
def neu(jetzt):
    return {"werte": {w: 80.0 for w in WERTE}, "stand": jetzt.isoformat(timespec="seconds"), "naehe": 10,
            "zuege": {z: 0 for z in ZUEGE}, "tagebuch": [], "besitz": [k[0] for k in KATALOG if k[5]],
            "angezogen": [], "zimmer": {"raum-zimmer": {"moebel-bett": [16, 17, 1], "spielzeug-ball": [76, 3, 2]}}, "raum": "raum-zimmer", "abenteuer": None,
            "start": jetzt.date().isoformat(), "letzter_besuch": jetzt.isoformat(timespec="seconds"), "gekauft": {}, "gekauft_am": {}}


def _vollstaendig(z, jetzt):
    if not isinstance(z, dict) or "werte" not in z:
        z = neu(jetzt)
        notiere(z, jetzt, "hallo", "Hallo! Ich bin Franzi. Schön, dass du da bist!")
    basis = neu(jetzt)
    for k, v in basis.items():
        z.setdefault(k, v)
    for k in [k for k, v in z["gekauft"].items() if not isinstance(v, dict)]:      # 8.0.16: Kaufdatum lag bei den Wochen
        z["gekauft_am"].setdefault(k, z["gekauft"].pop(k))
    for w in WERTE:
        z["werte"].setdefault(w, 80.0)
    for g in ZUEGE:
        z["zuege"].setdefault(g, 0)
    for raum, plaetze in list((z.get("zimmer") or {}).items()):        # 6.9.36: alte Platznamen umziehen
        if any(isinstance(v, str) for v in plaetze.values()):           # 6.9.54: feste Plätze -> freie Lage [x, y, Reihenfolge]
            neu_ = {}
            for n, (p, i) in enumerate(plaetze.items()):
                p = ALTE_PLAETZE.get(p, p)
                if isinstance(i, str) and p in PLATZ_LAGE:
                    neu_[i] = [*PLATZ_LAGE[p], n + 1]
            z["zimmer"][raum] = neu_
    return z


def notiere(z, jetzt, art, text):
    z["tagebuch"].append({"zeit": jetzt.isoformat(timespec="minutes"), "art": art, "text": text})
    del z["tagebuch"][:-TAGEBUCH_MAX]


def _nacht(stunde):
    ab, bis = NACHT
    return stunde >= ab or stunde < bis


def altern(z, jetzt):
    """Werte bis jetzt fortschreiben (stundenweise, nachts kaum Abbau, Energie steigt im Schlaf)."""
    try:
        stand = datetime.fromisoformat(z["stand"])
    except (KeyError, TypeError, ValueError):
        stand = jetzt
    if stand > jetzt:
        stand = jetzt
    t = stand
    while t < jetzt:
        schritt = min(timedelta(hours=1), jetzt - t)
        h = schritt.total_seconds() / 3600
        nacht = _nacht(t.hour)
        wirkung = ding_wirkung(z)
        for w in WERTE:
            ab = ABBAU_STUNDE[w] * h * (NACHT_FAKTOR if nacht else 1)
            if w == "energie" and nacht:
                ab = -8 * h                                     # schläft und tankt auf
            ab -= wirkung.get(w, 0) * h * (0.3 if nacht else 1)   # 8.0.27: Gegenstände (nachts kaum)
            z["werte"][w] = max(0.0, min(100.0, z["werte"][w] - ab))
        t += schritt
        if (jetzt - t).days > 30:                               # sehr lange weg: Rest auf einmal
            t = jetzt
    z["stand"] = jetzt.isoformat(timespec="seconds")
    return z


def ding_wirkung(z):
    """8.0.27: Wirkung aller aufgestellten Gegenstände je Stunde {wert: plus} - begrenzt; ein zu volles Zimmer nervt."""
    summe = {}
    for raum, dinge in (z.get("zimmer") or {}).items():
        for item in dinge:
            for w, v in DING_WIRKUNG.get(item, {}).items():
                summe[w] = summe.get(w, 0) + v
        if len(dinge) > ZU_VOLL:
            summe["ruhe"] = summe.get("ruhe", 0) - (len(dinge) - ZU_VOLL) * 0.5
    return {w: max(-WIRKUNG_MAX, min(WIRKUNG_MAX, v)) for w, v in summe.items()}


def fernsehzeit(zustand, jetzt, minuten, art="tv"):
    """6.9.59: Das Kind war `minuten` aktiv am Fernseher - Franzi hat mitgemacht und wird hungrig und müde.
    8.0.27: art = gaming (stresst, macht Spaß), lernen (ruhig, neugierig) oder tv."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    extra = ART_STUNDE.get(art, {})
    for w in WERTE:
        z["werte"][w] = max(0.0, min(100.0, z["werte"][w] - (TV_STUNDE[w] + extra.get(w, 0)) * minuten / 60))
    if art == "lernen":
        z["lernen_tag"] = {"tag": jetzt.date().isoformat(), "min": ((z.get("lernen_tag") or {}).get("min", 0) if (z.get("lernen_tag") or {}).get("tag") == jetzt.date().isoformat() else 0) + minuten}
        if z["lernen_tag"]["min"] >= 15 and not z["lernen_tag"].get("gesagt"):
            z["lernen_tag"]["gesagt"] = True
            erlebnis_anwenden(z, jetzt, "gelernt")
    elif art == "gaming" and z["werte"]["ruhe"] < 30 and not _bis(z, "gestresst_gesagt", jetzt):
        z["gestresst_gesagt"] = (jetzt + timedelta(hours=3)).isoformat(timespec="seconds")
        z["reaktion"] = {"text": "Puh, so viel Zocken – mir schwirrt der Kopf! Machen wir mal was Ruhiges?", "gesicht": "schwindelig"}
    return z


# 8.0.27: Erlebnisse aus dem Alltag des Kindes (wenn Franzi an ist) - Werte, Gefühl, Satz, Tagebuch
#           hunger sauber energie glueck ruhe  nähe  zug          gefühl (Stunden)       Satz
ERLEBNISSE = {
    "liste":    (0, 0, 0, 15, 8, 2, "stolz", ("stolz", 2), "Juhu, Liste geschafft! Ich bin sooo stolz auf dich! 🌟"),
    "aufgabe":  (0, 0, 0, 8, 3, 1, "stolz", ("stolz", 1), "Aufgabe erledigt – du bist echt super!"),
    "lesen":    (0, 0, 0, 6, 10, 2, "neugierig", ("neugierig", 2), "Du hast mir vorgelesen – das war so schön!"),
    "gelernt":  (0, 0, -3, 8, 6, 1, "neugierig", ("neugierig", 2), "Wir haben heute schon so viel gelernt! Mein Kopf ist ganz voll Wissen."),
    "nachricht": (0, 0, 0, 2, 0, 0, None, None, None),
    "aufstehen": (0, 0, 10, 4, 0, 1, None, None, "Guten Morgen, du Frühaufsteher! ☀️"),
    "pause":    (0, 0, 8, 5, 10, 0, "wild", None, "Bewegung tut gut – ich bin wieder ganz wach!"),
}


def erlebnis_anwenden(z, jetzt, art, menge=1):
    e = ERLEBNISSE.get(art)
    if not e:
        return z
    faktor = max(0.2, min(3.0, float(menge)))
    for w, plus in zip(WERTE, e[:5]):
        z["werte"][w] = max(0.0, min(100.0, z["werte"][w] + plus * faktor))
    z["naehe"] = min(100, z["naehe"] + e[5])
    if e[6]:
        z["zuege"][e[6]] += 1
    if e[7]:
        z["%s_bis" % e[7][0]] = (jetzt + timedelta(hours=e[7][1])).isoformat(timespec="seconds")
    if e[8]:
        z["reaktion"] = {"text": e[8], "gesicht": {"stolz": "jubel", "neugierig": "staunen"}.get((e[7] or [None])[0], "froh")}
        tag = jetzt.date().isoformat()
        schon = z.setdefault("erlebt", {})
        if schon.get(art) != tag:                         # je Art höchstens einmal am Tag ins Tagebuch
            schon[art] = tag
            notiere(z, jetzt, "alltag", e[8])
    return z


def erlebnis(zustand, jetzt, art, menge=1):
    """8.0.27: Etwas aus dem Alltag des Kindes (Mein Tag, Lesen, Lernen …) wirkt auf Franzi."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if art == "nachricht":
        tag = jetzt.date().isoformat()
        n = z.setdefault("nachrichten_tag", {})
        if n.get("tag") != tag:
            n.clear(); n.update({"tag": tag, "n": 0})
        n["n"] += 1
        if n["n"] > 5:                                    # Glück durch Nachrichten höchstens 5-mal am Tag
            return z
    return erlebnis_anwenden(z, jetzt, art, menge)


def _bis(z, feld, jetzt):
    try:
        return bool(z.get(feld)) and datetime.fromisoformat(z[feld]) > jetzt
    except (TypeError, ValueError):
        return False


# 8.0.110: harmlose Wehwehchen - Schnupfen (lange ungepflegt) oder Bauchweh (zu viel Süßes); Doktor spielen hilft,
# sonst ist es nach einem Tag von selbst vorbei. Keine Strafe, höchstens einmal je KRANK_PAUSE_TAGE.
KRANK = {"schnupfen": ("🤧", "Hatschi! Ich glaube, ich hab Schnupfen … spielst du Doktor mit mir?"),
         "bauchweh": ("🤢", "Aua, mein Bauch … das war wohl zu viel Süßes. Spielst du Doktor mit mir?")}
KRANK_STUNDEN = 24
KRANK_PAUSE_TAGE = 7


def krank(z, jetzt):
    """Aktuelles Wehwehchen ("schnupfen"/"bauchweh") oder None; nach KRANK_STUNDEN von selbst vorbei."""
    k = z.get("krank")
    if not isinstance(k, dict) or k.get("art") not in KRANK:
        return None
    try:
        if jetzt - datetime.fromisoformat(k["seit"]) >= timedelta(hours=KRANK_STUNDEN):
            z.pop("krank", None)
            notiere(z, jetzt, "gesund", "Wieder ganz gesund! 💪")
            return None
    except (KeyError, TypeError, ValueError):
        z.pop("krank", None)
        return None
    return k["art"]


def krank_tv(z, jetzt):
    """9.0.10: Wehwehchen für den Fernseher. Auch bei der Laune „krank“ der Eltern hat Franzi Schnupfen, bis der Doktor da war."""
    return krank(z, jetzt) or ("schnupfen" if laune(z, jetzt) == "krank" and not z["laune"].get("getroestet") else None)


def krank_werden(z, jetzt, art):
    if krank(z, jetzt) or z.get("abenteuer"):
        return False
    try:
        if jetzt - datetime.fromisoformat(z["krank_zuletzt"]) < timedelta(days=KRANK_PAUSE_TAGE):
            return False
    except (KeyError, TypeError, ValueError):
        pass
    z["krank"] = {"art": art, "seit": jetzt.isoformat(timespec="seconds")}
    z["krank_zuletzt"] = z["krank"]["seit"]
    notiere(z, jetzt, "krank", {"schnupfen": "Franzi hat Schnupfen bekommen. 🤧", "bauchweh": "Franzi hat Bauchweh. 🤢"}[art])
    return True


def doktor(zustand, jetzt, geschafft=True):
    """Doktor-Spiel zu Ende: Wehwehchen weg, Franzi ist dankbar."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    art = krank(z, jetzt)
    if krank_tv(z, jetzt) and not art:                     # Laune der Eltern: Der Doktor hilft, die Laune selbst beenden die Eltern
        if geschafft:
            z["laune"]["getroestet"] = True
            z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 10)
            _reaktion(z, "Danke, Frau Doktor! Jetzt ruhe ich mich noch ein bisschen aus. 💛", "jubel")
        return z
    if not art:
        _reaktion(z, "Danke, Frau Doktor – mir geht's prima! 😊", "froh")
        return z
    if geschafft:
        z.pop("krank", None)
        z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 10)
        z["naehe"] = min(100, z["naehe"] + 3)
        notiere(z, jetzt, "gesund", "Du hast mich gesund gepflegt – danke! 💛")
        _reaktion(z, "Schon viel besser! Du bist die beste Ärztin der Welt! 💛", "jubel")
    return z


def pst_geschafft(zustand, jetzt, geschafft=True):
    """8.0.122: „Pst – leise zudecken“ geschafft: Franzi schläft ruhiger (Ruhe, Glück). Die Belohnung gibt es einmal am Tag."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if not geschafft:
        return z
    tag = jetzt.date().isoformat()
    if z.get("pst_tag") == tag:
        _reaktion(z, "Zzz … *schmatz* … (Franzi kuschelt sich tiefer in die Decke)", "schlaf")
        return z
    z["pst_tag"] = tag
    z["werte"]["ruhe"] = min(100.0, z["werte"].get("ruhe", 50) + 15)
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 5)
    z["naehe"] = min(100, z["naehe"] + 1)
    notiere(z, jetzt, "pst", "Du hast mich ganz leise zugedeckt – ich habe herrlich geschlafen. 💤")
    _reaktion(z, "Zzz … Teddy … Nachtlicht … Decke … *lächelt im Schlaf* 💤", "schlaf")
    return z


# 8.0.111: Tricks - täglich ein Trick-Training (zählt einmal am Tag); nach genug Übungstagen kann Franzi den Trick und
# zeigt ihn ab und zu von selbst. Etwa ein neuer Trick pro Woche, wenn man jeden Tag übt.
TRICKS = [("winken", "Winken", "👋", 2), ("huepfen", "Freudensprung", "🦘", 3), ("purzelbaum", "Purzelbaum", "🤸", 5),
          ("tanzen", "Tänzchen", "💃", 6), ("rad", "Radschlagen", "🎡", 7), ("zaubern", "Zaubertrick", "🎩", 8),
          ("jonglieren", "Jonglieren", "🤹", 9), ("verbeugen", "Große Verbeugung", "🎭", 10)]


def _tricks(z):
    t = z.get("tricks")
    if not isinstance(t, dict):
        t = z["tricks"] = {"gelernt": [], "uebung": 0, "tag": ""}
    t["gelernt"] = [x for x in t.get("gelernt", []) if any(x == k[0] for k in TRICKS)]
    return t


def tricks_info(z, jetzt):
    t = _tricks(z)
    naechster = next((k for k in TRICKS if k[0] not in t["gelernt"]), None)
    gelernt = [k for k in TRICKS if k[0] in t["gelernt"]]
    zeigen = gelernt[(jetzt.hour * 12 + jetzt.minute // 5) % len(gelernt)][0] if gelernt else None
    return {"gelernt": [{"id": k[0], "name": k[1], "symbol": k[2]} for k in gelernt],
            "naechster": {"id": naechster[0], "name": naechster[1], "symbol": naechster[2], "uebung": t["uebung"], "noetig": naechster[3]} if naechster else None,
            "heute_geuebt": t.get("tag") == jetzt.date().isoformat(), "zeigen": zeigen}


# 8.0.119: Liederbox - Sebastians Routine-Lieder (Klang-Ordner „Timer- & Routine-Musik“). Je öfter gehört, desto höher die
# Stufe und desto mehr Lieder sind frei (Reihenfolge: Kategorien/Unterordner und Lieder wie im Ordner). Stufe 5 = alle.
LIEDERBOX_STUFEN = ((0, 4), (6, 8), (15, 14), (30, 22), (50, None))     # (gehört ab, freie Lieder)
LIEDERBOX_TAG_MAX = 12
# 8.0.285: Danach kommen die Band-Songs (Bass-Bühne) dazu - erst wenn alle Routine-Lieder frei sind, dann einer je 5× Hören.
LIEDERBOX_BAND_JE = 5


def liederbox_info(z, band=0):
    lb = z.get("liederbox") or {}
    n = int(lb.get("gehoert", 0))
    stufe = max(i for i, (ab, _) in enumerate(LIEDERBOX_STUFEN) if n >= ab) + 1
    naechste = LIEDERBOX_STUFEN[stufe][0] - n if stufe < len(LIEDERBOX_STUFEN) else None
    alle_ab = LIEDERBOX_STUFEN[-1][0]
    band_frei = 0 if n < alle_ab else min(int(band), 1 + (n - alle_ab) // LIEDERBOX_BAND_JE)
    if naechste is None and band_frei < band:
        naechste = alle_ab + band_frei * LIEDERBOX_BAND_JE - n
    return {"stufe": stufe, "frei": LIEDERBOX_STUFEN[stufe - 1][1], "gehoert": n, "naechste": naechste, "band_frei": band_frei}


def lied_gehoert(zustand, jetzt, band=0):
    """Ein Lied aus der Liederbox lief an - zählt höchstens 12-mal am Tag, kann eine neue Stufe freischalten."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if "spielzeug-liederbox" not in z["besitz"]:
        return z
    lb = z.setdefault("liederbox", {"gehoert": 0, "tag": "", "heute": 0})
    heute = jetzt.date().isoformat()
    if lb.get("tag") != heute:
        lb["tag"], lb["heute"] = heute, 0
    if lb["heute"] >= LIEDERBOX_TAG_MAX:
        return z
    vorher = liederbox_info(z, band)
    lb["heute"] += 1
    lb["gehoert"] = int(lb.get("gehoert", 0)) + 1
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 1)
    nachher = liederbox_info(z, band)
    if nachher["stufe"] > vorher["stufe"]:
        _reaktion(z, "Meine Liederbox ist eine Stufe gewachsen – jetzt kenne ich neue Lieder! 🎵", "jubel")
    elif nachher["band_frei"] > vorher["band_frei"]:                 # 8.0.285
        _reaktion(z, "Hör mal – in meiner Liederbox rockt jetzt ein neuer Band-Song! 🤘", "jubel")
    return z


# 8.0.287: Mit Franzi reden - Ja/Nein-Fragen (per Knopf oder Sprache). Antworten auf Kennenlern-Fragen merkt sie sich
# („kennt“: Frage-Kennung -> ja/nein) und erzählt später davon. Geredet zählt bis zu GESPRAECH_TAG_MAX-mal am Tag.
KENNEN_MAX = 120
KENNEN_ID = re.compile(r"[a-z0-9-]{1,30}")
GESPRAECH_TAG_MAX = 3


def gespraech_antwort(zustand, jetzt, frage, wert):
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if not isinstance(frage, str) or not KENNEN_ID.fullmatch(frage) or wert not in ("ja", "nein", "weiss-nicht"):
        raise ValueError("Diese Antwort kennt Franzi nicht.")
    k = z.setdefault("kennt", {})
    if wert != "weiss-nicht" and (frage in k or len(k) < KENNEN_MAX):
        k[frage] = wert == "ja"
    return z


def geredet(zustand, jetzt):
    """Ein Gespräch ist zu Ende: Franzi freut sich (Glück, Nähe) - zählt höchstens GESPRAECH_TAG_MAX-mal am Tag."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    g = z.setdefault("gespraech", {"tag": "", "heute": 0})
    heute = jetzt.date().isoformat()
    if g.get("tag") != heute:
        g["tag"], g["heute"] = heute, 0
    g["heute"] += 1
    if g["heute"] <= GESPRAECH_TAG_MAX:
        z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 6)
        z["naehe"] = min(100, z["naehe"] + 1)
        if g["heute"] == 1:
            notiere(z, jetzt, "reden", "Wir haben miteinander geredet. 💬")
    _reaktion(z, "Schön, dass wir geredet haben! 💛", "verliebt")
    return z


def trick_geuebt(zustand, jetzt, geschafft=True):
    """Trick-Training zu Ende. Zählt einmal am Tag; ist genug geübt, kann Franzi den nächsten Trick."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    t = _tricks(z)
    naechster = next((k for k in TRICKS if k[0] not in t["gelernt"]), None)
    if not naechster:
        _reaktion(z, "Ich kann schon alle Tricks! Schau mal, wie gut ich bin! 🌟", "jubel")
        return z
    heute = jetzt.date().isoformat()
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + (6 if geschafft else 2))
    z["werte"]["energie"] = max(0.0, z["werte"]["energie"] - 4)
    if not geschafft:
        _reaktion(z, "Fast! Wir üben einfach weiter. 💪", "froh")
        return z
    if t.get("tag") == heute:
        _reaktion(z, "Für heute haben wir genug geübt – morgen geht's weiter! 😊", "froh")
        return z
    t["tag"] = heute
    t["uebung"] += 1
    zaehlen(z, jetzt, "trick")                               # 8.0.111
    if t["uebung"] >= naechster[3]:
        t["gelernt"].append(naechster[0])
        t["uebung"] = 0
        z["naehe"] = min(100, z["naehe"] + 3)
        z["zuege"]["stolz"] += 1
        notiere(z, jetzt, "trick", "Neuer Trick gelernt: %s %s!" % (naechster[1], naechster[2]))
        _reaktion(z, "Juhuu, ich kann jetzt %s! %s Schau mal!" % (naechster[1], naechster[2]), "jubel")
        z["trick_neu"] = naechster[0]
    else:
        _reaktion(z, "Gut geübt! Noch %d Tag(e), dann kann ich %s. %s" % (naechster[3] - t["uebung"], naechster[1], naechster[2]), "jubel")
    return z


# 8.0.205: Die Eltern geben Franzi für eine Weile eine Laune vor (z. B. bockig wie das Kind). Sie überstimmt die berechnete
# Stimmung, bis die Zeit um ist oder die Eltern sie beenden. Werte, Sterne und Pflege bleiben unberührt.
LAUNEN = (("bockig", "😤", "Kein Bock"), ("traurig", "😢", "traurig"), ("gelangweilt", "🥱", "gelangweilt"),
          ("muede", "😴", "müde"), ("froehlich", "😊", "fröhlich"), ("aufgedreht", "🤪", "aufgedreht"),
          ("kuschelig", "🥰", "kuschelig"), ("stolz", "🤩", "stolz"), ("krank", "🤒", "krank (gespielt)"))   # 8.0.214: krank
# 8.0.214: Was die Laune am Fernseher bewirkt (für die Eltern-Auswahl; umgesetzt in kern.py)
LAUNE_FOLGEN = {"muede": "Spiele zu – nur Ruhiges (Filme, Bücher, Musik, Gute Nacht).",
                "traurig": "Spiele erst, wenn euer Kind Franzi getröstet (gestreichelt) hat.",
                "gelangweilt": "Doppelte Diamanten für Lern-Aufgaben und Bewegungspausen.",
                "aufgedreht": "Jede Spielrunde höchstens 10 Minuten, dann Pause.",
                "krank": "Tageszeiten halb so lang, solange sie krank ist. Euer Kind kann Doktor spielen.",
                "stolz": "Einmal Diamanten für euer Kind (Anzahl unter „Belohnungen“).",
                "bockig": "Franzi mag nicht spielen, Pflege erst nach Bitten.",
                "froehlich": "Nur Gesicht und Sätze.", "kuschelig": "Nur Gesicht und Sätze."}
# 9.0.10: Das erfährt das Kind, sobald die Laune gilt (Eingang und kurz auf dem Bildschirm) - sonst wundert es sich über Sperre oder Zeit
LAUNE_KIND = {"muede": "😴 Franzi ist müde. Spiele machen Pause – Filme, Bücher und Musik gehen.",
              "traurig": "😢 Franzi ist traurig. Geh zu ihr und streichle sie, dann gehen auch die Spiele wieder.",
              "gelangweilt": "🥱 Franzi ist langweilig. Lernen und Bewegen bringen jetzt doppelte Diamanten!",
              "aufgedreht": "🤪 Franzi ist aufgedreht. Nach 10 Minuten Spielen macht ihr zusammen eine Pause.",
              "krank": "🤒 Franzi ist krank und braucht Ruhe. Solange gibt es nur die halbe Zeit. Spielst du Doktor mit ihr?",
              "bockig": "😤 Franzi hat gerade keine Lust. Pflegen geht, wenn du lieb bittest."}
LAUNE_MAX_MIN = 24 * 60


def laune(z, jetzt):
    """Die von den Eltern vorgegebene Laune, solange sie gilt - sonst None."""
    l = z.get("laune")
    if not isinstance(l, dict) or l.get("art") not in {x[0] for x in LAUNEN}:
        return None
    return l["art"] if _bis(l, "bis", jetzt) else None


def laune_tv(z, jetzt):
    """9.0.10: Wie sich Franzi mit der Laune der Eltern gerade zeigt - getröstet ist sie nicht mehr traurig, sondern verschmust."""
    art = laune(z, jetzt)
    return "anhaenglich" if art == "traurig" and z["laune"].get("getroestet") else art


def laune_setzen(zustand, jetzt, art, minuten):
    """art leer = Laune beenden. minuten 5..1440."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    art = str(art or "")
    if not art:
        if z.pop("laune", None):
            notiere(z, jetzt, "laune", "Franzis Laune ist wieder wie sonst.")
        return z
    eintrag = next((x for x in LAUNEN if x[0] == art), None)
    if not eintrag:
        raise ValueError("Diese Laune kennt Franzi nicht.")
    try:
        minuten = int(minuten)
    except (TypeError, ValueError):
        raise ValueError("Bitte eine Dauer in Minuten angeben.") from None
    if not 5 <= minuten <= LAUNE_MAX_MIN:
        raise ValueError("Die Laune hält 5 Minuten bis einen Tag.")
    z["laune"] = {"art": art, "bis": (jetzt + timedelta(minutes=minuten)).isoformat(timespec="seconds")}
    z.pop("bockig_n", None)
    return z


def laune_info(z, jetzt):
    art = laune(z, jetzt)
    return {"art": art, "bis": z["laune"]["bis"] if art else None,
            "getroestet": bool(art and z["laune"].get("getroestet")),
            "launen": [{"id": a, "symbol": sy, "name": n, "folge": LAUNE_FOLGEN.get(a, "")} for a, sy, n in LAUNEN]}


def getroestet(z, jetzt):
    """8.0.214: Bei „traurig“ gehen Spiele erst, wenn Franzi gestreichelt wurde."""
    return laune(z, jetzt) != "traurig" or bool(z["laune"].get("getroestet"))


def stimmung(z, jetzt):
    w = z["werte"]
    if z.get("abenteuer"):
        return "unterwegs"
    if krank(z, jetzt):                                    # 8.0.110
        return "krank"
    vorgabe = laune_tv(z, jetzt)                           # 8.0.205: Laune der Eltern
    if vorgabe:
        return vorgabe
    if _bis(z, "genervt_bis", jetzt):                     # 6.9.45: braucht kurz ihre Ruhe (geht von selbst vorbei)
        return "genervt"
    if _bis(z, "grummelig_bis", jetzt):                   # 6.9.45: wurde geweckt
        return "grummelig"
    if _nacht(jetzt.hour):
        return "schlaefrig" if w["energie"] < 90 else "vertraeumt"
    if _bis(z, "stolz_bis", jetzt):                       # 8.0.27: nach geschaffter Liste/Aufgabe
        return "stolz"
    if _bis(z, "neugierig_bis", jetzt):                   # 8.0.27: nach Lernen/Vorlesen
        return "neugierig"
    if w["energie"] < 25:
        return "muede"
    if w["hunger"] < 25:
        return "hungrig"
    if w["sauber"] < 25:
        return "schmutzig"
    if w.get("ruhe", 100) < 25:                           # 8.0.27: zu viel Trubel
        return "gestresst"
    if w["glueck"] < 30:
        return "gelangweilt"
    if w["glueck"] < 45 and w["hunger"] < 45:
        return "trotzig"
    if w["glueck"] >= 80 and w.get("ruhe", 100) < 50:     # 8.0.27: viel Spaß, wenig Ruhe
        return "aufgedreht"
    if _bis(z, "wunsch_dank_bis", jetzt):                 # 8.0.36: Wunsch erfüllt
        return "stolz"
    if z["naehe"] >= 60 and w["glueck"] >= 70:
        return "anhaenglich"
    if MORGEN[0] <= jetzt.hour < MORGEN[1]:               # 8.0.36: Tagesrhythmus - morgens verschlafen, abends kuschelig
        return "verschlafen"
    if ABEND[0] <= jetzt.hour < ABEND[1]:
        return "kuschelig"
    return "froehlich"


SAETZE = {
    "unterwegs": "Ich bin auf Abenteuerreise!",
    "schlaefrig": "Uaaah … es ist schon spät. Gute Nacht!",
    "vertraeumt": "Ich träume von Sternen …",
    "muede": "Ich bin so müde … bringst du mich ins Bett?",
    "hungrig": "Mein Bauch knurrt!",
    "schmutzig": "Ich glaube, ich brauche ein Bad.",
    "gelangweilt": "Spielst du mit mir?",
    "trotzig": "Hmpf. Erst Essen, dann Spaß!",
    "anhaenglich": "Ich hab dich lieb!",
    "froehlich": "Schön, dass du da bist!",
    "genervt": "Ich brauche gerade ein bisschen Ruhe … gleich bin ich wieder da!",
    "grummelig": "Gähn … ich hab so schön geschlafen.",
    "stolz": "Hast du gesehen? Wir sind ein super Team!",               # 8.0.27
    "neugierig": "Erzähl mir mehr! Was lernen wir als Nächstes?",
    "gestresst": "Puh, mir ist alles zu viel … kuschelst du mit mir? Oder wir schauen zusammen ins Aquarium.",
    "aufgedreht": "Juhuuu! Ich könnte hüpfen bis zur Decke! 🤪",
    "verschlafen": "Guten Morgen … *gähn* … ich bin noch gar nicht richtig wach.",      # 8.0.36
    "kuschelig": "Jetzt wird's gemütlich. Kuscheln wir ein bisschen?",
    "krank": "Mir geht's nicht so gut … spielst du Doktor mit mir?",                 # 8.0.110
    "bockig": "Nö. Keine Lust. 😤",                                                    # 8.0.205
    "traurig": "Ich bin heute ein bisschen traurig …",
}
# 8.0.112: mehr Abwechslung - je Stimmung mehrere Sätze (der erste ist der bisherige); gewählt wird nach Zeit, nie zweimal
# hintereinander derselbe (satz_waehlen).
MEHR_SAETZE = {  # 8.0.255/8.0.261: je Stimmung viele Sätze (Sebastian: „wiederholt sich ständig“)
    'froehlich': (
        'Hallo du! Was machen wir heute?',
        'Ich hab schon auf dich gewartet! 😊',
        'Heute ist ein guter Tag, finde ich!',
        'Weißt du, was toll ist? Dass du da bist!',
        'Na, wie war dein Tag?',
        'Ich hab heute schon dreimal gelacht – und du?',
        'Hallo, hallo, hallooo! 👋',
        'Ich bin heute richtig gut gelaunt!',
        'Wollen wir was Neues ausprobieren?',
        "Da bist du ja! Jetzt wird's lustig.",
        'Ich hab mir schon überlegt, was wir spielen könnten.',
        "Schön, dich zu sehen! Wie geht's dir?",
        'Heute fühle ich mich wie ein Sonnenstrahl! ☀️',
        'Rate mal, wer sich freut? Ich!',
        'Ich hab ein Lied im Kopf – summst du mit? 🎵',
        'Weißt du, was ich mag? Wenn du lachst!',
        'Heute fühle ich mich wie ein Regenbogen! 🌈',
        'Komm, wir machen heute etwas Tolles!',
    ),
    'hungrig': (
        'Hast du was zu essen für mich? 🍎',
        'Ich könnte einen ganzen Obstkorb verputzen!',
        'Hunger, Hunger, Huuunger …',
        "Wann gibt's Essen? Mein Bauch fragt schon dauernd.",
        'Ich träume schon von Pfannkuchen … 🥞',
        'Mein Magen macht komische Geräusche!',
        'Ein Apfel? Eine Banane? Egal, Hauptsache Essen!',
        'Ich glaube, mein Bauch ist ganz leer.',
        'Mmh, wonach riecht es hier? Ach, nur mein Hunger …',
        'Fütterst du mich? Bitte! 🍌',
        'Ich würde sogar Brokkoli essen. Na ja … fast.',
        'Knusper, knusper – ist da was zu knabbern?',
        'Mein Bauch spielt Schlagzeug! 🥁',
    ),
    'schmutzig': (
        'Ich bin ganz schön dreckig – Badezeit?',
        'Huch, da klebt ja noch was an mir … \U0001fae7',
        'Ein bisschen Schaum wäre jetzt toll!',
        'Ich riech schon ein bisschen nach Sandkasten …',
        'Ich war im Garten – sieht man, oder? 🌱',
        'Badewanne mit ganz viel Schaum, bitte!',
        'Meine Antennen sind ganz staubig.',
        'Ich bin so dreckig, ich könnte Kartoffeln auf mir pflanzen!',
        'Waschen? Na gut … aber nur mit Quietsche-Ente! 🦆',
        'Ich bin ein kleines Matschmonster! \U0001fae3',
        'Wenn ich mich schüttle, staubt es!',
        'Badetag? Ja bitte, mit Seifenblasen!',
    ),
    'muede': (
        'Gääähn … ich kann kaum noch die Augen aufhalten.',
        'Ein Nickerchen wäre jetzt schön …',
        'Ich bin müüüde …',
        'Meine Antennen hängen schon ganz schlapp.',
        'Ich könnte jetzt im Stehen einschlafen …',
        'Die Augen gehen schon von allein zu.',
        'Ein Kissen … ein Kissen … mein Königreich für ein Kissen!',
        'Ich bin so müde, ich gähne sogar beim Gähnen.',
        'Bringst du mich gleich ins Bett? 😴',
        'Ich bin so müde wie ein Faultier. 🦥',
        'Noch ein Spiel … und dann … zzz …',
        'Die Sterne sagen: Schlafenszeit.',
    ),
    'gelangweilt': (
        'Mir ist langweilig … spielen wir was?',
        'Hast du eine Idee, was wir machen können?',
        'Ich zähle schon die Fliegen an der Wand …',
        'Wollen wir einen Trick üben?',
        'Ich hab schon dreimal die Wand angeschaut. Sie ist immer noch da.',
        'Spielen? Rätseln? Tanzen? Irgendwas?',
        'Mir ist sooo langweilig … 🥱',
        "Wie wär's mit einem Spiel? Ich gewinne auch nicht immer!",
        'Erzähl mir einen Witz!',
        'Ich langweile mich so sehr, ich zähle meine Zehen. Zehn. Immer noch zehn.',
        'Wollen wir ein Rätsel lösen?',
        'Zeig mir doch mal dein Lieblingsspiel!',
        'Ich hab Lust auf Musik! Du auch?',
    ),
    'anhaenglich': (
        'Du bist die Allerbeste! 💛',
        'Kuscheln? Bitte, bitte!',
        'Weißt du, dass ich dich ganz doll mag?',
        'Mit dir ist alles schöner.',
        'Du bist mein Lieblingsmensch!',
        'Bleibst du noch ein bisschen?',
        'Ich hab dich ganz doll vermisst!',
        'Wenn du da bist, ist alles gut. 💛',
        'Eine Umarmung? Ganz fest?',
        'Ich hab extra auf dich gewartet!',
        'Halt mal kurz meine Hand. Danke! 💛',
        'Du bist mein liebster Mensch auf der ganzen Welt.',
    ),
    'gestresst': (
        'Mir ist alles ein bisschen zu laut gerade …',
        'Puh – einmal tief durchatmen. Machst du mit?',
        'Ich brauche eine Kuschelpause.',
        'Ganz schön viel Trubel heute, oder?',
        'Ich brauch kurz meine Ruhe-Ecke …',
        'Leise Musik wäre jetzt schön.',
        'Zählst du mit mir bis zehn? Ganz langsam …',
        'Mein Kopf brummt ein bisschen.',
        'Kannst du mir ein ruhiges Plätzchen machen?',
        'Einatmen … ausatmen … schon besser.',
        'Ein ruhiges Lied wäre jetzt schön.',
        'Kuschelst du kurz mit mir?',
    ),
    'aufgedreht': (
        'Hüpf, hüpf, hüpf! 🤪',
        'Ich hab sooo viel Energie!',
        'Wollen wir tanzen? Jetzt sofort?',
        'Wiiiie lustig!',
        'Ich bin ein Flummi! Boing, boing! 🏀',
        'Wer ist schneller? Los!',
        'Ich könnte heute einen Marathon hüpfen!',
        'Juchhu! Alles ist toll!',
        'Ich hab Hummeln im Bauch – und in den Antennen!',
        'Wer kann höher hüpfen – du oder ich?',
        'Ich bin eine Rakete! 🚀 Wuuusch!',
        'Tanzparty! Jetzt sofort!',
    ),
    'verschlafen': (
        'Mmh … ist schon Morgen? *gähn*',
        'Erst mal wach werden … und dann Frühstück!',
        'Guten Mooorgen … noch fünf Minuten?',
        'Wo bin ich? Ach so, zu Hause. *gähn*',
        'Mein Kopfkissen will mich nicht loslassen.',
        'Morgen … äh … Guten Morgen!',
        'Noch ganz verknittert im Gesicht …',
        'Ich hab von Pfannkuchen geträumt …',
        'Ist es schon Tag? Die Sonne blendet so!',
    ),
    'kuschelig': (
        'Die Lampe an, eine Decke – gemütlich!',
        'Abends ist es am schönsten mit dir.',
        'Erzählst du mir, was du heute erlebt hast?',
        'Eine warme Decke und du – mehr brauch ich nicht.',
        'Lesen wir noch was zusammen?',
        "Hörst du den Wind draußen? Drinnen ist's schön.",
        "Ich mach mir's gemütlich wie eine Katze. 🐈",
        'Erzählst du mir eine Geschichte?',
        'Mit dir ist es am gemütlichsten.',
    ),
    'trotzig': (
        'Hmpf. Erst Essen, dann Spaß!',
        'Ich bin heute ein bisschen bockig.',
        'Bäh. Na gut … vielleicht später.',
        'Ich will aber jetzt!',
        'Nur wenn ich was zu essen kriege!',
        'Hmpf. Ich bin beleidigt. Ein bisschen.',
    ),
    'neugierig': (
        'Was lernen wir heute?',
        'Wusstest du, dass … ach, erzähl du mir was!',
        'Ich will alles wissen!',
        'Warum ist der Himmel eigentlich blau?',
        'Was ist das Spannendste, das du heute gelernt hast?',
        'Zeig mir was Neues!',
        'Wie viele Sterne gibt es eigentlich?',
        'Ich hab eine Frage: Was magst du am liebsten?',
        "Weißt du, wie Bienen Honig machen? Ich will's wissen! 🐝",
        'Warum haben Zebras eigentlich Streifen?',
        'Wie hoch können Vögel fliegen?',
        'Was ist dein Lieblingstier – und warum?',
    ),
    'bockig': (
        'Mag nicht.',
        'Alles doof heute. Hmpf!',
        'Lass mich! … Oder vielleicht doch nicht ganz.',
        'Ich hab keine Lust auf gar nix.',
        'Später vielleicht. Oder nie! 😤',
        'Pfff.',
        'Nein, nein und nochmals nein!',
        'Ich bin heute ein Brummbär. 🐻',
        'Frag mich morgen nochmal.',
        'Ich mach heute gar nix. Hmpf!',
        'Ich bin ein bockiges Böckchen. 🐐',
    ),
    'traurig': (
        'Mir ist irgendwie nach Kuscheln …',
        'Heute ist kein so schöner Tag.',
        'Bleibst du ein bisschen bei mir?',
        'Ein Streichler würde helfen …',
        'Hältst du mich ein bisschen fest?',
        'Manchmal ist man einfach traurig. Das ist okay.',
        'Ein Lied würde mich vielleicht aufmuntern …',
        "Heute regnet's in meinem Herzen. 🌧️",
        'Ein Lächeln von dir hilft bestimmt.',
        'Bleib noch ein bisschen, ja?',
    ),
    'stolz': (
        'Wir sind ein super Team!',
        'Hast du gesehen, wie toll wir das gemacht haben?',
        'Ich bin sooo stolz auf dich!',
        'Das haben wir richtig gut gemacht!',
        'Gib mir fünf! ✋',
        'Wir zwei sind unschlagbar!',
        'Ich erzähl allen, wie toll du bist!',
        "Ich hab's allen erzählt: Du bist super!",
        "Wir haben's geschafft – zusammen!",
    ),
    'unterwegs': (
        'Ich schicke dir bald eine Postkarte! ✉️',
        'Ich entdecke gerade die Welt!',
        'Bin bald zurück – mit Geschichten!',
        'Hier gibt es so viel zu sehen!',
        'Ich hab dir was Schönes mitgebracht – bald!',
    ),
    'schlaefrig': (
        'Es ist schon so spät … Zeit fürs Bett.',
        'Der Mond ist schon da. 🌙',
        'Ich glaub, ich geh jetzt schlafen. Du auch?',
    ),
    'vertraeumt': (
        'Ich träume von einem Schloss aus Wolken …',
        'Zzz … Bonbonwiese … zzz …',
        'Psst … ich träume gerade was Schönes.',
    ),
    'genervt': (
        'Kurz Pause, bitte!',
        'Ich zähl mal bis drei … eins … zwei … drei. Besser.',
        'Gerade ist mir alles zu viel.',
    ),
    'grummelig': (
        'Wer hat mich geweckt? Hmpf.',
        'Erst mal einen Kakao …',
        'Ich bin noch nicht ganz da.',
    ),
    'krank': (
        'Hatschi! Ich glaube, ich brauche einen Tee. 🍵',
        'Mir ist ganz warm im Kopf …',
        'Machst du mir einen Wickel?',
        'Ein bisschen Ruhe und ich bin bald wieder fit.',
        'Kuscheln hilft gegen Schnupfen, oder?',
    ),
}


def satz_waehlen(z, jetzt, s):
    """8.0.255: Satz je 10-Minuten-Takt, aber gestreut (nicht der Reihe nach) und nicht einer der letzten Sätze."""
    liste = (SAETZE[s],) + MEHR_SAETZE.get(s, ())
    takt = jetzt.toordinal() * 144 + jetzt.hour * 6 + jetzt.minute // 10
    nr = (takt * 7919) % len(liste)
    zuletzt = z.get("letzte_saetze") if isinstance(z.get("letzte_saetze"), list) else []
    if z.get("satz_takt") == [s, takt] and z.get("letzter_satz") in liste:
        return z["letzter_satz"]                             # gleicher Takt: derselbe Satz bleibt stehen
    for _ in range(len(liste)):
        if liste[nr] not in zuletzt:
            break
        nr = (nr + 1) % len(liste)
    z["letzter_satz"] = liste[nr]
    z["satz_takt"] = [s, takt]
    z["letzte_saetze"] = (zuletzt + [liste[nr]])[-SATZ_GEDAECHTNIS:]
    return liste[nr]


SATZ_GEDAECHTNIS = 8


def typ(z, jetzt):
    try:
        tage = (jetzt.date() - datetime.fromisoformat(z["start"]).date()).days
    except (KeyError, TypeError, ValueError):
        return None
    if tage < TYP_AB_TAGEN or sum(z["zuege"].values()) < 10:
        return None
    zwei = sorted(ZUEGE, key=lambda g: (-z["zuege"][g], ZUEGE.index(g)))[:2]
    return TYPEN[frozenset(zwei)]


EREIGNISSE_TAG = [("schmetterling", "🦋", "Ein Schmetterling ist zum Fenster hereingeflogen!"),
                  ("stein", "🪨", "Ich hab einen seltsamen, glitzernden Stein gefunden!"),
                  ("bild", "🖼️", "Ich hab ein Bild für dich gemalt!"),
                  ("blume", "🌼", "Schau mal, eine Blume – für dich!"),
                  ("feder", "🪶", "Eine bunte Feder lag vor der Tür!")]
EREIGNISSE_NACHT = [("geist", "👻", "Psst … ein kleiner, freundlicher Geist hat Hallo gesagt."),
                    ("sternschnuppe", "🌠", "Ich hab eine Sternschnuppe gesehen und mir was gewünscht!")]
EREIGNIS_CHANCE = 35                                    # Prozent je Tag - selten, damit es besonders bleibt


def ereignis(z, jetzt):
    """6.9.5: höchstens ein kleines Ereignis am Tag (aus dem Datum berechnet - kein Zufall im Hintergrund)."""
    tag = jetzt.date().isoformat()
    alt = z.get("ereignis") or {}
    if alt.get("tag") == tag:
        return None
    zahl = (jetzt.toordinal() * 7919 + len(z.get("tagebuch", []))) % 100
    if zahl >= EREIGNIS_CHANCE:
        z["ereignis"] = {"tag": tag}
        return None
    liste = EREIGNISSE_NACHT if _nacht(jetzt.hour) else EREIGNISSE_TAG
    art, symbol, text = liste[zahl % len(liste)]
    z["ereignis"] = {"tag": tag, "art": art, "symbol": symbol, "text": text, "zeit": jetzt.isoformat(timespec="seconds")}
    notiere(z, jetzt, "ereignis", text)
    return text


EREIGNIS_SICHTBAR_MIN = 30                              # 8.0.94: das Ereignis-Ding (Bild, Stein …) ist nur kurz im Zimmer


def ereignis_sichtbar(z, jetzt):
    """8.0.94: Ereignis-Dinge waren den ganzen Tag im Zimmer (wirkten wie Gegenstände, die nie weggehen). Jetzt nur
    EREIGNIS_SICHTBAR_MIN Minuten nach dem Besuch, an dem es passiert ist - danach steht es nur im Tagebuch."""
    e = z.get("ereignis") or {}
    if not e.get("symbol") or not e.get("zeit"):
        return None
    try:
        alter = (jetzt - datetime.fromisoformat(e["zeit"])).total_seconds()
    except ValueError:
        return None
    return e if 0 <= alter <= EREIGNIS_SICHTBAR_MIN * 60 else None


WETTER_SATZ = {"regen": "Es regnet – gut, dass ich mein Regencape habe!", "schnee": "Schnee! Ich will einen Schneemann bauen!",
               "sonne": "Die Sonne scheint – herrlich!", "kalt": "Brr, ist das kalt draußen. Gut, dass ich einen Schal habe!",
               "warm_pi": "Puh, mir ist ganz warm ums Herz – mein Fernseher-Kopf glüht ein bisschen!"}


def wetter_art(daten):
    """Aus der Wetter-Auswertung (wetter.auswerten) ein Wort für Franzi."""
    if not daten:
        return None
    code = daten.get("code") or 0
    if code in (71, 73, 75, 77, 85, 86):
        return "schnee"
    if 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:
        return "regen"
    gefuehlt = daten.get("gefuehlt")
    if gefuehlt is not None and gefuehlt <= 2:
        return "kalt"
    if code in (0, 1) and (daten.get("symbol") or "") not in ("🌙",):
        return "sonne"
    return None


# 6.9.49: Abenteuer mit Postkarten (gezeichnet, web/bilder/postkarten/<karte>.jpg): Ziel, „Grüße aus …“, Grüße je Ziel
ABENTEUER = [
    ("berge", "in die Berge", "aus den Bergen", ["Hier oben ist die Luft so frisch! Ich hab einen Steinbock getroffen – der war gar nicht scheu.",
                                                 "Ich bin ganz weit hinaufgewandert. Von hier kann man fast bis zu dir sehen!"]),
    ("billigurlaub", "in den Billigurlaub", "aus dem Billigurlaub", ["Der Wohnwagen quietscht ein bisschen, aber das Meer ist wunderschön!",
                                                                    "Mein Liegestuhl wackelt. Macht nichts – mit dir wär's noch schöner!"]),
    ("erholung", "in den Erholungsurlaub", "aus dem Erholungsurlaub", ["Ich liege am Pool und trinke Saft mit Schirmchen. Herrlich!",
                                                                      "Ich entspanne mich ganz doll – dann hab ich wieder viel Kraft zum Spielen!"]),
    ("strand", "ans Meer", "vom Strand", ["Eine Robbe hat mir mein Essen geklaut! Ich musste so lachen.",
                                          "Ich hab Muscheln gesammelt – die schönste bringe ich dir mit!"]),
    ("thailand", "nach Thailand", "aus Thailand", ["Hier ist es warm und das Wasser ist türkis. Ich hab eine Kokosnuss getrunken!",
                                                   "Mit einem langen Boot sind wir zu den Felsen gefahren. So aufregend!"]),
    ("tirol", "nach Tirol", "aus Tirol", ["Die Berge spiegeln sich im See. So schön ruhig hier!",
                                          "Ich hab im See die Füße ins Wasser gehalten – brrr, kalt!"]),
    ("wildwasser", "zum Wildwasser-Rafting", "vom Wildwasser", ["Wir sind mit dem Schlauchboot durch die Wellen gesaust – ich bin ganz nass!",
                                                                "Platsch! Das war wild. Zum Glück hatte ich eine Schwimmweste an."]),
    # 8.0.7: neue Postkarten
    ("bergurlaub", "in den Bergurlaub", "aus dem Bergurlaub", ["Wir wohnen in einer Hütte mit Kamin. Abends gibt's Kakao!",
                                                               "Ich bin mit der Seilbahn gefahren – ganz schön hoch!"]),
    ("daenemark", "nach Dänemark", "aus Dänemark", ["Hier gibt es bunte Häuser am Hafen und ganz viel Wind!",
                                                    "Ich hab einen Drachen am Strand steigen lassen. Hej hej!"]),
    ("daenemark-2", "an die dänische Küste", "von der dänischen Küste", ["In den Dünen kann man prima rennen. Und das Eis ist riesig!",
                                                                         "Ich habe einen Leuchtturm besucht – von oben sieht man das Meer!"]),
    ("frankreich", "nach Frankreich", "aus Frankreich", ["Bonjour! Ich hab ein Croissant gegessen – lecker!",
                                                         "Ich hab den großen Turm gesehen, der ist ja aus Eisen!"]),
    ("tirol-2", "noch einmal nach Tirol", "aus den Tiroler Bergen", ["Auf der Alm gibt es Kühe mit Glocken – bimmel, bimmel!",
                                                                     "Ich bin über eine Hängebrücke gegangen. Ein bisschen wackelig!"]),
]
POSTKARTEN_MAX = 60
MARKEN = 2


def _postkarte(z, jetzt):
    """Ein neues Abenteuer: Ziel und Postkarte wählen (nicht zweimal hintereinander dieselbe)."""
    zuletzt = (z.get("postkarten") or [{}])[-1].get("karte")
    wahl = [a for a in ABENTEUER if a[0] != zuletzt] or ABENTEUER
    karte, ort, gruss_aus, texte = wahl[jetzt.toordinal() % len(wahl)]
    eintrag = {"karte": karte, "ort": ort, "gruss_aus": gruss_aus, "text": texte[jetzt.toordinal() // len(wahl) % len(texte)],
               "datum": jetzt.date().isoformat(), "marke": 1 + jetzt.toordinal() % MARKEN}
    z["postkarten"] = ((z.get("postkarten") or []) + [eintrag])[-POSTKARTEN_MAX:]
    return eintrag


def reise_starten(einst, zustand, jetzt):
    """8.0.51: Test-Seite der Eltern - so tun, als wäre das Kind länger als die Abenteuer-Pause nicht bei Franzi gewesen.
    Beim nächsten Öffnen ihres Zimmers geht sie auf Reise, die Postkarte erscheint, OK holt sie heim (der echte Ablauf)."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if z.get("abenteuer"):
        raise ValueError("Franzi ist schon auf Reise.")
    z["letzter_besuch"] = (jetzt - timedelta(days=einst["abenteuer_tage"], hours=1)).isoformat(timespec="seconds")
    return z


def besuch(einst, zustand, jetzt):
    """Das Kind öffnet Franzi: Werte fortschreiben, nach langer Pause Abenteuer/Rückkehr, Gedächtnis-Sätze."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    satz = None
    try:
        zuletzt = datetime.fromisoformat(z["letzter_besuch"])
    except (KeyError, TypeError, ValueError):
        zuletzt = jetzt
    weg = jetzt - zuletzt
    if z.get("abenteuer"):
        ort = z["abenteuer"]["ort"]
        z["abenteuer"] = None
        for w in WERTE:
            z["werte"][w] = max(z["werte"][w], 70.0)
        satz = "Ich bin zurück von meiner Reise %s! Ich hab dir eine Postkarte mitgebracht." % ort
        notiere(z, jetzt, "reise", "Zurück von der Abenteuerreise %s." % ort)
    elif weg >= timedelta(days=einst["abenteuer_tage"]):
        karte = _postkarte(z, jetzt)                       # 6.9.49: mit Postkarte (landet im Album)
        ort = karte["ort"]
        z["abenteuer"] = {"ort": ort, "seit": zuletzt.isoformat(timespec="minutes"), "postkarte": karte}
        for w in WERTE:
            z["werte"][w] = max(z["werte"][w], 70.0)
        satz = "Franzi ist auf Abenteuerreise %s gegangen – sie hat eine Postkarte geschickt. Drück OK, dann kommt sie heim!" % ort
        notiere(z, jetzt, "reise", "Auf Abenteuerreise %s gegangen." % ort)
    elif weg >= timedelta(days=2):
        satz = "Du warst %d Tage weg – ich hab in der Zeit ein Bild für dich gemalt!" % weg.days
        notiere(z, jetzt, "wieder", "Nach %d Tagen wieder zusammen." % weg.days)
    elif weg >= timedelta(hours=LANGWEILIG_STUNDEN) and not _nacht(jetzt.hour):     # 8.0.36: Langeweile
        satz = "Endlich bist du da! Mir war sooo langweilig. Spielen wir was?"
    w = z["werte"]                                         # 8.0.110: lange ungepflegt -> Schnupfen (tagsüber, selten)
    if not z.get("abenteuer") and not _nacht(jetzt.hour) and w["sauber"] < 15 and (w["energie"] < 35 or w["hunger"] < 20):
        if krank_werden(z, jetzt, "schnupfen"):
            satz = satz or KRANK["schnupfen"][1]
    if not z.get("abenteuer"):
        neu_e = ereignis(z, jetzt)
        satz = satz or neu_e
        neu_w = wunsch_waehlen(einst, z, jetzt) if einst.get("_shop", True) else None   # 8.0.36: kleiner Wunsch als Aufgabe; v9: ohne Shop keiner
        satz = satz or neu_w
        geschichte_heute(z, jetzt)                            # 8.0.37: die Karte zeigt sich selbst
        satz = wochen_besuch(z, jetzt) or satz                # 8.0.111: Freundschaft, Mitbringsel, Besuchstag
    z["letzter_besuch"] = jetzt.isoformat(timespec="seconds")
    if z.get("level_neu") and not z.get("abenteuer"):    # 6.9.37: ein neues Level ist wichtiger als Gruß oder Ereignis
        satz = level_satz(z)
        z.pop("level_neu", None)
    if z.get("geschenk_neu") and not satz:
        satz = "Ein Geschenk von Mama oder Papa: %s! 🎁" % z["geschenk_neu"]
    z.pop("geschenk_neu", None)                          # einmal gesagt reicht
    return z, satz


def wunsch_waehlen(einst, z, jetzt):
    """8.0.36: Franzi wünscht sich ab und zu etwas aus dem Shop (ein günstiges Ding, das sie noch nicht hat, das man
    kaufen und aufstellen kann). Höchstens ein neuer Wunsch am Tag, nach WUNSCH_TAGE ein anderer. Aus dem Datum
    berechnet (kein Zufall). Rückgabe: Satz bei einem neuen Wunsch, sonst None."""
    tag = jetzt.date().isoformat()
    alt = z.get("wunsch") or {}
    if alt.get("tag") == tag:
        return None
    if alt.get("item") and alt["item"] not in z["besitz"]:
        try:
            if (jetzt.date() - datetime.fromisoformat(alt["seit"]).date()).days < WUNSCH_TAGE:
                return None
        except (KeyError, TypeError, ValueError):
            pass
    moeglich = sorted((grundpreis(einst, k[0]), i, k) for i, k in enumerate(KATALOG)
                      if k[1] in ("spielzeug", "moebel", "kleidung") and k[0] not in z["besitz"] and k[0] not in NICHT_KAUFBAR
                      and k[0] not in einst.get("aus", []) and not raum_fehlt(z, k[0]) and k[0] != alt.get("item"))
    if not moeglich:
        z["wunsch"] = {"tag": tag}
        return None
    auswahl = moeglich[:WUNSCH_AUSWAHL]
    k = auswahl[(jetzt.toordinal() * 31 + len(z["besitz"])) % len(auswahl)][2]
    z["wunsch"] = {"tag": tag, "seit": tag, "item": k[0]}
    return "Weißt du, was ich mir wünsche? %s %s! Vielleicht im Shop … 💭" % (k[2], k[3])


# 8.0.37: kleine Geschichten - jeden Tag eine Frage mit zwei Antworten (OK / ZURÜCK). Beide Wege sind gut, nur anders.
# (Frage, Antwort OK, Antwort ZURÜCK, Folge OK, Folge ZURÜCK, Wirkung OK, Wirkung ZURÜCK)
GESCHICHTEN = [
    ("Vor dem Fenster sitzt ein kleiner Vogel und piepst. Sollen wir ihm Krümel hinlegen?", "Krümel hinlegen", "Nur zuschauen",
     "Wir haben dem Vogel Krümel hingelegt – er hat ganz fröhlich gepickt!", "Wir haben dem Vogel zugeschaut, bis er weggeflogen ist. Wie schön er singt!",
     {"glueck": 8}, {"ruhe": 8}),
    ("Ich hab eine Kiste mit alten Bauklötzen gefunden. Bauen wir einen Turm oder eine Brücke?", "Einen Turm", "Eine Brücke",
     "Unser Turm war fast so hoch wie ich! Dann ist er umgefallen – rumms!", "Über unsere Brücke ist ein Spielzeugauto gefahren. Toll gebaut!",
     {"glueck": 10, "energie": -4}, {"glueck": 6, "ruhe": 4}),
    ("Draußen regnet es ein bisschen. Springen wir in Pfützen oder kuscheln wir drinnen?", "In Pfützen springen", "Drinnen kuscheln",
     "Platsch! Wir sind in jede Pfütze gesprungen. Jetzt bin ich nass, aber glücklich!", "Wir haben uns eingekuschelt und dem Regen zugehört.",
     {"glueck": 10, "sauber": -12}, {"ruhe": 10}),
    ("Ich möchte heute etwas Neues lernen. Zählen wir die Sterne oder lernen wir ein Lied?", "Sterne zählen", "Ein Lied lernen",
     "Wir haben bis 20 gezählt – und dann noch eine Sternschnuppe gesehen!", "La-la-la! Ich kann das Lied schon fast auswendig.",
     {"glueck": 5}, {"glueck": 7}),
    ("Ich hab Hunger auf etwas Leckeres. Ein Apfel oder ein Butterbrot?", "Ein Apfel", "Ein Butterbrot",
     "Knack! Der Apfel war saftig und süß.", "Mmmh, ein Butterbrot macht richtig satt.",
     {"hunger": 10}, {"hunger": 14}),
    ("Wollen wir heute ein Bild malen oder einen Tanz erfinden?", "Ein Bild malen", "Einen Tanz erfinden",
     "Ich hab uns beide gemalt – mit ganz viel Gelb!", "Unser Tanz heißt „Wackel-Hüpf“. Den tanze ich jetzt jeden Tag!",
     {"glueck": 6, "ruhe": 4}, {"glueck": 10, "energie": -5}),
    ("Eine Schnecke kriecht über den Weg. Tragen wir sie vorsichtig ins Gras?", "Ins Gras tragen", "Ihr Platz machen",
     "Wir haben die Schnecke ganz vorsichtig ins Gras gesetzt. Sie hat uns zugewinkt – glaube ich!", "Wir haben gewartet, bis die Schnecke drüben war. Das hat gedauert!",
     {"glueck": 8}, {"ruhe": 8}),
    ("Mein Zimmer ist ein bisschen unordentlich. Räumen wir zusammen auf?", "Zusammen aufräumen", "Lieber später",
     "Fertig! Mit dir macht sogar Aufräumen Spaß.", "Okay, später. Aber dann helfe ich dir auch mal!",
     {"ruhe": 10, "energie": -4}, {"glueck": 3}),
]
GESICHT_FOLGE = ("jubel", "froh")


def geschichte_heute(z, jetzt):
    """8.0.37: höchstens eine Geschichte am Tag (tagsüber, aus dem Datum berechnet). Rückgabe: neu gewählt?"""
    tag = jetzt.date().isoformat()
    if (z.get("geschichte") or {}).get("tag") == tag or _nacht(jetzt.hour):
        return False
    z["geschichte"] = {"tag": tag, "nr": (jetzt.toordinal() * 13) % len(GESCHICHTEN)}
    return True


def geschichte_info(z, jetzt):
    g = z.get("geschichte") or {}
    if g.get("tag") != jetzt.date().isoformat() or "antwort" in g or z.get("abenteuer") or not 0 <= g.get("nr", -1) < len(GESCHICHTEN):
        return None
    frage, ja, nein = GESCHICHTEN[g["nr"]][:3]
    return {"text": frage, "ja": ja, "nein": nein}


def geschichte_antworten(zustand, jetzt, ja):
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if not geschichte_info(z, jetzt):
        raise ValueError("Heute gibt es keine Geschichte mehr – morgen wieder!")
    g = z["geschichte"]
    eintrag = GESCHICHTEN[g["nr"]]
    folge, wirkung = (eintrag[3], eintrag[5]) if ja else (eintrag[4], eintrag[6])
    for w, v in wirkung.items():
        z["werte"][w] = max(0.0, min(100.0, z["werte"][w] + v))
    z["naehe"] = min(100, z["naehe"] + 1)
    g["antwort"] = bool(ja)
    notiere(z, jetzt, "geschichte", folge)
    _reaktion(z, folge, GESICHT_FOLGE[0 if ja else 1])
    return z


def wunsch_erfuellt(z, jetzt, item, name):
    """Gekauft oder geschenkt - war es Franzis Wunsch, freut sie sich riesig (Glück, Nähe, Tagebuch, 10 min stolz)."""
    if (z.get("wunsch") or {}).get("item") != item:
        return False
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 20)
    z["naehe"] = min(100, z["naehe"] + 3)
    z["zuege"]["neugierig"] += 1                              # Neugier wächst mit Entdecken
    z["wunsch_dank_bis"] = (jetzt + timedelta(minutes=10)).isoformat(timespec="seconds")
    z["wunsch"] = {"tag": jetzt.date().isoformat(), "erfuellt": item}
    notiere(z, jetzt, "wunsch", "Mein Wunsch ist wahr geworden: %s! 💛" % name)
    return True


def wunsch_info(z):
    """Offener Wunsch fürs Zimmer/den Shop: {"id", "name", "symbol"} oder None."""
    item = (z.get("wunsch") or {}).get("item")
    if not item or item in z["besitz"]:
        return None
    k = next((k for k in KATALOG if k[0] == item), None)
    return {"id": k[0], "name": k[2], "symbol": k[3]} if k else None


RAUM_BONUS = {("raum-kueche", "fuettern"): ("hunger", 15), ("raum-bad", "waschen"): ("sauber", 20),
              ("raum-garten", "ball"): ("glueck", 10), ("raum-zimmer", "schlafen"): ("energie", 10),
              ("raum-spiel", "streicheln"): ("glueck", 12)}


# 6.9.45: Franzi hat auch mal genug - freundlich, ohne Strafe (keine Werte gehen verloren) und von selbst vorbei
GENERVT_MIN = 3
OFT_FENSTER_S, OFT_WARNUNG, OFT_GENERVT = 60, 4, 6      # dasselbe so oft in einer Minute: erst Hinweis, dann genervt
VOLL = 95                                               # Wert so voll, dass es nichts mehr bringt
UNNOETIG_FENSTER_S, UNNOETIG_GENERVT = 300, 3           # dreimal „unnötig“ in 5 Minuten -> genervt
WERT_VON = {"fuettern": "hunger", "waschen": "sauber", "schlafen": "energie"}
SCHLAF_NACH_MIN = 20                                    # so lange schläft sie nach „schlafen legen“


def _reaktion(z, text, gesicht):
    z["reaktion"] = {"text": text, "gesicht": gesicht}


def _genug(z, jetzt, aktion):
    """Prüft, ob Franzi diese Pflege gerade nicht mag. True = nichts tun (Reaktion steht in z["reaktion"])."""
    if _bis(z, "genervt_bis", jetzt):
        _reaktion(z, "Ich brauche gerade ein bisschen Ruhe … gleich bin ich wieder da!", "genervt")
        return True
    if laune(z, jetzt) == "bockig":                        # 8.0.205: Kein Bock - Spaß nie, Pflege erst nach viel Bitten
        if aktion == "ball":
            _reaktion(z, BOCKIG_SPASS[int(z.get("bockig_n") or 0) % len(BOCKIG_SPASS)], "grummelig")
            z["bockig_n"] = int(z.get("bockig_n") or 0) + 1
            return True
        if bockig_nein(z, 2 if aktion == "streicheln" else BOCKIG_VERSUCHE):
            return True
    jetzt_s = jetzt.isoformat(timespec="seconds")
    liste = [x for x in (z.get("pflege_zuletzt") or []) if isinstance(x, list) and len(x) == 2
             and (jetzt - datetime.fromisoformat(x[1])).total_seconds() < UNNOETIG_FENSTER_S]
    liste.append([aktion, jetzt_s])
    z["pflege_zuletzt"] = liste[-20:]
    gleich = sum(1 for a, t in liste if a == aktion and (jetzt - datetime.fromisoformat(t)).total_seconds() < OFT_FENSTER_S)
    # geweckt: nachts oder kurz nach dem Schlafenlegen
    geschlafen = z.get("schlaeft_seit")
    schlaeft = aktion != "schlafen" and (_nacht(jetzt.hour) or (geschlafen and (jetzt - datetime.fromisoformat(geschlafen)) < timedelta(minutes=SCHLAF_NACH_MIN)))
    if schlaeft and not _bis(z, "grummelig_bis", jetzt):
        z["grummelig_bis"] = (jetzt + timedelta(minutes=GENERVT_MIN)).isoformat(timespec="seconds")
        z.pop("schlaeft_seit", None)
        _reaktion(z, "Gähn … du hast mich geweckt. Ich bin noch ganz verschlafen.", "grummelig")
        return False
    if gleich >= OFT_GENERVT:
        z["genervt_bis"] = (jetzt + timedelta(minutes=GENERVT_MIN)).isoformat(timespec="seconds")
        _reaktion(z, "Puh, jetzt reicht's aber! Lass mich kurz in Ruhe, ja?", "genervt")
        return True
    w = z["werte"]
    unnoetig = (WERT_VON.get(aktion) and w[WERT_VON[aktion]] >= VOLL) or all(w[x] >= VOLL for x in WERTE[:4])   # 8.0.27: Ruhe zählt hier nicht
    if unnoetig:
        z["unnoetig"] = [t for t in (z.get("unnoetig") or []) if (jetzt - datetime.fromisoformat(t)).total_seconds() < UNNOETIG_FENSTER_S] + [jetzt_s]
        if len(z["unnoetig"]) >= UNNOETIG_GENERVT:
            z["genervt_bis"] = (jetzt + timedelta(minutes=GENERVT_MIN)).isoformat(timespec="seconds")
            z["unnoetig"] = []
            _reaktion(z, "Mir geht's doch richtig gut! Jetzt brauche ich mal Ruhe.", "genervt")
        else:
            _reaktion(z, {"fuettern": "Ich bin pappsatt!", "waschen": "Ich bin doch schon blitzsauber!",
                          "schlafen": "Ich bin gar nicht müde!"}.get(aktion, "Danke, mir geht's super!"), "grummelig")
        return True
    if gleich >= OFT_WARNUNG:
        _reaktion(z, "Nicht so viel auf einmal – mir wird ganz schwindelig!", "schwindelig")
    return False


BOCKIG_NEIN = ("Nö. Keine Lust! 😤", "Mag nicht. Später vielleicht.", "Hmpf. Lass mich!", "Nein, nein und nochmal nein!",
               "Frag mich nochmal … NEIN.", "*dreht sich weg* 🙄", "Bin gar nicht da.")
BOCKIG_SPASS = ("Spielen? Kein Bock! 😤", "Pfff, langweilig.", "Nö. Heute nicht.", "Mach doch alleine.", "*verschränkt die Arme* 😒")
BOCKIG_VERSUCHE = 5                                          # so oft bitten, bis sie sich pflegen lässt


def bockig_nein(z, versuche=BOCKIG_VERSUCHE):
    """8.0.205: Kein-Bock-Franzi sagt (versuche-1)-mal nein, dann gibt sie widerwillig nach. True = diesmal nein."""
    n = int(z.get("bockig_n") or 0) + 1
    z["bockig_n"] = n
    if n % versuche:
        _reaktion(z, BOCKIG_NEIN[(n - 1) % len(BOCKIG_NEIN)], "grummelig")
        return True
    _reaktion(z, "Na gut … aber nur, weil du's bist. 😒", "grummelig")
    return False


def pflegen(einst, zustand, jetzt, aktion):
    """Füttern, waschen, streicheln, schlafen legen, mit dem Ball spielen."""
    if aktion not in AKTIONEN:
        raise ValueError("Das kann Franzi nicht.")
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if z.get("abenteuer"):
        z, _ = besuch(einst, z, jetzt)
    if aktion == "ball" and "spielzeug-ball" not in z["besitz"]:
        raise ValueError("Dafür fehlt der Ball.")
    z.pop("reaktion", None)
    trost = aktion == "streicheln" and not getroestet(z, jetzt)      # 9.0.10: Trösten hilft immer - auch wenn sonst alles voll ist oder sie Ruhe wollte
    if not trost and _genug(z, jetzt, aktion):
        return z
    if aktion == "schlafen":
        z["schlaeft_seit"] = jetzt.isoformat(timespec="seconds")
    plus = list(AKTIONEN[aktion])
    bonus = RAUM_BONUS.get((z["raum"], aktion))
    if bonus:                                            # 6.9.9: im passenden Raum wirkt es stärker
        plus[WERTE.index(bonus[0])] += bonus[1]
    dinge, wert, extra = DING_BONUS.get(aktion, ((), None, 0))
    im_raum = (z.get("zimmer") or {}).get(z["raum"]) or {}
    if wert and any(x in im_raum for x in dinge):           # 6.9.60: passender Gegenstand steht im Raum
        plus[WERTE.index(wert)] += extra
    z["werte"]["ruhe"] = max(0.0, min(100.0, z["werte"].get("ruhe", 80.0) + AKTION_RUHE.get(aktion, 0)))   # 8.0.27
    for w, p in zip(WERTE, plus[:4]):
        z["werte"][w] = max(0.0, min(100.0, z["werte"][w] + p))
    z["naehe"] = min(100, z["naehe"] + plus[4])
    if plus[5]:
        z["zuege"][plus[5]] += 1
    if aktion == "streicheln":
        zaehlen(z, jetzt, "streicheln")                      # 8.0.111: Wochen-Bitte
        if trost:                                                # 8.0.214: getröstet - Spiele gehen wieder
            z["laune"]["getroestet"] = True
            _reaktion(z, "Danke … das hat gutgetan. 🥹 Jetzt können wir wieder spielen.", "verliebt")
    z["letzter_besuch"] = jetzt.isoformat(timespec="seconds")
    return z


# 8.0.109: Vorlieben - jede Franzi mag ein Essen besonders, eins gar nicht, eine Farbe; das Lieblingsspiel entsteht aus dem,
# was das Kind am meisten mit ihr spielt. Sie verrät es nach und nach (Steckbrief im Tagebuch).
ESSEN_NAMEN = {"banane": ("🍌", "Bananen"), "apfel": ("🍎", "Äpfel"), "karotte": ("🥕", "Karotten"), "birne": ("🍐", "Birnen"),
               "brokkoli": ("🥦", "Brokkoli"), "trauben": ("🍇", "Trauben"), "erdbeere": ("🍓", "Erdbeeren")}
FARB_NAMEN = {"rot": "Rot", "blau": "Blau", "gruen": "Grün", "gelb": "Gelb", "lila": "Lila", "orange": "Orange", "rosa": "Rosa"}
VERRATEN_TAG = {"essen": 1, "nicht": 3, "farbe": 6}           # ab so vielen Tagen weiß das Kind es
LIEBLINGSSPIEL_AB = 5                                        # so oft insgesamt gespielt, dann gibt es ein Lieblingsspiel


def vorlieben(z, jetzt):
    """Vorlieben einmal festlegen (aus dem Startdatum - gleich bleibend) und zurückgeben {essen, nicht, farbe, spiel, bekannt}."""
    v = z.get("vorlieben")
    if not isinstance(v, dict) or v.get("essen") not in ESSEN_NAMEN or v.get("nicht") not in ESSEN_NAMEN or v.get("farbe") not in FARB_NAMEN:
        import random
        r = random.Random(str(z.get("start", "")) + "franzi")
        essen = sorted(ESSEN_NAMEN)
        lieb = r.choice(essen)
        v = {"essen": lieb, "nicht": r.choice([e for e in essen if e != lieb]), "farbe": r.choice(sorted(FARB_NAMEN))}
        z["vorlieben"] = v
    spiele = {k: n for k, n in (z.get("spiele") or {}).items() if isinstance(n, int)}
    spiel = max(sorted(spiele), key=lambda k: spiele[k]) if sum(spiele.values()) >= LIEBLINGSSPIEL_AB else None
    try:
        tage = (jetzt.date() - datetime.fromisoformat(z["start"]).date()).days
    except (KeyError, TypeError, ValueError):
        tage = 0
    bekannt = [k for k, t in VERRATEN_TAG.items() if tage >= t or (k == "essen" and v.get("essen_verraten"))]
    return dict(v, spiel=spiel, bekannt=bekannt + (["spiel"] if spiel else []))


def steckbrief(z, jetzt):
    """Für das Tagebuch: was das Kind schon über Franzi weiß (Unbekanntes als None)."""
    v = vorlieben(z, jetzt)
    name = lambda k: next((x[2] for x in KATALOG if x[0] == k), None)        # noqa: E731
    return {"essen": ESSEN_NAMEN[v["essen"]] if "essen" in v["bekannt"] else None,
            "nicht": ESSEN_NAMEN[v["nicht"]] if "nicht" in v["bekannt"] else None,
            "farbe": FARB_NAMEN[v["farbe"]] if "farbe" in v["bekannt"] else None,
            "spiel": name(v["spiel"]) if v["spiel"] else None}


def gefuettert(einst, zustand, jetzt, gesund=0, ungesund=0, falsch=0, lieblings=0, igitt=0):
    """8.0.7: Füttern als Minispiel - Gesundes macht satt (ein wenig je Stück), Süßes/Fettiges und Nicht-Essbares
    machen ein Bauchgrummeln (Satt sinkt deutlich). Werte begrenzt, damit es wie normales Füttern bleibt."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    zahlen = [max(0, min(99, int(x))) if isinstance(x, int) and not isinstance(x, bool) else 0 for x in (gesund, ungesund, falsch)]
    gesund, ungesund, falsch = zahlen
    lieblings, igitt = [max(0, min(gesund, int(x))) if isinstance(x, int) and not isinstance(x, bool) else 0 for x in (lieblings, igitt)]
    plus = max(-30, min(45, gesund * 4 - ungesund * 6 - falsch * 9 + lieblings * 2 - igitt * 3))
    w = z["werte"]
    w["hunger"] = max(0.0, min(100.0, w["hunger"] + plus))
    w["glueck"] = max(0.0, min(100.0, w["glueck"] + min(10, gesund) - falsch * 2 + min(8, lieblings * 2) - igitt))
    w["energie"] = max(0.0, w["energie"] - 3)
    z["naehe"] = min(100, z["naehe"] + 1)
    z["letzter_besuch"] = jetzt.isoformat(timespec="seconds")
    z["reaktion"] = {"text": "Mmmh, so gesund und lecker! 😋" if plus >= 15 else "Hmm, mein Bauch grummelt ein bisschen …" if plus < 0
                     else "Danke fürs Füttern!", "gesicht": "jubel" if plus >= 15 else "grummelig" if plus < 0 else "froh"}
    if gesund >= 5 and ungesund + falsch <= 1:
        zaehlen(z, jetzt, "gesund")                          # 8.0.111: Wochen-Bitte
    if ungesund + falsch >= 5 and krank_werden(z, jetzt, "bauchweh"):     # 8.0.110
        z["reaktion"] = {"text": KRANK["bauchweh"][1], "gesicht": "muede"}
        return z
    v = vorlieben(z, jetzt)
    if lieblings >= 2 and plus >= 0:                         # 8.0.109
        z["reaktion"] = {"text": "%s! Mein Lieblingsessen! 🥰" % ESSEN_NAMEN[v["essen"]][1], "gesicht": "verliebt"}
        if "essen" not in v["bekannt"] and not z["vorlieben"].get("essen_verraten"):
            z["vorlieben"]["essen_verraten"] = True
            notiere(z, jetzt, "vorliebe", "Franzi hat verraten: Ihr Lieblingsessen sind %s." % ESSEN_NAMEN[v["essen"]][1])
    elif igitt >= 2:
        z["reaktion"] = {"text": "Bäh, %s mag ich gar nicht … 😖" % ESSEN_NAMEN[v["nicht"]][1], "gesicht": "grummelig"}
    return z


def gewaschen(einst, zustand, jetzt, anteil=0):
    """8.0.15: Waschen als Minispiel - anteil = wie viel Prozent vom Schmutz weggeschrubbt wurde (0..100).
    Im Bad und mit Badeente wirkt es (wie beim normalen Waschen) stärker."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    anteil = max(0, min(100, int(anteil))) if isinstance(anteil, int) and not isinstance(anteil, bool) else 0
    plus = 8 + anteil * 0.37                                   # alles sauber = +45 wie bisher
    if z["raum"] == "raum-bad":
        plus += RAUM_BONUS[("raum-bad", "waschen")][1] * anteil / 100
    if any(x in ((z.get("zimmer") or {}).get(z["raum"]) or {}) for x in DING_BONUS["waschen"][0]):
        plus += DING_BONUS["waschen"][2]
    w = z["werte"]
    w["sauber"] = max(0.0, min(100.0, w["sauber"] + plus))
    w["glueck"] = min(100.0, w["glueck"] + 2 + anteil // 25)
    w["energie"] = max(0.0, w["energie"] - 3)
    z["naehe"] = min(100, z["naehe"] + 1)
    if anteil >= 50:
        z["zuege"]["stolz"] += 1
    z["letzter_besuch"] = jetzt.isoformat(timespec="seconds")
    z["reaktion"] = {"text": "Blitzblank! Ich glänze ja richtig! ✨" if anteil >= 90 else "Plitsch, platsch – schon viel sauberer!" if anteil >= 40
                     else "Ein bisschen Schmutz ist noch dran …", "gesicht": "jubel" if anteil >= 90 else "froh" if anteil >= 40 else "staunen"}
    return z


GRUENDLICH = 50                                             # so viel Prozent zählen als „gründlich geputzt“


def zaehne_geputzt(zustand, jetzt, anteil=0):
    """8.0.53: Zähneputzen-Minispiel - je gründlicher, desto sauberer und froher. Zweimal in 3 Stunden: „schon blitzblank“."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    anteil = max(0, min(100, int(anteil) if isinstance(anteil, (int, float)) and not isinstance(anteil, bool) else 0))
    if _bis(z, "zaehne_bis", jetzt):
        _reaktion(z, "Meine Zähne sind schon blitzblank! 😁", "frech")
        return z
    z["werte"]["sauber"] = min(100.0, z["werte"]["sauber"] + anteil * 0.15)
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + (6 if anteil >= GRUENDLICH else 2))
    z["zaehne_bis"] = (jetzt + timedelta(hours=3)).isoformat(timespec="seconds")
    if anteil >= GRUENDLICH:
        zaehlen(z, jetzt, "zaehne")                          # 8.0.111
    if anteil >= 80:
        _reaktion(z, "Blitzblank! Fühl mal, wie glatt die sind! ✨", "jubel")
    elif anteil >= 40:
        _reaktion(z, "Schon besser – morgen putzen wir noch gründlicher!", "froh")
    else:
        _reaktion(z, "Ein bisschen geputzt ist besser als gar nicht.", "froh")
    tag = jetzt.date().isoformat()
    if z.get("zaehne_tag") != tag:
        z["zaehne_tag"] = tag
        notiere(z, jetzt, "zaehne", "Zähne geputzt (%d %%)." % anteil)
    return z


def gespielt(zustand, jetzt, spiel, punkte=0):
    """Ein Minispiel ist zu Ende: Franzi freut sich (keine Sterne - Minispiele machen nur Spaß)."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if spiel not in SPIEL_ZUG or (spiel not in z["besitz"] and not any(x in z["besitz"] for x in SPIEL_DURCH.get(spiel, ()))):
        raise ValueError("Dieses Spiel gibt es bei Franzi (noch) nicht.")
    lieblingsspiel = vorlieben(z, jetzt)["spiel"] == spiel        # 8.0.109: beim Lieblingsspiel freut sie sich mehr
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + (18 if lieblingsspiel else 12))
    z["werte"]["energie"] = max(0.0, z["werte"]["energie"] - 10)      # 6.9.59: Spielen macht müde, hungrig und schmutzig
    z["werte"]["hunger"] = max(0.0, z["werte"]["hunger"] - 6)
    z["werte"]["sauber"] = max(0.0, z["werte"]["sauber"] - 4)
    z["naehe"] = min(100, z["naehe"] + 1)
    z["zuege"][SPIEL_ZUG[spiel]] += 1
    z["zuege"]["verspielt"] += 1
    zaehlen(z, jetzt, "spielen")                              # 8.0.111: Wochen-Bitte
    lieb = z.setdefault("spiele", {})
    lieb[spiel] = lieb.get(spiel, 0) + 1
    if lieb[spiel] == 1:
        notiere(z, jetzt, "spiel", "Zum ersten Mal %s gespielt." % next((k[2] for k in KATALOG if k[0] == spiel),
                                                                        SPIEL_NAMEN.get(spiel, "ein Spiel")))
    rekord = z.setdefault("rekorde", {})
    alt = rekord.get(spiel, 0)
    if isinstance(punkte, int) and punkte > alt:
        rekord[spiel] = punkte
        if alt > 0:                                          # 8.0.37: neuer Rekord - Franzi ist stolz (und schreibt es auf)
            name = next((k[2] for k in KATALOG if k[0] == spiel), "dem Spiel")
            notiere(z, jetzt, "rekord", "Neuer Rekord bei %s: %d Punkte! 🏆" % (name, punkte))
            _reaktion(z, "Neuer Rekord: %d Punkte! Ich bin so stolz auf dich! 🏆" % punkte, "jubel")
            z["zuege"]["stolz"] += 1
    elif isinstance(punkte, int) and alt >= 10 and punkte * 2 < alt:   # deutlich drunter: trösten
        _reaktion(z, "Nicht schlimm – beim nächsten Mal klappt's bestimmt besser! 💛", "verliebt")
    elif lieblingsspiel and not z.get("reaktion"):
        _reaktion(z, "Juhu, mein Lieblingsspiel! Nochmal? 🥰", "verliebt")
    return z


def anziehen(zustand, jetzt, item, an):
    z = _vollstaendig(zustand, jetzt)
    if item not in KLEIDUNG_IDS or item not in z["besitz"]:
        raise ValueError("Das hat Franzi nicht im Schrank.")
    teil = KLEIDUNG_TEIL.get(item)
    z["angezogen"] = [x for x in z["angezogen"] if x != item and (not an or KLEIDUNG_TEIL.get(x) != teil)] + ([item] if an else [])
    del z["angezogen"][:-4]
    return z


def raum_wechseln(zustand, jetzt, raum):
    z = _vollstaendig(zustand, jetzt)
    if not raum.startswith("raum-") or raum not in z["besitz"]:
        raise ValueError("Diesen Raum hat Franzi noch nicht.")
    z["raum"] = raum
    return z


# 6.9.36: feste Platzarten - hinten auf dem Boden (Großes), vorne neben Franzi (Kleines), Wand, Fensterbrett.
# Welcher Gegenstand wohin passt, entscheidet der Fernseher (franzi.js); der Server prüft nur den Namen.
PLAETZE = ("hinten-links", "hinten-rechts", "vorne-links", "vorne-rechts", "wand-links", "wand-rechts", "fenster")
# 6.9.54: Gegenstände stehen frei im Raum: [x (Mitte, % der Breite), y (Unterkante, % der Höhe von unten), Reihenfolge]
PLATZ_LAGE = {"hinten-links": (16, 17), "hinten-rechts": (84, 17), "vorne-links": (26, 3), "vorne-rechts": (74, 3),
              "wand-links": (38, 55), "wand-rechts": (86, 70), "fenster": (22, 45)}
LAGE_X, LAGE_Y = (3, 97), (0, 80)
# 6.9.55: Gegenstände, die nur in bestimmte Räume passen (sonst überall)
# 8.0.1: Nur reine Deko bleibt in ihrem Raum. Gegenstände mit Zusatzfunktion (Mikrofon, Keyboard, Verstärker, Discokugel,
# Spielkiste, Nachttisch, Obstkorb, Esstisch, Kuchen, Rutsche, Sandkasten …) dürfen in jeden Raum.
NUR_IN = {"moebel-backofen": ("raum-kueche",), "moebel-gartenzwerg": ("raum-garten",), "spielzeug-planschbecken": ("raum-garten",), "moebel-blumenbeet": ("raum-garten",),
          "moebel-hochbeet": ("raum-garten",), "moebel-sessel": ("raum-hell",), "moebel-stehlampe": ("raum-hell",),
          "moebel-teppich": ("raum-hell", "raum-zimmer"), "spielzeug-schaukelpferd": ("raum-spiel", "raum-zimmer"),
          "spielzeug-zelt": ("raum-spiel",)}
ALTE_PLAETZE = {"links": "hinten-links", "rechts": "hinten-rechts", "mitte": "vorne-links", "wand": "wand-rechts", "fenster": "fenster"}


def setzen(zustand, jetzt, item, x, y):
    """6.9.54: Möbel/Spielzeug frei im aktuellen Raum hinstellen (zuletzt gestellt = ganz vorne, z. B. Teddy aufs Bett)."""
    z = _vollstaendig(zustand, jetzt)
    if item not in z["besitz"] or not str(item).startswith(("moebel-", "spielzeug-")):
        raise ValueError("Das hat Franzi nicht.")
    if NUR_IN.get(item) and z["raum"] not in NUR_IN[item]:
        raise ValueError("Das passt nicht in diesen Raum.")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (x, y)):
        raise ValueError("Wohin damit?")
    x = round(max(LAGE_X[0], min(LAGE_X[1], float(x))), 1)
    y = round(max(LAGE_Y[0], min(LAGE_Y[1], float(y))), 1)
    raum = z["zimmer"].setdefault(z["raum"], {})
    oben = max([v[2] for v in raum.values() if isinstance(v, list) and len(v) == 3] + [0])
    raum[item] = [x, y, oben + 1]
    return z


def wegraeumen(zustand, jetzt, item):
    z = _vollstaendig(zustand, jetzt)
    z["zimmer"].setdefault(z["raum"], {}).pop(item, None)
    return z


def zimmer_aufraeumen(zustand, jetzt):
    """8.0.94: alles im aktuellen Raum zurück in den Schrank (bleibt im Besitz)."""
    z = _vollstaendig(zustand, jetzt)
    z["zimmer"][z["raum"]] = {}
    return z


# ------------------------------------------------------------------ Shop
def _woche(jetzt):
    j, w, _ = jetzt.isocalendar()
    return "%d-W%02d" % (j, w)


def kaufen(einst, zustand, sterne, jetzt, item):
    """Item gegen Sterne. Rückgabe (zustand, preis). sterne = aktueller Kontostand (Mein Tag)."""
    z = _vollstaendig(zustand, jetzt)
    if item not in KATALOG_IDS:
        raise ValueError("Das gibt es im Shop nicht.")
    if item in z["besitz"]:
        raise ValueError("Das hast du schon.")
    if item in NUR_LEVEL:
        raise ValueError("Das gibt es nicht zu kaufen – Franzi bekommt es mit Level %d." % NUR_LEVEL[item])
    if item in NUR_SPIEL:
        raise ValueError("Das gibt es nicht zu kaufen – Franzi findet es im Spiel „%s“." % NUR_SPIEL[item])
    if item in einst.get("aus", []):
        raise ValueError("Das gibt es gerade nicht im Shop.")
    fehlt = raum_fehlt(z, item)
    if fehlt:                                            # 8.0.4: nichts kaufen, was man noch nicht aufstellen kann
        raise ValueError("Dafür brauchst du zuerst %s." % fehlt)
    p = preis(einst, item, z, jetzt)
    if sterne < p:
        raise ValueError("Dafür brauchst du %d Diamanten – du hast %d." % (p, sterne))
    z["besitz"].append(item)
    z["gekauft_am"][item] = jetzt.date().isoformat()        # 8.0.4: z. B. Hochbeet wächst ab hier (8.0.16: eigenes Feld)
    name = next(k[2] for k in KATALOG if k[0] == item)
    notiere(z, jetzt, "neu", "Neu: %s!" % name)
    wunsch_erfuellt(z, jetzt, item, name)
    return z, p


WERT_TEXT = {"ruhe": ("beruhigt Franzi", "macht etwas unruhig"), "glueck": ("macht Franzi fröhlich", "macht etwas traurig"),
             "energie": ("gibt Kraft", "macht müde"), "hunger": ("macht ein bisschen satt", "macht hungrig"),
             "sauber": ("hält sauber", "macht schmutzig")}
PFLEGE_TEXT = {"fuettern": "Füttern", "streicheln": "Streicheln", "schlafen": "Schlafen", "waschen": "Waschen", "ball": "Ballspielen"}
RAUM_NAMEN_KURZ = {"raum-garten": "Garten", "raum-hell": "Sonnenzimmer", "raum-zimmer": "Kinderzimmer", "raum-spiel": "Spielzimmer",
                   "raum-kueche": "Küche", "raum-bad": "Bad", "raum-probe": "Proberaum"}


def ding_info(item):
    """8.0.44: Was ein Ding Besonderes kann (für den Info-Knopf im Shop) - leer, wenn nichts."""
    teile = []
    for w, v in DING_WIRKUNG.get(item, {}).items():
        teile.append(WERT_TEXT[w][0 if v > 0 else 1])
    pflege = [PFLEGE_TEXT[a] for a, (dinge, _, _) in DING_BONUS.items() if item in dinge]
    if pflege:
        teile.append("hilft beim " + " und ".join(pflege))
    spiele = [next(k[2] for k in KATALOG if k[0] == sp) if any(k[0] == sp for k in KATALOG) else SPIEL_NAMEN.get(sp, "Musik machen") for sp, d in SPIEL_DURCH.items() if item in d]
    if spiele:
        teile.append("schaltet „%s“ frei" % "“, „".join(spiele))
    if item in NUR_IN:
        teile.append("nur für: " + ", ".join(RAUM_NAMEN_KURZ.get(r, r) for r in NUR_IN[item]))
    return " · ".join(dict.fromkeys(teile))


def raum_fehlt(z, item):
    """8.0.4: Name des Raums, der für `item` noch fehlt (Gartenzwerg ohne Garten) - sonst None."""
    raeume = NUR_IN.get(item)
    if not raeume or any(r in z["besitz"] for r in raeume):
        return None
    namen = {k[0]: k[2] for k in KATALOG}
    return " oder ".join("den Raum „%s“" % namen.get(r, r) for r in raeume)


# 8.0.4: Gegenstände, die mit den Tagen wachsen (Bild-Stufen 1..n, ab dem Kauf/Geschenk je Tag eine Stufe)
WACHSEN = {"moebel-hochbeet": 4}


def wachstum(z, jetzt):
    aus = {}
    for item, stufen in WACHSEN.items():
        if item in z.get("besitz", []):
            try:
                ab = datetime.fromisoformat((z.get("gekauft_am") or {}).get(item) or jetzt.date().isoformat()).date()
            except ValueError:
                ab = jetzt.date()
            aus[item] = max(1, min(stufen, 1 + (jetzt.date() - ab).days))
    return aus


# 8.0.94: EIN Aussehen - aus „angezogen“ wird {farbe, hut, brille, extra, groesse}; alle Franzis am Fernseher (Startseite,
# Schoner, Mein Tag, Weckbild, Musik/Filme) zeichnen damit. Gleiche Zuordnung wie FRANZI_KLEIDUNG in gemeinsam.js.
AUSSEHEN = {"kleid-krone": ("hut", "krone"), "kleid-zauberhut": ("hut", "zylinder"), "kleid-muetze": ("hut", "muetze"),
            "kleid-brille": ("brille", "sonne"), "kleid-rundbrille": ("brille", "rund"), "kleid-taucher": ("brille", "taucher"),
            "kleid-schleife": ("extra", "schleife"), "kleid-schal": ("extra", "schal"), "kleid-stern": ("extra", "stern"),
            "kleid-blume": ("extra", "blume"), "kleid-blau": ("farbe", "blau"), "kleid-gruen": ("farbe", "gruen"),
            "kleid-lila": ("farbe", "lila"), "kleid-gold": ("farbe", "gold"),
            "franzi-wachsen-1": ("groesse", "1")}


def aussehen(z):
    s = {}
    for item in (z or {}).get("angezogen") or []:
        if item in AUSSEHEN and item in ((z or {}).get("besitz") or []):
            teil, wert = AUSSEHEN[item]
            s[teil] = wert
    return s


# 8.0.242: „Sterne fangen“ (Sterne sind die Belohnung, nicht Spielzeug) und „Franzi wächst weiter“ (Altlast ohne Wirkung)
ENTFERNT = ("spiel-fangen", "franzi-wachsen-2")
# 8.1: Spiele aus dem Shop, die es nicht mehr gibt - wer sie gekauft hat, bekommt die Diamanten zurück (Vorgabe-Preis)
ERSTATTEN = {"spiel-dreigewinnt": ("Drei gewinnt", 10), "spiel-simon": ("Farben-Echo", 6), "spiel-snake": ("Snake", 8)}


def spiele_erstatten(z):
    """8.1: entfernte Shop-Spiele aus dem Besitz nehmen. Rückgabe [(Name, Diamanten)] - einmalig, danach leer."""
    besitz = (z or {}).get("besitz") or []
    weg = [i for i in besitz if i in ERSTATTEN]
    if not weg:
        return []
    z["besitz"] = [i for i in besitz if i not in ERSTATTEN]
    return [ERSTATTEN[i] for i in weg]


def aufraeumen_migration(z):
    """8.0.94: Altlasten ordnen (idempotent). Nur Besitz darf angezogen sein oder im Zimmer stehen, je Platz ein Stück.
    Rückgabe: Liste der Änderungen (für das Protokoll)."""
    if not z:
        return []
    aenderungen = []
    for feld in ("spiele", "rekorde"):                     # 8.1: Musik-Akademie (spiel-bass) → Bass-Abenteuer
        werte = z.get(feld)
        for alt, neu in ALTE_SPIELE.items():
            if isinstance(werte, dict) and alt in werte:
                n = werte.pop(alt)
                if isinstance(n, int):
                    werte[neu] = werte.get(neu, 0) + n if feld == "spiele" else max(werte.get(neu, 0), n)
                aenderungen.append("%s: %s → %s" % (feld, alt, neu))
    for item in ENTFERNT:                                  # 8.0.242: abgeschafft - aus Besitz, Kleidung und Zimmer
        if item in (z.get("besitz") or []):
            z["besitz"] = [x for x in z["besitz"] if x != item]
            aenderungen.append("entfernt: " + item)
    besitz = set(z.get("besitz") or [])
    platz, neu_an = {}, []
    for item in reversed(list(z.get("angezogen") or [])):        # das zuletzt Angezogene gewinnt
        teil = KLEIDUNG_TEIL.get(item)
        if item not in besitz or teil is None or teil in platz:
            aenderungen.append("ausgezogen: " + item)
            continue
        platz[teil] = item
        neu_an.insert(0, item)
    if "angezogen" in z:
        z["angezogen"] = neu_an
    for raum, dinge in (z.get("zimmer") or {}).items():
        for item in [i for i in dinge if i not in besitz]:
            dinge.pop(item, None)
            aenderungen.append("weggeräumt (%s): %s" % (raum, item))
    return aenderungen


def level_belohnen(zustand, jetzt, level, sammeltage=None):
    """6.9.37: was Franzi mit ihrem Level (aus Mein Tag) bekommt - landet einmal im Besitz, mit Tagebuch-Eintrag.
    Rückgabe (zustand, Liste neuer Namen). Idempotent: schon Vorhandenes (auch geschenkt) zählt nicht doppelt."""
    z = _vollstaendig(zustand, jetzt)
    neu_ = []
    for lv, item in LEVEL_BELOHNUNG:
        if level >= lv and item not in z["besitz"] and (sammeltage is None or sammeltage >= MIN_TAGE.get(item, 0)):
            z["besitz"].append(item)
            if item.startswith("franzi-wachsen"):           # 6.9.59: Wachsen gilt sofort (kein Anziehen nötig)
                z["angezogen"] = [x for x in z.get("angezogen", []) if KLEIDUNG_TEIL.get(x) != "groesse"] + [item]
            name = next(k[2] for k in KATALOG if k[0] == item)
            notiere(z, jetzt, "level", "Level %d geschafft: %s!" % (lv, name))
            neu_.append(name)
            z["level_neu"] = {"level": lv, "namen": (z.get("level_neu") or {}).get("namen", []) + [name]}
    return z, neu_


def level_satz(z):
    """6.9.37: Franzi sagt beim nächsten Besuch, was das neue Level gebracht hat (einmal)."""
    ln = z.get("level_neu")
    if not ln:
        return None
    n = ln["namen"]
    liste = n[0] if len(n) == 1 else ", ".join(n[:-1]) + " und " + n[-1]
    return "Level %d! Neu für uns: %s! 🎉" % (ln["level"], liste)


def truhen_geschenk(einst, zustand, jetzt):
    """8.0.84: Überraschung aus der Schatztruhe - zuerst Franzis aktueller Wunsch, sonst das günstigste Spielzeug, Möbel- oder
    Kleidungsstück, das sie noch nicht hat (nichts nur per Level, nichts Ausgeblendetes, nichts ohne passenden Raum). None = nichts mehr da."""
    z = _vollstaendig(zustand, jetzt)
    wunsch = (z.get("wunsch") or {}).get("item")
    if wunsch and wunsch in KATALOG_IDS and wunsch not in z["besitz"]:
        return wunsch
    moeglich = sorted((grundpreis(einst, k[0]), i, k[0]) for i, k in enumerate(KATALOG)
                      if k[1] in ("spielzeug", "moebel", "kleidung") and k[0] not in z["besitz"] and k[0] not in NICHT_KAUFBAR
                      and k[0] not in einst.get("aus", []) and not raum_fehlt(z, k[0]))
    return moeglich[0][2] if moeglich else None


def schenken(zustand, jetzt, item, von="Mama oder Papa"):
    """6.9.11: Geschenk der Eltern - kostet keine Sterne, landet mit Tagebuch-Eintrag bei Franzi."""
    z = _vollstaendig(zustand, jetzt)
    if item not in KATALOG_IDS:
        raise ValueError("Das gibt es nicht.")
    if item in z["besitz"]:
        raise ValueError("Das hat Franzi schon.")
    z["besitz"].append(item)
    z["gekauft_am"][item] = jetzt.date().isoformat()
    name = next(k[2] for k in KATALOG if k[0] == item)
    notiere(z, jetzt, "geschenk", "Geschenk von %s: %s!" % (von, name))
    z["geschenk_neu"] = name
    wunsch_erfuellt(z, jetzt, item, name)                     # 8.0.36
    return z, name


def angebot_einloesen(einst, zustand, sterne, jetzt, nr, sperrzeit_jetzt=False):
    """Eltern-Angebot gegen Sterne. Rückgabe (zustand, angebot, preis)."""
    z = _vollstaendig(zustand, jetzt)
    a = next((x for x in einst["angebote"] if x.get("nr") == nr and x.get("aktiv", True)), None)
    if a is None:
        raise ValueError("Dieses Angebot gibt es gerade nicht.")
    woche = _woche(jetzt)
    gekauft = z["gekauft"].setdefault(woche, {})
    for alt in sorted(k for k in z["gekauft"] if isinstance(z["gekauft"][k], dict) and k != woche)[:-3]:
        del z["gekauft"][alt]
    schon = gekauft.get(str(nr), 0)
    if a.get("pro_woche", 1) and schon >= a.get("pro_woche", 1):
        raise ValueError("Diese Woche schon eingelöst – nächste Woche wieder!")
    if sterne < a["preis"]:
        raise ValueError("Dafür brauchst du %d Diamanten – du hast %d." % (a["preis"], sterne))
    gekauft[str(nr)] = schon + 1
    notiere(z, jetzt, "angebot", "Eingelöst: %s." % a["name"])
    return z, a, a["preis"]


def geburtstag_heute(einst, jetzt):
    tm = _tag_monat(einst.get("geburtstag") or "")
    return bool(tm and tm == (jetzt.day, jetzt.month))


def erinnerung(z, jetzt):
    """6.9.10: ein Satz aus Franzis Gedächtnis (wechselt stündlich) - oder None."""
    saetze = []
    spiele = z.get("spiele") or {}
    if spiele:
        lieb = max(spiele, key=spiele.get)
        name = next((k[2] for k in KATALOG if k[0] == lieb), None)
        if name and spiele[lieb] >= 3:
            saetze.append("Weißt du was? %s ist unser Lieblingsspiel!" % name)
    t = typ(z, jetzt)
    if t:
        saetze.append("Ich glaube, ich bin eine richtige %s!" % t)
    neu_e = [e for e in z.get("tagebuch", []) if e.get("art") == "neu"]
    if neu_e:
        saetze.append("Danke nochmal für: %s" % neu_e[-1]["text"].replace("Neu: ", "").rstrip("!"))
    try:
        tage = (jetzt.date() - datetime.fromisoformat(z["start"]).date()).days
    except (KeyError, TypeError, ValueError):
        tage = 0
    if tage >= 7:
        saetze.append("Wir kennen uns schon %d Tage – schön, dass es dich gibt!" % tage)
    return saetze[jetzt.hour % len(saetze)] if saetze else None


def schlaeft(z, jetzt):
    """8.0.108: Franzi schläft sichtbar - nachts (bis sie geweckt wurde) oder kurz nach dem Schlafenlegen."""
    if z.get("abenteuer") or _bis(z, "grummelig_bis", jetzt):
        return False
    try:
        seit = z.get("schlaeft_seit") and datetime.fromisoformat(z["schlaeft_seit"])
    except (TypeError, ValueError):
        seit = None
    return _nacht(jetzt.hour) or bool(seit and jetzt - seit < timedelta(minutes=SCHLAF_NACH_MIN))


def zeichen(z, jetzt):
    """8.0.108: was man Franzi ansieht (statt nur Balken) - Bauch knurrt, Flecken, Augenringe, Herzchen, Zappeln."""
    w = z["werte"]
    aus = []
    if w["hunger"] < 35:
        aus.append("hunger")
    if w["sauber"] < 35:
        aus.append("schmutz")
    if w["energie"] < 30:
        aus.append("muede")
    if w.get("ruhe", 100) < 30:
        aus.append("unruhig")
    if w["glueck"] >= 85 and not aus:
        aus.append("herzen")
    return aus


SCHLAF_SAETZE = ("Pssst … Franzi schläft. 💤", "Chrrr … pfffff … 💤", "Sie träumt gerade von Sternen … 💤")


def fuer_tv(einst, z, jetzt, sterne, satz=None, wetter=None, warm=False, sammeltage=0, reaktion=None, musik=False):
    w = {k: round(v) for k, v in z["werte"].items()}
    s = stimmung(z, jetzt)
    if not satz and z.get("geschenk_neu"):
        satz = "Ein Geschenk von Mama oder Papa: %s! 🎁" % z["geschenk_neu"]
    if not satz and _bis(z, "wunsch_dank_bis", jetzt):
        satz = "Danke, danke, danke! Genau das hab ich mir gewünscht! 💛"
    if not satz and geburtstag_heute(einst, jetzt) and not z.get("abenteuer"):
        satz = "Alles Gute zum Geburtstag! 🎂 Heute feiern wir!"
    if not satz and s == "froehlich" and jetzt.minute % 3 == 0:
        satz = erinnerung(z, jetzt)
    if not satz and s in ("froehlich", "anhaenglich", "kuschelig") and jetzt.minute % 4 == 1:
        satz = geheimnis(z, jetzt)                           # 8.0.111: Seelenverwandte erzählen Geheimnisse
    if not satz and s == "froehlich":
        satz = WETTER_SATZ["warm_pi"] if warm else WETTER_SATZ.get(wetter)
    if s == "krank" and not satz:
        weh = krank_tv(z, jetzt)
        satz = KRANK[weh][1] if weh else MEHR_SAETZE["krank"][jetzt.minute // 10 % len(MEHR_SAETZE["krank"])]
    schlaf = schlaeft(z, jetzt)
    if schlaf and not satz:
        satz = SCHLAF_SAETZE[jetzt.minute % len(SCHLAF_SAETZE)]
    woche = z["gekauft"].get(_woche(jetzt), {})
    wa = woche_angebot(einst, z, jetzt)
    return {
        "aktiv": einst["aktiv"], "werte": w, "stimmung": s, "laune": laune_tv(z, jetzt), "satz": satz or satz_waehlen(z, jetzt, s), "naehe": z["naehe"],
        "typ": typ(z, jetzt), "abenteuer": z.get("abenteuer"), "sterne": sterne,
        "angezogen": z["angezogen"], "raum": z["raum"], "zimmer": z["zimmer"].get(z["raum"], {}),
        "besitz": z["besitz"], "rekorde": z.get("rekorde", {}),
        "tagebuch": list(reversed(z["tagebuch"][-20:])),
        "katalog": [{"id": k[0], "art": k[1], "name": k[2], "symbol": k[3], "preis": max(1, grundpreis(einst, k[0]) // 2) if k[0] == wa else grundpreis(einst, k[0]),
                     "hat": k[0] in z["besitz"], "level": NUR_LEVEL.get(k[0]), "spiel": NUR_SPIEL.get(k[0]), "tage": MIN_TAGE.get(k[0]),
                     "nur_in": list(NUR_IN.get(k[0], ())), "raum_fehlt": raum_fehlt(z, k[0]),
                     "angebot": k[0] == wa or None, "statt": grundpreis(einst, k[0]) if k[0] == wa else None,
                     "info": ding_info(k[0])}                                                          # 8.0.44
                    for k in KATALOG if k[0] in z["besitz"] or k[0] not in einst.get("aus", [])],
        "wachstum": wachstum(z, jetzt), "wunsch": None if z.get("abenteuer") else wunsch_info(z),   # 8.0.36
        "geschichte": geschichte_info(z, jetzt),                                                        # 8.0.37
        "sammeltage": sammeltage, "reaktion": reaktion,
        "postkarten": list(reversed(z.get("postkarten") or [])), "kind": einst.get("_kind", ""),
        "musikbox": bool(musik and "spielzeug-musikbox" in z["besitz"]), "musik_da": bool(musik),     # 6.9.50
        "angebote": [{"nr": a["nr"], "name": a["name"], "symbol": a.get("symbol", "🎁"), "art": a["art"],
                      "minuten": a.get("minuten"), "preis": a["preis"], "pro_woche": a.get("pro_woche", 1),
                      "noch": (max(0, a.get("pro_woche", 1) - woche.get(str(a["nr"]), 0)) if a.get("pro_woche", 1) else None)}
                     for a in einst["angebote"] if a.get("aktiv", True)],
        "nacht": _nacht(jetzt.hour), "wetter": wetter,
        "schlaeft": schlaf, "zeichen": [] if schlaf else zeichen(z, jetzt),                                  # 8.0.108
        "pst_heute": z.get("pst_tag") == jetzt.date().isoformat(),                                         # 8.0.122
        "steckbrief": steckbrief(z, jetzt),                                                                 # 8.0.109
        "krank": krank_tv(z, jetzt),                                                                           # 8.0.110
        "tricks": tricks_info(z, jetzt),                                                                    # 8.0.111
        "freundschaft": freundschaft(z, jetzt), "album": album_info(z), "fest": fest(jetzt), "bitte": bitte_info(z, jetzt),
        "advent_offen": jetzt.month == 12 and jetzt.day <= 24 and jetzt.date().isoformat() not in (z.get("advent") or []),
        "essen_vorliebe": {k: vorlieben(z, jetzt)[k] for k in ("essen", "nicht")},
        "ereignis": ereignis_sichtbar(z, jetzt),
    }


# ---------------------------------------------------------------- 8.0.111: Ziele über Wochen (Block 7 B)
# Freundschaft (aus Nähe und gemeinsamen Tagen), Sammelalbum mit Fundstücken, Feste nach Datum (Adventskalender),
# eine kleine Bitte pro Woche mit Überraschung. Nichts davon kann verloren gehen.
FREUNDSCHAFT = [(0, 0, "Kennenlernen", "🤝"), (25, 3, "Freunde", "💛"), (50, 14, "Beste Freunde", "💖"), (80, 35, "Seelenverwandte", "💞")]
FREUND_SATZ = {1: "Weißt du was? Ich glaube, wir sind jetzt richtige Freunde! 💛",
               2: "Du bist meine allerbeste Freundin! Ab jetzt bringe ich dir manchmal etwas mit. 💖",
               3: "Wir sind Seelenverwandte! Dir erzähle ich sogar meine Geheimnisse … 💞"}
GEHEIMNISSE = ("Psst … manchmal tue ich nur so, als ob ich schlafe, und höre dir zu. 🤫",
               "Mein Geheimnis: Ich hab ein bisschen Angst vor Staubsaugern. 🙈",
               "Wenn du weg bist, übe ich heimlich Tricks vor dem Spiegel. 🪞",
               "Ich habe mal versucht, einen Regenbogen zu fangen. Hat nicht geklappt. 🌈",
               "Ich träume oft, dass wir zusammen auf dem Mond Trampolin springen. 🌙",
               "Pssst: Mein Lieblingsgeräusch ist dein Lachen. 💛")
FUNDE = {"muschel": ("🐚", "Muschel"), "feder": ("🪶", "Feder"), "kleeblatt": ("🍀", "Kleeblatt"), "kastanie": ("🌰", "Kastanie"),
         "glitzerstein": ("💎", "Glitzerstein"), "schneckenhaus": ("🐌", "Schneckenhaus"), "murmel": ("🔮", "Murmel"),
         "blatt": ("🍁", "buntes Blatt"), "blume": ("🌼", "Blume"), "sternschnuppe": ("🌠", "Sternschnuppen-Staub"),
         "knopf": ("🔘", "Glücksknopf"), "zapfen": ("🌲", "Tannenzapfen"),
         # Belohnungen
         "medaille": ("🏅", "Medaille"), "pokal": ("🏆", "Pokal"), "krone": ("👑", "Spielzeug-Krone"),
         # Advent / Feste
         "kugel": ("🎄", "Christbaumkugel"), "plaetzchen": ("🍪", "Plätzchen"), "glocke": ("🔔", "Glöckchen"), "kerze": ("🕯️", "Kerze"),
         "geschenk": ("🎁", "Geschenkchen"), "schneemann": ("⛄", "Schneemann"), "stern": ("⭐", "Strohstern"),
         "zuckerstange": ("🍬", "Zuckerstange"), "socke": ("🧦", "Nikolaus-Socke"), "engel": ("👼", "Engelchen"),
         "osterei": ("🥚", "Osterei"), "kuerbis": ("🎃", "Kürbis"), "rakete": ("🎆", "Feuerwerk")}
FUNDE_ALLTAG = ("muschel", "feder", "kleeblatt", "kastanie", "glitzerstein", "schneckenhaus", "murmel", "blatt", "blume",
                "sternschnuppe", "knopf", "zapfen")
ADVENT = ("kerze", "plaetzchen", "stern", "glocke", "zuckerstange", "socke", "kugel", "engel", "schneemann", "geschenk")
MITBRINGSEL_TAGE = 3
BITTEN = [("spielen", "Spiel 4-mal mit mir!", "🎮", 4), ("gesund", "Füttere mich 3-mal richtig gesund!", "🥕", 3),
          ("trick", "Übe an 3 Tagen einen Trick mit mir!", "🎪", 3), ("zaehne", "Putz an 4 Tagen mit mir Zähne!", "🪥", 4),
          ("besuch", "Besuch mich an 5 Tagen!", "📅", 5), ("streicheln", "Kuschel 6-mal mit mir!", "🤗", 6)]
BITTE_BELOHNUNG = ("medaille", "pokal", "krone")


def _tage(z, jetzt):
    try:
        return (jetzt.date() - datetime.fromisoformat(z["start"]).date()).days
    except (KeyError, TypeError, ValueError):
        return 0


def freundschaft(z, jetzt):
    tage, nah = _tage(z, jetzt), z.get("naehe", 0)
    stufe = max(i for i, (n, t, _, _) in enumerate(FREUNDSCHAFT) if nah >= n and tage >= t)
    _, _, name, symbol = FREUNDSCHAFT[stufe]
    naechste = None
    if stufe + 1 < len(FREUNDSCHAFT):
        n, t, nname, nsym = FREUNDSCHAFT[stufe + 1]
        naechste = {"name": nname, "symbol": nsym, "fehlt_naehe": max(0, n - nah), "fehlt_tage": max(0, t - tage)}
    return {"stufe": stufe, "name": name, "symbol": symbol, "naechste": naechste}


def fund_geben(z, jetzt, fund, woher):
    album = z.setdefault("album", [])
    album.append({"id": fund, "datum": jetzt.date().isoformat(), "woher": woher})
    del album[:-200]
    return FUNDE[fund]


def fest(jetzt):
    """Fest/Jahreszeit nach Datum: {id, name, symbol, deko} oder None."""
    d, m = jetzt.day, jetzt.month
    if m == 12 and d <= 23:
        return {"id": "advent", "name": "Adventszeit", "symbol": "🕯️", "deko": ["🎄", "⭐", "🕯️"]}
    if m == 12 and 24 <= d <= 26:
        return {"id": "weihnachten", "name": "Weihnachten", "symbol": "🎄", "deko": ["🎄", "🎁", "⭐"]}
    if (m == 12 and d == 31) or (m == 1 and d == 1):
        return {"id": "silvester", "name": "Silvester", "symbol": "🎆", "deko": ["🎆", "🎉", "✨"]}
    if m == 10 and d >= 25:
        return {"id": "halloween", "name": "Halloween", "symbol": "🎃", "deko": ["🎃", "🦇", "🍬"]}
    j = jetzt.year                                        # Ostersonntag (Gauß/Anonymer Algorithmus)
    a, b, c = j % 19, j // 100, j % 100
    dd, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - dd - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    mm = (a + 11 * h + 22 * l_) // 451
    om, od = (h + l_ - 7 * mm + 114) // 31, (h + l_ - 7 * mm + 114) % 31 + 1
    ostern = datetime(j, om, od)
    if -3 <= (jetzt.replace(hour=0, minute=0, second=0, microsecond=0) - ostern).days <= 1:
        return {"id": "ostern", "name": "Ostern", "symbol": "🐣", "deko": ["🐣", "🥚", "🌷"]}
    if m in (12, 1, 2):
        return {"id": "winter", "name": "Winter", "symbol": "❄️", "deko": ["❄️"]}
    return None


def advent_oeffnen(zustand, jetzt):
    """Adventskalender: jeden Tag vom 1. bis 24. Dezember ein Türchen (einmal am Tag)."""
    z = altern(_vollstaendig(zustand, jetzt), jetzt)
    if not (jetzt.month == 12 and jetzt.day <= 24):
        raise ValueError("Der Adventskalender ist nur im Dezember da.")
    heute = jetzt.date().isoformat()
    offen = z.setdefault("advent", [])
    if heute in offen:
        _reaktion(z, "Das Türchen von heute ist schon offen – morgen gibt's das nächste! 🎄", "froh")
        return z
    offen.append(heute)
    del offen[:-30]
    fund = ADVENT[(jetzt.day - 1) % len(ADVENT)] if jetzt.day < 24 else "geschenk"
    symbol, name = fund_geben(z, jetzt, fund, "Adventskalender")
    notiere(z, jetzt, "fund", "Türchen %d: %s %s" % (jetzt.day, name, symbol))
    _reaktion(z, "Türchen %d ist offen: %s %s – fürs Sammelalbum!" % (jetzt.day, name, symbol), "jubel")
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 5)
    return z


def bitte_info(z, jetzt):
    woche = _woche(jetzt)
    b = z.get("bitte")
    if not isinstance(b, dict) or b.get("woche") != woche or b.get("id") not in {x[0] for x in BITTEN}:
        nr = (jetzt.isocalendar()[1] + len(str(z.get("start", "")))) % len(BITTEN)
        b = z["bitte"] = {"woche": woche, "id": BITTEN[nr][0], "stand": 0, "tage": [], "fertig": False}
    _, text, symbol, noetig = next(x for x in BITTEN if x[0] == b["id"])
    return {"id": b["id"], "text": text, "symbol": symbol, "stand": min(b["stand"], noetig), "noetig": noetig, "fertig": b["fertig"]}


def zaehlen(z, jetzt, art):
    """Fortschritt der Wochen-Bitte; bei „an N Tagen“-Bitten zählt jeder Tag einmal. Fertig -> Überraschung."""
    info = bitte_info(z, jetzt)
    b = z["bitte"]
    if b["fertig"] or info["id"] != art:
        return
    if art in ("trick", "zaehne", "besuch"):
        heute = jetzt.date().isoformat()
        if heute in b["tage"]:
            return
        b["tage"].append(heute)
    b["stand"] += 1
    if b["stand"] >= info["noetig"]:
        b["fertig"] = True
        fund = BITTE_BELOHNUNG[jetzt.isocalendar()[1] % len(BITTE_BELOHNUNG)]
        symbol, name = fund_geben(z, jetzt, fund, "Wochen-Bitte")
        z["naehe"] = min(100, z["naehe"] + 5)
        notiere(z, jetzt, "fund", "Wochen-Bitte erfüllt – Überraschung: %s %s" % (name, symbol))
        _reaktion(z, "Du hast meine Bitte erfüllt! Überraschung: %s %s – für dein Sammelalbum!" % (name, symbol), "jubel")


def album_info(z):
    album = [x for x in (z.get("album") or []) if isinstance(x, dict) and x.get("id") in FUNDE]
    arten = []
    for x in album:
        if x["id"] not in arten:
            arten.append(x["id"])
    return {"funde": [{"id": a, "symbol": FUNDE[a][0], "name": FUNDE[a][1], "anzahl": sum(1 for x in album if x["id"] == a)} for a in arten],
            "verschieden": len(arten), "gesamt": len(FUNDE)}


def wochen_besuch(z, jetzt):
    """Beim Öffnen: Freundschafts-Stufe aufsteigen, Mitbringsel (ab Beste Freunde), Besuchstag zählen. Rückgabe: Satz oder None."""
    satz = None
    zaehlen(z, jetzt, "besuch")
    f = freundschaft(z, jetzt)
    alt = z.get("freund_stufe", 0)
    if f["stufe"] > alt:
        z["freund_stufe"] = f["stufe"]
        notiere(z, jetzt, "freund", "Freundschaft: %s %s" % (f["name"], f["symbol"]))
        satz = FREUND_SATZ.get(f["stufe"])
    elif f["stufe"] >= 2 and not _nacht(jetzt.hour):
        try:
            zuletzt = datetime.fromisoformat(z["mitbringsel"])
        except (KeyError, TypeError, ValueError):
            zuletzt = None
        if not zuletzt or jetzt - zuletzt >= timedelta(days=MITBRINGSEL_TAGE):
            z["mitbringsel"] = jetzt.isoformat(timespec="seconds")
            fund = FUNDE_ALLTAG[(jetzt.toordinal() + len(z.get("album") or [])) % len(FUNDE_ALLTAG)]
            symbol, name = fund_geben(z, jetzt, fund, "Mitbringsel")
            notiere(z, jetzt, "fund", "Franzi hat mir etwas mitgebracht: %s %s" % (name, symbol))
            satz = "Schau mal, was ich gefunden habe: %s! Das ist für dein Album. %s" % (name, symbol)
    return satz


def geheimnis(z, jetzt):
    return GEHEIMNISSE[jetzt.toordinal() % len(GEHEIMNISSE)] if z.get("freund_stufe", 0) >= 3 else None
