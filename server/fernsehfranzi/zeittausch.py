"""9.3: Diamanten gegen Zeit tauschen - ein Regal im gemeinsamen Shop, das die Eltern aufmachen.

Je Person (einstellungen["zeittausch"]): {"an": False, "minuten": 15, "preis": 5, "max_tag": 30, "arten": ["gaming", "multimedia"]}.
Der Tausch hebt nur die Zeitgrenze: Sperrzeiten und Nachtruhe bleiben, wie sie sind. Wie viel heute schon getauscht wurde, steht im
Zeitkonto (zustand["tausch"] = {"tag", "min"}), damit Zeit und Zähler in einer Datei zusammen gespeichert werden."""
import copy
import logging

from . import zeitkonto

log = logging.getLogger("fernsehfranzi")
QUELLE = "tausch"
VORGABE = {"an": False, "minuten": 15, "preis": 5, "max_tag": 30, "arten": ["gaming", "multimedia"]}
GRENZEN = {"minuten": (5, 60), "preis": (1, 50), "max_tag": (5, 180)}
ARTEN = {"gaming": ("🎮", "Spielzeit"), "multimedia": ("🎬", "Filmzeit"), "internet": ("🌐", "Internetzeit"), "bildschirm": ("📺", "Fernsehzeit")}


def einstellungen(roh):
    roh = roh if isinstance(roh, dict) else {}
    try:
        return pruefe({k: roh[k] for k in VORGABE if k in roh})
    except ValueError:
        return copy.deepcopy(VORGABE)


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - set(VORGABE):
        raise ValueError("Diamanten gegen Zeit: unbekannte Angabe.")
    e = dict(copy.deepcopy(VORGABE), **roh)
    if not isinstance(e["an"], bool):
        raise ValueError("Diamanten gegen Zeit: an oder aus.")
    for k, (a, b) in GRENZEN.items():
        if not isinstance(e[k], int) or isinstance(e[k], bool) or not a <= e[k] <= b:
            raise ValueError("Diamanten gegen Zeit: %s von %d bis %d." % ({"minuten": "Minuten", "preis": "Preis", "max_tag": "Höchstens am Tag"}[k], a, b))
    if not isinstance(e["arten"], list) or any(a not in ARTEN for a in e["arten"]):
        raise ValueError("Diamanten gegen Zeit: Diese Zeit gibt es nicht.")
    e["arten"] = [a for a in ARTEN if a in e["arten"]]
    return e


class Zeittausch:
    def __init__(self, hub):
        self.hub = hub

    def e(self):
        return einstellungen(self.hub.einstellungen.get("zeittausch"))

    def an(self):
        h, e = self.hub, self.e()
        return e["an"] and bool(e["arten"]) and h.diamanten is not None and bool(h.diamanten.erlaubt())

    def heute(self, jetzt):
        t = self.hub.konto.zustand.get("tausch") or {}
        return t.get("min", 0) if t.get("tag") == jetzt.date().isoformat() else 0

    def _nein(self, jetzt):
        """Warum es gerade nicht geht (Satz für das Kind) oder ""."""
        h, e = self.hub, self.e()
        if h.konto._tag(jetzt)["ohne_limit"]:
            return "Heute hast du gar keine Grenze. Heb dir deine Diamanten auf!"
        sperre = h._sperre_info(jetzt) or {}
        if sperre.get("jetzt"):
            return "Gerade ist %s. Danach kannst du wieder tauschen." % sperre.get("name", "Sperrzeit")
        if self.heute(jetzt) + e["minuten"] > e["max_tag"]:
            return "Für heute hast du genug getauscht. Morgen geht es wieder!"
        return ""

    def karten(self):
        e, jetzt = self.e(), self.hub.uhr()
        nein = self._nein(jetzt)
        return [{"art": "zeit", "id": a, "name": "%d Minuten %s" % (e["minuten"], ARTEN[a][1]), "symbol": ARTEN[a][0], "preis": e["preis"], "nein": nein,
                 "unter": "heute noch %d Minuten möglich" % max(0, e["max_tag"] - self.heute(jetzt))} for a in e["arten"]]

    def tauschen(self, art, preis, anfrage=None):
        h, jetzt = self.hub, self.hub.uhr()
        with h.lock:
            e = self.e()
            if not self.an() or art not in e["arten"]:
                raise ValueError("Das kannst du gerade nicht tauschen.")
            schluessel = h.kauf_schluessel(QUELLE, anfrage)
            if h.diamanten.finde(schluessel):
                return self.karten()
            nein = self._nein(jetzt)
            if nein:
                raise ValueError(nein)
            if preis != e["preis"]:
                raise ValueError("Der Preis hat sich geändert: Es kostet jetzt %d 💎." % e["preis"])
            name = "%d Minuten %s" % (e["minuten"], ARTEN[art][1])

            def liefern():
                vorher = copy.deepcopy(h.konto.zustand)
                try:
                    h.konto.bonus_frei(jetzt, e["minuten"], "💎 Diamanten getauscht", topf=art)
                    h.konto.zustand["tausch"] = {"tag": jetzt.date().isoformat(), "min": self.heute(jetzt) + e["minuten"]}
                    h.kauf_merken(h.konto.zustand, schluessel)
                    h.speichere_konto()
                except OSError:
                    h.konto.zustand.clear()
                    h.konto.zustand.update(vorher)
                    raise
                return True
            h.diamanten_bezahlen(e["preis"], "%s %s" % (ARTEN[art][0], name), QUELLE, schluessel, liefern)
        log.info("Diamanten getauscht: %d gegen %s.", e["preis"], name)
        return self.karten()


assert set(ARTEN) == set(zeitkonto.KIND_TOEPFE)
