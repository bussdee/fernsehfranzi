"""FernsehFranzi 9 - Nachrichten-Eingang: Jede Meldung landet zuerst im Postfach der Person, für die sie gedacht ist.

Franzi, eine Karte oder ein Hinweis sind nur Arten, eine Meldung zu zeigen. Was nicht gezeigt wird (Franzi im Hintergrund oder aus,
Fernseher aus, anderes Profil am Fernseher), liegt trotzdem hier und geht nicht verloren.

Datei ``eingang.json`` im Ordner der Person:

    {"schema": 1, "naechste": 8, "bis": "", "eintraege": [{"nr": 7, "art": "eltern", "wichtig": "hoch", "text": "…", "sachlich": "…",
     "quelle": "Mama", "zeit": "…", "gelesen": null, "erledigt": null, "antworten": [], "antwort": null, "bleibt": true, …}]}

``Eingang`` kennt nur diese Datei. ``Postfaecher`` kennt den Hub: Es findet das richtige Postfach, legt ab und zeigt dann - oder nicht.
Das erste Profil trägt bleibende Meldungen zusätzlich in ``familie.json`` ein (Format von 8.x), damit sie nach einem Rückweg da sind.
"""
import copy
import logging
import os
import re

from . import daten
from .profile import STAMM_ID

log = logging.getLogger("fernsehfranzi.eingang")

DATEI = "eingang.json"
SCHEMA = 1
HOECHSTENS = 100                             # je Person, ungelesene Nachrichten von Menschen dürfen darüber hinaus bleiben
MENSCHEN_HOECHSTENS = 400                    # davon höchstens so viele; fällt doch eine heraus, erfahren es die Eltern
ZEIT_HOECHSTENS = 20                         # davon Zeitwarnungen, Wecker und Hilfe
SPIEGEL_MAX = 30                             # familie.json, wie in 8.x
TEXT_MAX = 140                               # auf der Karte am Fernseher
LANG_MAX = 2000                              # ganzer Text einer Nachricht der Eltern, zu lesen im Postfach
NACHHOLEN_S = 60                             # Ungespeichertes (Karte voll, Zähler) höchstens einmal je Minute schreiben

# Art -> Wichtigkeit
ARTEN = {"zeit": "hoch", "wecker": "hoch", "hilfe": "hoch", "eltern": "hoch", "umfrage": "hoch", "erinnerung": "normal",
         "meintag": "normal", "schule": "normal", "franzi": "normal", "freund": "normal", "post": "normal", "belohnung": "niedrig",
         "system": "niedrig"}
IMMER = frozenset(("zeit", "wecker", "hilfe"))                                       # standen schon auf dem Bildschirm, zählen nie als neu
AUCH_OHNE_FRANZI = IMMER | {"eltern", "umfrage", "erinnerung", "system"}             # erscheinen, auch wenn Franzi bewusst aus ist
VON_MENSCHEN = frozenset(("eltern", "umfrage", "freund", "post"))
VON_FRANZI = frozenset(("franzi", "meintag", "belohnung", "erinnerung", "schule"))   # sagt Franzi, wenn sie Begleiterin ist
QUELLE_ART = {"Franzi": "franzi", "Mein Tag": "meintag", "Klassenkiste": "schule", "Morgen-Check": "schule", "Post": "post",
              "Kalender": "erinnerung", "Erinnerung": "erinnerung", "Bewegungspause": "zeit", "Lern-Check": "zeit"}
# Zwei Orte (P18): Was jemand geschrieben hat, steht im Postfach. Alles andere steht im Benachrichtigungs-Center, in fünf Gruppen.
NACHRICHTEN = VON_MENSCHEN
GRUPPEN = {"zeit": ("zeit",), "wecker": ("wecker",), "system": ("hilfe", "system"), "franzi": ("franzi", "meintag", "erinnerung", "schule"),
           "belohnung": ("belohnung",)}
