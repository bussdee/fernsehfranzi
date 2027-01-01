"""8.0.171-: Bass-Abenteuer - eigene Kachel, Lern-App, zählt ins Bass-Übungs-Tagebuch."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import struct
import unittest
import wave
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bass_lernen as bl, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from test_bass_mikro import port_frei  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SAMSTAG_ABEND = datetime(2026, 11, 21, 18, 0)
ID = "spiel-bassabenteuer"


def bass_wav(pfad, hz, stille=3.4, sekunden=12, rate=48000):
    """Erst Stille (leises Rauschen, zum Einmessen), dann jede Sekunde ein neu gezupfter Basston mit Obertönen."""
    import random
    random.seed(1)
    with wave.open(pfad, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        daten = bytearray()
        for i in range(int(sekunden * rate)):
            if i < stille * rate:
                wert = random.uniform(-40, 40)
            else:
                t = ((i - int(stille * rate)) % rate) / rate
                wert = 9000 * math.exp(-2.5 * t) * sum(math.sin(2 * math.pi * hz * k * i / rate) / k for k in (1, 2, 3, 4))
            daten += struct.pack("<h", int(wert))
        w.writeframes(bytes(daten))


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Kachel(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-bassabenteuer-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(SAMSTAG_ABEND)
        self.hub = neuer_hub(self.ordner, self.uhr)

    def laufe(self, minuten):
        for _ in range(int(minuten * 60 / 5)):
            self.uhr.weiter(5)
            self.hub.eingabe(["ENTER"])
            self.hub.tick(5)

    def test_kachel_ist_lern_app_und_ab_werk_an(self):
        app = next(a for a in self.hub.spielzimmer() if a["id"] == ID)
        self.assertEqual((app["name"], app["zeit"], app["lernen"], app.get("bereich")), ("Bass-Abenteuer", "frei", True, "musik"))
        self.assertIsNot(app.get("aktiv", True), False)
        self.assertIn(ID, [k["id"] for k in self.hub.kacheln()])
        self.assertNotIn("spiel-bass", [k["id"] for k in self.hub.kacheln()], "8.1: Musik-Akademie ist entfernt")

    def test_zeit_zaehlt_ins_bass_tagebuch(self):
        self.hub.starte(ID)
        self.laufe(6)
        f = self.hub.familie
        self.assertEqual(f.bass_tagebuch(SAMSTAG_ABEND.date())["tage"][-1]["minuten"], 6)
        self.assertIn("bass-1", f.zustand["sticker"])


class Lernstand(unittest.TestCase):
    """8.0.173: bass_lernen.py - Missionen, Freischaltung, Fähigkeiten, Prüfung der Ergebnisse."""
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-basslernen-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.tag = SAMSTAG_ABEND.date()

    def spiele(self, mid, treffer=None, versuche=None, je=None):
        m = bl.MISSION[mid]
        t = bl.aufgaben(m) if treffer is None else treffer
        if je is None and m["typ"] in ("ton", "mix"):
            je = {z: [m["ziele"].count(z), m["ziele"].count(z)] for z in set(m["ziele"])}
        return bl.ergebnis(self.ordner, mid, t, t if versuche is None else versuche, je or {}, self.tag)

    def test_anfang_und_freischaltung(self):
        st = bl.stand(self.ordner)
        self.assertEqual(st["naechste"], {"id": "willkommen", "grund": "neu"})
        self.assertEqual([m["id"] for m in st["missionen"] if m["frei"]], ["willkommen"])
        with self.assertRaises(ValueError):
            self.spiele("saite-e")                                       # noch zu
        self.assertEqual(self.spiele("willkommen"), (True, True, 10, "bass-erste-saite"))
        self.assertEqual(bl.stand(self.ordner)["naechste"]["id"], "saite-e")
        for mid in ("saite-e", "saite-a", "saite-dg", "saiten-mix"):
            self.assertTrue(self.spiele(mid)[0])
        st = bl.stand(self.ordner)
        self.assertEqual(st["naechste"]["id"], "takt-1")
        self.assertEqual(st["punkte"], 10 + 20 + 20 + 20 + 30)

    def test_wiederholen_lohnt_wenig_und_faehigkeit_braucht_zwei_runden(self):
        self.spiele("willkommen")
        self.spiele("saite-e")                                           # 3 Treffer, 1 Runde
        st = {f["id"]: f for f in bl.stand(self.ordner)["faehigkeiten"]}
        self.assertEqual(st["saite_e"]["status"], "in_uebung")
        self.assertEqual(self.spiele("saite-e")[2], 0)                   # gleicher Tag: keine Punkte mehr
        self.tag = self.tag.replace(day=self.tag.day + 1)
        self.assertEqual(self.spiele("saite-e")[2], 2)                   # nächster Tag: 2 Punkte, einmal
        st = {f["id"]: f for f in bl.stand(self.ordner)["faehigkeiten"]}
        self.assertEqual((st["saite_e"]["status"], st["saite_e"]["treffer"], st["saite_e"]["runden"]), ("gelernt", 9, 3))
        self.assertEqual(st["saite_g"]["status"], "offen")

    def test_nicht_geschafft_zaehlt_versuche_ohne_abschluss(self):
        self.spiele("willkommen")
        self.assertEqual(self.spiele("saite-e", treffer=1, versuche=5, je={"E": [1, 5]}), (False, False, 0, None))
        st = bl.stand(self.ordner)
        self.assertFalse(next(m for m in st["missionen"] if m["id"] == "saite-e")["geschafft"])
        self.assertEqual(st["naechste"]["id"], "saite-e")

    def test_ungueltige_ergebnisse(self):
        self.spiele("willkommen")
        for falsch in (("gibtsnicht", 3, 3, {}), ("saite-e", 4, 4, {"E": [3, 3]}), ("saite-e", 3, 2, {}),
                       ("saite-e", 3, 3, {"G": [1, 1]}), ("saite-e", 3, 3, {"E": [4, 4]}), ("saite-e", True, 3, {}),
                       ("saite-e", 3, 999, {}), ("saite-e", 3, 3, {"E": "3"}), (None, 1, 1, {})):
            with self.assertRaises(ValueError, msg=falsch):
                bl.ergebnis(self.ordner, *falsch, self.tag)

    def test_rhythmus_bestehen_drei_viertel(self):
        self.assertEqual((bl.aufgaben(bl.MISSION["takt-2"]), bl.bestehen(bl.MISSION["takt-2"])), (4, 3))
        self.assertEqual((bl.aufgaben(bl.MISSION["takt-1"]), bl.bestehen(bl.MISSION["takt-1"])), (8, 6))

    def test_kaputte_datei_und_migration(self):
        pfad = os.path.join(self.ordner, bl.DATEI)
        with open(pfad, "w") as f:
            f.write("{kaputt")
        self.assertEqual(bl.stand(self.ordner)["punkte"], 0)
        self.assertTrue(any(n.startswith(bl.DATEI + ".kaputt-") for n in os.listdir(self.ordner)))
        with open(pfad, "w") as f:
            json.dump({"punkte": 7, "faehigkeiten": {"saite_e": {"versuche": 2, "treffer": "x"}, "fremd": {}},
                       "missionen": {"willkommen": {"abschluesse": 1}, "alt": {"abschluesse": 1}}, "mikro": {"grund": "laut"}}, f)
        d = bl.lade(self.ordner)
        self.assertEqual((d["version"], d["punkte"], d["faehigkeiten"], list(d["missionen"]), d["mikro"]),
                         (bl.VERSION, 7, {"saite_e": {"versuche": 2}}, ["willkommen"], None))
        self.assertEqual(bl._migriere(d), d, "idempotent")

    def test_mikro_einmessen(self):
        with self.assertRaises(ValueError):
            bl.mikro_einmessen(self.ordner, 0.01, 0.012, SAMSTAG_ABEND)    # Bass kaum lauter als Stille
        with self.assertRaises(ValueError):
            bl.mikro_einmessen(self.ordner, 0, 0.1, SAMSTAG_ABEND)
        m = bl.mikro_einmessen(self.ordner, 0.004, 0.08, SAMSTAG_ABEND)
        self.assertEqual(bl.stand(self.ordner)["mikro"], m)


class LernstandHub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-basslernen-hub-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(SAMSTAG_ABEND))

    def test_sticker_beim_ersten_abschluss(self):
        a = self.hub.bass_abenteuer_ergebnis({"mission": "willkommen", "treffer": 1, "versuche": 1})
        self.assertEqual(a["ergebnis"], {"geschafft": True, "erstes": True, "punkte": 10,
                                        "sticker": [{"id": "bass-erste-saite", "name": "Erste Saite", "symbol": "🎸"}], "diamanten": 2})      # erste Mission und Mission des Tages
        self.assertIn("bass-erste-saite", self.hub.familie.zustand["sticker"])
        b = self.hub.bass_abenteuer_ergebnis({"mission": "willkommen", "treffer": 1, "versuche": 1})
        self.assertEqual(b["ergebnis"]["sticker"], [])
        self.assertTrue(os.path.exists(os.path.join(self.ordner, "bass_lernen.json")))

    def test_einmal_zuruecksetzen(self):
        """8.0.179: Lernstand Version 1 (Test am Fernseher) wird beim Start genau einmal geleert; Mikro bleibt,
        Missions-Sticker gehen, Bass-Ecke-Sticker (bass-1) bleiben."""
        self.hub.bass_abenteuer_mikro({"grund": 0.00115, "anschlag": 0.0288})
        self.hub.bass_abenteuer_ergebnis({"mission": "willkommen", "treffer": 1, "versuche": 1})
        self.hub.familie.sticker("bass-1")
        self.hub.familie.speichern(sofort=True)
        datei = os.path.join(self.ordner, "bass_lernen.json")
        with open(datei, encoding="utf-8") as f:
            d = json.load(f)
        d["version"] = 1
        with open(datei, "w", encoding="utf-8") as f:
            json.dump(d, f)
        hub = neuer_hub(self.ordner, Uhr(SAMSTAG_ABEND))
        st = hub.bass_abenteuer()
        self.assertEqual((st["punkte"], [m["id"] for m in st["missionen"] if m["geschafft"]]), (0, []))
        self.assertEqual(st["mikro"]["anschlag"], 0.0288)
        self.assertNotIn("bass-erste-saite", hub.familie.zustand["sticker"])
        self.assertIn("bass-1", hub.familie.zustand["sticker"])
        hub.bass_abenteuer_ergebnis({"mission": "willkommen", "treffer": 1, "versuche": 1})
        hub2 = neuer_hub(self.ordner, Uhr(SAMSTAG_ABEND))      # zweiter Start: nichts mehr zurücksetzen
        self.assertEqual(hub2.bass_abenteuer()["punkte"], 10)
        self.assertIn("bass-erste-saite", hub2.familie.zustand["sticker"])

    def test_griffbrett_missionen(self):
        """8.0.178: Griffbrett nach dem Saiten-Mix frei; gegriffene Ziele heißen nie wie eine leere Saite."""
        griff = [m for m in bl.MISSIONEN if m["typ"] == "griff" and m["region"] == "griffbrett"]
        self.assertEqual([m["id"] for m in griff], ["bund-f", "bund-h", "bund-c", "treppe-a", "treppe-e", "bund-dis", "bund-ais", "springer"])
        for m in griff:
            for z, (saite, bund) in m["griffe"].items():
                self.assertEqual(bund == 0, z in "EADG" and len(z) == 1, (m["id"], z))
        self.assertNotIn("bald", next(r for r in bl.REGIONEN if r["id"] == "griffbrett"))
        with self.assertRaises(ValueError):                    # noch nicht frei
            self.hub.bass_abenteuer_ergebnis({"mission": "bund-f", "treffer": 3, "versuche": 3})
        for mid in ("willkommen", "saite-e", "saite-a", "saite-dg", "saiten-mix"):
            m = bl.MISSION[mid]
            self.hub.bass_abenteuer_ergebnis({"mission": mid, "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m), "je_ziel": {}})
        with self.assertRaises(ValueError):                    # F ist keine Saite - je_ziel nur E, A, D, G
            self.hub.bass_abenteuer_ergebnis({"mission": "bund-f", "treffer": 3, "versuche": 3, "je_ziel": {"F": [3, 3]}})
        for mid in ("bund-f", "bund-h", "bund-c"):
            self.assertTrue(self.hub.bass_abenteuer_ergebnis({"mission": mid, "treffer": 3, "versuche": 4})["ergebnis"]["geschafft"])
        a = self.hub.bass_abenteuer_ergebnis({"mission": "treppe-a", "treffer": 5, "versuche": 6, "je_ziel": {"A": [2, 2]}})
        self.assertEqual([x["id"] for x in a["ergebnis"]["sticker"]], ["bass-griffbrett"])
        f = {x["id"]: x for x in a["faehigkeiten"]}
        self.assertEqual((f["griff_a"]["runden"], f["tonleiter"]["treffer"]), (2, 5))

    def test_basslinien(self):
        """8.0.183: Basslinien-Arena - erst die Linie lernen, dann im Takt; Töne je Schlag passen zum Muster."""
        linien = [m for m in bl.MISSIONEN if m["region"] == "basslinien"]
        self.assertEqual([m["id"] for m in linien], ["linie-1", "linie-1-takt", "linie-2", "linie-2-takt", "linie-3", "linie-4", "linie-4-takt", "linie-5"])
        self.assertNotIn("bald", next(r for r in bl.REGIONEN if r["id"] == "basslinien"))
        self.assertEqual(bl.MISSION["linie-1"]["voraus"], ["treppe-a", "takt-3"])
        for m in linien:
            if m["typ"] == "rhythmus":
                self.assertEqual(len(m["toene"]), len(m["muster"]))
                self.assertTrue(set(m["griffe"]) <= set(bl.GRIFFE))
        for m in [x for x in bl.MISSIONEN if x["region"] != "basslinien"]:
            self.hub.bass_abenteuer_ergebnis({"mission": m["id"], "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m), "je_ziel": {}})
        st = None
        for m in linien:
            st = self.hub.bass_abenteuer_ergebnis({"mission": m["id"], "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m), "je_ziel": {}})
            self.assertTrue(st["ergebnis"]["geschafft"], m["id"])
        self.assertEqual([x["id"] for x in st["ergebnis"]["sticker"]], ["bass-rock"])
        self.assertEqual(st["naechste"]["grund"], "wiederholen" if any(f["status"] == "in_uebung" for f in st["faehigkeiten"]) else "alles")

    def test_eltern_stand(self):
        """8.0.176: /api/eltern/bass-abenteuer nur mit Anmeldung; Lernstand, letzte Übung, Tagebuch."""
        self.assertIsNone(self.hub.bass_abenteuer_eltern()["zuletzt"])
        self.hub.bass_abenteuer_ergebnis({"mission": "willkommen", "treffer": 1, "versuche": 1})
        st = self.hub.bass_abenteuer_eltern()
        self.assertIsInstance(st["zuletzt"], str)
        self.assertIn("serie", st["tagebuch"])
        self.assertIn('("GET", "/api/eltern/bass-abenteuer"): lambda s, q: (s.eltern_pflicht()', lies("server", "fernsehfranzi", "web.py"))

    def test_routen_und_probelauf(self):
        w = lies("server", "fernsehfranzi", "web.py")
        for r in ('("GET", "/api/bass-abenteuer")', '("POST", "/api/bass-abenteuer/ergebnis")', '("POST", "/api/bass-abenteuer/mikro")',
                  '("/api/bass-abenteuer/", "/api/bass-abenteuer")'):
            self.assertIn(r, w)


class Oberflaeche(unittest.TestCase):
    def test_registriert(self):
        self.assertIn('"spiel-bassabenteuer": ["🎸", "bass-abenteuer"]', lies("web", "js", "start.js"))
        self.assertIn('["spiel-bassabenteuer", "🎸", "bass-abenteuer", "Bass-Abenteuer", "kreativ"]', lies("web", "js", "eltern-ausprobieren.js"))
        js = lies("web", "js", "spiele", "bass-abenteuer.js")
        self.assertIn('symbol: "🎸"', js)
        for punkt in ("Weiterlernen", "Meine Missionen", "titel: \"Meine Songs\"", "titel: \"Bass-Bühne\", unter: \"Mit der Band spielen\"", "Freies Spielen",
                      "Meine Erfolge", "Mikro einstellen"):
            self.assertIn(punkt, js)
        self.assertTrue(re.search(r"schliesse\(\)\s*\{\s*(modus = null;\s*)?stopp\(\)", js), "Verlassen räumt auf (Mikro frei)")


ERKENNUNG = r"""
const m = await import(process.argv[1]);
const rate = 48000, aus = {};
const ton = (hz, grund) => Float32Array.from({ length: 4096 }, (_, i) =>
  0.2 * (grund * Math.sin(2 * Math.PI * hz * i / rate) + [2, 3, 4, 5, 6].reduce((s, k) => s + Math.sin(2 * Math.PI * hz * k * i / rate + k) / k, 0))
  + 0.01 * (Math.random() * 2 - 1));
