"""FernsehFranzi 8.0.289 - Kalender für das Kind: alles, was in der Familie ansteht, an einem Ort.

Quellen:
  * eigene Einträge (Datei <daten>/kalender.json): von den Eltern (Elternbereich, Telegram /termin) und vom Kind selbst
    (am Fernseher, höchstens KIND_MAX, die Eltern sehen und löschen sie). Arten: termin, geburtstag, vorfreude.
    Wiederholen: nie, woechentlich (z. B. Training), jaehrlich (Geburtstage).
  * Feiertage des Bundeslands (ferien.feiertage), Ferien aus den Zeitregeln, Termine der Klassenkiste (nur lesen).
  * Feste Vorfreude-Tage: Weihnachten, Silvester, Ostern - als Countdown („noch 3 Mal schlafen“).
Erinnerungen: Termine mit Uhrzeit und „erinnern“ melden sich VORLAUF_MIN vorher am Fernseher; Geburtstage am Morgen.
8.1: Der Geburtstag des Kindes (Franzi-Einstellung „TT.MM.“) steht von selbst als „Mein Geburtstag“ drin (ohne Alter).
Geschenk-Erinnerung an die Eltern (Telegram): GESCHENK_TAGE vor jedem eingetragenen Geburtstag, ab GESCHENK_UHR.

Eintrag: {"id": "k…", "datum": "JJJJ-MM-TT", "zeit": "HH:MM" oder "", "titel": ≤ 40, "symbol": ≤ 8 Zeichen,
          "art": termin|geburtstag|vorfreude, "wiederholen": nie|woechentlich|jaehrlich, "erinnern": bool, "von": eltern|kind}
"""
import os
import re
import secrets
from datetime import date, datetime, timedelta

from . import daten as daten_mod
from . import ferien as ferien_mod

DATEI = "kalender.json"
KIND_MAX = 40
ALLE_MAX = 300
TITEL_MAX = 40
VORLAUF_MIN = 15
GESCHENK_TAGE = (7, 1)
GESCHENK_UHR = 9
KIND_GEB_ID = "kind-geburtstag"
ARTEN = ("termin", "geburtstag", "vorfreude")
WIEDERHOLEN = ("nie", "woechentlich", "jaehrlich")
SYMBOL_VORGABE = {"termin": "📌", "geburtstag": "🎂", "vorfreude": "🎉"}
VORSCHLAEGE = [("⚽", "Training"), ("🎸", "Bass-Unterricht"), ("🎤", "Chor"), ("🏊", "Schwimmen"), ("🧑‍🤝‍🧑", "Treffen mit Freunden"),
               ("🛏️", "Übernachtung"), ("🎂", "Geburtstagsparty"), ("🚗", "Ausflug"), ("🦷", "Zahnarzt"), ("🩺", "Arzt"),
               ("📚", "Test in der Schule"), ("🎒", "Schulausflug"), ("👵", "Oma und Opa besuchen"), ("🎬", "Kino"),
               ("🎨", "Basteln"), ("🎄", "Weihnachtsfeier")]
FESTE = (("weihnachten", "🎄", "Weihnachten", lambda j: date(j, 12, 24)), ("silvester", "🎆", "Silvester", lambda j: date(j, 12, 31)),
         ("ostern", "🐣", "Ostern", lambda j: ferien_mod.ostersonntag(j)))
DATUM = re.compile(r"\d{4}-\d{2}-\d{2}")
ZEIT = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _pfad(wurzel):
    return os.path.join(wurzel, DATEI)


def lade(wurzel):
    roh = daten_mod.lies_json(_pfad(wurzel), None)
    return [e for e in (roh.get("eintraege") if isinstance(roh, dict) else []) or [] if isinstance(e, dict) and e.get("id")]


def _schreibe(wurzel, eintraege):
    daten_mod.schreibe_json(_pfad(wurzel), {"eintraege": eintraege})


