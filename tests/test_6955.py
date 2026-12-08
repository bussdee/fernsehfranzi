"""6.9.55: Gegenstände je Raum (gezeichnet), nur im passenden Raum aufstellbar."""
import os
import re
import sys
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import franzi  # noqa: E402

TAG = datetime(2026, 11, 28, 15)
EIN = franzi.einstellungen({"aktiv": True})


class Dinge(unittest.TestCase):
    def test_jedes_raum_ding_hat_zeichnung_und_groesse(self):
        dinge = open(os.path.join(REPO, "web", "js", "spiele", "dinge.js"), encoding="utf-8").read()
        franzi_js = "".join(open(os.path.join(REPO, "web", "js", "spiele", n), encoding="utf-8").read() for n in ("franzi.js", "franzi-daten.js"))   # 8.0.107: Tabellen ausgelagert
        gezeichnet = set(re.findall(r'^  "([a-z-]+)": svg\(', dinge, re.M))
        for item, raeume in franzi.NUR_IN.items():
            self.assertIn(item, franzi.KATALOG_IDS, item)
            png = os.path.exists(os.path.join(REPO, "web", "bilder", "dinge", item + ".png"))   # 6.9.59: gezeichnete Bilder
            self.assertTrue(item in gezeichnet or png, item)
            self.assertIn('"%s": [' % item, franzi_js, "Größe in DING fehlt: " + item)
            for r in raeume:
                self.assertIn(r, franzi.KATALOG_IDS, r)

    def test_nur_im_passenden_raum(self):
        """8.0.1: Deko bleibt in ihrem Raum, Gegenstände mit Funktion (Mikrofon) gehen überall."""
        z, _ = franzi.besuch(EIN, {}, TAG)
        z["besitz"] += ["moebel-mikrofon", "moebel-gartenzwerg", "raum-garten"]
        z = franzi.setzen(z, TAG, "moebel-mikrofon", 30, 10)              # im Kinderzimmer erlaubt
        self.assertIn("moebel-mikrofon", z["zimmer"]["raum-zimmer"])
        with self.assertRaises(ValueError):
            franzi.setzen(z, TAG, "moebel-gartenzwerg", 30, 10)          # Gartenzwerg nur im Garten
        z = franzi.raum_wechseln(z, TAG, "raum-garten")
        z = franzi.setzen(z, TAG, "moebel-gartenzwerg", 30, 10)
        tv = franzi.fuer_tv(EIN, z, TAG, 0)
        self.assertEqual(next(k for k in tv["katalog"] if k["id"] == "moebel-mikrofon")["nur_in"], [])
        self.assertEqual(next(k for k in tv["katalog"] if k["id"] == "moebel-gartenzwerg")["nur_in"], ["raum-garten"])


if __name__ == "__main__":
    unittest.main()
