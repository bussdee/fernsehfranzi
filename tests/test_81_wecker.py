"""8.1: Wecker - „In den Ferien und an freien Tagen kein Wecker“ gilt für ALLE Wecker (auch die des Kindes), „Kind darf
stellen“, und ist der Wecker aus, kann das Kind am Fernseher nichts ändern (vorher nahm der Server es an - am 22.12. hat die
Tochter sich trotz ausgeschaltetem Wecker einen gestellt). „wann“/„aus_am“ der Eltern bleiben bei Änderungen des Kindes.

Historie: entstanden mit 8.1.
"""
import copy
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import web, wecker  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FERIENTAG = date(2026, 12, 28)          # Montag in den Ferien
SCHULTAG = date(2026, 12, 21)
W = {"aktiv": True, "fruehestens": "06:00", "max_laut": 60, "toene": "",
     "liste": [{"nr": 1, "zeit": "07:00", "tage": [0, 1, 2, 3, 4], "an": True, "wann": "schule"},
               {"nr": 2, "zeit": "07:00", "tage": [0, 1, 2, 3, 4], "an": True}]}
frei_am = lambda tag: tag == FERIENTAG                                 # noqa: E731


class Regeln(unittest.TestCase):
    def test_ferien_aus_gilt_fuer_alle(self):
        w = wecker.einstellungen(copy.deepcopy(W))
        morgens = datetime.combine(FERIENTAG, datetime.strptime("07:00", "%H:%M").time())
        self.assertEqual([e["nr"] for e in wecker.faellig(w, morgens, set(), frei_am)], [2])      # ohne Schalter: Nr. 2 klingelt
        w["ferien_aus"] = True
        self.assertEqual(wecker.faellig(w, morgens, set(), frei_am), [])
        schule = datetime.combine(SCHULTAG, datetime.strptime("07:00", "%H:%M").time())
        self.assertEqual(len(wecker.faellig(w, schule, set(), frei_am)), 2)                      # Schultag: wie immer
        self.assertIsNone(wecker.naechster(w, datetime(2026, 12, 27, 20, 0), tage=1, frei_am=frei_am))

    def test_pruefen(self):
        with self.assertRaises(ValueError):
            wecker.pruefe(dict(copy.deepcopy(W), ferien_aus="ja"))
        self.assertFalse(wecker.pruefe(dict(copy.deepcopy(W), kind_darf=False))["kind_darf"])


class VomKind(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-wecker-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 22, 19, 30)))
        self.hub.einstellungen_aendern({"wecker": copy.deepcopy(W)})

    def test_aus_heisst_nichts_aendern(self):
        self.hub.einstellungen_aendern({"wecker": dict(copy.deepcopy(W), aktiv=False)})
        with self.assertRaises(ValueError):
            self.hub.wecker_liste_setzen([{"nr": 3, "zeit": "07:00", "tage": [0], "an": True}])
        self.hub.einstellungen_aendern({"wecker": dict(copy.deepcopy(W), kind_darf=False)})
        with self.assertRaises(ValueError):
            self.hub.wecker_liste_setzen([])

    def test_wann_der_eltern_bleibt(self):
        liste = [{"nr": 1, "zeit": "07:30", "tage": [0, 1, 2, 3, 4], "an": True},           # Kind ändert die Zeit, „wann“ fehlt
                 {"nr": 3, "zeit": "08:00", "tage": [5], "an": True, "aus_am": "2026-12-26"}]
        self.hub.wecker_liste_setzen(liste)
        neu = {e["nr"]: e for e in self.hub.wecker()["liste"]}
        self.assertEqual((neu[1]["zeit"], neu[1]["wann"]), ("07:30", "schule"))
        self.assertNotIn("aus_am", neu[3])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_nur_ansehen_und_ferien_hinweis(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-wecker-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 19, 30)))
        hub.einstellungen_aendern({"wecker": dict(copy.deepcopy(W), kind_darf=False, ferien_aus=True)})
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-wecker")
            s.wait_for_selector(".wecker-liste")
            text = s.inner_text(".wecker-liste")
            self.assertIn("Den Wecker stellen gerade Mama oder Papa", text)
            self.assertIn("In den Ferien", text)
            self.assertNotIn("Neuer Wecker", text)
            s.keyboard.press("ArrowRight")                                         # an/aus: geht nicht
            s.keyboard.press("Enter")                                              # bearbeiten: geht nicht
            s.wait_for_timeout(500)
            self.assertEqual(s.locator(".wecker-bearbeiten").count(), 0)
            b.close()
        self.assertEqual(fehler, [])
        self.assertTrue(all(e["an"] for e in hub.wecker()["liste"]))


if __name__ == "__main__":
    unittest.main()
