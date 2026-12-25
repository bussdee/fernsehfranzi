"""Mein Tag: Listen/Routinen des Tages, Haken, Verlauf, laufende Routine.

Aus kern.py ausgelagert (8.0.x, Block 4): der Hub wird hineingereicht (``self.hub``), es gibt keinen Import von kern;
die Sperre bleibt beim Hub (``self.hub.lock``). Der Hub behält dünne Weiterleitungen für seine bisherige Schnittstelle.
"""
import copy
import logging
from . import belohnungen, daten
from . import franzi as franzi_mod
from . import meintag as meintag_mod

log = logging.getLogger("fernsehfranzi.hub")


class MeintagVerwaltung:
    def __init__(self, hub):
        self.hub = hub

    def _routine_laeuft(self):
        """8.0.88: Läuft gerade eine Mein-Tag-Liste, die noch nicht geschafft ist (zwischen Beginn und „fertig um“)?"""
        try:
            m = self.hub.meintag()
            if not m["aktiv"]:
                return False
            jetzt = self.hub.uhr()
            return meintag_mod.laufende_liste(m, jetzt, self.hub._ferien_heute(jetzt), self.hub.meintag_zustand) is not None
        except Exception:   # noqa: BLE001 - Standby darf daran nie scheitern
            return False

    # ------------------------------------------------------------ Mein Tag (6.2)
    def meintag(self):
        e = self.hub.einstellungen
        return dict(meintag_mod.einstellungen(e.get("meintag")), belohnungen=belohnungen.einstellungen(e.get("belohnungen")))

    def meintag_bereit(self):
        m = self.hub.meintag()
        return bool(m["aktiv"] and (m["routinen"] or m["aufgaben"] or m["ranzen"]["aktiv"] or m["lesen"]["aktiv"]))

    def meintag_heute(self, jetzt=None):
        jetzt = jetzt or self.hub.uhr()
        with self.hub.lock:
            h = meintag_mod.heute(self.hub.meintag(), jetzt, self.hub._ferien_heute(jetzt), self.hub.meintag_zustand, self.hub._schulmorgen())
        h.update(sterne=self.hub.diamanten.verfuegbar, verdient=self.hub.diamanten.verdient)
        h["diamanten"] = self.hub.diamanten.erlaubt()                     # v9: Erwachsene haben keine
        if not h["diamanten"]:
            h.update({k: 0 for k in ("sterne", "sterne_heute", "verdient") if k in h})
            h["aufgaben"] = [dict(a, sterne=0) for a in h["aufgaben"]]
        h["franzi_an"] = bool(self.hub.franzi()["aktiv"])                  # v9: ohne sie zeigt Mein Tag nichts zum Anziehen
        if self.hub.franzi()["aktiv"]:
            h["franzi"] = franzi_mod.aussehen(self.hub.franzi_zustand)     # 8.0.94: ein Aussehen für alle Franzis (Gold überall)
        if h.get("aktiv") and self.hub.franzi()["aktiv"]:
            # 6.9.37: Ist Franzi als Haustier an, gibt es nur EINEN Kleiderschrank (bei Franzi). Mein Tag zeigt dann, was die
            # Level bringen (bis Level 4 Gegenstände, danach Räume) - zum Ansehen, angezogen wird bei Franzi.
            namen = {k[0]: (k[2], k[3]) for k in franzi_mod.KATALOG}
            h["sachen"] = [{"level": lv, "art": "belohnung", "id": item, "name": namen[item][0], "symbol": namen[item][1],
                            "tage": franzi_mod.MIN_TAGE.get(item, 0),
                            "frei": h["level"] >= lv and h["sammeltage"] >= franzi_mod.MIN_TAGE.get(item, 0), "an": False, "belohnung": True}
                           for lv, item in franzi_mod.LEVEL_BELOHNUNG]
        return h

    # ------------------------------------------------------------ v9: Diamanten-Konto
    def entwurf(self):
        """Kopie des Zustands: Er gilt erst, wenn die Buchung dazu steht (``uebernehmen``)."""
        return copy.deepcopy(self.hub.meintag_zustand)

    def uebernehmen(self, z, jetzt):
        """Vorgemerkte Belohnungen buchen, dann den neuen Zustand übernehmen. Erst das Konto, dann Mein Tag: Fällt dazwischen der
        Strom aus, fehlt nur der Haken, und beim nächsten Mal bucht derselbe Schlüssel nicht doppelt.
        SpeicherFehler: Nichts hat sich geändert. Rückgabe: Summe der neu gebuchten Diamanten."""
        summe = 0
        with self.hub.lock:
            for b in z.pop(meintag_mod.BELOHNUNGEN, []):
                gebucht = self.hub.diamanten.geben(jetzt, b["betrag"], b["grund"], "meintag", b["schluessel"])
                summe += gebucht["betrag"] if gebucht else 0
            self.hub.meintag_zustand = self.hub.diamanten.spiegeln(z)
            self.hub._meintag_speichern()
        return summe

    def spiegeln(self, jetzt):
        """Nach einer Buchung außerhalb von Mein Tag: Spiegel für 8.x nachziehen."""
        with self.hub.lock:
            self.uebernehmen(meintag_mod.zustand_fuer(self.hub.meintag_zustand, jetzt.date()), jetzt)

    def _meintag_speichern(self):
        with self.hub.lock:                                  # v9: Datei und Stand gehören zum selben Profil
            daten.schreibe_json(self.hub._pfad("meintag.json"), self.hub.meintag_zustand)

    def meintag_abhaken(self, nr, schritt, an=True):
        """Das Kind hakt einen Schritt ab (oder wieder weg). Ist die Liste damit geschafft: Meldung an die Eltern."""
        jetzt = self.hub.uhr()
        with self.hub.lock:
            z, geschafft = meintag_mod.abhaken(self.hub.meintag(), jetzt, self.hub._ferien_heute(jetzt), self.entwurf(), nr, schritt, bool(an))
            self.uebernehmen(z, jetzt)
        if geschafft:
            puenktlich = (self.hub.meintag_zustand.get("puenktlich") or {}).get(str(nr))
            log.info("Mein Tag: „%s“ geschafft%s.", geschafft["name"], "" if puenktlich else " (zu spät, ohne Belohnung)")
            if puenktlich:
                self.hub.franzi_erlebnis("liste")                              # 8.0.27; 8.0.69: nur pünktlich
            liste = self.hub.meintag()["belohnungen"]["liste"]
            b = (self.hub.meintag_zustand.get("verlauf") or {}).get(jetzt.date().isoformat(), {}).get(str(nr)) or {}
            # 8.0.8: mit der Zeit je Schritt - so sieht man unterwegs, ob wirklich 2 Minuten Zähne geputzt wurde
            zeilen = ["%s %s: %s%s" % (s["symbol"] or "•", s["text"], meintag_mod.dauer_text(s["dauer_s"]),
                                       " ⚠️" if s.get("timer_s") and (s["dauer_s"] or 0) < s["timer_s"] * 0.6 else "")
                      for s in b.get("schritte", [])]
            self.hub.telegram.melde_eltern("meintag", "✅ %s%s geschafft (%s Uhr, %s)%s.\n%s" % (
                self.hub.fuer_wen(), geschafft["name"], jetzt.strftime("%H:%M"), meintag_mod.dauer_text(b.get("dauer_s")),
                (" – pünktlich" + (", " + belohnungen.text(liste) if liste and self.hub.diamanten.erlaubt() else "")) if puenktlich else " – nach %s Uhr%s" % (geschafft["fertig"], ", keine Diamanten" if self.hub.diamanten.erlaubt() else ""), "\n".join(zeilen)))
        return self.hub.meintag_heute(jetzt)

    def meintag_starten(self, nr):
        """8.0.8: Die Liste ist am Fernseher offen - ab hier misst Mein Tag die Zeit für den ersten Schritt."""
        jetzt = self.hub.uhr()
        if not isinstance(nr, int) or isinstance(nr, bool):
            raise ValueError("Diese Liste gibt es nicht.")
        with self.hub.lock:
            self.hub.meintag_zustand = meintag_mod.starten(self.hub.meintag(), jetzt, self.hub._ferien_heute(jetzt), self.hub.meintag_zustand, nr)
            self.hub._meintag_speichern()
        return {}

    def _meintag_takt(self, jetzt):
        m = self.hub.meintag()
        if not m["aktiv"]:
            return
        ferien = self.hub._ferien_heute(jetzt)
        for r, offen in meintag_mod.erinnerungen_faellig(m, jetzt, ferien, self.hub._meintag_erledigt, self.hub.meintag_zustand):
            log.info("Mein Tag: Erinnerung „%s“ (%s).", r["name"], "Beginn" if offen is None else "noch %d offen" % offen)

            # ohne Emoji: Plex-Seiten und RetroArch haben auf dem Gerät keine Emoji-Schrift
            text = "%s – los geht's!" % r["name"] if offen is None else \
                "%s – 10 Minuten sind um, noch %s offen!" % (r["name"], "1 Sache" if offen == 1 else "%d Sachen" % offen)
            # 8.0.216: alle 10 Minuten ein eigener Klang (nicht der Start-Klang), damit das Kind hört: 10 Minuten sind um
            klang = r.get("klang") if offen is None else (r.get("klang_wieder") or meintag_mod.KLANG_WIEDER)
            beginn = jetzt.replace(hour=int(r["zeit"][:2]), minute=int(r["zeit"][3:]), second=0, microsecond=0)
            self.hub.familie.nachricht(text, quelle="Mein Tag", klang=klang, reihe="meintag:%d" % r["nr"], schluessel="meintag:%s:%d:%s:%d" % (
                jetzt.date().isoformat(), r["nr"], r["zeit"], int((jetzt - beginn).total_seconds() // 60) // meintag_mod.WIEDER_MIN))
        # 8.0.6: Beginnt eine Liste, die sich „von selbst öffnet“, schaltet sich der Fernseher ein (einmal je Liste und Tag)
        laufend = meintag_mod.laufende_liste(m, jetzt, ferien, self.hub.meintag_zustand)
        if laufend and laufend["runde"] == 0 and (laufend["oeffnen"] or self.hub.schlafen):   # 8.0.63: aus dem Standby immer an
            schluessel = "meintag-an:" + laufend["schluessel"]
            if schluessel not in self.hub._meintag_erledigt:
                self.hub._meintag_erledigt.add(schluessel)
                log.info("Mein Tag: „%s“ beginnt - Fernseher an.", laufend["name"])
                self.hub.nachtruhe, self.hub.nachthimmel, self.hub._dunkel_bis = False, False, 0
                self.hub.cec_befehl("an")
                self.hub.aufwachen("Routine")
        for r, fertig, anzahl in meintag_mod.nicht_geschafft(m, jetzt, ferien, self.hub._meintag_erledigt, self.hub.meintag_zustand):
            log.info("Mein Tag: „%s“ nicht geschafft (%d von %d).", r["name"], fertig, anzahl)
            self.hub.telegram.melde_eltern("meintag", "⏰ %s%s nicht geschafft (%d von %d erledigt, fertig um %s Uhr)." %
                                       (self.hub.fuer_wen(getattr(self.hub, "pid", None)), r["name"], fertig, anzahl, r["fertig"]))
        if len(self.hub._meintag_erledigt) > 50:
            self.hub._meintag_erledigt = set(list(self.hub._meintag_erledigt)[-20:])

    def _laufende_routine(self, jetzt):
        try:
            return meintag_mod.laufende_liste(self.hub.meintag(), jetzt, self.hub._ferien_heute(jetzt), self.hub.meintag_zustand)
        except (KeyError, TypeError, ValueError):
            return None
