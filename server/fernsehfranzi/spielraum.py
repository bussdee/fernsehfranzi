"""Spielraum mit Handys: öffnen, beitreten (mit Bremse), Zustand, Aktionen, schließen.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import logging
import secrets
import threading
from . import qr
from . import raum as raum_mod

log = logging.getLogger("fernsehfranzi.hub")


class Spielraum:
    def __init__(self, hub):
        self.hub = hub
        self.neigung_neu = threading.Condition()       # 8.0.148: weckt den Neigungs-Strom des Fernsehers
        self._neigung_aktiv = 0.0

    # ---------------------------------------------------------- 8.0.148: Neige-Steuerung
    def raum_neigen(self, geheim, x, y):
        """Handy schickt seinen Lenkwert (bis ~12-mal je Sekunde) - schlank: kein Zustand zurück, keine neue Version."""
        with self.hub._raum_lock:
            sid = self.raum_spieler(geheim)
            self.hub.raum.neigen(sid, x, y)
            signal = self.hub.raum.signal_fuer(sid)      # 9.1.2: Rückmeldung (Vibration) reist mit der Antwort zurück
        with self.neigung_neu:
            self.neigung_neu.notify_all()
        jetzt = self.hub.monoton()
        if jetzt - self._neigung_aktiv >= 1.0:           # „am Handy wird gespielt“ höchstens einmal je Sekunde melden
            self._neigung_aktiv = jetzt
            with self.hub.lock:
                self.hub.letzte_eingabe = jetzt
        return signal

    def raum_sensor(self, geheim, daten):
        """9.1.2: Das Handy meldet, ob Neigen geht. Der Grund steht im Protokoll - so lässt sich ein gesperrter Sensor belegen."""
        with self.hub._raum_lock:
            sid = self.raum_spieler(geheim)
            self.hub.raum.sensor(sid, daten.get("stand"))
            grund = raum_mod._sauber(daten.get("grund"), 120)
            log.info("Handy-Sensor von %s: %s%s", self.hub.raum.spieler[sid]["name"], daten.get("stand"), " (%s)" % grund if grund else "")

    def raum_neigungen(self):
        """(Stand, {sid: [x, y]}) oder (None, None), wenn kein Raum offen ist."""
        with self.hub._raum_lock:
            r = self.hub.raum
            return (None, None) if r is None else ((id(r), r.neigung_nr), r.neigungen())

    def raum_neigung_warten(self, stand, hoechstens_s):
        """Wartet, bis sich eine Neigung seit `stand` geändert hat (oder die Zeit um ist)."""
        def anders():
            r = self.hub.raum
            return r is None or (id(r), r.neigung_nr) != stand
        with self.neigung_neu:
            self.neigung_neu.wait_for(anders, timeout=hoechstens_s)

    def raum_oeffnen(self):
        """Neuer Spielraum (oder der offene). Nur wenn die Eltern Handy-Spiele erlaubt haben und die App gerade geht."""
        if not self.hub.handyspiele()["aktiv"]:
            raise ValueError("Handy-Spiele sind ausgeschaltet. Mama oder Papa können sie auf der Eltern-Seite einschalten.")
        ok, grund, _ = self.hub.konto.darf_starten(self.hub.app("spiel-handys"), self.hub.uhr(), uhr_sicher=bool(self.hub.uhr_sicher()))
        if not ok or self.hub.gesperrt:
            raise ValueError(grund if not ok else (self.hub.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."))
        with self.hub._raum_lock:
            if self.hub.raum is None:
                quiz = (self.hub.einstellungen.get("inhalte") or {}).get("quiz") or []
                self.hub.raum = raum_mod.Raum(self.hub.einstellungen.get("name") or "Fernseher", eigene_fragen=quiz,
                                          handy_mikro=self.hub.heimnetz_tls(),
                                          monoton=self.hub.monoton)
                log.info("Spielraum geöffnet (Code %s).", self.hub.raum.code)
            return self.hub.raum_tv()

    def _sieg_melden(self, r):
        """8.1: Gewinnt das Kind am Fernseher ein Handy-Spiel (Platz 1 allein), zählt das für den Sticker „Duell-Sieg“."""
        letztes = r.letztes
        if not letztes or getattr(r, "sieg_geprueft", None) is letztes:
            return
        r.sieg_geprueft = letztes
        liste = letztes.get("rangliste") or []
        if len(liste) >= 2 and liste[0]["id"] == "tv" and liste[0]["punkte"] > liste[1]["punkte"]:
            try:
                self.hub.familie.erfolg("duell", 1)
            except ValueError:
                log.exception("Sticker „Duell-Sieg“")

    def raum_adresse(self):
        return "%s://%s:%d" % (self.hub.heimnetz_schema(), self.hub._eigene_ip(), self.hub.handyspiele()["port"])

    def raum_tv(self, striche_ab=None):
        with self.hub._raum_lock:
            if self.hub.raum is None:
                raise ValueError("Es ist gerade kein Spielraum offen.")
            self.hub.raum.tick()                       # der Fernseher fragt oft - so laufen Zeiten und Runden flüssig
            self._sieg_melden(self.hub.raum)
            z = self.hub.raum.tv_zustand()
            adresse = self.hub.raum_adresse()
            z["adresse"], z["qr"] = adresse, qr.svg("%s/mitspielen?r=%s" % (adresse, self.hub.raum.token))
            if striche_ab is not None and isinstance(self.hub.raum.spiel, raum_mod.MalenRaten):
                z["striche"] = self.hub.raum.spiel.striche_ab(striche_ab)
            return z

    def raum_tv_aktion(self, daten):
        with self.hub._raum_lock:
            if self.hub.raum is None:
                raise ValueError("Es ist gerade kein Spielraum offen.")
            self.hub.raum.tv_aktion(daten if isinstance(daten, dict) else {})

    def raum_beitreten(self, schluessel, name, symbol, leicht, absender=""):
        with self.hub._raum_lock:
            jetzt = self.hub.monoton()
            liste = [t for t in self.hub._raum_fehlversuche.get(absender, []) if jetzt - t < self.hub.RAUM_VERSUCHE_FENSTER]
            self.hub._raum_fehlversuche[absender] = liste
            if len(liste) >= self.hub.RAUM_VERSUCHE:
                raise ValueError("Zu viele falsche Versuche – bitte eine Minute warten und dann den QR-Code scannen.")
            r = self.hub.raum
            if r is None or not schluessel or not (secrets.compare_digest(str(schluessel), r.token) or
                                                     secrets.compare_digest(str(schluessel).upper(), r.code)):
                liste.append(jetzt)
                if len(self.hub._raum_fehlversuche) > 200:              # nie unbegrenzt wachsen
                    self.hub._raum_fehlversuche = {absender: liste}
                raise ValueError("Diesen Spielraum gibt es nicht (mehr). Bitte den QR-Code am Fernseher neu scannen.")
            sid, geheim = r.beitreten(name, symbol, leicht)
            log.info("Spielraum: %s ist dabei.", r.spieler[sid]["name"])
            return {"geheim": geheim, "id": sid}

    def raum_spieler(self, geheim):
        with self.hub._raum_lock:
            sid = self.hub.raum.spieler_von(geheim) if self.hub.raum else None
            if sid is None:
                raise ValueError("Du bist nicht (mehr) im Spielraum.")
            return sid

    def raum_zustand(self, geheim):
        with self.hub._raum_lock:
            sid = self.raum_spieler(geheim)
            self.hub.raum.tick()
            return dict(self.hub.raum.zustand_fuer(sid), bewegung=self.hub.handyspiele()["bewegung"])

    def raum_aktion(self, geheim, daten):
        with self.hub._raum_lock:
            sid = self.raum_spieler(geheim)
            self.hub.raum.aktion(sid, daten if isinstance(daten, dict) else {})
            zustand = dict(self.hub.raum.zustand_fuer(sid), bewegung=self.hub.handyspiele()["bewegung"])
        with self.hub.lock:
            self.hub.letzte_eingabe = self.hub.monoton()    # am Handy wird gespielt = aktiv (fürs Zeitkonto)
        return zustand

    def raum_schliessen(self, grund=""):
        with self.hub._raum_lock:
            if self.hub.raum is not None:
                log.info("Spielraum geschlossen%s.", (" (%s)" % grund) if grund else "")
            self.hub.raum = None
        if grund:
            self.hub.auftrag("hinweis", text=grund)

    def raum_tick(self):
        with self.hub._raum_lock:
            if self.hub.raum is None:
                return
            if self.hub.monoton() - self.hub.raum.geoeffnet > raum_mod.RAUM_MAX_S:
                grund = "Die Handy-Spiele sind nach zwei Stunden beendet."
            elif not self.hub.handyspiele()["aktiv"]:
                grund = "Handy-Spiele wurden ausgeschaltet."
            else:
                ok, grund, _ = self.hub.konto.darf_starten(self.hub.app("spiel-handys"), self.hub.uhr(), uhr_sicher=bool(self.hub.uhr_sicher()))
                grund = None if ok and not self.hub.gesperrt else (grund or "Der Fernseher ist gerade gesperrt.")
            if grund is None:
                try:
                    self.hub.raum.tick()
                except Exception:   # noqa: BLE001 - ein Spielfehler darf den Takt nie stören
                    log.exception("Spielraum")
                return
        self.hub.raum_schliessen(grund)
