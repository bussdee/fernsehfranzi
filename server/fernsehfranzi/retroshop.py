"""FernsehFranzi 9.2 - Spiele-Shop: Retro-Spiele, die sich das Kind mit Diamanten verdient.

Je Person (einstellungen["retro"]["shop"]): {"an": False, "preis": 40, "preise": {"system/rom" oder "system": 60}, "gratis": ["system/rom"]}. Ist der Shop an, sieht und startet das
Kind nur, was die Eltern als „gratis“ hingelegt haben und was es gekauft oder geschenkt bekommen hat. Alles andere steht im Shop, außer es
ist ganz aus (``spiele_aus``, ``systeme_aus`` wie bisher). Der direkte Weg ins RetroPie-Menü ist dann zu: Dort stünden alle Spiele.
Geprüft wird hier und in retro_welt.py, nicht in der Oberfläche.

Stand der Person (``retroshop.json``): {"schema": 1, "gekauft": {id: {"preis", "zeit", "schluessel", "geschenk"}}, "wunsch": [id]}.
Gekauftes bleibt, auch wenn der Shop aus- und wieder angeht oder das Spiel eine Weile nicht auf dem Gerät liegt.
"""
import logging
import os
import random

from . import daten, retro as retro_mod

log = logging.getLogger("fernsehfranzi.retroshop")

QUELLE, DATEI, SCHEMA = "retroshop", "retroshop.json", 1
WUNSCH_MAX, FENSTER, SCHENK_MAX, SCHENK_AB_S = 30, 10, 12, 600
STUFEN = ("aus", "shop", "gratis")


