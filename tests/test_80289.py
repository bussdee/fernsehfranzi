"""8.0.289: Kalender - eigene Einträge (Eltern, Kind), Wiederholungen, Feiertage/Ferien/Feste, Countdowns, Erinnerungen,
Telegram /termin, Kalender-Kachel am Fernseher und Eltern-Karte.

Historie: entstanden mit 8.0.289.
"""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import kalender, telegram, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_telegram44 import TOKEN  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 22, 16, 0)


class Regeln(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-kal-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_pruefen(self):
        for falsch in ({"titel": "", "datum": "2026-12-24"}, {"titel": "X", "datum": "2026-13-01"}, {"titel": "X", "datum": "morgen"},
                       {"titel": "X", "datum": "2026-12-24", "zeit": "25:00"}, {"titel": "X", "datum": "2026-12-24", "art": "party"}):
            with self.assertRaises(ValueError, msg=falsch):
                kalender.pruefe(falsch, "eltern")
        e = kalender.pruefe({"titel": "  Oma   Inge ", "datum": "1956-03-02", "art": "geburtstag"}, "eltern")
        self.assertEqual((e["titel"], e["wiederholen"], e["symbol"]), ("Oma Inge", "jaehrlich", "🎂"))
        self.assertEqual(kalender.pruefe({"titel": "X", "datum": "2026-12-24", "wiederholen": "jaehrlich"}, "kind")["wiederholen"], "nie")
        self.assertTrue(kalender.pruefe({"titel": "X", "datum": "2026-12-24", "zeit": "15:00"}, "kind")["erinnern"])

    def test_wiederholen_und_alter(self):
        training = {"id": "a", "titel": "Training", "datum": "2026-12-01", "zeit": "16:30", "art": "termin", "wiederholen": "woechentlich"}
        oma = {"id": "b", "titel": "Oma", "datum": "1956-12-30", "zeit": "", "art": "geburtstag", "wiederholen": "jaehrlich"}
        schalt = {"id": "c", "titel": "Ben", "datum": "2016-02-29", "zeit": "", "art": "geburtstag", "wiederholen": "jaehrlich"}
        t = kalender.tage([training, oma, schalt], date(2026, 12, 1), date(2027, 3, 1))
        dienstage = [d for d, l in t.items() if any(x["titel"] == "Training" for x in l)]
        self.assertEqual(dienstage[:3], ["2026-12-01", "2026-12-08", "2026-12-15"])
        self.assertEqual(t["2026-12-30"][0]["alter"], 70)
        self.assertEqual(t["2027-02-28"][0]["titel"], "Ben")                           # 29.2. in Nicht-Schaltjahren
        self.assertEqual(kalender.tage([training], date(2026, 11, 1), date(2026, 11, 30)), {})   # vor dem Start nichts

    def test_quellen_und_countdowns(self):
        t = kalender.tage([], date(2026, 12, 1), date(2027, 4, 30), land="SH", ferien=[["2026-12-21", "2027-01-06"]],
                          schultermine=[{"titel": "Zeugnisse", "datum": "2027-01-29", "uhr": ""}])
        self.assertIn("Weihnachten", [x["titel"] for x in t["2026-12-24"]])
        self.assertIn("1. Weihnachtstag", [x["titel"] for x in t["2026-12-25"]])
        self.assertEqual(t["2026-12-21"][0]["titel"], "Ferien beginnen")
        self.assertEqual(t["2027-01-29"][0]["symbol"], "🏫")
        self.assertIn("Ostern", [x["titel"] for x in t["2027-03-28"]])
        cd = kalender.countdowns(t, date(2026, 12, 22))
        self.assertEqual((cd[0]["titel"], cd[0]["tage"]), ("Weihnachten", 2))
        self.assertEqual(cd[1]["titel"], "Silvester")
        self.assertTrue(kalender.ferien_an(date(2027, 1, 2), [["2026-12-21", "2027-01-06"]]))

    def test_erinnerungen(self):
        e = [{"id": "a", "titel": "Zahnarzt", "datum": "2026-12-22", "zeit": "16:10", "art": "termin", "wiederholen": "nie", "erinnern": True, "symbol": "🦷"},
             {"id": "b", "titel": "Oma", "datum": "1956-12-22", "zeit": "", "art": "geburtstag", "wiederholen": "jaehrlich", "symbol": "🎂"},
             {"id": "c", "titel": "Ohne", "datum": "2026-12-22", "zeit": "16:05", "art": "termin", "wiederholen": "nie", "erinnern": False}]
        texte = dict(kalender.faellig(e, JETZT))
        self.assertIn("Um 16:10 Uhr: Zahnarzt", " ".join(texte.values()))
        self.assertIn("Oma (70)", " ".join(texte.values()))
        self.assertNotIn("Ohne", " ".join(texte.values()))
        self.assertEqual(kalender.faellig(e[:1], datetime(2026, 12, 22, 15, 30)), [])  # zu früh

    def test_telegram_termin(self):
        heute = date(2026, 12, 22)
        self.assertEqual(kalender.telegram_termin("24.12. 18:00 Bescherung", heute), {"datum": "2026-12-24", "zeit": "18:00", "titel": "Bescherung"})
        self.assertEqual(kalender.telegram_termin("3.1. Zahnarzt", heute)["datum"], "2027-01-03")       # schon vorbei -> nächstes Jahr
        self.assertEqual(kalender.telegram_termin("5.2.27 9.30 Kino", heute)["zeit"], "09:30")
        for falsch in ("morgen Kino", "31.2. Quatsch", ""):
            with self.assertRaises(ValueError):
                kalender.telegram_termin(falsch, heute)

    def test_kind_grenzen(self):
        e = kalender.anlegen(self.ordner, {"titel": "Papa", "datum": "2026-12-24"}, "eltern")
        with self.assertRaises(ValueError):
            kalender.loeschen(self.ordner, e["id"], "kind")
        k = kalender.anlegen(self.ordner, {"titel": "Lena", "datum": "2026-12-27"}, "kind")
        self.assertTrue(kalender.loeschen(self.ordner, k["id"], "kind"))
        alt, kalender.KIND_MAX = kalender.KIND_MAX, 2
        self.addCleanup(setattr, kalender, "KIND_MAX", alt)
        kalender.anlegen(self.ordner, {"titel": "A", "datum": "2026-12-27"}, "kind")
        kalender.anlegen(self.ordner, {"titel": "B", "datum": "2026-12-27"}, "kind")
        with self.assertRaises(ValueError):
            kalender.anlegen(self.ordner, {"titel": "C", "datum": "2026-12-27"}, "kind")


class ImHub(unittest.TestCase):
    def setUp(self):
        alt, telegram.BASIS = telegram.BASIS, "http://127.0.0.1:9"
        self.addCleanup(setattr, telegram, "BASIS", alt)
        self.ordner = tempfile.mkdtemp(prefix="ff-kal-hub-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(JETZT)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.gemeldet = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.gemeldet.append(text)

    def test_tv_daten_kind_und_melden(self):
        d = self.hub.kalender_tv()
        self.assertEqual((d["heute"], d["monat"]), ("2026-12-22", "2026-12"))
        self.assertEqual(d["countdowns"][0]["titel"], "Weihnachten")
        self.assertTrue(d["darf_eintragen"])
        self.hub.kalender_kind_anlegen({"titel": "Lena besuchen", "datum": "2026-12-27", "zeit": "15:00", "symbol": "🧑‍🤝‍🧑", "von": "eltern"})
        self.assertIn("hat in den Kalender eingetragen: 🧑‍🤝‍🧑 Lena besuchen am 27.12. um 15:00 Uhr", self.gemeldet[-1])
        d = self.hub.kalender_tv("2026-12")
        self.assertEqual(d["eigene"][0]["von"], "kind")                                   # „von“ kommt nicht vom Kind
        self.assertIn("Lena besuchen", [x["titel"] for x in d["tage"]["2026-12-27"]])
        self.assertEqual(self.hub.kalender_tv("2027-01")["monat"], "2027-01")
        self.assertEqual(self.hub.kalender_tv("quatsch")["monat"], "2026-12")
        self.hub.einstellungen_aendern({"kalender": {"kind_eintragen": False, "melden": False}})
        with self.assertRaises(ValueError):
            self.hub.kalender_kind_anlegen({"titel": "X", "datum": "2026-12-28"})

    def test_schultermine_aus_dem_stand(self):
        self.hub.schule.bereit = lambda: True
        self.hub.schule.fuer_tv = lambda: {"aktiv": True, "stand": {"termine": [{"titel": "Elternabend", "datum": "2026-12-28", "uhr": "19:00"}]}}
        self.assertIn("Elternabend", [x["titel"] for x in self.hub.kalender_tv()["tage"]["2026-12-28"]])

    def test_erinnerung_einmal_am_fernseher(self):
        self.hub.kalender_eltern_speichern({"titel": "Zahnarzt", "datum": "2026-12-22", "zeit": "16:10", "symbol": "🦷"})
        self.hub._kalender_takt(self.uhr())
        self.assertIn("Zahnarzt", self.hub.meldung["text"])
        self.hub.meldung = None
        self.hub._kalender_takt(self.uhr())
        self.assertIsNone(self.hub.meldung)

    def test_telegram_befehle(self):
        antworten = []
        self.hub.telegram.antwort = lambda c, text: antworten.append(text)
        papa = {"id": 1, "name": "Papa", "eltern": True}
        self.hub.telegram.befehl(papa, "/termin 24.12. 18:00 Bescherung")
        self.assertIn("Bescherung am 24.12. um 18:00 Uhr", antworten[-1])
        self.hub.telegram.befehl(papa, "/termine")
        self.assertIn("24.12. 📌 Bescherung 18:00", antworten[-1])
        self.hub.telegram.befehl(papa, "/termin irgendwann")
        self.assertIn("So geht's", antworten[-1])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_blatt_tag_und_eintragen(self):
        ordner = tempfile.mkdtemp(prefix="ff-kal-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.kalender_eltern_speichern({"titel": "Oma", "datum": "1956-12-30", "art": "geburtstag"})
        hub.telegram.melde_eltern = lambda *a, **k: []
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-kalender')")
            s.locator("[data-id=spiel-kalender]").click()
            s.wait_for_selector(".kal-raster .kal-tag.heute.gewaehlt")
            self.assertIn("Weihnachten", s.inner_text(".kal-countdowns"))
            self.assertIn("Noch 2× schlafen", s.inner_text(".kal-countdowns"))
            self.assertEqual(s.locator(".kal-tag:not(.fremd)").count(), 31)
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "kalender.png"))
            for _ in range(8):
                s.keyboard.press("ArrowRight")                       # 30.12.
            s.wait_for_function("() => document.querySelector('.kal-tagbox').innerText.includes('Oma wird 70')")
            s.keyboard.press("ArrowLeft")                             # 29.12.
            s.keyboard.press("Enter")
            s.wait_for_selector("text=Etwas eintragen")
            s.keyboard.press("Enter")                                 # ➕ (einziger Eintrag)
            s.wait_for_selector(".kal-form")
            s.keyboard.press("Enter")                                 # Was? -> Vorschläge
            s.keyboard.press("ArrowDown")                             # erster Vorschlag (Training)
            s.keyboard.press("Enter")
            s.wait_for_function("() => document.querySelector('.kal-form').innerText.includes('Training')")
            s.keyboard.press("ArrowDown")                             # Uhrzeit
            s.keyboard.press("ArrowRight")                            # 06:00
            s.keyboard.press("ArrowDown")                             # Erinnern
            s.keyboard.press("ArrowDown")                             # Speichern
            s.keyboard.press("Enter")
            s.wait_for_selector(".kal-raster")
            s.wait_for_function("() => document.querySelector('.kal-tagbox').innerText.includes('Training')")
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "kalender-eingetragen.png"))
            b.close()
        self.assertEqual(fehler, [])
        eigene = hub.kalender_tv()["eigene"]
        self.assertEqual([(e["titel"], e["datum"], e["zeit"], e["von"]) for e in eigene], [("Training", "2026-12-29", "06:00", "kind")])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternKarte(unittest.TestCase):
    def test_eintragen_und_loeschen_am_handy(self):
        ordner = tempfile.mkdtemp(prefix="ff-kal-eltern-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        hub.kalender_kind_anlegen({"titel": "Lena besuchen", "datum": "2026-12-27"})
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            s.clock.set_fixed_time(JETZT)                              # die Karte blendet Vergangenes nach der Uhr des Handys aus
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url)
            s.fill(".eh-pin", "482913")
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#meintag/kalender")
            s.wait_for_selector("text=🧒 vom Kind")
            karte = s.locator(".eh-karte:has-text('📅 Kalender')").first
            karte.locator("input[type=text]").first.fill("Zahnarzt")
            karte.locator("input[type=date]").fill("2027-01-12")
            karte.locator("input[type=time]").fill("09:30")
            karte.locator("text=📅 Eintragen").click()
            s.wait_for_selector("text=12.01.2027 · 09:30 Uhr")
            rechts = s.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-karte *')].map((x) => x.getBoundingClientRect().right))")
            self.assertLessEqual(rechts, 390)
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "eltern-kalender.png"), full_page=True)
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(sorted(e["titel"] for e in hub.kalender_eltern()["eintraege"]), ["Lena besuchen", "Zahnarzt"])


if __name__ == "__main__":
    unittest.main()