def pruefe(angaben, von):
    """Angaben prüfen und bereinigt zurückgeben (ValueError mit verständlichem Text)."""
    if not isinstance(angaben, dict):
        raise ValueError("Eintrag fehlt.")
    titel = " ".join(str(angaben.get("titel") or "").split())[:TITEL_MAX]
    if not titel:
        raise ValueError("Was steht an? Bitte einen Titel eintragen.")
    datum = str(angaben.get("datum") or "")
    try:
        if not DATUM.fullmatch(datum):
            raise ValueError
        date.fromisoformat(datum)
    except ValueError:
        raise ValueError("Bitte ein gültiges Datum wählen.") from None
    zeit = str(angaben.get("zeit") or "")
    if zeit and not ZEIT.fullmatch(zeit):
        raise ValueError("Die Uhrzeit bitte als HH:MM.")
    art = angaben.get("art") or "termin"
    if art not in ARTEN:
        raise ValueError("Unbekannte Art.")
    wiederholen = angaben.get("wiederholen") or ("jaehrlich" if art == "geburtstag" else "nie")
    if wiederholen not in WIEDERHOLEN:
        raise ValueError("Unbekannte Wiederholung.")
    symbol = str(angaben.get("symbol") or SYMBOL_VORGABE[art]).strip()[:8] or SYMBOL_VORGABE[art]
    if von == "kind" and wiederholen == "jaehrlich" and art != "geburtstag":
        wiederholen = "nie"
    return {"datum": datum, "zeit": zeit, "titel": titel, "symbol": symbol, "art": art, "wiederholen": wiederholen,
            "erinnern": bool(angaben.get("erinnern", bool(zeit))), "von": "kind" if von == "kind" else "eltern"}


def anlegen(wurzel, angaben, von):
    alle = lade(wurzel)
    e = pruefe(angaben, von)
    if len(alle) >= ALLE_MAX:
        raise ValueError("Der Kalender ist voll – bitte alte Einträge löschen.")
    if von == "kind" and sum(1 for x in alle if x.get("von") == "kind") >= KIND_MAX:
        raise ValueError("Du hast schon %d Einträge – lösch erst einen alten." % KIND_MAX)
    e["id"] = "k" + secrets.token_hex(5)
    alle.append(e)
    _schreibe(wurzel, alle)
    return e


def aendern(wurzel, kennung, angaben, von):
    alle = lade(wurzel)
    e = next((x for x in alle if x.get("id") == kennung), None)
    if not e or (von == "kind" and e.get("von") != "kind"):
        raise ValueError("Diesen Eintrag gibt es nicht (mehr).")
    e.update(pruefe({**e, **(angaben or {})}, e.get("von")))
    _schreibe(wurzel, alle)
    return e


def loeschen(wurzel, kennung, von):
    alle = lade(wurzel)
    e = next((x for x in alle if x.get("id") == kennung), None)
    if not e:
        return False
    if von == "kind" and e.get("von") != "kind":
        raise ValueError("Diesen Eintrag haben Mama oder Papa gemacht – nur sie können ihn löschen.")
    _schreibe(wurzel, [x for x in alle if x is not e])
    return True


