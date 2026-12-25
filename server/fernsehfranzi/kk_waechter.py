"""FernsehFranzi 9.0.6 - Am Fernseher ist in der Klassenkiste nur das Kind angemeldet, nie ein Erwachsener.

Die Sitzung der Eltern (klassenkiste.py) liegt nur auf dem Server und erreicht den Browser des Fernsehers nicht. Meldet sich aber
jemand direkt am Fernseher mit einem Eltern- oder Lehrkraft-Konto an, bliebe es dort offen. Deshalb: Solange die Klassenkiste am
Fernseher offen ist, fragt der Server mit der Anmeldung des Fernsehers einmal, wem sie gehört (``GET /api/auth/me``, nur lesen).
Ist es kein Kind, vergisst der Fernseher diese Anmeldung (Auftrag „kk_abmelden“), zeigt die Startseite und die Eltern erfahren es.

Die Klassenkiste selbst wird erst wieder gefragt, wenn sich die Anmeldung geändert hat. Gemerkt wird davon nur eine Prüfsumme, im Speicher.
"""
import hashlib
import logging
import threading

log = logging.getLogger("fernsehfranzi.kk_waechter")

APP = "klassenkiste"
ALLE_S = 20                    # so oft schaut er nach, ob sich die Anmeldung am Fernseher geändert hat
WER = {"parent": "ein Eltern-Konto", "teacher": "ein Lehrkraft-Konto"}
AM_TV = "In der Klassenkiste war ein Konto für Erwachsene angemeldet. Melde dich dort mit deinem eigenen Konto an."
AN_ELTERN = ("🏫 Am Fernseher war in der Klassenkiste %s angemeldet. Ich habe es dort abgemeldet, damit euer Kind nicht an die "
             "Eltern-Funktionen kommt. Am Fernseher bitte nur mit dem Konto des Kindes anmelden.")


class Waechter:
    def __init__(self, hub):
        self.hub, self.sofort = hub, False                       # sofort: nur Tests, alles im selben Faden
        self._ab, self._laeuft, self._kind = 0.0, False, ""      # _kind: Prüfsumme der Anmeldung, die sicher dem Kind gehört

    def tick(self):
        if self.hub.aktuell != APP:
            self._ab = 0.0
            return
        if self._laeuft or self.hub.monoton() < self._ab:
            return
        self._ab, self._laeuft = self.hub.monoton() + ALLE_S, True
        if self.sofort:
            self._lauf()
        else:
            threading.Thread(target=self._lauf, daemon=True, name="kk-waechter").start()

    def _lauf(self):
        try:
            self.pruefen()
        except ValueError as fehler:                              # nicht angemeldet, Fernseher beschäftigt, Netz weg: später wieder
            log.debug("Klassenkiste am Fernseher: %s", fehler)
        except Exception:   # noqa: BLE001 - der Inhalt kommt von außen
            log.exception("Klassenkiste am Fernseher")
        finally:
            self._laeuft = False

    def pruefen(self):
        """True, wenn eine fremde Anmeldung entfernt wurde."""
        basis, cookie = self.hub.kk_cookie_frisch()
        marke = hashlib.sha256(cookie.encode("utf-8")).hexdigest()
        if marke == self._kind:
            return False
        antwort = self.hub.klassenkiste_json("/api/auth/me")
        profil = antwort.get("profile") if isinstance(antwort, dict) else None
        rolle = profil.get("role") if isinstance(profil, dict) else None
        if not rolle:
            return False                                          # Anmeldeseite: noch niemand da
        if rolle == "student":
            self._kind = marke
            return False
        self._kind = ""
        log.warning("Klassenkiste: Am Fernseher war kein Kind angemeldet - Anmeldung entfernt.")
        self.hub.kk_abmelden(basis)
        self.hub.melde("🏫 " + AM_TV)
        self.hub.telegram.melde_eltern("schule", AN_ELTERN % WER.get(rolle, "ein Konto für Erwachsene"))
        return True
