"""FernsehFranzi 9 - Rechte: die eine Stelle, die sagt, was ein Profil darf.

Reine Funktionen ohne Uhr, Dateien und Hub: ``pruefe`` bekommt Profil, Aktion und (bei Starts) die Antwort des Zeitkontos und
liefert „erlaubt“ oder einen verständlichen Grund. Der Server setzt das durch (``web.py`` vor jeder Route, ``kern.py`` vor jedem
Start); die Oberfläche darf Verbotenes ausblenden, schützt aber nicht.

Grundsätze:
- Unbekannte Aktionen, Routen und Schutzstufen sind verboten.
- Eltern-Aktionen erlaubt nie ein Profil, sondern nur eine Eltern-Sitzung (PIN) - auch bei Erwachsenen.
- Zeitregeln gehören zum Profil (Einstellung ``zeit``), nicht zur Schutzstufe. Ohne Zeitangabe ist ein Start verboten.
- Die Stufe „kind“ darf genau das, was 8.x erlaubt hat.
"""
from collections import namedtuple

STUFEN = ("klein", "kind", "jugend", "erwachsen")            # streng → offen
STUFEN_NAMEN = {"klein": "Klein", "kind": "Kind", "jugend": "Jugend", "erwachsen": "Erwachsen"}

Entscheid = namedtuple("Entscheid", "erlaubt grund art")      # art: Symbol der Kachel (zeit, nacht, …, „recht“)
Zeit = namedtuple("Zeit", "erlaubt grund art")                # Antwort des Zeitkontos (samt Laune und Erst-dann)
JA = Entscheid(True, "", "")

Aktion = namedtuple("Aktion", "text stufen zeit postfach eltern grund")

_ALLE = frozenset(STUFEN)
_AB_KIND = frozenset(STUFEN[1:])
_FRAG = "Dafür brauchst du Mama oder Papa."


def _a(text, stufen=_ALLE, zeit=False, postfach=False, eltern=False, grund=_FRAG):
    return Aktion(text, stufen, zeit, postfach, eltern, grund)


AKTIONEN = {
    # Bedienen und ansehen
    "ansehen": _a("Startseite, Listen und eigene Stände lesen"),
    "bedienen": _a("Zurück, Lautstärke, Ton, Wecker ausschalten, Meldung bestätigen"),
    "geraet_dienst": _a("Meldungen der Gerätedienste (Kiosk, Eingabe)"),
    "bitten": _a("Hilfe rufen, um Zeit bitten, Umfrage beantworten"),
    # Starten
    "start_anfragen": _a("Eine App starten wollen (die Zeit prüft app_starten)"),
    "app_starten": _a("App oder Spiel starten", zeit=True),
    "abspielen": _a("Medien abspielen und die Stelle merken"),
    "ausleihen": _a("Filme in der Videothek ausleihen und zurückgeben"),
    # Tun
    "lernen": _a("Lernrunden und Übungen melden"),
    "spielen": _a("Spielstände und Funde melden"),
    "mein_tag": _a("Mein Tag abhaken, Aufgaben melden"),
    "mein_plan": _a("Eigene Listen, Prüfungen und Lernzeit in Mein Tag", frozenset(("jugend",)),
                    grund="Eigene Listen gibt es ab der Stufe „Jugend“."),
    "franzi": _a("Franzi pflegen, beschenken und einkaufen"),
    "gestalten": _a("Startseite und Belohnung aus der Auswahl der Eltern wählen"),
    "kreativ": _a("Malen, Musik und eigene Level speichern"),
    "drucken": _a("Ein Blatt zum Drucken vorschlagen (die Eltern entscheiden)"),
    "musik_teilen": _a("Eigene Musik aufs Handy holen", frozenset(("jugend", "erwachsen")), grund="Musik aufs Handy holen Mama oder Papa."),
    "musik_abholen": _a("Eine Musikdatei mit dem Code vom Fernseher abholen"),
    "gutschein": _a("Gutschein einlösen"),
    "werke_loeschen": _a("Eigene Werke löschen", _AB_KIND, grund="Löschen können hier nur Mama oder Papa."),
    "wecker_stellen": _a("Wecker selbst stellen", _AB_KIND, grund="Den Wecker stellen Mama oder Papa."),
    "kalender_eintragen": _a("Termine selbst eintragen", _AB_KIND, grund="Termine tragen Mama oder Papa ein."),
    "fernbedienung": _a("Tasten der Fernbedienung anlernen", _AB_KIND),
    "handyspiele": _a("Spielraum für Handys öffnen", _AB_KIND, grund="Mit Handys spielen geht nur mit Mama oder Papa."),
    "handy_mitspielen": _a("Mit dem Handy in einem offenen Spielraum mitspielen"),
    "internet": _a("Freigegebene Internetseiten öffnen", _AB_KIND, grund="Ins Internet geht es nur mit Mama oder Papa."),
    "internet_fragen": _a("Eine gesperrte Seite anfragen", _AB_KIND, grund="Ins Internet geht es nur mit Mama oder Papa."),
    "eingang_lesen": _a("Den eigenen Nachrichten-Eingang lesen und beantworten"),
    "nachrichten_lesen": _a("Nachrichten im Messenger lesen"),
    "familie_antworten": _a("Mama und Papa auf ihre Nachricht antworten (die Stufe „klein“ nur mit fertigen Sätzen)"),
    "post_lesen": _a("E-Mails lesen", postfach=True),
    "post_schreiben": _a("E-Mails schreiben", _AB_KIND, postfach=True, grund="E-Mails schreibst du zusammen mit Mama oder Papa."),
    "nachrichten_schreiben": _a("Nachrichten und Bilder senden", _AB_KIND,
                                grund="Nachrichten schreibst du zusammen mit Mama oder Papa."),
    # Profile
    "einblick": _a("Nachsehen, was die Eltern sehen", frozenset(("jugend",)), grund="Diese Übersicht gibt es in der Stufe „Jugend“."),   # v9 P11
    "vereinbarung": _a("Regeln mit den Eltern vereinbaren", frozenset(("jugend",)), grund="Die Vereinbarung gibt es in der Stufe „Jugend“."),   # v9 P11
    "profil_ansehen": _a("Sehen, welche Profile es gibt"),
    "profil_wechseln": _a("Einen Wechsel anfragen (ob er geht, sagt darf_wechseln)"),
    "profil_anzeige": _a("Oberfläche und Franzi aus der Auswahl der Eltern wählen"),
    # Eltern
    "eltern_anmelden": _a("PIN eingeben, abmelden"),
    "eltern_verwalten": _a("Alles im Elternbereich", eltern=True, grund="Bitte zuerst die PIN eingeben."),
}

