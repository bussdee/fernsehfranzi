"""9.2: Die vier großen Franzi-Spiele (Zauberstift, Modeatelier, Inselreise, Tierrettung): Spielstand, Meilensteine und selbst gemalte Mode.

Der Spielstand kommt vom Fernseher und gehört der Person (abenteuer.json). Meilensteine zählen genau einmal: Sie bringen Diamanten und manchmal
ein Mitbringsel für Franzis Zimmer, das es nirgends zu kaufen gibt. Seit 9.3 gibt es Andenken in allen Spielen (AUS_ERFOLG). Die Bilder aus dem Modeatelier liegen als PNG im Ordner atelier/."""
import base64
import binascii
import json
import os
import re

from . import daten
from . import franzi as franzi_mod

DATEI, ORDNER = "abenteuer.json", "atelier"
SPIELE = {"zauberstift": "Der Zauberstift", "atelier": "Franzis Modeatelier", "insel": "Franzis Inselreise", "tierrettung": "Franzis Tierrettung"}
# Spiel -> Meilenstein -> (Diamanten, Mitbringsel oder "", Text)
MEILENSTEINE = {
    "zauberstift": {"welt-1": (2, "", "Blumenwiese geschafft"), "welt-2": (2, "", "Muschelstrand geschafft"), "welt-3": (3, "", "Kristallhöhle geschafft"),
                    "welt-4": (4, "moebel-zauberpokal", "Mondreise geschafft"), "sterne-30": (3, "", "30 Sterne gesammelt"), "sterne-60": (5, "moebel-kristall", "60 Sterne gesammelt"),
                    "welt-5": (4, "", "Wolkenschloss geschafft"), "welt-6": (6, "moebel-wolkenlampe", "Zirkus geschafft"),
                    "tage-7": (3, "moebel-zauberbuch", "7 Rätsel des Tages gelöst"), "tage-30": (6, "", "30 Rätsel des Tages gelöst"), "tage-100": (10, "", "100 Rätsel des Tages gelöst"),
                    "welt-7": (4, "", "Dschungel geschafft"), "welt-8": (6, "", "Eisberge geschafft"), "sterne-120": (10, "moebel-zauberhut", "120 Sterne gesammelt"),
                    "bau-1": (2, "", "Das erste eigene Rätsel gebaut und gelöst"), "bau-5": (4, "moebel-werkzeugkasten", "5 eigene Rätsel gebaut und gelöst")},
    "atelier": {"stoff-1": (1, "", "Der erste eigene Stoff"), "poster-1": (1, "moebel-poster", "Das erste eigene Poster"), "kunden-5": (2, "", "5 Kunden glücklich gemacht"),
                "kunden-15": (3, "moebel-kleiderstange", "15 Kunden glücklich gemacht"), "kunden-30": (4, "", "30 Kunden glücklich gemacht"), "schau-1": (2, "", "Die erste Modenschau"),
                "schau-5": (4, "moebel-modepokal", "5 Modenschauen"),
                "kunden-60": (6, "moebel-schneiderpuppe", "60 Kunden glücklich gemacht"), "kunden-100": (8, "", "100 Kunden glücklich gemacht"), "schau-15": (6, "moebel-modekrone", "15 Modenschauen")},
    "insel": {"insel-2": (1, "", "Die erste neue Insel"), "insel-5": (2, "moebel-buddelschiff", "5 Inseln entdeckt"), "insel-9": (3, "moebel-leuchtturm", "9 Inseln entdeckt"),
              "insel-12": (5, "moebel-papagei", "Die ganze Karte entdeckt"), "schatz-1": (1, "", "Der erste Schatz"), "schatz-6": (3, "moebel-schatztruhe", "6 Schätze gefunden"),
              "auftrag-10": (3, "", "10 Aufträge erledigt"),
              "auftrag-40": (5, "", "40 Aufträge erledigt"), "fern-1": (3, "", "Das Ferne Meer erreicht"), "fern-6": (4, "", "6 Inseln im Fernen Meer entdeckt"),
              "fern-12": (8, "moebel-wal", "Das ganze Ferne Meer entdeckt"), "museum-8": (3, "", "8 Fundstücke im Museum"), "museum-24": (8, "moebel-schatzvitrine", "Das Museum ist voll"),
              "regatta-1": (1, "", "Die erste Regatta gefahren"), "regatta-12": (4, "moebel-siegerboot", "12 Sterne in der Regatta"), "regatta-36": (10, "", "Alle 36 Sterne in der Regatta")},
    "tierrettung": {"tier-1": (1, "", "Das erste Tier gerettet"), "tier-6": (2, "spielzeug-fuchs", "6 Tiere gerettet"), "tier-15": (3, "", "15 Tiere gerettet"),
                    "buch-6": (2, "", "6 Tiere im Tierbuch"), "buch-12": (5, "moebel-tierbild", "12 Tiere im Tierbuch"),
                    "tier-30": (4, "moebel-kuschelkorb", "30 Tiere gerettet"), "tier-60": (8, "", "60 Tiere gerettet"), "buch-24": (8, "spielzeug-einhorn", "24 Tiere im Tierbuch"), "buch-30": (10, "spielzeug-panda", "Das ganze Tierbuch voll"), "gold-12": (6, "", "12 goldene Seiten im Tierbuch")},
}
# 9.3: Andenken aus allen übrigen Spielen. Ausgelöst vom Erfolg des Spiels (``familie.erfolg``: Art, ab welchem Wert) - der beste Wert bleibt
# gemerkt, deshalb zählt auch, was das Kind schon vor 9.3 geschafft hat.
WEITERE = {
    "memory": ("Memory", "🧠", "spiel-memory"), "vier": ("Vier in einer Reihe", "🔴", "spiel-vier"), "puzzle": ("Schiebe-Puzzle", "🧩", "spiel-puzzle"), "garten": ("Franzis Garten", "🌻", "spiel-garten"),
    "keks": ("Keks-Wache", "🍪", "spiel-keks"), "labyrinth": ("3D-Labyrinth", "🏰", "spiel-labyrinth"), "huepfen": ("Franzi hüpft", "⭐", "spiel-huepfen"), "detektiv": ("Detektiv & Abenteuer", "🔍", "spiel-detektiv"),
    "karaoke": ("Karaoke", "🎤", "spiel-karaoke"), "stimme": ("Stimm-Spiele", "📣", "spiel-stimme"), "handys": ("Mit Handys spielen", "📱", "spiel-handys"), "malen": ("Malen", "🎨", "spiel-malen"),
    "retro": ("Retro-Abzeichen", "🕹️", "retro"), "tournee": ("Franzis Band-Tournee", "🎸", "spiel-bassabenteuer"),
    "schatzkiste": ("Meine Schatzkiste", "🎁", "spiel-schatzkiste"), "fit": ("Fit mit Franzi", "👟", "spiel-fit")}
