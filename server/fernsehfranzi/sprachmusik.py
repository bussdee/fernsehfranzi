"""FernsehFranzi 9.0.6 - „Spiel Rolf Zuckowski“: Künstler, Bands und Alben per Sprache finden.

Gesucht wird in dem, was die Eltern freigegeben haben (oberste Ordner der Musik), dazu Playlisten und Lieblingslieder.
Das kleine deutsche Sprachmodell kennt viele Namen nicht, englische fast nie. Deshalb zwei Wege:
  1. feste Sätze („spiel <Name>“) für Namen, die das Modell kennt - schnell,
  2. sonst schreibt es frei auf, was es verstanden hat, und hier wird nach Klang verglichen (Kölner Phonetik und Schreibweise).
Ist er unsicher, fragt der Fernseher „Meintest du …?“. Was das Kind dann antippt, merkt er sich für dieses Profil: Beim nächsten Mal
geht es gleich. Es gibt keine Aufnahme und nichts geht ins Netz; gemerkt wird nur der verstandene Text der bestätigten Wahl."""
import difflib
import logging
import re
import threading

from . import daten
from .hoeren import normal

log = logging.getLogger("fernsehfranzi.sprachmusik")

APP = "archiv-musik"
DATEI = "musik-gesprochen.json"
GILT_S = 1800                         # so lange gilt die Liste der Ordner
SICHER, FRAGEN = 0.8, 0.5             # ab hier gleich abspielen / ab hier nachfragen
VORSPRUNG = 0.08                      # ist der Zweite so nah dran, lieber fragen
WAHL_MAX, GELERNT_MAX, NAMEN_MAX = 4, 200, 120
ANFANG = ("spiel mir", "spiele mir", "spiel bitte", "spiel", "spiele", "spielen", "musik von", "lieder von", "ich will", "ich möchte", "mach", "starte", "öffne")
MITTE = ("musik von", "lieder von", "etwas von", "was von", "das album", "die band", "das lied", "von")
ENDE = ("hören", "bitte", "an", "abspielen")
FUELL = {"der", "die", "das", "und", "the", "and", "von", "mit", "feat", "cd", "vol", "volume", "teil", "best", "of"}

BEFEHLE = (
    (("spiel musik", "spiel etwas", "spiel lieder", "mach musik", "mach musik an", "zufällige musik", "irgendwas"), {"aktion": "musik", "art": "zufall"}),
    (("spiel meine lieblingslieder", "meine lieblingslieder", "lieblingslieder", "spiel meine lieblinge"), {"aktion": "musik", "art": "lieblinge"}),
    (("musik weiter", "weiter hören", "spiel weiter"), {"aktion": "musik", "art": "weiter"}),
    (("musik aus", "mach die musik aus", "mach musik aus"), {"aktion": "musik_aus"}),
    (("was läuft", "was läuft gerade", "wie heißt das lied", "wer singt das"), {"aktion": "was_laeuft"}),
)


def koelner(text):
    """Kölner Phonetik eines Textes (Wörter zusammen): gleich klingende Namen bekommen gleiche Ziffern."""
    t = normal(text).replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss").replace("ph", "f")
    aus = []
    for wort in t.split():
        roh = ""
        for i, b in enumerate(wort):
            davor, danach = wort[i - 1] if i else "", wort[i + 1] if i + 1 < len(wort) else ""
            if b in "aeijouy":
                z = "0"
            elif b in "bp":
                z = "1"
            elif b in "dt":
                z = "8" if danach and danach in "csz" else "2"
            elif b in "fvw":
                z = "3"
            elif b in "gkq":
                z = "4"
            elif b == "c":
                vorn = danach and danach in ("ahkloqrux" if not i else "ahkoqux")
                z = "4" if vorn and davor not in ("s", "z") else "8"
            elif b == "x":
                z = "8" if davor and davor in "ckq" else "48"
            elif b == "l":
                z = "5"
            elif b in "mn":
                z = "6"
            elif b == "r":
                z = "7"
            elif b in "sz":
                z = "8"
            else:
                z = b if b.isdigit() else ""
            roh += z
        roh = re.sub(r"(.)\1+", r"\1", roh)
        aus.append(roh[:1] + roh[1:].replace("0", ""))
    return "".join(aus)


