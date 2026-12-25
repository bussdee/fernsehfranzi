"""8.0.132: neue Mikro-Spiele Franzi-Rakete und Tier-Stimmen-Quiz im Stimm-Spiele-Menü."""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lies(*t):
    with open(os.path.join(REPO, *t), encoding="utf-8") as f:
        return f.read()


class MikroSpiele(unittest.TestCase):
    def test_spiele_da(self):
        js = lies("web", "js", "spiele", "mikrospiele.js")
        self.assertIn("export function franziRakete(", js)
        self.assertNotIn("export function tierQuiz(", js)   # 8.0.213 aussortiert
        self.assertNotIn("getUserMedia", js)             # nur Pegel aus dem gemeinsamen Mikro, keine eigene Aufnahme

    def test_im_menue(self):
        js = lies("web", "js", "spiele", "stimmspiele.js")
        self.assertIn("franziRakete], [", js.replace("\n", "").replace("      ", ""))
        self.assertNotIn("tierQuiz", js)

    def test_optik(self):
        css = lies("web", "css", "start.css")
        self.assertIn(".fr-wurzel", css)
        self.assertNotIn(".tq-wurzel", css)


if __name__ == "__main__":
    unittest.main()
