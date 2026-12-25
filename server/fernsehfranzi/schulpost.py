"""FernsehFranzi 9.0.5 - Alles, was Eltern mit ihrem Klassenkiste-Konto lesen und beantworten können (für Telegram und die Eltern-Seite).

Mitteilungen der Klasse (mit Umfrage, Reaktion, Kommentar und Anhang), Gespräche und Kanäle, Elternbriefe mit Antwort, Krankmeldung,
Elternsprechtag, Stundenplan, Hausaufgaben. Die Anfragen laufen über ``klassenkiste.Klassenkiste`` (Sitzung, nur https).

- **Nichts davon wird gespeichert.** Inhalte gibt es nur in der Antwort an die Eltern - nie am Fernseher, nie im Protokoll.
- **Schreiben nur auf ausdrückliches Tippen.** Vor jedem Schreiben wird der Stand neu gelesen: Kind, Brief und Umfrage müssen zum Konto
  gehören, und eine Auswahl gilt nur, wenn an dieser Stelle noch dieselbe Antwort steht (``marke``).
- **Kommt keine Antwort**, ist offen, ob es ankam. Dann wird nachgesehen statt noch einmal gesendet - eine Lehrkraft bekommt nichts doppelt.
"""
import hashlib
from datetime import date, datetime, timedelta

from . import schule
from .klassenkiste import ID, Abgelehnt, Unerreichbar, _dict, _liste, anhaenge, aufgaben_fuer_eltern

TEXT_MAX = 4000                     # so lang darf eine Antwort sein (die Klassenkiste nimmt bis 10000)
KOMMENTAR_MAX = 2000
NOTIZ_MAX = 1000
KRANK_TAGE = 31                     # längstens so viele Tage auf einmal, höchstens so weit im Voraus
ZEIGEN = 12                         # so viele Nachrichten eines Gesprächs
REAKTIONEN = ("👍", "❤️", "😂", "🎉", "🙏", "👀")
GRUENDE = {"krankheit": "Krankheit", "arzttermin": "Arzttermin", "familie": "Familiärer Grund", "sonstiges": "Sonstiges"}
ARTEN = {"dm": "dm", "group": "groups", "supergroup": "super-groups"}
UNKLAR = "Die Klassenkiste hat nicht geantwortet. Es ist unklar, ob es angekommen ist. Bitte schaut dort nach, bevor ihr es noch einmal schickt."


def marke(text):
    """Vier Zeichen zu einer Antwort: Steht an der Stelle inzwischen etwas anderes, gilt der alte Knopf nicht mehr."""
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:4]


def _zeit(wert, heute):
    tag = schule._datum(wert)
    return "" if not tag else "%s %s" % (schule.tag_text(tag, heute), str(wert)[11:16]) if len(str(wert)) >= 16 else schule.tag_text(tag, heute)


def _kennung(wert):
    if not ID.match(str(wert or "")):
        raise ValueError("Das gibt es nicht mehr.")
    return str(wert)


