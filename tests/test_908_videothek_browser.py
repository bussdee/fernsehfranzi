"""9.0.8 im Browser: Bereiche „Filme“ und „Serien“, Folge und ganze Serie holen, Elternbereich, Fernseher-Ansicht, Texte passen."""
import os
import unittest

import test_v9_videothek as vt
import test_v9_videothek_browser as vb
from fernsehfranzi import web

with open(os.path.join(vb.REPO, "tests", "passform.js"), encoding="utf-8") as _d:
    PASSFORM = _d.read().split("*/", 1)[1].strip()
LANG = "Das unglaublich lange und geheimnisvolle Abenteuer der Forscherinnen"


@unittest.skipIf(vb.sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(vb.VideothekImBrowser):
    VIDEOTHEK = {"film_archiv": {"an": True, "preis": 30}, "serien": {"Serie S": {"an": True, "ganz": 60, "folge": 10, "tag": 2}}}

    def bereich(self, s, name):
        s.keyboard.press("ArrowUp")
        for _ in range(4):
            if s.inner_text(".vt-kopf .gewaehlt") == name:
                break
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-bereich.an:has-text('%s')" % name)

    def bestaetigen(self, s):
        s.wait_for_selector(".vt-dialog")
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")

    def test_folge_und_ganze_serie_mit_der_fernbedienung(self):
        s = self.videothek()
        self.bereich(s, "Serien")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail.serie")
        self.assertIn("2 Folgen", s.inner_text(".vt-detail"))
        s.keyboard.press("Enter")
        self.bestaetigen(s)
        s.wait_for_selector(".vt-folge:has-text('ausgeliehen')")
        self.assertEqual((self.geld, self.v.aktive()[0]["weg"]), (90, "folge"))
        s.wait_for_timeout(600)                                        # kurz nach dem Bezahlen zählt OK nicht (doppelter Druck)
        s.click(".vt-detail .b-knopf:has-text('Ganze Serie')")
        self.bestaetigen(s)
        s.wait_for_selector("text=Diese Serie gehört dir.")
        self.assertEqual(self.geld, 30)
        s.wait_for_timeout(500)
        s.click(".vt-detail .b-knopf.haupt")
        self.spielt(s)
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-detail.serie")
        self.assertEqual(self.fehler, [])

    def test_film_aus_dem_archiv(self):
        self.v.paket_aendern({"aktion": "ja", "titel": [vt.A], "aktiv": True})
        s = self.videothek()
        self.bereich(s, "Filme")
        s.click(".vt-karte:has-text('Film B')")
        s.wait_for_selector(".vt-detail .b-knopf:has-text('30')")
        s.keyboard.press("Enter")
        self.bestaetigen(s)
        self.text(s, "Ausgeliehen")
        self.assertEqual((self.geld, self.v.aktive()[0]["weg"], self.v.uebersicht()["woche_zahl"]), (70, "archiv", 0))
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-bereich.an:has-text('Filme')")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-bereich.an:has-text('Start')")
        self.assertEqual(self.fehler, [])

    def test_lange_namen_passen(self):
        self.v.name = lambda pfad: LANG
        s = self.videothek()
        for name in ("Filme", "Serien"):
            self.bereich(s, name)
            s.wait_for_timeout(300)
            self.assertEqual([x for x in s.evaluate(PASSFORM, ".vt") if LANG[:20] not in x], [])
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail.serie")
        self.assertEqual(s.evaluate(PASSFORM, ".vt"), [])

    def elternseite(self, ziel, breite=390):
        self.hub.pin_festlegen(vb.PIN, erster_start_am_tv=True)
        s = self.seite(web.LanHandler, breite, 844)
        s.fill(".eh-pin", vb.PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.evaluate("(z) => { location.hash = z; }", ziel)
        return s

    def test_eltern_stellen_serie_und_archiv_ein_und_sehen_den_fernseher(self):
        s = self.elternseite("#medien/serien")                         # 9.0.9: eigene Seite
        s.click(".eh-vt-serie summary > span")
        with s.expect_response("**/api/eltern/videothek"):
            s.get_by_label("Folgen am Tag, höchstens").fill("3")
        s.evaluate("() => { location.hash = '#medien/videothek'; }")
        s.wait_for_selector("text=Preis je Film")
        if s.locator("text=Verstanden").count():
            s.click("text=Verstanden")
        with s.expect_response("**/api/eltern/videothek"):
            s.get_by_label("Preis je Film 💎").fill("35")
        self.assertEqual((self.v.e()["serien"]["Serie S"]["tag"], self.v.e()["film_archiv"]["preis"]), (3, 35))
        self.assertEqual(self.v.e()["serien"]["Serie S"]["ganz"], 60)
        s.click("text=So sieht es euer Kind")
        tv = s.frame_locator(".eh-tv-bild")
        tv.locator(".vt-reihe").first.wait_for(timeout=20000)
        tv.locator(".vt-bereich:has-text('Serien')").click()
        s.keyboard.press("Enter")
        tv.locator(".vt-detail.serie").wait_for()
        s.keyboard.press("Enter")
        tv.locator(".vt-dialog").wait_for()
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")
        tv.locator("text=Nur zum Ansehen").first.wait_for()
        self.assertEqual((self.v.aktive(), self.geld, self.hub.aktuell), ([], 100, None))
        s.click(".eh-tv-zu")
        s.wait_for_selector(".eh-tv", state="detached")

    def test_ansicht_nur_mit_eltern_sitzung(self):
        s = self.elternseite("#heute")
        adresse = "/fernseher-ansicht"
        self.assertEqual(s.evaluate("(a) => fetch(a).then((r) => r.status)", adresse), 404)
        s.evaluate("""() => import('/js/gemeinsam.js').then((m) => m.sende('/api/eltern/probe-start', {}))""")
        r = s.evaluate("(a) => fetch(a).then(async (r) => [r.status, r.headers.get('content-security-policy'), await r.text()])", adresse)
        self.assertEqual(r[0], 200)
        self.assertIn("frame-ancestors 'self'", r[1])
        self.assertNotIn(self.hub.token, r[2])
        self.assertEqual(s.evaluate("() => fetch('/api/hoerbuch/datei?app=archiv-video&pfad=x').then((r) => r.status)"), 409)

    def test_elternseiten_ohne_abgeschnittene_texte(self):
        for breite in (360, 1280):
            s = self.elternseite("#heute", breite)
            for ziel in ("heute", "regeln/erinnerungen", "meintag/meintag", "medien/videothek", "medien/serien", "medien/videothek/freigeben", "musik/musik/auswahl", "musik/musik/shop", "musik/hoerbuecher/auswahl", "medien", "mehr/ausprobieren", "mehr/klaenge"):
                s.evaluate("(z) => { location.hash = '#' + z; }", ziel)
                s.wait_for_timeout(800)
                s.evaluate("() => document.querySelectorAll('details').forEach((d) => { d.open = true; })")
                s.wait_for_timeout(300)
                with self.subTest(breite=breite, ziel=ziel):
                    self.assertEqual(s.evaluate(PASSFORM, None), [])

    def test_musik_archiv_mit_vielen_bands(self):
        namen = ["%s %d" % (b, n) for b in "ABCDEFGHIJKL" for n in range(5)]
        self.hub.einstellungen_aendern({"archiv": dict(self.hub.einstellungen["archiv"], musik={"ordner": self.link, "freigaben": {"A 0": {}, "Alt": {}}})})
        echt = self.hub.archiv_inhalt
        self.hub.archiv_inhalt = lambda art: {"eintraege": [{"pfad": n, "name": n, "ordner": True} for n in namen]} if art == "musik" else echt(art)
        s = self.elternseite("#medien/filme_musik")
        s.wait_for_selector(".eh-quelle:has-text('1 frei · 59 aus')")
        self.assertEqual(s.locator(".eh-wahl").count(), 0, "zugeklappt")
        s.get_by_label("Band oder Album suchen").fill("c 3")
        s.locator(".eh-wahl[data-pfad='C 3']").get_by_role("button", name="Frei").click()
        s.wait_for_timeout(500)
        s.get_by_label("Band oder Album suchen").fill("")
        s.wait_for_selector(".eh-quelle:has-text('2 frei · 58 aus')")
        s.wait_for_timeout(300)
        self.assertEqual(set(self.hub.einstellungen["archiv"]["musik"]["freigaben"]), {"A 0", "Alt", "C 3"})


for _n in [n for n in dir(vb.VideothekImBrowser) if n.startswith("test_")]:   # die alten Tests laufen in ihrer eigenen Datei
    setattr(ImBrowser, _n, None)


if __name__ == "__main__":
    unittest.main()
