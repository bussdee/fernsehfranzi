"""8.0.127: austauschbare Spielfigur für „Franzi hüpft“ - ZIP mit Posen, Erkennung an Dateinamen, Bildstreifen, Auswahl."""
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_figuren as hf  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def png(b, h):
    def stueck(art, daten):
        return struct.pack(">I", len(daten)) + art + daten + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
    roh = b"".join(b"\x00" + b"\x00\x00\x00\xff" * b for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 6, 0, 0, 0)) + stueck(b"IDAT", zlib.compress(roh)) + stueck(b"IEND", b"")


def zip_mit(bilder):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for name, (b, h) in bilder.items():
            z.writestr(name, png(b, h))
        z.writestr("Held/Quelle.psd", b"x")
    return puffer.getvalue()


class Figuren(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80127-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.wurzel = os.path.join(self.ordner, "figuren")

    def anlegen(self, bilder, name="Held"):
        p = os.path.join(self.ordner, "x.zip")
        with open(p, "wb") as f:
            f.write(zip_mit(bilder))
        return hf.anlegen(self.wurzel, name, p)

    def test_streifen_werden_erkannt(self):
        s = self.anlegen({"Held/Idle.png": (128, 32), "Held/Run.png": (192, 32), "Held/Jump.png": (32, 32), "Held/Win.png": (64, 32)})
        self.assertEqual(s["posen"]["stehen"]["bilder"], 4)
        self.assertEqual(s["posen"]["laufen"]["bilder"], 6)
        self.assertEqual(s["posen"]["springen"]["bilder"], 1)
        self.assertEqual(s["posen"]["jubeln"]["bilder"], 2)
        self.assertNotIn("fallen", s["posen"])
        spiel = hf.fuer_spiel(s)
        self.assertEqual(len(spiel["posen"]["laufen"]), 6)
        self.assertEqual(spiel["posen"]["laufen"][5][1:], [5, 6])

    def test_einzelbilder_in_natuerlicher_reihenfolge(self):
        s = self.anlegen({"h/run10.png": (40, 50), "h/run2.png": (40, 50), "h/run1.png": (40, 50), "h/stand.png": (40, 50)})
        laufen = s["posen"]["laufen"]
        self.assertEqual([s["dateien"][d] for d in laufen["dateien"]], ["h/run1.png", "h/run2.png", "h/run10.png"])
        self.assertEqual(len(hf.fuer_spiel(s)["posen"]["laufen"]), 3)

    def test_ohne_treffer_steht_das_erste_bild(self):
        s = self.anlegen({"x/bild_a.png": (32, 48)})
        self.assertIn("stehen", s["posen"])

    def test_aendern_und_grenzen(self):
        s = self.anlegen({"Held/Idle.png": (128, 32), "Held/Run.png": (192, 32)})
        a = hf.aendern(self.wurzel, s["id"], posen={"stehen": {"dateien": ["001.png"], "bilder": 4},
                                                     "springen": {"dateien": ["002.png"], "bilder": 1}}, groesse=1.5, name="Ritterin")
        self.assertEqual(a["groesse"], 1.5)
        self.assertEqual(a["name"], "Ritterin")
        for falsch in ({"fliegen": {"dateien": ["001.png"], "bilder": 1}}, {"springen": {"dateien": ["001.png"], "bilder": 1}},
                       {"stehen": {"dateien": ["999.png"], "bilder": 1}}, {"stehen": {"dateien": ["001.png"], "bilder": 99}}):
            with self.assertRaises(ValueError):
                hf.aendern(self.wurzel, s["id"], posen=falsch)
        with self.assertRaises(ValueError):
            hf.aendern(self.wurzel, s["id"], groesse=9)
        self.assertIsNone(hf.bild_pfad(self.wurzel, s["id"], "../figur.json"))
        self.assertTrue(hf.bild_pfad(self.wurzel, s["id"], "001.png"))

    def test_kein_zip(self):
        p = os.path.join(self.ordner, "x.zip")
        with open(p, "wb") as f:
            f.write(b"kein zip")
        with self.assertRaises(ValueError):
            hf.anlegen(self.wurzel, "", p)

    def test_hub_wahl(self):
        with tempfile.TemporaryDirectory() as ordner:
            hub = neuer_hub(ordner, Uhr(MITTWOCH))
            self.assertEqual(hub.huepfen_figuren_tv(), {"aktiv": "", "kind_waehlt": True, "figuren": []})
            p = os.path.join(ordner, "x.zip")
            with open(p, "wb") as f:
                f.write(zip_mit({"Held/Idle.png": (64, 32)}))
            s = hub.huepfen_figur_anlegen("Held", p)[0]                   # 8.0.157: Liste (Pakete mit mehreren Figuren)
            hub.huepfen_figur_waehlen(s["id"], False)
            tv = hub.huepfen_figuren_tv()
            self.assertEqual((tv["aktiv"], tv["kind_waehlt"]), (s["id"], False))
            with self.assertRaises(ValueError):
                hub.huepfen_figur_waehlen("f99")
            hub.huepfen_figur_loeschen(s["id"])
            self.assertEqual(hub.huepfen_figur_wahl()["aktiv"], "")      # gelöschte Figur → wieder Franzi

    def test_oberflaeche(self):
        def lies(*t):
            with open(os.path.join(REPO, *t), encoding="utf-8") as f:
                return f.read()
        web = lies("server", "fernsehfranzi", "web.py")
        for r in ('"/api/huepfen/figuren"', '"/api/huepfen/figur-bild"', '"/api/eltern/huepfen-figur"', '"/api/eltern/huepfen-figur-wahl"'):
            self.assertIn(r, web)
        js = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn("figurZeichnen", js)
        self.assertIn("ff-huepfen-figur", js)
        self.assertIn("karteHuepfenFiguren", eltern_seite())


if __name__ == "__main__":
    unittest.main()
