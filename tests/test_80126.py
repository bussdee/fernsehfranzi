"""8.0.126: Level-Editor für „Franzi hüpft“ - Level als JSON, Entwürfe, Kopieren, Reihenfolge, an/aus, Farbkarte → JSON."""
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_level as hl  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


def karte(breite=30, start=True, ziel=True):
    k = [" " * breite for _ in range(hl.HOEHE)]
    k[10] = ("S" if start else " ") + "*" + " " * (breite - 3) + ("Z" if ziel else " ")
    k[11] = "#" * breite
    return k


def farbkarte_png(k):
    farbe = {z: f for f, z, _, _ in reversed(hl.FARBEN)}
    roh = b"".join(b"\x00" + b"".join(bytes(farbe[c]) for c in zeile) for zeile in k)
    def stueck(art, daten):
        return struct.pack(">I", len(daten)) + art + daten + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", len(k[0]), len(k), 8, 2, 0, 0, 0))
            + stueck(b"IDAT", zlib.compress(roh)) + stueck(b"IEND", b""))


class Modul(unittest.TestCase):
    def test_json_hin_und_zurueck(self):
        r = hl.json_lesen(hl.json_bauen("Gruselwald", karte(), []), [])
        self.assertEqual(r["fehler"], [])
        self.assertEqual(r["name"], "Gruselwald")
        self.assertEqual(r["karte"], karte())

    def test_entwurf_mit_fehler_hat_roh_aber_keine_karte(self):
        r = hl.json_lesen(hl.json_bauen("x", karte(ziel=False), []), [])
        self.assertTrue(r["fehler"])
        self.assertIsNone(r["karte"])
        self.assertEqual(r["roh"], karte(ziel=False))

    def test_form_und_zeichen(self):
        with self.assertRaises(ValueError):
            hl.editor_karte(karte()[:11], [])
        with self.assertRaises(ValueError):
            hl.editor_karte(karte(10), [])                       # zu schmal
        k = karte(); k[3] = "q" + k[3][1:]      # 8.0.152: „Y“ ist jetzt die Spuckblume
        with self.assertRaises(ValueError):
            hl.editor_karte(k, [])
        k = karte(); k[9] = "tTrbzp/\\" + k[9][8:]
        hl.editor_karte(k, [])                                   # Deko und Schrägen sind erlaubt

    def test_eigene_kachel_ueber_id(self):
        kacheln = [{"id": "k1", "art": "boden", "name": "a", "farbe": "#123456"}, {"id": "k2", "art": "block", "name": "b", "farbe": "#654321"}]
        k = karte(); k[11] = hl.zeichen_eigen(1) * len(k[11])
        roh = hl.json_bauen("x", k, kacheln)
        self.assertEqual(json.loads(roh)["eigen"], {hl.zeichen_eigen(1): "k2"})
        r = hl.json_lesen(roh, kacheln[1:])                      # k1 gelöscht → k2 hat jetzt Zeichen 0
        self.assertEqual(r["roh"][11][0], hl.zeichen_eigen(0))
        r = hl.json_lesen(roh, kacheln[:1])                      # k2 gelöscht → Luft + Hinweis
        self.assertIn("gelöschten", r["hinweise"][0])

    def test_kaputte_datei(self):
        self.assertTrue(hl.json_lesen(b"{kaputt", [])["fehler"])
        self.assertTrue(hl.NAME.match("03-wald.json") and hl.NAME.match("03-wald.png"))
        self.assertEqual(hl.anzeigename("03-grusel-wald.json"), "Grusel wald")


