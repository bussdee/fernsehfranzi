"""8.1: Mein Tag mit Wochen-Streifen („🔥 3 Tage am Stück“), Ferien-Variante einer Liste mit einem Tipp (Elternbereich),
Studio-Cockpit mit „Als Nächstes“ und „Post für dich“, zweizeilige Kachelnamen.

Historie: entstanden mit 8.1.
"""
import copy
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import meintag, post, web  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_80304 import KONTO, mail  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DONNERSTAG = datetime(2026, 11, 19, 16, 0)


class Serie(unittest.TestCase):
    def stand(self, listen_tage, jetzt=DONNERSTAG):
        z = meintag.zustand_fuer({}, jetzt.date())
        z["listen_tage"] = listen_tage
        return meintag.heute(meintag.einstellungen(copy.deepcopy(LISTE)), jetzt, False, z)

    def test_tage_am_stueck_und_woche(self):
        tag = lambda n: (DONNERSTAG.date() - timedelta(days=n)).isoformat()
        h = self.stand({tag(1): 1, tag(2): 2, tag(3): 1, tag(5): 1})                      # Mi, Di, Mo, (Sa vorher)
        self.assertEqual(h["serie"], 3)                                                  # heute noch offen: zählt bis gestern
        self.assertEqual([t["geschafft"] for t in h["wochen_tage"]], [True, True, True, False, False, False, False])
        self.assertTrue(h["wochen_tage"][3]["heute"])
        self.assertTrue(all(t["kommt"] for t in h["wochen_tage"][4:]))
        h = self.stand({tag(0): 1, tag(1): 1})
        self.assertEqual(h["serie"], 2)                                                  # heute geschafft: zählt mit
        self.assertEqual(self.stand({})["serie"], 0)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_streifen_und_studio(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-mt-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(DONNERSTAG)
        hub = neuer_hub(ordner, uhr)
        hub.einstellungen_aendern({"meintag": copy.deepcopy(LISTE), "startseite": {"ansicht": "studio"}})
        hub.meintag_zustand["listen_tage"] = {(DONNERSTAG.date() - timedelta(days=1)).isoformat(): 1}
        hub.kalender_eltern_speichern({"titel": "Training", "symbol": "⚽", "datum": (DONNERSTAG.date() + timedelta(days=4)).isoformat(),
                                       "zeit": "16:00", "art": "termin", "wiederholen": "nie", "erinnern": False})
        post.konto_speichern(ordner, KONTO)
        post.kontakt_speichern(ordner, {"name": "Oma", "adresse": "oma@beispiel.test", "symbol": "👵"})
        post.einsortieren(ordner, mail("oma@beispiel.test", "Hallo", "Hallo!"))
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector("#studio #st-heute h3")
            s.wait_for_function("() => document.querySelector('#st-heute').innerText.includes('Training')", timeout=10000)
            self.assertIn("ALS NÄCHSTES", s.inner_text("#st-heute").upper())
            s.wait_for_selector("#st-post:not([hidden])", timeout=10000)
            self.assertIn("Oma", s.inner_text("#st-post"))
            s.goto(URL + "/#spiel-meintag")
            s.wait_for_selector(".mt-serie")
            self.assertIn("1 Tag", s.inner_text(".mt-serie"))
            self.assertEqual(s.locator(".mt-serie-tag.geschafft").count(), 1)
            self.assertEqual(s.locator(".mt-serie-tag.heute").count(), 1)
            b.close()
        self.assertEqual(fehler, [])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class FerienVariante(unittest.TestCase):
    def test_ein_tipp_legt_die_ferien_liste_an(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-fv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(DONNERSTAG))
        liste = copy.deepcopy(LISTE)
        for r in liste["routinen"]:
            r["wann"] = "immer"
        hub.einstellungen_aendern({"meintag": liste})
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:%d/" % srv.server_address[1]
        vorher = len(hub.einstellungen["meintag"]["routinen"])
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            s.goto(url)
            s.fill(".eh-pin", "482913")
            s.click("button:has-text('Anmelden')")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#meintag/meintag")
            s.wait_for_selector(".eh-mt-gruppe summary")
            s.locator(".eh-mt-gruppe summary").first.click()
            s.locator("button:has-text('Ferien-Variante anlegen')").first.click()
            for _ in range(50):
                if len(hub.einstellungen["meintag"]["routinen"]) > vorher:
                    break
                s.wait_for_timeout(100)
            b.close()
        r = hub.einstellungen["meintag"]["routinen"]
        self.assertEqual(len(r), vorher + 1)
        self.assertEqual((r[0]["wann"], r[1]["wann"]), ("schule", "ferien"))
        self.assertTrue(r[1]["name"].endswith("(Ferien)"))
        self.assertEqual(r[0]["schritte"], r[1]["schritte"])


if __name__ == "__main__":
    unittest.main()
