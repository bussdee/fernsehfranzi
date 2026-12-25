"""8.0.125: Kachel-Sets für „Franzi hüpft“ - ZIP der Eltern (nur PNG), Rollen, Set je Level."""
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_sets as hs  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def png(b=48, h=48):
    def stueck(art, daten):
        return struct.pack(">I", len(daten)) + art + daten + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
    roh = b"".join(b"\x00" + b"\x00\x00\x00\xff" * b for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 6, 0, 0, 0)) + stueck(b"IDAT", zlib.compress(roh)) + stueck(b"IEND", b"")


def zip_mit(namen, extra=None):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for n in namen:
            z.writestr(n, png())
        for n, d in (extra or {}).items():
            z.writestr(n, d)
    return puffer.getvalue()


class Sets(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80125-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.wurzel = os.path.join(self.ordner, "sets")

    def anlegen(self, daten, name=""):
        p = os.path.join(self.ordner, "x.zip")
        with open(p, "wb") as f:
            f.write(daten)
        return hs.anlegen(self.wurzel, name, p)

    def test_zip_ohne_automatische_zuordnung(self):
        """8.0.139: keine fertigen Zuordnungen fremder Pakete mehr - jedes ZIP startet ohne Rollen."""
        self.assertFalse(hasattr(hs, "VORLAGEN"))
        s = self.anlegen(zip_mit(["Paket/PNG/Tiles/tile46.png", "Paket/PNG/Tiles/tile1.png"], {"Paket/PSD/a.psd": b"x", "__MACOSX/._a.png": b"x"}))
        self.assertEqual((s["vorlage"], s["rollen"]), ("", {}))
        self.assertEqual(len(s["dateien"]), 2)
        self.assertTrue(all(hs.DATEI.match(d) for d in s["dateien"]))

    def test_fremdes_paket_ohne_zuordnung_und_aendern(self):
        s = self.anlegen(zip_mit(["a/b.png", "a/c.png"]), "Frühling")
        self.assertEqual((s["vorlage"], s["rollen"], s["name"]), ("", {}, "Frühling"))
        s = hs.aendern(self.wurzel, s["id"], rollen={"gras": "001.png"}, himmel=["#ffffff", "#000000"])
        self.assertEqual(s["rollen"], {"gras": "001.png"})
        with self.assertRaises(ValueError):
            hs.aendern(self.wurzel, s["id"], rollen={"gras": "../x.png"})
        with self.assertRaises(ValueError):
            hs.aendern(self.wurzel, s["id"], rollen={"unbekannt": "001.png"})
        self.assertIsNone(hs.bild_pfad(self.wurzel, s["id"], "../set.json"))
        self.assertTrue(hs.bild_pfad(self.wurzel, s["id"], "001.png"))

    def test_kein_zip_oder_keine_bilder(self):
        with self.assertRaises(ValueError):
            self.anlegen(b"kein zip")
        with self.assertRaises(ValueError):
            self.anlegen(zip_mit([], {"a.txt": b"x"}))
        self.assertEqual(hs.liste(self.wurzel), [])


class KernUndRouten(unittest.TestCase):
    def test_set_je_level(self):
        with tempfile.TemporaryDirectory() as ordner:
            hub = neuer_hub(ordner, Uhr(MITTWOCH))
            p = os.path.join(ordner, "x.zip")
            with open(p, "wb") as f:
                f.write(zip_mit(["a/b.png"]))
            s = hub.huepfen_set_anlegen("Wolken", p)
            hub.huepfen_level_set("eingebaut-3", s["id"])
            self.assertEqual(hub.huepfen_sets_tv()["level_info"]["eingebaut-3"]["set"], s["id"])
            with self.assertRaises(ValueError):
                hub.huepfen_level_set("../etc", s["id"])
            with self.assertRaises(ValueError):
                hub.huepfen_level_set("eingebaut-1", "s99")
            hub.huepfen_set_loeschen(s["id"])
            self.assertNotIn("set", hub.huepfen_level_info()["eingebaut-3"])

    def test_oberflaeche(self):
        e = eltern_seite()
        self.assertIn("function karteHuepfenSets()", e)
        self.assertIn("karteHuepfenLevel(), karteHuepfenFiguren(), karteHuepfenSets()", e)   # 8.1: alles zu Franzi hüpft an einem Ort
        with open(os.path.join(REPO, "web", "js", "spiele", "huepfen.js"), encoding="utf-8") as f:
            s = f.read()
        self.assertIn("let P = set ? setPix(set) : {}", s)
        self.assertNotIn("craftpix", s)
        self.assertNotIn("PIX.gras", s.split("function zeichne()")[1].split("const steuer")[0])


if __name__ == "__main__":
    unittest.main()
