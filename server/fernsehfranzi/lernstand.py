"""FernsehFranzi 8.0.54 - Lern-Fortschritt: Sterne je Thema und Wochenbericht für die Eltern.

Eine Runde = 10 Aufgaben eines Themas. Sterne: ab 6 richtig ⭐, ab 8 ⭐⭐, alle 10 ⭐⭐⭐ - es zählt das beste Ergebnis.
Jede Runde wird je Tag gezählt (richtig/gesamt), daraus der Wochenbericht (letzte 7 Tage). Datei: lernstand.json.
Schlüssel eines Themas kommen von der Startseite (z. B. „gs:2:mathe:Einmaleins“), werden aber geprüft und gekürzt.
"""
import re
from datetime import timedelta

from . import daten

RUNDE = 10
TAGE_MAX = 28
THEMEN_MAX = 400
SCHLUESSEL = re.compile(r"[^\x00-\x1f<>\\]{1,80}\Z")


def sterne(richtig, gesamt=RUNDE):
    anteil = richtig / max(1, gesamt)
    return 3 if anteil >= 1 else 2 if anteil >= 0.8 else 1 if anteil >= 0.6 else 0


class Lernstand:
    def __init__(self, pfad):
        self.pfad = pfad
        d = daten.lies_json(pfad, {}) or {}
        self.daten = {"themen": d.get("themen") if isinstance(d.get("themen"), dict) else {},
                      "tage": d.get("tage") if isinstance(d.get("tage"), dict) else {},
                      "kartei": d.get("kartei") if isinstance(d.get("kartei"), dict) else {}}     # 8.0.98

    def speichern(self):
        daten.schreibe_json(self.pfad, self.daten)

    def runde(self, schluessel, name, richtig, gesamt, jetzt):
        schluessel, name = str(schluessel or "").strip(), str(name or "").strip()[:80]
        if not SCHLUESSEL.match(schluessel):
            raise ValueError("Unbekanntes Thema.")
        ganz = lambda x: isinstance(x, int) and not isinstance(x, bool)
        if not ganz(richtig) or not ganz(gesamt) or not 1 <= gesamt <= 50 or not 0 <= richtig <= gesamt:
            raise ValueError("Runde: richtig/gesamt ungültig.")
        t = self.daten["themen"].setdefault(schluessel, {"name": name or schluessel, "sterne": 0, "best": 0, "runden": 0})
        t["name"] = name or t["name"]
        neu_sterne = sterne(richtig, gesamt)
        besser = neu_sterne > t["sterne"]
        t["sterne"], t["best"], t["runden"] = max(t["sterne"], neu_sterne), max(t["best"], richtig), t["runden"] + 1
        t["zuletzt"] = jetzt.date().isoformat()
        tag = self.daten["tage"].setdefault(jetzt.date().isoformat(), {})
        alt = tag.get(schluessel, [0, 0, 0])
        tag[schluessel] = [alt[0] + richtig, alt[1] + gesamt, (alt[2] if len(alt) > 2 else 1) + 1]   # 8.0.65: + Anzahl Runden
        for alt in sorted(self.daten["tage"])[:-TAGE_MAX]:
            del self.daten["tage"][alt]
        if len(self.daten["themen"]) > THEMEN_MAX:                 # sehr unwahrscheinlich - älteste Themen fallen weg
            for k, _ in sorted(self.daten["themen"].items(), key=lambda kv: kv[1].get("zuletzt", ""))[:len(self.daten["themen"]) - THEMEN_MAX]:
                del self.daten["themen"][k]
        self.speichern()
        return {"sterne": neu_sterne, "beste_sterne": t["sterne"], "neu_bester": besser}

    def spiegeln(self, eintraege, jetzt):
        """9.0: Runde des Lernorts in der Sprache von 8.x mitschreiben (Wochenbericht, Tagesaufgaben, Rückweg auf 8.x).
        eintraege: (Schlüssel, Name, richtig, gesamt, zählt als Runde). Schreibt nur einmal; wenige Aufgaben geben höchstens einen Stern."""
        heute = jetzt.date().isoformat()
        tag = self.daten["tage"].setdefault(heute, {})
        for key, name, r, n, zaehlt in eintraege:
            t = self.daten["themen"].setdefault(key, {"name": name[:80], "sterne": 0, "best": 0, "runden": 0})
            t["sterne"], t["best"] = max(t["sterne"], sterne(r, n) if n >= 5 else min(1, sterne(r, n))), max(t["best"], r)
            t["runden"] += int(bool(zaehlt))
            t["zuletzt"] = heute
            alt = tag.get(key, [0, 0, 0])
            tag[key] = [alt[0] + r, alt[1] + n, (alt[2] if len(alt) > 2 else 1) + int(bool(zaehlt))]
        for alt in sorted(self.daten["tage"])[:-TAGE_MAX]:
            del self.daten["tage"][alt]
        for k, _ in sorted(self.daten["themen"].items(), key=lambda kv: kv[1].get("zuletzt", ""))[:max(0, len(self.daten["themen"]) - THEMEN_MAX)]:
            del self.daten["themen"][k]
        self.speichern()

    def kennzahlen(self, jetzt):
        """8.0.65: für die Tagesaufgaben und Lern-Sticker - Runden heute (Lernen / Lesen), insgesamt, Lerntage am Stück, Sterne."""
        heute = self.daten["tage"].get(jetzt.date().isoformat(), {})
        anzahl = lambda v: v[2] if len(v) > 2 else 1
        tage_mit = {t for t, th in self.daten["tage"].items() if any(not k.startswith("lesen:") for k in th)}
        folge, d = 0, jetzt.date()
        if d.isoformat() not in tage_mit:
            d -= timedelta(days=1)
        while d.isoformat() in tage_mit:
            folge += 1
            d -= timedelta(days=1)
        themen = self.daten["themen"]
        return {"lernrunden": sum(anzahl(v) for k, v in heute.items() if not k.startswith("lesen:")),
                "lesen": sum(anzahl(v) for k, v in heute.items() if k.startswith("lesen:")),
                "runden_gesamt": sum(t.get("runden", 0) for k, t in themen.items() if not k.startswith("lesen:")),
                "lesen_gesamt": sum(1 for k, t in themen.items() if k.startswith("lesen:") and t.get("runden", 0)),
                "lerntage_folge": folge, "themen_stern": sum(1 for t in themen.values() if t.get("sterne", 0) >= 1),
                "themen_drei": sum(1 for t in themen.values() if t.get("sterne", 0) >= 3)}

    # 8.0.98: Lernkartei (Englisch) - ein falsches Wort kommt hinein (Fach 0), jedes Richtige rückt ein Fach weiter,
    # nach KARTEI_FAECHER richtigen am Stück ist es gelernt und fällt heraus. Für den Wochenbericht: falsch je Wort.
    KARTEI_FAECHER = 3
    KARTEI_MAX = 200

    def kartei_melden(self, en, de, ok, jetzt, speichern=True):
        en, de = str(en or "").strip()[:40], str(de or "").strip()[:40]
        if not en or not de or not isinstance(ok, bool):
            raise ValueError("Kartei: Wort fehlt.")
        k = self.daten["kartei"]
        e = k.get(en)
        if ok:
            if e is None:
                return {"fach": None}
            e["fach"] += 1
            e["richtig"] = e.get("richtig", 0) + 1
            if e["fach"] >= self.KARTEI_FAECHER:
                e["gelernt"] = jetzt.date().isoformat()
        else:
            e = k.setdefault(en, {"de": de, "fach": 0, "falsch": 0, "richtig": 0})
            e.update(de=de, fach=0, falsch=e.get("falsch", 0) + 1, zuletzt_falsch=jetzt.date().isoformat())
            e.pop("gelernt", None)
        e["zuletzt"] = jetzt.date().isoformat()
        if len(k) > self.KARTEI_MAX:                               # Älteste fallen weg
            for alt, _ in sorted(k.items(), key=lambda kv: kv[1].get("zuletzt", ""))[:len(k) - self.KARTEI_MAX]:
                del k[alt]
        if speichern:
            self.speichern()
        return {"fach": e["fach"]}

    def kartei_liste(self):
        """Wörter zum Wiederholen (noch nicht gelernt), die schwierigsten zuerst."""
        offen = [(en, e) for en, e in self.daten["kartei"].items() if not e.get("gelernt")]
        offen.sort(key=lambda kv: (kv[1].get("fach", 0), -kv[1].get("falsch", 0)))
        return [{"en": en, "de": e["de"], "fach": e.get("fach", 0)} for en, e in offen[:50]]

    def schwierige_woerter(self, jetzt, n=6):
        ab = (jetzt.date() - timedelta(days=6)).isoformat()
        woche = [(en, e) for en, e in self.daten["kartei"].items() if e.get("zuletzt_falsch", "") >= ab]
        woche.sort(key=lambda kv: -kv[1].get("falsch", 0))
        return ["%s (%s)" % (en, e["de"]) for en, e in woche[:n]]

    def sterne_alle(self):
        return {k: t["sterne"] for k, t in self.daten["themen"].items()}

    def woche(self, jetzt):
        """Letzte 7 Tage: je Thema richtig/gesamt, Tage mit Lernen, schwierige Themen (unter 60 %)."""
        ab = (jetzt.date() - timedelta(days=6)).isoformat()
        summe = {}
        tage = 0
        for tag, themen in self.daten["tage"].items():
            if tag < ab:
                continue
            tage += 1
            for k, v in themen.items():
                s = summe.setdefault(k, [0, 0])
                s[0] += v[0]
                s[1] += v[1]
        namen = {k: t.get("name", k) for k, t in self.daten["themen"].items()}
        themen = sorted(({"thema": namen.get(k, k), "richtig": r, "gesamt": g, "sterne": self.daten["themen"].get(k, {}).get("sterne", 0),
                          "englisch": k.startswith("en:")}
                         for k, (r, g) in summe.items()), key=lambda x: -x["gesamt"])
        return {"tage": tage, "aufgaben": sum(t["gesamt"] for t in themen), "richtig": sum(t["richtig"] for t in themen),
                "themen": themen, "schwierig": [t["thema"] for t in themen if t["gesamt"] >= 5 and t["richtig"] / t["gesamt"] < 0.6],
                "woerter_schwer": self.schwierige_woerter(jetzt)}

    def wochen_text(self, jetzt):
        w = self.woche(jetzt)
        if not w["aufgaben"]:
            return "📚 Lernwoche: diese Woche wurde nicht geübt."
        zeilen = ["📚 Lernwoche: %d Aufgaben an %d Tagen, %d %% richtig" % (w["aufgaben"], w["tage"], round(100 * w["richtig"] / w["aufgaben"]))]
        zeilen += ["  %s %s: %d/%d" % ("⭐" * t["sterne"] or "·", t["thema"], t["richtig"], t["gesamt"]) for t in w["themen"][:6]]
        if w["schwierig"]:
            zeilen.append("  Noch schwierig: " + ", ".join(w["schwierig"][:4]))
        englisch = [t for t in w["themen"] if t["thema"] and t.get("englisch")]
        if englisch:
            zeilen.append("  🇬🇧 Englisch: " + ", ".join(t["thema"] for t in englisch[:5]))
        if w.get("woerter_schwer"):
            zeilen.append("  Englische Wörter zum Üben: " + ", ".join(w["woerter_schwer"]))
        return "\n".join(zeilen)
