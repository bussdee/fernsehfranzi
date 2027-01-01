"""FernsehFranzi 9 - Personen-Profile: wer gerade fernsieht, was zur Person gehört und wo es liegt.

Datei ``profile.json`` (Verzeichnis der Profile) und je weiterem Profil ein Ordner ``profile/<id>/`` im Datenordner:

    {"schema": 1, "kindergeraet": true, "leerlauf_min": 10, "naechste": 3, "profile": [
        {"id": "p1", "stufe": "kind", "stamm": true, "ohne_pin": false, "oberflaeche": null, "franzi": null,
         "wahl": {"oberflaechen": [], "franzi": []}, "angelegt": "2026-12-23T16:00:00"}]}

**Stammprofil:** Das Kind, das es vor v9 schon gab, bleibt mit seinen Dateien im Datenordner selbst. Der Umstieg verschiebt
nichts, und Version 8.x findet nach einem Rückweg alles am gewohnten Platz - samt Fortschritt aus der v9-Zeit.

Schutzstufe, Oberfläche und Franzi sind drei getrennte Einstellungen. Oberfläche und Franzi stehen, soweit 8.x sie kennt,
weiter in den Einstellungen der Person (``startseite.ansicht``, ``franzi.aktiv``); hier steht nur, was 8.x nicht ausdrücken kann.
Was ein Profil darf, sagt allein ``rechte.py``.

Rückweg auf 8.x (Server vorher beenden): ``python3 -m fernsehfranzi.profile status|wiederherstellen <datenordner>``.
"""
import copy
import logging
import os
import re
import shutil
import sys
from datetime import datetime

from . import daten, design, diamanten, jugend, wochenkonto, katalog, rechte, zeitkonto

log = logging.getLogger("fernsehfranzi.profile")

SCHEMA = 1
DATEI, KOPIE, ORDNER = "profile.json", "profile.sicher.json", "profile"
SICHERUNG = os.path.join("sicherungen", "vor-v9")
STAMM_ID = "p1"
ID = re.compile(r"p[1-9][0-9]{0,2}\Z")
HOECHSTENS = 8
LEERLAUF_MIN = (5, 10, 15, 30, 60)          # Wahl der Eltern: so lange ohne Eingabe, dann gilt das strengste Profil
LEERLAUF_VORGABE = 10
APP_LEERLAUF_S = 3 * 60 * 60                # läuft etwas (Film, Hörbuch), darf es länger still sein
NACHHOLEN_S = 60                            # nach einem Schreibfehler: so oft neu versuchen
ERSATZ = os.path.join("sicherungen", "ersatz")          # Dateien eines Profils, dessen echte sich nicht laden lassen
UMSTIEG, ZURUECK = "Profile: Schema 0 -> ", "Profile: Schema %d -> 0"       # Zeilen in migration.log
SPEICHER = "Das Gerät kann gerade nichts speichern (Speicher voll?). Profile lassen sich erst danach ändern."
BESCHAEDIGT = "Die Daten dieses Profils sind beschädigt. Bitte eine Sicherung einspielen oder das Profil neu anlegen."
NEUE_OBERFLAECHEN = ("franzis-welt", "klar")            # 8.x kennt sie nicht (P8, P4)
OBERFLAECHEN = NEUE_OBERFLAECHEN + design.AKTIV
FRANZI = ("begleiterin", "hintergrund", "aus")

# Gehört der Person: erster Teil des Pfads im Datenordner (alles andere gehört Gerät oder Familie)
PERSON_DATEIEN = frozenset((
    "zeitkonto.json", "woche.json", "nutzung.json", "apps.json", "familie.json", "meintag.json", "diamanten.json", "franzi.json",
    "eingang.json", "postfach.json", "postfach", "franzi-neues.json", "franzi-laerm.json", "lernstand.json", "lernen.json", "motivation.json", "bass_lernen.json",
    "hoerbuch.json", "schlaf.json", "retro.json", "zuletzt.json", "youtube-stand.json", "schule.json", "nachmalen.json", "liederbuch.json",
    "musik-bitten.json",
    "auftritte", "lieder", "projekte", "uebung.json", "zeichnungen", "abenteuer.json", "tournee.json", "schatzkiste.json", "zeitkapsel", "jahrbuch.json", "fit.json", "atelier", "album", "programme"))
# Gehört der Person: Felder aus einstellungen.json. Elternsperre, Auszeit, Wecker und Telegram gehören bewusst dem Gerät.
PERSON_FELDER = frozenset((
    "name", "untertitel", "zeit", "zeit_pruefen", "schema_zeit", "gaming_46", "katalog_ergaenzt", "erst_dann", "familie",
    "startseite", "design", "kachel_reihenfolge", "bonus_wahl", "belohnungen", "zeittausch", "spielzimmer", "franzi", "meintag", "motivation", "schule",
    "archiv", "serien_ordner", "videothek", "playlisten", "youtube", "bass", "fotoalbum", "retro", "nachrichten", "lernen", "wochenkonto", "vereinbarung"))
MERKER_VORSATZ = "migration_"               # Merker einmaliger Umstellungen (design.py) gehören zu den Personen-Feldern
# Zustand der Person im Hub: beim Wechsel beiseitegelegt und beim nächsten Mal weiterbenutzt (Erledigtes bleibt erledigt)
PERSON_ATTRIBUTE = (
    "einstellungen", "katalog", "konto", "_retro_grenze_34", "_runde", "familie", "nutzung", "retro_welt", "lernstand", "lernort",
    "motivation", "meintag_zustand", "diamanten", "franzi_zustand", "franzi_welt", "schule", "_sperr_erledigt", "_meintag_erledigt",
    "_zeitbitte", "_verfall_gewarnt", "_archiv_laeuft", "_franzi_tv_s", "_sonder_vorher")

# Videothek (videothek.py)
PERSON_DATEIEN |= {"videothek.json"}
PERSON_ATTRIBUTE += ("videothek",)
# Musik-Shop (musikshop.py)
PERSON_FELDER |= {"musikshop"}
PERSON_DATEIEN |= {"musikshop.json", "hoerbuchshop.json", "retroshop.json"}
# Mein Tag (meintag_blick.py, mein_plan.py)
PERSON_FELDER |= {"meintag_blick"}
PERSON_DATEIEN |= {"mein-plan.json"}
# Detektivfälle, Abenteuer und Quiz (fabrikspiele.py): Spielstände; die Spieldaten selbst gehören dem Gerät
PERSON_DATEIEN |= {"fabrikspiele-stand.json"}


def ist_person(feld):
    return feld in PERSON_FELDER or feld.startswith(MERKER_VORSATZ)


def trenne(einst):
    """Einstellungen -> (Teil des Geräts, Teil der Person)."""
    return ({k: v for k, v in einst.items() if not ist_person(k)}, {k: v for k, v in einst.items() if ist_person(k)})


