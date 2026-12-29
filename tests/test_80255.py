"""8.0.255–8.0.258: Franzi sagt mehr verschiedene Sätze, mehr Bass-Missionen, Auflösungs-Schalter an einer Stelle,
Figuren-Einzelbilder mit Nummer in Klammern („Idle (5).png“)."""
import datetime
import os
import random
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bass_lernen as bl, franzi as fm, huepfen_figuren as hf, sprueche, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

PIN = "482913"


class FranziSaetze(unittest.TestCase):
    def test_viele_saetze_je_stimmung(self):
        for s in fm.SAETZE:
            self.assertGreaterEqual(1 + len(fm.MEHR_SAETZE.get(s, ())), 4, s)
        self.assertGreaterEqual(sum(len(v) for v in fm.MEHR_SAETZE.values()), 140)

    def test_keine_wiederholung_in_kurzer_folge(self):
        z, t = {}, datetime.datetime(2026, 12, 17, 8, 0)
        folge = []
        for i in range(8):
            folge.append(fm.satz_waehlen(z, t + datetime.timedelta(minutes=10 * i), "froehlich"))
        self.assertEqual(len(set(folge)), len(folge))
        self.assertEqual(fm.satz_waehlen(z, t + datetime.timedelta(minutes=71), "froehlich"), folge[-1])   # gleicher Takt

    def test_sprueche_mischen(self):
        sprueche._ZULETZT.clear()
        lage = {"wetter": "sonne"}
        texte = [sprueche.waehle({"witze": True}, MITTWOCH, lage)["text"] for _ in range(12)]
        self.assertEqual(len(set(texte)), 12)                  # die letzten 12 kommen nicht gleich wieder
        k = [t for _, t, _ in sprueche.kandidaten({}, datetime.datetime(2026, 12, 3, 9), {})]
        self.assertTrue(set(sprueche.ADVENT) <= set(k))
        self.assertTrue(set(sprueche.JAHRESZEIT["winter"]) <= set(k))
        self.assertTrue(sprueche.waehle({}, MITTWOCH, {}, random.Random(1)))


class BassInhalte(unittest.TestCase):
    def test_neue_missionen_gueltig(self):
        ids = [m["id"] for m in bl.MISSIONEN]
        self.assertEqual(len(ids), len(set(ids)))
        for neu in ("takt-5", "takt-6", "takt-7", "treppe-e", "bund-dis", "bund-ais", "springer", "linie-4", "linie-4-takt", "linie-5"):
            m = bl.MISSION[neu]
            self.assertTrue(all(v in bl.MISSION for v in m["voraus"]), neu)
            self.assertTrue(set(m["faehigkeiten"]) <= set(bl.FAEHIGKEITEN), neu)
            for z in m.get("ziele", []):
                self.assertIn(z, bl.GRIFFE)
                if m["typ"] == "griff" and bl.GRIFFE[z][1]:
                    self.assertNotIn(z, ("E", "A", "D", "G"))


class FigurKlammerNummer(unittest.TestCase):
    def test_idle_klammer(self):
        self.assertEqual(hf._stamm("png/Idle (5).png"), "idle")
        self.assertEqual(hf._stamm("Run_03.png"), "run")
        self.assertEqual(hf._stamm("walk[2].png"), "walk")
        dateien = {"%03d.png" % i: "png/%s (%d).png" % (p, n) for i, (p, n) in
                   enumerate((p, n) for p in ("Idle", "Run", "Jump", "Dead") for n in range(1, 11))}
        posen = hf.posen_erkennen(dateien, {k: (934, 641) for k in dateien})
        self.assertEqual(len(posen["stehen"]["dateien"]), 10)
        self.assertEqual(len(posen["laufen"]["dateien"]), 10)
        self.assertEqual(len(posen["springen"]["dateien"]), 10)


class AufloesungKarte(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.ordner = tempfile.TemporaryDirectory()
        cls.hub = neuer_hub(cls.ordner.name, Uhr(MITTWOCH))
        cls.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        cls.srv = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"), cls.ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.srv.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close(); cls.ordner.cleanup()

    def test_stufe_setzt_alles(self):
        s = self.browser.new_page(viewport={"width": 1280, "height": 900})
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(self.url); s.fill(".eh-pin", PIN); s.click("text=Anmelden"); s.wait_for_selector(".eh-leiste")
        s.evaluate("location.hash = '#mehr/geraet/bild'")
        karte = s.locator(".eh-karte", has_text="Bild & Auflösung").first
        karte.wait_for()
        self.assertNotIn("null", karte.inner_text())
        karte.get_by_text("Pi 5 / PC", exact=False).click()
        s.wait_for_timeout(1200)
        e = self.hub.einstellungen
        self.assertEqual(e["chromium"]["aufloesung"], "1080p")
        self.assertEqual(e["design"]["animation"], "hoch")
        if os.environ.get("FOTO"):
            karte.screenshot(path=os.environ["FOTO"])
        self.assertEqual(fehler, [])
        s.close()


if __name__ == "__main__":
    unittest.main()
