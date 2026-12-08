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
        for name in ("Klatsch-Trommel", "Pusteblume", "Echo-Höhle"):
            self.assertIn('"%s"' % name, s)
        self.assertIn('from "./mikrospiele.js"', s)

    def test_klatschen_aus_dem_audio_faden(self):
        s = lies("js", "spiele", "stimmspiele.js")
        self.assertIn("aufEinsatz: () => springen()", s)
        self.assertIn("if (mik && !hoerer)", s)
        self.assertIn("einsatzHoerer(mik.ac, mik.knoten", lies("js", "spiele", "mikrospiele.js"))

    def test_ohne_mikro_mit_tasten_und_ohne_neue_css_funktionen(self):
        s = lies("js", "spiele", "mikrospiele.js")
        self.assertIn('if (t === "Enter" || t === " ") { z.halten = 3', s)
        self.assertNotIn("atan2(", lies("css", "start.css"))      # ältere Chromium-Versionen am Pi


if __name__ == "__main__":
    unittest.main()
