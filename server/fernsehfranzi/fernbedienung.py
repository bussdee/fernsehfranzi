"""FernsehFranzi 8.0.312 - eigene Tastenbelegung der Fernbedienung (wie bei einem Emulator).

Das Kind wählt unter „Gestalten → Meine Fernbedienung“ für jede Funktion eine Taste. Gespeichert wird nur, was von der
Vorgabe abweicht: ``{"tasten": {funktion: cec_code}}`` in den Einstellungen (Feld ``fernbedienung``).

Fest (nie umlegbar, nie in der Liste): Pfeile und OK (damit bedient man auch diese Seite; die geheime Eltern-Folge
besteht aus Pfeilen) und EXIT (Notausgang: lang = immer zur Startseite).

Belegen tauscht: Liegt auf der neuen Taste schon eine Funktion, bekommt diese die alte Taste. So hat jede Funktion genau
eine Taste. Eine Taste, deren Funktion auf eine bisher unbenutzte Taste gewandert ist, tut nichts mehr.

``tabelle()`` ist das, was eingabe.py braucht: {gedrückter Code: Code der Vorgabe-Taste, deren Funktion gemeint ist
| None (= nichts)}.
"""
import time

# CEC-Codes (HDMI-CEC „User Control Pressed“)
OK, HOCH, RUNTER, LINKS, RECHTS, EXIT = 0x00, 0x01, 0x02, 0x03, 0x04, 0x0D
FEST = frozenset((OK, HOCH, RUNTER, LINKS, RECHTS, EXIT))

# (id, Name für das Kind, Vorgabe-Taste)
FUNKTIONEN = (
    ("zurueck", "⬅️ Eine Ebene zurück", 0x45),
    ("abspielen", "▶️ Abspielen", 0x44),
    ("pause", "⏸️ Pause", 0x46),
    ("rueckspulen", "⏪ Zurückspulen", 0x48),
    ("vorspulen", "⏩ Vorspulen", 0x49),
    ("lauter", "🔊 Lautstärke (dann ↑ ↓)", 0x74),
    ("ton_tv", "📺 Ton über den Fernseher", 0x72),
    ("ton_klinke", "🎧 Ton über die Klinke", 0x73),
    ("foto", "📸 Foto vom Fernseher", 0x71),
    ("sprechen", "🎤 Mit Franzi reden", 0x20),
    ("meldungen", "🔔 Benachrichtigungen", 0x35),      # v9: Seitenleiste auf den eigenen Seiten
) + tuple(("kachel%d" % n, "🔢 Kachel %d" % n, 0x20 + n) for n in range(1, 10))
VORGABE = {fid: code for fid, _, code in FUNKTIONEN}
# v9: Wer 0x35 in 8.x schon selbst belegt hat, behält das; die neue Funktion nimmt dann die nächste freie dieser Tasten
MELDUNGEN_ERSATZ = (0x35, 0x53, 0x36, 0x0A, 0x0C, 0x0B)
NAMEN = {fid: name for fid, name, _ in FUNKTIONEN}

TASTEN_NAMEN = {
    0x09: "Menü", 0x0A: "Einstellungen", 0x0B: "Inhalte", 0x0C: "Favoriten", 0x10: "Favoriten-Menü",
    0x30: "Programm +", 0x31: "Programm −", 0x32: "Letztes Programm", 0x33: "Eingabe", 0x34: "Ton-Auswahl",
    0x35: "Info", 0x36: "Hilfe", 0x37: "Seite hoch", 0x38: "Seite runter", 0x40: "Ein/Aus", 0x41: "Lauter (TV)",
    0x42: "Leiser (TV)", 0x43: "Stumm", 0x44: "▶ PLAY", 0x45: "■ STOP", 0x46: "⏸ PAUSE", 0x47: "● Aufnahme",
    0x48: "◀◀", 0x49: "▶▶", 0x4A: "Auswerfen", 0x4B: "⏭ Weiter", 0x4C: "⏮ Zurück", 0x51: "Untertitel",
    0x53: "Programmführer", 0x71: "BLAU", 0x72: "ROT", 0x73: "GRÜN", 0x74: "GELB", 0x75: "F5",
}
TASTEN_NAMEN.update({0x20 + n: str(n) for n in range(10)})

LERNEN_S = 20          # so lange wartet „Drück die neue Taste“


