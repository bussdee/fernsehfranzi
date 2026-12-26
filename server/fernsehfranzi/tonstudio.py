"""FernsehFranzi 9 - Tonstudio am Fernseher: verbindet Bibliothek (``projekte.py``), Üben (``ueben.py``) und Mehrspur mit dem Hub.

Der Hub hält genau ein ``Tonstudio``. Es merkt sich nichts über die Person: Jede Methode liest den Ordner des aktiven Profils.
Dem Gerät gehört nur ``einmessung.json`` (Verzögerung je Ton-Ausgang), denn Mikro und Fernseher sind für alle dieselben.

**Anschluss an P3 (Diamanten-Konto):** nur ``_belohnen``. Solange der Hub kein ``diamanten_geben`` hat, gibt es keine Diamanten.
"""
import logging
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time

from . import auftritte as auftritte_mod, band_songs as band_songs_mod, daten, lieder as lieder_mod, liederbuch as liederbuch_mod
from . import musikstudio as musikstudio_mod, projekte, qr, ueben

log = logging.getLogger("fernsehfranzi.tonstudio")

EINMESSUNG = "einmessung.json"
MESSUNG_MAX_MS = 900
LMMS = "lmms"
BEGLEITUNGEN = "begleitung-cache"
PLATZ_FREI = 1024 ** 3                          # so viel bleibt auf der Karte immer frei
LINK_S = 600                                    # so lange gilt der Code zum Abholen am Handy
LINKS_MAX = 8
FORMATE = {"wav": "audio/wav", "m4a": "audio/mp4"}


def _ffmpeg(pfad, rate, sekunden):
    """9.0.13: Lied als rohe Proben (mono, 16 Bit). Der Browser am Pi 3 brauchte dafür 70 MB am Stück und stürzte ab."""
    try:
        r = subprocess.run(["nice", "-n", "5", "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", pfad, "-vn", "-t", str(sekunden), "-ac", "1", "-ar", str(rate),
                            "-f", "s16le", "pipe:1"], stdin=subprocess.DEVNULL, capture_output=True, timeout=90, check=False)
    except (OSError, subprocess.TimeoutExpired) as fehler:
        log.warning("Begleitung: %s", fehler)
        raise ValueError("Der Song lässt sich gerade nicht umrechnen.") from None
    if r.returncode or len(r.stdout) < rate:
        log.warning("Begleitung: %s", r.stderr.decode("utf-8", "replace").strip()[-200:])
        raise ValueError("Dieser Song lässt sich nicht umrechnen.")
    return r.stdout


