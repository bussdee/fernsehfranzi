"""Franzi als Haustier – Zustand, Pflege, Shop, Erlebnisse, Test-Umgebung.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import copy
import logging
from . import daten
from . import franzi as franzi_mod
from . import franzi_schule as schule_mod
from . import laerm as laerm_mod
from . import meintag as meintag_mod
from . import neuigkeiten as neuigkeiten_mod
from . import sprueche as sprueche_mod
from . import zeitkonto
from datetime import datetime
from datetime import timedelta

log = logging.getLogger("fernsehfranzi.hub")


class FranziWelt:
    def __init__(self, hub):
        self.hub = hub
        self._neues_pfad = hub._pfad("franzi-neues.json")
        self._bitte = None                                   # 9.0.11: läuft gerade Franzis Bitte um Nachtruhe? {"bis", "laut"}

    # ------------------------------------------------------------ 6.9: Franzi als Haustier + Sterne-Shop
    def franzi(self):
        return franzi_mod.einstellungen(self.hub.einstellungen.get("franzi"))

    def franzi_jetzt(self):
        """8.0.59: Für die Franzi-Testumgebung der Eltern: Stimmung, Farbe, Kleidung, Raum und Größe wie gerade am Fernseher."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            z = franzi_mod.altern(franzi_mod._vollstaendig(self.hub.franzi_zustand, jetzt), jetzt)
            an = list(z.get("angezogen") or [])
            farbe = next((x.split("-", 1)[1] for x in an if x in ("kleid-blau", "kleid-gruen", "kleid-lila", "kleid-gold")), "grau")
            return {"stimmung": franzi_mod.stimmung(z, jetzt), "farbe": farbe, "kleidung": [x for x in an if x.startswith("kleid-")],
                    "raum": z.get("raum"), "groesse": "1" if "franzi-wachsen-1" in an else ""}

    def franzi_laune(self):
        """8.0.205: welche Laune die Eltern Franzi gerade vorgeben (und welche es gibt)."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            return franzi_mod.laune_info(franzi_mod._vollstaendig(self.hub.franzi_zustand, jetzt), jetzt)

    def franzi_laune_setzen(self, art, minuten):
        jetzt = self.hub.uhr()
        with self.hub.lock:
            self.hub.franzi_zustand = franzi_mod.laune_setzen(self.hub.franzi_zustand, jetzt, art, minuten)
            daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
            info = franzi_mod.laune_info(self.hub.franzi_zustand, jetzt)
        log.info("Franzi: Laune %s (%s Minuten).", art or "beendet", minuten if art else "-")
        return info

    def franzi_sichtbar(self):
        """8.0.39: Darf Franzi am Fernseher zu sehen sein? Nur wenn sie an ist, ihre Kachel nicht ausgeblendet ist und sie
        nicht auf Abenteuerreise ist. Sonst verschwindet sie überall (Startseite, Schoner, Mein Tag, Musik, Filme …)."""
        if not self.hub.franzi()["aktiv"]:
            return False
        kachel = next((e for e in self.hub.spielzimmer() if e["id"] == "spiel-franzi"), {})
        if not kachel.get("aktiv", True):
            return False
        jetzt = self.hub.uhr()
        ferien = self.hub._ferien_heute(jetzt)
        with self.hub.lock:
            z = self.hub.franzi_zustand
            if not isinstance(z, dict):
                return True
            return not (z.get("abenteuer") or self._in_der_schule(z, jetzt, ferien))

    def nachtzimmer(self):
        """v10: was das Nachtbild bei „Gute Nacht“ braucht - ihr Zimmer mit Möbeln; ohne Franzi bleibt der Sternenhimmel."""
        if not self.hub.franzi()["aktiv"]:
            return {"aktiv": False}
        da = self.franzi_sichtbar()
        with self.hub.lock:
            z = self.hub.franzi_zustand if isinstance(self.hub.franzi_zustand, dict) else {}
            raum = z.get("raum") if z.get("raum") in franzi_mod.NACHT_RAEUME else franzi_mod.NACHT_RAEUME[0]
            symbole = {k[0]: k[3] for k in franzi_mod.KATALOG}
            dinge = [[i, *v[:3], symbole.get(i, "")] for i, v in ((z.get("zimmer") or {}).get(raum) or {}).items() if isinstance(v, (list, tuple)) and len(v) >= 3]
            gewachsen = franzi_mod.wachstum(z, self.hub.uhr()) if z else {}
        return {"aktiv": True, "da": da, "raum": raum, "dinge": sorted(dinge, key=lambda d: d[3]), "wachstum": gewachsen, "poster": self.hub.abenteuer.poster()}

    def _bleibt_daheim(self, z, jetzt):
        """Krank geht Franzi nicht in die Schule - auch nicht mit der Laune „krank“ oder „traurig“ (9.0.10: sonst kann sie niemand trösten)."""
        return bool(franzi_mod.krank(z, jetzt)) or franzi_mod.laune(z, jetzt) in ("krank", "traurig")

    def _in_der_schule(self, z, jetzt, ferien):
        """8.0.234: Franzi ist an Schultagen 8–12 Uhr in der Schule (nur, wenn sie gewachsen ist)."""
        return schule_mod.in_der_schule(self._schul_einst(jetzt), z, jetzt, ferien, self._bleibt_daheim(z, jetzt))

    def _franzi_sterne(self, jetzt):
        return self.hub.diamanten.verfuegbar

    def _schul_einst(self, jetzt):
        """8.0.240: Einstellungen für die Schule samt Franzis Level (Schule erst ab Level 25)."""
        return dict(self.hub.franzi(), _level=meintag_mod.level(self.hub.diamanten.verdient), _klasse=self.hub.lernort.klasse())

    def _franzi_level(self, jetzt):
        """6.9.37: Level-Belohnungen (bis Level 4 Gegenstände, dann Räume) - gesagt beim nächsten Besuch."""
        if not self.hub.franzi()["aktiv"]:
            return
        stufe = meintag_mod.level(self.hub.diamanten.verdient)
        self.hub.franzi_zustand, neu = franzi_mod.level_belohnen(self.hub.franzi_zustand, jetzt, stufe, self.hub.diamanten.sammeltage)
        if neu:
            log.info("Franzi: Level %d - neu: %s.", stufe, ", ".join(neu))

    LAGE_S = 600                                              # 8.0.300: Lage höchstens alle 10 Minuten neu (Spielelisten, Kalender)

    def _gespraech_lage(self, jetzt):
        merk = getattr(self, "_lage_merk", None)
        if merk and merk[0] == jetzt.strftime("%Y-%m-%d %H") and abs((jetzt - merk[1]).total_seconds()) < self.LAGE_S:
            return dict(merk[2], stunde=jetzt.hour)
        lage = self._gespraech_lage_neu(jetzt)
        self._lage_merk = (jetzt.strftime("%Y-%m-%d %H"), jetzt, lage)
        return lage

    def _gespraech_lage_neu(self, jetzt):
        """8.0.287: Worüber Franzi im Gespräch reden kann - laufende Routine (nächster Schritt) und was heute schon geschafft ist."""
        lage = {"routine": None, "geschafft": None, "stunde": jetzt.hour, "termin": None, "vorfreude": None, "retro": None}
        try:                                                 # 8.0.298: zuletzt gespieltes Retro-Spiel (heute oder gestern)
            gestern = (jetzt - timedelta(days=1)).strftime("%Y%m%d")
            zuletzt = max(self.hub.retro_spiele(), key=lambda s: s.get("zuletzt") or "", default=None)
            if zuletzt and (zuletzt.get("zuletzt") or "")[:8] >= gestern:
                lage["retro"] = zuletzt["name"][:60]
            heute = self.hub.retro_welt.franzi_lage(jetzt)    # 8.1: wie lange heute (ab 5 min)
            if heute:
                lage["retro_heute"] = {"name": heute["name"], "min": heute["min"]}
        except Exception:                                    # noqa: BLE001 - Spielelisten sind nur Zugabe
            pass
        try:                                                 # 8.0.294: Kalender - heute noch ein Termin, bald etwas Schönes
            k = self.hub.kalender_tv()
            heute = next((t["ereignisse"] for t in k["bald"] if t["datum"] == k["heute"]), [])
            spaeter = [x for x in heute if x.get("zeit") and x["zeit"] > jetzt.strftime("%H:%M") and x["art"] == "termin"]
            if spaeter:
                lage["termin"] = {"titel": spaeter[0]["titel"], "zeit": spaeter[0]["zeit"]}
            bald = next((c for c in k["countdowns"] if 1 <= c["tage"] <= 3), None)
            if bald:
                lage["vorfreude"] = {"titel": bald["titel"], "tage": bald["tage"], "art": bald["art"]}
        except Exception:                                    # noqa: BLE001 - Kalender ist nur Zugabe
            pass
        try:
            m, ferien = self.hub.meintag(), self.hub._ferien_heute(jetzt)
            if m["aktiv"]:
                r = meintag_mod.laufende_liste(m, jetzt, ferien, self.hub.meintag_zustand)
                if r:
                    lage["routine"] = {"name": r["name"], "symbol": r["symbol"], "offen": r["offen"], "rest_min": r["rest_min"]}
                h = meintag_mod.heute(m, jetzt, ferien, self.hub.meintag_zustand)
                lage["geschafft"] = next((x["name"] for x in reversed(h["routinen"]) if x["geschafft"]), None)
        except (KeyError, TypeError, ValueError):            # Mein Tag ist nur Zugabe
            pass
        return lage

    def _franzi_fertig(self, jetzt, satz=None):
        self._franzi_level(jetzt)
        reaktion = self.hub.franzi_zustand.pop("reaktion", None) if isinstance(self.hub.franzi_zustand, dict) else None   # 6.9.45
        daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        try:
            wetter = franzi_mod.wetter_art((self.hub.wetter.fuer_tv() or {}).get("daten"))
        except Exception:                                   # noqa: BLE001 - Wetter ist nur Schmuck
            wetter = None
        temp = self.hub._pi_temperatur()
        aus = franzi_mod.fuer_tv(dict(self.hub.franzi(), _kind=str(self.hub.einstellungen.get("name") or "")), self.hub.franzi_zustand, jetzt, self.hub._franzi_sterne(jetzt), satz,
                                 wetter=wetter, warm=bool(temp and temp >= self.hub.FRANZI_WARM_C),
                                 sammeltage=self.hub.diamanten.sammeltage, reaktion=reaktion, musik=self.hub.archiv_bereit("musik"))
        aus["angezogen"], aus["poster"] = aus["angezogen"] + self.hub.abenteuer.getragen(), self.hub.abenteuer.poster()      # 9.2: aus dem Modeatelier
        aus["liederbox"] = (franzi_mod.liederbox_info(self.hub.franzi_zustand, len(self.hub.band_songs()["songs"]))   # 8.0.119/285
                            if "spielzeug-liederbox" in self.hub.franzi_zustand.get("besitz", []) and self.hub.klaenge_ordner("timer") else None)
        aus["lieder_da"] = bool(self.hub.klaenge_ordner("timer"))
        aus["diamanten"] = self.hub.diamanten.erlaubt()                                            # v9: Erwachsene haben keinen Shop
        if not aus["diamanten"]:
            aus["wunsch"] = None
        aus["kennt"] = dict(self.hub.franzi_zustand.get("kennt") or {})                            # 8.0.287: Gespräch
        aus["gespraech"] = self._gespraech_lage(jetzt)
        try:                                                # 6.9.59: Stern gerade eben (8.0.4: 2 Minuten) = Franzi ist verliebt
            aus["lob"] = jetzt - datetime.fromisoformat(self.hub.diamanten.zuletzt) < timedelta(minutes=2)   # 8.0.4: nur kurz
        except (TypeError, ValueError):
            aus["lob"] = False
        z = self.hub.franzi_zustand
        aus["schule"] = schule_mod.info(self._schul_einst(jetzt), z, jetzt, self.hub._ferien_heute(jetzt), self._bleibt_daheim(z, jetzt))   # 8.0.234
        if (aus["schule"] or {}).get("jetzt"):                 # in der Schule: keine Geschichte, kein Wunsch, keine Sprechblase
            sch = aus["schule"]
            aus.update({"geschichte": None, "wunsch": None, "zeichen": [], "reaktion": None,
                        "satz": "Franzi ist in der Schule (%s %s) – um %s Uhr ist sie wieder da." % (sch["symbol"], sch["fach"], sch["bis"])})
        aus["schreck"] = self.hub.franzi().get("schreck", False) is True        # 8.0.238: bei lautem Krach erschrecken (8.1: ab Werk aus)
        aus["spruch"] = self._franzi_spruch(jetzt, aus, wetter)
        return aus

    def _franzi_spruch(self, jetzt, stand, wetter):
        """6.9.61: ein passender Satz für die Startseite (Lage aus Mein Tag, Wetter, Kalender)."""
        if stand.get("laune"):                              # 8.0.205: Laune der Eltern - dann sagt sie, was zur Laune passt
            return {"text": stand["satz"], "gesicht": None}
        try:
            m, ferien = self.hub.meintag(), self.hub._ferien_heute(jetzt)
            lage = {"wetter": wetter, "lob": stand.get("lob"), "wochenende": jetzt.weekday() >= 5}
            if m["aktiv"]:
                h = meintag_mod.heute(m, jetzt, ferien, self.hub.meintag_zustand)
                lage["routine"] = meintag_mod.laufende_liste(m, jetzt, ferien, self.hub.meintag_zustand)
                lage["geschafft"] = next((r["name"] for r in reversed(h["routinen"]) if r["geschafft"]), None)
                lage["nicht_geschafft"] = next((r["name"] for r in reversed(h["routinen"]) if r["vorbei"] and not r["geschafft"]), None)
                lage["aufgaben"] = [a["text"] for a in h["aufgaben"] if a.get("stand") not in ("ja", "wartet")]
            morgen = (jetzt + timedelta(days=1)).date()
            try:
                frei_morgen = zeitkonto.in_ferien(morgen, self.hub._regeln())
            except (KeyError, TypeError, ValueError):
                frei_morgen = False
            lage["schule_morgen"] = jetzt.hour >= 15 and morgen.weekday() < 5 and not frei_morgen
            namen = {k[0]: k[2] for k in franzi_mod.KATALOG}
            kleid = next((namen[x] for x in stand.get("angezogen") or [] if x in namen and x.startswith("kleid-")), None)
            lage["kleid"] = kleid
            lage["version"] = self.hub.version                              # 8.0.270: Neuigkeiten der laufenden Reihe
            try:
                lage["retro_heute"] = self.hub.retro_welt.franzi_lage(jetzt)  # 8.1: „Du warst heute 20 Minuten bei Mario!“
            except Exception:                               # noqa: BLE001 - Retro ist nur Zugabe
                log.exception("Retro für Franzi")
            try:                                                            # 8.0.314: zum Lernen und Bass ermuntern
                lage["ueben"] = {"lernrunden": int(self.hub.lernstand.kennzahlen(jetzt).get("lernrunden") or 0),
                                 "bass_min": self.hub.bass_heute_min(jetzt) if self.hub.bass_an() else None,
                                 "bass_serie": self.hub.familie.bass_serie(jetzt.date())}
            except Exception:                               # noqa: BLE001 - nur Zugabe
                log.exception("Üben für Franzi")
            lage["schon_gesagt"] = self._neues_gesagt()                    # 8.1: jede Neuigkeit nur einmal
            satz = sprueche_mod.waehle(self.hub.franzi().get("sprueche"), jetzt, lage)
            if satz and satz["text"] in {t for _, t in neuigkeiten_mod.aktuell(self.hub.version)}:
                self._neues_merken(satz["text"])
            return satz
        except Exception:                                   # noqa: BLE001 - ein Satz darf nie die Seite stören
            log.exception("Franzi-Spruch")
            return None

    # 8.1: Neuigkeiten („Es gibt was Neues!“) sagt Franzi je Satz nur einmal - gemerkt in franzi-neues.json
    NEUES_MAX = 400

    def _neues_gesagt(self):
        if getattr(self, "_neues", None) is None:
            roh = daten.lies_json(self._neues_pfad, []) or []
            self._neues = [t for t in roh if isinstance(t, str)][-self.NEUES_MAX:]
        return set(self._neues)

    def _neues_merken(self, text):
        self._neues_gesagt()
        self._neues = (self._neues + [text])[-self.NEUES_MAX:]
        daten.schreibe_json(self._neues_pfad, self._neues)

    def _franzi_an(self):
        if not self.hub.franzi()["aktiv"]:
            raise ValueError("Franzi schläft gerade – Mama oder Papa können sie im Elternbereich wecken.")

    def franzi_stand(self, besuch=False):
        """Zustand für den Fernseher; besuch=True beim Öffnen (Abenteuer, Gedächtnis-Sätze)."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            if besuch:
                self._franzi_level(jetzt)
                vorher = self.hub.franzi_zustand or {}
                wichtig, level = vorher.get("geschenk_neu"), vorher.get("level_neu")
                self.hub.franzi_zustand, satz = franzi_mod.besuch(dict(self.hub.franzi(), _shop=self.hub.diamanten.erlaubt()), self.hub.franzi_zustand, jetzt)
                z = self.hub.franzi_zustand                    # 8.0.234: nach der Schule erzählt sie zuerst davon
                satz = schule_mod.zurueck(self._schul_einst(jetzt), z, jetzt, self.hub._ferien_heute(jetzt), self._bleibt_daheim(z, jetzt)) or satz
                if franzi_mod.laune(z, jetzt) and not (wichtig or z.get("abenteuer") or level):
                    satz = None                                # 9.0.10: mit Laune sagt sie, wie es ihr geht (nicht „Schau mal, eine Blume“)
            else:
                self.hub.franzi_zustand, satz = franzi_mod.altern(franzi_mod._vollstaendig(self.hub.franzi_zustand, jetzt), jetzt), None
            return self._franzi_fertig(jetzt, satz)

    def franzi_tun(self, aktion, **werte):
        """pflegen / gespielt / anziehen / raum / stellen."""
        self._franzi_an()
        jetzt = self.hub.uhr()
        if aktion != "hausaufgabe" and isinstance(self.hub.franzi_zustand, dict):          # 8.0.234: in der Schule geht nichts
            ferien = self.hub._ferien_heute(jetzt)
            with self.hub.lock:
                weg = self._in_der_schule(self.hub.franzi_zustand, jetzt, ferien)
            if weg:
                raise ValueError("Franzi ist gerade in der Schule – ab %d Uhr ist sie wieder da." % schule_mod.SCHULE_BIS)
        if aktion in ("fuettern", "gefuettert", "waschen", "gewaschen", "geputzt"):   # 8.0.65: Tagesaufgabe „Franzi versorgen“
            self.hub.motivation.z["franzi_tag"] = jetzt.date().isoformat()
        lohn = 0
        with self.hub.lock:
            z = self.hub.franzi_zustand
            if aktion == "gespielt":
                z = franzi_mod.gespielt(z, jetzt, werte.get("spiel"), werte.get("punkte") or 0)
            elif aktion == "anziehen":
                z = franzi_mod.anziehen(z, jetzt, werte.get("item"), werte.get("an", True) is not False)
                if franzi_mod.KLEIDUNG_TEIL.get(werte.get("item")) == "hut" and werte.get("an", True) is not False:
                    self.hub.abenteuer.anderer_hut()
            elif aktion == "raum":
                z = franzi_mod.raum_wechseln(z, jetzt, str(werte.get("raum") or ""))
            elif aktion == "gefuettert":                      # 8.0.7: Füttern-Minispiel
                z = franzi_mod.gefuettert(self.hub.franzi(), z, jetzt, werte.get("gesund", 0), werte.get("ungesund", 0), werte.get("falsch", 0),
                                         werte.get("lieblings", 0), werte.get("igitt", 0))
            elif aktion == "geputzt":                         # 8.0.53: Zähneputzen-Minispiel
                z = franzi_mod.zaehne_geputzt(z, jetzt, werte.get("anteil", 0))
                if isinstance(werte.get("anteil"), int) and werte["anteil"] >= franzi_mod.GRUENDLICH:      # 9.0.6
                    lohn = self.hub.belohnen("zaehne", "🦷 Zähne gründlich geputzt", "franzi", "zaehne:%s" % jetzt.date().isoformat())
            elif aktion == "gewaschen":                       # 8.0.15: Waschen-Minispiel
                z = franzi_mod.gewaschen(self.hub.franzi(), z, jetzt, werte.get("anteil", 0))
            elif aktion == "setzen":                          # 6.9.54: frei platzieren
                z = franzi_mod.setzen(z, jetzt, str(werte.get("item") or ""), werte.get("x"), werte.get("y"))
            elif aktion == "aufraeumen":                      # 8.0.94: ganzes Zimmer zurück in den Schrank
                z = franzi_mod.zimmer_aufraeumen(z, jetzt)
            elif aktion == "wegraeumen":
                z = franzi_mod.wegraeumen(z, jetzt, str(werte.get("item") or ""))
            elif aktion == "advent":                          # 8.0.111: Adventskalender-Türchen
                z = franzi_mod.advent_oeffnen(z, jetzt)
            elif aktion == "lied":                            # 8.0.119: Liederbox
                z = franzi_mod.lied_gehoert(z, jetzt, len(self.hub.band_songs()["songs"]))   # 8.0.285: Band-Songs danach
            elif aktion == "trick":                           # 8.0.111: Trick-Training
                z = franzi_mod.trick_geuebt(z, jetzt, werte.get("ja") is not False)
            elif aktion == "pst":                             # 8.0.122: Pst – leise zudecken
                z = franzi_mod.pst_geschafft(z, jetzt, werte.get("ja") is not False)
            elif aktion == "doktor":                          # 8.0.110: Doktor spielen macht gesund
                z = franzi_mod.doktor(z, jetzt, werte.get("ja") is not False)
            elif aktion == "hausaufgabe":                     # 8.0.234: Hausaufgaben mit Franzi
                z = franzi_mod.altern(franzi_mod._vollstaendig(z, jetzt), jetzt)
                text, gesicht = schule_mod.hausaufgabe_fertig(z, jetzt, werte.get("richtig"))
                z["reaktion"] = {"text": text, "gesicht": gesicht}
            elif aktion == "antwort":                         # 8.0.287: Gespräch - Antwort merken
                z = franzi_mod.gespraech_antwort(z, jetzt, werte.get("frage"), werte.get("wert"))
            elif aktion == "reden":                           # 8.0.287: Gespräch zu Ende
                z = franzi_mod.geredet(z, jetzt)
            elif aktion == "geschichte":                      # 8.0.37: Antwort auf die Geschichte des Tages
                z = franzi_mod.geschichte_antworten(z, jetzt, werte.get("ja") is True)
            else:
                z = franzi_mod.pflegen(self.hub.franzi(), z, jetzt, aktion)
            self.hub.franzi_zustand = z
            return dict(self._franzi_fertig(jetzt), lohn=lohn)

    # 8.0.123: Lärm, während Franzi schläft - der Fernseher misst nur, wenn es an ist und sie gerade schläft
    def franzi_laerm_an(self, jetzt=None):
        f = self.hub.franzi()
        if not f["aktiv"] or not f["laerm"] or not self.hub.franzi_zustand:
            return False
        jetzt = jetzt or self.hub.uhr()
        with self.hub.lock:
            return bool(franzi_mod.schlaeft(franzi_mod.altern(franzi_mod._vollstaendig(self.hub.franzi_zustand, jetzt), jetzt), jetzt))

    def franzi_laerm_melden(self, pegel, anteil, stumm=False):
        jetzt = self.hub.uhr()
        if not self.hub.franzi_laerm_an(jetzt):
            return {"an": False}
        if stumm is True:                                    # 8.0.215: Mikro ohne Signal - nicht als ruhig zählen
            with self.hub.lock:
                daten_ = laerm_mod.minute_stumm(daten.lies_json(self.hub._pfad("franzi-laerm.json"), {}) or {}, jetzt)
                warnen = laerm_mod.stumm_warnung_faellig(daten_, jetzt)
                daten.schreibe_json(self.hub._pfad("franzi-laerm.json"), daten_)
            if warnen:                                        # 8.0.233: einmal je Nacht, außerhalb des Locks
                log.info("Franzi: Nacht-Mikro liefert seit einer Stunde kein Signal.")
                self.hub.telegram.melde_eltern("bericht", "🎙️ Das Nacht-Mikro hört seit einer Stunde nichts (kein Signal). "
                                               "Ist der Regler am Mikro zugedreht oder der Stecker locker? Franzis Lärm-Wache misst so nicht.")
            return {"an": True, "stoerung": False}
        stufe, beschaeftigt = self.hub.franzi()["laerm_stufe"], self._tv_beschaeftigt()
        with self.hub.lock:
            daten_ = daten.lies_json(self.hub._pfad("franzi-laerm.json"), {}) or {}
            # 9.0.11: Läuft am Fernseher selbst etwas, ist er zu hören und nicht das Kind
            daten_, neu = laerm_mod.minute_melden(daten_, jetzt, pegel, 0 if beschaeftigt else anteil, stufe)
            daten.schreibe_json(self.hub._pfad("franzi-laerm.json"), daten_)
            if neu:
                anzahl = len(daten_["naechte"][laerm_mod.nacht_von(jetzt)]["stoerungen"])
                z = franzi_mod.altern(franzi_mod._vollstaendig(self.hub.franzi_zustand, jetzt), jetzt)
                z["werte"]["ruhe"] = max(0.0, z["werte"].get("ruhe", 50) - 10)
                franzi_mod.notiere(z, jetzt, "laerm", "Heute Nacht war es lange laut – ich konnte nicht gut schlafen. 😣")
                if anzahl >= laerm_mod.KRANK_AB:
                    franzi_mod.krank_werden(z, jetzt, "schnupfen")
                self.hub.franzi_zustand = z
                daten.schreibe_json(self.hub._pfad("franzi.json"), z)
                log.info("Franzi: Lärm-Störung %d in dieser Nacht.", anzahl)
        if neu and laerm_mod.in_nacht(jetzt.strftime("%H:%M")):
            self._nachts_laut(jetzt, anzahl)
        return {"an": True, "stoerung": neu}

    # 9.0.11: Lange laut mitten in der Nacht - Franzi bittet am Fernseher um Ruhe, die Eltern bekommen auf Wunsch eine Nachricht
    BITTEN_MAX, BITTE_HOECHSTENS_S, BITTE_LAUT, TV_WARTEN_S = 3, 150, 40, 90

    def _tv_beschaeftigt(self):
        """Läuft etwas (App, Video, Hörbuch, Wecker, Liste, RetroPie)? Dann stört Franzi nicht."""
        h = self.hub
        return bool(h.aktuell or h.hoerbuch_laeuft() or h.wecker_laeuft or h._routine_laeuft() or h.system.retropie_zustand()[0])

    def _nachts_laut(self, jetzt, anzahl):
        f, gebeten = self.hub.franzi(), False
        if f["laerm_tv"] and anzahl <= self.BITTEN_MAX:                 # öfter nicht: Sonst wird Franzis Auftritt selbst zum Spiel
            gebeten = self.nachtbitte("Lärm um %s Uhr" % jetzt.strftime("%H:%M"))
        if f["laerm_telegram"]:
            self.hub.telegram.melde_eltern("nacht", "🌙 Unruhe in der Nacht: Um %s Uhr ist es im Zimmer seit ein paar Minuten laut%s.%s" % (
                jetzt.strftime("%H:%M"), " (heute Nacht zum %d. Mal)" % anzahl if anzahl > 1 else "",
                " Franzi bittet gerade am Fernseher, wieder ins Bett zu gehen." if gebeten else ""))

    def nachtbitte(self, grund):
        """Fernseher an, eine verschlafene Franzi bittet leise um Ruhe. Danach geht er wieder aus (nachtbitte_ende).
        9.2: Erst wenn der Fernseher sich als eingeschaltet meldet (tv_gemeldet), kommt Franzi. Bis dahin bleibt das Bild dunkel."""
        h = self.hub
        if self._bitte or self._tv_beschaeftigt():
            return False
        log.info("Franzi bittet um Nachtruhe (%s).", grund)
        self._bitte = {"wartet": h.monoton() + self.TV_WARTEN_S, "laut": None}
        h.cec_befehl("an")
        return True

    def tv_gemeldet(self, an):
        """Eingabe-Dienst: Antwort des Fernsehers nach „an“"""
        if self._bitte and self._bitte.get("wartet"):
            log.info("Franzis Nachtbitte: Fernseher %s.", "ist an" if an else "meldet sich nicht als eingeschaltet")
            self._nachtbitte_zeigen()

    def _nachtbitte_zeigen(self):
        h = self.hub
        with h.lock:
            if not self._bitte or not self._bitte.get("wartet"):
                return
            self._bitte["wartet"] = 0
        if self._tv_beschaeftigt():                                     # inzwischen ist jemand wach und macht etwas an
            self._bitte = None
            return
        h.schlafen = False
        laut = h.system.lautstaerke_setzen(self.BITTE_LAUT)
        self._bitte = {"bis": h.monoton() + self.BITTE_HOECHSTENS_S, "laut": laut}
        if laut is not None and laut < self.BITTE_LAUT:                 # war schon leiser eingestellt: so lassen
            h.system.lautstaerke_setzen(laut)
        h.auftrag("anker", anker="#nachtbitte")

    def nachtbitte_ende(self, wach=False):
        """Die Seite ist fertig (oder meldet sich nicht mehr). wach: jemand hat eine Taste gedrückt, der Fernseher bleibt an."""
        with self.hub.lock:
            b, self._bitte = self._bitte, None
        if not b:
            return
        if b["laut"] is not None:
            self.hub.system.lautstaerke_setzen(b["laut"])
        if not wach and laerm_mod.in_nacht(self.hub.uhr().strftime("%H:%M")) and not self._tv_beschaeftigt():      # ein Test am Tag lässt ihn an
            self.hub.nachts_aus("Nach Franzis Bitte um Nachtruhe")

    def nachtbitte_takt(self):
        if self._bitte and self._bitte.get("wartet"):
            if self.hub.monoton() > self._bitte["wartet"]:
                log.warning("Franzis Nachtbitte: keine Antwort vom Fernseher, sie kommt trotzdem.")
                self._nachtbitte_zeigen()
        elif self._bitte and self.hub.monoton() > self._bitte["bis"]:
            self.nachtbitte_ende()

    def franzi_laerm_liste(self):
        return laerm_mod.uebersicht(daten.lies_json(self.hub._pfad("franzi-laerm.json"), {}) or {}, self.hub.franzi()["laerm_stufe"])

    def _franzi_tv(self, jetzt, app_id, sekunden, aktiv):
        """6.9.59: Fernsehzeit des Kindes kostet Franzi Energie/Hunger - alle 5 Minuten gesammelt fortgeschrieben."""
        if not app_id or not aktiv or not self.hub.franzi()["aktiv"] or not self.hub.franzi_zustand:
            return
        self.hub._franzi_tv_s = getattr(self.hub, "_franzi_tv_s", 0) + sekunden
        if self.hub._franzi_tv_s < 300:
            return
        minuten, self.hub._franzi_tv_s = self.hub._franzi_tv_s / 60, 0
        app = self.hub.app(app_id) or {}
        art = "lernen" if app.get("lernen") else "gaming" if zeitkonto.ist_gaming(app) else "tv"     # 8.0.27
        with self.hub.lock:
            self.hub.franzi_zustand = franzi_mod.fernsehzeit(self.hub.franzi_zustand, jetzt, minuten, art)
            daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)

    def franzi_erlebnis(self, art, menge=1):
        """8.0.27: Alltag des Kindes wirkt auf Franzi (nur wenn sie an ist) - Mein Tag, Lesen, Nachrichten, Wecker …"""
        if not self.hub.franzi()["aktiv"] or not self.hub.franzi_zustand:
            return
        try:
            with self.hub.lock:
                self.hub.franzi_zustand = franzi_mod.erlebnis(self.hub.franzi_zustand, self.hub.uhr(), art, menge)
                daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        except Exception:   # noqa: BLE001 - Franzi darf nie die eigentliche Funktion stören
            log.exception("Franzi-Erlebnis %s", art)

    def _liefern(self, zustand, jetzt, schluessel, satz):
        """Ware speichern, mit dem Schlüssel des Kaufs. Geht das nicht, gilt der alte Stand."""
        vorher = self.hub.franzi_zustand
        self.hub.franzi_zustand = zustand
        self.hub.kauf_merken(zustand, schluessel)
        try:
            return self._franzi_fertig(jetzt, satz)
        except OSError:
            self.hub.franzi_zustand = vorher
            raise

    def franzi_kaufen(self, item, anfrage=None):
        self._franzi_an()
        jetzt = self.hub.uhr()
        with self.hub.lock:
            schluessel = self.hub.kauf_schluessel("shop:%s" % item[:40], anfrage)
            if self.hub.diamanten.finde(schluessel):                      # dieselbe Anfrage noch einmal
                return self._franzi_fertig(jetzt)
            z, p = franzi_mod.kaufen(self.hub.franzi(), copy.deepcopy(self.hub.franzi_zustand), self.hub._franzi_sterne(jetzt), jetzt, item)
            name = next(k[2] for k in franzi_mod.KATALOG if k[0] == item)
            stand = self.hub.diamanten_bezahlen(p, "🛍️ Diamanten-Shop: %s" % name, "shop", schluessel,
                                                lambda: self._liefern(z, jetzt, schluessel, "Juhu, %s! Danke!" % name)) \
                if p else self._liefern(z, jetzt, schluessel, "Juhu, %s! Danke!" % name)
            if stand is None:
                return self._franzi_fertig(jetzt)
        self.hub.telegram.melde_eltern("meintag", "🛍️ Im Diamanten-Shop gekauft: %s (%d 💎)." % (name, p))
        log.info("Diamanten-Shop: %s für %d Diamanten.", item, p)
        return stand

    def franzi_schenken(self, item):
        """6.9.11: die Eltern schenken Franzi etwas (ohne Sterne)."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            self.hub.franzi_zustand, name = franzi_mod.schenken(self.hub.franzi_zustand, jetzt, str(item or ""))
            daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        log.info("Franzi: Geschenk %s.", item)
        return {"name": name, "besitz": list(self.hub.franzi_zustand["besitz"])}

    def franzi_angebot(self, nr, anfrage=None):
        self._franzi_an()
        jetzt = self.hub.uhr()
        with self.hub.lock:
            einst = self.hub.franzi()
            schluessel = self.hub.kauf_schluessel("angebot:%s" % nr, anfrage)
            if self.hub.diamanten.finde(schluessel):
                return self._franzi_fertig(jetzt)
            z, a, p = franzi_mod.angebot_einloesen(einst, copy.deepcopy(self.hub.franzi_zustand), self.hub._franzi_sterne(jetzt), jetzt, nr)
            liefern = lambda: self._liefern(z, jetzt, schluessel, "Super, viel Spaß!")
            stand = self.hub.diamanten_bezahlen(p, "🛍️ Angebot: %s" % a["name"], "shop", schluessel, liefern) if p else liefern()
            if stand is None:
                return self._franzi_fertig(jetzt)
        self.hub.telegram.melde_eltern("meintag", "🛍️ Angebot eingelöst: %s (%d 💎)." % (a["name"], p))
        self.hub.melde("💎 Eingelöst: %s – Mama oder Papa wissen Bescheid." % a["name"])
        return stand

    # 6.9.64: Franzi versteckt sich in Spielen (Labyrinth) - wer sie findet, bekommt höchstens einmal am Tag einen Stern
    def franzi_versteck_moeglich(self):
        jetzt = self.hub.uhr()
        with self.hub.lock:
            mz = meintag_mod.zustand_fuer(self.hub.meintag_zustand, jetzt.date())
            return {"aktiv": bool(self.hub.franzi()["aktiv"]), "stern": mz.get("versteck_tag") != jetzt.date().isoformat()}

    def franzi_versteck_gefunden(self):
        jetzt = self.hub.uhr()
        with self.hub.lock:
            if not self.hub.franzi()["aktiv"]:
                return {"stern": False}
            mz = self.hub.meintag_zustand = meintag_mod.zustand_fuer(self.hub.meintag_zustand, jetzt.date())
            if mz.get("versteck_tag") == jetzt.date().isoformat():
                return {"stern": False}
            mz["versteck_tag"] = jetzt.date().isoformat()        # 8.0.242: kein Stern mehr - Spiele verdienen keine Sterne
            self.hub._meintag_speichern()
            if isinstance(self.hub.franzi_zustand, dict) and self.hub.franzi_zustand:
                franzi_mod.notiere(self.hub.franzi_zustand, jetzt, "spiel", "Im Labyrinth hast du mich in meinem Versteck gefunden!")
                daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        log.info("Franzi im Versteck gefunden.")
        return {"stern": self.hub.belohnen("versteck", "🙈 Franzi im Labyrinth gefunden", "franzi", "versteck:%s" % jetzt.date().isoformat())}

    def franzi_anziehen(self, art, kennung):
        """6.4: Franzi-Sachen (nur freigespielte)."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            self.hub.meintag_zustand = meintag_mod.franzi_setzen(meintag_mod.zustand_fuer(self.hub.meintag_zustand, jetzt.date()),
                                                             str(art), str(kennung or ""))
            self.hub._meintag_speichern()
        return self.hub.meintag_heute(jetzt)
