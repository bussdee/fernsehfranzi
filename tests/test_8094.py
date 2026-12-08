"""8.0.94: Franzi - ein Aussehen für alle (Gold überall), Altlasten aufräumen, Ereignis nur kurz, Zimmer aufräumen."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import franzi  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

MITTAG = datetime(2026, 12, 7, 12, 0)


class Aussehen(unittest.TestCase):
    def test_gold_und_blume(self):
        z = {"besitz": ["kleid-blume", "kleid-gold"], "angezogen": ["kleid-blume", "kleid-gold"]}
        self.assertEqual(franzi.aussehen(z), {"extra": "blume", "farbe": "gold"})

    def test_nur_besitz(self):
        self.assertEqual(franzi.aussehen({"besitz": [], "angezogen": ["kleid-gold"]}), {})

    def test_wie_im_browser(self):
        js = open(os.path.join(REPO, "web/js/gemeinsam.js"), encoding="utf-8").read()
        for item, (teil, wert) in franzi.AUSSEHEN.items():
            self.assertIn('"%s": ["%s", "%s"]' % (item, teil, wert), js)


class Migration(unittest.TestCase):
    def test_altlasten(self):
        z = {"besitz": ["kleid-blau", "kleid-gold", "moebel-bild"],
             "angezogen": ["kleid-blau", "kleid-gold", "kleid-krone"],
             "zimmer": {"raum-zimmer": {"moebel-bild": [1, 2, 1], "moebel-sofa": [3, 4, 2]}}}
        log = franzi.aufraeumen_migration(z)
        self.assertEqual(z["angezogen"], ["kleid-gold"])                 # eine Farbe, Krone nicht im Besitz
        self.assertEqual(list(z["zimmer"]["raum-zimmer"]), ["moebel-bild"])
        self.assertEqual(len(log), 3)
        self.assertEqual(franzi.aufraeumen_migration(z), [])             # idempotent


class Zimmer(unittest.TestCase):
    def test_ereignis_nur_kurz(self):
        z = franzi.neu(MITTAG)
        z["ereignis"] = {"tag": "2026-12-07", "art": "bild", "symbol": "🖼️", "text": "x", "zeit": MITTAG.isoformat()}
        self.assertTrue(franzi.ereignis_sichtbar(z, MITTAG + timedelta(minutes=10)))
        self.assertIsNone(franzi.ereignis_sichtbar(z, MITTAG + timedelta(minutes=31)))
        del z["ereignis"]["zeit"]                                        # Altbestand ohne Zeit: nicht mehr zeigen
        self.assertIsNone(franzi.ereignis_sichtbar(z, MITTAG))

    def test_aufraeumen(self):
        z = franzi.neu(MITTAG)
        z["zimmer"][z["raum"]] = {"moebel-sofa": [1, 2, 1]}
        z = franzi.zimmer_aufraeumen(z, MITTAG)
        self.assertEqual(z["zimmer"][z["raum"]], {})


class MeinTagZeigtHaustier(unittest.TestCase):
    def test_gold_auch_in_mein_tag(self):
        ordner = tempfile.mkdtemp(prefix="ff-8094-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTAG))
        hub.einstellungen["franzi"] = {**(hub.einstellungen.get("franzi") or {}), "aktiv": True}
        hub.franzi_zustand = {**franzi.neu(MITTAG), "besitz": ["kleid-gold", "kleid-krone"], "angezogen": ["kleid-gold", "kleid-krone"]}
        self.assertEqual(hub.meintag_heute()["franzi"], {"farbe": "gold", "hut": "krone"})


if __name__ == "__main__":
    unittest.main()
