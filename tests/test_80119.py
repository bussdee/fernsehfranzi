"""8.0.119: Routine-Lieder - Liederbox im Zimmer (Stufen), Unterordner als Kategorie, im Mein-Tag-Schritt einmal."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import franzi as fm, hoerbuch  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

LINK = "http://nas:8080/share/abc"


class Stufen(unittest.TestCase):
    def test_info_und_zaehlen(self):
        jetzt = datetime(2026, 12, 7, 18)
        z = fm.lied_gehoert(fm._vollstaendig({}, jetzt), jetzt)
        self.assertEqual(fm.liederbox_info(z)["stufe"], 1)          # ohne Liederbox zählt nichts
        z["besitz"].append("spielzeug-liederbox")
        for _ in range(20):
            z = fm.lied_gehoert(z, jetzt)
        self.assertEqual(z["liederbox"]["gehoert"], fm.LIEDERBOX_TAG_MAX)   # höchstens 12 am Tag
        info = fm.liederbox_info(z)
        self.assertEqual((info["stufe"], info["frei"]), (2, 8))
        tag = jetzt
        for _ in range(5):
            tag += timedelta(days=1)
            for _ in range(12):
                z = fm.lied_gehoert(z, tag)
        self.assertEqual(fm.liederbox_info(z)["stufe"], 5)
        self.assertIsNone(fm.liederbox_info(z)["frei"])              # Stufe 5: alle Lieder
        self.assertIsNone(fm.liederbox_info(z)["naechste"])
        self.assertIn("spielzeug-liederbox", [k[0] for k in fm.KATALOG])


class BandSongs(unittest.TestCase):
    def test_erst_nach_allen_routine_liedern_einer_nach_dem_anderen(self):
        """8.0.284: Band-Songs kommen erst auf Stufe 5 dazu (alle Routine-Lieder frei), dann einer je 5× Hören."""
        z = fm._vollstaendig({}, datetime(2026, 12, 7, 18))
        z["besitz"].append("spielzeug-liederbox")
        z["liederbox"] = {"gehoert": 49, "tag": "", "heute": 0}
        info = fm.liederbox_info(z, 3)
        self.assertEqual((info["stufe"], info["band_frei"], info["naechste"]), (4, 0, 1))
        z = fm.lied_gehoert(z, datetime(2026, 12, 8, 18), 3)
        info = fm.liederbox_info(z, 3)
        self.assertEqual((info["stufe"], info["frei"], info["band_frei"], info["naechste"]), (5, None, 1, 5))
        for _ in range(5):
            z = fm.lied_gehoert(z, datetime(2026, 12, 8, 18), 3)
        self.assertEqual(fm.liederbox_info(z, 3)["band_frei"], 2)
        self.assertIn("Band-Song", z["reaktion"]["text"])
        z["liederbox"]["gehoert"] = 500
        self.assertEqual((fm.liederbox_info(z, 3)["band_frei"], fm.liederbox_info(z, 3)["naechste"]), (3, None))
        self.assertEqual(fm.liederbox_info(z)["band_frei"], 0)              # ohne Band-Songs nichts

    def test_liederbox_spielt_band_songs_ueber_eigene_adresse(self):
        with open(os.path.join(REPO, "web", "js", "spiele", "franzi.js"), encoding="utf-8") as f:
            js = f.read()
        for teil in ('"band:" + b.url', "band_frei", "merken: false"):
            self.assertIn(teil, js)
        with open(os.path.join(REPO, "web", "js", "musik.js"), encoding="utf-8") as f:
            self.assertIn("t.merken === false", f.read())


class Hub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80119-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 7, 18)))

    def test_ohne_ordner_keine_liederbox(self):
        with self.assertRaises(ValueError):
            self.hub._hoerbuch_app("routine-lieder")
        self.hub.einstellungen.setdefault("klaenge", {}).setdefault("ordner_arten", {})["timer"] = LINK
        app = self.hub._hoerbuch_app("routine-lieder")
        self.assertEqual(app["start"], LINK)

    def test_unterordner_als_kategorie(self):
        self.hub.einstellungen.setdefault("klaenge", {}).setdefault("ordner_arten", {})["timer"] = LINK
        def liste(link, pfad="", **_):
            if pfad == "":
                return {"ordner": [{"name": "Zähne putzen", "pfad": "Zähne putzen"}], "titel": [{"name": "Lied A.mp3", "pfad": "Lied A.mp3"}]}
            return {"ordner": [], "titel": [{"name": "Putz-Song.mp3", "pfad": "Zähne putzen/Putz-Song.mp3"}]}
        with mock.patch.object(hoerbuch, "liste", side_effect=liste):
            k = self.hub.klaenge_eigen("timer")
        self.assertEqual([x["name"] for x in k], ["Lied A", "Zähne putzen · Putz-Song"])
        self.assertEqual(k[1]["id"], "eigen@timer:Zähne putzen/Putz-Song.mp3")

    def test_client(self):
        js = open(os.path.join(REPO, "web", "js", "spiele", "franzi.js"), encoding="utf-8").read()
        for teil in ('musikQuelle(api, "routine-lieder")', 'aktion: "lied"', "spielzeug-liederbox", "z.tanz.gezaehlt"):
            self.assertIn(teil, js)
        mt = open(os.path.join(REPO, "web", "js", "spiele", "meintag.js"), encoding="utf-8").read()
        self.assertIn('audio.loop = !musik.startsWith("eigen@timer:")', mt)


if __name__ == "__main__":
    unittest.main()
