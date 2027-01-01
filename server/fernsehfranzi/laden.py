"""9.2: Der gemeinsame Shop - ein Schaufenster für Filme, Serien, Musik, Hörbücher und Retro-Spiele, dazu „Meine Sachen“.

Hier wird nichts verkauft: Preise, Besitz und Bezahlen bleiben in videothek.py, musikshop.py und retroshop.py. Dieses Modul sammelt nur ein,
was dort gerade zu haben ist, und bringt es in eine Form, damit der Fernseher mit einem Abruf alle Regale zeichnen kann."""
import logging
import random
from urllib.parse import quote

from . import retro as retro_mod
from . import videothek_regeln as regeln

log = logging.getLogger("fernsehfranzi")
KACHEL = "spiel-shop"
JE_REGAL, JE_FACH = 12, 12
NAMEN = {"pakete": ("🎁", "Filmpakete"), "filme": ("🎬", "Filme"), "serien": ("📺", "Serien"), "musik": ("🎵", "Musik"), "hoerbuch": ("🎧", "Hörbücher"), "spiele": ("🕹️", "Spiele"), "zeit": ("⏱️", "Zeit")}


def cover(app, pfad):
    return "/api/hoerbuch/cover?app=%s&pfad=%s" % (app, quote(pfad, safe=""))


def spielbild(x):
    return "/api/retro/bild?id=%s&v=%s" % (quote(x["id"], safe=""), x["bild"]) if x.get("bild") else ""


