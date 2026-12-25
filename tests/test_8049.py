"""8.0.49: Cover für Filme und Künstler, Kategorie-Ordner, Erst-dann sichtbar, Gutscheine je Art."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import gutschein, hoerbuch  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JETZT = datetime(2026, 12, 1, 15, 0)


class Basis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8049-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(JETZT))


class Cover(Basis):
    def test_kuenstler_nimmt_album_cover(self):
        bild = os.path.join(self.hub.metadaten.bilder, "m-0123456789abcdef.jpg")
        os.makedirs(os.path.dirname(bild), exist_ok=True)
        with open(bild, "wb") as f:
            f.write(b"\xff\xd8\xff")
        self.hub.metadaten.daten["musik"]["Die Band/Album 1"] = {"titel": "Album 1", "cover": "m-0123456789abcdef.jpg"}
        self.assertEqual(self.hub.metadaten_cover("archiv-musik", "Die Band"), bild)
        self.assertEqual(self.hub.metadaten_cover("archiv-musik", "Die Band/Album 1"), bild)
        self.assertIsNone(self.hub.metadaten_cover("archiv-musik", "Die Ban"))

    def test_kategorie_ordner_filme_einzeln(self):
        filme = {"ordner": [], "titel": [{"name": "Film A (2010).mp4", "pfad": "Weihnachten/Film A (2010).mp4"},
                                         {"name": "Film B.mp4", "pfad": "Weihnachten/Film B.mp4"}]}
        serie = {"ordner": [{"name": "Staffel 1", "pfad": "Bluey/Staffel 1"}], "titel": []}
        self.hub.metadaten.daten["filme"]["Weihnachten"] = {"titel": "Falsche Serie"}
        oben = {"ordner": [{"name": n, "pfad": n} for n in ("Weihnachten", "Bluey")], "titel": []}
        with mock.patch.object(hoerbuch, "liste", side_effect=lambda u, p, endungen=None: {"": oben, "Weihnachten": filme}.get(p, serie)):
            a = self.hub._film_aufgaben("http://x/share/a", "Weihnachten", "Weihnachten")
            self.assertEqual([x[1] for x in a], ["Weihnachten/Film A (2010).mp4", "Weihnachten/Film B.mp4"])
            self.assertIsNone(self.hub.metadaten.eintrag("filme", "Weihnachten"), "falscher Eintrag weg")
            self.assertEqual(self.hub._film_aufgaben("http://x/share/a", "Bluey", "Bluey"), [("filme", "Bluey", ("Bluey", "serie"))])
        self.assertEqual(self.hub._film_aufgaben("u", "Film.mp4", "Film.mp4"), [("filme", "Film.mp4", ("Film.mp4", "film"))])


class ErstDann(Basis):
    def test_eigene_sperrart_und_status(self):
        self.hub.einstellungen_aendern({"erst_dann": {"aktiv": True, "lernen_min": 5, "liste": False}})
        snake = next(k for k in self.hub.kacheln() if k["id"] == "spiel-keks")
        self.assertEqual((snake["frei"], snake["sperre"]), (False, "lernen"))
        self.assertIn("5 Minuten lernen", self.hub.status()["erst_dann"])
        self.hub.einstellungen_aendern({"erst_dann": {"aktiv": False}})
        self.assertIsNone(self.hub.status()["erst_dann"])


class Gutscheine(Basis):
    def test_je_art(self):
        g = self.hub.gutscheine
        self.assertEqual(g.erstellen("nachrichten", 10, 1, JETZT)[0]["minuten"], 10)
        with self.assertRaises(ValueError):
            g.erstellen("nachrichten", 150, 1, JETZT)
        v = g.erstellen("vip", 30, 1, JETZT, nachrichten=20)[0]
        self.assertEqual((v["minuten"], v["nachrichten"]), (30, 20))
        self.assertNotIn("nachrichten", g.erstellen("normal", 15, 1, JETZT)[0])
        with self.assertRaises(ValueError):
            g.erstellen("vip", 30, 1, JETZT, nachrichten=-1)
        mehr = []
        self.hub.telegram.mehr_nachrichten = mehr.append
        self.hub.telegram.vip_setzen = lambda m: None
        ok, text = self.hub.gutschein_einloesen(v["code"])
        self.assertTrue(ok)
        self.assertEqual(mehr, [20])
        self.assertIn("20 Nachrichten", text)
        self.assertIn("nachrichten", gutschein.ARTEN)


if __name__ == "__main__":
    unittest.main()
