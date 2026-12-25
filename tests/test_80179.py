"""8.0.179: Schul-Kachel nach einem Cookie-Fehler beim Hochfahren.

Am Fernseher: „Anmeldung nicht lesbar (Storage.getCookies).“ - der Kiosk-Browser antwortete kurz nach dem Start nicht
in 5 s. Der Server hielt das für einen echten Anmelde-Fehler, fasste nicht nach und zeigte den Fehler bis zu 5 Minuten.
"""
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import schule  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class SchuleNachFehler(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80179-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 11, 12, 17)))
        self.s = self.hub.schule
        self.s.einstellungen = lambda: {"aktiv": True}
        self.hub.klassenkiste_basis = lambda: "https://x"
        self.gestartet = []
        self.s._starten = lambda gleich=False: self.gestartet.append(gleich)

    def test_kachel_fragt_neu_statt_alten_fehler_zu_zeigen(self):
        self.s.stand, self.s.geholt, self.s.fehler = None, time.time() - 120, "Anmeldung nicht lesbar (Storage.getCookies)."
        tv = self.s.fuer_tv()
        self.assertEqual(self.gestartet, [False])          # im Hintergrund, die Kachel wartet nicht
        self.assertEqual((tv["stand"], tv["fehler"]), (None, ""))   # → „wird gerade gefragt ⏳“

    def test_frischer_fehler_bleibt_stehen(self):
        self.s.stand, self.s.geholt, self.s.fehler = None, time.time() - 5, "Dafür muss die Klassenkiste angemeldet sein."
        self.assertIn("angemeldet", self.s.fuer_tv()["fehler"])
        self.assertEqual(self.gestartet, [])

    def test_laeuft_schon(self):
        self.s.stand, self.s.geholt, self.s.fehler, self.s._laeuft = None, time.time() - 120, "x", True
        self.s.fuer_tv()
        self.assertEqual(self.gestartet, [])

    def test_kiosk_meldet_zeitueberschreitung_als_beschaeftigt(self):
        k = lies("kiosk", "kiosk.py")
        teil = k[k.index("    def kk_anmeldung"):k.index("    def zur_startseite")]
        self.assertIn("except TimeoutError:", teil)
        self.assertIn("Der Fernseher antwortet gerade nicht", teil)
        # … und genau diesen Text erkennt der Hub als „nochmal versuchen“ und die Schule als kurze Pause
        self.assertIn("antwortet gerade nicht", lies("server", "fernsehfranzi", "kern.py"))
        self.assertIn('"Fernseher antwortet" in self.fehler', lies("server", "fernsehfranzi", "schule.py"))
        self.assertLess(schule.TV_NOCHMAL_S, schule.KIOSK_PAUSE_S)

    def test_kachel_schaut_bald_wieder(self):
        js = lies("web", "js", "spiele", "schule.js")
        self.assertIn("!d.stand) bald = setTimeout", js)
        self.assertIn("clearTimeout(bald)", js)


if __name__ == "__main__":
    unittest.main()
