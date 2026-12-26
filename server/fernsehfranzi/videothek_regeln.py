"""FernsehFranzi 9 - Videothek: die Regeln als reine Funktionen (ohne Uhr, Dateien und Hub).

Einstellung ``einstellungen["videothek"]`` (gehört der Person), alles freiwillig, sonst gilt ``VORGABE``:

    {"archiv": true, "vorgabe": {"film": "archiv", "serie": "archiv"}, "titel": {pfad: {"modus", "alter", "preis"}},
     "alter": 6, "diamanten": true, "preis": 20, "woche_max": 2, "tag_max": 1, "archiv_min": {"schultag": 45, "frei": 90},
     "premium": {"an", "aufschlag", "ab", "bis", "morgens", "ende"}, "paket": {"groesse", "tag", "zeit", "automatik"},
     "autoplay": false, "folgen": 2, "folgen_min": 90,
     "film_archiv": {"an": false, "preis": 30, "tag": 0}, "serien": {pfad: {…SERIE}}, "serien_min": 0}

- **Archiv** ist der alte Weg: Freigegebenes jederzeit ansehen. Für „klein“ und „kind“ ist es ab Werk aus, dann gibt es alles nur zum
  Ausleihen. Ist es an, entscheidet je Titel „modus“ (vom Titel, von seinem Ordner, sonst die Vorgabe für Filme und Serien).
- **Film-Archiv (9.0.8):** Alle freigegebenen Filme lassen sich jederzeit einzeln leihen, zum eigenen Preis und ohne die Grenzen des
  Wochenpakets. Je Titel oder Ordner: „preis_archiv“ und „im_archiv“ (false = nicht anbieten).
- **Serien (9.0.8):** Von den Eltern einzeln angeboten: Preis für die ganze Serie und/oder je Folge, dazu Folgen am Tag. Sie gehören
  dann nicht mehr zum Wochenpaket oder zum freien Archiv.
- **Serien-Ordner (9.0.9):** Was in einem eigenen Serien-Ordner („@s1/…“) liegt, sieht das Kind nur, wenn die Serie angeboten wird. Angaben
  zum Ordner selbst sind die Vorgabe für alle Serien darin; eigene Angaben einer Serie gehen vor. Preis je Folge fest oder nach Länge,
  Tagesgrenze in Folgen oder Minuten oder keine. „zeit“ (9.0.11): Ansehen kostet nichts oder zählt zu Filme & Videos bzw. Internet. „serien_min“: alle Serien zusammen, Minuten am Tag (0 = keine Grenze).
- **Videotag:** beginnt um 4 Uhr. Ein Film am Freitag bis 0:30 Uhr gehört zum Freitag.
- **Woche:** beginnt am Wechseltag zur Wechselzeit, nicht am Montag. Ihr Name ist das Datum dieses Tages (kein Ärger am Jahresende).
"""
import copy
import math
import random
from datetime import date, datetime, time as uhrzeit, timedelta

from . import archiv as archiv_mod, ferien, hoerbuch, zeitkonto

MODI = ("archiv", "paket")
ALTER = (0, 6, 12, 16, 18)
ALTER_STUFE = {"klein": 0, "kind": 6, "jugend": 12, "erwachsen": 18}
ARCHIV_STUFE = {"klein": False, "kind": False, "jugend": True, "erwachsen": True}
VORGABE = {
    "archiv": None, "alter": None,                                   # None: nach Schutzstufe
    "vorgabe": {"film": "archiv", "serie": "archiv"}, "titel": {},
    "diamanten": True, "preis": 20, "woche_max": 2, "tag_max": 1,    # Sebastian, 23.12.2026
    "archiv_min": {"schultag": 45, "frei": 90},                      # eigene Tagesgrenze des Archivs, None = keine
    "premium": {"an": True, "aufschlag": 50, "ab": "17:00", "bis": "13:00", "morgens": "07:00", "ende": "22:00"},
    "paket": {"groesse": 6, "tag": 4, "zeit": "14:00", "automatik": False},          # tag: 0 = Montag, 4 = Freitag
    "autoplay": False, "folgen": 2, "folgen_min": 90,
    "film_archiv": {"an": False, "preis": 30, "tag": 0},             # tag: Filme am Tag, 0 = keine Grenze
    "serien": {}, "serien_min": 0,
}
SERIE = {"an": False, "ganz": 200, "folge": 10, "tag": 2,            # Preis None: so gibt es sie nicht
         "preis_art": "fest", "je10": 4,                             # „laenge“: Diamanten je 10 Minuten statt „folge“
         "ganz_art": "fest", "anteil": 70,                           # „anteil“: ganze Serie = so viel Prozent aller Folgen zusammen
         "grenze": "folgen", "minuten": 45,                          # „minuten“: Minuten am Tag statt „tag“, „keine“: ohne Tagesgrenze
         "zeit": "frei"}                                             # 9.0.11: „frei“ kostet keine Zeit, sonst zählt Ansehen wie eine App dieser Zeitart
