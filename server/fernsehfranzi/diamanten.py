"""FernsehFranzi 9 - Diamanten-Konto einer Person: Buchungen mit Zeit, Betrag, Grund und Quelle.

Datei ``diamanten.json`` (im Ordner der Person):

    {"schema": 1, "vortrag": 12, "verdient": 40, "sammeltage": 9, "tage": {"JJJJ-MM-TT": 3}, "zuletzt": "…", "naechste": 8, "bis": "",
     "buchungen": [{"nr": 7, "zeit": "…", "betrag": 2, "grund": "…", "quelle": "meintag", "art": "verdienst", "schluessel": "…"}],
     "reserviert": [{"schluessel": "…", "zeit": "…", "betrag": 5, "grund": "…", "quelle": "shop"}]}

Regeln:
- Stand = Vortrag + Summe der Buchungen, nie unter 0. Was aus der Liste fällt (Alter, Länge), geht in den Vortrag über.
- Ein Schlüssel bucht nur einmal. Wiederholte Anfragen, ein zweiter Druck und ein Neustart zwischendurch ändern nichts.
- Jede Änderung ist erst gültig, wenn sie auf der Platte steht. Geht das Schreiben nicht, bleibt alles beim Alten (SpeicherFehler).
- Reservieren hält Diamanten zurück, bis die Ware sicher da ist (``abbuchen``) oder nicht kommt (``freigeben``).
- Das Konto hängt weder an Franzi noch an Mein Tag. ``meintag.json`` bekommt nur einen Spiegel im Format von 8.x (``spiegeln``):
  So stimmt der Stand auch nach einem Rückweg. Was 8.x danach bucht, holt ``abgleichen`` beim nächsten Start nach.
"""
import collections
import copy
import logging
from datetime import timedelta

from . import daten

log = logging.getLogger("fernsehfranzi.diamanten")

DATEI = "diamanten.json"
SCHEMA = 1
LISTE_TAGE, LISTE_MAX = 60, 500
TAGE_MAX = 21
BETRAG_MAX = 10_000
GRUND_MAX, SCHLUESSEL_MAX = 120, 120
ZURUECK_81 = "Zurück für "                   # so beginnt in 8.x eine Erstattung im Protokoll (zählt nicht für das Level)
KEINE = "In diesem Profil gibt es keine Diamanten."


class SpeicherFehler(ValueError):
    """Die Buchung ließ sich nicht speichern und gilt deshalb nicht."""

    def __init__(self):
        super().__init__("Das Gerät kann gerade nichts speichern. Deine Diamanten sind unverändert.")


class ZuWenig(ValueError):
    def __init__(self, preis, stand):
        super().__init__("Dafür brauchst du %d %s – du hast %d." % (preis, "Diamant" if preis == 1 else "Diamanten", stand))


def _leer():
    return {"schema": SCHEMA, "vortrag": 0, "verdient": 0, "sammeltage": 0, "tage": {}, "zuletzt": "", "naechste": 1, "bis": "",
            "buchungen": [], "reserviert": []}


def _ganz(wert):
    return isinstance(wert, int) and not isinstance(wert, bool)


def _gueltig(d):
    if not isinstance(d, dict) or not _ganz(d.get("schema")) or any(
            not _ganz(d.get(k)) for k in ("vortrag", "verdient", "sammeltage", "naechste")) or not isinstance(d.get("tage"), dict):
        return False
    return all(isinstance(d.get(feld), list) and all(
        isinstance(b, dict) and _ganz(b.get("betrag")) and isinstance(b.get("zeit"), str) and isinstance(b.get("grund"), str)
        and isinstance(b.get("schluessel"), str) for b in d[feld]) for feld in ("buchungen", "reserviert")) \
        and all(_ganz(b.get("nr")) for b in d["buchungen"])


