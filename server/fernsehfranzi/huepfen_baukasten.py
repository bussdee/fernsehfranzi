"""Franzi hüpft – Baukasten: Level, Farbkarten, Kacheln, Texturen, Kachel-Sets, Figuren, Kinder-Level.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import json
import logging
import os
import time
from . import bilder as bilder_mod
from . import daten
from . import huepfen_figuren as hfig_mod
from . import huepfen_level as huepfen_mod
from . import huepfen_sets as hsets_mod

log = logging.getLogger("fernsehfranzi.hub")


class HuepfenBaukasten:
    def __init__(self, hub):
        self.hub = hub

    # ------------------------------------------------------------ Hilfen
    # 8.0.104: eigene Level für „Franzi hüpft“ als Farbkarte (PNG) im Datenordner
    def huepfen_ordner(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "level"))

    def huepfen_level_liste(self):
        """Für Eltern: Datei, Name, Prüfergebnis. Für den Fernseher zusätzlich die Karte (siehe huepfen_level_tv)."""
        aus, info, kacheln = [], self.hub.huepfen_level_info(), self.hub.huepfen_kacheln()
        for datei in huepfen_mod.liste(self.hub.huepfen_ordner()):
            p = self._huepfen_level_lesen(datei, kacheln)
            aus.append({"datei": datei, "name": p.get("name") or huepfen_mod.anzeigename(datei), "breite": p["breite"], "fehler": p["fehler"],
                        "hinweise": p["hinweise"], "karte": p["karte"], "eigen": p.get("eigen", {}),
                        "format": "json" if datei.endswith(".json") else "png", "aus": bool((info.get(datei) or {}).get("aus")),
                        "set": (info.get(datei) or {}).get("set", ""), "vorschau": p.get("roh"),
                        "ziele": p.get("ziele", {}), "weiter": p.get("weiter", ""), "kind": bool((info.get(datei) or {}).get("kind")),
                        "ebenen": p.get("ebenen", {})})
        return aus

    def _huepfen_level_lesen(self, datei, kacheln=None):
        kacheln = self.hub.huepfen_kacheln() if kacheln is None else kacheln
        with open(os.path.join(self.hub.huepfen_ordner(), datei), "rb") as f:
            inhalt = f.read()
        return huepfen_mod.json_lesen(inhalt, kacheln) if datei.endswith(".json") else huepfen_mod.pruefe(inhalt, kacheln)

    def huepfen_level_tv(self):
        # 8.0.163: erst die Level der Eltern, dann die des Kindes (je in ihrer Reihenfolge) - das Menü zeigt sie in Gruppen
        level = [{"name": l["name"], "karte": l["karte"], "eigen": l["eigen"], "set": l["set"], "datei": l["datei"], "ziele": l["ziele"], "weiter": l["weiter"],
                  "ebenen": l["ebenen"], "kind": l["kind"]}
                 for l in self.hub.huepfen_level_liste() if l["karte"] and not l["aus"]]
        return sorted(level, key=lambda l: l["kind"])

    def huepfen_level_editor_laden(self, datei):
        """Karte zum Bearbeiten (auch mit Fehlern) und die Bausteine (eigene Kacheln) dazu."""
        datei = self.hub._level_datei(datei)
        p = self._huepfen_level_lesen(datei)
        if not p.get("roh"):
            raise ValueError("Dieses Level lässt sich nicht öffnen: " + " ".join(p["fehler"]))
        return {"datei": datei, "name": p.get("name") or huepfen_mod.anzeigename(datei), "karte": p["roh"],
                "fehler": p["fehler"], "hinweise": p["hinweise"], "ziele": p.get("ziele", {}), "weiter": p.get("weiter", ""),
                "ebenen": p.get("ebenen", {}), "set": (self.hub.huepfen_level_info().get(datei) or {}).get("set", "")}   # 8.0.163

    def huepfen_level_editor_speichern(self, datei, name, karte, ziele=None, weiter="", ebenen=None, set_id=None):
        """Neues Level (datei leer) oder Änderung. Gespeichert wird auch mit Fehlern (Entwurf) - der Fernseher zeigt
        nur fehlerfreie Level. Eine Farbkarte (PNG), die im Editor geändert wird, wird zur JSON-Datei mit derselben Nummer."""
        kacheln = self.hub.huepfen_kacheln()
        name = str(name or "").strip()[:40] or "Level"
        inhalt = huepfen_mod.json_bauen(name, karte, kacheln, ziele, weiter, ebenen)
        if set_id and not hsets_mod.holen(self.hub.huepfen_set_wurzel(), str(set_id)):     # 8.0.163: vor dem Schreiben prüfen
            raise ValueError("Dieses Kachel-Set gibt es nicht.")
        with self.hub.lock:
            os.makedirs(self.hub.huepfen_ordner(), exist_ok=True)
            vorhanden = huepfen_mod.liste(self.hub.huepfen_ordner())
            info = self.hub.huepfen_level_info()
            if datei:
                datei = self.hub._level_datei(datei)
                nr = int(datei[:2])
            else:
                if len(vorhanden) >= huepfen_mod.ANZAHL_MAX:
                    raise ValueError("Es sind schon %d Level da – bitte erst eins löschen." % huepfen_mod.ANZAHL_MAX)
                nr = max([int(n[:2]) for n in vorhanden] + [0]) + 1
                if nr > 99:
                    raise ValueError("Zu viele Level - bitte alte löschen.")
            neu = huepfen_mod.dateiname(nr, name, "json")
            if neu != datei and neu in vorhanden:
                raise ValueError("Es gibt schon ein Level mit diesem Namen.")
            ziel = os.path.join(self.hub.huepfen_ordner(), neu)
            with open(ziel + ".neu", "wb") as f:
                f.write(inhalt)
            os.replace(ziel + ".neu", ziel)
            if datei and datei != neu:
                os.remove(os.path.join(self.hub.huepfen_ordner(), datei))
                if datei in info:
                    info[neu] = info.pop(datei)
                    self.hub._level_info_schreiben(info)
        if set_id is not None:                                            # 8.0.163: Kachel-Set direkt aus dem Editor (None = unverändert)
            self.huepfen_level_set(neu, set_id)
        p = huepfen_mod.json_lesen(inhalt, kacheln)
        log.info("Franzi hüpft: Level %s im Editor gespeichert.", neu)
        return {"datei": neu, "fehler": p["fehler"], "hinweise": p["hinweise"]}

    def huepfen_kind_darf(self):
        w = daten.lies_json(self.hub._pfad(os.path.join("spiele", "huepfen", "kind.json")), {}) or {}
        return bool(w.get("darf", True)) if isinstance(w, dict) else True

    def huepfen_kind_bauen(self, darf):
        daten.schreibe_json(self.hub._pfad(os.path.join("spiele", "huepfen", "kind.json")), {"darf": bool(darf)})
        return {"darf": bool(darf)}

    def huepfen_kind_level(self):
        info = self.hub.huepfen_level_info()
        level = []
        for l in self.hub.huepfen_level_liste():
            if info.get(l["datei"], {}).get("kind"):
                try:
                    e = self.hub.huepfen_level_editor_laden(l["datei"])
                except ValueError:
                    continue
                level.append({"datei": e["datei"], "name": e["name"], "karte": e["karte"], "fehler": e["fehler"], "ebenen": e["ebenen"]})
        return {"darf": self.hub.huepfen_kind_darf(), "level": level, "max": self.hub.KIND_LEVEL_MAX}

    def huepfen_kind_speichern(self, datei="", name="", karte=None, ebenen=None):
        if not self.hub.huepfen_kind_darf():
            raise ValueError("Level bauen ist gerade ausgeschaltet.")
        info = self.hub.huepfen_level_info()
        datei = str(datei or "")
        if datei and not info.get(datei, {}).get("kind"):
            raise ValueError("Dieses Level darfst du nicht ändern.")
        if not datei and sum(1 for v in info.values() if v.get("kind")) >= self.hub.KIND_LEVEL_MAX:
            raise ValueError("Es sind schon %d eigene Level da – lösch erst eins." % self.hub.KIND_LEVEL_MAX)
        if not isinstance(karte, list) or not karte or not all(isinstance(z, str) for z in karte):
            raise ValueError("Das Level ist leer.")
        erlaubt = set(" #=-*MhkWJHAVxI^~sBgSZfD" "m/\\GQUPLEoO" "iY" "K?!%uRCd")   # Kinder-Editor (8.0.150/151: ohne Ausgang, Deko, eigene Kacheln; 8.0.152 Igel, Spuckblume; 8.0.155/156)
        ebenen = ebenen if isinstance(ebenen, dict) else {}
        if any(set(z) - erlaubt for k in [karte, *[e for e in ebenen.values() if isinstance(e, list)]] for z in k if isinstance(z, str)):
            raise ValueError("Unbekannter Baustein im Level.")
        name = " ".join(str(name or "").split())[:30] or "Mein Level"
        # gleicher Name bei einem anderen Level schon da: Nummer anhängen (8.0.152: auch beim Umbenennen)
        vorhanden = {self._huepfen_level_lesen(d).get("name") for d in huepfen_mod.liste(self.hub.huepfen_ordner()) if d != datei}
        basis, n = name, 2
        while name in vorhanden:
            name, n = "%s %d" % (basis[:26], n), n + 1
        r = self.hub.huepfen_level_editor_speichern(datei, name, karte, ebenen=ebenen)
        r["name"] = name
        info = self.hub.huepfen_level_info()
        info.setdefault(r["datei"], {})["kind"] = True
        self.hub._level_info_schreiben(info)
        return r

    def huepfen_kind_loeschen(self, datei):
        if not self.hub.huepfen_level_info().get(str(datei or ""), {}).get("kind"):
            raise ValueError("Dieses Level darfst du nicht löschen.")
        self.hub.huepfen_level_loeschen(datei)

    # ------------------------------------------------------------ 8.0.151: Highscores je Level
    HIGHSCORE_PLAETZE = 10

    def _highscore_pfad(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "highscores.json"))

    def huepfen_highscores(self):
        """{level: [{name, punkte, zeit, sterne, extras, datum}, ...]} - je Level die besten zuerst."""
        d = daten.lies_json(self._highscore_pfad(), {}) or {}
        if not isinstance(d, dict):
            return {}
        return {k: [e for e in v if isinstance(e, dict)][:self.HIGHSCORE_PLAETZE]
                for k, v in d.items() if self.hub.LEVEL_SCHLUESSEL.match(str(k)) and isinstance(v, list)}

    @staticmethod
    def _ganz(wert, hoechstens):
        if isinstance(wert, bool) or not isinstance(wert, (int, float)) or wert != wert:
            raise ValueError("Ungültiger Wert.")
        return max(0, min(hoechstens, int(wert)))

    def huepfen_highscore_eintragen(self, level, name, punkte, zeit, sterne=0, extras=0):
        """Neuer Eintrag (Name vom Kind am Fernseher). Gibt Platz (1-10, 0 = nicht drin) und die Liste zurück."""
        level = str(level or "")
        if not self.hub.LEVEL_SCHLUESSEL.match(level):
            raise ValueError("Unbekanntes Level.")
        name = " ".join(str(name or "").split())[:16]
        if not name:
            raise ValueError("Bitte einen Namen eingeben.")
        eintrag = {"name": name, "punkte": self._ganz(punkte, 1_000_000), "zeit": self._ganz(zeit, 24 * 3600),
                   "sterne": self._ganz(sterne, 10_000), "extras": self._ganz(extras, 1_000),
                   "datum": self.hub.uhr().strftime("%Y-%m-%d")}
        with self.hub.lock:
            alle = self.huepfen_highscores()
            liste = alle.get(level, []) + [eintrag]
            liste.sort(key=lambda e: (-e.get("punkte", 0), e.get("zeit", 0)))   # gleiche Punkte: schneller vorn
            liste = liste[:self.HIGHSCORE_PLAETZE]
            alle[level] = liste
            daten.schreibe_json(self._highscore_pfad(), alle)
        platz = next((i + 1 for i, e in enumerate(liste) if e is eintrag), 0)
        return {"platz": platz, "liste": liste}

    def huepfen_highscores_loeschen(self, level=""):
        """Eltern: Highscores eines Levels (oder alle) löschen."""
        with self.hub.lock:
            alle = self.huepfen_highscores() if level else {}
            alle.pop(str(level), None)
            daten.schreibe_json(self._highscore_pfad(), alle)

    def huepfen_level_kopieren(self, datei):
        l = self.hub.huepfen_level_editor_laden(datei)
        return self.hub.huepfen_level_editor_speichern("", (l["name"] + " Kopie")[:40], l["karte"], l["ziele"], l["weiter"], l.get("ebenen"))

    def huepfen_level_verschieben(self, datei, richtung):
        """Reihenfolge = Nummer im Dateinamen; tauscht mit dem Nachbarn (richtung -1 hoch, +1 runter).
        8.0.163: Nachbar = nächstes Level derselben Gruppe (Eltern-Level / Kinder-Level) - die Liste zeigt sie getrennt."""
        with self.hub.lock:
            datei = self.hub._level_datei(datei)
            alle = huepfen_mod.liste(self.hub.huepfen_ordner())
            info = self.hub.huepfen_level_info()
            kind = lambda d: bool((info.get(d) or {}).get("kind"))   # noqa: E731
            i = alle.index(datei)
            schritt = 1 if int(richtung or 0) > 0 else -1
            j = i + schritt
            while 0 <= j < len(alle) and kind(alle[j]) != kind(datei):
                j += schritt
            if not 0 <= j < len(alle):
                return {"level": alle}
            a, b = alle[i], alle[j]
            zwischen = "99-zwischen-" + a[3:]
            self.hub._level_umbenennen(a, zwischen, info)
            self.hub._level_umbenennen(b, a[:2] + b[2:], info)
            self.hub._level_umbenennen(zwischen, b[:2] + a[2:], info)
            self.hub._level_info_schreiben(info)
            return {"level": huepfen_mod.liste(self.hub.huepfen_ordner())}

    def huepfen_level_aktiv(self, datei, an):
        with self.hub.lock:
            datei = self.hub._level_datei(datei)
            info = self.hub.huepfen_level_info()
            e = info.setdefault(datei, {})
            if an:
                e.pop("aus", None)
            else:
                e["aus"] = True
            self.hub._level_info_schreiben({k: v for k, v in info.items() if v})

    # 8.0.125: Kachel-Sets (eigene Bilder der Eltern) und je Level das Set (auch für die eingebauten: „eingebaut-<nr>“)
    def huepfen_set_wurzel(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "sets"))

    def huepfen_sets(self):
        return hsets_mod.liste(self.hub.huepfen_set_wurzel())

    def huepfen_set_anlegen(self, name, zip_pfad):
        os.makedirs(self.hub.huepfen_set_wurzel(), exist_ok=True)
        with self.hub.lock:
            s = hsets_mod.anlegen(self.hub.huepfen_set_wurzel(), name, zip_pfad)
        log.info("Franzi hüpft: Kachel-Set %s „%s“ angelegt (%d Bilder, Vorlage %s).", s["id"], s["name"], len(s["dateien"]), s["vorlage"] or "-")
        return s

    def huepfen_set_leer(self, name):                              # 8.0.139
        os.makedirs(self.hub.huepfen_set_wurzel(), exist_ok=True)
        with self.hub.lock:
            return hsets_mod.leer_anlegen(self.hub.huepfen_set_wurzel(), name)

    def huepfen_set_rollen_bild(self, sid, rolle, daten_png, bilder=None):       # 8.0.139, 8.0.158: Bilder im Streifen
        with self.hub.lock:
            return hsets_mod.rollen_bild(self.hub.huepfen_set_wurzel(), str(sid or ""), str(rolle or ""), daten_png, bilder)

    def huepfen_set_aendern(self, sid, rollen=None, himmel=None, name=None, bilder=None):
        with self.hub.lock:
            return hsets_mod.aendern(self.hub.huepfen_set_wurzel(), str(sid or ""), rollen, himmel, name, bilder)

    def huepfen_set_loeschen(self, sid):
        with self.hub.lock:
            hsets_mod.loeschen(self.hub.huepfen_set_wurzel(), str(sid or ""))
            info = self.hub.huepfen_level_info()
            for k in [k for k, v in info.items() if v.get("set") == sid]:
                info[k].pop("set", None)
            daten.schreibe_json(self.hub._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)

    def huepfen_set_bild(self, sid, datei):
        return hsets_mod.bild_pfad(self.hub.huepfen_set_wurzel(), sid, datei)

    def huepfen_level_info(self):
        info = daten.lies_json(self.hub._pfad(os.path.join("spiele", "huepfen", "level-info.json")), {}) or {}
        return {k: v for k, v in info.items() if isinstance(v, dict)} if isinstance(info, dict) else {}

    def huepfen_level_set(self, level, sid):
        level, sid = str(level or ""), str(sid or "")
        if not self.hub.LEVEL_SCHLUESSEL.match(level):
            raise ValueError("Unbekanntes Level.")
        if sid and not hsets_mod.holen(self.hub.huepfen_set_wurzel(), sid):
            raise ValueError("Dieses Kachel-Set gibt es nicht.")
        with self.hub.lock:
            info = self.hub.huepfen_level_info()
            eintrag = info.setdefault(level, {})
            if sid:
                eintrag["set"] = sid
            else:
                eintrag.pop("set", None)
            daten.schreibe_json(self.hub._pfad(os.path.join("spiele", "huepfen", "level-info.json")), info)
        return info

    def huepfen_sets_tv(self):
        return {"sets": [hsets_mod.fuer_spiel(s) for s in self.hub.huepfen_sets()], "level_info": self.hub.huepfen_level_info(),
                "gegner_groessen": self.huepfen_gegner_groessen()}

    # 8.0.163: Größe der Gegner-Bilder je Art (50-200 %) - gilt in allen Leveln, gleich woher das Bild kommt
    GEGNER = ("schnecke", "biene", "frosch", "igel", "spuckblume", "samen")

    def _gegner_pfad(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "gegner.json"))

    def huepfen_gegner_groessen(self):
        w = daten.lies_json(self._gegner_pfad(), {}) or {}
        w = w if isinstance(w, dict) else {}
        aus = {}
        for n in self.GEGNER:
            try:
                f = float(w.get(n, 1))
            except (TypeError, ValueError):
                f = 1.0
            aus[n] = min(2.0, max(0.5, f))
        return aus

    def huepfen_gegner_groesse(self, name, faktor):
        if name not in self.GEGNER:
            raise ValueError("Unbekannter Gegner.")
        try:
            f = round(min(2.0, max(0.5, float(faktor))), 2)
        except (TypeError, ValueError):
            raise ValueError("Größe bitte als Zahl (0.5 bis 2).")
        with self.hub.lock:
            w = self.huepfen_gegner_groessen()
            w[name] = f
            daten.schreibe_json(self._gegner_pfad(), {k: v for k, v in w.items() if v != 1})
        return w

    # 8.0.127: austauschbare Spielfigur (ZIP der Eltern) - figur.json im huepfen-Ordner hält die gewählte
    def huepfen_figur_wurzel(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "figuren"))

    def huepfen_figuren(self):
        return hfig_mod.liste(self.hub.huepfen_figur_wurzel())

    def huepfen_figur_wahl(self):
        w = daten.lies_json(self.hub._pfad(os.path.join("spiele", "huepfen", "figur.json")), {}) or {}
        aktiv = w.get("aktiv", "") if isinstance(w, dict) else ""
        return {"aktiv": aktiv if hfig_mod.holen(self.hub.huepfen_figur_wurzel(), aktiv) else "",
                "kind_waehlt": bool(w.get("kind_waehlt", True)) if isinstance(w, dict) else True}

    def huepfen_figur_waehlen(self, aktiv=None, kind_waehlt=None):
        w = self.hub.huepfen_figur_wahl()
        if aktiv is not None:
            aktiv = str(aktiv or "")
            if aktiv and not hfig_mod.holen(self.hub.huepfen_figur_wurzel(), aktiv):
                raise ValueError("Diese Figur gibt es nicht.")
            w["aktiv"] = aktiv
        if kind_waehlt is not None:
            w["kind_waehlt"] = bool(kind_waehlt)
        daten.schreibe_json(self.hub._pfad(os.path.join("spiele", "huepfen", "figur.json")), w)
        return w

    def huepfen_figur_anlegen(self, name, zip_pfad):
        os.makedirs(self.hub.huepfen_figur_wurzel(), exist_ok=True)
        with self.hub.lock:
            alle = hfig_mod.anlegen_alle(self.hub.huepfen_figur_wurzel(), name, zip_pfad)   # 8.0.157: auch mehrere
        for s in alle:
            log.info("Franzi hüpft: Figur %s „%s“ angelegt (%d Bilder, Posen %s).", s["id"], s["name"], len(s["dateien"]), ",".join(s["posen"]))
        return alle

    def huepfen_figur_aendern(self, fid, posen=None, name=None, groesse=None):
        with self.hub.lock:
            return hfig_mod.aendern(self.hub.huepfen_figur_wurzel(), str(fid or ""), posen, name, groesse)

    def huepfen_figur_loeschen(self, fid):
        with self.hub.lock:
            hfig_mod.loeschen(self.hub.huepfen_figur_wurzel(), str(fid or ""))

    def huepfen_figur_bild(self, fid, datei):
        return hfig_mod.bild_pfad(self.hub.huepfen_figur_wurzel(), fid, datei)

    def huepfen_figuren_tv(self):
        return dict(self.hub.huepfen_figur_wahl(), figuren=[hfig_mod.fuer_spiel(s) for s in self.hub.huepfen_figuren()])

    # 8.0.118: Kachel-Baukasten - eigene Kacheln (Bild, Farbe, Art) in spiele/huepfen/kacheln/
    def huepfen_kachel_ordner(self):
        return self.hub._pfad(os.path.join("spiele", "huepfen", "kacheln"))

    def huepfen_kacheln(self):
        try:
            with open(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), encoding="utf-8") as f:
                liste = json.load(f)
        except (OSError, ValueError):
            return []
        return [k for k in liste if isinstance(k, dict) and huepfen_mod.EIGEN_ID.match(str(k.get("id", "")))
                and k.get("art") in huepfen_mod.ARTEN][:huepfen_mod.EIGEN_MAX]

    def huepfen_kachel_speichern(self, name, farbe, art, bild=None, kid=None, bilder=None):
        """Neue Kachel (mit Bild) oder Änderung einer vorhandenen (kid; Bild optional)."""
        kacheln = self.hub.huepfen_kacheln()
        name = str(name or "").strip()[:30] or "Kachel"
        if art not in huepfen_mod.ARTEN:
            raise ValueError("Unbekannte Art.")
        rgb = huepfen_mod.hex_farbe(farbe)
        if kid is not None and not any(k["id"] == kid for k in kacheln):
            raise ValueError("Diese Kachel gibt es nicht.")
        fehler = huepfen_mod.farbe_frei(rgb, kacheln, ausser=kid)
        if fehler:
            raise ValueError(fehler)
        if bild is not None:
            art_, b, h = bilder_mod.art_und_groesse(bild)
            if art_ != "png":
                raise ValueError("Bitte ein PNG-Bild (gern mit durchsichtigem Hintergrund).")
            n = bilder_mod.streifen_pruefen(b, h, bilder or 1)          # 8.0.158: Bildstreifen (Animation)
            if not (8 <= b // n <= 512 and 8 <= h <= 512) or len(bild) > 512 * 1024:
                raise ValueError("Das Bild sollte zwischen 8 und 512 Pixel groß sein (höchstens 512 KB).")
        elif kid is None:
            raise ValueError("Bitte ein Bild für die Kachel wählen.")
        elif bilder is not None:                                       # nur die Zahl ändern - am vorhandenen Bild prüfen
            vorhanden = self.huepfen_kachel_bild(kid) or b""
            _, b, h = bilder_mod.art_und_groesse(vorhanden[:65536]) if vorhanden else ("", 0, 0)
            bilder_mod.streifen_pruefen(b, h, bilder)
        if kid is None:
            if len(kacheln) >= huepfen_mod.EIGEN_MAX:
                raise ValueError("Es sind schon %d eigene Kacheln da." % huepfen_mod.EIGEN_MAX)
            nr = max([int(k["id"][1:]) for k in kacheln] + [0]) + 1
            kid = "k%d" % nr
            kacheln.append({"id": kid})
        k = next(k for k in kacheln if k["id"] == kid)
        k.update({"name": name, "farbe": "#%02x%02x%02x" % rgb, "art": art})
        if bilder is not None:
            k["bilder"] = bilder_mod.streifen_zahl(bilder)
        os.makedirs(self.huepfen_kachel_ordner(), exist_ok=True)
        if bild is not None:
            with open(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"), "wb") as f:
                f.write(bild)
            k["stand"] = int(time.time())
        daten.schreibe_json(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), kacheln)
        log.info("Franzi hüpft: Kachel %s (%s, %s) gespeichert.", kid, name, art)
        return k

    def huepfen_kachel_loeschen(self, kid):
        kacheln = self.hub.huepfen_kacheln()
        if not any(k["id"] == kid for k in kacheln):
            raise ValueError("Diese Kachel gibt es nicht.")
        daten.schreibe_json(os.path.join(self.huepfen_kachel_ordner(), "kacheln.json"), [k for k in kacheln if k["id"] != kid])
        try:
            os.remove(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"))
        except OSError:
            pass
        log.info("Franzi hüpft: Kachel %s gelöscht.", kid)

    def huepfen_kachel_bild(self, kid):
        if not huepfen_mod.EIGEN_ID.match(str(kid)) or not any(k["id"] == kid for k in self.hub.huepfen_kacheln()):
            return None
        try:
            with open(os.path.join(self.huepfen_kachel_ordner(), kid + ".png"), "rb") as f:
                return f.read()
        except OSError:
            return None

    def huepfen_level_speichern(self, name, inhalt):
        if len(inhalt) > huepfen_mod.MAX_BYTES:
            raise ValueError("Die Farbkarte ist zu groß (höchstens 512 KB).")
        p = huepfen_mod.pruefe(inhalt, self.hub.huepfen_kacheln())
        if p["fehler"]:
            raise ValueError("Farbkarte nicht übernommen: " + " ".join(p["fehler"]))
        vorhanden = huepfen_mod.liste(self.hub.huepfen_ordner())
        if len(vorhanden) >= huepfen_mod.ANZAHL_MAX:
            raise ValueError("Es sind schon %d Level da – bitte erst eins löschen." % huepfen_mod.ANZAHL_MAX)
        nr = max([int(n[:2]) for n in vorhanden] + [0]) + 1
        if nr > 99:
            raise ValueError("Zu viele Level - bitte alte löschen.")
        datei = huepfen_mod.dateiname(nr, name)
        os.makedirs(self.hub.huepfen_ordner(), exist_ok=True)
        with open(os.path.join(self.hub.huepfen_ordner(), datei), "wb") as f:
            f.write(inhalt)
        log.info("Franzi hüpft: Level %s gespeichert (%d × %d).", datei, p["breite"], p["hoehe"])
        return {"datei": datei, "hinweise": p["hinweise"]}

    def huepfen_level_loeschen(self, datei):
        datei = str(datei or "")
        if datei not in huepfen_mod.liste(self.hub.huepfen_ordner()):
            raise ValueError("Dieses Level gibt es nicht.")
        os.remove(os.path.join(self.hub.huepfen_ordner(), datei))
        info = self.hub.huepfen_level_info()
        if info.pop(datei, None) is not None:
            self.hub._level_info_schreiben(info)
        log.info("Franzi hüpft: Level %s gelöscht.", datei)
