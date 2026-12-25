"""8.0.124: neue Mikro-Spiele (Klatsch-Trommel, Pusteblume, Echo-Höhle), Klatsch-Läufer mit Einsatz-Erkennung."""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lies(*teile):
    with open(os.path.join(REPO, "web", *teile), encoding="utf-8") as f:
        return f.read()


class MikroSpiele(unittest.TestCase):
    def test_im_menue(self):
        s = lies("js", "spiele", "stimmspiele.js")
        self.assertIn('"Echo-Höhle"', s)
        for name in ("Klatsch-Trommel", "Pusteblume", "Klatsch-Läufer", "Ton-Kanone", "Leise-Spiel", "Ton halten", "Tier-Stimmen"):
            self.assertNotIn('"%s"' % name, s)                   # 8.0.213 aussortiert
        self.assertIn('from "./mikrospiele.js"', s)

    def test_ohne_neue_css_funktionen(self):
        self.assertNotIn("atan2(", lies("css", "start.css"))      # ältere Chromium-Versionen am Pi


if __name__ == "__main__":
    unittest.main()
