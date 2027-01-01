"""FernsehFranzi 9 - Lernort: Lernpfad, Tagesrunde, Lernkartei, Serie und Statistik einer Person.

Reine Lernlogik ohne Hub und ohne Belohnungskonto: ``antworte`` und ``schliesse_ab`` liefern Ereignisse („sitzt“, „gekonnt“,
„tag“ …), was daraus wird (Diamanten, Abzeichen, Meldung), entscheidet ``lernen_anschluss.py``. Stand je Person: ``lernen.json``.

- Eine Station „sitzt“ an einem Tag ab 4 Aufgaben mit mindestens 80 % richtig. Gekonnt ist sie nach 3 verschiedenen Tagen.
- Eine falsche Aufgabe kommt in die Lernkartei und nach 1, 3, 7 und 16 Tagen wieder; nach vier Mal richtig ist sie gelernt.
- Die richtige Lösung verlässt den Server erst mit der Antwort des Kindes.
"""
import hashlib
import random
from collections import OrderedDict
from datetime import date, timedelta

from . import daten, lernmuster, lernpaket

ABSTAENDE = (1, 3, 7, 16)
SITZT_AB, SITZT_ANTEIL, GEKONNT_TAGE = 4, .8, 3
WACKELT_ANTEIL = .6
KARTEN_MAX, TAGE_MAX, MERKE_MAX = 300, 200, 40
JOKER_MONAT = 2
SPEICHERE_ALLE = 5                    # Antworten: schont die SD-Karte, bei Stromausfall fehlen höchstens so viele
NOCHMAL_MAX = 5
FRAGEN = "eigen-quiz-"                # Pakete mit den einzelnen Fragen der Eltern, je Fach (keine Station auf der Karte)
FRAGE_AB, FRAGE_PAUSE, FRAGEN_MAX = 4, (1, 7, 14, 30), 400      # ab so vielen Aufgaben je Runde; Tage Pause: falsch, 1x, 2x, öfter richtig
STATION_AB = 4                        # eigene Stationen mit weniger Aufgaben können nicht „sitzen“
TAKT_VORGABE = 28                     # Sekunden je Aufgabe, bis die Person eigene Werte hat
FRUEHER = "frueher"                   # Vorwissen aus 8.x zählt als ein Tag

VORGABEN = {"klasse": 0, "faecher": {}, "stufen": {}, "anteile": [60, 30, 10], "minuten": 10, "diamanten_tag": 3, "ziel_tage": 4,
            "lerntage": [0, 1, 2, 3, 4, 5, 6], "vorlesen": "auto", "pakete_aus": [], "eigene": [], "truhe_text": ""}


def sterne(richtig, gesamt):
    anteil = richtig / max(1, gesamt)
    return 3 if anteil >= .9 else 2 if anteil >= .75 else 1


def _ganz(x):
    return isinstance(x, int) and not isinstance(x, bool)


def pruefe_einstellungen(e):
    """Einstellungen der Eltern, streng. Rückgabe: vollständig mit Vorgaben."""
    if not isinstance(e, dict) or set(e) - set(VORGABEN):
        raise ValueError("Lernen: unbekannte Felder.")
    e = dict(VORGABEN, **e)
    if not isinstance(e["faecher"], dict) or any(k not in lernpaket.FAECHER or not isinstance(v, bool) for k, v in e["faecher"].items()):
        raise ValueError("Lernen: Fach unbekannt.")
    if not isinstance(e["stufen"], dict) or any(k not in lernpaket.FAECHER or v not in (1, 2, 3, 4) or isinstance(v, bool) for k, v in e["stufen"].items()):
        raise ValueError("Lernen: Klasse 1 bis 4 je Fach.")
    if e["klasse"] not in (0, 1, 2, 3, 4) or isinstance(e["klasse"], bool):
        raise ValueError("Lernen: Klasse 1 bis 4 (oder keine).")
    a = e["anteile"]
    if not isinstance(a, list) or len(a) != 3 or not all(_ganz(x) and 0 <= x <= 100 for x in a) or sum(a) != 100:
        raise ValueError("Lernen: Die drei Anteile müssen zusammen 100 ergeben.")
    for feld, von, bis, was in (("minuten", 3, 30, "Dauer der Tagesrunde: 3 bis 30 Minuten."), ("diamanten_tag", 0, 30, "Höchstens 0 bis 30 Diamanten am Tag."),
                                ("ziel_tage", 1, 7, "Wochenziel: 1 bis 7 Tage.")):
        if not _ganz(e[feld]) or not von <= e[feld] <= bis:
            raise ValueError("Lernen: " + was)
    t = e["lerntage"]
    if not isinstance(t, list) or not t or not all(_ganz(x) and 0 <= x <= 6 for x in t) or len(set(t)) != len(t):
        raise ValueError("Lernen: mindestens ein Lerntag.")
    if e["vorlesen"] not in ("auto", "an", "aus"):
        raise ValueError("Lernen: Vorlesen ist auto, an oder aus.")
    if not isinstance(e["truhe_text"], str) or len(e["truhe_text"]) > 80:
        raise ValueError("Lernen: Text der Schatztruhe bis 80 Zeichen.")
    if not isinstance(e["pakete_aus"], list) or len(e["pakete_aus"]) > 200 or not all(isinstance(x, str) and lernpaket.ID.match(x) for x in e["pakete_aus"]):
        raise ValueError("Lernen: Paketliste ungültig.")
    if not isinstance(e["eigene"], list) or len(e["eigene"]) > 30:
        raise ValueError("Lernen: höchstens 30 eigene Stationen.")
    for nr, s in enumerate(e["eigene"], 1):
        if not isinstance(s, dict) or set(s) != {"id", "name", "fach", "aufgaben"} or s["fach"] not in lernpaket.FAECHER \
                or not isinstance(s["aufgaben"], list) or len(s["aufgaben"]) > 100:
            raise ValueError("Eigene Station %d: Fach oder Aufgaben ungültig (höchstens 100 Aufgaben)." % nr)
        if not isinstance(s["name"], str) or not 1 <= len(s["name"].strip()) <= 40:
            raise ValueError("Eigene Station %d: Name fehlt (bis 40 Zeichen)." % nr)
        if any(not isinstance(x, dict) or x.get("art") not in ("wahl", "zahl", "legen", "ordnen") for x in s["aufgaben"]):
            raise ValueError("Eigene Station %d: Diese Aufgabenart geht nur in fertigen Paketen." % nr)
        if s["aufgaben"]:
            lernpaket.pruefe_station({"id": s["id"], "name": s["name"], "symbol": "✏️", "ziel": "x", "aufgaben": s["aufgaben"]}, "Eigene Aufgaben")
        elif not isinstance(s["id"], str) or not lernpaket.ID.match(s["id"]):
            raise ValueError("Eigene Station %d: Kennung ungültig." % nr)
    if len({s["id"] for s in e["eigene"]}) != len(e["eigene"]):
        raise ValueError("Eigene Station doppelt.")
    return e


