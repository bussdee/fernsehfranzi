"""FernsehFranzi 9.0.6 - Sparziel: Das Kind sucht sich etwas aus und spart seine Diamanten darauf.

Zur Wahl steht, was sich mit Diamanten bekommen lässt: Dinge aus Franzis Shop (nicht im Besitz, nicht ausgeblendet, aufstellbar) und
die Angebote der Eltern. Gemerkt wird nur die Kennung (``motivation.json``, Feld „sparziel“); Name und Preis kommen immer frisch.
Gekauft wird wie bisher im Shop - das Ziel hält nichts zurück und kostet nichts.
"""
from . import franzi


def waehlbar(hub):
    if not hub.diamanten.erlaubt() or not hub.franzi()["aktiv"]:
        return []
    einst, z = hub.franzi(), hub.franzi_zustand if isinstance(hub.franzi_zustand, dict) else {}
    aus = [{"id": "angebot:%d" % a["nr"], "name": a["name"], "symbol": a.get("symbol") or "🎁", "preis": a["preis"], "von": "eltern"}
           for a in einst["angebote"] if a.get("aktiv", True)]
    besitz = set(z.get("besitz") or [])
    for item, _art, name, symbol, _preis, start in franzi.KATALOG:
        if start or item in besitz or item in franzi.NICHT_KAUFBAR or item in einst.get("aus", []) or franzi.raum_fehlt({"besitz": besitz}, item):
            continue
        preis = franzi.grundpreis(einst, item)
        if preis:
            aus.append({"id": "shop:%s" % item, "name": name, "symbol": symbol, "preis": preis, "von": "shop"})
    return sorted(aus, key=lambda x: (x["von"] != "eltern", x["preis"], x["name"]))


def stand(hub):
    """Das gewählte Ziel mit Fortschritt - oder None (keins gewählt, schon gekauft, nicht mehr im Shop)."""
    kennung = hub.motivation.z.get("sparziel")
    ziel = next((x for x in waehlbar(hub) if x["id"] == kennung), None) if kennung else None
    if not ziel:
        return None
    hat = hub.diamanten.verfuegbar
    return dict(ziel, hat=min(hat, ziel["preis"]), fehlt=max(0, ziel["preis"] - hat))


def setzen(hub, kennung):
    with hub.lock:
        if kennung and not any(x["id"] == kennung for x in waehlbar(hub)):
            raise ValueError("Das kannst du dir gerade nicht aussuchen.")
        hub.motivation.z["sparziel"] = kennung or ""
        hub.motivation.speichern()
    return fuer_tv(hub)


def fuer_tv(hub):
    return {"ziel": stand(hub), "waehlbar": waehlbar(hub), "stand": hub.diamanten.verfuegbar}