# Solange gar nichts starten darf (Profil-Feld ``zu``): Grund und was trotzdem geht. Alles nicht Genannte ist dann verboten.
_GRUND = frozenset(("ansehen", "bedienen", "geraet_dienst", "bitten", "handy_mitspielen", "profil_ansehen", "profil_wechseln",
                    "eltern_anmelden"))
ZU = {
    # nach dem Rückfall hat noch niemand gewählt; letzte Meldungen der alten Seite (Stand, Ergebnis, Bild) gehen nicht verloren
    "auswahl": ("Wer schaut gerade? Bitte zuerst das Profil wählen.",
                _GRUND | {"abspielen", "lernen", "spielen", "kreativ"}),
    "defekt": ("Dieses Profil ist beschädigt. Bitte Mama oder Papa holen.", _GRUND),
}

KEIN_POSTFACH = "E-Mail gibt es nur im ersten Profil."


def pruefe(profil, aktion, zeit=None, eltern=False):
    """``profil``: dict mit ``stufe`` und ``postfach``. ``zeit``: ``Zeit(...)`` bei zeitgebundenen Aktionen.
    ``eltern``: es gibt eine gültige Eltern-Sitzung - zählt nur für Eltern-Aktionen."""
    a = AKTIONEN.get(aktion)
    if a is None:
        return Entscheid(False, "Das ist hier nicht erlaubt.", "recht")
    if a.eltern:
        return JA if eltern is True else Entscheid(False, a.grund, "eltern")
    if not isinstance(profil, dict) or profil.get("stufe") not in STUFEN:
        return Entscheid(False, "Dieses Profil ist nicht richtig eingerichtet. Bitte Mama oder Papa holen.", "recht")
    if profil.get("zu"):
        text, trotzdem = ZU.get(profil["zu"], ZU["defekt"])
        if aktion not in trotzdem:
            return Entscheid(False, text, "auswahl" if profil["zu"] == "auswahl" else "recht")
    if profil["stufe"] not in a.stufen:
        return Entscheid(False, a.grund, "recht")
    if a.postfach and profil.get("postfach") is not True:
        return Entscheid(False, KEIN_POSTFACH, "recht")
    if a.zeit:
        if zeit is None:
            return Entscheid(False, "Einen Moment, die Zeit steht noch nicht fest.", "uhr")
        if zeit.erlaubt is not True:
            return Entscheid(False, zeit.grund or "Das geht gerade nicht.", zeit.art or "zeit")
    return JA


