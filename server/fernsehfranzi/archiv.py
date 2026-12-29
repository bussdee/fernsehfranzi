"""FernsehFranzi 6.9.41 - Archiv-Ordner für Filme und Musik aus dem Heimnetz (FileBrowser-Freigaben).

Die Eltern tragen je einen Freigabelink für Filme und für Musik ein. Im Elternbereich erscheint der Inhalt der obersten
Ebene (Filme/Serien bzw. Alben/Lieder als Ordner oder Dateien); jeder Eintrag wird einzeln freigegeben. Am Fernseher
zeigen die Kacheln „Filme“ und „Musik“ nur die freigegebenen Einträge (Player: video.js bzw. hoerbuch.js).

Filme können eine **Belohnung** sein: ``frei`` = zählt nicht zum Zeitlimit, ``sperre`` = auch in Sperrzeiten erlaubt
(z. B. ein Film am Wochenende morgens). Alles ab Werk aus (CONTRACT 6): ohne Ordner und ohne Freigabe keine Kachel.

Einstellung (einstellungen["archiv"]): {"video": {"ordner": link, "freigaben": {pfad: {"frei": bool, "sperre": bool}}},
                                        "musik": {"ordner": link, "freigaben": {pfad: {}}}}
"""
import re

from . import hoerbuch

ARTEN = {"video": {"app": "archiv-video", "name": "Filme", "endungen": hoerbuch.VIDEO, "typ": "video"},
         "musik": {"app": "archiv-musik", "name": "Musik", "endungen": hoerbuch.AUDIO, "typ": "hoerbuch"}}
APP_ART = {a["app"]: art for art, a in ARTEN.items()}
FREIGABEN_MAX = 500
FLAGGEN = ("frei", "sperre")
SERIEN_ORDNER_MAX = 12
SERIEN_ID = re.compile(r"^s\d{1,3}$")


def einstellungen(e):
    e = e if isinstance(e, dict) else {}
    erg = {}
    for art in ARTEN:
        x = e.get(art) if isinstance(e.get(art), dict) else {}
        fr = x.get("freigaben") if isinstance(x.get("freigaben"), dict) else {}
        erg[art] = {"ordner": str(x.get("ordner") or ""),
                    "freigaben": {str(p): {f: bool((v or {}).get(f)) for f in FLAGGEN} if art == "video" else {"gratis": True} if (v or {}).get("gratis") else {}      # 9.1: gratis im Musik-Shop
                                  for p, v in fr.items() if _quelle_da(str(x.get("ordner") or ""), str(p))}}       # 9.0.11: Link gelöscht -> sein Inhalt auch
    return erg


def serien_ordner(e):
    """9.0.9: Eigene Ordner nur für Serien (einstellungen["serien_ordner"]): {"nr": letzte Nummer, "liste": [{"id": "s1", "name", "link",
    "tmdb": Infos und Bilder von TMDB, "sammlung": [Pfade von Unterordnern, die selbst mehrere Serien enthalten]}]}."""
    e = e if isinstance(e, dict) else {}
    return {"nr": int(e.get("nr") or 0), "liste": [dict({"tmdb": True, "sammlung": []}, **o) for o in e.get("liste") or [] if isinstance(o, dict)]}


def _quelle_da(ordner, pfad):
    """Gibt es den Link noch, zu dem „@2/Film“ gehört? (Nur nicht erreichbar zählt als da.)"""
    kopf = pfad.split("/")[0]
    return not hoerbuch.QUELLE.match(kopf) or kopf.startswith("@s") or int(kopf[1:]) <= len(hoerbuch.links(ordner))


def mit_serien(a, e):
    """Archiv-Einstellungen samt Serien-Ordnern: Sie hängen als benannte Quellen „@s1“ am Film-Ordner. Freigegeben ist der ganze Ordner;
    welche Serie das Kind sieht, entscheidet die Videothek je Serie."""
    ordner = serien_ordner(e)["liste"]
    if ordner:
        v = a["video"]
        a["video"] = {"ordner": "\n".join([z for z in [v["ordner"]] if z] + ["@%s %s" % (o["id"], o["link"]) for o in ordner]),
                      "freigaben": dict(v["freigaben"], **{"@" + o["id"]: {f: False for f in FLAGGEN} for o in ordner}), "serien": ordner}
    return a


def ist_serien_ordner(pfad):
    """Liegt der Pfad in einem Serien-Ordner?"""
    return str(pfad or "").startswith("@s") and bool(hoerbuch.QUELLE.match(pfad.split("/")[0]))