class Retroshop:
    WO = "Spiele-Shop"

    def __init__(self, hub):
        self.hub = hub
        self._stand = (None, None)

    # ------------------------------------------------------------ Stand und Einstellung
    def e(self):
        return retro_mod.einstellungen(self.hub.einstellungen)["shop"]

    def an(self):
        """Ohne Diamanten (Erwachsene, sachliche Fassung) gibt es keinen Shop: Dann ist alles frei wie bisher."""
        return bool(self.e()["an"]) and self.hub.diamanten is not None and bool(self.hub.diamanten.erlaubt()) and self.hub.retro_welt.da()

    def preis(self, spiel_id, e=None):
        """9.3.2: eigener Preis des Spiels, sonst der seiner Konsole, sonst der für alle"""
        e = e or self.e()
        return e["preise"].get(spiel_id, e["preise"].get(spiel_id.split("/")[0], e["preis"]))

    def stand(self):
        pfad = self.hub._pfad(DATEI)
        try:
            marke = (pfad, os.stat(pfad).st_mtime_ns)
        except OSError:
            marke = (pfad, 0)
        if self._stand[0] != marke:
            roh = daten.lies_json(pfad, {}) or {}
            if not isinstance(roh, dict) or roh.get("schema", SCHEMA) > SCHEMA:
                raise ValueError("%s ist nicht lesbar oder von einer neueren Version." % DATEI)
            self._stand = (marke, {"schema": SCHEMA, "gekauft": dict(roh.get("gekauft") or {}), "wunsch": list(roh.get("wunsch") or [])})
        return self._stand[1]

    def _speichern(self, gekauft, wunsch):
        daten.schreibe_json(self.hub._pfad(DATEI), {"schema": SCHEMA, "gekauft": gekauft, "wunsch": wunsch[:WUNSCH_MAX]})
        self._stand = (None, None)

    def eigene(self):
        """Kennungen, die dem Kind gehören - oder None, wenn der Shop aus ist (dann gehört ihm alles)."""
        return set(self.e()["gratis"]) | set(self.stand()["gekauft"]) if self.an() else None

    # ------------------------------------------------------------ Am Fernseher
    def _angebot(self):
        """Alles, was nicht ganz aus ist: {id: Eintrag des Katalogs}."""
        return self.hub.retro_welt.angebot()

    def _spiel(self, spiel_id):
        x = self._angebot()["spiele"].get(spiel_id) if isinstance(spiel_id, str) else None
        if not self.an() or x is None:
            raise ValueError("Das gibt es gerade nicht im %s." % self.WO)
        return x

    def _zeigen(self, x, systeme, eigen, stand, e=None):
        return {"id": x["id"], "name": x["name"], "system": x["system"], "konsole": systeme[x["system"]]["name"], "bild": retro_mod.bild_version(x), "genre": x.get("genre", ""),
                "jahr": x.get("jahr", ""), "spieler": x.get("spieler", ""), "meins": x["id"] in eigen, "wunsch": x["id"] in stand["wunsch"], "preis": self.preis(x["id"], e)}

    def _alle(self):
        k, eigen, stand, e = self._angebot(), self.eigene() or set(), self.stand(), self.e()
        return [self._zeigen(x, k["systeme"], eigen, stand, e) for x in k["spiele"].values()]

    def uebersicht(self):
        """Regal „Spiele“: Schaufenster der Woche, Wunschzettel und Konsolen zum Stöbern."""
        if not self.an():
            return {"an": False}
        alle = self._alle()
        offen = [x for x in alle if not x["meins"]]
        j, w, _ = self.hub.uhr().isocalendar()
        reihe = sorted(offen, key=lambda x: x["id"])
        random.Random("%d-W%02d %s" % (j, w, self.hub.profile.ablage.aktiv_id)).shuffle(reihe)
        reihe.sort(key=lambda x: not x["bild"])                              # mit Cover zuerst, sonst bleibt die Mischung
        konsolen = {}
        for x in offen:
            s = konsolen.setdefault(x["system"], {"id": x["system"], "name": x["konsole"], "anzahl": 0, "cover": ""})
            s["anzahl"] += 1
            s["cover"] = s["cover"] or (x["id"] if x["bild"] else "")
        return {"an": True, "diamanten": self.hub.diamanten.verfuegbar, "offen": len(offen), "meine": len(alle) - len(offen),
                "schaufenster": reihe[:FENSTER], "wunsch": [x for x in offen if x["wunsch"]],
                "konsolen": sorted(konsolen.values(), key=lambda s: (-s["anzahl"], s["name"]))}

    def stoebern(self, system=""):
        """Alle Spiele, die es zu kaufen gibt, einer Konsole oder insgesamt."""
        if not self.an():
            raise ValueError("Der %s ist gerade zu." % self.WO)
        offen = sorted((x for x in self._alle() if not x["meins"] and system in ("", x["system"])), key=lambda x: x["name"].casefold())
        return {"titel": offen[0]["konsole"] if system and offen else "Alle Spiele", "spiele": offen, "diamanten": self.hub.diamanten.verfuegbar}

    def spiel(self, spiel_id):
        x = self._spiel(spiel_id)
        return dict(self._zeigen(x, self._angebot()["systeme"], self.eigene() or set(), self.stand()), diamanten=self.hub.diamanten.verfuegbar)

    # ------------------------------------------------------------ Kaufen, wünschen, schenken
    def _dazu(self, spiel_id, preis, schluessel, geschenk=False):
        d = self.stand()
        self._speichern(dict(d["gekauft"], **{spiel_id: {"preis": preis, "zeit": self.hub.uhr().isoformat(timespec="seconds"), "schluessel": schluessel, "geschenk": geschenk}}),
                        [i for i in d["wunsch"] if i != spiel_id])

    def kaufen(self, spiel_id, preis, anfrage=None):
        """``preis`` ist, was am Fernseher stand: Haben die Eltern ihn gerade geändert, wird nicht still etwas anderes abgebucht."""
        with self.hub.lock:
            x, schluessel = self._spiel(spiel_id), self.hub.kauf_schluessel(QUELLE, anfrage)
            if (self.stand()["gekauft"].get(spiel_id) or {}).get("schluessel") == schluessel:
                return self.spiel(spiel_id)                                  # dieselbe Anfrage noch einmal
            if spiel_id in self.eigene():
                raise ValueError("Das gehört dir schon.")
            kostet = self.preis(spiel_id)
            if preis != kostet:
                raise ValueError("Der Preis hat sich geändert: Es kostet jetzt %d 💎." % kostet)
            liefern = lambda: self._dazu(spiel_id, kostet, schluessel)  # noqa: E731
            if kostet:
                self.hub.diamanten_bezahlen(kostet, "🎮 Spiel „%s“" % x["name"][:60], QUELLE, schluessel, liefern)
            else:
                liefern()
            log.info("%s: Spiel gekauft (%d).", self.WO, kostet)
            return self.spiel(spiel_id)

    def wuenschen(self, spiel_id, an):
        self._spiel(spiel_id)
        with self.hub.lock:
            d = self.stand()
            rest = [i for i in d["wunsch"] if i != spiel_id]
            self._speichern(d["gekauft"], [spiel_id] + rest if an else rest)
        return {"wunsch": bool(an)}

    def schluessel(self):
        """Für das Klären nach einem Stromausfall: Diese Käufe sind geliefert."""
        roh = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        gekauft = roh.get("gekauft") if isinstance(roh, dict) else None
        return {k.get("schluessel") for k in (gekauft if isinstance(gekauft, dict) else {}).values() if isinstance(k, dict)}

    # ------------------------------------------------------------ Eltern
    def _gern_gespielt(self):
        """Beim Umstieg: Was das Kind schon länger gespielt hat, darf es behalten (Meistgespieltes zuerst)."""
        spiele, eigen = self._angebot()["spiele"], self.eigene() or set()
        zeiten = self.hub.retro_welt.spielzeit.schnappschuss()["spiele"]
        reihe = sorted((i for i in spiele if i not in eigen and (zeiten.get(i) or {}).get("s", 0) >= SCHENK_AB_S), key=lambda i: -zeiten[i]["s"])
        return reihe[:SCHENK_MAX]

    def fuer_eltern(self):
        e, stand, k = self.e(), self.stand(), self.hub.retro_welt.katalog()["spiele"]
        name = lambda i: k[i]["name"] if i in k else os.path.splitext(i.split("/")[-1])[0]  # noqa: E731
        sicht = self._angebot()["spiele"]
        gratis = [i for i in e["gratis"] if i in sicht]
        return {"einstellungen": e, "aktiv": self.an(), "diamanten": bool(self.hub.diamanten and self.hub.diamanten.erlaubt()),
                "leer": self.an() and not gratis and not any(i in sicht for i in stand["gekauft"]),
                "gern": [name(i) for i in self._gern_gespielt()] if self.an() else [],
                "wunsch": [{"id": i, "name": name(i)} for i in stand["wunsch"] if i in sicht and i not in (self.eigene() or ())],
                "gekauft": [dict(id=i, name=name(i), da=i in k, **{f: x.get(f) for f in ("preis", "zeit", "geschenk")})
                            for i, x in sorted(stand["gekauft"].items(), key=lambda y: str(y[1].get("zeit")), reverse=True)]}

    def _retro_setzen(self, **neu):
        self.hub.retro_welt.eltern_speichern(dict(retro_mod.einstellungen(self.hub.einstellungen), **neu))

    def eltern_aktion(self, d):
        d = d if isinstance(d, dict) else {}
        was = d.get("was")
        with self.hub.lock:
            e = retro_mod.einstellungen(self.hub.einstellungen)
            if was == "einstellen":
                self._retro_setzen(shop=dict(e["shop"], **{f: d[f] for f in ("an", "preis") if f in d}))
            elif was == "stufe":                                             # aus, im Shop oder gratis - für ein Spiel oder eine ganze Konsole
                ids, stufe, alle = d.get("spiele"), d.get("stufe"), self.hub.retro_welt.katalog()["spiele"]
                if stufe not in STUFEN or not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in alle for i in ids):
                    raise ValueError("Diese Auswahl geht nicht.")
                weg = set(ids)
                if stufe != "aus":                                           # war die ganze Konsole aus, bleiben ihre anderen Spiele aus
                    auf = {alle[i]["system"] for i in ids} & set(e["systeme_aus"])
                    e["systeme_aus"] = [s for s in e["systeme_aus"] if s not in auf]
                    e["spiele_aus"] += [i for i, x in alle.items() if x["system"] in auf and i not in e["spiele_aus"]]
                self._retro_setzen(systeme_aus=e["systeme_aus"], spiele_aus=[i for i in e["spiele_aus"] if i not in weg] + (ids if stufe == "aus" else []),
                                   shop=dict(e["shop"], gratis=[i for i in e["shop"]["gratis"] if i not in weg] + (ids if stufe == "gratis" else [])))
            elif was == "preis":                                             # 9.3.2: ein Spiel oder eine Konsole, None = wieder der gemeinsame Preis
                k, wen = self.hub.retro_welt.katalog(), d.get("id")
                if not isinstance(wen, str) or not (wen in k["spiele"] or wen in k["systeme"]):
                    raise ValueError("Dieses Spiel gibt es nicht mehr.")
                preise = {i: p for i, p in e["shop"]["preise"].items() if i != wen}
                if d.get("preis") is not None:
                    preise[wen] = d["preis"]
                self._retro_setzen(shop=dict(e["shop"], preise=preise))
            elif was == "gern":
                for i in self._gern_gespielt():
                    self._dazu(i, 0, "geschenk:%s" % i, geschenk=True)
            elif was == "schenken":
                self._spiel(d.get("id"))
                if d["id"] not in self.eigene():
                    self._dazu(d["id"], 0, "geschenk:%s" % d["id"], geschenk=True)
            elif was == "zurueck":
                self._zurueck(d.get("id"))
            else:
                raise ValueError("Unbekannte Aktion.")
        return self.fuer_eltern()

    def _zurueck(self, spiel_id):
        """Diamanten kommen zurück, das Spiel steht wieder im Shop."""
        stand, jetzt, konto = self.stand(), self.hub.uhr(), self.hub.diamanten
        x = stand["gekauft"].get(spiel_id)
        if not x:
            raise ValueError("Das ist nicht mehr dabei.")
        if x.get("preis"):
            k = self.hub.retro_welt.katalog()["spiele"].get(spiel_id) or {}
            grund = "🎮 Zurückgegeben: %s" % (k.get("name") or spiel_id.split("/")[-1])[:50]
            if konto.finde(x["schluessel"]):
                konto.erstatten(jetzt, x["schluessel"], grund)
            else:
                konto.gutschreiben(jetzt, x["preis"], grund, QUELLE, "zurueck:" + x["schluessel"])
            self.hub.meintag_verwaltung.spiegeln(jetzt)
        self._speichern({i: y for i, y in stand["gekauft"].items() if i != spiel_id}, stand["wunsch"])
