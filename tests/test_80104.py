"""8.0.104: Franzi hüpft - eigene Level als Farbkarte (PNG): Lesen (alle Farbarten/Filter), Prüfen, Speichern, Fernseher."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import huepfen_level as hl  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from PIL import Image
except ImportError:                                     # im .venv vorhanden; sonst nur die Vorlage prüfen
    Image = None

VORLAGE = os.path.join(REPO, "web", "bilder", "huepfen-vorlage.png")


def lies(p):
    with open(p, "rb") as f:
        return f.read()


class Vorlage(unittest.TestCase):
    def test_vorlage_ist_gueltig(self):
        r = hl.pruefe(lies(VORLAGE))
        self.assertEqual(r["fehler"], [])
        self.assertEqual(len(r["karte"]), 12)
        self.assertEqual(sum(z.count("S") for z in r["karte"]), 1)

    def test_kein_png(self):
        self.assertTrue(hl.pruefe(b"GIF89a....")["fehler"])


@unittest.skipUnless(Image, "PIL fehlt")
class Farbarten(unittest.TestCase):
    def setUp(self):
        self.bild = Image.open(VORLAGE).convert("RGB")
        self.soll = hl.pruefe(lies(VORLAGE))["karte"]

    def png(self, bild, **opt):
        b = io.BytesIO()
        bild.save(b, "PNG", **opt)
        return b.getvalue()

    def test_rgba_palette_grau_und_filter(self):
        for bild in (self.bild.convert("RGBA"), self.bild.convert("P", palette=Image.ADAPTIVE, colors=16), self.bild):
            for opt in ({}, {"optimize": True}, {"compress_level": 1}):
                self.assertEqual(hl.pruefe(self.png(bild, **opt))["karte"], self.soll)

    def test_durchsichtig_ist_luft(self):
        b = self.bild.convert("RGBA")
        b.putpixel((0, 0), (12, 200, 99, 0))                    # beliebige Farbe, aber durchsichtig
        self.assertEqual(hl.pruefe(self.png(b))["karte"][0][0], " ")

    def test_fehler_mit_stelle(self):
        b = self.bild.copy()
        b.putpixel((5, 2), (60, 190, 130))                   # 8.0.106: liegt weit weg von allen 21 Farben
        r = hl.pruefe(self.png(b))
        self.assertIsNone(r["karte"])
        self.assertIn("x 6, y 3", r["fehler"][0])

    def test_start_ziel_hoehe(self):
        b = self.bild.copy()
        for x in range(60):
            for y in range(12):
                if b.getpixel((x, y)) in ((0, 255, 0), (255, 0, 255)):
                    b.putpixel((x, y), (255, 255, 255))
        f = " ".join(hl.pruefe(self.png(b))["fehler"])
        self.assertIn("Start", f)
        self.assertIn("Ziel", f)
        self.assertIn("12 Pixel hoch", hl.pruefe(self.png(self.bild.crop((0, 0, 60, 10))))["fehler"][0])

    def test_hinweise(self):
        b = self.bild.copy()
        for x in range(60):
            for y in range(12):
                if b.getpixel((x, y)) == (255, 255, 0):
                    b.putpixel((x, y), (255, 255, 255))
        self.assertTrue(any("Sterne" in h for h in hl.pruefe(self.png(b))["hinweise"]))


class Speichern(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-huepf-")
        self.addCleanup(shutil.rmtree, ordner, True)
        self.hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 7, 15, 0)))

    def test_hochladen_liste_loeschen(self):
        r = self.hub.huepfen_level_speichern("Mein Wald Ä", lies(VORLAGE))
        self.assertEqual(r["datei"], "01-mein-wald-ae.png")
        self.hub.huepfen_level_speichern("Zwei", lies(VORLAGE))
        tv = self.hub.huepfen_level_tv()
        self.assertEqual([l["name"] for l in tv], ["Mein wald ae", "Zwei"])
        self.assertEqual(len(tv[0]["karte"]), 12)
        self.hub.huepfen_level_loeschen("01-mein-wald-ae.png")
        self.assertEqual([l["datei"] for l in self.hub.huepfen_level_liste()], ["02-zwei.png"])
        with self.assertRaises(ValueError):
            self.hub.huepfen_level_loeschen("../etwas.png")

    def test_fehlerhaft_wird_nicht_gespeichert(self):
        with self.assertRaises(ValueError):
            self.hub.huepfen_level_speichern("x", b"\x89PNG\r\n\x1a\nkaputt")
        self.assertEqual(self.hub.huepfen_level_liste(), [])


if __name__ == "__main__":
    unittest.main()
