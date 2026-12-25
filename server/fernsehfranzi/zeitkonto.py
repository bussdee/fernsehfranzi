"""Zeitkonto (neu in 3.4) - reine Logik, mit Testuhr prüfbar.

Gezählt wird auf dem Server. Der Server ruft ``tick`` regelmäßig auf (z. B. alle 5 s) und
speichert ``konto.zustand`` alle 30 s; ein Neustart ändert am Konto nichts.

Modell 3.4:
- Je App ``zeit``: "frei" (kein Timer) oder "zaehlt" (allgemeiner Tages-Timer ``budget_min``).
  Optional ``limit_min``: höchstens X min am Tag - Zahl oder {"schultag": X, "frei": Y} - zusätzlich zum
  allgemeinen Timer (Entscheidung 8.1). Alter Wert "nie" gilt wie "frei".
- ``sperrzeiten``: Liste {name, von, bis, tage, ferien_frei, nacht}. Darf über Mitternacht gehen; gehört zu dem Tag,
  an dem sie beginnt. In einer Sperrzeit ist jede App gesperrt, außer sie erlaubt sie (``sperr_erlaubt``:
  Liste von Namen oder "alle"). Gilt für alle Apps, auch freie.

4.6: ``zeit`` kann auch "gaming" sein: Die Minuten zählen zum allgemeinen Timer (Bildschirmzeit) UND zur Gaming-Zeit
``gaming_min`` (je Tagesart) - Gaming ist ein Teil der Bildschirmzeit. Eine freie App mit ``limit_min`` hat nur ihr eigenes
Limit („nur eigenes Limit“). Bonus der Eltern und Lernbonus gelten für beide Töpfe. ``bundesland`` und ``ferien_auto``:
Ferien des Landes per Knopf bzw. von selbst (siehe ferien.py).

8.1 (Zeit & Regeln neu geordnet) - ein Modell, überall dieselben Begriffe:
- **Zeit-Arten** (Töpfe): 📺 Bildschirmzeit (alles, was Zeit kostet) und ihre Teile 🎮 Spiele (``gaming``),
  🌐 Internet, 🎬 Filme & Videos (``multimedia``). Dazu je App ein eigenes Limit.
- **Zusatzzeit** gibt es für jede Zeit-Art (``TOEPFE``): "alle" (= „für alles“, hebt jede Grenze, auch App-Limits),
  "bildschirm" (alles außer Spielen: Bildschirmzeit, Internet, Filme - wie es der Bildschirm-Gutschein verspricht) und gezielt
  "gaming"/"internet"/"multimedia".
  Gezielte Zusatzzeit gilt nur für diese Art - und kostet die übrige Bildschirmzeit nicht (``_gezielt_verbraucht``).
  Woher sie kommt (Eltern-Knopf, Telegram, Gutschein, Diamanten, Lernen …) steht in ``bonus_quellen``; verdiente Zeit
  geht in den Topf ``verdienen_topf``. Übrige Zusatzzeit bleibt bis Sonntagabend (je Topf).
- **Sperrzeiten** haben eine feste ``id`` (Umbenennen behält die Ausnahmen der Apps), optional andere Zeiten an freien
  Abenden (``von_frei``/``bis_frei``: Sperrzeit über Mitternacht → zählt der nächste Morgen, sonst der Tag selbst) und bei
  Nacht-Sperrzeiten „Gute Nacht bis“ (``gute_nacht_bis``/``_frei``): Gute Nacht ist in Nacht-Sperrzeiten erlaubt, aber nur
  bis dahin. Vorrang: Eltern-Sperre > besonderer Gutschein > Sperrzeit (außer Ausnahme der App) > Laune > Erst-dann > Zeit.
"""
import copy
from datetime import date, datetime, time as uhrzeit, timedelta

from . import wochenkonto

VORGABE_REGELN = {
    "budget_min": {"schultag": 90, "frei": 150},
    "gaming_min": {"schultag": 45, "frei": 75},        # 4.6: Teil der Bildschirmzeit für Apps mit zeit "gaming"
    "internet_min": {"schultag": None, "frei": None},  # 8.0.10: leer = kein eigenes Limit (nur Bildschirmzeit)
    "multimedia_min": {"schultag": None, "frei": None},
    "bundesland": "",                                   # 4.6: für „Ferien eintragen“ (z. B. "SH")
    "ferien_auto": False,                               # 4.6: neue Ferien des Landes von selbst übernehmen
    "ferien_feiertage": True,                           # 4.6: gesetzliche Feiertage gleich mit eintragen
    "sperrzeiten": [
        {"name": "Nacht", "von": "19:30", "bis": "08:00", "tage": [0, 1, 2, 3, 4, 5, 6], "ferien_frei": False, "nacht": True},
        {"name": "Schule", "von": "08:00", "bis": "14:00", "tage": [0, 1, 2, 3, 4], "ferien_frei": True, "nacht": False},
    ],
    "wochenende": [5, 6],          # date.weekday(): 5 = Samstag, 6 = Sonntag
    "ferien": [],                  # [["2026-12-21", "2027-01-06"], ...] jeweils einschließlich
    "warnungen_min": [10, 5, 1],
    "kulanz_min": 2,
    "verdienen_topf": "alle",      # 8.1: wohin verdiente Zeit geht (Lernbonus, Schatztruhe, Serie, Franzi stolz, Shop)
    "verdienen_kind": True,        # 8.0.315: das Kind darf unter Gestalten selbst wählen, wohin seine verdiente Zeit geht
}
SPERR_FELDER = {"id", "name", "von", "bis", "tage", "ferien_frei", "nacht", "von_frei", "bis_frei", "gute_nacht_bis",
                "gute_nacht_bis_frei"}
