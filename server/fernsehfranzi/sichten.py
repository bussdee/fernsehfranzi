"""FernsehFranzi 9 - Sicht auf eine Person, die gerade nicht am Fernseher ist.

Mein Tag und Erinnerungen laufen für alle Profile weiter, und eine Antwort der Eltern trifft die Person, die gefragt hat. Der Hub
trägt nur die Stände des aktiven Profils. ``Sicht`` sieht für Mein Tag aus wie der Hub, nimmt die Stände aber von der ruhenden Person:
aus dem Speicher (``Profile._beiseite``) oder einmal von der Platte. Was die Sicht nicht kennt, gibt es nicht - so gerät nie
etwas vom aktiven Profil hinein.
"""
import logging
import os

from . import daten, familie, meintag_verwaltung, zeitkonto

log = logging.getLogger("fernsehfranzi.sichten")

TAKT_S = 20
GERAET = frozenset(("uhr", "monoton", "lock", "telegram", "postfaecher", "profile", "schlafen", "nachtruhe", "nachthimmel", "_dunkel_bis",
                    "cec_befehl", "aufwachen", "fuer_wen"))
PERSON = frozenset(("meintag_zustand", "_meintag_erledigt", "diamanten"))


class _Nachricht:
    """Steht in der Sicht an der Stelle von ``hub.familie``: Meldungen gehen an diese Person."""

    def __init__(self, hub, pid):
        self._hub, self._pid = hub, pid

    def nachricht(self, text, **mehr):
        return self._hub.familie.nachricht(text, profil=self._pid, **mehr)


class Sicht:
    def __init__(self, hub, pid, stand):
        self.__dict__.update(_hub=hub, pid=pid, _stand=stand, familie=_Nachricht(hub, pid))
        self.__dict__["meintag_verwaltung"] = meintag_verwaltung.MeintagVerwaltung(self)

    def __getattr__(self, name):
        if name in PERSON:
            return self._stand[name]
        if name in GERAET:
            return getattr(self._hub, name)
        raise AttributeError("Sicht auf ein ruhendes Profil: „%s“ gibt es hier nicht." % name)

    def __setattr__(self, name, wert):
        if name in PERSON:
            self._stand[name] = wert
        elif name in GERAET:
            setattr(self._hub, name, wert)
        else:
            raise AttributeError("Sicht auf ein ruhendes Profil: „%s“ lässt sich nicht setzen." % name)

    @property
    def einstellungen(self):
        return self._hub.profile.ablage.zusammen(self.pid)

    def _pfad(self, name):
        return os.path.join(self._hub.profile.ablage.ordner_von(self.pid), name)

    def _regeln(self):
        return zeitkonto.neue_regeln(self.einstellungen.get("zeit") or {})

    def _ferien_heute(self, jetzt):
        try:
            return zeitkonto.in_ferien(jetzt.date(), self._regeln())
        except (KeyError, TypeError, ValueError):
            return False

    def meintag(self):
        return self.meintag_verwaltung.meintag()

    def _meintag_speichern(self):
        self.meintag_verwaltung._meintag_speichern()


class Sichten:
    def __init__(self, hub):
        self.hub = hub
        self._platte = {}                    # Profil -> Stände, die seit dem Start noch nicht im Hub waren
        self._zuletzt = float("-inf")
        self._gemeldet = set()

    def von(self, pid):
        """Der Hub selbst (aktives Profil) oder eine Sicht. ValueError: Das Profil ist beschädigt."""
        ab, hub = self.hub.profile.ablage, self.hub
        if pid == ab.aktiv_id:
            return hub
        with hub.lock:
            ab.person(pid)
            if pid in ab.defekt:
                raise ValueError("Die Daten dieses Profils sind beschädigt.")
            stand = hub.profile.stand_von(pid) or self._platte.get(pid)
            if stand is None:
                mz = daten.lies_json(os.path.join(ab.ordner_von(pid), "meintag.json"), {}) or {}
                stand = self._platte[pid] = {"meintag_zustand": mz, "_meintag_erledigt": set(),
                                             "diamanten": hub.profile.diamanten_laden(mz, pid)}
            return Sicht(hub, pid, stand)

    def vergessen(self, pid):
        """Die Person kommt an den Fernseher (oder ihr Profil ist weg). Rückgabe: woran heute schon erinnert wurde."""
        return (self._platte.pop(pid, None) or {}).get("_meintag_erledigt") or set()

    def takt(self, jetzt):
        """Mein Tag und Erinnerungen der Personen, die gerade nicht schauen. Das aktive Profil bedient der Hub selbst."""
        if self.hub.monoton() - self._zuletzt < TAKT_S:
            return
        self._zuletzt = self.hub.monoton()
        for pid in self.hub.postfaecher.ids():
            if pid == self.hub.profile.ablage.aktiv_id:
                continue
            try:
                with self.hub.lock:
                    s = self.von(pid)
                    if s is self.hub:
                        continue
                    for er, schluessel in familie.erinnerungen_faellig(familie.einstellungen_aus(s.einstellungen)["erinnerungen"], jetzt, s._regeln()):
                        s.familie.nachricht(er["text"], quelle="Erinnerung", bleibt=True, klang=er.get("klang"), wecken=True, schluessel=schluessel)
                s.meintag_verwaltung._meintag_takt(jetzt)
                self._gemeldet.discard(pid)
            except Exception as fehler:   # noqa: BLE001 - ein Profil stört nie die anderen
                if pid not in self._gemeldet:
                    self._gemeldet.add(pid)
                    log.warning("Profil %s: Mein Tag und Erinnerungen ruhen (%s).", pid, fehler)
