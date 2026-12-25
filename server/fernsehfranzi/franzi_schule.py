"""8.0.234: Franzi geht zur Schule - ist sie gewachsen, ist sie an Schultagen von 8 bis 12 Uhr „in der Schule“.

- Schultag = Montag bis Freitag, keine Ferien/Feiertage (Kalender der Eltern), Franzi nicht krank und nicht auf Reise.
- Während der Schule ist sie am Fernseher nicht zu sehen; ihr Zimmer zeigt eine Karte mit Schulranzen und Fach des Tages.
- Beim ersten Besuch nach der Schule erzählt sie, was sie gelernt hat, und bittet um Hilfe bei den Hausaufgaben
  (drei Fragen, einmal am Tag). Richtige Antworten machen sie glücklich und kommen ins Tagebuch; nach 10 Hausaufgaben
  gibt es ein Zeugnis im Tagebuch.
- Eltern können es abschalten (einstellungen["franzi"]["schule"], ab Werk an).

Zustand in franzi.json: z["schule"] = {"tag": ISO-Datum des letzten Schultags mit Rückkehr, "fach": Nummer,
"hausaufgabe": "offen"|"fertig", "richtig": n, "hefte": Anzahl gemachter Hausaufgaben}.
"""
import random

from . import lernpaket

SCHULE_VON, SCHULE_BIS = 8, 12
FRAGEN_JE_TAG = 3
ZEUGNIS_NACH = 10
SCHUL_LEVEL = 25          # 8.0.240: erst ab Level 25 (dann bekommt Franzi Arme und Beine) - nicht schon mit franzi-wachsen-2 (Altbestand)

# (Fach, Symbol, was Franzi gelernt hat, Hausaufgaben). Hausaufgaben: Fach der Lernpakete - oder eigene Fragen
# (Frage, Antworten, Nummer der richtigen) für Fächer, die es dort nicht gibt
FAECHER = (
    ("Mathe", "🔢", "Wir haben Malnehmen geübt – ich kann jetzt die Dreierreihe!", "mathe"),
    ("Deutsch", "📖", "Wir haben Nomen gesucht – die schreibt man groß!", "deutsch"),
    ("Sachkunde", "🌍", "Wir haben gelernt, wie aus einer Raupe ein Schmetterling wird!", "sachkunde"),
    ("Englisch", "🇬🇧", "Wir haben Farben auf Englisch gelernt – red, blue, yellow!", "englisch"),
    ("Musik", "🎵", "Wir haben ein Lied mit Klatschen gesungen – im Takt!", (
        ("Welches Instrument hat Saiten?", ("Gitarre", "Trommel", "Flöte"), 0),
        ("Wie viele Linien hat ein Notensystem?", ("3", "5", "7"), 1),
        ("Womit spielt man Schlagzeug?", ("mit einem Bogen", "mit den Füßen allein", "mit Stöcken"), 2),
        ("Welches Instrument bläst man?", ("Trompete", "Klavier", "Geige"), 0),
        ("Was ist ein Chor?", ("ein Tanz", "eine Gruppe, die singt", "eine Trommel"), 1))),
    ("Sport", "⚽", "Wir sind über Bänke balanciert – ich bin nicht runtergefallen!", (
        ("Wie viele Spieler hat eine Fußballmannschaft auf dem Feld?", ("11", "5", "20"), 0),
        ("Was macht man vor dem Sport?", ("schlafen", "aufwärmen", "Eis essen"), 1),
        ("Womit spielt man Tennis?", ("mit einem Schläger", "mit einem Stock", "mit den Händen"), 0),
        ("Was trinkt man am besten nach dem Sport?", ("Limo", "Kakao", "Wasser"), 2))),
    ("Kunst", "🎨", "Wir haben mit Wasserfarben gemalt – Blau und Gelb ergibt Grün!", (
        ("Blau und Gelb gemischt ergibt …", ("Grün", "Rot", "Lila"), 0),
        ("Rot und Gelb gemischt ergibt …", ("Braun", "Orange", "Rosa"), 1),
        ("Rot und Blau gemischt ergibt …", ("Grün", "Grau", "Lila"), 2),
        ("Womit malt man mit Wasserfarben?", ("mit einem Pinsel", "mit einer Gabel", "mit einem Löffel"), 0))),
)


def einstellung_an(einst):
    return (einst or {}).get("schule", True) is not False


def gewachsen(einst):
    """8.0.240: Franzis Level (aus den verdienten Sternen, von franzi_welt als einst["_level"] mitgegeben)."""
    return int((einst or {}).get("_level") or 0) >= SCHUL_LEVEL


def schultag(jetzt, ferien):
    return jetzt.weekday() < 5 and not ferien


def fach_heute(jetzt):
    return (jetzt.toordinal() * 3) % len(FAECHER)


def geht_zur_schule(einst, z, jetzt, ferien, krank=False):
    """Geht Franzi heute zur Schule? (Unabhängig von der Uhrzeit.)"""
    return (einstellung_an(einst) and gewachsen(einst) and schultag(jetzt, ferien) and not krank
            and not (z or {}).get("abenteuer"))


def in_der_schule(einst, z, jetzt, ferien, krank=False):
    return geht_zur_schule(einst, z, jetzt, ferien, krank) and SCHULE_VON <= jetzt.hour < SCHULE_BIS