def pruefe_serien_ordner(e, freigabe_fehler):
    if not isinstance(e, dict) or set(e) - {"nr", "liste"} or not isinstance(e.get("nr", 0), int) or not isinstance(e.get("liste", []), list):
        raise ValueError("Serien-Ordner: ungültige Angaben.")
    liste = e.get("liste", [])
    if len(liste) > SERIEN_ORDNER_MAX:
        raise ValueError("Höchstens %d Serien-Ordner." % SERIEN_ORDNER_MAX)
    for o in liste:
        if not isinstance(o, dict) or set(o) - {"id", "name", "link", "tmdb", "sammlung"} or not SERIEN_ID.match(str(o.get("id"))):
            raise ValueError("Serien-Ordner: ungültige Angaben.")
        if not isinstance(o.get("name"), str) or not 1 <= len(o["name"].strip()) <= 30:
            raise ValueError("Serien-Ordner: Bitte einen Namen eintragen (höchstens 30 Zeichen).")
        link = o.get("link")
        if not isinstance(link, str) or len(hoerbuch.links(link)) != 1 or len(link.split()) != 1 or freigabe_fehler(link):
            raise ValueError("Serien-Ordner „%s“: Der Link %s." % (o["name"][:30], (freigabe_fehler(link) if isinstance(link, str) and link.strip() else None) or "fehlt oder ist ungültig"))
        s = o.get("sammlung", [])
        if not isinstance(o.get("tmdb", True), bool) or not isinstance(s, list) or len(s) > 200 or any(
                not isinstance(p, str) or hoerbuch.sauberer_pfad(p) != p or oberster(p) != "@" + o["id"] for p in s):
            raise ValueError("Serien-Ordner „%s“: ungültige Angaben." % o["name"][:30])
    if len({o["id"] for o in liste}) != len(liste):
        raise ValueError("Serien-Ordner: doppelte Kennung.")
    return e


def pruefe(e, freigabe_fehler):
    """Eingabe der Eltern prüfen. freigabe_fehler(link) -> Fehlertext oder None."""
    if not isinstance(e, dict) or set(e) - set(ARTEN):
        raise ValueError("Archiv: ungültige Angaben.")
    for art, x in e.items():
        name = ARTEN[art]["name"]
        if not isinstance(x, dict) or set(x) - {"ordner", "freigaben"}:
            raise ValueError("Archiv %s: ungültige Angaben." % name)
        link = x.get("ordner", "")
        if isinstance(link, str) and hoerbuch.benannte(link):
            raise ValueError("Archiv %s: ungültiger Link." % name)
        if not isinstance(link, str) or (link and freigabe_fehler(link)):
            raise ValueError("Archiv-Ordner %s %s" % (name, (freigabe_fehler(link) if isinstance(link, str) else None) or "ungültig."))
        fr = x.get("freigaben", {})
        if not isinstance(fr, dict) or len(fr) > FREIGABEN_MAX:
            raise ValueError("Archiv %s: zu viele oder ungültige Freigaben." % name)
        for pfad, v in fr.items():
            if hoerbuch.sauberer_pfad(pfad) != pfad or not pfad or oberster(pfad) != pfad:
                raise ValueError("Archiv %s: ungültiger Eintrag „%s“." % (name, pfad))
            if not isinstance(v, dict) or set(v) - set(FLAGGEN if art == "video" else FLAGGEN + ("gratis",)) or any(not isinstance(b, bool) for b in v.values()):
                raise ValueError("Archiv %s: ungültige Angaben zu „%s“." % (name, pfad))
            if art == "musik" and any(v.get(f) for f in FLAGGEN):
                raise ValueError("Archiv Musik: Belohnungen gibt es nur bei Filmen.")
    return e


def oberster(pfad):
    """Oberster Eintrag eines Pfads ("Film A/CD1/x.mp4" -> "Film A"; 8.0.13: "@2/Film B/x.mp4" -> "@2/Film B")."""
    teile = hoerbuch.sauberer_pfad(pfad).split("/")
    if teile[0].startswith("@s") and hoerbuch.QUELLE.match(teile[0]):         # 9.0.9: ein Serien-Ordner ist als Ganzes eingetragen
        return teile[0]
    return "/".join(teile[:2]) if hoerbuch.QUELLE.match(teile[0]) and len(teile) > 1 else teile[0]


def als_belohnung(app, flaggen):
    """Die App, wie sie für einen Belohnungs-Film gilt (frei: kein Limit; sperre: auch in Sperrzeiten)."""
    neu = dict(app)
    if (flaggen or {}).get("frei"):
        neu["zeit"] = "frei"
        neu.pop("limit_min", None)
    if (flaggen or {}).get("sperre"):
        neu["sperr_erlaubt"] = "alle"
    return neu
