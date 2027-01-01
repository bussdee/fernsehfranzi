"""FernsehFranzi – Retro-Bereich am Hub: Katalog, Spielzeit, Start („Weiter spielen“), Eltern-Auswahl und Statistik.

Bindeglied zwischen ``retro.py`` (reine Bausteine) und dem Hub (Zeitkonto, Einstellungen, Systemaufrufe). Wie die
anderen ausgelagerten Teile (``franzi_welt`` …) bekommt es den Hub und ruft das Gerät nur über ``hub.system`` auf.
"""
import logging
import os
import threading
import time

from . import abzeichen as abzeichen_mod, daten, retro as retro_mod

log = logging.getLogger("fernsehfranzi.retro")

ZWEIT_MAX = 12                   # v9: so viele Spiele „zu zweit“ zeigt die Bibliothek
ZULETZT_MAX = 8
FRANZI_GERADE_S = 20 * 60          # „gerade eben gespielt“: Franzi spricht es bis 20 min nach der Runde öfter an


class RetroWelt:
    def __init__(self, hub):
        self.hub = hub
        self.katalog_cache = retro_mod.Katalog()
        self.spielzeit = retro_mod.Spielzeit(hub._pfad("retro.json"))
        self.abzeichen = abzeichen_mod.Abzeichen(hub.ordner)     # 9.1.2: ein Konto für das Gerät, wie retroarch.cfg
        self.abzeichen.bei_neuen = hub.retro_abzeichen_neu                                   # 9.3
        #     # 9.1.2: ein Konto für das Gerät, wie retroarch.cfg

    # -------------------------------------------------------------- Quellen
    @staticmethod
    def pfade():
        from . import kern                                  # zur Laufzeit: Tests setzen kern.ROMS / kern.GAMELISTS
        return kern.ROMS, kern.GAMELISTS, retro_mod.ES_SYSTEME

    def katalog(self, zwingen=False):
        roms, listen, es = self.pfade()
        return self.katalog_cache.lies(roms, listen, es, zwingen=zwingen)

    def da(self):
        """Gibt es RetroPie auf diesem Gerät? Ohne ROM-Ordner oder ohne EmulationStation bleibt der Bereich aus."""
        roms, listen, es = self.pfade()
        return os.path.isdir(roms) and (any(os.path.isfile(p) for p in es) or any(os.path.isdir(p) for p in listen))

    def einst(self):
        return retro_mod.einstellungen(self.hub.einstellungen)

    def angebot(self):
        """Alles, was nicht ganz aus ist - mit Spiele-Shop auch das, was dem Kind noch nicht gehört."""
        return retro_mod.sichtbar(self.katalog(), self.hub.einstellungen)

    def sichtbar(self):
        return retro_mod.sichtbar(self.katalog(), self.hub.einstellungen, self.hub.retroshop.eigene())

    # -------------------------------------------------------------- Takt (alle 5 s, aus Hub.tick)
    def takt(self, jetzt, laeuft, sekunden):
        laufend = None
        if laeuft:
            roms = self.pfade()[0]
            lesen = getattr(self.hub.system, "retro_laufend", None)
            try:
                info = lesen(roms) if lesen else None
            except OSError:
                info = None
            if info:
                system, rom = info
                echt = os.path.basename(os.path.realpath(os.path.join(roms, system)))     # genesis -> megadrive
                laufend = (echt if retro_mod.SYSTEM_ID.fullmatch(echt) else system) + "/" + rom
        self.spielzeit.takt(jetzt, laufend, sekunden)

    # -------------------------------------------------------------- Für den Fernseher
    def _zuletzt(self, e, stat):
        eigen = (stat["spiele"].get(e["id"]) or {}).get("zuletzt", "")
        return max(e.get("zuletzt") or "", eigen or "")

    def _tv(self, e, stat, jetzt):
        s = stat["spiele"].get(e["id"]) or {}
        return {"id": e["id"], "system": e["system"], "rom": e["rom"], "name": e["name"], "bild": retro_mod.bild_version(e),
                "s": int(s.get("s", 0)), "heute_s": int((s.get("tage") or {}).get(jetzt.date().isoformat(), 0)),
                "zuletzt": self._zuletzt(e, stat), "genre": e.get("genre", ""), "jahr": e.get("jahr", ""),
                "spieler": e.get("spieler", "")}

    def stand_da(self, spiel_id):
        """Liegt ein Spielstand vom Ende der letzten Runde da? (Ein älterer Stand würde neueren Fortschritt überschreiben.)"""
        system, rom = spiel_id.split("/", 1)
        pfad = retro_mod.stand_datei(self.pfade()[0], system, rom)
        try:
            mtime = os.stat(pfad).st_mtime
        except OSError:
            return False
        ende = self.spielzeit.ende_der_letzten_runde(spiel_id)
        if ende is None:
            return False
        return mtime >= ende.timestamp() - retro_mod.STAND_TOLERANZ_S

    def spiele_kurz(self):
        """Für „Zuletzt gespielt“ (Studio, Franzis Gespräch): Favoriten, dann zuletzt gespielt - wie bisher /api/retro."""
        k, stat = self.sichtbar(), self.spielzeit.schnappschuss()
        alle = [{"system": e["system"], "rom": e["rom"], "name": e["name"], "zuletzt": self._zuletzt(e, stat),
                 "anzahl": e["anzahl"], "favorit": e["favorit"]} for e in k["spiele"].values()]
        favoriten = [s for s in alle if s["favorit"]]
        zuletzt = sorted((s for s in alle if s["zuletzt"]), key=lambda s: s["zuletzt"], reverse=True)
        aus = []
        for s in favoriten + zuletzt:
            if s not in aus:
                aus.append(s)
        return aus[:6]

    def bereich(self):
        """Alles für den Retro-Bereich der Startseite in einer Antwort (eine Anfrage beim Öffnen)."""
        jetzt = self.hub.uhr()
        if not self.da():
            return {"da": False}
        shop = self.hub.retroshop.uebersicht()
        k, stat, e = self.sichtbar(), self.spielzeit.schnappschuss(), self.einst()
        tv = {sid: self._tv(x, stat, jetzt) for sid, x in k["spiele"].items()}
        nach_zeit = sorted((x for x in tv.values() if x["zuletzt"]), key=lambda x: x["zuletzt"], reverse=True)
        weiter = dict(nach_zeit[0], stand=self.stand_da(nach_zeit[0]["id"])) if nach_zeit else None
        lieblinge = [tv[i] for i in e["lieblinge"] if i in tv]
        lieblinge += [x for sid, x in tv.items() if k["spiele"][sid]["favorit"] and x not in lieblinge]
        if not lieblinge:                                 # noch keine ausgesucht: die meistgespielten
            lieblinge = sorted((x for x in tv.values() if x["s"] >= 600), key=lambda x: -x["s"])[:4]
            auto = True
        else:
            auto = False
        systeme = []
        for s in sorted(k["systeme"].values(), key=lambda s: (-s["anzahl"], s["name"])):
            mit_bild = [x for x in tv.values() if x["system"] == s["id"] and x["bild"]]
            meist = max(mit_bild, key=lambda x: (x["s"], x["zuletzt"], x["name"]), default=None)
            systeme.append(dict(s, cover=meist["id"] if meist else ""))
        # v9: „Zu zweit“ der Spiele-Bibliothek, Meistgespieltes zuerst
        zweit = sorted((x for x in tv.values() if retro_mod.zu_zweit(x["spieler"])), key=lambda x: (-x["s"], x["name"].casefold()))
        return {"da": True, "anzahl": len(tv), "weiter": weiter, "zweit": zweit[:ZWEIT_MAX], "lieblinge": lieblinge[:12], "lieblinge_auto": auto,
                "zuletzt": [x for x in nach_zeit if not weiter or x["id"] != weiter["id"]][:ZULETZT_MAX],
                "systeme": systeme, "rekorde_an": e["rekorde"], "abzeichen": self.abzeichen.kurz(),
                "rekorde": retro_mod.rekorde(stat, k, jetzt) if e["rekorde"] else None,
                "laeuft": (stat.get("laufend") or {}).get("id"),
                "shop": {"offen": shop["offen"], "diamanten": shop["diamanten"]} if shop["an"] else None}

    def system_liste(self, system):
        if not retro_mod.SYSTEM_ID.fullmatch(system or ""):
            raise ValueError("Dieses System gibt es nicht.")
        jetzt = self.hub.uhr()
        k, stat = self.sichtbar(), self.spielzeit.schnappschuss()
        if system not in k["systeme"]:
            raise ValueError("Dieses System gibt es nicht.")
        spiele = sorted((self._tv(x, stat, jetzt) for x in k["spiele"].values() if x["system"] == system),
                        key=lambda x: x["name"].casefold())
        return {"system": k["systeme"][system], "spiele": spiele}

    def bild(self, spiel_id, eltern=False):
        """(Pfad, Typ) des Covers - nur Bilder, die in der Spieleliste stehen (das Kind nennt nur die Spiel-ID)."""
        k = self.katalog() if eltern else self.angebot()                     # 9.2: auch die Cover im Schaufenster
        e = k["spiele"].get(spiel_id or "")
        pfad = (e or {}).get("bild")
        if not pfad:
            return None
        try:
            if os.path.getsize(pfad) > retro_mod.BILD_MAX:
                return None
        except OSError:
            return None
        return pfad, retro_mod.BILD_TYPEN[pfad.rsplit(".", 1)[1].lower()]

    # -------------------------------------------------------------- Starten
    def starten(self, system, rom, weiter=False):
        """Ein Spiel direkt starten (fernsehfranzi-spiel.service → runcommand wie EmulationStation).
        Nur Spiele aus dem Katalog, nicht ausgeblendet; Regeln wie die Kachel „Games“ (Zeitkonto, Erst-dann, Laune)."""
        hub = self.hub
        spiel_id = "%s/%s" % (system, rom)
        if spiel_id not in self.sichtbar()["spiele"]:
            if spiel_id in self.angebot()["spiele"]:
                return False, "Dieses Spiel gehört dir noch nicht. Du findest es im Shop."
            if spiel_id in self.katalog()["spiele"]:
                return False, "Dieses Spiel haben Mama oder Papa gerade ausgeblendet."
            return False, "Dieses Spiel gibt es nicht."
        app = hub.app("games")
        if app is None or app.get("aktiv", True) is False:
            return False, "Retro-Spiele sind gerade ausgeschaltet. Bitte Mama oder Papa fragen."
        if (hub.wartung() or {}).get("rest_s"):
            return False, "Der Fernseher wird gerade aktualisiert. Bitte warten."
        if hub.gesperrt:
            return False, hub.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        ok, grund, _ = hub._start_app(app, hub.uhr(), bool(hub.uhr_sicher()))
        if not ok:
            return False, grund
        laden = bool(weiter) and self.stand_da(spiel_id)
        daten.schreibe_json(hub._pfad("spiel-start.json"), {"system": system, "rom": rom})
        if not hub.system.spiel("start"):
            return False, "Das Spiel startet gerade nicht. Bitte Mama oder Papa holen."
        with hub.lock:
            hub.aktuell = "games"
            hub.letzte_eingabe = hub.monoton()
        hub._zuletzt_merken("games")
        if laden and hasattr(hub.system, "retroarch_status"):
            t = threading.Thread(target=retro_mod.stand_laden, args=(hub.system.retroarch_status, hub.system.retroarch),
                                 name="retro-weiter", daemon=True)
            t.start()
        log.info("Retro-Spiel gestartet: %s%s", spiel_id, " (mit Spielstand)" if laden else "")
        return True, "Weiter geht's!" if laden else "Los geht's!"

    # -------------------------------------------------------------- Franzi
    def franzi_lage(self, jetzt):
        """{"name", "min", "gerade"} - das Spiel, bei dem das Kind heute am längsten war (ab 5 min), oder None."""
        if not self.einst()["franzi"]:
            return None
        stat = self.spielzeit.schnappschuss()
        bei = retro_mod.heute_bei(stat, self.katalog(), jetzt)
        if not bei:
            return None
        letzte = stat.get("letzte") or {}
        ende = retro_mod.aus_es_zeit(letzte.get("ende", ""))
        bei["gerade"] = bool(ende and 0 <= (jetzt - ende).total_seconds() <= FRANZI_GERADE_S and letzte.get("s", 0) >= 300)
        return bei

    # -------------------------------------------------------------- Eltern
    def neu_suchen(self, eltern=False):
        """9.1.2, Knopf „Neue Spiele suchen“: liest alle Spielordner neu ein und holt fehlende Bilder. Gemeldet wird, was seit dem
        letzten Drücken dazukam (beim ersten Mal nur die Anzahl) - von selbst Erschienenes zählt also mit."""
        if not self.da():
            raise ValueError("RetroPie ist auf diesem Fernseher nicht eingerichtet.")
        alle = self.katalog(zwingen=True)["spiele"]
        pfad = os.path.join(self.hub.ordner, "retro-bekannt.json")
        bekannt = daten.lies_json(pfad, None)
        daten.schreibe_json(pfad, sorted(alle))
        sicht = alle if eltern else self.angebot()["spiele"]
        neu = sorted((e["name"] for i, e in sicht.items() if isinstance(bekannt, list) and i not in set(bekannt)), key=str.casefold)
        bilder = False
        if any(not e["bild"] for e in alle.values()) and (neu or time.time() - (self.hub.scraper_status().get("ende") or 0) > 600):
            try:
                self.hub.scraper_starten()
                bilder = True
            except (ValueError, OSError) as fehler:        # läuft schon oder kein Netz - die Spiele sind trotzdem da
                log.info("Bilder-Abruf nicht gestartet: %s", fehler)
        log.info("Neue Spiele gesucht: %d da, %d neu.", len(alle), len(neu))
        text = ("%d neue Spiele: " % len(neu) if len(neu) > 1 else "Neu: ") + ", ".join(neu[:4]) + (" …" if len(neu) > 4 else "") if neu \
            else "%s – %d Spiele sind da." % ("Nichts Neues" if isinstance(bekannt, list) else "Alles eingelesen", len(sicht))
        return {"anzahl": len(sicht), "neu": neu[:50], "bilder": bilder, "meldung": text}

    def eltern(self):
        jetzt = self.hub.uhr()
        if not self.da():
            return {"da": False, "einstellungen": self.einst()}
        k, e, stat = self.katalog(), self.einst(), self.spielzeit.schnappschuss()
        aus_sys, aus_spiele, lieb = set(e["systeme_aus"]), set(e["spiele_aus"]), set(e["lieblinge"])
        systeme = [dict(s, aus=s["id"] in aus_sys) for s in sorted(k["systeme"].values(), key=lambda s: s["name"])]
        spiele = sorted(({"id": x["id"], "name": x["name"], "system": x["system"], "bild": bool(x["bild"]),
                          "aus": x["id"] in aus_spiele, "liebling": x["id"] in lieb, "favorit": x["favorit"],
                          "s": int((stat["spiele"].get(x["id"]) or {}).get("s", 0))} for x in k["spiele"].values()),
                        key=lambda x: (x["system"], x["name"].casefold()))
        return {"da": True, "einstellungen": e, "systeme": systeme, "spiele": spiele,
                "statistik": retro_mod.eltern_statistik(stat, k, jetzt)}

    def eltern_speichern(self, neu):
        if isinstance(neu, dict) and "shop" not in neu:                       # ältere Eltern-Seite im Browser: Shop bleibt, wie er ist
            neu = dict(neu, shop=self.einst()["shop"])
        neu = retro_mod.pruefe(neu)
        hub = self.hub
        with hub.lock:
            hub.einstellungen["retro"] = neu
            hub.einstellungen_schreiben()
        log.info("Retro-Auswahl der Eltern: %d Systeme aus, %d Spiele aus, %d Lieblinge.",
                 len(neu["systeme_aus"]), len(neu["spiele_aus"]), len(neu["lieblinge"]))
        return neu
