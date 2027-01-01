"""9.3: Franzis Band-Tournee - vom Kinderzimmer bis ins große Stadion.

Jeder auf der Bass-Bühne zu Ende gespielte Song ist ein Konzert und bringt Fans: fürs Durchhalten immer ein paar, für jeden getroffenen Ton mehr. Ist ein
Ort voll, fährt der Tourbus weiter - höchstens ein Ort am Tag, damit die Reise ein paar Wochen dauert. Andenken und Diamanten kommen über
``abenteuer.AUS_ERFOLG["tournee"]``. Stand der Person: ``tournee.json`` = {"orte": [{"tag", "song"}], "hier", "gesamt", "konzerte", "tag", "songs": {titel: wie oft heute}}."""
import logging

from . import daten

log = logging.getLogger("fernsehfranzi.tournee")
DATEI = "tournee.json"
ORTE = (("zimmer", "Kinderzimmer", "Alle Kuscheltiere hören zu."), ("garage", "Garage", "Die Nachbarn klopfen im Takt mit."), ("schulhof", "Schulhof", "Die ganze Pause tanzt."),
        ("geburtstag", "Geburtstagsfest", "Torte und Musik, besser geht es nicht."), ("strand", "Strandbühne", "Sogar die Krabben wippen mit."), ("park", "Stadtpark", "Picknickdecken, so weit man sieht."),
        ("zirkus", "Zirkuszelt", "Manege frei für den Bass!"), ("burg", "Ritterburg", "Die Ritter klappern mit den Rüstungen."), ("vulkan", "Vulkan-Festival", "So heiß war noch kein Konzert."),
        ("fernsehen", "Fernsehstudio", "Achtung, Kamera läuft!"), ("weltraum", "Raumstation", "Die ganze Milchstraße hört zu."), ("stadion", "Großes Stadion", "Zehntausend Lichter, alle für dich."))
ERSTE, MEHR, JE_SONG = 90, 40, 80        # Fans für den ersten Ort, für jeden weiteren mehr; höchstens so viele für Treffer
DURCHHALTEN, KURZ = 25, 24


def noetig(ort):
    return ERSTE + MEHR * ort


class Tournee:
    def __init__(self, hub):
        self.hub = hub

    def _lies(self):
        d = daten.lies_json(self.hub._pfad(DATEI), {}) or {}
        d = d if isinstance(d, dict) else {}
        orte = [o for o in d.get("orte") or [] if isinstance(o, dict)][:len(ORTE)]
        zahl = {k: max(0, int(d[k])) if isinstance(d.get(k), (int, float)) else 0 for k in ("hier", "gesamt", "konzerte")}
        heute = self.hub.uhr().date().isoformat()
        return dict(zahl, orte=orte, tag=heute, songs=d["songs"] if d.get("tag") == heute and isinstance(d.get("songs"), dict) else {})

    def _schreibe(self, d):
        daten.schreibe_json(self.hub._pfad(DATEI), d)

    def stand(self):
        d = self._lies()
        n = len(d["orte"])
        return {"orte": [{"id": i, "name": name, "satz": satz, "noetig": noetig(k), "da": d["orte"][k] if k < n else None} for k, (i, name, satz) in enumerate(ORTE)],
                "ort": n, "hier": d["hier"], "noetig": noetig(n) if n < len(ORTE) else 0, "gesamt": d["gesamt"], "konzerte": d["konzerte"],
                "heute_weiter": bool(n and d["orte"][-1].get("tag") == d["tag"])}

    def konzert(self, eingabe):
        """Ein Song ist zu Ende gespielt. eingabe: {song, treffer, anzahl}. Rückgabe: Stand und was dieses Konzert gebracht hat"""
        song = str(eingabe.get("song") or "")[:80]
        try:
            anzahl, treffer = int(eingabe.get("anzahl")), int(eingabe.get("treffer"))
        except (TypeError, ValueError):
            raise ValueError("Das Konzert passt nicht.") from None
        if not song or not 1 <= anzahl <= 5000 or not 0 <= treffer <= anzahl:
            raise ValueError("Das Konzert passt nicht.")
        with self.hub.lock:
            d = self._lies()
            oft = d["songs"].get(song, 0) if isinstance(d["songs"].get(song, 0), int) else 0
            fans = (DURCHHALTEN if treffer * 10 >= anzahl else 5) + round(JE_SONG * treffer / anzahl)
            if anzahl < KURZ:                                                 # ein Kinderlied von 20 Sekunden ist ein kleines Konzert
                fans = (fans + 1) // 2
            if oft >= 2:                                                      # immer derselbe Song: die Leute wollen auch etwas anderes hören
                fans = (fans + 1) // 2
            d["songs"][song] = oft + 1
            d["konzerte"] += 1
            d["gesamt"] += fans
            n, geschafft = len(d["orte"]), None
            voll = False
            if n < len(ORTE):
                d["hier"] += fans
                voll = d["hier"] >= noetig(n)
                if voll and not (n and d["orte"][-1].get("tag") == d["tag"]):
                    d["orte"].append({"tag": d["tag"], "song": song})
                    d["hier"] = 0
                    geschafft = n
                elif voll:
                    d["hier"] = noetig(n)                                      # ausverkauft; morgen fährt der Bus weiter
            self._schreibe(d)
        neu = []
        if geschafft is not None:
            log.info("Tournee: %s gerockt", ORTE[geschafft][1])
            self.hub.familie.erfolg("tournee", geschafft + 1)
            neu = self.hub.abenteuer.aus_erfolg("tournee")
        return dict(self.stand(), fans=fans, geschafft=geschafft, neu=neu, morgen=voll and geschafft is None)
