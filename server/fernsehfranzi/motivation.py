"""FernsehFranzi 8.0.65 - Motivation: Franzis Tagesaufgaben, Schatztruhe der Woche, frühere Erinnerungen, Lern-Sticker.

Tagesaufgaben: jeden Tag bis zu drei kleine Aufgaben (immer eine Lernrunde, dazu z. B. Lesen, Mein-Tag-Liste, Ranzen packen,
Franzi versorgen). Erledigt wird nichts von Hand - der Server liest den Stand aus Lernstand, Mein Tag und Franzi. Jede erledigte
Aufgabe: 1 Stern; alle geschafft: Serie 🔥 wächst. Ranzen bis 18 Uhr gepackt: ein Extra-Stern (Franzi erinnert um 17 Uhr).
Schatztruhe der Woche: Punkte (Lernrunde 2, Lesetext 2, erledigte Tagesaufgabe 1) bis zum Wochenziel der Eltern; am Sonntag
geht sie auf und bringt die eingestellte Bonuszeit (8.0.84: dazu Sterne, Überraschung für Franzi, eigene Belohnung; Serien-Belohnung
alle N Tage). Einstellung „motivation“: siehe VORGABE - ab Werk aus.
Datei: motivation.json. Alles hier ist reine Logik (Kontext kommt vom Hub, siehe kern.motivation_takt).
"""
from datetime import timedelta

from . import daten

VORGABE = {"aktiv": False, "ziel": 20, "belohnung_min": 30,
           # 8.0.84: mehr in die Truhe - Sterne, Überraschung für Franzi, eigene Belohnung der Eltern; Belohnung für Serien
           "belohnung_sterne": 0, "belohnung_geschenk": False, "belohnung_text": "",
           "serie_tage": 0, "serie_sterne": 3, "serie_min": 0}
SERIE_WAHL = (0, 3, 5, 7, 14)                # alle N Tage am Stück eine Serien-Belohnung (0 = aus)
TEXT_MAX = 60
AUFGABEN = {   # id: (Text am TV, Symbol, Bedingung im Kontext, Punkte für die Truhe)
    "lernen": ("Eine Lernrunde spielen", "🎓", "lernrunden", 1),
    "lernen2": ("Zwei Lernrunden spielen", "🎓", "lernrunden2", 1),
    "lesen": ("Einen Text lesen (Lesen & verstehen)", "📖", "lesen", 1),
    "liste": ("Eine Liste in „Mein Tag“ schaffen", "📋", "liste", 1),
    "ranzen": ("Den Ranzen packen", "🎒", "ranzen", 1),
    "franzi": ("Franzi füttern oder waschen", "🐾", "franzi", 1),
}
PUNKTE = {"lernrunde": 2, "lesen": 2}
RANZEN_BIS = 18              # vor 18 Uhr gepackt: Extra-Stern
ERINNERN = {"ranzen": 17, "lernen": 16, "lernen2": 16}   # Franzi erinnert, wenn bis dahin nicht erledigt
# Lern-Sticker (zeigen, wie fleißig gelernt wurde) - id, Name, Symbol, Bedingung
STICKER = [("lern-1", "Erste Lernrunde", "🎓", "Die erste Runde in den Lernspielen"),
           ("lern-10", "Fleißige Biene", "🐝", "10 Lernrunden"),
           ("lern-50", "Lern-Profi", "🧠", "50 Lernrunden"),
           ("lern-100", "Lern-Meisterin", "🏅", "100 Lernrunden"),
           ("lesen-1", "Leseratte", "📖", "Den ersten Text gelesen"),
           ("lesen-5", "Bücherwurm", "🐛", "5 Texte gelesen und verstanden"),
           ("lern-3tage", "Drei Tage am Stück", "🔥", "3 Tage hintereinander gelernt"),
           ("lern-7tage", "Eine ganze Lernwoche", "💪", "7 Tage hintereinander gelernt"),
           ("sterne-10", "Sterne-Sammlerin", "🌟", "In 10 Themen mindestens einen Stern"),
           ("drei-sterne-5", "Dreifach-Stern", "⭐", "5 Themen mit ⭐⭐⭐"),
           ("truhe-1", "Schatzsucherin", "🧰", "Die erste Schatztruhe der Woche geöffnet")]


