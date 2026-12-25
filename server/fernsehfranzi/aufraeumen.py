"""8.1-Aufräumen (Entscheidungen vom 22.12.2026): Kacheln, die es nicht mehr gibt, und Kacheln, die zusammengelegt wurden.

Reine Logik ohne Hub, damit die Migration einzeln getestet werden kann:
- ``ENTFERNT``: Kachel-ID -> Name. Die Kacheln sind weg; alte Nutzungszahlen behalten so ihren Namen in der Statistik.
- ``ZUSAMMEN``: Kachel-ID -> neue Kachel. Gutschein und Sticker wohnen jetzt als Reiter in „Mein Konto“.
- ``migriere(einst)``: räumt die Einstellungen der Eltern auf (idempotent, Rückgabe = Liste der Änderungen fürs Protokoll).
  Lieblinge und eigene Reihenfolgen zeigen danach nie ins Leere; was Eltern bei Gutschein/Sticker eingestellt hatten,
  geht nicht verloren (war eine davon an, bleibt „Mein Konto“ an).
Gespeicherte Spielstände (Highscores, Erfolge, Rekorde) bleiben unangetastet - sie stören nicht und kosten kaum Platz.
"""

ENTFERNT = {
    "spiel-snake": "Snake", "spiel-drei": "Drei Gewinnt", "spiel-steine": "Steine-Brecher",
    "spiel-korb": "Korb-Fangen", "spiel-rallye": "Franzi-Rallye", "spiel-echo": "Farben-Echo",
    "spiel-duell": "Zu zweit", "spiel-witz": "Witz",
}
ZUSAMMEN = {"spiel-gutschein": "spiel-konto", "spiel-sticker": "spiel-konto"}
# Kacheln mit Inhalten aus dem Netz: ab Werk aus. Jede hat ihren eigenen Schalter mit Vorgabe „aus“ (kinderwelten.aktiv,
# radar.aktiv, browser.aktiv; Kinder-News erst mit einer RSS-Adresse der Eltern). Eine Migration braucht es dafür nicht:
# Wer sie eingeschaltet hat, behält sie (tests/test_81_aufraeumen.py prüft beides).
AB_WERK_AUS = ("spiel-news", "spiel-radar", "spiel-browser", "spiel-kinderwelten")


def neue_id(app_id):
    """Wohin eine alte Kachel-ID heute zeigt: neue Kachel, None (entfernt) oder sie selbst."""
    if app_id in ZUSAMMEN:
        return ZUSAMMEN[app_id]
    if app_id in ENTFERNT:
        return None
    return app_id


def _liste(alt):
    neu = []
    for x in alt:
        y = neue_id(x) if isinstance(x, str) else x
        if y is not None and y not in neu:
            neu.append(y)
    return neu


def migriere(einst):
    """Einstellungen aufräumen. Ändert ``einst`` an Ort und Stelle, gibt die Änderungen als Text zurück."""
    aenderungen = []
    sz = einst.get("spielzimmer")
    if isinstance(sz, dict):
        alte = {k: sz[k] for k in list(sz) if k in ENTFERNT or k in ZUSAMMEN}
        if alte:
            zusammen = [v for k, v in alte.items() if k in ZUSAMMEN and isinstance(v, dict)]
            for k in alte:
                del sz[k]
            # War Gutschein oder Sticker an (ab Werk an), bleibt „Mein Konto“ an - auch wenn die Konto-Kachel selbst aus war.
            konto = sz.get("spiel-konto") if isinstance(sz.get("spiel-konto"), dict) else None
            if konto is not None and konto.get("aktiv") is False and any(v.get("aktiv", True) is not False for v in zusammen):
                konto["aktiv"] = True
                aenderungen.append("Mein Konto eingeschaltet (enthält jetzt Gutschein und Sticker)")
            aenderungen.append("Einstellungen entfernter Kacheln gelöscht: " + ", ".join(sorted(alte)))
    st = einst.get("startseite")
    if isinstance(st, dict) and isinstance(st.get("lieblinge"), list):
        neu = _liste(st["lieblinge"])
        if neu != st["lieblinge"]:
            st["lieblinge"] = neu
            aenderungen.append("Lieblinge aufgeräumt")
    kr = einst.get("kachel_reihenfolge")
    if isinstance(kr, dict):
        for bereich, liste in kr.items():
            if isinstance(liste, list):
                neu = _liste(liste)
                if neu != liste:
                    kr[bereich] = neu
                    aenderungen.append("Reihenfolge „%s“ aufgeräumt" % bereich)
    return aenderungen