class Schulpost:
    def __init__(self, hub):
        self.hub, self.k = hub, hub.klassenkiste

    def heute(self):
        return self.hub.uhr().date()

    def _ruf(self, methode, pfad, inhalt=None, **mehr):
        """Wie Klassenkiste._ruf, aber mit dem Grund, den die Klassenkiste selbst nennt."""
        try:
            return self.k._ruf(methode, pfad, inhalt, **mehr)
        except Abgelehnt as f:
            if f.code == 429:
                raise ValueError("Die Klassenkiste nimmt gerade nichts an (zu viel auf einmal). Bitte in ein paar Minuten noch einmal.") from None
            if f.grund:
                raise ValueError(f.grund) from None
            raise ValueError("Das gibt es in der Klassenkiste nicht mehr.") if f.code == 404 else f

    # ------------------------------------------------------------ Kinder, Plan, Hausaufgaben, Termine
    def kinder(self):
        return self.k.kinder()

    def kind(self, kennung):
        k = next((k for k in self.kinder() if k["id"] == kennung), None)
        if not k:
            raise ValueError("Dieses Kind gehört nicht zu eurem Konto.")
        return k

    def aufgaben(self, kind):
        return aufgaben_fuer_eltern(self.k._aufgaben_roh(kind["id"]), self.heute())

    def aufgabe(self, kennung):
        """(Kind, Hausaufgabe) - sucht bei allen Kindern des Kontos."""
        _kennung(kennung)
        for kind in self.kinder():
            a = self.aufgaben(kind)
            for h in a["offen"] + a["erledigt"]:
                if h["id"] == kennung:
                    return kind, h
        raise ValueError("Diese Hausaufgabe gibt es nicht mehr.")

    def aufgabe_haken(self, kennung, an, notiz=""):
        kind, _ = self.aufgabe(kennung)
        a = self.k.bestaetigen({"id": kennung, "an": an, "notiz": notiz}, kind=kind)["aufgaben"]
        return kind, next((h for h in a["offen"] + a["erledigt"] if h["id"] == kennung), None)

    def plan(self, kind, tag):
        p = _dict(self._ruf("GET", "/api/timetable?week=%s" % tag.isoformat()))
        p = dict(p, classes=[k for k in _liste(p.get("classes")) if k.get("class_id") in kind["klassen"]])
        jetzt = self.hub.uhr()
        stunden, frei = schule.stunden_am(p, tag, jetzt.strftime("%H:%M") if tag == jetzt.date() else "00:00")
        return {"stunden": stunden, "frei": frei}

    def plan_tag(self):
        """Der Tag, der gerade interessiert: bis 14 Uhr heute, danach der nächste Schultag."""
        jetzt = self.hub.uhr()
        return jetzt.date() if jetzt.weekday() < 5 and jetzt.hour < 14 else self.naechster(jetzt.date(), 1)

    @staticmethod
    def naechster(tag, richtung):
        tag += timedelta(days=richtung)
        while tag.weekday() > 4:
            tag += timedelta(days=richtung)
        return tag

    def termine(self):
        return schule.termine(_dict(self._ruf("GET", "/api/overview")).get("next_events"), self.heute())

    # ------------------------------------------------------------ Mitteilungen der Klasse
    def _mitteilung(self, m):
        heute, u = self.heute(), m.get("poll") if isinstance(m.get("poll"), dict) else None
        umfrage = None
        if u and ID.match(str(u.get("id") or "")):
            umfrage = {"id": u["id"], "frage": schule._t(u.get("question"), 300), "namen": bool(u.get("namen_sichtbar")), "stimmen": u.get("total_votes") or 0,
                       "antworten": [{"id": str(o.get("id")), "text": schule._t(o.get("label"), 100), "stimmen": o.get("votes") or 0, "meine": o.get("id") == u.get("my_vote")}
                                     for o in _liste(u.get("options"))]}
        r = _dict(m.get("reactions"))
        return {"id": str(m["id"]), "titel": schule._t(m.get("title"), 160), "text": schule._absatz(m.get("body"), 10000),
                "von": schule._t(m.get("author_name") or schule._name_in(m, "profiles"), 80), "klasse": schule._t(m.get("class_name") or schule._name_in(m, "classes"), 60),
                "zeit": str(m.get("created_at") or ""), "zeit_text": _zeit(m.get("created_at"), heute), "neu": m.get("is_read") is False,
                "angeheftet": bool(m.get("pinned")), "nur_kind": schule._t(m.get("target_student_name"), 80) if m.get("target_student_id") else "",
                "anhaenge": anhaenge(m), "umfrage": umfrage, "kommentare": m.get("comment_count") or 0, "kommentieren": m.get("comments_enabled") is not False,
                "reagieren": m.get("reactions_enabled") is not False, "meine_reaktion": r.get("my_emoji") or ""}

    def mitteilungen(self):
        aus = [self._mitteilung(m) for m in _liste(self._ruf("GET", "/api/messages")) if ID.match(str(m.get("id") or ""))]
        aus.sort(key=lambda m: m["zeit"], reverse=True)
        return aus[:60]

    def mitteilung(self, kennung, lesen=False):
        _kennung(kennung)
        m = next((m for m in self.mitteilungen() if m["id"] == kennung), None)
        if not m:
            raise ValueError("Diese Mitteilung gibt es nicht mehr.")
        if lesen and m["neu"]:
            self._leise("/api/messages/%s/read" % kennung)
        return m

    def _leise(self, pfad):
        """Gelesen-Haken: Klappt er nicht, ist das kein Grund, den Text nicht zu zeigen."""
        try:
            self._ruf("POST", pfad, {})
        except ValueError:
            pass

    def kommentare(self, kennung):
        return [{"von": schule._t(c.get("author_name"), 80), "text": schule._absatz(c.get("body"), 1000), "zeit_text": _zeit(c.get("created_at"), self.heute())}
                for c in _liste(self._ruf("GET", "/api/comments?message_id=%s" % _kennung(kennung))) if not c.get("is_deleted")][-ZEIGEN:]

    def kommentieren(self, kennung, text):
        text = self._text(text, KOMMENTAR_MAX)
        m = self.mitteilung(kennung)
        if not m["kommentieren"]:
            raise ValueError("Bei dieser Mitteilung sind Kommentare ausgeschaltet.")
        self._einmal("POST", "/api/comments", {"message_id": m["id"], "body": text},
                     lambda: any(c["text"] == schule._absatz(text, 1000) for c in self.kommentare(kennung)[-3:]))

    def reagieren(self, kennung, emoji):
        if emoji not in REAKTIONEN:
            raise ValueError("Diese Reaktion gibt es nicht.")
        m = self.mitteilung(kennung)
        neu = "" if m["meine_reaktion"] == emoji else emoji                  # noch einmal tippen nimmt sie zurück
        self._ruf("POST", "/api/messages/%s/react" % m["id"], {"emoji": neu})
        return neu

    def abstimmen(self, kennung, nr, erwartet):
        u = self.mitteilung(kennung)["umfrage"]
        if not u:
            raise ValueError("Diese Umfrage gibt es nicht mehr.")
        a = self._auswahl([x["text"] for x in u["antworten"]], nr, erwartet)
        self._ruf("POST", "/api/polls/%s/vote" % u["id"], {"option_id": u["antworten"][nr]["id"], "namen_gesehen": u["namen"]})
        return a

    @staticmethod
    def _auswahl(antworten, nr, erwartet):
        if not isinstance(nr, int) or not 0 <= nr < len(antworten) or marke(antworten[nr]) != erwartet:
            raise ValueError("Die Antworten haben sich geändert. Bitte öffnet es noch einmal.")
        return antworten[nr]

    # ------------------------------------------------------------ Gespräche, Gruppen, Kanäle
    def gespraeche(self):
        aus = []
        for t in _liste(_dict(self._ruf("GET", "/api/messenger/threads")).get("threads")):
            if t.get("channel") in ARTEN and ID.match(str(t.get("ref_id") or "")):
                aus.append({"art": t["channel"], "id": str(t["ref_id"]), "name": schule._t(t.get("title"), 80) or "Gespräch", "kanal": bool(t.get("is_channel")),
                            "schule": schule._t(t.get("schule"), 80), "nur_lesen": bool(t.get("read_only")), "neu": t["unread"] if isinstance(t.get("unread"), int) else 0,
                            "vorschau": schule._t(t.get("last_preview"), 100), "zeit": str(t.get("last_at") or ""), "zeit_text": _zeit(t.get("last_at"), self.heute())})
        return aus

    def gespraech(self, art, kennung, lesen=False):
        """Die letzten Nachrichten. ``lesen``: Die Eltern haben es geöffnet - Direktnachrichten gelten dann als gelesen, wie in der Klassenkiste."""
        if art not in ARTEN:
            raise ValueError("Dieses Gespräch gibt es nicht.")
        _kennung(kennung)
        heute = self.heute()
        if art == "dm":
            g = next((g for g in _liste(self._ruf("GET", "/api/dm")) if g.get("partner_id") == kennung), None)
            if not g:                                                        # noch nie geschrieben: ein Kontakt reicht
                kontakt = next((x for x in self.kontakte() if x["id"] == kennung), None)
                if not kontakt:
                    raise ValueError("Dieses Gespräch gibt es nicht mehr.")
                return {"art": art, "id": kennung, "name": kontakt["name"], "schreiben": True, "nachrichten": [], "fuer": "", "mitleser": 0}
            roh = _liste(g.get("messages"))                                  # neueste zuerst
            if lesen:
                for n in [n for n in roh if not n.get("is_mine") and not n.get("read_at") and ID.match(str(n.get("id") or ""))][:20]:
                    self._leise("/api/dm/%s/read" % n["id"])
            nachrichten = [{"von": "" if n.get("is_mine") else schule._t(n.get("from_name"), 80), "ich": bool(n.get("is_mine")), "text": schule._absatz(n.get("body"), 10000),
                            "zeit_text": _zeit(n.get("created_at"), heute), "neu": not n.get("is_mine") and not n.get("read_at"), "anhaenge": []}
                           for n in reversed(roh[:ZEIGEN])]
            return {"art": art, "id": kennung, "name": schule._t(g.get("partner_name"), 80), "schreiben": True, "nachrichten": nachrichten, "mitleser": 0}
        g = _dict(self._ruf("GET", "/api/%s/%s" % (ARTEN[art], kennung)))
        darf = bool(g.get("members_can_write") or g.get("my_role") == "admin") if art == "group" else bool(g.get("can_write"))
        nachrichten = [{"von": schule._t(n.get("author_name"), 80), "ich": False, "text": schule._absatz(n.get("body"), 10000), "zeit_text": _zeit(n.get("created_at"), heute),
                        "neu": False, "anhaenge": anhaenge(n)} for n in _liste(g.get("messages")) if not n.get("is_deleted")][-ZEIGEN:]
        return {"art": art, "id": kennung, "name": schule._t(g.get("name"), 80), "schreiben": darf, "nachrichten": nachrichten,
                "mitleser": 0 if g.get("is_schul_kanal") else len(_liste(g.get("members")))}

    def kontakte(self):
        """Wem man schreiben darf - Lehrkräfte und Schulleitung zuerst."""
        aus = [{"id": str(c["id"]), "name": schule._t(c.get("name"), 80), "lehrkraft": c.get("role") == "teacher"}
               for c in _liste(self._ruf("GET", "/api/dm/contacts")) if ID.match(str(c.get("id") or ""))]
        return sorted(aus, key=lambda c: (not c["lehrkraft"], c["name"].lower()))[:80]

    def schreiben(self, art, kennung, text):
        text = self._text(text)
        g = self.gespraech(art, kennung)
        if not g["schreiben"]:
            raise ValueError("Hier könnt ihr nur mitlesen.")

        def schon_da():
            return any((n["ich"] or art != "dm") and n["text"] == schule._absatz(text, 10000) for n in self.gespraech(art, kennung)["nachrichten"][-3:])
        if art == "dm":
            self._einmal("POST", "/api/dm", {"to_id": kennung, "subject": "", "body": text}, schon_da)
        else:
            self._einmal("POST", "/api/%s/%s/messages" % (ARTEN[art], kennung), {"body": text}, schon_da)
        return g["name"]

    @staticmethod
    def _text(text, grenze=TEXT_MAX):
        text = str(text or "").strip()
        if not text:
            raise ValueError("Bitte schreibt etwas.")
        if len(text) > grenze:
            raise ValueError("Das ist zu lang (höchstens %d Zeichen)." % grenze)
        return text

    def _einmal(self, methode, pfad, inhalt, schon_da):
        """Schreiben ohne Dopplung: Bleibt die Antwort aus, wird nachgesehen, ob es angekommen ist."""
        try:
            return self._ruf(methode, pfad, inhalt)
        except Unerreichbar:
            try:
                if schon_da():
                    return {}
            except ValueError:
                pass
            raise ValueError(UNKLAR) from None

    # ------------------------------------------------------------ Elternbriefe
    def briefe(self):
        heute, aus = self.heute(), []
        for b in _liste(_dict(self._ruf("GET", "/api/briefe")).get("briefe")):
            if not ID.match(str(b.get("id") or "")):
                continue
            frist = schule._datum(b.get("frist"))
            aus.append({"id": str(b["id"]), "titel": schule._t(b.get("title"), 160), "text": schule._absatz(b.get("body"), 10000), "von": schule._t(b.get("schule") or b.get("author_name"), 80) or "Schule",
                        "frage": schule._t(b.get("frage"), 300), "antworten": [str(a) for a in b.get("antworten") or [] if isinstance(a, str)][:10],
                        "frist": frist.isoformat() if frist else "", "frist_text": schule.tag_text(frist, heute) if frist else "", "vorbei": bool(b.get("frist_vorbei")),
                        "zeit_text": _zeit(b.get("created_at"), heute), "anhang": schule._t(_dict(b.get("anhang")).get("name"), 80),
                        "kinder": [{"id": str(k.get("student_id")), "name": schule._t(k.get("kind"), 80), "beantwortet": bool(k.get("beantwortet")), "antwort": k.get("antwort") or ""}
                                   for k in _liste(b.get("kinder"))], "offen": bool(b.get("offen")) and not b.get("frist_vorbei")})
        return aus

    def brief(self, kennung):
        _kennung(kennung)
        b = next((b for b in self.briefe() if b["id"] == kennung), None)
        if not b:
            raise ValueError("Diesen Elternbrief gibt es nicht mehr.")
        return b

    def brief_antworten(self, kennung, kind_nr, nr, erwartet):
        """Antwort oder „gelesen“ für ein Kind. Noch einmal antworten ändert sie, bis die Frist um ist."""
        b = self.brief(kennung)
        if b["vorbei"]:
            raise ValueError("Die Frist für diesen Brief ist vorbei.")
        if not isinstance(kind_nr, int) or not 0 <= kind_nr < len(b["kinder"]):
            raise ValueError("Dieses Kind steht nicht mehr im Brief.")
        kind, zeile = b["kinder"][kind_nr], {}
        if marke(kind["id"] + (b["antworten"][nr] if b["frage"] and isinstance(nr, int) and 0 <= nr < len(b["antworten"]) else "")) != erwartet:
            raise ValueError("Der Brief hat sich geändert. Bitte öffnet ihn noch einmal.")
        zeile = {"student_id": kind["id"], **({"antwort": b["antworten"][nr]} if b["frage"] else {})}
        self._ruf("POST", "/api/briefe/%s/antwort" % b["id"], {"kinder": [zeile]})
        self.k.post_zeit = None                                              # die Eltern-Seite soll ihn nicht mehr als offen zeigen
        return kind["name"], zeile.get("antwort", "")

    # ------------------------------------------------------------ Anhänge
    def anhang(self, art, kennung, nr=0):
        """(Bytes, Typ, Name) - nur Anhänge von etwas, das dieses Konto gerade wirklich sieht."""
        if art == "brief":
            b = self.brief(kennung)
            if not b["anhang"]:
                raise ValueError("Dieser Brief hat keinen Anhang.")
            pfad, name = "/api/briefe/%s/anhang" % b["id"], b["anhang"]
        elif art in ("mitteilung", "aufgabe"):
            liste = self.mitteilung(kennung)["anhaenge"] if art == "mitteilung" else self.aufgabe(kennung)[1]["anhaenge"]
            if not 0 <= nr < len(liste):
                raise ValueError("Diesen Anhang gibt es nicht mehr.")
            pfad, name = ("/api/files/%s" if art == "mitteilung" else "/api/homework/attachments/%s") % liste[nr]["id"], liste[nr]["name"]
        else:
            raise ValueError("Diesen Anhang gibt es nicht.")
        roh, typ = self._ruf("GET", pfad, datei=True)
        return roh, typ, name

    # ------------------------------------------------------------ Krankmeldung
    def krankmeldungen(self):
        heute, aus = self.heute(), []
        for a in _liste(self._ruf("GET", "/api/absences/mine")):
            von, bis = schule._datum(a.get("date_from")), schule._datum(a.get("date_to"))
            if ID.match(str(a.get("id") or "")) and von and bis and bis >= heute - timedelta(days=30):
                aus.append({"id": str(a["id"]), "kind": schule._t(a.get("student_name"), 80), "kind_id": str(a.get("student_id")), "von": von.isoformat(), "bis": bis.isoformat(),
                            "zeitraum": zeitraum(von, bis), "grund": GRUENDE.get(a.get("reason"), "Sonstiges"), "bestaetigt": bool(a.get("confirmed_at")), "laeuft": bis >= heute})
        return aus[:20]

    def krank_pruefen(self, kind_id, von, bis, grund):
        heute, kind = self.heute(), self.kind(kind_id)
        if not kind["krank_geht"]:
            raise ValueError("In der Klasse von %s ist die Krankmeldung ausgeschaltet. Bitte sagt der Lehrkraft direkt Bescheid." % kind["name"])
        if not isinstance(von, date) or not isinstance(bis, date) or bis < von:
            raise ValueError("Das Ende liegt vor dem Anfang.")
        if von < heute - timedelta(days=7) or bis > heute + timedelta(days=90) or (bis - von).days >= KRANK_TAGE:
            raise ValueError("Bitte höchstens %d Tage auf einmal, von letzter Woche bis in drei Monaten." % KRANK_TAGE)
        if grund not in GRUENDE:
            raise ValueError("Diesen Grund gibt es nicht.")
        doppelt = next((a for a in self.krankmeldungen() if a["kind_id"] == kind_id and a["von"] <= bis.isoformat() and a["bis"] >= von.isoformat()), None)
        if doppelt:
            raise ValueError("%s ist für %s schon abgemeldet." % (kind["name"], doppelt["zeitraum"]))
        return kind

    def krank_melden(self, kind_id, von, bis, grund="krankheit", notiz="", sekretariat=False):
        kind = self.krank_pruefen(kind_id, von, bis, grund)
        notiz = str(notiz or "").strip()
        if len(notiz) > NOTIZ_MAX:
            raise ValueError("Die Notiz ist zu lang (höchstens %d Zeichen)." % NOTIZ_MAX)
        inhalt = {"student_id": kind["id"], "date_from": von.isoformat(), "date_to": bis.isoformat(), "reason": grund, "notify_school": bool(sekretariat and kind["sekretariat"])}
        if notiz:
            inhalt["note"] = notiz

        def schon_da():
            return any((a["kind_id"], a["von"], a["bis"]) == (kind["id"], von.isoformat(), bis.isoformat()) for a in self.krankmeldungen())
        self._einmal("POST", "/api/absences", inhalt, schon_da)
        return kind

    def krank_zurueck(self, kennung):
        _kennung(kennung)
        a = next((a for a in self.krankmeldungen() if a["id"] == kennung), None)
        if not a:
            raise ValueError("Diese Krankmeldung gibt es nicht mehr.")
        self._ruf("DELETE", "/api/absences/%s" % kennung)
        return a

    # ------------------------------------------------------------ Elternsprechtag (der Klasse und der Schule)
    def sprechtage(self):
        """Eine Liste für beide Arten: je Lehrkraft und Tag die freien Zeiten und der eigene Termin."""
        heute, jetzt, aus = self.heute(), self.hub.uhr(), []

        def frei(tag, start):
            return tag > heute or str(start) > jetzt.strftime("%H:%M")

        def dazu(art, d, tag, lehrkraft, ort, kinder, zeiten, meiner):
            aus.append({"art": art, "id": str(d["id"]), "titel": schule._t(d.get("title"), 120) or "Elternsprechtag", "tag": tag.isoformat(), "tag_text": schule.tag_text(tag, heute),
                        "lehrkraft": schule._t(lehrkraft, 80), "ort": schule._t(ort, 80), "hinweis": schule._absatz(d.get("notes"), 500),
                        "kinder": [{"id": str(k["id"]), "name": schule._t(k.get("name"), 80)} for k in _liste(kinder)], "zeiten": zeiten, "meiner": meiner})
        for d in _liste(self._ruf("GET", "/api/parent/conferences")):
            tag, mein = schule._datum(d.get("date")), _dict(d.get("my_booking"))
            if tag and tag >= heute:
                dazu("k", d, tag, d.get("teacher_name"), d.get("location"), d.get("children"),
                     [{"id": str(s["id"]), "um": str(s.get("start"))[:5]} for s in _liste(d.get("slots")) if s.get("free") and frei(tag, s.get("start"))],
                     {"id": str(mein["slot_id"]), "um": str(mein.get("start"))[:5]} if mein.get("slot_id") else None)
        for d in _liste(_dict(self._ruf("GET", "/api/sprechtage")).get("sprechtage")):
            tag = schule._datum(d.get("date"))
            for lk in _liste(d.get("lehrkraefte")) if tag and tag >= heute else []:
                mein = _dict(lk.get("meiner"))
                dazu("s", d, tag, lk.get("name"), lk.get("raum"), lk.get("kinder"),
                     [{"id": str(s["id"]), "um": str(s.get("start"))[:5]} for s in _liste(lk.get("termine")) if s.get("frei") and s.get("offen")],
                     {"id": str(mein["id"]), "um": str(mein.get("start"))[:5]} if mein.get("id") else None)
        return aus

    def zeit_finden(self, kennung):
        """(Sprechtag, Zeit) zu einer freien Zeit."""
        for s in self.sprechtage():
            for z in s["zeiten"]:
                if z["id"] == kennung:
                    return s, z
        raise ValueError("Diese Zeit ist nicht mehr frei. Bitte wählt eine andere.")

    def buchen(self, kennung, kind_nr):
        s, z = self.zeit_finden(kennung)
        if not 0 <= kind_nr < len(s["kinder"]):
            raise ValueError("Für dieses Kind könnt ihr hier nicht buchen.")
        pfad = "/api/parent/conference-slots/%s/book" if s["art"] == "k" else "/api/sprechtag-termine/%s/buchen"

        def schon_da():
            return any(x["meiner"] and x["meiner"]["id"] == kennung for x in self.sprechtage())
        self._einmal("POST", pfad % kennung, {"child_id": s["kinder"][kind_nr]["id"]}, schon_da)
        return s, z

    def absagen(self, kennung):
        s = next((s for s in self.sprechtage() if s["meiner"] and s["meiner"]["id"] == kennung), None)
        if not s:
            raise ValueError("Diesen Termin gibt es nicht mehr.")
        self._ruf("POST", ("/api/parent/conference-slots/%s/cancel" if s["art"] == "k" else "/api/sprechtag-termine/%s/absagen") % kennung, {})
        return s


