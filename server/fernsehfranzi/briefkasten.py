"""FernsehFranzi 9 (P18) - Postfach: E-Mail, Telegram, Familie und Umfragen einer Person an einer Stelle, am Fernseher und bei den Eltern.

Hier liegt fast nichts selbst: E-Mails stehen in ``post.json`` (nur erstes Profil), Telegram-Gespräche in ``telegram-verlauf.json``,
Nachrichten und Umfragen der Eltern im Nachrichten-Eingang (``eingang.json``). ``Briefkasten`` legt sie zu Unterhaltungen zusammen.
Eigene Datei je Person ist ``postfach.json``:

    {"schema": 1, "entwuerfe": [{"id": "e…", "an": {"art": "mail", "id": "k…"}, "betreff": "", "text": "", "bilder": ["e…-0.png"], …}],
     "familie": [{"id": "f…", "faden": "0", "text": "…", "zeit": "…", "gelesen": null}]}

``familie`` sind die Antworten der Person an die Eltern. Bilder der Entwürfe liegen daneben in ``postfach/``.

Freigabe und Einsicht (``regeln``): Jede E-Mail wartet auf die Eltern, und sie dürfen alles lesen. Nur bei „jugend“ und „erwachsen“ können
Eltern das lockern. Was die Eltern sehen, steht an jeder Unterhaltung am Fernseher (``einsicht``) - und genau das liefert auch
``fuer_eltern``: Verborgenes verlässt den Server nicht.
"""
import hashlib
import json
import logging
import os
import re
import secrets
import threading

from . import daten, post, rechte
from .profile import STAMM_ID

log = logging.getLogger("fernsehfranzi.briefkasten")

DATEI = "postfach.json"
ORDNER = "postfach"
SCHEMA = 1
ENTWUERFE_MAX = 20
FAMILIE_MAX = 200
ENTWURF_TEXT_MAX = 2000                      # etwas mehr, als sich senden lässt: Getipptes geht nie verloren
ANTWORT_MAX = 500                            # Antwort an die Eltern
FREIGABE = ("jede", "neue")                  # jede Mail wartet / nur Mails an neue Adressen
EINSICHT = ("alles", "absender")             # Eltern lesen alles / sehen nur, mit wem
LOCKER = frozenset(("jugend", "erwachsen"))
BILD = re.compile(r"e[0-9a-f]{10}-\d{1,2}\.(jpg|png|gif|webp)\Z")
FERTIG = ("👍 Okay!", "❤️ Hab dich lieb!", "🏃 Ich komme!", "⏳ Noch 5 Minuten bitte!", "🙋 Komm bitte mal her!", "🎉 Toll!")
STAND = {"wartet": "Wartet auf Mama oder Papa", "sendet": "Geht gerade raus", "gesendet": "Gesendet", "abgelehnt": "Nicht gesendet",
         "fehler": "Kam noch nicht raus. Mama oder Papa schauen nach."}


def einstellungen(wert):
    w = wert if isinstance(wert, dict) else {}
    return {"freigabe": w.get("freigabe") if w.get("freigabe") in FREIGABE else "jede",
            "einsicht": w.get("einsicht") if w.get("einsicht") in EINSICHT else "alles"}


def _kurz(text, laenge=110):
    text = " ".join(str(text or "").split())
    return text if len(text) <= laenge else text[:laenge - 1].rstrip() + "…"


