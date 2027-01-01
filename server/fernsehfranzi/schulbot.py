"""FernsehFranzi 9.0.5 - Die Klassenkiste im Telegram-Chat der Eltern: Übersicht, Hausaufgaben, Stundenplan, Mitteilungen, Gespräche,
Elternbriefe, Krankmeldung und Elternsprechtag - abrufen, beantworten, bestätigen.

- **Wer:** nur Eltern-Kontakte, bei denen „Klassenkiste benutzen“ an ist (Vorgabe an). Gruppen können nie Eltern sein.
- **Lesen auf Tippen:** Meldungen nennen nur Absender und Betreff. Der Text geht erst an Telegram, wenn jemand ihn öffnet.
- **Senden mit Vorschau:** Alles, was andere lesen, steht erst als Entwurf da. Ein Entwurf geht höchstens einmal hinaus.
- **Nichts landet beim Kind:** Eine Antwort an die Schule erkennt der Bot an der Nachricht, auf die geantwortet wird - auch nach einem
  Neustart. Kennt er sie nicht mehr, sagt er das und verschickt nichts.
- Knöpfe tragen die Kennung aus der Klassenkiste. Sie gelten deshalb auch nach einem Neustart; jede Aktion liest den Stand neu.
"""
import html
import logging
import re
import secrets
import threading
from datetime import datetime, timedelta

from . import schule
from .schulpost import GRUENDE, REAKTIONEN, TEXT_MAX, Schulpost, marke, zeitraum, zeitraum_lesen

log = logging.getLogger("fernsehfranzi.schulbot")

BEFEHLE = [("schule", "Klassenkiste: alles auf einen Blick"), ("hausaufgaben", "Hausaufgaben ansehen und bestätigen"), ("plan", "Stundenplan: heute oder nächster Schultag"),
           ("mitteilungen", "Mitteilungen und Umfragen der Klasse"), ("schulpost", "Gespräche mit Lehrkräften lesen und beantworten"),
           ("briefe", "Elternbriefe lesen und beantworten"), ("schreiben", "Einer Lehrkraft schreiben"), ("krank", "Kind krankmelden: /krank heute"),
           ("schultermine", "Termine der Schule"), ("sprechtag", "Elternsprechtag: Zeit buchen oder absagen")]
ANDERE_NAMEN = {"klassenkiste": "schule", "stundenplan": "plan", "elternbriefe": "briefe", "krankmeldung": "krank", "ha": "hausaufgaben"}
HILFE = ("\n\n🏫 Klassenkiste:\n/schule – alles auf einen Blick, mit Knöpfen\n/hausaufgaben – ansehen, bestätigen, Notiz dazu\n/plan – Stundenplan (auch /plan morgen)\n"
         "/mitteilungen – Mitteilungen und Umfragen der Klasse\n/schulpost – Gespräche mit Lehrkräften und Gruppen\n/briefe – Elternbriefe beantworten\n/schreiben – einer Lehrkraft schreiben\n"
         "/krank heute · /krank morgen bis freitag – Kind krankmelden\n/schultermine – Termine der Schule\n/sprechtag – Zeit beim Elternsprechtag buchen")
STIFT = "✍️ "                       # so beginnt jede Bitte um Text - daran erkennt der Bot Antworten auch nach einem Neustart
WARTEN_S = 30 * 60
ENTWURF_S = 60 * 60
STUECK = 3500                       # Telegram nimmt 4096 Zeichen je Nachricht
SEITE = 8
WOCHENTAG = schule.WOCHENTAGE


def h(text):
    return html.escape(str(text or ""), quote=False)


def schoen(text):
    """Klartext der Klassenkiste -> HTML für Telegram; *fett* und _kursiv_ wie dort."""
    text = h(text)
    text = re.sub(r"(?<![\w*])\*([^*\n]{1,300})\*(?![\w*])", r"<b>\1</b>", text)
    return re.sub(r"(?<![\w_/])_([^_\n]{1,300})_(?![\w_/])", r"<i>\1</i>", text)


def _laenge(text):
    return len(text.encode("utf-16-le")) // 2


def stuecke(text, groesse=STUECK):
    """Langen Text an Absätzen, Zeilen oder Leerzeichen teilen."""
    aus = []
    while _laenge(text) > groesse:
        teil = text[:groesse]
        while _laenge(teil) > groesse:
            teil = teil[:-50]
        for trenner in ("\n\n", "\n", " "):
            stelle = teil.rfind(trenner)
            if stelle > len(teil) // 2:
                teil = teil[:stelle]
                break
        aus.append(teil.rstrip())
        text = text[len(teil):].lstrip()
    return aus + [text]


def _kurz(text, n):
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


