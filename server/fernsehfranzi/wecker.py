"""FernsehFranzi 3.5 - Wecker „wie im Handy“.

Einstellungen (einstellungen.json, Feld "wecker"):
    {"aktiv": true,            # Eltern: Wecker überhaupt erlaubt
     "fruehestens": "06:00",   # Eltern: keine Weckzeit davor
     "max_laut": 60,           # Eltern: höchste Lautstärke (Prozent)
     "toene": "",              # Eltern: FileBrowser-Freigabelink des Ordners mit Wecktönen
     "liste": [{"nr": 1, "zeit": "07:00", "tage": [0,1,2,3,4], "ton": "Lieblingslied.mp3", "laut": 50, "an": true}]}
Die Liste stellt das Kind am Fernseher ein (und die Eltern auf der Eltern-Seite).
8.1: "ferien_aus" (Eltern): in Ferien und an freien Tagen klingelt KEIN Wecker - auch keiner, den das Kind selbst stellt.
"kind_darf" (Eltern, Vorgabe ja): darf das Kind am Fernseher Wecker stellen? Ist der Wecker aus oder das Stellen nicht erlaubt,
lehnt der Server Änderungen vom Fernseher ab; „wann“ und „aus_am“ der Eltern bleiben bei Änderungen des Kindes erhalten.
"""
from datetime import datetime, timedelta

from . import hoerbuch

VORGABE = {"aktiv": True, "fruehestens": "06:00", "max_laut": 60, "toene": "", "liste": [], "ferien_aus": False, "kind_darf": True}
HOECHSTENS = 5
SCHLUMMERN_MIN = 5
SONNE_WAHL = (0, 5, 10, 15, 20, 30)          # 4.0: Minuten Sonnenaufgang vor dem Wecken (0 = aus)
SZENEN = ("huegel", "ostsee", "wald")          # 6.6: Weckszene (8.0.30: alle drei mit selbst erzeugten Geräuschen)
# 8.0.30: was zur Weckzeit klingt - "" = Weckton/sanfter Ton, "szene" = Szenen-Geräusche lauter, "melodie-…" = eingebaute Melodie
KLAENGE = ("", "szene", "melodie-spieluhr", "melodie-glocken", "melodie-fanfare", "melodie-vogel")
# 8.0.90: an welchen Tagen - "immer" (wie bisher), "schule" (nicht in Ferien/an Feiertagen), "frei" (nur Ferien/Feiertage);
# "aus_am": ein Datum (JJJJ-MM-TT), an dem dieser Wecker einmal nicht klingelt (z. B. krank, Ausflug)
WANN = ("immer", "schule", "frei")


def gilt_am(e, tag, frei_am=None, w=None):
    """8.0.90: Klingelt dieser Wecker an diesem Tag? frei_am(tag) -> True in Ferien/an Feiertagen (vom Hub).
    8.1: w["ferien_aus"] - an freien Tagen klingelt gar kein Wecker."""
    if tag.weekday() not in e.get("tage", []) or e.get("aus_am") == tag.isoformat():
        return False
    if w and w.get("ferien_aus") and frei_am is not None and frei_am(tag):
        return False
    wann = e.get("wann", "immer")
    if wann == "immer" or frei_am is None:
        return True
    return (wann == "frei") == bool(frei_am(tag))


def _uhr(text, wo):
    try:
        return datetime.strptime(str(text), "%H:%M").time()
    except ValueError:
        raise ValueError("%s: Uhrzeit fehlt." % wo) from None


def einstellungen(gespeichert):
    w = dict(VORGABE)
    w.update(gespeichert or {})
    w["liste"] = [dict(x) for x in w.get("liste") or []]
    return w