SERIE_ZEIT = ("frei", "multimedia", "internet")
SERIE_NEU = {"preis_art": "laenge", "ganz_art": "anteil", "grenze": "minuten"}       # Vorgabe eines neu eingetragenen Serien-Ordners
SERIEN_MAX = 300
FRIST_S = 48 * 3600
GESEHEN = 0.9
TITEL_MAX = 1000
TAG_AB_H = 4
FOLGEN_MAX, FOLGE_S = 8, 25 * 60                                    # je Ausleihe höchstens; angenommene Länge, wenn unbekannt
FILM_S = 95 * 60


# ---------------------------------------------------------------- Einstellungen
def einstellungen(e, stufe="kind"):
    """Vollständige Einstellungen dieser Person."""
    aus = copy.deepcopy(VORGABE)
    for k, v in (e if isinstance(e, dict) else {}).items():
        if k in ("vorgabe", "premium", "paket", "film_archiv") and isinstance(v, dict):
            aus[k].update({f: w for f, w in v.items() if f in VORGABE[k]})
        elif k == "archiv_min":
            aus[k] = {a: v.get(a) for a in ("schultag", "frei")} if isinstance(v, dict) else {"schultag": None, "frei": None}
        elif k in VORGABE:
            aus[k] = copy.deepcopy(v)
    if aus["archiv"] is None:
        aus["archiv"] = ARCHIV_STUFE.get(stufe, False)
    if aus["alter"] is None:
        aus["alter"] = ALTER_STUFE.get(stufe, 0)
    if stufe == "erwachsen":                                        # ohne Diamanten, ohne Paket, ohne Grenzen
        aus.update(archiv=True, diamanten=False, archiv_min={"schultag": None, "frei": None}, alter=18, serien={})
        aus["film_archiv"]["an"] = False
        aus["serien_min"], aus["alle_serien"] = 0, True
        aus["vorgabe"] = {"film": "archiv", "serie": "archiv"}
        aus["titel"] = {p: {k: v for k, v in t.items() if k != "modus"} for p, t in aus["titel"].items()}
    return aus


def _ganz(wert, von, bis, was):
    if not isinstance(wert, int) or isinstance(wert, bool) or not von <= wert <= bis:
        raise ValueError("Videothek: %s – bitte %d bis %d." % (was, von, bis))


def _uhr(wert, was):
    try:
        if not isinstance(wert, str) or len(wert) != 5:
            raise ValueError
        datetime.strptime(wert, "%H:%M")
    except ValueError:
        raise ValueError("Videothek: %s ist keine Uhrzeit." % was) from None


