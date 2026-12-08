"""8.0.20: neue Bilder - Labyrinth-Wände, Memory-Tisch; private Bilder bleiben aus dem Repository."""
import os
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Bilder(unittest.TestCase):
    def test_oeffentliche_bilder_da(self):
        for n in ("wand", "ausgang", "franzi", "fackel", "schild", "schatz"):
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web/bilder/spiele/labyrinth/%s.jpg" % n)), n)
        self.assertTrue(os.path.isfile(os.path.join(REPO, "web/bilder/spiele/memory/hintergrund.jpg")))

    def test_privat_nie_im_repository(self):
        r = subprocess.run(["git", "check-ignore", "-q", "web/bilder/privat/memory/01.jpg"], cwd=REPO)
        self.assertEqual(r.returncode, 0, "web/bilder/privat/ muss in .gitignore stehen")
        r = subprocess.run(["git", "ls-files", "web/bilder/privat"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
