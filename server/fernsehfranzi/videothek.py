"""FernsehFranzi 9 - Videothek: Filme und Serien der Familie ansehen und mit Diamanten ausleihen.

Regeln (rein) stehen in ``videothek_regeln.py``. Hier: Stand der Person (``videothek.json``), Ausleihen, Wochenpaket, was gerade läuft.

    {"schema": 1, "naechste": 4, "leihen": [{"id": "l3", "pfad", "name", "typ", "art": "standard|premium", "preis", "schluessel", "zeit",
      "zustand": "offen|gestartet|fertig|abgelaufen|zurueck|fehlt", "start", "frist", "sperre_bis", "tage": ["JJJJ-MM-TT"],
      "erstatten": false, "teile": [{"datei", "name", "s", "dauer", "geschaut", "gesehen", "zu"}]}],
     "aktionen": [{"id": "a1", "name", "symbol", "titel", "preis", "tag", "von", "bis"}],   (9.0.2: Film-Pakete; Ausleihen daraus: "aktion": "a1")
     "paket": {"woche", "titel"}, "vorschlag": {"woche", "titel", "ok"}, "gezeigt": {pfad: woche},
     "tage": {"JJJJ-MM-TT": {datei: {"s": 1200, "art": "archiv|standard|premium", "titel": "…"}}}, "umstieg": null|"offen"|"ok"}

- **Geprüft wird hier**, nicht in der Oberfläche: ``darf`` vor jeder Datei, ``starten`` vor jedem Film, ``leihen`` vor jeder Buchung.
- **Diamanten** laufen nur über ``Kasse``. Jede Ausleihe hat einen Schlüssel. Erst steht die Ausleihe auf der Platte, dann wird
  abgebucht; ``klaeren`` bringt nach einem Stromausfall beides zusammen.
- **Wege** (9.0.8): Ohne „weg“ kommt eine Ausleihe aus dem Wochenpaket. „archiv“ = einzelner Film aus dem Film-Archiv, „folge“ = eine
  Folge, beide einmal ansehen in 48 Stunden. „ganz“ = eine gekaufte Serie: Sie bleibt für immer (Zustand „gestartet“, keine Frist, keine
  Teile), die Stelle je Folge steht wie im Archiv in ``hoerbuch.json``. Folgen am Tag zählt ``folgen_heute``.
- **Fristen** sind Sekunden seit 1970 (``timestamp``), damit 48 Stunden auch bei der Zeitumstellung 48 Stunden sind.
- Solange die Uhr nicht sicher steht (Pi 3 ohne Echtzeituhr), startet keine Ausleihe, und nichts läuft ab.
"""
import copy
import logging
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from . import archiv as archiv_mod, daten, folgennamen, hoerbuch, medienscan, videolaenge, videothek_regeln as regeln, zeitkonto
from .metadaten import VIDEO_ENDUNG, sauberer_name

log = logging.getLogger("fernsehfranzi.videothek")

APP = "archiv-video"
DATEI, LAENGEN = "videothek.json", "videolaengen.json"
QUELLE = "videothek"
SCHEMA = 1
LEHEN_S = 60                 # so lange gilt „läuft“ nach dem letzten Lebenszeichen der Seite (sie meldet sich alle 15 s)
SPEICHERN_S = 60
TAGE_MAX, LEIHEN_MAX = 70, 80
NACHSICHT_S = 90             # so lange hat die Seite Zeit, nach dem Ende der Zeit selbst zu schließen
SCAN_ALTER = timedelta(hours=12)
SCAN_PAUSE_S = 600
PAUSE_S = 10 * 60             # so lange zählt ein angehaltener Film noch als „läuft“ (Fristende während der Pause)
UNTERBROCHEN_S = 15 * 60     # höchstens so lange vor einer Sperrzeit geschaut: Sie hat den Film unterbrochen
RUNDE_PAUSE_S = 30 * 60      # nach so viel Pause beginnt „zwei Folgen am Stück“ von vorn
AKTIV = ("offen", "gestartet")
WEGE = ("", "archiv", "folge", "ganz")
MESSEN_MAX = 6000            # so viele Folgen misst ein Durchgang höchstens
LAENGEN_MAX = 20000
PASST_NOCH_S = 180           # so viel darf eine Folge länger sein als die Minuten, die heute noch übrig sind
FOLGE_ZAEHLT_S = 60          # so lange muss eine Folge laufen, bis sie zu den Folgen des Tages zählt


class Kasse:
    """Der eine Anschluss an das Diamanten-Konto (diamanten.py)."""

    def __init__(self, hub):
        self.hub = hub

    @property
    def konto(self):
        return getattr(self.hub, "diamanten", None)

    def stand(self):
        return self.konto.verfuegbar if self.konto is not None and self.konto.erlaubt() else None

    def _spiegeln(self, jetzt):
        try:
            self.hub.meintag_verwaltung.spiegeln(jetzt)
        except OSError as fehler:
            log.error("Diamanten-Spiegel: %s", fehler)

    def bezahlen(self, preis, grund, schluessel, liefern):
        if self.konto is None:
            raise ValueError("Das Diamanten-Konto ist gerade nicht da. Bitte Mama oder Papa holen.")
        return self.hub.diamanten_bezahlen(preis, grund, QUELLE, schluessel, liefern)

    def zurueckgeben(self, jetzt, leihe, grund):
        """Ganzer Betrag zurück, auch wenn erst reserviert war. Wiederholbar: ein zweiter Aufruf ändert nichts."""
        k, s = self.konto, leihe["schluessel"]
        if not leihe["preis"]:
            return
        if k is None:
            raise ValueError("Das Diamanten-Konto ist gerade nicht da.")
        if leihe.get("aktion"):                        # eine Buchung für mehrere Filme: je Film kommt sein Anteil zurück
            if any(r["schluessel"] == s for r in k.reserviert):
                k.abbuchen(jetzt, s)
            k.gutschreiben(jetzt, leihe["preis"], grund, QUELLE, "zurueck:%s:%s" % (leihe["id"], s))
            self._spiegeln(jetzt)
            return
        if k.freigeben(s):
            return
        if k.finde(s):
            k.erstatten(jetzt, s, grund)
        else:                                          # die Buchung ist schon aus der Liste gefallen (60 Tage)
            k.gutschreiben(jetzt, leihe["preis"], grund, QUELLE, "zurueck:" + s)
        self._spiegeln(jetzt)

    def klaeren(self, jetzt, bezahlt):
        """Vom Stromausfall unterbrochene Buchungen: Ausleihe gespeichert = abbuchen, sonst sind die Diamanten wieder frei."""
        offen = [r for r in self.konto.reserviert if r["quelle"] == QUELLE] if self.konto is not None else []
        for r in offen:
            da = r["schluessel"] in bezahlt
            log.info("Unterbrochene Ausleihe %s: %s.", r["schluessel"], "abgebucht" if da else "freigegeben")
            if da:
                self.konto.abbuchen(jetzt, r["schluessel"])
            else:
                self.konto.freigeben(r["schluessel"])
        if offen:
            self._spiegeln(jetzt)


