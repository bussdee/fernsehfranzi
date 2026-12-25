"""v9 (P1): Profile, wenn etwas schiefgeht - volle Platte, beschädigte Dateien, verspätete Meldungen, Start während eines
Wechsels, zu große Sicherung - und „Auswahl nötig“ nach dem Rückfall. Alle Daten sind erfunden."""

import base64
import http.client
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
import zipfile
from unittest import mock

from test_v3_server import MITTWOCH, Uhr
from test_profile import PNG, Fall, Netz, alter_ordner, bild_von, lies, schreibe

from fernsehfranzi import daten, profile, sicherung


def voll(*_, **__):
    raise OSError(28, "No space left on device")


def volle_platte():
    return mock.patch.multiple(daten, schreibe_json=voll)


class VollePlatte(Fall):
    def gross(self):
        """Ein Erwachsenen-Profil ist aktiv, das strengste ist p2."""
        h = self.familie(kindergeraet=False)
        pid = h.profile.anlegen({"name": "Gross", "stufe": "erwachsen"})["id"]
        self.assertTrue(h.profile.wechseln(pid, eltern=True).erlaubt)
        return h, pid

    def takt(self, h, sekunden):
        self.uhr.weiter(sekunden)
        try:
            h.tick()
        except OSError:
            pass                                      # der übrige Takt speichert wie in 8.x und scheitert dabei

    def test_rueckfall_greift_trotzdem(self):
        h, pid = self.gross()
        h.konto.bonus_frei(self.uhr(), 25, "Test")
        h.meintag_zustand["sterne"] = 9
        with volle_platte():
            self.takt(h, 11 * 60)
            self.assertEqual((h.profile.recht()["id"], h.profile.recht()["stufe"]), ("p2", "klein"))
            self.assertTrue(h.profile.auswahl_noetig)
            self.takt(h, 61)
            self.assertNotEqual(h.konto.zustand.get("bonus_min"), 25)
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile", pid, "zeitkonto.json")))
        self.takt(h, 61)                              # wieder Platz: der Stand kommt von selbst auf die Platte
        self.assertEqual(lies(self.ordner, "profile/%s/zeitkonto.json" % pid)["bonus_min"], 25)
        self.assertEqual(lies(self.ordner, "profile/%s/meintag.json" % pid)["sterne"], 9)
        h.profile.wechseln(pid, eltern=True)
        self.assertEqual((h.konto.zustand["bonus_min"], h.meintag_zustand["sterne"]), (25, 9))

    def test_rueckfall_in_ein_noch_nie_geladenes_profil(self):
        h, _ = self.gross()
        h.profile._beiseite.clear()
        with volle_platte():
            self.takt(h, 11 * 60)
        self.assertEqual(h.profile.recht()["id"], "p2")

    def test_rueckfall_misslingt_ganz_dann_startet_nichts_mehr(self):
        h, pid = self.gross()
        h.profile._beiseite.clear()
        for a in h.katalog:
            a["aktiv"] = True
        with mock.patch.object(h, "_person_laden", side_effect=RuntimeError("erfunden")):
            self.takt(h, 11 * 60)
        self.assertEqual(h.profile.recht()["id"], pid)
        self.assertFalse(h.starte("spiel-malen")[0])
        self.takt(h, 5)
        self.assertEqual((h.profile.recht()["id"], h.profile.zu()), ("p2", "auswahl"))

    def test_umstieg_geht_nicht_server_startet_doch(self):
        alter_ordner(self.ordner)
        vorher = bild_von(self.ordner)
        for n in ("meintag.json", "franzi.json"):     # die Erstattung beim Start schreibt, das scheitert auch in 8.x
            os.remove(os.path.join(self.ordner, n))
            del vorher[n]
        with volle_platte(), mock.patch.object(shutil, "copy2", voll):
            h = self.hub()
            self.assertEqual((h.status()["name"], h.profile.recht()["stufe"], h.profile.zu()), ("Testkind", "kind", ""))
            self.assertTrue(h.starte("spiel-malen", merken=False)[0])
            h.zurueck()
            with self.assertRaisesRegex(ValueError, "speichern"):
                h.profile.anlegen({"name": "Neu", "stufe": "kind"})
            self.assertTrue(h.profile.fuer_eltern()["umstieg_offen"])
        for n, inhalt in vorher.items():
            self.assertEqual(bild_von(self.ordner)[n], inhalt, n)
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile.json")))
        self.uhr.weiter(61)
        h.profile.takt(0)
        self.assertEqual(lies(self.ordner, "profile.json")["profile"][0]["stufe"], "kind")
        self.assertTrue(os.path.isfile(os.path.join(self.ordner, "sicherungen", "vor-v9", "einstellungen.json")))
        h.profile.anlegen({"name": "Neu", "stufe": "kind"})

    def test_nur_sicherung_geschafft_macht_das_kind_nicht_klein(self):
        alter_ordner(self.ordner)
        profile._sichern(self.ordner)
        self.assertEqual(self.hub().profile.recht()["stufe"], "kind")

    def test_unlesbares_verzeichnis_bleibt_liegen(self):
        self.familie()
        vorher = lies(self.ordner, "profile.json")
        echt = daten.lies_json

        def unlesbar(pfad, vorgabe=None):
            if os.path.basename(pfad) in (profile.DATEI, profile.KOPIE):
                raise OSError(5, "Input/output error")
            return echt(pfad, vorgabe)
        with mock.patch.object(daten, "lies_json", unlesbar):
            h = self.hub()
            self.assertEqual(h.profile.recht()["stufe"], "klein", "es gab Profile, also gilt die strengste Stufe")
            with self.assertRaises(ValueError):
                h.profile.aendern({"id": "p1", "stufe": "jugend"})
        self.assertEqual(lies(self.ordner, "profile.json"), vorher)
        self.uhr.weiter(61)
        h.profile.takt(0)
        self.assertEqual((h.profile.recht()["id"], h.profile.auswahl_noetig), ("p2", True))

    def test_sicherung_vor_v9_ist_wirklich_auf_der_platte(self):
        alter_ordner(self.ordner)
        dateien, echt = [], os.fsync

        def merken(fd):
            dateien.append(os.readlink("/proc/self/fd/%d" % fd))
            echt(fd)
        with mock.patch.object(os, "fsync", merken):
            profile._sichern(self.ordner)
        self.assertTrue(any(d.endswith("vor-v9.neu/apps.json") for d in dateien), dateien)
        self.assertTrue(any(d.endswith("sicherungen") for d in dateien), dateien)

    def test_neuinstallation_vergisst_die_stufe_nicht(self):
        h = self.hub()
        h.profile.aendern({"id": "p1", "stufe": "klein"})
        for n in ("profile.json", "profile.sicher.json"):
            os.remove(os.path.join(self.ordner, n))
        self.assertEqual(self.hub().profile.recht()["stufe"], "klein")

    def test_nach_wiederherstellen_gilt_wieder_kind(self):
        alter_ordner(self.ordner)
        self.hub()
        profile.wiederherstellen(self.ordner)
        self.assertEqual(self.hub().profile.recht()["stufe"], "kind")


