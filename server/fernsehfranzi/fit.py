"""9.3: Fit mit Franzi - Bewegungskurse und der Regenbogen-Teller. Gehört der Person (fit.json).

Kurse: fünf Übungen, die Franzi vormacht; neue Kurse kommen mit den Trainingstagen dazu. Regenbogen-Teller: antippen, welches Obst und Gemüse es heute gab;
wer in einer Woche alle fünf Farben schafft, hat einen Regenbogen. Bewusst ohne Kalorien, Gewicht und Verbote - gezählt wird nur, was da war."""
import logging
from datetime import timedelta

from . import daten

log = logging.getLogger("fernsehfranzi.fit")
DATEI = "fit.json"
# Kurs -> (Zeichen, Name, ab wie vielen Trainingstagen). Die Übungen stehen in web/js/spiele/fit-daten.js.
KURSE = {"munter": ("🌞", "Munter werden", 0), "tiere": ("🐸", "Tier-Parade", 0), "ruhe": ("🌙", "Ruhig werden", 1), "bass": ("🎸", "Bass-Tanz", 2), "zirkus": ("🎪", "Zirkusschule", 4), "ritter": ("🏰", "Ritterprüfung", 7),
         "weltraum": ("🚀", "Raumfahrt-Training", 10), "dschungel": ("🦁", "Dschungel-Lauf", 14), "piraten": ("⛵", "Piraten an Deck", 19), "meister": ("🏆", "Franzis Meisterkurs", 25)}
FARBEN = {"rot": ("apfel", "erdbeere", "kirsche", "tomate", "melone", "paprika"), "gelb": ("karotte", "banane", "mais", "orange", "pfirsich", "kuerbis"),
          "gruen": ("gurke", "brokkoli", "salat", "erbsen", "kiwi", "birne"), "blau": ("trauben", "blaubeeren", "pflaume", "aubergine", "rotkohl", "brombeere"),
          "weiss": ("kartoffel", "blumenkohl", "pilz", "zwiebel", "knoblauch", "nuss")}
SPEISEN = {s: f for f, liste in FARBEN.items() for s in liste}
KURS_DIAMANTEN, REGENBOGEN_DIAMANTEN = 2, 3
AUFHEBEN = 120                           # Tage


def _montag(tag):
    return tag - timedelta(days=tag.weekday())


class Fit:
    def __init__(self, hub):
        self.hub = hub

    def _lies(self):
        d = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        d = d if isinstance(d, dict) else {}
        for feld, leer in (("tage", {}), ("trainingstage", 0), ("kurse", {}), ("teller", {}), ("probiert", []), ("regenbogen", [])):
            if not isinstance(d.get(feld), type(leer)):
                d[feld] = leer
        return d

    def _schreibe(self, d):
        ab = (self.hub.uhr().date() - timedelta(days=AUFHEBEN)).isoformat()
        for feld in ("tage", "teller"):
            d[feld] = {t: v for t, v in d[feld].items() if t >= ab}
        daten.schreibe_json(self.hub._pfad(DATEI), d)

    @staticmethod
    def _woche(d, heute):
        """{Farbe: [Speisen]} dieser Woche"""
        m = _montag(heute)
        gegessen = [s for i in range(7) for s in d["teller"].get((m + timedelta(days=i)).isoformat(), []) if s in SPEISEN]
        return {f: [s for s in liste if s in gegessen] for f, liste in FARBEN.items()}

    def stand(self):
        d, heute = self._lies(), self.hub.uhr().date()
        n, m = d["trainingstage"], _montag(heute)
        return {"kurse": [{"id": k, "zeichen": z, "name": name, "ab": ab, "frei": n >= ab, "oft": d["kurse"].get(k, 0)} for k, (z, name, ab) in KURSE.items()],
                "trainingstage": n, "heute": d["tage"].get(heute.isoformat(), []),
                "woche": [bool(d["tage"].get((m + timedelta(days=i)).isoformat())) for i in range(7)], "wochentag": heute.weekday(),
                "teller": d["teller"].get(heute.isoformat(), []), "farben": self._woche(d, heute), "speisen": {f: list(v) for f, v in FARBEN.items()},
                "probiert": [s for s in d["probiert"] if s in SPEISEN], "regenbogen": len(d["regenbogen"]), "regenbogen_woche": m.isoformat() in d["regenbogen"]}

    def geschafft(self, kurs):
        """Ein Kurs ist zu Ende geturnt. Diamanten gibt es für den ersten am Tag."""
        heute = self.hub.uhr().date().isoformat()
        with self.hub.lock:
            d = self._lies()
            if kurs not in KURSE or d["trainingstage"] < KURSE[kurs][2]:
                raise ValueError("Diesen Kurs gibt es noch nicht.")
            erster = not d["tage"].get(heute)
            if erster:
                d["trainingstage"] += 1
            d["tage"].setdefault(heute, []).append(kurs)
            d["tage"][heute] = d["tage"][heute][-20:]
            d["kurse"][kurs] = d["kurse"].get(kurs, 0) + 1
            self._schreibe(d)
            n = d["trainingstage"]
        dia = KURS_DIAMANTEN if erster and self.hub.diamanten_geben(KURS_DIAMANTEN, "Fit mit Franzi: %s" % KURSE[kurs][1], "franzi", "fit:" + heute) else 0
        self.hub.familie.erfolg("fit", n)
        frei = [KURSE[k][1] for k in KURSE if erster and KURSE[k][2] == n]
        return dict(self.stand(), ok=True, diamanten=dia, neuer_kurs=frei[0] if frei else "", neu=self.hub.abenteuer.aus_erfolg("fit"))

    def essen(self, speise):
        """Etwas auf den Teller von heute legen oder wieder herunternehmen"""
        if speise not in SPEISEN:
            raise ValueError("Das kennt Franzi nicht.")
        heute = self.hub.uhr().date()
        with self.hub.lock:
            d = self._lies()
            teller = d["teller"].setdefault(heute.isoformat(), [])
            zum_ersten_mal = False
            if speise in teller:
                teller.remove(speise)
            else:
                teller.append(speise)
                zum_ersten_mal = speise not in d["probiert"]
                if zum_ersten_mal:
                    d["probiert"].append(speise)
            m = _montag(heute).isoformat()
            voll = all(self._woche(d, heute).values()) and m not in d["regenbogen"]
            if voll:
                d["regenbogen"].append(m)
            self._schreibe(d)
        neu, dia = [], 0
        if zum_ersten_mal:
            self.hub.familie.erfolg("probiert", len(d["probiert"]))
            neu += self.hub.abenteuer.aus_erfolg("probiert")
        if voll:
            dia = REGENBOGEN_DIAMANTEN if self.hub.diamanten_geben(REGENBOGEN_DIAMANTEN, "Regenbogen-Teller: alle fünf Farben", "franzi", "regenbogen:" + m) else 0
            self.hub.familie.erfolg("regenbogen", len(d["regenbogen"]))
            neu += self.hub.abenteuer.aus_erfolg("regenbogen")
        return dict(self.stand(), ok=True, erstes_mal=zum_ersten_mal, voll=voll, diamanten=dia, neu=neu)
