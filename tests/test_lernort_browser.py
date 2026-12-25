"""Lernort am Fernseher mit echtem Server: von der Startseite über die Tagesrunde bis zur Belohnung, nur mit den Tasten der Fernbedienung."""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi, lernpaket, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ORT = """(sel) => { const m = (k) => { const r = k.getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2]; };
  const a = document.querySelector('.lernort .gewaehlt'), z = typeof sel === 'string' ? document.querySelector(sel) : [...document.querySelectorAll(sel[0])].filter((k) => k.hasAttribute('data-f') && k.querySelector('.t, span')?.textContent === sel[1])[0];
  if (!z) return null; if (a === z) return true; const [ax, ay] = m(a), [zx, zy] = m(z); return [zx - ax, zy - ay]; }"""
WEITER = ".lr-rueck .b-knopf"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def starte(self, klasse=3, stufe="kind", mit_franzi=True):
        ordner = tempfile.mkdtemp(prefix="ff-lernort-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 18, 15, 30)))
        if mit_franzi:
            hub.einstellungen_aendern({"franzi": {"aktiv": True}})
            hub.franzi_zustand = franzi.neu(hub.uhr())
        if klasse:
            hub.einstellungen_aendern({"inhalte": {"klasse": klasse}})
        if stufe != "kind":
            hub.profile.recht = lambda: {"id": "1", "stufe": stufe, "postfach": True, "zu": False}
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.s = self.browser.new_page(viewport={"width": 1280, "height": 720})
        self.addCleanup(self.s.close)
        self.fehler = []
        self.s.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        self.s.wait_for_selector(".kachel[data-id=ordner-lernen]")

    def zum_lernort(self):
        self.s.evaluate("document.querySelector('.kachel[data-id=ordner-lernen]').click()")
        self.s.wait_for_selector(".lo-start .lo-held")

    def taste(self, *tasten):
        for t in tasten:
            self.s.keyboard.press(t)

    def geh(self, ziel, ok=True):
        """Nur mit Pfeilen zum Ziel, dann OK."""
        gesehen = set()
        for _ in range(40):
            w = self.s.evaluate(ORT, ziel)
            self.assertIsNotNone(w, ziel)
            if w is True:
                return self.taste("Enter") if ok else None
            waag, senk = "ArrowRight" if w[0] > 0 else "ArrowLeft", "ArrowDown" if w[1] > 0 else "ArrowUp"
            hier = self.s.evaluate("[...document.querySelectorAll('.lernort [data-f]')].indexOf(document.querySelector('.lernort .gewaehlt'))")
            t = senk if abs(w[1]) > 12 and (hier, senk) not in gesehen else waag
            gesehen.add((hier, t))
            self.taste(t)
        self.fail("nicht erreichbar: %s" % (ziel,))

    def loese(self):
        o = self.hub.lernort
        a = o.stand()._aktuelle(o.quelle())
        art, r = a["art"], a.get("richtig")
        if self.s.locator(".lr-lesen").count():
            self.taste("Enter")
        self.s.wait_for_selector('.lr-aufgabe[data-art="%s"]' % art)
        if art == "wahl":
            self.geh([".la-antwort", r])
        elif art == "zahl":
            for z in str(r):
                self.geh([".la-taste", z])
            self.geh(".la-taste.ok")
        elif art == "strahl":
            self.taste(*["ArrowRight"] * ((r - a["von"]) // a["schritt"]), "Enter")
        elif art == "uhr":
            h, m = map(int, r.split(":"))
            self.taste(*["ArrowUp"] * (h % 12), "Enter", *["ArrowUp"] * (m // 5), "Enter", "Enter")
        elif art == "finden":
            i = [lernpaket.blank(t) for t in lernpaket.satzteile(a["satz"])].index(r) + 1
            self.geh(".la-wort:nth-child(%d)" % i)
        elif art in ("ordnen", "legen"):
            for t in a["reihe"] if art == "ordnen" else r.replace(" ", ""):
                self.geh([".la-vorrat [data-f]", t])
            self.taste("Enter")
        elif art == "paare":
            for _, rechts in a["paare"]:
                self.geh([".la-vorrat [data-f]", rechts])
            self.taste("Enter")
        elif art == "sortieren":
            for _, korb in a["dinge"]:
                self.geh(".la-korb:nth-child(%d)" % (korb + 1))
            self.taste("Enter")
        self.s.wait_for_selector(WEITER)
        self.assertEqual(self.s.locator(".lr-rueck.gut").count(), 1, "%s: %s" % (art, self.s.inner_text(".lo-runde")))
        return art

    def spiele(self):
        arten = set()
        while self.hub.lernort.stand().d["offen"] and self.hub.lernort.stand().offen(self.hub.uhr()):
            arten.add(self.loese())
            self.taste("Enter")
            self.s.wait_for_selector(".lr-rueck", state="detached")
        self.s.wait_for_selector(".lo-ende .le-karten")
        return arten

    def test_ganzer_weg_von_der_startseite_bis_zur_belohnung(self):
        self.starte()
        for _ in range(40):                                                       # Startseite: nur Pfeile
            if self.s.evaluate("document.querySelector('.gewaehlt')?.dataset.id") == "ordner-lernen":
                break
            v = self.s.evaluate("""() => { const a = document.querySelector('.gewaehlt').getBoundingClientRect(), z = document.querySelector('[data-id=ordner-lernen]').getBoundingClientRect();
              return Math.abs(z.top - a.top) > 20 ? (z.top > a.top ? 'ArrowDown' : 'ArrowUp') : z.left > a.left ? 'ArrowRight' : 'ArrowLeft'; }""")
            self.taste(v)
        self.taste("Enter")
        self.s.wait_for_selector(".lo-held.gewaehlt")
        self.taste("Enter")
        self.s.wait_for_selector(".lo-runde .lr-kopf")
        arten = self.spiele()
        self.assertGreaterEqual(len(arten), 3, "abwechslungsreich: %s" % arten)
        self.assertIn("Tagesrunde geschafft", self.s.inner_text(".lo-ende"))
        self.assertRegex(self.s.inner_text(".lo-ende"), r"\d Diamant")
        self.assertGreater(self.hub.meintag_zustand["sterne"], 0)
        self.taste("Enter")
        self.s.wait_for_selector(".lo-start")
        self.assertIn("Für heute geschafft", self.s.inner_text(".lo-held"))
        self.assertEqual(self.s.locator(".lo-tage .fertig.heute").count(), 1)
        self.taste("Escape")
        self.s.wait_for_selector(".lernort", state="detached")
        self.assertEqual(self.fehler, [])

    def test_jede_aufgabenart_mit_der_fernbedienung(self):
        self.starte()
        o = self.hub.lernort
        q, je = o.quelle(), {}
        for fach in q.faecher():
            for s in q.stationen(fach):
                st = q.station(s["sid"])
                ids = [x["id"] for x in st.get("aufgaben", [])] + ["m:%d:%d" % (i, n) for i in range(len(st.get("muster", []))) for n in (1, 2, 3)]
                for tid in ids:
                    a = q.aufgabe(s["sid"] + "/" + tid)
                    if a and len(je.setdefault(a["art"], [])) < 2:
                        je[a["art"]].append(s["sid"] + "/" + tid)
        self.assertEqual(set(je), set(lernpaket.ARTEN) - {"tippen"})
        o.starte({"art": "tag"})
        o.stand().d["offen"]["plan"] = [[t, "neu"] for l in je.values() for t in l]
        self.zum_lernort()
        self.taste("Enter")
        self.assertEqual(self.spiele(), set(je))
        self.assertEqual(self.fehler, [])

    def test_pause_behaelt_den_platz_und_fehler_kommen_noch_einmal(self):
        self.starte()
        self.zum_lernort()
        self.taste("Enter")
        self.s.wait_for_selector(".lr-aufgabe, .lr-lesen")
        if self.s.locator(".lr-lesen").count():
            self.taste("Enter")
        gesamt = len(self.hub.lernort.stand().d["offen"]["plan"])
        self.geh([".lr-fuss .b-knopf", "Zeig es mir"]) if self.s.locator(".lr-fuss .t").count() else self.s.evaluate("[...document.querySelectorAll('.lr-fuss .b-knopf')].pop().click()")
        self.s.wait_for_selector(".lr-rueck.ueben")
        self.assertEqual(len(self.hub.lernort.stand().d["offen"]["plan"]), gesamt + 1)
        self.taste("Escape")
        self.s.wait_for_selector(".lo-start")
        self.assertIn("Aufgabe 2 von %d" % (gesamt + 1), self.s.inner_text(".lo-held"))
        self.taste("Enter")
        self.s.wait_for_selector(".lo-runde .lr-nr")
        self.assertEqual(self.s.inner_text(".lr-nr"), "2 / %d" % (gesamt + 1))

    def test_schnell_zweimal_stop_verlaesst_den_lernort(self):
        self.starte()
        self.zum_lernort()
        self.taste("Enter")
        self.s.wait_for_selector(".lo-runde .lr-nr")
        echt = self.hub.lernort.uebersicht
        self.hub.lernort.uebersicht = lambda: time.sleep(.4) or echt()             # langsames Gerät
        self.taste("Escape", "Escape")
        self.s.wait_for_selector(".lernort", state="detached")

    def test_karte_statistik_abzeichen_und_zurueck(self):
        self.starte()
        self.zum_lernort()
        self.geh('.lo-fachkarte[data-fach="sachkunde"]')
        self.s.wait_for_selector(".lp-station.gewaehlt")
        self.assertIn("Ich", self.s.inner_text(".lp-info"))
        self.taste("Escape")
        self.s.wait_for_selector(".lo-start")
        self.assertEqual(self.s.evaluate("document.querySelector('.lernort .gewaehlt').dataset.fach"), "sachkunde")
        for nr, seite in ((1, ".lo-stat"), (2, ".lo-abz")):
            self.geh(".lo-unten .b-knopf:nth-child(%d)" % nr)
            self.s.wait_for_selector(seite)
            self.taste("Escape")
            self.s.wait_for_selector(".lo-start")
        self.geh(".lo-unten .b-knopf:nth-child(3)")                              # Mehr zum Lernen
        self.s.wait_for_selector(".kachel[data-id=klassenkiste]")
        self.assertEqual(self.fehler, [])

    def test_jugend_ohne_franzi_und_tippen_mit_der_tastatur(self):
        self.starte(klasse=0, stufe="jugend", mit_franzi=False)
        sid = self.hub.lernort.quelle().stationen("tippen")[0]["sid"]
        self.hub.lernort.starte({"art": "station", "sid": sid})
        q, plan = self.hub.lernort.quelle(), self.hub.lernort.stand().d["offen"]["plan"]
        plan.sort(key=lambda x: "ö" not in q.aufgabe(x[0])["richtig"])               # ein Text mit Umlaut zuerst
        self.zum_lernort()
        self.assertEqual(self.s.locator(".lernort.ruhig").count(), 1)
        self.assertEqual(self.s.locator(".lernort .franzi").count(), 0)
        self.taste("Enter")
        self.s.wait_for_selector(".la-brett")
        text = self.hub.lernort.stand()._aktuelle(self.hub.lernort.quelle())["richtig"]
        for z in text:                                                         # keyboard.type schickt für ö, ä, ü und ß keinen Tastendruck
            self.s.evaluate("(key) => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))", z)
        self.s.wait_for_selector(".lr-rueck.gut")
        self.assertEqual(self.s.locator(".lernort .franzi").count(), 0)
        self.assertEqual(self.fehler, [])

    def test_kind_waehlt_seine_klasse(self):
        self.starte(klasse=0)
        self.s.evaluate("document.querySelector('.kachel[data-id=ordner-lernen]').click()")
        self.s.wait_for_selector(".lo-klassen")
        self.taste("ArrowRight", "Enter")
        self.s.wait_for_selector(".lo-start")
        self.assertIn("Klasse 2", self.s.inner_text(".lo-kopf"))


if __name__ == "__main__":
    unittest.main()