def uebersicht(profil):
    """Für die Oberfläche: Aktion -> "" (erlaubt) oder Grund. Zeitgebundenes zeigt nur, ob die Stufe es erlaubt."""
    frei = Zeit(True, "", "")
    return {name: pruefe(profil, name, zeit=frei).grund for name, a in AKTIONEN.items() if not a.eltern}


# ---------------------------------------------------------------- Apps und Routen
APP_AKTION = {"spiel-browser": "internet", "internet": "internet", "spiel-handys": "handyspiele",
              "spiel-nachrichten": "nachrichten_lesen", "spiel-wecker": "wecker_stellen"}


def pruefe_app(profil, app, zeit):
    """Darf das Profil diese App starten? Erst die Stufe, dann die Zeit."""
    zusatz = APP_AKTION.get((app or {}).get("id"))
    if zusatz:
        e = pruefe(profil, zusatz)
        if not e.erlaubt:
            return e
    return pruefe(profil, "app_starten", zeit=zeit)


def _routen(tabelle):
    aus = {}
    for aktion, zeilen in tabelle.items():
        for methode, pfade in zeilen.items():
            for pfad in pfade.split():
                schluessel = (methode, "/api/" + pfad)
                if schluessel in aus:
                    raise RuntimeError("Route doppelt zugeordnet: %s %s" % schluessel)
                aus[schluessel] = aktion
    return aus


