"""9.0.3: STOP halten führt aus RetroPie und Programmen zurück."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "eingabe")]

import eingabe  # noqa: E402
from fernsehfranzi import programme  # noqa: E402

HEIM, ESC = ("server", "/api/zurueck", {}), ("taste", "ESC")


class Stop(unittest.TestCase):
    def setUp(self):
        self.t, self.getan = 100.0, []
        self.logik = eingabe.Logik(self.getan.append, uhr=lambda: self.t)
        self.logik.status = {"aktuell": "prog-tuxpaint", "aktuell_typ": "desktop", "app_extern": True, "running": False}

    def druck(self, dauer, wiederholt=False):
        self.logik.cec_druck(eingabe.CEC_STOP)
        ende = self.t + dauer
        while self.t < ende - 0.01:
            self.t += 0.1
            if wiederholt:
                self.logik.cec_druck(eingabe.CEC_STOP)
            self.logik.takt()
        self.logik.cec_los()
        self.t += 0.2

    def test_lang_beendet_das_programm(self):
        for wiederholt in (False, True):
            self.getan.clear()
            self.druck(2.5, wiederholt)
            self.assertEqual(self.getan, [HEIM], "genau einmal, ohne Esc")

    def test_lang_auch_ohne_takt(self):
        self.logik.cec_druck(eingabe.CEC_STOP)
        self.t += 2
        self.logik.cec_los()
        self.assertEqual(self.getan, [HEIM])

    def test_kurz_bleibt_esc_und_dreimal_beendet(self):
        self.druck(0.2)
        self.assertEqual(self.getan, [ESC])
        self.t += 10
        self.getan.clear()
        for _ in range(3):
            self.druck(0.2)
        self.assertEqual(self.getan, [ESC, ESC, HEIM])

    def test_retropie_nur_lang(self):
        self.logik.status = {"running": True, "aktuell": "games"}
        for _ in range(4):
            self.druck(0.2)
        self.assertEqual(self.getan, [ESC] * 4)
        self.getan.clear()
        self.druck(2)
        self.assertEqual(self.getan, [HEIM])

    def test_auf_franzis_seiten_wie_bisher(self):
        self.logik.status = {"aktuell": "spiel-malen", "aktuell_typ": "spiel", "running": False}
        self.druck(2)
        self.assertEqual(self.getan, [("halte", "ESC"), ("loslassen",)])

    def test_tux_paint_laesst_sich_beenden(self):
        self.assertNotIn("--noquit", programme.PROGRAMME["tuxpaint"]["argv"])


if __name__ == "__main__":
    unittest.main()