class Beschaedigt(Fall):
    def an(self, h):
        return [a["id"] for a in h.katalog if a.get("aktiv", True)]

    def test_app_liste_fehlt_oder_ist_kaputt_dann_ist_alles_aus(self):
        for inhalt in (None, b"{kaputt", {"a": 1}, [{"id": "x"}], [1], "text"):
            with self.subTest(inhalt=inhalt):
                self.familie()
                pfad = os.path.join(self.ordner, "profile", "p2", "apps.json")
                os.remove(pfad) if inhalt is None else schreibe(self.ordner, "profile/p2/apps.json", inhalt)
                h = self.hub()
                self.assertEqual((h.profile.recht()["id"], self.an(h)), ("p2", []))
                self.assertGreater(len(h.katalog), 3, "die Apps sind da, nur aus")
                p2 = h.profile.fuer_eltern()["profile"][1]
                self.assertIn("Apps", p2["hinweis"])
                self.assertFalse(p2["defekt"])
                h.profile.wechseln("p2", eltern=True)
                h.katalog_aendern(h.katalog)
                self.assertEqual(h.profile.fuer_eltern()["profile"][1]["hinweis"], "")
                shutil.rmtree(self.ordner)
                os.makedirs(self.ordner)

    def test_das_erste_profil_macht_es_wie_8x(self):
        alter_ordner(self.ordner)
        os.remove(os.path.join(self.ordner, "apps.json"))
        self.assertTrue(self.an(self.hub()))

    def test_falscher_inhalt_haelt_den_server_nicht_auf(self):
        for name, inhalt in (("einstellungen.json", {"zeit": {"unbekannt": 1}, "schema_zeit": 34}),
                             ("einstellungen.json", {"zeit": [1]}), ("einstellungen.json", [1]), ("einstellungen.json", b"{kaputt"),
                             ("einstellungen.json", None), ("einstellungen.json", {"zeit": {}, "startseite": [1], "schema_zeit": 34}),
                             ("einstellungen.json", {"zeit": {}, "schema_zeit": 34, "spielzimmer": {"spiel-malen": 7}}),
                             ("familie.json", [1]), ("lernstand.json", [1]), ("zeitkonto.json", [1])):
            for wer in ("profile/p2/", ""):
                if not wer and name == "einstellungen.json":
                    continue                          # darin stehen auch die Einstellungen des Geräts: wie in 8.x
                with self.subTest(datei=wer + name, inhalt=inhalt):
                    self.uhr = Uhr(MITTWOCH)
                    shutil.rmtree(self.ordner)
                    os.makedirs(self.ordner)
                    self.familie()
                    if inhalt is None:
                        os.remove(os.path.join(self.ordner, wer + name))
                    else:
                        schreibe(self.ordner, wer + name, inhalt)
                    if not wer:                       # nur dieses Profil
                        for n in ("profile.json", "profile.sicher.json"):
                            v = lies(self.ordner, n)
                            v["profile"] = v["profile"][:1]
                            schreibe(self.ordner, n, v)
                    h = self.hub()
                    pid = h.profile.recht()["id"]
                    self.assertEqual((pid, h.profile.zu()), ("p2" if wer else "p1", "defekt"))
                    self.assertEqual(self.an(h), [])
                    for app in ("spiel-malen", "gute-nacht"):
                        self.assertFalse(h.starte(app)[0])
                    h.tick()
                    h.status()
                    h.kacheln()
                    h.profile.fuer_tv()
                    e = next(p for p in h.profile.fuer_eltern()["profile"] if p["id"] == pid)
                    self.assertTrue(e["defekt"] and e["hinweis"])
                    # der Ersatz überschreibt nichts
                    h.speichere_konto()
                    h.familie.speichern(sofort=True)
                    h.einstellungen_aendern({"ton": {"ziel": "hdmi"}})
                    with self.assertRaises(ValueError):
                        h.einstellungen_aendern({"untertitel": "neu"})
                    with self.assertRaises(ValueError):
                        h.profile.aendern({"id": pid, "name": "Neu"})
                    if isinstance(inhalt, dict) and "spielzimmer" in inhalt:      # erst nach dem Laden aufgefallen
                        self.assertEqual(lies(self.ordner, wer + name)["spielzimmer"], inhalt["spielzimmer"])
                    elif inhalt is not None and inhalt != b"{kaputt":
                        self.assertEqual(lies(self.ordner, wer + name), inhalt)
                    self.assertEqual(lies(self.ordner, "einstellungen.json")["ton"], {"ziel": "hdmi"})
                    self.assertEqual(lies(self.ordner, "einstellungen.json")["name"], "Testkind")
                    if wer:                           # die anderen sind nicht betroffen
                        self.assertTrue(h.profile.wechseln("p1", eltern=True).erlaubt)
                        self.assertTrue(h.starte("spiel-malen")[0])
                        self.assertFalse(h.profile.wechseln("p2", eltern=True).erlaubt)
                        self.assertEqual((h.profile.recht()["id"], h.profile.zu()), ("p1", ""))
                        self.uhr.weiter(4 * 3600)
                        h.profile.takt(4 * 3600)
                        self.assertEqual((h.profile.recht()["id"], h.profile.zu()), ("p2", "defekt"))

    def test_reparierte_datei_gilt_nach_der_wahl_wieder(self):
        self.familie()
        gut = lies(self.ordner, "profile/p2/einstellungen.json")
        schreibe(self.ordner, "profile/p2/einstellungen.json", {"zeit": [1]})
        h = self.hub()
        self.assertFalse(h.profile.wechseln("p2", eltern=True).erlaubt)
        self.assertEqual(h.profile.zu(), "defekt", "bleibt gesperrt")
        schreibe(self.ordner, "profile/p2/einstellungen.json", gut)
        self.assertTrue(h.profile.wechseln("p2", eltern=True).erlaubt)
        self.assertEqual((h.profile.zu(), h.status()["name"]), ("", "Klein"))

    def test_lesefehler_des_geraets_heilt_von_selbst(self):
        self.familie()
        echt = daten.lies_json

        def unlesbar(pfad, vorgabe=None):
            if pfad.endswith("profile/p2/zeitkonto.json"):
                raise OSError(5, "Input/output error")
            return echt(pfad, vorgabe)
        with mock.patch.object(daten, "lies_json", unlesbar):
            h = self.hub()
            self.assertEqual(h.profile.zu(), "defekt")
        self.uhr.weiter(61)
        h.profile.takt(0)
        self.assertEqual(h.profile.zu(), "auswahl")