def aehnlich(a, b):
    """0 … 1: wie gleich klingen und schreiben sich zwei Namen?"""
    a, b = normal(a), normal(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    schrift = difflib.SequenceMatcher(None, a.replace(" ", ""), b.replace(" ", ""), autojunk=False).ratio()
    ka, kb = koelner(a), koelner(b)
    klang = difflib.SequenceMatcher(None, ka, kb, autojunk=False).ratio() if min(len(ka), len(kb)) >= 3 else 0.0
    return max(schrift, 0.5 * schrift + 0.5 * klang)


def namen_aus(ordner):
    """„Rolf Zuckowski - Rolfs Top 100 (5 CD's)_(2007)“ -> ["rolf zuckowski", "rolfs top"] (Künstler zuerst)."""
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", str(ordner or "")).replace("_", " ")
    aus = []
    for teil in re.split(r"\s+[-–—]\s+", t):
        n = " ".join(w for w in normal(teil).split() if not w.isdigit())
        if len(n) >= 2 and n not in aus:
            aus.append(n)
    return aus


def kern_von(text):
    """(Name, ausdrücklich gewünscht?) - „spiel bitte musik von cro“ -> ("cro", True)."""
    t, gewollt = normal(text), False
    for a in sorted(ANFANG, key=len, reverse=True):
        if t == a:
            return "", True
        if t.startswith(a + " "):
            t, gewollt = t[len(a) + 1:], True
            break
    for m in sorted(MITTE, key=len, reverse=True):
        if t.startswith(m + " "):
            t = t[len(m) + 1:]
            break
    for e in ENDE:
        if t.endswith(" " + e):
            t = t[:-len(e) - 1]
    return t, gewollt


class Sprachmusik:
    def __init__(self, hub):
        self.hub, self._sperre = hub, threading.Lock()
        self._ziele, self._zeit, self._profil = [], None, None

    # ------------------------------------------------------------ Was gibt es?
    def da(self):
        return any(k.get("id") == APP for k in self.hub.kacheln())

    def ziele(self):
        """[{"name", "namen": [gesprochen], "art", "pfade"}] - Künstler (alle Alben zusammen), Alben, Playlisten."""
        with self._sperre:
            wer = self.hub.profile.ablage.aktiv_id
            if self._zeit is not None and wer == self._profil and self.hub.monoton() - self._zeit < GILT_S:
                return self._ziele
            try:
                ordner = self.hub.hoerbuch_liste(APP)["ordner"]
            except (ValueError, OSError, KeyError) as fehler:
                log.info("Musik für die Sprachsteuerung nicht lesbar: %s", fehler)
                return []
            eigene = (self.hub.medienarchiv.katalog_fuer_tv("musik") or {}).get("kategorien") or {}
            self._ziele = self._baue(ordner, eigene)
            self._zeit, self._profil = self.hub.monoton(), wer
            return self._ziele

    @staticmethod
    def _baue(ordner, eigene):
        nach = {}

        def dazu(gesprochen, name, pfad):
            z = nach.setdefault(gesprochen, {"name": name, "namen": [gesprochen], "art": "ordner", "pfade": []})
            if pfad not in z["pfade"]:
                z["pfade"].append(pfad)
        for o in ordner:
            teile = namen_aus(o["name"])
            schoen = [t.strip() for t in re.split(r"\s+[-–—]\s+", re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", o["name"]).replace("_", " "))]
            for i, n in enumerate(teile):
                dazu(n, next((" ".join(s.split()) for s in schoen if namen_aus(s) == [n]), n.title()), o["pfad"])
            kat = str((eigene.get(o["pfad"]) or {}).get("name") or "")
            if normal(kat):
                dazu(normal(kat), kat, o["pfad"])
        return list(nach.values())

    def _extra(self):
        """Playlisten und Lieblingslieder: ändern sich oft, liegen auf dem Gerät."""
        aus = []
        try:
            for l in self.hub.playlisten(APP):
                if l.get("titel") and normal(l.get("name")):
                    aus.append({"name": l["name"], "namen": [normal(l["name"]), "playlist " + normal(l["name"])], "art": "playlist", "pfade": [l["id"]]})
            for p in self.hub.favoriten(APP)[:100]:
                name = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", p.split("/")[-1])
                kurz = normal(re.sub(r"^[\d\s._-]+", "", name.split(" - ")[-1]))
                if len(kurz) >= 3:
                    aus.append({"name": name, "namen": [kurz], "art": "lied", "pfade": [p]})
        except (ValueError, OSError, KeyError, TypeError) as fehler:
            log.info("Playlisten für die Sprachsteuerung: %s", fehler)
        return aus

    def wecken(self):
        """Die Sprechtaste wurde gedrückt: Während das Kind spricht, die Liste schon holen."""
        if self.da():
            threading.Thread(target=self.ziele, daemon=True, name="sprachmusik").start()

    def saetze(self):
        """Feste Sätze für den schnellen Weg."""
        namen = [n for z in self.ziele() + self._extra() for n in z["namen"]][:NAMEN_MAX]
        return [s for worte, _ in BEFEHLE for s in worte] + ["spiel " + n for n in namen]

    # ------------------------------------------------------------ Was ist gemeint?
    @staticmethod
    def befehl(text):
        t = normal(text)
        return next((dict(a) for worte, a in BEFEHLE if t in worte), None)

    def _gelernt(self):
        d = daten.lies_json(self.hub._pfad(DATEI), {})
        return d if isinstance(d, dict) else {}

    def deuten(self, text):
        """Verstandener Text -> Aktion oder None (hat nichts mit Musik zu tun)."""
        befehl = self.befehl(text)
        if befehl:
            return befehl
        name, gewollt = kern_von(text)
        if len(name) < 2:
            return None
        alle = self.ziele() + self._extra()
        merk = self._gelernt().get(name)
        treffer = next((z for z in alle if merk and z["art"] == merk.get("art") and z["pfade"] == merk.get("pfade")), None)
        if treffer:
            return self._aktion(treffer)
        punkte = sorted(((max(aehnlich(name, n) for n in z["namen"]), z) for z in alle), key=lambda x: -x[0])
        if not punkte:
            return None
        beste = punkte[0][0]
        klar = len(punkte) < 2 or beste - punkte[1][0] >= VORSPRUNG or beste == 1.0
        if beste >= SICHER and klar and (gewollt or beste >= 0.92):
            return self._aktion(punkte[0][1])
        if not gewollt and beste < SICHER:
            return None                                       # ohne „spiel …“ nur bei deutlicher Ähnlichkeit
        wahl = [self._aktion(z) for p, z in punkte[:WAHL_MAX] if p >= FRAGEN]
        if wahl:
            return {"aktion": "musik_wahl", "gehoert": name, "wahl": wahl}
        return {"aktion": "musik_unbekannt", "gehoert": name} if gewollt else None

    @staticmethod
    def _aktion(z):
        return {"aktion": "musik", "art": z["art"], "pfade": z["pfade"], "name": z["name"]}

    def gemeint(self, d):
        """Das Kind hat bei „Meintest du …?“ gewählt: fürs nächste Mal merken. Nur Ziele, die es gibt."""
        d = d if isinstance(d, dict) else {}
        name = normal(d.get("gehoert"))[:80]
        ziel = next((z for z in self.ziele() + self._extra() if z["art"] == d.get("art") and z["pfade"] == d.get("pfade")), None)
        if len(name) < 2 or not ziel:
            raise ValueError("Diese Musik gibt es gerade nicht.")
        with self.hub.lock:
            alle = {k: v for k, v in self._gelernt().items() if k != name and isinstance(v, dict)}
            alle[name] = {"art": ziel["art"], "pfade": ziel["pfade"]}
            daten.schreibe_json(self.hub._pfad(DATEI), dict(list(alle.items())[-GELERNT_MAX:]))
        return {"ok": True}