def eigene_pakete(einst, inhalte):
    """Aufgaben der Eltern als Pakete im Speicher: eigene Stationen, Quizfragen und Wörter aus der Schule."""
    aus = OrderedDict()

    def dazu(pid, titel, fach, stationen):
        if stationen:
            aus[pid] = {"format": 1, "id": pid, "titel": titel, "fach": fach, "stufe": 0, "version": 1, "quelle": "Von euch", "lizenz": "privat",
                        "stationen": stationen, "_st": {s["id"]: s for s in stationen}}
    je = {}
    for s in einst.get("eigene") or []:
        if s["aufgaben"]:
            je.setdefault(s["fach"], []).append({"id": s["id"], "name": s["name"], "symbol": "✏️", "ziel": "Aufgaben von Mama und Papa", "aufgaben": s["aufgaben"]})
    for fach, st in je.items():
        dazu("eigen-" + fach, "Eigene Aufgaben", fach, st)
    # 9.3.2: Fragen der Eltern sind keine eigene Station mehr, sie kommen einzeln in die Runden ihres Fachs (Lernen._familienfrage)
    je = {}
    for q in inhalte.get("quiz") or []:
        fach = q.get("fach", "wissen")
        if fach in lernpaket.FAECHER and q["richtig"] not in q["falsch"] and len(set(q["falsch"])) == 3:
            kennung = "q" + hashlib.md5(q["frage"].strip().encode("utf-8")).hexdigest()[:10]
            je.setdefault(fach, OrderedDict())[kennung] = {"id": kennung, "art": "wahl", "frage": q["frage"], "richtig": q["richtig"], "falsch": list(q["falsch"])}
    for fach, fragen in je.items():
        dazu(FRAGEN + fach, "Fragen von zu Hause", fach, [{"id": "fragen", "name": "Frage von zu Hause", "symbol": "🏠", "ziel": "Fragen von zu Hause",
                                                          "aufgaben": list(fragen.values())}])
    woerter, en, de = [], set(), set()
    for w in inhalte.get("englisch") or []:
        if w["en"] not in en and w["de"] not in de:
            en.add(w["en"])
            de.add(w["de"])
            woerter.append(["", w["en"], w["de"]])
    dazu("eigen-schule", "Wörter aus der Schule", "englisch", [{"id": "woerter", "name": "Wörter aus der Schule", "symbol": "🎒", "ziel": "Vokabeln aus dem Unterricht",
                                                              "alt": ["en:schule"], "woerter": woerter}] if len(woerter) >= 4 else [])
    return aus


# ---------------------------------------------------------------- Aufgaben holen, zeigen, prüfen
class Quelle:
    """Bibliothek des Geräts plus Pakete der Eltern, gefiltert nach den Einstellungen einer Person."""

    def __init__(self, bib, einst, klasse, jugend=False, inhalte=None):
        self.bib, self.einst, self.klasse, self.jugend = bib, einst, klasse or 1, jugend
        self.eigene = eigene_pakete(einst, inhalte or {})
        self._kurz = OrderedDict((pid, lernpaket.kurz(p)) for pid, p in self.eigene.items())

    def kurz(self, pid):
        return self._kurz.get(pid) or self.bib.pakete().get(pid)

    def alle(self):
        return list(self.bib.pakete().values()) + [p for pid, p in self._kurz.items() if not pid.startswith(FRAGEN)]

    def familienfragen(self, fach):
        """Kennungen der einzelnen Fragen der Eltern zu einem Fach."""
        p = self.eigene.get(FRAGEN + fach)
        return ["%s/fragen/%s" % (p["id"], a["id"]) for a in p["stationen"][0]["aufgaben"]] if p else []

    def paket(self, pid):
        return self.eigene.get(pid) or self.bib.paket(pid)

    def stufe(self, fach):
        return self.einst["stufen"].get(fach, self.klasse)

    def pakete(self, fach, stufe=None):
        stufe = stufe or self.stufe(fach)
        aus = set(self.einst["pakete_aus"])
        return [p for p in self.alle() if p["fach"] == fach and p["id"] not in aus
                and (p["stufe"] == "jugend" if self.jugend and not p["id"].startswith("eigen-") else p["stufe"] in (0, stufe))]

    def faecher(self):
        return [f for f in lernpaket.FAECHER if self.einst["faecher"].get(f, True) and self.pakete(f)]

    def stationen(self, fach, stufe=None):
        return [dict(s, sid=p["id"] + "/" + s["id"], fach=fach, paket=p["id"]) for p in self.pakete(fach, stufe) for s in p["stationen"]]

    def station_kurz(self, sid):
        pid, _, s = str(sid).partition("/")
        p = self.kurz(pid)
        for x in (p or {}).get("stationen", ()):
            if x["id"] == s:
                return dict(x, sid=sid, fach=p["fach"], paket=pid)
        return None

    def station(self, sid):
        pid, _, s = str(sid).partition("/")
        p = self.paket(pid)
        return p["_st"].get(s) if p else None

    def aufgabe(self, tid, form=0):
        """Aufgabe zu einer Kennung ``paket/station/aufgabe`` oder None (Paket oder Aufgabe gibt es nicht mehr)."""
        teile = str(tid).split("/", 2)
        s = self.station("/".join(teile[:2])) if len(teile) == 3 else None
        if s is None:
            return None
        aid, a = teile[2], None
        if aid[:2] == "m:":
            nr, _, saat = aid[2:].partition(":")
            if nr.isdigit() and saat.isdigit() and int(nr) < len(s.get("muster", [])):
                a = lernmuster.erzeuge(s["muster"][int(nr)], int(saat))
        elif aid[:2] == "w:":
            wort = next((w for w in s.get("woerter", []) if w[1] == aid[2:]), None)
            a = wort and wort_aufgabe(wort, s["woerter"], form, random.Random("%s|%d" % (tid, form)))
        elif aid[:2] == "p:":
            a = wort_paare(s["woerter"], random.Random(tid)) if len(s.get("woerter", [])) >= 4 else None
        else:
            a = next((x for x in s.get("aufgaben", []) if x["id"] == aid), None)
            if a is None:
                for t in s.get("texte", []):
                    f = next((x for x in t["fragen"] if x["id"] == aid), None)
                    if f:
                        a = dict(f, text={"id": t["id"], "titel": t["titel"], "zeilen": t["text"]})
        return dict(a, id=tid, art=a.get("art", "wahl"), station="/".join(teile[:2])) if a else None


def _luecke(wort, z):
    stellen = [i for i, c in enumerate(wort) if c.isalpha()]
    i = z.choice(stellen)
    r = wort[i].lower()
    return wort[:i] + "_" + wort[i + 1:], r, z.sample([c for c in "aeioustrnlmdcbgkp" if c != r], 3)


