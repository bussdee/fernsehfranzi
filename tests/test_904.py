"""9.0.4: Zeichentablett (Tasten am Stift, Malen mit Druck), Übersicht „Verdienen“ und Drucken mit Freigabe der Eltern."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "eingabe"), os.path.join(REPO, "kiosk"), os.path.join(REPO, "tests")]

import eingabe  # noqa: E402
import kiosk  # noqa: E402
from fernsehfranzi import motivation, tablett, verdienen, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import URL, PORT  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

STIFT_JS = """(punkte) => { const b = document.querySelector('.ml-buehne, .zt-blatt'), r = b.getBoundingClientRect();
  punkte.forEach(([art, x, y, druck, knopf], i) => b.dispatchEvent(new PointerEvent(art, { pointerId: 7, pointerType: 'pen', bubbles: true, cancelable: true,
    clientX: r.left + x * r.width, clientY: r.top + y * r.height, pressure: druck, button: knopf ?? (art === 'pointermove' ? -1 : 0), buttons: druck ? 1 : 0 }))); }"""
DUNKEL_JS = """([x, von, bis]) => { const c = document.querySelector('.ml-farbe'), d = c.getContext('2d').getImageData(Math.round(x * c.width), 0, 1, c.height).data;
  let n = 0; for (let y = Math.round(von * c.height); y < bis * c.height; y++) if (d[y * 4] < 200) n++; return n; }"""


class StiftTasten(unittest.TestCase):
    def setUp(self):
        self.getan = []
        self.logik = eingabe.Logik(self.getan.append)

    def lage(self, app, extern=True, tasten=None, **mehr):
        self.logik.status = dict({"aktuell": app, "app_extern": extern, "running": False,
                                  "tablett": {"da": True, "tasten": tasten or dict(tablett.VORGABE), "aufloesung": "720p"}}, **mehr)

    def test_eigene_seiten_bekommen_die_taste_selbst(self):
        self.lage("spiel-malen", extern=False)
        self.logik.stift_knopf(1)
        self.logik.stift_knopf(2)
        self.assertEqual(self.getan, [("taste", "F18"), ("taste", "F19")])

    def test_tux_paint(self):
        self.lage("prog-tuxpaint")
        self.logik.stift_knopf(1)
        self.logik.stift_knopf(2)
        self.logik.stift_knopf(2)
        self.assertEqual(self.getan, [("kombi", ["LEFTCTRL", "Z"]), ("klick", eingabe.TUX_RADIERER, (1280, 720)),
                                      ("klick", eingabe.TUX_MALEN, (1280, 720))])

    def test_radierer_faengt_nach_neustart_wieder_an(self):
        self.lage("prog-tuxpaint")
        self.logik.stift_knopf(2)
        self.lage("prog-kolourpaint")
        self.logik.stift_knopf(2)                  # dort gibt es ihn nicht: nichts
        self.lage("prog-tuxpaint")
        self.logik.stift_knopf(2)
        self.assertEqual([a[1] for a in self.getan], [eingabe.TUX_RADIERER] * 2)

    def test_retropie_und_nichts(self):
        self.lage("games", running=True)
        self.logik.stift_knopf(1)
        self.lage("prog-tuxpaint", tasten={"1": "nichts", "2": "farbe"})
        self.logik.stift_knopf(1)
        self.logik.stift_knopf(2)
        self.assertEqual(self.getan, [])


class Einstellung(unittest.TestCase):
    def test_nur_abweichungen_und_eltern_drehen(self):
        self.assertEqual(tablett.aendern({}, {"tasten": {"1": "rueckgaengig", "2": "farbe"}}), {"tasten": {"2": "farbe"}})
        self.assertEqual(tablett.aendern({"drehen": 180}, {"druck": "fest"}), {"tasten": {}, "druck": "fest", "drehen": 180})
        with self.assertRaises(ValueError):
            tablett.aendern({}, {"drehen": 180})
        self.assertEqual(tablett.aendern({}, {"drehen": 180}, eltern=True)["drehen"], 180)
        for falsch in ({"tasten": {"3": "farbe"}}, {"tasten": {"1": "rm"}}, {"druck": 5}, {"x": 1}, {"tasten": []}):
            with self.assertRaises(ValueError):
                tablett.aendern({}, falsch, eltern=True)

    def test_labwc_dreht_und_nimmt_es_zurueck(self):
        with open(os.path.join(REPO, "system", "labwc", "rc.xml"), encoding="utf-8") as f:
            vorlage = f.read()
        gedreht = kiosk.rc_mit_tablett(vorlage, 180)
        self.assertIn('<tablet rotate="180" />', gedreht)
        self.assertEqual(kiosk.rc_mit_tablett(gedreht, 180), gedreht)
        self.assertEqual(kiosk.rc_mit_tablett(kiosk.rc_mit_regeln(gedreht, ["tuxpaint"]), 0), kiosk.rc_mit_regeln(vorlage, ["tuxpaint"]))
        self.assertEqual(kiosk.rc_mit_tablett(gedreht, 0), vorlage)


class MitHub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-904-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 28, 15)))


class Server(MitHub):
    def test_meldung_und_status(self):
        self.assertFalse(self.hub.status()["tablett"]["da"])
        self.hub.tablett_gemeldet({"name": "Stift", "stufen": 2047})
        self.assertTrue(self.hub.status()["tablett"]["da"])
        self.hub.tablett_aendern({"tasten": {"1": "farbe"}})
        self.assertEqual(self.hub.status()["tablett"]["tasten"], {"1": "farbe", "2": "radierer"})
        self.hub.tablett_gemeldet({})
        self.assertIsNone(self.hub.tablett_anzeige()["geraet"])

    def test_drehen_geht_an_den_kiosk(self):
        nr = self.hub.auftraege_seit(10 ** 9)[1] if hasattr(self.hub, "auftraege_seit") else self.hub.auftrag_nr
        self.hub.tablett_aendern({"drehen": 180}, eltern=True)
        self.assertTrue([a for a in self.hub.auftraege if a["nr"] > nr and a["art"] == "tablett" and a["drehen"] == 180])


def verdienst_einrichten(hub):
    """Alles an, was Diamanten oder Zeit bringt (Montag, 28.12.2026, 15 Uhr)."""
    alle = list(range(7))
    hub.einstellungen_aendern({
        "meintag": {"aktiv": True, "lesen": {"aktiv": True, "ziel_min": 15},
                    "routinen": [{"nr": 1, "name": "Nachmittag", "symbol": "🏠", "zeit": "14:00", "fertig": "17:00", "tage": alle,
                                  "schritte": [{"text": "Brotdose ausräumen", "symbol": "🍱"}, {"text": "Hausaufgaben", "symbol": "✏️"}]},
                                 {"nr": 2, "name": "Morgen", "symbol": "🌅", "zeit": "06:30", "fertig": "07:30", "tage": alle,
                                  "schritte": [{"text": "Zähne putzen", "symbol": "🪥"}]}],
                    "aufgaben": [{"nr": 1, "text": "Zimmer aufräumen", "symbol": "🧹", "tage": alle, "sterne": 3}]},
        "motivation": {"aktiv": True, "belohnung_min": 30, "belohnung_sterne": 2, "belohnung_text": "Eis essen", "serie_tage": 3},
        "familie": dict(hub.familie.einstellungen(), lernbonus=dict(hub.familie.einstellungen()["lernbonus"], aktiv=True),
                        bewegungspause=dict(hub.familie.einstellungen()["bewegungspause"], aktiv=True))})
    hub.motivation_takt(hub.uhr())


class Verdienen(MitHub):
    def eintraege(self):
        return {e["id"]: e for e in self.hub.mein_konto()["verdienen"]}

    def test_alle_wege_mit_dem_echten_lohn(self):
        verdienst_einrichten(self.hub)
        e = self.eintraege()
        self.assertEqual((e["liste-1"]["dia"], e["liste-1"]["stand"], e["liste-1"]["ziel"]), (2, "offen", "spiel-meintag"))
        self.assertNotIn("liste-2", e, "Verpasstes steht nicht da")
        self.assertEqual((e["aufgabe-1"]["dia"], e["lesen"]["dia"]), (3, 1))
        self.assertEqual((e["truhe"]["dia"], e["truhe"]["extra"], e["truhe"]["stand"]), (2, "Eis essen", "immer"))
        self.assertEqual(e["lernzeit"]["dia"], 1)
        self.assertEqual(e["tag-lernen"]["dia"], 1)
        self.assertTrue(set(e) >= {"serie", "tagesrunde", "station", "ueben"}, sorted(e))
        self.assertEqual(set(verdienen.AUFGABE_ZIEL), set(motivation.AUFGABEN))

    def test_was_da_steht_kommt_auch_an(self):
        verdienst_einrichten(self.hub)
        lohn, vorher = self.eintraege()["liste-1"]["dia"], self.hub.diamanten.verdient
        for schritt in (0, 1):
            self.hub.meintag_abhaken(1, schritt, True)
        self.assertEqual(self.hub.diamanten.verdient - vorher, lohn)
        self.assertEqual(self.eintraege()["liste-1"]["stand"], "geschafft")
        self.hub.aufgabe_melden(1)
        self.assertEqual(self.eintraege()["aufgabe-1"]["stand"], "wartet")

    def test_gelangweilt_zaehlt_doppelt(self):
        verdienst_einrichten(self.hub)
        self.hub.laune_jetzt = lambda jetzt=None: "gelangweilt"
        e = self.eintraege()
        self.assertEqual((e["tag-lernen"]["dia"], e["bewegung"]["dia"]), (2, 2))
        self.assertFalse([x for x in e.values() if "min" in x], "9.0.6: keine Zeit als Belohnung")

    def test_erwachsene_ohne_diamanten(self):
        verdienst_einrichten(self.hub)
        self.hub.diamanten.erlaubt = lambda: False
        liste = self.hub.mein_konto()["verdienen"]
        self.assertTrue(liste)
        self.assertFalse([e for e in liste if e["dia"]])


@unittest.skipIf(sync_playwright is None, "ohne Playwright")
class FernseherBasis(MitHub):
    def setUp(self):
        super().setUp()
        srv = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "zeichnungen"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = pw.chromium.launch()
        self.addCleanup(browser.close)
        self.seite = browser.new_page(viewport={"width": 1280, "height": 720}, bypass_csp=True)
        self.fehler = []
        self.seite.on("pageerror", lambda f: self.fehler.append(str(f)))
        self.addCleanup(lambda: self.assertEqual(self.fehler, []))
        self.seite.set_default_timeout(8000)
        self.seite.goto("http://127.0.0.1:%d/" % srv.server_address[1])
        self.seite.wait_for_selector(".kachel")

    def oeffne(self, app, warte):
        self.seite.wait_for_function("k => window.FernsehFranzi && FernsehFranzi.zeige(k)", arg=app)
        self.seite.locator("[data-id=%s]" % app).first.click()
        self.seite.wait_for_selector(warte)


class AmFernseher(FernseherBasis):
    def strich(self, x, druck, knopf=0):
        self.seite.evaluate(STIFT_JS, [["pointerdown", x - .05, .5, druck, knopf]] + [["pointermove", x - .05 + n * .01, .5, druck] for n in range(1, 11)]
                            + [["pointerup", x + .05, .5, 0]])

    def stift(self, code):
        """Taste am Stift: Der Browser nennt F18/F19 je nach System anders, nur der Tastencode stimmt immer."""
        self.seite.evaluate("c => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'LaunchApplication9', code: c, bubbles: true, cancelable: true }))", code)

    def dunkel(self, x):
        return self.seite.evaluate(DUNKEL_JS, [x, 0.3, 0.7])

    def test_malen_mit_dem_stift(self):
        s = self.seite
        self.oeffne("spiel-malen", ".ml-kachel")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ml-buehne")
        self.strich(.2, .15)
        self.strich(.5, 1.0)
        self.assertGreater(self.dunkel(.2), 0)
        self.assertGreater(self.dunkel(.5), self.dunkel(.2) * 2, "fester drücken malt dicker")
        self.stift("F18")                                          # Rückgängig
        self.assertEqual(self.dunkel(.5), 0)
        self.assertGreater(self.dunkel(.2), 0)
        s.locator(".ml-aktion[data-wert=wieder]").click()
        self.assertGreater(self.dunkel(.5), 0, "doch wieder hin")
        self.stift("F19")                                          # Radierer an
        self.assertEqual(s.locator(".ml-werkzeug.aktiv").get_attribute("data-wert"), "radierer")
        self.strich(.5, 1.0)
        self.assertEqual(self.dunkel(.5), 0, "wegradiert")
        self.stift("F19")
        self.assertEqual(s.locator(".ml-werkzeug.aktiv").get_attribute("data-wert"), "stift")
        self.strich(.7, .8, knopf=2)
        self.assertGreater(self.dunkel(.7), 0, "auch mit gehaltener Stift-Taste")
        self.assertEqual(s.locator(".ml-frage").count(), 0, "die Stift-Taste verlässt das Bild nicht")

    def test_rechtsklick_im_bild_verlaesst_es_nicht_und_maus_malt(self):
        s = self.seite
        self.oeffne("spiel-malen", ".ml-kachel")
        s.keyboard.press("Enter")
        r = s.locator(".ml-buehne").bounding_box()
        s.mouse.move(r["x"] + 100, r["y"] + 100)
        s.mouse.down()
        s.mouse.move(r["x"] + 300, r["y"] + 100, steps=5)
        s.mouse.up()
        self.assertGreater(s.evaluate(DUNKEL_JS, [200 / r["width"], 0, 1]), 5)
        s.locator(".ml-werkzeug[data-wert=rechteck]").click()
        s.mouse.move(r["x"] + 400, r["y"] + 200)
        s.mouse.down()
        s.mouse.move(r["x"] + 500, r["y"] + 300, steps=3)
        s.mouse.up()
        self.assertGreater(s.evaluate(DUNKEL_JS, [450 / r["width"], 0, 1]), 10, "Rechteck: oben und unten eine Linie")
        s.mouse.click(r["x"] + 200, r["y"] + 200, button="right")
        s.wait_for_timeout(150)
        self.assertEqual(s.locator(".ml-frage").count(), 0)
        self.assertEqual(s.locator(".ml-buehne").count(), 1)

    def test_mein_zeichentablett(self):
        s = self.seite
        self.hub.tablett_gemeldet({"name": "Stift", "stufen": 2047})
        self.oeffne("spiel-gestalten", ".gestalten-zeile")
        s.locator(".gestalten-zeile[data-id=tablett]").click()
        s.wait_for_selector(".zt-blatt")
        self.stift("F19")
        s.wait_for_selector(".zt-zeile.zt-an[data-id='2'].gewaehlt")
        s.keyboard.press("ArrowRight")
        s.wait_for_function("document.querySelector(\".zt-zeile[data-id='2']\").textContent.includes('Nächste Farbe')")
        self.assertEqual(self.hub.tablett_anzeige()["tasten"]["2"], "farbe")
        s.evaluate(STIFT_JS, [["pointerdown", .3, .5, .6], ["pointermove", .5, .5, .6]])
        self.assertEqual(s.locator(".zt-druck b").inner_text(), "60 %")
        if os.environ.get("FF_FOTO"):
            s.screenshot(path=os.path.join(os.environ["FF_FOTO"], "tablett.png"))
        s.keyboard.press("Escape")
        s.wait_for_selector(".gestalten-zeile[data-id=tablett]")
        self.oeffne_malen_farbe()

    def oeffne_malen_farbe(self):
        s = self.seite
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.oeffne("spiel-malen", ".ml-kachel")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ml-buehne")
        self.stift("F19")
        self.assertEqual(s.locator(".ml-farbe.ml-zelle.aktiv").get_attribute("data-wert"), "1", "die eigene Belegung gilt")
        if os.environ.get("FF_FOTO"):
            self.strich(.3, .3)
            self.strich(.6, .9)
            s.screenshot(path=os.path.join(os.environ["FF_FOTO"], "malen.png"))

    def test_verdienen(self):
        s = self.seite
        verdienst_einrichten(self.hub)
        for schritt in (0, 1):
            self.hub.meintag_abhaken(1, schritt, True)
        self.hub.familie.offene_meldungen = lambda: []           # das Lob läge sonst über dem Konto
        s.reload()
        s.wait_for_selector(".kachel")
        self.oeffne("spiel-konto", ".seite-reiter-knopf")
        s.keyboard.press("ArrowRight")
        s.wait_for_selector(".kt-lohn")
        self.assertEqual(s.locator(".kt-lohn[data-id=liste-1]").get_attribute("class").split()[2], "geschafft")
        s.keyboard.press("ArrowDown")
        if os.environ.get("FF_FOTO"):
            s.screenshot(path=os.path.join(os.environ["FF_FOTO"], "verdienen.png"))
        self.assertEqual(s.locator(".kt-lohn.gewaehlt").count(), 1)
        s.locator(".kt-lohn[data-id=aufgabe-1]").click()
        s.wait_for_function("FernsehFranzi.zustand.overlay?.id === 'spiel-meintag'")


if __name__ == "__main__":
    unittest.main()
