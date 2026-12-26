"""9.0.9 im Browser: Eltern-Seite „Serien“ (Ordner eintragen, Vorgabe, eigene Werte), Serien-Bereich mit Preis nach Länge, Kopfzeile."""
import os
import unittest

import test_908_videothek_browser as b8
import test_909_serien_ordner as so
import test_v9_videothek_browser as vb
from test_hoerbuch import BAUM
from test_video import testvideo


@unittest.skipIf(vb.sync_playwright is None, "Playwright fehlt – make venv")
class SerienImBrowser(vb.VideothekImBrowser):
    elternseite, bereich, bestaetigen = b8.ImBrowser.elternseite, b8.ImBrowser.bereich, b8.ImBrowser.bestaetigen
    lesen = so.Basis.lesen

    def setUp(self):
        super().setUp()
        film = testvideo()

        def mit(baum):
            return {k: mit(v) if isinstance(v, dict) else film for k, v in baum.items()}
        BAUM.update(mit(so.SERIEN))
        self.laengen = {p.replace("@s2", o): m * 60 for o in ("@s1", "@s2") for p, m in ((so.BAGGER, 25), (so.KURZ, 5), (so.NASS, 40))}
        self.v.laengen().update(self.laengen)

    def bild(self, s, name):
        if os.environ.get("BILDER"):
            s.screenshot(path=os.path.join(os.environ["BILDER"], name + ".png"), full_page="eltern" in name)

    def test_eltern_tragen_ordner_ein_und_stellen_je_serie_ein(self):
        s = self.elternseite("#medien/serien")
        s.get_by_label("Name am Fernseher").fill("YouTube-Serien")
        s.get_by_label("Freigabelink").fill(self.link + "/GibtEsNicht")
        s.click("text=Hinzufügen")
        s.wait_for_selector(".eh-meldung.zeigen.fehler")
        self.assertEqual(s.get_by_label("Name am Fernseher").input_value(), "YouTube-Serien", "nichts noch einmal tippen")
        s.get_by_label("Freigabelink").fill(self.link + "/YT")
        s.click("text=Hinzufügen")
        s.wait_for_selector("h3:has-text('YouTube-Serien')")
        self.lesen()
        serie = s.locator(".eh-vt-serie:has(summary:has-text('Checker Tobi'))")
        serie.wait_for(timeout=15000)
        vorgabe = s.locator(".eh-vt-serie:has(summary:has-text('Vorgabe'))")
        vorgabe.locator("summary").click()
        with s.expect_response("**/api/eltern/videothek"):
            vorgabe.get_by_text("Fest je Folge").click()
        with s.expect_response("**/api/eltern/videothek"):
            vorgabe.get_by_text("Nach Länge").click()
        with s.expect_response("**/api/eltern/videothek"):
            vorgabe.get_by_label("Minuten am Tag, höchstens").fill("50")
        s.wait_for_timeout(200)
        vorgabe.locator("summary").click()
        serie = s.locator(".eh-vt-serie:has(summary:has-text('Checker Tobi'))")
        with s.expect_response("**/api/eltern/videothek"):
            serie.locator("summary .eh-schalter").click()
        serie.locator("summary > span").click()
        s.wait_for_selector("text=je 5 bis 40 Minuten lang")
        s.wait_for_selector("text=Das macht 2 bis 16 💎 je Folge.")
        with s.expect_response("**/api/eltern/videothek"):
            serie.get_by_text("Fester Preis").click()
        with s.expect_response("**/api/eltern/videothek"):
            serie.get_by_text("Nach Folgen").click()
        s.wait_for_selector("text=die ganze Serie kostet 20 💎")
        with s.expect_response("**/api/eltern/videothek"):
            serie.get_by_label("Je 10 Minuten 💎").fill("6")
        s.wait_for_selector("text=Das macht 3 bis 24 💎 je Folge.")
        self.bild(s, "eltern-serien")
        w = self.v.e()["serien"]
        self.assertEqual((w["@s1"]["minuten"], w["@s1/Checker Tobi"]["je10"]), (50, 6))
        for breite in (360, 1280):
            s.set_viewport_size({"width": breite, "height": 844})
            s.evaluate("() => document.querySelectorAll('details').forEach((d) => { d.open = true; })")
            s.wait_for_timeout(300)
            self.assertEqual(s.evaluate(b8.PASSFORM, None), [])
            self.bild(s, "eltern-serien-%d" % breite)
        self.assertEqual(self.fehler, [])

    def test_serien_am_fernseher(self):
        for name, ordner in (("TV-Serien", "TV"), ("YouTube-Serien", "YT")):
            self.v.ordner_aendern({"name": name, "link": self.link + "/" + ordner})
        self.lesen()
        self.v.laengen().update(self.laengen)
        self.v.einstellen({"serien": {"@s1": {"an": True}, "@s2": {"an": True, "preis_art": "laenge", "grenze": "minuten", "minuten": 45}}})
        s = self.videothek()
        self.bereich(s, "Serien")
        s.wait_for_timeout(600)
        self.bild(s, "tv-serien")
        self.text(s, "TV-Serien")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("ArrowDown")
        self.text(s, "YouTube-Serien")
        s.click(".vt-karte:has-text('Checker Tobi')")
        s.wait_for_selector(".vt-folge:has-text('25 Min. · 💎 10')")
        self.assertIn("45 Minuten", s.inner_text(".vt-detail"))
        self.assertEqual(s.evaluate(b8.PASSFORM, ".vt"), [])
        self.bild(s, "tv-serie")
        s.click(".vt-folge:has-text('Kurz')")
        self.bestaetigen(s)
        s.wait_for_selector(".vt-folge:has-text('ausgeliehen')")
        self.assertEqual(self.geld, 98)
        self.assertEqual(self.fehler, [])


for _n in [n for n in dir(vb.VideothekImBrowser) if n.startswith("test_")]:
    setattr(SerienImBrowser, _n, None)


if __name__ == "__main__":
    unittest.main()
