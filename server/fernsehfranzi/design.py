"""FernsehFranzi 5.0 - Farben und Ansichten der Startseite.

Das Kind wählt Farbe und Ansicht am Fernseher („Gestalten“). Die Eltern legen fest, was es gibt, und ob abends automatisch
dunkel wird. 6.0: klare Farben in Paaren (dunkel / hell); abends wird nur eine helle Farbe durch ihre dunkle Schwester
ersetzt, eine dunkle Wahl bleibt. Spiele, Player und der Elternbereich bleiben in jeder Farbe dunkel.
"""
import re

# (Kennung, Name, hell?, Schwester) - 6.0
DESIGNS = (
    # 8.0.41: die schlichten Farben (Blau, Grün, Lila, Rot, Schwarz, Hellblau, Mint, Rosa, Sonnengelb, Weiß) sind entfernt -
    # es gibt nur noch die gezeichneten Themes. Eine frühere Farbwahl wird zu „Hügel“ (ALT).
    # 8.0.31: Themes - eigene Zeichnungen (web/bilder/themes/<id>.jpg), dunkel genug für Schrift, bleiben auch abends.
    # Nachtruhe, Sperre, Auszeit und Schoner nehmen die Nacht-Version des Themes (<id>-nacht.jpg bzw. abgedunkelt).
    ("huegel", "🌄 Hügel", False, "huegel"), ("ostsee", "🌊 Ostsee", False, "ostsee"), ("wald", "🌲 Wald", False, "wald"),
    ("rockband", "🎸 Rockband", False, "rockband"), ("cyber", "💠 Cyber", False, "cyber"), ("werkstatt", "🔧 Werkstatt", False, "werkstatt"),
)
WELTEN = ("rockband",)                        # Themes, die Franzi passend anziehen (Sonnenbrille)
BILD_DESIGNS = ("huegel", "ostsee", "wald", "rockband", "cyber", "werkstatt")
KENNUNGEN = tuple(k for k, _, _, _ in DESIGNS)
SCHWESTER = {k: sw for k, _, _, sw in DESIGNS}
# Namen bis 5.3 -> 6.0 (einmalig umgezogen; alte Werte werden auch beim Lesen noch verstanden)
ALT = {"weltall": "blau", "ozean": "blau", "sonne": "rot",   # 8.0.31: „wald“ ist jetzt ein Theme (5.3-Name längst umgezogen)
       "bonbon": "lila", "nacht": "schwarz",
       "himmel": "hellblau", "zuckerwatte": "rosa", "wiese": "mint", "regenbogen": "gelb",
       # 8.0.31: alte Welten und Bild-Hintergründe -> neue Themes
       "rock": "rockband", "unterwasser": "ostsee", "raumstation": "cyber", "berge": "huegel", "liebe": "rosa",
       "system": "cyber", "weltraum": "cyber"}
ALT.update({k: "huegel" for k in ("blau", "gruen", "lila", "rot", "schwarz", "hellblau", "mint", "rosa", "gelb", "weiss")})
ALT.update({k: "huegel" for k, v in list(ALT.items()) if v not in BILD_DESIGNS})     # alte Namen, die auf Farben zeigten
ANSICHTEN = (("konsole", "🎮 Konsole"), ("seitenleiste", "📋 Seitenleiste"), ("karussell", "🎠 Karussell"),
             ("studio", "🎧 Studio (für Große)"),           # 8.0.290: eigener Aufbau mit Cockpit (Uhr, Kalender, Vorfreude)
             ("kino", "🎬 Kino"), ("buehne", "🎸 Bühne"),     # 8.0.316: große ruhige Kacheln im Dunkeln / Bandbühne im Scheinwerfer
             ("eigen", "✨ Meine eigene"))                     # 8.0.317: baut sich das Kind selbst (EIGEN)