def _vorkommen(e, von, bis):
    """Alle Tage zwischen von und bis (einschließlich), an denen ein Eintrag stattfindet."""
    start = date.fromisoformat(e["datum"])
    w = e.get("wiederholen", "nie")
    if w == "nie":
        return [start] if von <= start <= bis else []
    if w == "woechentlich":
        if bis < start:
            return []
        erster = max(start, von)
        erster += timedelta(days=(start.weekday() - erster.weekday()) % 7)
        return [erster + timedelta(days=7 * i) for i in range(((bis - erster).days // 7) + 1) if erster + timedelta(days=7 * i) <= bis]
    aus = []                                            # jaehrlich (29.2. -> 28.2. in Nicht-Schaltjahren)
    for jahr in range(von.year, bis.year + 1):
        try:
            tag = start.replace(year=jahr)
        except ValueError:
            tag = date(jahr, 2, 28)
        if von <= tag <= bis and tag >= start:
            aus.append(tag)
    return aus


def tage(eintraege, von, bis, land="", ferien=(), schultermine=(), heute=None):
    """{ISO-Datum: [Ereignis, …]} für alle Quellen. Ereignis: {titel, symbol, zeit, art, quelle, id?, von?, alter?}"""
    aus = {}

    def dazu(tag, ereignis):
        aus.setdefault(tag.isoformat(), []).append(ereignis)

    for e in eintraege:
        for tag in _vorkommen(e, von, bis):
            x = {"titel": e["titel"], "symbol": e.get("symbol") or SYMBOL_VORGABE.get(e.get("art"), "📌"), "zeit": e.get("zeit", ""),
                 "art": e.get("art", "termin"), "quelle": "eigen", "id": e["id"], "von": e.get("von", "eltern")}
            if e.get("art") == "geburtstag" and e.get("wiederholen") == "jaehrlich" and not e.get("ohne_alter"):
                jahre = tag.year - date.fromisoformat(e["datum"]).year
                if jahre > 0:
                    x["alter"] = jahre
            dazu(tag, x)
    for jahr in range(von.year, bis.year + 1):          # ohne Bundesland: nur die bundesweiten Feiertage
        for tag, name in ferien_mod.feiertage(land, jahr):
            if von <= tag <= bis:
                dazu(tag, {"titel": name, "symbol": "🎌", "zeit": "", "art": "feiertag", "quelle": "feiertag"})
    for anfang, ende in ferien or ():
        try:
            a, b = date.fromisoformat(anfang), date.fromisoformat(ende)
        except (TypeError, ValueError):
            continue
        if a <= bis and b >= von and (b - a).days >= 1:      # einzelne freie Tage stehen schon als Feiertag da
            if von <= a <= bis:
                dazu(a, {"titel": "Ferien beginnen", "symbol": "🏖️", "zeit": "", "art": "ferien", "quelle": "ferien", "bis": ende})
            if von <= b <= bis:
                dazu(b, {"titel": "Letzter Ferientag", "symbol": "🎒", "zeit": "", "art": "ferien", "quelle": "ferien"})
    for t in schultermine or ():
        try:
            tag = date.fromisoformat(t.get("datum"))
        except (TypeError, ValueError, AttributeError):
            continue
        if von <= tag <= bis:
            dazu(tag, {"titel": str(t.get("titel") or "Schule")[:60], "symbol": "🏫", "zeit": t.get("uhr") or "", "art": "schule", "quelle": "schule"})
    for jahr in range(von.year, bis.year + 1):
        for _, symbol, name, wann in FESTE:
            tag = wann(jahr)
            if von <= tag <= bis and not any(x["titel"] == name for x in aus.get(tag.isoformat(), [])):
                dazu(tag, {"titel": name, "symbol": symbol, "zeit": "", "art": "fest", "quelle": "fest"})
    for liste in aus.values():
        liste.sort(key=lambda x: (x.get("zeit") or "99", x["titel"]))
    return aus


def ferien_an(tag, ferien):
    for anfang, ende in ferien or ():
        try:
            if date.fromisoformat(anfang) <= tag <= date.fromisoformat(ende):
                return True
        except (TypeError, ValueError):
            continue
    return False


VORFREUDE_TAGE = 300                     # 9.0.1: an Heiligabend kein „Weihnachten: noch 365 Tage“


def countdowns(alle_tage, heute, anzahl=4):
    """Worauf man sich freuen kann: Geburtstage, Vorfreude-Einträge, Feste, Ferienbeginn - die nächsten, je Titel einmal."""
    aus, gesehen = [], set()
    for tag_iso in sorted(alle_tage):
        tag = date.fromisoformat(tag_iso)
        if tag <= heute or (tag - heute).days > VORFREUDE_TAGE:
            continue
        for x in alle_tage[tag_iso]:
            if x["art"] not in ("geburtstag", "vorfreude", "fest", "ferien") or x["titel"] == "Letzter Ferientag" or x["titel"] in gesehen:
                continue
            gesehen.add(x["titel"])
            aus.append(dict(x, datum=tag_iso, tage=(tag - heute).days))
    return aus[:anzahl]


def kind_geburtstag(tag_monat):
    """(Tag, Monat) -> Kalender-Eintrag „Mein Geburtstag“ (jedes Jahr, ohne Alter), sonst None."""
    if not tag_monat:
        return None
    tag, monat = tag_monat
    return {"id": KIND_GEB_ID, "datum": "2000-%02d-%02d" % (monat, tag), "titel": "Mein Geburtstag", "symbol": "🎂", "zeit": "",
            "art": "geburtstag", "wiederholen": "jaehrlich", "erinnern": False, "von": "eltern", "ohne_alter": True}


def geschenk_faellig(eintraege, jetzt):
    """Geburtstage in GESCHENK_TAGE Tagen (ohne den des Kindes): [(schluessel, text)] - ab GESCHENK_UHR Uhr."""
    if jetzt.hour < GESCHENK_UHR:
        return []
    aus = []
    for tage_vorher in GESCHENK_TAGE:
        tag = jetzt.date() + timedelta(days=tage_vorher)
        for x in tage(eintraege, tag, tag).get(tag.isoformat(), []):
            if x["art"] != "geburtstag" or x.get("id") == KIND_GEB_ID:
                continue
            alter = " (wird %d)" % x["alter"] if x.get("alter") else ""
            wann = "morgen" if tage_vorher == 1 else "in %d Tagen (%s)" % (tage_vorher, tag.strftime("%d.%m."))
            aus.append(("gesch:%s:%s:%d" % (tag.isoformat(), x.get("id"), tage_vorher),
                        "🎁 %s hat %s Geburtstag%s – an ein Geschenk oder eine Karte denken?" % (x["titel"], wann, alter)))
    return aus


def faellig(eintraege, jetzt):
    """Erinnerungen, die genau jetzt dran sind: [(schluessel, text)] - der Aufrufer merkt sich, was schon gezeigt wurde."""
    heute = jetzt.date()
    aus = []
    for tag_iso, liste in tage(eintraege, heute, heute).items():
        for x in liste:
            if x.get("id") == KIND_GEB_ID:                       # 8.1: am eigenen Geburtstag gratuliert Franzi selbst
                continue
            if x["art"] == "geburtstag" and jetzt.hour >= 8:
                alter = " (%d)" % x["alter"] if x.get("alter") else ""
                aus.append(("geb:%s:%s" % (tag_iso, x["id"]), "🎂 Heute hat Geburtstag: %s%s! Gratulieren nicht vergessen! 🎉" % (x["titel"], alter)))
                continue
            e = next((y for y in eintraege if y["id"] == x.get("id")), None)
            if not e or not e.get("erinnern") or not x.get("zeit"):
                continue
            beginn = datetime.combine(heute, datetime.strptime(x["zeit"], "%H:%M").time())
            if beginn - timedelta(minutes=VORLAUF_MIN) <= jetzt < beginn + timedelta(minutes=5):
                aus.append(("ter:%s:%s" % (tag_iso, x["id"]), "%s Um %s Uhr: %s" % (x["symbol"], x["zeit"], x["titel"])))
    return aus


def telegram_termin(text, heute):
    """/termin 24.12. 18:00 Bescherung · /termin 3.1.2027 Zahnarzt -> Angaben für anlegen()."""
    m = re.fullmatch(r"\s*(\d{1,2})\.(\d{1,2})\.?(\d{2,4})?\s+(?:(\d{1,2})[:.](\d{2})\s+)?(.+)", text or "", re.S)
    if not m:
        raise ValueError("So geht's: /termin 24.12. 18:00 Bescherung (Uhrzeit darf fehlen)")
    tag, monat = int(m.group(1)), int(m.group(2))
    jahr = int(m.group(3)) if m.group(3) else heute.year
    if jahr < 100:
        jahr += 2000
    try:
        d = date(jahr, monat, tag)
    except ValueError:
        raise ValueError("Dieses Datum gibt es nicht.") from None
    if not m.group(3) and d < heute:
        d = date(jahr + 1, monat, tag)
    zeit = "%02d:%s" % (int(m.group(4)), m.group(5)) if m.group(4) else ""
    return {"datum": d.isoformat(), "zeit": zeit, "titel": m.group(6).strip()}