def einstellungen(roh):
    e = dict(VORGABE, **{k: v for k, v in (roh or {}).items() if k in VORGABE})
    return e


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - set(VORGABE):
        raise ValueError("Tagesaufgaben: unbekannte Felder.")
    e = einstellungen(roh)
    ganz = lambda x: isinstance(x, int) and not isinstance(x, bool)
    if not isinstance(e["aktiv"], bool) or not ganz(e["ziel"]) or not 5 <= e["ziel"] <= 200 or not ganz(e["belohnung_min"]) \
            or not 0 <= e["belohnung_min"] <= 240:
        raise ValueError("Tagesaufgaben: Ziel 5 bis 200 Punkte, Belohnung 0 bis 240 Minuten.")
    if not ganz(e["belohnung_sterne"]) or not 0 <= e["belohnung_sterne"] <= 50 or not isinstance(e["belohnung_geschenk"], bool):
        raise ValueError("Schatztruhe: 0 bis 50 Sterne, Überraschung für Franzi an oder aus.")
    if not isinstance(e["belohnung_text"], str) or len(e["belohnung_text"].strip()) > TEXT_MAX:
        raise ValueError("Eigene Belohnung: höchstens %d Zeichen." % TEXT_MAX)
    if e["serie_tage"] not in SERIE_WAHL or isinstance(e["serie_tage"], bool) or not ganz(e["serie_sterne"]) \
            or not 0 <= e["serie_sterne"] <= 20 or not ganz(e["serie_min"]) or not 0 <= e["serie_min"] <= 60:
        raise ValueError("Serien-Belohnung: alle 3, 5, 7 oder 14 Tage; 0 bis 20 Sterne, 0 bis 60 Minuten.")
    e["belohnung_text"] = e["belohnung_text"].strip()
    return e


def truhen_inhalt(einst, franzi_an=True):
    """8.0.84: Was in der Truhe steckt - als kurze Texte für Fernseher und Eltern."""
    teile = []
    if einst["belohnung_min"]:
        teile.append("%d Minuten Bonuszeit" % einst["belohnung_min"])
    if einst["belohnung_sterne"]:
        teile.append("%d %s" % (einst["belohnung_sterne"], "Stern" if einst["belohnung_sterne"] == 1 else "Sterne"))
    if einst["belohnung_geschenk"] and franzi_an:
        teile.append("eine Überraschung für Franzi")
    if einst["belohnung_text"]:
        teile.append(einst["belohnung_text"])
    return teile


def serie_belohnt(einst, serie):
    """8.0.84: Bringt diese Serie (Tage am Stück) eine Belohnung? Alle `serie_tage` Tage einmal."""
    return bool(einst["serie_tage"]) and serie > 0 and serie % einst["serie_tage"] == 0 and \
        bool(einst["serie_sterne"] or einst["serie_min"])


def woche_von(tag):
    j, w, _ = tag.isocalendar()
    return "%d-W%02d" % (j, w)