class AuswahlNoetig(Netz):
    def rueckfall(self):
        for a in self.h.katalog:
            a["aktiv"] = True
        self.uhr.weiter(11 * 60)
        self.h.tick()

    def test_bis_jemand_waehlt_laeuft_nichts(self):
        self.assertFalse(self.ruf("/api/status")[1]["profil"]["auswahl_noetig"])
        self.rueckfall()
        h = self.h
        s = self.ruf("/api/status")[1]["profil"]
        self.assertEqual((s["id"], s["auswahl_noetig"], s["mehrere"]), ("p2", True, True))
        self.assertTrue(self.ruf("/api/profile")[1]["auswahl_noetig"])
        self.assertEqual(self.ruf("/api/start", {"id": "spiel-memory"})[0], 403)
        self.assertFalse(h.starte("spiel-memory")[0])
        self.assertFalse(any(k["frei"] for k in h.kacheln()))
        self.ruf("/api/ort", {"app": "spiel-memory"})
        self.assertIsNone(h.aktuell)
        h.aktuell = "spiel-memory"                    # selbst wenn sich doch etwas als laufend meldet: keine Zeit
        vorher = json.dumps(h.konto.zustand, default=str)
        with mock.patch.object(h.profile, "takt"):
            for _ in range(12):
                self.uhr.weiter(5)
                h.tick()
        jetzt = json.loads(json.dumps(h.konto.zustand, default=str))
        self.assertEqual(jetzt.get("bildschirm_s", 0), json.loads(vorher).get("bildschirm_s", 0))
        self.assertEqual({k: v for k, v in jetzt.items() if k.endswith("_s") and v}, {})
        h.tick()
        self.assertIsNone(h.aktuell, "der nächste Takt beendet es")
        self.assertEqual(self.ruf("/api/franzi/angebot", {"nr": 1})[0], 403, "niemand tauscht die Diamanten des Kleinen ein")

    def test_waehlen(self):
        self.rueckfall()
        self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p2"})[0], 403, "auch das aktive braucht seine PIN")
        self.h.profile.aendern({"id": "p2", "ohne_pin": True})
        code, a = self.ruf("/api/profil/wechseln", {"id": "p2"})
        self.assertEqual((code, a["profil"]["auswahl_noetig"]), (200, False))
        self.h.tick()
        self.assertFalse(self.h.profile.auswahl_noetig, "die Wahl gilt als Eingabe")

    def test_waehlen_eines_anderen(self):
        self.rueckfall()
        code, a = self.ruf("/api/profil/wechseln", {"id": "p1", "pin": "482913"})
        self.assertEqual((code, a["profil"]["id"], a["profil"]["auswahl_noetig"]), (200, "p1", False))
        self.assertTrue(self.h.starte("spiel-malen")[0])

    def test_auch_wenn_das_strengste_schon_aktiv_war(self):
        self.klein()
        self.assertFalse(self.h.profile.auswahl_noetig)
        self.rueckfall()
        self.assertEqual((self.aktiv(), self.h.profile.auswahl_noetig), ("p2", True))

    def test_nach_neustart(self):
        self.assertTrue(self.hub().profile.auswahl_noetig)

    def test_mit_einem_waehlbaren_profil_nie(self):
        self.h.profile.loeschen("p2")
        self.rueckfall()
        self.assertFalse(self.h.profile.auswahl_noetig)
        self.assertEqual(self.h.profile.zu(), "")

    def test_fernseher_bleibt_dunkel(self):
        self.h.aktuell, self.h.nachtruhe = "gute-nacht", True
        nr = self.h.auftrag_nr
        self.h.tick()
        self.assertTrue(self.h.profile.auswahl_noetig)
        self.assertFalse([a for a in self.h.auftraege if a["nr"] > nr and a["art"] == "startseite"])