ROUTEN = _routen({
    "ansehen": {"GET": """status status/strom apps malen/sticker zeichnungen bass musikstudio meine-musik sticker aufgaben heute lernstand
        lernen lernen/karte lernen/statistik lernen/woerter lernen/raetsel lernen/kartei bass-abenteuer bass-linien band-songs hoeren stimme kalender auftritte auftritt-audio mikro retro
        retro/bereich retro/system retro/bild retro/abzeichen retro/abzeichen-bild karaoke karaoke/musik hoerbuch/liste hoerbuch/datei hoerbuch/cover
        hoerbuch/favoriten metadaten katalog hoerbuch/playlisten youtube youtube/fenster startseite wetter schule kinderwelten
        kinderwelten/geschichten kinderwelten/geschichte kinderwelten/buecher kinderwelten/kapitel kinderwelten/news
        kinderwelten/draussen kinderwelten/beitrag kinderwelten/spiele kinderwelten/raetsel kinderwelten/bild
        kinderwelten/fabrik kinderwelten/fabrik/spiel kinderwelten/fabrik/bild radar radar/ort
        radar/ueberraschung news news/bild mein-konto speicher album fotoalbum fotoalbum/liste fotoalbum/bild inhalte witze meldungen
        meintag meintag/tag nachtzimmer franzi/sichtbar franzi huepfen/kind-level huepfen/highscores nachmalen lieder lieder/archiv lieder/aufnahme
        franzi/laerm franzi/versteck fernbedienung tablett sparziel wecker wecker/ton klang englisch-ton-liste englisch-ton
        sticker-bild band-song-audio hintergrund ausmalbilder ausmalbild huepfen/level huepfen/sets huepfen/set-bild
        huepfen/figuren huepfen/figur-bild huepfen/kachel spielbilder videothek videothek/titel videothek/szene
        projekte projekte/projekt projekte/ton projekte/begleitung einmessung ueben
        musikshop musikshop/kuenstler musikshop/alben musikshop/album musikshop/probe andenken laden laden/meine laden/videothek retroshop retroshop/spiele retroshop/spiel abenteuer atelier atelier/bild tournee
        schatzkiste schatzkiste/bild schatzkiste/ton jahrbuch fit""",
                "POST": "stimme/vorab"},
    "bedienen": {"POST": """ort zurueck eingabe kurzzeit audio lautstaerke nacht meldungen/gesehen wecker/aktion hoerbuch/schlaf-ende
        hoeren hoeren/wecken hoeren/musik mikro einmessung"""},
    "geraet_dienst": {"GET": "kiosk/auftraege",
                      "POST": """geraet/cec-test geraet/fernseher kiosk/leistung kiosk/ort kiosk/domains kiosk/foto kiosk/kk-anmeldung kiosk/gesperrt
        fernbedienung/gelernt tablett/gemeldet kiosk/youtube youtube/protokoll franzi/laerm franzi/nachtbitte"""},
    "bitten": {"POST": "hilfe zeitbitte umfrage meine-musik/bitte"},
    "start_anfragen": {"POST": "start retro/start retro/neu bass/oeffne bass/bibliothek kinderwelten/spiel"},
    "abspielen": {"POST": """youtube/extern youtube/fenster hoerbuch/stand hoerbuch/favorit hoerbuch/playlist
        videothek/start videothek/stand videothek/ende"""},
    "ausleihen": {"POST": "videothek/leihen videothek/paket-leihen videothek/zurueck musikshop/kaufen musikshop/wunsch retroshop/kaufen retroshop/wunsch zeittausch"},
    "lernen": {"POST": """lernen/start lernen/weiter lernen/antwort lernen/ende lernen/truhe lernen/klasse lernen/kartei lernen/runde
        bass-abenteuer/ergebnis bass-abenteuer/mikro meintag/lesen ueben ueben/bestwerte ueben/ziel"""},
    "spielen": {"POST": "kinderwelten/fabrik/stand erfolg huepfen/highscore labyrinth/truhe labyrinth/tipp abenteuer/stand abenteuer/geschafft tournee/konzert schatzkiste/oeffnen fit/geschafft fit/teller"},
    "mein_tag": {"POST": "meintag/abhaken meintag/start meintag/ranzen meintag/aufgabe"},
    "mein_plan": {"GET": "meintag/plan", "POST": "meintag/plan"},
    "franzi": {"POST": "franzi/tun franzi/versteck franzi/kaufen franzi/angebot meintag/franzi"},
    "gestalten": {"POST": "startseite fotoalbum tablett sparziel"},
    "kreativ": {"POST": """zeichnung auftritt liederbuch huepfen/kind-level nachmalen/gemalt lieder/lied lieder/aufnahme
        lieder/aufnahme-aendern lieder/aufnahmen-ordnen lieder/song lieder/soundboard projekte/neu projekte/aendern projekte/spur
        projekte/spur-aendern projekte/ton-loeschen projekte/zurueckholen projekte/mischung projekte/leer-loeschen atelier/werk atelier/tragen
        schatzkiste/kapsel schatzkiste/kapsel-aendern"""},
    "werke_loeschen": {"POST": """auftritt/loeschen liederbuch/loeschen kind/loeschen huepfen/kind-level-loeschen lieder/lied-loeschen
        lieder/aufnahme-loeschen lieder/song-loeschen atelier/loeschen"""},
    "drucken": {"GET": "drucken drucken/tux drucken/tux-bild lernen/urkunde", "POST": "drucken"},
    "musik_teilen": {"POST": "musik/teilen"},
    "musik_abholen": {"GET": "musik/abholen"},
    "gutschein": {"POST": "gutschein"},
    "wecker_stellen": {"POST": "wecker"},
    "kalender_eintragen": {"POST": "kalender/eintrag kalender/loeschen"},
    "fernbedienung": {"POST": "fernbedienung/lernen fernbedienung/abbrechen fernbedienung/zuruecksetzen"},
    "handyspiele": {"GET": "raum/tv raum/neigung/strom", "POST": "raum/oeffnen raum/tv-aktion raum/schliessen"},
    "handy_mitspielen": {"GET": "raum/zustand", "POST": "raum/beitreten raum/aktion raum/neigung raum/sensor"},
    "internet": {"GET": "browser", "POST": "browser/oeffne musik/suche"},
    "internet_fragen": {"POST": "browser/fragen frage"},
    "nachrichten_lesen": {"GET": "telegram telegram/gespraeche postfach postfach/faden postfach/bild",
                          "POST": "telegram/gelesen album/uebernehmen postfach/gelesen"},
    "familie_antworten": {"POST": "postfach/antwort"},
    "post_lesen": {"GET": "post/gespraeche post/kontakte post/bild", "POST": "post/gelesen"},
    "post_schreiben": {"POST": "post/senden"},
    "eingang_lesen": {"GET": "eingang mitteilungen", "POST": "eingang"},
    "nachrichten_schreiben": {"GET": "kind-foto", "POST": """telegram/senden telegram/reaktion telegram/sprache telegram/sticker
        telegram/bild kind-foto bild/teilen postfach/entwurf postfach/entwurf-loeschen postfach/entwurf-bild postfach/ueberarbeiten
        postfach/senden"""},
    "einblick": {"GET": "einblick"},
    "vereinbarung": {"GET": "vereinbarung", "POST": "vereinbarung"},
    "profil_ansehen": {"GET": "profile"},
    "profil_wechseln": {"POST": "profil/wechseln"},
    "profil_anzeige": {"POST": "profil/anzeige"},
    "eltern_anmelden": {"POST": "eltern/anmelden eltern/abmelden eltern/pin eltern/probe-ende"},
})


