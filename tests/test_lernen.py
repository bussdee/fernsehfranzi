"""Lernort: Lernpfad, Tagesrunde, Lernkartei, Serie mit Jokern, Woche, Umzug aus 8.x und Rückweg."""
import json
import os
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import lernen, lernpaket, lernstand  # noqa: E402

BIB = lernpaket.Bibliothek()
MONTAG = datetime(2026, 11, 2, 15, 0)          # ein Montag


def richtig(a):
    l = lernen.loesung(a)
    if a["art"] == "tippen":
        return {"text": l, "fehler": 0}
    if a["art"] == "finden":
        return [lernpaket.blank(t) for t in lernpaket.satzteile(a["satz"])].index(l)
    return l


class Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pfad = os.path.join(self.tmp.name, "lernen.json")
        self.l = lernen.Lernen(self.pfad, random.Random(5))
        self.q = self.quelle()

    def quelle(self, klasse=3, jugend=False, inhalte=None, **einst):
        return lernen.Quelle(BIB, lernen.pruefe_einstellungen(einst), klasse, jugend, inhalte)

    def spiele(self, jetzt, art="tag", sid=None, treffer=lambda i, tid: True, q=None):
        q = q or self.q
        st = self.l.beginne(q, jetzt, art, sid)
        ereignisse, tids = [], []
        while st["aufgabe"]:
            tid = st["aufgabe"]["id"]
            a = self.l._aktuelle(q)
            tids.append((tid, st["aufgabe"]["wofuer"]))
            erg, e = self.l.antworte(q, jetzt, st["runde"], st["pos"], richtig(a) if treffer(st["pos"], tid) else None, 10)
            ereignisse += e
            st = erg["weiter"]
        ende, e, spiegel = self.l.schliesse_ab(q, jetzt, st["runde"])
        return ende, ereignisse + e, spiegel, tids


class Pfad(Basis):
    SID = "mathe-3-rechnen/rest"

    def test_gekonnt_erst_nach_drei_verschiedenen_tagen(self):
        for tag in range(3):
            jetzt = MONTAG + timedelta(days=tag)
            _, e, _, _ = self.spiele(jetzt, "station", self.SID)
            self.assertEqual([x["art"] for x in e], ["sitzt"] + (["gekonnt"] if tag == 2 else []))
            _, e, _, _ = self.spiele(jetzt, "station", self.SID)          # noch einmal am selben Tag bringt nichts dazu
            self.assertEqual(e, [])
        self.assertEqual(self.l.zustand(self.SID), "gekonnt")
        self.assertIn(self.SID, self.l.d["abzeichen"])

    def test_viele_fehler_zaehlen_nicht_als_sitzt_und_gekonntes_kann_wackeln(self):
        _, e, _, _ = self.spiele(MONTAG, "station", self.SID, lambda i, t: i % 2)
        self.assertEqual(e, [])
        self.assertEqual(self.l.zustand(self.SID), "dran")
        for tag in (1, 2, 3):
            self.spiele(MONTAG + timedelta(days=tag), "station", self.SID)
        self.assertEqual(self.l.zustand(self.SID), "gekonnt")
        self.spiele(MONTAG + timedelta(days=9), "station", self.SID, lambda i, t: False)
        self.assertEqual(self.l.zustand(self.SID), "wackelt")
        self.assertIn(self.SID, self.l.d["abzeichen"], "Abzeichen bleiben")
        _, e, _, _ = self.spiele(MONTAG + timedelta(days=10), "station", self.SID)
        self.assertEqual([x["art"] for x in e], ["wieder"])

    def test_jede_station_laesst_sich_spielen(self):
        for klasse, jugend in ((1, False), (2, False), (3, False), (4, False), (1, True)):
            q, self.l = self.quelle(klasse, jugend), lernen.Lernen(self.pfad + str(klasse) + str(jugend), random.Random(5))
            for fach in q.faecher():
                for s in q.stationen(fach):
                    with self.subTest(s["sid"]):
                        ende, e, spiegel, _ = self.spiele(MONTAG, "station", s["sid"], q=q)
                        self.assertEqual(ende["richtig"], ende["gesamt"])
                        self.assertGreaterEqual(ende["gesamt"], 3)
                        self.assertIn("sitzt", [x["art"] for x in e])
                        self.assertEqual(len(spiegel), 1)