class SpaeteMeldungen(Netz):
    def test_zeichnung_der_alten_seite(self):
        self.klein()
        bild = {"bild": "data:image/png;base64," + base64.b64encode(PNG).decode()}
        code, a = self.ruf("/api/zeichnung", bild, profil="p1")
        self.assertEqual((code, a["anderes_profil"], a["aktiv"]), (409, True, "p2"))
        self.assertEqual(self.ruf("/api/zeichnung", bild, profil=None)[0], 409, "ohne Angabe bei mehreren Profilen")
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile", "p2", "zeichnungen")))
        self.assertEqual(self.ruf("/api/zeichnung", bild)[0], 200)

    def test_stand_und_ort(self):
        self.klein()
        self.assertEqual(self.ruf("/api/hoerbuch/stand", {"app": "archiv-video"}, profil="p1")[0], 409)
        for profil in ("p1", None):
            self.assertEqual(self.ruf("/api/ort", {"app": "spiel-malen"}, profil=profil)[0], 409)
        self.assertIsNone(self.h.aktuell)
        self.assertEqual(self.ruf("/api/ort", {"app": None}, profil=None)[0], 200, "so meldet es der Kiosk")

    def test_geraet_und_hilfe_gehen_immer(self):
        for pfad, d in (("/api/zurueck", {}), ("/api/lautstaerke", {"richtung": "lauter"}), ("/api/hilfe", {}), ("/api/eingabe", {})):
            for profil in ("p9", None):
                self.assertNotEqual(self.ruf(pfad, d, profil=profil)[0], 409, pfad)

    def test_mit_einem_profil_ohne_kopfzeile_wie_bisher(self):
        self.h.profile.loeschen("p2")
        self.assertEqual(self.ruf("/api/ort", {"app": "spiel-malen"}, profil=None)[0], 200)
        self.assertEqual(self.h.aktuell, "spiel-malen")

    def test_elternseite_mit_kopfzeile(self):
        t = self.anmelden()
        self.klein()
        self.ruf("/api/eltern/daten", eltern=t)       # Teile nachgeladen, das Formular ist noch das alte
        self.assertEqual(self.ruf("/api/eltern/einstellungen", {"einstellungen": {"untertitel": "x"}}, eltern=t, profil="p1")[0], 409)

    def test_wechsel_waehrend_der_uebertragung(self):
        """Kopf angekommen und geprüft, dann wechselt das Profil, dann kommt der Rest."""
        roh = json.dumps({"bild": "data:image/png;base64," + base64.b64encode(PNG).decode()}).encode()
        geprueft, echt = threading.Event(), self.server.RequestHandlerClass.recht_pruefen

        def merken(s, *a):
            aus = echt(s, *a)
            geprueft.set()
            return aus
        self.server.RequestHandlerClass.recht_pruefen = merken
        v = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        self.addCleanup(v.close)
        v.putrequest("POST", "/api/zeichnung")
        for k, w in (("Content-Type", "application/json"), ("Content-Length", str(len(roh))), ("X-FF-Token", self.h.token),
                     ("X-FF-Profil", "p1")):
            v.putheader(k, w)
        v.endheaders()
        self.assertTrue(geprueft.wait(5))
        self.klein()
        v.send(roh)
        self.assertEqual(v.getresponse().status, 409)
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile", "p2", "zeichnungen")))


