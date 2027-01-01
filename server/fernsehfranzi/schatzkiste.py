"""9.3: Meine Schatzkiste - Überraschungspost, Zeitkapsel und Jahrbuch. Gehört der Person.

Überraschungspost: jede Woche ein Päckchen von Franzi (ueberraschungen.py), dazu Feste und Briefe der Eltern. Verpasst wird nichts: Was da ist, wartet,
aber höchstens ein Wochen-Päckchen am Tag geht auf. Zeitkapsel: Antworten, Bilder und eine Sprachnachricht an sich selbst; bis zum gewählten Tag gibt der
Server nichts davon heraus, auch nicht den Eltern. Ablage: schatzkiste.json, Bilder und Ton im Ordner zeitkapsel/."""
import base64
import binascii
import logging
import os
import re
from datetime import date, timedelta

from . import daten, franzi as franzi_mod, ueberraschungen as post

log = logging.getLogger("fernsehfranzi.schatzkiste")
DATEI, ORDNER = "schatzkiste.json", "zeitkapsel"
KAPSELN_MAX, BILDER_MAX, BILD_MAX, TON_MAX = 6, 3, 1500 * 1024, 1100 * 1024
KAPSEL_BYTES = (BILD_MAX * BILDER_MAX + TON_MAX) * 4 // 3 + 20000
ANTWORT_MAX = 200
TAGE_MIN, TAGE_MAX = 7, 366 * 5
FRAGEN = (("lied", "Was ist gerade dein Lieblingslied?"), ("essen", "Was isst du am allerliebsten?"), ("freunde", "Mit wem spielst du am liebsten?"), ("gut", "Was kannst du richtig gut?"),
          ("lernen", "Was möchtest du als Nächstes lernen?"), ("lustig", "Worüber hast du zuletzt laut gelacht?"), ("gross", "Wie groß bist du? Frag ruhig nach."),
          ("wunsch", "Was wünschst du dir für später?"), ("gruss", "Was möchtest du dir selbst sagen?"))
FRAGEN_IDS = frozenset(f[0] for f in FRAGEN)
BRIEFE_MAX, BRIEF_TEXT, BRIEF_VON = 30, 600, 40
KAPSEL_ID = re.compile(r"k[1-9][0-9]{0,4}\Z")
PNG_JPG = {"data:image/png;base64,": (b"\x89PNG\r\n\x1a\n", "png"), "data:image/jpeg;base64,": (b"\xff\xd8\xff", "jpg")}
WAV = "data:audio/wav;base64,"


def _montag(tag):
    return tag - timedelta(days=tag.weekday())


def _tag(text):
    try:
        return date.fromisoformat(str(text or ""))
    except ValueError:
        return None


def _roh(text, vorn, magie, hoechst, was):
    try:
        if not text.startswith(vorn) or len(text) > hoechst * 4 // 3 + 100:
            raise ValueError
        roh = base64.b64decode(text[len(vorn):], validate=True)
        if not roh.startswith(magie):
            raise ValueError
        return roh
    except (ValueError, binascii.Error):
        raise ValueError(was) from None