GUTE_NACHT_ID = "gute-nacht"
# 8.1: Zeit-Arten, für die es Zusatzzeit gibt - (Symbol, Name fürs Kind und die Eltern)
TOEPFE = {"alle": ("⏱️", "für alles"), "bildschirm": ("📺", "Bildschirmzeit (außer Spiele)"), "gaming": ("🎮", "Spiele"),
          "internet": ("🌐", "Internet"), "multimedia": ("🎬", "Filme & Videos")}
# 8.0.315: was das Kind für seine verdiente Zeit selbst wählen kann („für alles“ bleibt den Eltern vorbehalten)
KIND_TOEPFE = ("bildschirm", "internet", "multimedia", "gaming")


def neue_regeln(aenderungen=None):
    regeln = copy.deepcopy(VORGABE_REGELN)
    for schluessel, wert in (aenderungen or {}).items():
        if schluessel not in regeln:
            raise ValueError("Unbekannte Zeitregel: %s" % schluessel)
        regeln[schluessel] = wert
    return regeln


def alte_regeln_uebernehmen(zeit, schlafenszeit=None):
    """3.3 -> 3.4: Zeitfenster (und Schlafenszeit) werden zu Sperrzeiten; retropie_max_min liefert der Aufrufer
    an die Games-App weiter. Gibt (neue zeit-Regeln, retropie_max oder None) zurück."""
    zeit = dict(zeit or {})
    retro = zeit.pop("retropie_max_min", None)
    fenster = zeit.pop("fenster", None)
    if fenster is not None and "sperrzeiten" not in zeit:
        schul_von, schul_bis = fenster.get("schultag", ["14:00", "19:30"])
        frei_von, _ = fenster.get("frei", ["08:00", "20:00"])
        nacht_ab = schul_bis
        if schlafenszeit and schlafenszeit.get("aktiv") and schlafenszeit.get("zeit"):
            nacht_ab = min(schul_bis, schlafenszeit["zeit"])
        zeit["sperrzeiten"] = [
            {"name": "Nacht", "von": nacht_ab, "bis": frei_von, "tage": list(range(7)), "ferien_frei": False, "nacht": True},
            {"name": "Schule", "von": frei_von, "bis": schul_von, "tage": [0, 1, 2, 3, 4], "ferien_frei": True, "nacht": False},
        ]
    return zeit, retro


def tagesart(tag, regeln):
    """'schultag' oder 'frei' (Wochenende und Ferien)."""
    if tag.weekday() in regeln["wochenende"]:
        return "frei"
    return "frei" if in_ferien(tag, regeln) else "schultag"


def in_ferien(tag, regeln):
    return any(date.fromisoformat(von) <= tag <= date.fromisoformat(bis) for von, bis in regeln["ferien"])


def _uhr(text):
    stunde, minute = text.split(":")
    return uhrzeit(int(stunde), int(minute))


# 8.0.10: Teile der Bildschirmzeit - je Art ein eigenes Tageslimit (Gaming wie bisher; Internet und Multimedia neu, ab Werk
# ohne eigenes Limit: dann zählt nur die Bildschirmzeit). zeit der App -> (Regel-Feld, Zähler, Name)
TEILE = {"gaming": ("gaming_min", "gaming_s", "Spielzeit"), "internet": ("internet_min", "internet_s", "Internet-Zeit"),
         "multimedia": ("multimedia_min", "multimedia_s", "Zeit für Filme und Videos")}


def zaehlt(app):
    """Zieht diese App vom allgemeinen Timer ab? (Bildschirmzeit und ihre Teile; freie Apps und "nie" nicht)"""
    return bool(app) and app.get("zeit") in ("zaehlt",) + tuple(TEILE)


def teil(app):
    """8.0.10: "gaming" / "internet" / "multimedia" oder None."""
    return app.get("zeit") if app and app.get("zeit") in TEILE else None


def ist_gaming(app):
    return bool(app) and app.get("zeit") == "gaming"


def hat_limit(app):
    """Hat die App eine eigene Höchstgrenze (an irgendeiner Tagesart)?"""
    limit = (app or {}).get("limit_min")
    return bool(limit.get("schultag") or limit.get("frei")) if isinstance(limit, dict) else bool(limit)


def begrenzt(app):
    """Wird für diese App überhaupt gezählt? (Timer, Gaming oder nur eigenes Limit)"""
    return zaehlt(app) or hat_limit(app)


def ist_retropie(app):
    return bool(app) and app.get("typ") == "konsole"


def limit_heute(app, art):
    """Höchstens-Minuten dieser App für die Tagesart (oder None)."""
    limit = (app or {}).get("limit_min")
    if isinstance(limit, dict):
        return limit.get(art)
    return limit


def erlaubt_in(app, sperrzeit):
    """Ausnahme der App für diese Sperrzeit. 8.1: Gute Nacht ist in Nacht-Sperrzeiten immer erlaubt (bis „Gute Nacht bis“)."""
    erlaubt = (app or {}).get("sperr_erlaubt") or []
    if (app or {}).get("id") == GUTE_NACHT_ID and sperrzeit.get("nacht"):
        return True
    return erlaubt == "alle" or sperrzeit["name"] in erlaubt


def ueber_nacht(sperrzeit):
    """Reicht die Sperrzeit (mit den normalen Zeiten) über Mitternacht?"""
    return _uhr(sperrzeit["bis"]) <= _uhr(sperrzeit["von"])


def _bezugstag(sperrzeit, tag):
    """8.1: Welcher Tag entscheidet über „frei“ und „Ferien“? Über Mitternacht der nächste Morgen (Schulnacht = morgen
    ist Schule), sonst der Tag selbst."""
    return tag + timedelta(days=1) if ueber_nacht(sperrzeit) else tag


