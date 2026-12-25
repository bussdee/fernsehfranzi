"""FernsehFranzi 9.0.4 - Zeichentablett: die zwei Tasten am Stift belegt das Kind selbst (Gestalten → „Mein Zeichentablett“).

Einstellung ``tablett`` (nur Abweichungen): ``{"tasten": {"1": funktion, "2": funktion}, "druck": "leicht|normal|fest",
"drehen": 0|180}``. ``drehen`` stellen die Eltern (Tablett andersherum hinlegen, für Linkshänder).

Die Stift-Tasten liest eingabe.py mit. In „Malen“ und auf der Prüfseite bekommt die Seite F18/F19 und führt die Funktion
selbst aus; in fremden Programmen schickt eingabe.py deren Tastenkürzel (siehe Logik.stift_knopf dort).
"""
FUNKTIONEN = (
    ("rueckgaengig", "↩️ Rückgängig"),
    ("wiederholen", "↪️ Doch wieder hin"),
    ("radierer", "🧽 Radierer an und aus"),
    ("farbe", "🎨 Nächste Farbe"),
    ("groesse", "🖌️ Dicker oder dünner"),
    ("fuellen", "🪣 Füllen an und aus"),
    ("nichts", "🚫 Nichts"),
)
NAMEN = dict(FUNKTIONEN)
VORGABE = {"1": "rueckgaengig", "2": "radierer"}
DRUCK = ("leicht", "normal", "fest")
DREHEN = (0, 180)
# Was es in fremden Programmen gibt: überall Strg+Z, in Tux Paint mehr. Die Seite sagt das dem Kind ehrlich.
IN_PROGRAMMEN = {"rueckgaengig", "wiederholen"}
IN_TUXPAINT = {"rueckgaengig", "wiederholen", "radierer"}


def pruefe(einst):
    if not isinstance(einst, dict) or set(einst) - {"tasten", "druck", "drehen"}:
        raise ValueError("Zeichentablett: ungültige Angaben.")
    tasten = einst.get("tasten", {})
    if not isinstance(tasten, dict) or any(k not in VORGABE or f not in NAMEN for k, f in tasten.items()):
        raise ValueError("Zeichentablett: unbekannte Taste oder Funktion.")
    if einst.get("druck", "normal") not in DRUCK:
        raise ValueError("Zeichentablett: Druck leicht, normal oder fest.")
    if isinstance(einst.get("drehen", 0), bool) or einst.get("drehen", 0) not in DREHEN:
        raise ValueError("Zeichentablett: Drehen 0 oder 180 Grad.")


def wirksam(einst):
    e = einst if isinstance(einst, dict) else {}
    return {"tasten": dict(VORGABE, **(e.get("tasten") or {})), "druck": e.get("druck", "normal"), "drehen": e.get("drehen", 0)}


def aendern(einst, wunsch, eltern=False):
    """Neue Einstellung aus einer Änderung des Kindes (Tasten, Druck) oder der Eltern (dazu Drehen). Unbekanntes -> ValueError."""
    if not isinstance(wunsch, dict) or set(wunsch) - ({"tasten", "druck", "drehen"} if eltern else {"tasten", "druck"}):
        raise ValueError("Zeichentablett: ungültige Angaben.")
    pruefe(wunsch)
    e = wirksam(einst)
    e["tasten"].update(wunsch.get("tasten") or {})
    e.update({k: wunsch[k] for k in ("druck", "drehen") if k in wunsch})
    neu = {"tasten": {k: f for k, f in e["tasten"].items() if f != VORGABE[k]}}
    if e["druck"] != "normal":
        neu["druck"] = e["druck"]
    if e["drehen"]:
        neu["drehen"] = e["drehen"]
    return neu


def geraet(d):
    """Meldung von eingabe.py: angestecktes Tablett oder None (abgezogen)."""
    if not isinstance(d, dict) or not d.get("name"):
        return None
    zahl = lambda k, hoch: d[k] if isinstance(d.get(k), int) and not isinstance(d.get(k), bool) and 0 <= d[k] <= hoch else 0  # noqa: E731
    return {"name": str(d["name"])[:60], "stufen": zahl("stufen", 65535)}