GRUPPE = {art: g for g, arten in GRUPPEN.items() for art in arten}
# Wohin führt „Öffnen“ an einer Meldung?
ZIEL_QUELLE = {"Kalender": "spiel-kalender", "Klassenkiste": "spiel-schule", "Morgen-Check": "spiel-schule", "Post": "spiel-nachrichten"}
ZIEL_ART = {"meintag": "spiel-meintag", "belohnung": "spiel-meintag", "wecker": "spiel-wecker"}
ZUSTAENDE = ("gelesen", "erledigt", "neu")
FELDER_TV = ("nr", "art", "wichtig", "zeit", "gelesen", "erledigt", "antworten", "antwort", "chat", "medium", "bleibt",
             "betreff", "lang", "faden")
_BILDZEICHEN = re.compile("[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+ ?")


def ohne_bildzeichen(text):
    return " ".join(_BILDZEICHEN.sub("", str(text or "")).split()) or str(text or "")


def von_mensch(e):
    """Hat das jemand geschrieben? Auch „Erinnerung von Mama“ (/erinnern)."""
    return e["art"] in VON_MENSCHEN or e["quelle"].startswith("Erinnerung von ")


def darstellung(art, franzi):
    """Die eine Regel, wie eine Meldung erscheint. Rückgabe: blase | karte | eingang (gar nicht).
    ``franzi``: begleiterin | hintergrund | aus (bewusst ausgeschaltet) | nie (noch nie eingeschaltet, so ist es ab Werk).
    Bei „nie“ ist alles wie in 8.0.317. Bei „aus“ erscheinen Nachrichten, Antworten und Fragen der Eltern, Erinnerungen und Termine
    als schlichte Karte (entschieden am 23.12.2026), der Rest liegt still im Eingang. Die Oberfläche filtert nicht noch einmal."""
    if art in IMMER or art == "umfrage" or franzi == "nie":
        return "karte"
    if franzi == "aus":
        return "karte" if art in AUCH_OHNE_FRANZI else "eingang"
    return "blase" if franzi == "begleiterin" and art in VON_FRANZI else "karte"


def fassung(e, franzi):
    """(Quelle, Text, Symbol), wie die Meldung bei dieser Einstellung lautet: Ohne Begleiterin spricht Franzi nicht."""
    if franzi in ("begleiterin", "nie") or e["art"] not in VON_FRANZI | IMMER:
        return e["quelle"], e["text"], e.get("symbol")
    aus_franzi = e["quelle"] == "Franzi"
    return "Erinnerung" if aus_franzi else e["quelle"], e["sachlich"], None if aus_franzi else e.get("symbol")


def _gueltig(d):
    return isinstance(d, dict) and d.get("schema") == SCHEMA and isinstance(d.get("naechste"), int) and isinstance(d.get("eintraege"), list) \
        and all(isinstance(e, dict) and isinstance(e.get("nr"), int) and e.get("art") in ARTEN
                and all(isinstance(e.get(k), str) for k in ("text", "sachlich", "quelle", "zeit")) for e in d["eintraege"])