def wort_aufgabe(wort, alle, form, z):
    """Ein Wort in fünf Formen, von leicht nach schwer: verstehen, hören, übersetzen, Lücke, schreiben."""
    bild, en, de = wort
    e = "„%s“ heißt „%s“." % (en, de)
    andere = [w for w in alle if w[1] != en and w[2] != de]
    ens, des = [w[1] for w in z.sample(andere, 3)], [w[2] for w in z.sample(andere, 3)]
    form %= 5
    basis = {"art": "wahl", "erklaerung": e, "sprich": en}
    if form == 0:
        return dict(basis, frage="Was heißt „%s“?" % en, ton="en:" + en, richtig=de, falsch=des)
    if form == 1:
        return dict(basis, frage="Hör zu. Welches Wort ist das?", ton="en:" + en, nur_ton=True, wort=en, richtig=de, falsch=des)
    kurz = en.replace("-", "").isalpha() and 3 <= len(en) <= 10
    if form == 4 and kurz:
        a = {"art": "legen", "frage": "Schreib auf Englisch: %s" % de, "richtig": en, "dazu": z.choice("aeiou") + z.choice("nrst"), "erklaerung": e, "sprich": en}
        return dict(a, bild=bild) if bild else a
    if form == 3 and kurz:
        t, r, f = _luecke(en, z)
        return dict(basis, frage="Welcher Buchstabe fehlt? (%s)" % de, bild=t, richtig=r, falsch=f)
    a = dict(basis, frage="Wie heißt das auf Englisch: %s?" % de, richtig=en, falsch=ens)
    return dict(a, bild=bild) if bild else a


def wort_paare(woerter, z):
    w = z.sample(woerter, 4)
    return {"art": "paare", "frage": "Was gehört zusammen?", "paare": [[x[1], x[2]] for x in w], "erklaerung": "Sprich die Wörter leise mit, dann merkst du sie dir besser."}


def zeigen(a, z):
    """Die Aufgabe für den Bildschirm: gemischt und ohne Lösung."""
    aus = {k: a[k] for k in ("id", "art", "frage", "bild", "ton", "nur_ton", "wort", "einheit", "satz", "von", "bis", "schritt", "koerbe", "text", "knobel", "station") if k in a}
    aus.pop("satz", None)
    art = a["art"]

    def anders(liste):                       # nie schon in der richtigen Reihenfolge
        k = list(liste)
        for _ in range(20):
            z.shuffle(k)
            if k != list(liste):
                break
        return k
    if art == "wahl":
        aus["antworten"] = z.sample([a["richtig"]] + a["falsch"], len(a["falsch"]) + 1)
        if set(aus["antworten"]) <= {"<", ">", "="}:
            aus["antworten"].sort(key="<=>".index)
        elif all(x.isdigit() for x in aus["antworten"]):
            aus["antworten"].sort(key=int)
    elif art == "finden":
        aus["teile"] = lernpaket.satzteile(a["satz"])
        if "wort" in aus:
            aus.pop("wort")
    elif art == "ordnen":
        aus["teile"] = anders(a["reihe"])
    elif art == "legen":
        aus["buchstaben"] = anders(a["richtig"].replace(" ", "") + a.get("dazu", ""))
        aus["laenge"] = len(a["richtig"].replace(" ", ""))
        aus["muster"] = "".join(" " if c == " " else "_" for c in a["richtig"])
    elif art == "paare":
        aus["links"], aus["rechts"] = [p[0] for p in a["paare"]], anders([p[1] for p in a["paare"]])
    elif art == "sortieren":
        aus["dinge"] = [d[0] for d in a["dinge"]]
    elif art == "tippen":
        aus["vorlage"] = a["richtig"]
    return aus


def loesung(a):
    """Die richtige Lösung, wie der Bildschirm sie zeigt."""
    art = a["art"]
    if art == "ordnen":
        return a["reihe"]
    if art == "paare":
        return a["paare"]
    if art == "sortieren":
        return [d[1] for d in a["dinge"]]
    return a["richtig"]


