"""8.0.118: Franzi hüpft - Kachel-Baukasten (eigene Kacheln mit Bild, Farbe, Art; Schrägen; Vorgabe ansehen)."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import huepfen_level as hl  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)

try:
    from PIL import Image
except ImportError:                                   # pragma: no cover
    Image = None

EIGEN = (200, 80, 110)     # #c8506e - weit weg von allen eingebauten Farben


def png(zeilen, extra=None):
    farbe = {c: rgb for rgb, c, *_ in hl.FARBEN}
    farbe.update(extra or {})
    im = Image.new("RGB", (len(zeilen[0]), len(zeilen)))
    for y, z in enumerate(zeilen):
        for x, c in enumerate(z):
            im.putpixel((x, y), farbe[c])
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def kachelbild():
    b = io.BytesIO()
    Image.new("RGBA", (32, 32), (200, 120, 60, 255)).save(b, "PNG")
    return b.getvalue()


LEVEL = ["                    "] * 9 + ["S      *        Z   ", "####/AAA\\###########", "####################"]


@unittest.skipIf(Image is None, "Pillow fehlt")
class Baukasten(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80118-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 7, 18)))

    def test_arten_und_schraegen(self):
        self.assertIn("/", hl.FEST)
        self.assertIn("\\", hl.FEST)
        for art in ("hintergrund", "boden", "steg", "hang-hoch", "hang-runter", "stacheln", "stern", "gegner-laufen", "gegner-fliegen", "gegner-huepfen"):
            self.assertIn(art, hl.ARTEN)

    def test_kachel_anlegen_aendern_loeschen(self):
        k = self.hub.huepfen_kachel_speichern("Waldboden", "#c8506e", "boden", kachelbild())
        self.assertEqual(k["id"], "k1")
        self.assertEqual(self.hub.huepfen_kachel_bild("k1")[:8], b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(ValueError):                         # zu nah an Schwarz (Boden)
            self.hub.huepfen_kachel_speichern("Dunkel", "#050505", "boden", kachelbild())
        with self.assertRaises(ValueError):                         # zu nah an der eigenen Kachel
            self.hub.huepfen_kachel_speichern("Fast gleich", "#cb5371", "steg", kachelbild())
        with self.assertRaises(ValueError):                         # neue Kachel braucht ein Bild
            self.hub.huepfen_kachel_speichern("Ohne", "#30d0a0", "boden")
        self.hub.huepfen_kachel_speichern("Waldweg", "#c8506e", "steg", kid="k1")   # ändern ohne neues Bild
        self.assertEqual(self.hub.huepfen_kacheln()[0]["art"], "steg")
        self.hub.huepfen_kachel_loeschen("k1")
        self.assertEqual(self.hub.huepfen_kacheln(), [])
        self.assertIsNone(self.hub.huepfen_kachel_bild("k1"))

    def test_level_mit_eigener_kachel(self):
        self.hub.huepfen_kachel_speichern("Waldboden", "#c8506e", "boden", kachelbild())
        schraege = [(80, 200, 160), (90, 60, 140)]
        self.hub.huepfen_kachel_speichern("Hang hoch", "#50c8a0", "hang-hoch", kachelbild())
        self.hub.huepfen_kachel_speichern("Hang runter", "#5a3c8c", "hang-runter", kachelbild())
        daten = png(LEVEL, {"A": EIGEN, "/": schraege[0], "\\": schraege[1]})
        p = hl.pruefe(daten, self.hub.huepfen_kacheln())
        self.assertEqual(p["fehler"], [])
        zeichen = {v["id"]: c for c, v in p["eigen"].items()}
        self.assertEqual(set(zeichen), {"k1", "k2", "k3"})
        self.assertEqual(p["eigen"][zeichen["k1"]]["wie"], "#")
        self.assertEqual(p["eigen"][zeichen["k2"]]["wie"], "/")
        self.assertIn(zeichen["k1"], p["karte"][10])
        self.assertTrue(all(ord(c) >= hl.EIGEN_START for c in zeichen.values()))
        # ohne die eigenen Kacheln ist die Farbe unbekannt
        self.assertTrue(hl.pruefe(daten)["fehler"])
        # über den Hub: Speichern, Liste für den Fernseher mit eigen
        self.hub.huepfen_level_speichern("Hangwald", daten)
        tv = self.hub.huepfen_level_tv()
        self.assertEqual(len(tv), 1)
        self.assertEqual(set(v["id"] for v in tv[0]["eigen"].values()), {"k1", "k2", "k3"})

    def test_spiel_und_eltern_kennen_baukasten(self):
        js = open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8").read()
        for teil in ("bildKarte", "eigenBild", "const hang =", "gegnerBild", "/api/huepfen/kachel"):
            self.assertIn(teil, js)
        eh = eltern_seite()
        for teil in ("karteHuepfenKacheln", "/api/eltern/huepfen-kachel", "vorgabe=1", "eigen: l.eigen"):
            self.assertIn(teil, eh)


if __name__ == "__main__":
    unittest.main()