def pruefe(e):
    """Eingabe der Eltern. ValueError mit verständlichem Text."""
    if not isinstance(e, dict) or set(e) - set(VORGABE):
        raise ValueError("Videothek: ungültige Angaben.")
    for feld, was in (("diamanten", "Diamanten"), ("autoplay", "Nächste Folge von selbst")):
        if feld in e and not isinstance(e[feld], bool):
            raise ValueError("Videothek: %s muss an oder aus sein." % was)
    if e.get("archiv") is not None and not isinstance(e["archiv"], bool):
        raise ValueError("Videothek: Archiv muss an oder aus sein.")
    if e.get("alter") is not None and (isinstance(e["alter"], bool) or e["alter"] not in ALTER):
        raise ValueError("Videothek: unbekannte Altersfreigabe.")
    for feld, von, bis, was in (("preis", 0, 1000, "Preis"), ("woche_max", 0, 21, "Filme je Woche"), ("tag_max", 1, 5, "Filme am Tag"),
                                ("serien_min", 0, 600, "Serien am Tag, Minuten"), ("folgen", 1, 10, "Folgen bis zum Schluss"), ("folgen_min", 20, 240, "Länge einer Serien-Ausleihe")):
        if feld in e:
            _ganz(e[feld], von, bis, was)
    for feld in ("vorgabe", "premium", "paket", "film_archiv"):
        if feld in e and (not isinstance(e[feld], dict) or set(e[feld]) - set(VORGABE[feld])):
            raise ValueError("Videothek: ungültige Angaben.")
    if any(m not in MODI for m in e.get("vorgabe", {}).values()):
        raise ValueError("Videothek: Archiv oder Wochenpaket.")
    am = e.get("archiv_min")
    if am is not None:
        if not isinstance(am, dict) or set(am) - {"schultag", "frei"}:
            raise ValueError("Videothek: ungültige Tagesgrenze.")
        for v in am.values():
            if v is not None:
                _ganz(v, 0, 1440, "Tagesgrenze für das Archiv")
    p = dict(VORGABE["premium"], **e.get("premium", {}))
    if not isinstance(p["an"], bool):
        raise ValueError("Videothek: Premium muss an oder aus sein.")
    _ganz(p["aufschlag"], 0, 300, "Aufschlag für Premium")
    for f, was in (("ab", "Premium am Freitag ab"), ("bis", "Premium am Sonntag bis"), ("morgens", "Premium morgens ab"),
                   ("ende", "Premium: späteste Endzeit")):
        _uhr(p[f], was)
    if p["ende"] == p["morgens"]:
        raise ValueError("Videothek: Premium morgens und späteste Endzeit sind gleich.")
    k = dict(VORGABE["paket"], **e.get("paket", {}))
    _ganz(k["groesse"], 1, 30, "Größe des Wochenpakets")
    _ganz(k["tag"], 0, 6, "Wechseltag")
    _uhr(k["zeit"], "Wechselzeit")
    if not isinstance(k["automatik"], bool):
        raise ValueError("Videothek: Automatik muss an oder aus sein.")
    fa = dict(VORGABE["film_archiv"], **e.get("film_archiv", {}))
    if not isinstance(fa["an"], bool):
        raise ValueError("Videothek: Das Film-Archiv muss an oder aus sein.")
    _ganz(fa["preis"], 0, 1000, "Preis im Film-Archiv")
    _ganz(fa["tag"], 0, 20, "Filme am Tag aus dem Film-Archiv")
    _pruefe_serien(e.get("serien", {}))
    titel = e.get("titel", {})
    if not isinstance(titel, dict) or len(titel) > TITEL_MAX:
        raise ValueError("Videothek: zu viele einzelne Titel (höchstens %d)." % TITEL_MAX)
    for pfad, t in titel.items():
        if not isinstance(pfad, str) or not pfad or hoerbuch.sauberer_pfad(pfad) != pfad or not isinstance(t, dict) \
                or set(t) - {"modus", "alter", "preis", "preis_archiv", "im_archiv"}:
            raise ValueError("Videothek: ungültige Angaben zu „%s“." % str(pfad)[:80])
        if t.get("modus") is not None and t["modus"] not in MODI:
            raise ValueError("Videothek: Archiv oder Wochenpaket („%s“)." % pfad[:80])
        if t.get("alter") is not None and (isinstance(t["alter"], bool) or t["alter"] not in ALTER):
            raise ValueError("Videothek: unbekannte Altersfreigabe („%s“)." % pfad[:80])
        for feld in ("preis", "preis_archiv"):
            if t.get(feld) is not None:
                _ganz(t[feld], 0, 1000, "Preis für „%s“" % pfad[:80])
        if t.get("im_archiv") is not None and not isinstance(t["im_archiv"], bool):
            raise ValueError("Videothek: Im Film-Archiv ja oder nein („%s“)." % pfad[:80])
    return e