class Videothek:
    def __init__(self, hub, oeffne=urllib.request.urlopen):
        self.hub, self.oeffne, self.kasse = hub, oeffne, Kasse(hub)
        roh = daten.lies_json(hub._pfad(DATEI), {}) or {}
        if not isinstance(roh, dict) or roh.get("schema", SCHEMA) > SCHEMA:
            raise ValueError("%s ist nicht lesbar oder von einer neueren Version." % DATEI)
        self.d = dict({"schema": SCHEMA, "naechste": 1, "leihen": [], "paket": None, "vorschlag": None, "gezeigt": {}, "tage": {}, "aktionen": [],
                       "umstieg": None}, **roh)
        self._eng = False             # 9.0.14: Die offene Seite zeigt nur, was in der Sperrzeit laufen darf
        self._lauf = None             # {"datei", "titel", "leihe": id|None, "art", "bis": monoton, "da": monoton}
        self._stopp = None            # (Grund, Text, monoton): die Zeit ist um, die Seite soll schließen
        self._runde = [None, 0, -1e9]          # Serie, Folgen am Stück, zuletzt
        self._gewarnt = set()
        self._gespeichert = self._geprueft = -1e9
        self._listen = {}
        self._index = (None, {})
        self._scan = {"laeuft": False, "ab": -1e9}
        self._laengen = None
        self._laengen_je = {}
        self._messung = {"laeuft": False, "fertig": False, "ohne": set()}
        self._umzug = None
        self._offen = True            # nach dem Laden einmal Buchungen klären

    # ------------------------------------------------------------ Kleines
    @property
    def lock(self):
        return self.hub.lock

    def stufe(self):
        return self.hub.profile.recht().get("stufe")

    def e(self):
        return regeln.einstellungen(self.hub.einstellungen.get("videothek"), self.stufe())

    def _regeln(self):
        return self.hub.konto.regeln

    def _uhr_ok(self):
        return bool(self.hub.uhr_sicher())

    def speichern(self):
        d = self.d
        for alt in sorted(d["tage"])[:-TAGE_MAX]:
            del d["tage"][alt]
        fertig = [x for x in d["leihen"] if x["zustand"] not in AKTIV and not x.get("erstatten")]
        weg = {x["id"] for x in fertig[:-LEIHEN_MAX]} if len(fertig) > LEIHEN_MAX else set()
        if weg:
            d["leihen"] = [x for x in d["leihen"] if x["id"] not in weg]
        daten.schreibe_json(self.hub._pfad(DATEI), d)
        self._gespeichert = self.hub.monoton()

    def speichern_wenn_noetig(self):
        """Vor einem Profilwechsel: Was seit dem letzten Speichern lief, geht nicht verloren."""
        if self._lauf:
            self._lauf = self._stopp = None
            self.speichern()

    def _speichern_versuchen(self):
        try:
            self.speichern()
        except OSError as fehler:
            log.error("Videothek nicht gespeichert: %s", fehler)

    # ------------------------------------------------------------ Titel (aus dem Scan des Medienarchivs)
    def freigaben(self):
        return self.hub.archiv()["video"]["freigaben"]

    def titel(self):
        """{pfad: {"pfad", "name", "typ", "gruppe"}} aller freigegebenen Filme und Serien."""
        kat = self.hub.metadaten.daten["katalog"].get("filme") or {}
        frei = self.freigaben()
        weg = set(kat.get("weg") or [])                     # freigegeben, aber umsortiert oder gelöscht
        marke = (id(kat), kat.get("zeit"), tuple(sorted(frei)))
        if self._index[0] != marke:
            index = {x["pfad"]: x for x in kat.get("eintraege") or [] if archiv_mod.oberster(x["pfad"]) in frei}
            for p in frei:                              # Einzelne Datei, die der Scan noch nicht kennt: sicher ein Film
                if p not in index and p not in weg and VIDEO_ENDUNG.search(p):
                    index[p] = {"pfad": p, "name": p.split("/")[-1], "typ": "film", "gruppe": ""}
            self._index = (marke, index)
        return self._index[1]

    def titel_von(self, pfad):
        alle = self.titel()
        return next((alle[p] for p in regeln._aufwaerts(pfad) if p in alle), None)

    def name(self, pfad):
        m = self.hub.metadaten.eintrag("filme", pfad) or {}
        roh = pfad.split("/")[-1]
        return m.get("titel") or sauberer_name(roh) or VIDEO_ENDUNG.sub("", roh)

    def _folge_name(self, datei):
        """9.0.11: „Folge 3 – Hinter Gittern“ statt „Alfred.J.Kwak.S01E03.Hinter.Gittern“ (folgennamen.py)."""
        t = self.titel_von(datei)
        if not t or t["typ"] != "serie":
            return VIDEO_ENDUNG.sub("", datei.split("/")[-1])
        serie = t["pfad"].split("/")[-1]
        staffel, folge, eigen = folgennamen.lesen(datei, serie)
        return folgennamen.name(datei, serie, "" if eigen or folge is None else self._folge_tmdb(t["pfad"], datei, staffel, folge))

    def _folge_tmdb(self, serie, datei, staffel, folge):
        """Name der Folge von TMDB, wenn in der Datei keiner steht."""
        if staffel is None:
            m = folgennamen.STAFFEL_ORDNER.match(datei.split("/")[-2])
            staffel = int(m.group(1)) if m else 1
        m = self.hub.metadaten.eintrag("filme", serie) or {}
        return ((m.get("folgen") or {}).get(str(staffel)) or {}).get(str(folge)) or ""

    def hoechste_folgen(self, serie):
        """{Staffel: höchste Nummer} nach den Dateinamen, soweit sie schon gemessen sind."""
        aus = {}
        for f in list(self.laengen()):
            if f.startswith(serie + "/"):
                s, n, _ = folgennamen.lesen(f)
                if s is not None and n is not None:
                    aus[s] = max(aus.get(s, 0), n)
        return aus

    def freigegeben(self, pfad, e=None):
        """Von den Eltern freigegeben und passend zum Alter?"""
        return bool(pfad) and archiv_mod.oberster(pfad) in self.freigaben() and regeln.alter_passt(e or self.e(), pfad) is not False

    def modus(self, pfad, e=None):
        t = self.titel_von(pfad)
        return regeln.modus(e or self.e(), pfad, t["typ"] if t else "")

    def scan_noetig(self):
        kat = self.hub.metadaten.daten["katalog"].get("filme") or {}
        da = {archiv_mod.oberster(x["pfad"]) for x in (kat.get("eintraege") or []) + (kat.get("kategorien") or [])}
        weg = set(kat.get("weg") or [])
        if any(p not in da and p not in weg for p in self.freigaben() if not VIDEO_ENDUNG.search(p)):
            return True
        try:
            return self.hub.uhr() - datetime.fromisoformat(kat.get("zeit") or "2000-01-01") > SCAN_ALTER
        except ValueError:
            return True

    def umziehen(self):
        """Umsortierte Filme (``medienscan.umgezogen``): Alter, Preis, Wochenpaket, Ausleihen, Merkliste und die Stelle beim Weiterschauen
        gelten am neuen Ort weiter. Läuft je Person einmal nach jedem Umzug; ein zweiter Aufruf ändert nichts."""
        wege = (self.hub.metadaten.daten["katalog"].get("filme") or {}).get("umzug") or {}
        marke = (len(wege), hash(tuple(sorted(wege.items()))))
        if not wege or marke == self._umzug:
            return
        neu = lambda p: wege.get(p, p)                                       # noqa: E731
        with self.lock:
            vorher, d = copy.deepcopy(self.d), self.d
            for feld in ("paket", "vorschlag"):
                if d[feld]:
                    d[feld] = dict(d[feld], titel=list(dict.fromkeys(neu(t) for t in d[feld]["titel"])))
            for a in d.get("aktionen") or []:
                a["titel"] = list(dict.fromkeys(neu(t) for t in a["titel"]))
            d["gezeigt"] = {neu(p): w for p, w in d["gezeigt"].items()}
            for x in d["leihen"]:
                x["pfad"] = neu(x["pfad"])
                for t in x["teile"]:
                    t["datei"] = neu(t["datei"])
            if d != vorher:
                self.speichern()
            eigen = copy.deepcopy(self.hub.einstellungen.get("videothek") or {})
            titel = eigen.get("titel") or {}
            serien = eigen.get("serien") or {}
            if any(p in wege for p in [*titel, *serien]):
                def mit(alle):
                    fertig = {p: t for p, t in alle.items() if p not in wege}
                    for p, t in alle.items():
                        if p in wege:
                            fertig.setdefault(wege[p], t)
                    return fertig
                self.hub.einstellungen_aendern({"videothek": dict(eigen, titel=mit(titel), **({"serien": mit(serien)} if serien else {}))})
            pfad = self.hub._pfad("hoerbuch.json")
            alle = daten.lies_json(pfad) or {}
            f, liste = alle.get(APP + "#fortschritt") or {}, alle.get(APP + "#favoriten") or []
            if any(p in wege for p in list(f) + list(liste)):
                for p in [p for p in f if p in wege]:
                    f.setdefault(wege[p], f[p])
                    del f[p]
                if liste:
                    alle[APP + "#favoriten"] = list(dict.fromkeys(neu(p) for p in liste))
                daten.schreibe_json(pfad, alle)
            self._umzug = marke

    def scannen(self, warten=False):
        """Im Hintergrund nachsehen, welche Filme es gibt. Ist der Ordner nicht erreichbar, bleibt der letzte Stand."""
        a = self.hub.archiv()["video"]
        if self._scan["laeuft"] or not a["ordner"] or not a["freigaben"] or self.hub.monoton() < self._scan["ab"] or not self.scan_noetig():
            if not self._scan["laeuft"] and not self._messung["fertig"] and not self._messung["laeuft"] and a.get("serien"):
                threading.Thread(target=self.messen, daemon=True, name="videolaengen").start()
            return self._scan["laeuft"]
        self._scan = {"laeuft": True, "ab": self.hub.monoton() + SCAN_PAUSE_S}

        def arbeit():
            try:
                scan = medienscan.filme_scannen(lambda p: self._liste_holen(p), a["freigaben"], a.get("serien") or ())
                if scan["fehler"]:                       # was darunter lag, bleibt; alles andere wird neu
                    log.warning("Videothek: Ordner nicht lesbar (%s) - dort bleibt der letzte Stand.", scan["fehler"][0][:100])
                if scan["eintraege"] or not scan["fehler"]:
                    self.hub.medienarchiv._katalog_merken("filme", scan)
                    self.hub.medienarchiv.film_infos_ergaenzen()
                self._messung["fertig"] = False
            except Exception:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                log.exception("Videothek: Suche nach Filmen")
            finally:
                self._scan["laeuft"] = False
            self.messen()
        t = threading.Thread(target=arbeit, daemon=True, name="videothek")
        t.start()
        if warten:
            t.join(30)
        return self._scan["laeuft"]

    def neu_scannen(self):
        """Sofort nachsehen (die Eltern haben gerade einen Ordner eingetragen)."""
        self._listen.clear()
        kat = self.hub.metadaten.daten["katalog"].get("filme")
        if kat:
            kat["zeit"] = "2000-01-01T00:00:00"
        self._scan["ab"] = -1e9
        return self.scannen()

    def serien_einlesen(self):
        """9.0.11: „Jetzt neu einlesen“ auf der Eltern-Seite - die Eltern haben gerade Dateien in einen Ordner gelegt."""
        if not self.hub.archiv()["video"]["ordner"]:
            raise ValueError("Es ist noch kein Ordner eingetragen.")
        self._messung["ohne"].clear()                                    # eine halb hochgeladene Datei bekommt eine neue Chance
        self.neu_scannen()
        return self.fuer_eltern()

    def messen(self):
        """Im Hintergrund: wie lang die Folgen in den Serien-Ordnern sind. Daran hängen Preis und Tagesgrenze. Läuft gerade ein Film, wartet es."""
        with self.lock:
            if self._messung["laeuft"]:
                return
            self._messung["laeuft"] = True
        neu = 0
        try:
            for t in [t for t in list(self.titel().values()) if t["typ"] == "serie" and archiv_mod.ist_serien_ordner(t["pfad"])]:
                try:
                    l = self._liste_holen(t["pfad"])
                    dateien = self._videos(l)
                    for o in l["ordner"]:
                        if not medienscan.EXTRAS.match(o["name"]):
                            dateien += self._videos(self._liste_holen(o["pfad"]))
                except ValueError:
                    continue
                for f in dateien:
                    if self.laengen().get(f) or f in self._messung["ohne"]:
                        continue
                    if self._lauf or neu >= MESSEN_MAX:                    # der Film hat Vorrang; beim nächsten Öffnen geht es weiter
                        return
                    if self.laenge(f, holen=True, sichern=neu % 50 == 49) is None:
                        self._messung["ohne"].add(f)
                    neu += 1
            self._messung["fertig"] = True
        except Exception:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
            log.exception("Videothek: Länge der Folgen")
        finally:
            self._messung["laeuft"] = False
            if neu:
                self._laengen_sichern()
                log.info("Videothek: %d Folgen gemessen.", neu)

    # ------------------------------------------------------------ Ordner, Länge, „ist die Datei da?“ (Netz, nie mit Sperre)
    def _link(self):
        return self.hub.archiv()["video"]["ordner"]

    def _liste_holen(self, pfad):
        return hoerbuch.liste(self._link(), pfad, oeffne=self.oeffne, endungen=hoerbuch.VIDEO)

    def _liste(self, pfad):
        da = self._listen.get(pfad)
        if da and self.hub.monoton() - da[0] < 300:
            return da[1]
        l = self._liste_holen(pfad)
        if len(self._listen) > 60:
            self._listen.clear()
        self._listen[pfad] = (self.hub.monoton(), l)
        return l

    def _folgen(self, ordner):
        return self._videos(self._liste(ordner))

    @staticmethod
    def _videos(l):
        return folgennamen.sortiert([t["pfad"] for t in l["titel"] if not medienscan.NEBEN.search(t["name"])])

    def _lies(self, datei):
        adresse = hoerbuch.datei_adresse(self._link(), datei, hoerbuch.VIDEO)

        def lies(ab, anzahl):
            a = urllib.request.Request(adresse, headers={"Range": "bytes=%d-%d" % (ab, ab + anzahl - 1)})
            with self.oeffne(a, timeout=8) as antwort:
                if ab and antwort.status != 206:
                    raise ValueError("kein Range")
                return antwort.read(anzahl)
        return lies

    def laengen(self):
        if self._laengen is None:
            roh = daten.lies_json(self.hub.profile.ablage.pfad(LAENGEN), {}) or {}
            self._laengen = roh if isinstance(roh, dict) else {}
        return self._laengen

    def laenge(self, datei, holen=False, sichern=True):
        """Länge in Sekunden oder None. ``holen``: im Dateikopf nachsehen und merken."""
        alle = self.laengen()
        if alle.get(datei) or not holen:
            return alle.get(datei)
        try:
            s = videolaenge.laenge(self._lies(datei), datei)
        except (OSError, ValueError) as fehler:
            log.info("Länge von %s: %s", datei, fehler)
            return None
        if s:
            self._laenge_merken(datei, s, sichern)
        return s

    def _laenge_merken(self, datei, s, sichern=True):
        with self.lock:
            alle = self.laengen()
            if alle.get(datei) == s:
                return
            if len(alle) > LAENGEN_MAX:
                alle.clear()
            alle[datei] = s
            if sichern:
                self._laengen_sichern()

    def _laengen_sichern(self):
        with self.lock:
            alle = self.laengen()
            try:
                daten.schreibe_json(self.hub.profile.ablage.pfad(LAENGEN), alle)
            except OSError as fehler:
                log.error("Videolängen: %s", fehler)

    def serie_laengen(self, serie):
        """Bekannte Längen aller Folgen dieser Serie, sortiert (Sekunden)."""
        alle = [(f, s) for f, s in list(self.laengen().items()) if s]
        marke, nach = (len(alle), sum(s for _, s in alle)), {}
        if self._laengen_je.get("marke") != marke:                       # einmal ordnen statt für jede Serie alle Längen durchzugehen
            for f, s in alle:
                while "/" in f:
                    f = f.rsplit("/", 1)[0]
                    nach.setdefault(f, []).append(s)
            self._laengen_je = {"marke": marke, "nach": {p: sorted(l) for p, l in nach.items()}}
        return list(self._laengen_je["nach"].get(serie) or ())

    def _ganz_preis(self, e, pfad):
        """Was die ganze Serie gerade kostet."""
        return regeln.preis(e, pfad, weg="ganz", laengen=self.serie_laengen(pfad), folgen=(self.titel().get(pfad) or {}).get("folgen") or 0)

    def folge_dauer(self, datei, serie=None):
        """Länge einer Folge. Lässt sie sich nicht messen, gilt die übliche Länge dieser Serie."""
        s = self.laenge(datei)
        if s:
            return s
        if serie is None:
            serie = (self.titel_von(datei) or {}).get("pfad")
        alle = self.serie_laengen(serie) if serie else []
        return alle[len(alle) // 2] if alle else regeln.FOLGE_S

    def datei_da(self, datei):
        """„da“, „fehlt“ (gelöscht oder umbenannt) oder „weg“ (Netz oder Server antwortet nicht)."""
        try:
            self._lies(datei)(0, 1)
            return "da"
        except urllib.error.HTTPError as fehler:
            if fehler.code == 416:
                return "da"
            if fehler.code not in (404, 410):
                return "weg"
        except (OSError, ValueError):
            return "weg"
        try:                                            # Antwortet auch die Freigabe selbst mit 404, liegt es nicht an diesem Film
            self._liste_holen(archiv_mod.oberster(datei) if archiv_mod.ist_serien_ordner(datei) else "")
        except ValueError:
            return "weg"
        return "fehlt"

    # ------------------------------------------------------------ Ausleihen: suchen, zählen, aufräumen
    def leihe(self, lid):
        return next((x for x in self.d["leihen"] if x["id"] == lid), None)

    def leihe_fuer(self, datei):
        """(Ausleihe, Teil) - die gültige Ausleihe, zu der diese Datei gehört."""
        for x in self.d["leihen"]:
            if x["zustand"] in AKTIV:
                for t in x["teile"]:
                    if t["datei"] == datei and not t["zu"]:
                        return x, t
        return self.gekauft(datei), None

    def gekauft(self, pfad):
        """Die ganz gekaufte Serie, zu der dieser Titel oder diese Folge gehört, oder None."""
        return next((x for x in self.d["leihen"] if x.get("weg") == "ganz" and x["zustand"] in AKTIV
                     and (pfad == x["pfad"] or pfad.startswith(x["pfad"] + "/"))), None)

    def _gruppe(self, serie, e):
        """(Gruppe, Name fürs Kind): Serien, die sich eine Tagesgrenze teilen. Name leer = die Serie zählt für sich."""
        g = regeln.grenz_gruppe(e, serie) if regeln.serie(e, serie) else serie          # nur noch gekauft: es gilt die Grenze vom Kauf
        if g == serie:
            return serie, ""
        return g, next((o["name"] for o in archiv_mod.serien_ordner(self.hub.einstellungen.get("serien_ordner"))["liste"] if "@" + o["id"] == g), "Serien")

    def serie_heute(self, serie, jetzt, ohne="", e=None):
        """(Folgen, Sekunden) dieser Serie heute; ``serie`` None: alle Serien zusammen; mit ``e`` auch eine Gruppe („@s1“). Eine angefangene Folge zählt mit ihrer ganzen Länge,
        der Rest einer Folge von gestern nicht noch einmal."""
        tag, alle = self.d["tage"].get(regeln.videotag(jetzt).isoformat()) or {}, self.titel()
        da = [(f, z) for f, z in tag.items() if f != ohne and not z.get("rest") and z["s"] >= FOLGE_ZAEHLT_S and z["art"] != "archiv"
              and (z["titel"] == serie or bool(e) and self._gruppe(z["titel"], e)[0] == serie if serie else (alle.get(z["titel"]) or {}).get("typ") == "serie")]
        return len(da), sum(max(z["s"], self.laenge(f) or 0) for f, z in da)

    def folgen_heute(self, serie, jetzt, ohne=""):
        return self.serie_heute(serie, jetzt, ohne)[0]

    def _serie_regel(self, pfad, e):
        """Tagesgrenze dieser Serie: das Angebot der Eltern, sonst was beim Kauf galt."""
        s, x = regeln.serie(e, pfad), self.gekauft(pfad)
        if s:
            return s
        return dict(regeln.SERIE, **dict({"tag": x.get("folgen_tag", regeln.SERIE["tag"])}, **x.get("regel") or {})) if x else None

    def _serie_rest(self, serie, regel, e, jetzt, ohne=""):
        """(Folgen, Sekunden), die heute von dieser Serie noch gehen; None = hier keine Grenze. Dazu, ob heute schon eine Serie lief."""
        n, s = self.serie_heute(self._gruppe(serie, e)[0], jetzt, ohne, e)
        folgen = regel["tag"] - n if regel["grenze"] == "folgen" else None
        sekunden = regel["minuten"] * 60 - s if regel["grenze"] == "minuten" else None
        gesamt = None
        if e["serien_min"]:
            m, alle = self.serie_heute(None, jetzt, ohne)
            gesamt = e["serien_min"] * 60 - alle if m else None
        return folgen, sekunden if n else None, gesamt

    def _folge_grund(self, datei, jetzt, e):
        """"" oder warum heute keine (weitere) Folge dieser Serie geht."""
        t, regel = self.titel_von(datei), self._serie_regel(datei, e)
        if regel is None or t is None:
            return ""
        zeit = self._zeit_grund(regel, jetzt)
        if zeit:
            return zeit
        folgen, sekunden, gesamt = self._serie_rest(t["pfad"], regel, e, jetzt, datei)
        dauer, grund, name = self.folge_dauer(datei, t["pfad"]), "", self._gruppe(t["pfad"], e)[1]
        woher = "aus „%s“" % name if name else "von dieser Serie"
        if folgen is not None and folgen <= 0:
            grund = "Heute hast du %s schon %s gesehen. Morgen geht es weiter." % (woher, "eine Folge" if regel["tag"] == 1 else "%d Folgen" % regel["tag"])
        for rest, was in ((sekunden, woher), (gesamt, "für Serien")):               # die erste Folge des Tages geht immer
            if not grund and rest is not None and rest + PASST_NOCH_S < dauer:
                grund = "Heute sind %s noch %d Minuten übrig, diese Folge dauert %d. Morgen geht es weiter." % (was, rest // 60, regeln.minuten(dauer)) \
                    if rest >= 120 else "Für heute hast du %s genug gesehen. Morgen geht es weiter." % was
        if not grund:
            return ""
        z = (self.d["tage"].get(regeln.videotag(jetzt).isoformat()) or {}).get(datei) or {}
        if z and (z.get("rest") or z["s"] >= FOLGE_ZAEHLT_S) or self._ist_rest(datei, jetzt):       # schon angefangen: darf zu Ende laufen
            return ""
        return grund

    def _ist_rest(self, datei, jetzt):
        """An einem früheren Tag angefangen und noch nicht zu Ende gesehen?"""
        _, t = self.leihe_fuer(datei)
        if (t["s"] if t else self._stelle(datei)) < FOLGE_ZAEHLT_S:
            return False
        heute = regeln.videotag(jetzt).isoformat()
        return any(tag < heute and datei in z for tag, z in self.d["tage"].items())

    def aktive(self):
        return [x for x in self.d["leihen"] if x["zustand"] in AKTIV]

    def woche_zahl(self, e, jetzt):
        """Ausleihen dieser Woche. Noch nicht Gestartetes zählt immer mit - so lässt sich nichts ansparen."""
        ab = regeln.woche_beginn(e, jetzt).isoformat()
        return sum(1 for x in self.d["leihen"] if not x.get("aktion") and not x.get("weg") and (x["zustand"] == "offen"
                   or (x["zustand"] in ("gestartet", "fertig", "abgelaufen") and x.get("start_zeit", "") >= ab)))

    def _heute_andere(self, jetzt, x):
        """Leihfilme, die heute schon liefen. Filme aus einem Film-Paket haben ihre eigene Grenze und zählen nur untereinander."""
        tag = regeln.videotag(jetzt).isoformat()
        return sum(1 for y in self.d["leihen"] if y["id"] != x["id"] and tag in y["tage"] and y["zustand"] not in ("zurueck", "fehlt")
                   and y.get("aktion") == x.get("aktion") and y.get("weg", "") == x.get("weg", ""))

    def aufraeumen(self, jetzt):
        """Klären, erstatten, ablaufen lassen. Wiederholbar, auch nach einem Stromausfall an jeder Stelle."""
        try:
            self.umziehen()
        except (OSError, ValueError) as fehler:
            log.error("Umsortierte Filme: %s", fehler)
        with self.lock:
            geaendert = False
            try:
                if self._offen and self.kasse.konto is not None:
                    self.kasse.klaeren(jetzt, {x["schluessel"] for x in self.d["leihen"]})
                self._offen = False
                e = self.e()
                for x in self.aktive():
                    ordner_weg = archiv_mod.ist_serien_ordner(x["pfad"]) and archiv_mod.oberster(x["pfad"]) not in self.freigaben()
                    if ordner_weg or (not self.freigegeben(x["pfad"], e) and x.get("weg") != "ganz"):      # Eltern haben die Freigabe zurückgenommen
                        self._fehlt(x, jetzt)
                for x in [x for x in self.d["leihen"] if x.get("erstatten")]:
                    self.kasse.zurueckgeben(jetzt, x, "Zurück: %s" % x["name"])
                    x["erstatten"], geaendert = False, True
            except (ValueError, OSError) as fehler:
                self._offen = True
                log.error("Ausleihen klären: %s", fehler)
            geaendert = self._angesehen_schliessen() or geaendert
            if self._uhr_ok():
                for x in self.aktive():
                    self._sperre_beginnt(x, jetzt)
                    if self._frist_um(x, jetzt):
                        x["zustand"], geaendert = "abgelaufen", True
                        log.info("Ausleihe %s (%s) ist abgelaufen.", x["id"], x["pfad"])
            if geaendert:
                self._speichern_versuchen()

    def _angesehen_schliessen(self):
        """Angesehenes, das gerade nicht (mehr) offen ist, ist zurückgegeben. Fängt auch HOME-Taste, Absturz und Stromausfall ab."""
        zu = []
        for x in self.aktive():
            for t in x["teile"]:
                if t["gesehen"] and not t["zu"] and not (self._lauf and self._lauf["datei"] == t["datei"]):
                    t["zu"] = True
                    zu.append(t)
            if x["zustand"] == "gestartet" and x["teile"] and all(t["zu"] for t in x["teile"]):
                x["zustand"] = "fertig"
                log.info("Ausleihe %s (%s) ist angesehen.", x["id"], x["pfad"])
        for t in zu:                                                     # „schon gesehen“ für die Übersicht
            try:
                self.hub.medienarchiv.stelle_merken(APP, "", t["datei"], t["s"], t["dauer"], True)
            except OSError as fehler:
                log.error("Gesehen nicht gemerkt: %s", fehler)
        return zu

    def _frist_um(self, x, jetzt):
        return x["zustand"] == "gestartet" and x["frist"] is not None and jetzt.timestamp() >= x["frist"] and not self._laeuft(x["id"], jetzt)

    def _laeuft(self, lid, jetzt):
        """Läuft gerade und war beim Ablauf schon dran: darf zu Ende laufen, höchstens die Filmlänge lang."""
        l = self._lauf
        if not l or l["leihe"] != lid or self.hub.monoton() - l["da"] > PAUSE_S:
            return False
        x, t = self.leihe(lid), next((t for t in self.leihe(lid)["teile"] if t["datei"] == l["datei"]), None)
        return bool(t) and jetzt.timestamp() < x["frist"] + (t["dauer"] or regeln.FILM_S)

    def _fehlt(self, x, jetzt):
        """Der Film ist weg: Ausleihe beenden und alle Diamanten zurück. Erst merken, dann erstatten."""
        x["zustand"], x["erstatten"] = "fehlt", True
        self.speichern()
        self.kasse.zurueckgeben(jetzt, x, "Zurück: %s gibt es nicht mehr" % x["name"])
        x["erstatten"] = False
        self.speichern()
        log.info("Ausleihe %s: %s fehlt, %d Diamanten zurück.", x["id"], x["pfad"], x["preis"])
        text = "„%s“ ist nicht mehr da.%s" % (x["name"][:60], " Du bekommst deine %d Diamanten zurück." % x["preis"] if x["preis"] else "")
        self.hub.familie.nachricht(text, quelle="Videothek", symbol="🎬", bleibt=True)

    # ------------------------------------------------------------ Darf das jetzt laufen?
    def _geraet_zu(self, jetzt):
        """Grund, warum gerade gar nichts läuft (Profil, Sperre der Eltern, Update, ausgeschaltet, erst lernen) oder ""."""
        h = self.hub
        app = h.app(APP) or {}
        if h.profile.zu():
            return "Wer schaut gerade? Bitte zuerst das Profil wählen."
        if h.gesperrt:
            return h.gesperrt.get("text") or "Der Fernseher ist gerade gesperrt."
        if (h.wartung() or {}).get("rest_s"):
            return "Der Fernseher wird gerade aktualisiert. Bitte warten."
        if not app or app.get("aktiv", True) is False:
            return "Die Videothek ist gerade ausgeschaltet. Bitte Mama oder Papa fragen."
        from .kern import erst_lernen
        return (h._erst_dann_offen(jetzt) or "") if erst_lernen(app) else ""

    def _app_leihe(self, app, premium, x=None):
        """Die App, wie sie für eine Ausleihe gilt: zählt nicht zur Bildschirmzeit; Premium (während seiner Zeit) auch in Sperrzeiten.
        9.0.11: Für eine Serie (``x``: ihre Ausleihe) können die Eltern eine Zeitart wählen."""
        neu = archiv_mod.als_belohnung(app, {"frei": True, "sperre": premium})
        if x and x.get("weg") in ("folge", "ganz"):
            neu["zeit"] = (self._serie_regel(x["pfad"], self.e()) or regeln.SERIE)["zeit"]
        return neu

    def _zeit_grund(self, regel, jetzt):
        """"" oder warum die Zeit für diese Serie heute aufgebraucht ist."""
        if regel["zeit"] == "frei":
            return ""
        ok, grund, art = self.hub.konto.darf_starten(dict(self._app_leihe(self.hub.app(APP), False), zeit=regel["zeit"]), jetzt)
        return grund if not ok and art == "zeit" else ""

    def _zeit_satz(self, regel, jetzt):
        """Was Ansehen kostet, in einem Satz für das Kind."""
        if regel["zeit"] == "frei":
            return "Das kostet keine Bildschirmzeit."
        rest = self.hub.konto.rest_s(jetzt, dict(self._app_leihe(self.hub.app(APP), False), zeit=regel["zeit"]))
        return "Ansehen zählt zu deiner %s%s." % (zeitkonto.TEILE[regel["zeit"]][2], "" if rest is None else ", heute noch %d Minuten" % (rest // 60))

    def archiv_rest_s(self, jetzt, e=None):
        """Was vom Archiv heute übrig ist (Sekunden), None = keine Grenze. Zusatzzeit der Eltern zählt dazu."""
        k = self.hub.konto
        grenze = ((e or self.e())["archiv_min"] or {}).get(zeitkonto.tagesart(jetzt.date(), k.regeln))
        z = k._tag(jetzt)
        if grenze is None or z["ohne_limit"] or k.sonder_aktiv(jetzt):
            return None
        extra = sum(k._extra(z, t) for t in ("alle", "bildschirm", "multimedia"))
        tag = self.d["tage"].get(regeln.videotag(jetzt).isoformat()) or {}
        return max(0, (grenze + extra) * 60 - sum(x["s"] for x in tag.values() if x["art"] == "archiv"))

    def im_film_archiv(self, pfad, e=None):
        """Jederzeit einzeln zu leihen? Kennt nur TMDB das Alter und liegt es über der Grenze, wird der Film nicht angeboten."""
        e, t = e or self.e(), self.titel().get(pfad)
        return bool(t) and regeln.im_film_archiv(e, pfad, t["typ"]) and not self.zu_alt(pfad, e)

    def zu_alt(self, pfad, e):
        fsk = (self.hub.metadaten.eintrag("filme", pfad) or {}).get("fsk")
        return regeln.alter_passt(e, pfad) is None and fsk is not None and fsk > e["alter"]

    def archiv_frei(self, pfad, e=None):
        """Gehört ein Pfad zum freien Archiv (für die alten Wege: Liste, Datei, Merkliste)?"""
        e = e or self.e()
        return e["archiv"] and self.freigegeben(pfad, e) and self.modus(pfad, e) == "archiv"

    def darf(self, datei, jetzt):
        """(ja, Grund, Art, Ausleihe) für genau diese Datei - vor jedem Abruf."""
        grund = self._geraet_zu(jetzt)
        if grund:
            return False, grund, "zu", None
        e, app = self.e(), self.hub.app(APP)
        if not self.freigegeben(datei, e):
            return False, "Das ist gerade nicht freigegeben.", "frei", None
        x, _ = self.leihe_fuer(datei)
        if x:
            if not self._uhr_ok():
                return False, "Einen Moment, die Uhr stellt sich noch.", "uhr", x
            if self._frist_um(x, jetzt):
                return False, "Deine Leihzeit für diesen Film ist vorbei.", "frist", x
            premium = x["art"] == "premium" and bool(regeln.premium_bis(e, jetzt, self._regeln()))
            ok, grund, art = self.hub.konto.darf_starten(self._app_leihe(app, premium, x), jetzt)
            return ok, grund, art, x
        if self.modus(datei, e) == "aus":
            return False, "Diese Serie gibt es gerade nicht.", "frei", None
        if self.modus(datei, e) == "serie":
            return False, "Diese Folge kannst du ausleihen.", "leihen", None
        if self.modus(datei, e) == "paket":
            t = self.titel_von(datei)
            if t and self.im_film_archiv(t["pfad"], e):
                return False, "Diesen Film kannst du ausleihen.", "leihen", None
            return False, "Diesen Film kannst du ausleihen, wenn er im Wochenpaket ist.", "leihen", None
        ok, grund, art = self.hub.konto.darf_starten(self.hub._archiv_eintrag_app(app, datei), jetzt, uhr_sicher=self._uhr_ok())
        if ok and self.archiv_rest_s(jetzt, e) == 0:
            return False, "Für heute ist die Zeit im Archiv vorbei. Morgen geht es weiter.", "archiv", None
        return ok, grund, art, None

    def oeffenbar(self, jetzt):
        """Darf die Videothek offen sein, obwohl die Bildschirmzeit um ist oder eine Sperrzeit gilt? Stöbern und Ausleihen kostet
        keine Zeit. 9.0.14: In einer Sperrzeit bleibt sie zu, außer es ist schon ein Premium-Film ausgeliehen (dann zeigt sie nur den)."""
        e = self.e()
        if not self._uhr_ok() or not (regeln.leihen_an(e) or self.aktive() or self._aktionen_tv_da(jetzt)):
            return False
        return self.hub.konto.darf_starten(self._app_leihe(self.hub.app(APP), bool(self._premium_leihen(jetzt, e))), jetzt)[0]

    def _premium_leihen(self, jetzt, e):
        """Titel, die gerade auch in einer Sperrzeit laufen dürfen: ausgeliehene Premium-Filme während der Premium-Zeit."""
        if not regeln.premium_bis(e, jetzt, self._regeln()):
            return set()
        return {x["pfad"] for x in self.aktive() if x["art"] == "premium" and not self._frist_um(x, jetzt)}

    def nur_diese(self, jetzt, e=None):
        """9.0.14: None = alles zeigen. In einer Sperrzeit nur die Titel, die jetzt wirklich laufen dürfen (Premium-Ausleihen und
        Filme, die die Eltern als Belohnung auch für Sperrzeiten freigegeben haben) - kein Stöbern im Rest."""
        e = e or self.e()
        if not self._uhr_ok() or not self.hub.konto.sperre_fuer(self._app_leihe(self.hub.app(APP), False), jetzt):
            return None
        aus = self._premium_leihen(jetzt, e)
        for pfad, flaggen in self.hub.archiv()["video"]["freigaben"].items():
            if flaggen.get("sperre"):
                aus |= {p for p in self.titel() if (p == pfad or p.startswith(pfad.rstrip("/") + "/")) and self.archiv_frei(p, e)}
        return aus

    def _aktionen_tv_da(self, jetzt):
        heute = regeln.videotag(jetzt).isoformat()
        return any(a["von"] <= heute <= a["bis"] for a in self.d["aktionen"])

    def _schluss_um(self, x, datei, jetzt):
        """Wann der Film spätestens unterbrochen wird (in den nächsten 6 Stunden) oder None."""
        e, r, app = self.e(), self._regeln(), self.hub.app(APP)
        premium = bool(x) and x["art"] == "premium"
        if self.hub.konto.sonder_aktiv(jetzt):
            return None
        basis = self._app_leihe(app, False, x) if x else self.hub._archiv_eintrag_app(app, datei)
        zeiten = [b for _, b in zeitkonto.naechste_sperrzeiten(jetzt, r, 6 * 3600)]
        if premium:
            zeiten += [z for z in [regeln.premium_bis(e, t, r) for t in [jetzt] + zeiten] if z]
        zu = [t for t in zeiten if t > jetzt and zeitkonto.gesperrt_bis(basis, t, r) and not (premium and regeln.premium_bis(e, t, r))]
        if not x or basis["zeit"] != "frei":
            for rest in (None if x else self.archiv_rest_s(jetzt, e), self.hub.konto.rest_s(jetzt, basis)):
                if rest is not None:
                    zu.append(jetzt + timedelta(seconds=rest))
        return min(zu) if zu else None

    # ------------------------------------------------------------ Ausleihen und zurückgeben
    def leih_grund(self, pfad, art, jetzt, e=None, weg=""):
        """"" oder warum dieser Titel gerade nicht ausgeliehen werden kann (ohne den Diamanten-Stand)."""
        e = e or self.e()
        if not self._uhr_ok():
            return "Einen Moment, die Uhr stellt sich noch."
        if pfad not in self.titel() or not self.freigegeben(pfad, e):
            return "Diesen Film gibt es gerade nicht."
        if weg in ("folge", "ganz"):
            s = regeln.serie(e, pfad)
            if not s or s[weg] is None:
                return "Diese Serie gibt es so gerade nicht."
            return "Diese Serie gehört dir schon." if self.gekauft(pfad) else ""
        if weg == "archiv":
            if not self.im_film_archiv(pfad, e):
                return "Diesen Film gibt es gerade nicht."
            return self._premium_grund(art, jetzt, e)
        if self.modus(pfad, e) != "paket":
            return "Diesen Film kannst du einfach so ansehen."
        if pfad not in self.paket_titel(e):
            return "Dieser Film ist diese Woche nicht im Paket."
        if self.woche_zahl(e, jetzt) >= e["woche_max"]:
            return "Für diese Woche hast du alle Filme ausgeliehen. Am %s geht es weiter." % self._wechsel_text(e, jetzt)
        return self._premium_grund(art, jetzt, e)

    def _premium_grund(self, art, jetzt, e):
        if art == "premium" and not (e["premium"]["an"] and regeln.premium_bis(e, jetzt, self._regeln())):
            return "Premium gibt es am Wochenende, in den Ferien und an Feiertagen."
        return ""

    @staticmethod
    def _wechsel_text(e, jetzt):
        w = regeln.naechste_woche(e, jetzt)
        return "%s um %s Uhr" % (("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")[w.weekday()], w.strftime("%H:%M"))

    def _teile(self, t, ab, e, weg=""):
        """Dateien dieser Ausleihe: der Film oder die nächsten Folgen, zusammen etwa so lang wie ein Film."""
        if VIDEO_ENDUNG.search(t["pfad"]):
            dateien = [t["pfad"]]
        elif t["typ"] == "film":
            dateien = self._folgen(t["pfad"])[:1]
        else:
            ab = hoerbuch.sauberer_pfad(ab or "")
            ordner = ab.rsplit("/", 1)[0] if ab else ""
            if ordner != t["pfad"] and not ordner.startswith(t["pfad"] + "/"):
                raise ValueError("Mit welcher Folge soll es losgehen?")
            folgen = self._folgen(ordner)
            if weg == "folge":
                if ab not in folgen:
                    raise ValueError("Diese Folge ist gerade nicht da.")
                self.laenge(ab, holen=True)
                folgen = [ab]
            nah = folgen[folgen.index(ab):][:regeln.FOLGEN_MAX] if ab in folgen else []
            dateien = regeln.folgen_paket(folgen, ab, {f: self.laenge(f, holen=True) for f in nah}, e["folgen_min"])
        if not dateien:
            raise ValueError("Dieser Film ist gerade nicht da.")
        return [{"datei": f, "name": self._folge_name(f), "s": 0, "dauer": self.laenge(f) or 0, "geschaut": 0, "gesehen": False,
                 "zu": False} for f in dateien]

    def _schon_da(self, pfad, weg, ab):
        """Dieselbe Ausleihe von eben (zweiter Druck). Von einer Serie dürfen mehrere einzelne Folgen ausgeliehen sein."""
        gleich = [x for x in self.aktive() if x["pfad"] == pfad]
        if weg == "folge":
            return next((x for x in gleich if x["teile"] and x["teile"][0]["datei"] == ab and not x["teile"][0]["zu"]), None)
        if weg == "ganz":
            return next((x for x in gleich if x.get("weg") == "ganz"), None)
        return next((x for x in gleich if x.get("weg") not in ("folge", "ganz")), None)

    def leihen(self, pfad, art="standard", ab=None, preis=None, weg=""):
        """Ausleihen und bezahlen. Zweimal gedrückt ergibt dieselbe Ausleihe und eine Buchung. ``preis``: was auf dem Knopf stand.
        ``weg``: "" (Wochenpaket), „archiv“ (Film-Archiv), „folge“ (eine Folge, ``ab``) oder „ganz“ (Serie kaufen)."""
        weg = weg or ""
        if art not in ("standard", "premium") or weg not in WEGE or (weg in ("folge", "ganz") and art != "standard"):
            raise ValueError("Diese Ausleihe gibt es nicht.")
        pfad, jetzt, ab = hoerbuch.sauberer_pfad(pfad), self.hub.uhr(), hoerbuch.sauberer_pfad(ab or "")
        self.aufraeumen(jetzt)
        marke = self.hub.profile.marke
        with self.lock:
            da = self._schon_da(pfad, weg, ab)
            if da:
                return self._leihe_tv(da, jetzt)
            grund = self._geraet_zu(jetzt) or self.leih_grund(pfad, art, jetzt, weg=weg) or (weg == "folge" and self._folge_grund(ab, jetzt, self.e()))
            if not grund and (not self.oeffenbar(jetzt) or self.nur_diese(jetzt) is not None):
                grund = "Gerade ist Sperrzeit. Ausleihen geht danach wieder."
            if grund:
                raise ValueError(grund)
            t = self.titel()[pfad]
        if weg == "ganz":
            teile, da = [], "da" if self._serie_da(pfad) else "weg"
        else:
            teile = self._teile(t, ab, self.e(), weg)                    # liest den Ordner: ohne Sperre
            da = self.datei_da(teile[0]["datei"])
        if da != "da":
            raise ValueError("Dieser Film ist nicht mehr da." if da == "fehlt" else "Die Filme sind gerade nicht erreichbar. Bitte später noch einmal versuchen.")
        with self.lock:
            if marke != self.hub.profile.marke or self.hub.videothek is not self:
                raise ValueError("Gerade hat das Profil gewechselt. Bitte noch einmal versuchen.")
            e = self.e()
            da = self._schon_da(pfad, weg, ab)
            if da:                                                       # der zweite Druck kam währenddessen
                return self._leihe_tv(da, jetzt)
            grund = self.leih_grund(pfad, art, jetzt, e, weg)
            if grund:
                raise ValueError(grund)
            kostet = self._ganz_preis(e, pfad) if weg == "ganz" else regeln.preis(e, pfad, art == "premium", weg, self.folge_dauer(teile[0]["datei"], pfad) if weg == "folge" else None)
            if preis is not None and preis != kostet:
                raise ValueError("Der Preis hat sich geändert: Jetzt sind es %d Diamanten." % kostet)
            x = {"id": "l%d" % self.d["naechste"], "pfad": pfad, "name": self.name(pfad), "typ": t["typ"], "art": art, "preis": kostet,
                 "zeit": jetzt.isoformat(timespec="seconds"), "zustand": "offen", "start": None, "start_zeit": "", "frist": None,
                 "sperre_bis": 0, "tage": [], "erstatten": False, "teile": teile}
            x["schluessel"] = "leihe:%s:%s" % (x["id"], x["zeit"])
            if weg:
                x["weg"] = weg
            if weg == "ganz":
                s = regeln.serie(e, pfad)                                # gilt weiter, wenn die Eltern die Serie nicht mehr anbieten
                x["folgen_tag"], x["regel"] = s["tag"], {k: s[k] for k in ("grenze", "minuten", "zeit")}
            was = x["name"][:80] if weg != "folge" else "%s – %s" % (x["name"][:50], teile[0]["name"][:40])

            def liefern():
                self.d["leihen"].append(x)
                self.d["naechste"] += 1
                try:
                    self.speichern()
                except BaseException:
                    self.d["leihen"].remove(x)
                    self.d["naechste"] -= 1
                    raise
                return x
            if kostet:
                self._offen = True      # vorher: Geht hier etwas schief (Karte voll), klärt der nächste Takt, was zurückgehalten blieb
                if self.kasse.bezahlen(kostet, "🎬 %s%s" % ("Premium: " if art == "premium" else "Ganze Serie: " if weg == "ganz" else "", was), x["schluessel"], liefern) is None:
                    raise ValueError("Das hat gerade nicht geklappt. Bitte noch einmal versuchen.")
            else:
                try:
                    liefern()
                except OSError:
                    raise ValueError("Das Gerät kann gerade nichts speichern.") from None
        log.info("Ausgeliehen: %s (%s, %d Diamanten, %d Teile).", pfad, art, kostet, len(teile))
        return self._leihe_tv(x, jetzt)

    def _serie_da(self, pfad):
        try:
            l = self._liste(pfad)
        except ValueError:
            return False
        return bool(l["ordner"] or l["titel"])

    def serie_erstatten(self, lid):
        """Eltern: eine gekaufte Serie zurücknehmen, auch wenn schon etwas geschaut wurde. Alle Diamanten kommen zurück."""
        jetzt = self.hub.uhr()
        with self.lock:
            x = self.leihe(str(lid or ""))
            if x is None or x.get("weg") != "ganz" or x["zustand"] not in AKTIV:
                raise ValueError("Diese Serie ist nicht (mehr) gekauft.")
            vorher = x["zustand"]
            x["zustand"], x["erstatten"] = "zurueck", True
            try:
                self.speichern()
            except OSError:
                x["zustand"], x["erstatten"] = vorher, False
                raise ValueError("Das Gerät kann gerade nichts speichern.") from None
            self.aufraeumen(jetzt)
        return self.fuer_eltern()

    # ------------------------------------------------------------ Film-Pakete für besondere Tage (9.0.2)
    def aktion(self, aid):
        return next((a for a in self.d["aktionen"] if a["id"] == aid), None)

    def _aktion_leihen(self, aid):
        return [x for x in self.d["leihen"] if x.get("aktion") == aid and x["zustand"] != "zurueck"]

    def aktion_titel(self, a, e):
        """Die Filme des Pakets, die es noch gibt und die passen."""
        return [t for t in a["titel"] if t in self.titel() and self.titel()[t]["typ"] == "film" and self.freigegeben(t, e)]

    def aktion_grund(self, a, jetzt, e):
        """"" oder warum es dieses Film-Paket gerade nicht gibt (ohne den Diamanten-Stand)."""
        if not self._uhr_ok():
            return "Einen Moment, die Uhr stellt sich noch."
        if a is None or not a["von"] <= regeln.videotag(jetzt).isoformat() <= a["bis"]:
            return "Dieses Film-Paket gibt es gerade nicht."
        if self._aktion_leihen(a["id"]):
            return "Dieses Film-Paket hast du schon ausgeliehen."
        if len(self.aktion_titel(a, e)) < len(a["titel"]):
            return "In diesem Film-Paket fehlt gerade ein Film. Bitte Mama oder Papa Bescheid sagen."
        doppelt = next((x for x in self.aktive() if x["pfad"] in a["titel"]), None)
        if doppelt:
            return "„%s“ hast du gerade schon ausgeliehen. Schau ihn erst an oder gib ihn zurück." % doppelt["name"][:60]
        return ""

    def aktion_leihen(self, aid, preis=None):
        """Alle Filme eines Film-Pakets zu einem Preis ausleihen: eine Buchung, je Film eine Ausleihe mit eigenen 48 Stunden ab dem Start.
        Alles oder nichts. Zählt nicht zu den Ausleihen der Woche; wie viele Filme am Tag gehen, steht im Paket."""
        jetzt, aid = self.hub.uhr(), str(aid or "")
        self.aufraeumen(jetzt)
        marke = self.hub.profile.marke
        with self.lock:
            da = self._aktion_leihen(aid)
            if any(x["zustand"] in AKTIV for x in da):                  # zweiter Druck
                return [self._leihe_tv(x, jetzt) for x in da]
            a = copy.deepcopy(self.aktion(aid))
            grund = self._geraet_zu(jetzt) or self.aktion_grund(a, jetzt, self.e())
            if not grund and (not self.oeffenbar(jetzt) or self.nur_diese(jetzt) is not None):
                grund = "Gerade ist Sperrzeit. Ausleihen geht danach wieder."
            if grund:
                raise ValueError(grund)
            titel = [self.titel()[t] for t in a["titel"]]
        teile = {}
        for t in titel:                                                  # Netz: ohne Sperre
            teile[t["pfad"]] = self._teile(t, None, self.e())
            da = self.datei_da(teile[t["pfad"]][0]["datei"])
            if da != "da":
                raise ValueError("„%s“ ist nicht mehr da. Bitte Mama oder Papa Bescheid sagen." % self.name(t["pfad"])[:60] if da == "fehlt"
                                 else "Die Filme sind gerade nicht erreichbar. Bitte später noch einmal versuchen.")
        with self.lock:
            if marke != self.hub.profile.marke or self.hub.videothek is not self:
                raise ValueError("Gerade hat das Profil gewechselt. Bitte noch einmal versuchen.")
            da = self._aktion_leihen(aid)
            if any(x["zustand"] in AKTIV for x in da):
                return [self._leihe_tv(x, jetzt) for x in da]
            e = self.e()
            if self.aktion(aid) != a:
                raise ValueError("Das Film-Paket hat sich gerade geändert. Bitte noch einmal ansehen.")
            grund = self.aktion_grund(a, jetzt, e)
            if grund:
                raise ValueError(grund)
            kostet = a["preis"] if e["diamanten"] else 0
            if preis is not None and preis != kostet:
                raise ValueError("Der Preis hat sich geändert: Jetzt sind es %d Diamanten." % kostet)
            zeit, nr = jetzt.isoformat(timespec="seconds"), self.d["naechste"]
            schluessel = "leihe:%s:l%d:%s" % (aid, nr, zeit)
            neu = [{"id": "l%d" % (nr + i), "pfad": t["pfad"], "name": self.name(t["pfad"]), "typ": t["typ"], "art": "standard", "preis": anteil,
                    "zeit": zeit, "zustand": "offen", "start": None, "start_zeit": "", "frist": None, "sperre_bis": 0, "tage": [], "erstatten": False,
                    "teile": teile[t["pfad"]], "aktion": aid, "aktion_name": a["name"], "aktion_tag": a["tag"], "schluessel": schluessel}
                   for i, (t, anteil) in enumerate(zip(titel, regeln.aufteilen(kostet, len(titel))))]

            def liefern():
                vorher = list(self.d["leihen"])
                self.d["leihen"] = vorher + neu
                self.d["naechste"] = nr + len(neu)
                try:
                    self.speichern()
                except BaseException:
                    self.d["leihen"], self.d["naechste"] = vorher, nr
                    raise
                return neu
            if kostet:
                self._offen = True
                if self.kasse.bezahlen(kostet, "%s Film-Paket: %s" % (a["symbol"], a["name"]), schluessel, liefern) is None:
                    raise ValueError("Das hat gerade nicht geklappt. Bitte noch einmal versuchen.")
            else:
                try:
                    liefern()
                except OSError:
                    raise ValueError("Das Gerät kann gerade nichts speichern.") from None
        log.info("Film-Paket %s ausgeliehen: %d Filme, %d Diamanten.", aid, len(neu), kostet)
        return [self._leihe_tv(x, jetzt) for x in neu]

    def _aktion_zurueckgeben(self, x, jetzt):
        """Ein Film-Paket geht nur ganz zurück und nur, solange noch kein Film daraus angefangen ist."""
        alle = self._aktion_leihen(x["aktion"])
        alle = [y for y in alle if y["zustand"] != "fehlt"]               # dafür gab es die Diamanten schon zurück
        if any(y["zustand"] != "offen" for y in alle):
            raise ValueError("Aus diesem Film-Paket hast du schon etwas angefangen. Zurückgeben geht nur vorher.")
        for y in alle:
            y["zustand"], y["erstatten"] = "zurueck", True
        try:
            self.speichern()
        except OSError:
            for y in alle:
                y["zustand"], y["erstatten"] = "offen", False
            raise ValueError("Das Gerät kann gerade nichts speichern.") from None
        self.aufraeumen(jetzt)
        log.info("Film-Paket %s zurückgegeben: %d Diamanten.", x["aktion"], sum(y["preis"] for y in alle))

    def aktion_aendern(self, angaben):
        """Eltern: {"aktion": {…}} legt an oder ändert (mit "id"), {"loeschen": id} entfernt. Ausgeliehenes bleibt, wie es bezahlt wurde."""
        with self.lock:
            vorher = copy.deepcopy(self.d["aktionen"])
            if angaben.get("loeschen") is not None:
                self.d["aktionen"] = [a for a in vorher if a["id"] != angaben["loeschen"]]
            else:
                roh = angaben.get("aktion")
                a, e = regeln.pruefe_aktion(roh), self.e()
                fehlt = [t for t in a["titel"] if t not in self.aktion_titel(a, e)]
                if fehlt:
                    raise ValueError("„%s“ passt nicht in ein Film-Paket (nur freigegebene Filme bis zur Altersgrenze)." % self.name(fehlt[0])[:60])
                if a["bis"] < regeln.videotag(self.hub.uhr()).isoformat():
                    raise ValueError("Film-Paket: Das Ende liegt in der Vergangenheit.")
                alt = self.aktion(roh.get("id"))
                if roh.get("id") and alt is None:
                    raise ValueError("Dieses Film-Paket gibt es nicht mehr.")
                if alt and self._aktion_leihen(alt["id"]):
                    raise ValueError("Dieses Film-Paket ist schon ausgeliehen. Legt für den nächsten Anlass ein neues an.")
                if alt:
                    alt.update(a)
                else:
                    if len(vorher) >= regeln.AKTIONEN_MAX:
                        raise ValueError("Höchstens %d Film-Pakete. Bitte erst ein altes löschen." % regeln.AKTIONEN_MAX)
                    nr = max([int(x["id"][1:]) for x in vorher] + [int(str(x["aktion"])[1:]) for x in self.d["leihen"] if x.get("aktion")] + [0]) + 1
                    self.d["aktionen"].append(dict(a, id="a%d" % nr))
            try:
                self.speichern()
            except OSError:
                self.d["aktionen"] = vorher
                raise ValueError("Das Gerät kann gerade nichts speichern.") from None
        return self.fuer_eltern()

    def _aktionen_tv(self, jetzt, e, geliehen=False):
        """Film-Pakete, die heute angeboten werden. Schon Ausgeliehenes steht unter „Weiterschauen“, im Shop mit einem Schild (geliehen=True)."""
        heute, aus = regeln.videotag(jetzt).isoformat(), []
        for a in self.d["aktionen"]:
            if a["von"] <= heute <= a["bis"] and self._uhr_ok() and bool(self._aktion_leihen(a["id"])) == geliehen:
                titel = self.aktion_titel(a, e)
                if len(titel) >= 2:
                    aus.append({"id": a["id"], "name": a["name"], "symbol": a["symbol"], "titel": titel, "preis": a["preis"] if e["diamanten"] else 0,
                                "einzeln": sum(regeln.preis(e, t) for t in titel), "bis": a["bis"], "tag": a["tag"], "grund": self.aktion_grund(a, jetzt, e)})
        return aus

    def zurueckgeben(self, lid):
        jetzt = self.hub.uhr()
        with self.lock:
            x = self.leihe(str(lid or ""))
            if x is None:
                raise ValueError("Diese Ausleihe gibt es nicht.")
            if x["zustand"] == "zurueck":
                return self._leihe_tv(x, jetzt)
            if x["zustand"] != "offen":
                raise ValueError("Diesen Film hast du schon angefangen. Zurückgeben geht nur vorher.")
            if x.get("aktion"):
                self._aktion_zurueckgeben(x, jetzt)
                return self._leihe_tv(x, jetzt)
            x["zustand"], x["erstatten"] = "zurueck", True
            try:
                self.speichern()
            except OSError:
                x["zustand"], x["erstatten"] = "offen", False
                raise ValueError("Das Gerät kann gerade nichts speichern.") from None
            self.aufraeumen(jetzt)
        log.info("Zurückgegeben: %s, %d Diamanten.", x["pfad"], x["preis"])
        return self._leihe_tv(x, jetzt)

    # ------------------------------------------------------------ Ansehen
    def starten(self, datei, trotzdem=False):
        """Vor jedem Film. Rückgabe {"ok": True, "ab", "dauer", …} oder {"ok": False, "warnung"} (passt nicht mehr vor die Sperrzeit)."""
        datei, jetzt = hoerbuch.sauberer_pfad(datei), self.hub.uhr()
        self.aufraeumen(jetzt)
        marke = self.hub.profile.marke
        ok, grund, _, x = self.darf(datei, jetzt)
        if not ok:
            raise ValueError(grund)
        self._tag_pruefen(x, jetzt, datei)
        da = self.datei_da(datei)
        if da == "weg":
            raise ValueError("Die Filme sind gerade nicht erreichbar. Deine Ausleihe bleibt." if x else "Die Filme sind gerade nicht erreichbar.")
        if da == "fehlt":
            self._listen.clear()
            if x and x.get("weg") == "ganz":
                raise ValueError("Diese Folge ist nicht mehr da. Bitte Mama oder Papa Bescheid sagen.")
            with self.lock:
                if x and x["zustand"] in AKTIV:
                    try:
                        self._fehlt(x, jetzt)
                    except (ValueError, OSError) as fehler:              # wird beim nächsten Aufräumen nachgeholt
                        log.error("Erstatten: %s", fehler)
            raise ValueError("Dieser Film ist nicht mehr da.%s" % (" Du bekommst deine Diamanten zurück." if x and x["preis"] else ""))
        dauer = self.laenge(datei, holen=True) or 0
        with self.lock:
            if marke != self.hub.profile.marke or self.hub.videothek is not self:
                raise ValueError("Gerade hat das Profil gewechselt. Bitte noch einmal versuchen.")
            ok, grund, _, x = self.darf(datei, jetzt)                    # der zweite Blick: inzwischen kann alles anders sein
            if not ok:
                raise ValueError(grund)
            self._tag_pruefen(x, jetzt, datei)
            t = next((t for t in x["teile"] if t["datei"] == datei), None) if x else None
            ab = t["s"] if t else self._stelle(datei)
            if t and dauer and ab > dauer * 0.97:                        # stand schon am Ende: von vorn
                ab = 0
            schluss = self._schluss_um(x, datei, jetzt)
            rest = (dauer or regeln.FILM_S) - ab
            if schluss and not trotzdem and (schluss - jetzt).total_seconds() < rest:
                m = int((schluss - jetzt).total_seconds() // 60)
                return {"ok": False, "minuten": m, "warnung": "Du schaffst heute %s%d %s, den Rest später." % (
                    "" if dauer else "ungefähr ", m, "Minute" if m == 1 else "Minuten")
                    + (" Deine Leihzeit macht so lange Pause." if x and x.get("weg") != "ganz" else "")}
            if x:
                if self._ist_rest(datei, jetzt):                         # gestern angefangen: zählt heute nicht als neue Folge
                    self.d["tage"].setdefault(regeln.videotag(jetzt).isoformat(), {}).setdefault(
                        datei, {"s": 0, "art": x["art"], "titel": x["pfad"], "rest": True})
                vorher = (x["zustand"], x["start"], x["start_zeit"], x["frist"], list(x["tage"]))
                if x["zustand"] == "offen":
                    x.update(zustand="gestartet", start=int(jetzt.timestamp()), start_zeit=jetzt.isoformat(timespec="seconds"),
                             frist=None if x.get("weg") == "ganz" else int(jetzt.timestamp()) + regeln.FRIST_S)
                tag = regeln.videotag(jetzt).isoformat()
                if tag not in x["tage"]:
                    x["tage"] = x["tage"][-TAGE_MAX:] + [tag]
                if vorher != (x["zustand"], x["start"], x["start_zeit"], x["frist"], x["tage"]):
                    try:
                        self.speichern()
                    except OSError:
                        x["zustand"], x["start"], x["start_zeit"], x["frist"], x["tage"] = vorher
                        raise ValueError("Das Gerät kann gerade nichts speichern.") from None
            self._lauf = {"datei": datei, "titel": (self.titel_von(datei) or {}).get("pfad") or datei, "leihe": x["id"] if x else None,
                          "art": x["art"] if x else "archiv", "bis": self.hub.monoton() + LEHEN_S, "da": self.hub.monoton()}
            self._stopp, self._gewarnt = None, set()
            if x:
                x["zuletzt"] = int(jetzt.timestamp())
            # Endete heute schon etwas mit dieser Sperrzeit, soll der Hub auch diesen Film beenden (z. B. am Ende der Premium-Zeit)
            erledigt = self.hub._sperr_erledigt
            erledigt.difference_update([k for k in erledigt if k.startswith("ende:") and k.endswith(":" + APP)])
            return {"ok": True, "ab": ab, "dauer": dauer, "leihe": self._leihe_tv(x, jetzt) if x else None}

    def _tag_pruefen(self, x, jetzt, datei=""):
        e = self.e()
        if x and x.get("weg") in ("folge", "ganz"):
            grund = self._folge_grund(datei or x["teile"][0]["datei"], jetzt, e) if datei or x["teile"] else ""
            if grund:
                raise ValueError(grund)
        elif x and x.get("weg") == "archiv" and x["zustand"] == "offen" and not e["film_archiv"]["tag"]:
            pass                                                         # ab Werk ohne Tagesgrenze
        elif x and x["zustand"] == "offen" and x.get("aktion"):
            hoechstens = x.get("aktion_tag") or 2
            if self._heute_andere(jetzt, x) >= hoechstens:
                raise ValueError("Heute hast du aus diesem Paket schon %s gesehen. Dieser wartet auf morgen." % (
                    "einen Film" if hoechstens == 1 else "%d Filme" % hoechstens))
        elif x and x["zustand"] == "offen":
            hoechstens = e["film_archiv"]["tag"] if x.get("weg") == "archiv" else e["tag_max"]
            if self._heute_andere(jetzt, x) >= hoechstens:
                raise ValueError("Heute hast du schon einen Leihfilm gesehen. Dieser wartet auf morgen." if hoechstens == 1 else
                                 "Heute hast du schon genug Leihfilme gesehen. Dieser wartet auf morgen.")
        if x and x["zustand"] == "offen" and not x.get("aktion"):
            if x["art"] == "premium" and not regeln.premium_bis(e, jetzt, self._regeln()):
                raise ValueError("Premium geht am Wochenende, in den Ferien und an Feiertagen. Bis dahin kannst du den Film zurückgeben.")

    def _fortschritt(self):
        return (daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}).get(APP + "#fortschritt") or {}

    def _stelle(self, datei):
        f = self._fortschritt().get(datei) or {}
        s, dauer = int(f.get("sekunde") or 0), int(f.get("dauer") or 0)
        return 0 if dauer and s > dauer * regeln.GESEHEN else s

    def laeuft(self, datei):
        """Lebenszeichen über den Abruf der Datei (alter Weg ohne ``starten``): zählt wie ein laufender Film."""
        l = self._lauf
        if l and l["datei"] == datei:
            l["bis"] = max(l["bis"], self.hub.monoton() + LEHEN_S)
        elif not self.leihe_fuer(datei)[0]:
            self._lauf = {"datei": datei, "titel": (self.titel_von(datei) or {}).get("pfad") or datei, "leihe": None, "art": "archiv",
                          "bis": self.hub.monoton() + LEHEN_S, "da": self.hub.monoton()}

    def abruf_erlaubt(self, datei, jetzt):
        """Für ``/api/hoerbuch/datei``. Eine Ausleihe muss vorher mit ``starten`` begonnen haben, sonst liefe keine Frist."""
        ok, grund, art, x = self.darf(datei, jetzt)
        if not ok and art == "zeit" and self._lauf and self._lauf["datei"] == datei and self.hub.monoton() < self._lauf["bis"]:
            ok = True                                                    # 9.0.11: in den Minuten zum Beenden läuft das Bild weiter
        if ok and x and (x["zustand"] != "gestartet" or not self._lauf or self._lauf["datei"] != datei):
            ok, grund = False, "Bitte den Film in der Videothek starten."
        if ok:
            self.laeuft(datei)
        return ok, grund

    def melden(self, datei, sekunde, dauer, spielt, fertig=False):
        """Die Seite meldet alle 15 s, wo der Film steht. Gespeichert wird höchstens jede Minute, bei Pause sofort."""
        datei, sekunde, dauer = hoerbuch.sauberer_pfad(datei), max(0, int(sekunde)), max(0, int(dauer))
        with self.lock:
            l = self._lauf
            if l is None or l["datei"] != datei:
                return {"ok": True, "stopp": "Bitte den Film noch einmal starten."}
            jetzt = self.hub.uhr()
            l["bis"], l["da"] = self.hub.monoton() + LEHEN_S if spielt else 0, self.hub.monoton()
            x = self.leihe(l["leihe"]) if l["leihe"] else None
            t = next((t for t in x["teile"] if t["datei"] == datei), None) if x else None
            if t:
                t["s"], t["dauer"] = min(sekunde, dauer or sekunde), dauer or t["dauer"]
                # 90 % der Länge erreicht und mindestens die Hälfte wirklich gesehen: Vorspulen allein verbraucht keinen Film
                if fertig or (t["dauer"] and sekunde > t["dauer"] * regeln.GESEHEN):
                    t["gesehen"] = t["gesehen"] or t["geschaut"] >= t["dauer"] * 0.5
            if not spielt or fertig or self.hub.monoton() - self._gespeichert >= SPEICHERN_S:
                self._speichern_versuchen()
                if not t:                                                # freies Archiv oder gekaufte Serie
                    try:
                        self.hub.medienarchiv.stelle_merken(APP, datei.rsplit("/", 1)[0] if "/" in datei else "", datei, sekunde, dauer,
                                                            fertig or bool(dauer and sekunde > dauer * 0.97))
                    except OSError as fehler:
                        log.error("Stelle nicht gespeichert: %s", fehler)
            stopp = self._stopp[1] if self._stopp else ""
        if dauer:
            self._laenge_merken(datei, dauer)
        return {"ok": True, "stopp": stopp}

    def beenden(self, datei, fertig=False):
        """Der Film wird verlassen. Angesehenes ist damit zurückgegeben. Rückgabe: wie es weitergeht (kein Drängen)."""
        datei, jetzt = hoerbuch.sauberer_pfad(datei), self.hub.uhr()
        e = self.e()
        with self.lock:
            l, self._lauf, self._stopp = self._lauf, None, None
            x = self.leihe(l["leihe"]) if l and l["datei"] == datei and l["leihe"] else None
            gesehen = [t for t in self._angesehen_schliessen() if t["datei"] == datei]
            if x:
                self._speichern_versuchen()
            titel = self.titel_von(datei) or {"pfad": datei, "typ": "film"}
            serie = titel["typ"] == "serie"
            if fertig or gesehen:
                neu = self._runde[0] != titel["pfad"] or self.hub.monoton() - self._runde[2] > RUNDE_PAUSE_S
                self._runde = [titel["pfad"], 1 if neu else self._runde[1] + 1, self.hub.monoton()]
            zaehler = self._runde[1]
        schluss = bool(fertig or gesehen) and (not serie or zaehler >= e["folgen"])
        naechste = None
        if serie and (fertig or gesehen) and not schluss:
            naechste = self._naechste(datei, x, jetzt)
            schluss = naechste is None
        if schluss:
            self._runde = [None, 0, -1e9]
        return {"ok": True, "schluss": schluss, "folgen": zaehler if serie else 0, "naechste": naechste,
                "von_selbst": bool(naechste) and e["autoplay"], "ideen": self.ideen(jetzt) if schluss or naechste else []}

    def _naechste(self, datei, x, jetzt):
        try:
            folgen = [t["datei"] for t in x["teile"]] if x and x["teile"] else self._folgen(datei.rsplit("/", 1)[0])
        except (ValueError, IndexError):
            return None
        i = folgen.index(datei) + 1 if datei in folgen else len(folgen)
        if i >= len(folgen):
            return None
        ok, _, _, y = self.darf(folgen[i], jetzt)
        try:
            self._tag_pruefen(y, jetzt, folgen[i])
        except ValueError:
            ok = False
        if not ok:
            return None
        return {"datei": folgen[i], "name": self._folge_name(folgen[i])}

    IDEEN = (("spiel-musikstudio", "🎸", "Bass üben", "Zehn Minuten reichen."), ("spiel-bassabenteuer", "🎸", "Bass üben", "Zehn Minuten reichen."),
             ("spiel-lernen", "📚", "Etwas lernen", "Eine kurze Runde."), ("spiel-malen", "🎨", "Malen", "Mal deine Lieblingsszene."))
    DUNKEL_AB = (16, 17, 18, 20, 20, 21, 21, 20, 19, 18, 16, 16)          # je Monat: ab wann draußen nicht mehr vorgeschlagen wird

    def ideen(self, jetzt):
        """Zwei bis drei Vorschläge für danach. Nur, was gerade geht."""
        frei = {k["id"] for k in self.hub.kacheln() if k.get("frei")}
        aus = []
        if jetzt.hour >= 19 or jetzt.hour < 5:
            return [{"app": "gute-nacht" if "gute-nacht" in frei else "", "symbol": "🌙", "name": "Schlafen gehen", "text": "Es ist schon spät."}]
        if 8 <= jetzt.hour < self.DUNKEL_AB[jetzt.month - 1]:
            aus.append({"app": "", "symbol": "🌳", "name": "Rausgehen", "text": "Frische Luft tut den Augen gut."})
        for app, symbol, name, text in self.IDEEN:
            if app in frei and not any(i["name"] == name for i in aus):
                aus.append({"app": app, "symbol": symbol, "name": name, "text": text})
        n = jetzt.timetuple().tm_yday % len(aus) if aus else 0
        return (aus[n:] + aus[:n])[:3]

    # ------------------------------------------------------------ Takt (alle 5 s)
    def app_im_takt(self, app, jetzt):
        """Wie die App gerade zählt: Leihfilm und Stöbern kosten keine Bildschirmzeit, Archiv wie bisher."""
        l, e = self._lauf, self.e()
        premium = bool(regeln.premium_bis(e, jetzt, self._regeln()))
        if l and self.hub.monoton() < l["bis"]:
            return self._app_leihe(app, premium and l["art"] == "premium", self.leihe(l["leihe"])) if l["leihe"] else self.hub._archiv_eintrag_app(app, l["datei"])
        if l and l["leihe"]:                                             # angehalten
            return self._app_leihe(app, premium and l["art"] == "premium")
        nur = self.nur_diese(jetzt, e)
        if nur is not None:                                              # 9.0.14: Zeigt die Seite noch alles, schließt sie sich
            return self._app_leihe(app, bool(nur) and self._eng)
        return self._app_leihe(app, False) if regeln.leihen_an(e) or self.aktive() else app

    def takt(self, jetzt, app_id, sekunden):
        """Zählt, warnt und beendet. Tut nichts, solange kein Film läuft (einmal je Minute: Fristen und Wochenwechsel)."""
        if self.hub.monoton() - self._geprueft >= 60:
            self._geprueft = self.hub.monoton()
            self.aufraeumen(jetzt)
            self.wochenwechsel(jetzt)
        l = self._lauf
        if app_id != APP:
            if l:                                                        # die Seite ist weg (HOME, Absturz, Sperrzeit)
                self._lauf = self._stopp = None
                self.aufraeumen(jetzt)
                self._speichern_versuchen()
            return
        if not l:
            return
        x = self.leihe(l["leihe"]) if l["leihe"] else None
        if x:
            x["zuletzt"] = int(jetzt.timestamp())
            self._sperre_beginnt(x, jetzt)
        if self.hub.monoton() >= l["bis"]:
            return
        s = min(int(sekunden), 60)
        with self.lock:
            tag = self.d["tage"].setdefault(regeln.videotag(jetzt).isoformat(), {})
            z = tag.setdefault(l["datei"], {"s": 0, "art": l["art"], "titel": l["titel"]})
            z["s"], z["art"] = z["s"] + s, l["art"]
            if x:
                for t in x["teile"]:
                    if t["datei"] == l["datei"]:
                        t["geschaut"] += s
                if x["art"] == "premium" and not self.hub.konto.sonder_aktiv(jetzt):
                    schluss = self._schluss_um(x, l["datei"], jetzt)
                    if schluss and zeitkonto.gesperrt_bis(self._app_leihe(self.hub.app(APP), False), schluss, self._regeln()):
                        self._warnen((schluss - jetzt).total_seconds(), "Premium endet")
                return
        rest = self.archiv_rest_s(jetzt)
        if rest is None:
            return
        self._warnen(rest, "Archiv-Zeit vorbei")
        if rest <= 0:
            if not self._stopp:
                self._stopp = ("archiv", "Für heute ist die Zeit im Archiv vorbei. Morgen geht es genau hier weiter.", self.hub.monoton())
            elif self.hub.monoton() - self._stopp[2] >= NACHSICHT_S:     # die Seite hat nicht selbst geschlossen
                self.hub.melde(self._stopp[1])
                self._lauf = self._stopp = None
                self._speichern_versuchen()
                self.hub.zurueck()

    def _warnen(self, rest_s, was):
        offen = [m for m in (10, 5, 1) if 0 < rest_s <= m * 60 and m not in self._gewarnt]
        if offen:
            self._gewarnt.update(offen)
            self.hub._warne("In %d %s: %s." % (min(offen), "Minute" if min(offen) == 1 else "Minuten", was), False)

    def _sperre_beginnt(self, x, jetzt):
        """Eine Sperrzeit unterbricht den Leihfilm (oder er wurde kurz davor beendet): Die Frist macht so lange Pause. Beendet wird
        der Film wie jede App vom Hub."""
        ts = jetzt.timestamp()
        if x["zustand"] != "gestartet" or x["frist"] is None or ts < x["sperre_bis"] or ts - x.get("zuletzt", 0) > UNTERBROCHEN_S or not self._uhr_ok() \
                or self.hub.konto.sonder_aktiv(jetzt):
            return
        premium = x["art"] == "premium" and bool(regeln.premium_bis(self.e(), jetzt, self._regeln()))
        sperre = self.hub.konto.sperre_fuer(self._app_leihe(self.hub.app(APP), premium), jetzt)
        if not sperre:
            return
        with self.lock:
            ende = sperre[1].timestamp()
            x["frist"] += max(0, int(ende - ts))
            x["sperre_bis"] = int(ende)
            self._speichern_versuchen()
        log.info("Ausleihe %s: Pause bis %s, die Frist wartet.", x["id"], sperre[1].isoformat())

    # ------------------------------------------------------------ Wochenpaket
    def paket_titel(self, e=None):
        e = e or self.e()
        p = self.d["paket"] or {}
        return [t for t in p.get("titel") or [] if t in self.titel() and self.freigegeben(t, e) and self.modus(t, e) == "paket"]

    def _vorschlagen(self, e, woche, ohne=(), automatik=False):
        gesehen = {self.titel_von(p)["pfad"] for p, f in self._fortschritt().items() if f.get("gesehen") and self.titel_von(p)}
        alle = list(self.titel().values())
        return regeln.vorschlag(e, alle, self.d["gezeigt"], gesehen, woche, automatik=automatik, ohne=ohne) or \
            regeln.vorschlag(e, alle, self.d["gezeigt"], gesehen, woche, automatik=automatik)       # kleine Sammlung: Wiederholung

    def wochenwechsel(self, jetzt):
        """Neues Paket am Wechseltag, wenn die Eltern es bestätigt haben oder die Automatik an ist. Sonst bleibt das alte, bis sie es tun."""
        e = self.e()
        if not regeln.hat_paket(e) or not self._uhr_ok():
            return
        self._umstieg(e)
        if not self.titel():
            return
        with self.lock:
            naechste = regeln.naechste_woche(e, jetzt)
            diese, auto = regeln.woche_beginn(e, jetzt).date().isoformat(), e["paket"]["automatik"]
            v, p = self.d["vorschlag"], self.d["paket"]
            alt, fragen = (repr(v), repr(p)), ""
            if v and v["woche"] <= diese and v["ok"]:
                self._paket_setzen(dict(v, woche=diese))
                v = None
            if (self.d["paket"] or {"woche": ""})["woche"] < diese:      # Diese Woche hat noch kein eigenes Paket
                titel = self._vorschlagen(e, diese, automatik=True) if auto else []
                if titel:
                    self._paket_setzen({"woche": diese, "titel": titel})
                    v = None
                elif v is None:                                          # auch bei Automatik, wenn überall die Altersangabe fehlt
                    v = {"woche": diese, "titel": self._vorschlagen(e, diese, automatik=False), "ok": False}
                    fragen = "Ein neues Wochenpaket für die Videothek wartet auf euer Ja (Eltern-Seite → Filme & Videos → Videothek)."
                elif v["woche"] < diese:                                 # nie bestätigt: Der alte Vorschlag gilt weiter
                    v = dict(v, woche=diese)
            elif v is None and not auto and naechste - jetzt <= timedelta(days=2):
                woche = naechste.date().isoformat()
                v = {"woche": woche, "titel": self._vorschlagen(e, woche, ohne=self.d["paket"]["titel"]), "ok": False}
                fragen = "Der Vorschlag für das nächste Wochenpaket ist da (Eltern-Seite → Filme & Videos → Videothek)."
            self.d["vorschlag"] = v if v and v["titel"] else None
            if (repr(self.d["vorschlag"]), repr(self.d["paket"])) != alt:
                self._speichern_versuchen()
        if fragen and self.d["vorschlag"]:
            self._eltern_fragen(fragen)

    def _eltern_fragen(self, text):
        try:
            self.hub.telegram.melde_eltern("bericht", text)
        except Exception:   # noqa: BLE001 - die Meldung ist nur ein Hinweis
            log.exception("Videothek: Hinweis an die Eltern")

    def _umstieg(self, e):
        """Einmal nach dem Umstieg: Das Archiv ist jetzt aus, gelöscht ist nichts."""
        if self.d["umstieg"] is None and self.freigaben():
            war = (self.hub.einstellungen.get("videothek") or {}).get("archiv")
            self.d["umstieg"] = "offen" if war is None and not e["archiv"] else "ok"
            self._speichern_versuchen()
            if self.d["umstieg"] == "offen":
                self._eltern_fragen("Neu: Filme und Serien gibt es für euer Kind jetzt in der Videothek zum Ausleihen, das freie Archiv ist aus. "
                                    "Freigaben und Merklisten sind noch da. Einschalten: Eltern-Seite → Filme & Videos → Videothek.")

    def _paket_setzen(self, v):
        self.d["paket"] = {"woche": v["woche"], "titel": list(v["titel"])}
        for t in v["titel"]:
            self.d["gezeigt"][t] = v["woche"]
        da = self.titel()
        self.d["gezeigt"] = {k: w for k, w in self.d["gezeigt"].items() if k in da}
        log.info("Wochenpaket %s: %d Titel.", v["woche"], len(v["titel"]))

    def paket_aendern(self, angaben):
        """Eltern: {"aktion": "ja"|"neu"|"speichern", "titel": [...], "aktiv": bool}. „aktiv“: das laufende Paket statt des Vorschlags."""
        jetzt, e = self.hub.uhr(), self.e()
        aktion = angaben.get("aktion")
        if not self._uhr_ok():
            raise ValueError("Die Uhr stellt sich noch.")
        with self.lock:
            self.wochenwechsel(jetzt)
            diese = regeln.woche_beginn(e, jetzt).date().isoformat()
            v = self.d["vorschlag"] or {"woche": diese, "titel": [], "ok": False}
            if aktion == "neu":
                v = {"woche": v["woche"], "ok": False, "titel": self._vorschlagen(e, v["woche"], ohne=v["titel"])}
            elif aktion in ("ja", "speichern"):
                titel = angaben.get("titel", v["titel"])
                if not isinstance(titel, list) or not titel or len(titel) > 30 or len(set(map(str, titel))) != len(titel):
                    raise ValueError("Wochenpaket: 1 bis 30 Filme.")
                for t in titel:
                    if t not in self.titel() or not self.freigegeben(t, e) or self.modus(t, e) != "paket":
                        raise ValueError("„%s“ gehört nicht zu den Filmen für das Wochenpaket." % str(t)[:80])
                if angaben.get("aktiv") is True and self.d["paket"]:
                    self._paket_setzen({"woche": self.d["paket"]["woche"], "titel": titel})
                else:
                    v = {"woche": v["woche"], "titel": titel, "ok": aktion == "ja"}
                    if aktion == "ja" and v["woche"] <= diese:
                        self._paket_setzen(v)
                        v = None
            else:
                raise ValueError("Unbekannte Aktion.")
            self.d["vorschlag"] = v if v and v["titel"] else None
            self.speichern()
        return self.fuer_eltern()

    # ------------------------------------------------------------ Für den Fernseher
    def _leihe_tv(self, x, jetzt):
        aus = {k: x[k] for k in ("id", "pfad", "name", "typ", "art", "preis", "zustand", "teile")}
        aus["weg"] = x.get("weg", "")
        if x.get("aktion"):
            alle = self._aktion_leihen(x["aktion"])
            aus["aktion"] = {"name": x["aktion_name"], "filme": len(alle), "preis": sum(y["preis"] for y in alle),
                             "zurueck": x["zustand"] == "offen" and all(y["zustand"] in ("offen", "fehlt") for y in alle)}
        aus["rest_s"] = max(0, int(x["frist"] - jetzt.timestamp())) if x["frist"] else None
        aus["bis"] = datetime.fromtimestamp(x["frist"]).isoformat(timespec="minutes") if x["frist"] else None
        return aus

    def _titel_tv(self, t, e, paket, stand):
        m = self.hub.metadaten.eintrag("filme", t["pfad"]) or {}
        mod = regeln.modus(e, t["pfad"], t["typ"])
        aus = {"pfad": t["pfad"], "name": self.name(t["pfad"]), "typ": t["typ"], "gruppe": t.get("gruppe") or "", "modus": mod}
        for k, v in (("jahr", m.get("jahr")), ("alter", regeln.wert_fuer(e, t["pfad"], "alter")), ("dauer", self.laenge(t["pfad"])),
                     ("paket", t["pfad"] in paket or None), ("cover", bool(m.get("cover")) or None),
                     ("genres", m.get("genres") or None), ("reihe", m.get("reihe")), ("szene", bool(m.get("szene")) or None), ("seit", t.get("seit"))):
            if v is not None:
                aus[k] = v
        if "alter" not in aus and m.get("fsk") is not None:
            aus["alter"] = m["fsk"]                                       # nur zur Anzeige, es gilt weiter der Eintrag der Eltern
        if m.get("beschreibung"):
            aus["kurz"] = m["beschreibung"][:180]
        if mod == "paket":
            aus["preis"] = regeln.preis(e, t["pfad"])
            if self.im_film_archiv(t["pfad"], e):
                aus["einzeln"] = regeln.preis(e, t["pfad"], weg="archiv")
        elif mod == "serie":
            s, kosten = regeln.serie(e, t["pfad"]), e["diamanten"]
            aus["serie"] = {"ganz": s["ganz"] if s["ganz"] is None else self._ganz_preis(e, t["pfad"]), "folge": s["folge"] and regeln.preis(e, t["pfad"], weg="folge"), "tag": s["tag"]}
            if s["preis_art"] == "laenge" and s["folge"] is not None and kosten:       # verschieden lang: „ab“ dem kleinsten Preis
                laengen = self.serie_laengen(t["pfad"]) or [regeln.FOLGE_S]
                aus["serie"].update(folge=regeln.folge_preis(s, laengen[0]), folge_bis=regeln.folge_preis(s, laengen[-1]))
            if t.get("folgen"):
                aus["anzahl"] = t["folgen"]
        if t["typ"] == "serie" and self.gekauft(t["pfad"]):
            aus["gekauft"] = True
        f = stand.get(t["pfad"])
        if f and f.get("gesehen"):
            aus["gesehen"] = True
            if f.get("zeit"):
                aus["gesehen_am"] = f["zeit"]
        return aus

    def uebersicht(self, eltern=False):
        """Alles für die Startseite der Videothek in einem Abruf. ``eltern``: Fernseher-Ansicht am Handy, zeigt immer alles."""
        jetzt = self.hub.uhr()
        self.aufraeumen(jetzt)
        laeuft = self.scannen()
        self.hub.medienarchiv.film_zusatz_ergaenzen()
        self.wochenwechsel(jetzt)
        e, stand = self.e(), self._fortschritt()
        paket = self.paket_titel(e)
        alle = [t for t in self.titel().values() if self.freigegeben(t["pfad"], e) and (regeln.modus(e, t["pfad"], t["typ"]) != "aus" or self.gekauft(t["pfad"])
                                                                                         or any(x["pfad"] == t["pfad"] for x in self.aktive()))]
        kat = self.hub.medienarchiv.katalog_fuer_tv("video")["kategorien"]
        fav = [p for p in self.hub.favoriten(APP) if self.titel_von(p)]
        weiter = [{"datei": p, "titel": self.titel_von(p)["pfad"], "name": self._folge_name(p), "s": f.get("sekunde", 0), "dauer": f.get("dauer", 0),
                   "zeit": f.get("zeit", "")} for p, f in stand.items()
                  if self.titel_von(p) and not f.get("gesehen") and f.get("dauer") and f["sekunde"] > f["dauer"] * 0.02 and self.archiv_frei(p, e)]
        weiter.sort(key=lambda w: w["zeit"], reverse=True)
        pj = regeln.premium_bis(e, jetzt, self._regeln()) if self._uhr_ok() else None
        pn = regeln.premium_naechstes(e, jetzt, self._regeln()) if not pj and e["premium"]["an"] else None
        rest = self.archiv_rest_s(jetzt, e)
        zahl = self.woche_zahl(e, jetzt)
        aus = {"stufe": self.stufe(), "archiv": e["archiv"], "leihen_an": regeln.hat_paket(e), "film_archiv": bool(e["film_archiv"]["an"]), "diamanten": self.kasse.stand() if e["diamanten"] else None,
                "titel": sorted((self._titel_tv(t, e, set(paket), stand) for t in alle), key=lambda t: t["name"].lower()),
                "aktionen": self._aktionen_tv(jetzt, e), "aktionen_geliehen": self._aktionen_tv(jetzt, e, True), "kategorien": kat, "paket": paket, "wechsel": regeln.naechste_woche(e, jetzt).isoformat(), "jetzt": jetzt.isoformat(timespec="seconds"),
                "wartet": regeln.hat_paket(e) and not paket, "woche_max": e["woche_max"], "woche_zahl": zahl, "woche_frei": max(0, e["woche_max"] - zahl),
                "leihen": [self._leihe_tv(x, jetzt) for x in self.aktive()], "weiter": weiter[:12], "liste": list(dict.fromkeys(self.titel_von(p)["pfad"] for p in fav)),
                "premium": {"an": e["premium"]["an"], "bis": pj.isoformat() if pj else None, "ab": pn.isoformat() if pn else None},
                "archiv_rest_min": None if rest is None or not e["archiv"] else rest // 60, "scan": laeuft, "youtube": self._youtube()}
        if eltern:
            return aus
        nur = self.nur_diese(jetzt, e)
        self._eng = nur is not None
        if nur is not None:                                              # 9.0.14: Sperrzeit - kein Stöbern
            aus.update(titel=[t for t in aus["titel"] if t["pfad"] in nur], leihen=[x for x in aus["leihen"] if x["pfad"] in nur],
                       weiter=[w for w in aus["weiter"] if w["titel"] in nur], liste=[p for p in aus["liste"] if p in nur],
                       aktionen=[], paket=[], youtube=[], leihen_an=False, wartet=False, sperrzeit=True)
        return aus

    def szenenbild(self, pfad):
        """Datei des Szenenbilds von TMDB oder None (oder die Eltern wollen bei diesem Titel kein Bild)."""
        m = self.hub.metadaten.eintrag("filme", pfad) or {}
        return None if m.get("kein_cover") or pfad not in self.titel() else self.hub.metadaten.bild_pfad(m.get("szene"))

    def _youtube(self):
        """Reihe je YouTube-Kachel. Freigabe, Zeit und Abspielen bleiben Sache der Kachel."""
        kacheln = {k["id"]: k for k in self.hub.kacheln() if k.get("typ") == "youtube"}
        aus = []
        for kid, k in kacheln.items():
            bilder = [x["eintraege"][0].get("bild") for x in self.hub.youtube_fuer_tv(kid)["kategorien"] if x["eintraege"]]
            if bilder:
                aus.append({"id": kid, "name": k["name"], "bild": next((b for b in bilder if b), ""), "frei": k["frei"], "grund": k["grund"],
                            "kategorien": len(bilder)})
        return aus

    def einzeln(self, pfad, ordner=None, eltern=False):
        """Detailseite: Länge, Alter, Preise, Folgen und was gerade geht (mit Grund, wenn nicht)."""
        pfad, jetzt = hoerbuch.sauberer_pfad(pfad), self.hub.uhr()
        self.aufraeumen(jetzt)
        e, t = self.e(), self.titel_von(pfad)
        if not t or not self.freigegeben(t["pfad"], e):
            raise ValueError("Diesen Film gibt es gerade nicht.")
        nur = None if eltern else self.nur_diese(jetzt, e)
        if nur is not None and t["pfad"] not in nur:
            raise ValueError("Gerade ist Sperrzeit. Die Videothek öffnet danach wieder.")
        if nur is not None:
            self._eng = True                                             # die Seite lädt beim Zurückgehen die kleine Auswahl
        stand, m = self._fortschritt(), self.hub.metadaten.eintrag("filme", t["pfad"]) or {}
        aus = self._titel_tv(t, e, set(self.paket_titel(e)), stand)
        aus.update(beschreibung=m.get("beschreibung") or "", liste=t["pfad"] in {(self.titel_von(p) or {}).get("pfad") for p in self.hub.favoriten(APP)},
                   staffeln=[], folgen=[], ordner="", fehler="", sperrzeit=nur is not None)
        dateien = [t["pfad"]] if VIDEO_ENDUNG.search(t["pfad"]) else []
        meine = [x for x in self.aktive() if x["pfad"] == t["pfad"]]
        gekauft, einzelne = self.gekauft(t["pfad"]), [x for x in meine if x.get("weg") == "folge"]
        if aus["modus"] == "aus" and not gekauft and not einzelne:
            raise ValueError("Diese Serie gibt es gerade nicht.")
        x = next((x for x in meine if x.get("weg") not in ("folge", "ganz")), None)
        if not dateien:
            try:
                l = self._liste(t["pfad"])
                aus["staffeln"] = [{"pfad": o["pfad"], "name": folgennamen.staffel_name(o["name"])} for o in l["ordner"] if not medienscan.EXTRAS.match(o["name"])] \
                    if t["typ"] == "serie" else []
                wahl, _, nr = hoerbuch.sauberer_pfad(ordner or "").partition("/@staffel")
                zuletzt = x["teile"][0]["datei"] if x else self._zuletzt(t["pfad"], stand, einzelne) if t["typ"] == "serie" else ""
                wahl = wahl or zuletzt.rpartition("/")[0]
                if wahl not in [s["pfad"] for s in aus["staffeln"]]:
                    wahl = t["pfad"] if any(l["titel"]) or not aus["staffeln"] else aus["staffeln"][0]["pfad"]
                aus["ordner"], dateien = wahl, self._folgen(wahl)
                mehrere = folgennamen.staffeln(dateien) if t["typ"] == "serie" and not aus["staffeln"] else []
                if mehrere:                                               # 9.0.11: S01 und S02 liegen im selben Ordner
                    aus["staffeln"] = [{"pfad": "%s/@staffel%d" % (wahl, s), "name": "Staffel %d" % s if s else "Sonderfolgen"} for s in mehrere]
                    welche = lambda f: folgennamen.lesen(f)[0] if folgennamen.lesen(f)[0] is not None else 1  # noqa: E731
                    s = int(nr) if nr.isdigit() and int(nr) in mehrere else welche(zuletzt) if zuletzt in dateien else mehrere[0]
                    aus["ordner"], dateien = "%s/@staffel%d" % (wahl, s), [f for f in dateien if welche(f) == s]
            except ValueError as fehler:
                log.warning("Videothek: %s", fehler)
                aus["fehler"] = "Die Filme sind gerade nicht erreichbar. Bitte später noch einmal versuchen."
        if t["typ"] == "film" and dateien:
            aus["datei"] = dateien[0]
            aus["dauer"] = self.laenge(dateien[0], holen=True)
        for f in dateien if t["typ"] == "serie" else dateien[:1]:
            s = stand.get(f) or {}
            nummer = folgennamen.lesen(f)[1] if t["typ"] == "serie" else None
            aus["folgen"].append({"datei": f, "name": self._folge_name(f), "nr": nummer, "s": 0 if s.get("gesehen") else s.get("sekunde", 0),
                                  "dauer": self.laenge(f) or s.get("dauer") or 0, "gesehen": bool(s.get("gesehen"))})
        if aus["modus"] == "archiv":
            ok, grund, _, _ = self.darf(dateien[0] if dateien else t["pfad"], jetzt)
            aus["ansehen"] = {"ok": ok, "grund": grund}
        aus["leihe"] = self._leihe_tv(x, jetzt) if x else None
        if x:
            offen = next((p["datei"] for p in x["teile"] if not p["zu"]), None)
            ok, grund = self.darf(offen, jetzt)[:2] if offen else (False, "")
            if ok:
                try:
                    self._tag_pruefen(x, jetzt)
                except ValueError as fehler:
                    ok, grund = False, str(fehler)
            aus["leihe"].update(weiter=offen, ok=ok, grund=grund)
        elif aus["modus"] == "serie" or (aus["modus"] != "archiv" and (gekauft or einzelne)):
            self._serie_tv(aus, t, e, jetzt, gekauft, einzelne)
        elif aus["modus"] == "paket":
            weg = "" if t["pfad"] in self.paket_titel(e) or not self.im_film_archiv(t["pfad"], e) else "archiv"
            if not weg and self.leih_grund(t["pfad"], "standard", jetzt, e) and self.im_film_archiv(t["pfad"], e):
                weg = "archiv"                                           # die Ausleihen der Woche sind weg: Einzeln geht der Film weiter
            aus["angebote"] = [{"art": a, "weg": weg, "preis": regeln.preis(e, t["pfad"], a == "premium", weg), "grund": self.leih_grund(t["pfad"], a, jetzt, e, weg)}
                               for a in ("standard", "premium") if a == "standard" or e["premium"]["an"]]
            aus["folgen_min"] = e["folgen_min"]
        if not x:
            aus["aktionen"] = [a["id"] for a in self._aktionen_tv(jetzt, e) if t["pfad"] in a["titel"]]
        aus["diamanten"] = self.kasse.stand() if e["diamanten"] else None
        aus["premium_bis"] = getattr(regeln.premium_bis(e, jetzt, self._regeln()), "isoformat", lambda: None)()
        return aus

    def _zuletzt(self, serie, stand, einzelne):
        """Wo es weitergeht: die zuletzt geschaute oder ausgeliehene Folge."""
        if einzelne:
            return einzelne[-1]["teile"][0]["datei"]
        da = [(f.get("zeit") or "", p) for p, f in stand.items() if p.startswith(serie + "/")]
        return max(da)[1] if da else ""

    def _serie_tv(self, aus, t, e, jetzt, gekauft, einzelne):
        """Seite einer Serie mit Preisen: was sie kostet, was davon schon da ist und was heute noch geht."""
        s = regeln.serie(e, t["pfad"])
        self._messen_kurz([f["datei"] for f in aus["folgen"]])
        for f in aus["folgen"]:
            f["dauer"] = self.laenge(f["datei"]) or f["dauer"]
        regel = self._serie_regel(t["pfad"], e) or regeln.SERIE
        aus["modus"], aus["heute"], aus["folgen_heute"], aus["folgen_tag"] = "serie", self._heute_satz(t["pfad"], regel, e, jetzt), self.folgen_heute(t["pfad"], jetzt), regel["tag"]
        aus["regel"] = dict({k: regel[k] for k in ("grenze", "tag", "minuten", "zeit")}, zusammen=self._gruppe(t["pfad"], e)[1])
        aus["kauf"] = self._leihe_tv(gekauft, jetzt) if gekauft else None
        preise = {} if gekauft or not s else {w: {"preis": self._ganz_preis(e, t["pfad"]) if w == "ganz" else regeln.preis(e, t["pfad"], weg=w), "grund": self.leih_grund(t["pfad"], "standard", jetzt, e, w)}
                                               for w in ("folge", "ganz") if s[w] is not None}
        if s and "folge" in preise and s["preis_art"] == "laenge" and e["diamanten"]:
            for f in aus["folgen"]:
                f["preis"] = regeln.preis(e, t["pfad"], weg="folge", dauer=self.folge_dauer(f["datei"], t["pfad"]))
        aus["preise"] = preise
        da = {x["teile"][0]["datei"]: x for x in einzelne}
        for f in aus["folgen"]:
            x = da.get(f["datei"])
            if x:
                teil = x["teile"][0]
                f.update(leihe={"id": x["id"], "zustand": x["zustand"], "preis": x["preis"], "rest_s": self._leihe_tv(x, jetzt)["rest_s"]}, s=teil["s"], gesehen=False,
                         dauer=teil["dauer"] or f["dauer"])
            if x or gekauft:
                ok, grund = self.darf(f["datei"], jetzt)[:2]
                grund = grund if not ok else self._folge_grund(f["datei"], jetzt, e)
            else:
                grund = (preise.get("folge") or preise.get("ganz") or {"grund": "Diese Serie gibt es gerade nicht."})["grund"] or self._folge_grund(f["datei"], jetzt, e)
            f["grund"] = grund

    def _messen_kurz(self, dateien):
        """Fehlende Längen der gezeigten Staffel nachholen, aber die Seite nicht länger als etwa drei Sekunden aufhalten."""
        ende, neu = time.monotonic() + 3, 0
        for f in dateien:
            if self.laengen().get(f) or f in self._messung["ohne"]:
                continue
            if time.monotonic() > ende:
                break
            if self.laenge(f, holen=True, sichern=False) is None:
                self._messung["ohne"].add(f)
            neu += 1
        if neu:
            self._laengen_sichern()

    def _heute_satz(self, serie, regel, e, jetzt):
        """{"geht", "text"}: was von dieser Serie heute noch geht."""
        folgen, sekunden, gesamt = self._serie_rest(serie, regel, e, jetzt)
        gruppe, name = self._gruppe(serie, e)
        schon, woher = self.serie_heute(gruppe, jetzt, "", e)[0], "aus „%s“" % name if name else "von dieser Serie"
        alle = ", alle Serien %s zusammen" % woher if name else ""
        wort = lambda n: "%d %s" % (n, "Folge" if n == 1 else "Folgen")                       # noqa: E731
        if gesamt is not None and gesamt < 120:
            return {"geht": False, "text": "Für heute hast du genug Serien gesehen. Morgen geht es weiter."}
        if self._zeit_grund(regel, jetzt):
            return {"geht": False, "text": self._zeit_grund(regel, jetzt)}
        kosten = self._zeit_satz(regel, jetzt)
        if folgen is not None:
            if folgen <= 0:
                return {"geht": False, "text": "Für heute sind alle Folgen gesehen. Morgen geht es weiter."}
            text = "Heute %s noch %s%s." % ("geht" if folgen == 1 else "gehen", wort(folgen), alle) if schon else \
                "Am Tag %s %s%s. %s" % ("geht" if regel["tag"] == 1 else "gehen", wort(regel["tag"]), alle, kosten)
        elif regel["grenze"] == "keine":
            text = kosten
        elif sekunden is not None and sekunden < 120:
            return {"geht": False, "text": "Für heute hast du %s genug gesehen. Morgen geht es weiter." % woher}
        else:
            text = "Heute noch %d Minuten %s." % (sekunden // 60, woher) if schon and sekunden is not None else \
                "Am Tag gehen %d Minuten %s. %s" % (regel["minuten"], woher, kosten)
        if schon and regel["zeit"] != "frei" and regel["grenze"] != "keine":
            text += " " + kosten
        if gesamt is not None and (sekunden is None or gesamt < sekunden):
            text += " Für alle Serien zusammen sind es noch %d Minuten." % (gesamt // 60)
        return {"geht": True, "text": text}

    # ------------------------------------------------------------ Für die Eltern
    def _serien_fuer_eltern(self, e):
        """Je Serie: Folgen, Staffeln, Längen (Minuten) und was sie nach den Regeln kostet. ``werte``: gültig, ``eigen``: selbst gesetzt."""
        aus = {}
        for p, t in self.titel().items():
            if t["typ"] != "serie":
                continue
            l, w = self.serie_laengen(p), regeln._serie_werte(e["serien"], p)
            x = {"folgen": t.get("folgen") or len(l), "staffeln": t.get("staffeln") or 0, "gemessen": len(l), "werte": w, "eigen": e["serien"].get(p) or {},
                 "zusammen": regeln.grenz_gruppe(e, p) != p}
            if l:
                preise = [regeln.folge_preis(w, s) or 0 for s in l]
                x.update(min=regeln.minuten(l[0]), max=regeln.minuten(l[-1]), mitte=regeln.minuten(l[len(l) // 2]), preis_min=min(preise), preis_max=max(preise))
            elif w["folge"] is not None:
                p1 = regeln.folge_preis(w, None)
                x.update(preis_min=p1, preis_max=p1)
            x.update(alle=regeln.alle_folgen_preis(w, l, x["folgen"]), ganz=regeln.ganz_preis(w, l, x["folgen"]))
            aus[p] = x
        return aus

    def _ordner_fuer_eltern(self):
        kat = self.hub.metadaten.daten["katalog"].get("filme") or {}
        namen = {k["pfad"]: k for k in kat.get("kategorien") or []}
        aus = []
        for o in archiv_mod.serien_ordner(self.hub.einstellungen.get("serien_ordner"))["liste"]:
            kopf = "@" + o["id"]
            aus.append(dict(o, pfad=kopf, gelesen=kopf in namen, lose=(namen.get(kopf) or {}).get("lose", 0), nicht_lesbar=kopf in (kat.get("nicht_lesbar") or []),
                            serien=sum(1 for t in self.titel().values() if archiv_mod.oberster(t["pfad"]) == kopf)))
        return aus

    def ordner_aendern(self, angaben):
        """Eltern: Serien-Ordner anlegen {"name", "link"}, ändern {"id", …} oder entfernen {"id", "loeschen": true}."""
        if not isinstance(angaben, dict) or set(angaben) - {"id", "name", "link", "tmdb", "sammlung", "loeschen"}:
            raise ValueError("Serien-Ordner: ungültige Angaben.")
        e = copy.deepcopy(archiv_mod.serien_ordner(self.hub.einstellungen.get("serien_ordner")))
        oid, neu = angaben.get("id"), {k: v for k, v in angaben.items() if k not in ("id", "loeschen")}
        for k in ("name", "link"):
            if isinstance(neu.get(k), str):
                neu[k] = " ".join(neu[k].split())
        o = next((x for x in e["liste"] if x["id"] == oid), None)
        if oid is not None and o is None:
            raise ValueError("Diesen Serien-Ordner gibt es nicht mehr.")
        vorher = dict(o or {})
        if angaben.get("loeschen"):
            if o is None:
                raise ValueError("Diesen Serien-Ordner gibt es nicht mehr.")
            e["liste"].remove(o)
        elif o is None:
            e["nr"] += 1                                                 # Nummern gibt es nie zweimal: Preise und Käufe hängen am Pfad
            o = {"id": "s%d" % e["nr"], "name": "", "link": "", "tmdb": True, "sammlung": [], **neu}
            e["liste"].append(o)
        else:
            o.update(neu)
        archiv_mod.pruefe_serien_ordner(e, hoerbuch.pruefe_freigabe)
        doppelt = [x for x in e["liste"] if x is not o and not angaben.get("loeschen") and x["link"].rstrip("/") == o["link"].rstrip("/")]
        if doppelt:
            raise ValueError("Diesen Link gibt es schon bei „%s“." % doppelt[0]["name"])
        if not angaben.get("loeschen") and o["link"] != vorher.get("link"):
            try:
                hoerbuch.liste(o["link"], "", oeffne=self.oeffne, endungen=hoerbuch.VIDEO)                     # stimmt der Link?
            except ValueError:
                raise ValueError("Unter diesem Link antwortet gerade kein Ordner. Bitte den Freigabelink prüfen (Teilen, unbefristet, ohne Passwort).") from None
        self.hub.einstellungen_aendern({"serien_ordner": e})
        kopf = "@" + (oid or o["id"])
        if oid is None:                                                  # Startwerte, die bei verschieden langen Folgen fair sind; angeboten wird noch nichts
            eigen = copy.deepcopy(self.hub.einstellungen.get("videothek") or {})
            eigen.setdefault("serien", {})[kopf] = dict(regeln.SERIE_NEU)
            self.hub.einstellungen_aendern({"videothek": eigen})
        if angaben.get("loeschen"):
            eigen = copy.deepcopy(self.hub.einstellungen.get("videothek") or {})
            eigen["serien"] = {p: w for p, w in (eigen.get("serien") or {}).items() if archiv_mod.oberster(p) != kopf}
            self.hub.einstellungen_aendern({"videothek": eigen})
            self.aufraeumen(self.hub.uhr())                              # Ausgeliehenes und Gekauftes daraus: Diamanten zurück
        elif vorher.get("tmdb") and o["tmdb"] is False:                  # falsche Titel und Bilder wieder weg
            md = self.hub.metadaten
            for p in [p for p, m in md.daten["filme"].items() if p.startswith(kopf + "/") and not m.get("von_hand") and not m.get("cover_eigen")]:
                md.loeschen("filme", p)
        if set(angaben) - {"id", "name"}:
            self.neu_scannen()
        elif oid:                                                        # nur umbenannt: Der Name steht auch im Katalog
            for k in (self.hub.metadaten.daten["katalog"].get("filme") or {}).get("kategorien") or []:
                if k["pfad"] == kopf:
                    k["name"] = o["name"]
            self.hub.metadaten.speichern()
        return self.fuer_eltern()

    def fuer_eltern(self):
        jetzt = self.hub.uhr()
        self.scannen()
        self.wochenwechsel(jetzt)
        e = self.e()
        namen = self.hub.medienarchiv.katalog_fuer_tv("video")["kategorien"]
        roh = self.hub.einstellungen.get("videothek") or {}
        kat, heute = self.hub.metadaten.daten["katalog"].get("filme") or {}, regeln.videotag(jetzt).isoformat()
        aktionen = [dict(a, stand="ausgeliehen" if self._aktion_leihen(a["id"]) else "vorbei" if a["bis"] < heute else "kommt" if a["von"] > heute else "läuft",
                         namen=[self.name(t) for t in a["titel"]]) for a in self.d["aktionen"]]
        return {"aktionen": sorted(aktionen, key=lambda a: a["von"]), "symbole": list(regeln.AKTION_SYMBOLE), "heute": heute,
                "nicht_frei": len([p for p in kat.get("neu") or [] if p not in self.freigaben()]), "unvollstaendig": bool(kat.get("unvollstaendig")),
                "einstellungen": e, "eigene": roh, "stufe": self.stufe(), "alter_auswahl": list(regeln.ALTER), "scan": self._scan["laeuft"],
                "ordner": bool(self._link()), "paket_an": regeln.hat_paket(e), "paket": self.d["paket"], "vorschlag": self.d["vorschlag"],
                "wechsel": regeln.naechste_woche(e, jetzt).isoformat(), "woche_zahl": self.woche_zahl(e, jetzt), "umstieg": self.d["umstieg"] == "offen",
                "kategorien": [{"pfad": p, "name": k["name"], "symbol": k["symbol"]} for p, k in namen.items()],
                "titel": sorted(({"pfad": t["pfad"], "name": self.name(t["pfad"]), "typ": t["typ"], "gruppe": t.get("gruppe") or "",
                                  "modus": regeln.modus(e, t["pfad"], t["typ"]), "zu_alt": self.freigegeben(t["pfad"], e) is False or self.zu_alt(t["pfad"], e), "alter": regeln.wert_fuer(e, t["pfad"], "alter"),
                                  "fsk": (self.hub.metadaten.eintrag("filme", t["pfad"]) or {}).get("fsk")}
                                 for t in self.titel().values()), key=lambda t: t["name"].lower()),
                "film_archiv": self._film_archiv_zahlen(e), "serie_vorgabe": regeln.SERIE, "serien": self._serien_fuer_eltern(e), "serien_ordner": self._ordner_fuer_eltern(),
                "vorgaben": {o: regeln._serie_werte(e["serien"], o) for o in self.freigaben() if archiv_mod.ist_serien_ordner(o)}, "misst": self._messung["laeuft"],
                "gelesen_am": kat.get("zeit") if str(kat.get("zeit") or "") > "2001" else None,
                "leihen": [self._leihe_tv(x, jetzt) for x in self.aktive()]}

    def _film_archiv_zahlen(self, e):
        """Wie viele Filme im Film-Archiv stehen (oder stünden) und wie viele TMDB für zu alt hält."""
        an = dict(e, film_archiv=dict(e["film_archiv"], an=True))
        filme = [p for p, t in self.titel().items() if regeln.im_film_archiv(an, p, t["typ"]) and self.freigegeben(p, e)]
        alt = sum(1 for p in filme if self.zu_alt(p, e))
        return {"filme": len(filme) - alt, "zu_alt": alt}

    def einstellen(self, angaben):
        """Einzelne Felder ändern. ``titel``: nur die genannten Pfade; ein Wert None löscht die Angabe wieder."""
        if not isinstance(angaben, dict) or not angaben:
            raise ValueError("Videothek: keine Angaben.")
        with self.lock:
            neu = copy.deepcopy(self.hub.einstellungen.get("videothek") or {})
            for k, v in angaben.items():
                if k == "serien":                                        # nur die genannten; None entfernt eine Serie ganz
                    if not isinstance(v, dict) or any(t is not None and not isinstance(t, dict) for t in v.values()):
                        raise ValueError("Videothek: ungültige Angaben.")
                    alle = neu.setdefault("serien", {})
                    for pfad, t in v.items():
                        if t is None:
                            alle.pop(pfad, None)
                            continue
                        im_ordner = archiv_mod.ist_serien_ordner(str(pfad)) and archiv_mod.oberster(pfad) in self.freigaben()
                        if pfad not in alle and (self.titel().get(pfad) or {}).get("typ") != "serie" and not (im_ordner and "/" not in pfad):
                            raise ValueError("„%s“ ist keine freigegebene Serie." % str(pfad)[:80])
                        if t.get("wie_ordner"):                          # eigene Preise und Grenzen weg, das Angebot bleibt
                            alle[pfad] = {k: w for k, w in (alle.get(pfad) or {}).items() if k == "an"}
                            continue
                        alle[pfad] = dict(alle.get(pfad) or ({} if im_ordner else regeln.SERIE), **t)
                elif k == "titel":
                    if not isinstance(v, dict) or any(not isinstance(t, dict) for t in v.values()):
                        raise ValueError("Videothek: ungültige Angaben.")
                    alle = neu.setdefault("titel", {})
                    for pfad, t in v.items():
                        alle[pfad] = {f: w for f, w in dict(alle.get(pfad) or {}, **t).items() if w is not None}
                        if not alle[pfad]:
                            del alle[pfad]
                elif k in ("vorgabe", "premium", "paket", "archiv_min", "film_archiv") and isinstance(v, dict):
                    neu[k] = dict(neu.get(k) or (regeln.VORGABE[k] if k == "archiv_min" else {}), **v)
                elif v is None and k in ("archiv", "alter"):
                    neu.pop(k, None)
                else:
                    neu[k] = v
            self.hub.einstellungen_aendern({"videothek": neu})
            self.aufraeumen(self.hub.uhr())
        return self.fuer_eltern()

    def umstieg_gelesen(self):
        with self.lock:
            self.d["umstieg"] = "ok"
            self.speichern()

    def woche(self, zurueck=0):
        """Wochenübersicht (Montag bis Sonntag): je Tag Titel und Minuten, dazu Ausleihen, Diamanten und andere Video-Kacheln."""
        jetzt = self.hub.uhr()
        zurueck = max(0, min(int(zurueck), 9))
        heute = regeln.videotag(jetzt)
        montag = heute - timedelta(days=heute.weekday() + 7 * zurueck)
        apps = {a["id"]: a["name"] for a in self.hub.katalog if a.get("typ") in ("youtube", "video") or a["id"] == "plex"}
        tage, summe, arten = [], 0, {}
        for n in range(7):
            tag = (montag + timedelta(days=n)).isoformat()
            zeilen = {}
            for x in (self.d["tage"].get(tag) or {}).values():
                z = zeilen.setdefault((x["titel"], x["art"]), {"name": self.name(x["titel"]), "art": x["art"], "s": 0, "teile": 0})
                z["s"] += x["s"]
                z["teile"] += 1
            for aid, stunden in (self.hub.nutzung.daten.get(tag) or {}).items():
                if aid in apps:
                    zeilen[aid] = {"name": apps[aid], "art": "andere", "s": sum(v[0] for v in stunden.values()), "teile": 1}
            liste = [{"name": z["name"], "art": z["art"], "min": regeln.minuten(z["s"]), "teile": z["teile"]}
                     for z in sorted(zeilen.values(), key=lambda z: -z["s"]) if z["s"] >= 30]
            minuten = sum(z["min"] for z in liste)
            for z in liste:
                arten[z["art"]] = arten.get(z["art"], 0) + z["min"]
            summe += minuten
            tage.append({"tag": tag, "min": minuten, "titel": liste})
        von, bis = montag.isoformat(), (montag + timedelta(days=7)).isoformat()
        leihen = [{"name": x["name"], "art": x["art"], "preis": x["preis"], "zustand": x["zustand"], "zeit": x["zeit"], "weg": x.get("weg", "")}
                  for x in self.d["leihen"] if von <= x["zeit"][:10] < bis]
        return {"von": von, "tage": tage, "min": summe, "arten": arten, "leihen": leihen, "zurueck": zurueck,
                "diamanten": sum(x["preis"] for x in leihen if x["zustand"] not in ("zurueck", "fehlt"))}
