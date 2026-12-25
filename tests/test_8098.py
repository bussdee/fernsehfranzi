"""8.0.98: Englisch - Lernkartei, Schulwörter der Eltern, Wochenbericht."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import kern, lernstand  # noqa: E402

JETZT = datetime(2026, 12, 7, 15, 0)


class Kartei(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ff-kartei-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.l = lernstand.Lernstand(os.path.join(self.d, "l.json"))

    def test_falsch_dann_dreimal_richtig(self):
        self.assertEqual(self.l.kartei_melden("dog", "Hund", True, JETZT), {"fach": None})   # richtig ohne Eintrag: nichts
        self.l.kartei_melden("dog", "Hund", False, JETZT)
        self.assertEqual([w["en"] for w in self.l.kartei_liste()], ["dog"])
        for _ in range(3):
            self.l.kartei_melden("dog", "Hund", True, JETZT)
        self.assertEqual(self.l.kartei_liste(), [])
        self.assertEqual(self.l.schwierige_woerter(JETZT), ["dog (Hund)"])

    def test_ungueltig(self):
        with self.assertRaises(ValueError):
            self.l.kartei_melden("", "Hund", False, JETZT)
        with self.assertRaises(ValueError):
            self.l.kartei_melden("dog", "Hund", "ja", JETZT)

    def test_wochenbericht(self):
        self.l.runde("en:tiere:1", "Tiere ⭐", 7, 10, JETZT)
        self.l.kartei_melden("owl", "Eule", False, JETZT)
        t = self.l.wochen_text(JETZT)
        self.assertIn("🇬🇧 Englisch: Tiere", t)
        self.assertIn("owl (Eule)", t)


class Schulwoerter(unittest.TestCase):
    def test_pruefung(self):
        kern._pruefe_inhalte({"witze": [], "quiz": [], "klasse": 3, "englisch": [{"en": "dog", "de": "Hund"}]})
        with self.assertRaises(ValueError):
            kern._pruefe_inhalte({"englisch": [{"en": "dog"}]})
        with self.assertRaises(ValueError):
            kern._pruefe_inhalte({"englisch": [{"en": "dog", "de": "Hund", "x": 1}]})


if __name__ == "__main__":
    unittest.main()
