"""v9: Spiele-Bibliothek - eigene Spiele, Retro und Programme in einer Übersicht, „Zuletzt gespielt“, Auswahl und Start."""
import os
import sys
import threading
import unittest
from datetime import timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import retro, web  # noqa: E402
from test_81_retro import MitRetroPie  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

GEWAEHLT = "() => document.querySelector('.gewaehlt')?.dataset.id"
IDS = "(art) => [...document.querySelectorAll(`.zeile[data-art=\"${art}\"] [data-id]`)].map((k) => k.dataset.id)"


class Daten(MitRetroPie):
    def test_zu_zweit_aus_der_spieleliste(self):
        for text, ja in (("1-4", True), ("2", True), ("1 - 2", True), ("1", False), ("", False), (None, False)):
            self.assertEqual(retro.zu_zweit(text), ja, text)
        katalog = self.hub.retro_welt.katalog()["spiele"]
        erwartet = {k for k, s in katalog.items() if retro.zu_zweit(s["spieler"])}
        self.assertTrue(erwartet)
        self.assertEqual({s["id"] for s in self.hub.retro_welt.bereich()["zweit"]}, erwartet)

    def test_ausgeblendetes_fehlt_auch_zu_zweit(self):
        weg = self.hub.retro_welt.bereich()["zweit"][0]["id"]
        self.hub.retro_welt.eltern_speichern({"systeme_aus": [], "spiele_aus": [weg], "lieblinge": []})
        self.assertNotIn(weg, [s["id"] for s in self.hub.retro_welt.bereich()["zweit"]])

    def test_wann_zuletzt(self):
        jetzt = self.uhr()
        for tage, app in ((3, "spiel-vier"), (1, "spiel-keks"), (0, "spiel-vier"), (0, "gute-nacht")):
            self.hub.nutzung.zaehle(jetzt - timedelta(days=tage), app, 5, True)
        wann = self.hub.spiele_wann()
        self.assertEqual(set(wann), {"spiel-vier", "spiel-keks"}, "nur Spiele, kein Hörbuch")
        self.assertEqual(wann["spiel-vier"], jetzt.strftime("%Y%m%dT%H"))
        self.assertLess(wann["spiel-keks"], wann["spiel-vier"])