class Eingang:
    def __init__(self, pfad):
        self.pfad = pfad
        d = daten.lies_json(pfad)
        if d is not None and not _gueltig(d):
            log.error("%s ist beschädigt und wird zur Seite gelegt.", pfad)
            try:
                os.replace(pfad, pfad + ".kaputt")
            except OSError:
                pass
            d = None
        self.d = d or {"schema": SCHEMA, "naechste": 1, "bis": "", "eintraege": []}
        self.ungespeichert = self.ohne_alte = False
        self.verloren = 0                             # Ungelesenes von Menschen, das keinen Platz mehr hatte (seit dem Start)

    @property
    def eintraege(self):
        return self.d["eintraege"]

    def finde(self, nr):
        return next((e for e in self.eintraege if e["nr"] == nr), None)

    def speichern(self):
        """Eine volle Karte hält keine Meldung auf: Sie gilt im Speicher und wird später geschrieben."""
        try:
            daten.schreibe_json(self.pfad, self.d)
            self.ungespeichert = False
        except OSError as fehler:
            if not self.ungespeichert:
                log.error("Nachrichten-Eingang nicht gespeichert: %s", fehler)
            self.ungespeichert = True

    def ablegen(self, zeit, art, text, quelle="", sachlich=None, schluessel=None, reihe=None, **mehr):
        """Neuer Eintrag. None: Diesen Schlüssel gibt es schon (dieselbe Erinnerung noch einmal). ``reihe``: Der neue Eintrag
        ersetzt den vorigen derselben Reihe (die Hinweise einer Liste von Mein Tag)."""
        if art not in ARTEN:
            raise ValueError("Unbekannte Art der Meldung: %s" % art)
        if schluessel and any(e.get("schluessel") == schluessel for e in self.eintraege):
            return None
        e = {"nr": self.d["naechste"], "art": art, "wichtig": ARTEN[art], "text": text, "quelle": quelle or "", "zeit": zeit,
             "sachlich": (ohne_bildzeichen(sachlich or text) if art in VON_FRANZI | IMMER else text)[:TEXT_MAX],
             "gelesen": None, "erledigt": None, "antworten": [], "antwort": None, "bleibt": False}
        e.update({k: v for k, v in mehr.items() if v is not None})
        if schluessel:
            e["schluessel"] = schluessel
        if reihe:
            e["reihe"] = reihe
            self.d["eintraege"] = [x for x in self.eintraege if x.get("reihe") != reihe]
        self.d["naechste"] += 1
        self.eintraege.append(e)
        self._kuerzen()
        self.speichern()
        return e

    def _kuerzen(self):
        """Unwichtiges zuerst: Gelesenes, dann ungelesene Hinweise. Ungelesenes von Menschen bleibt."""
        def weg(e):
            self.eintraege.remove(e)
            if e["bleibt"]:
                self.d["bis"] = max(self.d["bis"], e["zeit"])
        zeit = [e for e in self.eintraege if e["art"] in IMMER]
        for e in zeit[:-ZEIT_HOECHSTENS]:
            weg(e)
        while len(self.eintraege) > HOECHSTENS:
            alt = self.eintraege[:-1]
            e = next((e for e in alt if e["gelesen"]), None) or min((e for e in alt if not von_mensch(e)), default=None,
                                                                    key=lambda e: {"niedrig": 0, "normal": 1}.get(e["wichtig"], 0 if e["art"] in IMMER else 2))
            if e is None:
                if len(self.eintraege) <= MENSCHEN_HOECHSTENS:
                    break
                e, self.verloren = alt[0], self.verloren + 1
            weg(e)

    def setzen(self, nummern, zustand, zeit):
        """Gelesen, erledigt oder wieder neu. Rückgabe: die geänderten Einträge."""
        if zustand not in ZUSTAENDE:
            raise ValueError("Zustand: gelesen, erledigt oder neu.")
        neu = []
        for e in self.eintraege:
            if e["nr"] not in nummern:
                continue
            vorher = (e["gelesen"], e["erledigt"])
            if zustand == "neu":
                e["gelesen"] = e["erledigt"] = None
            else:
                e["gelesen"] = e["gelesen"] or zeit
                if zustand == "erledigt":
                    e["erledigt"] = e["erledigt"] or zeit
            if vorher != (e["gelesen"], e["erledigt"]):
                neu.append(e)
        if neu:
            self.speichern()
        return neu

    def neu_anzahl(self, gesperrt=()):
        """Zähler am Eingang. Zeitwarnungen, Wecker und Hilfe standen schon auf dem Bildschirm und zählen nicht. Andere kurze
        Hinweise gelten beim Ablegen als gelesen, wenn sie jemand sehen konnte (``Postfaecher.zustellen``)."""
        return sum(1 for e in self.eintraege if not e["gelesen"] and e["art"] not in IMMER and e.get("chat") not in gesperrt)

    # ------------------------------------------------------------ 8.x
    def uebernehmen(self, alt):
        """Bleibende Meldungen aus ``familie.json``, die hier fehlen: beim ersten Mal alle, nach einem Ausflug zu 8.x das Neue.
        Ändert die Nummern in ``alt``, wenn sie hier schon vergeben sind. Rückgabe: hat sich etwas geändert?"""
        geaendert = False
        for m in alt:
            if not isinstance(m, dict) or not isinstance(m.get("nr"), int) or not isinstance(m.get("text"), str) or not isinstance(m.get("zeit"), str):
                continue
            da = next((e for e in self.eintraege if (e["zeit"], e["text"]) == (m["zeit"], m["text"])), None)
            if da:
                if m.get("gesehen") and not da["gelesen"]:
                    da["gelesen"], geaendert = m["gesehen"], True
                antwort = (m.get("umfrage") or {}).get("antwort")
                if antwort and not da["antwort"]:                                    # in 8.x beantwortet
                    da.update(antwort=antwort, gelesen=da["gelesen"] or m["zeit"], erledigt=da["gelesen"] or m["zeit"])
                    geaendert = True
                continue
            if self.d["bis"] and m["zeit"] <= self.d["bis"]:
                continue
            quelle, umfrage = str(m.get("quelle") or ""), m.get("umfrage") or {}
            art = "umfrage" if umfrage else QUELLE_ART.get(quelle) or ("erinnerung" if quelle.startswith("Erinnerung") else "eltern")
            nr = m["nr"] if not self.finde(m["nr"]) else self.d["naechste"]
            self.d["naechste"] = max(self.d["naechste"], nr + 1)
            m["nr"] = nr
            e = {"nr": nr, "art": art, "wichtig": ARTEN[art], "text": m["text"], "quelle": quelle, "zeit": m["zeit"],
                 "sachlich": ohne_bildzeichen(m["text"]) if art in VON_FRANZI else m["text"], "gelesen": m.get("gesehen"), "erledigt": None,
                 "antworten": list(umfrage.get("optionen") or []), "antwort": umfrage.get("antwort"), "bleibt": True}
            e.update({k: m[k] for k in ("chat", "symbol", "medium", "klang", "wiederholt") if m.get(k) is not None})
            self.eintraege.append(e)
            geaendert = True
        if geaendert:
            self.eintraege.sort(key=lambda e: (e["zeit"], e["nr"]))
            self._kuerzen()
            self.speichern()
        return geaendert

    @staticmethod
    def wie_8x(e):
        """Eintrag im Format von ``familie.json`` in 8.x."""
        umfrage = {"optionen": list(e["antworten"]), **({"antwort": e["antwort"]} if e.get("antwort") else {})} if e["art"] == "umfrage" else None
        return {"nr": e["nr"], "text": e["text"], "quelle": e["quelle"], "zeit": e["zeit"], "gesehen": e["gelesen"], "chat": e.get("chat"),
                "symbol": e.get("symbol"), "medium": e.get("medium"), "klang": e.get("klang"), **({"umfrage": umfrage} if umfrage else {}),
                **({"wiederholt": e["wiederholt"]} if e.get("wiederholt") else {})}