class Kartei(Basis):
    def test_fehler_kommt_nach_1_3_7_16_tagen_wieder(self):
        _, _, _, tids = self.spiele(MONTAG, "station", "sachkunde-3-natur/insekten", lambda i, t: i != 0)
        tid = tids[0][0]
        self.assertEqual(tids[-1], (tid, "nochmal"), "am Ende der Runde gleich noch einmal")
        self.assertEqual(self.l.faellig(self.q, MONTAG), [])
        tag = MONTAG
        for abstand in lernen.ABSTAENDE:
            self.assertEqual(self.l.faellig(self.q, tag + timedelta(days=abstand - 1)), [])
            tag += timedelta(days=abstand)
            self.assertEqual(self.l.faellig(self.q, tag), [tid])
            self.spiele(tag, "wackel")
        self.assertEqual((self.l.d["karten"], self.l.d["gelernt"]), ({}, 1))

    def test_wieder_falsch_beginnt_von_vorn_und_zu_frueh_rueckt_nicht_vor(self):
        self.l._karte("x", False, MONTAG)
        self.l._karte("x", True, MONTAG)
        self.assertEqual(self.l.d["karten"]["x"]["f"], 0)
        self.l._karte("x", True, MONTAG + timedelta(days=1))
        self.assertEqual(self.l.d["karten"]["x"]["f"], 1)
        self.l._karte("x", False, MONTAG + timedelta(days=4))
        self.assertEqual((self.l.d["karten"]["x"]["f"], self.l.d["karten"]["x"]["n"]), (0, 2))

    def test_kartei_waechst_nicht_ohne_grenze(self):
        for i in range(lernen.KARTEN_MAX + 20):
            self.l._karte("k%d" % i, False, MONTAG)
        self.assertEqual(len(self.l.d["karten"]), lernen.KARTEN_MAX)