def person_fehler(roh):
    """Warum die Einstellungen eines weiteren Profils nicht zu gebrauchen sind - "" heißt: in Ordnung."""
    if not isinstance(roh, dict) or not isinstance(roh.get("zeit"), dict):
        return "Einstellungen fehlen oder sind beschädigt"
    for feld in ("startseite", "design", "franzi", "familie", "spielzimmer"):
        if not isinstance(roh.get(feld), (dict, type(None))):
            return "Einstellung „%s“ ist beschädigt" % feld
    try:
        zeitkonto.pruefe_regeln(zeitkonto.neue_regeln(roh["zeit"]))
    except Exception as fehler:   # noqa: BLE001 - beliebiger Inhalt, jede Ausnahme heißt „unbrauchbar“
        return "Zeitregeln sind beschädigt (%s)" % fehler
    return ""


def _dict(wert):
    return wert if isinstance(wert, dict) else {}


# ---------------------------------------------------------------- Verzeichnis der Profile
def _eintrag(pid, stufe, jetzt, stamm=False):
    return {"id": pid, "stufe": stufe, "stamm": stamm, "ohne_pin": False, "oberflaeche": None, "franzi": None,
            "wahl": {"oberflaechen": [], "franzi": []}, "angelegt": jetzt.isoformat(timespec="seconds")}


def pruefe_verzeichnis(v):
    """Wirft ValueError, wenn das Verzeichnis nicht stimmt. Unklares gilt nie als erlaubt."""
    if not isinstance(v, dict) or not isinstance(v.get("schema"), int):
        raise ValueError("Profile: kein gültiges Verzeichnis.")
    if v["schema"] > SCHEMA:
        raise ValueError("Profile stammen von einer neueren Version (Schema %d > %d)." % (v["schema"], SCHEMA))
    if not isinstance(v.get("kindergeraet"), bool) or v.get("leerlauf_min") not in LEERLAUF_MIN \
            or not isinstance(v.get("naechste"), int) or not isinstance(v.get("profile"), list):
        raise ValueError("Profile: Angaben zum Gerät ungültig.")
    ids = []
    for p in v["profile"]:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not ID.match(p["id"]) \
                or p.get("stufe") not in rechte.STUFEN or not isinstance(p.get("stamm"), bool) \
                or not isinstance(p.get("ohne_pin"), bool) or p.get("oberflaeche") not in (None,) + NEUE_OBERFLAECHEN \
                or p.get("franzi") not in (None, "hintergrund") or not isinstance(p.get("franzi_aus", False), bool):
            raise ValueError("Profile: ein Eintrag ist ungültig.")
        w = p.get("wahl")
        if not isinstance(w, dict) or set(w) != {"oberflaechen", "franzi"} or not isinstance(w["oberflaechen"], list) \
                or not isinstance(w["franzi"], list) or any(x not in OBERFLAECHEN for x in w["oberflaechen"]) \
                or any(x not in FRANZI for x in w["franzi"]):
            raise ValueError("Profile: Auswahl der Eltern ungültig.")
        ids.append(p["id"])
    if len(set(ids)) != len(ids) or len(ids) > HOECHSTENS or [p["id"] for p in v["profile"] if p["stamm"]] != [STAMM_ID]:
        raise ValueError("Profile: Kennungen ungültig.")
    if any(int(i[1:]) >= v["naechste"] for i in ids):
        raise ValueError("Profile: nächste Kennung ungültig.")
    if rechte.strengstes(v["profile"], v["kindergeraet"]) is None:
        raise ValueError("Profile: auf einem Kindergerät fehlt ein Profil, das nicht erwachsen ist.")
    return v


def _speichern(ordner, v):
    pruefe_verzeichnis(v)
    daten.schreibe_json(os.path.join(ordner, DATEI), v)
    daten.schreibe_json(os.path.join(ordner, KOPIE), v)


def _lesen(ordner):
    """Verzeichnis lesen; ist die Datei beschädigt, gilt die Kopie. None = keins von beiden brauchbar.
    OSError: Es gibt eins, aber es lässt sich gerade nicht lesen."""
    unlesbar = None
    for name in (DATEI, KOPIE):
        pfad = os.path.join(ordner, name)
        try:
            v = daten.lies_json(pfad)
        except OSError as fehler:
            log.error("%s: %s", name, fehler)
            unlesbar = fehler
            continue
        if v is None:
            continue
        if isinstance(v, dict) and isinstance(v.get("schema"), int) and v["schema"] > SCHEMA:
            return pruefe_verzeichnis(v)                      # neuere Version: nicht anfassen (ValueError)
        try:
            return pruefe_verzeichnis(v)
        except ValueError as fehler:
            kaputt = "%s.kaputt-%s" % (pfad, datetime.now().strftime("%Y%m%d-%H%M%S"))
            log.error("%s: %s Die Datei liegt jetzt unter %s.", name, fehler, kaputt)
            try:
                os.replace(pfad, kaputt)
            except OSError as e:
                unlesbar = e
    if unlesbar:
        raise unlesbar
    return None


