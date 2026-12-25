"""FernsehFranzi 9 - Aufgaben-Pakete: Dateiformat, Prüfer und Bibliothek des Lernorts.

Ein Paket ist eine JSON-Datei in ``lernpakete/``: ein Fach, eine Stufe, mehrere Stationen des Lernpfads. Aufbau und alle
Aufgabenarten stehen in docs/ENTWICKLUNG.md („Lernort“). Der Prüfer sagt zu jeder Aufgabe, ob sie genau eine richtige Lösung hat;
ein fehlerhaftes Paket wird nicht geladen, sondern mit Grund gemeldet.

Sparsam: ``Bibliothek`` hält nur die Übersicht aller Pakete im Speicher, die Aufgaben selbst nur für die zuletzt benutzten.
"""
import json
import logging
import os
import re
import unicodedata
from collections import Counter, OrderedDict

from . import lernmuster

log = logging.getLogger("fernsehfranzi.lernen")

FORMAT = 1
ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lernpakete")
FAECHER = OrderedDict((
    ("mathe", ("Mathe", "🔢")), ("deutsch", ("Deutsch", "📝")), ("sachkunde", ("Sachkunde", "🔬")), ("englisch", ("Englisch", "💬")),
    ("wissen", ("Wissen", "🧠")), ("tippen", ("Tippen", "⌨️"))))
STUFEN = (0, 1, 2, 3, 4, "jugend")                 # 0 = für alle Klassen
ARTEN = ("wahl", "zahl", "finden", "ordnen", "legen", "paare", "sortieren", "strahl", "uhr", "tippen")
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
TON = re.compile(r"(en|de):[^\x00-\x1f<>]{1,160}\Z")
TEXT_MAX = 400
PAKET_FELDER = {"format", "id", "titel", "fach", "stufe", "version", "quelle", "lizenz", "stationen"}
STATION_FELDER = {"id", "name", "symbol", "ziel", "tipp", "alt", "regel", "aufgaben", "muster", "woerter", "texte"}
GEMEINSAM = {"id", "art", "frage", "erklaerung", "bild", "ton", "sprich", "knobel"}      # ton: zur Frage · sprich: englischer Satz nach der Antwort
FELDER = {"wahl": {"richtig", "falsch"}, "zahl": {"richtig", "einheit"}, "finden": {"satz", "richtig"}, "ordnen": {"reihe"},
          "legen": {"richtig", "dazu"}, "paare": {"paare"}, "sortieren": {"koerbe", "dinge"}, "strahl": {"richtig", "von", "bis", "schritt"},
          "uhr": {"richtig"}, "tippen": {"richtig"}}
PFLICHT = {"wahl": {"richtig", "falsch"}, "zahl": {"richtig"}, "finden": {"satz", "richtig"}, "ordnen": {"reihe"}, "legen": {"richtig"},
           "paare": {"paare"}, "sortieren": {"koerbe", "dinge"}, "strahl": {"richtig", "von", "bis", "schritt"}, "uhr": {"richtig"},
           "tippen": {"richtig"}}


def _ganz(x):
    return isinstance(x, int) and not isinstance(x, bool)


