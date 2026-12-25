"""FernsehFranzi 8.0.294 - Mein Liederbuch: das Kind dichtet eigene Texte zu den Melodien der Band-Songs.

Am Fernseher (Karaoke → → auf einem Band-Song) schreibt das Kind zu jeder Zeile der Original-Strophe eine eigene Zeile.
Im Karaoke steht das Lied dann als „📝 <Titel>“ und läuft mit der Aufnahme des Band-Songs; die eigene Strophe gilt
für jeden Einsatz (wie der Text des Band-Songs, siehe band_songs.karaoke_marken).
Datei: <daten>/liederbuch.json {"lieder": [{"id", "band": Band-Song-ID, "titel", "text", "zeit"}]}
"""
import os
import re
import secrets

from . import daten as daten_mod

DATEI = "liederbuch.json"
LIEDER_MAX = 30
TITEL_MAX = 40
ZEILE_MAX = 80
ZEILEN_MAX = 24
KENNUNG = re.compile(r"l[0-9a-f]{10}")


def _pfad(wurzel):
    return os.path.join(wurzel, DATEI)


def lade(wurzel):
    roh = daten_mod.lies_json(_pfad(wurzel), None)
    return [x for x in (roh.get("lieder") if isinstance(roh, dict) else []) or [] if isinstance(x, dict) and x.get("id")]


def _schreibe(wurzel, lieder):
    daten_mod.schreibe_json(_pfad(wurzel), {"lieder": lieder})


def pruefe(angaben, band_ids):
    if not isinstance(angaben, dict):
        raise ValueError("Das Lied fehlt.")
    band = str(angaben.get("band") or "")
    if band not in band_ids:
        raise ValueError("Zu dieser Melodie gibt es keinen Band-Song mehr.")
    titel = " ".join(str(angaben.get("titel") or "").split())[:TITEL_MAX] or "Mein Lied"
    zeilen = [" ".join(z.split())[:ZEILE_MAX] for z in str(angaben.get("text") or "").replace("\r\n", "\n").split("\n")][:ZEILEN_MAX]
    while zeilen and not zeilen[-1]:
        zeilen.pop()
    if not any(z.isalpha() for zeile in zeilen for z in zeile):          # v9: Ziffern allein kommen von der Fernbedienung
        raise ValueError("Schreib mindestens eine Zeile mit Wörtern – dann wird es dein Lied!")
    return {"band": band, "titel": titel, "text": "\n".join(z or "…" for z in zeilen)}


def lesbar(text):
    """Text für die Eltern: ohne die „…“ für leere Zeilen (v9)."""
    return "\n".join(z for z in str(text or "").split("\n") if z.strip() not in ("", "…"))


def speichern(wurzel, angaben, band_ids, jetzt):
    """Neues Lied oder (mit id) ein vorhandenes ändern. Gibt (lied, neu?) zurück."""
    lieder = lade(wurzel)
    sauber = pruefe(angaben, band_ids)
    kennung = str(angaben.get("id") or "")
    alt = next((x for x in lieder if x["id"] == kennung), None) if KENNUNG.fullmatch(kennung) else None
    if alt:
        alt.update(sauber, zeit=jetzt.isoformat(timespec="seconds"))
        _schreibe(wurzel, lieder)
        return alt, False
    if len(lieder) >= LIEDER_MAX:
        raise ValueError("Dein Liederbuch ist voll (%d Lieder) – lösch erst eins." % LIEDER_MAX)
    neu = dict(sauber, id="l" + secrets.token_hex(5), zeit=jetzt.isoformat(timespec="seconds"))
    lieder.append(neu)
    _schreibe(wurzel, lieder)
    return neu, True


def loeschen(wurzel, kennung):
    lieder = lade(wurzel)
    rest = [x for x in lieder if x["id"] != kennung]
    if len(rest) != len(lieder):
        _schreibe(wurzel, rest)
        return True
    return False
