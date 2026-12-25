"""8.0.23: Franzi hüpft - Stacheln/Wasser/Deko, eigene Level, Anleitung; Craftpix-Grafiken nur privat."""
import json
import os
import re
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Huepfen(unittest.TestCase):
    def test_level_gleich_lang_und_mit_ziel(self):
        js = open(os.path.join(REPO, "web/js/spiele/huepfen.js"), encoding="utf-8").read()
        bloecke = [b for b in re.findall(r"karte: \[(.*?)\] \}", js, re.S) if "ebenen" not in b]
        for block in bloecke + re.findall(r"Himmel & Erde\".*?karte: \[(.*?)\],", js, re.S):   # 8.0.156: Level mit Ebenen
            zeilen = re.findall(r'"([^"]*)"', block)
            self.assertTrue(4 <= len(zeilen) <= 12)
            self.assertEqual(len({len(z) for z in zeilen}), 1, "alle Zeilen gleich lang")
            self.assertIn("Z", "".join(zeilen))
            self.assertEqual(zeilen[4][1], " ", "Start frei")

    def test_vorlage_der_anleitung_ist_gueltig(self):
        html = open(os.path.join(REPO, "web/level-anleitung.html"), encoding="utf-8").read()
        # 8.0.104: Vorlage ist jetzt eine Farbkarte (PNG) - sie muss die Prüfung bestehen
        import sys
        sys.path.insert(0, os.path.join(REPO, "server"))
        from fernsehfranzi import huepfen_level
        self.assertIn("/bilder/huepfen-vorlage.png", html)
        with open(os.path.join(REPO, "web/bilder/huepfen-vorlage.png"), "rb") as f:
            self.assertEqual(huepfen_level.pruefe(f.read())["fehler"], [])
        self.assertNotIn("craftpix", html, "8.0.139: keine fremden Grafik-Pakete mehr")

    def test_grafiken_nicht_im_repository(self):
        r = subprocess.run(["git", "ls-files", "web/bilder/privat"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "")


class ImHeimnetz(unittest.TestCase):
    def test_privat_nicht_ueber_lan_anleitung_schon(self):
        import sys
        sys.path.insert(0, os.path.join(REPO, "server"))
        from fernsehfranzi import web
        h = web.LanHandler.__new__(web.LanHandler)
        h.web_ordner = os.path.join(REPO, "web")
        h.hub = type("OhneSitzung", (), {"sitzung_gueltig": staticmethod(lambda t: False)})()   # 8.0.168: Eltern-Anmeldung zählt
        h.headers = {}
        gesendet = []
        h.datei = lambda name, **k: gesendet.append(name)
        with self.assertRaises(web.Antwort):
            h.statisch("/bilder/privat/memory/01.jpg")
        h.statisch("/level-anleitung.html")
        self.assertEqual(gesendet, ["level-anleitung.html"])


if __name__ == "__main__":
    unittest.main()
