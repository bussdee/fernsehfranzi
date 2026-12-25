"""8.0.312: Meine Fernbedienung - das Kind wählt für jede Funktion selbst eine Taste (wie bei einem Emulator).

Pfeile, OK und EXIT bleiben fest; die geheime Eltern-Folge steht nicht in der Liste. Belegen tauscht mit der Funktion,
die auf der neuen Taste lag. eingabe.py meldet im Lernmodus die Taste, sonst wendet es die Belegung an.
"""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "eingabe"))
sys.path.insert(0, os.path.join(REPO, "tests"))
import eingabe  # noqa: E402
from fernsehfranzi import fernbedienung as fb, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

BLAU, ROT, GELB, F5 = 0x71, 0x72, 0x74, 0x75


class Belegung(unittest.TestCase):
    def test_vorgabe_leer(self):
        self.assertEqual(fb.tabelle({}), {})
        fb.pruefe({})
        ids = [f["id"] for f in fb.anzeige({})]
        self.assertIn("foto", ids)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(f["taste"] not in fb.FEST for f in fb.anzeige({})))

    def test_tauschen(self):
        neu = fb.zuweisen({}, "foto", ROT)                         # Foto auf ROT → „Ton Fernseher“ wandert auf BLAU
        self.assertEqual(neu, {"tasten": {"foto": ROT, "ton_tv": BLAU}})
        fb.pruefe(neu)
        self.assertEqual(fb.tabelle(neu), {ROT: BLAU, BLAU: ROT})
        zurueck = fb.zuweisen(neu, "foto", BLAU)
        self.assertEqual(zurueck, {"tasten": {}})

    def test_neue_taste_macht_die_alte_frei(self):
        neu = fb.zuweisen({}, "foto", F5)                          # F5 kennt FernsehFranzi sonst gar nicht
        self.assertEqual(fb.tabelle(neu), {F5: BLAU, BLAU: None})

    def test_fest_und_ungueltig(self):
        for code in (0x00, 0x01, 0x04, 0x0D):
            with self.assertRaises(ValueError):
                fb.zuweisen({}, "foto", code)
        for kaputt in ({"tasten": {"foto": 0x0D}}, {"tasten": {"foto": ROT}}, {"tasten": {"gibtsnicht": ROT}},
                       {"tasten": {"foto": True}}, {"x": 1}, {"tasten": {"foto": 300}}):
            with self.assertRaises(ValueError):
                fb.pruefe(kaputt)

    def test_eltern_folge_nicht_in_der_liste(self):
        texte = " ".join(f["name"] + f["taste_name"] for f in fb.anzeige({}))
        self.assertNotIn("↑ ↓ ↑ ↓", texte)
        self.assertNotIn("Eltern", texte)


class Hub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-fb-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 23, 16, 0)))

    def test_lernen_und_status(self):
        self.assertFalse(self.hub.status()["fb_lernen"])
        self.assertEqual(self.hub.status()["fb_tabelle"], {})
        self.assertEqual(self.hub.fernbedienung_gelernt(ROT), {"ok": False})          # ohne Lernmodus nichts
        self.hub.fernbedienung_lernen("foto")
        self.assertTrue(self.hub.status()["fb_lernen"])
        self.hub.fernbedienung_gelernt(ROT)
        st = self.hub.status()
        self.assertFalse(st["fb_lernen"])
        self.assertEqual(st["fb_tabelle"], {str(ROT): BLAU, str(BLAU): ROT})
        e = self.hub.fernbedienung_anzeige()["lernen"]["ergebnis"]
        self.assertEqual((e["taste_name"], e["getauscht"], e["getauscht_taste"]), ("ROT", "📺 Ton über den Fernseher", "BLAU"))
        self.hub.fernbedienung_zuruecksetzen()
        self.assertEqual(self.hub.status()["fb_tabelle"], {})

    def test_feste_taste_im_lernmodus(self):
        self.hub.fernbedienung_lernen("foto")
        self.hub.fernbedienung_gelernt(0x0D)
        self.assertIn("EXIT", self.hub.fernbedienung_anzeige()["lernen"]["ergebnis"]["fehler"])
        self.assertEqual(self.hub.status()["fb_tabelle"], {})