class Tagesrunde(Basis):
    def test_anteile_und_laenge(self):
        z = random.Random(3)
        for tag in range(12):                                # Vorgeschichte: von allem etwas
            self.spiele(MONTAG + timedelta(days=tag), treffer=lambda i, t: z.random() < .8)
        self.l.d["tage"][(MONTAG + timedelta(days=11)).date().isoformat()]["s"] = 600
        jetzt = MONTAG + timedelta(days=13)
        self.l.beginne(self.q, jetzt)
        plan = self.l.d["offen"]["plan"]
        wofuer = [w for _, w in plan]
        soll = self.l.anzahl(self.q.einst, jetzt)
        self.assertLessEqual(abs(len(plan) - soll), 4)
        self.assertGreaterEqual((wofuer.count("karte") + wofuer.count("wied")) / len(plan), .5)
        self.assertTrue(.15 <= wofuer.count("neu") / len(plan) <= .45, wofuer)
        self.assertGreaterEqual(wofuer.count("knobel"), 1)
        self.assertEqual(len({t for t, _ in plan}), len(plan), "keine Aufgabe doppelt")

    def test_abwechslung_bei_faechern_und_aufgabenarten(self):
        st = self.l.beginne(self.q, MONTAG)
        plan = [t for t, _ in self.l.d["offen"]["plan"]]
        self.assertGreaterEqual(len({t.split("-")[0] for t in plan}), 3)
        self.assertGreaterEqual(len({self.q.aufgabe(t)["art"] for t in plan}), 3)
        self.assertNotIn("richtig", st["aufgabe"])

    def test_einstellungen_der_eltern_wirken(self):
        q = self.quelle(faecher={"mathe": True, "deutsch": False, "sachkunde": False, "englisch": False, "wissen": False}, anteile=[0, 100, 0], stufen={"mathe": 4})
        self.l.beginne(q, MONTAG)
        self.assertTrue(all(t.startswith("mathe-4") and w == "neu" for t, w in self.l.d["offen"]["plan"]))
        self.assertNotIn("mathe-4-rechnen", [p["id"] for p in self.quelle(4, pakete_aus=["mathe-4-rechnen"]).pakete("mathe")])
        kurz, lang = (self.l.anzahl(self.quelle(minuten=m).einst, MONTAG) for m in (5, 20))
        self.assertLess(kurz * 2, lang)
        for schlecht in ({"anteile": [50, 30, 10]}, {"minuten": 99}, {"faecher": {"kochen": True}}, {"stufen": {"mathe": 7}}, {"lerntage": []}, {"x": 1},
                         {"eigene": [{"id": "a", "name": "A", "fach": "mathe", "aufgaben": [{"id": "1", "art": "wahl", "frage": "f", "richtig": "1", "falsch": ["1"]}]}]}):
            with self.subTest(schlecht), self.assertRaises(ValueError):
                lernen.pruefe_einstellungen(schlecht)

    def test_alles_ausgeschaltet_sagt_es_freundlich(self):
        with self.assertRaisesRegex(ValueError, "Auswahl der Eltern"):
            self.l.beginne(self.quelle(faecher={f: False for f in lernpaket.FAECHER}), MONTAG)

    def test_runde_geht_nach_neustart_weiter_und_doppelt_gesendetes_zaehlt_einmal(self):
        st = self.l.beginne(self.q, MONTAG)
        for _ in range(5):
            st = self.l.antworte(self.q, MONTAG, st["runde"], st["pos"], None, 5)[0]["weiter"]
        neu = lernen.Lernen(self.pfad, random.Random(1))
        self.assertEqual(neu.offen(MONTAG)["pos"], 5)
        self.assertEqual(neu.stand(self.q)["aufgabe"]["id"], st["aufgabe"]["id"])
        with self.assertRaisesRegex(ValueError, "schon beantwortet"):
            neu.antworte(self.q, MONTAG, st["runde"], 4, None, 5)
        self.assertIsNone(neu.offen(MONTAG + timedelta(days=1)))

    def test_eigene_aufgaben_der_eltern(self):
        eigen = [{"id": "e1", "name": "Diktat", "fach": "deutsch", "aufgaben": [{"id": "a%d" % i, "art": "legen", "frage": "Schreib", "richtig": w} for i, w in enumerate(("Hund", "Katze", "Maus"))]}]
        inhalte = {"quiz": [{"frage": "Wie heißt der Hund?", "richtig": "Bello", "falsch": ["Rex", "Waldi", "Max"]}],
                   "englisch": [{"en": w, "de": d} for w, d in (("tree", "Baum"), ("river", "Fluss"), ("hill", "Hügel"), ("lake", "See"))]}
        q = self.quelle(eigene=eigen, inhalte=inhalte)
        for sid in ("eigen-deutsch/e1", "eigen-schule/woerter"):
            ende, _, _, _ = self.spiele(MONTAG, "station", sid, q=q)
            self.assertEqual(ende["richtig"], ende["gesamt"])
        self.assertEqual(self.l.d["stationen"]["eigen-deutsch/e1"]["tage"], [], "drei Aufgaben lassen sich üben, zählen aber nicht als Station")

    def test_quizfragen_der_eltern_nur_einzeln_im_fach(self):
        """9.3.2: Zwei Fragen waren eine eigene Station - 18-mal am Tag gestellt, mit Diamanten."""
        inhalte = {"quiz": [{"frage": f, "richtig": "Bello", "falsch": ["Rex", "Waldi", "Max"], **x} for f, x in (("Wie heißt der Hund?", {}), ("Wie heißt der andere Hund?", {"fach": "sachkunde"}), ("Nur Handys?", {"fach": "aus"}))]}
        q = self.quelle(inhalte=inhalte)
        ohne = self.quelle()
        self.assertEqual([s["sid"] for f in q.faecher() for s in q.stationen(f)], [s["sid"] for f in ohne.faecher() for s in ohne.stationen(f)], "keine eigene Station")
        self.assertFalse(any("Hund" in s["name"] or "Quiz" in s["name"] for s in self.l.karte(q, "wissen")))
        with self.assertRaises(ValueError):
            self.l.beginne(q, MONTAG, "station", "eigen-quiz-wissen/fragen")
        wissen, sach = [next(s["sid"] for s in q.stationen(f)) for f in ("wissen", "sachkunde")]
        fragen = lambda: [t for t, w in self.l.d["offen"]["plan"] if t.startswith(lernen.FRAGEN)]

        def runde(tag, sid, richtig=True):
            st = self.l.beginne(q, tag, "station", sid)
            dabei, ereignisse, n = fragen(), [], st["gesamt"]
            while st["aufgabe"]:
                a = q.aufgabe(st["aufgabe"]["id"], self.l._form(st["aufgabe"]["id"]))
                eigen = a["id"].startswith(lernen.FRAGEN)
                erg, e = self.l.antworte(q, tag, st["runde"], st["pos"], lernen.loesung(a) if richtig or not eigen else None, 5)
                if eigen:
                    self.assertEqual(e, [], "keine Belohnung für eigene Fragen")
                st = erg["weiter"]
            ende, _, spiegel = self.l.schliesse_ab(q, tag, st["runde"])
            self.assertFalse(any("eigen-quiz" in s[0] or "Frage" in s[1] for s in spiegel))
            return dabei
        self.assertEqual(len(runde(MONTAG, wissen)), 1)
        for _ in range(3):
            self.assertEqual(runde(MONTAG, wissen), [], "am selben Tag nicht noch einmal")
        self.assertEqual(len(runde(MONTAG, sach, richtig=False)), 1, "jede Frage in ihrem Fach")
        self.assertEqual(runde(MONTAG + timedelta(days=1), wissen), [])
        self.assertEqual(len(runde(MONTAG + timedelta(days=1), sach)), 1, "falsch beantwortet: morgen noch einmal")
        self.assertEqual(len(runde(MONTAG + timedelta(days=7), wissen)), 1)
        self.assertEqual(runde(MONTAG + timedelta(days=14), wissen), [], "wird immer seltener")
        self.assertFalse([k for wo in ("stationen", "karten", "abzeichen") for k in self.l.d[wo] if k.startswith("eigen-quiz")])
        self.l.beginne(q, MONTAG + timedelta(days=30), "tag")
        self.assertEqual(len(fragen()), 1, "höchstens eine in der Tagesrunde")

    def test_alte_quiz_station_wird_aufgeraeumt(self):
        self.l.d["stationen"]["eigen-quiz/fragen"] = {"n": 18, "r": 16, "tage": ["2026-12-29"], "zuletzt": "2026-12-29", "merke": []}
        self.l.d["karten"]["eigen-quiz/fragen/q2"] = {"f": 0, "am": "2026-12-30", "n": 1}
        self.l.speichern()
        neu = lernen.Lernen(self.pfad).d
        self.assertFalse([k for wo in ("stationen", "karten") for k in neu[wo] if k.startswith("eigen-quiz")])