class Motivation:
    def __init__(self, pfad):
        self.pfad = pfad
        self.z = daten.lies_json(pfad, {}) or {}

    def speichern(self):
        daten.schreibe_json(self.pfad, self.z)

    def aufgaben_fuer(self, tag, moeglich):
        """Bis zu drei Aufgaben für den Tag (immer „lernen“, falls möglich) - aus dem Datum berechnet, kein Zufall."""
        if self.z.get("tag") == tag.isoformat() and self.z.get("aufgaben"):
            return self.z["aufgaben"]
        rest = [a for a in ("lesen", "liste", "ranzen", "franzi", "lernen2") if a in moeglich]
        n = tag.toordinal()
        auswahl = (["lernen"] if "lernen" in moeglich else [])
        while rest and len(auswahl) < 3:
            auswahl.append(rest.pop(n % len(rest)))
        # ein neuer Tag: Serie prüfen (gestern alles geschafft?)
        gestern = (tag - timedelta(days=1)).isoformat()
        if self.z.get("serie_tag") not in (gestern, tag.isoformat()):   # gestern nicht alles geschafft: Serie beginnt neu
            self.z["serie"] = 0
        self.z.update({"tag": tag.isoformat(), "aufgaben": auswahl, "erledigt": {}, "erinnert": []})
        return auswahl

    def takt(self, einst, ctx, jetzt):
        """ctx: lernrunden, lesen (Anzahl heute), liste (bool), ranzen (True/False/None = heute kein Ranzen), franzi (bool, None = aus),
        runden_gesamt, lesen_gesamt, lerntage_folge, themen_stern, themen_drei. Rückgabe: Liste von Ereignissen für den Hub."""
        if not einst["aktiv"]:
            return []
        tag = jetzt.date()
        moeglich = {"lernen", "lernen2"} | ({"lesen"} if ctx.get("lesen") is not None else set()) \
            | ({"liste"} if ctx.get("liste") is not None else set()) | ({"ranzen"} if ctx.get("ranzen") is not None else set()) \
            | ({"franzi"} if ctx.get("franzi") is not None else set())
        aufgaben = self.aufgaben_fuer(tag, moeglich)
        bedingung = {"lernrunden": (ctx.get("lernrunden") or 0) >= 1, "lernrunden2": (ctx.get("lernrunden") or 0) >= 2,
                     "lesen": (ctx.get("lesen") or 0) >= 1, "liste": bool(ctx.get("liste")), "ranzen": bool(ctx.get("ranzen")),
                     "franzi": bool(ctx.get("franzi"))}
        ereignisse = []
        woche = self.z.setdefault("woche", {})
        if woche.get("woche") != woche_von(tag):
            woche.clear()
            woche.update({"woche": woche_von(tag), "punkte": 0, "offen": False, "gezaehlt": {}})
        # Punkte für Lernrunden/Lesen (zählt jede Runde, auch ohne Aufgabe) - Stand je Tag merken, nur Zuwachs zählt
        gez = woche.setdefault("gezaehlt", {}).setdefault(tag.isoformat(), {"lernrunde": 0, "lesen": 0})
        for art, n in (("lernrunde", ctx.get("lernrunden") or 0), ("lesen", ctx.get("lesen") or 0)):
            if n > gez[art]:
                woche["punkte"] += (n - gez[art]) * PUNKTE[art]
                gez[art] = n
        for a in aufgaben:
            if a not in self.z["erledigt"] and bedingung[AUFGABEN[a][2]]:
                self.z["erledigt"][a] = jetzt.strftime("%H:%M")
                woche["punkte"] += AUFGABEN[a][3]
                extra = a == "ranzen" and jetzt.hour < RANZEN_BIS
                ereignisse.append(("erledigt", a, 2 if extra else 1))
        if aufgaben and len(self.z["erledigt"]) == len(aufgaben) and self.z.get("serie_tag") != tag.isoformat():
            self.z["serie"] = int(self.z.get("serie") or 0) + 1
            self.z["serie_tag"] = tag.isoformat()
            ereignisse.append(("alle", self.z["serie"], 0))
        for a in aufgaben:                                            # frühere Erinnerung durch Franzi
            stunde = ERINNERN.get(a)
            if stunde is not None and a not in self.z["erledigt"] and jetzt.hour >= stunde and a not in self.z["erinnert"]:
                self.z["erinnert"].append(a)
                ereignisse.append(("erinnern", a, 0))
        if woche["punkte"] >= einst["ziel"] and not woche.get("offen"):
            if not woche.get("bereit"):
                woche["bereit"] = True
                ereignisse.append(("truhe_bereit", woche["punkte"], 0))
            if tag.weekday() == 6 and jetzt.hour >= 9:
                woche["offen"] = True
                ereignisse.append(("truhe_offen", einst["belohnung_min"], 0))
        ereignisse += [("sticker", s, 0) for s in self.lern_sticker(ctx)]
        if ereignisse:
            self.speichern()
        return ereignisse

    def lern_sticker(self, ctx):
        bed = {"lern-1": ctx.get("runden_gesamt", 0) >= 1, "lern-10": ctx.get("runden_gesamt", 0) >= 10,
               "lern-50": ctx.get("runden_gesamt", 0) >= 50, "lern-100": ctx.get("runden_gesamt", 0) >= 100,
               "lesen-1": ctx.get("lesen_gesamt", 0) >= 1, "lesen-5": ctx.get("lesen_gesamt", 0) >= 5,
               "lern-3tage": ctx.get("lerntage_folge", 0) >= 3, "lern-7tage": ctx.get("lerntage_folge", 0) >= 7,
               "sterne-10": ctx.get("themen_stern", 0) >= 10, "drei-sterne-5": ctx.get("themen_drei", 0) >= 5,
               "truhe-1": bool((self.z.get("woche") or {}).get("offen")) or bool(self.z.get("truhen"))}
        schon = set(self.z.get("sticker") or [])
        neu = [s for s, ok in bed.items() if ok and s not in schon]
        if neu:
            self.z["sticker"] = sorted(schon | set(neu))
        return neu

    def fuer_tv(self, einst, jetzt):
        w = self.z.get("woche") or {}
        heute = self.z.get("tag") == jetzt.date().isoformat()
        return {"aktiv": einst["aktiv"], "serie": int(self.z.get("serie") or 0),
                "aufgaben": [{"id": a, "text": AUFGABEN[a][0], "symbol": AUFGABEN[a][1], "erledigt": (self.z.get("erledigt") or {}).get(a)}
                             for a in (self.z.get("aufgaben") or []) if heute],
                "truhe": {"punkte": int(w.get("punkte") or 0), "ziel": einst["ziel"], "belohnung_min": einst["belohnung_min"],
                          "bereit": bool(w.get("bereit")), "offen": bool(w.get("offen")),
                          "inhalt": truhen_inhalt(einst, einst.get("_franzi", True))},                        # 8.0.84
                "serie_ziel": einst["serie_tage"] if einst["serie_tage"] and (einst["serie_sterne"] or einst["serie_min"]) else 0}
