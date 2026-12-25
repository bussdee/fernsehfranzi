"""8.0.199: Lernzeit für jede App wählbar (auch eingebaute); im Elternbereich steht nirgends mehr „null“;
„Meine Songs“ lassen sich ohne Mikro anhören."""
import glob
import os
import re
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kern, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

PIN = "482913"
DOM_AUFRUF = re.compile(r"\.(replaceChildren|append|prepend|before|after|replaceWith)\(")


def oberste_argumente(s, start):
    """Text der obersten Argument-Ebene eines Aufrufs (verschachtelte Klammern ausgeblendet)."""
    tiefe, flach, j = 1, "", start
    while tiefe and j < len(s):
        c = s[j]
        if c in "([{":
            tiefe += 1
        elif c in ")]}":
            tiefe -= 1
        elif tiefe == 1:
            flach += c
        j += 1
    return flach


class KeinNullImDom(unittest.TestCase):
    def test_kein_null_als_kind_von_append_und_replacechildren(self):
        """append(null)/replaceChildren(null) schreibt sichtbar „null“ - anders als el(), das leere Kinder überspringt."""
        funde = []
        for p in sorted(glob.glob(os.path.join(REPO, "web/js/**/*.js"), recursive=True)):
            s = open(p, encoding="utf-8").read()
            for m in DOM_AUFRUF.finditer(s):
                if re.search(r"\b(null|undefined)\b", oberste_argumente(s, m.end())):
                    funde.append("%s:%d" % (os.path.relpath(p, REPO), s.count("\n", 0, m.start()) + 1))
        self.assertEqual(funde, [], "statt null bitte \"\" übergeben")


class Lernzeit(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)
        self.hub = neuer_hub(self.ordner.name, Uhr(MITTWOCH))

    def test_eingebaute_app_als_lernzeit(self):
        self.hub.einstellungen_aendern({"spielzimmer": {"spiel-malen": {"lernen": True}, "spiel-lernen": {"lernen": False}}})
        apps = {a["id"]: a for a in self.hub.spielzimmer()}
        self.assertTrue(apps["spiel-malen"]["lernen"])
        self.assertFalse(apps["spiel-lernen"]["lernen"])
        self.assertFalse(kern.erst_lernen(apps["spiel-malen"]))          # Lern-Apps sind nie durch Erst-dann gesperrt
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"spielzimmer": {"spiel-malen": {"lernen": "ja"}}})


SUCHE = r"""() => { const r = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) if (/\b(null|undefined|NaN)\b/.test(w.currentNode.textContent)) r.push(w.currentNode.textContent.trim().slice(0, 80));
  return r; }"""


class ElternSeiten(unittest.TestCase):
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

    def test_kein_null_und_lernzeit_schalter(self):
        s = self.browser.new_page(viewport={"width": 1280, "height": 900})
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto(self.url); s.fill(".eh-pin", PIN); s.click("text=Anmelden"); s.wait_for_selector(".eh-leiste")
        for reiter in ("aussehen", "bass", "mehr", "apps"):
            s.evaluate("h => location.hash = '#' + h", reiter); s.wait_for_timeout(700)
            self.assertEqual(s.evaluate(SUCHE), [], reiter)
        s.evaluate("location.hash = '#apps/bereich-spiele'")
        zeile = s.locator('.eh-app-zeile[data-app="spiel-keks"]'); zeile.wait_for()
        self.assertGreater(s.locator(".eh-app-chip", has_text="Lernzeit").count(), 5)      # jede App hat den Schalter
        zeile.locator(".eh-app-chip", has_text="Lernzeit").click()
        s.wait_for_timeout(800)
        snake = next(a for a in self.hub.spielzimmer() if a["id"] == "spiel-keks")
        self.assertTrue(snake["lernen"])                                    # eingebaute App als Lernzeit gespeichert
        self.assertEqual(fehler, [])
        s.close()


class SongOhneMikro(unittest.TestCase):
    """Am PC ohne Mikro: Song anhören läuft durch; Mitspielen fällt mit Hinweis aufs Vorspielen zurück."""
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.ordner = tempfile.TemporaryDirectory()
        cls.hub = neuer_hub(cls.ordner.name, Uhr(MITTWOCH))
        cls.hub.bass_linie_speichern({"linie": {"titel": "Unser Lied", "tempo": 160, "schritte": [["A", 0], None, ["A", 2], ["E", 0]]}})
        cls.srv = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"), cls.ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.srv.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])   # kein Mikro

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close(); cls.ordner.cleanup()

    def oeffne(self):
        kontext = self.browser.new_context(viewport={"width": 1600, "height": 900}, bypass_csp=True)
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(fehler, []))
        s.goto(self.url.rstrip("/") + "/#spiel-bassabenteuer")          # 8.1: im Musikstudio - Deep-Link
        s.wait_for_selector(".ba-seite .knopfreihe")
        return s

    def waehle(self, s, text):
        knoepfe = s.locator(".ba-seite .knopfreihe .knopf")
        s.wait_for_function("t => [...document.querySelectorAll('.ba-seite .knopfreihe .knopf')].some(k => k.textContent.includes(t))", arg=text)
        texte = knoepfe.all_text_contents()
        jetzt = next((i for i in range(len(texte)) if "gewaehlt" in (knoepfe.nth(i).get_attribute("class") or "")), 0)
        for _ in range((next(i for i, t in enumerate(texte) if text in t) - jetzt) % len(texte)):
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")

    def test_anhoeren(self):
        s = self.oeffne()
        self.assertIn("Meine Songs", s.inner_text(".ba-seite"))
        self.waehle(s, "Meine Songs"); self.waehle(s, "Unser Lied"); self.waehle(s, "Anhören")
        s.wait_for_selector(".nb-feld .nb-note")
        self.assertEqual(s.locator(".nb-note").all_text_contents(), ["A", "H·2", "E"])
        s.wait_for_selector("text=Nochmal anhören", timeout=15000)
        self.waehle(s, "Anderer Song")
        s.wait_for_selector("text=Welchen Song spielen wir?")

    def test_mitspielen_ohne_mikro_spielt_vor(self):
        s = self.oeffne()
        self.waehle(s, "Meine Songs"); self.waehle(s, "Unser Lied"); self.waehle(s, "Mitspielen")
        s.wait_for_selector(".ba-muster"); s.keyboard.press("Enter")
        s.wait_for_function("document.querySelector('.overlay-inhalt').innerText.includes('Mitspielen geht nur mit Mikro')", timeout=10000)
        s.wait_for_selector("text=Nochmal anhören", timeout=15000)


if __name__ == "__main__":
    unittest.main()