class SerieUndWoche(Basis):
    def tage(self, *n):
        for i in n:
            self.l._tag(MONTAG + timedelta(days=i))["runde"] = 1

    def test_zwei_joker_im_monat(self):
        e = self.q.einst
        self.tage(0, 1, 3, 5)                                # zwei Lücken: beide Joker
        s = self.l.serie(e, MONTAG + timedelta(days=5))
        self.assertEqual((s["tage"], s["joker"], s["heute"]), (4, 0, True))
        self.tage(7)                                         # dritte Lücke im selben Monat: Serie beginnt neu
        self.assertEqual(self.l.serie(e, MONTAG + timedelta(days=7))["tage"], 3)
        self.assertEqual(self.l.serie(e, MONTAG + timedelta(days=8))["tage"], 3, "heute ist noch Zeit")

    def test_joker_gibt_es_jeden_monat_neu_und_freie_tage_zaehlen_nicht(self):
        start = datetime(2026, 11, 25, 12)
        for i in (0, 2, 4, 5, 6, 8, 10):                      # Lücken: 26. und 28. November, 2. und 4. Dezember
            self.l._tag(start + timedelta(days=i))["runde"] = 1
        self.assertEqual(self.l.serie(self.q.einst, start + timedelta(days=10))["tage"], 7)
        werktags = self.quelle(lerntage=[0, 1, 2, 3, 4]).einst
        self.l.d["tage"] = {}
        self.tage(0, 1, 2, 3, 4, 7)
        self.assertEqual(self.l.serie(werktags, MONTAG + timedelta(days=7)), {"tage": 6, "joker": 2, "heute": True})

    def test_wochentruhe_nur_einmal(self):
        e = self.quelle(ziel_tage=2).einst
        self.tage(0)
        with self.assertRaisesRegex(ValueError, "Wochenziel"):
            self.l.truhe_oeffnen(e, MONTAG)
        self.tage(1)
        self.l.truhe_oeffnen(e, MONTAG + timedelta(days=1))
        with self.assertRaisesRegex(ValueError, "schon offen"):
            self.l.truhe_oeffnen(e, MONTAG + timedelta(days=2))
        self.assertFalse(self.l.woche(e, MONTAG + timedelta(days=7))["erreicht"], "neue Woche, neues Ziel")

    def test_statistik_und_bericht(self):
        z = random.Random(4)
        for tag in range(9):
            self.spiele(MONTAG + timedelta(days=tag), treffer=lambda i, t: z.random() < (.4 if t.startswith("deutsch") else .97))
        jetzt = MONTAG + timedelta(days=8)
        b, s = self.l.bericht(self.q, jetzt), self.l.statistik(self.q, jetzt)
        self.assertEqual(b["woche"]["tage"], 7)
        self.assertGreater(b["woche"]["minuten"], 5)
        self.assertTrue(b["luecken"] and all(x["fach"] == "deutsch" for x in b["luecken"]), b["luecken"])
        self.assertIn("Deutsch", " ".join(b["vorschlag"]))
        self.assertTrue(s["wackelt"])
        json.dumps([b, s])