def stimmt(a, antwort):
    """Prüft die Antwort. None = „Zeig es mir“ und zählt wie falsch."""
    art = a["art"]
    if antwort is None:
        return False
    if art in ("zahl", "strahl"):
        return _ganz(antwort) and antwort == a["richtig"]
    if art == "finden":
        teile = lernpaket.satzteile(a["satz"])
        return _ganz(antwort) and 0 <= antwort < len(teile) and lernpaket.blank(teile[antwort]) == a["richtig"]
    if art == "legen":
        return str(antwort).replace(" ", "") == a["richtig"].replace(" ", "")
    if art == "paare":
        return isinstance(antwort, list) and len(antwort) == len(a["paare"]) and all(p in antwort for p in a["paare"])
    if art == "uhr":
        try:
            h, m = map(int, str(antwort).split(":"))
            rh, rm = map(int, a["richtig"].split(":"))
        except ValueError:
            return False
        return (h % 12, m) == (rh % 12, rm)
    if art == "tippen":
        if not isinstance(antwort, dict) or not _ganz(antwort.get("fehler")):
            return False
        return antwort.get("text") == a["richtig"] and 0 <= antwort["fehler"] <= max(2, len(a["richtig"]) // 10)
    return antwort == loesung(a)


# ---------------------------------------------------------------- Stand einer Person
def _leer():
    return {"schema": 1, "karten": {}, "gelernt": 0, "stationen": {}, "tage": {}, "offen": None, "sterne": 0, "abzeichen": {}, "truhen": {},
            "klasse": 0, "importiert": False, "serie_best": 0, "fragen": {}}


class Lernen:
    def __init__(self, pfad, zufall=None):
        self.pfad, self.z, self._ungespeichert = pfad, zufall or random.Random(), 0
        d = daten.lies_json(pfad, None)
        self.d = _leer()
        if isinstance(d, dict):
            self.d.update({k: v for k, v in d.items() if k in self.d and (v is None or isinstance(v, type(self.d[k])) or k == "offen")})
        for wo in ("stationen", "karten", "abzeichen"):          # 9.3.2: Reste der früheren Station „Unser Familien-Quiz“
            for k in [k for k in self.d[wo] if k.startswith("eigen-quiz/")]:
                del self.d[wo][k]

    def speichern(self):
        daten.schreibe_json(self.pfad, self.d)
        self._ungespeichert = 0

    # ------------------------------------------------------------ Umzug aus 8.x
    def importiere(self, lernstand, quelle, jetzt):
        """Sterne und Englisch-Kartei aus lernstand.json als Vorwissen. Wiederholbar: übernimmt nur, was hier noch fehlt; die alte
        Datei bleibt, wie sie ist. Läuft auch nach einem Ausflug zu 8.x wieder und holt die dort gelernten Wörter."""
        themen, kartei = lernstand.get("themen") or {}, lernstand.get("kartei") or {}
        neu = 0
        for p in quelle.alle():
            for s in p["stationen"]:
                alt = [themen[k] for k in s["alt"] if isinstance(themen.get(k), dict)]
                beste = max([int(t.get("sterne") or 0) for t in alt] or [0])
                sid = p["id"] + "/" + s["id"]
                if beste and sid not in self.d["stationen"]:
                    st = self._station(sid)
                    st["vor"] = beste
                    st["zuletzt"] = max(str(t.get("zuletzt") or "") for t in alt)
                    if beste >= 2:
                        st["tage"] = [FRUEHER]
                    neu += 1
        if any(isinstance(e, dict) and not e.get("gelernt") for e in kartei.values()):
            wo = {}
            for p in quelle.alle():
                if p["fach"] == "englisch":
                    ganz = quelle.paket(p["id"])
                    for s in ganz["stationen"]:
                        for w in s.get("woerter", []):
                            wo.setdefault(w[1], "%s/%s/w:%s" % (p["id"], s["id"], w[1]))
            for en, e in kartei.items():
                tid = wo.get(en)
                if tid and isinstance(e, dict) and not e.get("gelernt") and tid not in self.d["karten"]:
                    self.d["karten"][tid] = {"f": min(2, int(e.get("fach") or 0)), "am": jetzt.date().isoformat(), "n": int(e.get("falsch") or 1)}
                    neu += 1
        if not self.d["importiert"]:                              # gesammelte Sterne und gelernte Wörter: einmal, sonst zählten sie doppelt
            self.d["sterne"] += sum(max(0, int(t.get("sterne") or 0)) for t in themen.values() if isinstance(t, dict))
            self.d["gelernt"] += sum(1 for e in kartei.values() if isinstance(e, dict) and e.get("gelernt"))
        if neu or not self.d["importiert"]:
            self.d["importiert"] = True
            self.speichern()
        return neu

    # ------------------------------------------------------------ Stationen
    def _station(self, sid):
        return self.d["stationen"].setdefault(sid, {"n": 0, "r": 0, "tage": [], "zuletzt": "", "merke": []})

    def zustand(self, sid):
        """neu · dran · gekonnt · wackelt"""
        st = self.d["stationen"].get(sid)
        if not st or not (st["n"] or st.get("vor")):
            return "neu"
        if st.get("gekonnt"):
            return "wackelt" if st.get("wackelt") else "gekonnt"
        return "dran"

    def _tag(self, jetzt):
        t = self.d["tage"].setdefault(jetzt.date().isoformat(), {"s": 0, "n": 0, "r": 0, "f": {}, "runde": 0, "st": 0, "dia": 0})
        for alt in sorted(self.d["tage"])[:-TAGE_MAX]:
            del self.d["tage"][alt]
        return t

    def faellig(self, quelle, jetzt, nur_heute=True):
        heute = jetzt.date().isoformat()
        aus = [(k["am"], k["f"], tid) for tid, k in self.d["karten"].items() if (not nur_heute or k["am"] <= heute) and self._darf(quelle, tid)]
        return [tid for _, _, tid in sorted(aus)]

    @staticmethod
    def _darf(quelle, tid):
        s = quelle.station_kurz("/".join(tid.split("/", 2)[:2]))
        return bool(s) and s["fach"] in quelle.faecher() and s["paket"] not in quelle.einst["pakete_aus"]

    # ------------------------------------------------------------ Runde zusammenstellen
    def _einheiten(self, quelle, sid, k, knobel=False):
        """k Aufgaben einer Station als Einheiten (ein Lesetext bleibt mit seinen Fragen zusammen), Ungesehenes zuerst."""
        s = quelle.station(sid)
        if s is None:
            return []
        gesehen = (self.d["stationen"].get(sid) or {}).get("merke", [])
        z = self.z
        if s.get("texte") and not knobel:
            aus = []
            for t in sorted(s["texte"], key=lambda x: (max([gesehen.index(f["id"]) + 1 if f["id"] in gesehen else 0 for f in x["fragen"]]), z.random())):
                aus.append([(sid + "/" + f["id"], f.get("art", "wahl")) for f in t["fragen"]])
                if sum(map(len, aus)) >= SITZT_AB:           # sehr kurze Texte: zwei auf einmal, sonst könnte die Station nie sitzen
                    break
            return aus
        fest = [(a["id"], a.get("art", "wahl")) for a in s.get("aufgaben", []) if bool(a.get("knobel")) == knobel]
        if not knobel:
            fest += [("w:" + w[1], "wort") for w in s.get("woerter", [])]
        fest.sort(key=lambda x: (gesehen.index(x[0]) + 1 if x[0] in gesehen else 0, z.random()))
        muster = [n for n, m in enumerate(s.get("muster", [])) if bool(m.get("knobel")) == knobel]
        z.shuffle(muster)
        aus, fragen, arten = [], set(), []
        while len(aus) < k and (fest or muster):
            if muster and (not fest or len(aus) % 2 == 0):
                nr = muster[len(aus) % len(muster)]
                for _ in range(12):
                    saat = z.randrange(lernmuster.SAAT_MAX)
                    a = lernmuster.erzeuge(s["muster"][nr], saat)
                    schl = (a["frage"], a.get("bild"), str(a.get("paare") or a.get("reihe") or a.get("dinge")))
                    if schl not in fragen:
                        break
                fragen.add(schl)
                aus.append(("m:%d:%d" % (nr, saat), a["art"]))
            else:                              # aus den ersten Ungesehenen eine andere Art als zuletzt
                i = next((i for i, x in enumerate(fest[:8]) if x[1] not in arten[-1:]), 0)
                aus.append(fest.pop(i))
            arten.append(aus[-1][1])
        if s.get("woerter") and not knobel and len(aus) >= 4:
            aus[-1] = ("p:%d" % z.randrange(lernmuster.SAAT_MAX), "paare")
        return [[(sid + "/" + i, art)] for i, art in aus]

    def anzahl(self, einst, jetzt):
        """Aufgaben der Tagesrunde: so viele, wie diese Person in der eingestellten Zeit schafft."""
        letzte = [self.d["tage"][t] for t in sorted(self.d["tage"])[-7:]]
        n = sum(t["n"] for t in letzte)
        takt = max(16, min(50, sum(t["s"] for t in letzte) / n + 7)) if n >= 20 else TAKT_VORGABE
        return max(6, min(40, round(einst["minuten"] * 60 / takt)))

    def _tagesplan(self, quelle, jetzt):
        z, heute = self.z, jetzt.date().isoformat()
        n = self.anzahl(quelle.einst, jetzt)
        a_w, a_n, a_k = quelle.einst["anteile"]
        n_k = max(1, round(n * a_k / 100)) if a_k else 0
        n_n = max(1, round(n * a_n / 100)) if a_n else 0
        n_w = max(0, n - n_k - n_n)
        alle = [s for f in quelle.faecher() for s in quelle.stationen(f)]
        # Tippen braucht eine Tastatur: in die Tagesrunde kommt nur, was schon einmal geübt wurde
        alle = [s for s in alle if s["fach"] != "tippen" or self.zustand(s["sid"]) != "neu"] or alle
        if not alle:
            return []
        plan, benutzt = [], set()

        def nimm(liste, soll, art, block):
            """Reihum über die Fächer Blöcke nehmen, bis ``soll`` erreicht ist."""
            je = OrderedDict()
            for s in liste:
                if s["sid"] not in benutzt:
                    je.setdefault(s["fach"], []).append(s)
            ist = 0
            while ist < soll and je:
                for fach in list(je):
                    if ist >= soll:
                        break
                    s = je[fach].pop(0)
                    if not je[fach]:
                        del je[fach]
                    einheiten = self._einheiten(quelle, s["sid"], max(block, SITZT_AB) if soll - ist >= SITZT_AB else soll - ist)
                    benutzt.add(s["sid"])
                    plan.extend((e, art, s["fach"]) for e in einheiten)
                    ist += sum(len(e) for e in einheiten)
            return ist

        ist_w = 0
        for tid in self.faellig(quelle, jetzt)[:-(-n_w * 6 // 10)]:
            a = quelle.aufgabe(tid)
            if a:
                plan.append(([(tid, a["art"])], "karte", quelle.station_kurz(a["station"])["fach"]))
                ist_w += 1
        st = lambda s: self.d["stationen"].get(s["sid"]) or {}
        geuebt = [s for s in alle if self.zustand(s["sid"]) != "neu" and st(s).get("zuletzt") != heute]
        rang = {"wackelt": 0, "dran": 1, "gekonnt": 2}
        geuebt.sort(key=lambda s: (rang[self.zustand(s["sid"])], st(s).get("zuletzt", "")))
        ist_w += nimm(geuebt, n_w - ist_w, "wied", SITZT_AB)
        # Fächer, die länger nicht dran waren, bekommen das Neue zuerst
        zuletzt = {}
        for t in sorted(self.d["tage"]):
            for f in self.d["tage"][t]["f"]:
                zuletzt[f] = t
        neu = [s for s in alle if self.zustand(s["sid"]) == "neu"]
        reihenfolge = sorted(quelle.faecher(), key=lambda f: (zuletzt.get(f, ""), z.random()))
        neu.sort(key=lambda s: reihenfolge.index(s["fach"]))
        fehlt = n_n + max(0, n_w - ist_w)
        fehlt -= nimm(neu, fehlt, "neu", SITZT_AB)
        if fehlt > 0:
            rest = [s for s in alle if s["sid"] not in benutzt]
            z.shuffle(rest)
            nimm(rest, fehlt, "wied", SITZT_AB)
        knobel = []
        if n_k:
            ks = [s for s in alle if s["knobel"]]
            z.shuffle(ks)
            for s in ks * 3:
                if len(knobel) >= n_k:
                    break
                for e in self._einheiten(quelle, s["sid"], 1, knobel=True):
                    if e[0][0] not in {k[0][0][0] for k in knobel}:
                        knobel.append((e, "knobel", s["fach"]))
        return self._mische(plan, quelle) + [(tid, w) for e, w, _ in knobel for tid, _ in e]

    def _mische(self, plan, quelle):
        """Leicht anfangen, dann Fach und Aufgabenart möglichst jedes Mal wechseln."""
        offen, aus, vorher = list(plan), [], (None, None)
        self.z.shuffle(offen)

        def quote(e):
            st = self.d["stationen"].get("/".join(e[0][0][0].split("/", 2)[:2])) or {}
            return st["r"] / st["n"] if st.get("n") else .5
        while offen:
            if len(aus) < 2:
                i = max(range(len(offen)), key=lambda i: (offen[i][1] != "karte", len(offen[i][0]) == 1, quote(offen[i])))
            else:
                haeufig = {}
                for e in offen:
                    haeufig[e[2]] = haeufig.get(e[2], 0) + 1
                i = max(range(len(offen)), key=lambda i: ((offen[i][2] != vorher[0]) * 2 + (offen[i][0][0][1] != vorher[1]), haeufig[offen[i][2]]))
            e, w, fach = offen.pop(i)
            aus.extend((tid, w) for tid, _ in e)
            vorher = (fach, e[-1][1])
        return aus

    def _familienfrage(self, quelle, jetzt, plan, faecher):
        """Höchstens eine Frage der Eltern unter die normalen Aufgaben mischen: nur zum passenden Fach und nur, wenn sie wieder dran ist."""
        heute = jetzt.date().isoformat()
        frei = [t for f in faecher for t in quelle.familienfragen(f) if self.d["fragen"].get(t, {}).get("am", "") <= heute]
        if len(plan) >= FRAGE_AB and frei:
            zuletzt = lambda t: self.d["fragen"].get(t, {}).get("am", "")
            tid = min(frei, key=lambda t: (zuletzt(t), self.z.random()))
            text = [((quelle.aufgabe(t) or {}).get("text") or {}).get("id") for t, _ in plan] + [None]
            plan.insert(self.z.choice([i for i in range(3, len(plan) + 1) if not text[i] or text[i] != text[i - 1]]), (tid, "familie"))      # nie mitten in einen Lesetext
        return plan

    def beginne(self, quelle, jetzt, art="tag", sid=None):
        """Neue Runde. art: tag (Tagesrunde) · station (eine Station üben) · wackel (nur Fehler wiederholen)."""
        if art == "tag":
            plan = self._familienfrage(quelle, jetzt, self._tagesplan(quelle, jetzt), quelle.faecher())
        elif art == "station":
            s = quelle.station_kurz(sid)
            if not s or sid.startswith(FRAGEN):
                raise ValueError("Diese Station gibt es nicht mehr.")
            karten = [t for t in self.faellig(quelle, jetzt) if t.startswith(sid + "/")][:3]
            plan = [(t, "karte") for t in karten]
            plan += [(tid, "wied") for e in self._einheiten(quelle, sid, 8 - len(plan)) for tid, _ in e if tid not in karten]
            if s["knobel"]:
                plan += [(tid, "knobel") for e in self._einheiten(quelle, sid, 1, knobel=True) for tid, _ in e]
            plan = self._familienfrage(quelle, jetzt, plan, [s["fach"]])
        elif art == "wackel":
            tids = self.faellig(quelle, jetzt)[:12]
            tids += [t for t in self.faellig(quelle, jetzt, nur_heute=False) if t not in tids][:max(0, 8 - len(tids))]
            plan = [(t, "karte") for t in tids]
        else:
            raise ValueError("Diese Runde gibt es nicht.")
        plan = [(t, w) for t, w in plan if quelle.aufgabe(t)]
        if not plan:
            raise ValueError("Hier gibt es gerade nichts zu wiederholen." if art == "wackel" else "Für die Auswahl der Eltern gibt es noch keine Aufgaben.")
        self.d["offen"] = {"id": "%s-%04d" % (jetzt.strftime("%Y%m%d%H%M%S"), self.z.randrange(10000)), "art": art, "sid": sid or "", "tag": jetzt.date().isoformat(),
                           "plan": [list(x) for x in plan], "pos": 0, "erg": [], "s": 0, "neu": []}
        self.speichern()
        return self.stand(quelle)

    def offen(self, jetzt):
        """Angefangene Runde von heute oder None. Eine von gestern verfällt - ihre Antworten sind längst gezählt."""
        o = self.d["offen"]
        return o if o and o.get("tag") == jetzt.date().isoformat() and o["pos"] < len(o["plan"]) else None

    def _form(self, tid):
        """Wörter werden schwerer, je öfter die Station schon sitzt."""
        st = self.d["stationen"].get("/".join(tid.split("/", 2)[:2])) or {}
        k = self.d["karten"].get(tid)
        return (k["f"] if k else 0) + len(st.get("tage", [])) + (st.get("n", 0) // 3) % 3

    def _aktuelle(self, quelle):
        o = self.d["offen"]
        while o["pos"] < len(o["plan"]):
            a = quelle.aufgabe(o["plan"][o["pos"]][0], self._form(o["plan"][o["pos"]][0]))
            if a:
                return a
            o["erg"].append(None)                # Paket inzwischen ausgeschaltet: überspringen, nicht als Fehler zählen
            o["pos"] += 1
        return None

    def stand(self, quelle):
        """Was der Bildschirm zum Weiterspielen braucht."""
        o = self.d["offen"]
        if not o:
            return None
        a = self._aktuelle(quelle)
        aus = {"runde": o["id"], "art": o["art"], "sid": o["sid"], "pos": o["pos"], "gesamt": len(o["plan"]), "erg": o["erg"], "aufgabe": None}
        if a:
            s = quelle.station_kurz(a["station"])
            aus["aufgabe"] = dict(zeigen(a, self.z), wofuer=o["plan"][o["pos"]][1], fach=s["fach"], name=s["name"])
        return aus

    # ------------------------------------------------------------ Antworten
    def antworte(self, quelle, jetzt, rid, pos, antwort, sekunden):
        """Rückgabe (Ergebnis, Ereignisse). Doppelt Gesendetes zählt nicht zweimal."""
        o = self.d["offen"]
        if not o or o["id"] != rid:
            raise ValueError("Diese Runde ist schon vorbei.")
        if pos != o["pos"]:
            raise ValueError("Diese Aufgabe ist schon beantwortet.")
        a = self._aktuelle(quelle)
        if a is None or pos != o["pos"]:
            raise ValueError("Diese Aufgabe gibt es nicht mehr.")
        ok = stimmt(a, antwort)
        tid, wofuer = o["plan"][pos]
        sek = int(max(0, min(120, sekunden))) if isinstance(sekunden, (int, float)) and not isinstance(sekunden, bool) else 0
        ereignisse = []
        o["erg"].append(1 if ok else 0)
        o["pos"] += 1
        o["s"] += sek
        tag = self._tag(jetzt)
        tag["s"] += sek
        if wofuer != "nochmal":
            ereignisse = self._zaehle(quelle, jetzt, a, tid, wofuer, ok, tag)
            if not ok and sum(1 for p in o["plan"] if p[1] == "nochmal") < NOCHMAL_MAX:
                o["plan"].append([tid, "nochmal"])
        self._ungespeichert += 1
        if self._ungespeichert >= SPEICHERE_ALLE or ereignisse:
            self.speichern()
        erklaerung = a.get("erklaerung", "")
        if not ok and not erklaerung:                        # ohne eigene Erklärung hilft der Merksatz der Station
            erklaerung = (quelle.station(a["station"]) or {}).get("tipp", "")
        aus = {"richtig": ok, "loesung": loesung(a), "erklaerung": erklaerung, "sprich": a.get("sprich", ""), "wofuer": wofuer,
               "weiter": self.stand(quelle)}
        return aus, ereignisse

    def _zaehle(self, quelle, jetzt, a, tid, wofuer, ok, tag):
        heute, o = jetzt.date().isoformat(), self.d["offen"]
        s = quelle.station_kurz(a["station"])
        tag["n"] += 1
        tag["r"] += ok
        f = tag["f"].setdefault(s["fach"], [0, 0])
        f[0] += 1
        f[1] += ok
        if tid.startswith(FRAGEN):                               # zählt als Aufgabe des Tages, aber nie als Station: kein „sitzt“, keine Diamanten
            alt = self.d["fragen"].get(tid, {}).get("n", 0)
            n = alt + 1 if ok else 0
            self.d["fragen"][tid] = {"n": n, "am": (jetzt.date() + timedelta(days=FRAGE_PAUSE[min(n, len(FRAGE_PAUSE) - 1)])).isoformat()}
            for t in sorted(self.d["fragen"], key=lambda t: self.d["fragen"][t]["am"])[:-FRAGEN_MAX]:
                del self.d["fragen"][t]
            return []
        st = self._station(a["station"])
        st["n"] += 1
        st["r"] += ok
        if st.get("heute", [""])[0] != heute:
            st["heute"] = [heute, 0, 0]
        st["heute"][1] += 1
        st["heute"][2] += ok
        st["zuletzt"] = heute
        kurz = tid.split("/", 2)[2]
        if kurz[:2] not in ("m:", "p:"):
            st["merke"] = [x for x in st["merke"] if x != kurz][-(MERKE_MAX - 1):] + [kurz]
        self._karte(tid, ok, jetzt)
        _, n, r = st["heute"]
        aus = []
        zu_klein = a["station"].startswith("eigen-") and s["anzahl"] < STATION_AB      # wenige eigene Aufgaben: üben ja, belohnen nein
        if not zu_klein and n >= min(SITZT_AB, max(2, s["anzahl"]) if not s["muster"] else SITZT_AB) and r / n >= SITZT_ANTEIL:
            if st.get("wackelt"):
                st["wackelt"] = False
                aus.append({"art": "wieder", "sid": a["station"], "name": s["name"], "symbol": s["symbol"]})
            if heute not in st["tage"] and not st.get("gekonnt"):
                st["tage"].append(heute)
                ziel = 1 if s["regel"] == "einmal" else GEKONNT_TAGE
                aus.append({"art": "sitzt", "sid": a["station"], "name": s["name"], "symbol": s["symbol"], "mal": len(st["tage"]), "ziel": ziel})
                if len(st["tage"]) >= ziel:
                    st["gekonnt"] = heute
                    self.d["abzeichen"][a["station"]] = heute
                    aus.append({"art": "gekonnt", "sid": a["station"], "name": s["name"], "symbol": s["symbol"], "fach": s["fach"]})
        elif st.get("gekonnt") and n >= 3 and r / n < WACKELT_ANTEIL:
            st["wackelt"] = True
        o["neu"] += [e for e in aus]
        return aus

    def _karte(self, tid, ok, jetzt):
        k, heute = self.d["karten"].get(tid), jetzt.date()
        if ok:
            if k and k["am"] <= heute.isoformat():               # nur eine fällige Karte rückt weiter
                k["f"] += 1
                if k["f"] >= len(ABSTAENDE):
                    del self.d["karten"][tid]
                    self.d["gelernt"] += 1
                else:
                    k["am"] = (heute + timedelta(days=ABSTAENDE[k["f"]])).isoformat()
            return
        self.d["karten"][tid] = {"f": 0, "am": (heute + timedelta(days=ABSTAENDE[0])).isoformat(), "n": (k or {}).get("n", 0) + 1}
        if len(self.d["karten"]) > KARTEN_MAX:                   # die am weitesten gelernten fallen zuerst weg
            weg = max((t for t in self.d["karten"] if t != tid), key=lambda t: (self.d["karten"][t]["f"], self.d["karten"][t]["am"]))
            del self.d["karten"][weg]

    # ------------------------------------------------------------ Ende der Runde
    def schliesse_ab(self, quelle, jetzt, rid):
        """Runde auswerten. Rückgabe (Ergebnis, Ereignisse, Spiegel für lernstand.json)."""
        o = self.d["offen"]
        if not o or o["id"] != rid:
            raise ValueError("Diese Runde ist schon vorbei.")
        if o["pos"] < len(o["plan"]):
            raise ValueError("Die Runde ist noch nicht zu Ende.")
        erste = [(t, w, e) for (t, w), e in zip(o["plan"], o["erg"]) if w != "nochmal" and e is not None]
        n, r = len(erste), sum(e for _, _, e in erste)
        tag, ereignisse = self._tag(jetzt), []
        st = sterne(r, n) if n else 0
        self.d["sterne"] += st
        tag["st"] += st
        if o["art"] == "tag" and n:
            tag["runde"] += 1
            if tag["runde"] == 1:
                ereignisse.append({"art": "tag", "gut": r / n >= .5})
        fortschritt = bool(o["neu"]) or tag["runde"] == 1 and o["art"] == "tag" or sum(1 for _, w, _ in erste if w == "karte") >= SITZT_AB
        for sid in {"/".join(t.split("/", 2)[:2]) for t, _, _ in erste if not t.startswith(FRAGEN)}:      # ernsthaft geübt: sitzt heute noch nicht und ist nicht gekonnt
            x = self.d["stationen"].get(sid) or {}
            fortschritt = fortschritt or not x.get("gekonnt") and jetzt.date().isoformat() not in x.get("tage", [])
        self.d["offen"] = None
        self.d["serie_best"] = max(self.d["serie_best"], self.serie(quelle.einst, jetzt)["tage"])
        self.speichern()
        return ({"art": o["art"], "sid": o["sid"], "richtig": r, "gesamt": n, "sterne": st, "sekunden": o["s"], "neu": o["neu"],
                 "zurueck": sum(1 for (_, w), e in zip(o["plan"], o["erg"]) if w == "nochmal" and e)},
                ereignisse, self._spiegel(quelle, erste, fortschritt))

    def _spiegel(self, quelle, erste, fortschritt):
        """Ergebnis je Station in der Sprache von 8.x: (Schlüssel, Name, richtig, gesamt, zählt als Runde)."""
        je = OrderedDict()
        for tid, _, e in erste:
            if tid.startswith(FRAGEN):
                continue
            sid = "/".join(tid.split("/", 2)[:2])
            x = je.setdefault(sid, [0, 0])
            x[0] += e
            x[1] += 1
        aus, gezaehlt = [], {False: False, True: False}
        for sid, (r, n) in je.items():
            s = quelle.station_kurz(sid)
            if not s:
                continue
            key = s["alt"][0] if s["alt"] else ("en:lp:" if s["fach"] == "englisch" else "lp:") + sid
            lesen = key.startswith("lesen:")
            aus.append((key[:80], s["name"], r, n, bool(fortschritt and not gezaehlt[lesen])))
            gezaehlt[lesen] = True
        return aus

    # ------------------------------------------------------------ Serie, Woche, Statistik
    def serie(self, einst, jetzt):
        """Lerntage am Stück. Freie Tage zählen nicht mit, zwei Joker je Kalendermonat überbrücken verpasste Tage von selbst."""
        tage, d, joker, n, wartend = self.d["tage"], jetzt.date(), {}, 0, []
        if not tage:
            return {"tage": 0, "joker": JOKER_MONAT, "heute": False}
        erster = date.fromisoformat(min(tage))
        heute_fertig = bool((tage.get(d.isoformat()) or {}).get("runde"))
        if not heute_fertig:
            d -= timedelta(days=1)
        while d >= erster:
            if (tage.get(d.isoformat()) or {}).get("runde"):
                n += 1
                for m in wartend:
                    joker[m] = joker.get(m, 0) + 1
                wartend = []
            elif d.weekday() in einst["lerntage"]:
                m = (d.year, d.month)
                if joker.get(m, 0) + wartend.count(m) >= JOKER_MONAT:
                    break
                wartend.append(m)
            d -= timedelta(days=1)
        m = (jetzt.year, jetzt.month)
        return {"tage": n, "joker": JOKER_MONAT - joker.get(m, 0), "heute": heute_fertig}

    @staticmethod
    def _woche(jetzt):
        montag = jetzt.date() - timedelta(days=jetzt.weekday())
        return montag, "%d-%02d" % tuple(jetzt.isocalendar())[:2]

    def woche(self, einst, jetzt):
        montag, name = self._woche(jetzt)
        tage = [(montag + timedelta(days=i)).isoformat() for i in range(7)]
        fertig = sum(1 for t in tage if (self.d["tage"].get(t) or {}).get("runde"))
        return {"tage": [{"tag": t, "minuten": round((self.d["tage"].get(t) or {}).get("s", 0) / 60), "n": (self.d["tage"].get(t) or {}).get("n", 0),
                          "fertig": bool((self.d["tage"].get(t) or {}).get("runde")), "heute": t == jetzt.date().isoformat()} for t in tage],
                "fertig": fertig, "ziel": einst["ziel_tage"], "erreicht": fertig >= einst["ziel_tage"], "truhe": self.d["truhen"].get(name, "")}

    def truhe_oeffnen(self, einst, jetzt):
        """Merkt die Truhe dieser Woche als geöffnet (sofort gespeichert, damit nichts doppelt kommt)."""
        w = self.woche(einst, jetzt)
        if not w["erreicht"]:
            raise ValueError("Die Schatztruhe geht auf, wenn du dein Wochenziel geschafft hast.")
        if w["truhe"]:
            raise ValueError("Die Schatztruhe dieser Woche ist schon offen.")
        self.d["truhen"][self._woche(jetzt)[1]] = jetzt.date().isoformat()
        for alt in sorted(self.d["truhen"])[:-60]:
            del self.d["truhen"][alt]
        self.speichern()

    def karte(self, quelle, fach, stufe=None):
        """Lernpfad eines Fachs. ``jetzt_dran``: die nächste empfohlene Station."""
        aus, dran = [], None
        for s in quelle.stationen(fach, stufe):
            st, zu = self.d["stationen"].get(s["sid"]) or {}, self.zustand(s["sid"])
            ziel = 1 if s["regel"] == "einmal" else GEKONNT_TAGE
            aus.append({"sid": s["sid"], "name": s["name"], "symbol": s["symbol"], "ziel": s["ziel"], "zustand": zu, "sprechen": s["sprechen"],
                        "tage": ziel if st.get("gekonnt") else min(ziel, len(st.get("tage", []))), "von": ziel, "vor": st.get("vor", 0),
                        "richtig": st.get("r", 0), "gesamt": st.get("n", 0), "paket": s["paket"]})
            if dran is None and zu in ("wackelt", "dran", "neu"):
                dran = len(aus) - 1
        if aus:
            aus[dran or 0]["jetzt_dran"] = True
        return aus

    def fach_uebersicht(self, quelle):
        aus = []
        for f in quelle.faecher():
            st = quelle.stationen(f)
            zu = [self.zustand(s["sid"]) for s in st]
            aus.append({"id": f, "name": lernpaket.FAECHER[f][0], "symbol": lernpaket.FAECHER[f][1], "stationen": len(st),
                        "gekonnt": sum(z in ("gekonnt", "wackelt") for z in zu), "wackelt": zu.count("wackelt"), "dran": zu.count("dran"),
                        "stufe": quelle.stufe(f), "fertig": all(z == "gekonnt" for z in zu)})
        return aus

    def _namen(self, quelle, sids):
        aus = []
        for sid in sids:
            s = quelle.station_kurz(sid)
            if s:
                aus.append({"sid": sid, "name": s["name"], "symbol": s["symbol"], "fach": s["fach"]})
        return aus

    def statistik(self, quelle, jetzt):
        """Für das Kind: Was kann ich, was wackelt, meine Woche. Kein Vergleich mit anderen."""
        st = self.d["stationen"]
        kann = sorted((s for s in st if st[s].get("gekonnt") and not st[s].get("wackelt")), key=lambda s: st[s]["gekonnt"], reverse=True)
        wackelt = [s for s in st if st[s].get("wackelt")]
        wackelt += sorted((s for s in st if s not in wackelt and not st[s].get("gekonnt") and st[s]["n"] >= 4 and st[s]["r"] / st[s]["n"] < .7),
                          key=lambda s: st[s]["r"] / st[s]["n"])
        return {"kann": self._namen(quelle, kann), "wackelt": self._namen(quelle, wackelt)[:12], "karten": len(self.d["karten"]), "gelernt": self.d["gelernt"],
                "faellig": len(self.faellig(quelle, jetzt)), "woche": self.woche(quelle.einst, jetzt), "sterne": self.d["sterne"],
                "serie": self.serie(quelle.einst, jetzt), "serie_best": self.d["serie_best"],
                "aufgaben": sum(t["n"] for t in self.d["tage"].values()), "faecher": self.fach_uebersicht(quelle)}

    def bericht(self, quelle, jetzt):
        """Für die Eltern: Zeit, Stärken, Lücken und ein Vorschlag für die nächste Woche."""
        def zeitraum(ab, bis):
            aus = {"minuten": 0, "n": 0, "r": 0, "tage": 0, "faecher": {}}
            for t, v in self.d["tage"].items():
                if ab.isoformat() <= t <= bis.isoformat() and v["n"]:
                    aus["minuten"] += v["s"] / 60
                    aus["n"] += v["n"]
                    aus["r"] += v["r"]
                    aus["tage"] += 1
                    for f, (n, r) in v["f"].items():
                        x = aus["faecher"].setdefault(f, [0, 0])
                        x[0] += n
                        x[1] += r
            aus["minuten"] = round(aus["minuten"])
            return aus
        heute = jetzt.date()
        woche, davor = zeitraum(heute - timedelta(days=6), heute), zeitraum(heute - timedelta(days=13), heute - timedelta(days=7))
        st = self.d["stationen"]
        quote = lambda s: st[s]["r"] / st[s]["n"]
        genug = [s for s in st if st[s]["n"] >= 6 and quelle.station_kurz(s)]
        stark = sorted((s for s in genug if quote(s) >= .85), key=lambda s: (-bool(st[s].get("gekonnt")), -quote(s)))[:6]
        luecken = sorted((s for s in genug if quote(s) < .7 or st[s].get("wackelt")), key=quote)[:6]
        zeigen_ = lambda liste: [dict(x, quote=round(100 * quote(x["sid"]))) for x in self._namen(quelle, liste)]
        aus = {"woche": woche, "davor": davor, "stark": zeigen_(stark), "luecken": zeigen_(luecken), "karten": len(self.d["karten"]),
               "faellig": len(self.faellig(quelle, jetzt)), "serie": self.serie(quelle.einst, jetzt), "ziel": self.woche(quelle.einst, jetzt),
               "faecher": self.fach_uebersicht(quelle), "tage": [{"tag": (heute - timedelta(days=i)).isoformat(),
                                                                  "minuten": round((self.d["tage"].get((heute - timedelta(days=i)).isoformat()) or {}).get("s", 0) / 60)}
                                                                 for i in range(13, -1, -1)]}
        aus["vorschlag"] = self._vorschlag(quelle, aus)
        return aus

    @staticmethod
    def _vorschlag(quelle, b):
        """Ein bis drei kurze Sätze, aus den Zahlen abgeleitet."""
        w, aus = b["woche"], []
        name = lambda f: lernpaket.FAECHER[f][0]
        if not w["n"]:
            return ["Diese Woche wurde noch nicht gelernt. Eine kurze Tagesrunde von 5 Minuten ist ein guter Anfang."]
        quote = w["r"] / w["n"]
        if b["luecken"]:
            aus.append("Gemeinsam anschauen: " + ", ".join("%s (%s)" % (x["name"], name(x["fach"])) for x in b["luecken"][:2]) + ".")
        ohne = [f["id"] for f in b["faecher"] if f["id"] not in w["faecher"]]
        if ohne and w["n"] >= 20:
            aus.append("Diese Woche gab es nichts aus %s. Dort am besten eine Station auf der Karte wählen." % " und ".join(name(f) for f in ohne[:2]))
        if quote >= .92 and w["n"] >= 40:
            aus.append("Fast alles richtig: Ein höherer Anteil Neues oder die nächste Klasse in einem Fach passt jetzt.")
        elif quote < .65 and w["n"] >= 20:
            aus.append("Vieles ist noch schwer. Mehr Wiederholung oder eine Klasse tiefer in einem Fach macht wieder Mut.")
        if b["faellig"] > 25:
            aus.append("%d Aufgaben warten auf Wiederholung. Eine Woche ohne Neues holt das auf." % b["faellig"])
        return aus[:3] or ["Weiter so. Es sind keine Lücken aufgefallen."]