AUS_ERFOLG = {                           # Spiel -> [(Meilenstein, Art des Erfolgs, ab Wert, Diamanten, Mitbringsel, Text)]
    "memory": [("gross", "memory-gross", 1, 1, "moebel-eule", "Ein großes Memory gewonnen"), ("sets", "memory-sets", 8, 3, "moebel-kartenhaus", "8 Karten-Sets freigespielt")],
    "vier": [("fuchs", "vier", 4, 2, "moebel-viererspiel", "Den Fuchs besiegt"), ("drache", "vier", 8, 4, "moebel-drachenei", "Den Drachen besiegt")],
    "puzzle": [("mittel", "puzzle", 4, 1, "moebel-zauberwuerfel", "Ein Puzzle mit 4 mal 4 Teilen geschafft"), ("gross", "puzzle", 6, 3, "spielzeug-roboter", "Ein Puzzle mit 6 mal 6 Teilen geschafft")],
    "garten": [("ernte-10", "garten", 10, 1, "moebel-sonnenblume", "10-mal geerntet"), ("ernte-50", "garten", 50, 3, "moebel-schubkarre", "50-mal geerntet")],
    "keks": [("karte-3", "keks", 3, 2, "moebel-lebkuchenhaus", "Die dritte Karte geschafft"), ("karte-6", "keks", 6, 3, "moebel-bonbonmaschine", "Die sechste Karte geschafft")],
    "labyrinth": [("burg", "labyrinth", 5, 2, "moebel-ritter", "Etage 5 der Burg geschafft"), ("turm", "labyrinth", 10, 4, "spielzeug-drache", "Den Drachenturm geschafft")],
    "huepfen": [("ziel-3", "huepfen", 3, 2, "moebel-sternenglas", "3 Level geschafft"), ("ziel-12", "huepfen", 12, 4, "moebel-regenbogen", "Alle 12 Level geschafft")],
    "detektiv": [("fall-1", "detektiv", 1, 2, "moebel-lupe", "Den ersten Fall gelöst"), ("fall-3", "detektiv", 3, 3, "moebel-detektivkoffer", "3 Fälle gelöst")],
    "karaoke": [("lieder-5", "karaoke", 5, 2, "moebel-goldmikro", "5 Lieder mit mindestens 3 Sternen gesungen")],
    "stimme": [("runden-10", "stimme", 10, 2, "moebel-megafon", "10 Stimm-Spiele geschafft")],
    "handys": [("runden-10", "raum", 10, 2, "moebel-medaillen", "10 Runden zusammen gespielt")],
    "malen": [("bilder-10", "bilder", 10, 2, "moebel-pinselglas", "10 Bilder gespeichert")],
    "retro": [("abzeichen-1", "abzeichen", 1, 2, "moebel-konsole", "Das erste Abzeichen in einem Retro-Spiel"), ("abzeichen-10", "abzeichen", 10, 4, "moebel-pixelpokal", "10 Abzeichen gesammelt"),
              ("abzeichen-25", "abzeichen", 25, 8, "moebel-pixelherz", "25 Abzeichen gesammelt")],
    "tournee": [("ort-3", "tournee", 3, 2, "moebel-tourkoffer", "3 Orte der Tournee gerockt"), ("ort-6", "tournee", 6, 3, "moebel-bandposter", "6 Orte der Tournee gerockt"),
                ("ort-9", "tournee", 9, 4, "moebel-goldplatte", "9 Orte der Tournee gerockt"), ("ort-12", "tournee", 12, 8, "moebel-tourbus", "Im großen Stadion gespielt")],
    "schatzkiste": [("kapsel-1", "kapsel", 1, 2, "moebel-zeitkapsel", "Die erste Zeitkapsel vergraben"), ("post-12", "post", 12, 4, "moebel-schneekugel", "12 Überraschungen gesammelt"),
                    ("post-26", "post", 26, 6, "", "26 Überraschungen gesammelt"), ("post-52", "post", 52, 15, "moebel-geschenkturm", "Alle 52 Überraschungen gesammelt")],
    "fit": [("tage-3", "fit", 3, 2, "spielzeug-huepfball", "An 3 Tagen trainiert"), ("tage-10", "fit", 10, 4, "moebel-trampolin", "An 10 Tagen trainiert"), ("tage-25", "fit", 25, 8, "moebel-fitpokal", "An 25 Tagen trainiert"),
            ("sorten-15", "probiert", 15, 3, "moebel-regenbogenkorb", "15 Obst- und Gemüsesorten gegessen"), ("sorten-30", "probiert", 30, 8, "", "Alle 30 Obst- und Gemüsesorten gegessen"),
            ("regenbogen-4", "regenbogen", 4, 4, "", "In 4 Wochen den ganzen Regenbogen gegessen")]}
