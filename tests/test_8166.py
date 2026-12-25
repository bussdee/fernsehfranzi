"""8.0.166: Eltern-Seite am PC ohne zwei Kartenspalten - Karten untereinander in voller Breite, Set-Zeilen brechen um."""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class EineSpalte(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(REPO, "web", "css", "eltern.css"), encoding="utf-8") as f:
            self.css = f.read()

    def test_karten_nicht_nebeneinander(self):
        for sel in (r"\.eh-abschnitt\.offen \.eh-abschnitt-inhalt", r"\.eh-inhalt\.seite-heute"):
            for regel in re.findall(sel + r"\s*\{[^}]*\}", self.css):
                spalten = re.search(r"grid-template-columns:\s*([^;]+);", regel)
                if spalten:
                    self.assertNotIn("1fr 1fr", spalten.group(1), regel)
                    self.assertNotRegex(spalten.group(1), r"\)\s+minmax", regel)

    def test_set_zeilen_brechen_um(self):
        self.assertRegex(self.css, r"\.eh-reihe\.eng\.eh-hs-rolle\s*\{[^}]*flex-wrap:\s*wrap")


if __name__ == "__main__":
    unittest.main()
