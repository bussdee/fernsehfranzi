"""FernsehFranzi 9 (P13) - Bildersätze: ein ganzer Satz Bilder statt der mitgelieferten Grafik.

Reihenfolge je Bild: einzeln hochgeladenes Bild der Eltern, dann der gewählte Satz, dann die mitgelieferte Grafik. Ein Satz muss
nicht vollständig sein. Mitgelieferte Sätze liegen unter ``web/bilder/saetze/<satz>/``, eigene unter
``<daten>/bilder/saetze/<satz>/``, beide mit denselben Pfaden wie ``web/bilder/`` und einer ``satz.json`` mit dem Namen.
Die Wahl steht in ``<daten>/bilder/satz.json`` (nicht in den Einstellungen: 8.x kennt sie nicht und stört sich nicht daran).
"""
import os
import re
import shutil
import tempfile
import threading
import zipfile

from . import bilder, daten

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "bilder")
ID = re.compile(r"\A[a-z0-9][a-z0-9-]{0,39}\Z")
ZIP_MAX = 40 * 1024 * 1024
ENTPACKT_MAX = 80 * 1024 * 1024
EIGENE_HOECHSTENS = 6


def _platz(name):
    """Bild-Platz zu einem Namen im ZIP. Ein Ordner davor stört nicht („mein-satz/spiele/keks/ameise.png“)."""
    teile = [t for t in name.replace("\\", "/").split("/") if t]
    if ".." in teile:
        return None
    return next((p for p in ("/".join(teile[i:]) for i in range(len(teile))) if p in bilder.BILDPLAETZE), None)