class Briefkasten:
    def __init__(self, hub):
        self.hub = hub
        self._offen = {}                     # Pfad -> Inhalt von postfach.json
        self._post_merk = (None, None)       # (Stand der Dateien, Zahlen) - der Status fragt alle zwei Sekunden
        self._sendet = set()                 # Entwürfe, die gerade abgeschickt werden (Doppeltipp)
        self._sperre = threading.Lock()

    # ------------------------------------------------------------ Person
    def _pid(self, pid=None):
        return self.hub.postfaecher.pruefe_id(pid) if pid else self.hub.profile.ablage.aktiv_id

    def _ordner(self, pid):
        ab = self.hub.profile.ablage
        return ab.person_ordner() if pid == ab.aktiv_id else ab.ordner_von(pid)

    def _stufe(self, pid):
        return (self.hub.profile.ablage.finde(pid) or {}).get("stufe") or "klein"

    def _darf(self, aktion, pid):
        p = self.hub.profile.recht() if pid == self.hub.profile.ablage.aktiv_id else {"stufe": self._stufe(pid), "postfach": pid == STAMM_ID, "zu": ""}
        return rechte.pruefe(p, aktion).erlaubt

    def regeln(self, pid=None):
        """Was zwischen Eltern und Kind gilt. Unter „jugend“ immer das Strengste, egal was gespeichert ist."""
        pid = self._pid(pid)
        ab = self.hub.profile.ablage
        roh = self.hub.einstellungen if pid == ab.aktiv_id else ab.person(pid)
        locker = self._stufe(pid) in LOCKER
        return dict(einstellungen(roh.get("nachrichten") if locker else None), waehlbar=locker)

    def regeln_setzen(self, pid, freigabe, einsicht):
        """Eltern: neue Vereinbarung. Das Kind bekommt sie gesagt - nichts ändert sich heimlich."""
        pid = self._pid(pid)
        if freigabe not in FREIGABE or einsicht not in EINSICHT:
            raise ValueError("Diese Auswahl gibt es nicht.")
        if self._stufe(pid) not in LOCKER:
            raise ValueError("Das lässt sich ab der Stufe „Jugend“ einstellen.")
        alt = self.regeln(pid)
        if (alt["freigabe"], alt["einsicht"]) == (freigabe, einsicht):
            return alt
        with self.hub.lock:
            self.hub.profile._person_setzen(pid, {"nachrichten": {"freigabe": freigabe, "einsicht": einsicht}})
        self.hub.postfaecher.zustellen("Neu bei deiner Post: %s %s" % (
            "Jede E-Mail wartet auf Mama oder Papa." if freigabe == "jede" else "Nur E-Mails an neue Adressen warten auf Mama oder Papa.",
            "Sie können deine E-Mails lesen." if einsicht == "alles" else "Sie sehen, mit wem du schreibst, aber nicht was."),
            "system", "Post", profil=pid, wie="kurz", ziel="spiel-nachrichten", symbol="🤝")
        return self.regeln(pid)

    # ------------------------------------------------------------ postfach.json
    def _fach(self, pid):
        pfad = os.path.join(self._ordner(pid), DATEI)
        with self.hub.lock:
            if pfad not in self._offen:
                d = daten.lies_json(pfad)
                gut = isinstance(d, dict) and all(
                    isinstance(d.get(k), list) and all(isinstance(e, dict) and isinstance(e.get("id"), str) for e in d[k])
                    for k in ("entwuerfe", "familie"))
                if d is not None and not gut:
                    log.error("%s ist beschädigt und wird zur Seite gelegt.", pfad)
                    os.replace(pfad, pfad + ".kaputt")
                self._offen[pfad] = d if gut else {"schema": SCHEMA, "entwuerfe": [], "familie": []}
            return self._offen[pfad]

    def _speichern(self, pid):
        pfad = os.path.join(self._ordner(pid), DATEI)
        try:
            daten.schreibe_json(pfad, self._offen[pfad])
        except OSError as fehler:
            log.error("postfach.json nicht gespeichert: %s", fehler)
            raise ValueError("Das ließ sich nicht speichern. Vielleicht ist die Speicherkarte voll. Sag Mama oder Papa Bescheid.") from None

    def vergessen(self, pid):
        self._offen.pop(os.path.join(self.hub.profile.ablage.ordner_von(pid), DATEI), None)

    # ------------------------------------------------------------ Zähler
    def _post_zahlen(self):
        """Neue Mails und offene Freigaben im ersten Profil. Gelesen wird die Datei nur, wenn sie sich geändert hat."""
        def stand(name):
            try:
                s = os.stat(os.path.join(self.hub.ordner, name))
                return s.st_mtime_ns, s.st_size
            except OSError:
                return None
        jetzt = (stand(post.DATEI), stand(post.KONTO))
        if self._post_merk[0] != jetzt:
            d = post.lade(self.hub.ordner)
            namen = {k["id"] for k in d["kontakte"]}
            self._post_merk = (jetzt, {
                "aktiv": self.hub.post_aktiv(),
                "neu": sum(1 for n in d["nachrichten"] if n["status"] == "neu" and n.get("kontakt") in namen),
                "freigaben": sum(1 for n in d["nachrichten"] if n["status"] in ("wartet", "fehler")),
                "unbekannt": sum(1 for n in d["nachrichten"] if n["status"] == "unbekannt")})
        return self._post_merk[1]

    def _mail_an(self, pid):
        return pid == STAMM_ID and self._post_zahlen()["aktiv"]

    def _eltern_chats(self, pid):
        """Telegram-Chats der Eltern und die ungelesenen Meldungen dazu: Eine Nachricht liegt in beiden, zählt aber einmal."""
        neu = {}
        for e in self.hub.postfaecher.von(pid).eintraege:
            if e["art"] == "eltern" and e.get("chat") and not e["gelesen"]:
                neu[e["chat"]] = neu.get(e["chat"], 0) + 1
        return neu

    def _tg_ungelesen(self, c, neu):
        n = self.hub.telegram.ungelesen(c["id"])
        return min(n, neu.get(c["id"], 0)) if c["eltern"] else n

    def ungelesen(self, pid=None):
        """Zahl der ungelesenen Nachrichten (nicht Benachrichtigungen) der Person."""
        pid, tg = self._pid(pid), self.hub.telegram
        with tg.fuer(pid):
            kontakte, gesperrt, neu = tg.kontakte(), tg.gesperrte_chats(), self._eltern_chats(pid)
            summe = sum(self._tg_ungelesen(c, neu) for c in kontakte if c["id"] not in gesperrt)
        chats = {c["id"] for c in kontakte}
        summe += sum(1 for e in self.hub.postfaecher.von(pid).eintraege if not e["gelesen"] and (
            e["art"] == "umfrage" or (e["art"] == "eltern" and e.get("chat") not in chats)))
        return summe + (self._post_zahlen()["neu"] if self._mail_an(pid) and self._darf("post_lesen", pid) else 0)

    def offen_fuer_eltern(self):
        """Was auf die Eltern wartet: Freigaben, zurückgehaltene Mails und ungelesene Antworten der Kinder."""
        z = self._post_zahlen()
        antworten = {pid: sum(1 for f in self._fach(pid)["familie"] if not f.get("gelesen")) for pid in self.hub.postfaecher.ids()}
        return {"freigaben": z["freigaben"], "unbekannt": z["unbekannt"], "antworten": sum(antworten.values()), "je_person": antworten}

    # ------------------------------------------------------------ Unterhaltungen
    @staticmethod
    def _faden(kennung, art, name, symbol, betreff, nachrichten, **mehr):
        nachrichten.sort(key=lambda n: n["zeit"])
        letzte = nachrichten[-1] if nachrichten else None
        raus = next((n for n in reversed(nachrichten) if n["richtung"] == "raus"), None)
        return dict({"id": kennung, "art": art, "name": name, "symbol": symbol, "betreff": betreff or "",
                     "vorschau": _kurz(letzte["text"]) or ("🖼️ Bild" if letzte and (letzte.get("bilder") or letzte.get("medium")) else "") if letzte else "",
                     "zeit": letzte["zeit"] if letzte else "", "ungelesen": 0, "darf_antworten": False, "wartet": False, "anzahl": len(nachrichten),
                     "raus": {"zeit": raus["zeit"], "text": _kurz(raus["text"]) or ("" if raus.get("verborgen") else "🖼️ Bild"), "stand": raus.get("stand", "gesendet")} if raus else None,
                     "nachrichten": nachrichten}, **mehr)

    def _mails(self, pid, eltern=False):
        if pid != STAMM_ID or not (eltern or (self._mail_an(pid) and self._darf("post_lesen", pid))):
            return []
        d = post.lade(self.hub.ordner)
        namen = {k["id"]: k for k in d["kontakte"]}
        sichtbar = [n for n in d["nachrichten"] if n["richtung"] == "raus" or (n["status"] != "unbekannt" and n.get("kontakt") in namen)
                    or eltern]
        schreiben, aus = self._mail_an(pid) and self._darf("post_schreiben", pid), []
        regeln = self.regeln(pid)
        for f in post.faeden(sichtbar):
            k = namen.get(f[-1].get("kontakt"))
            liste = []
            for n in f:
                text = n["text"] if n["richtung"] == "raus" or eltern else post.ohne_zitat(n["text"])
                e = {"id": n["id"], "richtung": n["richtung"], "zeit": n["zeit"], "text": text, "betreff": n.get("betreff") or "",
                     "stand": n["status"], "bilder": [a["datei"] for a in n.get("anhaenge") or []]}
                for feld in ("nicht_gespeichert", "warnung", "grund"):
                    if n.get(feld):
                        e[feld] = n[feld]
                if n["richtung"] == "raus":
                    e["standtext"] = STAND.get(n["status"], "")
                    e["neu"] = not n.get("kontakt")
                if eltern:
                    e["adresse"] = n.get("von") if n["richtung"] == "rein" else n.get("an")
                    if n.get("fehler"):
                        e["fehler"] = n["fehler"]
                    if regeln["einsicht"] != "alles" and n["status"] in ("neu", "gelesen", "gesendet", "abgelehnt"):
                        e.update(text="", betreff="", bilder=[], verborgen=True)
                        e.pop("nicht_gespeichert", None)
                liste.append(e)
            erste, letzte = f[0], f[-1]
            adresse = (k or {}).get("adresse") or (letzte.get("von") if letzte["richtung"] == "rein" else letzte.get("an")) or ""
            name = k["name"] if k else letzte.get("von_name") or letzte.get("an_name") or adresse
            betreff = next((e["betreff"] for e in liste if e["betreff"]), "")
            aus.append(self._faden("mail:" + erste["id"], "mail", name, k["symbol"] if k else "✉️", betreff, liste,
                                   adresse=adresse, kontakt=k["id"] if k else "", unbekannt=any(n["status"] == "unbekannt" for n in f),
                                   ungelesen=sum(1 for n in f if n["status"] == "neu"), darf_antworten=bool(k and schreiben),
                                   wartet=any(n["status"] in ("wartet", "sendet", "fehler") for n in f),
                                   einsicht="lesen" if regeln["einsicht"] == "alles" else "absender"))
        return aus

    def _telegramme(self, pid, eltern=False):
        tg = self.hub.telegram
        with tg.fuer(pid):
            namen = {c["id"]: c for c in tg.kontakte()}
            gruppen = {-nr: g for nr, g in enumerate(tg.einstellungen().get("gruppen") or [], 1)}
            schreiben, neu, aus = tg.aktiv() and self._darf("nachrichten_schreiben", pid), self._eltern_chats(pid), []
            for g in tg.gespraeche_fuer_tv():
                wer = [namen[m] for m in gruppen[g["id"]]["mitglieder"] if m in namen] if g.get("gruppe") else [namen[g["id"]]]
                eigene = all(c["eltern"] for c in wer)
                offen = eigene or all(c["eltern"] or c.get("mitlesen", False) for c in wer)
                liste = [dict(n, id="t%d" % i, stand="gesendet" if n.get("richtung") == "raus" else "gelesen") for i, n in enumerate(g["nachrichten"])]
                if eltern and not offen:
                    liste = [{"id": n["id"], "richtung": n["richtung"], "zeit": n["zeit"], "text": "", "stand": n["stand"], "verborgen": True} for n in liste]
                aus.append(self._faden("tg:%d" % g["id"], "telegram", g["name"], g["symbol"], "", liste, chat=g["id"], gruppe=bool(g.get("gruppe")),
                                       eltern=eigene, gesperrt=g["gesperrt"], eigene_texte=g["eigene_texte"],
                                       ungelesen=0 if g.get("gruppe") else 0 if g["gesperrt"] else self._tg_ungelesen(namen[g["id"]], neu),
                                       darf_antworten=bool(schreiben and g["darf_schreiben"]),
                                       einsicht="eltern" if eigene else "lesen" if offen else "absender"))
        return aus

    def _familie(self, pid, chats):
        """Nachrichten und Umfragen von der Eltern-Seite. ``chats``: Telegram-Chats, die schon eine eigene Unterhaltung haben."""
        faeden, umfragen = {}, []
        antworten = self._darf("familie_antworten", pid)
        for e in self.hub.postfaecher.von(pid).eintraege:
            if e["art"] == "umfrage":
                n = {"id": "u%d" % e["nr"], "richtung": "rein", "zeit": e["zeit"], "text": e["text"], "von": e["quelle"], "stand": "gelesen" if e["gelesen"] else "neu"}
                umfragen.append(self._faden("umf:%d" % e["nr"], "umfrage", e["quelle"], e.get("symbol") or "📊", e["text"], [n], nr=e["nr"],
                                            antworten=list(e["antworten"]), antwort=e["antwort"], ungelesen=0 if e["gelesen"] else 1,
                                            offen=not e["antwort"], einsicht="familie",
                                            vorschau="Deine Antwort: %s" % e["antwort"] if e["antwort"] else " · ".join(e["antworten"])))
            elif e["art"] == "eltern" and e.get("chat") not in chats:
                f = faeden.setdefault(e.get("faden") or "0", {"betreff": "", "neu": 0, "liste": []})
                f["betreff"] = f["betreff"] or e.get("betreff") or ""
                f["neu"] += 0 if e["gelesen"] else 1
                f["liste"].append({"id": "f%d" % e["nr"], "richtung": "rein", "zeit": e["zeit"], "text": e.get("lang") or e["text"], "von": re.sub(r"^Nachricht von ", "", e["quelle"] or ""),
                                   "symbol": e.get("symbol"), "medium": e.get("medium"), "stand": "gelesen" if e["gelesen"] else "neu"})
        for a in self._fach(pid)["familie"]:
            f = faeden.setdefault(a.get("faden") or "0", {"betreff": a.get("betreff") or "", "neu": 0, "liste": []})
            f["betreff"] = f["betreff"] or a.get("betreff") or ""
            f["liste"].append({"id": a["id"], "richtung": "raus", "zeit": a["zeit"], "text": a["text"], "stand": "gesendet",
                               "standtext": "Gelesen" if a.get("gelesen") else "Gesendet", "eltern_gelesen": bool(a.get("gelesen"))})
        return umfragen + [self._faden("fam:" + k, "familie", "Mama und Papa", "🏠", f["betreff"], f["liste"], ungelesen=f["neu"],
                                       neu_eltern=sum(1 for n in f["liste"] if n["richtung"] == "raus" and not n["eltern_gelesen"]),
                                       darf_antworten=antworten, einsicht="familie") for k, f in faeden.items()]

    def faeden(self, pid=None, eltern=False):
        """Alle Unterhaltungen der Person, Neuestes zuerst."""
        pid = self._pid(pid)
        with self.hub.lock:
            tele = self._telegramme(pid, eltern)
            alle = self._mails(pid, eltern) + tele + self._familie(pid, {f["chat"] for f in tele})
        alle.sort(key=lambda f: f["zeit"], reverse=True)
        return alle

    def faden(self, kennung, pid=None, eltern=False):
        """Eine Unterhaltung samt Nachrichten. Bei Mails genügt die Kennung irgendeiner Mail darin."""
        kennung = str(kennung or "")
        for f in self.faeden(pid, eltern):
            if f["id"] == kennung or (f["art"] == "mail" and kennung.startswith("mail:") and any(n["id"] == kennung[5:] for n in f["nachrichten"])):
                return f
        raise ValueError("Diese Unterhaltung gibt es nicht mehr.")

    @staticmethod
    def _liste(faeden, suche):
        """Für die Listen: ohne die Nachrichten selbst. ``suche`` findet auch in älteren Nachrichten."""
        worte = str(suche or "").lower().split()[:6]

        def passt(f):
            voll = " ".join([f["name"], f["betreff"], f["vorschau"], f.get("adresse") or ""] + [n["text"] for n in f["nachrichten"]]).lower()
            return all(w in voll for w in worte)
        # Ein Telegram-Kontakt ohne Nachricht steht bei „Neue Nachricht“, nicht in der Liste
        return [{k: v for k, v in f.items() if k != "nachrichten"} for f in faeden if f["nachrichten"] and passt(f)]

    # ------------------------------------------------------------ Fernseher
    def fuer_tv(self, suche=""):
        pid, tg = self._pid(), self.hub.telegram
        faeden = self.faeden(pid)
        t = tg.fuer_tv()
        stufe = self._stufe(pid)
        mail = self._mail_an(pid) and self._darf("post_schreiben", pid)
        return {"stufe": stufe, "name": self.hub.profile.name(pid), "suche": str(suche or "")[:60], "faeden": self._liste(faeden, suche),
                "arten": {"mail": self._mail_an(pid) and self._darf("post_lesen", pid), "telegram": bool(tg.aktiv() or any(f["art"] == "telegram" for f in faeden))},
                "darf": {"schreiben": self._darf("nachrichten_schreiben", pid), "mail": mail, "familie": self._darf("familie_antworten", pid)},
                "regeln": self.regeln(pid), "entwuerfe": self.entwuerfe(pid), "fertig": list(FERTIG), "spaeter": self.hub.familie.gezaehlt_gesperrt(),
                "telegram": {k: t[k] for k in ("aktiv", "antworten", "gesendet", "grenze", "reaktionen", "vip_bis", "sprache", "bild")},
                "empfaenger": self.empfaenger(pid), "grenzen": {"mail": post.KIND_TEXT_MAX, "telegram": 300, "familie": ANTWORT_MAX,
                                                               "betreff": post.BETREFF_MAX, "bilder": post.BILDER_KIND}}

    def empfaenger(self, pid):
        """An wen darf diese Person schreiben? Neue Mail-Adressen kommen dazu, wenn ``darf.mail`` gilt."""
        aus = [{"art": "familie", "id": "0", "name": "Mama und Papa", "symbol": "🏠", "info": "Kommt auf der Eltern-Seite an"}] \
            if self._darf("familie_antworten", pid) else []
        if self._mail_an(pid) and self._darf("post_schreiben", pid):
            aus += [{"art": "mail", "id": k["id"], "name": k["name"], "symbol": k["symbol"], "info": k["adresse"]} for k in post.lade(self.hub.ordner)["kontakte"]]
        tg = self.hub.telegram
        if tg.aktiv() and self._darf("nachrichten_schreiben", pid):
            with tg.fuer(pid):
                eigene = tg.einstellungen()["eigene_texte"]
                aus += [{"art": "telegram", "id": c["id"], "name": c["name"], "symbol": c["symbol"], "info": "Telegram",
                         "eigene_texte": bool(eigene and (c["eltern"] or c["eigene_texte"]))} for c in tg.schreibbar()]
        return aus

    def gelesen(self, kennung):
        """Die Person hat die Unterhaltung geöffnet."""
        f = self.faden(kennung)
        offen = [e for e in self.hub.postfaecher.von().eintraege if not e["gelesen"]]
        if f["art"] == "mail":
            ids = {n["id"] for n in f["nachrichten"]}
            fertig = post.gelesen_setzen(self.hub.ordner, lambda n: n["id"] in ids)
            self.hub.postfaecher.chat_gelesen({"mail:%s" % k for k in fertig})
        elif f["art"] == "telegram":
            if not f["gesperrt"]:
                self.hub.familie.meldungen_gesehen([e["nr"] for e in offen if e.get("chat") == f["chat"]])     # sagt den Eltern „gelesen“
                self.hub.telegram.gelesen_setzen(f["chat"])
        else:
            nummern = {int(n["id"][1:]) for n in f["nachrichten"] if n["richtung"] == "rein"}
            self.hub.familie.meldungen_gesehen([e["nr"] for e in offen if e["nr"] in nummern])

    # ------------------------------------------------------------ Entwürfe
    def entwuerfe(self, pid=None):
        return [dict(e) for e in sorted(self._fach(self._pid(pid))["entwuerfe"], key=lambda e: e["zeit"], reverse=True)]

    def _entwurf(self, eid, pid):
        e = next((x for x in self._fach(pid)["entwuerfe"] if x["id"] == eid), None)
        if not e:
            raise ValueError("Diesen Entwurf gibt es nicht mehr.")
        return e

    @staticmethod
    def _an(wert):
        """Wohin? Beim Zwischenspeichern darf die Adresse noch halb getippt sein."""
        w = wert if isinstance(wert, dict) else {}
        art = w.get("art")
        if art == "adresse":
            return {"art": art, "adresse": str(w.get("adresse") or "")[:260], "name": str(w.get("name") or "")[:30]}
        if art in ("mail", "familie") and isinstance(w.get("id"), str):
            return {"art": art, "id": w["id"][:40]}
        if art == "telegram" and isinstance(w.get("id"), int) and not isinstance(w.get("id"), bool):
            return {"art": art, "id": w["id"]}
        return {}

    def entwurf_speichern(self, d):
        """Neu (ohne ``id``) oder geändert. Wird beim Tippen immer wieder gerufen und schreibt nur, wenn sich etwas geändert hat."""
        pid = self._pid()
        felder = {"an": self._an(d.get("an")), "betreff": str(d.get("betreff") or "")[:200], "text": str(d.get("text") or "")[:ENTWURF_TEXT_MAX],
                  "faden": str(d.get("faden") or "")[:40]}
        with self.hub.lock:
            fach = self._fach(pid)
            if d.get("id"):
                e = self._entwurf(str(d["id"]), pid)
                if all(e.get(k) == v for k, v in felder.items()):
                    return dict(e)
                alt = dict(e)
            else:
                gleich = next((x for x in fach["entwuerfe"] if felder["text"].strip() and all(x.get(k) == v for k, v in felder.items())), None)
                if gleich:                               # die Rettungskopie des Browsers, obwohl der Entwurf schon ankam
                    return dict(gleich)
                if len(fach["entwuerfe"]) >= ENTWUERFE_MAX:
                    raise ValueError("Du hast schon %d Entwürfe. Schick einen ab oder wirf einen weg." % ENTWUERFE_MAX)
                e, alt = {"id": "e" + secrets.token_hex(5), "bilder": []}, None
                fach["entwuerfe"].append(e)
            e.update(felder, zeit=self.hub.uhr().isoformat(timespec="seconds"))
            try:
                self._speichern(pid)
            except ValueError:
                if alt is None:
                    fach["entwuerfe"].remove(e)
                else:
                    e.clear()
                    e.update(alt)
                raise
            return dict(e)

    def entwurf_loeschen(self, eid):
        pid = self._pid()
        with self.hub.lock:
            e = self._entwurf(str(eid), pid)
            self._fach(pid)["entwuerfe"].remove(e)
            self._speichern(pid)
        self._bilder_weg(pid, e["bilder"])

    def _bilder_weg(self, pid, namen):
        for name in namen:
            pfad = self.bild_pfad(name, pid)
            if pfad:
                try:
                    os.remove(pfad)
                except OSError as fehler:
                    log.warning("Bild eines Entwurfs bleibt liegen: %s", fehler)

    def bild_pfad(self, name, pid=None):
        if not BILD.fullmatch(str(name or "")):
            return None
        pfad = os.path.join(self._ordner(self._pid(pid)), ORDNER, name)
        return pfad if os.path.isfile(pfad) else None

    def _bild_holen(self, art, name):
        hub = self.hub
        if art == "foto":
            roh = hub.kind_foto_bild()
            if roh is None:
                raise ValueError("Noch kein Foto. Drück irgendwo die BLAUE Taste, dann ist es hier.")
            return roh
        pfad = hub.eigenes_bild_pfad(art, name)
        with open(pfad, "rb") as f:
            return f.read(post.ANHANG_MAX + 1)

    def entwurf_bild(self, eid, art, name=""):
        """Ein Bild anhängen (Foto vom Fernseher, Zeichnung, Album). Es wird kopiert: Löscht das Kind das Original, bleibt die Mail ganz."""
        pid = self._pid()
        roh = self._bild_holen(art, name)
        endung = post.bild_endung(roh)
        if not endung:
            raise ValueError("Dieses Bild lässt sich nicht verschicken.")
        self.hub.speicher_pruefen(len(roh))
        with self.hub.lock:
            e = self._entwurf(str(eid), pid)
            if len(e["bilder"]) >= post.BILDER_KIND:
                raise ValueError("Höchstens %d Bilder je Nachricht." % post.BILDER_KIND)
            return self._bild_dazu(e, roh, endung, pid)

    def _bild_dazu(self, e, roh, endung, pid):
        ordner = os.path.join(self._ordner(pid), ORDNER)
        nr = next(i for i in range(100) if not any(b.startswith("%s-%d." % (e["id"], i)) for b in e["bilder"]))
        datei = "%s-%d.%s" % (e["id"], nr, endung)
        try:
            os.makedirs(ordner, exist_ok=True)
            with open(os.path.join(ordner, datei), "wb") as f:
                f.write(roh)
        except OSError as fehler:
            log.error("Bild nicht gespeichert: %s", fehler)
            raise ValueError("Das Bild ließ sich nicht speichern. Vielleicht ist die Speicherkarte voll.") from None
        e["bilder"].append(datei)
        self._speichern(pid)
        return dict(e)

    def entwurf_bild_weg(self, eid, datei):
        pid = self._pid()
        with self.hub.lock:
            e = self._entwurf(str(eid), pid)
            if datei in e["bilder"]:
                e["bilder"].remove(datei)
                self._speichern(pid)
                self._bilder_weg(pid, [datei])
            return dict(e)

    def ueberarbeiten(self, mail_id):
        """Eine abgelehnte Mail noch einmal in die Hand nehmen: Sie wird ein neuer Entwurf mit demselben Inhalt."""
        pid = self._pid()
        n = next((x for x in post.lade(self.hub.ordner)["nachrichten"] if x["id"] == mail_id and x["richtung"] == "raus"), None) if pid == STAMM_ID else None
        if not n or n["status"] != "abgelehnt":
            raise ValueError("Diese Mail lässt sich nicht noch einmal schreiben.")
        an = {"art": "mail", "id": n["kontakt"]} if n.get("kontakt") else {"art": "adresse", "adresse": n["an"], "name": n.get("an_name") or ""}
        e = self.entwurf_speichern({"an": an, "betreff": n.get("betreff"), "text": n["text"], "faden": "mail:" + n["id"]})
        for a in n.get("anhaenge") or []:
            pfad = post.anhang_pfad(self.hub.ordner, a["datei"])
            if pfad:
                with open(pfad, "rb") as f, self.hub.lock:
                    e = self._bild_dazu(self._entwurf(e["id"], pid), f.read(), pfad.rsplit(".", 1)[1], pid)
        return e

    # ------------------------------------------------------------ Senden
    def senden(self, eid):
        """Den Entwurf abschicken. Erst wenn er sicher weitergegeben ist, verschwindet er; bei jedem Fehler bleibt er."""
        pid, eid = self._pid(), str(eid)
        with self._sperre:
            if (pid, eid) in self._sendet:
                raise ValueError("Einen Moment, das geht gerade raus.")
            self._sendet.add((pid, eid))
        try:
            e = self._entwurf(eid, pid)
            art = e["an"].get("art")
            if art in ("mail", "adresse"):
                ergebnis = self._mail_senden(e, pid)
            elif art == "telegram":
                ergebnis = self._telegram_senden(e, pid)
            elif art == "familie":
                if e["bilder"]:
                    raise ValueError("Bilder kannst du an Mama und Papa per E-Mail oder Telegram schicken.")
                ergebnis = self.familie_antworten(e["text"], e["faden"][4:] if e["faden"].startswith("fam:") else "", e["betreff"])
            else:
                raise ValueError("An wen soll die Nachricht gehen?")
            self.entwurf_loeschen(eid)
            return ergebnis
        finally:
            with self._sperre:
                self._sendet.discard((pid, eid))

    def _bytes(self, e, pid):
        aus = []
        for name in e["bilder"]:
            pfad = self.bild_pfad(name, pid)
            if not pfad:
                raise ValueError("Ein Bild ist nicht mehr da. Nimm es heraus und häng es neu an.")
            with open(pfad, "rb") as f:
                aus.append(f.read())
        return aus

    def _mail_senden(self, e, pid):
        r = rechte.pruefe(self.hub.profile.recht(), "post_schreiben")
        if not r.erlaubt:
            raise ValueError(r.grund)
        if not self._mail_an(pid):
            raise ValueError("E-Mail ist gerade nicht eingerichtet. Dein Entwurf bleibt hier.")
        an = e["an"]
        antwort_auf = ""
        if e["faden"].startswith("mail:"):
            try:
                f = self.faden(e["faden"])
                if f["kontakt"] and f["kontakt"] == an.get("id"):          # nur in derselben Unterhaltung anknüpfen
                    antwort_auf = next((n["id"] for n in reversed(f["nachrichten"]) if n["richtung"] == "rein"), "")
            except ValueError:
                pass
        # Doppeltipp erkennt man am Entwurf und seinem Inhalt: Hat das Kind nach einem Fehler noch etwas geändert, ist es eine neue Mail
        inhalt = hashlib.sha256(json.dumps([an, e["betreff"], e["text"], e["bilder"]], sort_keys=True).encode("utf-8", "replace")).hexdigest()[:12]
        n = post.verfassen(self.hub.ordner, kontakt=an.get("id") or "", an=an.get("adresse") or "", an_name=an.get("name") or "", betreff=e["betreff"],
                           text=e["text"], bilder=self._bytes(e, pid), antwort_auf=antwort_auf, marke="%s-%s" % (e["id"], inhalt), jetzt=self.hub.uhr())
        return {"faden": "mail:" + n["id"], "meldung": self.hub.post_wartet_melden(n)}

    def _telegram_senden(self, e, pid):
        r = rechte.pruefe(self.hub.profile.recht(), "nachrichten_schreiben")
        if not r.erlaubt:
            raise ValueError(r.grund)
        tg, chat = self.hub.telegram, e["an"]["id"]
        if len(" ".join(e["text"].split())) > 300:
            raise ValueError("Per Telegram gehen höchstens 300 Zeichen. Kürz den Text ein bisschen.")
        if not e["text"].strip() and not e["bilder"]:
            raise ValueError("Schreib erst etwas.")
        tg._darf_senden()
        ziele = tg._ziele(chat)
        for name in list(e["bilder"]):                                      # jedes gesendete Bild gleich abhaken: nach einem Fehler geht es dort weiter
            self.hub.telegram_bild_senden(chat, self.bild_pfad(name, pid))
            self.entwurf_bild_weg(e["id"], name)
        if e["text"].strip():
            namen = tg.senden(e["text"], chat)
        else:
            tg._gezaehlt(ziele)
            namen = [c["name"] for c in ziele]
        return {"faden": "tg:%d" % chat, "meldung": "An %s geschickt ✔" % ", ".join(namen)}

    def familie_antworten(self, text, faden="", betreff=""):
        """Antwort an die Eltern: Sie steht auf der Eltern-Seite und kommt als kurzer Hinweis per Telegram. „klein“ wählt nur fertige Sätze."""
        pid = self._pid()
        r = rechte.pruefe(self.hub.profile.recht(), "familie_antworten")
        if not r.erlaubt:
            raise ValueError(r.grund)
        text = post._sauber(text, ENTWURF_TEXT_MAX)
        if not text:
            raise ValueError("Schreib erst etwas.")
        if len(text) > ANTWORT_MAX:
            raise ValueError("Höchstens %d Zeichen an Mama und Papa." % ANTWORT_MAX)
        if self._stufe(pid) == "klein" and text not in FERTIG:
            raise ValueError("Such dir eine der fertigen Antworten aus.")
        betreff = post.betreff_pruefen(betreff)
        with self.hub.lock:
            fach = self._fach(pid)
            if not re.fullmatch(r"0|b[0-9a-f]{6}", str(faden or "")):
                faden = "b" + secrets.token_hex(3) if betreff else "0"
            heute = self.hub.uhr().date().isoformat()
            if sum(1 for a in fach["familie"] if a["zeit"][:10] == heute) >= 60:
                raise ValueError("Heute hast du schon ganz viel geschrieben. Morgen geht es weiter.")
            a = {"id": "a" + secrets.token_hex(5), "faden": faden, "betreff": betreff, "text": text, "zeit": self.hub.uhr().isoformat(timespec="seconds"),
                 "gelesen": None}
            fach["familie"] = (fach["familie"] + [a])[-FAMILIE_MAX:]
            self._speichern(pid)
        self.hub.telegram.melde_eltern("antwort", "💬 %s schreibt euch%s:\n%s\n(Antworten: Eltern-Seite → Postfach)" % (
            self.hub.profile.name(pid), " (%s)" % betreff if betreff else "", text))
        return {"faden": "fam:" + faden, "meldung": "An Mama und Papa geschickt ✔"}

    # ------------------------------------------------------------ Eltern
    def fuer_eltern(self, pid=None, suche=""):
        """Das Postfach einer Person, wie es mit ihr vereinbart ist, dazu Freigaben, Kontakte und die Meldungen des Fernsehers."""
        pid = self._pid(pid)
        tg, offen = self.hub.telegram, self.offen_fuer_eltern()
        faeden = self.faeden(pid, eltern=True)
        d = post.lade(self.hub.ordner) if pid == STAMM_ID else {"kontakte": [], "nachrichten": [], "gesperrt": []}
        with tg.fuer(pid):
            freunde = [{"id": c["id"], "name": c["name"], "symbol": c["symbol"], "eltern": c["eltern"], "darf_schreiben": bool(c["eltern"] or c["darf_schreiben"]),
                        "mitlesen": bool(c["eltern"] or c.get("mitlesen", False)), "nur_freizeit": bool(c["nur_freizeit"] and not c["eltern"])} for c in tg.kontakte()]
        adressen = {k["adresse"] for k in d["kontakte"]}
        freigaben = []
        for n in d["nachrichten"]:
            if n["status"] not in ("wartet", "fehler", "unbekannt"):
                continue
            k = next((k for k in d["kontakte"] if k["id"] == n.get("kontakt")), None)
            adresse = n["an"] if n["richtung"] == "raus" else n["von"]
            freigaben.append({"id": n["id"], "art": "unbekannt" if n["status"] == "unbekannt" else "senden", "neu": adresse not in adressen,
                              "adresse": adresse, "name": k["name"] if k else n.get("an_name") or n.get("von_name") or "", "symbol": k["symbol"] if k else "",
                              "betreff": n.get("betreff") or "", "text": n["text"], "zeit": n["zeit"], "bilder": [a["datei"] for a in n.get("anhaenge") or []],
                              "fehler": n.get("fehler") or "", "warnung": n.get("warnung") or "", "nicht_gespeichert": n.get("nicht_gespeichert") or []})
        freigaben.sort(key=lambda f: (f["art"] != "senden", f["zeit"]))
        ein = self.hub.postfaecher
        meldungen = [e for e in ein.center_von(pid)][:60]
        return {"person": pid, "name": self.hub.profile.name(pid), "stufe": self._stufe(pid), "regeln": self.regeln(pid),
                "personen": [{"id": p, "name": self.hub.profile.name(p), "stufe": self._stufe(p), "mail": p == STAMM_ID,
                              "offen": offen["je_person"].get(p, 0) + (offen["freigaben"] + offen["unbekannt"] if p == STAMM_ID else 0)} for p in ein.ids()],
                "mail": {"moeglich": pid == STAMM_ID, "aktiv": self._mail_an(pid)}, "telegram": tg.aktiv(),
                "absender": [{"id": c["id"], "name": c["name"], "symbol": c["symbol"]} for c in tg.einstellungen()["chats"] if c["eltern"]],
                "freigaben": freigaben, "fragen": tg.offene_fragen(), "faeden": self._liste([f for f in faeden if not f.get("unbekannt")], suche),
                "kontakte": {"mail": d["kontakte"], "telegram": freunde, "gesperrt": d["gesperrt"]}, "meldungen": meldungen}

    def _verborgen(self, n):
        return n["status"] in ("neu", "gelesen", "gesendet", "abgelehnt") and self.regeln(STAMM_ID)["einsicht"] != "alles"

    def post_eltern(self):
        """Konto, Kontakte und Mails in der Form von 8.x - auch hier ohne das, was die Eltern nicht lesen."""
        d = post.fuer_eltern(self.hub.ordner)
        for n in d["nachrichten"]:
            if self._verborgen(n):
                n.update(text="", betreff="", anhaenge=[], nicht_gespeichert=[], verborgen=True)
        return d

    def bild_eltern(self, datei):
        n = next((n for n in post.lade(self.hub.ordner)["nachrichten"] if any(a.get("datei") == datei for a in n.get("anhaenge") or [])), None)
        return post.anhang_pfad(self.hub.ordner, datei) if n and not self._verborgen(n) else None

    def eltern_gelesen(self, pid, kennung):
        """Eltern haben eine Familien-Unterhaltung geöffnet: Das Kind sieht „Gelesen“."""
        pid, geaendert = self._pid(pid), False
        with self.hub.lock:
            for a in self._fach(pid)["familie"]:
                if "fam:" + (a.get("faden") or "0") == kennung and not a.get("gelesen"):
                    a["gelesen"], geaendert = self.hub.uhr().isoformat(timespec="seconds"), True
            if geaendert:
                self._speichern(pid)

    def _personen(self, personen):
        ids = self.hub.postfaecher.ids()
        personen = personen if isinstance(personen, list) and personen else ([ids[0]] if len(ids) == 1 and not personen else [])
        if not personen:
            raise ValueError("Für wen ist das? Bitte mindestens eine Person auswählen.")
        return list(dict.fromkeys(self._pid(str(p)) for p in personen))

    def eltern_schreiben(self, personen, text, betreff="", von=None, faden=""):
        """Nachricht an eine oder mehrere Personen. Jede bekommt ihre eigene, Antworten bleiben unter vier Augen."""
        personen = self._personen(personen)
        text = post._sauber(text, 100000)
        if not text:
            raise ValueError("Die Nachricht ist leer.")
        from . import eingang                # hier: eingang kennt den Hub, nicht umgekehrt
        if len(text) > eingang.LANG_MAX:
            raise ValueError("Höchstens %d Zeichen." % eingang.LANG_MAX)
        betreff = post.betreff_pruefen(betreff)
        if faden and not re.fullmatch(r"0|b[0-9a-f]{6}", str(faden)):
            raise ValueError("Diese Unterhaltung gibt es nicht mehr.")
        for pid in personen:
            self.hub.eltern_nachricht(text, von, pid, betreff=betreff, faden=faden or ("b" + secrets.token_hex(3) if betreff else "0"))
        return [self.hub.profile.name(p) for p in personen]

    def eltern_umfrage(self, personen, frage, optionen, von=None):
        personen = self._personen(personen)
        if not isinstance(optionen, list):
            raise ValueError("Eine Frage und mindestens zwei Antworten.")
        for pid in personen:
            self.hub.umfrage_stellen(frage, optionen, von, pid)
        return [self.hub.profile.name(p) for p in personen]
