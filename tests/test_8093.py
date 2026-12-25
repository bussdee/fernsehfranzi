"""8.0.93: Sprachnachrichten auf der Eltern-Seite (m4a für Safari, Sticker, eigene Aufnahmen), Wecker vor Meldungen."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import system  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (8.0.144: Eltern-Seite in Modulen)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class OggZuM4a(unittest.TestCase):
    def test_umwandeln(self):
        d = tempfile.mkdtemp(prefix="ff-m4a-")
        self.addCleanup(shutil.rmtree, d, True)
        ogg, m4a = os.path.join(d, "a.ogg"), os.path.join(d, "a.m4a")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1", "-c:a", "libopus", ogg], check=True)
        self.assertTrue(system.System.als_m4a(None, ogg, m4a))
        with open(m4a, "rb") as f:
            self.assertIn(b"ftyp", f.read(64))
        self.assertFalse(os.path.exists(m4a + ".neu"))

    def test_kaputte_datei(self):
        d = tempfile.mkdtemp(prefix="ff-m4a-")
        self.addCleanup(shutil.rmtree, d, True)
        ogg = os.path.join(d, "b.ogg")
        open(ogg, "wb").write(b"kein ogg")
        self.assertFalse(system.System.als_m4a(None, ogg, os.path.join(d, "b.m4a")))


class Quelltext(unittest.TestCase):
    def lies(self, p):
        return open(os.path.join(REPO, p), encoding="utf-8").read()

    def test_eltern_seite(self):
        js = eltern_seite()
        self.assertIn('m.medium?.art === "sticker"', js)
        self.assertIn("format=m4a", js)

    def test_eigene_sprachnachricht_wird_abgelegt(self):
        self.assertIn('self._ablegen(ogg, "ogg")', self.lies("server/fernsehfranzi/telegram.py"))

    def test_wecker_vor_meldungen(self):
        js = self.lies("web/js/start.js")
        self.assertIn("meldungBoxWeg()", js)
        self.assertIn("verdecktMeldungen(zustand.overlay?.id)", js)          # 8.0.144: Vorrang steht in vorrang.js
        self.assertIn('"wecker-klingelt": { rang: 100, verdecktMeldungen: true }', self.lies("web/js/vorrang.js"))


if __name__ == "__main__":
    unittest.main()