class Bildersatz:
    def __init__(self, ordner, web=WEB):
        self.eigene_wurzel, self.web_wurzel = os.path.join(ordner, "saetze"), os.path.join(web, "saetze")
        self._merker = os.path.join(ordner, "satz.json")
        self._sperre = threading.RLock()
        self._wahl = None

    def _ordner(self, sid):
        """Ordner eines Satzes oder None. Eigene tragen „eigen-“ vorn, sie können keinen mitgelieferten verdecken."""
        if not isinstance(sid, str) or not ID.match(sid):
            return None
        pfad = os.path.join(self.eigene_wurzel if sid.startswith("eigen-") else self.web_wurzel, sid)
        return pfad if os.path.isfile(os.path.join(pfad, "satz.json")) else None

    def wahl(self):
        """Kennung des gewählten Satzes, "" = mitgeliefert (auch, wenn es den gewählten nicht mehr gibt)."""
        if self._wahl is None:
            d = daten.lies_json(self._merker, {})
            sid = d.get("satz") if isinstance(d, dict) else ""
            self._wahl = sid if self._ordner(sid) else ""
        return self._wahl

    def datei(self, platz):
        """Bild des gewählten Satzes für einen Bild-Platz oder None."""
        sid = self.wahl()
        if not sid or platz not in bilder.BILDPLAETZE:
            return None
        pfad = os.path.join(self._ordner(sid) or "", *platz.split("/"))
        return pfad if os.path.isfile(pfad) and bilder.heil(pfad) else None

    def vorschau(self, pfad):
        """Datei eines eigenen Satzes für die Eltern-Seite („saetze/eigen-1/spiele/…“) oder None."""
        _, sid, platz = (pfad.split("/", 2) + ["", ""])[:3]
        ordner = self._ordner(sid)
        voll = os.path.join(ordner, *platz.split("/")) if ordner and platz in bilder.BILDPLAETZE else ""
        return voll if voll and os.path.isfile(voll) else None

    def _plaetze(self, sid):
        ordner = self._ordner(sid)
        return [p for p in bilder.BILDPLAETZE if ordner and os.path.isfile(os.path.join(ordner, *p.split("/")))]

    def liste(self):
        aus = [{"id": "", "name": "Mitgeliefert", "eigen": False, "anzahl": len(bilder.BILDPLAETZE), "beispiele": []}]
        for wurzel, eigen in ((self.web_wurzel, False), (self.eigene_wurzel, True)):
            for sid in sorted(os.listdir(wurzel)) if os.path.isdir(wurzel) else []:
                if self._ordner(sid) != os.path.join(wurzel, sid):
                    continue
                d, plaetze = daten.lies_json(os.path.join(wurzel, sid, "satz.json"), {}), self._plaetze(sid)
                aus.append({"id": sid, "name": str((d.get("name") if isinstance(d, dict) else "") or sid)[:40], "eigen": eigen,
                            "anzahl": len(plaetze), "beispiele": plaetze[:4]})
        return aus

    def fuer_eltern(self):
        return {"wahl": self.wahl(), "saetze": self.liste()}

    def waehlen(self, sid):
        with self._sperre:
            if sid != "" and not self._ordner(sid):
                raise ValueError("Diesen Bildersatz gibt es nicht.")
            os.makedirs(os.path.dirname(self._merker), exist_ok=True)
            daten.schreibe_json(self._merker, {"satz": sid})
            self._wahl = sid
        return self.fuer_eltern()

    def anlegen(self, name, zip_pfad):
        """Eigener Satz aus einem ZIP. Jedes Bild wird wie beim einzelnen Hochladen geprüft; Unpassendes bleibt mit Grund draußen."""
        name = " ".join(str(name or "").split())
        if not 1 <= len(name) <= 40 or not name.isprintable():
            raise ValueError("Der Bildersatz braucht einen Namen (1 bis 40 Zeichen).")
        with self._sperre:
            vorhanden = [s for s in self.liste() if s["eigen"]]
            if len(vorhanden) >= EIGENE_HOECHSTENS:
                raise ValueError("Es gibt schon %d eigene Bildersätze. Bitte zuerst einen löschen." % EIGENE_HOECHSTENS)
            try:
                z = zipfile.ZipFile(zip_pfad)
            except (zipfile.BadZipFile, OSError):
                raise ValueError("Das ist keine ZIP-Datei.") from None
            os.makedirs(self.eigene_wurzel, exist_ok=True)
            neu, nicht, plaetze = tempfile.mkdtemp(prefix=".neu-", dir=self.eigene_wurzel), [], set()
            try:
                with z:
                    eintraege = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename
                                 and i.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
                                 and not os.path.basename(i.filename).startswith(".")]
                    if len(eintraege) > 2 * len(bilder.BILDPLAETZE) or sum(i.file_size for i in eintraege) > ENTPACKT_MAX:
                        raise ValueError("Im ZIP ist zu viel (höchstens %d MB)." % (ENTPACKT_MAX // 1024 // 1024))
                    for i in eintraege:
                        platz, kurz = _platz(i.filename), os.path.basename(i.filename)[:60]
                        if not platz or platz in plaetze:
                            nicht.append("%s: %s" % (kurz, "doppelt" if platz else "kein Platz mit diesem Ordner und Namen"))
                            continue
                        try:
                            if i.file_size > bilder.BILDPLATZ_MAX_BYTES:
                                raise ValueError("Das Bild ist zu groß (höchstens 6 MB).")
                            inhalt = z.read(i)
                            bilder.pruefe_bildplatz(platz, inhalt)
                        except (ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as fehler:
                            nicht.append("%s: %s" % (kurz, fehler))
                            continue
                        ziel = os.path.join(neu, *platz.split("/"))
                        os.makedirs(os.path.dirname(ziel), exist_ok=True)
                        with open(ziel, "wb") as f:
                            f.write(inhalt)
                        plaetze.add(platz)
                if not plaetze:
                    raise ValueError("Kein Bild im ZIP passt. Ordner und Namen müssen wie in der Vorlage heißen." +
                                     (" (%s)" % nicht[0] if nicht else ""))
                daten.schreibe_json(os.path.join(neu, "satz.json"), {"name": name})
                sid = next("eigen-%d" % n for n in range(1, 1000) if not os.path.exists(os.path.join(self.eigene_wurzel, "eigen-%d" % n)))
                os.replace(neu, os.path.join(self.eigene_wurzel, sid))
            finally:
                shutil.rmtree(neu, ignore_errors=True)
        return {"id": sid, "anzahl": len(plaetze), "nicht": nicht[:20], "nicht_anzahl": len(nicht), **self.fuer_eltern()}

    def loeschen(self, sid):
        with self._sperre:
            ordner = self._ordner(sid)
            if not ordner or not sid.startswith("eigen-"):
                raise ValueError("Nur eigene Bildersätze lassen sich löschen.")
            if self.wahl() == sid:
                self.waehlen("")
            shutil.rmtree(ordner)
        return self.fuer_eltern()

    def vorlage(self, datei):
        """ZIP mit allen mitgelieferten Bildern in den richtigen Ordnern - zum Übermalen und wieder Hochladen."""
        web = os.path.dirname(self.web_wurzel)
        with zipfile.ZipFile(datei, "w", zipfile.ZIP_STORED) as z:             # Bilder sind schon gepackt, das schont den Pi
            for p in bilder.BILDPLAETZE:
                quelle = os.path.join(web, "vorgaben", p) if p in bilder.SPIEL_NUR_EIGEN else os.path.join(web, p)
                if os.path.isfile(quelle):
                    z.write(quelle, "bildersatz/" + p)