ALTE_ANSICHTEN = ["konsole", "seitenleiste", "karussell"]     # bis 8.0.289 alle - wer alle erlaubt hatte, bekommt Studio dazu
NEUE_ANSICHTEN = ["kino", "buehne", "eigen"]       # 8.0.316/317: wer Konsole und Studio erlaubt hat, bekommt sie einmal dazu
# 8.0.290: Seitenleiste und Karussell wirken seit dem Umbau der Startseite (6.0, Zuhause + Ordner) nicht mehr - angeboten
# werden nur Ansichten, die die Startseite wirklich zeigt. Alte gespeicherte Werte bleiben gültig und zeigen die Konsole.
AKTIV = ("konsole", "studio", "kino", "buehne", "eigen")
# 8.0.317: „Meine eigene“ - was das Kind unter Gestalten → „Meine Ansicht bauen“ einstellt (der erste Wert ist die Vorgabe).
# Gespeichert in startseite.eigen, das Aussehen steht in tv-final.css (body[data-ansicht="eigen"]).
EIGEN = {"spalte": ("links", "rechts", "aus"), "groesse": ("mittel", "klein", "gross"), "form": ("rund", "eckig"),
         "farbe": ("gold", "pink", "tuerkis", "gruen", "blau", "lila", "rot"), "szene": ("mittel", "hell", "dunkel"),
         "licht": ("auto", "hell", "dunkel")}                     # v9: „Klar“ nach Tageszeit oder fest (8.x liest es nicht)
INFOS = ("plan", "diamanten", "bass", "kalender", "post", "meintag", "vorfreude", "retro")      # Karten der Seitenspalte (web/js/studio.js)
ANSICHT_IDS = tuple(k for k, _ in ANSICHTEN)
HELL = frozenset(k for k, _, h, _ in DESIGNS if h)
DUNKEL = tuple(k for k, _, h, _ in DESIGNS if not h)
VORGABE = {"erlaubt": list(KENNUNGEN), "ansichten": list(ANSICHT_IDS), "abend_aktiv": False, "abend_ab": "19:00", "morgen_ab": "06:30",
           "animation": "sparsam", "hintergruende": {}, "hintergrund_ordner": ""}   # 6.9.42: eigenes Bild je Farbe
ANIMATIONEN = ("aus", "sparsam", "hoch")   # 6.8.12: aus = still, sparsam = Pi 3, hoch = flüssig (Pi 5)
FELDER = set(VORGABE) | {"abend_design"}     # abend_design: bis 5.3, wird nicht mehr gebraucht (abends: dunkle Schwester)
UHRZEIT = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]\Z")
BILDNAME = re.compile(r"\Ahg-[0-9a-f]{12}\.(png|jpg|webp)\Z")


def eigen_einstellungen(roh):
    """Vollständige Angaben für „Meine eigene“ - Fehlendes und Unbekanntes wird zur Vorgabe."""
    roh = roh if isinstance(roh, dict) else {}
    aus = {k: roh[k] if roh.get(k) in werte else werte[0] for k, werte in EIGEN.items()}
    infos = roh.get("infos")
    aus["infos"] = [x for x in INFOS if x in infos] if isinstance(infos, list) else list(INFOS)
    return aus


def pruefe_eigen(roh):
    if not isinstance(roh, dict) or set(roh) - set(EIGEN) - {"infos"}:
        raise ValueError("Meine Ansicht: unbekannte Felder.")
    if any(roh[k] not in EIGEN[k] for k in EIGEN if k in roh):
        raise ValueError("Meine Ansicht: unbekannte Auswahl.")
    infos = roh.get("infos", [])
    if not isinstance(infos, list) or any(x not in INFOS for x in infos) or len(set(infos)) != len(infos):
        raise ValueError("Meine Ansicht: unbekannte Karten.")


def neu(kennung):
    """Farbe in der Kennung von 6.0 (alte Namen werden übersetzt)."""
    return ALT.get(kennung, kennung)


def einstellungen(roh):
    """Vollständige Design-Einstellung (fehlende Felder mit Vorgabe, alte Farbnamen übersetzt)."""
    d = dict(VORGABE, **{k: v for k, v in (roh or {}).items() if k in VORGABE})
    if isinstance(d["erlaubt"], list):
        d["erlaubt"] = list(dict.fromkeys(neu(x) for x in d["erlaubt"]))
    if isinstance(d["hintergruende"], dict):                  # 8.0.41: eigene Bilder zu gelöschten Farben fallen weg
        d["hintergruende"] = {k: v for k, v in d["hintergruende"].items() if k in KENNUNGEN}
    return d