MEILENSTEINE.update({s: {m: (n, ding, text) for m, _, _, n, ding, text in ziele} for s, ziele in AUS_ERFOLG.items()})
GROSSE = {"zauberstift": "✨", "atelier": "👗", "insel": "🏝️", "tierrettung": "🦊"}
NAMEN = dict(SPIELE, **{s: w[0] for s, w in WEITERE.items()})
STAND_MAX = 60 * 1024                    # Zeichen je Spiel
KLEIDER = ("shirt", "hut", "umhang")
ARTEN = KLEIDER + ("stoff", "poster")
WERKE_MAX = 60
BILD_MAX = 1200 * 1024
WERK = re.compile(r"w[1-9][0-9]{0,5}\Z")
PNG = "data:image/png;base64,"


class Abenteuer:
    def __init__(self, hub):
        self.hub = hub

    # ------------------------------------------------------------ Ablage
    def _lies(self):
        d = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        d = d if isinstance(d, dict) else {}
        for feld, leer in (("stand", {}), ("geschafft", {}), ("werke", []), ("traegt", {}), ("nr", 0)):
            if not isinstance(d.get(feld), type(leer)):
                d[feld] = leer
        return d

    def _schreibe(self, d):
        daten.schreibe_json(self.hub._pfad(DATEI), d)

    @staticmethod
    def _spiel(name):
        if name not in SPIELE:
            raise ValueError("Dieses Spiel gibt es nicht.")
        return name

    def stand(self, spiel):
        d = self._lies()
        return {"stand": d["stand"].get(self._spiel(spiel)) or {}, "geschafft": d["geschafft"].get(spiel) or []}

    def speichern(self, spiel, stand):
        self._spiel(spiel)
        if not isinstance(stand, dict) or len(json.dumps(stand, ensure_ascii=False)) > STAND_MAX:
            raise ValueError("Der Spielstand passt nicht.")
        with self.hub.lock:
            d = self._lies()
            d["stand"][spiel] = stand
            self._schreibe(d)
        return {"ok": True}

    def geschafft(self, spiel, was):
        """Meilensteine melden (Liste); jeder zählt einmal. Rückgabe: was neu ist, mit Diamanten und Mitbringsel."""
        self._spiel(spiel)
        return {"ok": True, "neu": self._melden(spiel, was)}

    def _melden(self, spiel, was, leise=False):
        ziele = MEILENSTEINE[spiel]
        neu = []
        for m in was if isinstance(was, list) else [was]:
            if m not in ziele:
                raise ValueError("Diesen Meilenstein gibt es nicht.")
            with self.hub.lock:
                d = self._lies()
                schon = d["geschafft"].setdefault(spiel, [])
                if m in schon:
                    continue
                schon.append(m)
                self._schreibe(d)
            betrag, ding, text = ziele[m]
            n = betrag if self.hub.diamanten_geben(betrag, "%s: %s" % (NAMEN[spiel], text), "franzi", "abenteuer:%s:%s" % (spiel, m)) else 0
            neu.append({"id": m, "text": text, "diamanten": n, "ding": self._mitbringsel(ding, NAMEN[spiel], leise)})
        if leise and neu:                                                 # hinter den Kulissen geschafft: Das Kind erfährt es als kurze Meldung
            for x in neu:
                teile = ["%d 💎" % x["diamanten"] if x["diamanten"] else "", "%s für Franzis Zimmer" % x["ding"]["name"] if x["ding"] else ""]
                self.hub.postfaecher.zustellen("🎁 %s: %s! %s" % (NAMEN[spiel], x["text"], " und ".join(t for t in teile if t)), "belohnung", wie="kurz")
        return neu

    def umzug(self):
        """v10: Der Korb aus „Fit mit Franzi“ hieß genau wie der Obstkorb aus dem Shop. Wer ihn sich verdient hat, bekommt den richtigen dazu."""
        if "sorten-15" in (self._lies()["geschafft"].get("fit") or []):
            self._mitbringsel("moebel-regenbogenkorb", NAMEN["fit"], True)

    def aus_erfolg(self, art, leise=False):
        """9.3: Hat ein Spiel einen Erfolg gemeldet, fallen hier die Andenken ab. Rückgabe wie bei ``geschafft`` (nur Neues)."""
        wert, neu = self.hub.familie.zustand["erfolge"].get(art, 0), []
        for spiel, ziele in AUS_ERFOLG.items():
            offen = [m for m, a, ab, *_ in ziele if a == art and wert >= ab]
            if offen:
                neu += self._melden(spiel, offen, leise)
        return neu

    def sammlung(self, alles=False):
        """Seite „Andenken“ (Mein Konto, Eltern): je Spiel alle Ziele. Spiele ohne Kachel fehlen, außer es ist schon etwas geschafft."""
        da, da_ids = self._lies()["geschafft"], {k["id"] for k in self.hub.kacheln()}
        namen = {k[0]: k[2] for k in franzi_mod.KATALOG}
        aus = []
        for spiel, ziele in MEILENSTEINE.items():
            kachel = WEITERE[spiel][2] if spiel in WEITERE else "spiel-" + spiel
            sichtbar = self.hub.retro_welt.abzeichen.wahl()["aktiv"] if spiel == "retro" else kachel in da_ids or (spiel == "stimme" and self.hub.franzi()["aktiv"])
            if not (alles or sichtbar or da.get(spiel)):
                continue
            aus.append({"id": spiel, "name": NAMEN[spiel], "symbol": GROSSE.get(spiel) or WEITERE[spiel][1], "kachel": kachel,
                        "ziele": [{"id": m, "text": text, "diamanten": n, "ding": {"id": ding, "name": namen[ding]} if ding else None, "da": m in (da.get(spiel) or [])} for m, (n, ding, text) in ziele.items()]})
        return {"spiele": aus, "da": sum(z["da"] for s in aus for z in s["ziele"]), "gesamt": sum(len(s["ziele"]) for s in aus)}

    def _mitbringsel(self, ding, von, leise=False):
        if not ding or not self.hub.franzi()["aktiv"]:
            return None
        with self.hub.lock:
            if ding in ((self.hub.franzi_zustand or {}).get("besitz") or []):
                return None
            self.hub.franzi_zustand, name = franzi_mod.schenken(self.hub.franzi_zustand, self.hub.uhr(), ding, von="„%s“" % von)
            if not leise:
                self.hub.franzi_zustand.pop("geschenk_neu", None)           # das Spiel zeigt es schon
            daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        return {"id": ding, "name": name}

    # ------------------------------------------------------------ Modeatelier
    def atelier(self):
        d = self._lies()
        return {"werke": [dict(w, bild=self._url(w["id"])) for w in d["werke"]], "traegt": d["traegt"], "max": WERKE_MAX}

    @staticmethod
    def _url(werk):
        return "/api/atelier/bild?id=" + werk

    def bild(self, werk):
        """Pfad des PNG oder None."""
        if not WERK.match(str(werk or "")):
            return None
        pfad = self.hub._pfad(os.path.join(ORDNER, werk + ".png"))
        return pfad if os.path.isfile(pfad) else None

    def werk_speichern(self, angaben):
        art, name, roh = angaben.get("art"), str(angaben.get("name") or "").strip()[:40], str(angaben.get("bild") or "")
        if art not in ARTEN:
            raise ValueError("Das kann das Atelier nicht nähen.")
        try:
            if not roh.startswith(PNG) or len(roh) > BILD_MAX * 4 // 3 + 100:
                raise ValueError
            png = base64.b64decode(roh[len(PNG):], validate=True)
            if not png.startswith(b"\x89PNG"):
                raise ValueError
        except (ValueError, binascii.Error):
            raise ValueError("Das Bild konnte nicht gelesen werden.")
        self.hub.speicher_pruefen(len(png))
        with self.hub.lock:
            d = self._lies()
            if len(d["werke"]) >= WERKE_MAX:
                raise ValueError("Der Schrank ist voll. Räum erst etwas weg.")
            d["nr"] += 1
            werk = {"id": "w%d" % d["nr"], "art": art, "name": name or {"stoff": "Stoff", "shirt": "Pulli", "hut": "Hut", "umhang": "Umhang", "poster": "Poster"}[art]}
            os.makedirs(self.hub._pfad(ORDNER), exist_ok=True)
            with open(self.hub._pfad(os.path.join(ORDNER, werk["id"] + ".png")), "wb") as f:
                f.write(png)
            d["werke"].append(werk)
            if art == "poster" and not d["traegt"].get("poster"):
                d["traegt"]["poster"] = werk["id"]
            self._schreibe(d)
        return dict(self.atelier(), ok=True, werk=werk["id"])

    def werk_loeschen(self, werk):
        with self.hub.lock:
            d = self._lies()
            if not any(w["id"] == werk for w in d["werke"]):
                raise ValueError("Das ist schon weg.")
            d["werke"] = [w for w in d["werke"] if w["id"] != werk]
            d["traegt"] = {k: v for k, v in d["traegt"].items() if v != werk}
            if "poster" not in d["traegt"]:
                rest = next((w["id"] for w in reversed(d["werke"]) if w["art"] == "poster"), None)
                if rest:
                    d["traegt"]["poster"] = rest
            self._schreibe(d)
            pfad = self.bild(werk)
            if pfad:
                os.remove(pfad)
        return dict(self.atelier(), ok=True)

    def tragen(self, art, werk):
        """Franzi zieht ein eigenes Stück an (werk leer = ausziehen); bei „poster“: dieses Poster hängt im Zimmer."""
        with self.hub.lock:
            d = self._lies()
            if art not in KLEIDER + ("poster",) or (werk and not any(w["id"] == werk and w["art"] == art for w in d["werke"])):
                raise ValueError("Das hängt nicht im Schrank.")
            if werk:
                d["traegt"][art] = werk
            else:
                d["traegt"].pop(art, None)
            self._schreibe(d)
            if werk and art == "hut" and self.hub.franzi_zustand:            # zwei Hüte auf einmal gehen nicht
                self.hub.franzi_zustand["angezogen"] = [x for x in self.hub.franzi_zustand.get("angezogen") or [] if franzi_mod.KLEIDUNG_TEIL.get(x) != "hut"]
                daten.schreibe_json(self.hub._pfad("franzi.json"), self.hub.franzi_zustand)
        return dict(self.atelier(), ok=True)

    def getragen(self):
        """Für alle Stellen, an denen Franzi gezeichnet wird: ["eigen:shirt:w3", …]"""
        return ["eigen:%s:%s" % (a, w) for a, w in sorted(self._lies()["traegt"].items()) if a in KLEIDER and self.bild(w)]

    def poster(self):
        w = self._lies()["traegt"].get("poster")
        return self._url(w) if w and self.bild(w) else ""

    def anderer_hut(self):
        """Franzi setzt einen gekauften Hut auf: der selbst gemachte kommt in den Schrank."""
        d = self._lies()
        if d["traegt"].pop("hut", None):
            self._schreibe(d)
