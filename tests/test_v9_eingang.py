"""v9 P3: Nachrichten-Eingang - jede Meldung kommt an, bei jeder Franzi-Einstellung, bei der richtigen Person."""
import glob
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernsehfranzi import daten, eingang, telegram  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

START = datetime(2026, 12, 1, 15, 0)                    # Dienstag
MAMA, OMA, FREUND = 111, 222, 333
CHATS = [{"id": MAMA, "name": "Mama", "symbol": "👩", "eltern": True},
         {"id": OMA, "name": "Oma", "symbol": "👵", "eltern": False, "darf_schreiben": True, "eigene_texte": True, "medien": True, "nur_freizeit": False},
         {"id": FREUND, "name": "Ben", "symbol": "🧒", "eltern": False, "darf_schreiben": True, "eigene_texte": True, "medien": True, "nur_freizeit": False}]
ROUTINE = {"nr": 1, "name": "Abends", "symbol": "🌙", "zeit": "18:00", "fertig": "19:00", "tage": list(range(7)), "wann": "immer", "erinnern": True,
           "oeffnen": False, "schritte": [{"text": "Zähne putzen", "symbol": "🦷"}]}


class Basis(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-eingang-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(START)
        self.h = self.starte()
        self.h.einstellungen_aendern({"name": "Mia", "telegram": {"aktiv": True, "token": TOKEN, "chats": CHATS},
                                      "fragen": {"aktiv": True, "zeit": True}, "hilfe": {"aktiv": True}})

    def starte(self):
        h = neuer_hub(self.ordner, self.uhr)
        self.gesendet = []
        h.telegram._aufruf = lambda methode, d=None, **k: self.gesendet.append((methode, d)) or {"message_id": len(self.gesendet)}
        h.system.gong = lambda *a: self.gongs.append(1)
        self.gongs = []
        return h

    def franzi(self, wert, pid="p1"):
        """begleiterin, hintergrund oder aus - so, wie die Eltern es einstellen."""
        if wert == "aus":                                             # bewusst aus: Sie war vorher an
            self.h.profile.aendern({"id": pid, "franzi": "begleiterin"})
        self.h.profile.aendern({"id": pid, "franzi": wert})
        self.assertEqual(self.h.profile.franzi(self.h.profile.ablage.finde(pid)), wert)

    def zweites(self, stufe="kind"):
        pid = self.h.profile.anlegen({"name": "Tom", "stufe": stufe})["id"]
        return pid

    def schreibe(self, chat, text, **mehr):
        self.h.telegram.empfangen(dict({"chat": {"id": chat}, "text": text, "message_id": 5, "from": {"first_name": "x"}}, **mehr))

    def texte(self, pid="p1"):
        return [e["text"] for e in self.h.postfaecher.von(pid).eintraege]

    def karten(self):
        return [m["text"] for m in self.h.status()["meldungen"]]


class JedeArt(Basis):
    """Jede Meldungsart bei begleiterin, hintergrund und aus: Sie liegt im Eingang, und nur das Richtige erscheint."""

    def ausloesen(self):
        h = self.h
        return {
            "eltern": lambda: h.eltern_nachricht("Essen ist fertig!"),
            "franzi": lambda: h.familie.nachricht("Trink mal was! 💧", quelle="Franzi", bleibt=True),
            "freund": lambda: self.schreibe(OMA, "Hallo mein Schatz"),
            "post": lambda: h.post_neu_melden([{"id": "1", "status": "da", "kontakt": "k1", "von": "oma@example.org", "text": "Hallo"}]),
            "erinnerung": lambda: (h.einstellungen["familie"].update(erinnerungen=[{"zeit": "15:00", "text": "Vokabeln", "tage": list(range(7))}])
                                   or h.familie.tick(self.uhr(), None, 5, False)),
            "meintag": lambda: h.familie.nachricht("Abends – los geht's!", quelle="Mein Tag"),
            "schule": lambda: h.familie.nachricht("Morgen ist Mathe.", quelle="Klassenkiste"),
            "umfrage": lambda: h.umfrage_stellen("Was essen wir?", ["Pizza", "Nudeln"], {"name": "Mama"}),
            "belohnung": lambda: h.familie.sticker("memory"),
            "zeit": lambda: h._warne("Noch 5 Minuten!"),
            "wecker": lambda: h._klingeln(h.wecker(), {"nr": 1, "zeit": "15:00", "ton": "gong"}, self.uhr()),
            "hilfe": lambda: h.hilfe_rufen(),
            "system": lambda: h.postfaecher.zustellen("Mama oder Papa haben kurz auf den Fernseher geschaut.", "system", "Fernseher", wie="kurz"),
        }

    def test_kommt_immer_an(self):
        self.assertEqual(set(self.ausloesen()), set(eingang.ARTEN), "für eine Art fehlt die Prüfung")
        for wert in ("begleiterin", "hintergrund", "aus"):
            for art in eingang.ARTEN:
                with self.subTest(franzi=wert, art=art):
                    self.setUp()
                    self.h.einstellungen.setdefault("familie", {})
                    self.franzi(wert)
                    hinweis = self.h.meldung["nr"]
                    self.ausloesen()[art]()
                    da = [e for e in self.h.postfaecher.von().eintraege if e["art"] == art]
                    self.assertEqual(len(da), 1, "genau einmal im Eingang")
                    e = da[0]
                    self.assertTrue(e["text"] and e["sachlich"] and e["zeit"] and e["wichtig"])
                    still = wert == "aus" and art in ("franzi", "freund", "post", "meintag", "schule", "belohnung")
                    gesehen = not still and art in ("meintag", "schule", "belohnung", "system")      # kurzer Hinweis, stand schon da
                    self.assertEqual(bool(e["gelesen"]), gesehen)
                    self.assertEqual(self.h.status()["eingang"]["neu"], 0 if gesehen or art in eingang.IMMER else 1)
                    if art == "umfrage":
                        self.assertEqual(e["antworten"], ["Pizza", "Nudeln"])
                    zeigen = next(x for x in self.h.postfaecher.fuer_tv()["eintraege"] if x["nr"] == e["nr"])["zeigen"]
                    if art in ("zeit", "wecker", "hilfe"):
                        self.assertEqual(zeigen, "karte")
                    elif art == "umfrage":
                        self.assertEqual((zeigen, self.karten()), ("karte", ["Was essen wir?"]), "Umfragen erreicht man immer")
                    elif still:
                        self.assertEqual(zeigen, "eingang")
                        self.assertEqual(self.h.meldung["nr"], hinweis, "kein Hinweis auf dem Bildschirm")
                        self.assertEqual(self.karten(), [])
                        self.assertEqual(self.h.status()["eingang"]["neu"], 1)
                    else:
                        self.assertGreater(self.h.meldung["nr"], hinweis, "erscheint auf dem Bildschirm")
                        self.assertEqual(zeigen, "blase" if wert == "begleiterin" and art in eingang.VON_FRANZI else "karte")

    def test_zeitwarnung_erscheint_auch_ohne_franzi(self):
        self.franzi("aus")
        self.h._warne("Noch 5 Minuten!")
        self.assertEqual((self.h.meldung["text"], len(self.gongs)), ("Noch 5 Minuten!", 1))
        self.assertEqual(self.h.status()["eingang"]["neu"], 0, "stand schon auf dem Bildschirm")

    def test_im_hintergrund_spricht_nicht_franzi(self):
        self.h.familie.nachricht("Ich bin so stolz! 💛", quelle="Franzi", sachlich="Alle Aufgaben geschafft.", bleibt=True)
        self.franzi("hintergrund")
        m = self.h.status()["meldungen"][0]
        self.assertEqual((m["quelle"], m["text"]), ("Erinnerung", "Alle Aufgaben geschafft."))
        self.franzi("begleiterin")
        self.assertEqual(self.h.status()["meldungen"][0]["quelle"], "Franzi")

    def test_umschalten_holt_liegengebliebenes_nach(self):
        self.franzi("aus")
        self.h.familie.nachricht("Trink mal was!", quelle="Franzi", bleibt=True)
        self.assertEqual(self.karten(), [])
        self.franzi("hintergrund")
        self.assertEqual(self.karten(), ["Trink mal was!"])

    def test_bewusst_aus_zeigt_eltern_erinnerungen_und_termine_ohne_franzi(self):
        self.franzi("aus")
        geweckt = []
        self.h.fernseher_an = lambda *a: geweckt.append(1)
        self.h.schlafen = True
        self.h.eltern_nachricht("Essen ist fertig! 🍝")
        self.h.eltern_nachricht("Trink was!", "franzi")                        # Franzi ist aus: Dann kommt es von Mama oder Papa
        self.h.familie.nachricht("Zahnarzt 🦷", quelle="Kalender", bleibt=True, wecken=True)
        self.schreibe(MAMA, "/erinnern 15:01 Fenster zu")
        self.uhr.weiter(60)
        self.h.telegram.tick()
        self.assertEqual([(m["quelle"], m["text"]) for m in self.h.status()["meldungen"]],
                         [("Nachricht von Mama oder Papa", "Essen ist fertig! 🍝"), ("Nachricht von Mama oder Papa", "Trink was!"),
                          ("Kalender", "Zahnarzt"), ("Erinnerung von Mama", "Fenster zu")])
        self.assertEqual(len(geweckt), 4)
        nr = self.h.meldung["nr"]
        self.h.familie.nachricht("Mama oder Papa sagen ja.", quelle="Antwort", art="eltern")
        self.assertGreater(self.h.meldung["nr"], nr)

    def test_bewusst_aus_bleibt_franzi_still(self):
        self.franzi("aus")
        nr, gongs = self.h.meldung["nr"], len(self.gongs)
        self.h.familie.nachricht("Ich bin stolz!", quelle="Franzi", bleibt=True, wecken=True)
        self.h.familie.nachricht("Geschafft!", quelle="Franzi", art="belohnung", bleibt=True)
        self.h.familie.sticker("memory")
        self.assertEqual((self.h.meldung["nr"], len(self.gongs), self.karten(), self.h.status()["eingang"]["neu"]), (nr, gongs, [], 3))

    def test_keine_wiederholung_wenn_franzi_aus_ist(self):
        self.franzi("aus")
        self.h.familie.nachricht("Trink mal was!", quelle="Franzi", bleibt=True)
        nr = self.h.meldung["nr"]
        self.h.monoton_zeit = None
        self.h.familie._wiederholt = -1e9
        self.h.familie._wiederholen()
        self.assertEqual(self.h.meldung["nr"], nr)


class NieEingeschaltet(Basis):
    """Ab Werk ist Franzi aus. Wer sie nie eingeschaltet hat, erlebt alles wie in 8.0.317."""

    def test_alles_erscheint(self):
        self.h.schlafen, geweckt = True, []
        self.h.fernseher_an = lambda *a: geweckt.append(1)
        for tun, text in ((lambda: self.h.eltern_nachricht("Essen ist fertig!"), "Nachricht von Mama oder Papa: Essen ist fertig!"),
                          (lambda: self.schreibe(MAMA, "Komm runter"), "Mama: Komm runter"),
                          (lambda: self.h.familie.nachricht("Zahnarzt 🦷", quelle="Erinnerung", bleibt=True, wecken=True), "Erinnerung: Zahnarzt 🦷"),
                          (lambda: self.h.umfrage_stellen("Pizza?", ["ja", "nein"], {"name": "Mama"}), "Frage von Mama: Pizza?")):
            gongs, wach = len(self.gongs), len(geweckt)
            tun()
            self.assertIn(text, self.h.meldung["text"])
            self.assertEqual((len(self.gongs), len(geweckt)), (gongs + 1, wach + 1), text)
        self.assertEqual(self.karten(), ["Essen ist fertig!", "Komm runter", "Zahnarzt 🦷", "Pizza?"])
        self.assertEqual(self.h.status()["eingang"]["neu"], 4)

    def test_auch_nach_dem_speichern_und_einem_neustart(self):
        self.h.einstellungen_aendern({"franzi": {"aktiv": False}})           # die Seite schickt das Feld mit, geändert ist nichts
        self.h.profile.aendern({"id": "p1", "franzi": "aus"})
        self.h = self.starte()
        self.h.eltern_nachricht("Essen ist fertig!")
        self.assertEqual(self.karten(), ["Essen ist fertig!"])

    def test_bewusst_aus_ist_etwas_anderes(self):
        self.h.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.h.einstellungen_aendern({"franzi": {"aktiv": False}})
        self.h = self.starte()
        self.assertEqual(self.h.postfaecher.franzi(), "aus")
        self.h.familie.nachricht("Trink mal was!", quelle="Franzi", bleibt=True)
        self.assertEqual((self.karten(), self.h.status()["eingang"]["neu"]), ([], 1), "der Eingang zählt sie")
        self.h.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.assertEqual((self.h.postfaecher.franzi(), self.karten()), ("begleiterin", ["Trink mal was!"]))


class Zustaende(Basis):
    def test_gelesen_erledigt_neu(self):
        self.franzi("aus")
        nr = self.h.eltern_nachricht("Hallo")["nr"]
        p = self.h.postfaecher
        for zustand, neu in (("gelesen", 0), ("neu", 1), ("erledigt", 0)):
            p.setzen([nr], zustand)
            self.assertEqual((p.fuer_tv()["eintraege"][0]["zustand"], p.fuer_status()["neu"]), (zustand, neu))
        self.assertRaises(ValueError, p.setzen, [nr], "weg")

    def test_umfrage_auch_aus_dem_eingang_und_nur_einmal(self):
        self.franzi("aus")
        nr = self.h.umfrage_stellen("Was essen wir?", ["Pizza", "Nudeln"], {"name": "Mama"})
        self.h.postfaecher.setzen([nr], "gelesen")
        self.assertEqual(self.h.umfrage_antworten(nr, 1), "Nudeln")
        self.assertRaises(ValueError, self.h.umfrage_antworten, nr, 0)
        self.assertEqual(self.h.postfaecher.von().finde(nr)["antwort"], "Nudeln")

    def test_ueberlebt_neustart(self):
        self.h.eltern_nachricht("Hallo")
        self.h = self.starte()
        self.assertEqual(self.texte(), ["Hallo"])

    def test_gleicher_schluessel_nur_einmal_auch_nach_neustart(self):
        for _ in range(2):
            self.h.familie.nachricht("Zahnarzt", quelle="Kalender", schluessel="k:1")
            self.h = self.starte()
        self.assertEqual(self.texte(), ["Zahnarzt"])

    def test_volle_karte(self):
        with mock.patch.object(eingang.daten, "schreibe_json", side_effect=OSError(28, "voll")):
            self.h.familie.nachricht("Vokabeln", quelle="Klassenkiste")
            self.h.postfaecher.takt()
        self.assertEqual(self.texte(), ["Vokabeln"])
        self.h.postfaecher._nachgeholt = float("-inf")
        self.h.postfaecher.takt()
        self.assertEqual(self.starte().postfaecher.von().eintraege[0]["text"], "Vokabeln")

    def test_begrenzt_und_ungelesenes_zuletzt(self):
        e = eingang.Eingang(os.path.join(self.ordner, "x.json"))
        with mock.patch.object(e, "speichern"):
            e.ablegen("2026-12-01T10:00:00", "eltern", "wichtig")
            for i in range(200):
                e.ablegen("2026-12-01T10:%02d:%02d" % (i // 60 + 1, i % 60), "zeit" if i % 2 else "schule", "m%d" % i)
                e.setzen([e.eintraege[-1]["nr"]], "gelesen", "x")
        self.assertEqual(len(e.eintraege), eingang.HOECHSTENS)
        self.assertLessEqual(sum(x["art"] == "zeit" for x in e.eintraege), eingang.ZEIT_HOECHSTENS)
        self.assertEqual(e.eintraege[0]["text"], "wichtig")

    def test_ungelesenes_von_menschen_geht_nie_still_verloren(self):
        self.h.eltern_nachricht("Opa kommt am Samstag")
        self.h.familie.nachricht("⏰ Fenster zu", quelle="Erinnerung von Mama", art="erinnerung", bleibt=True)
        with mock.patch.object(eingang.Eingang, "speichern"):
            for i in range(150):
                self.h.familie.nachricht("Hinweis %d" % i, quelle="Kalender", bleibt=True)
            self.assertEqual(len(self.texte()), eingang.HOECHSTENS)
            self.assertEqual(self.texte()[:2], ["Opa kommt am Samstag", "⏰ Fenster zu"])
            self.assertEqual(self.texte()[-1], "Hinweis 149")
            with mock.patch.object(self.h.telegram, "melde_eltern") as melde:
                for i in range(eingang.MENSCHEN_HOECHSTENS - 2):
                    self.h.postfaecher.zustellen("Hallo %d" % i, "freund", "Oma", chat=OMA, wie="still")
                self.assertEqual((self.texte()[0], melde.call_count), ("Opa kommt am Samstag", 0))
                for i in range(3):
                    self.h.postfaecher.zustellen("Noch %d" % i, "freund", "Oma", chat=OMA, wie="still")
                self.assertEqual((len(self.texte()), melde.call_count), (eingang.MENSCHEN_HOECHSTENS, 1), "einmal Bescheid sagen")

    def test_mein_tag_ist_nur_ein_eintrag(self):
        m = dict(ROUTINE)
        self.h.einstellungen_aendern({"meintag": {"aktiv": True, "routinen": [m, dict(m, nr=2, name="Später", zeit="18:30", fertig="19:30")]}})
        for minute in range(0, 60):
            self.uhr.jetzt = START.replace(hour=18) + timedelta(minutes=minute)
            self.h._meintag_takt(self.uhr())
        reihen = [e.get("reihe") for e in self.h.postfaecher.von().eintraege if e["art"] == "meintag"]
        self.assertEqual(sorted(reihen), ["meintag:1", "meintag:2"])
        self.assertEqual(self.h.status()["eingang"]["neu"], 0, "jeder Hinweis stand auf dem Bildschirm")

    def test_bei_dunklem_fernseher_bleibt_es_neu(self):
        self.franzi("begleiterin")
        self.h.familie.nachricht("Abends los", quelle="Mein Tag")
        self.assertEqual(self.h.status()["eingang"]["neu"], 0)
        self.h.schlafen = True
        self.h.familie.nachricht("Morgen ist Mathe", quelle="Klassenkiste")
        self.assertEqual(self.h.status()["eingang"]["neu"], 1)

    def test_beschaedigte_datei_stoert_nicht(self):
        for inhalt in ("[]", '{"schema": 1}', '{"schema": 1, "naechste": 2, "bis": "", "eintraege": [{"nr": 1}]}', "kaputt"):
            with open(os.path.join(self.ordner, "eingang.json"), "w") as f:
                f.write(inhalt)
            self.h = self.starte()
            self.h.eltern_nachricht("Hallo")
            self.assertEqual(self.texte()[-1], "Hallo")


class Rueckweg(Basis):
    def familie_json(self):
        return daten.lies_json(os.path.join(self.ordner, "familie.json"))

    def test_uebernahme_aus_8x_einmal_und_ohne_verlust(self):
        alt = [{"nr": 1, "text": "Alt", "quelle": "Mama", "zeit": "2026-11-30T10:00:00", "gesehen": "2026-11-30T10:05:00", "chat": MAMA},
               {"nr": 2, "text": "Offen", "quelle": "Erinnerung", "zeit": "2026-11-30T11:00:00", "gesehen": None},
               {"nr": 3, "text": "Frage?", "quelle": "Frage von Mama", "zeit": "2026-11-30T12:00:00", "gesehen": None, "umfrage": {"optionen": ["a", "b"]}}]
        os.remove(os.path.join(self.ordner, "eingang.json")) if os.path.exists(os.path.join(self.ordner, "eingang.json")) else None
        daten.schreibe_json(os.path.join(self.ordner, "familie.json"), {"meldungen": alt})
        for _ in range(2):
            self.h = self.starte()
            e = self.h.postfaecher.von().eintraege
            self.assertEqual([(x["nr"], x["text"], x["art"], bool(x["gelesen"])) for x in e],
                             [(1, "Alt", "eltern", True), (2, "Offen", "erinnerung", False), (3, "Frage?", "umfrage", False)])
        self.assertEqual(self.h.umfrage_antworten(3, 0), "a")

    def test_8x_findet_alles_wieder_und_neues_kommt_zurueck(self):
        self.h.eltern_nachricht("Vor dem Rückweg")
        z = self.familie_json()
        self.assertEqual([(m["text"], m["gesehen"]) for m in z["meldungen"]], [("Vor dem Rückweg", None)])
        z["meldungen"][0]["gesehen"] = "2026-12-01T15:01:00"                         # in 8.x gelesen, und dort kam Neues dazu
        z["meldungen"].append({"nr": 2, "text": "Aus 8.x", "quelle": "Mama", "zeit": "2026-12-01T15:02:00", "gesehen": None})
        daten.schreibe_json(os.path.join(self.ordner, "familie.json"), z)
        self.h = self.starte()
        self.assertEqual([(e["text"], bool(e["gelesen"])) for e in self.h.postfaecher.von().eintraege], [("Vor dem Rückweg", True), ("Aus 8.x", False)])

    def test_in_8x_beantwortete_umfrage(self):
        nr = self.h.umfrage_stellen("Pizza?", ["ja", "nein"], {"name": "Mama"})
        z = self.familie_json()
        z["meldungen"][0].update(gesehen="2026-12-01T16:00:00", umfrage={"optionen": ["ja", "nein"], "antwort": "nein"})
        daten.schreibe_json(os.path.join(self.ordner, "familie.json"), z)
        self.h = self.starte()
        e = self.h.postfaecher.von().finde(nr)
        self.assertEqual((e["antwort"], bool(e["erledigt"])), ("nein", True))
        self.assertRaises(ValueError, self.h.umfrage_antworten, nr, 0)

    def test_spiegel_auch_wenn_das_erste_profil_ruht(self):
        p2 = self.zweites()
        self.h.profile.wechseln(p2, eltern=True)
        self.h.eltern_nachricht("Für Mia", profil="p1")
        self.h.eltern_nachricht("Für Tom", profil=p2)
        self.assertEqual([m["text"] for m in self.familie_json()["meldungen"]], ["Für Mia"])


class JePerson(Basis):
    def setUp(self):
        super().setUp()
        self.franzi("begleiterin")
        self.p2 = self.zweites()
        self.franzi("begleiterin", self.p2)
        self.h.profile.wechseln("p1", eltern=True)

    def test_empfaenger_ist_pflicht(self):
        self.assertRaises(ValueError, self.h.eltern_nachricht, "Hallo")
        self.assertRaises(ValueError, self.h.eltern_nachricht, "Hallo", None, "p9")
        self.h.eltern_nachricht("Hallo", None, self.p2)
        self.assertEqual((self.texte(), self.texte(self.p2)), ([], ["Hallo"]))

    def test_privat_auch_als_vorschau(self):
        self.h.eltern_nachricht("Geheim: Überraschung", None, self.p2)
        self.schreibe(MAMA, "Tom: Geheim zwei")
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.schreibe(FREUND, "Geheim drei")
        self.assertEqual(self.texte(self.p2), ["Geheim: Überraschung", "Geheim zwei", "Geheim drei"])
        alles = json.dumps([self.h.status(), self.h.postfaecher.fuer_tv(), self.h.familie.sichtbare_meldungen(), self.h.telegram.gespraeche_fuer_tv(),
                            self.h.telegram.fuer_tv(), self.h.meldung, getattr(self.h, "auftraege", [])], default=str, ensure_ascii=False)
        self.assertNotIn("Geheim", alles)
        self.assertNotIn("Ben", alles)
        self.assertIn("Für Tom gibt es eine Nachricht.", self.h.meldung["text"])

    def test_vor_der_auswahl_steht_nichts_auf_dem_bildschirm(self):
        self.h.eltern_nachricht("Geheim", None, "p1")
        self.assertEqual(self.karten(), ["Geheim"])
        self.h.profile._zum_strengsten("Test")
        self.h.profile._auswahl = True
        nr, hinweis = self.h.postfaecher.von("p1").eintraege[0]["nr"], self.h.meldung["nr"]
        for pid in ("p1", self.p2):
            self.h.eltern_nachricht("Geheim", None, pid)
        self.assertEqual(self.h.meldung["nr"], hinweis, "auch kein „Für Mia gibt es …“")
        self.h.familie.meldungen_gesehen([nr])                       # wer da sitzt, ist offen: niemand liest für Mia
        self.assertIsNone(self.h.postfaecher.von("p1").finde(nr)["gelesen"])
        s = self.h.status()
        self.assertEqual((s["meldungen"], s["eingang"], s["freunde_neu"]), ([], {"neu": 0, "nachrichten": 0, "benachrichtigungen": 0}, 0))
        self.assertNotIn("Geheim", json.dumps([s, self.h.familie.sichtbare_meldungen()], default=str))

    def test_wechsel_nimmt_den_letzten_hinweis_mit(self):
        self.h.eltern_nachricht("Geheim", None, "p1")
        self.h.profile.wechseln(self.p2, eltern=True)
        self.assertNotIn("Geheim", json.dumps(self.h.status(), default=str))

    def test_telegram_ohne_namen_fragt_nach(self):
        self.schreibe(MAMA, "Kommt ihr?")
        self.assertEqual((self.texte(), self.texte(self.p2)), ([], []))
        knoepfe = [k[0]["callback_data"] for k in self.gesendet[-1][1]["reply_markup"]["inline_keyboard"]]
        self.assertEqual(knoepfe, ["n:1:p1", "n:1:" + self.p2])
        self.h = self.starte()                                         # auch nach einem Neustart
        c = self.h.telegram.kontakt_von(MAMA)
        self.h.telegram.knopf_ausfuehren(c, knoepfe[1])
        self.assertRaises(ValueError, self.h.telegram.knopf_ausfuehren, c, knoepfe[0])
        self.assertEqual((self.texte(), self.texte(self.p2)), ([], ["Kommt ihr?"]))

    def test_freunde_und_verlauf_getrennt(self):
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.schreibe(OMA, "An Mia")
        self.schreibe(FREUND, "An Tom")
        self.assertEqual([g["id"] for g in self.h.telegram.gespraeche_fuer_tv() if g["id"] in (OMA, FREUND)], [OMA])
        self.assertRaises(ValueError, self.h.telegram.senden, "Hi", FREUND)
        self.assertEqual(self.h.status()["freunde_neu"], 1)
        self.h.telegram.gelesen_setzen(OMA)
        self.assertEqual((self.h.status()["freunde_neu"], self.h.postfaecher.fuer_status()["neu"]), (0, 0))
        self.assertTrue(os.path.exists(os.path.join(self.ordner, "profile", self.p2, "telegram-verlauf.json")))
        self.assertNotIn("An Tom", open(os.path.join(self.ordner, "telegram-verlauf.json"), encoding="utf-8").read())
        self.h.profile.wechseln(self.p2, eltern=True)
        self.assertEqual([g["id"] for g in self.h.telegram.gespraeche_fuer_tv() if g["id"] in (OMA, FREUND)], [FREUND])

    def test_umgehaengter_freund_nimmt_ungelesenes_mit(self):
        self.schreibe(FREUND, "Alt")
        self.h.telegram.gelesen_setzen(FREUND)
        self.uhr.weiter(60)
        self.schreibe(FREUND, "Hallo Tom")
        self.assertEqual(self.h.status()["eingang"]["neu"], 1)
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.assertEqual((self.h.status()["eingang"]["neu"], self.h.status()["freunde_neu"]), (0, 0))
        self.h.profile.wechseln(self.p2, eltern=True)
        self.assertEqual((self.texte(self.p2), self.h.status()["eingang"]["neu"], self.h.status()["freunde_neu"]), (["Hallo Tom"], 1, 1))
        g = next(g for g in self.h.telegram.gespraeche_fuer_tv() if g["id"] == FREUND)
        self.assertEqual([n["text"] for n in g["nachrichten"]], ["Hallo Tom"], "Gelesenes bleibt bei Mia")

    def frage_kommt(self, bedingung):
        for _ in range(100):
            if bedingung():
                return
            time.sleep(0.02)
        self.fail("kam nicht an")

    def test_gescheiterte_rueckfrage_wird_wiederholt_und_steht_auf_der_eltern_seite(self):
        geht, senden = [False], self.h.telegram._aufruf

        def aufruf(methode, d=None, **k):
            if not geht[0]:
                raise OSError("netz")
            return senden(methode, d)
        self.h.telegram._aufruf = aufruf
        self.schreibe(MAMA, "Kommt nach Hause")
        self.assertEqual([(f["text"], f["von"]) for f in self.h.eltern_daten()["telegram_fragen"]], [("Kommt nach Hause", "Mama")])
        geht[0], self.gesendet[:] = True, []
        self.uhr.weiter(61)
        for _ in range(2):
            self.h.telegram._gefragt_um = float("-inf")
            self.h.telegram.tick()
            self.frage_kommt(lambda: self.h.telegram.fach("p1").fragen[0].get("gefragt"))
        self.assertEqual(sum("Für wen" in (d or {}).get("text", "") for _, d in self.gesendet), 1, "genau einmal")
        self.h.telegram.frage_klaeren(1, self.p2)
        self.assertEqual((self.texte(self.p2), self.h.eltern_daten()["telegram_fragen"]), (["Kommt nach Hause"], []))
        self.assertRaises(ValueError, self.h.telegram.frage_klaeren, 1, "p1")

    def test_viele_offene_rueckfragen_keine_faellt_weg(self):
        for i in range(30):
            self.schreibe(MAMA, "Nr %d" % i)
        self.h = self.starte()
        self.assertEqual([f["text"] for f in self.h.telegram.fach("p1").fragen], ["Nr %d" % i for i in range(30)])

    def test_scheitert_das_zustellen_bleibt_die_frage(self):
        self.schreibe(MAMA, "Kommt ihr?")
        with mock.patch.object(self.h.telegram, "_zustellen", side_effect=OSError("voll")):
            self.assertRaises(OSError, self.h.telegram.frage_klaeren, 1, self.p2)
        self.h.telegram.frage_klaeren(1, self.p2)
        self.assertEqual(self.texte(self.p2), ["Kommt ihr?"])

    def test_stumm_gilt_fuer_den_freund_nicht_fuer_das_aktive_profil(self):
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.schreibe(MAMA, "/stumm Ben heute")
        for pid in (self.p2, "p1"):
            self.h.profile.wechseln(pid, eltern=True)
            self.assertTrue(self.h.telegram.ist_stumm(FREUND))
        self.schreibe(MAMA, "/laut Ben")
        self.assertFalse(self.h.telegram.ist_stumm(FREUND))

    def test_wartendes_kommt_auch_bei_ruhendem_profil_an(self):
        self.h.telegram.zuordnen(FREUND, self.p2)
        with self.h.telegram.fuer(self.p2):
            self.h.telegram.wartend = [{"chat": FREUND, "text": "Nach der Sperrzeit", "medium": None}]
        self.h.telegram.tick()
        self.assertEqual((self.texte(), self.texte(self.p2)), ([], ["Nach der Sperrzeit"]))

    def test_medien_nur_fuer_den_empfaenger(self):
        os.makedirs(self.h.telegram.medien_ordner, exist_ok=True)
        name = "m" + "1" * 14 + "-abcd.jpg"
        name = name if telegram.MEDIUM_NAME.fullmatch(name) else self.h.telegram._ablegen(b"x", "jpg")
        with open(os.path.join(self.h.telegram.medien_ordner, name), "wb") as f:
            f.write(b"x")
        self.h.familie.nachricht("Foto", art="eltern", profil=self.p2, bleibt=True, medium={"art": "foto", "datei": name})
        self.assertIsNone(self.h.telegram.medium_pfad(name))
        self.assertTrue(self.h.telegram.medium_pfad(name, eltern=True))
        self.h.profile.wechseln(self.p2, eltern=True)
        self.assertTrue(self.h.telegram.medium_pfad(name))

    def test_post_kommt_ins_erste_profil(self):
        self.h.profile.wechseln(self.p2, eltern=True)
        self.h.post_neu_melden([{"id": "1", "status": "da", "kontakt": "k1", "von": "oma@example.org", "text": "Hallo"}])
        self.assertEqual((len(self.texte("p1")), len(self.texte(self.p2))), (1, 0))
        self.assertEqual(self.h.post_tv(), [])

    def test_geloeschtes_profil(self):
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.schreibe(FREUND, "An Tom")
        self.h.profile.loeschen(self.p2)
        self.schreibe(FREUND, "Danach")
        self.assertEqual(self.texte(), ["Danach"])
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile", self.p2)))
        self.assertTrue(glob.glob(os.path.join(self.ordner, "sicherungen", "profil-%s-*" % self.p2, "eingang.json")))


class Beschaedigt(Basis):
    """Ein Profil lässt sich nicht laden: Seine Post ist sicher, und die anderen bekommen ihre."""

    def setUp(self):
        super().setUp()
        self.p2 = self.zweites("klein")
        chats = [dict(c, nur_freizeit=c["id"] == FREUND) for c in CHATS]
        self.h.einstellungen_aendern({"telegram": {"aktiv": True, "token": TOKEN, "chats": chats}})
        self.h.telegram.zuordnen(FREUND, self.p2)
        self.pfad = os.path.join(self.ordner, "profile", self.p2, "einstellungen.json")
        with open(self.pfad, encoding="utf-8") as f:
            self.heil = f.read()
        with open(self.pfad, "w", encoding="utf-8") as f:
            f.write('{"name": "Tom", "zeit": "kaputt"}')
        self.h = self.starte()                                          # das strengste Profil ist aktiv: Tom

    def repariert(self):
        with open(self.pfad, "w", encoding="utf-8") as f:
            f.write(self.heil)
        self.h = self.starte()
        self.assertEqual(self.h.profile.ablage.defekt, {})

    def test_post_ueberlebt_die_reparatur(self):
        self.assertEqual((self.h.profile.ablage.aktiv_id, self.h.profile.zu()), (self.p2, "defekt"))
        self.h.eltern_nachricht("Wichtig", None, self.p2)
        self.h = self.starte()                                          # der Ersatz wird dabei geleert
        self.h.eltern_nachricht("Auch wichtig", None, self.p2)
        self.repariert()
        self.assertEqual(self.texte(self.p2), ["Wichtig", "Auch wichtig"])

    def test_ruhend_haelt_die_anderen_nicht_auf(self):
        self.h.profile.wechseln("p1", eltern=True)
        self.h.profile.hinweise.clear()
        self.schreibe(FREUND, "Hi Tom")
        self.assertIn(self.p2, self.h.profile.hinweise, "die Eltern erfahren es")
        self.assertEqual([w["text"] for w in self.h.telegram.fach(self.p2).wartend], ["Hi Tom"])
        self.h.telegram.fach("p1").wartend = [{"chat": OMA, "text": "Hallo Mia", "medium": None}]
        self.h.telegram.tick()
        self.assertEqual(self.texte("p1"), ["Hallo Mia"])
        self.repariert()
        self.h.telegram.tick()
        self.assertEqual(self.texte(self.p2), ["Hi Tom"])

    def test_ein_fehler_bei_einem_profil_trifft_nur_dieses(self):
        self.repariert()
        echt = self.h.telegram._wartende_zustellen

        def stoer():
            if self.h.telegram.person() == "p1":
                raise RuntimeError("Probe")
            echt()
        self.h.telegram.fach(self.p2).wartend = [{"chat": FREUND, "text": "Hi Tom", "medium": None}]
        with mock.patch.object(self.h.telegram, "_wartende_zustellen", stoer):
            self.h.telegram.tick()
        self.assertEqual(self.texte(self.p2), ["Hi Tom"])


class RuhendeProfile(Basis):
    """Mein Tag und Erinnerungen laufen weiter, auch wenn gerade jemand anderes schaut."""

    def setUp(self):
        super().setUp()
        self.h.einstellungen_aendern({"meintag": {"aktiv": True, "routinen": [ROUTINE], "aufgaben": [
            {"nr": 1, "text": "Müll raus", "symbol": "🗑️", "sterne": 2, "tage": list(range(7))}]},
            "familie": {"erinnerungen": [{"zeit": "17:00", "text": "Vokabeln", "tage": list(range(7))}]}})
        self.p2 = self.zweites()
        self.h.profile.wechseln("p1", eltern=True)

    def laufe(self, *zeiten):
        for z in zeiten:
            self.uhr.jetzt = datetime.combine(START.date(), datetime.strptime(z, "%H:%M").time())
            self.h.sichten._zuletzt = float("-inf")
            self.h.sichten.takt(self.uhr())

    def pruefe_mia(self):
        self.laufe("17:00", "17:01", "18:00", "18:01", "18:10")
        self.assertEqual(self.texte("p1"), ["Vokabeln", "Abends – 10 Minuten sind um, noch 1 Sache offen!"], "ein Eintrag je Liste")
        self.assertEqual(self.texte(self.p2), [])

    def test_aus_dem_speicher(self):
        self.h.profile.wechseln(self.p2, eltern=True)
        self.pruefe_mia()

    def test_nach_neustart_von_der_platte_und_nicht_doppelt(self):
        self.h.profile.wechseln(self.p2, eltern=True)
        self.h = self.starte()
        self.h.profile.wechseln(self.p2, eltern=True)
        self.pruefe_mia()
        self.h.profile.wechseln("p1", eltern=True)
        self.h._meintag_takt(self.uhr())
        self.h.familie._erinnerungen(self.h.familie.einstellungen(), self.uhr(), "")
        self.assertEqual(len(self.texte("p1")), 2)

    def test_beschaedigtes_profil_stoert_nicht(self):
        with open(os.path.join(self.ordner, "profile", self.p2, "einstellungen.json"), "w") as f:
            f.write("{}")
        self.h = self.starte()
        self.h.profile.wechseln("p1", eltern=True)
        self.laufe("17:00")

    def test_aufgabe_trifft_wer_gefragt_hat(self):
        self.h.aufgabe_melden(1)
        self.h.profile.wechseln(self.p2, eltern=True)
        c = self.h.telegram.kontakt_von(MAMA)
        self.h.telegram.knopf_ausfuehren(c, "a:1:j:p1")
        self.assertRaises(ValueError, self.h.telegram.knopf_ausfuehren, c, "a:1:j:p1")
        self.assertEqual(self.h.diamanten.stand, 0)
        self.assertIn("Müll raus", self.texte("p1")[-1])
        self.h.profile.wechseln("p1", eltern=True)
        self.assertEqual((self.h.diamanten.stand, self.h.meintag_zustand["sterne"]), (2, 2))
        self.assertEqual(daten.lies_json(os.path.join(self.ordner, "meintag.json"))["aufgaben"]["1"]["stand"], "ja")

    def test_ja_ohne_namen_findet_die_person(self):
        self.h.aufgabe_melden(1)
        self.h.profile.wechseln(self.p2, eltern=True)
        self.assertEqual(self.h.aufgabe_von(1), "p1")
        self.schreibe(MAMA, "/ja 1")
        self.assertEqual(self.h.sichten.von("p1").diamanten.stand, 2)

    def test_zeitbitte_trifft_wer_gefragt_hat(self):
        self.h.zeitbitte_stellen()
        self.h.profile.wechseln(self.p2, eltern=True)
        self.h.telegram.knopf_ausfuehren(self.h.telegram.kontakt_von(MAMA), "z:15:p1")
        self.assertIn("mehr Zeit", self.texte("p1")[-1])
        self.assertEqual(self.texte(self.p2), [])
        jetzt = self.uhr()
        self.assertEqual(self.h.konto._tag(jetzt).get("bonus_min", 0), 0)
        self.h.profile.wechseln("p1", eltern=True)
        self.assertEqual(self.h.konto._tag(jetzt)["bonus_min"], 15)

    def test_sicht_gibt_nichts_vom_aktiven_profil_heraus(self):
        s = self.h.sichten.von(self.p2)
        for name in ("konto", "franzi_zustand", "aktuell", "nutzung"):
            self.assertRaises(AttributeError, getattr, s, name)
        self.assertRaises(AttributeError, setattr, s, "aktuell", "x")

    def test_erinnerung_aus_telegram(self):
        self.schreibe(MAMA, "/erinnern Tom: 16:00 Fenster zu")
        self.uhr.jetzt = START + timedelta(hours=1)
        self.h.telegram._erinnern_takt(self.uhr())
        self.assertEqual((self.texte("p1"), self.texte(self.p2)), ([], ["⏰ Fenster zu"]))


if __name__ == "__main__":
    unittest.main()
