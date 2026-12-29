"""FernsehFranzi 9 - Mein Tag, Reiter „Meins“ (Jugend): eigene Listen, Prüfungen, Lern-Timer und was die Eltern davon sehen."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import mein_plan, profile, rechte, sicherung, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 15, 16, 0)                                    # Dienstag


class Fall(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-plan-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(JETZT)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"name": "Mia"})
        self.hub.profile.aendern({"id": "p1", "stufe": "jugend"})
        self.p = self.hub.mein_plan

    def tun(self, tun, **mehr):
        return self.p.aendern(dict(mehr, tun=tun))

    def server(self, handler, port=0):
        s = web.baue_server(handler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", port))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]


class Listen(Fall):
    def test_aufgabe_ist_morgen_weg_gewohnheit_zaehlt_tage(self):
        self.tun("neu", art="aufgabe", text="  Referat   ausdrucken ")
        d = self.tun("neu", art="gewohnheit", text="Dehnen")
        self.assertEqual([p["text"] for p in d["punkte"]], ["Referat ausdrucken", "Dehnen"])
        for p in d["punkte"]:
            d = self.tun("haken", id=p["id"], an=True)
        self.assertEqual([(p["erledigt"], p["serie"]) for p in d["punkte"]], [(True, 0), (True, 1)])
        self.uhr.weiter(24 * 3600)
        d = self.p.fuer_tv()
        self.assertEqual([(p["text"], p["erledigt"], p["serie"]) for p in d["punkte"]], [("Dehnen", False, 1)])
        d = self.tun("haken", id=d["punkte"][0]["id"], an=True)
        self.assertEqual(d["punkte"][0]["serie"], 2)
        self.assertEqual(self.tun("haken", id=d["punkte"][0]["id"], an=False)["punkte"][0]["serie"], 1)
        self.uhr.weiter(2 * 24 * 3600)
        self.assertEqual(self.p.fuer_tv()["punkte"][0]["serie"], 0, "ein Tag Pause beendet die Reihe")

    def test_offene_aufgabe_bleibt(self):
        self.tun("neu", art="aufgabe", text="Buch zurückgeben")
        self.uhr.weiter(5 * 24 * 3600)
        self.assertEqual(len(self.p.fuer_tv()["punkte"]), 1)

    def test_pruefungen_zaehlen_herunter_und_gehen(self):
        self.tun("pruefung", text="Mathe", datum="2026-12-18")
        d = self.tun("pruefung", text="Bio", datum="2026-12-16")
        self.assertEqual([(p["text"], p["tage"]) for p in d["pruefungen"]], [("Bio", 1), ("Mathe", 3)])
        self.uhr.weiter(24 * 3600)
        self.assertEqual([(p["text"], p["tage"]) for p in self.p.fuer_tv()["pruefungen"]], [("Bio", 0), ("Mathe", 2)])
        self.uhr.weiter(24 * 3600)
        self.assertEqual([p["text"] for p in self.p.fuer_tv()["pruefungen"]], ["Mathe"])

    def test_lernzeit_heute_und_diese_woche_ohne_diamanten(self):
        vorher = self.hub.diamanten.verdient
        self.tun("lernen", sekunden=1500)
        self.uhr.weiter(24 * 3600)
        self.assertEqual(self.tun("lernen", sekunden=900)["lernen"], {"heute_min": 15, "woche_min": 40})
        self.uhr.weiter(6 * 24 * 3600)
        self.assertEqual(self.p.fuer_tv()["lernen"], {"heute_min": 0, "woche_min": 0})
        self.assertEqual(self.hub.diamanten.verdient, vorher)

    def test_falsches_aendert_nichts(self):
        self.tun("neu", art="aufgabe", text="Lesen")
        vorher = self.p.fuer_tv()
        for d in ({}, {"tun": "neu", "art": "x", "text": "a"}, {"tun": "neu", "art": "aufgabe", "text": "  "}, {"tun": "neu", "art": "aufgabe", "text": "x" * 41},
                  {"tun": "neu", "art": "aufgabe", "text": "lesen"}, {"tun": "haken", "id": "nein"}, {"tun": "pruefung", "text": "A", "datum": "2026-12-14"},
                  {"tun": "pruefung", "text": "A", "datum": "2028-01-01"}, {"tun": "pruefung", "text": "A", "datum": 5}, {"tun": "lernen", "sekunden": 0},
                  {"tun": "lernen", "sekunden": True}, {"tun": "lernen", "sekunden": 9999}, {"tun": "teilen", "was": "alles", "an": True},
                  {"tun": "teilen", "was": "listen", "an": 1}):
            with self.assertRaises(ValueError, msg=str(d)):
                self.p.aendern(d)
        self.assertEqual(self.p.fuer_tv(), vorher)

    def test_beschaedigte_datei_haelt_nichts_auf(self):
        pfad = os.path.join(self.ordner, mein_plan.DATEI)
        with open(pfad, "w", encoding="utf-8") as f:
            json.dump({"punkte": [5, {"id": "zz", "text": "x"}, {"id": "0123abcd", "art": "gewohnheit", "text": "Gut", "tage": ["quatsch", 3]}],
                       "pruefungen": "nein", "lernen": {"2026-12-15": "viel"}, "teilen": {"listen": "ja"}}, f)
        d = self.p.fuer_tv()
        self.assertEqual(([p["text"] for p in d["punkte"]], d["pruefungen"], d["lernen"]["heute_min"], d["teilen"]["listen"]), (["Gut"], [], 0, False))
        with open(pfad, "w", encoding="utf-8") as f:
            f.write("{kaputt")
        self.assertEqual(self.p.fuer_tv()["punkte"], [])

    def test_datei_gehoert_der_person_und_kommt_in_die_sicherung(self):
        self.assertIn(mein_plan.DATEI, profile.PERSON_DATEIEN)
        self.assertIn(mein_plan.DATEI, sicherung.PROFIL_DATEIEN)


class Privat(Fall):
    def test_eltern_sehen_nur_freigegebenes(self):
        self.tun("neu", art="gewohnheit", text="Geheimsache")
        self.tun("pruefung", text="Mathe", datum="2026-12-18")
        self.tun("lernen", sekunden=600)
        e = self.p.fuer_eltern()["personen"]
        self.assertEqual([(x["name"], x["punkte"], x["pruefungen"], x["lernen"]) for x in e], [("Mia", None, None, None)])
        self.tun("teilen", was="pruefungen", an=True)
        e = self.p.fuer_eltern()
        self.assertEqual(e["personen"][0]["pruefungen"][0]["text"], "Mathe")
        self.assertNotIn("Geheimsache", json.dumps(e))
        self.tun("teilen", was="pruefungen", an=False)
        self.assertIsNone(self.p.fuer_eltern()["personen"][0]["pruefungen"])

    def test_jede_person_hat_ihre_eigene_liste(self):
        self.tun("neu", art="aufgabe", text="Von Mia")
        self.tun("teilen", was="listen", an=True)
        jonas = self.hub.profile.anlegen({"name": "Jonas", "stufe": "jugend"})["id"]
        kind = self.hub.profile.anlegen({"name": "Kim", "stufe": "kind"})["id"]
        self.hub.profile.wechseln(jonas, eltern=True)
        self.assertEqual(self.p.fuer_tv()["punkte"], [])
        self.tun("neu", art="aufgabe", text="Von Jonas")
        e = {x["name"]: x["punkte"] for x in self.p.fuer_eltern()["personen"]}
        self.assertEqual((sorted(e), e["Jonas"], [p["text"] for p in e["Mia"]]), (["Jonas", "Mia"], None, ["Von Mia"]), "Kim ist noch „Kind“")
        self.hub.profile.wechseln(kind, eltern=True)
        self.assertFalse(self.p.erlaubt())
        self.hub.profile.wechseln("p1", eltern=True)
        self.assertEqual([p["text"] for p in self.p.fuer_tv()["punkte"]], ["Von Mia"])

    def test_nur_stufe_jugend_auch_an_der_route(self):
        for stufe in rechte.STUFEN:
            self.assertEqual(rechte.pruefe({"stufe": stufe, "postfach": True}, "mein_plan").erlaubt, stufe == "jugend", stufe)
        url = self.server(web.KioskHandler)

        def status(daten=None):
            r = urllib.request.Request(url + "/api/meintag/plan", data=daten and json.dumps(daten).encode(), headers={"Content-Type": "application/json", "X-FF-Token": self.hub.token})
            try:
                with urllib.request.urlopen(r, timeout=10) as a:
                    return a.status
            except urllib.error.HTTPError as f:
                return f.code
        self.assertEqual((status(), status({"tun": "neu", "art": "aufgabe", "text": "A"})), (200, 200))
        self.hub.profile.aendern({"id": "p1", "stufe": "kind"})
        self.assertEqual((status(), status({"tun": "neu", "art": "aufgabe", "text": "B"})), (403, 403))
        self.hub.profile.aendern({"id": "p1", "stufe": "jugend"})
        self.assertEqual([p["text"] for p in self.p.fuer_tv()["punkte"]], ["A"], "nichts verloren, nichts dazu")

    def test_probelauf_der_eltern_zeigt_die_liste_nicht(self):
        self.assertIn("/api/meintag/plan", web.LanHandler.PROBE_GESPERRT)

    def test_kachel_ist_da_auch_ohne_listen_der_eltern(self):
        def da():
            return any(k["id"] == "spiel-meintag" for k in self.hub.kacheln())
        self.assertTrue(da())
        self.hub.profile.aendern({"id": "p1", "stufe": "kind"})
        self.assertFalse(da())


@unittest.skipIf(sync_playwright is None, "Playwright fehlt")
class AmFernseher(Fall):
    def oeffnen(self, pw):
        self.server(web.KioskHandler, PORT)
        s = pw.chromium.launch().new_page(viewport={"width": 1280, "height": 720})
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.clock.install(time=JETZT)
        s.goto(URL + "/#spiel-meintag")
        s.wait_for_selector(".mt-seite .mt-held")
        return s

    def tasten(self, s, *tasten):
        for t in tasten:
            s.keyboard.press(t)
            s.wait_for_timeout(60)

    def test_eintragen_abhaken_pruefung_freigeben(self):
        with sync_playwright() as pw:
            s = self.oeffnen(pw)
            self.assertIn("Lernen", s.inner_text(".mt-gross"))
            self.tasten(s, "ArrowDown", "Enter")                                       # Neu
            s.wait_for_selector(".mt-gross:has-text('Aufgabe')")
            self.tasten(s, "ArrowDown", "Enter")                                       # Gewohnheit -> Tastatur
            s.wait_for_selector(".mt-tastatur")
            s.clock.run_for(800)
            s.keyboard.type("Dehnen")
            self.tasten(s, "ArrowUp", "ArrowRight", "ArrowRight", "Enter")             # letzte Reihe, „Fertig“
            s.wait_for_selector(".mt-gross:has-text('Dehnen')")
            self.tasten(s, "Enter")
            s.wait_for_selector(".mt-schritt.erledigt:has-text('Dehnen')")
            self.assertEqual(self.p.fuer_tv()["punkte"][0]["serie"], 1)
            # Prüfung: eine Woche voraus vorgeschlagen, mit den Pfeilen verschoben
            s.locator(".mt-schritt:has-text('Neu')").click()
            s.locator(".mt-schritt:has-text('Prüfung')").click()
            s.wait_for_selector(".mt-tastatur")
            s.clock.run_for(800)
            s.keyboard.type("Physik 10")
            self.tasten(s, "ArrowUp", "ArrowRight", "ArrowRight", "Enter")
            s.wait_for_selector(".mt-gross:has-text('22. Dezember')")
            self.tasten(s, "ArrowRight", "ArrowUp")
            s.wait_for_selector(".mt-gross:has-text('16. Dezember')")
            self.tasten(s, "ArrowUp")                                                  # vor heute geht es nicht
            self.assertIn("16. Dezember", s.inner_text(".mt-gross"))
            self.tasten(s, "Enter")
            s.wait_for_selector(".mt-schritt:has-text('Physik 10'):has-text('morgen')")
            s.locator(".mt-schritt:has-text('Was deine Eltern sehen')").click()
            s.wait_for_selector(".mt-schritt:has-text('nur für dich')")
            self.tasten(s, "Enter")
            s.wait_for_selector(".mt-schritt:has-text('sichtbar')")
            self.assertEqual(self.p.fuer_tv()["teilen"], {"listen": True, "pruefungen": False, "lernen": False})
            self.tasten(s, "Escape")                                                   # erst zurück zur Übersicht, dann zu
            s.wait_for_selector(".mt-schritt:has-text('1 von 3')")
            s.locator(".mt-schritt:has-text('Löschen')").click()
            s.locator(".mt-schritt:has-text('Dehnen')").click()
            s.wait_for_selector(".mt-wort:has-text('Wirklich löschen?')")
            self.tasten(s, "ArrowDown", "Enter")
            s.wait_for_selector(".mt-schritt:has-text('Neu')")
            self.assertEqual(self.p.fuer_tv()["punkte"], [])
            self.tasten(s, "Escape")
            s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])

    def test_lern_timer_zaehlt_nur_das_lernen(self):
        with sync_playwright() as pw:
            s = self.oeffnen(pw)
            self.tasten(s, "Enter", "Enter")                                           # Lernen -> 25 / 5
            s.wait_for_selector(".mt-lernen:has-text('Runde 1 von 4')")
            s.clock.run_for(25 * 60 * 1000 + 1500)
            s.wait_for_selector(".mt-lernen:has-text('Pause')")
            s.wait_for_timeout(300)
            self.assertEqual(self.p.fuer_tv()["lernen"]["heute_min"], 25)
            s.clock.run_for(5 * 60 * 1000 + 1500)
            s.wait_for_selector(".mt-lernen:has-text('Runde 2 von 4')")
            s.clock.run_for(10 * 60 * 1000)
            self.tasten(s, "Escape")                                                   # früher Schluss: die 10 Minuten zählen
            s.wait_for_selector(".mt-schritt:has-text('heute 35 min')")
            self.tasten(s, "Enter", "Enter")
            s.clock.run_for(5 * 60 * 1000)
            s.keyboard.press("Alt+F4")                                                  # von außen geschlossen: das Gelernte zählt auch
            s.wait_for_selector(".overlay", state="detached")
            s.wait_for_timeout(500)
            self.assertEqual(self.p.fuer_tv()["lernen"]["heute_min"], 40)
        self.assertEqual(self.fehler, [])

    def test_eltern_seite_zeigt_nur_freigegebenes(self):
        self.tun("neu", art="gewohnheit", text="Geheimsache")
        self.tun("pruefung", text="Mathe", datum=(date(2026, 12, 15) + timedelta(days=3)).isoformat())
        self.tun("teilen", was="pruefungen", an=True)
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        url = self.server(web.LanHandler) + "/"
        with sync_playwright() as pw:
            s = pw.chromium.launch().new_page(viewport={"width": 1280, "height": 900})
            s.goto(url)
            s.fill(".eh-pin", "482913")
            s.click("button:has-text('Anmelden')")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#meintag/meintag/eigenes")
            k = s.locator(".eh-eigenes")
            k.locator("text=Mathe").wait_for()
            self.assertIn("in 3 Tagen", k.inner_text())
            self.assertNotIn("Geheimsache", s.content())


if __name__ == "__main__":
    unittest.main()