class Schatzkiste:
    def __init__(self, hub):
        self.hub = hub

    # ------------------------------------------------------------ Ablage
    def _lies(self):
        d = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        d = d if isinstance(d, dict) else {}
        for feld, leer in (("start", ""), ("auf", []), ("feste", {}), ("briefe", []), ("kapseln", []), ("nr", 0)):
            if not isinstance(d.get(feld), type(leer)):
                d[feld] = leer
        return d

    def _schreibe(self, d):
        daten.schreibe_json(self.hub._pfad(DATEI), d)

    def _heute(self):
        return self.hub.uhr().date()

    def _geburtstag(self):
        return franzi_mod._tag_monat((self.hub.einstellungen.get("franzi") or {}).get("geburtstag") or "")

    # ------------------------------------------------------------ Überraschungspost
    def _wochen(self, d, heute):
        """[Schlüssel] aller Wochen-Päckchen, die bis heute angekommen sind (ältestes zuerst)"""
        start = _tag(d["start"]) or _montag(heute)
        n = max(1, min(52, (_montag(heute) - start).days // 7 + 1))
        return ["woche-" + (start + timedelta(weeks=i)).isoformat() for i in range(n)]

    def _fund(self, eintrag, nr):
        """Ein geöffnetes Wochen-Päckchen für die Sammlung"""
        k = post.woche_nr(date.fromisoformat(eintrag["id"][6:])) - 1
        return dict(post.inhalt(k), id=eintrag["id"], tag=eintrag["tag"], nr=nr + 1)

    @staticmethod
    def _satz(anzahl):
        """Geheimsatz: aufgedeckte Buchstaben, sonst "_"; Wörter bleiben getrennt"""
        da = {post.buchstabe(i) for i in range(min(anzahl, 52))}
        aus, i = [], 0
        for wort in post.GEHEIM.split():
            aus.append("".join(b if i + j in da else "_" for j, b in enumerate(wort)))
            i += len(wort)
        return aus

    def _post(self, d, heute):
        offen_ab = {a["id"] for a in d["auf"]}
        wochen = [w for w in self._wochen(d, heute) if w not in offen_ab]
        heute_schon = any(a["tag"] == heute.isoformat() for a in d["auf"])
        pakete = [{"id": "brief-%s" % b["id"], "art": "brief", "titel": "Brief von %s" % b["von"], "zeichen": "✉"} for b in d["briefe"]
                  if not b.get("auf") and b["datum"] <= heute.isoformat()]
        pakete += [{"id": "fest-" + s, "art": "fest", "titel": post.FESTE[f][1], "zeichen": post.FESTE[f][0]} for s, f, _ in post.offene_feste(heute, self._geburtstag()) if s not in d["feste"]]
        if wochen:
            pakete.append({"id": wochen[0], "art": "woche", "titel": "Päckchen von Franzi", "zeichen": "🎁", "morgen": heute_schon, "warten": len(wochen) - 1})
        naechste = _montag(heute) + timedelta(days=7)
        return {"pakete": pakete, "funde": [self._fund(a, i) for i, a in enumerate(d["auf"])], "satz": self._satz(len(d["auf"])), "gesamt": 52,
                "naechstes": None if len(d["auf"]) + len(wochen) >= 52 else naechste.isoformat(),
                "briefe": [{"id": b["id"], "von": b["von"], "text": b["text"], "tag": b["auf"]} for b in d["briefe"] if b.get("auf")]}

    def oeffnen(self, paket):
        """Ein Päckchen aufmachen. Rückgabe: Stand, dazu ``inhalt``, Diamanten und neue Andenken"""
        paket, heute = str(paket or ""), self._heute()
        with self.hub.lock:
            d = self._lies()
            da = next((p for p in self._post(d, heute)["pakete"] if p["id"] == paket), None)
            if not da:
                raise ValueError("Dieses Päckchen ist nicht mehr da.")
            if da.get("morgen"):
                raise ValueError("Morgen darfst du das nächste Päckchen öffnen.")
            d["start"] = d["start"] or _montag(heute).isoformat()
            betrag, grund = 0, ""
            if da["art"] == "brief":
                b = next(b for b in d["briefe"] if "brief-%s" % b["id"] == paket)
                b["auf"] = heute.isoformat()
                inhalt = {"zeichen": "✉", "fund": da["titel"], "brief": b["text"], "von": b["von"]}
                betrag, grund = b.get("diamanten") or 0, da["titel"]
            elif da["art"] == "fest":
                schluessel = paket[5:]
                fest, jahr = schluessel.rsplit("-", 1)
                z, titel, briefe = post.FESTE[fest]
                d["feste"][schluessel] = heute.isoformat()
                inhalt = {"zeichen": z, "fund": titel, "brief": briefe[int(jahr) % len(briefe)], "von": "Franzi"}
                betrag, grund = post.FEST_DIAMANTEN, titel
            else:
                d["auf"].append({"id": paket, "tag": heute.isoformat()})
                nr = len(d["auf"]) - 1
                inhalt = dict(self._fund(d["auf"][-1], nr), von="Franzi", buchstabe=post.BUCHSTABEN[post.buchstabe(nr)])
                betrag, grund = post.DIAMANTEN, "Überraschungspost: %s" % inhalt["fund"]
            self._schreibe(d)
        n = betrag if betrag and self.hub.diamanten_geben(betrag, grund, "franzi", "schatzkiste:" + paket) else 0
        neu = []
        if da["art"] == "woche":
            self.hub.familie.erfolg("post", len(d["auf"]))
            neu = self.hub.abenteuer.aus_erfolg("post")
        log.info("Schatzkiste: %s geöffnet", paket)
        return dict(self.stand(), ok=True, inhalt=dict(inhalt, art_paket=da["art"], diamanten=n), neu=neu)

    def wartet(self):
        """Wie viele Päckchen lassen sich jetzt öffnen? (Marke auf der Kachel)"""
        d, heute = self._lies(), self._heute()
        return sum(not p.get("morgen") for p in self._post(d, heute)["pakete"]) + sum(1 for k in d["kapseln"] if not k.get("geoeffnet") and k["bis"] <= heute.isoformat())

    # ------------------------------------------------------------ Zeitkapsel
    def _kapsel_pfad(self, name):
        return self.hub._pfad(os.path.join(ORDNER, name))

    def _kapsel(self, k, heute):
        reif = k["bis"] <= heute.isoformat()
        aus = {f: k[f] for f in ("id", "name", "seit", "bis")}
        aus.update(reif=reif, tage=max(0, (date.fromisoformat(k["bis"]) - heute).days), geoeffnet=bool(k.get("geoeffnet")))
        if reif and k.get("geoeffnet"):
            aus.update(antworten=k["antworten"], heute=k.get("heute") or {}, bilder=k["bilder"], ton=bool(k.get("ton")), zahlen=k.get("zahlen") or [])
        return aus

    def kapsel_neu(self, angaben):
        """angaben: {name, bis, antworten {Frage: Text}, bilder [Data-URL], ton Data-URL oder ""}"""
        heute, bis = self._heute(), _tag(angaben.get("bis"))
        if not bis or not TAGE_MIN <= (bis - heute).days <= TAGE_MAX:
            raise ValueError("Such einen Tag aus, der mindestens eine Woche entfernt ist.")
        roh = angaben.get("antworten")
        if not isinstance(roh, dict) or set(roh) - FRAGEN_IDS:
            raise ValueError("Die Antworten passen nicht.")
        antworten = {k: str(v).strip()[:ANTWORT_MAX] for k, v in roh.items() if str(v or "").strip()}
        bilder_roh, ton_roh = angaben.get("bilder") or [], str(angaben.get("ton") or "")
        if not isinstance(bilder_roh, list) or len(bilder_roh) > BILDER_MAX:
            raise ValueError("Es passen höchstens drei Bilder hinein.")
        bilder = []
        for b in bilder_roh:
            vorn = next((v for v in PNG_JPG if str(b).startswith(v)), None)
            if not vorn:
                raise ValueError("Ein Bild konnte nicht gelesen werden.")
            bilder.append((_roh(str(b), vorn, PNG_JPG[vorn][0], BILD_MAX, "Ein Bild konnte nicht gelesen werden."), PNG_JPG[vorn][1]))
        ton = _roh(ton_roh, WAV, b"RIFF", TON_MAX, "Die Aufnahme konnte nicht gelesen werden.") if ton_roh else b""
        if not antworten and not bilder and not ton:
            raise ValueError("Leg zuerst etwas in die Kapsel.")
        self.hub.speicher_pruefen(sum(len(b) for b, _ in bilder) + len(ton))
        from . import jahrbuch
        zahlen = jahrbuch.zahlen(self.hub)
        with self.hub.lock:
            d = self._lies()
            if len(d["kapseln"]) >= KAPSELN_MAX:
                raise ValueError("Du hast schon %d Zeitkapseln. Mehr passen nicht in den Garten." % KAPSELN_MAX)
            d["nr"] += 1
            kid = "k%d" % d["nr"]
            os.makedirs(self._kapsel_pfad(""), exist_ok=True)
            namen = []
            for i, (b, endung) in enumerate(bilder):
                namen.append("%s-%d.%s" % (kid, i + 1, endung))
                with open(self._kapsel_pfad(namen[-1]), "wb") as f:
                    f.write(b)
            if ton:
                with open(self._kapsel_pfad(kid + ".wav"), "wb") as f:
                    f.write(ton)
            d["kapseln"].append({"id": kid, "name": str(angaben.get("name") or "").strip()[:40] or "Meine Zeitkapsel", "seit": heute.isoformat(), "bis": bis.isoformat(),
                                 "antworten": antworten, "bilder": namen, "ton": bool(ton), "zahlen": zahlen})
            self._schreibe(d)
        self.hub.familie.erfolg("kapsel", 1)
        return dict(self.stand(), ok=True, id=kid, neu=self.hub.abenteuer.aus_erfolg("kapsel"))

    def kapsel_aendern(self, angaben):
        """aktion: "oeffnen" (wenn der Tag da ist) oder "heute" (die Fragen noch einmal beantworten: damals - heute)"""
        with self.hub.lock:
            d = self._lies()
            k = next((k for k in d["kapseln"] if k["id"] == angaben.get("id")), None)
            if not k:
                raise ValueError("Diese Zeitkapsel gibt es nicht.")
            if k["bis"] > self._heute().isoformat():
                raise ValueError("Die Kapsel bleibt zu bis zum %s." % date.fromisoformat(k["bis"]).strftime("%d.%m.%Y"))
            if angaben.get("aktion") == "oeffnen":
                k["geoeffnet"] = k.get("geoeffnet") or self._heute().isoformat()
            elif angaben.get("aktion") == "heute" and k.get("geoeffnet") and angaben.get("frage") in FRAGEN_IDS:
                k.setdefault("heute", {})[angaben["frage"]] = str(angaben.get("text") or "").strip()[:ANTWORT_MAX]
            else:
                raise ValueError("Das geht mit der Kapsel nicht.")
            self._schreibe(d)
        return dict(self.stand(), ok=True)

    def kapsel_datei(self, kid, was):
        """Pfad von Bild ("1".."3") oder Ton ("ton") - nur wenn die Kapsel offen ist"""
        k = next((k for k in self._lies()["kapseln"] if k["id"] == kid), None)
        if not k or not k.get("geoeffnet"):
            return None
        name = kid + ".wav" if was == "ton" and k.get("ton") else k["bilder"][int(was) - 1] if was in ("1", "2", "3") and int(was) <= len(k["bilder"]) else None
        pfad = name and self._kapsel_pfad(name)
        return pfad if pfad and os.path.isfile(pfad) else None

    # ------------------------------------------------------------ Seiten
    def stand(self):
        heute = self._heute()
        with self.hub.lock:
            d = self._lies()
            if not d["start"]:
                d["start"] = _montag(heute).isoformat()
                self._schreibe(d)
        g = self._geburtstag()
        geb = None
        if g:
            geb = next(t for t in (post.feste(j, g)["geburtstag"] for j in (heute.year, heute.year + 1, heute.year + 2)) if (t - heute).days >= TAGE_MIN).isoformat()
        return {"heute": heute.isoformat(), "post": self._post(d, heute), "kapseln": [self._kapsel(k, heute) for k in d["kapseln"]], "kapseln_max": KAPSELN_MAX,
                "fragen": [{"id": i, "text": t} for i, t in FRAGEN], "geburtstag": geb}

    def eltern(self):
        """Elternbereich: eigene Briefe; von den Zeitkapseln nur, dass es sie gibt"""
        d, heute = self._lies(), self._heute()
        return {"briefe": d["briefe"], "max": BRIEFE_MAX, "kapseln": [{f: k[f] for f in ("id", "name", "seit", "bis")} for k in d["kapseln"]],
                "geoeffnet": len(d["auf"]), "heute": heute.isoformat()}

    def eltern_aendern(self, angaben):
        aktion = angaben.get("aktion")
        with self.hub.lock:
            d = self._lies()
            if aktion == "brief":
                text, von, tag = str(angaben.get("text") or "").strip(), str(angaben.get("von") or "").strip()[:BRIEF_VON] or "Mama und Papa", _tag(angaben.get("datum"))
                n = angaben.get("diamanten") or 0
                if not text or len(text) > BRIEF_TEXT:
                    raise ValueError("Bitte einen Text mit höchstens %d Zeichen schreiben." % BRIEF_TEXT)
                if not tag or tag < self._heute():
                    raise ValueError("Bitte einen Tag ab heute wählen.")
                if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 20:
                    raise ValueError("Diamanten: 0 bis 20.")
                if sum(1 for b in d["briefe"] if not b.get("auf")) >= BRIEFE_MAX:
                    raise ValueError("Es warten schon %d Briefe." % BRIEFE_MAX)
                d["nr"] += 1
                d["briefe"].append({"id": "b%d" % d["nr"], "datum": tag.isoformat(), "von": von, "text": text, "diamanten": n})
            elif aktion == "brief-weg":
                d["briefe"] = [b for b in d["briefe"] if b["id"] != angaben.get("id")]
            elif aktion == "kapsel-weg":
                kid = str(angaben.get("id") or "")
                if not KAPSEL_ID.match(kid) or not any(k["id"] == kid for k in d["kapseln"]):
                    raise ValueError("Diese Zeitkapsel gibt es nicht.")
                d["kapseln"] = [k for k in d["kapseln"] if k["id"] != kid]
                for name in os.listdir(self._kapsel_pfad("")) if os.path.isdir(self._kapsel_pfad("")) else ():
                    if re.match(re.escape(kid) + r"[-.]", name):
                        os.remove(self._kapsel_pfad(name))
            else:
                raise ValueError("Unbekannte Aktion.")
            self._schreibe(d)
        return self.eltern()