class Tonstudio:
    def __init__(self, hub):
        self.hub = hub
        self._links = {}
        self._umzug_offen = False
        self._rechnet = threading.Lock()                # 9.0.13: ein Lied nach dem anderen umrechnen

    def begleitung(self, song, rechnen=_ffmpeg):
        """9.0.13: Band-Song als Begleitung für die Mehrspur-Aufnahme: rohe Proben in der Rate des Mischpults.
        Einmal umgerechnet liegt er fertig im Datenordner (BEGLEITUNGEN), gut 11 MB je Song."""
        b = self.hub.band_song_datei(song)
        if not b:
            raise ValueError("Diesen Song gibt es nicht mehr.")
        with self._rechnet:
            fertig = os.path.join(self.hub.ordner, BEGLEITUNGEN, self._fertig_name(b[0]))
            try:
                with open(fertig, "rb") as f:
                    return f.read()
            except OSError:
                pass
            roh = rechnen(b[0], projekte.RATE, projekte.SEKUNDEN_MAX)
            try:
                os.makedirs(os.path.dirname(fertig), exist_ok=True)
                if shutil.disk_usage(os.path.dirname(fertig)).free > PLATZ_FREI:
                    with open(fertig + ".neu", "wb") as f:
                        f.write(roh)
                    os.replace(fertig + ".neu", fertig)
            except OSError as fehler:
                log.warning("Begleitung nicht abgelegt: %s", fehler)
            return roh

    @staticmethod
    def _fertig_name(pfad):
        s = os.stat(pfad)                               # neue Aufnahme unter gleichem Namen = neue Datei
        return "%s-%d-%d.s16" % (os.path.splitext(os.path.basename(pfad))[0], s.st_size, int(s.st_mtime))

    def begleitungen_vorbereiten(self, rechnen=_ffmpeg):
        """9.0.13: Alle Band-Songs vorab umrechnen und Fertiges ohne Song weglegen. Ruht, solange etwas läuft. Gibt offene Songs zurück."""
        ordner, soll, offen = os.path.join(self.hub.ordner, BEGLEITUNGEN), set(), 0
        for s in band_songs_mod.lade(self.hub.ordner):
            b = self.hub.band_song_datei(s["id"])
            if not b:
                continue
            name = self._fertig_name(b[0])
            soll.add(name)
            if os.path.exists(os.path.join(ordner, name)):
                continue
            if self.hub.leistungsmodus():
                offen += 1
                continue
            try:
                self.begleitung(s["id"], rechnen)
                log.info("Begleitung vorbereitet: %s", s["titel"])
            except ValueError:
                continue                                # steht schon im Protokoll
        if os.path.isdir(ordner):
            for name in os.listdir(ordner):
                if name.endswith((".s16", ".s16.neu")) and name not in soll:
                    with self._rechnet:
                        os.remove(os.path.join(ordner, name))
        return offen

    def begleitungen_starten(self, warten=time.sleep):
        def lauf():
            warten(120)                                 # erst fertig hochfahren
            while True:
                offen = 1
                try:
                    offen = self.begleitungen_vorbereiten()
                except Exception:   # noqa: BLE001 - nur Vorarbeit, das Studio geht auch ohne
                    log.exception("Begleitungen vorbereiten")
                warten(60 if offen else 900)            # neue Songs der Eltern kommen so von allein dran
        threading.Thread(target=lauf, daemon=True, name="begleitungen").start()

    @property
    def wurzel(self):
        return self.hub.person_ordner

    # ------------------------------------------------------------ Bibliothek
    def _stand(self):
        """Verzeichnis, abgeglichen mit den alten Ablagen. Nur unter ``hub.lock`` aufrufen."""
        for was, wo in ((lieder_mod.waisen_aufnehmen, self.hub.lieder_ordner()), (auftritte_mod.waisen_aufnehmen, self.wurzel)):
            try:
                was(wo)
            except OSError as fehler:
                log.warning("Meine Musik: Aufräumen verschoben: %s", fehler)
        stuecke = self.hub._meine_musik_liste()
        # Eigene Texte ohne ihren Band-Song sind gerade nicht spielbar, gehören aber weiter zum Kind
        da = {s["id"] for s in stuecke if s["art"] == "lied"}
        stuecke = stuecke + [{"art": "lied", "id": x["id"], "titel": x.get("titel") or "Mein Lied", "zeit": x.get("zeit", ""), "text": x.get("text", ""),
                              "ohne_band": True} for x in liederbuch_mod.lade(self.wurzel) if x["id"] not in da]
        d, gespeichert = projekte.abgleichen(self.wurzel, stuecke, self.hub.uhr())
        self._umzug_offen = not gespeichert
        return d, {(s["art"], s["id"]): s for s in stuecke}

    @staticmethod
    def _kurz(p, nach):
        teile = [nach[t["art"], t["id"]] for t in p["teile"] if (t["art"], t["id"]) in nach]
        zahl = {a: sum(t["art"] == a for t in teile) for a in projekte.ARTEN}
        return {"id": p["id"], "titel": p["titel"], "bild": p["bild"], "zeit": p["zeit"], "sammel": bool(p.get("sammel")), "tempo": p["tempo"],
                "text": bool(p["text"]) or any(t["art"] == "lied" and t.get("text") for t in teile), "spuren": sum(s["art"] == "mikro" for s in p["spuren"]),
                "mischungen": len(p["mischungen"]), "takte": zahl["takt"] + zahl["song"], "auftritte": zahl["auftritt"], "klaenge": zahl["aufnahme"]}

    def liste(self):
        with self.hub.lock:
            d, nach = self._stand()
        alle = sorted((self._kurz(p, nach) for p in d["projekte"]), key=lambda p: p["zeit"], reverse=True)
        return {"projekte": alle, "papierkorb": [{k: s.get(k) for k in ("id", "name", "art", "sekunden", "projekt_titel", "weg")} for s in d["papierkorb"]],
                "umzug_offen": self._umzug_offen, "bilder": list(projekte.BILDER)}

    def projekt(self, pid):
        with self.hub.lock:
            d, nach = self._stand()
            return self._ganz(projekte.finde(d, pid), nach)

    def _ganz(self, p, nach):
        offen = {(b["art"], b["id"]) for b in musikstudio_mod.bitten(self.wurzel)}
        teile = [dict(nach[t["art"], t["id"]], bitte=(t["art"], t["id"]) in offen) for t in p["teile"] if (t["art"], t["id"]) in nach]
        teile.sort(key=lambda t: t["zeit"], reverse=True)
        ton = lambda s: dict(s, url="/api/projekte/ton?projekt=%s&id=%s" % (p["id"], s["id"]))
        return dict({k: p[k] for k in ("id", "titel", "bild", "angelegt", "zeit", "text", "tempo")}, sammel=bool(p.get("sammel")), teile=teile,
                    bitte=("projekt", p["id"]) in offen, spuren=[ton(s) for s in p["spuren"]], mischungen=[ton(m) for m in p["mischungen"]],
                    grenzen={"spuren": projekte.EIGENE_SPUREN_MAX, "sekunden": projekte.SEKUNDEN_MAX, "rate": projekte.RATE,
                             "mischungen": projekte.MISCHUNGEN_MAX}, effekte=list(projekte.EFFEKTE))

    def _mit(self, tun, pid=None):
        """``tun(Stand, jetzt)`` unter dem Schloss. Volle Karte wird zur verständlichen Meldung."""
        with self.hub.lock:
            d, nach = self._stand()
            try:
                e = tun(d, self.hub.uhr())
            except OSError as fehler:
                log.error("Meine Musik nicht gespeichert: %s", fehler)
                raise projekte.VollFehler("Das ließ sich gerade nicht speichern. Vielleicht ist die Speicherkarte voll.") from None
            return self._ganz(projekte.finde(d, pid), nach) if pid else e

    def neu(self, d):
        p = self._mit(lambda s, jetzt: projekte.neu(self.wurzel, s, d.get("titel"), jetzt))
        log.info("Meine Musik: neues Lied %s.", p["id"])
        return self.projekt(p["id"])

    def aendern(self, d):
        return self._mit(lambda s, jetzt: projekte.aendern(self.wurzel, s, d.get("id"), d, jetzt), d.get("id"))

    def verknuepfen(self, pid, art, kennung):
        """Neues Stück aus einem anderen Raum (Takt, großes Lied, Auftritt) ins Projekt legen. Schlägt das fehl, bekommt es beim
        nächsten Öffnen ein eigenes Projekt - das Stück selbst ist schon gespeichert."""
        if not pid:
            return
        try:
            with self.hub.lock:
                d, _ = projekte.abgleichen(self.wurzel, [], self.hub.uhr())
                projekte.verknuepfen(self.wurzel, d, pid, art, kennung, self.hub.uhr())
        except (OSError, ValueError) as fehler:
            log.warning("Meine Musik: %s %s nicht zugeordnet: %s", art, kennung, fehler)

    def vergessen(self, art, kennung):
        try:
            with self.hub.lock:
                d, _ = projekte.abgleichen(self.wurzel, [], self.hub.uhr())
                projekte.vergessen(self.wurzel, d, art, kennung)
        except (OSError, ValueError) as fehler:
            log.warning("Meine Musik: Verweis auf %s %s bleibt stehen: %s", art, kennung, fehler)

    # ------------------------------------------------------------ Spuren und Mischungen
    def spur_speichern(self, q, roh):
        try:
            versatz = float(q.get("versatz_ms") or 0)
        except ValueError:
            raise ValueError("Spur: falsche Angabe.") from None
        pid = q.get("projekt")
        self._mit(lambda s, jetzt: projekte.spur_speichern(self.wurzel, s, pid, q.get("id"), roh, q.get("name"), q.get("art"), versatz, jetzt))
        log.info("Meine Musik: Spur in %s gespeichert (%d KB).", pid, len(roh) // 1024)
        return self.projekt(pid)

    def spur_aendern(self, d):
        return self._mit(lambda s, jetzt: projekte.spur_aendern(self.wurzel, s, d.get("projekt"), d.get("id"), d, jetzt), d.get("projekt"))

    def ton_loeschen(self, d):
        return self._mit(lambda s, jetzt: projekte.ton_loeschen(self.wurzel, s, d.get("projekt"), d.get("id"), jetzt), d.get("projekt"))

    def zurueckholen(self, d):
        self._mit(lambda s, jetzt: projekte.zurueckholen(self.wurzel, s, str(d.get("id") or ""), jetzt))
        return self.liste()

    def mischung_speichern(self, q, roh):
        pid = q.get("projekt")
        m = self._mit(lambda s, jetzt: projekte.mischung_speichern(self.wurzel, s, pid, q.get("id"), roh, jetzt))
        log.info("Meine Musik: %s in %s gespeichert.", m["name"], pid)
        return self.projekt(pid)

    def ton_pfad(self, pid, sid):
        with self.hub.lock:
            d, _ = projekte.abgleichen(self.wurzel, [], self.hub.uhr())
            return projekte.ton_pfad(self.wurzel, d, pid, sid)

    # ------------------------------------------------------------ Projekt löschen (nur über die Eltern, leere selbst)
    def bitte_titel(self, pid):
        with self.hub.lock:
            d, _ = self._stand()
            return projekte.finde(d, pid)["titel"]

    def leer_loeschen(self, d):
        """Ein leeres Projekt darf das Kind selbst wegräumen."""
        def tun(s, jetzt):
            p = projekte.finde(s, d.get("id"))
            if p["spuren"] or p["mischungen"] or p["teile"] or p["text"]:
                raise ValueError("Da ist noch etwas drin. Frag Mama oder Papa, ob es weg darf.")
            projekte.loeschen(self.wurzel, s, p["id"], jetzt)
        self._mit(tun)

    def projekt_loeschen(self, pid):
        """Nach dem Ja der Eltern: das Projekt samt den Stücken, die nur hier vorkommen. Takte in anderen großen Liedern bleiben."""
        with self.hub.lock:
            d, _ = self._stand()
            p = projekte.finde(d, pid)
            woanders = {(t["art"], t["id"]) for x in d["projekte"] if x is not p for t in x["teile"]}
            teile = sorted(p["teile"], key=lambda t: t["art"] == "takt")              # Takte zuletzt: vorher muss das große Lied weg
            projekte.loeschen(self.wurzel, d, pid, self.hub.uhr())
            for t in teile:
                if (t["art"], t["id"]) in woanders:
                    continue
                try:
                    self.hub._musik_stueck_loeschen(t["art"], t["id"])
                except ValueError as fehler:
                    log.info("Meine Musik: %s %s bleibt (%s)", t["art"], t["id"], fehler)

    # ------------------------------------------------------------ Einmessung (je Ton-Ausgang)
    def _ausgang(self):
        return self.hub.ton["ziel"] if self.hub.ton["ziel"] in ("hdmi", "klinke", "kopfhoerer") else "hdmi"

    def _messungen(self):
        m = daten.lies_json(os.path.join(self.hub.ordner, EINMESSUNG), {})
        return m if isinstance(m, dict) else {}

    def einmessung(self):
        m, ziel = self._messungen().get(self._ausgang()), self._ausgang()
        return {"ausgang": ziel, "ms": m.get("ms") if isinstance(m, dict) else None, "zeit": m.get("zeit") if isinstance(m, dict) else None}

    def einmessen(self, d):
        ms, ziel = d.get("ms"), d.get("ausgang")
        if ziel != self._ausgang():
            raise ValueError("Der Ton läuft inzwischen woanders. Bitte noch einmal messen.")
        if not isinstance(ms, (int, float)) or isinstance(ms, bool) or not 0 <= ms <= MESSUNG_MAX_MS:
            raise ValueError("Die Messung ist ungültig.")
        with self.hub.lock:
            m = dict(self._messungen(), **{ziel: {"ms": round(ms, 1), "zeit": self.hub.uhr().isoformat(timespec="minutes")}})
            daten.schreibe_json(os.path.join(self.hub.ordner, EINMESSUNG), m)
        log.info("Mehrspur eingemessen: %s %.1f ms.", ziel, ms)
        return self.einmessung()

    # ------------------------------------------------------------ Üben
    def _bass_tage(self):
        return self.hub.familie.zustand.get("bass_tage") or {}

    def _plan(self, d):
        stand = self.hub.bass_abenteuer()
        m = next((m for m in stand["missionen"] if m["id"] == stand["naechste"]["id"]), None)
        songs = [{"id": "band-" + s["id"], "titel": s["titel"]} for s in band_songs_mod.fuer_tv(self.hub.ordner) if not s.get("stufe")]
        linien = [{"id": x["id"], "titel": x["titel"]} for x in self.hub.bass_linien()["linien"] if not x.get("band")]
        return ueben.plan(d, self.hub.uhr().date(), m, (songs + linien)[:1] if not d["songs"] else songs + linien)

    def ueben(self):
        heute = self.hub.uhr().date()
        with self.hub.lock:
            d = ueben.lade(self.wurzel)
            if not (d["tage"].get(heute.isoformat()) or {}).get("plan"):
                self._plan(d)
                try:
                    ueben._schreibe(self.wurzel, d)
                except OSError as fehler:
                    log.warning("Übungsplan nicht gespeichert: %s", fehler)
        return dict(ueben.auswertung(d, heute, self._bass_tage()), heute=ueben.heute_stand(d, heute), tempo=d["tempo"], belohnung=self._mit_belohnung())

    def geuebt(self, angaben):
        heute = self.hub.uhr().date()
        with self.hub.lock:
            d = ueben.lade(self.wurzel)
            fertig, plan_geschafft = ueben.melde(self.wurzel, d, angaben, heute)
        diamant = plan_geschafft and self._belohnen(heute)
        return dict(self.ueben(), neu=fertig, plan_geschafft=plan_geschafft, diamant=bool(diamant))

    def ueben_bestwerte(self, d):
        with self.hub.lock:
            s = ueben.lade(self.wurzel)
            ueben.bestwerte(self.wurzel, s, d.get("songs"))
        return self.ueben()

    def ueben_ziel(self, d):
        with self.hub.lock:
            ueben.ziel_setzen(self.wurzel, ueben.lade(self.wurzel), d.get("tage"))
        return self.ueben()

    def _stufe(self):
        return self.hub.profile.recht().get("stufe")

    def _mit_belohnung(self):
        return self._stufe() in ("klein", "kind") and hasattr(self.hub, "belohnen")

    def _belohnen(self, heute):
        """Der einzige Anschluss an das Diamanten-Konto (P3). Der Schlüssel sorgt für höchstens eine Buchung am Tag."""
        if not self._mit_belohnung():
            return False
        try:
            return self.hub.belohnen("ueben", "Übungsplan geschafft", "musik", "uebungsplan:%s" % heute.isoformat())
        except (OSError, RuntimeError, ValueError) as fehler:
            log.warning("Übungsplan: Diamant nicht gebucht: %s", fehler)
            return False

    # ------------------------------------------------------------ Studio-Startseite
    def startseite(self):
        """Dazu, was ``Hub.musikstudio`` meldet: die Profi-Tür, der heutige Plan und die letzten Lieder."""
        k = next((k for k in self.hub.kacheln() if k["id"] == LMMS), None)
        l, u, stufe = self.liste(), self.ueben(), self._stufe()
        return {"profi": {"id": LMMS, "name": k["name"], "frei": k["frei"], "grund": k.get("grund") or ""} if k else None,
                "projekte": l["projekte"][:3], "projekte_anzahl": len(l["projekte"]), "umzug_offen": l["umzug_offen"],
                "ueben": {"fertig": sum(s["fertig"] for s in u["heute"]["schritte"]), "schritte": len(u["heute"]["schritte"]), "ziel": u["ziel"],
                          "tage_geuebt": u["tage_geuebt"], "serie": u["serie"]},
                "sachlich": stufe in ("jugend", "erwachsen"), "teilen": stufe in ("jugend", "erwachsen") and bool(self.hub.lan_adressen())}

    # ------------------------------------------------------------ Export
    def _tondatei(self, art, kennung, pid=None):
        """(Pfad, Titel) eines Stücks, das als Datei hinausgehen kann."""
        if art == "ton":
            with self.hub.lock:
                d, _ = projekte.abgleichen(self.wurzel, [], self.hub.uhr())
                pfad = projekte.ton_pfad(self.wurzel, d, pid, kennung)
                if pfad:
                    p = projekte.finde(d, pid)
                    s = next(s for s in p["spuren"] + p["mischungen"] if s["id"] == kennung)
                    return pfad, "%s - %s" % (p["titel"], s["name"])
        elif art == "auftritt":
            f = auftritte_mod.datei(self.wurzel, str(kennung or ""))
            if f:
                return f[0], next(x["titel"] for x in auftritte_mod.alle_auftritte(self.wurzel) if x["id"] == kennung)
        elif art == "aufnahme":
            pfad = self.hub.lied_aufnahme_pfad(kennung)
            if pfad:
                o = self.hub.lieder_ordner()
                return pfad, next(x["name"] for x in lieder_mod.aufnahmen(o) + lieder_mod.aeltere(o) if x["id"] == kennung)
        raise ValueError("Diese Aufnahme gibt es nicht mehr.")

    def ausgeben(self, pfad, titel, format_="original"):
        """(Bytes, MIME, Dateiname) - „m4a“ rechnet ffmpeg um (für jedes Handy), sonst geht die Datei hinaus, wie sie ist."""
        endung = pfad.rsplit(".", 1)[-1]
        if format_ == "m4a" and endung != "m4a":
            ordner = tempfile.mkdtemp(prefix="ff-musik-")
            try:
                ziel = os.path.join(ordner, "musik.m4a")
                if not self.hub.system.als_m4a(pfad, ziel):
                    raise ValueError("Das Umwandeln hat nicht geklappt. Bitte die WAV-Datei nehmen.")
                pfad, endung = ziel, "m4a"
                with open(pfad, "rb") as f:
                    roh = f.read()
            finally:
                shutil.rmtree(ordner, ignore_errors=True)
        else:
            with open(pfad, "rb") as f:
                roh = f.read()
        name = re.sub(r"[^\w .()-]+", "", titel, flags=re.U).strip()[:60] or "Musik"
        return roh, FORMATE.get(endung) or auftritte_mod.MIME.get(endung, "application/octet-stream"), "%s.%s" % (name, endung)

    def fuer_eltern(self):
        with self.hub.lock:
            d, nach = self._stand()
            ganz = [self._ganz(p, nach) for p in sorted(d["projekte"], key=lambda p: p["zeit"], reverse=True)]
        for p in ganz:
            for t in p["teile"]:
                for weg in ("spuren", "marken", "folge"):
                    t.pop(weg, None)
        return {"projekte": ganz, "m4a": bool(shutil.which("ffmpeg")), "ueben": self.ueben()}

    def eltern_datei(self, q):
        return self.ausgeben(*self._tondatei(q.get("art"), q.get("id"), q.get("projekt")), q.get("format") or "original")

    def teilen(self, d):
        """Jugend und Erwachsene: Code für genau diese eine Datei, LINK_S lang. Rückgabe {qr, adresse, minuten}."""
        adressen = self.hub.lan_adressen()
        if not adressen:
            raise ValueError("Dafür muss die Handy-Seite eingeschaltet sein. Das geht im Elternbereich.")
        pfad, titel = self._tondatei(d.get("art"), d.get("id"), d.get("projekt"))
        jetzt = self.hub.monoton()
        with self.hub.lock:
            self._links = {k: x for k, x in self._links.items() if x[2] > jetzt}
            while len(self._links) >= LINKS_MAX:
                self._links.pop(min(self._links, key=lambda k: self._links[k][2]))
            code = secrets.token_urlsafe(18)
            self._links[code] = (pfad, titel, jetzt + LINK_S)
        adresse = "%s/api/musik/abholen?code=%s" % (adressen[-1], code)
        return {"qr": qr.svg(adresse), "adresse": adresse, "minuten": LINK_S // 60, "titel": titel}

    def abholen(self, code):
        x = self._links.get(str(code or ""))
        if not x or x[2] <= self.hub.monoton() or not os.path.isfile(x[0]):
            raise ValueError("Dieser Code gilt nicht mehr. Hol dir am Fernseher einen neuen.")
        return self.ausgeben(x[0], x[1], "m4a" if shutil.which("ffmpeg") else "original")
