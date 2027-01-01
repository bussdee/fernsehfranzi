"""Medien-Archiv: Filme/Musik-Ordner, Metadaten (TMDB), Hörbücher, Playlisten.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import copy
import logging
import threading
from . import archiv as archiv_mod
from . import daten
from . import hoerbuch
from . import medienscan
from . import metadaten as metadaten_mod

log = logging.getLogger("fernsehfranzi.hub")


class Medienarchiv:
    def __init__(self, hub):
        self.hub = hub
        self._zusatz = {"laeuft": False, "ab": 0}
        self._stile = {"laeuft": False, "ab": 0}
        self._hoerscan = {"laeuft": False, "ab": 0}
        self._quellen = {}

    # ------------------------------------------------------------ 6.9.41: Archiv-Ordner (Filme, Musik)
    def archiv(self):
        return archiv_mod.mit_serien(archiv_mod.einstellungen(self.hub.einstellungen.get("archiv")), self.hub.einstellungen.get("serien_ordner"))

    def metadaten_stand(self):
        m = self.hub.metadaten.daten
        return dict(self.hub._meta_stand, musik=len(m["musik"]), filme=len(m["filme"]))

    def metadaten_holen(self, art, neu=False):
        """Im Hintergrund für alle freigegebenen Einträge Infos holen (Musik: je Album, Filme: je Eintrag)."""
        if art not in ("musik", "video"):
            raise ValueError("Unbekannte Art.")
        if self.hub._meta_stand.get("laeuft"):
            raise ValueError("Es werden gerade schon Infos geholt.")
        if art == "video" and not metadaten_mod.SCHLUESSEL.fullmatch(self.hub.tmdb_schluessel()):
            raise ValueError("Für Filme bitte zuerst den TMDB-Schlüssel eintragen.")
        a = self.hub.archiv()[art]
        if not a["ordner"]:
            raise ValueError("Es ist noch kein Ordner eingetragen.")
        self.hub._meta_stand = {"laeuft": True, "art": art, "fertig": 0, "gesamt": 0, "gefunden": 0, "fehler": ""}

        def arbeit():
            md, stand = self.hub.metadaten, self.hub._meta_stand
            try:
                aufgaben = [x for x in self._scan_aufgaben(art, a) if md.offen(x[0], x[1], neu)]       # Wahl von Hand bleibt
                stand["gesamt"] = len(aufgaben)
                md.sammeln(True)
                pannen = 0
                for wohin, pfad, werte in aufgaben:
                    try:
                        e = md.film_holen(pfad, werte[0], self.hub.tmdb_schluessel(), werte[1]) if wohin == "filme" else md.musik_holen(pfad, *werte)
                        pannen = 0
                        if e:
                            stand["gefunden"] += 1
                    except metadaten_mod.MetadatenFehler as f:
                        stand["fehler"], pannen = str(f), pannen + 1
                        if pannen >= 10:                      # kein Internet: nicht hunderte Male warten, der nächste Knopfdruck macht weiter
                            break
                    stand["fertig"] += 1
            except Exception as f:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                log.exception("Metadaten")
                self.hub._meta_stand["fehler"] = str(f)[:120]
            finally:
                try:
                    md.sammeln(False)
                except OSError as f:
                    log.error("Metadaten nicht gespeichert: %s", f)
                self.hub._cover_cache.clear()
                self.hub._meta_stand["laeuft"] = False
                log.info("Metadaten %s: %s", art, self.hub._meta_stand)
        threading.Thread(target=arbeit, daemon=True, name="metadaten").start()
        return self.hub.metadaten_stand()

    # 8.0.45: Film-Infos von Hand suchen und wählen (wie bei Plex „Passenden Titel suchen“)
    def metadaten_filme_liste(self):
        """Freigegebene Filme/Serien mit Stand: hat Cover? Titel aus TMDB? (für die Liste im Elternbereich)"""
        aus = []
        weg = set((self.hub.metadaten.daten["katalog"].get("filme") or {}).get("weg") or [])
        for pfad in sorted(p for p in set(self.hub.archiv()["video"]["freigaben"]) - weg if not archiv_mod.ist_serien_ordner(p)):
            e = self.hub.metadaten.eintrag("filme", pfad) or {}
            aus.append({"pfad": pfad, "name": pfad.split("/")[-1], "suche": metadaten_mod.sauberer_name(pfad.split("/")[-1]),
                        "titel": e.get("titel"), "jahr": e.get("jahr"), "cover": bool(e.get("cover")), "von_hand": bool(e.get("von_hand"))})
        return aus

    def metadaten_suche(self, text):
        return self.hub.metadaten.film_suchen(text, self.hub.tmdb_schluessel())

    def metadaten_waehlen(self, pfad, tmdb_id, art):
        if pfad not in self.hub.archiv()["video"]["freigaben"]:
            raise ValueError("Dieser Film ist nicht freigegeben.")
        e = self.hub.metadaten.film_waehlen(pfad, tmdb_id, art, self.hub.tmdb_schluessel())
        log.info("Film-Infos von Hand: %s -> %s", pfad, e.get("titel"))
        return {k: v for k, v in e.items() if k in ("titel", "jahr", "cover")}

    def _scan_aufgaben(self, art, a):
        """Neu: Ordner werden bis in die Tiefe angesehen (medienscan.py). Kategorie-Ordner („Disney“, „Weihnachten“) werden
        nicht mehr selbst gesucht, sondern jeder Film/jede Serie darin einzeln. Das Ergebnis bleibt als Katalog für den
        Elternbereich und den Fernseher (Kategorien als Reihen) gespeichert."""
        endungen = archiv_mod.ARTEN[art]["endungen"]
        def liste(pfad):
            return hoerbuch.liste(a["ordner"], pfad, endungen=endungen)
        if art == "video":
            scan = medienscan.filme_scannen(liste, a["freigaben"], a.get("serien") or ())
            kat = {k["pfad"] for k in scan["kategorien"]}
            for pfad in [p for p, e in self.hub.metadaten.daten["filme"].items() if p in kat and not e.get("von_hand")]:
                self.hub.metadaten.loeschen("filme", pfad)          # alter, falscher Eintrag für einen Kategorie-Ordner
            aufgaben = [("filme", e["pfad"], (e["name"], e["typ"])) for e in scan["eintraege"] if not self.ohne_tmdb(e["pfad"], a)]
        else:
            scan = medienscan.musik_scannen(liste, a["freigaben"])
            aufgaben = [("musik", e["pfad"], (e["kuenstler"], e["name"], e["tiefe"] <= 2)) for e in scan["eintraege"]]
        self._katalog_merken("filme" if art == "video" else "musik", scan)
        if scan["fehler"]:
            self.hub._meta_stand["fehler"] = "Nicht lesbar: " + scan["fehler"][0][:100]
        return aufgaben

    # ------------------------------------------------------------ 9.1.1: Hörbücher für den Shop einlesen
    HOERSCAN_S = 24 * 3600

    def hoerbuecher_liest(self):
        return bool(self._hoerscan["laeuft"])

    def hoerbuecher_scannen(self, neu=False, warten=False):
        """Welche Hörbücher gibt es? Im Hintergrund, höchstens einmal am Tag oder auf Knopfdruck. Holt nichts aus dem Internet."""
        app = self.hub.app("gute-nacht") or {}
        link, z = app.get("start") or "", self._hoerscan
        kat = self.hub.metadaten.daten["katalog"].get("hoerbuch") or {}
        frisch = kat.get("link") == link and self.hub.monoton() < z["ab"]
        if not link or z["laeuft"] or frisch and not neu:
            return z["laeuft"]
        z["laeuft"] = True

        def arbeit():
            try:
                scan = medienscan.hoerbuecher_scannen(lambda p: hoerbuch.liste(link, p))
                if scan["eintraege"]:
                    self._katalog_merken("hoerbuch", scan)
                    self.hub.metadaten.daten["katalog"]["hoerbuch"]["link"] = link
                    self.hub.metadaten.speichern()
                z["ab"] = self.hub.monoton() + self.HOERSCAN_S
                log.info("Hörbücher eingelesen: %d.", len(scan["eintraege"]))
            except Exception as f:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                z["ab"] = self.hub.monoton() + 600
                log.warning("Hörbücher nicht eingelesen: %s", f)
            finally:
                z["laeuft"] = False
        t = threading.Thread(target=arbeit, daemon=True, name="hoerbuecher")
        t.start()
        if warten:
            t.join(60)
        return z["laeuft"]

    def quellen_namen(self, url):
        """Wie die freigegebenen Ordner auf dem Server heißen („Musik (Kinder)“) - verständlicher als „Ordner 2“. Eine Stunde gemerkt."""
        aus = []
        for nr, link in enumerate(hoerbuch.links(url), 1):
            alt = self._quellen.get(link)
            if not alt or self.hub.monoton() > alt[1]:
                alt = self._quellen[link] = (hoerbuch.ordner_name(link), self.hub.monoton() + 3600)
            aus.append(alt[0] or "Ordner %d" % nr)
        return aus

    def ohne_tmdb(self, pfad, a=None):
        """Serien-Ordner, bei denen die Eltern TMDB ausgeschaltet haben (z. B. YouTube-Serien: dort gäbe es nur falsche Treffer)."""
        return archiv_mod.ist_serien_ordner(pfad) and archiv_mod.oberster(pfad) in {
            "@" + o["id"] for o in (a or self.hub.archiv()["video"]).get("serien") or [] if not o["tmdb"]}

    def _katalog_merken(self, art, scan):
        """Ergebnis des Scans übernehmen. Nicht lesbare Ordner behalten ihren alten Stand; ist ein Film nur in einen anderen Ordner
        gezogen, ziehen Infos, Cover, Alter, Preis, Wochenpaket, Merkliste und die Stelle beim Weiterschauen mit."""
        with self.hub.lock:
            md = self.hub.metadaten
            alt = md.daten["katalog"].get(art) or {}
            medienscan.alten_stand_uebernehmen(scan, alt)
            bekannt = {x["pfad"]: x for x in alt.get("eintraege") or []}
            for p in scan.get("weg") or []:
                bekannt.setdefault(p, {"pfad": p})
            wege = medienscan.umgezogen(bekannt.values(), scan["eintraege"])
            da = {x["pfad"] for x in scan["eintraege"]}
            von = {n: a for a, n in wege.items()}
            for x in scan["eintraege"]:                                     # 9.0.11: „Neu dazugekommen“ - beim allerersten Einlesen ist nichts neu
                vorher = bekannt.get(x["pfad"]) or bekannt.get(von.get(x["pfad"]))
                seit = vorher.get("seit") if vorher else self.hub.uhr().date().isoformat() if alt.get("eintraege") else None
                if seit:
                    x["seit"] = seit
            umzug = {a: wege.get(n, n) for a, n in (alt.get("umzug") or {}).items() if a not in da}      # gilt für alle Personen (videothek.umziehen)
            if wege:
                log.info("Umsortiert (%s): %d Einträge ziehen mit.", art, len(wege))
                md.umziehen(art, wege)
                umzug.update(wege)
            md.daten["katalog"][art] = {"eintraege": scan["eintraege"], "kategorien": scan["kategorien"], "weg": scan.get("weg") or [],
                                        "umzug": dict(list(umzug.items())[-2000:]), "neu": scan.get("neu") or [], "unvollstaendig": bool(scan.get("unvollstaendig")),
                                        "nicht_lesbar": (scan.get("nicht_lesbar") or [])[:20], "zeit": self.hub.uhr().isoformat(timespec="seconds")}
            md.speichern()

    def film_infos_ergaenzen(self):
        """Nach dem Scan der Videothek: neue und noch nie genau geprüfte Filme bekommen Infos und Cover von selbst (nur mit TMDB-Schlüssel)."""
        if self.hub._meta_stand.get("laeuft") or not metadaten_mod.SCHLUESSEL.fullmatch(self.hub.tmdb_schluessel() or ""):
            return False
        kat = self.hub.metadaten.daten["katalog"].get("filme") or {}
        a = self.hub.archiv()["video"]
        if not any(self.hub.metadaten.offen("filme", x["pfad"]) for x in kat.get("eintraege") or [] if not self.ohne_tmdb(x["pfad"], a)):
            return False
        self.metadaten_holen("video")
        return True

    def film_zusatz_ergaenzen(self):
        """9.0.11: Themen und Szenenbilder für die Startseite der Videothek nach und nach nachholen (nur mit TMDB-Schlüssel). Läuft ein Film, wartet es."""
        h, z = self.hub, self._zusatz
        if z["laeuft"] or h.monoton() < z["ab"] or h._meta_stand.get("laeuft") or not metadaten_mod.SCHLUESSEL.fullmatch(h.tmdb_schluessel() or ""):
            return False
        offen = [p for p in h.videothek.titel() if h.metadaten.zusatz_offen(p) and not self.ohne_tmdb(p)]
        if not offen:
            return False
        z["laeuft"] = True

        def arbeit():
            pannen = fertig = 0
            try:
                for p in offen:
                    if h.videothek._lauf or h._meta_stand.get("laeuft") or pannen >= 3:
                        break
                    if not h.metadaten.zusatz_offen(p):
                        continue
                    try:
                        h.metadaten.zusatz_holen(p, h.tmdb_schluessel(), h.videothek.hoechste_folgen(p))
                        fertig, pannen = fertig + 1, 0
                    except metadaten_mod.MetadatenFehler:
                        pannen += 1
                    h.metadaten.schlaf(.3)                                  # der Pi 3 soll nebenher flüssig bleiben
            except Exception:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                log.exception("Themen der Filme")
            finally:
                z["ab"] = h.monoton() + (3600 if pannen else 60)
                z["laeuft"] = False
                log.info("Themen und Szenenbilder: %d von %d Titeln ergänzt.", fertig, len(offen))
        threading.Thread(target=arbeit, daemon=True, name="filmthemen").start()
        return True

    def musik_stile_ergaenzen(self):
        """9.1.1: Stile für die Kategorien im Musik-Shop nach und nach nachholen (einmal je Album, höchstens eine Anfrage je Sekunde)."""
        h, z = self.hub, self._stile
        if z["laeuft"] or h.monoton() < z["ab"] or h._meta_stand.get("laeuft"):
            return False
        offen = [x["pfad"] for x in (h.metadaten.daten["katalog"].get("musik") or {}).get("eintraege") or [] if h.metadaten.stile_offen(x["pfad"])]
        if not offen:
            z["ab"] = h.monoton() + 600
            return False
        z["laeuft"] = True

        def arbeit():
            pannen = fertig = 0
            md = h.metadaten
            try:
                md.sammeln(True)
                for p in offen:
                    if h._meta_stand.get("laeuft") or pannen >= 3:
                        break
                    if md.stile_offen(p):
                        try:
                            md.stile_holen(p)
                            fertig, pannen = fertig + 1, 0
                        except metadaten_mod.MetadatenFehler:
                            pannen += 1
            except Exception:   # noqa: BLE001 - Hintergrund-Arbeit darf nie den Server stören
                log.exception("Kategorien der Musik")
            finally:
                if not h._meta_stand.get("laeuft"):                         # „Infos holen“ schreibt selbst zu Ende
                    md.sammeln(False)
                z["ab"] = h.monoton() + (3600 if pannen else 60)
                z["laeuft"] = False
                log.info("Musik-Kategorien: %d von %d Alben ergänzt.", fertig, len(offen))
        threading.Thread(target=arbeit, daemon=True, name="musikstile").start()
        return True

    def _film_aufgaben(self, ordner, oben, name):
        """8.0.49 (für ältere Aufrufer): Aufgaben für einen einzelnen freigegebenen Eintrag - jetzt über medienscan."""
        if metadaten_mod.VIDEO_ENDUNG.search(oben):
            return [("filme", oben, (name, "film"))]
        scan = medienscan.filme_scannen(lambda p: hoerbuch.liste(ordner, p, endungen=archiv_mod.ARTEN["video"]["endungen"]), [oben])
        for k in scan["kategorien"]:
            alt = self.hub.metadaten.eintrag("filme", k["pfad"])
            if alt and not alt.get("von_hand"):
                self.hub.metadaten.loeschen("filme", k["pfad"])
        return [("filme", e["pfad"], (e["name"], e["typ"])) for e in scan["eintraege"]]

    # ------------------------------------------------------------ Neu: Medien prüfen und ausbessern (Elternbereich)
    def _medien_art(self, art):
        art = {"video": "filme", "filme": "filme", "musik": "musik"}.get(str(art or ""))
        if not art:
            raise ValueError("Unbekannte Art.")
        return art

    def _medien_pfad(self, art, pfad):
        pfad = hoerbuch.sauberer_pfad(pfad)
        frei = self.hub.archiv()["video" if art == "filme" else "musik"]["freigaben"]
        if not pfad or archiv_mod.oberster(pfad) not in frei:
            raise ValueError("Das ist nicht freigegeben.")
        return pfad

    def medien_liste(self, art):
        """Für die Eltern: alle gefundenen Filme/Serien bzw. Alben mit Kategorie, Titel, Jahr, Cover, Treffer-Sicherheit."""
        art = self._medien_art(art)
        md = self.hub.metadaten.daten
        frei = self.hub.archiv()["video" if art == "filme" else "musik"]["freigaben"]
        kat = md["katalog"].get(art) or {}
        eintraege = [e for e in kat.get("eintraege") or [] if archiv_mod.oberster(e["pfad"]) in frei]
        if not kat:                         # noch nie mit dem neuen Scanner gesucht: wenigstens die Freigaben
            eintraege = [{"pfad": p, "name": p.split("/")[-1], "typ": "film" if art == "filme" else "album", "gruppe": ""} for p in sorted(frei)]
        namen = md["kategorien"].get(art) or {}
        aus = []
        for x in eintraege:
            e = md[art].get(x["pfad"]) or {}
            aus.append({"pfad": x["pfad"], "name": x["name"], "typ": x.get("typ"), "gruppe": x.get("gruppe") or "",
                        "suche": x.get("suche") or (((x.get("kuenstler") + " – ") if x.get("kuenstler") else "") + metadaten_mod.sauberer_name(x["name"])),
                        "titel": e.get("titel"), "jahr": e.get("jahr"), "kuenstler": e.get("kuenstler"),
                        "cover": bool(e.get("cover") and self.hub.metadaten.bild_pfad(e.get("cover"))),
                        "cover_eigen": bool(e.get("cover_eigen")), "kein_cover": bool(e.get("kein_cover")),
                        "von_hand": bool(e.get("von_hand")), "gefunden": bool(e.get("quelle") in ("tmdb", "musicbrainz")),
                        "fsk": e.get("fsk"), "sicherheit": e.get("sicherheit"), "alternativen": e.get("alternativen") or []})
        kategorien = [dict(k, **{f: (namen.get(k["pfad"]) or {}).get(f, "") for f in ("anzeige", "symbol")},
                           anzahl=sum(1 for x in aus if x["gruppe"] == k["pfad"]))
                      for k in kat.get("kategorien") or [] if archiv_mod.oberster(k["pfad"]) in frei]
        return {"eintraege": aus, "kategorien": kategorien, "zeit": kat.get("zeit"), "unsicher_ab": medienscan.UNSICHER,
                "neu": [p for p in kat.get("neu") or [] if p not in frei], "unvollstaendig": bool(kat.get("unvollstaendig")),
                "nicht_lesbar": kat.get("nicht_lesbar") or []}

    def medien_suchen(self, art, text):
        art = self._medien_art(art)
        if art == "musik":
            return self.hub.metadaten.musik_suchen(text)
        return self.hub.metadaten.film_suchen(text, self.hub.tmdb_schluessel())

    def medien_waehlen(self, art, pfad, treffer_id, typ=""):
        art = self._medien_art(art)
        pfad = self._medien_pfad(art, pfad)
        if art == "musik":
            e = self.hub.metadaten.musik_waehlen(pfad, treffer_id)
        else:
            e = self.hub.metadaten.film_waehlen(pfad, treffer_id, typ, self.hub.tmdb_schluessel())
        log.info("Medien von Hand: %s %s -> %s", art, pfad, e.get("titel"))
        return {k: v for k, v in e.items() if k in ("titel", "jahr", "kuenstler")}

    def medien_cover(self, art, pfad, roh):
        art = self._medien_art(art)
        pfad = self._medien_pfad(art, pfad)
        self.hub.metadaten.cover_setzen(art, pfad, roh, metadaten_mod.sauberer_name(pfad.split("/")[-1]))
        self.hub._cover_cache.clear()
        log.info("Eigenes Cover: %s %s", art, pfad)
        return {"cover": True}

    def medien_ohne_cover(self, art, pfad, an):
        art = self._medien_art(art)
        pfad = self._medien_pfad(art, pfad)
        self.hub.metadaten.ohne_cover(art, pfad, bool(an), metadaten_mod.sauberer_name(pfad.split("/")[-1]))
        return {"kein_cover": bool(an)}

    def medien_bild(self, art, pfad):
        """Pfad der Cover-Datei für die Eltern-Vorschau (oder None)."""
        art = self._medien_art(art)
        e = self.hub.metadaten.eintrag(art, self._medien_pfad(art, pfad)) or {}
        return self.hub.metadaten.bild_pfad(e.get("cover"))

    KATEGORIE_NAME_MAX = 30
    # gleiche Liste wie SYMBOLE in web/js/eltern-medien.js (test_medienscan prüft das)
    KATEGORIE_SYMBOLE = ("📁", "🎬", "📺", "🏰", "👑", "🦁", "🐾", "🚀", "🦸", "🎄", "🎃", "😂", "🌙", "⭐", "🎵", "🎸", "🎤", "🧸",
                         "💃", "🎻", "📚")

    def medien_kategorie(self, art, pfad, anzeige, symbol):
        """Name und Symbol einer Kategorie (Ordner) für den Fernseher; leer = Ordnername bzw. kein Symbol."""
        art = self._medien_art(art)
        pfad = self._medien_pfad(art, pfad)
        anzeige = " ".join(str(anzeige or "").split())[:self.KATEGORIE_NAME_MAX]
        symbol = str(symbol or "").strip()
        if symbol and symbol not in self.KATEGORIE_SYMBOLE:        # nur Symbole, die die Emoji-Schrift des Fernsehers kennt
            raise ValueError("Dieses Symbol gibt es nicht zur Auswahl.")
        with self.hub.lock:
            alle = self.hub.metadaten.daten["kategorien"].setdefault(art, {})
            if anzeige or symbol:
                alle[pfad] = {"anzeige": anzeige, "symbol": symbol}
            else:
                alle.pop(pfad, None)
            self.hub.metadaten.speichern()
        return {"anzeige": anzeige, "symbol": symbol}

    def metadaten_cover(self, app_id, ordner):
        """Lokales Cover (MusicBrainz/TMDB) für einen Ordner oder Film - vor dem Bild im Ordner.
        8.0.49: Für einen Künstler-Ordner (Musik) das Cover seines ersten Albums mit Cover."""
        art = {"archiv-musik": "musik", "archiv-video": "filme"}.get(app_id)
        if not art:
            return None
        pfad = hoerbuch.sauberer_pfad(ordner)
        e = self.hub.metadaten.eintrag(art, pfad)
        if (not e or not e.get("cover")) and art == "musik" and "/" not in pfad:
            e = next((x for k, x in sorted(self.hub.metadaten.daten["musik"].items()) if k.startswith(pfad + "/") and x.get("cover")), None)
        return self.hub.metadaten.bild_pfad(e.get("cover")) if e else None

    def ohne_cover_gewuenscht(self, app_id, ordner):
        """Haben die Eltern „ohne Cover“ gewählt? Dann auch kein Bild aus dem Ordner."""
        art = {"archiv-musik": "musik", "archiv-video": "filme"}.get(app_id)
        return bool(art and (self.hub.metadaten.eintrag(art, hoerbuch.sauberer_pfad(ordner)) or {}).get("kein_cover"))

    def metadaten_fuer_tv(self, art):
        art = {"musik": "musik", "video": "filme", "filme": "filme"}.get(art)
        if not art:
            raise ValueError("Unbekannte Art.")
        frei = self.hub.archiv()["musik" if art == "musik" else "video"]["freigaben"]
        return {p: {k: v for k, v in e.items() if k in ("titel", "kuenstler", "jahr", "beschreibung", "titelliste")}
                for p, e in self.hub.metadaten.daten[art].items() if archiv_mod.oberster(p) in frei and e.get("titel")}

    def katalog_fuer_tv(self, art):
        """Neu: Was ist was (Film/Serie/Album/Kategorie) und wie heißen die Kategorien - für Reihen am Fernseher."""
        art = {"musik": "musik", "video": "filme", "filme": "filme"}.get(art)
        if not art:
            raise ValueError("Unbekannte Art.")
        frei = self.hub.archiv()["musik" if art == "musik" else "video"]["freigaben"]
        kat = self.hub.metadaten.daten["katalog"].get(art) or {}
        namen = self.hub.metadaten.daten["kategorien"].get(art) or {}
        typen = {e["pfad"]: e.get("typ") for e in kat.get("eintraege") or [] if archiv_mod.oberster(e["pfad"]) in frei}
        kategorien = {}
        for k in kat.get("kategorien") or []:
            if archiv_mod.oberster(k["pfad"]) in frei:
                typen[k["pfad"]] = "kategorie"
                n = namen.get(k["pfad"]) or {}
                kategorien[k["pfad"]] = {"name": n.get("anzeige") or k["name"], "symbol": n.get("symbol") or ""}
        return {"typen": typen, "kategorien": kategorien}

    def archiv_bereit(self, art):
        a = self.hub.archiv()[art]
        return bool(a["ordner"] and a["freigaben"])

    def _archiv_eintrag_app(self, app, pfad):
        """Die App, wie sie für einen Eintrag (Film) gilt - mit Belohnung (kein Limit / auch in Sperrzeiten)."""
        art = archiv_mod.APP_ART.get(app["id"])
        flaggen = self.hub.archiv()[art]["freigaben"].get(archiv_mod.oberster(pfad)) if art else None
        return archiv_mod.als_belohnung(app, flaggen) if flaggen else app

    def _archiv_jetzt_erlaubt(self, app, pfad, jetzt):
        """Ist ein Eintrag freigegeben und darf er jetzt laufen (Zeit, Sperrzeit, je mit Belohnung)?"""
        art = archiv_mod.APP_ART[app["id"]]
        if archiv_mod.oberster(pfad) not in self.hub.archiv()[art]["freigaben"]:
            return False
        if art == "video" and not self.hub.videothek.archiv_frei(pfad):        # v9: aus, zu alt oder nur zum Ausleihen
            return False
        if art == "musik" and not self.hub.musikshop.sichtbar(pfad):           # 9.1: Musik-Shop - nur, was dem Kind gehört
            return False
        if art == "musik" and self.hub.aktuell == "gute-nacht":                # 9.2: Musik zum Einschlafen - es gelten die Zeiten von Gute Nacht
            return True
        ok, _, _ = self.hub.konto.darf_starten(self.hub._archiv_eintrag_app(app, pfad), jetzt, uhr_sicher=bool(self.hub.uhr_sicher()))
        return ok

    def archiv_inhalt(self, art):
        """Für die Eltern: oberste Ebene des Archiv-Ordners (Ordner und Dateien) mit Freigabe-Stand."""
        if art not in archiv_mod.ARTEN:
            raise ValueError("Unbekanntes Archiv.")
        a = archiv_mod.einstellungen(self.hub.einstellungen.get("archiv"))[art]         # ohne Serien-Ordner
        if not a["ordner"]:
            return {"eintraege": [], "ordner": ""}
        l = hoerbuch.liste(a["ordner"], "", endungen=archiv_mod.ARTEN[art]["endungen"])
        eintraege = [{"pfad": x["pfad"], "name": x["name"], "ordner": True} for x in l["ordner"]] + \
                    [{"pfad": x["pfad"], "name": x["name"], "ordner": False} for x in l["titel"]]
        for x in eintraege:
            x["freigabe"] = a["freigaben"].get(x["pfad"])
        return {"eintraege": eintraege[:archiv_mod.FREIGABEN_MAX], "ordner": a["ordner"]}

    # ------------------------------------------------------------ Hörbücher (3.3)
    def _hoerbuch_app(self, app_id):
        if app_id == "lied-samples":                       # 8.0.129: Lied-Bastler liest den Klang-Ordner „Samples“
            if not self.hub.klaenge_ordner("samples"):
                raise ValueError("Es gibt noch keine Samples – Mama oder Papa tragen den Ordner „Samples“ ein.")
            return {"id": app_id, "typ": "hoerbuch", "start": self.hub.klaenge_ordner("samples"), "name": "Samples"}
        if app_id == "routine-lieder":                     # 8.0.119: Liederbox liest den Klang-Ordner „Timer- & Routine-Musik“
            if not self.hub.klaenge_ordner("timer"):
                raise ValueError("Die Liederbox hat noch keine Lieder – Mama oder Papa tragen den Ordner „Timer- & Routine-Musik“ ein.")
            return {"id": app_id, "typ": "hoerbuch", "start": self.hub.klaenge_ordner("timer"), "name": "Liederbox"}
        app = self.hub.app(app_id)
        if not app or app.get("typ") not in ("hoerbuch", "video"):
            raise ValueError("Diese Hörbuch-App gibt es nicht.")
        if not app.get("start"):
            raise ValueError("Die Hörbücher sind noch nicht eingerichtet. Bitte Mama oder Papa fragen.")
        return app

    def hoerbuch_laeuft(self):
        """Spielt gerade ein Hörbuch? (Der Player meldet sich alle 15 s, solange er spielt.)"""
        app = self.hub.app(self.hub.aktuell) if self.hub.aktuell else None
        return bool(app) and app.get("typ") == "hoerbuch" and self.hub.aktuell not in archiv_mod.APP_ART \
            and self.hub.monoton() < self.hub._hoerbuch_spielt_bis          # 6.9.48: Musik ist kein Einschlaf-Hörbuch

    def hoerbuch_liste(self, app_id, pfad=""):
        app = self.hub._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART and pfad and not self._archiv_jetzt_erlaubt(app, pfad, self.hub.uhr()):
            raise ValueError("Das ist gerade nicht freigegeben.")
        ergebnis = hoerbuch.liste(app["start"], pfad,
                                  endungen=hoerbuch.VIDEO if app["typ"] == "video" else hoerbuch.AUDIO)
        if app_id in archiv_mod.APP_ART and not hoerbuch.sauberer_pfad(pfad):
            # 6.9.41: oben nur, was die Eltern freigegeben haben und was gerade laufen darf
            jetzt = self.hub.uhr()
            ergebnis["ordner"] = [x for x in ergebnis["ordner"] if self._archiv_jetzt_erlaubt(app, x["pfad"], jetzt)]
            ergebnis["titel"] = [x for x in ergebnis["titel"] if self._archiv_jetzt_erlaubt(app, x["pfad"], jetzt)]
        shop = self.hub.shop_von(app_id)
        if shop:
            shop.filtern(ergebnis)
        ergebnis["stand"] = (daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}).get(app_id)
        st = ergebnis["stand"]
        if app_id in archiv_mod.APP_ART and st and not self._archiv_jetzt_erlaubt(app, st.get("titel") or st.get("ordner") or "", self.hub.uhr()):
            ergebnis["stand"] = None                         # 6.9.41: „Weiterschauen“ nur bei Freigegebenem
        if app_id == "gute-nacht" and st and st.get("titel") and not shop.frei(st["titel"]):
            ergebnis["stand"] = None
        # 6.9.51: Fortschritt je Titel (nur was hier sichtbar sein darf) und Belohnungs-Zeichen
        fs = (daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}).get(app_id + "#fortschritt") or {}
        if app_id in archiv_mod.APP_ART:
            jetzt = self.hub.uhr()
            fs = {k: v for k, v in fs.items() if self._archiv_jetzt_erlaubt(app, k, jetzt)}
            fr = self.hub.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]
            ergebnis["belohnung"] = {k: v for k, v in fr.items() if any(v.get(f) for f in archiv_mod.FLAGGEN)}
        ergebnis["fortschritt"] = fs
        ergebnis["schlaf_max_min"] = self.schlaf_max_min(self.hub.uhr())
        ergebnis["schlaf_laenger"] = ergebnis["schlaf_max_min"] > int(self.hub.familie.einstellungen()["hoerbuch"].get("schlaf_max_min", 60))   # v9
        return ergebnis

    # 8.1: Gute Nacht - längerer Sleep-Timer vor freien Tagen und Einschlaf-Protokoll für die Eltern
    SCHLAF_NAECHTE = 30

    def morgen_frei(self, jetzt):
        """Ist der nächste Morgen frei (Samstag, Sonntag oder Ferien/Feiertag)? Nach Mitternacht zählt der Abend davor."""
        from datetime import timedelta
        from . import zeitkonto
        abend = jetzt - timedelta(days=1) if jetzt.hour < 6 else jetzt
        morgen = (abend + timedelta(days=1)).date()
        if morgen.weekday() >= 5:
            return True
        try:
            return bool(zeitkonto.in_ferien(morgen, self.hub._regeln()))
        except (KeyError, TypeError, ValueError):
            return False

    def schlaf_max_min(self, jetzt):
        hb = self.hub.familie.einstellungen()["hoerbuch"]
        normal = int(hb.get("schlaf_max_min", 60))
        frei = hb.get("schlaf_max_min_frei")
        return int(frei) if isinstance(frei, int) and self.morgen_frei(jetzt) else normal

    def _schlaf_nacht(self, jetzt):
        from datetime import timedelta
        return (jetzt - timedelta(days=1) if jetzt.hour < 6 else jetzt).date().isoformat()

    def schlaf_merken(self, art, titel=""):
        """art: start (Gute Nacht spielt) oder ende (Sleep-Timer/Hörbuch zu Ende). Nur abends und nachts (ab 17 Uhr bis 6 Uhr)."""
        jetzt = self.hub.uhr()
        if 6 <= jetzt.hour < 17:
            return
        with self.hub.lock:
            alle = daten.lies_json(self.hub._pfad("schlaf.json")) or {}
            n = alle.setdefault(self._schlaf_nacht(jetzt), {})
            if art == "start" and not n.get("start"):
                n["start"] = jetzt.strftime("%H:%M")
            if art == "start" and titel:
                n["titel"] = titel.split("/")[-1].rsplit(".", 1)[0][:80]
            if art == "ende":
                n["ende"] = jetzt.strftime("%H:%M")
            for alt in sorted(alle)[:-self.SCHLAF_NAECHTE]:
                del alle[alt]
            daten.schreibe_json(self.hub._pfad("schlaf.json"), alle)

    def schlaf_protokoll(self):
        """Für die Eltern: die letzten Nächte (neueste zuerst) und der Schnitt, wann der Sleep-Timer endete."""
        alle = daten.lies_json(self.hub._pfad("schlaf.json")) or {}
        naechte = [dict(v, nacht=k) for k, v in sorted(alle.items(), reverse=True) if isinstance(v, dict)][:14]
        enden = []
        for n in naechte[:7]:
            if n.get("ende"):
                h, m = map(int, n["ende"].split(":"))
                enden.append((h + 24 if h < 6 else h) * 60 + m)       # nach Mitternacht weiterzählen
        schnitt = None
        if enden:
            mittel = round(sum(enden) / len(enden))
            schnitt = "%02d:%02d" % ((mittel // 60) % 24, mittel % 60)
        return {"naechte": naechte, "schnitt_ende": schnitt}

    def hoerbuch_cover(self, app_id, ordner):
        """4.0: Adresse des Cover-Bilds eines Ordners (eine Stunde zwischengespeichert) oder None."""
        app = self.hub._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(ordner) not in self.hub.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            return None
        schluessel = (app_id, hoerbuch.sauberer_pfad(ordner))
        treffer = self.hub._cover_cache.get(schluessel)
        if treffer is None or self.hub.monoton() - treffer[1] > 3600:
            try:
                treffer = (self._cover_suchen(app, schluessel[1]), self.hub.monoton())
            except hoerbuch.HoerbuchFehler:
                treffer = (None, self.hub.monoton())
            self.hub._cover_cache[schluessel] = treffer
        return hoerbuch.bild_adresse(app["start"], treffer[0]) if treffer[0] else None

    def _cover_suchen(self, app, ordner):
        """Bild im Ordner. Bei Hörbüchern: für eine einzelne Folge das der Reihe, für eine Reihe das ihrer ersten Folge."""
        if app["id"] != "gute-nacht":
            return hoerbuch.cover_in(app["start"], ordner)
        if ordner.lower().endswith(hoerbuch.AUDIO):
            ordner = ordner.rpartition("/")[0]
        bild = hoerbuch.cover_in(app["start"], ordner)
        if not bild and ordner:
            erste = next((x["pfad"] for x in (self.hub.metadaten.daten["katalog"].get("hoerbuch") or {}).get("eintraege") or []
                          if x["pfad"].startswith(ordner + "/") and not x.get("datei")), None)
            bild = hoerbuch.cover_in(app["start"], erste) if erste else None
        return bild

    def hoerbuch_datei(self, app_id, pfad):
        app = self.hub._hoerbuch_app(app_id)
        if app_id == archiv_mod.ARTEN["video"]["app"]:                          # v9: Die Videothek prüft jeden Abruf, auch Ausleihen
            ok, grund = self.hub.videothek.abruf_erlaubt(hoerbuch.sauberer_pfad(pfad), self.hub.uhr())
            if not ok:
                raise ValueError(grund)
        elif app_id in archiv_mod.APP_ART and not self._archiv_jetzt_erlaubt(app, pfad, self.hub.uhr()):
            raise ValueError("Das ist gerade nicht freigegeben.")
        else:
            self.hub.shop_pruefen(app_id, pfad)
        return hoerbuch.datei_adresse(app["start"], pfad, hoerbuch.VIDEO if app["typ"] == "video" else hoerbuch.AUDIO)

    def hoerbuch_stand(self, app_id, ordner, titel, sekunde, spielt=False, dunkel=False, dauer=0, fertig=False, was=""):
        """Wo das Kind aufgehört hat (je App): beim nächsten Öffnen „Weiterhören“.
        6.9.51: dazu der Fortschritt je Titel (Filme/Folgen: Balken, „gesehen“ ✅, Reihe „Weiterschauen“)."""
        self.hub._hoerbuch_app(app_id)
        if app_id in archiv_mod.APP_ART:                     # 6.9.41: welcher Film läuft (für Belohnungen im Takt)
            self.hub._archiv_laeuft = (app_id, titel or ordner, self.hub.monoton()) if spielt else None
        if app_id == archiv_mod.ARTEN["video"]["app"] and titel and spielt:      # v9: zählt auch über diesen Weg für die Tagesgrenze
            self.hub.videothek.laeuft(hoerbuch.sauberer_pfad(titel))
        self.hub._hoerbuch_spielt_bis = self.hub.monoton() + 60 if spielt else 0
        if spielt and app_id == "gute-nacht" and self.hub.aktuell != archiv_mod.ARTEN["musik"]["app"]:                   # 8.1: Einschlaf-Protokoll - wann ging es los, was lief
            self.schlaf_merken("start", titel or was)
        self.hub._dunkel_bis = self.hub.monoton() + 60 if dunkel else 0
        if not titel:
            return None
        return self.stelle_merken(app_id, ordner, titel, sekunde, dauer, fertig)

    def stelle_merken(self, app_id, ordner, titel, sekunde, dauer=0, fertig=False):
        """Stelle und Fortschritt eines Titels auf die Platte."""
        titel = hoerbuch.sauberer_pfad(titel)
        jetzt_s = self.hub.uhr().isoformat(timespec="seconds")
        stand = {"ordner": hoerbuch.sauberer_pfad(ordner), "titel": titel, "sekunde": max(0, int(sekunde)), "zeit": jetzt_s}
        with self.hub.lock:
            alle = daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}
            if fertig:
                if (alle.get(app_id) or {}).get("titel") == titel:
                    alle.pop(app_id, None)                   # fertig geschaut: kein „Weiterschauen“ mehr dafür
                stand = None
            else:
                alle[app_id] = stand
            fs = alle.setdefault(app_id + "#fortschritt", {})
            fs[titel] = {"sekunde": max(0, int(sekunde)), "dauer": max(0, int(dauer or 0)), "zeit": jetzt_s,
                         "gesehen": bool(fertig) or bool((fs.get(titel) or {}).get("gesehen"))}
            if len(fs) > self.hub.FORTSCHRITT_MAX:
                for alt in sorted(fs, key=lambda k: fs[k]["zeit"])[:len(fs) - self.hub.FORTSCHRITT_MAX]:
                    del fs[alt]
            daten.schreibe_json(self.hub._pfad("hoerbuch.json"), alle)
        return stand

    def playlisten_def(self):
        p = self.hub.einstellungen.get("playlisten")
        return copy.deepcopy(p if isinstance(p, list) else self.hub.PLAYLISTEN_VORGABE)

    def playlisten(self, app_id):
        self.hub._hoerbuch_app(app_id)
        alle = daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}
        shop = self.hub.shop_von(app_id)
        eigene = shop.nur_eigene if shop else list
        return [dict(p, titel=eigene(alle.get("%s#liste:%s" % (app_id, p["id"])) or [])) for p in self.hub.playlisten_def()]

    def playlist_titel(self, app_id, liste, pfad, an):
        self.hub._hoerbuch_app(app_id)
        if liste not in [p["id"] for p in self.hub.playlisten_def()]:
            raise ValueError("Diese Liste gibt es nicht.")
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not pfad:
            raise ValueError("Welches Lied?")
        if app_id in archiv_mod.APP_ART and archiv_mod.oberster(pfad) not in self.hub.archiv()[archiv_mod.APP_ART[app_id]]["freigaben"]:
            raise ValueError("Das ist gerade nicht freigegeben.")
        self.hub.shop_pruefen(app_id, pfad)
        schluessel = "%s#liste:%s" % (app_id, liste)
        with self.hub.lock:
            alle = daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}
            titel = [x for x in (alle.get(schluessel) or []) if x != pfad]
            if an:
                titel.append(pfad)
            alle[schluessel] = titel[-self.hub.PLAYLIST_TITEL_MAX:]
            daten.schreibe_json(self.hub._pfad("hoerbuch.json"), alle)
        return self.hub.playlisten(app_id)

    def hoerbuch_schlaf_ende(self, grund=""):
        """Sleep-Timer abgelaufen (oder das Hörbuch ist im Dunkeln zu Ende): Fernseher aus - wenn der Wecker ihn sicher
        wieder einschalten kann, sonst bleibt der Nachthimmel."""
        # Kein zurueck(): die Startseite wäre hell, falls der Fernseher CEC ignoriert. Das Bild bleibt dunkel.
        log.info("Hörbuch: Sleep-Timer abgelaufen%s.", " (%s)" % grund if grund else "")
        self.schlaf_merken("ende")                           # 8.1: Einschlaf-Protokoll
        self.hub._hoerbuch_spielt_bis = 0
        self.hub.nachtruhe = True
        return self.hub.nachts_aus("Hörbuch zu Ende")
