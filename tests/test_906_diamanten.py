"""9.0.6: Diamanten vorn - Marke und Karte auf der Startseite, die kleine Feier beim Verdienen, Bass-Mission des Tages."""
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import design, sparziel, web  # noqa: E402
from test_bass_mikro import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = MITTWOCH.replace(hour=16)
SCHLUESSEL = iter(range(1000))


def aufbauen(ordner):
    hub = neuer_hub(ordner, Uhr(JETZT))
    hub.einstellungen_aendern({"franzi": {"aktiv": True}, "motivation": {"aktiv": True, "ziel": 40}})
    hub.einstellungen["startseite"] = {"lieblinge": ["spiel-vier"], "thema": "huegel", "ansicht": "studio"}
    return hub


def geben(hub, n, grund="🎸 Bass geübt"):
    return hub.diamanten_geben(n, grund, "musik", "probe:%d" % next(SCHLUESSEL))


class Regeln(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-906d-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = aufbauen(self.ordner)

    def test_karte_kommt_genau_einmal_in_die_eigene_ansicht(self):
        einst = {"startseite": {"thema": "huegel", "eigen": {"infos": ["bass", "post"]}}}
        self.assertTrue(design.migriere(einst))
        self.assertEqual(einst["startseite"]["eigen"]["infos"], ["diamanten", "bass", "post"])
        einst["startseite"]["eigen"]["infos"].remove("diamanten")                 # das Kind will sie nicht: dabei bleibt es
        design.migriere(einst)
        self.assertEqual(einst["startseite"]["eigen"]["infos"], ["bass", "post"])

    def test_naechstes_zeigt_lernen_und_bass_zuerst(self):
        n = self.hub.verdienen_naechstes()
        self.assertEqual(len(n), 2)
        self.assertTrue(all(x["dia"] > 0 and x["text"] for x in n), n)
        self.assertIn("Bass", n[1]["text"])

    def test_status_zaehlt_mit(self):
        vorher = self.hub.diamanten_status(JETZT)["verdient"]
        geben(self.hub, 3)
        d = self.hub.diamanten_status(JETZT)
        self.assertEqual((d["verdient"] - vorher, d["heute"], d["grund"]), (3, 3, "🎸 Bass geübt"))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-906d-tv-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = aufbauen(self.ordner)
        geben(self.hub, 10)
        ziel = next(x for x in sparziel.waehlbar(self.hub) if x["preis"] > 14)
        sparziel.setzen(self.hub, ziel["id"])
        self.ziel = ziel
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        self.s = s = b.new_page(viewport={"width": 1920, "height": 1080})
        s.clock.set_system_time(JETZT)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(URL)
        s.wait_for_function("() => document.querySelector('#dia-marke span')?.textContent === '10' && document.querySelector('.kachel.gewaehlt')")

    def bild(self, name):
        if os.environ.get("FF_BILDER"):
            self.s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "dia-%s.png" % name))

    def test_marke_karte_feier_und_verdienen(self):
        s = self.s
        s.wait_for_selector("#st-diamanten .dk-balken")
        self.assertIn(self.ziel["name"], s.inner_text("#st-diamanten"))
        self.assertEqual(s.locator("#dia-feier").count(), 0, "beim Einschalten wird nicht gefeiert")
        self.bild("start")
        geben(self.hub, 2)
        s.wait_for_selector("#dia-feier")
        self.assertIn("+2", s.inner_text("#dia-feier"))
        self.assertIn("Bass geübt", s.inner_text("#dia-feier"))
        s.wait_for_timeout(700)
        self.bild("feier")
        s.wait_for_function("() => document.querySelector('#dia-marke span').textContent === '12'")
        s.wait_for_function("() => document.getElementById('st-diamanten').innerText.includes('12')")
        s.wait_for_selector("#dia-feier", state="detached", timeout=8000)
        s.click("#st-diamanten")                                          # OK auf die Karte: gleich beim richtigen Reiter
        s.wait_for_selector(".konto .kt-reiter")
        s.wait_for_function("() => /Verdienen/.test(document.querySelector('.kt-reiter .an, .kt-reiter .gewaehlt, .kt-reiter .aktiv')?.textContent || '')")
        self.assertEqual(self.fehler, [])

    def test_nachts_wird_nicht_gefeiert(self):
        self.s.route("**/api/status*", lambda r: r.abort())
        self.s.evaluate("""async () => { const m = await import("/js/diamanten.js"), d = m.diamantenStand();
          m.diamantenZeigen({ ...d, stand: d.stand + 5, verdient: d.verdient + 5 }, { leise: true }); }""")
        self.assertEqual(self.s.locator("#dia-feier").count(), 0)

    def test_bass_mission_des_tages_steht_im_menue(self):
        s = self.s
        s.goto(URL + "/#spiel-bassabenteuer")
        s.wait_for_function("() => [...document.querySelectorAll('.ba-karte')].some((k) => /Mission des Tages/.test(k.innerText) && /💎/.test(k.innerText + k.innerHTML))")
        s.wait_for_timeout(300)
        self.bild("bass")
        passt = s.evaluate("() => [...document.querySelectorAll('.ba-karte')].every((k) => k.getBoundingClientRect().bottom < innerHeight)")
        self.assertTrue(passt, "alle Karten sind im Bild")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
