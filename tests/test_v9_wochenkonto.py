"""v9 (P11): Wochenkonto - Grenzen, Mitternacht, Wochenwechsel, Zeitumstellung, falsche Uhr, Neustart. Kein Weg ergibt mehr Zeit als
erlaubt, und ohne Wochenkonto (Stufe „kind“) bleibt das Zeitkonto genau wie vorher."""
import json
import os
import random
import sys
import unittest
from datetime import date, datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import daten, wochenkonto, zeitkonto  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from test_v9_jugend import eltern_seite, hub_fuer, oeffne_tv, sync_playwright  # noqa: E402

FILM = {"id": "film", "name": "Film", "zeit": "zaehlt"}
SPIEL = {"id": "spiel", "name": "Spiel", "zeit": "gaming"}
MO = datetime(2026, 11, 16, 15, 0)                      # Montag
AN = {"aktiv": True, "woche_min": 300, "tag_max_min": {"schultag": 90, "frei": 120}, "teile": True}


def konto(zustand=None, regeln=None, **wk):
    k = zeitkonto.Zeitkonto(zeitkonto.neue_regeln(regeln), zustand)
    e = wochenkonto.pruefe(dict(AN, **wk))
    k.woche = lambda: e
    return k


def schaue(k, ab, minuten, app=FILM):
    """Minuten, die wirklich liefen: gestartet wird nur, wenn erlaubt, und bei „schluss“ ist Ende."""
    n = 0
    for i in range(minuten):
        t = ab + timedelta(minutes=i)
        if not k.darf_starten(app, t)[0]:
            break
        k.tick(t, app, 60)
        n += 1
    return n


