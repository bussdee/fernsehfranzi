"""FernsehFranzi 3.5 - Gutschein-Codes.

Die Eltern legen 6-stellige Codes an und drucken sie aus; das Kind löst sie am Fernseher ein.
- "normal":    +X Minuten Spielzeit (Bildschirm- und Gaming-Zeit), nur außerhalb von Sperrzeiten einlösbar
- "bildschirm": +X Minuten nur Bildschirmzeit (Filme, Musik … - nicht für Spiele mit Gaming-Zeit), 8.0.4
- "besonders": X Minuten lang gehen alle Apps (auch in Sperrzeiten) und nichts zählt
- "gaming"/"internet"/"multimedia": 8.1 - +X Minuten nur für Spiele / Internet / Filme & Videos (kostet die übrige
                Bildschirmzeit nicht), nur außerhalb von Sperrzeiten einlösbar
- "nachrichten": 8.0.18 VIP - heute X Nachrichten mehr im Messenger
- "vip":        8.0.18 VIP - X Minuten lang mit Freunden schreiben und lesen, auch in Sperrzeiten
                8.0.49: dazu optional "nachrichten" = so viele Nachrichten mehr (Anzahl & Zeit)
Jeder Code gilt einmal. Gegen Raten: nach 5 falschen Codes 10 Minuten Pause.
Datei: gutscheine.json im Datenordner.
"""
import secrets

from . import daten

ARTEN = ("normal", "bildschirm", "gaming", "internet", "multimedia", "besonders", "nachrichten", "vip")
ZEIT_ARTEN = {"normal": "alle", "bildschirm": "bildschirm", "gaming": "gaming", "internet": "internet",
              "multimedia": "multimedia"}          # 8.1: Gutschein-Art -> Zeit-Art (zeitkonto.TOEPFE)
FEHLER_MAX = 5
PAUSE_S = 10 * 60
HOECHSTENS = 100            # offene Codes


class Gutscheine:
    def __init__(self, pfad):
        self.pfad = pfad
        self.daten = daten.lies_json(pfad, {}) or {}
        self.daten.setdefault("codes", [])
        self.daten.setdefault("fehler", 0)
        self.daten.setdefault("pause_bis", 0)

    def _speichern(self):
        daten.schreibe_json(self.pfad, self.daten)

    def liste(self):
        return [dict(c) for c in self.daten["codes"]]

    def erstellen(self, art, minuten, anzahl, jetzt, nachrichten=0):
        if art not in ARTEN:
            raise ValueError("Art: Spielzeit, Bildschirmzeit, Spiele, Internet, Filme, besonders, Nachrichten oder VIP.")
        ganz = lambda x: isinstance(x, int) and not isinstance(x, bool)
        if art == "nachrichten":                      # 8.0.49: „minuten“ ist hier die Zahl der Nachrichten
            if not ganz(minuten) or not 1 <= minuten <= 100:
                raise ValueError("Nachrichten: 1 bis 100.")
        elif not ganz(minuten) or not 5 <= minuten <= 240:
            raise ValueError("Minuten: 5 bis 240.")
        if art == "vip" and (not ganz(nachrichten) or not 0 <= nachrichten <= 100):
            raise ValueError("Nachrichten: 0 bis 100.")
        if not isinstance(anzahl, int) or not 1 <= anzahl <= 20:
            raise ValueError("Anzahl: 1 bis 20.")
        offen = [c for c in self.daten["codes"] if not c.get("eingeloest")]
        if len(offen) + anzahl > HOECHSTENS:
            raise ValueError("Höchstens %d offene Gutscheine." % HOECHSTENS)
        vorhanden = {c["code"] for c in self.daten["codes"]}
        neu = []
        while len(neu) < anzahl:
            code = "%06d" % secrets.randbelow(10 ** 6)
            if code in vorhanden or len(set(code)) == 1:          # keine Wiederholung, kein 000000
                continue
            vorhanden.add(code)
            eintrag = {"code": code, "art": art, "minuten": minuten,
                       "erstellt": jetzt.isoformat(timespec="seconds"), "eingeloest": None}
            if art == "vip" and nachrichten:
                eintrag["nachrichten"] = nachrichten
            neu.append(eintrag)
        self.daten["codes"].extend(neu)
        self._speichern()
        return neu

    def loeschen(self, code):
        self.daten["codes"] = [c for c in self.daten["codes"] if c["code"] != code or c.get("eingeloest")]
        self._speichern()

    def pruefen(self, code, sekunden):
        """Rückgabe: (eintrag oder None, fehlermeldung). Zählt Fehlversuche. sekunden = Uhrzeit als Zahl (überlebt
        einen Neustart, anders als die Monotonuhr)."""
        if sekunden < self.daten["pause_bis"]:
            return None, "Zu viele falsche Codes – probier es in ein paar Minuten nochmal."
        code = "".join(z for z in str(code or "") if z.isdigit())
        eintrag = next((c for c in self.daten["codes"] if c["code"] == code), None)
        if eintrag is None or len(code) != 6:
            self.daten["fehler"] += 1
            if self.daten["fehler"] >= FEHLER_MAX:
                self.daten["fehler"], self.daten["pause_bis"] = 0, sekunden + PAUSE_S
            self._speichern()
            return None, "Diesen Gutschein gibt es nicht."
        if eintrag.get("eingeloest"):
            return None, "Dieser Gutschein wurde schon eingelöst."
        return eintrag, ""

    def einloesen(self, eintrag, jetzt):
        eintrag["eingeloest"] = jetzt.isoformat(timespec="seconds")
        self.daten["fehler"] = 0
        self._speichern()