class StartBeimWechsel(Fall):
    def setUp(self):
        super().setUp()
        self.h = self.familie()
        self.laeuft, self.weiter, self.ergebnis = threading.Event(), threading.Event(), []

    def haengt(self, *a):
        aus = self.echt(*a)
        if threading.current_thread().name == "start":
            self.laeuft.set()
            self.weiter.wait(10)
        return aus

    def starte_und_wechsle(self, was):
        t = threading.Thread(target=lambda: self.ergebnis.append(was()), name="start")
        t.start()
        self.assertTrue(self.laeuft.wait(10))
        self.h.profile.wechseln("p2", eltern=True)
        self.weiter.set()
        t.join(10)

    def test_app(self):
        self.echt, self.h._start_app = self.h._start_app, self.haengt
        self.starte_und_wechsle(lambda: self.h.starte("spiel-malen"))
        self.assertEqual((self.ergebnis[0][0], self.h.aktuell, self.h.profile.recht()["id"]), (False, None, "p2"))
        self.assertEqual(self.h.auftraege[-1]["art"], "startseite")
        self.assertNotIn("spiel-malen", self.h.zuletzt())

    def test_retropie(self):
        for a in self.h.katalog:
            a["aktiv"] = True
        self.echt, self.h._start_app = self.h._start_app, self.haengt
        self.starte_und_wechsle(lambda: self.h.starte("games"))
        self.assertFalse(self.h.system.laeuft)
        self.assertFalse(self.ergebnis[0][0])

    def test_start_kommt_zwischen_beenden_und_wechsel(self):
        echt = self.h.profile._beenden

        def dazwischen():
            echt()
            self.assertTrue(self.h.starte("spiel-malen")[0])
        with mock.patch.object(self.h.profile, "_beenden", dazwischen):
            self.h.profile.wechseln("p2", eltern=True)
        self.assertIsNone(self.h.aktuell)
        self.assertEqual(self.h.auftraege[-1]["art"], "startseite")