def _pruefe_serien(serien):
    if not isinstance(serien, dict) or len(serien) > SERIEN_MAX:
        raise ValueError("Videothek: zu viele Serien (höchstens %d)." % SERIEN_MAX)
    for pfad, s in serien.items():
        if not isinstance(pfad, str) or not pfad or hoerbuch.sauberer_pfad(pfad) != pfad or not isinstance(s, dict) or set(s) - set(SERIE):
            raise ValueError("Videothek: ungültige Angaben zur Serie „%s“." % str(pfad)[:80])
        s, name = _serie_werte(serien, pfad), pfad.split("/")[-1][:60]
        if name.startswith("@s"):
            name = "Vorgabe des Ordners"
        if s["preis_art"] not in ("fest", "laenge") or s["ganz_art"] not in ("fest", "anteil") or s["grenze"] not in ("folgen", "minuten", "keine") or s["zeit"] not in SERIE_ZEIT:
            raise ValueError("Videothek: ungültige Angaben zur Serie „%s“." % name)
        if not isinstance(s["an"], bool):
            raise ValueError("Videothek: „%s“ muss an oder aus sein." % name)
        for feld, was in (("ganz", "Preis für die ganze Serie"), ("folge", "Preis je Folge")):
            if s[feld] is not None:
                _ganz(s[feld], 0, 5000, "%s „%s“" % (was, name))
        if s["an"] and s["ganz"] is None and s["folge"] is None:
            raise ValueError("Videothek: „%s“ braucht einen Preis für die ganze Serie oder je Folge." % name)
        _ganz(s["tag"], 1, 20, "Folgen am Tag für „%s“" % name)
        _ganz(s["je10"], 0, 500, "Preis je 10 Minuten für „%s“" % name)
        _ganz(s["anteil"], 10, 100, "Anteil in Prozent für „%s“" % name)
        _ganz(s["minuten"], 5, 600, "Minuten am Tag für „%s“" % name)


def _aufwaerts(pfad):
    while pfad:
        yield pfad
        pfad = pfad.rsplit("/", 1)[0] if "/" in pfad else ""


def wert_fuer(e, pfad, feld):
    """Angabe zum Titel oder zum nächsten Ordner darüber, sonst None."""
    for p in _aufwaerts(pfad):
        w = (e["titel"].get(p) or {}).get(feld)
        if w is not None:
            return w
    return None


def _serie_werte(serien, pfad):
    """Angaben zu einer Serie: ab Werk, darüber die Vorgabe des Serien-Ordners, darüber die eigenen."""
    aus = dict(SERIE)
    for p in reversed(list(_aufwaerts(pfad))):
        aus.update(serien.get(p) or {})
    return aus


def grenz_gruppe(e, pfad):
    """9.0.14: Womit zusammen zählt die Tagesgrenze dieser Serie? Kommt sie vom Serien-Ordner („@s1“), gilt sie für alle Serien darin
    zusammen; mit eigener Grenze (oder im Film-Ordner) zählt eine Serie für sich."""
    ordner = pfad.split("/")[0]
    if not ordner.startswith("@s") or any({"grenze", "tag", "minuten"} & set(e["serien"].get(p) or {}) for p in _aufwaerts(pfad) if p != ordner):
        return pfad
    return ordner


def serie(e, pfad):
    """Das Angebot der Eltern für diese Serie (auch für ihre Folgen) oder None."""
    s = _serie_werte(e["serien"], pfad)
    return s if s["an"] else None


def folge_preis(s, dauer):
    """Diamanten für eine Folge. Nach Länge: je 10 Minuten, gerundet, mindestens 1 (außer der Preis ist 0)."""
    if s["folge"] is None:
        return None
    if s["preis_art"] == "fest":
        return s["folge"]
    return max(1, int((dauer or FOLGE_S) / 600 * s["je10"] + 0.5)) if s["je10"] else 0