def fragen(nr, klasse=2):
    """Alle Fragen eines Fachs: (Frage, drei Antworten, Nummer der richtigen). Mathe, Deutsch, Sachkunde und Englisch kommen aus den
    Lernpaketen der Klasse des Kindes - nur kurze Auswahlfragen ohne Bild und Ton."""
    quelle = FAECHER[nr][3]
    if not isinstance(quelle, str):
        return list(quelle)
    klasse, aus = klasse or 2, []
    for stufe in sorted((1, 2, 3, 4), key=lambda x: (abs(x - klasse), x)):       # reicht die eigene Klasse nicht, hilft die nächste aus
        for pid in [i for i, p in lernpaket.GERAET.pakete().items() if p["fach"] == quelle and p["stufe"] == stufe]:
            for s in lernpaket.GERAET.paket(pid)["stationen"]:
                for a in s.get("aufgaben", []):
                    if a.get("art", "wahl") == "wahl" and len(a["falsch"]) >= 2 and not {"bild", "ton", "knobel"} & set(a) \
                            and len(a["frage"]) <= 80 and max(map(len, [a["richtig"]] + a["falsch"])) <= 32:
                        z = random.Random(a["frage"])
                        antworten = z.sample([a["richtig"]] + z.sample(a["falsch"], 2), 3)
                        aus.append((a["frage"], tuple(antworten), antworten.index(a["richtig"])))
        if len(aus) >= 6:
            break
    return aus


def hausaufgaben(jetzt, nr=None, klasse=2):
    """Die drei Fragen des Tages (gleich für den ganzen Tag)."""
    liste = fragen(fach_heute(jetzt) if nr is None else nr, klasse)
    return random.Random(jetzt.toordinal()).sample(liste, min(FRAGEN_JE_TAG, len(liste)))


def zurueck(einst, z, jetzt, ferien, krank=False):
    """Erster Besuch nach der Schule: Franzi erzählt (einmal am Tag). Gibt den Satz zurück oder None. Ändert z."""
    if not geht_zur_schule(einst, z, jetzt, ferien, krank) or jetzt.hour < SCHULE_BIS:
        return None
    s = z.setdefault("schule", {})
    heute = jetzt.date().isoformat()
    if s.get("tag") == heute:
        return None
    nr = fach_heute(jetzt)
    fach, symbol, gelernt, _ = FAECHER[nr]
    s.update({"tag": heute, "fach": nr, "hausaufgabe": "offen", "richtig": 0})
    z["tagebuch"].append({"zeit": jetzt.isoformat(timespec="minutes"), "art": "schule",
                          "text": "In der Schule: %s %s – %s" % (symbol, fach, gelernt)})
    return "Ich bin aus der Schule zurück! Heute hatten wir %s %s. %s Hilfst du mir bei den Hausaufgaben? ✏️" % (fach, symbol, gelernt)


def hausaufgabe_fertig(z, jetzt, richtig):
    """Hausaufgaben gemacht (richtig = Anzahl richtiger Antworten). Einmal am Tag; gibt (Satz, Gesicht) zurück."""
    s = (z or {}).get("schule") or {}
    if s.get("tag") != jetzt.date().isoformat() or s.get("hausaufgabe") != "offen":
        raise ValueError("Heute gibt es keine Hausaufgaben mehr.")
    if not isinstance(richtig, int) or isinstance(richtig, bool) or not 0 <= richtig <= FRAGEN_JE_TAG:
        raise ValueError("Ungültige Zahl richtiger Antworten.")
    fach = FAECHER[s.get("fach", 0) % len(FAECHER)][0]
    s["hausaufgabe"], s["richtig"] = "fertig", richtig
    s["hefte"] = int(s.get("hefte") or 0) + 1
    z["werte"]["glueck"] = min(100.0, z["werte"]["glueck"] + 4 * richtig + 2)
    z["tagebuch"].append({"zeit": jetzt.isoformat(timespec="minutes"), "art": "schule",
                          "text": "Hausaufgaben %s zusammen gemacht: %d von %d richtig." % (fach, richtig, FRAGEN_JE_TAG)})
    if s["hefte"] % ZEUGNIS_NACH == 0:
        z["tagebuch"].append({"zeit": jetzt.isoformat(timespec="minutes"), "art": "schule",
                              "text": "📜 Zeugnis: %d Hausaufgaben gemacht – „Franzi ist fleißig und hilfsbereit!“" % s["hefte"]})
        return "Juhu, ich hab ein Zeugnis bekommen – weil wir so fleißig waren! 📜", "jubel"
    if richtig == FRAGEN_JE_TAG:
        return "Alles richtig! Danke, dass du mir hilfst – du bist die beste Lehrerin! 🌟", "jubel"
    if richtig:
        return "Geschafft! %d von %d richtig – den Rest üben wir morgen. 💛" % (richtig, FRAGEN_JE_TAG), "froh"
    return "Puh, war das schwer! Macht nichts – morgen klappt's bestimmt. 💛", "froh"


def info(einst, z, jetzt, ferien, krank=False):
    """Für den Fernseher (Franzis Zimmer)."""
    if not geht_zur_schule(einst, z, jetzt, ferien, krank):
        return None
    nr = fach_heute(jetzt)
    fach, symbol = FAECHER[nr][0], FAECHER[nr][1]
    s = (z or {}).get("schule") or {}
    offen = s.get("tag") == jetzt.date().isoformat() and s.get("hausaufgabe") == "offen"
    return {"jetzt": SCHULE_VON <= jetzt.hour < SCHULE_BIS, "bis": "%02d:00" % SCHULE_BIS, "fach": fach, "symbol": symbol,
            "hausaufgabe": [{"frage": f, "antworten": list(a), "richtig": r} for f, a, r in hausaufgaben(jetzt, nr, (einst or {}).get("_klasse"))] if offen else None,
            "fertig": s.get("tag") == jetzt.date().isoformat() and s.get("hausaufgabe") == "fertig",
            "hefte": int(s.get("hefte") or 0)}