class Eingabe(unittest.TestCase):
    def setUp(self):
        self.aus = []
        self.logik = eingabe.Logik(self.aus.append)

    def test_belegung_anwenden(self):
        self.logik.neuer_status({"running": False, "aktuell": None, "fb_tabelle": {str(ROT): BLAU, str(BLAU): ROT}})
        self.logik.cec_druck(ROT)                                   # ROT macht jetzt das Foto
        self.assertEqual(self.aus, [("server", "/api/kind-foto", {})])
        self.aus.clear()
        self.logik.cec_druck(BLAU)
        self.assertEqual(self.aus, [("server", "/api/audio", {"ziel": "hdmi"})])

    def test_freie_taste_tut_nichts_und_neue_taste_wirkt(self):
        self.logik.neuer_status({"running": False, "aktuell": None, "fb_tabelle": {str(F5): BLAU, str(BLAU): None}})
        self.logik.cec_druck(BLAU)
        self.assertEqual(self.aus, [])
        self.logik.cec_druck(F5)
        self.assertEqual(self.aus, [("server", "/api/kind-foto", {})])

    def test_lernmodus_meldet_statt_auszufuehren(self):
        self.logik.neuer_status({"running": False, "aktuell": "spiel-gestalten", "fb_lernen": True})
        self.logik.cec_druck(ROT)
        self.assertEqual(self.aus, [("server", "/api/fernbedienung/gelernt", {"code": ROT})])
        self.aus.clear()
        self.logik.cec_druck(0x01)                                  # Pfeile bleiben Pfeile (fest)
        self.assertEqual(self.aus, [("halte", "UP")])

    def test_pfeile_ok_exit_nie_umgelegt(self):
        self.logik.neuer_status({"running": False, "aktuell": None, "fb_tabelle": {"1": 0x71, "0": 0x71, "13": 0x71}})
        self.logik.cec_druck(0x01)
        self.logik.cec_druck(0x00)
        self.assertEqual(self.aus, [("halte", "UP"), ("halte", "ENTER")])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_taste_waehlen(self):
        ordner = tempfile.mkdtemp(prefix="ff-fb-web-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 23, 16, 0)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-gestalten')")
            s.locator("[data-id=spiel-gestalten]").click()
            s.wait_for_selector(".gestalten-zeile")
            for _ in range(3):
                s.keyboard.press("ArrowDown")
            s.wait_for_selector(".gestalten-zeile.gewaehlt[data-id=fernbedienung]")
            s.keyboard.press("Enter")
            s.wait_for_selector(".fb-zeile[data-id=zurueck]")
            self.assertIn("Pfeile, OK und EXIT", s.inner_text(".fb-seite"))
            for _ in range(8):
                s.keyboard.press("ArrowDown")                                   # … bis „Foto vom Fernseher“
            self.assertEqual(s.get_attribute(".fb-zeile.gewaehlt", "data-id"), "foto")
            s.keyboard.press("Enter")
            s.wait_for_selector(".fb-lernen")
            hub.fernbedienung_gelernt(ROT)                                      # so meldet eingabe.py die gedrückte Taste
            s.wait_for_selector(".fb-meldung.gut")
            self.assertIn("ROT", s.inner_text(".fb-meldung"))
            self.assertIn("BLAU", s.inner_text(".fb-meldung"))                  # Ton Fernseher ist auf BLAU gewandert
            self.assertEqual(s.inner_text(".fb-zeile[data-id=foto] .fb-taste"), "ROT")
            self.assertEqual(hub.status()["fb_tabelle"], {str(ROT): BLAU, str(BLAU): ROT})
            for _ in range(20):
                s.keyboard.press("ArrowDown")
            s.keyboard.press("Enter")                                           # „Alles wie am Anfang“
            s.wait_for_function("() => (document.querySelector('.fb-meldung')?.innerText || '').includes('wie am Anfang')")
            self.assertEqual(s.get_attribute(".fb-zeile.gewaehlt", "data-id"), "zuruecksetzen")
            self.assertEqual(hub.status()["fb_tabelle"], {})
            s.keyboard.press("Escape")                                          # zurück zu Gestalten
            s.wait_for_selector("[data-id=fernbedienung]")
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
