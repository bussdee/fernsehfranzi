"""FernsehFranzi 9.1 - Musik-Shop: Das Kind stellt sich mit Diamanten sein eigenes Musikarchiv zusammen.

Alternative zum freien Archiv, je Person (einstellungen["musikshop"]): {"an": False, "album": 30, "lied": 5}. Ist der Shop an, gehört dem
Kind nur, was die Eltern als „gratis“ freigegeben haben (einstellungen["archiv"]["musik"]["freigaben"][pfad]["gratis"]) und was es
gekauft oder geschenkt bekommen hat. Alles andere Freigegebene steht im Shop. Geprüft wird hier, nicht in der Oberfläche.

Hörbücher (Hoerbuchshop) funktionieren genauso, aber mit eigenem Schalter („hoerbuch_an“) und eigenem Preis. Ihre Ordner sind die der App „Gute
Nacht“; „hoerbuecher“ sagt je oberstem Ordner, was gratis oder aus ist. Was dem Kind gehört, spielt auch „Gute Nacht“.

Stand der Person (``musikshop.json``, ``hoerbuchshop.json``): {"schema": 1, "gekauft": {pfad: {"art": "album|lied", "preis", "zeit", "schluessel", "geschenk"}},
"wunsch": [pfad]}. Welche Alben es gibt, weiß der letzte Scan des Medienarchivs; gekaufte Musik bleibt für immer.
"""
import logging
import random
import re
import unicodedata

from . import archiv as archiv_mod, daten, hoerbuch, musikstile

log = logging.getLogger("fernsehfranzi.musikshop")

APP, QUELLE, DATEI, SCHEMA = "archiv-musik", "musikshop", "musikshop.json", 1
VORGABE = {"an": False, "album": 30, "lied": 5, "hoerbuch_an": False, "hoerbuch": 15, "hoerbuecher": {}, "preise": {}, "hoerbuch_preise": {}}
PREIS_MAX, WUNSCH_MAX, FENSTER, TITEL_MAX, WAHL_MAX, OHNE_ABC = 1000, 30, 10, 400, 500, 30
STUFEN = ("aus", "shop", "gratis")
ENDUNG = re.compile(r"\.[A-Za-z0-9]{2,4}$")
EXPLIZIT = re.compile(r"\[E\]|explicit", re.I)
_NUMMER = re.compile(r"^\d{1,2}\s*[-.]\s")                                # „04 - Album (2011)“ ist kein Künstler, sondern ein Ordner
_ZAHL_VORN = re.compile(r"^[^A-Za-zÀ-ž]*")
_KLAMMER = re.compile(r"\[[^\]]*\]|\([^)]*(?:kb[pi]t?s?|flac|deluxe|remaster|\d{4})[^)]*\)|_+", re.I)


def pruefe(e):
    """Eingabe der Eltern prüfen."""
    if not isinstance(e, dict) or set(e) - set(VORGABE) or not isinstance(e.get("an", False), bool) or not isinstance(e.get("hoerbuch_an", False), bool):
        raise ValueError("Musik-Shop: ungültige Angaben.")
    wahl = e.get("hoerbuecher", {})                                          # {oberster Ordner: "gratis" | "aus"}, alles andere steht im Shop
    if not isinstance(wahl, dict) or len(wahl) > WAHL_MAX or any(
            w not in ("gratis", "aus") or not isinstance(p, str) or not p or archiv_mod.oberster(p) != p for p, w in wahl.items()):
        raise ValueError("Hörbücher: ungültige Angaben.")
    for k in ("album", "lied", "hoerbuch"):
        w = e.get(k, VORGABE[k])
        if isinstance(w, bool) or not isinstance(w, int) or not 0 <= w <= PREIS_MAX:
            raise ValueError("Musik-Shop: Der Preis muss zwischen 0 und %d liegen." % PREIS_MAX)
    for k in ("preise", "hoerbuch_preise"):                                  # 9.3.2: {oberster Ordner: Diamanten je Album oder Hörbuch}
        w = e.get(k, {})
        if not isinstance(w, dict) or len(w) > WAHL_MAX or any(not isinstance(p, str) or not p or archiv_mod.oberster(p) != p for p in w):
            raise ValueError("Musik-Shop: ungültige Preise.")
        if any(isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= PREIS_MAX for n in w.values()):
            raise ValueError("Musik-Shop: Der Preis muss zwischen 0 und %d liegen." % PREIS_MAX)
    return e


