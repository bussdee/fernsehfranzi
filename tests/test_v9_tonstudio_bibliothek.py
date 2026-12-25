"""v9: Meine Musik als Bibliothek - Umzug aus den alten Listen, Abbruch an jeder Stelle, volle Karte, Rückweg auf 8.x, Papierkorb,
Bitten an die Eltern, Rechte und Export."""
import hashlib
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import auftritte, daten, lieder, profile, projekte, rechte  # noqa: E402
from test_81_musikstudio import JETZT, studio_hub, wav_bytes  # noqa: E402

W1, W2, M1 = "w0123456789", "wabcdef0123", "m0123456789"


class Absturz(BaseException):
    """Strom weg: nichts fängt das ab, danach startet ein neuer Hub auf demselben Ordner."""


def abdruck(ordner, *teile):
    """Inhalt aller Dateien der alten Ablagen."""
    aus = {}
    for teil in teile:
        for wo, _, dateien in os.walk(os.path.join(ordner, teil)):
            for n in dateien:
                with open(os.path.join(wo, n), "rb") as f:
                    aus[os.path.relpath(os.path.join(wo, n), ordner)] = hashlib.sha256(f.read()).hexdigest()
    return aus


class Mit(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9-bib-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, self.takt = studio_hub(self.ordner)
        self.ts = self.hub.tonstudio

    def stuecke(self, hub=None):
        """Alle alten Stücke, die über irgendein Projekt erreichbar sind."""
        ts = (hub or self.hub).tonstudio
        return {(t["art"], t["id"]) for p in ts.liste()["projekte"] for t in ts.projekt(p["id"])["teile"]}

    def alle(self):
        return {(x["art"], x["id"]) for x in self.hub._meine_musik_liste()}

    def spur(self, pid, sid=W1, sekunden=0.5, art="mikro", **mehr):
        return self.ts.spur_speichern(dict({"projekt": pid, "id": sid, "name": "Bass", "art": art, "versatz_ms": "-120.5"}, **mehr), wav_bytes(sekunden, 32000))


class Umzug(Mit):
    def test_alles_kommt_mit_und_bleibt_wo_es_war(self):
        vorher = abdruck(self.ordner, "lieder", "auftritte") | {"text": daten.lies_json(os.path.join(self.ordner, "liederbuch.json"))}
        l = self.ts.liste()
        self.assertEqual(self.stuecke(), self.alle())
        self.assertEqual({p["titel"] for p in l["projekte"]}, {"Mein großes Lied", "Alle meine Katzen", "Entchen", "Meine Klänge"})
        gross = next(p for p in l["projekte"] if p["titel"] == "Mein großes Lied")
        self.assertEqual({t["art"] for t in self.ts.projekt(gross["id"])["teile"]}, {"song", "takt"}, "der Takt kommt mit seinem Lied")
        self.assertEqual(vorher, abdruck(self.ordner, "lieder", "auftritte") | {"text": daten.lies_json(os.path.join(self.ordner, "liederbuch.json"))},
                         "8.x findet nach einem Rückweg jede Datei unverändert vor")
        zweites = self.ts.liste()
        self.assertEqual(l, zweites, "wiederholt sich ohne Änderung")

    def test_ohne_oeffnen_kein_ordner_und_leer_schreibt_nichts(self):
        self.assertFalse(os.path.exists(projekte.ordner(self.ordner)), "der Umzug läuft erst, wenn jemand die Musik öffnet")
        leer = tempfile.mkdtemp(prefix="ff-v9-leer-")
        self.addCleanup(shutil.rmtree, leer, True)
        projekte.abgleichen(leer, [], JETZT)
        self.assertEqual(os.listdir(leer), [])

    def test_abbruch_bei_jedem_schreibschritt(self):
        echt = os.replace
        for nr in range(1, 4):
            rest = [nr]

            def kaputt(von, nach):
                rest[0] -= 1
                if rest[0] == 0:
                    raise Absturz()
                return echt(von, nach)
            shutil.rmtree(projekte.ordner(self.ordner), ignore_errors=True)
            with mock.patch("os.replace", kaputt):
                try:
                    self.ts.liste()
                except Absturz:
                    pass
            self.assertEqual(self.stuecke(), self.alle(), "nach Abbruch %d ist alles da" % nr)
            self.assertEqual(len(self.ts.liste()["projekte"]), 4, "und nichts doppelt")

    def test_volle_karte_beim_umzug(self):
        with mock.patch.object(daten, "schreibe_json", side_effect=OSError(28, "voll")):
            l = self.ts.liste()
            self.assertTrue(l["umzug_offen"])
            self.assertEqual(len(l["projekte"]), 4, "anhören geht auch mit voller Karte")
        self.assertFalse(self.ts.liste()["umzug_offen"])

    def test_verzeichnis_kaputt(self):
        pid = self.ts.neu({"titel": "Rockt"})["id"]
        self.spur(pid)
        pfad = os.path.join(projekte.ordner(self.ordner), "projekte.json")
        with open(pfad, "w") as f:
            f.write("{halb")
        p = self.ts.projekt(pid)                                    # der vorige Stand kennt das Lied, die Spur findet sich als Datei
        self.assertEqual((p["titel"], len(p["spuren"])), ("Rockt", 1))
        for n in ("projekte.json", "projekte.json.sicher"):
            with open(os.path.join(projekte.ordner(self.ordner), n), "w") as f:
                f.write("Müll")
        namen = {p["titel"]: p for p in self.ts.liste()["projekte"]}
        self.assertEqual(namen[projekte.GEFUNDEN]["spuren"], 1, "beide Verzeichnisse weg: aus den Dateien neu aufgebaut")
        self.assertEqual(self.stuecke(), self.alle())

    def test_neuere_version_wird_nicht_ueberschrieben(self):
        pfad = os.path.join(projekte.ordner(self.ordner), "projekte.json")
        daten.schreibe_json(pfad, {"schema": 99, "was": "anderes"})
        with self.assertRaises(ValueError):
            self.ts.liste()
        self.assertEqual(daten.lies_json(pfad)["schema"], 99)

    def test_rueckweg_und_wieder_vor(self):
        """8.x schreibt nur die alten Listen: Neues von dort kommt dazu, dort Gelöschtes verschwindet, die Projekte bleiben."""
        pid = self.ts.neu({"titel": "Rockt"})["id"]
        self.spur(pid)
        self.ts.liste()
        o = self.hub.lieder_ordner()
        neu = lieder.lied_speichern(o, {"name": "Aus 8.x", "tempo": 100, "spuren": [{"klang": "ein:bass", "schritte": "x......."}]}, JETZT)
        lieder.song_loeschen(o, "s1")
        self.assertIn("Aus 8.x", {p["titel"] for p in self.ts.liste()["projekte"]})
        self.assertIn(("takt", neu["id"]), self.stuecke())
        self.assertEqual(self.stuecke(), self.alle())
        self.assertEqual(len(self.ts.projekt(pid)["spuren"]), 1)


class NichtsGehtVerloren(Mit):
    def test_dreizehnter_auftritt(self):
        for i in range(auftritte.AUFTRITTE_MAX + 3):
            self.hub.auftritt_speichern(b"OggS" + bytes([i]) * 50, "Lied %d" % i, 10)
        liste, alle = auftritte.liste(self.ordner), auftritte.alle_auftritte(self.ordner)
        self.assertEqual(len(liste), auftritte.AUFTRITTE_MAX, "8.x löscht ab dieser Zahl - so bleibt es darunter")
        self.assertEqual(len(alle), auftritte.AUFTRITTE_MAX + 4)
        self.assertTrue(all(auftritte.datei(self.ordner, x["id"]) for x in alle))

    def test_auftritt_volle_karte_loescht_keinen_alten(self):
        for i in range(auftritte.AUFTRITTE_MAX - 1):
            self.hub.auftritt_speichern(b"OggS" + bytes([i]) * 50, "Lied %d" % i, 10)
        vorher = {x["id"] for x in auftritte.alle_auftritte(self.ordner)}
        with mock.patch.object(auftritte.os, "fsync", side_effect=OSError(28, "voll")), self.assertRaises(OSError):
            self.hub.auftritt_speichern(b"OggS" + bytes(50), "Zu viel", 10)
        self.assertEqual({x["id"] for x in auftritte.alle_auftritte(self.ordner) if auftritte.datei(self.ordner, x["id"])}, vorher)

    def test_auftritt_abbruch_an_jeder_stelle(self):
        for i in range(auftritte.AUFTRITTE_MAX - 1):
            self.hub.auftritt_speichern(b"OggS" + bytes([i]) * 50, "Lied %d" % i, 10)
        echt = os.replace
        for nr in range(1, 6):
            vorher, rest = {x["id"] for x in auftritte.alle_auftritte(self.ordner)}, [nr]

            def kaputt(von, nach):
                rest[0] -= 1
                if rest[0] == 0:
                    raise Absturz()
                return echt(von, nach)
            with mock.patch("os.replace", kaputt):
                try:
                    auftritte.speichern(self.ordner, b"OggS" + bytes(60), "Neu %d" % nr, 5, JETZT + timedelta(minutes=nr))
                except Absturz:
                    pass
            self.ts.liste()
            da = {x["id"] for x in auftritte.alle_auftritte(self.ordner) if auftritte.datei(self.ordner, x["id"])}
            self.assertLessEqual(vorher, da, "Abbruch %d" % nr)

    def test_aufnahmen_ueber_der_grenze(self):
        self.hub.aufnahmen_grenze_setzen(5)
        ids = ["a1"] + [self.hub.lied_aufnahme_speichern(wav_bytes(0.2 + i / 10), "Klang %d" % i)["id"] for i in range(7)]
        self.assertEqual(len(set(ids)), 8, "Kennungen werden nie neu vergeben - Takte spielen sonst den falschen Klang")
        o = self.hub.lieder_ordner()
        self.assertEqual(len(lieder.aufnahmen(o)), 5)
        self.assertTrue(all(lieder.aufnahme_pfad(o, a) for a in ids), "auch die älteren bleiben spielbar")
        self.assertLessEqual({("aufnahme", a) for a in ids}, self.stuecke())
        self.hub.lied_aufnahme_loeschen(ids[0])
        self.assertIsNone(lieder.aufnahme_pfad(o, ids[0]))

    def test_aufnahme_strom_weg_vor_der_liste(self):
        with mock.patch.object(lieder, "_schreibe", side_effect=Absturz()), self.assertRaises(Absturz):
            self.hub.lied_aufnahme_speichern(wav_bytes(1.0), "Verloren?")
        self.ts.liste()
        self.assertIn("Wiedergefunden", {x["name"] for x in lieder.aufnahmen(self.hub.lieder_ordner())})


class Spuren(Mit):
    def setUp(self):
        super().setUp()
        self.pid = self.ts.neu({"titel": "  Mein   Rocksong "})["id"]

    def test_aufnehmen_aendern_mischen(self):
        self.spur(self.pid, "w1111111111", art="begleitung", name="Takte")
        p = self.spur(self.pid)
        self.assertEqual(p["titel"], "Mein Rocksong")
        self.assertEqual([(s["art"], s["versatz_ms"], s["sekunden"]) for s in p["spuren"]], [("begleitung", -120.5, 0.5), ("mikro", -120.5, 0.5)])
        p = self.ts.spur_aendern({"projekt": self.pid, "id": W1, "laut": 0.4, "stumm": True, "von": 0.1, "bis": 0.4, "effekt": "hall"})
        s = p["spuren"][1]
        self.assertEqual((s["laut"], s["stumm"], s["von"], s["bis"], s["effekt"]), (0.4, True, 0.1, 0.4, "hall"))
        for falsch in ({"laut": 9}, {"effekt": "quatsch"}, {"von": 0.4, "bis": 0.41}, {"bis": 99}, {"laut": True}, {"versatz_ms": 5000}):
            with self.assertRaises(ValueError):
                self.ts.spur_aendern(dict({"projekt": self.pid, "id": W1}, **falsch))
        with open(self.ts.ton_pfad(self.pid, W1), "rb") as f:
            self.assertEqual(f.read(), wav_bytes(0.5, 32000), "Schneiden und Effekte ändern die Aufnahme selbst nie")
        p = self.ts.mischung_speichern({"projekt": self.pid, "id": M1}, wav_bytes(1, 32000))
        self.assertEqual([m["name"] for m in p["mischungen"]], ["Mischung 1"])

    def test_zweiter_versuch_legt_nichts_doppelt_an(self):
        self.spur(self.pid)
        self.assertEqual(len(self.spur(self.pid)["spuren"]), 1)

    def test_grenzen(self):
        for i in range(projekte.EIGENE_SPUREN_MAX):
            self.spur(self.pid, "w000000000%d" % i, 0.2)
        with self.assertRaisesRegex(ValueError, "eigene Spuren"):
            self.spur(self.pid, "w0000000009", 0.2)
        for roh in (b"", b"RIFFquatsch", wav_bytes(0.5, 32000)[:-10], b"OggS" + bytes(99)):
            with self.assertRaises(ValueError):
                self.ts.spur_speichern({"projekt": self.pid, "id": W2, "art": "begleitung"}, roh)
        for sid in ("../../x", "w1", "", None):
            with self.assertRaises(ValueError):
                self.ts.spur_speichern({"projekt": self.pid, "id": sid, "art": "begleitung"}, wav_bytes(0.2, 32000))

    def test_volle_karte(self):
        knapp = shutil.disk_usage(self.ordner)._replace(free=projekte.RESERVE_BYTES)
        with mock.patch.object(projekte.shutil, "disk_usage", return_value=knapp), self.assertRaisesRegex(projekte.VollFehler, "fast voll"):
            self.spur(self.pid)
        with mock.patch.object(projekte.os, "fsync", side_effect=OSError(28, "voll")), self.assertRaises(projekte.VollFehler):
            self.spur(self.pid)
        self.assertEqual([n for n in os.listdir(os.path.join(projekte.ordner(self.ordner), self.pid)) if n.endswith(".neu")], [])
        self.assertEqual(self.ts.projekt(self.pid)["spuren"], [])
        with mock.patch.object(daten, "schreibe_json", side_effect=OSError(28, "voll")), self.assertRaises(projekte.VollFehler):
            self.spur(self.pid)                                      # die Tondatei liegt schon, nur das Verzeichnis passt nicht mehr
        self.assertEqual(len(self.spur(self.pid)["spuren"]), 1, "„Noch mal speichern“ macht daraus genau eine Spur")

    def test_strom_weg_zwischen_datei_und_verzeichnis(self):
        with mock.patch.object(projekte, "_schreibe", side_effect=Absturz()), self.assertRaises(Absturz):
            self.spur(self.pid)
        s = self.ts.projekt(self.pid)["spuren"]
        self.assertEqual([(x["id"], x["name"]) for x in s], [(W1, projekte.GEFUNDEN)])

    def test_papierkorb(self):
        self.spur(self.pid)
        self.assertEqual(self.ts.ton_loeschen({"projekt": self.pid, "id": W1})["spuren"], [])
        self.assertEqual([x["id"] for x in self.ts.liste()["papierkorb"]], [W1])
        self.ts.zurueckholen({"id": W1})
        self.assertEqual(len(self.ts.projekt(self.pid)["spuren"]), 1)
        self.ts.ton_loeschen({"projekt": self.pid, "id": W1})
        self.hub.uhr.jetzt += timedelta(days=projekte.PAPIERKORB_TAGE + 1)
        self.assertEqual(self.ts.liste()["papierkorb"], [])
        self.assertEqual(os.listdir(os.path.join(projekte.ordner(self.ordner), "papierkorb")), [])

    def test_neue_begleitung_ersetzt_die_alte(self):
        self.spur(self.pid, "w1111111111", art="begleitung")
        p = self.spur(self.pid, "w2222222222", art="begleitung")
        self.assertEqual([s["id"] for s in p["spuren"]], ["w2222222222"])
        self.assertEqual([x["id"] for x in self.ts.liste()["papierkorb"]], ["w1111111111"])

    def test_ganzes_lied_loeschen_nur_mit_ja_der_eltern(self):
        self.spur(self.pid)
        with self.assertRaises(ValueError):
            self.ts.leer_loeschen({"id": self.pid})
        b = self.hub.meine_musik_bitte({"art": "projekt", "id": self.pid})
        self.assertEqual(b["titel"], "Mein Rocksong")
        self.assertTrue(self.ts.projekt(self.pid)["bitte"])
        self.hub.meine_musik_entscheiden(b["nr"], True)
        self.assertNotIn(self.pid, {p["id"] for p in self.ts.liste()["projekte"]})
        self.assertEqual([x["id"] for x in self.ts.liste()["papierkorb"]], [W1], "30 Tage lang lässt es sich noch zurückholen")
        self.ts.zurueckholen({"id": W1})
        self.assertIn("Mein Rocksong", {p["titel"] for p in self.ts.liste()["projekte"]})

    def test_geteilter_takt_bleibt(self):
        gross = next(p for p in self.ts.liste()["projekte"] if p["titel"] == "Mein großes Lied")
        zweites = self.hub.lied_song_speichern({"name": "Noch eins", "folge": [self.takt["id"]], "projekt": self.pid})
        self.ts.projekt_loeschen(gross["id"])
        self.assertIn(self.takt["id"], {x["id"] for x in lieder.lieder(self.hub.lieder_ordner())})
        self.assertIn(zweites["id"], {x["id"] for x in lieder.songs(self.hub.lieder_ordner())})

    def test_neues_stueck_landet_im_lied(self):
        t = self.hub.lied_speichern({"name": "Beat", "tempo": 90, "projekt": self.pid, "spuren": [{"klang": "ein:bass", "schritte": "x......."}]})
        e = self.hub.auftritt_speichern(b"OggS" + bytes(80), "Mein Rocksong", 30, projekt=self.pid)
        self.assertEqual({(x["art"], x["id"]) for x in self.ts.projekt(self.pid)["teile"]}, {("takt", t["id"]), ("auftritt", e["id"])})
        self.assertEqual(sum(("takt", t["id"]) in {(x["art"], x["id"]) for x in self.ts.projekt(p["id"])["teile"]} for p in self.ts.liste()["projekte"]), 1)
        self.hub.lied_loeschen(t["id"])
        self.assertEqual({x["art"] for x in self.ts.projekt(self.pid)["teile"]}, {"auftritt"})


class RechteUndExport(Mit):
    def test_gehoert_der_person(self):
        self.assertLessEqual({"projekte", "uebung.json"}, profile.PERSON_DATEIEN)

    def test_teilen_nur_jugend_und_erwachsene(self):
        for stufe, darf in (("klein", False), ("kind", False), ("jugend", True), ("erwachsen", True)):
            self.assertEqual(rechte.pruefe({"stufe": stufe}, "musik_teilen").erlaubt, darf, stufe)
        self.assertEqual(rechte.aktion_fuer("POST", "/api/musik/teilen"), "musik_teilen")

    def test_code_gilt_kurz_und_fuer_eine_datei(self):
        pid = self.ts.neu({"titel": "Über/uns: \"live\""})["id"]
        self.spur(pid)
        self.hub.lan_adressen = lambda: []
        with self.assertRaisesRegex(ValueError, "Handy-Seite"):
            self.ts.teilen({"art": "ton", "projekt": pid, "id": W1})
        self.hub.lan_adressen = lambda: ["http://tv.test:8766", "http://192.0.2.7:8766"]
        zeit = [1000.0]
        self.hub.monoton = lambda: zeit[0]
        t = self.ts.teilen({"art": "ton", "projekt": pid, "id": W1})
        code = t["adresse"].split("code=")[1]
        self.assertTrue(t["qr"].lstrip().startswith("<"))
        self.hub.system.als_m4a = lambda von, nach: shutil.copyfile(von, nach) and True
        roh, art, name = self.ts.abholen(code)
        self.assertEqual(roh, wav_bytes(0.5, 32000))
        self.assertNotRegex(name, r'[/":]')
        with self.assertRaises(ValueError):
            self.ts.abholen("falsch")
        zeit[0] += 601
        with self.assertRaisesRegex(ValueError, "gilt nicht mehr"):
            self.ts.abholen(code)

    def test_eltern_bekommen_alles_als_datei(self):
        d = self.hub.meine_musik_eltern()
        self.assertEqual({"projekte", "eintraege", "bitten", "ueben", "m4a"} - set(d), set())
        a = auftritte.liste(self.ordner)[0]
        roh, art, name = self.ts.eltern_datei({"art": "auftritt", "id": a["id"]})
        self.assertEqual((roh[:4], art, name), (b"OggS", "audio/ogg", "Entchen.ogg"))
        self.assertEqual(self.ts.eltern_datei({"art": "aufnahme", "id": "a1"})[2], "Lachen.wav")
        for art, kennung in (("ton", "w9999999999"), ("auftritt", "../x"), ("quatsch", "a1")):
            with self.assertRaises(ValueError):
                self.ts.eltern_datei({"art": art, "id": kennung, "projekt": "p1"})


class Einmessen(Mit):
    def test_je_ausgang(self):
        self.assertIsNone(self.ts.einmessung()["ms"])
        self.assertEqual(self.ts.einmessen({"ausgang": "hdmi", "ms": 183.44})["ms"], 183.4)
        self.hub.ton = {"ziel": "klinke", "nr": 1}
        self.assertIsNone(self.ts.einmessung()["ms"], "die Klinke hat eine eigene Verzögerung")
        for falsch in ({"ausgang": "hdmi", "ms": 20}, {"ausgang": "klinke", "ms": -4}, {"ausgang": "klinke", "ms": "20"}, {"ausgang": "klinke", "ms": 5000}):
            with self.assertRaises(ValueError):
                self.ts.einmessen(falsch)
        self.assertEqual(datetime.fromisoformat(daten.lies_json(os.path.join(self.ordner, "einmessung.json"))["hdmi"]["zeit"]), JETZT)


if __name__ == "__main__":
    unittest.main()