class Laden:
    def __init__(self, hub):
        self.hub = hub

    # ------------------------------------------------------------ Welche Regale gibt es?
    def _videothek_offen(self):
        h = self.hub
        return h.archiv_bereit("video") and (regeln.leihen_an(h.videothek.e()) or h.videothek._aktionen_tv_da(h.uhr()))

    def regale_da(self):
        """Billig, denn jede Startseite fragt danach."""
        h = self.hub
        return [r for r, da in (("filme", self._videothek_offen), ("musik", h.musikshop.an), ("hoerbuch", h.hoerbuchshop.an), ("spiele", h.retroshop.an), ("zeit", h.zeittausch.an)) if da()]

    def offen(self):
        return bool(self.regale_da())

    def _mischen(self, liste, schluessel):
        """Jede Woche liegt etwas anderes vorn, innerhalb der Woche bleibt es gleich."""
        j, w, _ = self.hub.uhr().isocalendar()
        aus = sorted(liste, key=schluessel)
        random.Random("%d-W%02d %s" % (j, w, self.hub.profile.ablage.aktiv_id)).shuffle(aus)
        return aus

    # ------------------------------------------------------------ Karten
    @staticmethod
    def _film(t, preis):
        return {"art": "serie" if t["typ"] == "serie" else "film", "id": t["pfad"], "name": t["name"], "unter": str(t.get("jahr") or ""), "gruppe": t.get("gruppe") or "", "preis": preis,
                "ab": bool((t.get("serie") or {}).get("folge") and t["serie"].get("folge_bis", 0) > t["serie"]["folge"]),
                "je": "Folge" if (t.get("serie") or {}).get("folge") is not None else "", "bild": cover("archiv-video", t["pfad"]) if t.get("cover") else ""}

    @staticmethod
    def _album(shop, x):
        return {"art": "album" if shop.ART == "musik" else "buch", "id": x["pfad"], "name": x["name"], "unter": x["kuenstler"], "datei": bool(x.get("datei")),
                "wunsch": x["wunsch"], "bild": cover(shop.APP, x["pfad"])}

    @staticmethod
    def _spiel(x):
        return {"art": "spiel", "id": x["id"], "name": x["name"], "unter": x["konsole"], "wunsch": x["wunsch"], "bild": spielbild(x)}

    # ------------------------------------------------------------ Shop
    def _videothek_regale(self, u):
        """Filme und Serien, die etwas kosten und die das Kind gerade nicht hat."""
        weg = {x["pfad"] for x in u["leihen"]}
        liste, filme, serien = set(u["liste"]), [], []
        for t in self._mischen(u["titel"], lambda t: t["pfad"]):
            if t["pfad"] in weg or t.get("gekauft"):
                continue
            if t["modus"] == "serie":
                s = t["serie"]
                serien.append(dict(self._film(t, s["folge"] if s["folge"] is not None else s["ganz"]), wunsch=t["pfad"] in liste))
            elif t["modus"] == "paket" and (t.get("paket") or "einzeln" in t):
                k = dict(self._film(t, t["preis"] if t.get("paket") else t["einzeln"]), wunsch=t["pfad"] in liste)
                (serien if t["typ"] == "serie" else filme).append(dict(k, gesehen=bool(t.get("gesehen")), woche=bool(t.get("paket"))))
        filme.sort(key=lambda k: (k["gesehen"], not k["woche"], not k["bild"]))
        serien.sort(key=lambda k: not k["bild"])
        return {"filme": filme, "serien": serien}

    def _pakete(self, u):
        """9.3.1: Film-Pakete der Eltern (videothek.py „aktionen“): mehrere Filme zu einem Preis, nur in ihrer Zeit"""
        von, aus = {t["pfad"]: t for t in u["titel"]}, []
        for a in u["aktionen"] + u["aktionen_geliehen"]:                         # 9.3.2: Ausgeliehenes bleibt zu sehen, sonst sucht man es im Shop vergeblich
            da = a in u["aktionen_geliehen"]
            filme = [self._film(von[p], None) for p in a["titel"] if p in von]
            if len(filme) == len(a["titel"]):
                aus.append({"art": "paket", "id": "aktion:" + a["id"], "name": a["name"], "symbol": a["symbol"], "unter": "Schon ausgeliehen" if da else "%d Filme zusammen" % len(filme), "preis": None if da else a["preis"], "geliehen": da, "marke": "ausgeliehen" if da else "",
                            "einzeln": a["einzeln"], "bis": a["bis"], "tag": a["tag"], "grund": a["grund"], "filme": filme, "bilder": [f["bild"] for f in filme if f["bild"]][:4]})
        return aus

    @staticmethod
    def _gruppen(u, karten):
        """9.3.1: Fächer für Filme und Serien, wie die Eltern ihre Ordner nennen"""
        zahl = {}
        for k in karten:
            zahl[k["gruppe"]] = zahl.get(k["gruppe"], 0) + 1
        aus = [{"id": g, "name": u["kategorien"][g]["name"], "symbol": u["kategorien"][g].get("symbol") or "🎬", "anzahl": n} for g, n in zahl.items() if g in u["kategorien"]]
        return sorted(aus, key=lambda k: k["name"].casefold())

    def videothek(self, art, kat="", meine=False):
        """9.3.1: alle Filme oder Serien zum Stöbern im Shop (meine=True: was das Kind schon hat)"""
        if art not in ("filme", "serien"):
            raise ValueError("Diese Abteilung gibt es nicht.")
        if meine:
            karten = next((f["karten"] for f in self.meine(alle=True)["faecher"] if f["id"] == art), [])
        else:
            karten = self._videothek_regale(self.hub.videothek.uebersicht())[art] if "filme" in self.regale_da() else []
        karten = [k for k in karten if not kat or k["gruppe"] == kat]
        return {"karten": karten if meine else sorted(karten, key=lambda k: k["name"].casefold())}

    def uebersicht(self):
        h, da, regale = self.hub, self.regale_da(), []

        def regal(kennung, karten, anzahl, **mehr):
            if anzahl:
                regale.append(dict({"id": kennung, "symbol": NAMEN[kennung][0], "name": NAMEN[kennung][1], "karten": karten[:JE_REGAL], "anzahl": anzahl}, **mehr))
        if "filme" in da:
            u = h.videothek.uebersicht()
            pakete = self._pakete(u)
            regal("pakete", pakete, len(pakete))
            for kennung, karten in self._videothek_regale(u).items():
                regal(kennung, karten, len(karten), sperrzeit=bool(u.get("sperrzeit")), kategorien=self._gruppen(u, karten))
        for kennung, shop in (("musik", h.musikshop), ("hoerbuch", h.hoerbuchshop)):
            if kennung in da:
                u = shop.uebersicht()
                karten = [dict(self._album(shop, x), preis=x["preis"]) for x in u["wunsch"][:4] + [x for x in u["schaufenster"] if not x["wunsch"]]]
                regal(kennung, karten, u["offen"], kategorien=u["kategorien"], kuenstler=len(u["kuenstler"]))
        if "spiele" in da:
            u = h.retroshop.uebersicht()
            karten = [dict(self._spiel(x), preis=x["preis"]) for x in u["wunsch"][:4] + [x for x in u["schaufenster"] if not x["wunsch"]]]
            regal("spiele", karten, u["offen"], kategorien=[{"id": k["id"], "name": k["name"], "symbol": "🎮", "anzahl": k["anzahl"]} for k in u["konsolen"]])
        if "zeit" in da:                                                     # 9.3: Diamanten gegen Zeit
            karten = h.zeittausch.karten()
            regal("zeit", karten, len(karten))
        return {"an": bool(da), "diamanten": h.diamanten.verfuegbar if h.diamanten else 0, "regale": regale}

    # ------------------------------------------------------------ Meine Sachen
    def meine(self, alle=False):
        """Alles, was das Kind jetzt gleich benutzen darf: ausgeliehen, gekauft oder gratis."""
        h, faecher = self.hub, []
        kacheln = {k["id"]: k for k in h.kacheln()}

        def fach(kennung, karten, anzahl, leer):
            faecher.append({"id": kennung, "symbol": NAMEN[kennung][0], "name": NAMEN[kennung][1], "karten": karten if alle else karten[:JE_FACH], "anzahl": anzahl, "leer": leer})
        if h.archiv_bereit("video") and "archiv-video" in kacheln:
            u = h.videothek.uebersicht()
            von, leihen = {t["pfad"]: t for t in u["titel"]}, [x["pfad"] for x in u["leihen"]]
            offen = [w["titel"] for w in u["weiter"]]
            frei = [t["pfad"] for t in self._mischen(u["titel"], lambda t: t["pfad"]) if t["modus"] == "archiv" and not t.get("gesehen")]
            for kennung, typ in (("filme", "film"), ("serien", "serie")):
                pfade = [p for p in dict.fromkeys(leihen + [t["pfad"] for t in u["titel"] if t.get("gekauft")] + offen + frei) if p in von and von[p]["typ"] == typ]
                karten = [dict(self._film(von[p], None), marke="ausgeliehen" if p in leihen else "gehört dir" if von[p].get("gekauft") else "") for p in pfade]
                if karten or any(t["typ"] == typ for t in u["titel"]):
                    fach(kennung, karten, len(karten), "Gerade ist nichts ausgeliehen.")
        for kennung, shop in (("musik", h.musikshop), ("hoerbuch", h.hoerbuchshop)):
            if shop.APP in kacheln and shop.alben():
                gekauft, frei = shop.stand()["gekauft"], [x for x in shop._alle() if not shop.an() or x["meins"]]
                frei.sort(key=lambda x: (-shop._zeit(gekauft.get(x["pfad"])), x["name"].casefold()))
                fach(kennung, [dict(self._album(shop, x), marke="neu gekauft" if i == 0 and x["pfad"] in gekauft and shop.an() else "") for i, x in enumerate(frei[:JE_FACH])], len(frei),
                     "Noch nichts da. Such dir im Shop etwas aus!")
        if h.retro_welt.da():
            k, zeiten = h.retro_welt.sichtbar(), h.retro_welt.spielzeit.schnappschuss()["spiele"]
            liste = sorted(k["spiele"].values(), key=lambda x: (-(zeiten.get(x["id"]) or {}).get("s", 0), x["name"].casefold()))
            fach("spiele", [dict(self._spiel({"id": x["id"], "name": x["name"], "konsole": k["systeme"][x["system"]]["name"], "wunsch": False, "bild": retro_mod.bild_version(x)}),
                                 system=x["system"], rom=x["rom"]) for x in liste[:JE_FACH]], len(liste), "Noch keine Spiele. Such dir im Shop eins aus!")
        return {"faecher": faecher, "diamanten": h.diamanten.verfuegbar if h.diamanten else 0}