def migriere(einst):
    """Einmalig beim Start (6.0): alte Farbnamen in einstellungen.json umstellen. Rückgabe: ob sich etwas geändert hat."""
    geaendert = False
    st = einst.get("startseite")
    if isinstance(st, dict) and st.get("thema") in ALT:
        st["thema"] = ALT[st["thema"]]
        geaendert = True
    d = einst.get("design")
    if isinstance(d, dict):
        if isinstance(d.get("hintergruende"), dict) and any(k in ALT for k in d["hintergruende"]):     # 8.0.41
            d["hintergruende"] = {k: v for k, v in d["hintergruende"].items() if k in KENNUNGEN}
            geaendert = True
        if isinstance(d.get("erlaubt"), list) and any(x in ALT for x in d["erlaubt"]):
            d["erlaubt"] = list(dict.fromkeys(neu(x) for x in d["erlaubt"]))
            geaendert = True
        if "abend_design" in d:
            del d["abend_design"]
            geaendert = True
        # 8.0.31: die neuen Themes einmalig zu einer gespeicherten Auswahl dazunehmen (vorher 6.9.46 mit den alten Bildern)
        if isinstance(d.get("erlaubt"), list) and not einst.get("migration_8031"):
            d["erlaubt"] = list(dict.fromkeys(d["erlaubt"] + list(BILD_DESIGNS)))
            geaendert = True
    if isinstance(d, dict) and d.get("ansichten") == ALTE_ANSICHTEN and not einst.get("migration_80290"):   # 8.0.290
        d["ansichten"] = ALTE_ANSICHTEN + ["studio"]
        geaendert = True
    if not einst.get("migration_80290"):
        einst["migration_80290"] = True
        geaendert = True
    # 8.0.316: Kino und Bühne - wer alle bisher wirksamen Ansichten (Konsole, Studio) erlaubt hat, bekommt sie einmal dazu.
    # Eine bewusste Auswahl (z. B. nur Konsole) bleibt. Danach entscheiden die Eltern (Farben & Themes → Ansichten).
    if isinstance(d, dict) and isinstance(d.get("ansichten"), list) and not einst.get("migration_ansichten_kino") \
            and {"konsole", "studio"} <= set(d["ansichten"]):
        d["ansichten"] = list(dict.fromkeys(d["ansichten"] + NEUE_ANSICHTEN))
        geaendert = True
    if not einst.get("migration_ansichten_kino"):
        einst["migration_ansichten_kino"] = True
        geaendert = True
    # 9.0.6: Die Karte „Meine Diamanten“ kommt einmal in die selbst gebaute Ansicht; danach entscheidet das Kind
    if not einst.get("migration_diamantenkarte"):
        eigen = st.get("eigen") if isinstance(st, dict) else None
        if isinstance(eigen, dict) and isinstance(eigen.get("infos"), list) and "diamanten" not in eigen["infos"]:
            eigen["infos"] = ["diamanten"] + eigen["infos"]
        einst["migration_diamantenkarte"] = True
        geaendert = True
    # v10: ebenso „Heute für dich“
    if not einst.get("migration_plankarte"):
        eigen = st.get("eigen") if isinstance(st, dict) else None
        if isinstance(eigen, dict) and isinstance(eigen.get("infos"), list) and "plan" not in eigen["infos"]:
            eigen["infos"] = ["plan"] + eigen["infos"]
        einst["migration_plankarte"] = True
        geaendert = True
    if not einst.get("migration_8031"):              # nur einmal (danach entscheiden die Eltern)
        einst["migration_8031"] = True
        geaendert = True
    return geaendert


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - FELDER:
        raise ValueError("Design: unbekannte Felder.")
    if isinstance(roh.get("hintergruende"), dict) and any(k not in KENNUNGEN for k in roh["hintergruende"]):
        raise ValueError("Design: eigener Hintergrund ungültig.")
    d = einstellungen(roh)
    if not isinstance(d["erlaubt"], list) or not d["erlaubt"] or any(x not in KENNUNGEN for x in d["erlaubt"]) \
            or len(set(d["erlaubt"])) != len(d["erlaubt"]):
        raise ValueError("Design: mindestens ein Design muss erlaubt sein.")
    if not isinstance(d["ansichten"], list) or not d["ansichten"] or any(x not in ANSICHT_IDS for x in d["ansichten"]) \
            or len(set(d["ansichten"])) != len(d["ansichten"]):
        raise ValueError("Design: mindestens eine Ansicht muss erlaubt sein.")
    if not isinstance(d["abend_aktiv"], bool):
        raise ValueError("Design: Abend-Automatik ja oder nein.")
    for feld in ("abend_ab", "morgen_ab"):
        if not isinstance(d[feld], str) or not UHRZEIT.match(d[feld]):
            raise ValueError("Design: Uhrzeit als HH:MM.")
    if d["animation"] not in ANIMATIONEN:
        raise ValueError("Design: Animationen aus, sparsam oder hoch.")
    hg = d["hintergruende"]
    if not isinstance(hg, dict) or any(k not in KENNUNGEN or not isinstance(v, str) or not BILDNAME.match(v) for k, v in hg.items()):
        raise ValueError("Design: eigener Hintergrund ungültig.")
    if not isinstance(d["hintergrund_ordner"], str):
        raise ValueError("Design: Bilder-Ordner ungültig.")
    return d