class Konto:
    """``erlaubt``: liefert False, wenn diese Person keine Diamanten hat (Schutzstufe erwachsen)."""

    def __init__(self, pfad, erlaubt=lambda: True):
        self.pfad, self.erlaubt = pfad, erlaubt
        roh = daten.lies_json(pfad)
        self.neu = roh is None                            # noch nie gespeichert (oder beschädigt): übernehmen aus Mein Tag
        if roh is not None and isinstance(roh, dict) and _ganz(roh.get("schema")) and roh["schema"] > SCHEMA:
            raise ValueError("%s stammt von einer neueren Version." % DATEI)
        if roh is not None and not _gueltig(roh):
            log.error("%s ist unvollständig - der Stand kommt aus dem Spiegel in Mein Tag.", pfad)
            self.neu = True
        self.d = _leer() if self.neu else dict(_leer(), **roh)

    # ------------------------------------------------------------ Lesen
    @property
    def stand(self):
        return self.d["vortrag"] + sum(b["betrag"] for b in self.d["buchungen"])

    @property
    def verfuegbar(self):
        """Was sich ausgeben lässt: ohne Reserviertes, und bei Erwachsenen nichts."""
        return max(0, self.stand - sum(r["betrag"] for r in self.d["reserviert"])) if self.erlaubt() else 0

    @property
    def verdient(self):
        return self.d["verdient"]

    @property
    def sammeltage(self):
        return self.d["sammeltage"]

    @property
    def tage(self):
        return dict(self.d["tage"])

    @property
    def zuletzt(self):
        """Zeitpunkt der letzten Belohnung (ISO) oder ""."""
        return self.d["zuletzt"]

    @property
    def reserviert(self):
        return [dict(r) for r in self.d["reserviert"]]

    def buchungen(self, anzahl=None):
        """Neueste zuerst."""
        liste = self.d["buchungen"] if anzahl is None else self.d["buchungen"][-anzahl:] if anzahl else []
        return [dict(b) for b in reversed(liste)]

    def finde(self, schluessel):
        return next((dict(b) for b in self.d["buchungen"] if b["schluessel"] == schluessel), None) if schluessel else None

    # ------------------------------------------------------------ Schreiben
    def _aendern(self, tun):
        """``tun(d)`` auf einer Kopie, dann schreiben, dann gilt es. So steht im Speicher nie mehr als auf der Platte."""
        d = copy.deepcopy(self.d)
        ergebnis = tun(d)
        try:
            daten.schreibe_json(self.pfad, d)
        except OSError as fehler:
            log.error("Diamanten nicht gespeichert: %s", fehler)
            raise SpeicherFehler() from None
        self.d, self.neu = d, False
        return ergebnis

    @staticmethod
    def _eintragen(d, zeit, betrag, grund, quelle, art, schluessel="", **mehr):
        b = dict({"nr": d["naechste"], "zeit": zeit, "betrag": betrag, "grund": str(grund or "")[:GRUND_MAX],
                  "quelle": str(quelle or "")[:20], "art": art, "schluessel": str(schluessel or "")[:SCHLUESSEL_MAX]}, **mehr)
        d["naechste"] += 1
        d["buchungen"].append(b)
        return dict(b)

    @staticmethod
    def _verdient(d, zeit, betrag):
        tag = zeit[:10]
        d["verdient"] += betrag
        if not d["tage"].get(tag):
            d["sammeltage"] += 1                          # erste Belohnung an diesem Tag
        d["tage"][tag] = d["tage"].get(tag, 0) + betrag
        for alt in sorted(d["tage"])[:-TAGE_MAX]:
            del d["tage"][alt]
        d["zuletzt"] = max(d["zuletzt"], zeit)

    @staticmethod
    def _kuerzen(d, jetzt):
        grenze = (jetzt - timedelta(days=LISTE_TAGE)).date().isoformat()
        liste = d["buchungen"]
        weg = max(len(liste) - LISTE_MAX, 0)
        while weg < len(liste) and liste[weg]["zeit"][:10] < grenze:
            weg += 1
        if weg:
            d["vortrag"] += sum(b["betrag"] for b in liste[:weg])
            d["bis"] = max([d["bis"]] + [b["zeit"] for b in liste[:weg]])
            del liste[:weg]

    @staticmethod
    def _pruefe(betrag, schluessel=None, pflicht=False):
        if not _ganz(betrag) or not 0 < betrag <= BETRAG_MAX:
            raise ValueError("Diamanten: 1 bis %d." % BETRAG_MAX)
        if (pflicht and not schluessel) or (schluessel and (not isinstance(schluessel, str) or len(schluessel) > SCHLUESSEL_MAX)):
            raise ValueError("Diamanten: Diese Buchung braucht einen Schlüssel.")

    def geben(self, jetzt, betrag, grund, quelle, schluessel=None):
        """Belohnung. Rückgabe: die Buchung - oder None, wenn es diesen Schlüssel schon gab oder die Person keine Diamanten hat."""
        self._pruefe(betrag, schluessel)
        if not self.erlaubt() or self.finde(schluessel):
            return None
        zeit = jetzt.isoformat(timespec="seconds")

        def tun(d):
            b = self._eintragen(d, zeit, betrag, grund, quelle, "verdienst", schluessel)
            self._verdient(d, zeit, betrag)
            self._kuerzen(d, jetzt)
            return b
        return self._aendern(tun)

    def ausgeben(self, jetzt, betrag, grund, quelle, schluessel=None):
        """Sofort ausgeben, wenn nichts anderes gespeichert werden muss - sonst reservieren und abbuchen. None: gab es schon."""
        self._pruefe(betrag, schluessel)
        if self.finde(schluessel):
            return None
        self._reicht(betrag)

        def tun(d):
            b = self._eintragen(d, jetzt.isoformat(timespec="seconds"), -betrag, grund, quelle, "ausgabe", schluessel)
            self._kuerzen(d, jetzt)
            return b
        return self._aendern(tun)

    def _reicht(self, betrag):
        if not self.erlaubt():
            raise ValueError(KEINE)
        if self.verfuegbar < betrag:
            raise ZuWenig(betrag, self.verfuegbar)

    # ------------------------------------------------------------ Reservieren, abbuchen, erstatten (Shop, Tausch, Ausleihe)
    def reservieren(self, jetzt, betrag, grund, quelle, schluessel):
        """Diamanten zurückhalten, bis die Ware da ist. Rückgabe: True = jetzt reserviert, False = diesen Schlüssel gibt es schon
        (reserviert oder abgebucht) - dann ist nichts zu tun."""
        self._pruefe(betrag, schluessel, pflicht=True)
        if self.finde(schluessel) or any(r["schluessel"] == schluessel for r in self.d["reserviert"]):
            return False
        self._reicht(betrag)
        self._aendern(lambda d: d["reserviert"].append(
            {"schluessel": schluessel, "zeit": jetzt.isoformat(timespec="seconds"), "betrag": betrag, "grund": str(grund or "")[:GRUND_MAX],
             "quelle": str(quelle or "")[:20]}))
        return True

    def abbuchen(self, jetzt, schluessel):
        """Aus der Reservierung wird die Ausgabe. Noch einmal aufgerufen: die vorhandene Buchung."""
        da = self.finde(schluessel)
        if da:
            return da
        r = next((r for r in self.d["reserviert"] if r["schluessel"] == schluessel), None)
        if r is None:
            raise ValueError("Diese Reservierung gibt es nicht.")

        def tun(d):
            d["reserviert"] = [x for x in d["reserviert"] if x["schluessel"] != schluessel]
            # nach einem Ausflug zu 8.x kann weniger da sein als zurückgehalten: nie unter 0
            betrag = min(r["betrag"], max(0, d["vortrag"] + sum(x["betrag"] for x in d["buchungen"])))
            b = self._eintragen(d, jetzt.isoformat(timespec="seconds"), -betrag, r["grund"], r["quelle"], "ausgabe", schluessel)
            self._kuerzen(d, jetzt)
            return b
        return self._aendern(tun)

    def freigeben(self, schluessel):
        """Reservierung aufheben. Rückgabe: gab es sie?"""
        if not any(r["schluessel"] == schluessel for r in self.d["reserviert"]):
            return False
        self._aendern(lambda d: d.update(reserviert=[r for r in d["reserviert"] if r["schluessel"] != schluessel]))
        return True

    def erstatten(self, jetzt, schluessel, grund, betrag=None):
        """Eine Ausgabe zurückgeben (ganz oder zum Teil), zusammen nie mehr als bezahlt wurde und je Ausgabe nur einmal.
        Zählt nicht als verdient. Rückgabe: Buchung oder None (schon erstattet). Geht auch bei Erwachsenen."""
        b = self.finde(schluessel)
        if b is None or b["betrag"] >= 0:
            raise ValueError("Diese Ausgabe gibt es nicht (mehr).")
        if b.get("zurueck"):
            return None
        betrag = -b["betrag"] if betrag is None else betrag
        self._pruefe(betrag)
        if betrag > -b["betrag"]:
            raise ValueError("Erstatten geht höchstens mit dem bezahlten Preis.")
        return self.gutschreiben(jetzt, betrag, grund, b["quelle"], "zurueck:%s" % schluessel[:SCHLUESSEL_MAX - 8], zu=b["nr"])

    def gutschreiben(self, jetzt, betrag, grund, quelle, schluessel, zu=None):
        """Zurückgegebene Diamanten, die nicht als verdient zählen (Level bleibt)."""
        self._pruefe(betrag, schluessel, pflicht=True)
        if self.finde(schluessel):
            return None
        zeit = jetzt.isoformat(timespec="seconds")

        def tun(d):
            for x in d["buchungen"]:
                if zu is not None and x["nr"] == zu:
                    x["zurueck"] = zeit
            b = self._eintragen(d, zeit, betrag, grund, quelle, "erstattung", schluessel, **({"zu": zu} if zu else {}))
            self._kuerzen(d, jetzt)
            return b
        return self._aendern(tun)

    def zuruecknehmen(self, jetzt, nr):
        """Die Eltern nehmen eine Belohnung zurück. Der Stand sinkt höchstens auf 0, Level und Tagesliste sinken mit.
        Schon Gekauftes bleibt. Rückgabe: die ursprüngliche Buchung."""
        b = next((b for b in self.d["buchungen"] if b["nr"] == nr), None)
        if b is None or b["art"] != "verdienst":
            raise ValueError("Diesen Eintrag gibt es nicht (oder er ist keine Belohnung).")
        if b.get("zurueck"):
            raise ValueError("Diese Diamanten sind schon zurückgenommen.")
        zeit = jetzt.isoformat(timespec="seconds")

        def tun(d):
            x = next(x for x in d["buchungen"] if x["nr"] == nr)
            x["zurueck"] = zeit
            weg = min(x["betrag"], self.verfuegbar if self.erlaubt() else self.stand)      # Reserviertes bleibt gedeckt
            d["verdient"] = max(0, d["verdient"] - x["betrag"])
            tag = x["zeit"][:10]
            if tag in d["tage"]:
                d["tage"][tag] = max(0, d["tage"][tag] - x["betrag"])
            self._eintragen(d, zeit, -weg, "Zurückgenommen: %s" % x["grund"], "eltern", "ruecknahme", "", zu=nr)
            return dict(x)
        return self._aendern(tun)

    # ------------------------------------------------------------ 8.x: übernehmen, abgleichen, spiegeln
    def abgleichen(self, jetzt, mz):
        """``mz``: Zustand von Mein Tag (Format 8.x). Beim ersten Mal kommt der ganze Stand von dort, später nur, was 8.x nach einem
        Rückweg selbst gebucht hat. Wiederholbar. Rückgabe: hat sich etwas geändert? OSError gibt es nicht: Lässt es sich nicht
        speichern, gilt es im Speicher, und der nächste Start übernimmt noch einmal."""
        mz = mz if isinstance(mz, dict) else {}
        d = copy.deepcopy(self.d)
        geaendert = self._uebernehmen(d, mz) if self.neu else self._nachtragen(d, mz)
        if not geaendert:
            return False
        self._kuerzen(d, jetzt)
        self.d = d
        try:
            daten.schreibe_json(self.pfad, d)
            self.neu = False
        except OSError as fehler:
            log.error("Diamanten-Konto beim Laden nicht gespeichert: %s", fehler)
        return True

    @staticmethod
    def _alt(e):
        """Eintrag aus dem Protokoll von 8.x -> (Zeit, Betrag, Grund) oder None."""
        if not isinstance(e, dict) or not _ganz(e.get("anzahl")) or not isinstance(e.get("zeit"), str) or not e["anzahl"]:
            return None
        return e["zeit"], e["anzahl"], str(e.get("grund") or "")[:GRUND_MAX]

    def _alt_eintragen(self, d, e):
        zeit, betrag, grund = self._alt(e)
        art = "ausgabe" if betrag < 0 else "erstattung" if grund.startswith(ZURUECK_81) else "verdienst"
        return self._eintragen(d, zeit, betrag, grund, "8.x", art, "", **({"zurueck": e["zurueck"]} if e.get("zurueck") else {}))

    def _uebernehmen(self, d, mz):
        stand = max(0, int(mz.get("sterne") or 0))
        d.update(_leer(), verdient=max(0, int(mz.get("verdient", stand) or 0)),
                 tage={k: v for k, v in (mz.get("sterne_tage") or {}).items() if _ganz(v)}, zuletzt=str(mz.get("letzter_stern") or ""))
        d["sammeltage"] = mz["sammeltage"] if _ganz(mz.get("sammeltage")) else sum(1 for v in d["tage"].values() if v > 0)
        for e in mz.get("protokoll") or []:
            if self._alt(e):
                self._alt_eintragen(d, e)
        d["vortrag"] = stand - sum(b["betrag"] for b in d["buchungen"])
        if d == _leer():
            return False
        log.info("Diamanten-Konto angelegt: Stand %d, verdient %d, %d Buchungen.", stand, d["verdient"], len(d["buchungen"]))
        return True

    def _nachtragen(self, d, mz):
        """Nur, was im Spiegel steht und hier fehlt. Ein älterer Spiegel (Stromausfall zwischen beiden Dateien) ändert nichts.
        Hat 8.x gebucht, gilt dessen Endstand: Die Liste dort reicht nur 60 Tage zurück."""
        nur_hier = self._nur_hier(d, mz)
        bekannt = collections.Counter((b["zeit"], b["betrag"], b["grund"]) for b in d["buchungen"])
        neu, zurueck = [], []
        for e in mz.get("protokoll") or []:
            k = self._alt(e)
            if not k or k[0] <= d["bis"]:
                continue
            if bekannt[k]:
                bekannt[k] -= 1
                if e.get("zurueck"):
                    zurueck.append((k, e["zurueck"]))
            else:
                neu.append(e)
        for e in neu:
            b = self._alt_eintragen(d, e)
            if b["art"] == "verdienst":
                self._verdient(d, b["zeit"], b["betrag"])
                if e.get("zurueck"):
                    zurueck.append(((b["zeit"], b["betrag"], b["grund"]), e["zurueck"]))
                    d["buchungen"][-1].pop("zurueck")
        geaendert = bool(neu)
        for k, zeit in zurueck:                            # in 8.x zurückgenommen: dort sank der Stand ohne eigenen Eintrag
            x = next((b for b in d["buchungen"] if (b["zeit"], b["betrag"], b["grund"]) == k and b["art"] == "verdienst"
                      and not b.get("zurueck")), None)
            if x is None:
                continue
            x["zurueck"], geaendert = str(zeit), True
            d["verdient"] = max(0, d["verdient"] - x["betrag"])
            tag = x["zeit"][:10]
            if tag in d["tage"]:
                d["tage"][tag] = max(0, d["tage"][tag] - x["betrag"])
            stand = d["vortrag"] + sum(b["betrag"] for b in d["buchungen"])
            self._eintragen(d, str(zeit), -min(x["betrag"], max(0, stand)), "Zurückgenommen: %s" % x["grund"], "eltern", "ruecknahme", "",
                            zu=x["nr"])
        d["buchungen"].sort(key=lambda b: (b["zeit"], b["nr"]))
        if geaendert:
            self._endstand(d, mz, nur_hier)
        stand = d["vortrag"] + sum(b["betrag"] for b in d["buchungen"])
        if stand < 0:
            d["vortrag"] -= stand
        if geaendert:
            log.info("Diamanten-Konto: %d Buchungen aus 8.x nachgetragen, Stand %d.", len(neu), max(0, stand))
        return geaendert

    def _nur_hier(self, d, mz):
        """Buchungen, die der Spiegel nie bekommen hat (Stromausfall direkt vor dem Rückweg). 8.x rechnete ohne sie."""
        spiegel = [k for k in map(self._alt, mz.get("protokoll") or []) if k]
        if not spiegel:
            return []
        da, ab = collections.Counter(spiegel), min(k[0] for k in spiegel)
        aus = []
        for b in d["buchungen"]:
            k = (b["zeit"], b["betrag"], b["grund"])
            if da[k]:
                da[k] -= 1
            elif b["zeit"] > ab and b["art"] != "ruecknahme" and b["betrag"]:       # Älteres hat 8.x aus der Liste gestrichen
                aus.append(dict(b))
        return aus

    @staticmethod
    def _endstand(d, mz, nur_hier):
        if _ganz(mz.get("sterne")) and mz["sterne"] >= 0:
            soll = max(0, mz["sterne"] + sum(b["betrag"] for b in nur_hier))
            d["vortrag"] += soll - d["vortrag"] - sum(b["betrag"] for b in d["buchungen"])
        if _ganz(mz.get("verdient")) and mz["verdient"] >= 0:
            d["verdient"] = mz["verdient"] + sum(b["betrag"] for b in nur_hier if b["art"] == "verdienst" and not b.get("zurueck"))
        if _ganz(mz.get("sammeltage")):
            d["sammeltage"] = max(d["sammeltage"], mz["sammeltage"])

    def spiegeln(self, mz):
        """Felder von 8.x im Zustand von Mein Tag auf den Stand des Kontos bringen (``mz`` wird geändert, nicht gespeichert)."""
        d = self.d
        mz["sterne"], mz["verdient"], mz["sammeltage"], mz["sterne_tage"] = self.stand, d["verdient"], d["sammeltage"], dict(d["tage"])
        if d["zuletzt"]:
            mz["letzter_stern"] = d["zuletzt"]
        mz["protokoll"] = [dict({"nr": b["nr"], "zeit": b["zeit"], "anzahl": b["betrag"], "grund": b["grund"]},
                                **({"zurueck": b["zurueck"]} if b.get("zurueck") and b["betrag"] > 0 else {}))
                           for b in d["buchungen"] if b["art"] != "ruecknahme" and b["betrag"]]
        return mz