class Rechnen(unittest.TestCase):
    def test_hoechstwert_am_tag_dann_rest_der_woche(self):
        k = konto()
        self.assertEqual([schaue(k, MO + timedelta(days=i), 200) for i in range(5)], [90, 90, 90, 30, 0])
        ok, grund, _ = k.darf_starten(FILM, MO + timedelta(days=4))
        self.assertFalse(ok)
        self.assertIn("Am Montag", grund)

    def test_grund_nennt_den_hoechstwert_solange_die_woche_reicht(self):
        k = konto()
        schaue(k, MO, 200)
        self.assertEqual(k.darf_starten(FILM, MO + timedelta(hours=2))[1], "Der Höchstwert für heute ist erreicht. Im Wochenkonto sind noch 210 Minuten.")

    def test_neue_woche_beginnt_montag_null_uhr(self):
        k = konto(woche_min=60, regeln={"sperrzeiten": []})
        so = datetime(2026, 11, 22, 22, 30)
        self.assertEqual(schaue(k, so, 60), 60)
        self.assertFalse(k.darf_starten(FILM, datetime(2026, 11, 22, 23, 59, 59))[0])
        self.assertTrue(k.darf_starten(FILM, datetime(2026, 11, 23, 0, 0))[0])

    def test_ueber_mitternacht_zaehlt_jeder_tag_fuer_sich(self):
        k = konto(regeln={"sperrzeiten": []})
        schaue(k, MO.replace(hour=23), 90)                       # 60 min Montag, 30 min Dienstag
        s = wochenkonto.stand(k, MO + timedelta(days=1))
        self.assertEqual([t["min"] for t in s["tage"][:2]], [60, 30])
        self.assertEqual(s["rest_min"], 210)

    def test_bettzeit_bleibt_die_feste_grenze(self):
        k = konto()
        self.assertEqual(schaue(k, MO.replace(hour=19), 200), 30)
        self.assertIn("Nacht", k.darf_starten(FILM, MO.replace(hour=20))[1])

    def test_zeitumstellung(self):
        for so in (date(2026, 3, 29), date(2026, 10, 25)):       # 23 und 25 Stunden lang
            k = konto()
            for i in range(-6, 1):
                schaue(k, datetime.combine(so + timedelta(days=i), MO.time()), 60)
            s = wochenkonto.stand(k, datetime.combine(so, MO.time()) + timedelta(hours=3))
            self.assertEqual((s["rest_min"], sum(t["min"] for t in s["tage"])), (0, 300))
            self.assertEqual(wochenkonto.stand(k, datetime.combine(so + timedelta(days=1), MO.time()))["rest_min"], 300)

    def test_jahreswechsel_mitten_in_der_woche(self):
        k = konto(woche_min=100)
        self.assertEqual(schaue(k, datetime(2026, 12, 31, 15), 200), 90)
        self.assertEqual(schaue(k, datetime(2027, 1, 1, 15), 200), 10)

    def test_neustart_aendert_nichts(self):
        k = konto()
        schaue(k, MO, 70)
        for tag in range(1, 5):
            k = konto(json.loads(json.dumps(k.zustand)))
            schaue(k, MO + timedelta(days=tag), 50)
        self.assertEqual(wochenkonto.stand(k, MO + timedelta(days=4))["rest_min"], 30)

    def test_falsche_uhr_schenkt_keine_zeit(self):
        for falsch in (timedelta(days=-3), timedelta(days=1), timedelta(days=400), timedelta(days=-900)):
            k = konto()
            schaue(k, MO + timedelta(days=1), 80)
            schaue(k, MO + timedelta(days=2), 80)
            k.tick(MO + timedelta(days=2, hours=2) + falsch, FILM, 5)
            self.assertLessEqual(schaue(k, MO + timedelta(days=2, hours=3), 200), 10, falsch)
            self.assertLessEqual(wochenkonto.stand(k, MO + timedelta(days=2, hours=4))["rest_min"], 130)

    def test_zusatzzeit_kommt_dazu_und_kostet_die_woche_nichts(self):
        k = konto()
        k.zusatz(MO, 30)
        self.assertEqual(schaue(k, MO, 300), 120)
        self.assertEqual(wochenkonto.stand(k, MO + timedelta(hours=4))["rest_min"], 210)

    def test_uebrige_zusatzzeit_geht_genau_einmal_mit(self):
        k = konto()
        k.zusatz(MO, 30)
        schaue(k, MO, 100)                                       # 10 von 30 verbraucht
        gesamt = 100 + sum(schaue(k, MO + timedelta(days=i), 300) for i in range(1, 7))
        self.assertEqual(gesamt, 330)

    def test_heute_ohne_limit_kostet_ab_dann_nichts(self):
        k = konto()
        schaue(k, MO, 40)
        k.heute_ohne_limit(MO + timedelta(minutes=41))
        self.assertEqual(schaue(k, MO + timedelta(minutes=42), 150), 150)
        self.assertEqual(wochenkonto.stand(k, MO + timedelta(days=1))["rest_min"], 260)

    def test_ueberzogene_schlussminuten_gehen_von_der_woche_ab(self):
        k = konto()
        for i in range(92):                                      # Film läuft in der Kulanz weiter
            k.tick(MO + timedelta(minutes=i), FILM, 60)
        self.assertEqual(wochenkonto.stand(k, MO + timedelta(days=1))["genutzt_min"], 92)

    def test_spielgrenze_wahlweise(self):
        self.assertEqual(schaue(konto(), MO, 200, SPIEL), 45)
        self.assertEqual(schaue(konto(teile=False), MO, 200, SPIEL), 90)

    def test_zufall_nie_mehr_als_erlaubt(self):
        for saat in range(60):
            r = random.Random(saat)
            k = konto(teile=r.random() < .5, woche_min=r.randint(0, 400))
            t, frei, geschenkt, gelaufen = MO, k.woche()["woche_min"], 0, 0
            while t < MO + timedelta(days=6, hours=4):
                app = r.choice((FILM, SPIEL))
                if r.random() < .02:
                    m, topf = r.randint(1, 20), r.choice(list(zeitkonto.TOEPFE))
                    k.zusatz(t, m, "Probe", topf)
                    geschenkt += m
                if r.random() < .05:
                    k = konto(json.loads(json.dumps(k.zustand)), **k.woche())
                gelaufen += schaue(k, t, r.randint(1, 60), app)
                t += timedelta(minutes=r.randint(61, 400))
            self.assertLessEqual(gelaufen, frei + geschenkt, saat)

    def test_ohne_wochenkonto_kein_eintrag_im_zustand(self):
        k = zeitkonto.Zeitkonto(zeitkonto.neue_regeln(), {})
        for i in range(9):
            schaue(k, MO + timedelta(days=i), 200)
        self.assertNotIn(wochenkonto.BUCH, k.zustand)
        self.assertNotIn("ohne_limit_ab_s", k.zustand)
        self.assertEqual(k.zustand["genutzt_s"], 90 * 60)
        self.assertEqual(k.darf_starten(FILM, MO + timedelta(days=8, hours=3))[1], "Für heute ist die Zeit aufgebraucht.")

    def test_pruefen(self):
        for schlecht in ({"woche_min": -1}, {"woche_min": 10081}, {"woche_min": True}, {"tag_max_min": {"schultag": 1441}}, {"tag_max_min": 5},
                         {"aktiv": 1}, {"fremd": 1}, []):
            with self.assertRaises(ValueError):
                wochenkonto.pruefe(schlecht)
        self.assertFalse(wochenkonto.einstellungen({"woche_min": "kaputt", "aktiv": True})["aktiv"])