class Postfaecher:
    """Zustellen und zeigen. Alle Aufrufe laufen unter ``hub.lock``, gezeigt wird danach."""

    def __init__(self, hub):
        self.hub = hub
        self._offen = {}                                              # Pfad -> Eingang (einmal gelesen, dann im Speicher)
        self._nachgeholt = 0

    # ------------------------------------------------------------ Welches Postfach?
    def aktiv_id(self):
        return self.hub.profile.ablage.aktiv_id

    def ids(self):
        return [p["id"] for p in self.hub.profile.ablage.v["profile"]]

    def pruefe_id(self, pid):
        if pid not in self.ids():
            raise ValueError("Dieses Profil gibt es nicht.")
        return pid

    def empfaenger(self, wert):
        """Auswahl der Eltern -> Profil. Mit nur einem Profil braucht es keine Angabe."""
        ids = self.ids()
        if wert in (None, ""):
            if len(ids) > 1:
                raise ValueError("Für wen ist das? Bitte ein Profil auswählen.")
            return ids[0]
        return self.pruefe_id(wert)

    def von(self, pid=None):
        """Postfach einer Person (Vorgabe: aktives Profil)."""
        ab = self.hub.profile.ablage
        pid = pid or ab.aktiv_id
        # Auch bei einem beschädigten Profil liegt Post im echten Ordner: Der Ersatz wird bei jedem Start geleert
        pfad, ersatz = os.path.join(ab.ordner_von(pid), DATEI), ab.ersatz == pid
        with self.hub.lock:
            da = self._offen.get(pfad)
            if da is None or (da.ohne_alte and not ersatz):
                if da is None or not da.ungespeichert:
                    da = self._offen[pfad] = Eingang(pfad)
                da.ohne_alte = ersatz                                 # seine familie.json bleibt bis zur Reparatur unberührt
                if not ersatz:
                    self._alte(pid, da.uebernehmen)
            return da

    def _alte(self, pid, tun):
        """``tun(liste)`` auf den Meldungen in ``familie.json`` (Format 8.x). Gibt es True zurück, wird die Datei geschrieben."""
        ab = self.hub.profile.ablage
        familie = self.hub.__dict__.get("familie") if pid == ab.aktiv_id else self.hub.profile.beiseite(pid, "familie")
        try:
            if familie is not None:
                if tun(familie.zustand.setdefault("meldungen", [])):
                    familie.speichern(sofort=True)
                return
            pfad = os.path.join(ab.ordner_von(pid), "familie.json")
            zustand = daten.lies_json(pfad, {}) or {}
            if isinstance(zustand, dict) and tun(zustand.setdefault("meldungen", [])):
                daten.schreibe_json(pfad, zustand)
        except OSError as fehler:
            log.error("familie.json nicht gespeichert: %s", fehler)

    def _spiegeln(self, pid, eintraege):
        """8.x kennt nur das erste Profil, also braucht nur dieses den Spiegel."""
        eintraege = [e for e in eintraege if e["bleibt"]]
        if pid != STAMM_ID or not eintraege or self.hub.profile.ablage.ersatz == STAMM_ID:
            return

        def tun(liste):
            for e in eintraege:
                m = next((m for m in liste if m.get("nr") == e["nr"]), None)
                if m is None:
                    liste.append(Eingang.wie_8x(e))
                else:
                    m.update(Eingang.wie_8x(e))
            del liste[:-SPIEGEL_MAX]
            return True
        self._alte(pid, tun)

    def vergessen(self, pid):
        """Profil gelöscht: Seine Dateien sind umgezogen."""
        self._offen.pop(os.path.join(self.hub.profile.ablage.ordner_von(pid), DATEI), None)

    # ------------------------------------------------------------ Zustellen
    def franzi(self, pid=None):
        """begleiterin | hintergrund | aus | nie (siehe ``darstellung``)"""
        p = self.hub.profile.ablage.finde(pid or self.aktiv_id())
        f = self.hub.profile.franzi(p)
        return "nie" if f == "aus" and not p.get("franzi_aus") else f

    def am_fernseher(self, pid):
        """Sitzt diese Person gerade davor? Nach dem Rückfall ist das offen, bis jemand gewählt hat."""
        return pid == self.aktiv_id() and not self.hub.profile.zu()

    def zustellen(self, text, art=None, quelle="", profil=None, wie="nachricht", sachlich=None, wecken=False, umfrage=None, hinweis=True,
                  **felder):
        """Ablegen, dann zeigen. ``wie``: nachricht (Klang und Hinweis), warnung (Gong und Hinweis), kurz (nur Hinweis auf der
        Startseite), still (steht schon anders auf dem Bildschirm). Rückgabe: Eintrag oder None (Schlüssel schon da)."""
        text = str(text or "").strip()[:TEXT_MAX]
        if not text:
            raise ValueError("Die Nachricht ist leer.")
        pid = self.pruefe_id(profil) if profil else self.aktiv_id()
        art = art or QUELLE_ART.get(quelle or "", "eltern")
        jetzt = self.hub.uhr().isoformat(timespec="seconds")
        with self.hub.lock:
            fach = self.von(pid)
            verloren = fach.verloren
            e = fach.ablegen(jetzt, art, text, quelle, sachlich, antworten=list(umfrage["optionen"]) if umfrage else None,
                             gelesen=jetzt if wie != "still" and self._sofort_gesehen(pid, art, felder.get("bleibt")) else None, **felder)
            if e is None:
                return None
            self._spiegeln(pid, [e])
        self.eltern_warnen(pid, not verloren and fach.verloren)
        if wie != "still":
            self._zeigen(pid, e, wie, wecken, hinweis)
        return e

    def _sofort_gesehen(self, pid, art, bleibt):
        """Ein kurzer Hinweis, der gleich auf dem Bildschirm steht, ist danach nicht mehr neu. Was auf eine Bestätigung wartet, von
        Menschen kommt oder bei dunklem Fernseher eintrifft, schon."""
        if bleibt or art in IMMER | VON_MENSCHEN or not self.am_fernseher(pid):
            return False
        franzi = self.franzi(pid)
        return darstellung(art, franzi) != "eingang" and (franzi == "nie" or not (self.hub.still() or getattr(self.hub, "schlafen", False)))

    def eltern_warnen(self, pid, voll=False):
        """Einmal Bescheid sagen, wenn eine Nachricht (noch) nicht ankommt."""
        profile = self.hub.profile
        if pid != self.aktiv_id():
            profile.ablage.person(pid)                                # stellt fest, ob die Daten zu gebrauchen sind
        if pid in profile.ablage.defekt and pid not in profile.hinweise:
            profile.hinweis(pid, "Die Daten sind beschädigt. Nachrichten werden aufgehoben und erscheinen, sobald das Profil wieder geht.")
        if voll:
            self.hub.telegram.melde_eltern("geraet", "Der Eingang von %s ist voll mit ungelesenen Nachrichten. Die ältesten fallen jetzt heraus." %
                                           profile.name(pid))

    def _zeigen(self, pid, e, wie, wecken, hinweis):
        hub = self.hub
        if self.am_fernseher(pid):
            franzi = self.franzi(pid)
            if darstellung(e["art"], franzi) == "eingang":
                return
            quelle, text, _ = fassung(e, franzi)
            voll = "%s: %s" % (quelle, text) if quelle else text
        else:                                                         # nichts vom Inhalt, und nur, wenn es jemand holen soll
            if hub.profile.zu() or not hinweis or wie == "kurz" or e["art"] not in ("eltern", "umfrage", "erinnerung", "meintag") \
                    or "eingang" in (darstellung(e["art"], self.franzi()), darstellung(e["art"], self.franzi(pid))):
                return
            voll = "Für %s gibt es %s." % (hub.profile.name(pid), "eine Erinnerung" if e["art"] in ("erinnerung", "meintag") else "eine Nachricht")
        if wecken and getattr(hub, "schlafen", False) and not hub.still():      # 8.0.63: Standby - erst den Fernseher an
            hub.fernseher_an()
        if wie == "nachricht":
            hub.familie._zeigen(voll, e.get("klang") if self.am_fernseher(pid) else None)
        elif wie == "warnung":
            hub._warnung_zeigen(voll)
        else:
            hub.melde(voll)

    # ------------------------------------------------------------ Lesen (nur das eigene Postfach)
    def _gesperrt(self):
        return self.hub.telegram.gesperrte_chats()

    def offene(self):
        """Was als Karte oder Sprechblase auf dem Bildschirm stehen soll, bis es jemand bestätigt."""
        if self.hub.profile.zu():
            return []
        franzi, gesperrt = self.franzi(), self._gesperrt()
        return [e for e in self.von().eintraege if e["bleibt"] and not e["gelesen"] and e.get("chat") not in gesperrt
                and darstellung(e["art"], franzi) != "eingang"]

    def fuer_status(self):
        """``neu`` wie in P3 (alles zusammen), dazu getrennt: Nachrichten im Postfach und Benachrichtigungen."""
        if self.hub.profile.zu():
            return {"neu": 0, "nachrichten": 0, "benachrichtigungen": 0}
        return {"neu": self.von().neu_anzahl(self._gesperrt()), "nachrichten": self.hub.briefkasten.ungelesen(),
                "benachrichtigungen": self.benachrichtigungen_neu()}

    def benachrichtigungen_neu(self):
        return sum(1 for e in self.von().eintraege if not e["gelesen"] and e["art"] not in NACHRICHTEN and e["art"] not in IMMER)

    def center(self):
        """GET /api/mitteilungen: das Benachrichtigungs-Center, Neuestes zuerst. Hier steht jede Meldung, auch wenn Franzi im Hintergrund
        oder aus ist."""
        return dict(self.fuer_status(), franzi=self.franzi(), eintraege=self.center_von(self.aktiv_id()))

    def center_von(self, pid):
        franzi, aus = self.franzi(pid), []
        for e in reversed(self.von(pid).eintraege):
            if e["art"] in NACHRICHTEN:
                continue
            aus.append(dict(self.eintrag_tv(e, franzi), gruppe=GRUPPE[e["art"]], neu=not e["gelesen"] and e["art"] not in IMMER,
                            ziel=e.get("ziel") or ZIEL_QUELLE.get(e["quelle"]) or ZIEL_ART.get(e["art"]) or ""))
        return aus

    def eintrag_tv(self, e, franzi=None):
        franzi = franzi or self.franzi()
        quelle, text, symbol = fassung(e, franzi)
        return dict({k: copy.deepcopy(e.get(k)) for k in FELDER_TV}, quelle=quelle, text=text, symbol=symbol, sachlich=e["sachlich"],
                    zeigen=darstellung(e["art"], franzi), zustand="erledigt" if e["erledigt"] else "gelesen" if e["gelesen"] else "neu")

    def fuer_tv(self):
        """GET /api/eingang: das Postfach des aktiven Profils, Neuestes zuerst."""
        gesperrt, franzi = self._gesperrt(), self.franzi()
        return dict(self.fuer_status(), franzi="aus" if franzi == "nie" else franzi,
                    eintraege=[self.eintrag_tv(e, franzi) for e in reversed(self.von().eintraege) if e.get("chat") not in gesperrt])

    def setzen(self, nummern, zustand, pid=None):
        pid = pid or self.aktiv_id()
        with self.hub.lock:
            neu = self.von(pid).setzen(nummern, zustand, self.hub.uhr().isoformat(timespec="seconds"))
            self._spiegeln(pid, neu)
        return neu

    def chat_gelesen(self, chats, pid=None):
        """Ein Gespräch ist offen gewesen: Die Meldungen dazu sind damit gelesen."""
        self.setzen([e["nr"] for e in self.von(pid).eintraege if e.get("chat") in chats and not e["gelesen"]], "gelesen", pid)

    def antworten(self, nr, wahl):
        if self.hub.profile.zu():
            raise ValueError("Bitte erst wählen, wer schaut.")
        with self.hub.lock:
            e = self.von().finde(nr)
            if not e or not e["antworten"]:
                raise ValueError("Diese Frage gibt es nicht mehr.")
            if e["antwort"]:
                raise ValueError("Diese Frage ist schon beantwortet.")
            if not isinstance(wahl, int) or isinstance(wahl, bool) or not 0 <= wahl < len(e["antworten"]):
                raise ValueError("Diese Antwort gibt es nicht.")
            e["antwort"] = e["antworten"][wahl]
            self.setzen([nr], "erledigt")
        return e

    def takt(self, sofort=False):
        """Einmal je Minute: nachholen, was sich nicht speichern ließ oder warten konnte. ``sofort``: vor einer Sicherung."""
        if not sofort and self.hub.monoton() - self._nachgeholt < NACHHOLEN_S:
            return
        self._nachgeholt = self.hub.monoton()
        with self.hub.lock:
            for e in self._offen.values():
                if e.ungespeichert:
                    e.speichern()