def alle_folgen_preis(s, laengen, folgen):
    """Was alle Folgen einzeln kosten würden. Noch nicht gemessene zählen wie der Schnitt der gemessenen."""
    s = dict(s, folge=SERIE["folge"] if s["folge"] is None else s["folge"])
    preise = [folge_preis(s, x) for x in laengen] or [folge_preis(s, None)]
    return int(sum(preise) / len(preise) * (folgen or len(laengen)) + 0.5)


def ganz_preis(s, laengen, folgen):
    """Diamanten für die ganze Serie oder None. Anteilig: Eine kurze Serie kostet weniger als eine lange, höchstens 5000."""
    if s["ganz"] is None or s["ganz_art"] == "fest":
        return s["ganz"]
    summe = alle_folgen_preis(s, laengen, folgen)
    return min(5000, max(1, int(summe * s["anteil"] / 100 + 0.5))) if summe else 0


def im_film_archiv(e, pfad, typ):
    """Lässt sich dieser Film jederzeit einzeln leihen? Was ohne Diamanten frei ist, braucht das nicht."""
    return bool(e["film_archiv"]["an"]) and typ == "film" and wert_fuer(e, pfad, "im_archiv") is not False and modus(e, pfad, typ) == "paket"


def leihen_an(e):
    """Gibt es hier überhaupt etwas für Diamanten? Dann kostet Stöbern keine Zeit."""
    return hat_paket(e) or bool(e["film_archiv"]["an"]) or any(s.get("an") for s in e["serien"].values())


def modus(e, pfad, typ):
    """„serie“ (einzeln angeboten), „archiv“ oder „paket“. Unbekannter Typ: nur dann Archiv, wenn beide Vorgaben es sagen."""
    if serie(e, pfad):
        return "serie"
    if archiv_mod.ist_serien_ordner(pfad):                          # im Serien-Ordner, aber nicht angeboten: gibt es für das Kind nicht
        return "archiv" if e.get("alle_serien") else "aus"
    if not e["archiv"]:
        return "paket"
    eigen = wert_fuer(e, pfad, "modus")
    if eigen:
        return eigen
    return e["vorgabe"][typ] if typ in e["vorgabe"] else ("archiv" if set(e["vorgabe"].values()) == {"archiv"} else "paket")


def hat_paket(e):
    return not e["archiv"] or "paket" in e["vorgabe"].values() or any(t.get("modus") == "paket" for t in e["titel"].values())


def alter_passt(e, pfad):
    """True, False oder None (nicht eingetragen)."""
    a = wert_fuer(e, pfad, "alter")
    return None if a is None else a <= e["alter"]