def gleich(text):
    """Vergleichsform: gleiche Zeichen, einfache Leerzeichen, ohne Groß/klein."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(text))).strip().lower()


EINHEIT = {"mm": ("m", .001), "cm": ("m", .01), "dm": ("m", .1), "m": ("m", 1), "km": ("m", 1000), "g": ("g", 1), "kg": ("g", 1000), "t": ("g", 1e6),
           "ml": ("l", .001), "l": ("l", 1), "ct": ("e", .01), "€": ("e", 1), "s": ("s", 1), "sekunden": ("s", 1), "min": ("s", 60),
           "minuten": ("s", 60), "h": ("s", 3600), "stunden": ("s", 3600), "cm²": ("f", 1), "m²": ("f", 10000)}


def wert(text):
    """Zahl mit Einheit als vergleichbarer Wert (100 cm = 1 m), sonst None. Deckt zwei gleich richtige Antworten auf."""
    m = re.fullmatch(r"(-?[\d.]+(?:,\d+)?)\s*([a-zäöü²€]*)", str(text).strip().lower())
    if not m or (m[2] and m[2] not in EINHEIT) or not re.fullmatch(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?", m[1]):
        return None
    zahl = float(m[1].replace(".", "").replace(",", "."))
    art, mal = EINHEIT.get(m[2], ("", 1))
    return art, round(zahl * mal, 6)


def satzteile(satz):
    """Teile zum Antippen: mit „|“ getrennt, sonst einzelne Wörter ohne Satzzeichen am Rand."""
    if "|" in satz:
        return [t.strip() for t in satz.split("|") if t.strip()]
    return [t for t in satz.split() if t.strip(".,;:!?„“»«()–-")]


def blank(teil):
    return teil.strip(" .,;:!?„“»«()–")


def _text(x, was, maximal=TEXT_MAX):
    if not isinstance(x, str) or not x.strip() or len(x) > maximal or re.search(r"[\x00-\x09\x0b-\x1f]|<[a-zA-Z/!]", x):
        raise ValueError("%s: Text fehlt, ist zu lang oder enthält Steuerzeichen." % was)
    return x


def pruefe_aufgabe(a, wo="Aufgabe", muster=False):
    """Wirft ValueError, wenn die Aufgabe nicht genau eine richtige Lösung hat oder das Format nicht stimmt."""
    if not isinstance(a, dict):
        raise ValueError("%s: muss ein Objekt sein." % wo)
    art = a.get("art", "wahl")
    if art not in ARTEN:
        raise ValueError("%s: unbekannte Art „%s“." % (wo, art))
    fremd = set(a) - GEMEINSAM - FELDER[art]
    if fremd or PFLICHT[art] - set(a):
        raise ValueError("%s: Felder passen nicht zu „%s“ (%s)." % (wo, art, ", ".join(sorted(map(str, fremd or PFLICHT[art] - set(a))))))
    if not muster and not (isinstance(a.get("id"), str) and ID.match(a["id"])):
        raise ValueError("%s: Kennung fehlt." % wo)
    _text(a.get("frage"), wo + " (Frage)")
    if "erklaerung" in a:
        _text(a["erklaerung"], wo + " (Erklärung)")
    if "bild" in a:
        _text(a["bild"], wo + " (Bild)", 120)
    if "ton" in a and not (isinstance(a["ton"], str) and TON.match(a["ton"])):
        raise ValueError("%s: Ton muss mit „en:“ oder „de:“ beginnen." % wo)
    if "sprich" in a:
        _text(a["sprich"], wo + " (sprich)", 160)
    if not isinstance(a.get("knobel", False), bool):
        raise ValueError("%s: knobel ist ja oder nein." % wo)
    globals()["_pruefe_" + art](a, wo)
    return a


def _pruefe_wahl(a, wo):
    if not isinstance(a["falsch"], list) or not 1 <= len(a["falsch"]) <= 5:
        raise ValueError("%s: eine bis fünf falsche Antworten." % wo)
    alle = [_text(x, wo + " (Antwort)", 120) for x in [a["richtig"]] + a["falsch"]]
    # „das“/„Das“ sind verschieden, sonst zählt Groß und klein nicht (Rechtschreib-Aufgaben unterscheiden sich in mehr als dem Rand)
    if len({re.sub(r"\s+", " ", x).strip() for x in alle}) != len(alle):
        raise ValueError("%s: Antwort doppelt." % wo)
    r = wert(a["richtig"])
    if r and any(wert(x) == r for x in a["falsch"]):
        raise ValueError("%s: Eine falsche Antwort hat denselben Wert wie die richtige." % wo)


def _pruefe_zahl(a, wo):
    if not _ganz(a["richtig"]) or not 0 <= a["richtig"] <= 9999999:
        raise ValueError("%s: Lösung muss eine ganze Zahl ab 0 sein." % wo)
    if "einheit" in a:
        _text(a["einheit"], wo + " (Einheit)", 20)


def _pruefe_finden(a, wo):
    teile = [blank(t) for t in satzteile(_text(a["satz"], wo + " (Satz)"))]
    if not 2 <= len(teile) <= 16:
        raise ValueError("%s: Satz braucht 2 bis 16 Teile." % wo)
    if teile.count(a["richtig"]) != 1:
        raise ValueError("%s: „%s“ muss genau einmal im Satz stehen." % (wo, a["richtig"]))


def _pruefe_ordnen(a, wo):
    r = a["reihe"]
    if not isinstance(r, list) or not 3 <= len(r) <= 8:
        raise ValueError("%s: 3 bis 8 Teile zum Ordnen." % wo)
    for x in r:
        _text(x, wo + " (Teil)", 60)
    if len({gleich(x) for x in r}) != len(r):
        raise ValueError("%s: Teil doppelt – die Reihenfolge wäre nicht eindeutig." % wo)


def _pruefe_legen(a, wo):
    w = _text(a["richtig"], wo + " (Wort)", 16)
    if not 2 <= len(w) <= 14 or not all(c.isalpha() or c in "-' " for c in w):
        raise ValueError("%s: Wort aus 2 bis 14 Buchstaben." % wo)
    if not isinstance(a.get("dazu", ""), str) or len(a.get("dazu", "")) > 4:
        raise ValueError("%s: höchstens 4 Buchstaben dazu." % wo)


def _pruefe_paare(a, wo):
    p = a["paare"]
    if not isinstance(p, list) or not 3 <= len(p) <= 5 or not all(isinstance(x, list) and len(x) == 2 for x in p):
        raise ValueError("%s: 3 bis 5 Paare." % wo)
    for seite in (0, 1):
        if len({gleich(_text(x[seite], wo + " (Paar)", 60)) for x in p}) != len(p):
            raise ValueError("%s: Paar doppelt – die Zuordnung wäre nicht eindeutig." % wo)
        werte = [wert(x[seite]) for x in p]
        if None not in werte and len(set(werte)) != len(werte):
            raise ValueError("%s: Zwei Teile haben denselben Wert." % wo)


def _pruefe_sortieren(a, wo):
    k, d = a["koerbe"], a["dinge"]
    if not isinstance(k, list) or not 2 <= len(k) <= 3 or not isinstance(d, list) or not 4 <= len(d) <= 9:
        raise ValueError("%s: 2 bis 3 Körbe und 4 bis 9 Dinge." % wo)
    for x in k:
        _text(x, wo + " (Korb)", 30)
    if not all(isinstance(x, list) and len(x) == 2 and _ganz(x[1]) and 0 <= x[1] < len(k) for x in d):
        raise ValueError("%s: Jedes Ding braucht genau einen Korb." % wo)
    if len({_text(x[0], wo + " (Ding)", 40) for x in d}) != len(d) or len({gleich(x) for x in k}) != len(k):
        raise ValueError("%s: Ding oder Korb doppelt." % wo)
    if {x[1] for x in d} != set(range(len(k))):
        raise ValueError("%s: Ein Korb bleibt leer." % wo)


def _pruefe_strahl(a, wo):
    von, bis, s, r = a["von"], a["bis"], a["schritt"], a["richtig"]
    if not all(_ganz(x) for x in (von, bis, s, r)) or s < 1 or not von <= r <= bis or (r - von) % s or (bis - von) % s or not 4 <= (bis - von) // s <= 50:
        raise ValueError("%s: Zahlenstrahl passt nicht (Lösung muss auf einem Strich liegen)." % wo)


def _pruefe_uhr(a, wo):
    m = re.fullmatch(r"(\d{1,2}):(\d\d)", str(a["richtig"]))
    if not m or int(m[1]) > 23 or int(m[2]) > 55 or int(m[2]) % 5:
        raise ValueError("%s: Uhrzeit wie 7:30, in Fünf-Minuten-Schritten." % wo)


def _pruefe_tippen(a, wo):
    t = _text(a["richtig"], wo + " (Text)", 90)
    if t != t.strip() or "  " in t:
        raise ValueError("%s: Text ohne Leerzeichen am Rand." % wo)


def pruefe(p):
    """Ganzes Paket prüfen. Rückgabe: das Paket; ValueError nennt Station und Aufgabe."""
    if not isinstance(p, dict) or p.get("format") != FORMAT:
        raise ValueError("Paket: Format %d erwartet." % FORMAT)
    if set(p) != PAKET_FELDER:
        raise ValueError("Paket: Felder fehlen oder sind unbekannt (%s)." % ", ".join(sorted(map(str, set(p) ^ PAKET_FELDER))))
    if not isinstance(p["id"], str) or not ID.match(p["id"]):
        raise ValueError("Paket: Kennung nur aus Kleinbuchstaben, Ziffern und Bindestrich.")
    if p["fach"] not in FAECHER or p["stufe"] not in STUFEN or isinstance(p["stufe"], bool):
        raise ValueError("Paket %s: Fach oder Stufe unbekannt." % p["id"])
    if not _ganz(p["version"]) or p["version"] < 1:
        raise ValueError("Paket %s: Version fehlt." % p["id"])
    for f in ("titel", "quelle", "lizenz"):
        _text(p[f], "Paket %s (%s)" % (p["id"], f), 200)
    if not isinstance(p["stationen"], list) or not 1 <= len(p["stationen"]) <= 40:
        raise ValueError("Paket %s: 1 bis 40 Stationen." % p["id"])
    kennungen = [s.get("id") if isinstance(s, dict) else None for s in p["stationen"]]
    if len(set(kennungen)) != len(kennungen):
        raise ValueError("Paket %s: Station doppelt." % p["id"])
    for s in p["stationen"]:
        pruefe_station(s, p["id"])
    return p


def pruefe_station(s, paket):
    if not isinstance(s, dict) or set(s) - STATION_FELDER or not isinstance(s.get("id"), str) or not ID.match(s["id"]):
        raise ValueError("Paket %s: Station hat unbekannte Felder oder keine Kennung." % paket)
    wo = "%s/%s" % (paket, s["id"])
    for f, n in (("name", 40), ("symbol", 12), ("ziel", 140)):
        _text(s.get(f), "%s (%s)" % (wo, f), n)
    if "tipp" in s:
        _text(s["tipp"], wo + " (Tipp)", 600)
    if s.get("regel", "tage") not in ("tage", "einmal"):
        raise ValueError("%s: Regel ist „tage“ oder „einmal“." % wo)
    if not all(isinstance(x, str) and 1 <= len(x) <= 80 for x in s.get("alt", [])):
        raise ValueError("%s: alte Kennungen sind Texte." % wo)
    ids, fragen, wahl = Counter(), Counter(), {}
    for nr, a in enumerate(s.get("aufgaben", []), 1):
        pruefe_aufgabe(a, "%s, Aufgabe %d" % (wo, nr))
        ids[a["id"]] += 1
        kern = (a["frage"], a.get("bild"), a.get("satz"), a.get("ton"))
        fragen[kern + (json.dumps(a.get("reihe") or a.get("dinge") or a.get("paare") or a.get("richtig"), ensure_ascii=False),)] += 1
        if a.get("art", "wahl") == "wahl":              # dieselbe Frage darf nicht einmal richtig und einmal falsch beantwortet sein
            r, f = wahl.setdefault(kern, (set(), set()))
            r.add(a["richtig"])
            f.update(a["falsch"])
            if r & f:
                raise ValueError("%s: „%s“ widerspricht einer anderen Aufgabe mit derselben Frage." % (wo, a["frage"]))
    for nr, t in enumerate(s.get("texte", []), 1):
        if not isinstance(t, dict) or set(t) != {"id", "titel", "text", "fragen"} or not ID.match(str(t["id"])):
            raise ValueError("%s, Text %d: Felder passen nicht." % (wo, nr))
        _text(t["titel"], wo, 60)
        for z in t["text"]:
            _text(z, "%s, Text %s" % (wo, t["id"]), 500)
        if not 2 <= len(t["fragen"]) <= 8:
            raise ValueError("%s, Text %s: 2 bis 8 Fragen." % (wo, t["id"]))
        for a in t["fragen"]:
            pruefe_aufgabe(a, "%s, Text %s" % (wo, t["id"]))
            ids[a["id"]] += 1
    for m in s.get("muster", []):
        lernmuster.pruefe(m, wo)
    en, de = Counter(), Counter()
    for w in s.get("woerter", []):
        if not isinstance(w, list) or len(w) != 3 or not isinstance(w[0], str) or len(w[0]) > 24:
            raise ValueError("%s: Wort braucht Bild, Englisch, Deutsch." % wo)
        en[_text(w[1], wo, 60)] += 1
        de[_text(w[2], wo, 60)] += 1
    if s.get("woerter") and len(s["woerter"]) < 4:
        raise ValueError("%s: mindestens 4 Wörter." % wo)
    for zaehler, was in ((ids, "Kennung"), (fragen, "Frage"), (en, "Wort"), (de, "Übersetzung")):
        doppelt = [k for k, n in zaehler.items() if n > 1]
        if doppelt:
            raise ValueError("%s: %s doppelt (%s)." % (wo, was, doppelt[0]))
    if not any(s.get(f) for f in ("aufgaben", "muster", "woerter", "texte")):
        raise ValueError("%s: Station ohne Aufgaben." % wo)
    return s


def umfang(s):
    """Anzahl fester Aufgaben einer Station; Muster zählen als 0, sie erzeugen beliebig viele."""
    return len(s.get("aufgaben", [])) + len(s.get("woerter", [])) + sum(len(t["fragen"]) for t in s.get("texte", []))


def kurz(p):
    """Was die Bibliothek dauerhaft im Speicher hält."""
    return {"id": p["id"], "titel": p["titel"], "fach": p["fach"], "stufe": p["stufe"], "version": p["version"], "quelle": p["quelle"],
            "lizenz": p["lizenz"], "stationen": [
                {"id": s["id"], "name": s["name"], "symbol": s["symbol"], "ziel": s["ziel"], "regel": s.get("regel", "tage"),
                 "alt": s.get("alt", []), "anzahl": umfang(s), "muster": len(s.get("muster", [])),
                 "sprechen": bool(s.get("woerter")) and p["fach"] == "englisch",
                 "knobel": sum(1 for a in s.get("aufgaben", []) if a.get("knobel")) + sum(1 for m in s.get("muster", []) if m.get("knobel"))}
                for s in p["stationen"]]}


class Bibliothek:
    """Alle Pakete des Geräts. Liest beim ersten Gebrauch, meldet Fehlerhaftes und hält nur wenige Pakete ganz im Speicher."""
    BEHALTEN = 8

    def __init__(self, ordner=ORDNER):
        self.ordner, self._kurz, self._ganz, self.fehler = ordner, None, OrderedDict(), []

    def _lies(self, name):
        with open(os.path.join(self.ordner, name), encoding="utf-8") as f:
            p = pruefe(json.load(f))
        if name != p["id"] + ".json":
            raise ValueError("Datei und Kennung passen nicht zusammen.")
        return p

    def pakete(self):
        if self._kurz is None:
            kurze, self.fehler = OrderedDict(), []
            for name in sorted(os.listdir(self.ordner)) if os.path.isdir(self.ordner) else []:
                if not name.endswith(".json"):
                    continue
                try:
                    p = self._lies(name)
                    kurze[p["id"]] = kurz(p)
                except (OSError, ValueError, KeyError, TypeError) as f:
                    self.fehler.append({"datei": name, "grund": str(f)})
                    log.error("Lernpaket %s wird nicht benutzt: %s", name, f)
            self._kurz = kurze
        return self._kurz

    def paket(self, pid):
        """Das ganze Paket samt Aufgaben oder None."""
        if pid in self._ganz:
            self._ganz.move_to_end(pid)
            return self._ganz[pid]
        if pid not in self.pakete():
            return None
        p = self._lies(pid + ".json")
        p["_st"] = {s["id"]: s for s in p["stationen"]}
        self._ganz[pid] = p
        while len(self._ganz) > self.BEHALTEN:
            self._ganz.popitem(last=False)
        return p


GERAET = Bibliothek()                        # die mitgelieferten Pakete - einmal für alle Personen