def ist_abend(d, jetzt):
    """Zwischen abend_ab und morgen_ab (über Mitternacht)."""
    if not d["abend_aktiv"]:
        return False
    hm = jetzt.strftime("%H:%M")
    ab, bis = d["abend_ab"], d["morgen_ab"]
    return (hm >= ab or hm < bis) if ab > bis else (ab <= hm < bis)


def jetzt_design(roh, gewaehlt, jetzt):
    """Das Design, das die Startseite gerade zeigt: die Wahl des Kindes (wenn erlaubt), abends eine helle Farbe als ihre
    dunkle Schwester (6.0)."""
    d = einstellungen(roh)
    gewaehlt = neu(gewaehlt)
    farbe = gewaehlt if gewaehlt in d["erlaubt"] else d["erlaubt"][0]
    if ist_abend(d, jetzt) and farbe in HELL:
        return SCHWESTER[farbe]
    return farbe


def jetzt_ansicht(roh, gewaehlt):
    d = einstellungen(roh)
    erlaubt = [a for a in d["ansichten"] if a in AKTIV] or ["konsole"]
    return gewaehlt if gewaehlt in erlaubt else erlaubt[0]


def fuer_startseite(roh, startseite, jetzt):
    d = einstellungen(roh)
    gewaehlt = neu((startseite or {}).get("thema", "huegel"))
    aktuell = jetzt_design(d, gewaehlt, jetzt)
    return {"designs": [{"id": k, "name": n, "hell": h, "abends": SCHWESTER[k] if h else k}
                        for k, n, h, _ in DESIGNS if k in d["erlaubt"]],
            "gewaehlt": gewaehlt,
            "ansichten": [{"id": k, "name": n} for k, n in ANSICHTEN if k in d["ansichten"] and k in AKTIV] or [{"id": "konsole", "name": "🎮 Konsole"}],
            "ansicht": jetzt_ansicht(d, (startseite or {}).get("ansicht", "konsole")),
            "eigen": eigen_einstellungen((startseite or {}).get("eigen")),                      # 8.0.317
            "jetzt": aktuell, "hell": aktuell in HELL, "abend": ist_abend(d, jetzt),
            "abend_ab": d["abend_ab"] if d["abend_aktiv"] else None,
            "animation": d["animation"] if d["animation"] in ANIMATIONEN else "sparsam",
            # 6.9.42: eigenes Bild der Eltern für diese Farbe (sonst das gezeichnete Motiv)
            "bild": ("/api/hintergrund?datei=" + d["hintergruende"][aktuell]) if isinstance(d["hintergruende"], dict)
                    and aktuell in d["hintergruende"] else None}
