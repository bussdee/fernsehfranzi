"""8.0.223: Memory „Im Dunkeln“ - 4×4, nur die gewählte Karte und ihre Nachbarn haben Licht."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402  (Server + Browser wie dort; als Modul, damit dessen Tests hier nicht mitlaufen)


class MemoryImDunkeln(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def test_dunkel(self):
        s = self.seite
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-memory')")
        s.click("[data-id=spiel-memory]")
        s.wait_for_selector(".knopfreihe .knopf")
        s.locator(".knopf", has_text="Im Dunkeln").click()
        s.wait_for_selector(".memory-dunkel .karte")
        self.assertEqual(s.locator(".memory-dunkel .karte").count(), 16)
        self.assertEqual(s.locator(".karte.licht").count(), 4)          # Ecke: Karte + 3 Nachbarn
        s.keyboard.press("ArrowRight")
        s.keyboard.press("ArrowDown")
        self.assertEqual(s.locator(".karte.licht").count(), 9)          # Mitte: 3×3
        s.wait_for_timeout(400)                                          # Licht blendet über 0,25 s über
        hell = s.evaluate("getComputedStyle(document.querySelector('.karte.gewaehlt')).filter")
        dunkel = s.evaluate("getComputedStyle(document.querySelector('.karte:not(.licht)')).filter")
        self.assertEqual(hell, "none")
        self.assertIn("brightness", dunkel)
        s.keyboard.press("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