class AndererStart(Netz):
    def test_start_ueber_eine_andere_route(self):
        tabelle = self.server.RequestHandlerClass.routen_tabelle()

        def oeffnen(s, q):
            self.klein()
            self.h.aktuell = "internet"               # so setzen es browser_oeffne, das Songbuch und die Kinderwelten
            s.json({"ok": True})
        tabelle[("POST", "/api/browser/oeffne")] = oeffnen
        self.ruf("/api/browser/oeffne", {})
        for _ in range(50):
            if self.h.aktuell is None:
                break
            threading.Event().wait(0.05)
        self.assertIsNone(self.h.aktuell)


class Sicherung(Fall):
    def test_zu_gross_sagt_es_beim_erstellen(self):
        h = self.familie()
        with mock.patch.multiple(sicherung, ZIP_MAX=1024 * 1024, ENTPACKT_MAX=2 * 1024 * 1024):
            self.assertTrue(sicherung.pruefen(h.sicherung_erstellen()))
            for anzahl, groesse in ((1, 700 * 1024), (3, 700 * 1024)):       # gepackt zu groß; schon ausgepackt zu groß
                for i in range(anzahl):
                    schreibe(self.ordner, "profile/p2/zeichnungen/bild-%d.png" % i, PNG + os.urandom(groesse))
                with self.assertRaisesRegex(sicherung.SicherungsFehler, "ohne Bilder"):
                    h.sicherung_erstellen()
            ohne = sicherung.pruefen(h.sicherung_erstellen(bilder=False))
            self.assertFalse([n for n in ohne if n.endswith(".png")])
            self.assertIn("profile/p2/apps.json", ohne)
            # die eigene Kopie vor dem Einspielen bleibt vollständig und hält das Einspielen nicht auf
            name = sicherung.eigene_sicherung(self.ordner, "t", "2026-12-23T12:00:00")
        with zipfile.ZipFile(os.path.join(self.ordner, "sicherungen", name)) as z:
            self.assertIn("profile/p2/zeichnungen/bild-2.png", z.namelist())

    def test_beschaedigte_datei_macht_die_sicherung_nicht_unbrauchbar(self):
        h = self.familie()
        schreibe(self.ordner, "woche.json", b"{kaputt")
        schreibe(self.ordner, "zeichnungen/kein-bild.png", b"text")
        inhalt = sicherung.pruefen(h.sicherung_erstellen())
        self.assertNotIn("woche.json", inhalt)
        self.assertNotIn("zeichnungen/kein-bild.png", inhalt)
        self.assertIn("zeichnungen/bild-1.png", inhalt)

    def test_neueres_profil_bleibt_und_wird_genannt(self):
        h = self.familie()
        roh = h.sicherung_erstellen()
        h.profile.anlegen({"name": "Drei", "stufe": "kind"})
        with mock.patch("threading.Timer"):
            self.assertIn("unverändert: Drei.", h.sicherung_einspielen(roh))
        inhalt = sicherung.pruefen(roh)
        self.assertEqual(sicherung.passt(self.ordner, inhalt), ["p3"])
        sicherung.einspielen(self.ordner, inhalt, "")
        self.assertEqual([p["name"] for p in self.hub().profile.fuer_eltern()["profile"]], ["Testkind", "Klein", "Drei"])

    def test_ohne_angelegt(self):
        h = self.familie()
        inhalt = sicherung.pruefen(h.sicherung_erstellen())
        v = json.loads(inhalt["profile.json"])
        for p in v["profile"]:
            del p["angelegt"]
        inhalt["profile.json"] = json.dumps(v).encode()
        for _ in range(2):
            sicherung.einspielen(self.ordner, inhalt, "")
        self.assertEqual(len(self.hub().profile.ablage.v["profile"]), 2)


if __name__ == "__main__":
    unittest.main()
