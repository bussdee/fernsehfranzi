"""8.0.150: Bilder zum Nachmalen am TV (Haken „fertig gemalt“, Eltern sehen ihn) und alle Bausteine im Kinder-Baukasten.

Historie: entstanden mit 8.0.150.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder, huepfen_level, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


def baukasten_zeichen():
    """Die Zeichen aus BAUSTEINE in levelbau.js - per node, damit Escapes (\\\\) genau wie im Browser gelesen werden."""
    # levelbau.js holt gemeinsam.js (braucht document) - für den Test nur die Liste herausschneiden
    quelle = lies("web", "js", "spiele", "levelbau.js")
    liste = quelle[quelle.index("export const BAUSTEINE"):quelle.index("];", quelle.index("export const BAUSTEINE")) + 2]
    tmp = tempfile.mkdtemp(prefix="ff-lb-")
    try:
        pfad = os.path.join(tmp, "b.mjs")
        with open(pfad, "w", encoding="utf-8") as f:
            f.write(liste + "\n")
        skript = "import('file://%s').then(m => console.log(JSON.stringify(m.BAUSTEINE.map(b => b[0]))))" % pfad
        aus = subprocess.run(["node", "-e", skript], capture_output=True, text=True, timeout=30, check=True).stdout
    finally:
        shutil.rmtree(tmp, True)
    return json.loads(aus)


class Nachmalen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_alle_spielbilder_in_gruppen(self):
        st = self.hub.nachmalen_stand()
        namen = [g["name"] for g in st["gruppen"]]
        self.assertEqual(len(namen), 1 + len(bilder.LENKSPIEL_GRUPPEN))  # Hüpfen + je Spiel mit Bild-Plätzen (8.0.193/195: Bass)
        self.assertIn("Franzi hüpft", namen[0])
        plaetze = [b["platz"] for g in st["gruppen"] for b in g["bilder"]]
        self.assertEqual(len(plaetze), len(set(plaetze)))
        erwartet = {p for p, v in bilder.BILDPLAETZE.items() if v[1] in ("Franzi hüpft", *bilder.LENKSPIEL_GRUPPEN.values())}
        self.assertEqual(set(plaetze), erwartet)
        for g in st["gruppen"]:
            for b in g["bilder"]:
                self.assertEqual(b["url"], "/bilder/" + b["platz"])
                self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", b["platz"])), b["platz"])   # Vorgabe zum Anschauen
                self.assertFalse(b["gemalt"])

    def test_haken_setzen_und_eltern_sehen_ihn(self):
        h = self.hub
        h.nachmalen_markieren("spiele/huepfen/stern.png", True)
        h.nachmalen_markieren("spiele/rennen/auto.png", True)
        h.nachmalen_markieren("spiele/rennen/auto.png", False)
        gemalt = [b["platz"] for g in h.nachmalen_stand()["gruppen"] for b in g["bilder"] if b["gemalt"]]
        self.assertEqual(gemalt, ["spiele/huepfen/stern.png"])
        eltern = {b["platz"]: b for b in h.bildplaetze()}
        self.assertTrue(eltern["spiele/huepfen/stern.png"]["gemalt"])
        self.assertFalse(eltern["spiele/rennen/auto.png"]["gemalt"])
        # bleibt nach Neustart erhalten
        self.assertIn("spiele/huepfen/stern.png", neuer_hub(self.tmp.name, Uhr(MITTWOCH)).nachmalen_gemalt())

    def test_nur_bekannte_plaetze(self):
        for falsch in ("", "../einstellungen.json", "spiele/huepfen/gibtsnicht.png", None):
            with self.assertRaises(ValueError):
                self.hub.nachmalen_markieren(falsch, True)

    def test_ueber_den_fernseher(self):
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.tmp.name, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        basis = "http://127.0.0.1:%d" % server.server_address[1]
        with urllib.request.urlopen(basis + "/api/nachmalen") as a:
            self.assertEqual(len(json.load(a)["gruppen"]), 1 + len(bilder.LENKSPIEL_GRUPPEN))
        anfrage = urllib.request.Request(basis + "/api/nachmalen/gemalt", data=json.dumps({"platz": "spiele/murmel/loch.png", "gemalt": True}).encode(),
                                         headers={"Content-Type": "application/json", "X-FF-Token": self.hub.token}, method="POST")
        with urllib.request.urlopen(anfrage) as a:
            self.assertTrue(json.load(a)["gemalt"])
        self.assertIn("spiele/murmel/loch.png", self.hub.nachmalen_gemalt())

    def test_oberflaeche(self):
        hue = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('import("./nachmalen.js")', hue)
        self.assertIn("Bilder zum Nachmalen", hue)
        self.assertIn("malen?.stopp()", hue)                       # Aufräumen beim Schließen
        nm = lies("web", "js", "spiele", "nachmalen.js")
        self.assertIn('"/api/nachmalen/gemalt"', nm)
        self.assertIn("gemalt – bitte einfügen", lies("web", "js", "eltern-inhalte.js"))
        self.assertIn("So geht’s auf dem Handy", lies("web", "js", "eltern-handy.js"))


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class KinderBaukasten(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = neuer_hub(self.tmp.name, Uhr(MITTWOCH))

    def test_alle_bausteine_des_spiels(self):
        zeichen = baukasten_zeichen()
        self.assertEqual(len(zeichen), len(set(zeichen)))
        # alles, was das Spiel kennt, außer Ausgang (braucht ein Ziel-Level), den inneren Zuständen (F, l) und
        # 8.0.151: der Hintergrund-Deko (Baum, Tanne, Stein, Busch, Zaun, Schild) - die bietet der Kinder-Baukasten nicht an
        deko = set(huepfen_level.DEKO_ZEICHEN)
        self.assertEqual(deko & set(zeichen), set())
        fehlen = set(huepfen_level.ZEICHEN) - set(zeichen) - set("XFl") - deko
        self.assertEqual(fehlen, set(), "fehlen im Kinder-Baukasten")
        self.assertTrue(set(zeichen) <= set(huepfen_level.ZEICHEN))

    def test_server_nimmt_jeden_baustein(self):
        zeichen = "".join(c for c in baukasten_zeichen() if c not in "SZ ")
        k = [" " * 60 for _ in range(12)]
        k[5] = (" " + zeichen).ljust(60)
        k[8] = "  S" + " " * 54 + "Z  "
        k[9] = k[10] = k[11] = "#" * 60
        r = self.hub.huepfen_kind_speichern("", "Alles drin", k)
        self.assertEqual(r["fehler"], [])
        self.assertIn(r["datei"], [l["datei"] for l in self.hub.huepfen_level_tv()])
        for c in "Xt":                                                  # Ausgang und Deko bleiben den Eltern vorbehalten
            falsch = list(k); falsch[4] = c.ljust(60)
            with self.assertRaises(ValueError):
                self.hub.huepfen_kind_speichern("", "Nein", falsch)


if __name__ == "__main__":
    unittest.main()
