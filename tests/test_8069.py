"""8.0.69: Mein-Tag-Listen nach „fertig um“ abgehakt bringen keine Belohnung - keine Sterne, keine Franzi-Freude,
zählen nicht für Erst-dann, Tagesaufgabe „Liste“ und Wochenrückblick. Die Eltern bekommen die Meldung mit dem Hinweis."""
import copy
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import meintag  # noqa: E402
from test_62 import LISTE  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MITTWOCH_ABEND = datetime(2026, 11, 18, 18, 0)           # Liste 2 hier 17:00-17:45 - ist vorbei (vor der Nachtruhe)


class ZuSpaet(unittest.TestCase):
    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-8069-")
        self.addCleanup(shutil.rmtree, o, True)
        self.uhr = Uhr(MITTWOCH_ABEND)
        self.hub = neuer_hub(o, self.uhr)
        liste = copy.deepcopy(LISTE)
        liste["routinen"][1].update(zeit="17:00", fertig="17:45")
        self.hub.einstellungen_aendern({"meintag": liste, "erst_dann": {"aktiv": True, "lernen_min": 10, "liste": True},
                                        "franzi": {"aktiv": True}})
        self.hub.franzi_stand()
        self.meldungen = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.meldungen.append(text)

    def test_keine_belohnung_nach_fertig_um(self):
        franzi_vorher = dict(self.hub.franzi_zustand.get("werte", {}))
        heute = self.hub.meintag_abhaken(2, 0)
        r = next(x for x in heute["routinen"] if x["nr"] == 2)
        self.assertTrue(r["geschafft"], "abhaken geht noch")
        self.assertFalse(r["puenktlich"])
        z = meintag.zustand_fuer(self.hub.meintag_zustand, MITTWOCH_ABEND.date())
        self.assertEqual((z["sterne"], z["verdient"], z["listen_tage"]), (0, 0, {}))
        self.assertEqual(self.hub.franzi_zustand.get("werte", {}), franzi_vorher, "Franzi freut sich nicht")
        ok, grund, _ = self.hub._start_app({"id": "x", "name": "X", "typ": "spiel", "zeit": "gaming"}, self.uhr(), True)
        self.assertFalse(ok, "Erst-dann bleibt zu")
        self.assertIn("rechtzeitig", grund)
        self.assertIn("keine Diamanten", self.meldungen[-1])
        self.assertFalse(self.hub._motivation_kontext(self.uhr())["liste"])

    def test_puenktlich_wie_bisher(self):
        self.uhr.jetzt = MITTWOCH_ABEND.replace(hour=17, minute=20)
        self.hub.meintag_abhaken(2, 0)
        z = meintag.zustand_fuer(self.hub.meintag_zustand, MITTWOCH_ABEND.date())
        self.assertEqual(z["sterne"], 2)
        self.assertTrue(self.hub._start_app({"id": "x", "name": "X", "typ": "spiel", "zeit": "gaming"}, self.uhr(), True)[0])
        self.assertIn("2 Diamanten", self.meldungen[-1])
        self.assertTrue(self.hub._motivation_kontext(self.uhr())["liste"])


if __name__ == "__main__":
    unittest.main()
