"""FernsehFranzi 9 (P18) – Beispiel-Nachrichten für „Ausprobieren“ auf der Eltern-Seite.

Dort läuft die echte Nachrichten-App, aber nie mit den echten Nachrichten: Was Eltern lesen dürfen, steht nur in ihrem Postfach,
nach der Vereinbarung mit dem Kind. ``lesen`` ersetzt deshalb jeden Weg, auf dem die App (auch die aus 8.x) Nachrichten holt.
"""
from datetime import timedelta

from .briefkasten import ANTWORT_MAX, FERTIG, Briefkasten
from . import post

ENTWURF = {"id": "probe", "an": {}, "betreff": "", "text": "", "faden": "", "bilder": [], "zeit": ""}
LEER = {"nachrichten": 0, "benachrichtigungen": 0, "neu": 0, "eintraege": [], "franzi": "begleiterin"}


def faeden(jetzt):
    def n(nr, stunden, richtung, text, **mehr):
        return dict({"id": "b%d" % nr, "zeit": (jetzt - timedelta(hours=stunden)).isoformat(timespec="seconds"), "richtung": richtung, "text": text,
                     "betreff": "", "bilder": [], "stand": "gesendet" if richtung == "raus" else "gelesen"}, **mehr)
    f = Briefkasten._faden
    return [
        f("mail:b1", "mail", "Lena", "✉️", "Schlitten fahren", [n(1, 1, "raus", "Hallo Lena, kommst du morgen mit zum Berg?", stand="wartet", standtext="Wartet auf Mama oder Papa")],
          adresse="lena@example.org", kontakt="", unbekannt=False, wartet=True, einsicht="lesen"),
        f("fam:0", "familie", "Mama und Papa", "🏠", "", [n(2, 3, "rein", "Essen ist in zehn Minuten fertig!", von="Mama")], darf_antworten=True, einsicht="familie"),
        f("tg:1", "telegram", "Ben", "🧒", "", [n(3, 6, "rein", "Spielen wir morgen?"), n(4, 5, "raus", "Ja, gern!")],
          chat=1, gruppe=False, eltern=False, gesperrt=False, eigene_texte=True, darf_antworten=True, einsicht="absender"),
        f("mail:b5", "mail", "Oma", "👵", "Weihnachten bei uns", [n(5, 30, "rein", "Hallo Mia,\n\nmagst du wieder Plätzchen mit mir backen?\n\nDeine Oma")],
          adresse="oma@example.org", kontakt="k1", unbekannt=False, darf_antworten=True, einsicht="lesen"),
    ]


def postfach(jetzt, suche=""):
    return {"stufe": "kind", "name": "Mia", "suche": str(suche)[:60], "faeden": Briefkasten._liste(faeden(jetzt), suche),
            "arten": {"mail": True, "telegram": True}, "darf": {"schreiben": True, "mail": True, "familie": True},
            "regeln": {"freigabe": "jede", "einsicht": "alles", "waehlbar": False}, "entwuerfe": [], "fertig": list(FERTIG), "spaeter": 0,
            "telegram": {"aktiv": True, "antworten": ["👍 Okay!", "Komme gleich!"], "gesendet": 1, "grenze": 60, "reaktionen": ["👍", "❤"],
                         "vip_bis": "", "sprache": False, "bild": False},
            "empfaenger": [{"art": "familie", "id": "0", "name": "Mama und Papa", "symbol": "🏠", "info": "Kommt auf der Eltern-Seite an"},
                           {"art": "mail", "id": "k1", "name": "Oma", "symbol": "👵", "info": "oma@example.org"},
                           {"art": "telegram", "id": 1, "name": "Ben", "symbol": "🧒", "info": "Telegram", "eigene_texte": True}],
            "grenzen": {"mail": post.KIND_TEXT_MAX, "telegram": 300, "familie": ANTWORT_MAX, "betreff": post.BETREFF_MAX, "bilder": post.BILDER_KIND}}


def lesen(pfad, abfrage, jetzt):
    """Antwort für einen lesenden Weg zu Nachrichten; None = der Weg hat nichts mit Nachrichten zu tun."""
    if pfad == "/api/postfach":
        return postfach(jetzt, abfrage.get("suche", [""])[0])
    if pfad == "/api/postfach/faden":
        kennung = abfrage.get("id", [""])[0]
        return next((f for f in faeden(jetzt) if f["id"] == kennung), None) or faeden(jetzt)[0]
    if pfad in ("/api/telegram/gespraeche", "/api/post/gespraeche"):
        return {"aktiv": False, "antworten": [], "gespraeche": []}
    if pfad == "/api/meldungen":
        return {"meldungen": [], "freunde_spaeter": 0}
    if pfad in ("/api/eingang", "/api/mitteilungen"):
        return dict(LEER)
    return None