def _sauber(name):
    """„ 001-Die Handy-Falle [58293212] [2009]“ -> „001-Die Handy-Falle“"""
    return " ".join(_KLAMMER.sub(" ", name).split()).strip(" -–") or name


def lied_name(pfad):
    return ENDUNG.sub("", pfad.split("/")[-1])


class Musikshop:
    ART, APP, QUELLE, DATEI, WO, SYMBOL = "musik", APP, QUELLE, DATEI, "Musik-Shop", "🎵"
    PREIS, PREISE = "album", "preise"
    OHNE_WAHL = "aus"                                                         # Musik muss man freigeben, Hörbücher sind schon da

    def __init__(self, hub):
        self.hub = hub
        self._stand = (None, None)
        self._verzeichnis = None

    # ------------------------------------------------------------ Stand und Einstellung
    def e(self):
        roh = self.hub.einstellungen.get("musikshop")
        return dict(VORGABE, **(roh if isinstance(roh, dict) else {}))

    def an(self):
        """Ohne Diamanten (Erwachsene, sachliche Fassung) gibt es keinen Shop: Dann gilt das freie Archiv."""
        return bool(self.e()["an"]) and self.hub.diamanten is not None and bool(self.hub.diamanten.erlaubt())

    def stand(self):
        pfad = self.hub._pfad(self.DATEI)
        try:
            import os
            marke = (pfad, os.stat(pfad).st_mtime_ns)
        except OSError:
            marke = (pfad, 0)
        if self._stand[0] != marke:
            roh = daten.lies_json(pfad, {}) or {}
            if not isinstance(roh, dict) or roh.get("schema", SCHEMA) > SCHEMA:
                raise ValueError("%s ist nicht lesbar oder von einer neueren Version." % self.DATEI)
            d = {"schema": SCHEMA, "gekauft": dict(roh.get("gekauft") or {}), "wunsch": list(roh.get("wunsch") or [])}
            wege = self._katalog().get("umzug") or {}                        # umsortiert auf dem Server: Gekauftes zieht mit
            if wege:
                d["gekauft"] = {self._neu(p, wege): x for p, x in d["gekauft"].items()}
                d["wunsch"] = [self._neu(p, wege) for p in d["wunsch"]]
            self._stand = (marke, d)
        return self._stand[1]

    @staticmethod
    def _neu(pfad, wege):
        for alt, neu in wege.items():
            if pfad == alt or pfad.startswith(alt + "/"):
                return neu + pfad[len(alt):]
        return pfad

    def _speichern(self, d):
        daten.schreibe_json(self.hub._pfad(self.DATEI), d)
        self._stand = (None, None)
        sprache = getattr(self.hub, "sprachmusik", None)
        if sprache is not None:
            sprache._zeit = None                                             # „Spiel …“ kennt die neue Musik sofort

    # ------------------------------------------------------------ Was gibt es?
    def _katalog(self):
        return self.hub.metadaten.daten["katalog"].get("musik") or {}

    def _freigaben(self):
        return self.hub.archiv()["musik"]["freigaben"]

    def alben(self):
        """{pfad: Eintrag} aller freigegebenen Alben. Was der Scan nicht kennt, gilt als Album des obersten Ordners."""
        frei, eintraege = self._freigaben(), self._katalog().get("eintraege") or []
        alt = self._verzeichnis                                              # jede Ordnerliste fragt das je Zeile: nur bei Änderungen neu bauen
        kennung = ([x["pfad"] for x in eintraege], set(frei))
        if alt and alt[0] is eintraege and alt[1] == kennung:
            return alt[2]
        aus = {x["pfad"]: x for x in eintraege if archiv_mod.oberster(x["pfad"]) in frei}
        bekannt = {archiv_mod.oberster(p) for p in aus}
        for p in frei:
            if p not in bekannt:
                aus[p] = {"pfad": p, "name": p.split("/")[-1], "typ": "album", "gruppe": "", "kuenstler": ""}
        self._verzeichnis = (eintraege, kennung, aus)
        return aus

    def album_von(self, pfad, alben=None):
        """Das Album, zu dem ein Lied gehört (der tiefste bekannte Ordner darüber)."""
        alben = self.alben() if alben is None else alben
        teile = pfad.split("/")
        return next((p for p in ("/".join(teile[:n]) for n in range(len(teile), 0, -1)) if p in alben), None)

    def gratis(self, pfad):
        return bool((self._freigaben().get(archiv_mod.oberster(pfad)) or {}).get("gratis"))

    def frei(self, pfad, alben=None):
        """Gehört dieses Lied oder Album dem Kind?"""
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not self.an() or self.gratis(pfad):
            return True
        gekauft = self.stand()["gekauft"]
        if pfad in gekauft:
            return True
        album = self.album_von(pfad, alben)
        return album is not None and album in gekauft

    def sichtbar(self, pfad, alben=None):
        """Für Ordner: gehört dem Kind, oder es liegt etwas darin, das ihm gehört."""
        pfad = hoerbuch.sauberer_pfad(pfad)
        return self.frei(pfad, alben) or any(p.startswith(pfad + "/") for p in self.stand()["gekauft"])

    def filtern(self, ergebnis):
        """Eine Ordner-Liste auf die Musik des Kindes beschränken."""
        if self.an():
            alben = self.alben()
            ergebnis["ordner"] = [x for x in ergebnis["ordner"] if self.sichtbar(x["pfad"], alben)]
            ergebnis["titel"] = [x for x in ergebnis["titel"] if self.frei(x["pfad"], alben)]
        return ergebnis

    def nur_eigene(self, pfade):
        if not self.an():
            return list(pfade)
        alben = self.alben()
        return [p for p in pfade if self.frei(p, alben)]

    # ------------------------------------------------------------ Anzeige
    def grundpreis(self, pfad, e=None):
        """9.3.2: Preis je Album oder Hörbuch - der des Ordners, sonst der für alle"""
        e = e or self.e()
        return (e[self.PREISE] or {}).get(archiv_mod.oberster(pfad), e[self.PREIS])

    def _bezahlt(self, pfad, lieder=None):
        """Schon bezahlte einzelne Lieder daraus werden angerechnet."""
        lieder = self._einzelne() if lieder is None else lieder
        return sum(n for p, n in lieder if p.startswith(pfad + "/"))

    def _einzelne(self):
        return [(p, int(k.get("preis") or 0)) for p, k in self.stand()["gekauft"].items() if k.get("art") == "lied" and k.get("preis")]

    def _zeigen(self, x, frei=None, stand=None, e=None, lieder=None):
        """``frei`` und ``stand`` einmal vorher holen, wenn viele Alben gezeigt werden (sonst dauert das am Pi 3 Sekunden)."""
        frei, stand = self._freigaben() if frei is None else frei, stand or self.stand()
        oben = archiv_mod.oberster(x["pfad"])
        m = self.hub.metadaten.eintrag(self.ART, x["pfad"]) or {}
        roh = ENDUNG.sub("", x["name"]) if x.get("datei") else x["name"]
        name = _sauber(roh)
        wer = m.get("kuenstler") or x.get("kuenstler") or ""
        if self.ART == "musik" and _NUMMER.match(wer) and oben != x["pfad"]:
            wer = _sauber(oben.split("/")[-1])
        if not wer and " - " in name:
            wer, name = [t.strip() for t in name.split(" - ", 1)]
        elif wer and name.lower().startswith(wer.lower() + " - "):
            name = name[len(wer) + 3:].strip() or name
        aus = {"pfad": x["pfad"], "name": m.get("titel") or name, "kuenstler": wer or "Verschiedene", "jahr": m.get("jahr")}
        if x.get("datei"):
            aus["datei"] = True
        k = stand["gekauft"].get(x["pfad"])
        aus["meins"] = bool(k) or bool((frei.get(oben) or {}).get("gratis"))
        aus["geschenk"] = bool(k and k.get("geschenk"))
        aus["wunsch"] = x["pfad"] in stand["wunsch"]
        aus["preis"] = max(0, self.grundpreis(x["pfad"], e) - self._bezahlt(x["pfad"], lieder))
        return aus

    def _alle(self):
        frei, stand, e, lieder = self._freigaben(), self.stand(), self.e(), self._einzelne()
        return [self._zeigen(x, frei, stand, e, lieder) for x in self.alben().values()]

    def _nach_kategorie(self, alle):
        """{pfad: Kürzel} aus allen Alben, damit auch gehörte Alben eines Künstlers die Richtung vorgeben."""
        return musikstile.zuordnen([(x["pfad"], x["kuenstler"], (self.hub.metadaten.eintrag("musik", x["pfad"]) or {}).get("stile")) for x in alle])

    def kategorien(self, alle, offen):
        """Kacheln zum Stöbern: Kinderlieder, Pop, Rock … mit Zahl der Alben, die es dort zu kaufen gibt."""
        wo, zahl = self._nach_kategorie(alle), {}
        for x in offen:
            zahl[wo[x["pfad"]]] = zahl.get(wo[x["pfad"]], 0) + 1
        if len([k for k in zahl if k != "rest"]) < 2:                        # noch nichts eingeordnet: lieber gar keine als eine einzige
            return []
        return [{"id": k, "symbol": musikstile.NAMEN[k][0], "name": musikstile.NAMEN[k][1], "anzahl": zahl[k]} for k in musikstile.REIHENFOLGE if k in zahl]

    def stoebern(self, kategorie="", buchstabe=""):
        """Alle kaufbaren Alben, einer Kategorie oder des ganzen Shops, nach Anfangsbuchstaben: in einer Kategorie nach Künstler, sonst nach Album."""
        if not self.an():
            raise ValueError("Der %s ist gerade zu." % self.WO)
        alle = self._alle()
        offen = [x for x in alle if not x["meins"]]
        if kategorie:
            wo = self._nach_kategorie(alle)
            offen = [x for x in offen if wo[x["pfad"]] == kategorie]
        feld = "kuenstler" if kategorie else "name"
        def ordnung(x):
            return unicodedata.normalize("NFD", _ZAHL_VORN.sub("", x[feld]) or x[feld]).encode("ascii", "ignore").decode().lower(), x["name"].lower()
        def anfang(x):
            b = unicodedata.normalize("NFD", x[feld].strip(" \"'„“.([-"))[:1].upper()
            return b if "A" <= b <= "Z" else "0-9"
        offen.sort(key=ordnung)
        je = {}
        for x in offen:
            je.setdefault(anfang(x), []).append(x)
        buchstaben = sorted(je)
        if len(offen) <= OHNE_ABC:
            buchstaben, liste, jetzt = [], offen, ""
        else:
            jetzt = buchstabe if buchstabe in je else next((b for b in buchstaben if b != "0-9"), "0-9")
            liste = je[jetzt]
        name = musikstile.NAMEN.get(kategorie, ("💿", "Alle Alben"))
        return {"titel": "%s %s" % name, "buchstaben": buchstaben, "buchstabe": jetzt, "alben": liste, "anzahl": len(offen)}

    def preis(self, pfad, art):
        """Ein Album kostet weniger, wenn einzelne Lieder daraus schon bezahlt sind."""
        return self.e()["lied"] if art == "lied" else max(0, self.grundpreis(pfad) - self._bezahlt(pfad))

    def _woche(self):
        j, w, _ = self.hub.uhr().isocalendar()
        return "%d-W%02d" % (j, w)

    def uebersicht(self):
        """Startseite des Shops: Schaufenster der Woche, Wünsche, Künstler von A bis Z; dazu „Meine Musik“."""
        if not self.an():
            return {"an": False}
        if self.ART == "musik":
            self.hub.medienarchiv.musik_stile_ergaenzen()
        alle = self._alle()
        offen = [x for x in alle if not x["meins"]]
        wuerfel = random.Random("%s %s" % (self._woche(), self.hub.profile.ablage.aktiv_id))
        reihe = sorted((x for x in offen if not EXPLIZIT.search(x["pfad"])), key=lambda x: x["pfad"])
        wuerfel.shuffle(reihe)
        fenster, namen = [], set()
        for x in reihe:                                                      # je Künstler höchstens ein Album
            if x["kuenstler"].lower() not in namen or x["kuenstler"] == "Verschiedene":
                namen.add(x["kuenstler"].lower())
                fenster.append(x)
            if len(fenster) >= FENSTER:
                break
        kuenstler = {}
        for x in offen:
            k = kuenstler.setdefault(x["kuenstler"].lower(), {"name": x["kuenstler"], "anzahl": 0, "pfad": x["pfad"]})
            k["anzahl"] += 1
        gekauft = self.stand()["gekauft"]
        frei, alben = self._freigaben(), self.alben()
        lieder = [p for p, k in gekauft.items() if k.get("art") == "lied" and archiv_mod.oberster(p) in frei and self.album_von(p, alben) not in gekauft]
        meine = sorted((x for x in alle if x["meins"]), key=lambda x: (x["pfad"] not in gekauft, -self._zeit(gekauft.get(x["pfad"])), x["name"].lower()))
        e = self.e()
        return {"an": True, "diamanten": self.hub.diamanten.verfuegbar, "preis_album": e["album"], "preis_lied": e["lied"], "schaufenster": fenster,
                "wunsch": [x for x in offen if x["wunsch"]], "kuenstler": sorted(kuenstler.values(), key=lambda k: k["name"].lower()),
                "meine": meine, "gekauft": list(gekauft), "lieder": lieder, "offen": len(offen),
                "kategorien": self.kategorien(alle, offen) if self.ART == "musik" else []}

    @staticmethod
    def _zeit(k):
        return int(re.sub(r"\D", "", str((k or {}).get("zeit") or "0"))[:14] or 0)

    def von_kuenstler(self, name):
        name = str(name or "").lower()
        return {"alben": sorted((x for x in self._alle() if x["kuenstler"].lower() == name),
                                key=lambda x: (x["meins"], x["name"].lower()))}

    def _lieder(self, pfad, tiefe=2):
        """Lieder eines Albums samt CD 1, CD 2 … (nicht die von Alben darunter)."""
        alben = self.alben()
        if (alben.get(pfad) or {}).get("datei"):                             # eine Folge = eine Datei
            return [pfad]
        l = hoerbuch.liste(self.hub._hoerbuch_app(self.APP)["start"], pfad, endungen=hoerbuch.AUDIO)
        aus = [t["pfad"] for t in l["titel"]]
        for o in l["ordner"] if tiefe else []:
            if o["pfad"] not in alben and len(aus) < TITEL_MAX:
                aus += self._lieder(o["pfad"], tiefe - 1)
        return aus[:TITEL_MAX]

    def _angebot(self, pfad):
        pfad = hoerbuch.sauberer_pfad(pfad)
        if not self.an() or not pfad or archiv_mod.oberster(pfad) not in self._freigaben():
            raise ValueError("Das gibt es gerade nicht im %s." % self.WO)
        return pfad

    def album(self, pfad):
        pfad = self._angebot(pfad)
        x = self.alben().get(pfad)
        if not x:
            raise ValueError("Dieses Album gibt es nicht mehr.")
        alben = self.alben()
        titel = [{"pfad": p, "name": lied_name(p), "meins": self.frei(p, alben)} for p in self._lieder(pfad)]
        return dict(self._zeigen(x), titel=titel, preis=self.preis(pfad, "album"), preis_lied=self.preis("", "lied"), diamanten=self.hub.diamanten.verfuegbar)

    def probe(self, pfad):
        """Adresse eines Liedes zum Reinhören (die Seite spielt nur einen Ausschnitt)."""
        pfad = self._angebot(pfad)
        ok, grund, _ = self.hub.konto.darf_starten(self.hub.app(self.APP) or {}, self.hub.uhr(), uhr_sicher=bool(self.hub.uhr_sicher()))
        if not ok:
            raise ValueError(grund or "Musik geht gerade nicht.")
        return hoerbuch.datei_adresse(self.hub._hoerbuch_app(self.APP)["start"], pfad, hoerbuch.AUDIO)

    # ------------------------------------------------------------ Kaufen, wünschen, schenken
    @staticmethod
    def _wort(art):
        return "Album" if art == "album" else "Lied"

    def _art(self, pfad):
        if pfad in self.alben():
            return "album"
        if ENDUNG.search(pfad) and self.album_von(pfad):
            return "lied"
        raise ValueError("Das gibt es gerade nicht im %s." % self.WO)

    def _dazu(self, pfad, art, preis, schluessel, geschenk=False):
        d = self.stand()
        d = {"schema": SCHEMA, "gekauft": dict(d["gekauft"]), "wunsch": [p for p in d["wunsch"] if p != pfad]}
        d["gekauft"][pfad] = {"art": art, "preis": preis, "zeit": self.hub.uhr().isoformat(timespec="seconds"), "schluessel": schluessel, "geschenk": geschenk}
        self._speichern(d)

    def kaufen(self, pfad, preis, anfrage=None):
        """``preis`` ist, was am Fernseher stand: Haben die Eltern ihn gerade geändert, wird nicht still etwas anderes abgebucht."""
        pfad = self._angebot(pfad)
        with self.hub.lock:
            art = self._art(pfad)
            schluessel = self.hub.kauf_schluessel(self.QUELLE, anfrage)
            if (self.stand()["gekauft"].get(pfad) or {}).get("schluessel") == schluessel:
                return self.album(pfad if art == "album" else self.album_von(pfad))            # dieselbe Anfrage noch einmal
            if self.frei(pfad):
                raise ValueError("Das gehört dir schon.")
            kostet = self.preis(pfad, art)
            if preis != kostet:
                raise ValueError("Der Preis hat sich geändert: Es kostet jetzt %d 💎." % kostet)
            name = self._zeigen(self.alben()[pfad])["name"] if art == "album" else lied_name(pfad)
            liefern = lambda: self._dazu(pfad, art, kostet, schluessel)  # noqa: E731
            if kostet:
                self.hub.diamanten_bezahlen(kostet, "%s %s „%s“" % (self.SYMBOL, self._wort(art), name[:60]), self.QUELLE, schluessel, liefern)
            else:
                liefern()
            log.info("%s: %s gekauft (%d).", self.WO, art, kostet)
        return self.album(pfad if art == "album" else self.album_von(pfad))

    def wuenschen(self, pfad, an):
        pfad = self._angebot(pfad)
        if self._art(pfad) != "album":
            raise ValueError("Auf den Wunschzettel kommen ganze Alben.")
        with self.hub.lock:
            d = self.stand()
            wunsch = [p for p in d["wunsch"] if p != pfad]
            if an:
                wunsch = [pfad] + wunsch
            self._speichern(dict(d, wunsch=wunsch[:WUNSCH_MAX]))
        return {"wunsch": bool(an)}

    def schluessel(self):
        """Für das Klären nach einem Stromausfall: Diese Käufe sind geliefert."""
        roh = daten.lies_json(self.hub._pfad(self.DATEI), {}) or {}            # nur die Datei: Beim Start gibt es das Archiv noch nicht
        gekauft = roh.get("gekauft") if isinstance(roh, dict) else None
        return {k.get("schluessel") for k in (gekauft if isinstance(gekauft, dict) else {}).values() if isinstance(k, dict)}

    # ------------------------------------------------------------ Eltern
    def _lieblinge(self):
        alle = daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}
        pfade = list(alle.get(self.APP + "#favoriten") or []) + [p for k, v in alle.items() if k.startswith(self.APP + "#liste:") for p in v or []]
        alben, frei = self.alben(), self._freigaben()
        return [p for p in dict.fromkeys(pfade) if archiv_mod.oberster(p) in frei and not self.frei(p, alben)]

    def stufen(self):
        """{oberster Ordner: "shop" | "gratis"} - was fehlt, ist aus."""
        return {p: "gratis" if v.get("gratis") else "shop" for p, v in self._freigaben().items()}

    def _obere(self):
        """[(Pfad, Name)] der obersten Ebene, frisch vom Server."""
        return [(x["pfad"], x["name"]) for x in self.hub.archiv_inhalt("musik")["eintraege"]]

    def _link(self):
        return self.hub.archiv()["musik"]["ordner"]

    def ordner_liste(self):
        """Für die Eltern: jeder oberste Ordner mit Quelle, Zahl der Alben und Stufe (aus, shop, gratis)."""
        stufen, fehler, preise = self.stufen(), "", self.e()[self.PREISE] or {}
        try:
            oben = self._obere()
        except ValueError as f:                                              # Server weg: wenigstens, was schon freigegeben ist
            oben, fehler = [(p, p.split("/")[-1]) for p in sorted(stufen)], str(f)
        zahl = {}
        for x in self._katalog().get("eintraege") or []:
            zahl[archiv_mod.oberster(x["pfad"])] = zahl.get(archiv_mod.oberster(x["pfad"]), 0) + 1
        nr = lambda p: int(p[1:p.index("/")]) if hoerbuch.QUELLE.match(p.split("/")[0]) and "/" in p else 1  # noqa: E731
        return {"quellen": [{"nr": n, "name": name} for n, name in enumerate(self.hub.medienarchiv.quellen_namen(self._link()), 1)], "fehler": fehler,
                "ordner": [{"pfad": p, "name": _sauber(name), "quelle": nr(p), "alben": zahl.get(p, 0), "stufe": stufen.get(p, self.OHNE_WAHL), "preis": preise.get(p)} for p, name in oben]}

    def _stufe_setzen(self, pfade, stufe):
        a = archiv_mod.einstellungen(self.hub.einstellungen.get("archiv"))
        for p in pfade:
            if stufe == "aus":
                a["musik"]["freigaben"].pop(p, None)
            else:
                a["musik"]["freigaben"][p] = {"gratis": True} if stufe == "gratis" else {}
        self.hub.einstellungen_aendern({"archiv": a})

    def fuer_eltern(self):
        d, frei = self.stand(), self._freigaben()
        eintraege = []
        for p, k in sorted(d["gekauft"].items(), key=lambda x: str(x[1].get("zeit")), reverse=True):
            x = self.alben().get(p)
            z = self._zeigen(x) if x else {"name": lied_name(p), "kuenstler": ""}
            eintraege.append({"pfad": p, "name": z["name"], "kuenstler": z["kuenstler"], "art": k.get("art"), "preis": k.get("preis"), "zeit": k.get("zeit"),
                              "geschenk": bool(k.get("geschenk"))})
        gratis = sum(1 for v in frei.values() if v.get("gratis"))
        return {"einstellungen": {k: v for k, v in self.e().items() if k not in ("hoerbuecher", "preise", "hoerbuch_preise")}, "aktiv": self.an(), "diamanten": bool(self.hub.diamanten and self.hub.diamanten.erlaubt()),
                "freigaben": len(frei), "gratis": gratis, "gekauft": eintraege, "leer": self.an() and not gratis and not d["gekauft"],
                "wunsch": [self._zeigen(self.alben()[p]) for p in d["wunsch"] if p in self.alben() and not self.frei(p)],
                "lieblinge": len(self._lieblinge()) if self.e()["an"] else 0}

    def einstellen(self, d):
        neu = dict(self.e(), **{k: v for k, v in (d if isinstance(d, dict) else {}).items() if k not in ("hoerbuecher", "preise", "hoerbuch_preise")})
        self.hub.einstellungen_aendern({"musikshop": pruefe(neu)})
        return self.fuer_eltern()

    def eltern_aktion(self, d):
        d = d if isinstance(d, dict) else {}
        was, jetzt = d.get("was"), self.hub.uhr()
        with self.hub.lock:
            if was == "lieblinge":                                           # beim Umstieg: was es schon gern hört, darf es behalten
                for p in self._lieblinge():
                    self._dazu(p, "lied", 0, "geschenk:%s" % p, geschenk=True)
            elif was == "stufe":                                             # aus, im Shop oder gratis - für einen oder viele Ordner
                pfade, stufe = d.get("pfade"), d.get("stufe")
                if stufe not in STUFEN or not isinstance(pfade, list) or not pfade or len(pfade) > WAHL_MAX or any(
                        not isinstance(p, str) or not p or hoerbuch.sauberer_pfad(p) != p or archiv_mod.oberster(p) != p for p in pfade):
                    raise ValueError("Diese Auswahl geht nicht.")
                self._stufe_setzen(pfade, stufe)
            elif was == "preis":                                             # 9.3.2: je Ordner, None = wieder der gemeinsame Preis
                pfad = d.get("pfad")
                if not isinstance(pfad, str) or not pfad or hoerbuch.sauberer_pfad(pfad) != pfad or archiv_mod.oberster(pfad) != pfad:
                    raise ValueError("Diese Auswahl geht nicht.")
                e = self.e()
                preise = {p: n for p, n in (e[self.PREISE] or {}).items() if p != pfad}
                if d.get("preis") is not None:
                    preise[pfad] = d["preis"]
                self.hub.einstellungen_aendern({"musikshop": pruefe(dict(e, **{self.PREISE: preise}))})
            elif was == "schenken":
                pfad = self._angebot(d.get("pfad"))
                if not self.frei(pfad):
                    self._dazu(pfad, self._art(pfad), 0, "geschenk:%s" % pfad, geschenk=True)
            elif was == "zurueck":                                           # Diamanten kommen zurück, die Musik ist wieder im Shop
                stand = self.stand()
                k = stand["gekauft"].get(d.get("pfad"))
                if not k:
                    raise ValueError("Das ist nicht mehr dabei.")
                if k.get("preis"):
                    konto, s = self.hub.diamanten, k["schluessel"]
                    if konto.finde(s):
                        konto.erstatten(jetzt, s, "%s Zurückgegeben: %s" % (self.SYMBOL, lied_name(d["pfad"])[:50]))
                    else:
                        konto.gutschreiben(jetzt, k["preis"], "%s Zurückgegeben: %s" % (self.SYMBOL, lied_name(d["pfad"])[:50]), self.QUELLE, "zurueck:" + s)
                    self.hub.meintag_verwaltung.spiegeln(jetzt)
                self._speichern(dict(stand, gekauft={p: x for p, x in stand["gekauft"].items() if p != d["pfad"]}))
            else:
                raise ValueError("Unbekannte Aktion.")
        return self.fuer_eltern()