class Hub(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_aendern_umbenennen(self):
        h = self.hub
        r = h.huepfen_level_editor_speichern("", "Wiese 2", karte())
        self.assertEqual(r["datei"], "01-wiese-2.json")
        r = h.huepfen_level_editor_speichern("", "Entwurf", karte(ziel=False))
        self.assertTrue(r["fehler"])
        self.assertEqual([l["name"] for l in h.huepfen_level_tv()], ["Wiese 2"])   # Entwurf nicht am Fernseher
        r = h.huepfen_level_editor_speichern("01-wiese-2.json", "Sommerwiese", karte(40))
        self.assertEqual(r["datei"], "01-sommerwiese.json")
        self.assertEqual(sorted(os.listdir(h.huepfen_ordner())), ["01-sommerwiese.json", "02-entwurf.json"])
        l = h.huepfen_level_editor_laden("02-entwurf.json")
        self.assertEqual(l["karte"], karte(ziel=False))
        with self.assertRaises(ValueError):
            h.huepfen_level_editor_laden("../x.json")

    def test_farbkarte_wird_json(self):
        h = self.hub
        h.huepfen_level_speichern("Alt", farbkarte_png(karte()))
        self.assertEqual(os.listdir(h.huepfen_ordner()), ["01-alt.png"])
        l = h.huepfen_level_editor_laden("01-alt.png")
        h.huepfen_level_aktiv("01-alt.png", False)
        h.huepfen_level_editor_speichern("01-alt.png", l["name"], l["karte"])
        self.assertEqual(os.listdir(h.huepfen_ordner()), ["01-alt.json"])
        self.assertTrue(h.huepfen_level_info()["01-alt.json"]["aus"])           # Einstellungen ziehen mit

    def test_kopieren_verschieben_aktiv_loeschen(self):
        h = self.hub
        h.huepfen_level_editor_speichern("", "Eins", karte())
        h.huepfen_level_editor_speichern("", "Zwei", karte())
        h.huepfen_level_kopieren("01-eins.json")
        self.assertEqual(sorted(os.listdir(h.huepfen_ordner())), ["01-eins.json", "02-zwei.json", "03-eins-kopie.json"])
        h.huepfen_level_aktiv("01-eins.json", False)
        h.huepfen_level_verschieben("01-eins.json", 1)
        self.assertEqual(sorted(os.listdir(h.huepfen_ordner())), ["01-zwei.json", "02-eins.json", "03-eins-kopie.json"])
        self.assertEqual(list(h.huepfen_level_info()), ["02-eins.json"])
        self.assertEqual([l["name"] for l in h.huepfen_level_tv()], ["Zwei", "Eins Kopie"])
        h.huepfen_level_verschieben("01-zwei.json", -1)                      # schon oben: nichts passiert
        self.assertIn("01-zwei.json", os.listdir(h.huepfen_ordner()))
        h.huepfen_level_aktiv("02-eins.json", True)
        self.assertEqual(len(h.huepfen_level_tv()), 3)
        h.huepfen_level_aktiv("02-eins.json", False)
        h.huepfen_level_loeschen("02-eins.json")
        self.assertNotIn("02-eins.json", h.huepfen_level_info())
        liste = h.huepfen_level_liste()
        self.assertTrue(all(l["vorschau"] and l["format"] == "json" for l in liste))


class Oberflaeche(unittest.TestCase):
    def lies(self, *teile):
        with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
            return f.read()

    def test_routen_und_seite(self):
        web = self.lies("server", "fernsehfranzi", "web.py")
        for r in ("huepfen-level-editor", "huepfen-level-kopieren", "huepfen-level-verschieben", "huepfen-level-aktiv"):
            self.assertIn('"/api/eltern/%s"' % r, web)
        js = self.lies("web", "js", "eltern-level-editor.js")    # Name beginnt mit eltern- (sonst liefert die Eltern-Seite ihn nicht)
        for wort in ("rueckgaengig", "fuellen", "rechteck", "pipette", "Kinder-Modus", "levelVorschau", "alsPng", "huepfen-level-editor"):
            self.assertIn(wort, js)
        eh = eltern_seite()
        self.assertIn('import("./eltern-level-editor.js")', eh)
        self.assertIn("Neues Level malen", eh)
        self.assertIn(".le-schicht", self.lies("web", "css", "eltern.css"))


if __name__ == "__main__":
    unittest.main()