def aktion_fuer(methode, pfad):
    """Aktion zu einer Route - None (= verboten), wenn sie niemand zugeordnet hat. Alles übrige unter /api/eltern/ braucht
    immer eine Eltern-Sitzung."""
    if methode == "HEAD":
        methode = "GET"
    aktion = ROUTEN.get((methode, pfad))
    if aktion is None and pfad.startswith("/api/eltern/"):
        return "eltern_verwalten"
    return aktion


# ---------------------------------------------------------------- Für wen ist diese Meldung? (Kopfzeile X-FF-Profil)
# Betrifft das Gerät, nennt das Profil selbst oder prüft es über die Eltern-Sitzung: nie wegen des Profils abweisen
OHNE_PROFIL = frozenset(("geraet_dienst", "handy_mitspielen", "profil_wechseln", "eltern_anmelden"))
OHNE_PROFIL_ROUTEN = frozenset("/api/" + p for p in (
    "hilfe zurueck lautstaerke audio nacht eingabe mikro hoeren hoeren/wecken stimme/vorab wecker/aktion").split())
# Diese Meldungen schicken auch Tasten-Dienst und Kiosk, die kein Profil kennen (ort nur mit „nichts läuft“, siehe web.py)
OHNE_KOPF_ROUTEN = frozenset("/api/" + p for p in "ort frage kind-foto".split())


def profil_passt(methode, pfad, aktion, gemeint, aktiv, mehrere):
    """Meint eine Änderung das Profil, das jetzt aktiv ist? ``gemeint``: Profil-ID aus der Kopfzeile oder None.
    Fehlt sie, gilt die Meldung nur, solange es ein einziges Profil gibt. Lesen ist immer erlaubt."""
    if methode != "POST" or aktion in OHNE_PROFIL or pfad in OHNE_PROFIL_ROUTEN:
        return True
    if gemeint:
        return gemeint == aktiv or pfad.startswith("/api/eltern/profil-")
    return not mehrere or aktion == "eltern_verwalten" or pfad in OHNE_KOPF_ROUTEN


# ---------------------------------------------------------------- Profilwechsel
KINDERGERAET = "Auf diesem Gerät gibt es keine Profile für Erwachsene."
PIN_NOETIG = "Für dieses Profil brauchst du Mama oder Papa (PIN)."


def rang(profil):
    """Je kleiner, desto strenger. Unbekannte Stufen gelten als strengste."""
    stufe = (profil or {}).get("stufe")
    return STUFEN.index(stufe) if stufe in STUFEN else 0


def strengstes(profile, kindergeraet=True):
    """Das strengste Profil des Geräts (bei Gleichstand das zuerst angelegte) oder None. Am Kindergerät nie ein erwachsenes."""
    moeglich = [p for p in profile if not (kindergeraet and p.get("stufe") == "erwachsen")]
    return min(moeglich, key=rang) if moeglich else None


def darf_wechseln(nach, profile, kindergeraet=True, eltern=False):
    """Darf jetzt zu ``nach`` gewechselt werden? ``eltern``: PIN eben richtig oder gültige Eltern-Sitzung.
    Ohne Eltern geht es nur zu Profilen, die die Eltern dafür freigegeben haben (``ohne_pin``), auch beim strengsten -
    sonst holt sich ein Kind mit aufgebrauchter Zeit einfach die Zeit der Geschwister. Der automatische Rückfall fragt
    nicht hier, sondern gilt als Entscheidung der Eltern (``Profile._zum_strengsten``)."""
    if not isinstance(nach, dict) or nach.get("stufe") not in STUFEN or not any(p.get("id") == nach.get("id") for p in profile):
        return Entscheid(False, "Dieses Profil gibt es nicht.", "recht")
    if nach["stufe"] == "erwachsen" and kindergeraet is not False:
        return Entscheid(False, KINDERGERAET, "recht")
    if eltern is True:
        return JA
    if nach["stufe"] != "erwachsen" and nach.get("ohne_pin") is True:
        return JA
    return Entscheid(False, PIN_NOETIG, "eltern")