class Hoerbuchshop(Musikshop):
    """Dasselbe für Hörbücher und Hörspiele. Der Katalog kommt aus einem eigenen Einlesen (medienarchiv.hoerbuecher_scannen)."""
    ART, APP, QUELLE, DATEI, WO, SYMBOL = "hoerbuch", "gute-nacht", "hoerbuchshop", "hoerbuchshop.json", "Hörbuch-Shop", "🎧"
    PREIS, PREISE = "hoerbuch", "hoerbuch_preise"
    OHNE_WAHL = "shop"

    def an(self):
        """Solange die Ordner noch nie eingelesen wurden, bleibt alles frei: Sonst stünde das Kind abends ohne Hörbuch da."""
        return bool(self.e()["hoerbuch_an"]) and self.hub.diamanten is not None and bool(self.hub.diamanten.erlaubt()) and bool(self._katalog().get("eintraege"))

    def _katalog(self):
        return self.hub.metadaten.daten["katalog"].get("hoerbuch") or {}

    def wahl(self):
        w = self.e()["hoerbuecher"]
        return w if isinstance(w, dict) else {}

    def _freigaben(self):
        wahl = self.wahl()
        oben = {archiv_mod.oberster(x["pfad"]) for x in self._katalog().get("eintraege") or []}
        return {p: {"gratis": True} if wahl.get(p) == "gratis" else {} for p in oben if wahl.get(p) != "aus"}

    def frei(self, pfad, alben=None):
        if self.wahl().get(archiv_mod.oberster(pfad)) == "aus":
            return False
        return super().frei(pfad, alben)

    def filtern(self, ergebnis):
        aus = {p for p, w in self.wahl().items() if w == "aus"}
        for k in ("ordner", "titel") if aus else ():
            ergebnis[k] = [x for x in ergebnis[k] if archiv_mod.oberster(x["pfad"]) not in aus]
        return super().filtern(ergebnis)

    def _wort(self, art):
        return "Hörbuch"

    def _art(self, pfad):
        if pfad in self.alben():
            return "album"
        raise ValueError("Das gibt es gerade nicht im %s." % self.WO)        # einzelne Kapitel gibt es nicht

    def album(self, pfad):
        return dict(super().album(pfad), preis_lied=None)

    def uebersicht(self):
        r = super().uebersicht()
        self.hub.medienarchiv.hoerbuecher_scannen()                          # neue Folgen findet der Fernseher von selbst, höchstens einmal am Tag
        return dict(r, preis_album=self.e()["hoerbuch"], preis_lied=None) if r["an"] else r

    def _lieblinge(self):
        """Was das Kind zuletzt gehört hat: Beim Umstieg darf es diese Hörbücher behalten."""
        alle = daten.lies_json(self.hub._pfad("hoerbuch.json")) or {}
        titel = sorted((alle.get(self.APP + "#fortschritt") or {}).items(), key=lambda x: str(x[1].get("zeit")), reverse=True)
        alben, frei = self.alben(), self._freigaben()
        buecher = (self.album_von(p, alben) for p, _ in titel if archiv_mod.oberster(p) in frei)
        return [p for p in dict.fromkeys(buecher) if p and not self.frei(p, alben)]

    def _link(self):
        return (self.hub.app(self.APP) or {}).get("start") or ""

    def _obere(self):
        if not self._link():
            return []
        l = hoerbuch.liste(self._link(), "")
        return [(x["pfad"], x["name"]) for x in l["ordner"] + l["titel"]]

    def stufen(self):
        wahl = self.wahl()
        return {p: wahl.get(p, "shop") for p in {archiv_mod.oberster(x["pfad"]) for x in self._katalog().get("eintraege") or []} | set(wahl)}

    def _stufe_setzen(self, pfade, stufe):
        wahl = dict(self.wahl())
        for p in pfade:
            wahl.pop(p, None)
            if stufe != "shop":
                wahl[p] = stufe
        self.hub.einstellungen_aendern({"musikshop": pruefe(dict(self.e(), hoerbuecher=wahl))})

    def fuer_eltern(self):
        self.hub.medienarchiv.hoerbuecher_scannen()
        e, kat = self.e(), self._katalog()
        return dict(super().fuer_eltern(), eingerichtet=bool(self._link()), lieblinge=len(self._lieblinge()) if e["hoerbuch_an"] else 0,
                    scan={"laeuft": self.hub.medienarchiv.hoerbuecher_liest(), "zeit": kat.get("zeit"), "anzahl": len(kat.get("eintraege") or [])})

    def eltern_aktion(self, d):
        if isinstance(d, dict) and d.get("was") == "lieblinge":
            with self.hub.lock:
                for p in self._lieblinge():
                    self._dazu(p, "album", 0, "geschenk:%s" % p, geschenk=True)
            return self.fuer_eltern()
        if isinstance(d, dict) and d.get("was") == "einlesen":
            self.hub.medienarchiv.hoerbuecher_scannen(neu=True)
            return self.fuer_eltern()
        return super().eltern_aktion(d)
