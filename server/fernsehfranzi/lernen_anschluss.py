"""FernsehFranzi 9 - Lernort: Verbindung zwischen Lernlogik (lernen.py), Hub und Bildschirm.

Ein ``LernOrt`` gehört zu einer Person. Er liest ihre Einstellungen, zieht beim ersten Öffnen den Stand aus 8.x um, schreibt jede Runde
auch in lernstand.json (Wochenbericht, Tagesaufgaben, Rückweg auf 8.x) und macht aus Lern-Ereignissen Belohnungen.

Diamanten gibt es nur in ``_diamanten`` - die einzige Stelle, die das Konto kennt.
"""
import logging
import random
import threading

from . import daten, diamanten as diamanten_mod, franzi as franzi_mod, lernen, lernpaket

log = logging.getLogger("fernsehfranzi.lernen")
BIB = lernpaket.GERAET
AELTER = ("jugend", "erwachsen")


class LernOrt:
    def __init__(self, hub):
        self.hub, self.lock, self._l = hub, threading.RLock(), None

    # ------------------------------------------------------------ Einstellungen und Stand
    def stufe(self):
        return self.hub.profile.recht()["stufe"]

    def einst(self):
        roh = self.hub.einstellungen.get("lernen") or {}
        e = dict(lernen.VORGABEN, **roh)
        if self.stufe() in AELTER and "diamanten_tag" not in roh:
            e["diamanten_tag"] = 0
        return e

    def inhalte(self):
        return self.hub.einstellungen.get("inhalte") or {}

    def klasse(self):
        """Klasse der Person: Eltern (je Person), Eltern (alte Einstellung), eigene Wahl beim ersten Öffnen, sonst 0."""
        return self.einst()["klasse"] or int(self.inhalte().get("klasse") or 0) or self._eigene_klasse()

    def _eigene_klasse(self):
        """Nur lesen: Die Datei der Person entsteht erst, wenn sie den Lernort öffnet."""
        d = self._l.d if self._l else daten.lies_json(self.hub._pfad("lernen.json"), {}) or {}
        return d.get("klasse") if d.get("klasse") in (1, 2, 3, 4) else 0

    def quelle(self):
        return lernen.Quelle(BIB, self.einst(), self.klasse(), self.stufe() in AELTER, self.inhalte())

    def stand(self):
        with self.lock:
            if self._l is None:
                self._l = lernen.Lernen(self.hub._pfad("lernen.json"))
                q = lernen.Quelle(BIB, self.einst(), self.einst()["klasse"] or 1, False, self.inhalte())
                n = self._l.importiere(self.hub.lernstand.daten, q, self.hub.uhr())
                if n:
                    log.info("Lernort: %d Einträge aus dem alten Lernstand übernommen.", n)
            return self._l

    def franzi_an(self):
        return bool(self.hub.franzi()["aktiv"]) and self.hub.profile.fuer_status().get("franzi") != "aus"

    # ------------------------------------------------------------ Belohnungen
    def _konto_da(self):
        return self.hub.diamanten.erlaubt()

    def _diamanten(self, jetzt, betrag, grund, schluessel):
        """Diamanten für Fortschritt, bis zum Tageshöchstwert der Eltern. Rückgabe: so viele kamen aufs Konto
        (der Schlüssel schützt vor doppelter Buchung). Lässt sich nichts speichern, geht das Lernen trotzdem weiter."""
        tag = self.stand()._tag(jetzt)
        betrag = min(betrag, self.einst()["diamanten_tag"] - tag["dia"])
        if betrag <= 0 or not self._konto_da():
            return 0
        try:
            if not self.hub.diamanten_geben(betrag, grund, "lernen", schluessel):
                return 0
        except diamanten_mod.SpeicherFehler as fehler:
            log.error("%s: %s", grund, fehler)
            return 0
        tag["dia"] += betrag
        self.stand().speichern()
        return betrag

    def _geschenk(self, jetzt, von):
        """Neues Ding für Franzis Wohnung. Rückgabe: Name oder None (Franzi aus oder nichts mehr da)."""
        if not self.franzi_an():
            return None
        with self.hub.lock:
            item = franzi_mod.truhen_geschenk(self.hub.franzi(), self.hub.franzi_zustand, jetzt)
            if not item:
                return None
            self.hub.franzi_zustand, name = franzi_mod.schenken(self.hub.franzi_zustand, jetzt, item, von=von)
            daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        return name

    def _belohne(self, jetzt, ereignisse):
        """Ereignisse der Lernlogik um das ergänzen, was es dafür gab."""
        je = self.hub.belohnungen()                              # 9.0.6: Anzahl stellen die Eltern ein
        for e in ereignisse:
            e["diamanten"] = 0
            if e["art"] == "sitzt":
                e["diamanten"] = self._diamanten(jetzt, je["sitzt"], "🎓 Lernen: „%s“ sitzt" % e["name"], "lernen:station:%s:%d" % (e["sid"], e["mal"]))
            elif e["art"] == "gekonnt":
                e["diamanten"] = self._diamanten(jetzt, je["gekonnt"], "🏅 Lernen: „%s“ gekonnt" % e["name"], "lernen:gekonnt:%s" % e["sid"])
                e["geschenk"] = self._geschenk(jetzt, "der Lernreise")
            elif e["art"] == "tag" and e["gut"]:
                e["diamanten"] = self._diamanten(jetzt, je["tagesrunde"], "🎓 Tagesrunde geschafft", "lernen:tag:%s" % jetzt.date().isoformat())
        return ereignisse

    # ------------------------------------------------------------ Bildschirm
    def uebersicht(self):
        with self.lock:
            jetzt, l, q, e = self.hub.uhr(), self.stand(), self.quelle(), self.einst()
            klasse, aelter = self.klasse(), self.stufe() in AELTER
            offen = l.offen(jetzt)
            tag = l.d["tage"].get(jetzt.date().isoformat()) or {}
            profil = self.hub.profile.fuer_status()
            return {"name": profil.get("name") or "", "aelter": aelter, "klasse": klasse, "klasse_waehlen": not klasse and not aelter,
                    "franzi": self.franzi_an() and profil.get("franzi") == "begleiterin", "vorlesen": self._vorlesen(e, klasse, aelter),
                    "faecher": l.fach_uebersicht(q), "woche": l.woche(e, jetzt), "serie": l.serie(e, jetzt), "sterne": l.d["sterne"],
                    "faellig": len(l.faellig(q, jetzt)), "karten": len(l.d["karten"]), "abzeichen": len(l.d["abzeichen"]),
                    "tagesrunde": {"minuten": e["minuten"], "aufgaben": l.anzahl(e, jetzt), "fertig": bool(tag.get("runde")),
                                   "offen": {"pos": offen["pos"], "gesamt": len(offen["plan"]), "art": offen["art"], "sid": offen["sid"]} if offen else None},
                    "diamanten": {"heute": tag.get("dia", 0), "grenze": e["diamanten_tag"] if self._konto_da() else 0},
                    "truhe": self._truhe_stand(l, e, jetzt), "fehler": [f["grund"] for f in BIB.fehler]}

    @staticmethod
    def _vorlesen(e, klasse, aelter):
        return e["vorlesen"] == "an" or e["vorlesen"] == "auto" and not aelter and klasse <= 2

    def _truhe_stand(self, l, e, jetzt):
        """Läuft die Schatztruhe der Tagesaufgaben (motivation.py), gibt es keine zweite."""
        if self.hub.motivation_einst()["aktiv"]:
            return "aufgaben"
        w = l.woche(e, jetzt)
        return "offen" if w["truhe"] else "bereit" if w["erreicht"] else "zu"

    def karte(self, fach, stufe=0):
        if fach not in lernpaket.FAECHER:
            raise ValueError("Dieses Fach gibt es nicht.")
        if stufe not in (0, 1, 2, 3, 4):
            raise ValueError("Klasse 1 bis 4.")
        with self.lock:
            q = self.quelle()
            return {"fach": fach, "name": lernpaket.FAECHER[fach][0], "symbol": lernpaket.FAECHER[fach][1], "stufe": stufe or q.stufe(fach),
                    "eigene_stufe": q.stufe(fach), "stationen": self.stand().karte(q, fach, stufe or None)}

    def statistik(self):
        with self.lock:
            jetzt, l, q = self.hub.uhr(), self.stand(), self.quelle()
            aus = l.statistik(q, jetzt)
            aus["abzeichen"] = [dict(x, seit=l.d["abzeichen"][x["sid"]]) for x in l._namen(q, sorted(l.d["abzeichen"], key=l.d["abzeichen"].get, reverse=True))]
            return aus

    def woerter(self, sid):
        """Wörter einer Englisch-Station zum Nachsprechen."""
        s = self.quelle().station(sid)
        if not s or not s.get("woerter"):
            raise ValueError("Diese Station gibt es nicht.")
        return {"sid": sid, "name": s["name"], "woerter": [{"bild": b, "en": en, "de": de} for b, en, de in s["woerter"]]}

    def raetsel(self):
        """Kleine Auswahlfragen für andere Spiele (Rätsel-Türen im Labyrinth), aus den Paketen der eingestellten Klasse. Zählen nicht als Üben."""
        with self.lock:
            q, z, aus = self.quelle(), random.Random(), {}
            an = q.faecher()
            for fach in ("mathe", "deutsch", "sachkunde"):
                sids = [s["sid"] for s in q.stationen(fach) if fach in an]
                z.shuffle(sids)
                aus[fach] = []
                for sid in sids[:8]:
                    s = q.station(sid)
                    tids = [a["id"] for a in z.sample(s.get("aufgaben", []), min(12, len(s.get("aufgaben", []))))]
                    tids += ["m:%d:%d" % (i, z.randrange(1000)) for i in range(len(s.get("muster", [])))]
                    aus[fach] += [f for f in (self._raetsel(q.aufgabe(sid + "/" + t), z) for t in tids) if f][:3]
            return aus

    @staticmethod
    def _raetsel(a, z):
        """Aufgabe als Auswahlfrage oder None, wenn sie sich dafür nicht eignet (Bild, Ton, zu lang)."""
        if not a or {"bild", "ton", "text"} & set(a) or len(a["frage"]) > 90:
            return None
        if a["art"] == "zahl":
            r = a["richtig"]
            falsch = z.sample([x for x in (r + 1, r - 1, r + 2, r + 10, r - 10) if x >= 0 and x != r], 3)
            return {"frage": a["frage"], "richtig": str(r), "antworten": z.sample([str(x) for x in [r] + falsch], 4)}
        if a["art"] != "wahl" or max(map(len, [a["richtig"]] + a["falsch"])) > 24:
            return None
        return {"frage": a["frage"], "richtig": a["richtig"], "antworten": z.sample([a["richtig"]] + a["falsch"][:3], min(4, 1 + len(a["falsch"])))}

    def starte(self, d):
        with self.lock:
            return self.stand().beginne(self.quelle(), self.hub.uhr(), str(d.get("art") or "tag"), str(d.get("sid") or ""))

    def weiter(self):
        """Angefangene Runde von heute fortsetzen."""
        with self.lock:
            l = self.stand()
            if not l.offen(self.hub.uhr()):
                raise ValueError("Es gibt keine angefangene Runde.")
            return l.stand(self.quelle())

    def antwort(self, d):
        with self.lock:
            jetzt = self.hub.uhr()
            erg, ereignisse = self.stand().antworte(self.quelle(), jetzt, d.get("runde"), d.get("pos"), d.get("antwort"), d.get("sekunden"))
            erg["ereignisse"] = self._belohne(jetzt, ereignisse)
            return erg

    def ende(self, d):
        with self.lock:
            jetzt, l, q = self.hub.uhr(), self.stand(), self.quelle()
            o = l.d["offen"]
            worte = [(t, e) for (t, w), e in zip(o["plan"], o["erg"]) if "/w:" in t and e is not None and w != "nochmal"] if o else []
            erg, ereignisse, spiegel = l.schliesse_ab(q, jetzt, d.get("runde"))
            for tid, ok in worte:                                        # Englisch-Kartei von 8.x mitführen
                sid, _, en = tid.partition("/w:")
                wort = next((w for w in (q.station(sid) or {}).get("woerter", []) if w[1] == en), None)
                if wort:
                    self.hub.lernstand.kartei_melden(en, wort[2], bool(ok), jetzt, speichern=False)
            self.hub.lernstand.spiegeln(spiegel, jetzt)
            erg["ereignisse"] = self._belohne(jetzt, ereignisse)
            erg["sticker"] = self._sticker(spiegel)
            erg["woche"], erg["serie"] = l.woche(q.einst, jetzt), l.serie(q.einst, jetzt)
            erg["truhe"] = self._truhe_stand(l, q.einst, jetzt)
            return erg

    def _sticker(self, spiegel):
        """Die Sticker der alten Lernspiele gibt es weiter."""
        neu = []
        for key, _, r, n, _ in spiegel:
            for vorsatz, art, wert in (("1x1", "einmaleins", 10 if r == n and n >= 8 else 0), ("uhr:", "uhr", r), ("en:", "englisch", r),
                                       ("wissen", "wissen", 1 if r == n and n >= 8 else 0)):
                if key.startswith(vorsatz) and wert:
                    neu += self.hub.familie.erfolg(art, wert)
        return neu

    def truhe(self):
        """Schatztruhe der Woche öffnen."""
        with self.lock:
            jetzt, l, e = self.hub.uhr(), self.stand(), self.einst()
            if self._truhe_stand(l, e, jetzt) == "aufgaben":
                raise ValueError("Die Schatztruhe gibt es bei deinen Tagesaufgaben.")
            l.truhe_oeffnen(e, jetzt)
            inhalt = []
            name = self._geschenk(jetzt, "der Schatztruhe")
            if name:
                inhalt.append("Für Franzi: %s" % name)
            else:
                l.d["sterne"] += 5
                l.speichern()
                inhalt.append("5 Sterne")
            if e["truhe_text"]:
                inhalt.append(e["truhe_text"])
                self.hub.telegram.melde_eltern("meintag", "🧰 Lern-Schatztruhe der Woche geöffnet. Eigene Belohnung bitte einlösen: „%s“." % e["truhe_text"])
            return {"inhalt": inhalt}

    def klasse_waehlen(self, k):
        if k not in (1, 2, 3, 4) or isinstance(k, bool):
            raise ValueError("Klasse 1 bis 4.")
        with self.lock:
            if self.klasse():
                raise ValueError("Deine Klasse steht schon fest. Mama oder Papa können sie ändern.")
            self.stand().d["klasse"] = k
            self.stand().speichern()
        return self.uebersicht()

    # ------------------------------------------------------------ Eltern
    def fuer_eltern(self):
        with self.lock:
            jetzt, l, q = self.hub.uhr(), self.stand(), self.quelle()
            pakete = [{"id": p["id"], "titel": p["titel"], "fach": p["fach"], "stufe": p["stufe"], "quelle": p["quelle"], "stationen": len(p["stationen"]),
                       "aufgaben": sum(s["anzahl"] for s in p["stationen"]), "muster": sum(s["muster"] for s in p["stationen"]),
                       "namen": [s["symbol"] + " " + s["name"] for s in p["stationen"]]} for p in BIB.pakete().values()]
            return {"einstellungen": self.einst(), "klasse": self.klasse(), "aelter": self.stufe() in AELTER, "konto": self._konto_da(),
                    "faecher": [{"id": f, "name": n, "symbol": s} for f, (n, s) in lernpaket.FAECHER.items()], "pakete": pakete,
                    "bericht": l.bericht(q, jetzt), "abzeichen": self.statistik()["abzeichen"], "fehler": BIB.fehler,
                    "truhe_aufgaben": self.hub.motivation_einst()["aktiv"]}

    def eltern_aendern(self, aenderungen):
        """Nur die genannten Felder ändern; geprüft wird immer alles zusammen."""
        if not isinstance(aenderungen, dict):
            raise ValueError("Lernen: Einstellungen müssen ein Objekt sein.")
        self.hub.einstellungen_aendern({"lernen": dict(self.hub.einstellungen.get("lernen") or {}, **aenderungen)})
        return self.fuer_eltern()

    def urkunde(self, sid):
        with self.lock:
            l, q = self.stand(), self.quelle()
            s = q.station_kurz(sid)
            if not s or sid not in l.d["abzeichen"]:
                raise ValueError("Für diese Station gibt es noch keine Urkunde.")
            return {"name": self.hub.profile.fuer_status().get("name") or "", "station": s["name"], "symbol": s["symbol"], "ziel": s["ziel"],
                    "fach": lernpaket.FAECHER[s["fach"]][0], "datum": l.d["abzeichen"][sid], "aelter": self.stufe() in AELTER}
