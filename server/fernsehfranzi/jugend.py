"""FernsehFranzi 9 (P11) - die Fassung für Jugendliche.

``sachlich``: ab der Stufe „jugend“ und nur, wenn Franzi aus ist. Dann gibt es weder Sticker noch Diamanten oder Franzis Aufgaben,
und die Oberfläche spricht nüchtern (web/js/jugend.js). Alles Verdiente bleibt gespeichert und ist wieder da, sobald Franzi oder die
frühere Stufe zurückkommt. Für „klein“ und „kind“ ändert sich nichts.
"""
STUFEN = ("jugend", "erwachsen")
NAMEN = {"spiel-huepfen": "Jump and Run", "spiel-garten": "Garten", "spiel-kinderwelten": "Geschichten & Rätsel",
         "spiel-insel": "Inselreise", "spiel-tierrettung": "Tierrettung", "spiel-atelier": "Modeatelier", "spiel-fit": "Fit"}
NUR_KINDER = frozenset(("spiel-aufgaben",))


def sachlich(stufe, franzi):
    return stufe in STUFEN and franzi == "aus"


def kacheln(liste):
    """Kacheln der sachlichen Fassung: ohne Franzis Aufgaben, neutrale Namen (die Kennungen bleiben)."""
    return [dict(k, name=NAMEN.get(k["id"], k["name"])) for k in liste if k["id"] not in NUR_KINDER]