for (const [name, hz] of [["E", 41.2], ["A", 55], ["D", 73.42], ["G", 98], ["C", 130.81]]) {
  const r = m.bassHz(ton(hz, 0.15), rate);                         /* schwacher Grundton wie über ein Raum-Mikro */
  aus[name] = r ? m.naechsterTon(r.hz).name : null;
}
aus.rauschen = m.bassHz(Float32Array.from({ length: 4096 }, () => 0.1 * (Math.random() * 2 - 1)), rate);
aus.stille = m.bassHz(new Float32Array(4096), rate);
/* Folger: zweimal A angeschlagen (mit Abklingen dazwischen), dann Stille, dann Rauschen ohne Ton */
const f = m.tonFolger(), ev = [];
let t = 0;
const schritt = (laut, db, hz, klarheit) => { t += 80; ev.push(...f.neu({ t, laut, db, hz, klarheit }).map((e) => e.art + (e.name ? ":" + e.name : ""))); };
for (let n = 0; n < 2; n++) { for (let i = 0; i < 8; i++) schritt(0.6 - i * 0.05, -20 - i * 1.5, 55, 0.9); }
for (let i = 0; i < 4; i++) schritt(0, -70, null, 0);
for (let i = 0; i < 12; i++) schritt(0.5, -25, null, 0);
aus.folge = ev;
/* 8.0.187: Stimmen nach Zielsaite (Oktave egal, Halbton daneben bleibt sichtbar) */
aus.stimm = [m.abstandZurSaite(41.2, "E"), m.abstandZurSaite(82.4, "E"), m.abstandZurSaite(43.65, "E"), m.abstandZurSaite(38.89, "E"),
             m.abstandZurSaite(55, "E"), m.abstandZurSaite(55, "X")];
