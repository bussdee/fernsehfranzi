"""8.0.90: Wecker nur an Schultagen / nur an freien Tagen, einmal auslassen, nächster Wecker für die Eltern."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import wecker  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

FERIEN = {date(2026, 12, 23), date(2026, 12, 24)}
frei = FERIEN.__contains__


def eintrag(**k):
    return dict({"nr": 1, "zeit": "06:50", "tage": [0, 1, 2, 3, 4], "an": True}, **k)


class Modul(unittest.TestCase):
    def test_gilt_am(self):
        mi, ferien_mi = date(2026, 12, 16), date(2026, 12, 23)
        self.assertTrue(wecker.gilt_am(eintrag(), ferien_mi, frei))                    # immer = wie bisher
        self.assertFalse(wecker.gilt_am(eintrag(wann="schule"), ferien_mi, frei))
        self.assertTrue(wecker.gilt_am(eintrag(wann="schule"), mi, frei))
        self.assertTrue(wecker.gilt_am(eintrag(wann="frei"), ferien_mi, frei))
        self.assertFalse(wecker.gilt_am(eintrag(wann="frei"), mi, frei))
        self.assertFalse(wecker.gilt_am(eintrag(aus_am="2026-12-16"), mi, frei))
        self.assertTrue(wecker.gilt_am(eintrag(aus_am="2026-12-16"), date(2026, 12, 17), frei))

    def test_faellig_und_naechster(self):
        w = wecker.einstellungen({"liste": [eintrag(wann="schule")]})
        self.assertEqual(wecker.faellig(w, datetime(2026, 12, 23, 6, 50), set(), frei), [])
        self.assertEqual(len(wecker.faellig(w, datetime(2026, 12, 22, 6, 50), set(), frei)), 1)
        zeit, _ = wecker.naechster_eintrag(w, datetime(2026, 12, 22, 7, 0), frei)
        self.assertEqual(zeit, datetime(2026, 12, 25, 6, 50))                           # 23./24. Ferien

    def test_pruefung(self):
        wecker.pruefe({"liste": [eintrag(wann="frei", aus_am="2026-12-17")], "fruehestens": "06:00"})
        for falsch in (eintrag(wann="manchmal"), eintrag(aus_am="morgen")):
            with self.assertRaises(ValueError):
                wecker.pruefe({"liste": [falsch], "fruehestens": "06:00"})


class Hub(unittest.TestCase):
    def test_nicht_in_den_ferien(self):
        ordner = tempfile.mkdtemp(prefix="ff-8090-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(datetime(2026, 12, 22, 20, 0))
        hub = neuer_hub(ordner, uhr)
        zeit = dict(hub.einstellungen.get("zeit") or {}, ferien=[["2026-12-23", "2026-12-24"]])
        hub.einstellungen_aendern({"zeit": zeit, "wecker": {"aktiv": True, "fruehestens": "06:00", "max_laut": 60, "toene": "",
                                                           "liste": [eintrag(wann="schule", tage=[0, 1, 2, 3, 4, 5, 6])]}})
        n = hub.wecker_naechster()
        self.assertEqual(n["zeit"], "2026-12-25T06:50")
        self.assertIn("wecker_naechster", hub.eltern_daten())


if __name__ == "__main__":
    unittest.main()
