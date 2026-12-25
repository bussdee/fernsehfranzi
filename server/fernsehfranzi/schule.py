"""FernsehFranzi 5.0 - Schule: Stundenplan, Hausaufgaben, Termine und Klassennachrichten aus der Klassenkiste.

Nur lesen: Der Fernseher ruft hier ausschließlich GET-Schnittstellen der Klassenkiste auf. Er hakt nichts ab, markiert nichts
als gelesen und schreibt nichts. Haben sich die Eltern mit ihrem Konto verbunden und das Kind gewählt (9.0.2, klassenkiste.py),
kommt alles darüber und ohne geöffnete Kiosk-Seite. Sonst, auch bei abgelaufener Sitzung, gilt wie bisher die Anmeldung des
Kindes aus dem Kiosk-Profil (wie Karaoke seit 4.4).

Alle 15 Minuten (wenn eingeschaltet) holt er den Stand. Was neu ist (Hausaufgabe, Klassennachricht, Ausfall oder
Vertretung), meldet er einmal: als Nachricht am Fernseher und, wenn gewünscht, per Telegram an die Eltern. Beim ersten
Abruf merkt er sich nur den Stand, damit nicht alles Alte auf einmal kommt. Abends kommt der „Morgen-Check“: erste
Stunde und Hausaufgaben bis morgen (nur vor einem Schultag).
"""
import logging
import re
import threading
import time
from datetime import datetime, timedelta

from . import daten, klaenge, zeitkonto

log = logging.getLogger("fernsehfranzi.schule")

ABFRAGE_S = 15 * 60
FEHLER_PAUSE_S = 5 * 60
TV_NOCHMAL_S = 30          # 8.0.179: Kachel offen, nur ein Fehler da - nach so vielen Sekunden neu fragen
KIOSK_PAUSE_S = 60          # 6.9.35: antwortete nur der Fernseher-Browser nicht (z. B. nach dem Hochfahren) - bald nochmal
VORGABE = {"aktiv": False, "tv_hinweis": True, "telegram": True, "morgen_check": True, "morgen_check_um": "18:00",
           "klang": None, "klang_morgen": None}        # 5.2: Klänge für Neues aus der Schule und den Morgen-Check
FELDER = set(VORGABE)
UHRZEIT = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]\Z")
TEXT_MAX = 600
ERLEDIGT_TAGE = 7           # 9.0.2: so lange stehen erledigte Hausaufgaben noch am Fernseher
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def einstellungen(roh):
    return dict(VORGABE, **{k: v for k, v in (roh or {}).items() if k in FELDER})


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - FELDER:
        raise ValueError("Schule: unbekannte Felder.")
    s = einstellungen(roh)
    for feld in ("aktiv", "tv_hinweis", "telegram", "morgen_check"):
        if not isinstance(s[feld], bool):
            raise ValueError("Schule: %s ja oder nein." % feld)
    if not isinstance(s["morgen_check_um"], str) or not UHRZEIT.match(s["morgen_check_um"]):
        raise ValueError("Schule: Uhrzeit des Morgen-Checks als HH:MM.")
    klaenge.pruefe(s["klang"], "Schule")
    klaenge.pruefe(s["klang_morgen"], "Morgen-Check")
    return s


def _t(wert, n=200):
    return re.sub(r"\s+", " ", str(wert or "")).strip()[:n]


def _absatz(wert, n=TEXT_MAX):
    """Mehrzeiliger Text ohne HTML-Reste (die Klassenkiste speichert Klartext; sicher ist sicher)."""
    text = re.sub(r"<[^>]{0,200}>", "", str(wert or ""))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:n] + ("…" if len(text) > n else "")