class Schulbot:
    def __init__(self, telegram):
        self.t, self.hub = telegram, telegram.hub
        self.sofort = False                                  # nur Tests: alles gleich im selben Faden
        self._sperre, self._reihe = threading.Lock(), threading.Lock()
        self._warten = {}                                    # Chat -> {"art", "ziel", "mid", "bis"}: die nächste Antwort gehört dazu
        self._entwuerfe = {}                                 # Kennung -> {"chat", "art", …, "gueltig"}

    @property
    def post(self):
        return Schulpost(self.hub)

    # ------------------------------------------------------------ Wer darf, was kommt herein
    def an(self):
        konto = getattr(self.hub, "klassenkiste", None)      # beim Hochfahren gibt es den Bot kurz vor dem Konto
        return bool(konto and konto.verbunden())

    @staticmethod
    def darf(c):
        return bool(c and c["eltern"] and c.get("schule", True))

    def befehle(self, c):
        return BEFEHLE if self.an() and self.darf(c) else []

    def _pruefen(self, c):
        if not self.darf(c):
            raise ValueError("Die Klassenkiste ist für diesen Chat ausgeschaltet (Eltern-Seite → Telegram → Kontakte).")
        if not self.an():
            raise ValueError("Die Klassenkiste ist nicht verbunden. Meldet euch auf der Eltern-Seite unter „Online-Angebote → Klassenkiste“ mit eurem Eltern-Konto an.")

    def _los(self, c, tun, mid=None):
        """Im Hintergrund arbeiten: Die Klassenkiste darf langsam sein, /sperren kommt trotzdem sofort durch. Fehler sieht der Chat."""
        kanal = getattr(self.t._kanal, "eltern", False)

        def lauf():
            self.t._kanal.eltern = kanal
            with self._reihe:
                try:
                    self._pruefen(c)
                    if not mid:
                        self.t._aufruf_sicher("sendChatAction", {"chat_id": c["id"], "action": "typing"})
                    tun()
                except ValueError as fehler:
                    self.zeigen(c, "⚠️ " + h(fehler), knoepfe=[[("🏫 Übersicht", "s:s")]] if self.an() and self.darf(c) else None)
                except Exception:   # noqa: BLE001 - der Inhalt kommt von außen
                    log.exception("Klassenkiste im Chat")
                    self.zeigen(c, "⚠️ Das hat nicht geklappt. Bitte versucht es noch einmal.")
        if self.sofort:
            lauf()
        else:
            threading.Thread(target=lauf, daemon=True, name="schulbot").start()

    def befehl(self, c, name, rest):
        """True, wenn es ein Befehl der Klassenkiste ist."""
        name = ANDERE_NAMEN.get(name.lstrip("/"), name.lstrip("/"))
        if name not in {b for b, _ in BEFEHLE}:
            return False
        self._warten.pop(c["id"], None)
        self._los(c, lambda: {"schule": self.uebersicht, "hausaufgaben": self.aufgaben, "plan": self.plan, "mitteilungen": self.mitteilungen, "schulpost": self.gespraeche,
                              "briefe": self.briefe, "schreiben": self.kontakte, "krank": self.krank, "schultermine": self.termine, "sprechtag": self.sprechtage}[name](c, None, rest))
        return True

    def text(self, c, nachricht, nur_antworten):
        """Eine Nachricht ohne „/“. True, wenn sie an die Schule gehört (und damit nicht ans Kind geht).
        ``nur_antworten``: Im Familien-Bot zählt nur eine echte Antwort auf unsere Frage, alles andere ist für das Kind."""
        vorher = nachricht.get("reply_to_message") or {}
        unsere = bool((vorher.get("from") or {}).get("is_bot")) and str(vorher.get("text") or "").startswith(STIFT)
        w = self._warten.get(c["id"])
        if w and self.hub.monoton() > w["bis"]:
            self._warten.pop(c["id"], None)
            w = None
        passt = bool(w) and (vorher.get("message_id") == w["mid"] if vorher else not nur_antworten)
        if w and nur_antworten and not vorher:
            # Im Familien-Bot wäre das eine Nachricht an das Kind. Solange die Frage offen ist, ist nicht klar, wer gemeint ist.
            self.zeigen(c, "⚠️ Für wen ist das? Es wurde noch <b>nichts</b> verschickt.\n\n<b>Für die Schule:</b> Antwortet direkt auf meine Nachricht mit dem ✍️.\n"
                           "<b>Für %s:</b> Schließt die Frage und schickt es noch einmal." % h(self.hub.einstellungen.get("name") or "euer Kind"), knoepfe=[[("✖ Frage schließen", "s:w")]])
            return True
        if not passt and not unsere:
            return False
        if not passt:
            self.zeigen(c, "⚠️ Diese Frage ist schon zu alt. Es wurde <b>nichts</b> verschickt. Bitte tippt noch einmal auf den Knopf und schreibt dann.", knoepfe=[[("🏫 Übersicht", "s:s")]])
            return True
        text = str(nachricht.get("text") or "").strip()
        if not text:
            self.zeigen(c, "Hier geht nur Text. Bilder und Aufnahmen könnt ihr in der Klassenkiste selbst schicken.")
            return True
        self._warten.pop(c["id"], None)
        self._los(c, lambda: self._text_da(c, w, text))
        return True

    # ------------------------------------------------------------ Anzeigen
    def zeigen(self, c, kopf, text="", fuss="", knoepfe=None, mid=None):
        """Eine Seite zeigen. ``mid``: diese Nachricht ändern statt eine neue zu schicken (die Knöpfe blättern an Ort und Stelle)."""
        teile = [schoen(t) for t in stuecke(text)] if text else [""]
        teile[0] = kopf + ("\n\n" + teile[0] if teile[0] else "")
        if fuss:
            teile[-1] += "\n\n" + fuss
        for nr, teil in enumerate(teile):
            if _laenge(teil) > 4000 and not text:                        # lange Listen: ganze Zeilen weglassen, dann bleiben die Tags heil
                teil = stuecke(teil, 3900)[0] + "\n…"
            daten = {"chat_id": c["id"], "text": teil, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}}
            if knoepfe and nr == len(teile) - 1:
                daten["reply_markup"] = {"inline_keyboard": [[{"text": _kurz(t, 60), "callback_data": d} for t, d in z] for z in knoepfe if z]}
            if mid and nr == 0:
                if self._senden("editMessageText", dict(daten, message_id=mid)):
                    continue
            self._senden("sendMessage", daten)

    def _senden(self, methode, daten):
        try:
            erg = self.t._aufruf(methode, daten, timeout=15)
            return erg if isinstance(erg, dict) else {"ok": True}
        except (OSError, ValueError) as fehler:
            grund = ""
            if getattr(fehler, "code", None) == 400:
                try:
                    grund = fehler.read().decode("utf-8", "replace")
                except (OSError, ValueError, AttributeError):
                    pass
            if "not modified" in grund:
                return {"ok": True}
            if "parse" in grund and "parse_mode" in daten:              # lieber schlicht als gar nicht
                return self._senden(methode, {k: html.unescape(re.sub(r"</?[bis]>", "", v)) if k == "text" else v for k, v in daten.items() if k != "parse_mode"})
            if methode != "editMessageText":
                log.warning("Klassenkiste im Chat: %s", self.t._ohne_token(fehler))
            return None

    def _fragen(self, c, art, ziel, text, platz):
        """Um Text bitten. Telegram öffnet dabei gleich das Antwortfeld."""
        erg = self._senden("sendMessage", {"chat_id": c["id"], "text": STIFT + text, "reply_markup": {"force_reply": True, "input_field_placeholder": _kurz(platz, 60)}})
        if not erg:
            raise ValueError("Telegram antwortet gerade nicht. Bitte noch einmal.")
        self._warten[c["id"]] = {"art": art, "ziel": ziel, "mid": erg.get("message_id"), "bis": self.hub.monoton() + WARTEN_S}

    def frage_zu(self, c, mid=None):
        self._warten.pop(c["id"], None)
        self.zeigen(c, "✖ Die Frage ist zu. Es wurde nichts verschickt.", mid=mid)

    HEIM = ("🏫 Übersicht", "s:s")

    # ------------------------------------------------------------ Knöpfe
    def knopf(self, c, daten, mid=None):
        art, *t = daten.split(":")[1:]
        wege = {"s": self.uebersicht, "h": self.aufgaben, "p": self.plan, "t": self.termine, "m": self.mitteilungen, "n": self.gespraeche, "nk": self.kontakte, "b": self.briefe,
                "k": self.krank, "g": self.sprechtage, "ha": self.aufgabe, "hj": self.aufgabe_ja, "hz": self.aufgabe_zurueck, "hn": self.aufgabe_notiz, "ma": self.mitteilung,
                "mv": self.abstimmen, "mr": self.reagieren, "mk": self.kommentar, "mc": self.kommentare, "d": self.anhang, "na": self.gespraech, "nw": self.antworten,
                "ba": self.brief, "bj": self.brief_antwort, "kk": self.krank_tage, "ke": self.krank_andere, "kg": self.krank_grund, "kw": self.krank_zurueck,
                "gl": self.sprechtag, "gb": self.buchen, "gx": self.absagen, "x": self.abschicken, "xa": self.verwerfen, "xn": self.entwurf_notiz, "xs": self.entwurf_sekretariat, "w": self.frage_zu}
        if art not in wege:
            raise ValueError("Dieser Knopf ist veraltet.")

        def tun():
            try:
                wege[art](c, mid, *t)
            except (TypeError, IndexError):                              # zu viele oder zu wenige Teile: von Hand gebaut oder sehr alt
                log.info("Klassenkiste im Chat: Knopf %s passt nicht.", art)
                raise ValueError("Dieser Knopf ist veraltet.") from None
        self._los(c, tun, mid)
        return ""

    # ------------------------------------------------------------ Übersicht
    def uebersicht(self, c, mid=None, rest=""):
        p, zeilen, klemmt = self.post, [], []

        def teil(name, tun):
            try:
                return tun()
            except ValueError as fehler:
                if not self.an():
                    raise
                klemmt.append(name)
                log.info("Klassenkiste im Chat: %s", fehler)
                return None
        kinder, tag = p.kinder(), p.plan_tag()
        offen = 0
        for k in kinder:
            zeilen.append("\n👧 <b>%s</b>%s" % (h(k["name"]), " · Klasse %s" % h(k["klasse"]) if k["klasse"] else ""))
            a = teil("Hausaufgaben", lambda k=k: p.aufgaben(k))
            if a:
                offen += len(a["offen"])
                spaet = sum(x["ueberfaellig"] for x in a["offen"])
                bald = [x for x in a["offen"] if x["faellig_text"] in ("heute", "morgen")]
                zeilen.append("📚 " + ("%d Hausaufgabe%s offen" % (len(a["offen"]), "" if len(a["offen"]) == 1 else "n") + (", davon %d überfällig" % spaet if spaet else "") if a["offen"] else "Keine Hausaufgaben offen 🎉"))
                zeilen += ["    • %s <i>(%s)</i>" % (h(_kurz(self._aufgabe_name(x), 60)), x["faellig_text"]) for x in bald[:3]]
            plan = teil("Stundenplan", lambda k=k: p.plan(k, tag))
            if plan:
                zeilen.append("🕗 " + self._plan_satz(plan, tag))
        neu_m = [m for m in teil("Mitteilungen", p.mitteilungen) or [] if m["neu"]]
        ungelesen = sum(g["neu"] for g in teil("Gespräche", p.gespraeche) or [])
        briefe = [b for b in teil("Elternbriefe", p.briefe) or [] if b["offen"]]
        krank = [a for a in teil("Krankmeldungen", p.krankmeldungen) or [] if a["laeuft"]]
        zeilen.append("")
        zeilen += ["🤒 %s: krankgemeldet %s%s" % (h(a["kind"]), a["zeitraum"], " ✔" if a["bestaetigt"] else "") for a in krank]
        if briefe:
            zeilen.append("📄 <b>%s</b>%s" % ("Ein Elternbrief wartet" if len(briefe) == 1 else "%d Elternbriefe warten" % len(briefe), " (bis %s)" % briefe[0]["frist_text"] if len(briefe) == 1 and briefe[0]["frist_text"] else ""))
        if ungelesen:
            zeilen.append("💬 <b>%s</b>" % ("Eine ungelesene Nachricht" if ungelesen == 1 else "%d ungelesene Nachrichten" % ungelesen))
        if neu_m:
            zeilen.append("📢 <b>%s</b>" % ("Eine neue Mitteilung" if len(neu_m) == 1 else "%d neue Mitteilungen" % len(neu_m)))
        if not (briefe or ungelesen or neu_m or klemmt):
            zeilen.append("✅ Alles gelesen und beantwortet.")
        if not kinder:
            zeilen.append("In eurem Klassenkiste-Konto ist noch kein Kind eingetragen.")
        if klemmt:
            zeilen.append("⚠️ Gerade nicht abrufbar: " + ", ".join(dict.fromkeys(klemmt)))

        def zahl(text, n):
            return "%s (%d)" % (text, n) if n else text
        self.zeigen(c, "🏫 <b>Klassenkiste</b> · %s\n%s" % (schule.datum_text(p.heute()), "\n".join(zeilen)), mid=mid, knoepfe=[
            [(zahl("📚 Hausaufgaben", offen), "s:h"), ("🕗 Stundenplan", "s:p")], [(zahl("📢 Mitteilungen", len(neu_m)), "s:m"), (zahl("💬 Gespräche", ungelesen), "s:n")],
            [(zahl("📄 Elternbriefe", len(briefe)), "s:b"), ("🤒 Krankmelden", "s:k")], [("📅 Termine", "s:t"), ("👩‍🏫 Sprechtag", "s:g")], [("🔄 Neu laden", "s:s")]])

    @staticmethod
    def _aufgabe_name(x):
        return (x["fach"] + ": " if x["fach"] else "") + x["titel"]

    @staticmethod
    def _plan_satz(plan, tag):
        wann = WOCHENTAG[tag.weekday()]
        if plan["frei"]:
            return "%s: frei (%s)" % (wann, h(plan["frei"][0]))
        da = [s for s in plan["stunden"] if not s["faellt_aus"]]
        if not da:
            return "%s: keine Stunden eingetragen" % wann
        aus = len(plan["stunden"]) - len(da)
        return "%s: %s%s%s" % (wann, "ab %s Uhr, " % da[0]["von"] if da[0]["von"] else "", "%d Stunden" % len(da) if len(da) != 1 else "eine Stunde", ", <b>%d fällt aus</b>" % aus if aus else "")

    # ------------------------------------------------------------ Stundenplan und Termine
    def plan(self, c, mid=None, tag=""):
        p = self.post
        if re.fullmatch(r"\d{4}-\d\d-\d\d", tag or ""):
            tag = schule._datum(tag) or p.plan_tag()
        else:
            tag = zeitraum_lesen(tag, p.heute())[0] if (tag or "").strip() else p.plan_tag()
        if abs((tag - p.heute()).days) > 60:
            raise ValueError("So weit reicht der Stundenplan nicht.")
        zeilen = []
        for k in p.kinder():
            plan = p.plan(k, tag)
            zeilen.append("\n👧 <b>%s</b>" % h(k["name"]))
            if plan["frei"]:
                zeilen.append("🎉 Frei: " + h(", ".join(dict.fromkeys(plan["frei"]))))
            for s in plan["stunden"]:
                text = "%s  %s%s" % (s["von"] or "%s." % (s["nr"] or "?"), h(s["fach"]), " · " + h(s["raum"]) if s["raum"] else "")
                zeilen.append("<s>%s</s> ❌ fällt aus" % text if s["faellt_aus"] else ("▶️ <b>%s</b>" if s.get("laeuft") else "🔁 %s <i>(geändert)</i>" if s["geaendert"] else "%s") % text)
            if not plan["frei"] and not plan["stunden"]:
                zeilen.append("Nichts eingetragen.")
        vor, nach = p.naechster(tag, -1), p.naechster(tag, 1)
        self.zeigen(c, "🕗 <b>Stundenplan</b> · %s\n%s" % (schule.datum_text(tag), "\n".join(zeilen)), mid=mid,
                    knoepfe=[[("◀ %s" % WOCHENTAG[vor.weekday()][:2], "s:p:" + vor.isoformat()), ("%s ▶" % WOCHENTAG[nach.weekday()][:2], "s:p:" + nach.isoformat())], [self.HEIM]])

    def termine(self, c, mid=None, rest=""):
        t = self.post.termine()
        zeilen = ["• <b>%s</b>%s – %s%s" % (h(x["tag_text"]), " um %s" % x["uhr"] if x["uhr"] else "", h(x["titel"]), " <i>(Schule)</i>" if x["von_schule"] else " <i>(%s)</i>" % h(x["klasse"]) if x["klasse"] else "") for x in t]
        self.zeigen(c, "📅 <b>Termine der Schule</b>\n\n" + ("\n".join(zeilen) or "Gerade steht nichts an."), mid=mid, knoepfe=[[self.HEIM]])

    # ------------------------------------------------------------ Hausaufgaben
    def aufgaben(self, c, mid=None, rest=""):
        p, zeilen, knoepfe = self.post, [], []
        for k in p.kinder():
            a = p.aufgaben(k)
            zeilen.append("\n👧 <b>%s</b>" % h(k["name"]))
            for x in a["offen"][:12]:
                zeilen.append("%s %s%s" % ("⏰" if x["ueberfaellig"] else "▫️", h(self._aufgabe_name(x)), " <i>(%s%s)</i>" % ("war bis " if x["ueberfaellig"] else "bis ", x["faellig_text"]) if x["faellig_text"] else ""))
                knoepfe.append([("📖 " + self._aufgabe_name(x), "s:ha:" + x["id"])])
            if not a["offen"]:
                zeilen.append("Nichts offen 🎉")
            vom_kind = [x for x in a["erledigt"] if x["von"] == "kind"][:4]
            for x in vom_kind:
                zeilen.append("✔ %s <i>(abgehakt, noch nicht bestätigt)</i>" % h(self._aufgabe_name(x)))
                knoepfe.append([("✅ Bestätigen: " + self._aufgabe_name(x), "s:hj:" + x["id"])])
            zeilen += ["✅ %s" % h(self._aufgabe_name(x)) for x in a["erledigt"] if x["von"] == "eltern"][:3]
        self.zeigen(c, "📚 <b>Hausaufgaben</b>\n" + "\n".join(zeilen), mid=mid, knoepfe=knoepfe[:20] + [[("🔄 Neu laden", "s:h"), self.HEIM]])

    def aufgabe(self, c, mid, kennung):
        self._aufgabe_zeigen(c, mid, *self.post.aufgabe(kennung))

    def _aufgabe_zeigen(self, c, mid, kind, x, oben=""):
        if not x:
            raise ValueError("Diese Hausaufgabe gibt es nicht mehr.")
        stand = ("✅ Bestätigt von %s" % h(x["von_name"] or "euch") if x["von"] == "eltern" else "✔ Von %s abgehakt, noch nicht bestätigt" % h(kind["name"])) if x["erledigt"] \
            else ("⏰ War fällig: %s" if x["ueberfaellig"] else "Bis %s") % x["faellig_text"] if x["faellig_text"] else "Ohne Datum"
        fertig = x["erledigt"] and x["von"] == "eltern"
        self.zeigen(c, "%s📚 <b>%s</b>\n👧 %s · %s" % (oben + "\n\n" if oben else "", h(self._aufgabe_name(x)), h(kind["name"]), stand), x["text"], "📝 Notiz: " + h(x["notiz"]) if x.get("notiz") else "", mid=mid, knoepfe=[
            [] if fertig else [("✅ Bestätigen", "s:hj:" + x["id"]), ("📝 Mit Notiz", "s:hn:" + x["id"])],
            [("📎 " + a["name"], "s:d:a:%s:%d" % (x["id"], n)) for n, a in enumerate(x["anhaenge"][:3])],
            [("↩️ Zurücknehmen", "s:hz:" + x["id"])] if x["erledigt"] else [], [("📚 Alle", "s:h"), self.HEIM]])

    def aufgabe_ja(self, c, mid, kennung):
        self._aufgabe_zeigen(c, mid, *self.post.aufgabe_haken(kennung, True), oben="Bestätigt ✔")

    def aufgabe_zurueck(self, c, mid, kennung):
        self._aufgabe_zeigen(c, mid, *self.post.aufgabe_haken(kennung, False), oben="Zurückgenommen ✔")

    def aufgabe_notiz(self, c, mid, kennung):
        _, x = self.post.aufgabe(kennung)
        self._fragen(c, "notiz", kennung, "Eure Notiz für die Lehrkraft zu „%s“. Damit ist die Hausaufgabe auch bestätigt." % self._aufgabe_name(x), "Zum Beispiel: Mit Hilfe geschafft")

    # ------------------------------------------------------------ Mitteilungen der Klasse
    def mitteilungen(self, c, mid=None, seite="0"):
        alle, ab = self.post.mitteilungen(), (int(seite) if str(seite).isdigit() else 0) * SEITE
        teil = alle[ab:ab + SEITE]
        zeilen = ["%s <b>%s</b>%s\n    <i>%s · %s</i>" % ("🔵" if m["neu"] else "📌" if m["angeheftet"] else "▫️", h(m["titel"] or _kurz(m["text"], 50)), "".join((" 📊" if m["umfrage"] else "", " 📎" if m["anhaenge"] else "")),
                                                     h(m["von"] or "Klasse"), m["zeit_text"]) for m in teil]
        self.zeigen(c, "📢 <b>Mitteilungen</b>\n\n" + ("\n".join(zeilen) or "Noch keine Mitteilungen."), mid=mid, knoepfe=[[(("🔵 " if m["neu"] else "") + (m["titel"] or _kurz(m["text"], 40)), "s:ma:" + m["id"])] for m in teil]
                    + [[("◀ Neuere", "s:m:%d" % (ab // SEITE - 1))] * bool(ab) + [("Ältere ▶", "s:m:%d" % (ab // SEITE + 1))] * (ab + SEITE < len(alle)), [self.HEIM]])

    def mitteilung(self, c, mid, kennung, oben=""):
        m = self.post.mitteilung(kennung, lesen=True)
        u, knoepfe, fuss = m["umfrage"], [], []
        if u:
            fuss.append("📊 <b>%s</b>" % h(u["frage"]))
            for n, a in enumerate(u["antworten"][:8]):
                fuss.append("%s %s – %d" % ("✅" if a["meine"] else "▫️", h(a["text"]), a["stimmen"]))
                knoepfe.append([(("✅ " if a["meine"] else "🗳️ ") + a["text"], "s:mv:%s:%d:%s" % (m["id"], n, marke(a["text"])))])
            if u["namen"]:
                fuss.append("<i>Die Lehrkraft sieht, wer was gewählt hat.</i>")
        knoepfe.append([("📎 " + a["name"], "s:d:m:%s:%d" % (m["id"], n)) for n, a in enumerate(m["anhaenge"][:3])])
        if m["reagieren"]:
            knoepfe.append([("[%s]" % e if e == m["meine_reaktion"] else e, "s:mr:%s:%d" % (m["id"], n)) for n, e in enumerate(REAKTIONEN)])
        knoepfe.append([("💬 Kommentare (%d)" % m["kommentare"], "s:mc:" + m["id"])] * bool(m["kommentare"]) + [("✍️ Kommentieren", "s:mk:" + m["id"])] * m["kommentieren"])
        fuer = "\n🔒 Nur für %s" % h(m["nur_kind"]) if m["nur_kind"] else ""
        self.zeigen(c, "%s📢 <b>%s</b>\n%s%s · %s%s" % (oben + "\n\n" if oben else "", h(m["titel"] or "Mitteilung"), h(m["von"] or "Klasse"), " · " + h(m["klasse"]) if m["klasse"] else "", m["zeit_text"], fuer),
                    m["text"], "\n".join(fuss), mid=mid, knoepfe=knoepfe + [[("📢 Alle", "s:m"), self.HEIM]])

    def abstimmen(self, c, mid, kennung, nr, erwartet):
        self.mitteilung(c, mid, kennung, "🗳️ Eure Stimme: <b>%s</b>" % h(self.post.abstimmen(kennung, int(nr) if nr.isdigit() else None, erwartet)))

    def reagieren(self, c, mid, kennung, nr):
        self.post.reagieren(kennung, REAKTIONEN[int(nr)] if nr.isdigit() and int(nr) < len(REAKTIONEN) else "")
        self.mitteilung(c, mid, kennung)

    def kommentare(self, c, mid, kennung):
        m, k = self.post.mitteilung(kennung), self.post.kommentare(kennung)
        self.zeigen(c, "💬 <b>Kommentare zu „%s“</b>" % h(m["titel"]), "\n\n".join("*%s* · %s\n%s" % (x["von"].replace("*", ""), x["zeit_text"], x["text"]) for x in k) or "Noch keine.", mid=mid,
                    knoepfe=[[("✍️ Kommentieren", "s:mk:" + kennung)] * m["kommentieren"], [("◀ Zurück", "s:ma:" + kennung), self.HEIM]])

    def kommentar(self, c, mid, kennung):
        m = self.post.mitteilung(kennung)
        self._fragen(c, "kommentar", kennung, "Euer Kommentar zu „%s“. %s" % (m["titel"], "Ihn sehen nur die Lehrkraft und ihr." if m["nur_kind"] else "Ihn sehen alle Familien der Klasse."), "Kommentar schreiben")

    # ------------------------------------------------------------ Gespräche
    def gespraeche(self, c, mid=None, seite="0"):
        alle, ab = self.post.gespraeche(), (int(seite) if str(seite).isdigit() else 0) * SEITE
        teil = alle[ab:ab + SEITE]

        def bild(g):
            return "🔵" if g["neu"] else "📣" if g["kanal"] else "👥" if g["art"] != "dm" else "👤"
        zeilen = ["%s <b>%s</b>%s%s" % (bild(g), h(g["name"]), " (%d neu)" % g["neu"] if g["neu"] else "", "\n    <i>%s</i>" % g["zeit_text"] if g["zeit_text"] else "") for g in teil]
        self.zeigen(c, "💬 <b>Gespräche</b>\n\n" + ("\n".join(zeilen) or "Noch keine Gespräche."), mid=mid, knoepfe=[[("%s %s" % (bild(g), g["name"]), "s:na:%s:%s" % (g["art"], g["id"]))] for g in teil]
                    + [[("◀", "s:n:%d" % (ab // SEITE - 1))] * bool(ab) + [("Weitere ▶", "s:n:%d" % (ab // SEITE + 1))] * (ab + SEITE < len(alle)), [("✍️ Neue Nachricht", "s:nk"), self.HEIM]])

    def gespraech(self, c, mid, art, kennung):
        g = self.post.gespraech(art, kennung, lesen=True)
        zeilen = []
        for n in g["nachrichten"]:
            zeilen.append("%s*%s* · %s\n%s%s" % ("🔵 " if n["neu"] else "", "Ihr" if n["ich"] else n["von"].replace("*", ""), n["zeit_text"], n["text"], "\n📎 " + ", ".join(a["name"] for a in n["anhaenge"]) + " (in der Klassenkiste öffnen)" if n["anhaenge"] else ""))
        self.zeigen(c, "💬 <b>%s</b>%s" % (h(g["name"]), " · %d Leute" % g["mitleser"] if g["mitleser"] else ""), "\n\n".join(zeilen) or "Noch keine Nachrichten.", mid=mid,
                    knoepfe=[[("✍️ Antworten" if zeilen else "✍️ Schreiben", "s:nw:%s:%s" % (art, kennung))] * g["schreiben"], [("🔄 Neu laden", "s:na:%s:%s" % (art, kennung)), ("💬 Alle", "s:n")], [self.HEIM]])

    def antworten(self, c, mid, art, kennung):
        g = self.post.gespraech(art, kennung)
        if not g["schreiben"]:
            raise ValueError("Hier könnt ihr nur mitlesen.")
        self._fragen(c, "nachricht", (art, kennung), "Eure Nachricht an %s%s. Ihr seht sie noch einmal, bevor sie rausgeht." % (g["name"], " (%d Leute lesen mit)" % g["mitleser"] if g["mitleser"] else ""), "Nachricht an " + g["name"])

    def kontakte(self, c, mid=None, seite="0"):
        alle, ab = self.post.kontakte(), (int(seite) if str(seite).isdigit() else 0) * SEITE
        self.zeigen(c, "✍️ <b>Wem wollt ihr schreiben?</b>" + ("" if alle else "\n\nGerade ist niemand erreichbar."), mid=mid, knoepfe=[[("%s %s" % ("👩‍🏫" if k["lehrkraft"] else "👤", k["name"]), "s:nw:dm:" + k["id"])] for k in alle[ab:ab + SEITE]]
                    + [[("◀", "s:nk:%d" % (ab // SEITE - 1))] * bool(ab) + [("Weitere ▶", "s:nk:%d" % (ab // SEITE + 1))] * (ab + SEITE < len(alle)), [self.HEIM]])

    # ------------------------------------------------------------ Elternbriefe
    def briefe(self, c, mid=None, rest=""):
        alle = self.post.briefe()[:12]
        zeilen = ["%s <b>%s</b>\n    <i>%s%s</i>" % ("🔵" if b["offen"] else "✅" if all(k["beantwortet"] for k in b["kinder"]) else "▫️", h(b["titel"]), h(b["von"]),
                                                 "" if not b["offen"] else " · Antwort bis %s" % b["frist_text"] if b["frist_text"] else " · wartet auf euch") for b in alle]
        self.zeigen(c, "📄 <b>Elternbriefe</b>\n\n" + ("\n".join(zeilen) or "Keine Elternbriefe."), mid=mid, knoepfe=[[(("🔵 " if b["offen"] else "📄 ") + b["titel"], "s:ba:" + b["id"])] for b in alle] + [[self.HEIM]])

    def brief(self, c, mid, kennung, oben=""):
        b, knoepfe, fuss = self.post.brief(kennung), [], []
        if b["frage"]:
            fuss.append("❓ <b>%s</b>" % h(b["frage"]))
        for nr, k in enumerate(b["kinder"][:4]):
            wer = k["name"] if len(b["kinder"]) > 1 else ""
            if k["beantwortet"]:
                fuss.append("✅ %s: %s" % (h(k["name"]), h(k["antwort"]) or "zur Kenntnis genommen"))
            if b["vorbei"]:
                continue
            if b["frage"]:
                knoepfe += [[("%s%s%s" % ("✅ " if a == k["antwort"] else "", wer + ": " if wer else "", a), "s:bj:%s:%d:%d:%s" % (b["id"], nr, n, marke(k["id"] + a)))] for n, a in enumerate(b["antworten"])]
            elif not k["beantwortet"]:
                knoepfe.append([("✅ Gelesen%s" % (" für " + wer if wer else ""), "s:bj:%s:%d:x:%s" % (b["id"], nr, marke(k["id"])))])
        if b["frist_text"]:
            fuss.append("Die Frist ist vorbei." if b["vorbei"] else "⏳ Antwort bis %s%s" % (b["frist_text"], ", bis dahin könnt ihr sie ändern" if b["frage"] else ""))
        self.zeigen(c, "%s📄 <b>%s</b>\n%s · %s" % (oben + "\n\n" if oben else "", h(b["titel"]), h(b["von"]), b["zeit_text"]), b["text"], "\n".join(fuss), mid=mid,
                    knoepfe=knoepfe + [[("📎 " + b["anhang"], "s:d:b:" + b["id"])] if b["anhang"] else [], [("📄 Alle", "s:b"), self.HEIM]])

    def brief_antwort(self, c, mid, kennung, kind_nr, nr, erwartet):
        kind, antwort = self.post.brief_antworten(kennung, int(kind_nr) if kind_nr.isdigit() else None, int(nr) if nr.isdigit() else None, erwartet)
        b = self.post.brief(kennung)
        self._andere(c, "📄 %s hat den Elternbrief „%s“ für %s beantwortet%s." % (c["name"], b["titel"], kind, ": " + antwort if antwort else ""))
        self.brief(c, mid, kennung, "Angekommen ✔")

    # ------------------------------------------------------------ Anhänge
    def anhang(self, c, mid, art, kennung, nr="0"):
        roh, typ, name = self.post.anhang({"b": "brief", "m": "mitteilung", "a": "aufgabe"}.get(art), kennung, int(nr) if nr.isdigit() else -1)
        name = re.sub(r'[\r\n"\\/]', "_", name)
        try:
            if typ in ("image/jpeg", "image/png") and len(roh) < 9 * 1024 * 1024:
                try:
                    return self.t._hochladen("sendPhoto", "photo", c["id"], roh, name, typ, "📎 " + name)
                except (OSError, ValueError):
                    pass                                          # sehr große oder schmale Bilder nimmt Telegram nur als Datei
            self.t._hochladen("sendDocument", "document", c["id"], roh, name, typ, "📎 " + name)
        except (OSError, ValueError) as fehler:
            log.warning("Anhang: %s", self.t._ohne_token(fehler))
            raise ValueError("Den Anhang hat Telegram nicht angenommen. Bitte öffnet ihn in der Klassenkiste.") from None

    # ------------------------------------------------------------ Krankmeldung
    def krank(self, c, mid=None, rest=""):
        p = self.post
        kinder = [k for k in p.kinder() if k["krank_geht"]]
        if not kinder:
            raise ValueError("Die Krankmeldung ist in der Klasse eures Kindes ausgeschaltet. Bitte sagt der Lehrkraft direkt Bescheid.")
        spanne = zeitraum_lesen(rest, p.heute()) if (rest or "").strip() else None
        laufend = [a for a in p.krankmeldungen() if a["laeuft"]]
        if len(kinder) == 1 and not laufend:
            return self._krank_gruende(c, mid, kinder[0], *spanne) if spanne else self.krank_tage(c, mid, kinder[0]["id"])
        zeilen = ["🤒 %s: %s, %s%s" % (h(a["kind"]), a["zeitraum"], h(a["grund"]), " · ✔ bestätigt" if a["bestaetigt"] else " · noch nicht bestätigt") for a in laufend]
        ziel = ("s:kg:%s:%s-%s" % ("%s", *(t.strftime("%Y%m%d") for t in spanne))) if spanne else "s:kk:%s"
        self.zeigen(c, "🤒 <b>Krankmeldung</b>\n\n" + "\n".join(zeilen + ["", "Wen wollt ihr abmelden?"] if zeilen else ["Wen wollt ihr abmelden?"]), mid=mid,
                    knoepfe=[[("👧 " + k["name"], ziel % k["id"])] for k in kinder] + [[("↩️ Zurücknehmen: %s %s" % (a["kind"], a["zeitraum"]), "s:kw:" + a["id"])] for a in laufend] + [[self.HEIM]])

    def krank_tage(self, c, mid, kind_id):
        p = self.post
        kind, jetzt = p.kind(kind_id), p.heute()
        heute = jetzt if jetzt.weekday() < 5 else p.naechster(jetzt, 1)      # am Wochenende ist der erste Tag der Montag
        morgen = p.naechster(heute, 1)

        def wort(tag):
            return schule.tag_text(tag, jetzt)

        def knopf(text, von, bis):
            return (text, "s:kg:%s:%s-%s" % (kind["id"], von.strftime("%Y%m%d"), bis.strftime("%Y%m%d")))
        freitag = heute + timedelta(days=(4 - heute.weekday()) % 7)
        self.zeigen(c, "🤒 <b>%s krankmelden</b>\n\nFür welche Tage?" % h(kind["name"]), mid=mid, knoepfe=[
            [knopf(wort(heute).capitalize(), heute, heute), knopf(wort(morgen).capitalize(), morgen, morgen)],
            [knopf("%s bis %s" % (wort(heute).capitalize(), wort(morgen)), heute, morgen)] + ([knopf("Bis Freitag", heute, freitag)] if (freitag - heute).days > 1 else []),
            [("📅 Andere Tage", "s:ke:" + kind["id"])], [self.HEIM]])

    def krank_andere(self, c, mid, kind_id):
        kind = self.post.kind(kind_id)
        self._fragen(c, "krank", kind_id, "Für welche Tage ist %s krank? Zum Beispiel: morgen bis freitag, oder 12.1. bis 14.1." % kind["name"], "12.1. bis 14.1.")

    def _krank_gruende(self, c, mid, kind, von, bis):
        self.post.krank_pruefen(kind["id"], von, bis, "krankheit")
        tage = "%s-%s" % (von.strftime("%Y%m%d"), bis.strftime("%Y%m%d"))
        self.zeigen(c, "🤒 <b>%s</b> · %s\n\nWarum?" % (h(kind["name"]), zeitraum(von, bis)), mid=mid,
                    knoepfe=[[(text, "s:kg:%s:%s:%s" % (kind["id"], tage, art[0]))] for art, text in GRUENDE.items()] + [[("◀ Zurück", "s:kk:" + kind["id"]), self.HEIM]])

    def krank_grund(self, c, mid, kind_id, tage, grund=""):
        try:
            von, bis = (datetime.strptime(t, "%Y%m%d").date() for t in tage.split("-"))
        except ValueError:
            raise ValueError("Dieser Knopf ist veraltet.") from None
        p = self.post
        if not grund:
            return self._krank_gruende(c, mid, p.kind(kind_id), von, bis)
        grund = next((g for g in GRUENDE if g[0] == grund), "sonstiges")
        kind = p.krank_pruefen(kind_id, von, bis, grund)
        self._entwurf_zeigen(c, self._entwurf(c, "krank", kind=kind_id, name=kind["name"], von=von, bis=bis, grund=grund, notiz="", kann_sekretariat=kind["sekretariat"], sekretariat=False), mid)

    def krank_zurueck(self, c, mid, kennung, sicher=""):
        if not sicher:
            a = next((a for a in self.post.krankmeldungen() if a["id"] == kennung), None)
            if not a:
                raise ValueError("Diese Krankmeldung gibt es nicht mehr.")
            return self.zeigen(c, "↩️ Krankmeldung für <b>%s</b> (%s) wirklich zurücknehmen? Die Lehrkraft bekommt Bescheid." % (h(a["kind"]), a["zeitraum"]), mid=mid,
                               knoepfe=[[("↩️ Ja, zurücknehmen", "s:kw:%s:j" % kennung)], [("Nein", "s:k")]])
        a = self.post.krank_zurueck(kennung)
        self._andere(c, "🤒 %s hat die Krankmeldung für %s (%s) zurückgenommen." % (c["name"], a["kind"], a["zeitraum"]))
        self.zeigen(c, "↩️ Zurückgenommen: %s, %s." % (h(a["kind"]), a["zeitraum"]), mid=mid, knoepfe=[[self.HEIM]])

    # ------------------------------------------------------------ Elternsprechtag
    def sprechtage(self, c, mid=None, rest=""):
        alle = self.post.sprechtage()[:20]
        zeilen = ["%s <b>%s</b> · %s\n    <i>%s</i>" % ("✅" if s["meiner"] else "▫️", h(s["lehrkraft"]), s["tag_text"], "Euer Termin: %s Uhr%s" % (s["meiner"]["um"], ", " + h(s["ort"]) if s["ort"] else "") if s["meiner"] else
                                                       "%d Zeiten frei" % len(s["zeiten"]) if s["zeiten"] else "alles vergeben") for s in alle]
        self.zeigen(c, "👩‍🏫 <b>Elternsprechtag</b>\n\n" + ("\n".join(zeilen) or "Gerade ist kein Sprechtag geplant."), mid=mid,
                    knoepfe=[[("%s %s, %s" % ("✅" if s["meiner"] else "🕐", s["lehrkraft"], s["tag_text"]), "s:gl:" + self._tag_marke(s))] for s in alle] + [[self.HEIM]])

    @staticmethod
    def _tag_marke(s):
        return "%s:%s" % (s["id"], marke(s["lehrkraft"]))

    def sprechtag(self, c, mid, kennung, wer, seite="0"):
        s = next((s for s in self.post.sprechtage() if s["id"] == kennung and marke(s["lehrkraft"]) == wer), None)
        if not s:
            raise ValueError("Diesen Sprechtag gibt es nicht mehr.")
        ab = (int(seite) if seite.isdigit() else 0) * 24
        zeiten = s["zeiten"][ab:ab + 24]
        reihen = [] if s["meiner"] else [[(z["um"], "s:gb:" + z["id"]) for z in zeiten[n:n + 4]] for n in range(0, len(zeiten), 4)]
        weiter = [] if s["meiner"] else [("◀ Früher", "s:gl:%s:%d" % (self._tag_marke(s), ab // 24 - 1))] * bool(ab) + [("Später ▶", "s:gl:%s:%d" % (self._tag_marke(s), ab // 24 + 1))] * (ab + 24 < len(s["zeiten"]))
        kopf = "👩‍🏫 <b>%s</b>\n%s · %s%s" % (h(s["titel"]), h(s["lehrkraft"]), schule.datum_text(schule._datum(s["tag"])), " · " + h(s["ort"]) if s["ort"] else "")
        self.zeigen(c, kopf, s["hinweis"], "✅ Euer Termin: <b>%s Uhr</b>" % s["meiner"]["um"] if s["meiner"] else "Welche Zeit passt euch?" if s["zeiten"] else "Es ist leider nichts mehr frei.", mid=mid,
                    knoepfe=reihen + [weiter, [("✖ Termin absagen", "s:gx:" + s["meiner"]["id"])] if s["meiner"] else [], [("◀ Alle", "s:g"), self.HEIM]])

    def buchen(self, c, mid, kennung, kind_nr=""):
        s, z = self.post.zeit_finden(kennung)
        if not s["kinder"]:
            raise ValueError("Für diesen Sprechtag könnt ihr nicht buchen.")
        if not kind_nr and len(s["kinder"]) > 1:
            return self.zeigen(c, "👩‍🏫 %s, %s Uhr\n\nUm wen geht es?" % (h(s["lehrkraft"]), z["um"]), mid=mid, knoepfe=[[("👧 " + k["name"], "s:gb:%s:%d" % (kennung, n))] for n, k in enumerate(s["kinder"])] + [[self.HEIM]])
        nr = int(kind_nr or 0)
        self._entwurf_zeigen(c, self._entwurf(c, "termin", zeit=kennung, kind_nr=nr, text="%s bei %s, %s um %s Uhr" % (s["kinder"][nr]["name"], s["lehrkraft"], schule.datum_text(schule._datum(s["tag"])), z["um"])), mid)

    def absagen(self, c, mid, kennung, sicher=""):
        if not sicher:
            return self.zeigen(c, "✖ Euren Termin beim Sprechtag wirklich absagen? Die Zeit wird dann für andere frei.", mid=mid, knoepfe=[[("✖ Ja, absagen", "s:gx:%s:j" % kennung)], [("Nein", "s:g")]])
        s = self.post.absagen(kennung)
        self._andere(c, "👩‍🏫 %s hat den Termin bei %s (%s) abgesagt." % (c["name"], s["lehrkraft"], s["tag_text"]))
        self.zeigen(c, "✖ Abgesagt: %s, %s." % (h(s["lehrkraft"]), s["tag_text"]), mid=mid, knoepfe=[[("👩‍🏫 Sprechtag", "s:g"), self.HEIM]])

    # ------------------------------------------------------------ Texte und Entwürfe
    def _text_da(self, c, w, text):
        art, ziel, p = w["art"], w["ziel"], self.post
        if art == "notiz":
            kind, x = p.aufgabe_haken(ziel, True, text)
            return self._aufgabe_zeigen(c, None, kind, x, oben="Bestätigt ✔")
        if art == "krank":
            return self._krank_gruende(c, None, p.kind(ziel), *zeitraum_lesen(text, p.heute()))
        if art == "krank_notiz":
            e = self._entwurf_holen(c, ziel)
            if len(text) > 1000:
                raise ValueError("Die Notiz ist zu lang (höchstens 1000 Zeichen).")
            e["notiz"] = text
            return self._entwurf_zeigen(c, ziel)
        if art == "nachricht":
            text = p._text(text, TEXT_MAX)
            g = p.gespraech(*ziel)
            return self._entwurf_zeigen(c, self._entwurf(c, "nachricht", ziel=ziel, text=text, an=g["name"], leute=g["mitleser"]))
        if art == "kommentar":
            m = p.mitteilung(ziel)
            return self._entwurf_zeigen(c, self._entwurf(c, "kommentar", ziel=ziel, text=text, an=m["titel"], leute=0 if m["nur_kind"] else 1))
        raise ValueError("Das passt gerade nicht.")

    def _entwurf(self, c, art, **daten):
        with self._sperre:
            jetzt = self.hub.monoton()
            self._entwuerfe = {k: e for k, e in self._entwuerfe.items() if e["gueltig"] > jetzt}
            nr = secrets.token_hex(4)
            self._entwuerfe[nr] = dict(daten, art=art, chat=c["id"], gueltig=jetzt + ENTWURF_S)
        return nr

    def _entwurf_holen(self, c, nr, weg=False):
        with self._sperre:
            e = self._entwuerfe.get(nr)
            if not e or e["chat"] != c["id"] or e["gueltig"] <= self.hub.monoton():
                raise ValueError("Diesen Entwurf gibt es nicht mehr. Er ist schon verschickt, verworfen oder zu alt.")
            if weg:
                self._entwuerfe.pop(nr)
            return e

    def _entwurf_zeigen(self, c, nr, mid=None):
        e = self._entwurf_holen(c, nr)
        als = "\n<i>Gesendet wird als %s.</i>" % h(self.hub.klassenkiste.konto()["name"] or "euer Eltern-Konto")
        text, mehr, los = "", [], "✅ Senden"
        if e["art"] == "krank":
            kopf, los = "🤒 <b>Krankmeldung – stimmt das so?</b>\n\n👧 %s\n📅 %s\n%s" % (h(e["name"]), zeitraum(e["von"], e["bis"]), GRUENDE[e["grund"]]), "✅ Abschicken"
            if e["notiz"]:
                kopf += "\n📝 " + h(e["notiz"])
            mehr = [[("📝 Notiz ändern" if e["notiz"] else "📝 Notiz dazu", "s:xn:" + nr)]]
            if e["kann_sekretariat"]:
                mehr.append([("%s Kopie ans Sekretariat" % ("☑️" if e["sekretariat"] else "⬜"), "s:xs:" + nr)])
        elif e["art"] == "termin":
            kopf, los = "👩‍🏫 <b>Diesen Termin buchen?</b>\n\n" + h(e["text"]), "✅ Buchen"
        else:
            wohin = "Kommentar zu „%s“" % e["an"] if e["art"] == "kommentar" else "An " + e["an"]
            kopf, text = "✉️ <b>So geht es raus</b>\n%s" % h(wohin), e["text"]
            if e["leute"]:
                als = "\n👥 %s%s" % ("Alle Familien der Klasse können es lesen." if e["art"] == "kommentar" else "%d Leute lesen mit." % e["leute"], als)
        self.zeigen(c, kopf, text, als.strip(), knoepfe=[[(los, "s:x:" + nr), ("✖ Verwerfen", "s:xa:" + nr)]] + mehr, mid=mid)

    def entwurf_notiz(self, c, mid, nr):
        e = self._entwurf_holen(c, nr)
        self._fragen(c, "krank_notiz", nr, "Eure Notiz zur Krankmeldung von %s. Nur die Lehrkraft liest sie." % e.get("name", ""), "Zum Beispiel: Fieber seit gestern")

    def entwurf_sekretariat(self, c, mid, nr):
        e = self._entwurf_holen(c, nr)
        e["sekretariat"] = not e.get("sekretariat")
        self._entwurf_zeigen(c, nr, mid)

    def verwerfen(self, c, mid, nr):
        self._entwurf_holen(c, nr, weg=True)
        self.zeigen(c, "✖ Verworfen. Es wurde nichts verschickt.", mid=mid, knoepfe=[[self.HEIM]])

    def abschicken(self, c, mid, nr):
        e, p = self._entwurf_holen(c, nr, weg=True), self.post        # erst weg, dann senden: zweimal tippen sendet nicht zweimal
        try:
            if e["art"] == "nachricht":
                p.schreiben(*e["ziel"], e["text"])
                self._andere(c, "💬 %s hat in der Klassenkiste an %s geschrieben." % (c["name"], e["an"]))
                fertig, mehr = "✅ <b>Gesendet</b> an %s" % h(e["an"]), [("💬 Gespräch", "s:na:%s:%s" % e["ziel"])]
            elif e["art"] == "kommentar":
                p.kommentieren(e["ziel"], e["text"])
                fertig, mehr = "✅ <b>Kommentar steht da.</b>", [("📢 Mitteilung", "s:ma:" + e["ziel"])]
            elif e["art"] == "krank":
                p.krank_melden(e["kind"], e["von"], e["bis"], e["grund"], e["notiz"], e["sekretariat"])
                self._andere(c, "🤒 %s hat %s krankgemeldet (%s)." % (c["name"], e["name"], zeitraum(e["von"], e["bis"])))
                fertig, mehr = "✅ <b>%s ist krankgemeldet</b> (%s).\nWenn die Lehrkraft es bestätigt, bekommt ihr Bescheid. Gute Besserung! 🍀" % (h(e["name"]), zeitraum(e["von"], e["bis"])), [("🤒 Krankmeldungen", "s:k")]
            else:
                p.buchen(e["zeit"], e["kind_nr"])
                self._andere(c, "👩‍🏫 %s hat einen Termin beim Sprechtag gebucht: %s." % (c["name"], e["text"]))
                fertig, mehr = "✅ <b>Gebucht:</b> " + h(e["text"]), [("👩‍🏫 Sprechtag", "s:g")]
        except ValueError as fehler:
            text = e.get("text") if e["art"] in ("nachricht", "kommentar") else ""
            return self.zeigen(c, "⚠️ <b>Nicht verschickt.</b> %s" % h(fehler) if "unklar" not in str(fehler) else "⚠️ " + h(fehler), text, mid=mid, knoepfe=[[self.HEIM]])
        self.zeigen(c, fertig, e["text"] if e["art"] in ("nachricht", "kommentar") else "", mid=mid, knoepfe=[mehr, [self.HEIM]])

    def _andere(self, c, text):
        """Der andere Elternteil erfährt, was erledigt ist - ohne den Inhalt."""
        self.t.melde_eltern("schule", text, ausser=c["id"])
