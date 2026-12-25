"""8.0.139: keine fremden Grafik-Pakete - Kachel-Sets aus eigenen Einzelbildern, Höhle und Wolken mit eigener Welt."""
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_sets as hs  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def png(b=8, h=8):
    roh = b"".join(b"\x00" + b"\xff\x00\x00\xff" * b for _ in range(h))
    teil = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 6, 0, 0, 0)) + teil(b"IDAT", zlib.compress(roh)) + teil(b"IEND", b"")


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class EigeneSets(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.wurzel = os.path.join(self.ordner, "sets")
        os.makedirs(self.wurzel)

    def test_leer_und_einzelbilder(self):
        s = hs.leer_anlegen(self.wurzel, "Höhle")
        self.assertEqual((s["name"], s["dateien"], s["rollen"]), ("Höhle", {}, {}))
        s = hs.rollen_bild(self.wurzel, s["id"], "gras", png())
        self.assertEqual(s["rollen"]["gras"], "001.png")
        self.assertTrue(hs.bild_pfad(self.wurzel, s["id"], "001.png"))
        s = hs.rollen_bild(self.wurzel, s["id"], "gras", png(16, 16))           # ersetzen räumt das alte Einzelbild auf
        self.assertEqual(s["rollen"]["gras"], "002.png")
        self.assertNotIn("001.png", s["dateien"])
        self.assertFalse(os.path.exists(os.path.join(self.wurzel, s["id"], "001.png")))
        hs.rollen_bild(self.wurzel, s["id"], "hinten-1", png())
        self.assertIn("hinten-1", hs.fuer_spiel(hs.holen(self.wurzel, s["id"]))["rollen"])

    def test_falsche_eingaben(self):
        s = hs.leer_anlegen(self.wurzel, "")
        self.assertTrue(s["name"].startswith("Meine Welt"))
        for rolle, daten in (("unbekannt", png()), ("gras", b"kein bild"), ("gras", b"")):
            with self.assertRaises(ValueError):
                hs.rollen_bild(self.wurzel, s["id"], rolle, daten)
        with self.assertRaises(ValueError):
            hs.rollen_bild(self.wurzel, "s99", "gras", png())

    def test_hub(self):
        with tempfile.TemporaryDirectory() as ordner:
            hub = neuer_hub(ordner, Uhr(MITTWOCH))
            s = hub.huepfen_set_leer("Wolken")
            hub.huepfen_set_rollen_bild(s["id"], "block", png())
            hub.huepfen_level_set("eingebaut-3", s["id"])
            tv = hub.huepfen_sets_tv()
            self.assertEqual(tv["level_info"]["eingebaut-3"]["set"], s["id"])
            self.assertIn("block", tv["sets"][0]["rollen"])


class OhneFremdePakete(unittest.TestCase):
    def test_nirgends_craftpix(self):
        for teile in (("server", "fernsehfranzi", "huepfen_sets.py"), ("server", "fernsehfranzi", "huepfen_figuren.py"),
                      ("web", "js", "spiele", "huepfen.js"), ("web", "js", "eltern-handy.js"), ("web", "js", "eltern-inhalte.js"), ("web", "js", "eltern-helfer.js"), ("web", "js", "eltern-apps.js"),
                      ("web", "js", "eltern-meintag.js"), ("web", "js", "eltern-statistik.js"), ("web", "level-anleitung.html"), ("web", "datenschutz.html")):
            self.assertNotIn("craftpix", lies(*teile).lower(), teile)

    def test_kein_privater_texturen_ordner(self):
        web = lies("server", "fernsehfranzi", "web.py")
        self.assertNotIn('"privat", "huepfen"', web)
        self.assertIn("eigene_pix=s._huepfen_texturen_eigen(alle=True)", web)
        self.assertIn('"/api/eltern/huepfen-set-leer"', web)
        self.assertIn('"/api/eltern/huepfen-set-rollenbild"', web)

    def test_hoehle_und_wolken_eigene_welt(self):
        hu = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('welt: "hoehle"', hu)
        self.assertIn('welt: "wolken"', hu)
        self.assertIn("function weltBilder(welt, m, eigene)", hu)
        self.assertIn("if (!set) P = weltBilder(welt, mass, eigenePix);", hu)              # v9 P19: gezeichnete Kacheln je Welt, eigene Bilder gehen vor
        for welt in ("wiese", "hoehle", "wolken", "eis", "burg", "strand", "zucker", "nacht", "vulkan"):
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", "spiele", "huepfen", "gemalt", welt + ".png")), welt)
        e = eltern_seite()
        self.assertIn("＋ Neue Welt aus eigenen Bildern", e)
        self.assertIn("⬆ Eigenes Bild", e)


if __name__ == "__main__":
    unittest.main()