class Umzug(Basis):
    ALT = {"themen": {"gs:3:mathe:Geteilt mit Rest": {"name": "Geteilt mit Rest", "sterne": 3, "best": 10, "runden": 4, "zuletzt": "2026-10-01"},
                      "en:tiere:1": {"name": "Tiere", "sterne": 1, "best": 6, "runden": 1, "zuletzt": "2026-10-02"}},
           "tage": {}, "kartei": {"dog": {"de": "Hund", "fach": 1, "falsch": 2}, "cat": {"de": "Katze", "fach": 3, "falsch": 1, "gelernt": "2026-10-01"}}}

    def test_sterne_und_kartei_kommen_mit_und_der_umzug_ist_wiederholbar(self):
        vorher = json.dumps(self.ALT)
        self.assertGreater(self.l.importiere(self.ALT, self.q, MONTAG), 0)
        self.assertEqual(json.dumps(self.ALT), vorher)
        st = self.l.d["stationen"]
        self.assertEqual((st["mathe-3-rechnen/rest"]["vor"], st["mathe-3-rechnen/rest"]["tage"]), (3, ["frueher"]))
        self.assertEqual((st["englisch-1/tiere"]["vor"], st["englisch-1/tiere"]["tage"]), (1, []))
        self.assertEqual(list(self.l.d["karten"]), ["englisch-1/tiere/w:dog"])
        stand = json.dumps(self.l.d)
        self.assertEqual(self.l.importiere(self.ALT, self.q, MONTAG), 0)
        self.assertEqual(json.dumps(self.l.d), stand)
        for tag in range(2):                                  # Vorwissen zählt als ein Tag, zwei fehlen noch
            _, e, _, _ = self.spiele(MONTAG + timedelta(days=tag), "station", "mathe-3-rechnen/rest")
        self.assertIn("gekonnt", [x["art"] for x in e])

    def test_jeder_alte_schluessel_findet_seine_station(self):
        """Alle Themen, die 8.x schreiben konnte (Liste aus den alten Lernspielen, tests/daten/lernschluessel_8.json)."""
        with open(os.path.join(REPO, "tests", "daten", "lernschluessel_8.json"), encoding="utf-8") as f:
            alte = json.load(f)
        neu = {k for p in BIB.pakete().values() for s in p["stationen"] for k in s["alt"]}
        self.assertEqual(sorted(set(alte) - neu), [])

    def test_rueckweg_auf_8_schreibt_die_alte_datei_weiter(self):
        ls = lernstand.Lernstand(os.path.join(self.tmp.name, "lernstand.json"))
        ls.daten["themen"] = json.loads(json.dumps(self.ALT["themen"]))
        _, _, spiegel, _ = self.spiele(MONTAG, "station", "mathe-3-rechnen/rest")
        ls.spiegeln(spiegel, MONTAG)
        alt = lernstand.Lernstand(ls.pfad)                    # so liest 8.x die Datei
        t = alt.daten["themen"]["gs:3:mathe:Geteilt mit Rest"]
        self.assertEqual((t["sterne"], t["runden"]), (3, 5))
        self.assertEqual(alt.kennzahlen(MONTAG)["lernrunden"], 1)
        self.assertGreaterEqual(alt.woche(MONTAG)["aufgaben"], 7)
        self.assertIn("Geteilt mit Rest", alt.wochen_text(MONTAG))

    def test_kaputte_datei_verliert_nichts_und_stuerzt_nicht_ab(self):
        with open(self.pfad, "w") as f:
            f.write('{"karten": [], "stationen": {"a/b": {"n": 1, "r": 1, "tage": [], "zuletzt": "", "merke": []}}, "fremd": 1}')
        l = lernen.Lernen(self.pfad)
        self.assertEqual((l.d["karten"], list(l.d["stationen"])), ({}, ["a/b"]))


if __name__ == "__main__":
    unittest.main()