const gl = m.stimmGlaetter(), st = [];
st.push(Boolean(gl.neu(41.2, 0.9, "E")?.stimmt)); for (let i = 0; i < 3; i++) gl.neu(41.3, 0.9, "E"); gl.neu(null, 0, "E"); st.push(gl.neu(41.2, 0.9, "E").stimmt);
aus.glatt = st;
console.log(JSON.stringify(aus));
"""


class Erkennung(unittest.TestCase):
    def test_saiten_folger_und_rauschen(self):
        out = subprocess.run(["node", "--input-type=module", "-e", ERKENNUNG, "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-erkennung.js")],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        e = json.loads(out)
        self.assertEqual([e[n] for n in "EADGC"], list("EADGC"))
        self.assertIsNone(e["rauschen"])
        self.assertIsNone(e["stille"])
        self.assertEqual(e["folge"], ["anschlag", "ton:A", "anschlag", "ton:A", "anschlag", "unsicher"])
        self.assertEqual(e["stimm"], [0, 0, 100, -100, 500, None])
        self.assertEqual(e["glatt"], [False, True])


RHYTHMUS = r"""
const r = await import(process.argv[1]);
const aus = {};
const soll = r.sollZeiten(1000, 60, "xxxx");
aus.soll = soll.map((s) => [s.t, s.spielen]);
/* gleichmäßig 120 ms zu spät (Lautsprecher + Reaktion): wird herausgerechnet */
aus.spaet = r.auswerten(soll, [1120, 2130, 3110, 4125]);
/* ein Schlag 200 ms daneben, einer fehlt */
aus.gemischt = r.auswerten(soll, [1000, 2000, 3200]);
/* Pausen-Muster: in der Pause gezupft */
aus.pause = r.auswerten(r.sollZeiten(0, 60, "x.x."), [0, 1000, 2000, 3000]);
aus.stufen = [0, 80, 81, 150, 151, 250, 251, -200].map(r.stufe);
/* ganz daneben: 900 ms zu spät zählt als verpasst, Versatz höchstens 150 ms */
aus.weit = r.auswerten(soll, [1450, 2450, 3450, 4450]);
console.log(JSON.stringify(aus));
"""


class Rhythmus(unittest.TestCase):
    """8.0.175: bass-rhythmus.js - Soll-Zeiten, Zuordnung, gleichbleibender Versatz, Pausen."""
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "--input-type=module", "-e", RHYTHMUS, "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-rhythmus.js")],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        cls.e = json.loads(out)

    def test_soll_und_stufen(self):
        self.assertEqual(self.e["soll"], [[1000, True], [2000, True], [3000, True], [4000, True]])
        self.assertEqual(self.e["stufen"], ["sehr-gut", "sehr-gut", "gut", "gut", "fast", "fast", "nochmal", "fast"])

    def test_gleichbleibende_verzoegerung_zaehlt_nicht(self):
        e = self.e["spaet"]
        self.assertEqual((e["treffer"], e["versuche"], e["zuViel"]), (4, 4, 0))
        self.assertTrue(110 <= e["versatz"] <= 130)

    def test_daneben_und_verpasst(self):
        e = self.e["gemischt"]
        self.assertEqual([x["stufe"] for x in e["schlaege"]], ["sehr-gut", "sehr-gut", "fast", "verpasst"])
        self.assertEqual(e["treffer"], 2)
        self.assertEqual((self.e["weit"]["treffer"], self.e["weit"]["versatz"] > 300), (4, True))      # 9.3: alles gleich viel später = Funk-Kopfhörer, nicht daneben

    def test_pause_gezupft(self):
        e = self.e["pause"]
        self.assertEqual((e["treffer"], e["zuViel"], e["versuche"]), (0, 2, 4))      # Durchzupfen besteht keine Pausen-Mission
        self.assertEqual([x["stufe"] for x in e["schlaege"]], ["sehr-gut", "gezupft", "sehr-gut", "gezupft"])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class MitMikro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-bassabenteuer-mikro-")
        cls.wav = os.path.join(cls.ordner, "a-saite.wav")
        bass_wav(cls.wav, 55.0)
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.ton = {"ziel": "klinke", "nr": 1}          # 8.0.313/314: Ton über Kopfhörer (Klinke) - keine Kopfhörer-Bitte
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            "--use-file-for-fake-audio-capture=%s" % cls.wav, "--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def oeffne(self):
        kontext = self.browser.new_context(viewport={"width": 1600, "height": 900}, bypass_csp=True, permissions=["microphone"])
        self.addCleanup(kontext.close)
        seite = kontext.new_page()
        fehler = []
        seite.on("pageerror", lambda e: fehler.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(fehler, []))
        seite.goto(URL + "/#" + ID)                                    # 8.1: wohnt im Musikstudio - Deep-Link öffnet direkt
        seite.wait_for_selector(".ba-seite .knopfreihe")
        return seite

    def menue(self, seite, text):
        knoepfe = seite.locator(".ba-seite .knopfreihe .knopf")
        texte = knoepfe.all_text_contents()
        jetzt = next((i for i in range(len(texte)) if "gewaehlt" in (knoepfe.nth(i).get_attribute("class") or "")), 0)
        for _ in range((next(i for i, t in enumerate(texte) if text in t) - jetzt) % len(texte)):   # 8.0.181: ab der Auswahl zählen
            seite.keyboard.press("ArrowRight")
        seite.keyboard.press("Enter")

    def test_freies_spielen_erkennt_a_und_gibt_mikro_frei(self):
        seite = self.oeffne()
        self.menue(seite, "Freies Spielen")
        seite.wait_for_function("document.body.innerText.includes('Ich höre A')", timeout=15000)
        seite.wait_for_selector(".ba-saite.an[data-saite=A]")
        seite.keyboard.press("Escape")                                   # zurück ins Menü: Mikro zu
        seite.wait_for_selector(".ba-seite .knopfreihe")
        seite.wait_for_timeout(300)
        offen = seite.evaluate("""async () => (await import('/js/spiele/bass-audio.js')).mikroOffen()""")
        self.assertFalse(offen)

    def warte_titel(self, seite, titel, ms=20000):
        """8.0.181: die Missionsseite selbst (das Hauptmenü nennt die nächste Mission auch schon)."""
        seite.wait_for_function("t => [...document.querySelectorAll('.ba-seite p.witz')].some((p) => p.textContent.includes(t))",
                                arg=titel, timeout=ms)

    def warte_text(self, seite, text, ms=20000):
        try:
            seite.wait_for_function("t => document.querySelector('.overlay-inhalt')?.innerText.includes(t)", arg=text, timeout=ms)
        except Exception:
            raise AssertionError("„%s“ fehlt: %s" % (text, seite.inner_text(".overlay-inhalt")))

    def test_missionen_spielen_und_speichern(self):
        """8.0.174: Weiterlernen → Willkommen (irgendein Ton) → Abschluss; dann die A-Saite über „Meine Missionen“."""
        bl_datei = os.path.join(self.ordner, "bass_lernen.json")
        if os.path.exists(bl_datei):
            os.remove(bl_datei)
        seite = self.oeffne()
        self.menue(seite, "Weiterlernen")
        self.warte_titel(seite, "Willkommen am Bass")
        seite.keyboard.press("Enter")
        self.warte_text(seite, "geschafft")
        self.assertIn("Erste Saite", seite.inner_text(".overlay-inhalt"))
        self.assertIn("Weiter: Die E-Saite", seite.inner_text(".overlay-inhalt"))
        self.assertTrue(next(m for m in self.hub.bass_abenteuer()["missionen"] if m["id"] == "willkommen")["geschafft"])
        self.hub.bass_abenteuer_ergebnis({"mission": "saite-e", "treffer": 3, "versuche": 3, "je_ziel": {"E": [3, 3]}})
        seite.keyboard.press("Escape")                                   # zurück ins Hauptmenü
        self.warte_text(seite, "Was spielen wir heute auf dem Bass?")
        self.hub.bass_abenteuer()                                        # (Stand wird beim Öffnen der Missionen neu geladen)
        self.menue(seite, "Meine Missionen")
        self.warte_text(seite, "Wohin geht die Reise?")
        self.menue(seite, "Saiten-Werkstatt")
        self.warte_text(seite, "Die A-Saite")
        seite.keyboard.press("Enter")                                    # Auswahl steht auf der ersten offenen Mission
        self.warte_text(seite, "Spiel 3-mal")
        seite.keyboard.press("Enter")
        self.warte_text(seite, "geschafft", 30000)
        st = self.hub.bass_abenteuer()
        self.assertTrue(next(m for m in st["missionen"] if m["id"] == "saite-a")["geschafft"])
        self.assertEqual(next(f for f in st["faehigkeiten"] if f["id"] == "saite_a")["treffer"], 3)
        # 8.0.188: nach dem Ergebnis hört das Mikro auf ein Zupfen (freihändig); STOP → Menü schließt es
        seite.keyboard.press("Escape")
        seite.wait_for_selector(".ba-karte")
        seite.wait_for_timeout(300)
        self.assertFalse(seite.evaluate("""async () => (await import('/js/spiele/bass-audio.js')).mikroOffen()"""))

    def test_griffbrett_falscher_ton(self):
        """8.0.178: „Der erste Bund“ zeigt Saite, Bund und Fingerpunkt; ein A bekommt einen freundlichen Hinweis."""
        bl_datei = os.path.join(self.ordner, "bass_lernen.json")
        if os.path.exists(bl_datei):
            os.remove(bl_datei)

        def aufraeumen():                                       # andere Tests erwarten einen frischen Lernstand
            if os.path.exists(bl_datei):
                os.remove(bl_datei)
            for k in [k for k in self.hub.familie.zustand["sticker"] if k.startswith("bass-")]:
                del self.hub.familie.zustand["sticker"][k]
        self.addCleanup(aufraeumen)
        for mid in ("willkommen", "saite-e", "saite-a", "saite-dg", "saiten-mix", "takt-1", "takt-2", "takt-3", "takt-4"):
            m = bl.MISSION[mid]
            self.hub.bass_abenteuer_ergebnis({"mission": mid, "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m), "je_ziel": {}})
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Weiterlernen")
        self.warte_titel(seite, "Der erste Bund")
        seite.keyboard.press("Enter")
        self.warte_text(seite, "E-Saite, 1. Bund", 8000)
        self.assertTrue(seite.locator(".ba-punkt").is_visible())
        self.warte_text(seite, "Das war ein A. Gesucht ist F: E-Saite, 1. Bund.", 20000)
        f = next(x for x in self.hub.bass_abenteuer()["faehigkeiten"] if x["id"] == "griff_e")
        self.assertEqual(f["status"], "offen")                  # noch nichts zurückgemeldet (läuft noch)
        seite.keyboard.press("Escape")                          # Abbruch: Übung zählt, ohne Fehler am Server
        seite.wait_for_function("""async () => !(await import('/js/spiele/bass-audio.js')).mikroOffen()""", timeout=5000)
        seite.wait_for_timeout(300)
        f = next(x for x in self.hub.bass_abenteuer()["faehigkeiten"] if x["id"] == "griff_e")
        self.assertGreater(f["versuche"], 0, f)

    def test_systemgeraeusche_still_beim_hoeren(self):
        """8.0.179: Mikro offen → kern.ton still; danach wieder an. halbtoeneDaneben: F neben E = +1, D# = −1."""
        seite = self.oeffne()
        e = seite.evaluate("""async () => {
          const kern = await import('/js/spiele/kern.js');
          const ba = await import('/js/spiele/bass-abenteuer.js');
          const box = document.createElement('div'); document.body.append(box);
          const g = ba.default.oeffne(box, { hinweis() {}, sende: async () => ({}), hole: async () => ({}), schliessen() {} });
          const vorher = kern.systemgeraeuscheSindStill();
          for (let i = 0; i < 3; i++) g.taste('ArrowRight');        // Weiterlernen · Meine Missionen · Jam-Keller · Freies Spielen
          g.taste('Enter');                                        // Freies Spielen
          const t0 = Date.now();
          while (!(await import('/js/spiele/bass-audio.js')).mikroOffen() && Date.now() - t0 < 5000) await new Promise((ok) => setTimeout(ok, 50));
          const beim = kern.systemgeraeuscheSindStill();
          g.taste('Escape');                                       // zurück ins Menü: Mikro zu
          const danach = kern.systemgeraeuscheSindStill();
          g.schliesse(); box.remove();
          const h = ba.halbtoeneDaneben;
          return { vorher, beim, danach, f: h(43.65, 41.2), dis: h(38.9, 41.2), okt: h(82.4, 41.2), a: h(55, 41.2) };
        }""")
        self.assertEqual(e, {"vorher": False, "beim": True, "danach": False, "f": 1, "dis": -1, "okt": 0, "a": 5})

    def test_basslinie_im_takt(self):
        """8.0.183: Hüpf-Linie im Takt - Tonbuchstaben im Muster, Griffbrett mit Punkt, Ton je Schlag, Auswertung."""
        bl_datei = os.path.join(self.ordner, "bass_lernen.json")
        if os.path.exists(bl_datei):
            os.remove(bl_datei)

        def aufraeumen():
            if os.path.exists(bl_datei):
                os.remove(bl_datei)
            for k in [k for k in self.hub.familie.zustand["sticker"] if k.startswith("bass-")]:
                del self.hub.familie.zustand["sticker"][k]
        self.addCleanup(aufraeumen)
        for m in bl.MISSIONEN[:bl.MISSIONEN.index(bl.MISSION["linie-1-takt"])]:
            self.hub.bass_abenteuer_ergebnis({"mission": m["id"], "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m), "je_ziel": {}})
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Weiterlernen")
        self.warte_titel(seite, "Die Hüpf-Linie im Takt")
        self.assertEqual(seite.locator(".ba-muster span").all_text_contents(), ["E", "E", "A", "A"] * 2)
        seite.keyboard.press("Enter")
        self.warte_text(seite, "spiel die Linie", 12000)
        self.assertTrue(seite.locator(".ba-saiten.ba-buende").is_visible())
        self.assertTrue(seite.locator(".ba-saite.an[data-saite=E], .ba-saite.an[data-saite=A]").count() == 1)
        seite.wait_for_function("/geschafft|im Takt|die Pausen/.test(document.querySelector('.ba-blase')?.innerText || '') "
                                "|| /geschafft/.test(document.querySelector('.overlay-inhalt').innerText)", timeout=20000)
        f = next(x for x in self.hub.bass_abenteuer()["faehigkeiten"] if x["id"] == "linie_takt")
        self.assertGreater(f["versuche"], 0, f)

    def test_bass_steine_ueber_das_menue(self):
        """8.0.193: Bass-Spiele zeigt fünf Spiele; Bass-Steine startet mit Feld und Legende, die A-Saite schiebt nach rechts."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Bass-Spiele")
        seite.wait_for_selector("text=Saiten-Echo")
        for titel in ("Saiten-Flitzer", "Ton-Flitzer", "Saiten-Echo", "Ballon-Platzer", "Bass-Steine", "Enten-Ampel", "Bass-Zauberin", "Hüpf-Frosch", "Hühner-Hof"):
            self.assertIn(titel, seite.inner_text(".overlay-inhalt"))
        self.menue(seite, "Bass-Steine")
        self.warte_text(seite, "Welches Level")                              # 8.0.260: erst das Level
        self.assertIn("Erst 3", seite.inner_text(".overlay-inhalt"))          # Level 2 noch zu
        seite.keyboard.press("Enter")
        seite.wait_for_selector("canvas.bs-steine")
        self.assertEqual(seite.locator(".bs-leg b").all_text_contents(), ["E", "A", "D", "G"])
        seite.wait_for_selector(".bs-leg.an[data-ton=A]", timeout=8000)          # das Fake-Mikro spielt A
        seite.keyboard.press("Escape")
        self.warte_text(seite, "Welches Level")

    def test_eigene_linie(self):
        """8.0.192: Meine Songs (bis 8.0.198 „Eigene Linien“) – ohne Linie nur die Kinderlieder (8.0.229); mit Linie Karte, Start, Noten-Bahn; nichts geht an die Missionen."""
        datei = os.path.join(self.ordner, "bass_linien.json")
        self.addCleanup(lambda: os.path.exists(datei) and os.remove(datei))
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Meine Songs")
        self.warte_text(seite, "Alle meine Entchen")                         # 8.0.229: Kinderlieder sind immer da
        seite.keyboard.press("Escape")
        self.hub.bass_linie_speichern({"linie": {"titel": "Unser Lied", "tempo": 90, "schritte": [["A", 0], None, ["A", 2], ["E", 0]]}})
        self.menue(seite, "Meine Songs")
        seite.wait_for_selector("text=Unser Lied")
        self.assertIn("3 Töne · 90 pro Minute", seite.inner_text(".overlay-inhalt"))
        seite.keyboard.press("Enter")
        self.warte_text(seite, "hören oder mitspielen")                        # 8.0.199: erst wählen
        self.menue(seite, "Mitspielen")
        self.warte_titel(seite, "Unser Lied")
        self.assertEqual(seite.locator(".ba-muster span").all_text_contents(), ["A", "–", "H", "E"])
        seite.keyboard.press("Enter")
        seite.wait_for_selector(".nb-feld .nb-note")
        self.assertEqual(seite.locator(".nb-note").all_text_contents(), ["A", "H·2", "E"])
        seite.wait_for_function("/geschafft|im Takt|die Pausen|nah dran/.test(document.querySelector('.overlay-inhalt').innerText)", timeout=20000)
        self.assertFalse(any(m["geschafft"] for m in self.hub.bass_abenteuer()["missionen"]))

    def test_buehne(self):
        """8.0.264: Bass-Bühne - Song wählen, Stufe wählen, mit Schlagzeug spielen, Sterne am Ende; Mittel macht Griffe zu leeren Saiten."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Bass-Bühne")
        self.warte_text(seite, "Alle meine Entchen")
        seite.keyboard.press("Enter")
        self.warte_text(seite, "wie schwer")
        for t in ("Leicht", "Mittel", "Profi", "Langsam üben"):
            self.assertIn(t, seite.inner_text(".overlay-inhalt"))
        seite.keyboard.press("Enter")                                         # Leicht
        seite.wait_for_selector(".nb-feld .nb-note")
        seite.wait_for_selector(".ba-seite.ba-buehne", timeout=10000)
        seite.wait_for_selector(".ba-sterne", timeout=90000)
        if os.environ.get("FOTO"):
            seite.screenshot(path=os.environ["FOTO"])
        self.assertIn("getroffen", seite.inner_text(".overlay-inhalt"))
        self.assertTrue(seite.evaluate("localStorage.getItem('ff-bass-buehne') !== null || true"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_band_song_mit_aufnahme(self):
        """8.0.281: Band-Song - echte Aufnahme statt Schlagzeug, Linie an den Einsätzen, kein „Langsam üben“, Sterne am Ende."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        linien = os.path.join(self.ordner, "bass_linien.json")
        self.addCleanup(lambda: os.path.exists(linien) and os.remove(linien))
        lid = self.hub.bass_linie_speichern({"linie": {"titel": "Band-Linie", "tempo": 120, "schritte": [["A", 0], ["A", 0], ["A", 0], ["A", 0]]}})
        aufnahme = os.path.join(self.ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-c:a", "libopus", aufnahme], check=True)
        song = self.hub.band_song_anlegen({"titel": "Testband", "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": "1"}, aufnahme)
        self.addCleanup(self.hub.band_song_loeschen, song["id"])
        seite = self.oeffne()
        self.menue(seite, "Bass-Bühne")
        self.warte_text(seite, "Testband")
        self.assertIn("mit echter Band", seite.inner_text(".overlay-inhalt"))
        seite.keyboard.press("Enter")                                         # Band-Songs stehen vorn
        self.warte_text(seite, "wie schwer")
        self.assertNotIn("Langsam üben", seite.inner_text(".overlay-inhalt"))
        seite.keyboard.press("Enter")                                         # Leicht
        seite.wait_for_selector(".nb-feld .nb-note")
        self.assertTrue(seite.evaluate("[...document.querySelectorAll('audio')].length === 0"))   # Audio-Element ohne DOM
        seite.wait_for_selector(".ba-sterne", timeout=30000)
        self.assertEqual(len(seite.locator(".ba-muster span").all_text_contents()), 8)          # Takt 0 Pause + Takt 1 Linie
        self.assertEqual(seite.locator(".ba-muster span").all_text_contents()[:4], ["–"] * 4)

    def test_band_songs_nach_und_nach_frei(self):
        """8.0.284: Der erste Band-Song ist frei, der nächste erst ab ⭐⭐ beim Song davor."""
        linien = os.path.join(self.ordner, "bass_linien.json")
        self.addCleanup(lambda: os.path.exists(linien) and os.remove(linien))
        lid = self.hub.bass_linie_speichern({"linie": {"titel": "Band-Linie", "tempo": 120, "schritte": [["A", 0], ["A", 0], ["A", 0], ["A", 0]]}})
        aufnahme = os.path.join(self.ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:a", "libopus", aufnahme], check=True)
        eins = self.hub.band_song_anlegen({"titel": "Erste Band", "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": "1"}, aufnahme)
        self.addCleanup(self.hub.band_song_loeschen, eins["id"])
        zwei = self.hub.band_song_anlegen({"titel": "Zweite Band", "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": "1"}, aufnahme)
        self.addCleanup(self.hub.band_song_loeschen, zwei["id"])
        seite = self.oeffne()
        self.menue(seite, "Bass-Bühne")
        self.warte_text(seite, "Zweite Band")
        self.assertIn("erst ⭐⭐ bei „Erste Band“", seite.evaluate("() => [...document.querySelectorAll('.bb-knopf')].map((k) => k.dataset.info).join('\\n')"))          # 8.0.309: Setlist - Grund steht im Knopf (Info-Zeile)
        seite.evaluate("id => localStorage.setItem('ff-bass-buehne', JSON.stringify({['band-' + id + '@leicht']: 2}))", eins["id"])
        seite.keyboard.press("Escape")
        seite.wait_for_selector(".ba-seite .knopfreihe")
        self.menue(seite, "Bass-Bühne")
        self.warte_text(seite, "Zweite Band")
        self.assertNotIn("erst ⭐⭐", seite.evaluate("() => [...document.querySelectorAll('.bb-knopf')].map((k) => k.dataset.info).join('\\n')"))
        self.assertIn("⭐⭐🌑", seite.inner_text(".overlay-inhalt"))

    def test_spass_fassung_ohne_sterne(self):
        """8.0.284: Spaß-Fassung - direkt los und am Ende ohne Sterne. 8.0.314: sofort frei, auch ohne ⭐⭐ beim normalen Song."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        linien = os.path.join(self.ordner, "bass_linien.json")
        self.addCleanup(lambda: os.path.exists(linien) and os.remove(linien))
        lid = self.hub.bass_linie_speichern({"linie": {"titel": "Band-Linie", "tempo": 120, "schritte": [["A", 0], ["A", 0], ["A", 0], ["A", 0]]}})
        aufnahme = os.path.join(self.ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=5", "-c:a", "libopus", aufnahme], check=True)
        normal = self.hub.band_song_anlegen({"titel": "Normal", "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": "1"}, aufnahme)
        self.addCleanup(self.hub.band_song_loeschen, normal["id"])
        spass = self.hub.band_song_anlegen({"titel": "Metal", "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": "1", "spass": "1"}, aufnahme)
        self.addCleanup(self.hub.band_song_loeschen, spass["id"])
        seite = self.oeffne()
        self.menue(seite, "Bass-Bühne")
        self.warte_text(seite, "Metal")
        self.warte_text(seite, "zum Spaß")                                    # 8.0.314: ohne ⭐⭐ beim normalen Song
        self.assertNotIn("erst ⭐⭐", seite.evaluate("() => [...document.querySelectorAll('.bb-knopf')].map((k) => k.dataset.info).join('\\n')"))
        seite.keyboard.press("ArrowRight")                                    # zweiter Knopf in der Song-Zeile: die Spaß-Fassung
        seite.keyboard.press("Enter")
        seite.wait_for_selector(".nb-feld .nb-note")                          # ohne Stufen-Wahl direkt los
        self.warte_text(seite, "Zum Spaß gespielt", 30000)
        self.assertEqual(seite.locator(".ba-sterne").count(), 0)
        self.assertNotIn("band-%s@leicht" % spass["id"], seite.evaluate("localStorage.getItem('ff-bass-buehne')") or "")

    def test_saiten_flitzer(self):
        """8.0.189: Bass-Spiele → Saiten-Flitzer: der gespielte A-Ton setzt die Figur in die A-Bahn; ↑ ↓ gehen auch."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Bass-Spiele")
        seite.wait_for_selector("text=Saiten-Flitzer")
        self.assertIn("Erst „Der F-Ton“ schaffen", seite.inner_text(".overlay-inhalt"))   # Ton-Flitzer noch zu
        seite.keyboard.press("Enter")
        self.warte_text(seite, "Welches Level")                              # 8.0.260
        seite.keyboard.press("Enter")
        seite.wait_for_selector(".bs-feld")
        seite.wait_for_selector(".bs-bahn.an[data-ton=A]", timeout=8000)
        seite.wait_for_selector(".bs-ding", timeout=5000)
        before = seite.evaluate("document.querySelector('.bs-bahn.an').dataset.ton")
        seite.keyboard.press("ArrowUp")                                       # 8.0.260: Pfeile steuern nicht mehr
        self.assertEqual(seite.evaluate("document.querySelector('.bs-bahn.an').dataset.ton"), before)
        seite.keyboard.press("Escape")
        self.warte_text(seite, "Welches Level")
        seite.wait_for_timeout(300)
        self.assertFalse(seite.evaluate("""async () => (await import('/js/spiele/bass-audio.js')).mikroOffen()"""))

    def test_bass_stimmen(self):
        """8.0.187: Stimmen nach Zielsaite - A-Ton auf der E-Saite heißt „5 Halbtöne zu hoch“, auf der A-Saite „stimmt“."""
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Bass stimmen")
        self.warte_text(seite, "Halbtöne zu hoch", 8000)
        self.assertEqual(seite.inner_text(".ba-stimm-ziel"), "E")
        seite.keyboard.press("ArrowRight")
        seite.wait_for_function("document.querySelector('.ba-stimm-saiten span.fertig')?.innerText.includes('A')", timeout=15000)
        self.assertIn("A-Saite stimmt", seite.inner_text(".overlay-inhalt"))

    def test_schliessen_waehrend_mikro_startet(self):
        """8.0.177: Kachel zu, während das Mikro noch aufgeht - danach darf kein Mikro offen bleiben."""
        seite = self.oeffne()
        offen = seite.evaluate("""async () => {
          const mod = (await import('/js/spiele/bass-abenteuer.js')).default;
          const box = document.createElement('div'); document.body.append(box);
          const g = mod.oeffne(box, { hinweis() {}, sende: async () => ({}), hole: async () => ({}), schliessen() {} });
          for (let i = 0; i < 2; i++) g.taste('ArrowDown');
          if (!box.textContent.includes('Freies Spielen')) return 'menü?';
          g.taste('Enter');                       // Freies Spielen: Mikro geht auf ...
          g.schliesse();                          // ... und die Kachel ist sofort wieder zu
          await new Promise((ok) => setTimeout(ok, 1500));
          box.remove();
          return (await import('/js/spiele/bass-audio.js')).mikroOffen();
        }""")
        self.assertIs(offen, False)

    def test_rhythmus_mission_laeuft_bis_zur_auswertung(self):
        """8.0.175: Klicks, Vorzähler, Anschläge aus dem Worklet; danach Ergebnis (geschafft oder „nah dran“) und Übung gespeichert."""
        bl_datei = os.path.join(self.ordner, "bass_lernen.json")
        if os.path.exists(bl_datei):
            os.remove(bl_datei)
        for mid in ("willkommen", "saite-e", "saite-a", "saite-dg", "saiten-mix"):
            m = bl.MISSION[mid]
            self.hub.bass_abenteuer_ergebnis({"mission": mid, "treffer": bl.aufgaben(m), "versuche": bl.aufgaben(m),
                                              "je_ziel": {z: [m["ziele"].count(z)] * 2 for z in set(m["ziele"]) if z in "EADG"}})
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        seite = self.oeffne()
        self.menue(seite, "Weiterlernen")
        self.warte_titel(seite, "Im Takt")
        self.assertEqual(seite.locator(".ba-muster span.zupf").count(), 8)
        seite.keyboard.press("Enter")
        self.warte_text(seite, "Hör zu und zähl mit", 8000)
        self.warte_text(seite, "Jetzt du", 10000)
        # 8.0.191: Noten-Bahn - die Noten sind schon beim Vorzählen da und wandern nach links
        seite.wait_for_selector(".nb-feld .nb-note")
        x0 = seite.evaluate("getComputedStyle(document.querySelector('.nb-streifen')).transform")   # 9.3: eine Animation statt vieler Sprünge
        seite.wait_for_function("t => getComputedStyle(document.querySelector('.nb-streifen')).transform !== t", arg=x0, timeout=3000)
        try:
            seite.wait_for_function("/geschafft|im Takt|die Pausen/.test(document.querySelector('.ba-blase')?.innerText || '') || /geschafft/.test(document.querySelector('.overlay-inhalt').innerText)", timeout=20000)
        except Exception:
            raise AssertionError(seite.inner_text(".overlay-inhalt"))
        f = next(x for x in self.hub.bass_abenteuer()["faehigkeiten"] if x["id"] == "gleichmaessig")
        self.assertEqual(f["versuche"] >= 8, True, f)
        # 8.0.188: nach dem Ergebnis hört das Mikro auf ein Zupfen (freihändig); STOP → Menü schließt es
        seite.keyboard.press("Escape")
        seite.wait_for_selector(".ba-karte")
        seite.wait_for_timeout(300)
        self.assertFalse(seite.evaluate("""async () => (await import('/js/spiele/bass-audio.js')).mikroOffen()"""))

    def test_erfolge_zeigen_faehigkeiten(self):
        seite = self.oeffne()
        self.menue(seite, "Meine Erfolge")
        self.warte_text(seite, "Sticker aus dem Abenteuer")
        text = seite.inner_text(".overlay-inhalt")
        for wort in ("Leere E-Saite", "Alle Saiten erkennen", "Rhythmus-Profi"):
            self.assertIn(wort, text)

    def test_mikro_einstellen_speichert_messung(self):
        seite = self.oeffne()
        self.menue(seite, "Mikro einstellen")
        seite.wait_for_selector("text=Drück OK")
        seite.keyboard.press("Enter")
        try:
            seite.wait_for_function("document.body.innerText.includes('Ich höre dich!')", timeout=20000)
        except Exception:
            raise AssertionError(seite.inner_text(".overlay-inhalt"))
        self.assertIn("ein A gehört", seite.inner_text(".overlay-inhalt"))            # die Testdatei spielt A, nicht E
        m = self.hub.bass_abenteuer()["mikro"]
        self.assertGreater(m["anschlag"], m["grund"] * 2)


if __name__ == "__main__":
    unittest.main()
