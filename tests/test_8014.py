"""8.0.14: Franzi wächst - Körper v2 mit Armen und Beinen aus Einzelteilen."""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = open(os.path.join(REPO, "web", "js", "gemeinsam.js"), encoding="utf-8").read()
GROSS = open(os.path.join(REPO, "web", "js", "franzi-gross.js"), encoding="utf-8").read()
CSS = open(os.path.join(REPO, "web", "css", "start.css"), encoding="utf-8").read()


class FranziV2(unittest.TestCase):
    def test_alle_teile_da(self):
        teile = re.findall(r'"((?:ober|unter)(?:arm|schenkel)-(?:links|rechts)|(?:hand|fuss)-(?:links|rechts))": \[', GROSS)
        teile = sorted(set(teile))                                           # 9.1: Größe und Drehpunkt je Teil
        self.assertEqual(len(teile), 12)
        for t in teile:
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", "franzi-v2", t + ".png")), t)

    def test_gross_nur_mit_platz(self):
        self.assertIn('GROSS_PLATZ.some', JS)
        self.assertIn('sachen.groesse === "1"', JS)


if __name__ == "__main__":
    unittest.main()