def _sperr_bereiche(sperrzeit, tag, regeln):
    """Zeiträume (beginn, ende, gute_nacht_ende) dieser Sperrzeit, die zum Kalendertag ``tag`` gehören.
    gute_nacht_ende: bis dahin darf Gute Nacht laufen (nur Nacht-Sperrzeiten, sonst None = die ganze Zeit)."""
    if tag.weekday() not in sperrzeit.get("tage", range(7)):
        return []
    bezug = _bezugstag(sperrzeit, tag)
    if sperrzeit.get("ferien_frei") and in_ferien(bezug, regeln):
        return []
    frei = tagesart(bezug, regeln) == "frei"
    von = (frei and sperrzeit.get("von_frei")) or sperrzeit["von"]
    bis = (frei and sperrzeit.get("bis_frei")) or sperrzeit["bis"]
    beginn = datetime.combine(tag, _uhr(von))
    if ueber_nacht(sperrzeit) and _uhr(von) < _uhr(sperrzeit["von"]) and _uhr(von) < uhrzeit(12):
        beginn += timedelta(days=1)        # freier Abend: Beginn erst nach Mitternacht
    ende = datetime.combine(beginn.date(), _uhr(bis))
    if ende <= beginn:
        ende += timedelta(days=1)          # über Mitternacht
    gn = None
    gn_uhr = sperrzeit.get("nacht") and ((frei and sperrzeit.get("gute_nacht_bis_frei")) or sperrzeit.get("gute_nacht_bis"))
    if gn_uhr:
        gn = datetime.combine(beginn.date(), _uhr(gn_uhr))
        if gn < beginn:
            gn += timedelta(days=1)
        gn = min(gn, ende)
    return [(beginn, ende, gn)]


def _aktiv(jetzt, regeln):
    """[(sperrzeit, beginn, ende, gute_nacht_ende)] - alle, die gerade gelten (auch die vom Vortag über Mitternacht)."""
    ergebnis = []
    for s in regeln["sperrzeiten"]:
        for tag in (jetzt.date() - timedelta(days=1), jetzt.date()):
            for beginn, ende, gn in _sperr_bereiche(s, tag, regeln):
                if beginn <= jetzt < ende:
                    ergebnis.append((s, beginn, ende, gn))
    return ergebnis


def aktive_sperrzeiten(jetzt, regeln):
    """[(sperrzeit, ende)] - alle, die gerade gelten (auch die vom Vortag, die über Mitternacht reichen)."""
    return [(s, ende) for s, _, ende, _ in _aktiv(jetzt, regeln)]


def naechste_sperrzeiten(jetzt, regeln, innerhalb_s):
    """[(sperrzeit, beginn)] - beginnen in den nächsten ``innerhalb_s`` Sekunden (oder haben eben begonnen: Sekunden < 0
    zählen nicht)."""
    ergebnis = []
    for s in regeln["sperrzeiten"]:
        for tag in (jetzt.date() - timedelta(days=1), jetzt.date(), jetzt.date() + timedelta(days=1)):
            for beginn, _, _ in _sperr_bereiche(s, tag, regeln):
                if 0 < (beginn - jetzt).total_seconds() <= innerhalb_s:
                    ergebnis.append((s, beginn))
    return ergebnis


def begonnene_sperrzeiten(jetzt, regeln, vor_hoechstens_s):
    """[(sperrzeit, beginn)] - haben vor höchstens ``vor_hoechstens_s`` Sekunden begonnen (für das Umschalten zu Beginn)."""
    return [(s, beginn) for s, beginn, _, _ in _aktiv(jetzt, regeln) if (jetzt - beginn).total_seconds() < vor_hoechstens_s]


def gute_nacht_ende(jetzt, regeln):
    """8.1: Bis wann darf Gute Nacht gerade noch laufen? (datetime in der Zukunft oder None = keine Grenze)"""
    enden = [gn for s, _, _, gn in _aktiv(jetzt, regeln) if s.get("nacht") and gn and gn > jetzt]
    return min(enden) if enden else None


def _blockiert(app, jetzt, regeln):
    """[(sperrzeit, ende, art)] - was diese App gerade sperrt. art: "sperrzeit" oder "gute_nacht" (Gute Nacht vorbei)."""
    ergebnis = []
    for s, _, ende, gn in _aktiv(jetzt, regeln):
        if not erlaubt_in(app, s):
            ergebnis.append((s, ende, "sperrzeit"))
        elif (app or {}).get("id") == GUTE_NACHT_ID and s.get("nacht") and gn and jetzt >= gn:
            ergebnis.append((s, ende, "gute_nacht"))
    return ergebnis


def gesperrt_bis(app, jetzt, regeln):
    """8.1: (sperrzeit, wirkliches Ende, art) oder None. Hängen Sperrzeiten aneinander (Nacht bis 8, Schule ab 8), zählt das
    Ende der letzten - „wieder ab 14:00“ statt „wieder ab 08:00“."""
    jetzt_sperren = _blockiert(app, jetzt, regeln)
    if not jetzt_sperren:
        return None
    s, ende, art = max(jetzt_sperren, key=lambda x: x[1])
    for _ in range(14):
        weiter = _blockiert(app, ende, regeln)
        if not weiter:
            break
        ende = max(x[1] for x in weiter)
    return s, ende, art


def sperrzeit_symbol(sperrzeit):
    if sperrzeit.get("nacht"):
        return "nacht"
    return "schule" if "schul" in sperrzeit.get("name", "").lower() else "sperrzeit"


def _gleiche_woche(alt, neu):
    """8.0.182: liegt der alte Tag (ISO-Datum) in derselben Woche (Montag bis Sonntag) wie der neue?"""
    try:
        return date.fromisoformat(alt).isocalendar()[:2] == neu.isocalendar()[:2]
    except (TypeError, ValueError):
        return False


