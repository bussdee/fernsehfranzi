"""Wecker: Liste, nächster Termin, Klingeln, Testen, Töne.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import logging
from . import hoerbuch
from . import wecker as wecker_mod
from datetime import timedelta

log = logging.getLogger("fernsehfranzi.hub")


class Weckerverwaltung:
    def __init__(self, hub):
        self.hub = hub

    def wecker_naechster(self):
        """8.0.90: nächster Wecker für die Eltern-Seite: {"zeit": ISO, "nr", "uhr"} oder None."""
        n = wecker_mod.naechster_eintrag(self.hub.wecker(), self.hub.uhr(), frei_am=self.hub._frei_am)
        return {"zeit": n[0].isoformat(timespec="minutes"), "nr": n[1]["nr"], "uhr": n[1]["zeit"]} if n else None

    def wecker_bald(self, jetzt=None):
        """Nächster Wecker (Beginn mit Sonnenaufgang), wenn er in den nächsten 18 Stunden liegt - sonst None."""
        jetzt = jetzt or self.hub.uhr()
        naechster = wecker_mod.naechster(self.hub.wecker(), jetzt, frei_am=self.hub._frei_am)
        return naechster if naechster and naechster - jetzt <= self.hub.WECKER_VORLAUF else None

    # ------------------------------------------------------------ Wecker (3.5)
    def wecker(self):
        return wecker_mod.einstellungen(self.hub.einstellungen.get("wecker"))

    def wecker_toene(self):
        """Wecktöne aus dem FileBrowser-Ordner (nur die Dateien in der obersten Ebene)."""
        link = self.hub.wecker()["toene"]
        if not link:
            return []
        try:
            return [t["pfad"] for t in hoerbuch.liste(link, "")["titel"]]
        except hoerbuch.HoerbuchFehler as fehler:
            log.warning("Wecktöne: %s", fehler)
            return []

    def wecker_ton_adresse(self, pfad):
        link = self.hub.wecker()["toene"]
        if not link:
            raise ValueError("Es ist kein Weckton-Ordner eingerichtet.")
        return hoerbuch.datei_adresse(link, pfad)

    def wecker_liste_setzen(self, liste):
        """Vom Kind am Fernseher: nur die Wecker selbst - die Grenzen der Eltern gelten (frühestens, Lautstärke).
        8.1: nicht, wenn die Eltern den Wecker aus- oder das Stellen abgeschaltet haben; ihr „wann“/„aus_am“ bleibt."""
        w = self.hub.wecker()
        if not w["aktiv"]:
            raise ValueError("Mama oder Papa haben den Wecker gerade ausgeschaltet.")
        if not w.get("kind_darf", True):
            raise ValueError("Den Wecker stellen gerade Mama oder Papa – du kannst ihn hier nur ansehen.")
        if not isinstance(liste, list):
            raise ValueError("Wecker: Liste fehlt.")
        alt = {e.get("nr"): e for e in w["liste"]}
        neu = []
        for e in liste:
            e = dict(e) if isinstance(e, dict) else e
            vorher = alt.get(e.get("nr")) if isinstance(e, dict) else None
            if vorher:
                for feld in ("wann", "aus_am"):                      # Sache der Eltern
                    if feld in vorher:
                        e[feld] = vorher[feld]
                    else:
                        e.pop(feld, None)
            elif isinstance(e, dict):
                e.pop("aus_am", None)
            neu.append(e)
        w["liste"] = neu
        self.hub.einstellungen_aendern({"wecker": w})

    def _wecker_takt(self, jetzt):
        w = self.hub.wecker()
        faellig = wecker_mod.faellig(w, jetzt, self.hub._wecker_erledigt, frei_am=self.hub._frei_am)
        if self.hub._schlummer and jetzt >= self.hub._schlummer[0]:
            faellig.append(self.hub._schlummer[1])
            self.hub._schlummer = None
        if faellig and not self.hub.wecker_laeuft:
            self.hub._klingeln(w, faellig[0], jetzt)
        t_ = getattr(self.hub, "_wecker_test", None)                         # 8.0.60: Test nach dem Schnell-Sonnenaufgang
        if t_ and self.hub.monoton() >= t_[0] and not self.hub.wecker_laeuft:
            self.hub._wecker_test = None
            self.hub._klingeln(w, t_[1], jetzt, test=True)
        for eintrag, minuten in wecker_mod.sonnenaufgang_faellig(w, jetzt, self.hub._wecker_erledigt, frei_am=self.hub._frei_am):
            log.info("Wecker %s: Sonnenaufgang (%d min).", eintrag["zeit"], minuten)
            self.hub.nachtruhe, self.hub.nachthimmel, self.hub._dunkel_bis, self.hub._hoerbuch_spielt_bis = False, False, 0, 0
            self.hub.schlafen = False
            self.hub.cec_befehl("an")
            self.hub._sonne_ton = eintrag.get("szene_ton", "")                 # 8.0.30: eigener Klang (Weckton-Ordner)
            # 8.0.39: schon zum Sonnenaufgang die Weck-Lautstärke (die Szene wird im Browser in Stufen lauter);
            # der alte Wert kommt nach dem Wecker zurück
            vorher = self.hub.system.lautstaerke_setzen(wecker_mod.lautstaerke(w, eintrag))
            if getattr(self.hub, "_sonne_vorher", None) is None:
                self.hub._sonne_vorher = vorher
            self.hub.auftrag("sonne", minuten=minuten, szene=eintrag.get("szene", "huegel"))
        if len(self.hub._wecker_erledigt) > 50:
            self.hub._wecker_erledigt = set(list(self.hub._wecker_erledigt)[-20:])

    def wecker_testen(self, nr):
        """8.0.60: Eltern-Seite „▶ testen“: Sonnenaufgang dieses Weckers im Schnelldurchlauf (1 Minute, falls eingestellt), dann
        klingelt er mit seinen Einstellungen. Keine Telegram-Meldung, die eingestellte Weckzeit bleibt unberührt."""
        eintrag = next((e for e in self.hub.wecker()["liste"] if e.get("nr") == nr), None)
        if eintrag is None:
            raise ValueError("Diesen Wecker gibt es nicht.")
        w, jetzt = self.hub.wecker(), self.hub.uhr()
        if eintrag.get("sonne"):
            self.hub.schlafen, self.hub.nachtruhe = False, False
            self.hub.cec_befehl("an")
            self.hub._sonne_ton = eintrag.get("szene_ton", "")
            vorher = self.hub.system.lautstaerke_setzen(wecker_mod.lautstaerke(w, eintrag))
            if getattr(self.hub, "_sonne_vorher", None) is None:
                self.hub._sonne_vorher = vorher
            self.hub.auftrag("sonne", minuten=1, szene=eintrag.get("szene", "huegel"))
            self.hub._wecker_test = (self.hub.monoton() + 60, eintrag)
        else:
            self.hub._klingeln(w, eintrag, jetzt, test=True)
        log.info("Wecker %s: Test von der Eltern-Seite.", eintrag.get("zeit"))
        return {"ok": True}

    def wecker_aktion(self, aktion):
        """Vom Weckbildschirm: schlummern (5 min) oder aus."""
        if aktion not in ("schlummern", "aus"):
            raise ValueError("aktion muss schlummern oder aus sein.")
        laeuft = self.hub.wecker_laeuft
        if not laeuft:
            return
        self.hub.wecker_laeuft = None
        if laeuft.get("vorher") is not None:
            self.hub.system.lautstaerke_setzen(laeuft["vorher"])
        if aktion == "aus" and not laeuft.get("test"):
            self.hub.telegram.melde_eltern("wecker", "⏰ Der Wecker (%s Uhr) wurde ausgeschaltet." % laeuft.get("zeit", "?"))
            self.hub.franzi_erlebnis("aufstehen")                              # 8.0.27
        if aktion == "schlummern" and not laeuft.get("test"):          # 8.0.60: ein Test schlummert nicht nach
            eintrag = next((e for e in self.hub.wecker()["liste"] if e["nr"] == laeuft["nr"]), None)
            if eintrag:
                self.hub._schlummer = (self.hub.uhr() + timedelta(minutes=wecker_mod.SCHLUMMERN_MIN), eintrag)
        log.info("Wecker: %s.", aktion)