def preis(e, pfad, premium=False, weg="", dauer=None, laengen=(), folgen=0):
    """Diamanten für diesen Titel. Premium: Aufschlag, aufgerundet. ``weg``: "" (Wochenpaket), „archiv“, „folge“ oder „ganz“."""
    if not e["diamanten"]:
        return 0
    if weg in ("folge", "ganz"):
        s = serie(e, pfad) or SERIE
        return (folge_preis(s, dauer) if weg == "folge" else ganz_preis(s, laengen, folgen)) or 0
    p = wert_fuer(e, pfad, "preis")
    if weg == "archiv":                                             # nie billiger als derselbe Film im Wochenpaket
        eigen = wert_fuer(e, pfad, "preis_archiv")
        p = max(e["film_archiv"]["preis"], p or 0) if eigen is None else eigen
    p = e["preis"] if p is None else p
    return -(-p * (100 + e["premium"]["aufschlag"]) // 100) if premium else p


# ---------------------------------------------------------------- Tage und Wochen
def _zeit(text):
    return uhrzeit(int(text[:2]), int(text[3:]))


def videotag(jetzt):
    return (jetzt - timedelta(hours=TAG_AB_H)).date()


def woche_beginn(e, jetzt):
    zurueck = (jetzt.weekday() - e["paket"]["tag"]) % 7
    beginn = datetime.combine(jetzt.date() - timedelta(days=zurueck), _zeit(e["paket"]["zeit"]))
    return beginn if beginn <= jetzt.replace(tzinfo=None, fold=0) else beginn - timedelta(days=7)


def naechste_woche(e, jetzt):
    return woche_beginn(e, jetzt) + timedelta(days=7)


def schulfrei(tag, regeln):
    """Ferien (Eintrag der Eltern) oder Feiertag des Bundeslandes. Wochenende zählt hier nicht."""
    return zeitkonto.in_ferien(tag, regeln) or any(d == tag for d, _ in ferien.feiertage(regeln.get("bundesland") or "", tag.year))


def schule_am(tag, regeln):
    return tag.weekday() < 5 and not schulfrei(tag, regeln)


# ---------------------------------------------------------------- Premium
def _nacht_beginn(tag, regeln):
    """Beginn der Nacht-Sperrzeit an diesem Abend oder None."""
    mittag = datetime.combine(tag, uhrzeit(12))
    enden = [b for s in regeln["sperrzeiten"] if s.get("nacht") for b, _, _ in zeitkonto._sperr_bereiche(s, tag, regeln) if b >= mittag]
    return min(enden) if enden else None


def premium_fenster(e, tag, regeln):
    """(Beginn, Ende) der Premium-Zeit, die zu diesem Kalendertag gehört, oder None.

    Freitag ab „ab“, Samstag ganz, Sonntag bis „bis“ (ist Montag frei: ganz), dazu jeder Ferien- und Feiertag. Folgt auf einen freien
    Wochentag ein Schultag, endet Premium mit der Nacht-Sperrzeit. Nie vor „morgens“ und nie nach der spätesten Endzeit."""
    p = e["premium"]
    if not p["an"]:
        return None
    beginn = datetime.combine(tag, _zeit(p["morgens"]))
    ende = datetime.combine(tag, _zeit(p["ende"]))
    if ende <= beginn:
        ende += timedelta(days=1)
    frei, wt, morgen_schule = schulfrei(tag, regeln), tag.weekday(), schule_am(tag + timedelta(days=1), regeln)
    if wt == 6:
        if morgen_schule:
            ende = min(ende, datetime.combine(tag, _zeit(p["bis"])))
    elif wt == 5:
        pass
    elif frei:
        if morgen_schule:
            ende = min(ende, _nacht_beginn(tag, regeln) or ende)
    elif wt == 4:
        beginn = max(beginn, datetime.combine(tag, _zeit(p["ab"])))
    else:
        return None
    return (beginn, ende) if beginn < ende else None


def premium_bis(e, jetzt, regeln):
    """Ende der gerade laufenden Premium-Zeit oder None."""
    for tag in (jetzt.date(), jetzt.date() - timedelta(days=1)):
        f = premium_fenster(e, tag, regeln)
        if f and f[0] <= jetzt.replace(fold=0) < f[1]:
            return f[1]
    return None


def premium_naechstes(e, jetzt, regeln):
    for n in range(0, 15):
        f = premium_fenster(e, jetzt.date() + timedelta(days=n), regeln)
        if f and f[0] > jetzt:
            return f[0]
    return None


# ---------------------------------------------------------------- Serien und Wochenpaket
def folgen_paket(folgen, ab, laengen, ziel_min):
    """Eine Serien-Ausleihe: aufeinanderfolgende Folgen ab ``ab``, zusammen etwa so lang wie ein Film (bis 10 % darüber)."""
    if ab not in folgen:
        return []
    aus, summe = [], 0
    for f in folgen[folgen.index(ab):]:
        s = laengen.get(f) or FOLGE_S
        if aus and (summe + s > ziel_min * 66 or len(aus) >= FOLGEN_MAX):
            break
        aus.append(f)
        summe += s
    return aus


def vorschlag(e, titel, gezeigt, gesehen, woche, automatik=False, ohne=()):
    """Wochenpaket: lange nicht Gezeigtes zuerst, passend zum Alter, reihum aus allen Kategorien.

    ``titel``: [{"pfad", "typ", "gruppe"}], ``gezeigt``: {pfad: Woche}, ``gesehen``: Menge. Zu alt fällt weg. Ohne Altersangabe kommt ein
    Titel nur in Vorschläge, die Eltern bestätigen, nie in die Automatik. Dieselbe Woche ergibt denselben Vorschlag."""
    wuerfel = random.Random("videothek:" + woche)
    gruppen = {}
    for t in titel:
        passt = alter_passt(e, t["pfad"])
        if t["pfad"] in ohne or passt is False or (automatik and passt is None) or modus(e, t["pfad"], t["typ"]) != "paket":
            continue
        gruppen.setdefault(t.get("gruppe") or "", []).append(t["pfad"])
    for liste in gruppen.values():
        liste.sort()
        wuerfel.shuffle(liste)
        liste.sort(key=lambda p: (gezeigt.get(p, ""), p in gesehen))
    aus, reihen = [], [gruppen[g] for g in sorted(gruppen)]
    wuerfel.shuffle(reihen)
    reihen.sort(key=lambda r: gezeigt.get(r[0], ""))
    while len(aus) < e["paket"]["groesse"] and any(reihen):
        for r in reihen:
            if r and len(aus) < e["paket"]["groesse"]:
                aus.append(r.pop(0))
    return aus


# ---------------------------------------------------------------- Film-Pakete für besondere Tage (9.0.2)
AKTION_FILME, AKTIONEN_MAX = (2, 12), 20
AKTION_SYMBOLE = ("🎁", "🎄", "🎂", "🎃", "🎉", "⭐", "🏖️", "🍿")


def pruefe_aktion(a):
    """Ein Film-Paket der Eltern: {"name", "symbol", "titel": [2–12 Pfade], "preis", "von", "bis" (Tage, einschließlich), "tag": Filme am Tag}."""
    if not isinstance(a, dict) or set(a) - {"id", "name", "symbol", "titel", "preis", "von", "bis", "tag"}:
        raise ValueError("Film-Paket: ungültige Angaben.")
    name = " ".join(str(a.get("name") or "").split())
    if not 1 <= len(name) <= 30:
        raise ValueError("Film-Paket: Bitte einen Namen mit höchstens 30 Zeichen eintragen.")
    titel = a.get("titel")
    if not isinstance(titel, list) or not AKTION_FILME[0] <= len(titel) <= AKTION_FILME[1] or any(not isinstance(t, str) for t in titel) \
            or len(set(titel)) != len(titel):
        raise ValueError("Film-Paket: Bitte %d bis %d Filme auswählen." % AKTION_FILME)
    if a.get("symbol", AKTION_SYMBOLE[0]) not in AKTION_SYMBOLE:
        raise ValueError("Film-Paket: Dieses Symbol gibt es nicht.")
    preis_, tag = a.get("preis", 0), a.get("tag", 2)
    if isinstance(preis_, bool) or not isinstance(preis_, int) or not 0 <= preis_ <= 5000:
        raise ValueError("Film-Paket: Preis – bitte 0 bis 5000.")
    if isinstance(tag, bool) or not isinstance(tag, int) or not 1 <= tag <= AKTION_FILME[1]:
        raise ValueError("Film-Paket: Filme am Tag – bitte 1 bis %d." % AKTION_FILME[1])
    try:
        von, bis = date.fromisoformat(str(a.get("von"))), date.fromisoformat(str(a.get("bis")))
    except ValueError:
        raise ValueError("Film-Paket: Bitte ein Datum für Beginn und Ende eintragen.") from None
    if bis < von:
        raise ValueError("Film-Paket: Das Ende liegt vor dem Beginn.")
    if (bis - von).days > 60:
        raise ValueError("Film-Paket: höchstens 60 Tage lang.")
    return {"name": name, "symbol": a.get("symbol", AKTION_SYMBOLE[0]), "titel": list(titel), "preis": preis_, "tag": tag,
            "von": von.isoformat(), "bis": bis.isoformat()}


def aufteilen(preis_, n):
    """Ein Preis auf n Filme, die Summe stimmt immer: 50 auf 3 -> 17, 17, 16. So lässt sich ein einzelner fehlender Film erstatten."""
    return [preis_ // n + (1 if i < preis_ % n else 0) for i in range(n)]


def minuten(sekunden):
    return max(0, math.ceil(sekunden / 60))


def datum(text):
    return date.fromisoformat(text)
