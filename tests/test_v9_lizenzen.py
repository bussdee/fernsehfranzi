"""v9 P15: Lizenzprüfung - jede Mediendatei braucht einen Eintrag, private Bereiche dürfen nicht versioniert sein."""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))

import lizenzen  # noqa: E402

EINTRAG = {"id": "a", "titel": "A", "gruppe": "Bilder", "status": "eigen", "mitgeliefert": True, "quelle": "wir", "lizenz": "unsere",
           "pflichten": "keine", "beleg": "hier"}


class Pruefung(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.mkdtemp(prefix="ff-liz-")
        self.addCleanup(shutil.rmtree, self.o, True)

    def datei(self, name, inhalt=b"x"):
        pfad = os.path.join(self.o, name)
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "wb") as f:
            f.write(inhalt)
        return name

    def pruefe(self, pfade, zuordnung=None, eintraege=None):
        return lizenzen.pruefe(pfade, eintraege or [EINTRAG], zuordnung or {}, self.o)

    def test_repository_ist_sauber(self):
        self.assertEqual(lizenzen.pruefe(lizenzen.versionierte(), lizenzen.lies_liste(), lizenzen.lies_dateien()), [])

    def test_neue_datei_ohne_eintrag_faellt_auf(self):
        for name in ("web/bilder/neu.png", "web/klang/neu.OGG", "web/fonts/neu.woff2", "web/bilder/neu.svg"):
            p = self.datei(name)
            self.assertIn("kein Eintrag", self.pruefe([p])[0], name)
            self.assertEqual(self.pruefe([p], {p: "a"}), [])

    def test_bild_mit_falscher_endung_faellt_auf(self):
        p = self.datei("web/bilder/tarnung.txt", b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
        self.assertIn("kein Eintrag", self.pruefe([p])[0])

    def test_text_braucht_keinen_eintrag(self):
        self.assertEqual(self.pruefe([self.datei("web/js/neu.js", "// ä".encode())]), [])

    def test_private_bereiche_fallen_auf_auch_mit_eintrag(self):
        for name in ("web/bilder/privat/huepfen/a.png", ".local/x.png", "daten/einstellungen.json", "config/echt.json",
                     "x/band-songs/a.ogg", "sonst/post-konto.json"):
            p = self.datei(name)
            self.assertTrue(any("privater Bereich" in f for f in self.pruefe([p], {p: "a"} if lizenzen.ist_medium(p, self.o) else {})), name)
        self.assertEqual(self.pruefe([self.datei("config/beispiel/apps.json")]), [])

    def test_veraltete_und_unbekannte_zuordnung(self):
        p = self.datei("web/a.png")
        self.assertIn("ist aber weg", self.pruefe([], {"web/weg.png": "a"})[0])
        self.assertIn("gibt es nicht", self.pruefe([p], {p: "b"})[0])

    def test_eintrag_muss_vollstaendig_sein(self):
        self.assertIn("ohne lizenz", self.pruefe([], eintraege=[dict(EINTRAG, lizenz="")])[0])
        self.assertIn("doppelt", self.pruefe([], eintraege=[EINTRAG, EINTRAG])[0])
        self.assertIn("Vorschlag", self.pruefe([], eintraege=[dict(EINTRAG, status="ungeklaert")])[0])
        self.assertIn("fehlt", self.pruefe([], eintraege=[dict(EINTRAG, lizenztext="/weg.txt")])[0])


if __name__ == "__main__":
    unittest.main()