class Zeitkonto:
    def __init__(self, regeln=None, zustand=None):
        self.regeln = regeln or neue_regeln()
        self.zustand = zustand if zustand is not None else {}
        self.woche = lambda: None            # v9: Wochenkonto dieser Person (wochenkonto.gilt) oder None = Tagesregeln
        self.faktor = lambda jetzt: 1.0      # 8.0.214: Franzis Laune „krank“ halbiert die Tageszeiten (der Hub setzt das)

    def _basis(self, minuten, jetzt):
        return int(round(minuten * self.faktor(jetzt)))

    def tag_max_s(self, tag, jetzt=None):
        """v9: Höchstwert dieses Tages im Wochenkonto in Sekunden."""
        minuten = self.woche()["tag_max_min"][tagesart(tag, self.regeln)]
        return (self._basis(minuten, jetzt) if jetzt is not None else minuten) * 60

    def _grund_s(self, tag, jetzt=None):
        """Grundzeit des Tages in Sekunden: Tagesregel oder (v9) was das Wochenkonto für diesen Tag noch hergibt."""
        w = self.woche()
        if w:
            return wochenkonto.grund_s(w, self.zustand, tag, self.tag_max_s(tag, jetzt))
        minuten = self.regeln["budget_min"][tagesart(tag, self.regeln)]
        return (self._basis(minuten, jetzt) if jetzt is not None else minuten) * 60

    def tag_verbraucht_s(self, z):
        """v9: Was von der Grundzeit dieses Tages weg ist - genutzte Zeit ohne die verbrauchte Zusatzzeit. „Heute ohne Limit“ kostet
        ab dem Knopfdruck nichts mehr."""
        genutzt = int(z.get("genutzt_s", 0))
        if z.get("ohne_limit"):
            return min(genutzt, int(z.get("ohne_limit_ab_s", 0)))
        rest = self._uebrig_s(z)
        return max(0, genutzt - sum(self._extra(z, t) * 60 - rest.get(t, 0) for t in TOEPFE))

    # ------------------------------------------------------------ Tageswechsel
    def _tag(self, jetzt):
        heute = jetzt.date().isoformat()
        if self.zustand.get("datum") != heute:
            sonder = self.zustand.get("sonder_bis")             # Gutschein über Mitternacht bleibt gültig
            # 8.0.182: verdiente Bonuszeit bleibt bis Sonntagabend - was übrig ist, geht in den neuen Tag derselben Woche
            # 8.1: je Zeit-Art (für alles, Bildschirmzeit, Spiele, Internet, Filme)
            rest = self._uebrig(self.zustand) if _gleiche_woche(self.zustand.get("datum"), jetzt.date()) else {}
            buch = self._buch_weiter()                          # v9: Wochenkonto
            kaeufe = self.zustand.get("kaeufe")                 # v9: Merkzettel für bezahlte Zeit, auch über Mitternacht (kern.kauf_merken)
            self.zustand.clear()
            self.zustand.update(datum=heute, genutzt_s=0, retropie_s=0, app_s={}, bonus_min=rest.get("alle", 0), gaming_s=0,
                                internet_s=0, multimedia_s=0, ohne_limit=False, gewarnt=[], ende_seit=None, sonder_bis=sonder)
            if kaeufe:
                self.zustand["kaeufe"] = kaeufe
            if buch is not None:
                self.zustand[wochenkonto.BUCH] = buch
            if rest.get("bildschirm"):
                self.zustand["bildschirm_bonus_min"] = rest["bildschirm"]
            extra = {t: rest[t] for t in TEILE if rest.get(t)}
            if extra:
                self.zustand["extra_min"] = extra
            if sum(rest.values()):
                self.zustand["bonus_quellen"] = [{"quelle": "↪️ Übrig aus dieser Woche", "min": sum(rest.values()), "zeit": "00:00",
                                                  "art": "uebertrag"}]
        self.zustand.setdefault("gaming_s", 0)                 # Stand von vor 4.6 (am Tag des Updates)
        self.zustand.setdefault("bonus_quellen", [])           # 8.0.32: woher die Bonuszeit heute kommt (für „Mein Konto“)
        self.zustand.setdefault("internet_s", 0)
        self.zustand.setdefault("multimedia_s", 0)
        return self.zustand

    def _buch_weiter(self):
        """v9: Den abgelaufenen Tag ins Buch des Wochenkontos schreiben. None = es gab nie eins (dann bleibt der Zustand wie in 8.x)."""
        if not self.woche() and wochenkonto.BUCH not in self.zustand:
            return None
        b = wochenkonto.buch(self.zustand)
        try:
            tag = date.fromisoformat(self.zustand["datum"])
        except (KeyError, TypeError, ValueError):
            return b
        return wochenkonto.buchen(b, tag, self.tag_verbraucht_s(self.zustand))

    # ------------------------------------------------------------ 8.1: Zusatzzeit je Zeit-Art
    @staticmethod
    def _extra(z, topf):
        if topf == "alle":
            return int(z.get("bonus_min", 0))
        if topf == "bildschirm":
            return int(z.get("bildschirm_bonus_min", 0))
        return int((z.get("extra_min") or {}).get(topf, 0))

    def _teil_grenze(self, t, art, jetzt=None):
        """Grundzeit (Minuten) eines Teils der Bildschirmzeit an dieser Tagesart, None = kein eigenes Limit."""
        w = self.woche()
        if w and not w["teile"]:
            return None                                          # v9: Wochenkonto ohne eigene Tagesgrenzen für die Teile
        wert = (self.regeln.get(TEILE[t][0]) or {}).get(art)
        if not isinstance(wert, int) or isinstance(wert, bool):
            return None
        return self._basis(wert, jetzt) if jetzt is not None else wert

    def _gezielt_verbraucht(self, z, art, jetzt=None):
        """{teil: Sekunden} - wie viel der gezielten Zusatzzeit (nur Spiele / Internet / Filme) schon verbraucht ist.
        Sie geht zuerst weg: sobald der Teil über seiner Grundzeit liegt oder die Bildschirmzeit über ihrer Grundzeit."""
        ueber = max(0, int(z.get("genutzt_s", 0)) - self._grund_s(date.fromisoformat(z["datum"]), jetzt))
        ergebnis = {}
        for t, (_, zaehler, _) in TEILE.items():
            x = self._extra(z, t) * 60
            if x <= 0:
                continue
            u = int(z.get(zaehler, 0))
            grenze = self._teil_grenze(t, art, jetzt)
            im_teil = min(x, max(0, u - grenze * 60)) if grenze is not None else 0
            c = max(im_teil, min(x, u, ueber))
            ergebnis[t] = c
            ueber = max(0, ueber - c)
        return ergebnis

    def _uebrig(self, z):
        """8.0.182/8.1: {topf: Minuten} Zusatzzeit, die von einem Tag noch übrig ist. Gezielte Zeit geht zuerst weg, dann die
        Bildschirm-Zusatzzeit, dann „für alles“ (im Topf, der am weitesten drüber ist). Tag „ohne Limit“: nichts verbraucht."""
        return {t: v // 60 for t, v in self._uebrig_s(z).items() if v >= 60}

    def _uebrig_s(self, z):
        """Dasselbe in Sekunden."""
        try:
            tag = date.fromisoformat(z["datum"])
        except (KeyError, TypeError, ValueError):
            return {}
        roh = {t: self._extra(z, t) * 60 for t in TOEPFE}
        if not any(roh.values()):
            return {}
        if z.get("ohne_limit"):
            return {t: v for t, v in roh.items() if v > 0}
        art = tagesart(tag, self.regeln)
        gezielt = self._gezielt_verbraucht(z, art)
        rest = {t: roh[t] - gezielt.get(t, 0) for t in TEILE}
        ueber = max(0, int(z.get("genutzt_s", 0)) - sum(gezielt.values()) - self._grund_s(tag))
        teil_ueber = {}
        for t, (_, zaehler, _) in TEILE.items():
            grenze = self._teil_grenze(t, art)
            if grenze is not None:
                teil_ueber[t] = max(0, int(z.get(zaehler, 0)) - gezielt.get(t, 0) - grenze * 60)
        bb = min(roh["bildschirm"], max([ueber] + [v for t, v in teil_ueber.items() if t != "gaming"]))
        rest["bildschirm"] = roh["bildschirm"] - bb
        verbraucht = max([ueber - bb] + [v - (0 if t == "gaming" else bb) for t, v in teil_ueber.items()])
        rest["alle"] = max(0, roh["alle"] - max(0, verbraucht))
        return rest

    def _bonus_uebrig(self, z):
        """Alte Schnittstelle (8.0.182): (für alles, Bildschirmzeit) - die gezielte Zeit zählt zu „für alles“."""
        rest = self._uebrig(z)
        return sum(v for t, v in rest.items() if t != "bildschirm"), rest.get("bildschirm", 0)

    def bonus_rest_min(self, jetzt):
        """8.0.182: wie viel Bonuszeit heute noch nicht verbraucht ist („Mein Konto“)."""
        return sum(self._uebrig(self._tag(jetzt)).values())

    def extra_rest_min(self, jetzt):
        """8.1: {topf: Minuten} übrige Zusatzzeit je Zeit-Art."""
        return self._uebrig(self._tag(jetzt))

    # ------------------------------------------------------------ Besonderer Gutschein (3.5)
    def sonder_frei(self, jetzt, minuten):
        """X Minuten lang: alle Apps erlaubt (auch in Sperrzeiten), nichts zählt."""
        z = self._tag(jetzt)
        ab = max(jetzt, datetime.fromisoformat(z["sonder_bis"])) if z.get("sonder_bis") else jetzt
        z["sonder_bis"] = (ab + timedelta(minutes=int(minuten))).isoformat(timespec="seconds")
        z["ende_seit"] = None

    def sonder_aktiv(self, jetzt):
        bis = self._tag(jetzt).get("sonder_bis")
        return bool(bis) and jetzt < datetime.fromisoformat(bis)

    # ------------------------------------------------------------ Abfragen
    def budget_s(self, jetzt):
        """Bildschirmzeit des Tages (Grundzeit + Zusatzzeit „für alles“ + „Bildschirmzeit“) in Sekunden."""
        z = self._tag(jetzt)
        return self._grund_s(jetzt.date(), jetzt) + (self._extra(z, "alle") + self._extra(z, "bildschirm")) * 60

    def _bildschirm_rest_s(self, jetzt, t=None):
        """Rest der Bildschirmzeit für eine App des Teils ``t`` (None = keine Teil-App): ihre gezielte Zusatzzeit zählt mit,
        die verbrauchte gezielte Zeit der anderen Teile kostet nichts."""
        z = self._tag(jetzt)
        art = tagesart(jetzt.date(), self.regeln)
        gezielt = self._gezielt_verbraucht(z, art, jetzt)
        fremd = sum(v for k, v in gezielt.items() if k != t)
        eigen = self._extra(z, t) * 60 if t else 0
        return self.budget_s(jetzt) + eigen - (z["genutzt_s"] - fremd)

    def gaming_budget_s(self, jetzt):
        return self.teil_budget_s(jetzt, "gaming")

    def teil_budget_s(self, jetzt, art_teil):
        """8.0.10: Budget eines Teils der Bildschirmzeit in Sekunden - None, wenn es kein eigenes Limit hat.
        8.1: dazu Zusatzzeit „für alles“ und die gezielte Zusatzzeit dieses Teils."""
        z = self._tag(jetzt)
        grenze = self._teil_grenze(art_teil, tagesart(jetzt.date(), self.regeln), jetzt)
        if grenze is None:
            return None
        bb = self._extra(z, "bildschirm") if art_teil != "gaming" else 0      # Bildschirm-Zusatzzeit: alles außer Spiele
        return (grenze + self._extra(z, "alle") + bb + self._extra(z, art_teil)) * 60

    def teil_rest_s(self, jetzt, art_teil):
        """Rest eines Teils (begrenzt auch durch die Bildschirmzeit). None = ohne Limit bzw. kein eigenes Limit und keine
        gezielte Zusatzzeit."""
        z = self._tag(jetzt)
        if z["ohne_limit"]:
            return None
        budget = self.teil_budget_s(jetzt, art_teil)
        if budget is None and not self._extra(z, art_teil):
            return None
        rest = self._bildschirm_rest_s(jetzt, art_teil)
        if budget is not None:
            rest = min(rest, budget - z[TEILE[art_teil][1]])
        return max(0, rest)

    def gaming_rest_s(self, jetzt):
        return self.teil_rest_s(jetzt, "gaming")

    def rest_s(self, jetzt, app=None):
        """Restzeit in Sekunden des allgemeinen Timers (bzw. für ``app``: dazu ihr Teil und ihre eigene Höchstgrenze).
        None = ohne Limit (oder eine App, für die nichts zählt)."""
        z = self._tag(jetzt)
        if z["ohne_limit"]:
            return None
        if app is not None and not begrenzt(app):
            return None
        t = teil(app)
        rest = self._bildschirm_rest_s(jetzt, t) if app is None or zaehlt(app) else 24 * 3600
        if t and self.teil_budget_s(jetzt, t) is not None:              # 8.0.10: Gaming, Internet, Multimedia
            rest = min(rest, self.teil_budget_s(jetzt, t) - z[TEILE[t][1]])
        if app is not None:
            limit = limit_heute(app, tagesart(jetzt.date(), self.regeln))
            if limit:                                                    # 8.1: Zusatzzeit hebt auch das App-Limit
                extra = self._extra(z, "alle") + (self._extra(z, t) if t else 0)
                rest = min(rest, (limit + extra) * 60 - z["app_s"].get(app["id"], 0))
        return max(0, rest)

    def toepfe(self, jetzt):
        """8.1: Übersicht je Zeit-Art fürs Kind und die Eltern: [{art, symbol, name, grund_min, extra_min, genutzt_min,
        rest_min}] - Bildschirmzeit immer, die Teile, wenn sie ein Limit oder Zusatzzeit haben."""
        z = self._tag(jetzt)
        art = tagesart(jetzt.date(), self.regeln)
        ohne = bool(z["ohne_limit"])
        liste = [{"art": "bildschirm", "symbol": "📺", "name": "Bildschirmzeit",
                  "grund_min": self._grund_s(jetzt.date(), jetzt) // 60,
                  "extra_min": self._extra(z, "alle") + self._extra(z, "bildschirm"), "genutzt_min": z["genutzt_s"] // 60,
                  "rest_min": None if ohne else max(0, self._bildschirm_rest_s(jetzt)) // 60}]
        for t, (_, zaehler, _) in TEILE.items():
            grenze = self._teil_grenze(t, art, jetzt)
            if grenze is None and not self._extra(z, t):
                continue
            rest = self.teil_rest_s(jetzt, t)
            liste.append({"art": t, "symbol": TOEPFE[t][0], "name": TOEPFE[t][1], "grund_min": grenze,
                          "extra_min": (self._extra(z, "alle") + (self._extra(z, "bildschirm") if t != "gaming" else 0)
                                        if grenze is not None else 0) + self._extra(z, t),
                          "genutzt_min": int(z.get(zaehler, 0)) // 60, "rest_min": None if rest is None else rest // 60})
        return liste

    def sperre_fuer(self, app, jetzt):
        """Die Sperrzeit, die diese App gerade sperrt, und wann sie wirklich wieder darf (oder None)."""
        if self.sonder_aktiv(jetzt):
            return None
        gesperrt = gesperrt_bis(app, jetzt, self.regeln)
        return (gesperrt[0], gesperrt[1]) if gesperrt else None

    def darf_starten(self, app, jetzt, uhr_sicher=True):
        """(ok, grund, art) - grund ist ein kindgerechter Text, art das Symbol der Kachel:
        zeit · nacht · schule · sperrzeit · uhr."""
        frei = not begrenzt(app)
        if not uhr_sicher:
            # Pi 3 ohne Echtzeituhr: solange die Zeit nicht feststeht, gilt die strengere Regel - nur Apps, die
            # nie gesperrt sind (frei und in allen Sperrzeiten erlaubt), gehen schon.
            if frei and ((app or {}).get("sperr_erlaubt") == "alle" or not self.regeln["sperrzeiten"]):
                return True, "", ""
            return False, "Einen Moment, die Uhr stellt sich noch.", "uhr"
        gesperrt = None if self.sonder_aktiv(jetzt) else gesperrt_bis(app, jetzt, self.regeln)
        if gesperrt:
            s, ende, wie = gesperrt
            if wie == "gute_nacht":
                return False, "Gute Nacht ist für heute vorbei – schlaf gut! 🌙", "nacht"
            return False, "%s – wieder ab %s Uhr." % (s["name"], ende.strftime("%H:%M")), sperrzeit_symbol(s)
        if frei or self.sonder_aktiv(jetzt):
            return True, "", ""
        if self._tag(jetzt)["ohne_limit"]:
            return True, "", ""
        if self.rest_s(jetzt, app) <= 0:
            t = teil(app)
            if zaehlt(app) and self._bildschirm_rest_s(jetzt, t) <= 0:
                w = wochenkonto.stand(self, jetzt)
                if w and w["rest_min"] <= 0:
                    return False, "Das Wochenkonto ist aufgebraucht. Am Montag beginnt ein neues.", "zeit"
                if w:
                    return False, "Der Höchstwert für heute ist erreicht. Im Wochenkonto sind noch %d Minuten." % w["rest_min"], "zeit"
                return False, "Für heute ist die Zeit aufgebraucht.", "zeit"
            ohne_teil = bool(self.woche()) and self.teil_budget_s(jetzt, t) is None          # v9: dann liegt es am Limit der App
            if ist_gaming(app) and not ohne_teil and (self.gaming_rest_s(jetzt) or 0) <= 0:
                return False, "Die Spielzeit für heute ist aufgebraucht – Filme, Lernen und Malen gehen noch.", "zeit"
            if t and t != "gaming" and not ohne_teil and (self.teil_rest_s(jetzt, t) or 0) <= 0:
                return False, "Die %s ist für heute aufgebraucht – anderes geht noch." % TEILE[t][2], "zeit"
            return False, "Für %s ist die Zeit heute aufgebraucht." % app.get("name", "diese App"), "zeit"
        return True, "", ""

    # ------------------------------------------------------------ Zählen
    def tick(self, jetzt, app, sekunden, aktiv=True):
        """``sekunden`` seit dem letzten Aufruf in ``app`` verbracht.

        aktiv=False: keine Eingabe (Leerlauf) - dann zählt nichts.
        Rückgabe: Liste von Ereignissen, z. B. ("warnung", 5) oder ("schluss", app_id).
        """
        z = self._tag(jetzt)
        ereignisse = []
        if not begrenzt(app) or not aktiv or sekunden <= 0 or self.sonder_aktiv(jetzt):
            return ereignisse
        sekunden = min(sekunden, 60)     # Uhrsprung (z. B. NTP nach dem Start) nicht mitzählen
        if zaehlt(app):
            z["genutzt_s"] += sekunden
        if teil(app):
            z[TEILE[teil(app)][1]] = z.get(TEILE[teil(app)][1], 0) + sekunden
        z["app_s"][app["id"]] = z["app_s"].get(app["id"], 0) + sekunden
        if ist_retropie(app):
            z["retropie_s"] += sekunden
        rest = self.rest_s(jetzt, app)
        if rest is None:
            return ereignisse
        for minuten in sorted(self.regeln["warnungen_min"], reverse=True):
            schluessel = "%s:%d" % (app["id"], minuten)
            if rest <= minuten * 60 and schluessel not in z["gewarnt"]:
                z["gewarnt"].append(schluessel)
                ereignisse.append(("warnung", minuten))
        if rest <= 0:
            if z["ende_seit"] is None or z.get("ende_app", app["id"]) != app["id"]:
                # 8.1: Kulanz je App - war vorher eine andere App am Ende, bekommt diese ihre eigenen Minuten
                z["ende_seit"], z["ende_app"] = jetzt.isoformat(timespec="seconds"), app["id"]
                ereignisse.append(("kulanz", self.regeln["kulanz_min"]))
            elif (jetzt - datetime.fromisoformat(z["ende_seit"])).total_seconds() \
                    >= self.regeln["kulanz_min"] * 60:
                ereignisse.append(("schluss", app["id"]))
        return ereignisse

    # ------------------------------------------------------------ Zusatzzeit (Eltern, Gutscheine, Verdienen)
    def _quelle(self, z, jetzt, quelle, minuten, art="spielzeit", topf="alle"):
        z["bonus_quellen"] = (z.get("bonus_quellen") or [])[-29:] + [{"quelle": str(quelle)[:60], "min": int(minuten),
                                                                       "zeit": jetzt.strftime("%H:%M"), "art": art, "topf": topf}]

    def zusatz(self, jetzt, minuten, quelle="🎁 Bonus", topf="alle"):
        """8.1: Zusatzzeit für eine Zeit-Art (``TOEPFE``) - hebt das Zeitende auf."""
        if topf not in TOEPFE:
            raise ValueError("Unbekannte Zeit-Art: %s" % topf)
        minuten = int(minuten)
        if minuten <= 0:
            return
        if minuten > 24 * 60:
            raise ValueError("Zusatzzeit: höchstens 1440 Minuten.")
        z = self._tag(jetzt)
        if topf == "alle":
            z["bonus_min"] = int(z.get("bonus_min", 0)) + minuten
        elif topf == "bildschirm":
            z["bildschirm_bonus_min"] = z.get("bildschirm_bonus_min", 0) + minuten
        else:
            z["extra_min"] = dict(z.get("extra_min") or {}, **{topf: self._extra(z, topf) + minuten})
        self._quelle(z, jetzt, quelle, minuten, {"alle": "spielzeit"}.get(topf, topf), topf)
        z["ende_seit"] = None
        z["gewarnt"] = []

    def bonus(self, jetzt, minuten, quelle="👨‍👩‍👧 Geschenk von Mama/Papa", topf="alle"):
        if minuten not in (15, 30):
            raise ValueError("Bonus gibt es als 15 oder 30 Minuten.")
        self.zusatz(jetzt, minuten, quelle, topf)

    def bonus_bildschirm(self, jetzt, minuten, quelle="🎟️ Gutschein Bildschirmzeit"):
        """8.0.4: Bonus nur für die Bildschirmzeit (Gutschein „Bildschirmzeit“) - die Gaming-Zeit bleibt, wie sie ist.
        8.1: gilt auch für Internet und Filme mit eigenem Limit (alles außer Spiele)."""
        self.zusatz(jetzt, minuten, quelle, "bildschirm")

    def bonus_frei(self, jetzt, minuten, quelle="🎁 Bonus", topf="alle"):
        """Bonus ohne feste Stufen (Lernbonus 3.1): zählt wie Eltern-Bonus, hebt das Zeitende auf."""
        self.zusatz(jetzt, minuten, quelle, topf)

    def heute_ohne_limit(self, jetzt):
        z = self._tag(jetzt)
        if self.woche() and not z["ohne_limit"]:
            z["ohne_limit_ab_s"] = int(z["genutzt_s"])           # v9: bis hierher kostet es das Wochenkonto (Zusatzzeit bleibt übrig)
        z["ohne_limit"] = True
        z["ende_seit"] = None


def pruefe_regeln(regeln):
    """Wirft ValueError mit verständlichem Text (Eltern-Seite zeigt ihn am Feld)."""
    for art in ("schultag", "frei"):
        wert = regeln["budget_min"].get(art)
        if not isinstance(wert, int) or isinstance(wert, bool) or not 0 <= wert <= 24 * 60:
            raise ValueError("Spielzeit %s: 0 bis 1440 Minuten." % ("Schultag" if art == "schultag" else "freier Tag"))
    for art in ("schultag", "frei"):
        wert = (regeln.get("gaming_min") or {}).get(art)
        if not isinstance(wert, int) or isinstance(wert, bool) or not 0 <= wert <= 24 * 60:
            raise ValueError("Gaming-Zeit %s: 0 bis 1440 Minuten." % ("Schultag" if art == "schultag" else "freier Tag"))
    for feld, name in (("internet_min", "Internet-Zeit"), ("multimedia_min", "Multimedia-Zeit")):     # 8.0.10: frei lassen = kein Limit
        for art in ("schultag", "frei"):
            wert = (regeln.get(feld) or {}).get(art)
            if wert is not None and (not isinstance(wert, int) or isinstance(wert, bool) or not 0 <= wert <= 24 * 60):
                raise ValueError("%s %s: 0 bis 1440 Minuten oder leer." % (name, "Schultag" if art == "schultag" else "freier Tag"))
    if regeln.get("bundesland") not in ("", "BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV", "NI", "NW", "RP", "SL", "SN",
                                        "ST", "SH", "TH"):
        raise ValueError("Unbekanntes Bundesland.")
    if not isinstance(regeln.get("ferien_auto"), bool) or not isinstance(regeln.get("ferien_feiertage"), bool):
        raise ValueError("Ferien automatisch / Feiertage: ja oder nein.")
    namen = set()
    if not isinstance(regeln["sperrzeiten"], list) or len(regeln["sperrzeiten"]) > 12:
        raise ValueError("Höchstens 12 Sperrzeiten.")
    for nr, s in enumerate(regeln["sperrzeiten"], 1):
        if not isinstance(s, dict) or set(s) - SPERR_FELDER:
            raise ValueError("Sperrzeit %d: unbekannte Felder." % nr)
        name = str(s.get("name", "")).strip()
        if not name or len(name) > 30:
            raise ValueError("Sperrzeit %d: Name fehlt (höchstens 30 Zeichen)." % nr)
        if name in namen:
            raise ValueError("Sperrzeit „%s“ gibt es zweimal." % name)
        namen.add(name)
        for feld in ("von", "bis"):
            try:
                datetime.strptime(str(s.get(feld, "")), "%H:%M")
            except ValueError:
                raise ValueError("Sperrzeit „%s“: Uhrzeit %s fehlt." % (name, feld)) from None
        if s["von"] == s["bis"]:
            raise ValueError("Sperrzeit „%s“: Beginn und Ende sind gleich." % name)
        if not s.get("tage") or not all(isinstance(t, int) and 0 <= t <= 6 for t in s["tage"]):
            raise ValueError("Sperrzeit „%s“: mindestens ein Wochentag." % name)
        for feld in ("ferien_frei", "nacht"):
            if not isinstance(s.get(feld, False), bool):
                raise ValueError("Sperrzeit „%s“: %s muss ja/nein sein." % (name, feld))
        # 8.1: feste Kennung, andere Zeiten an freien Abenden, „Gute Nacht bis“ (alles optional, leer = wie sonst)
        if "id" in s and (not isinstance(s["id"], str) or not s["id"] or len(s["id"]) > 16
                          or not all(z.isalnum() or z == "-" for z in s["id"])):
            raise ValueError("Sperrzeit „%s“: ungültige Kennung." % name)
        for feld, was in (("von_frei", "Beginn an freien Tagen"), ("bis_frei", "Ende an freien Tagen"),
                          ("gute_nacht_bis", "Gute Nacht bis"), ("gute_nacht_bis_frei", "Gute Nacht bis (frei)")):
            wert = s.get(feld)
            if wert in (None, ""):
                continue
            try:
                datetime.strptime(str(wert), "%H:%M")
            except ValueError:
                raise ValueError("Sperrzeit „%s“: %s ist keine Uhrzeit." % (name, was)) from None
        if (s.get("von_frei") or s["von"]) == (s.get("bis_frei") or s["bis"]):
            raise ValueError("Sperrzeit „%s“: an freien Tagen sind Beginn und Ende gleich." % name)
    ids = [s["id"] for s in regeln["sperrzeiten"] if s.get("id")]
    if len(ids) != len(set(ids)):
        raise ValueError("Zwei Sperrzeiten haben dieselbe Kennung.")
    if regeln.get("verdienen_topf", "alle") not in TOEPFE:
        raise ValueError("Verdiente Zeit: unbekannte Zeit-Art.")
    if not isinstance(regeln.get("verdienen_kind", True), bool):
        raise ValueError("Verdiente Zeit: „Kind wählt selbst“ muss an oder aus sein.")
    for von, bis in regeln["ferien"]:
        datetime.strptime(von, "%Y-%m-%d")
        datetime.strptime(bis, "%Y-%m-%d")
        if bis < von:
            raise ValueError("Ferien %s bis %s: Ende liegt vor dem Beginn." % (von, bis))
    if not all(isinstance(m, int) and 0 < m <= 60 for m in regeln["warnungen_min"]):
        raise ValueError("Warnungen: Minuten von 1 bis 60.")
    if not isinstance(regeln["kulanz_min"], int) or not 0 <= regeln["kulanz_min"] <= 15:
        raise ValueError("Kulanz: 0 bis 15 Minuten.")
