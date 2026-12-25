"""Lernort auf der Eltern-Seite (Handy), Urkunde und die Rätsel-Türen im Labyrinth, die ihre Fragen aus den Lernpaketen holen."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.parse
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_lernen import richtig  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
SID = "sachkunde-3-raum/steinzeit"


class Basis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-lernort-eltern-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 11, 18, 15, 30))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"inhalte": {"klasse": 3}})

    def uebe(self, sid):
        o = self.hub.lernort
        st = o.starte({"art": "station", "sid": sid})
        while st["aufgabe"]:
            a = o.stand()._aktuelle(o.quelle())
            st = o.antwort({"runde": st["runde"], "pos": st["pos"], "antwort": richtig(a), "sekunden": 12})["weiter"]
        o.ende({"runde": st["runde"]})

    def server(self, art):
        s = web.baue_server(art, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]


class Raetsel(Basis):
    def pruefe(self, fragen):
        for f in fragen:
            self.assertEqual(f["antworten"].count(f["richtig"]), 1, f)
            self.assertEqual(len(set(f["antworten"])), len(f["antworten"]), f)
            self.assertGreaterEqual(len(f["antworten"]), 2, f)
            self.assertTrue(all(isinstance(x, str) for x in f["antworten"]), f)

    def test_jede_frage_hat_genau_eine_richtige_antwort(self):
        for klasse in (1, 2, 3, 4):
            self.hub.einstellungen_aendern({"inhalte": {"klasse": klasse}})
            for _ in range(15):
                r = self.hub.lernort.raetsel()
                self.assertEqual(set(r), {"mathe", "deutsch", "sachkunde"})
                self.assertTrue(r["mathe"], "Klasse %d ohne Rechenrätsel" % klasse)
                for fragen in r.values():
                    self.pruefe(fragen)

    def test_fach_aus_liefert_leere_liste_und_zaehlt_nicht_als_lernen(self):
        self.hub.lernort.eltern_aendern({"faecher": {"mathe": False}})
        self.assertEqual(self.hub.lernort.raetsel()["mathe"], [])
        self.assertEqual(self.hub.lernort.uebersicht()["karten"], 0)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(Basis):
    def setUp(self):
        super().setUp()
        p = sync_playwright().start()
        self.addCleanup(p.stop)
        self.browser = p.chromium.launch()
        self.addCleanup(self.browser.close)
        self.fehler = []

    def seite(self, **mehr):
        s = self.browser.new_context(**mehr).new_page()
        s.set_default_timeout(10000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.on("console", lambda m: m.type == "error" and "/bilder/" not in m.location.get("url", "") and self.fehler.append(m.text + " " + m.location.get("url", "")))
        return s

    def eltern(self):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.url = self.server(web.LanHandler)
        s = self.seite(viewport={"width": 375, "height": 820})
        s.goto(self.url + "/eltern.html")
        s.fill("input", PIN)
        s.keyboard.press("Enter")
        s.wait_for_selector(".eh-inhalt")
        s.evaluate("location.hash = '#lernen/lernquiz'")
        s.wait_for_selector(".el-zahlen")
        return s

    def warte(self, s, pruefung):
        for _ in range(40):
            if pruefung():
                return
            s.wait_for_timeout(100)
        self.fail("nicht gespeichert: %r" % self.hub.lernort.einst())

    def test_einstellungen_und_eigene_station(self):
        s, einst = self.eltern(), self.hub.lernort.einst
        s.locator(".eh-zeile", has_text="Klasse").first.locator("select").select_option("4")
        self.warte(s, lambda: einst()["klasse"] == 4)
        s.locator(".eh-zeile", has_text="Dauer").locator("input").fill("15")
        self.warte(s, lambda: einst()["minuten"] == 15)
        s.locator(".eh-zeile", has_text="Neues").locator("input").fill("50")          # Summe 120: nicht speichern, sondern sagen
        self.assertIn("es müssen 100 sein", s.inner_text(".el-summe"))
        s.wait_for_timeout(900)
        self.assertEqual(einst()["anteile"], [60, 30, 10])
        s.locator(".eh-zeile", has_text="Wiederholung").locator("input").fill("40")
        self.warte(s, lambda: einst()["anteile"] == [40, 50, 10])
        s.locator("[data-gruppe='paket-Klasse 4'] summary").click()
        s.locator("[data-gruppe='paket-Klasse 4'] .eh-schalter").first.click()
        self.warte(s, lambda: len(einst()["pakete_aus"]) == 1)
        s.get_by_role("button", name="+ Station").click()
        s.get_by_placeholder("Name, z. B. Diktat Woche 12").fill("Lernwörter")
        s.get_by_role("button", name="+ Aufgabe").click()
        s.get_by_placeholder("Frage oder Aufgabe").fill("Was ist richtig geschrieben?")
        s.get_by_placeholder("Richtige Antwort").fill("Fahrrad")
        self.assertTrue(s.locator(".el-noch").is_visible(), "ohne falsche Antwort noch nicht fertig")
        s.get_by_placeholder("Falsche Antwort", exact=True).fill("Farrad")
        self.warte(s, lambda: einst()["eigene"] and einst()["eigene"][0]["aufgaben"])
        self.assertIn("Lernwörter", [x["name"] for x in self.hub.lernort.karte("deutsch")["stationen"]])
        self.assertLessEqual(s.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.assertEqual(self.fehler, [])

    def test_englisch_woerter_speichern_laesst_die_klasse_in_ruhe(self):
        s = self.eltern()
        s.locator(".eh-zeile", has_text="Klasse").first.locator("select").select_option("4")
        self.warte(s, lambda: self.hub.lernort.klasse() == 4)
        karte = s.locator(".eh-karte", has_text="Englisch-Wörter aus der Schule")
        karte.locator("textarea").fill("dog = Hund")
        karte.get_by_role("button", name="Speichern").click()
        self.warte(s, lambda: self.hub.einstellungen["inhalte"].get("englisch"))
        self.assertEqual(self.hub.lernort.klasse(), 4)

    def test_bericht_und_urkunde(self):
        for _ in range(3):
            self.uebe(SID)
            self.uhr.jetzt += timedelta(days=1)
        s = self.eltern()
        self.assertIn("Steinzeit", s.inner_text(".eh-lernen"))
        with s.context.expect_page() as neu:
            s.locator("button", has_text="Drucken").click()
        u = neu.value
        u.wait_for_selector("#blatt")
        self.assertEqual(u.inner_text("#station"), "Steinzeit")
        self.assertIn("November 2026", u.inner_text("#datum"))
        self.assertNotIn("Steinzeit", urllib.parse.urlsplit(u.url).query, "Angaben bleiben hinter dem #")
        pdf = u.pdf(prefer_css_page_size=True, print_background=True)
        self.assertEqual(pdf.count(b"/Type /Page\n") or pdf.count(b"/Type /Page "), 1, "genau ein Blatt")
        u.goto("about:blank")
        u.goto(self.url + "/urkunde.html")
        self.assertTrue(u.locator("#leer").is_visible())
        self.assertEqual(self.fehler, [])

    def tuer(self, antwort_fragen):
        """Franzis Burg, erstes Stockwerk mit einer Rätsel-Tür zwei Schritte vor dem Start."""
        url = self.server(web.KioskHandler)
        s = self.seite(viewport={"width": 1280, "height": 720})
        with open(os.path.join(REPO, "web/js/spiele/labyrinth-abenteuer.js"), encoding="utf-8") as f:
            quelltext = f.read()
        self.assertIn("#S..#.....#", quelltext)
        s.route("**/labyrinth-abenteuer.js*", lambda r: r.fulfill(body=quelltext.replace("#S..#.....#", "#S.?#.....#", 1), content_type="text/javascript"))
        if antwort_fragen is None:
            s.route("**/api/lernen/raetsel", lambda r: r.fulfill(status=200, body='{"mathe": [], "deutsch": [], "sachkunde": []}', content_type="application/json"))
        with s.expect_response("**/api/lernen/raetsel") as antwort:
            s.goto(url + "/#spiel-labyrinth")
        self.fragen = [f for l in antwort.value.json().values() for f in l]
        s.locator(".knopf", has_text="Franzis Burg").first.click()
        s.wait_for_selector(".lab-intro")
        s.keyboard.press("Enter")
        s.wait_for_selector(".labyrinth canvas")
        for _ in range(2):
            s.keyboard.press("ArrowUp")
            s.wait_for_timeout(500)
        s.wait_for_selector(".lab-raetsel")
        return s

    def beantworte(self, s, richtige):
        for _ in range(5):
            if (s.inner_text(".lab-raetsel .gewaehlt") == richtige):
                break
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".lab-raetsel", state="detached")

    def test_raetseltuer_fragt_aus_den_paketen_und_geht_auf(self):
        s = self.tuer(True)
        je = {" ".join(f["frage"].split()): f for f in self.fragen}      # die Seite zeigt doppelte Leerzeichen als eines
        f = je[" ".join(s.inner_text(".lab-raetsel .witz").split())]
        self.assertEqual(s.locator(".lab-raetsel .knopf").all_inner_texts(), f["antworten"])
        falsch = next(x for x in f["antworten"] if x != f["richtig"])
        self.beantworte(s, falsch)
        s.keyboard.press("ArrowUp")                                     # Tür ist noch zu und fragt wieder
        s.wait_for_selector(".lab-raetsel")
        self.beantworte(s, je[" ".join(s.inner_text(".lab-raetsel .witz").split())]["richtig"])
        s.keyboard.press("ArrowUp")
        s.wait_for_timeout(500)
        self.assertEqual(s.locator(".lab-raetsel").count(), 0, "offen")
        self.assertEqual(self.fehler, [])

    def test_raetseltuer_ohne_pakete_fragt_das_einmaleins(self):
        s = self.tuer(None)
        a, b = s.inner_text(".lab-raetsel .witz").split(" = ")[0].split(" · ")
        self.beantworte(s, str(int(a) * int(b)))
        s.keyboard.press("ArrowUp")
        s.wait_for_timeout(500)
        self.assertEqual(s.locator(".lab-raetsel").count(), 0)


if __name__ == "__main__":
    unittest.main()
