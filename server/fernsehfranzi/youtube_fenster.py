"""FernsehFranzi 9 - YouTube im eigenen Browser-Fenster.

Im Kiosk-Browser bricht YouTube nach etwa 44 s ab (Fehler 5), in einem normalen Chromium-Fenster nicht. Deshalb startet
``kiosk.py`` für die Videos ein zweites, nicht ferngesteuertes Fenster mit ``yt-rahmen.html``. Hier steht, was darin läuft:

- Die Abspielliste baut der Server aus der Auswahl der Eltern (``youtube_fuer_tv``). Startseite und Fenster nennen nur Kachel,
  Kategorie und Eintrag; IDs von außen nimmt niemand an.
- Das Fenster bekommt einen eigenen Schlüssel, der nur für ``/api/youtube/fenster`` gilt und mit dem Fenster endet. Der
  Kiosk-Token bleibt aus der Seite heraus, denn dort läuft auch das Skript von YouTube.
- Die Stelle im Video liegt beim Profil (``youtube-stand.json``).
"""
import hmac
import logging
import secrets

from . import daten

log = logging.getLogger("youtube")

SEITE = "http://localhost:8765/yt-rahmen.html"
STAND = "youtube-stand.json"
LANG_S, ANFANG_S, SCHLUSS_S = 300, 30, 30        # gemerkt wird ab 5 min Länge, nicht ganz am Anfang oder Ende
STAENDE_MAX, LISTE_MAX = 60, 500
SPEICHERN_S = 60                                  # so oft höchstens auf die SD-Karte (dazu bei Pause und Ende)
STILL_S = 45                                      # so lange nichts vom Fenster gehört: hängt oder ist abgestürzt
START_S = 75                                      # so lange darf ein Pi 3 zum Öffnen brauchen


def abspielliste(kategorie):
    """Einträge einer Kategorie in der Reihenfolge der Eltern, Playlisten aufgeklappt."""
    aus = []
    for nr, e in enumerate(kategorie.get("eintraege") or []):
        if e.get("art") == "video":
            aus.append({"id": e["id"], "titel": e.get("titel") or "", "eintrag": nr})
        else:
            videos = e.get("videos") or []
            for i, v in enumerate(videos):
                aus.append({"id": v, "titel": "%s (%d/%d)" % (e.get("titel") or "Playlist", i + 1, len(videos)), "eintrag": nr})
    return aus


