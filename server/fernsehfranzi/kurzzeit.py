"""9.3: Timer für zwischendurch („Pizza in 12 Minuten“) - gehört dem Gerät, nicht der Person, und gilt auf jeder Seite.

Gestellt wird er in der Glocken-Leiste (Info-Taste, überall erreichbar) oder mit der Stimme. Höchstens drei laufen zugleich. Der Fernseher zählt selbst
(``ende`` in Millisekunden steht im Status) und klingelt; läuft gerade ein Retro-Spiel, klingelt der Server und blendet den Satz im Spiel ein.
Ablage ``kurzzeit.json`` = {"liste": [{"nr", "name", "symbol", "dauer_s", "ende"}], "nr"}: Ein Neustart verliert keinen Timer."""
import logging
import re

from . import daten

log = logging.getLogger("fernsehfranzi.kurzzeit")
DATEI = "kurzzeit.json"
HOECHSTENS, MINUTEN_MAX = 3, 180
KLINGELT_S = 10 * 60                     # so lange nach dem Ende bleibt ein vergessener Timer stehen
WOFUER = {"timer": ("Timer", "⏰"), "pizza": ("Pizza", "🍕"), "kuchen": ("Kuchen", "🧁"), "tee": ("Tee", "🍵"), "lesen": ("Lesen", "📖"), "ueben": ("Üben", "🎸"), "aufraeumen": ("Aufräumen", "🧸"), "pause": ("Pause", "💤")}
ZAHLEN = {"eine": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "zwölf": 12, "fünfzehn": 15,
          "zwanzig": 20, "fünfundzwanzig": 25, "dreißig": 30, "vierzig": 40, "fünfundvierzig": 45, "sechzig": 60}
_SATZ = re.compile(r"(?:stell(?:e)? (?:einen |den )?)?(timer|pizza|kuchen|tee)(?: auf)? ([a-zäöüß]+) minuten?\Z")
AUS = ("timer aus", "timer stopp", "stopp den timer")
WIE_LANGE = ("wie lange läuft der timer", "wie lange noch pizza")


def saetze():
    return ["%s %s %s" % (w, z, "minute" if n == 1 else "minuten") for w in ("timer", "pizza") for z, n in ZAHLEN.items()] + list(AUS + WIE_LANGE)


def deuten(text):
    """Gesprochenes -> {"art": "start", "wofuer", "minuten"} | {"art": "aus"} | {"art": "wie_lange"} | None"""
    if text in AUS:
        return {"art": "aus"}
    if text in WIE_LANGE:
        return {"art": "wie_lange"}
    m = _SATZ.match(text or "")
    n = ZAHLEN.get(m.group(2)) if m else None
    return {"art": "start", "wofuer": m.group(1), "minuten": n} if n else None


def dauer_text(s):
    s = max(0, int(s))
    if s < 60:
        return "%d %s" % (s, "Sekunde" if s == 1 else "Sekunden")
    n = round(s / 60)
    return "%d %s" % (n, "Minute" if n == 1 else "Minuten")


class Kurzzeit:
    def __init__(self, hub):
        self.hub = hub
        d = daten.lies_json(hub._pfad(DATEI), {}) or {}
        self.liste = [t for t in (d.get("liste") if isinstance(d, dict) else None) or [] if self._gueltig(t)][:HOECHSTENS]
        self.nr = max([0] + [t["nr"] for t in self.liste])
        self._gerufen = {}                   # nr -> wie oft schon in ein Retro-Spiel gerufen

    @staticmethod
    def _gueltig(t):
        return isinstance(t, dict) and all(isinstance(t.get(k), int) and not isinstance(t.get(k), bool) for k in ("nr", "ende", "dauer_s")) and isinstance(t.get("name"), str) and isinstance(t.get("symbol"), str)

    def _jetzt(self):
        return int(self.hub.uhr().timestamp() * 1000)

    def _sichern(self):
        daten.schreibe_json(self.hub._pfad(DATEI), {"liste": self.liste})

    def stand(self):
        return {"liste": [dict(t) for t in self.liste]}

    def aendern(self, d):
        aktion = d.get("aktion")
        with self.hub.lock:
            if aktion == "start":
                return self._start(d.get("wofuer"), d.get("minuten"))
            t = next((x for x in self.liste if x["nr"] == d.get("nr")), None)
            if not t:
                return self.stand()                                              # schon weg - nichts zu tun
            if aktion == "stopp":
                self.liste.remove(t)
            elif aktion == "plus":
                m = self._minuten(d.get("minuten"))
                t["ende"] = max(t["ende"], self._jetzt()) + m * 60000
                t["dauer_s"] += m * 60
                self._gerufen.pop(t["nr"], None)
            else:
                raise ValueError("Der Timer kennt das nicht.")
            self._sichern()
            return self.stand()

    @staticmethod
    def _minuten(m):
        if isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= MINUTEN_MAX:
            raise ValueError("Ein Timer geht von 1 bis %d Minuten." % MINUTEN_MAX)
        return m

    def _start(self, wofuer, minuten):
        m = self._minuten(minuten)
        name, symbol = WOFUER.get(wofuer if isinstance(wofuer, str) else "timer", WOFUER["timer"])
        if len(self.liste) >= HOECHSTENS:
            raise ValueError("Es laufen schon drei Timer. Stopp erst einen.")
        self.nr += 1
        self.liste.append({"nr": self.nr, "name": name, "symbol": symbol, "dauer_s": m * 60, "ende": self._jetzt() + m * 60000})
        self.liste.sort(key=lambda t: t["ende"])
        self._sichern()
        return self.stand()

    def sprechen(self, was):
        """Antwort auf einen gesprochenen Satz"""
        with self.hub.lock:
            if was["art"] == "start":
                try:
                    self._start(was["wofuer"], was["minuten"])
                except ValueError as fehler:
                    return str(fehler)
                name = WOFUER[was["wofuer"]][0]
                return "Alles klar! %s klingelt in %s." % ("Der Timer" if name == "Timer" else "Ich passe auf. %s" % name, dauer_text(was["minuten"] * 60))
            if not self.liste:
                return "Gerade läuft kein Timer."
            if was["art"] == "aus":
                t = self.liste.pop(0)
                self._sichern()
                return "%s ist aus." % ("Der Timer" if t["name"] == "Timer" else "Der Timer für %s" % t["name"])
            return " ".join("%s: noch %s." % (t["name"], dauer_text((t["ende"] - self._jetzt()) / 1000)) for t in self.liste)

    def takt(self, im_spiel):
        """alle 5 s: Vergessene aufräumen; in RetroPie sieht niemand den Fernseher-Ton, dort klingelt der Server"""
        jetzt = self._jetzt()
        with self.hub.lock:
            weg = [t for t in self.liste if jetzt - t["ende"] > KLINGELT_S * 1000 or t["ende"] - jetzt > MINUTEN_MAX * 60000 * 4]
            if weg:
                self.liste = [t for t in self.liste if t not in weg]
                self._sichern()
            rufen = [t for t in self.liste if t["ende"] <= jetzt and self._gerufen.get(t["nr"], 0) < 6] if im_spiel else []
            for t in rufen:
                self._gerufen[t["nr"]] = self._gerufen.get(t["nr"], 0) + 1
        for t in rufen:
            self.hub.system.gong()
            self.hub.system.retroarch("SHOW_MSG Timer: %s ist fertig!" % t["name"])