def mit_programm(hub):
    apps = [dict(a, aktiv=True) if a["id"] in ("prog-tuxpaint", "prog-gcompris") else a for a in hub.eltern_daten()["apps"]]
    hub.katalog_aendern(apps)
    hub.programm_which = lambda name: "/usr/games/" + name              # 9.1: Kacheln gibt es nur für installierte Programme


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(MitRetroPie):
    def foto(self, s, name):
        if os.environ.get("FF_FOTOS"):
            s.wait_for_timeout(700)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], name + ".png"))

    def seite(self, ansicht="studio", vorher=None, breite=1280):
        h = self.hub
        mit_programm(h)
        h.einstellungen["startseite"] = {"lieblinge": ["spiel-keks", "spiel-malen"], "thema": "huegel", "ansicht": ansicht}
        if vorher:
            vorher()
        h.system.laeuft = False
        server = web.baue_server(web.KioskHandler, h, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = b.new_page(viewport={"width": breite, "height": breite * 9 // 16})
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        s.locator("[data-id=ordner-spiele]").click()
        s.wait_for_selector('.zeile[data-art="bib"]')
        return s

    def gespielt(self):
        """Erst Keks-Wache, dann ein Retro-Spiel, zuletzt Vier in einer Reihe - jeweils in einer anderen Stunde."""
        self.hub.starte("spiel-keks")
        self.hub.nutzung.zaehle(self.uhr(), "spiel-keks", 5, True)
        self.hub.ort(None)
        self.uhr.weiter(3600)
        self.assertTrue(self.hub.retro_starten("snes", "Sternenflitzer (Europe).sfc")[0])
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 6)
        self.aufhoeren()
        self.uhr.weiter(3600)
        self.hub.starte("spiel-vier")
        self.hub.nutzung.zaehle(self.uhr(), "spiel-vier", 5, True)
        self.hub.ort(None)

    def test_zuletzt_gemischt_und_starten(self):
        s = self.seite(vorher=self.gespielt)
        self.assertEqual(s.evaluate(IDS, "bib bib-zuletzt")[:3],
                         ["zuletzt:spiel-vier", "zuletzt:retro:snes/Sternenflitzer (Europe).sfc", "zuletzt:spiel-keks"])
        self.assertEqual(s.evaluate(GEWAEHLT), "zuletzt:spiel-vier", "OK spielt gleich weiter")
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.getElementById('hinweis').textContent.includes('geht')")
        self.assertIn(("spiel", "start"), self.hub.system.aufrufe)
        self.assertEqual(self.fehler, [])

    def test_auswahl_nur_mit_pfeilen(self):
        s = self.seite(vorher=self.gespielt)
        s.keyboard.press("ArrowDown")
        self.assertEqual(s.evaluate(GEWAEHLT), "filter-alle")
        alle = s.evaluate(IDS, "bib")
        self.assertIn("ordner-retro", alle)
        self.assertIn("prog-tuxpaint", alle)
        gesehen = {}
        for name in ("lieblinge", "zweit", "kurz", "programme"):
            s.keyboard.press("ArrowRight")
            s.keyboard.press("Enter")
            s.wait_for_selector("[data-id=filter-%s].an.gewaehlt" % name)
            gesehen[name] = s.evaluate(IDS, "bib")
        self.assertEqual(gesehen["lieblinge"][0], "spiel-keks")
        self.assertIn("retro:nes/Turbo Igel.nes", gesehen["lieblinge"])
        self.assertIn("spiel-vier", gesehen["zweit"])
        self.assertTrue(any(x.startswith("retro:") for x in gesehen["zweit"]))
        self.assertIn("spiel-puzzle", gesehen["kurz"])
        self.assertEqual(set(gesehen["programme"]), {"prog-tuxpaint", "prog-gcompris"})
        s.keyboard.press("ArrowDown")                                       # aus der Auswahl in die Kacheln und nach Hause
        self.assertIn(s.evaluate(GEWAEHLT), gesehen["programme"])
        s.keyboard.press("Escape")
        self.assertEqual(s.evaluate(GEWAEHLT), "ordner-spiele")
        s.keyboard.press("Enter")
        s.wait_for_selector("[data-id=filter-alle].an")
        self.assertEqual(self.fehler, [])

    def test_nach_dem_spiel_an_derselben_stelle(self):
        s = self.seite()
        self.assertEqual(s.locator('[data-art="bib bib-zuletzt"]').count(), 0, "noch nichts gespielt: keine leere Reihe")
        s.locator("[data-id=filter-zweit]").click()
        s.keyboard.press("ArrowDown")
        for _ in range(4):
            if s.evaluate(GEWAEHLT) == "spiel-vier":
                break
            s.keyboard.press("ArrowRight" if _ else "ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_function("() => FernsehFranzi.zustand.overlay?.id === 'spiel-vier' && !FernsehFranzi.zustand.overlay.laedt")
        for _ in range(4):
            if not s.evaluate("() => Boolean(FernsehFranzi.zustand.overlay)"):
                break
            s.keyboard.press("Escape")
        s.wait_for_selector("[data-id=filter-zweit].an")
        self.assertEqual(s.evaluate(GEWAEHLT), "spiel-vier")
        self.assertEqual(self.fehler, [])

    def test_gesperrt_bleibt_gesperrt(self):
        """Überall in der Bibliothek gilt dieselbe Sperre wie auf der Kachel, und OK startet nichts."""
        self.gespielt()
        self.hub.system.aufrufe.clear()
        self.hub.ort(None)
        echt = self.hub._start_app
        self.hub._start_app = lambda app, *a: (False, "Für heute ist die Spielzeit um.", "zeit") if app["id"] in ("games", "spiel-vier") else echt(app, *a)
        s = self.seite()
        zu = s.evaluate("() => [...document.querySelectorAll('.kachel.gesperrt')].map((k) => k.dataset.id)")
        self.assertIn("zuletzt:spiel-vier", zu)
        self.assertIn("spiel-vier", zu)
        self.assertIn("zuletzt:retro:snes/Sternenflitzer (Europe).sfc", zu)
        self.assertEqual(s.evaluate(GEWAEHLT), "zuletzt:spiel-vier")
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.getElementById('hinweis').textContent.includes('Spielzeit um')")
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        self.assertFalse(s.evaluate("() => Boolean(FernsehFranzi.zustand.overlay)"))
        self.assertNotIn(("spiel", "start"), self.hub.system.aufrufe)
        self.assertFalse(self.hub.retro_starten("snes", "Sternenflitzer (Europe).sfc")[0], "auch der Server lehnt ab")

    def test_nichts_ragt_hinaus(self):
        s = self.seite(vorher=self.gespielt)
        for ansicht in ("studio", "kino", "buehne", "konsole", "klar"):
            self.hub.profile.aendern({"id": "p1", "oberflaeche": ansicht})
            s.wait_for_function("(a) => document.body.dataset.ansicht === a", arg=ansicht)
            falsch = s.evaluate("""() => [...document.querySelectorAll('#reihen [data-f]')].filter((k) => { const r = k.getBoundingClientRect();
                return r.left < 0 || r.right > innerWidth || [...k.querySelectorAll('.name, .zusatz')].some((t) => t.getBoundingClientRect().bottom > r.bottom + 1); }).map((k) => k.dataset.id)""")
            self.foto(s, "bibliothek-" + ansicht)
            self.assertEqual(falsch, [], ansicht)


if __name__ == "__main__":
    unittest.main()