def tasten_name(code):
    return TASTEN_NAMEN.get(code, "Taste %02X" % code)


def pruefe(einst):
    """Einstellungs-Feld ``fernbedienung`` prüfen: nur bekannte Funktionen, gültige, nicht feste Codes, keine doppelt."""
    if not isinstance(einst, dict) or set(einst) - {"tasten"}:
        raise ValueError("Fernbedienung: ungültige Angaben.")
    tasten = einst.get("tasten") or {}
    if not isinstance(tasten, dict):
        raise ValueError("Fernbedienung: ungültige Angaben.")
    for fid, code in tasten.items():
        if fid not in VORGABE or not isinstance(code, int) or isinstance(code, bool) or not 0 <= code <= 0xFF or code in FEST:
            raise ValueError("Fernbedienung: ungültige Taste für %s." % fid)
    belegt = list(wirksam(einst).values())
    if len(belegt) != len(set(belegt)):
        raise ValueError("Fernbedienung: eine Taste ist doppelt belegt.")


def wirksam(einst):
    """{funktion: Taste} - eigene Wahl, sonst Vorgabe."""
    tasten = (einst or {}).get("tasten") or {}
    eff = {fid: tasten.get(fid, code) for fid, code in VORGABE.items()}
    if "meldungen" not in tasten:
        belegt = {c for f, c in eff.items() if f != "meldungen"}
        eff["meldungen"] = next((c for c in MELDUNGEN_ERSATZ if c not in belegt), VORGABE["meldungen"])
    return eff


def zuweisen(einst, funktion, code):
    """Funktion auf ``code`` legen (tauscht mit der Funktion, die dort lag). Gibt die neue Einstellung zurück."""
    if funktion not in VORGABE:
        raise ValueError("Unbekannte Funktion.")
    if not isinstance(code, int) or isinstance(code, bool) or not 0 <= code <= 0xFF:
        raise ValueError("Ungültige Taste.")
    if code in FEST:
        raise ValueError("Pfeile, OK und EXIT bleiben immer gleich.")
    eff = wirksam(einst)
    alt = eff[funktion]
    andere = next((f for f, c in eff.items() if c == code and f != funktion), None)
    eff[funktion] = code
    if andere:
        eff[andere] = alt
    return {"tasten": {f: c for f, c in eff.items() if c != VORGABE[f]}}


def tabelle(einst):
    """Für eingabe.py: {gedrückter Code: gemeinte Vorgabe-Taste | None}. Leer, wenn alles wie ab Werk ist."""
    eff = wirksam(einst)
    aus = {}
    for fid, code in eff.items():
        if code != VORGABE[fid]:
            aus[code] = VORGABE[fid]
    benutzt = set(eff.values())
    for fid, vorgabe in VORGABE.items():
        if vorgabe not in benutzt and vorgabe not in aus:
            aus[vorgabe] = None          # ihre Funktion liegt jetzt auf einer anderen Taste
    return aus


def anzeige(einst):
    """Liste für die Seite „Meine Fernbedienung“ (ohne Pfeile, OK, EXIT und ohne die geheime Eltern-Folge)."""
    eff = wirksam(einst)
    return [{"id": fid, "name": NAMEN[fid], "taste": eff[fid], "taste_name": tasten_name(eff[fid]),
             "eigen": eff[fid] != VORGABE[fid]} for fid, _, _ in FUNKTIONEN]


class Lernen:
    """Wartet auf die nächste Taste der Fernbedienung (eingabe.py meldet sie statt sie auszuführen)."""

    def __init__(self, uhr=time.monotonic):
        self.uhr = uhr
        self.funktion = None
        self.bis = 0.0
        self.ergebnis = None          # {"funktion", "taste", "taste_name", "getauscht"} oder {"fehler"}

    def aktiv(self):
        return self.funktion is not None and self.uhr() < self.bis

    def starten(self, funktion):
        if funktion not in VORGABE:
            raise ValueError("Unbekannte Funktion.")
        self.funktion, self.bis, self.ergebnis = funktion, self.uhr() + LERNEN_S, None

    def abbrechen(self):
        self.funktion = None

    def zustand(self):
        return {"funktion": self.funktion if self.aktiv() else None,
                "rest_s": max(0, round(self.bis - self.uhr())) if self.aktiv() else 0, "ergebnis": self.ergebnis}