def pruefe(w):
    """Wirft ValueError mit verständlichem Text."""
    if not isinstance(w, dict) or set(w) - set(VORGABE):
        raise ValueError("Wecker: unbekannte Felder.")
    w = einstellungen(w)
    if not isinstance(w["aktiv"], bool):
        raise ValueError("Wecker: an/aus muss ja/nein sein.")
    if not isinstance(w["ferien_aus"], bool) or not isinstance(w["kind_darf"], bool):
        raise ValueError("Wecker: „in den Ferien aus“ und „Kind darf stellen“ müssen ja/nein sein.")
    frueh = _uhr(w["fruehestens"], "Frühestens")
    if not isinstance(w["max_laut"], int) or isinstance(w["max_laut"], bool) or not 10 <= w["max_laut"] <= 100:
        raise ValueError("Wecker: höchste Lautstärke 10 bis 100 %.")
    if w["toene"] and hoerbuch.pruefe_freigabe(w["toene"]):
        raise ValueError("Wecktöne: %s." % hoerbuch.pruefe_freigabe(w["toene"]))
    if not isinstance(w["liste"], list) or len(w["liste"]) > HOECHSTENS:
        raise ValueError("Höchstens %d Wecker." % HOECHSTENS)
    nummern = set()
    for e in w["liste"]:
        if not isinstance(e, dict) or set(e) - {"nr", "zeit", "tage", "ton", "laut", "an", "sonne", "szene", "klang", "szene_ton", "wann", "aus_am"}:
            raise ValueError("Wecker: unbekannte Felder.")
        nr = e.get("nr")
        if not isinstance(nr, int) or nr in nummern or not 0 < nr < 1000:
            raise ValueError("Wecker: Nummer fehlt oder doppelt.")
        nummern.add(nr)
        zeit = _uhr(e.get("zeit"), "Wecker %d" % nr)
        if zeit < frueh:
            raise ValueError("Wecker %s: frühestens %s Uhr." % (e["zeit"], w["fruehestens"]))
        if not e.get("tage") or not all(isinstance(t, int) and 0 <= t <= 6 for t in e["tage"]):
            raise ValueError("Wecker %s: mindestens ein Wochentag." % e["zeit"])
        if e.get("ton"):
            hoerbuch.sauberer_pfad(e["ton"])
            if not e["ton"].lower().endswith(hoerbuch.AUDIO):
                raise ValueError("Weckton muss eine Audiodatei sein.")
        laut = e.get("laut", w["max_laut"])
        if not isinstance(laut, int) or isinstance(laut, bool) or not 5 <= laut <= 100:
            raise ValueError("Wecker %s: Lautstärke 5 bis 100 %%." % e["zeit"])
        if e.get("sonne", 0) not in SONNE_WAHL:
            raise ValueError("Wecker %s: Sonnenaufgang 0, 5, 10, 15, 20 oder 30 Minuten." % e["zeit"])
        if e.get("klang", "") not in KLAENGE:
            raise ValueError("Wecker %s: unbekannter Weckklang." % e["zeit"])
        if e.get("szene_ton"):                                             # 8.0.30: eigener Klang beim Sonnenaufgang
            hoerbuch.sauberer_pfad(e["szene_ton"])
            if not e["szene_ton"].lower().endswith(hoerbuch.AUDIO):
                raise ValueError("Klang beim Sonnenaufgang muss eine Audiodatei sein.")
        if e.get("szene", "huegel") not in SZENEN:
            raise ValueError("Wecker %s: Szene Hügel, Ostsee oder Wald." % e["zeit"])
        if not isinstance(e.get("an", True), bool):
            raise ValueError("Wecker: an/aus muss ja/nein sein.")
        if e.get("wann", "immer") not in WANN:
            raise ValueError("Wecker %s: immer, nur an Schultagen oder nur an freien Tagen." % e["zeit"])
        if e.get("aus_am"):
            try:
                datetime.strptime(str(e["aus_am"]), "%Y-%m-%d")
            except ValueError:
                raise ValueError("Wecker %s: „einmal nicht“ braucht ein Datum." % e["zeit"]) from None
    return w


def faellig(w, jetzt, erledigt, frei_am=None):
    """Wecker, die jetzt klingeln sollen (innerhalb von 2 Minuten nach der Weckzeit, je Tag einmal)."""
    if not w["aktiv"]:
        return []
    ergebnis = []
    for e in w["liste"]:
        if not e.get("an", True) or not gilt_am(e, jetzt.date(), frei_am, w):
            continue
        zeit = datetime.combine(jetzt.date(), _uhr(e["zeit"], "Wecker"))
        schluessel = "wecker:%s:%d:%s" % (jetzt.date().isoformat(), e["nr"], e["zeit"])
        if zeit <= jetzt < zeit + timedelta(minutes=2) and schluessel not in erledigt:
            erledigt.add(schluessel)
            ergebnis.append(e)
    return ergebnis


def sonnenaufgang_faellig(w, jetzt, erledigt, frei_am=None):
    """Wecker, deren Sonnenaufgang jetzt beginnt (Weckzeit minus „sonne“ Minuten)."""
    if not w["aktiv"]:
        return []
    ergebnis = []
    for e in w["liste"]:
        minuten = int(e.get("sonne", 0) or 0)
        if not minuten or not e.get("an", True):
            continue
        weck = datetime.combine(jetzt.date(), _uhr(e["zeit"], "Wecker"))
        beginn = weck - timedelta(minutes=minuten)
        if not gilt_am(e, weck.date(), frei_am, w):
            continue
        schluessel = "sonne:%s:%d:%s" % (weck.date().isoformat(), e["nr"], e["zeit"])
        if beginn <= jetzt < beginn + timedelta(minutes=2) and schluessel not in erledigt:
            erledigt.add(schluessel)
            ergebnis.append((e, minuten))
    return ergebnis


def naechster(w, jetzt, tage=7, frei_am=None):
    """6.1: Wann der Fernseher als Nächstes für einen Wecker angehen muss (Weckzeit minus Sonnenaufgang) - oder None."""
    if not w["aktiv"]:
        return None
    beste = None
    for e in w["liste"]:
        if not e.get("an", True):
            continue
        for plus in range(tage + 1):
            tag = jetzt.date() + timedelta(days=plus)
            if not gilt_am(e, tag, frei_am, w):
                continue
            beginn = datetime.combine(tag, _uhr(e["zeit"], "Wecker")) - timedelta(minutes=int(e.get("sonne", 0) or 0))
            if beginn > jetzt:
                beste = beginn if beste is None or beginn < beste else beste
                break
    return beste


def naechster_eintrag(w, jetzt, frei_am=None, tage=14):
    """8.0.90: (Weckzeit, Eintrag) des nächsten Weckers - für die Eltern-Seite („Nächster Wecker: Do 06:50“)."""
    if not w["aktiv"]:
        return None
    beste = None
    for e in w["liste"]:
        if not e.get("an", True):
            continue
        for plus in range(tage + 1):
            tag = jetzt.date() + timedelta(days=plus)
            if not gilt_am(e, tag, frei_am, w):
                continue
            zeit = datetime.combine(tag, _uhr(e["zeit"], "Wecker"))
            if zeit > jetzt:
                if beste is None or zeit < beste[0]:
                    beste = (zeit, e)
                break
    return beste


def lautstaerke(w, eintrag):
    return min(int(w["max_laut"]), int(eintrag.get("laut", w["max_laut"])))