def eltern_seite(hub, d):
    """9.0.5: dieselben Wege für die Eltern-Seite. ``d["was"]`` wählt, die Antwort ist die Anzeige danach."""
    p, was, nr = Schulpost(hub), d.get("was"), str(d.get("id") or "")

    def text(feld):
        return d.get(feld) if isinstance(d.get(feld), str) else ""

    def tag(feld):
        t = schule._datum(d.get(feld))
        if not t:
            raise ValueError("Bitte wählt den Tag.")
        return t

    def stelle(liste, wert, satz):
        if wert not in liste:
            raise ValueError(satz)
        return liste.index(wert)

    def krank():
        return {"kinder": [{k: x[k] for k in ("id", "name", "krank_geht", "sekretariat")} for x in p.kinder()], "meldungen": p.krankmeldungen(), "gruende": GRUENDE, "heute": p.heute().isoformat()}

    def brief_antwort():
        b = p.brief(nr)
        k = stelle([x["id"] for x in b["kinder"]], d.get("kind"), "Dieses Kind steht nicht im Brief.")
        a = stelle(b["antworten"], d.get("antwort"), "Diese Antwort gibt es nicht mehr.") if b["frage"] else None
        p.brief_antworten(nr, k, a, marke(b["kinder"][k]["id"] + (b["antworten"][a] if b["frage"] else "")))
        return {"brief": p.brief(nr)}

    def abstimmen():
        u = p.mitteilung(nr)["umfrage"] or {"antworten": []}
        a = stelle([x["id"] for x in u["antworten"]], d.get("antwort"), "Diese Antwort gibt es nicht mehr.")
        p.abstimmen(nr, a, marke(u["antworten"][a]["text"]))
        return {"mitteilung": p.mitteilung(nr)}

    def danach(tun, zeigen):
        def los():
            tun()
            return zeigen()
        return los

    def mitteilung():
        return {"mitteilung": p.mitteilung(nr, lesen=True), "kommentare": p.kommentare(nr)}

    def gespraech():
        return {"gespraech": p.gespraech(text("art"), nr, lesen=True)}

    def sprechtage():
        return {"sprechtage": p.sprechtage()}
    wege = {
        "mitteilungen": lambda: {"mitteilungen": p.mitteilungen()}, "mitteilung": mitteilung, "gespraeche": lambda: {"gespraeche": p.gespraeche()}, "gespraech": gespraech,
        "kontakte": lambda: {"kontakte": p.kontakte()}, "briefe": lambda: {"briefe": p.briefe()}, "krank": krank, "sprechtage": sprechtage,
        "abstimmen": abstimmen, "reagieren": danach(lambda: p.reagieren(nr, text("emoji")), lambda: {"mitteilung": p.mitteilung(nr)}),
        "kommentieren": danach(lambda: p.kommentieren(nr, text("text")), mitteilung), "schreiben": danach(lambda: p.schreiben(text("art"), nr, text("text")), gespraech),
        "brief_antwort": brief_antwort, "krank_melden": danach(lambda: p.krank_melden(d.get("kind"), tag("von"), tag("bis"), text("grund"), text("notiz"), d.get("sekretariat") is True), krank),
        "krank_zurueck": danach(lambda: p.krank_zurueck(nr), krank), "buchen": danach(lambda: p.buchen(nr, d.get("kind_nr") if type(d.get("kind_nr")) is int else -1), sprechtage),
        "absagen": danach(lambda: p.absagen(nr), sprechtage)}
    if not isinstance(was, str) or was not in wege:
        raise ValueError("Das gibt es nicht.")
    return wege[was]()