def _datum(text):
    try:
        return datetime.strptime(str(text)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _uhr(text):
    m = re.match(r"(\d{1,2}):(\d{2})", str(text or ""))
    return "%02d:%s" % (int(m.group(1)), m.group(2)) if m else None


def tag_text(tag, heute):
    if tag == heute:
        return "heute"
    if tag == heute + timedelta(days=1):
        return "morgen"
    if tag and 1 < (tag - heute).days < 7:
        return WOCHENTAGE[tag.weekday()]
    return tag.strftime("%d.%m.") if tag else ""


def naechster_schultag(heute, regeln):
    """Der nächste Montag-Freitag nach heute, der nicht in den eingetragenen Ferien liegt (höchstens drei Wochen weit)."""
    tag = heute
    for _ in range(21):
        tag += timedelta(days=1)
        if tag.weekday() < 5 and not zeitkonto.in_ferien(tag, regeln):
            return tag
    return None


def hausaufgaben(roh, heute):
    """Offene Hausaufgaben (nicht erledigt, nicht überfällig), nach Fälligkeit."""
    aus = []
    for h in roh if isinstance(roh, list) else []:
        if not isinstance(h, dict) or h.get("completed_at") or h.get("class_archived_at"):
            continue
        faellig = _datum(h.get("due_date"))
        if faellig and faellig < heute:
            continue
        aus.append({"id": _t(h.get("id"), 40), "fach": _t(h.get("subject"), 60), "titel": _t(h.get("title"), 160),
                    "text": _absatz(h.get("description"), 400), "faellig": faellig.isoformat() if faellig else None,
                    "faellig_text": tag_text(faellig, heute) if faellig else "", "klasse": _t(h.get("class_name"), 60),
                    "bis_morgen": bool(faellig and faellig <= heute + timedelta(days=1))})
    aus.sort(key=lambda h: (h["faellig"] is None, h["faellig"] or ""))
    return aus[:30]


def erledigte(roh, heute):
    """9.0.2: zuletzt erledigte Hausaufgaben für den Fernseher (nur über das Eltern-Konto) - ohne Namen und Notiz der Eltern."""
    aus = []
    for h in roh if isinstance(roh, list) else []:
        fertig = _datum(h.get("completed_at")) if isinstance(h, dict) and not h.get("class_archived_at") else None
        if fertig and fertig >= heute - timedelta(days=ERLEDIGT_TAGE):
            aus.append((str(h["completed_at"]), {"id": _t(h.get("id"), 40), "fach": _t(h.get("subject"), 60), "titel": _t(h.get("title"), 160),
                                                 "text": _absatz(h.get("description"), 400), "bestaetigt": bool(h.get("completed_by_user_id"))}))
    return [e for _, e in sorted(aus, key=lambda x: x[0], reverse=True)][:8]


def _name_in(eintrag, feld):
    """Die Klassenkiste liefert Absender und Klasse als {"name": …} (profiles, classes)."""
    return eintrag[feld].get("name") if isinstance(eintrag.get(feld), dict) else ""


def nachrichten(roh, heute):
    aus = []
    for m in roh if isinstance(roh, list) else []:
        if not isinstance(m, dict) or not m.get("id"):
            continue
        tag = _datum(m.get("created_at"))
        aus.append({"id": _t(m.get("id"), 40), "titel": _t(m.get("title"), 160), "text": _absatz(m.get("body")),
                    "von": _t(m.get("author_name") or _name_in(m, "profiles"), 80),
                    "klasse": _t(m.get("class_name") or _name_in(m, "classes"), 60),
                    "datum": tag.isoformat() if tag else None, "datum_text": tag_text(tag, heute) if tag else "",
                    "angeheftet": bool(m.get("pinned")), "nur_fuer_mich": bool(m.get("target_student_id"))})
    aus.sort(key=lambda m: (not m["angeheftet"], -(int(m["datum"].replace("-", "")) if m["datum"] else 0)))
    return aus[:20]


def termine(roh, heute):
    aus = []
    for e in roh if isinstance(roh, list) else []:
        tag = _datum(e.get("event_date")) if isinstance(e, dict) else None
        if not tag or tag < heute:
            continue
        aus.append({"titel": _t(e.get("title"), 160), "datum": tag.isoformat(), "tag_text": tag_text(tag, heute),
                    "uhr": _uhr(e.get("event_time")), "klasse": _t(e.get("class_name"), 60),
                    "von_schule": bool(e.get("von_schule"))})
    return aus[:8]


def stunden_heute(uebersicht):
    aus = []
    for s in uebersicht.get("today_lessons") or []:
        if not isinstance(s, dict):
            continue
        aus.append({"nr": s.get("period") if isinstance(s.get("period"), int) else None, "fach": _t(s.get("subject"), 60),
                    "raum": _t(s.get("room"), 30), "von": _uhr(s.get("start")), "bis": _uhr(s.get("end")),
                    "laeuft": bool(s.get("laeuft")), "faellt_aus": bool(s.get("cancelled")), "geaendert": bool(s.get("changed"))})
    aus.sort(key=lambda s: s["nr"] or 0)
    frei = [_t(f.get("label"), 80) for f in uebersicht.get("today_free") or [] if isinstance(f, dict)]
    return aus, frei


def stunden_am(plan, tag, uhrzeit=None):
    """Stunden einer Klasse an einem Tag aus /api/timetable?week=… - mit Ausfall, Vertretung und Raumwechsel.
    9.0.2: ``uhrzeit`` (HH:MM) für heute - dann mit Ende und „läuft gerade“ wie in der Übersicht des Kindes."""
    aus, frei = [], []
    if not isinstance(plan, dict) or not tag:
        return aus, frei
    wochentag = tag.weekday() + 1
    for k in plan.get("classes") or []:
        if not isinstance(k, dict):
            continue
        for c in k.get("closures") or []:
            von, bis = _datum(c.get("date_from")), _datum(c.get("date_to"))
            if von and bis and von <= tag <= bis:
                frei.append(_t(c.get("label"), 80) or "frei")
        for c in k.get("lesson_cancellations") or []:                 # 9.0.2: Termin, an dem der Unterricht ausfällt
            if isinstance(c, dict) and _datum(c.get("date")) == tag:
                frei.append(_t(c.get("title"), 80) or "frei")
        if frei:
            continue
        zeiten = k.get("lesson_times") if isinstance(k.get("lesson_times"), dict) else {}
        aenderung = {o.get("period"): o for o in k.get("overrides") or []
                     if isinstance(o, dict) and _datum(o.get("override_date")) == tag}
        for s in k.get("slots") or []:
            if not isinstance(s, dict) or s.get("weekday") != wochentag:
                continue
            nr = s.get("period")
            o = aenderung.get(nr) or {}
            z = zeiten.get(str(nr)) or {}
            fach = o.get("subject") if o.get("kind") == "substitution" and o.get("subject") else s.get("subject")
            raum = o.get("room") if o.get("kind") == "room_change" and o.get("room") else s.get("room")
            aus.append({"nr": nr if isinstance(nr, int) else None, "fach": _t(fach, 60), "raum": _t(raum, 30),
                        "von": _uhr(z.get("start") if isinstance(z, dict) else None),
                        "faellt_aus": o.get("kind") == "cancelled", "geaendert": o.get("kind") in ("substitution", "room_change")})
            if uhrzeit:
                von, bis = aus[-1]["von"], _uhr(z.get("end") if isinstance(z, dict) else None)
                aus[-1].update(bis=bis, laeuft=bool(von and bis and von <= uhrzeit <= bis and not aus[-1]["faellt_aus"]))
    aus.sort(key=lambda s: s["nr"] or 0)
    return aus, frei


def ausfaelle(stunden, tag):
    """Schlüssel der Ausfälle und Änderungen (für „neu“)."""
    return ["%s:%s:%s" % (tag.isoformat(), s["nr"], "aus" if s["faellt_aus"] else "anders")
            for s in stunden if s["faellt_aus"] or s["geaendert"]]


def datum_text(tag):
    """8.0.231: „Donnerstag, 17.12.“ - eindeutig, auch wenn die Meldung um Mitternacht kommt (statt „morgen“)."""
    return "%s, %s" % (WOCHENTAGE[tag.weekday()], tag.strftime("%d.%m.")) if tag else ""


def _nummern(nrn):
    """[2, 3, 4, 5, 7] -> "2.–5. und 7." """
    teile, i = [], 0
    nrn = sorted(set(nrn))
    while i < len(nrn):
        j = i
        while j + 1 < len(nrn) and nrn[j + 1] == nrn[j] + 1:
            j += 1
        teile.append("%d." % nrn[i] if i == j else "%d.–%d." % (nrn[i], nrn[j]))
        i = j + 1
    return ", ".join(teile[:-1]) + " und " + teile[-1] if len(teile) > 1 else (teile[0] if teile else "")


def ausfall_texte(schluessel, stunden_je_tag):
    """8.0.231: neue Ausfälle/Änderungen je Tag zu einem Satz mit Wochentag, Datum und Fächern zusammenfassen.
    Vorher: „Morgen fällt die 2. Stunde aus · Morgen fällt die 3. Stunde aus …“, um 00:01 gemeldet - die Eltern lasen
    „morgen“ als den Tag, der gerade begann."""
    gruppen = {}
    for x in schluessel:
        tag, nr, art = x.split(":")
        if nr.isdigit():
            gruppen.setdefault((tag, art), []).append(int(nr))
    texte = []
    for (tag, art), nrn in sorted(gruppen.items(), key=lambda g: (g[0][0], g[0][1] != "aus")):
        faecher = {s["nr"]: s["fach"] for s in stunden_je_tag.get(tag, []) if s.get("fach")}
        welche = [faecher[n] for n in sorted(nrn) if n in faecher]
        fach = " (%s)" % ", ".join(dict.fromkeys(welche)) if welche else ""
        mehr = len(nrn) > 1
        if art == "aus":
            satz = "%s: %s Stunde %s aus%s" % (datum_text(_datum(tag)), _nummern(nrn), "fallen" if mehr else "fällt", fach)
        else:
            satz = "%s: %s Stunde %s sich%s (Vertretung oder anderer Raum)" % (datum_text(_datum(tag)), _nummern(nrn),
                                                                               "ändern" if mehr else "ändert", fach)
        texte.append(("ausfall", satz))
    return texte


def morgen_satz(stunden, frei, aufgaben, tag, heute):
    wann = tag_text(tag, heute).capitalize()
    if frei:
        return "%s ist schulfrei (%s)." % (wann, frei[0])
    teile = []
    echte = [s for s in stunden if not s["faellt_aus"]]
    if echte:
        erste = echte[0]
        teile.append("%s: %s. Stunde %s%s" % (wann, erste["nr"] or 1, erste["fach"] or "Unterricht",
                                             " um %s" % erste["von"] if erste["von"] else ""))
    if any(s["faellt_aus"] for s in stunden):
        teile.append("%d Stunde(n) fallen aus" % sum(1 for s in stunden if s["faellt_aus"]))
    bis = [a for a in aufgaben if a["faellig"] and _datum(a["faellig"]) <= tag]
    if bis:
        teile.append("Hausaufgaben bis dahin: %s" % ", ".join(a["fach"] or a["titel"] for a in bis[:4]))
    elif echte:
        teile.append("keine Hausaufgaben offen")
    return (" · ".join(teile) + ".") if teile else ""


class Schule:
    def __init__(self, hub):
        self.hub = hub
        self.pfad = hub._pfad("schule.json")
        self.pid = hub.profile.ablage.aktiv_id    # 9.0.2: für wen - welches Kind der Klassenkiste, wählen die Eltern je Profil
        self._stand_nr = 0
        self.zustand = daten.lies_json(self.pfad, {}) or {}
        self.zustand.setdefault("bekannt", None)          # {"hausaufgaben": [...], "nachrichten": [...], "ausfaelle": [...]}
        self.zustand.setdefault("morgen_check", "")        # Datum, an dem er zuletzt kam
        self.stand, self.geholt, self.fehler, self._laeuft = None, 0.0, "", False
        self.stand_zeit = 0.0                     # 6.9.35: wann der Stand zuletzt erfolgreich geholt wurde
        self._lock = threading.Lock()

    def einstellungen(self):
        return einstellungen(self.hub.einstellungen.get("schule"))

    def bereit(self):
        return self.einstellungen()["aktiv"] and self.eingerichtet()

    def eltern_kind(self):
        """9.0.2: Kind im Eltern-Konto - None: Es gilt die Anmeldung des Kindes am Fernseher."""
        return self.hub.klassenkiste.kind(self.pid)

    def eingerichtet(self):
        return bool(self.hub.klassenkiste_basis() or self.eltern_kind())

    def neu_beginnen(self):
        """9.0.2: Eltern-Konto oder Kind hat gewechselt - alten Stand vergessen, beim nächsten Abruf wieder nur merken."""
        with self._lock:
            self._stand_nr += 1
            self.stand, self.geholt, self.stand_zeit, self.fehler = None, 0.0, 0.0, ""
            self.zustand["bekannt"] = None
            daten.schreibe_json(self.pfad, self.zustand)
        self.bald_holen()

    def bald_holen(self):
        if self.bereit() and not self._laeuft:
            self._starten()

    # ------------------------------------------------------------ Holen
    def _roh_eltern(self, heute, morgen):
        """9.0.2: Rohdaten über das Eltern-Konto - None ohne Konto, ohne gewähltes Kind oder wenn die Sitzung abgelaufen ist."""
        kind = self.eltern_kind()
        r = self.hub.klassenkiste.schuldaten(kind, heute, morgen) if kind else None
        if not r:
            return None
        stunden, frei = stunden_am(r["plan_heute"], heute, self.hub.uhr().strftime("%H:%M"))
        return r["aufgaben"], r["nachrichten"], r["plan_morgen"], stunden, frei, r["termine"], erledigte(r["aufgaben"], heute)

    def _roh_kind(self, morgen):
        uebersicht = self.hub.klassenkiste_json("/api/overview") or {}
        aufgaben, post = self.hub.klassenkiste_json("/api/homework/mine"), self.hub.klassenkiste_json("/api/messages")
        plan = self.hub.klassenkiste_json("/api/timetable?week=%s" % morgen.isoformat()) if morgen else {}
        uebersicht = uebersicht if isinstance(uebersicht, dict) else {}
        return (aufgaben, post, plan) + stunden_heute(uebersicht) + (uebersicht.get("next_events"), [])

    def holen(self):
        nr, heute = self._stand_nr, self.hub.uhr().date()
        regeln = self.hub._regeln()
        morgen = naechster_schultag(heute, regeln)
        try:
            aufgaben, post, plan, heute_stunden, heute_frei, kommend, fertig = self._roh_eltern(heute, morgen) or self._roh_kind(morgen)
        except ValueError as fehler:
            with self._lock:
                self.fehler, self.geholt = str(fehler), time.time()
            log.info("Schule: %s", fehler)
            return None
        aufgaben, post = hausaufgaben(aufgaben, heute), nachrichten(post, heute)
        morgen_stunden, morgen_frei = stunden_am(plan, morgen)
        stand = {"heute": heute.isoformat(), "stunden": heute_stunden, "frei": heute_frei,
                 "hausaufgaben": aufgaben, "erledigt": fertig, "nachrichten": post, "termine": termine(kommend, heute),
                 "morgen": {"datum": morgen.isoformat() if morgen else None, "name": tag_text(morgen, heute) if morgen else "",
                            "stunden": morgen_stunden, "frei": morgen_frei,
                            "satz": morgen_satz(morgen_stunden, morgen_frei, aufgaben, morgen, heute) if morgen else ""}}
        if nr != self._stand_nr or self.hub.profile.ablage.aktiv_id != self.pid:
            return None                            # 9.0.2: inzwischen Kind, Konto oder Profil gewechselt - nicht vermischen
        neu = self._neues(stand, heute, morgen)
        with self._lock:
            self.stand, self.geholt, self.fehler = stand, time.time(), ""
            self.stand_zeit = self.geholt
        if neu:
            self._melden(neu)
        return stand

    def _neues(self, stand, heute, morgen):
        """Was seit dem letzten Abruf dazugekommen ist. Beim ersten Mal nur merken."""
        jetzt = {"hausaufgaben": [h["id"] for h in stand["hausaufgaben"] + stand["erledigt"]],      # zurückgenommen ist nicht neu
                 "nachrichten": [m["id"] for m in stand["nachrichten"]],
                 "ausfaelle": ausfaelle(stand["stunden"], heute) + (ausfaelle(stand["morgen"]["stunden"], morgen) if morgen else [])}
        alt = self.zustand.get("bekannt")
        neu = []
        if isinstance(alt, dict):
            for h in stand["hausaufgaben"]:
                if h["id"] not in alt.get("hausaufgaben", []):
                    neu.append(("hausaufgabe", "Neue Hausaufgabe%s: %s%s" % (
                        " in " + h["fach"] if h["fach"] else "", h["titel"],
                        " (bis %s)" % h["faellig_text"] if h["faellig_text"] else ""), "s:ha:" + h["id"]))
            for m in stand["nachrichten"]:
                if m["id"] not in alt.get("nachrichten", []):
                    neu.append(("nachricht", "Neue Nachricht von %s: %s" % (m["von"] or "der Klasse", m["titel"] or m["text"][:80]), "s:ma:" + m["id"]))
            neue = [x for x in jetzt["ausfaelle"] if x not in alt.get("ausfaelle", [])]
            neu += ausfall_texte(neue, {heute.isoformat(): stand["stunden"],
                                        (morgen.isoformat() if morgen else ""): stand["morgen"]["stunden"]})
        # Gemerkt wird alles, was noch aktuell ist (alte Ausfälle fallen von selbst heraus)
        bekannt = {}
        for k in jetzt:
            alte = [x for x in (alt.get(k, []) if isinstance(alt, dict) and k != "ausfaelle" else []) if x not in jetzt[k]]
            bekannt[k] = (jetzt[k] + alte)[:300]
        self.zustand["bekannt"] = bekannt
        daten.schreibe_json(self.pfad, self.zustand)
        return neu

    def _melden(self, neu):
        s = self.einstellungen()
        texte = [x[1] for x in neu][:5]
        if len(neu) > 5:
            texte.append("und %d weitere" % (len(neu) - 5))
        text = " · ".join(texte)
        if s["tv_hinweis"]:
            try:
                self.hub.familie.nachricht(text, quelle="Klassenkiste", bleibt=True, symbol="🏫", klang=s["klang"])
            except ValueError:
                pass
        if s["telegram"]:
            self.hub.telegram.melde_eltern("schule", "🏫 Klassenkiste: " + text, knoepfe=self._knoepfe(neu))
        log.info("Schule neu: %s", text)

    def _knoepfe(self, neu):
        """9.0.5: Lesen und Bestätigen direkt aus der Meldung - nur mit Eltern-Konto, sonst kann der Bot nichts öffnen."""
        if not self.hub.klassenkiste.verbunden():
            return None
        aus = [[("📖 " + x[1].split(": ", 1)[-1][:45], x[2])] for x in neu[:5] if len(x) > 2]
        return aus + ([[("🕗 Stundenplan", "s:p")]] if any(len(x) < 3 for x in neu) else [])

    # ------------------------------------------------------------ Takt
    def tick(self, jetzt, gleich=False):
        if not self.bereit() or self._laeuft:
            return
        pause = (KIOSK_PAUSE_S if "Fernseher antwortet" in self.fehler else FEHLER_PAUSE_S) if self.fehler else ABFRAGE_S
        if self.stand is None and not self.fehler:
            pause = 0
        if time.time() - self.geholt >= pause:
            self._starten(gleich)
        self._morgen_check(jetzt)

    def _starten(self, gleich=False):
        def lauf():
            try:
                self.holen()
            except Exception:   # noqa: BLE001 - die Schule darf den Takt nie stören
                log.exception("Schule")
            finally:
                self._laeuft = False
        self._laeuft = True
        if gleich:
            lauf()
        else:
            threading.Thread(target=lauf, daemon=True, name="schule").start()

    def _morgen_check(self, jetzt):
        s = self.einstellungen()
        if not s["morgen_check"] or not self.stand or jetzt.strftime("%H:%M") < s["morgen_check_um"]:
            return
        heute = jetzt.date().isoformat()
        if self.zustand.get("morgen_check") == heute or self.stand.get("heute") != heute:
            return
        m = self.stand["morgen"]
        if not m.get("datum") or _datum(m["datum"]) != jetzt.date() + timedelta(days=1) or not m.get("satz"):
            return                     # nur am Abend vor einem Schultag
        self.zustand["morgen_check"] = heute
        daten.schreibe_json(self.pfad, self.zustand)
        try:
            self.hub.familie.nachricht(m["satz"], quelle="Morgen-Check", bleibt=True, symbol="🎒", klang=s["klang_morgen"])
        except ValueError:
            pass
        if s["telegram"]:
            self.hub.telegram.melde_eltern("schule", "🎒 " + m["satz"], knoepfe=[[("📚 Hausaufgaben", "s:h"), ("🕗 Stundenplan", "s:p")]]
                                           if self.hub.klassenkiste.verbunden() else None)

    # ------------------------------------------------------------ Für Fernseher und Eltern
    def fuer_tv(self):
        s = self.einstellungen()
        if not s["aktiv"]:
            return {"aktiv": False}
        if not self.eingerichtet():
            return {"aktiv": True, "stand": None, "fehler": "Die Klassenkiste-Kachel ist nicht eingerichtet."}
        with self._lock:
            stand, geholt, fehler = self.stand, self.stand_zeit or self.geholt, self.fehler
        if fehler and not stand and not self._laeuft and time.time() - self.geholt >= TV_NOCHMAL_S:
            # 8.0.179: noch nie ein Stand, nur ein Fehler (z. B. der Fernseher war nach dem Hochfahren beschäftigt):
            # beim Öffnen der Kachel gleich neu fragen statt bis zu 5 Minuten den alten Fehler zu zeigen
            self._starten()
            fehler = ""
        if fehler and stand and self.stand_zeit:              # 6.9.35: es gibt einen Stand - kein Fehler, nur ein Hinweis
            fehler = ""
            hinweis = "Der letzte Abruf hat nicht geklappt – ich versuche es gleich wieder."
        else:
            hinweis = ""
        return {"aktiv": True, "stand": stand, "fehler": fehler, "hinweis": hinweis,
                "zeit": datetime.fromtimestamp(geholt).strftime("%H:%M") if geholt else None}

    def jetzt_holen(self):
        """Eltern-Seite: „Jetzt abrufen“ (blockiert bis die Klassenkiste antwortet)."""
        if not self.eingerichtet():
            raise ValueError("Die Klassenkiste-Kachel ist nicht eingerichtet.")
        stand = self.holen()
        if stand is None:
            raise ValueError(self.fehler or "Die Klassenkiste antwortet gerade nicht.")
        return {"hausaufgaben": len(stand["hausaufgaben"]), "nachrichten": len(stand["nachrichten"]),
                "stunden": len(stand["stunden"]), "morgen": stand["morgen"]["satz"]}