class ImServer(unittest.TestCase):
    def hub(self, stufe="jugend"):
        return hub_fuer(self, stufe, uhr=Uhr(MO))

    def test_ab_werk_aus_und_nur_fuer_jugend(self):
        h = self.hub()
        self.assertIsNone(h.wochenkonto_stand(h.uhr()))
        self.assertFalse(h.wochenkonto_eltern(h.uhr())["einstellung"]["aktiv"])
        k = self.hub("kind")
        self.assertIsNone(k.wochenkonto_eltern(k.uhr()))
        with self.assertRaises(ValueError):
            k.wochenkonto_setzen(AN)
        k.einstellungen["wochenkonto"] = AN                      # selbst wenn es in den Einstellungen steht
        self.assertIsNone(k.konto.woche())
        self.assertEqual(k.konto.rest_s(k.uhr()), 90 * 60)

    def test_einschalten_zaehlt_die_laufende_woche_mit(self):
        h = self.hub()
        self.uhr.jetzt = MO + timedelta(days=2)
        daten.schreibe_json(os.path.join(self.ordner, "woche.json"), {"2026-11-15": {"genutzt_min": 99}, "2026-11-16": {"genutzt_min": 80},
                                                                       "2026-11-17": {"genutzt_min": 70}})
        s = h.wochenkonto_setzen(AN)["stand"]
        self.assertEqual((s["genutzt_min"], s["rest_min"], s["heute_rest_min"]), (150, 150, 90))
        self.assertEqual(s["bettzeit"]["von"], "19:30")
        self.assertIn("Wochenkonto", h.postfaecher.von().eintraege[-1]["text"])

    def test_aus_und_wieder_an_setzt_nichts_zurueck(self):
        h = self.hub()
        h.wochenkonto_setzen(AN)
        schaue(h.konto, MO, 90)
        h.wochenkonto_setzen(dict(AN, aktiv=False))
        self.assertEqual(h.konto.rest_s(MO + timedelta(hours=2)), 0)
        h.wochenkonto_setzen(AN)
        self.assertEqual(h.wochenkonto_stand(MO + timedelta(days=1))["rest_min"], 210)

    def test_ueberlebt_neustart_und_profilwechsel(self):
        h = self.hub()
        h.wochenkonto_setzen(AN)
        schaue(h.konto, MO, 50)
        h.speichere_konto()
        h = neuer_hub(self.ordner, self.uhr)
        self.assertEqual(h.wochenkonto_stand(MO + timedelta(days=1))["rest_min"], 250)
        p2 = h.profile.anlegen({"name": "Jonas", "stufe": "kind"})["id"]
        self.assertTrue(h.profile.wechseln(p2, eltern=True).erlaubt)
        self.assertIsNone(h.wochenkonto_stand(h.uhr()))
        self.assertTrue(h.profile.wechseln("p1", eltern=True).erlaubt)
        self.assertEqual(h.wochenkonto_stand(MO + timedelta(days=1))["rest_min"], 250)

    def test_ohne_nachtruhe_nicht_einschaltbar(self):
        h = self.hub()
        h.einstellungen_aendern({"zeit": {"sperrzeiten": []}})
        with self.assertRaises(ValueError):
            h.wochenkonto_setzen(AN)

    def test_stufe_zurueck_auf_kind_gelten_die_tagesregeln(self):
        h = self.hub()
        h.wochenkonto_setzen(dict(AN, woche_min=10))
        self.assertEqual(h.konto.rest_s(MO), 600)
        h.profile.aendern({"id": "p1", "stufe": "kind"})
        self.assertEqual(h.konto.rest_s(MO), 90 * 60)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def test_eltern_schalten_ein_und_jugendlicher_sieht_es(self):
        h = hub_fuer(self, uhr=Uhr(MO))
        s = eltern_seite(self, self.browser, h, "regeln/zeit")
        karte = s.locator(".eh-karte:has(h2:text-is('🗓️ Wochenkonto')), .eh-karte:has(h3:text-is('🗓️ Wochenkonto'))")
        karte.wait_for()
        karte.locator("input[type=number]").first.fill("600")
        karte.locator("input[type=number]").first.dispatch_event("change")
        karte.locator("input[type=checkbox]").first.check(force=True)
        karte.locator("text=Diese Woche genutzt: 0 von 600 min").wait_for()
        self.assertEqual(h.wochenkonto_stand(h.uhr())["woche_min"], 600)
        self.assertEqual(self.fehler, [])
        tv = oeffne_tv(self, self.browser, h)
        tv.evaluate("() => { location.hash = '#spiel-konto'; }")
        tv.wait_for_selector(".kt-karte")
        tv.keyboard.press("ArrowRight")
        tv.wait_for_selector(".kt-wk")
        text = tv.inner_text(".kt-flaeche")
        self.assertIn("10 h 00 min übrig", text)
        self.assertIn("Bettzeit: 19:30 bis 08:00 Uhr", text)
        self.assertEqual(self.fehler, [])

    def test_kind_sieht_nichts_davon(self):
        h = hub_fuer(self, "kind", uhr=Uhr(MO))
        s = eltern_seite(self, self.browser, h, "regeln/zeit")
        s.wait_for_selector("text=Wie viel Zeit am Tag?")
        self.assertEqual(s.locator("text=Wochenkonto").count(), 0)
        tv = oeffne_tv(self, self.browser, h)
        tv.evaluate("() => { location.hash = '#spiel-konto'; }")
        tv.wait_for_selector(".kt-karte")
        self.assertEqual(tv.locator(".seite-reiter-knopf").all_inner_texts()[-2:], ["🏅 Sticker", "🎟️ Gutschein"])
        self.assertNotIn("Wochenkonto", tv.inner_text("#overlay-wurzel"))


if __name__ == "__main__":
    unittest.main()