def zeitraum(von, bis):
    if von == bis:
        return von.strftime("%d.%m.")
    return "%s bis %s" % (von.strftime("%d.%m."), bis.strftime("%d.%m."))


def zeitraum_lesen(text, heute):
    """„heute“, „morgen“, „heute bis freitag“, „12.1.“, „12.1. bis 14.1.“ -> (von, bis)."""
    tage = ("montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag")

    def tag(wort, ab):
        wort = wort.strip().lower().rstrip(".")
        if wort in ("heute", "morgen", "übermorgen", "uebermorgen"):
            return heute + timedelta(days={"heute": 0, "morgen": 1}.get(wort, 2))
        if wort in tage:
            return ab + timedelta(days=(tage.index(wort) - ab.weekday()) % 7)
        teile = wort.split(".")
        try:
            if len(teile) == 3 and teile[2]:
                return datetime.strptime("%s.%s.%s" % (teile[0], teile[1], teile[2] if len(teile[2]) == 4 else "20" + teile[2]), "%d.%m.%Y").date()
            t = date(heute.year, int(teile[1]), int(teile[0]))
            return t if t >= heute - timedelta(days=60) else date(heute.year + 1, t.month, t.day)      # „3.1.“ im Dezember ist im neuen Jahr
        except (ValueError, IndexError):
            raise ValueError("Den Tag verstehe ich nicht: „%s“. Zum Beispiel: heute, morgen, freitag oder 12.1." % wort[:20]) from None
    teile = str(text or "").lower().replace(" bis ", "|").replace("–", "|").replace(" - ", "|").replace("-", "|").split("|")
    if len(teile) > 2 or not teile[0].strip():
        raise ValueError("Zum Beispiel: heute, morgen, heute bis freitag oder 12.1. bis 14.1.")
    von = tag(teile[0], heute)
    return von, tag(teile[1], von) if len(teile) == 2 else von