class YoutubeFenster:
    def __init__(self, hub):
        self.hub = hub
        self.lock = hub.lock                      # eine Sperre für beides, sonst könnten sie sich gegenseitig blockieren
        self.nr = 0
        self.lauf = None                          # das offene Fenster
        self.zuletzt_eintrag = None               # für die Liste nach dem Schließen

    # ------------------------------------------------------------ Starten und Schließen
    def starten(self, app_id, kategorie, eintrag):
        """Rückgabe (ok, Meldung). Rechte, Zeit, Sperren und Wartung prüft ``Hub.starte`` wie bei jeder App."""
        hub = self.hub
        app = hub.app(app_id)
        if not app or app.get("typ") != "youtube":
            return False, "Diese App gibt es nicht."
        kat = next((k for k in hub.youtube_fuer_tv(app_id).get("kategorien") or [] if k.get("name") == kategorie), None)
        nr = next((i for i, e in enumerate((kat or {}).get("eintraege") or []) if e.get("id") == eintrag), None)
        if nr is None:
            return False, "Dieses Video ist nicht freigegeben."
        liste = abspielliste(kat)[:LISTE_MAX]
        stelle = next((i for i, v in enumerate(liste) if v["eintrag"] == nr), None)
        if stelle is None:
            return False, "In dieser Playlist sind gerade keine Videos zu finden. Bitte Mama oder Papa fragen."
        profil = hub.profile.ablage.aktiv_id
        ok, text = hub.starte(app_id, merken=False)
        if not ok:
            return False, text
        with self.lock:
            self.schliessen("neues Video")
            self.nr += 1
            jetzt = hub.monoton()
            self.lauf = {"nr": self.nr, "schluessel": secrets.token_urlsafe(24), "app": app_id, "profil": profil, "liste": liste,
                         "stelle": stelle, "seit": jetzt, "gehoert": None, "gespeichert": jetzt, "auftrag_nr": hub.auftrag_nr,
                         "staende": self._lesen(), "geaendert": False}
            self.zuletzt_eintrag = nr
            hub.auftrag("youtube", url="%s#f=%s" % (SEITE, self.lauf["schluessel"]), fenster=self.nr)
        log.info("YouTube-Fenster %d: %s, %d Videos ab %d.", self.nr, app_id, len(liste), stelle + 1)
        return True, "Video startet ..."

    def beenden(self, grund):
        """Das Fenster gilt als zu (jemand anderes schließt es gerade)."""
        with self.lock:
            lauf, self.lauf = self.lauf, None
            if lauf:
                self._schreiben(lauf)
                log.info("YouTube-Fenster %d zu (%s).", lauf["nr"], grund)
            return lauf

    def schliessen(self, grund):
        lauf = self.beenden(grund)
        if lauf:
            self.hub.auftrag("youtube_zu", fenster=lauf["nr"])

    def ort(self, app_id):
        """Die Startseite meldet, was offen ist: Etwas anderes als diese YouTube-Kachel schließt das Fenster."""
        lauf = self.lauf
        if lauf and lauf["app"] != app_id:
            self.schliessen("Startseite zeigt anderes")

    def kiosk_zu(self, nr, von_selbst=True):
        """kiosk.py: Das Fenster ist zu, von selbst (Absturz, Start gescheitert) oder weil etwas anderes kam (Wecker)."""
        with self.lock:
            if not self.lauf or self.lauf["nr"] != nr:
                return False
            self.beenden("von selbst geschlossen" if von_selbst else "etwas anderes kam")
        if von_selbst:
            self.hub.melde("Das Video ist zugegangen. Du kannst es gleich nochmal versuchen.")
        return True

    # ------------------------------------------------------------ Gespräch mit dem Fenster
    def schluessel_gueltig(self, wert):
        lauf = self.lauf
        return bool(lauf and wert and hmac.compare_digest(str(wert).encode(), lauf["schluessel"].encode()))

    def fuer_fenster(self, alles=False):
        """Was das Fenster wissen muss: anfangs die Liste, danach alle zwei Sekunden Hinweise und Pause."""
        hub = self.hub
        with self.lock:
            lauf = self.lauf
            if not lauf:
                return {"offen": False}
            lauf["gehoert"] = hub.monoton()
            hinweis = next((a for a in reversed(list(hub.auftraege)) if a["art"] == "hinweis" and a["nr"] > lauf["auftrag_nr"]), None)
            aus = {"offen": True, "pause_rest": hub.familie.pause_rest(hub.uhr()),
                   "hinweis": {"nr": hinweis["nr"], "text": hinweis.get("text", "")} if hinweis else None}
            if alles:
                aus.update(profil=lauf["profil"], liste=lauf["liste"], stelle=lauf["stelle"], klein=hub.leistung() == "pi3",
                           staende={v["id"]: lauf["staende"][v["id"]]["t"] for v in lauf["liste"] if v["id"] in lauf["staende"]})
            return aus

    def fuer_startseite(self):
        with self.lock:
            lauf = self.lauf
            if not lauf:
                return {"offen": False, "eintrag": self.zuletzt_eintrag}
            jetzt = self.hub.monoton()
            haengt = jetzt - lauf["gehoert"] > STILL_S if lauf["gehoert"] is not None else jetzt - lauf["seit"] > START_S
            if not haengt:
                return {"offen": True, "eintrag": self.zuletzt_eintrag}
            log.error("YouTube-Fenster %d antwortet nicht (%s).", lauf["nr"], "nie gemeldet" if lauf["gehoert"] is None else "hängt")
            self.schliessen("antwortet nicht")
        self.hub.melde("Das Video startet gerade nicht. Versuch es gleich nochmal.")
        return {"offen": False, "eintrag": self.zuletzt_eintrag}

    def melden(self, d):
        """Stand, Fehler oder „zurück zur Liste“ aus dem Fenster."""
        with self.lock:
            lauf = self.lauf
            if not lauf:
                return False
            lauf["gehoert"] = self.hub.monoton()
            stelle = d.get("stelle")
            if isinstance(stelle, int) and not isinstance(stelle, bool) and 0 <= stelle < len(lauf["liste"]):
                lauf["stelle"] = stelle
                self.zuletzt_eintrag = lauf["liste"][stelle]["eintrag"]
                self._merken(lauf, lauf["liste"][stelle]["id"], d.get("zeit"), d.get("dauer"))
            if isinstance(d.get("qualitaet"), str) and d["qualitaet"] and d["qualitaet"] != lauf.get("qualitaet"):
                lauf["qualitaet"] = d["qualitaet"][:12]
                log.info("YouTube-Fenster: Auflösung %r.", lauf["qualitaet"])
            if d.get("art") == "fehler":
                log.warning("YouTube-Fenster: Fehler %s bei %s s von %s.", str(d.get("code"))[:20], str(d.get("zeit"))[:8],
                            lauf["liste"][lauf["stelle"]]["id"])
            if d.get("art") == "zu":
                self.schliessen("zurück zur Liste")
            elif d.get("spielt") is not True or self.hub.monoton() - lauf["gespeichert"] >= SPEICHERN_S:
                self._schreiben(lauf)
        if d.get("spielt") is True:
            self.hub.eingabe()                    # ein laufendes Video zählt auch ohne Tastendruck
        return True

    # ------------------------------------------------------------ Stelle im Video
    def _lesen(self):
        roh = daten.lies_json(self.hub._pfad(STAND), {})
        return {k: v for k, v in (roh if isinstance(roh, dict) else {}).items()
                if isinstance(v, dict) and isinstance(v.get("t"), int) and isinstance(v.get("nr"), int)}

    def _merken(self, lauf, video, zeit, dauer):
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in (zeit, dauer)) or not 0 < dauer < 1e6 or not 0 <= zeit < 1e6:
            return
        staende = lauf["staende"]
        if dauer < LANG_S or zeit < ANFANG_S or zeit > dauer - SCHLUSS_S:
            lauf["geaendert"] = staende.pop(video, None) is not None or lauf["geaendert"]
            return
        if (staende.get(video) or {}).get("t") != int(zeit):
            staende[video] = {"t": int(zeit), "nr": max([v["nr"] for v in staende.values()], default=0) + 1}
            lauf["geaendert"] = True

    def _schreiben(self, lauf):
        lauf["gespeichert"] = self.hub.monoton()
        if not lauf["geaendert"] or lauf["profil"] != self.hub.profile.ablage.aktiv_id:
            return
        neueste = sorted(lauf["staende"].items(), key=lambda x: -x[1]["nr"])[:STAENDE_MAX]
        try:
            daten.schreibe_json(self.hub._pfad(STAND), dict(neueste))
            lauf["geaendert"] = False
        except OSError as fehler:
            log.error("Stelle im Video nicht gespeichert: %s", fehler)