def _auf_platte(pfad):
    """fsync für Datei oder Ordner - nach einem Stromausfall ist da, was wir als fertig ansehen."""
    fd = os.open(pfad, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _protokoll(ordner, jetzt, text):
    with open(os.path.join(ordner, "migration.log"), "a", encoding="utf-8") as datei:
        datei.write("%s %s\n" % (jetzt.isoformat(timespec="seconds"), text))


def _war_v9(ordner):
    """Gab es hier schon ein Verzeichnis der Profile? Dann ist ein fehlendes verloren und nicht noch nie angelegt."""
    if any(os.path.exists(os.path.join(ordner, n)) for n in (DATEI, KOPIE, ORDNER)):
        return True
    try:
        with open(os.path.join(ordner, "migration.log"), encoding="utf-8", errors="replace") as datei:
            zeilen = [z for z in datei if "Profile: Schema " in z]
    except OSError:
        return False
    return bool(zeilen) and UMSTIEG in zeilen[-1]


def _sichern(ordner):
    """Vor dem Umstieg: alle JSON-Dateien des Datenordners nach sicherungen/vor-v9 (nur einmal, erst fertig, dann sichtbar)."""
    ziel = os.path.join(ordner, SICHERUNG)
    if os.path.isdir(ziel):
        return ziel
    halb = ziel + ".neu"
    shutil.rmtree(halb, ignore_errors=True)
    os.makedirs(halb, mode=0o700)
    for name in sorted(os.listdir(ordner)):
        quelle = os.path.join(ordner, name)
        if name.endswith(".json") and not name.startswith(".") and name not in (DATEI, KOPIE) and os.path.isfile(quelle):
            shutil.copy2(quelle, os.path.join(halb, name))
            _auf_platte(os.path.join(halb, name))
    _auf_platte(halb)
    os.replace(halb, ziel)
    _auf_platte(os.path.dirname(ziel))
    return ziel


def _neues_verzeichnis(ordner, jetzt, war_v9):
    # Verzeichnis und Kopie verloren: die Stufe ist unbekannt, also gilt die strengste, bis die Eltern sie neu setzen
    wo = os.path.join(ordner, ORDNER)
    nummern = [int(n[1:]) for n in (os.listdir(wo) if os.path.isdir(wo) else []) if ID.match(n)]
    return {"schema": SCHEMA, "kindergeraet": True, "leerlauf_min": LEERLAUF_VORGABE, "naechste": max([1] + nummern) + 1,
            "profile": [_eintrag(STAMM_ID, "klein" if war_v9 else "kind", jetzt, stamm=True)]}


def migriere(ordner, jetzt, neu_installiert=False):
    """Verzeichnis laden oder beim ersten Start mit v9 anlegen (wiederholbar). Das vorhandene Kind wird das Stammprofil.
    OSError: Der Umstieg ging nicht (Speicher voll, nur lesbar) - vorhandene Dateien sind dann unverändert."""
    v = _lesen(ordner)
    if v is not None:
        if not all(os.path.exists(os.path.join(ordner, n)) for n in (DATEI, KOPIE)):
            try:
                _speichern(ordner, v)
            except OSError as fehler:                             # gelesen ist es ja: beim nächsten Start noch einmal
                log.error("Verzeichnis der Profile ließ sich nicht verdoppeln: %s", fehler)
        return v
    war_v9 = _war_v9(ordner)
    if not neu_installiert and not war_v9:
        log.info("v9: Sicherung vor dem Umstieg auf Profile in %s.", _sichern(ordner))
    v = _neues_verzeichnis(ordner, jetzt, war_v9)
    _speichern(ordner, v)
    if war_v9:
        log.error("v9: Verzeichnis der Profile fehlte - neu angelegt mit der strengsten Stufe. Bitte im Elternbereich prüfen.")
    else:
        log.info("v9: Das vorhandene Kind ist jetzt das erste Profil (Stufe „%s“).", v["profile"][0]["stufe"])
        try:
            _protokoll(ordner, jetzt, UMSTIEG + str(SCHEMA))
        except OSError as fehler:
            log.error("migration.log: %s", fehler)
    return v


# ---------------------------------------------------------------- Ablage: welche Datei, welche Einstellung
class Ablage:
    """Weiß, welches Profil aktiv ist, und legt Dateien und Einstellungen dort ab, wo sie hingehören."""

    def __init__(self, ordner, jetzt, neu_installiert=False):
        self.ordner, self._neu = ordner, neu_installiert
        self.umstieg_offen = False           # True: Das Verzeichnis steht nur im Speicher, weil das Gerät nicht schreiben konnte
        self.defekt = {}                     # id -> Grund: Die Daten dieses Profils sind nicht zu gebrauchen
        self.ersatz = None                   # id des aktiven Profils, wenn statt seiner Dateien ein strenger Ersatz gilt
        try:
            self.v = migriere(ordner, jetzt, neu_installiert)
        except OSError as fehler:
            log.error("v9: Der Umstieg auf Profile ging nicht (%s) - weiter ohne, neuer Versuch folgt.", fehler)
            self.v, self.umstieg_offen = _neues_verzeichnis(ordner, jetzt, _war_v9(ordner)), True
        self.aktiv_id = rechte.strengstes(self.v["profile"], self.v["kindergeraet"])["id"]     # nach Start und Absturz
        self._person = {}                    # id -> Personen-Teil der Einstellungen
        self._geraet = {}
        self._hauptdatei = None              # zuletzt geschriebener Inhalt von einstellungen.json (weiteres Profil aktiv)

    def umstieg_nachholen(self, jetzt):
        """Noch einmal versuchen. OSError: geht immer noch nicht."""
        self.v = migriere(self.ordner, jetzt, self._neu)
        self.umstieg_offen = False
        log.info("v9: Umstieg auf Profile nachgeholt.")

    def finde(self, pid):
        return next((p for p in self.v["profile"] if p["id"] == pid), None)

    def aktiv(self):
        return self.finde(self.aktiv_id)

    def ordner_von(self, pid):
        return self.ordner if pid == STAMM_ID else os.path.join(self.ordner, ORDNER, pid)

    def person_ordner(self):
        return os.path.join(self.ordner, ERSATZ, self.ersatz) if self.ersatz else self.ordner_von(self.aktiv_id)

    def pfad(self, name):
        """Pfad im Datenordner - für Dateien der Person im Ordner des aktiven Profils."""
        person = os.path.normpath(name).split(os.sep)[0] in PERSON_DATEIEN
        return os.path.join(self.person_ordner() if person else self.ordner, name)

    # ------------------------------------------------------------ Einstellungen
    def start(self, haupt):
        """``haupt``: der Inhalt von einstellungen.json (Gerät + Stammprofil)."""
        self._geraet, self._person[STAMM_ID] = trenne(haupt)
        return haupt if self.aktiv_id == STAMM_ID else self.zusammen(self.aktiv_id)

    def person(self, pid):
        if pid not in self._person:
            try:
                roh = daten.lies_json(os.path.join(self.ordner_von(pid), "einstellungen.json"))
                grund = person_fehler(roh)
            except OSError as fehler:
                roh, grund = None, "Einstellungen nicht lesbar (%s)" % fehler
            if grund:                        # nur der Name - alles Weitere sagt der Ersatz (Profile._ersatz_laden)
                self.defekt[pid] = grund
                name = _dict(roh).get("name")
                roh = {"name": name} if isinstance(name, str) else {}
            self._person[pid] = trenne(roh)[1]
        return self._person[pid]

    def neu_lesen(self, pid):
        """Profil von der Platte statt aus dem Speicher - nach einem Ladefehler."""
        self.defekt.pop(pid, None)
        if pid != STAMM_ID:                  # die Einstellungen des Stammprofils stehen mit denen des Geräts im Speicher
            self._person.pop(pid, None)

    def zusammen(self, pid):
        return dict(self._geraet, **self.person(pid))

    def merken(self, einst):
        """Stand des aktiven Profils übernehmen, ohne zu schreiben. Vom Ersatz zählt nur der Teil des Geräts."""
        self._geraet, person = trenne(einst)
        if not self.ersatz:
            self._person[self.aktiv_id] = person

    def schreiben(self, einst):
        self.merken(einst)
        if self.ersatz:
            self._person_schreiben(STAMM_ID)
        elif self.aktiv_id == STAMM_ID:
            self._hauptdatei = None
            daten.schreibe_json(os.path.join(self.ordner, "einstellungen.json"), einst)
        else:
            self._person_schreiben(self.aktiv_id)
            self._person_schreiben(STAMM_ID)

    def _person_schreiben(self, pid):
        if pid != STAMM_ID and pid in self.defekt:           # im Speicher steht nur der Name - die Datei bleibt, wie sie ist
            return None
        if pid != STAMM_ID:
            return daten.schreibe_json(os.path.join(self.ordner_von(pid), "einstellungen.json"), self.person(pid))
        haupt = self.zusammen(STAMM_ID)
        if haupt != self._hauptdatei:
            daten.schreibe_json(os.path.join(self.ordner, "einstellungen.json"), haupt)
            self._hauptdatei = copy.deepcopy(haupt)
        return None

    def person_aendern(self, pid, felder):
        self.person(pid).update(felder)
        self._person_schreiben(pid)

    def aenderbar(self):
        if self.umstieg_offen:               # ein Verzeichnis auf der Platte, das sich nicht lesen ließ, bleibt unberührt
            raise ValueError(SPEICHER)

    def speichern(self, v):
        self.aenderbar()
        _speichern(self.ordner, v)
        self.v = v


# ---------------------------------------------------------------- Am Hub
def _name(text):
    text = " ".join(str(text or "").split())
    if not 1 <= len(text) <= 30 or not text.isprintable():
        raise ValueError("Der Name braucht 1 bis 30 Zeichen.")
    return text


def _wahl(wert, erlaubt, was):
    if wert not in erlaubt:
        raise ValueError("%s: Erlaubt sind %s." % (was, ", ".join(erlaubt)))
    return wert


class Profile:
    """Profile am Hub: anzeigen, verwalten, wechseln. Ruft das Gerät nur über den Hub auf."""

    def __init__(self, hub, neu_installiert=False):
        self.hub = hub
        self.ablage = Ablage(hub.ordner, hub.uhr(), neu_installiert)
        self._beiseite = {}                  # id -> Personen-Zustand des Hubs, solange ein anderes Profil aktiv ist
        self._sitzung = {}                   # Eltern-Sitzung -> Profil, dessen Daten die Eltern zuletzt geladen haben
        self.marke = 0                       # zählt jeden Wechsel und Rückfall: „ist noch dasselbe Profil dran?“
        self._auswahl = self._mehrere()      # nach Start und Rückfall: Es hat noch niemand gewählt
        self._notsperre = False              # Rückfall misslang ganz: Das alte Profil darf nichts mehr
        self._offen = set()                  # Profile mit Ständen, die beim Wechsel nicht gespeichert werden konnten
        self._nachgeholt = hub.monoton()
        self._neu_laden = False              # Ladefehler durch das Gerät (nicht durch den Inhalt): neu versuchen
        self.hinweise, self._gemeldet = {}, set()               # id -> Text für die Eltern; per Telegram schon Gemeldetes

    # ------------------------------------------------------------ Anzeigen
    @property
    def kindergeraet(self):
        return self.ablage.v["kindergeraet"] is not False

    def recht(self):
        """Das aktive Profil, wie ``rechte.pruefe`` es braucht. E-Mail gibt es nur im ersten Profil (``postfach``)."""
        p = self.ablage.aktiv()
        return {"id": p["id"], "stufe": p["stufe"], "postfach": p["stamm"], "zu": self.zu()}

    def _mehrere(self):
        return len(self._sichtbar()) > 1

    @property
    def auswahl_noetig(self):
        """Nach Start oder Rückfall gilt das strengste Profil, aber niemand hat es gewählt: Dann startet nichts und keine Zeit
        läuft. Mit nur einem wählbaren Profil gibt es das nicht."""
        return self._auswahl and self._mehrere()

    def zu(self):
        """Warum gerade gar nichts starten darf: "" (nichts), "auswahl" oder "defekt" (siehe rechte.ZU)."""
        if self._notsperre or self.ablage.aktiv_id in self.ablage.defekt:
            return "defekt"
        return "auswahl" if self.auswahl_noetig else ""

    def _person(self, pid):
        return self.hub.einstellungen if pid == self.ablage.aktiv_id else self.ablage.person(pid)

    def name(self, pid):
        return str(self._person(pid).get("name") or "").strip() or ("Kind" if pid == STAMM_ID else "Profil %s" % pid[1:])

    def oberflaeche(self, p):
        e = self._person(p["id"])
        return p["oberflaeche"] or design.jetzt_ansicht(_dict(e.get("design")), _dict(e.get("startseite")).get("ansicht", "konsole"))

    def franzi(self, p):
        if not _dict(self._person(p["id"]).get("franzi")).get("aktiv"):
            return "aus"
        return p["franzi"] or "begleiterin"

    def franzi_geschaltet(self, pid, vorher):
        """Merken, dass Franzi bewusst ausgeschaltet wurde: Sie war an (``vorher``) und ist es nicht mehr. Ab Werk ist sie aus, und
        aus 8.x lässt sich das nicht mehr unterscheiden - dann gilt „nie eingeschaltet“ (siehe eingang.darstellung)."""
        aus = self.franzi(self.ablage.finde(pid)) == "aus"
        if aus != vorher:
            return
        v = copy.deepcopy(self.ablage.v)
        self._eintrag(pid, v)["franzi_aus"] = aus
        try:
            self.ablage.speichern(v)
        except (OSError, ValueError) as fehler:                # Franzi ist trotzdem umgeschaltet
            log.error("Franzi aus/an nicht im Profil gemerkt: %s", fehler)

    def kurz(self, p=None):
        p = p or self.ablage.aktiv()
        return {"id": p["id"], "name": self.name(p["id"]), "stufe": p["stufe"], "oberflaeche": self.oberflaeche(p),
                "franzi": self.franzi(p), "sachlich": jugend.sachlich(p["stufe"], self.franzi(p))}

    def wochenkonto_fuer(self, pid):
        """v9 (P11): fürs Zeitkonto dieser Person - liest bei jeder Frage Stufe und Einstellung, damit nichts Altes gilt."""
        def lesen():
            p = self.ablage.finde(pid)
            return wochenkonto.gilt(p["stufe"], self._person(pid).get(wochenkonto.FELD)) if p else None
        return lesen

    def sachlich(self, pid=None):
        """v9 (P11): Jugendliche und Erwachsene ohne Franzi - keine Sticker, Diamanten und Franzi-Aufgaben."""
        p = self.ablage.finde(pid or self.ablage.aktiv_id)
        return bool(p) and jugend.sachlich(p["stufe"], self.franzi(p))

    def fuer_status(self):
        return dict(self.kurz(), mehrere=len(self.ablage.v["profile"]) > 1, auswahl_noetig=self.auswahl_noetig)

    def _sichtbar(self):
        return [p for p in self.ablage.v["profile"] if not (self.kindergeraet and p["stufe"] == "erwachsen")]

    def fuer_tv(self):
        """Für die Auswahl am Fernseher. Profile, die es auf diesem Gerät nicht geben darf, tauchen nicht auf."""
        with self.hub.lock:
            a = self.ablage.aktiv()
            return {"aktiv": a["id"], "auswahl_noetig": self.auswahl_noetig,
                    "profile": [dict(self.kurz(p), braucht_pin=not rechte.darf_wechseln(
                        p, self.ablage.v["profile"], self.kindergeraet).erlaubt) for p in self._sichtbar()],
                    "rechte": rechte.uebersicht(self.recht()), "wahl": copy.deepcopy(a["wahl"])}

    def fuer_eltern(self):
        with self.hub.lock:
            v = self.ablage.v
            return {"aktiv": self.ablage.aktiv_id, "auswahl_noetig": self.auswahl_noetig,
                    "umstieg_offen": self.ablage.umstieg_offen, "kindergeraet": self.kindergeraet, "leerlauf_min": v["leerlauf_min"],
                    "strengstes": rechte.strengstes(v["profile"], self.kindergeraet)["id"],
                    "profile": [dict(self.kurz(p), stamm=p["stamm"], ohne_pin=p["ohne_pin"], wahl=copy.deepcopy(p["wahl"]),
                                     gesperrt=p not in self._sichtbar(), defekt=p["id"] in self.ablage.defekt,
                                     hinweis=self.hinweise.get(p["id"], "")) for p in v["profile"]],
                    "stufen": [{"id": s, "name": rechte.STUFEN_NAMEN[s]} for s in rechte.STUFEN
                               if not (self.kindergeraet and s == "erwachsen")],
                    "oberflaechen": list(OBERFLAECHEN), "franzi": list(FRANZI), "leerlauf_wahl": list(LEERLAUF_MIN)}

    def hinweis(self, pid, text):
        """Den Eltern sagen, dass mit den Daten eines Profils etwas nicht stimmt: Elternbereich, Protokoll, Telegram."""
        self.hinweise[pid] = text
        if (pid, text) in self._gemeldet:
            return
        self._gemeldet.add((pid, text))
        log.error("Profil %s: %s", pid, text)
        try:
            self.hub.telegram.melde_eltern("geraet", "Profil „%s“: %s" % (self.name(pid), text))
        except Exception:   # noqa: BLE001 - die Meldung darf das Laden nie aufhalten
            log.exception("Hinweis an die Eltern")

    def pruefe_aenderbar(self, felder=None, pid=None):
        """Einstellungen eines beschädigten Profils nicht überschreiben (Geräte-Einstellungen gehen weiter)."""
        if (pid or self.ablage.aktiv_id) in self.ablage.defekt and (felder is None or any(ist_person(f) for f in felder)):
            raise ValueError(BESCHAEDIGT)

    # ------------------------------------------------------------ Verwalten (nur Eltern; die Sitzung prüft web.py)
    def _stufe(self, stufe):
        _wahl(stufe, rechte.STUFEN, "Schutzstufe")
        if stufe == "erwachsen" and self.kindergeraet:
            raise ValueError(rechte.KINDERGERAET)
        return stufe

    def _name_frei(self, name, ausser=None):
        name = _name(name)
        if any(self.name(p["id"]).casefold() == name.casefold() for p in self.ablage.v["profile"] if p["id"] != ausser):
            raise ValueError("Diesen Namen gibt es schon.")
        return name

    def _eintrag(self, pid, v=None):
        p = next((p for p in (v or self.ablage.v)["profile"] if p["id"] == pid), None)
        if p is None:
            raise ValueError("Dieses Profil gibt es nicht.")
        return p

    def anlegen(self, d):
        """Neues Profil: wie eine Neuinstallation - strenge Zeitregeln, alle Apps aus dem Katalog erst einmal ausgeschaltet."""
        hub, ab = self.hub, self.ablage
        with hub.lock:
            ab.aenderbar()
            name = self._name_frei(d.get("name"))
            stufe = self._stufe(d.get("stufe", "klein"))
            anzeige = self._anzeige_pruefen(d)
            if len(ab.v["profile"]) >= HOECHSTENS:
                raise ValueError("Es gibt schon %d Profile." % HOECHSTENS)
            v = copy.deepcopy(ab.v)
            pid = "p%d" % v["naechste"]
            v["naechste"] += 1
            v["profile"].append(_eintrag(pid, stufe, hub.uhr()))
            ordner = ab.ordner_von(pid)
            shutil.rmtree(ordner + ".neu", ignore_errors=True)
            os.makedirs(ordner + ".neu", mode=0o700)               # erst fertig schreiben, dann sichtbar machen
            stamm = self._person(STAMM_ID)
            zeit = {k: copy.deepcopy(w) for k, w in (stamm.get("zeit") or {}).items()     # nur der Kalender, keine Freigaben
                    if k in ("bundesland", "ferien", "ferien_auto", "ferien_feiertage", "wochenende")}
            if stufe == "erwachsen":                               # Startwert; Zeitregeln bleiben eine Einstellung des Profils
                zeit.update({k: {"schultag": 1440, "frei": 1440} for k in ("budget_min", "gaming_min")}, sperrzeiten=[])
            else:
                zeit["sperrzeiten"] = copy.deepcopy(zeitkonto.VORGABE_REGELN["sperrzeiten"])
            person = {k: copy.deepcopy(w) for k, w in stamm.items()
                      if k.startswith(MERKER_VORSATZ) or k in ("katalog_ergaenzt", "gaming_46")}
            person.update(name=name, zeit=zeit, schema_zeit=34)
            apps = hub.katalog if ab.aktiv_id == STAMM_ID and not ab.ersatz else daten.lies_json(os.path.join(ab.ordner, "apps.json"), []) or []
            daten.schreibe_json(os.path.join(ordner + ".neu", "apps.json"), [dict(copy.deepcopy(a), aktiv=False) for a in apps])
            daten.schreibe_json(os.path.join(ordner + ".neu", "einstellungen.json"), person)
            if os.path.exists(ordner):                             # Rest eines abgebrochenen Anlegens - aufheben, nicht mischen
                os.replace(ordner, "%s.alt-%s" % (ordner, hub.uhr().strftime("%Y%m%d%H%M%S")))
            os.replace(ordner + ".neu", ordner)
            ab.speichern(v)
            self._anzeige_setzen(pid, anzeige)
        log.info("Profil %s angelegt (Stufe „%s“).", pid, stufe)
        return {"id": pid}

    def aendern(self, d):
        """Name, Schutzstufe, Freigabe zum Wechseln, Auswahl der Person, Oberfläche und Franzi - jedes Feld für sich."""
        pid = str(d.get("id") or "")
        with self.hub.lock:
            v = copy.deepcopy(self.ablage.v)
            p = self._eintrag(pid, v)
            if {"name", "oberflaeche", "franzi"} & set(d):
                self._person(pid)
                self.pruefe_aenderbar(pid=pid)
            if "stufe" in d:
                p["stufe"] = self._stufe(d["stufe"])
            if "ohne_pin" in d:
                if not isinstance(d["ohne_pin"], bool):
                    raise ValueError("Wechsel ohne PIN: ja oder nein.")
                p["ohne_pin"] = d["ohne_pin"]
            if "wahl" in d:
                p["wahl"] = copy.deepcopy(d["wahl"])
            anzeige = self._anzeige_pruefen(d)
            name = self._name_frei(d["name"], ausser=pid) if "name" in d else None
            pruefe_verzeichnis(v)
            self.ablage.speichern(v)
            if name is not None:
                self._person_setzen(pid, {"name": name})
            self._anzeige_setzen(pid, anzeige)
        log.info("Profil %s geändert: %s.", pid, ", ".join(sorted(set(d) - {"id"})))
        self.durchsetzen()
        return {}

    def loeschen(self, pid):
        """Nimmt das Profil heraus. Seine Dateien werden nicht gelöscht, sondern nach sicherungen/ gelegt."""
        with self.hub.lock:
            p = self._eintrag(pid)
            if p["stamm"]:
                raise ValueError("Das erste Profil kann nicht gelöscht werden.")
            if pid == self.ablage.aktiv_id:
                raise ValueError("Dieses Profil ist gerade aktiv. Bitte zuerst wechseln.")
            v = copy.deepcopy(self.ablage.v)
            v["profile"] = [x for x in v["profile"] if x["id"] != pid]
            pruefe_verzeichnis(v)
            self.ablage.speichern(v)
            self._beiseite.pop(pid, None)
            for merker in (self.ablage._person, self.ablage.defekt, self.hinweise):
                merker.pop(pid, None)
            self._offen.discard(pid)
            ziel = os.path.join(self.hub.ordner, "sicherungen", "profil-%s-%s" % (pid, self.hub.uhr().strftime("%Y%m%d%H%M%S")))
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            os.replace(self.ablage.ordner_von(pid), ziel)
            self.hub.sichten.vergessen(pid)
            self.hub.postfaecher.vergessen(pid)
            self.hub.briefkasten.vergessen(pid)
            self.hub.telegram.vergessen(pid)
        log.info("Profil %s entfernt, Dateien liegen in %s.", pid, ziel)
        return {}

    def geraet(self, d):
        """Schalter „Kindergerät“ und die Zeit bis zum strengsten Profil."""
        with self.hub.lock:
            v = copy.deepcopy(self.ablage.v)
            if "kindergeraet" in d:
                if not isinstance(d["kindergeraet"], bool):
                    raise ValueError("Kindergerät: ja oder nein.")
                v["kindergeraet"] = d["kindergeraet"]
                if rechte.strengstes(v["profile"], v["kindergeraet"]) is None:
                    raise ValueError("Ein Kindergerät braucht mindestens ein Profil, das nicht erwachsen ist.")
            if "leerlauf_min" in d:
                if d["leerlauf_min"] not in LEERLAUF_MIN or isinstance(d["leerlauf_min"], bool):
                    raise ValueError("Leerlauf: Erlaubt sind %s Minuten." % ", ".join(map(str, LEERLAUF_MIN)))
                v["leerlauf_min"] = d["leerlauf_min"]
            self.ablage.speichern(v)
        log.info("Profile: Kindergerät %s, Leerlauf %d min.", "an" if v["kindergeraet"] else "aus", v["leerlauf_min"])
        self.durchsetzen()
        return {}

    # ------------------------------------------------------------ Oberfläche und Franzi (unabhängig von der Schutzstufe)
    @staticmethod
    def _anzeige_pruefen(d):
        aus = {}
        if "oberflaeche" in d:
            aus["oberflaeche"] = _wahl(d["oberflaeche"], OBERFLAECHEN, "Oberfläche")
        if "franzi" in d:
            aus["franzi"] = _wahl(d["franzi"], FRANZI, "Franzi")
        return aus

    def _person_setzen(self, pid, felder):
        if pid == self.ablage.aktiv_id:
            self.hub.einstellungen.update(felder)
            self.hub.einstellungen_schreiben()
        else:
            self.ablage.person_aendern(pid, felder)

    def _anzeige_setzen(self, pid, anzeige):
        if not anzeige:
            return
        v = copy.deepcopy(self.ablage.v)
        p, e, felder = self._eintrag(pid, v), self._person(pid), {}
        if "oberflaeche" in anzeige:
            o = anzeige["oberflaeche"]
            p["oberflaeche"] = o if o in NEUE_OBERFLAECHEN else None
            if o not in NEUE_OBERFLAECHEN:
                felder["startseite"] = dict(e.get("startseite") or {"lieblinge": [], "thema": "huegel"}, ansicht=o)
                d = design.einstellungen(e.get("design"))
                if o not in d["ansichten"]:                        # von den Eltern gesetzt oder freigegeben: gilt dann auch
                    felder["design"] = dict(e.get("design") or {}, ansichten=d["ansichten"] + [o])
        if "franzi" in anzeige:
            f = anzeige["franzi"]
            p["franzi"] = "hintergrund" if f == "hintergrund" else None
            war = self.franzi(p) != "aus"
            if war != (f != "aus"):
                p["franzi_aus"] = war
            felder["franzi"] = dict(e.get("franzi") or {}, aktiv=f != "aus")
        self.ablage.speichern(v)
        if felder:
            self._person_setzen(pid, felder)

    def anzeige_waehlen(self, d):
        """Die Person selbst wählt - nur, was die Eltern ihr zur Auswahl gegeben haben."""
        with self.hub.lock:
            p, anzeige = self.ablage.aktiv(), self._anzeige_pruefen(d)
            self.pruefe_aenderbar()
            if anzeige.get("oberflaeche", self.oberflaeche(p)) not in p["wahl"]["oberflaechen"] + [self.oberflaeche(p)] \
                    or anzeige.get("franzi", self.franzi(p)) not in p["wahl"]["franzi"] + [self.franzi(p)]:
                raise ValueError("Das haben Mama oder Papa nicht zur Auswahl gestellt.")
            self._anzeige_setzen(p["id"], anzeige)
            return self.kurz()

    # ------------------------------------------------------------ Laden, notfalls ein strenger Ersatz
    def laden(self, neu=False):
        """Beim Start: Stände des aktiven Profils laden. Beschädigte Daten einer Person halten den Server nie auf."""
        try:
            self._frisch_laden(neu)
        except Exception as fehler:   # noqa: BLE001 - beliebiger Inhalt
            self._ersatz_laden(fehler)

    def nach_start(self):
        """Der Server ist fertig aufgebaut: Kommt er mit diesen Daten auch zurecht?"""
        try:
            self._probe()
        except Exception as fehler:   # noqa: BLE001 - beliebiger Inhalt
            self._ersatz_laden(fehler)

    def _frisch_laden(self, neu=False):
        ab = self.ablage
        if ab.aktiv_id in ab.defekt:
            raise ValueError(ab.defekt[ab.aktiv_id])
        ab.schreiben = self._schreiben_oder_melden
        try:
            self.hub._person_laden(neu=neu)
        finally:
            del ab.schreiben

    def _schreiben_oder_melden(self, einst):
        """Umstellungen beim Laden gelten auch, wenn sie sich nicht speichern lassen: Beim nächsten Laden laufen sie erneut."""
        try:
            Ablage.schreiben(self.ablage, einst)
        except OSError as fehler:
            log.error("Einstellungen beim Laden nicht gespeichert: %s", fehler)

    def _probe(self):
        """Startseite einmal rechnen: So fällt auch Inhalt auf, der sich laden lässt, aber nicht stimmt."""
        if len(self.ablage.v["profile"]) > 1 and not self.ablage.ersatz:
            self.hub.status()
            self.hub.kacheln()

    def _ersatz_laden(self, fehler):
        """Das aktive Profil gilt ab jetzt als beschädigt: leere Stände, alle Apps aus, keine Zeit, und nichts darf starten
        (``zu``). Seine Dateien bleiben unberührt, geschrieben wird nach sicherungen/ersatz/."""
        ab, hub = self.ablage, self.hub
        pid = ab.aktiv_id
        if not isinstance(fehler, ValueError):
            log.error("Profil %s ließ sich nicht laden.", pid, exc_info=fehler)
        self._neu_laden = isinstance(fehler, OSError)
        name = _dict(ab._person.get(pid)).get("name")
        ab.defekt[pid], ab.ersatz = str(fehler) or type(fehler).__name__, pid
        shutil.rmtree(ab.person_ordner(), ignore_errors=True)
        hub.einstellungen = dict(ab._geraet, name=name if isinstance(name, str) else "", schema_zeit=34, gaming_46=True,
                                 zeit={k: {"schultag": 0, "frei": 0} for k in ("budget_min", "gaming_min")},
                                 katalog_ergaenzt=list(katalog.NACHTRAEGLICH))
        ab.schreiben = ab.merken                                   # beim Laden nichts schreiben: Der Speicher kann voll sein
        try:
            hub._person_laden()
        finally:
            del ab.schreiben
        self.hinweis(pid, "Die Daten sind beschädigt (%s). Es startet nichts, bis ihr eine Sicherung einspielt oder das Profil "
                          "neu anlegt. Die Dateien sind noch da." % ab.defekt[pid])

    # ------------------------------------------------------------ Wechseln
    def _beenden(self):
        """Nichts läuft unter den Rechten der anderen Person weiter. Ein schlafender Fernseher bleibt dabei dunkel."""
        hub = self.hub
        if hub.system.retropie_zustand()[0] or (hub.aktuell and not (hub.schlafen or hub.nachtruhe)):
            hub.zurueck()
        if hub.raum is not None:
            hub.raum_schliessen()

    def zu_spaet(self):
        """Etwas startete, während das Profil wechselte: beenden, auch wenn es sich noch nicht als laufend meldet."""
        hub = self.hub
        log.warning("Start während eines Profilwechsels - zurück zur Startseite.")
        hub.system.retropie("stop")
        hub.system.spiel("stop")
        hub.zurueck()

    def stand_von(self, pid):
        """Stände einer Person, die gerade nicht aktiv ist, aber seit dem Start schon einmal war - sonst None."""
        return self._beiseite.get(pid)

    def beiseite(self, pid, name):
        return (self._beiseite.get(pid) or {}).get(name)

    def diamanten_laden(self, mz, pid=None):
        """Diamanten-Konto einer Person (Vorgabe: aktives Profil), abgeglichen mit Mein Tag (Stand von 8.x). Erwachsene haben keine Diamanten."""
        ab = self.ablage
        pid = pid or ab.aktiv_id
        ordner = ab.person_ordner() if pid == ab.aktiv_id else ab.ordner_von(pid)
        konto = diamanten.Konto(os.path.join(ordner, diamanten.DATEI), lambda: (self.ablage.finde(pid) or {}).get("stufe") != "erwachsen" and not self.sachlich(pid))
        konto.abgleichen(self.hub.uhr(), mz)
        return konto

    def _stand_speichern(self, pid):
        """Vor dem Wechsel. Geht das nicht, bleibt der Stand im Speicher und ``_nachholen`` versucht es weiter."""
        hub = self.hub
        for was, tun in (("Zeitkonto", hub.speichere_konto), ("Meldungen", lambda: hub.familie.speichern(sofort=True)),
                         ("Videothek", hub.videothek.speichern_wenn_noetig)):
            try:
                tun()
            except OSError as fehler:
                log.error("Profil %s: %s nicht gespeichert (%s) - bleibt im Speicher.", pid, was, fehler)
                self._offen.add(pid)

    def wechseln(self, pid, eltern=False, grund="gewählt", rueckfall=False):
        """Anderes Profil aktiv machen. Rückgabe Entscheid; verboten heißt: nichts hat sich geändert.
        ``rueckfall``: Der Server selbst geht zum strengsten Profil. Das gelingt immer, auch ohne Platz auf der Platte."""
        hub, ab = self.hub, self.ablage
        with hub.lock:
            e = rechte.darf_wechseln(ab.finde(pid), ab.v["profile"], self.kindergeraet, eltern or rueckfall)
            if not e.erlaubt:
                return rechte.JA if pid == ab.aktiv_id and not self.zu() else e
            if rueckfall:
                self._auswahl = True                               # ab hier startet nichts mehr, was auch immer noch schiefgeht
                self.marke += 1
            elif pid == ab.aktiv_id and pid not in ab.defekt:
                if self._auswahl:                                  # genau dieses Profil gewählt
                    self._auswahl, hub.letzte_eingabe = False, hub.monoton()
                    self.marke += 1
                    log.info("Profil gewählt: %s (%s).", pid, grund)
                    hub.angestossen()
                return e
        try:
            self._beenden()
        except Exception:   # noqa: BLE001
            if not rueckfall:
                raise
            log.exception("Rückfall: Laufendes ließ sich nicht beenden.")
        with hub.lock:
            e = rechte.darf_wechseln(ab.finde(pid), ab.v["profile"], self.kindergeraet, eltern or rueckfall)
            if not e.erlaubt:                                      # inzwischen kann sich etwas geändert haben
                return e
            alt, alt_ersatz = ab.aktiv_id, ab.ersatz
            if not alt_ersatz:
                self._stand_speichern(alt)
            ab.merken(hub.einstellungen)
            stand = {a: hub.__dict__[a] for a in PERSON_ATTRIBUTE}
            alt_grund = ab.defekt.get(alt)
            nachzuegler = hub.aktuell and not (hub.schlafen or hub.nachtruhe)
            try:
                self._einsetzen(pid, alt)
            except Exception as fehler:   # noqa: BLE001
                try:
                    if not rueckfall:
                        raise fehler
                    self._ersatz_laden(fehler)
                except Exception:   # noqa: BLE001
                    ab.aktiv_id, ab.ersatz = alt, alt_ersatz       # lieber beim alten Profil bleiben als halb gewechselt
                    hub.__dict__.update(stand)
                    if alt_grund:
                        ab.defekt[alt] = alt_grund
                    self._notsperre = self._notsperre or rueckfall
                    log.exception("Profil %s ließ sich nicht laden - %s bleibt aktiv.", pid, alt)
                    return rechte.Entscheid(False, "Dieses Profil lässt sich gerade nicht öffnen. Bitte Mama oder Papa holen.",
                                            "recht")
            if pid != alt and not alt_ersatz:
                self._beiseite[alt] = stand
            self._beiseite.pop(pid, None)
            self._offen.discard(pid)                               # wieder aktiv: Der Hub speichert selbst
            self._auswahl, self._notsperre = rueckfall and self._mehrere(), False
            self.marke += 1
            hub.aktuell = None
            hub.meldung = dict(hub.meldung, text="")               # der letzte Hinweis war für die andere Person
            if not rueckfall:
                hub.letzte_eingabe = hub.monoton()
        if nachzuegler:                                            # kam zwischen Beenden und Wechsel dazu
            hub.zurueck()
        log.info("Profil gewechselt: %s → %s (%s).", alt, pid, grund)
        hub.richtlinie_im_hintergrund()                            # erlaubte Seiten hängen an den Apps der Person
        hub.angestossen()
        return rechte.JA

    def _einsetzen(self, pid, alt):
        """Stände des Profils in den Hub legen: aus dem Speicher oder von der Platte. Nur unter hub.lock."""
        hub, ab = self.hub, self.ablage
        ab.aktiv_id, ab.ersatz = pid, None
        if pid in self._beiseite and pid not in ab.defekt:
            hub.__dict__.update(self._beiseite[pid], einstellungen=ab.zusammen(pid))
            hub.konto.regeln = hub._regeln()
            hub.sichten.vergessen(pid)
            return
        ab.neu_lesen(pid)
        self.hinweise.pop(pid, None)
        hub.einstellungen = ab.zusammen(pid)
        self._frisch_laden()
        self._probe()
        hub._meintag_erledigt |= hub.sichten.vergessen(pid)         # nicht zweimal an dasselbe erinnern

    def durchsetzen(self):
        """Nach Änderungen der Eltern: Ist das aktive Profil hier nicht (mehr) erlaubt, gilt sofort das strengste."""
        if self.ablage.aktiv() not in self._sichtbar():
            self._zum_strengsten("Kindergerät")

    def _zum_strengsten(self, grund):
        """Automatischer Rückfall - der einzige Weg ins strengste Profil ohne dessen PIN-Einstellung."""
        streng = rechte.strengstes(self.ablage.v["profile"], self.kindergeraet)["id"]
        if streng != self.ablage.aktiv_id:
            self.wechseln(streng, rueckfall=True, grund=grund)
        elif self._mehrere() and not self._auswahl:                # schon aktiv: Trotzdem weiß niemand, wer da jetzt sitzt
            self._auswahl = True
            self.hub.meldung = dict(self.hub.meldung, text="")
            self.marke += 1
            log.info("Auswahl nötig (%s).", grund)
            self._beenden()
            self.hub.angestossen()

    def takt(self, ruhig_s):
        """Alle 5 s: nach Leerlauf oder wenn der Fernseher schläft, gilt wieder das strengste Profil."""
        hub = self.hub
        if hub.monoton() - self._nachgeholt >= NACHHOLEN_S:
            self._nachgeholt = hub.monoton()
            self._nachholen()
        if len(self.ablage.v["profile"]) < 2:
            return
        laeuft = hub.aktuell or getattr(hub, "_retro_laeuft", False) or hub.hoerbuch_laeuft()
        if ruhig_s >= (APP_LEERLAUF_S if laeuft else self.ablage.v["leerlauf_min"] * 60) or hub.schlafen or hub.nachtruhe:
            self._zum_strengsten("Leerlauf")
        if self.zu() and hub.aktuell and not (hub.schlafen or hub.nachtruhe):
            self._beenden()                                        # was sich trotzdem als laufend meldet, endet hier

    def _nachholen(self):
        """Was ein voller oder gesperrter Speicher verhindert hat, noch einmal versuchen."""
        hub, ab = self.hub, self.ablage
        if not (self._offen or ab.umstieg_offen or (self._neu_laden and ab.ersatz)):
            return
        try:
            with hub.lock:
                nachgeholt = ab.umstieg_offen
                if nachgeholt:
                    ab.umstieg_nachholen(hub.uhr())
                for pid in sorted(self._offen):
                    self._beiseite_speichern(pid)
                    self._offen.discard(pid)
        except (OSError, ValueError) as fehler:
            log.warning("Speichern geht noch nicht: %s", fehler)
            return
        if nachgeholt:                                             # auf der Platte lagen vielleicht doch mehrere Profile
            self._zum_strengsten("Umstieg nachgeholt")
        if self._neu_laden and ab.ersatz:
            with hub.lock:
                pid = ab.aktiv_id
                try:
                    self._einsetzen(pid, pid)
                    self._neu_laden = False
                    log.info("Profil %s ist wieder lesbar.", pid)
                except Exception as fehler:   # noqa: BLE001
                    self._ersatz_laden(fehler)

    def _beiseite_speichern(self, pid):
        stand = self._beiseite.get(pid)
        if stand is None:                                          # aktiv: Der Hub speichert selbst
            return
        wo = self.ablage.ordner_von(pid)
        stand["nutzung"].speichern()
        stand["familie"].speichern(sofort=True)
        for name, inhalt in (("zeitkonto.json", stand["konto"].zustand), ("meintag.json", stand["meintag_zustand"]),
                             ("franzi.json", stand["franzi_zustand"])):
            if inhalt:
                daten.schreibe_json(os.path.join(wo, name), inhalt)
        self.ablage._person_schreiben(pid)
        log.info("Profil %s: Stand nachträglich gespeichert.", pid)

    # ------------------------------------------------------------ Eltern-Seite: Änderungen treffen das richtige Profil
    def sitzung_merken(self, token):
        """Die Eltern-Seite hat die Daten des aktiven Profils geladen."""
        self._sitzung = {t: p for t, p in self._sitzung.items() if t in self.hub.sitzungen}
        self._sitzung[token] = self.ablage.aktiv_id

    def sitzung_passt(self, token):
        """False: seit dem Laden ist ein anderes Profil aktiv - Speichern träfe die falsche Person."""
        return self._sitzung.get(token, self.ablage.aktiv_id) == self.ablage.aktiv_id


# ---------------------------------------------------------------- Rückweg auf 8.x
def status(ordner):
    v = _lesen(ordner)
    if v is None:
        return ["Keine Profile - der Datenordner ist auf dem Stand von 8.x."]
    zeilen = ["Das erste Profil liegt im Datenordner. Version 8.x kann ihn sofort benutzen, ohne Umbau."]
    weitere = [p["id"] for p in v["profile"] if not p["stamm"]]
    if weitere:
        zeilen.append("Diese Profile sieht 8.x nicht, ihre Dateien bleiben liegen: %s." % ", ".join(weitere))
    if os.path.isdir(os.path.join(ordner, SICHERUNG)):
        zeilen.append("Sicherung von vor dem Umstieg: %s" % os.path.join(ordner, SICHERUNG))
    return zeilen


def wiederherstellen(ordner, jetzt=None):
    """Genau der Stand von vor v9 (Fortschritt aus der v9-Zeit gilt dann nicht mehr). Nur nötig, wenn dieser Stand gewünscht
    ist. Nichts wird gelöscht: Der jetzige Stand liegt danach in sicherungen/v9-<zeit>/."""
    quelle = os.path.join(ordner, SICHERUNG)
    if not os.path.isdir(quelle):
        raise ValueError("Es gibt keine Sicherung von vor v9 (%s)." % quelle)
    ablage = os.path.join(ordner, "sicherungen", "v9-" + (jetzt or datetime.now()).strftime("%Y%m%d%H%M%S"))
    os.makedirs(ablage, mode=0o700)
    for name in sorted(os.listdir(ordner)):
        pfad = os.path.join(ordner, name)
        if name.endswith(".json") and not name.startswith(".") and os.path.isfile(pfad):
            shutil.copy2(pfad, os.path.join(ablage, name))
    for name in sorted(os.listdir(quelle)):                         # erst alles zurück, dann das Neue weg
        neu = os.path.join(ordner, name + ".ff-neu")
        shutil.copy2(os.path.join(quelle, name), neu)
        os.replace(neu, os.path.join(ordner, name))
    for name in os.listdir(ablage):
        if not os.path.exists(os.path.join(quelle, name)):
            os.remove(os.path.join(ordner, name))
    if os.path.isdir(os.path.join(ordner, ORDNER)):
        os.replace(os.path.join(ordner, ORDNER), os.path.join(ablage, ORDNER))
    os.replace(quelle, os.path.join(ablage, "vor-v9"))
    _protokoll(ordner, jetzt or datetime.now(), ZURUECK % SCHEMA)
    return ablage


def main(argv):
    if len(argv) != 2 or argv[0] not in ("status", "wiederherstellen") or not os.path.isdir(argv[1]):
        print("Aufruf: python3 -m fernsehfranzi.profile status|wiederherstellen <datenordner>   (Server vorher beenden)")
        return 2
    if argv[0] == "status":
        print("\n".join(status(argv[1])))
        return 0
    try:
        print("Stand von vor v9 ist zurück. Der bisherige Stand liegt in %s." % wiederherstellen(argv[1]))
    except ValueError as fehler:
        print(fehler)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
