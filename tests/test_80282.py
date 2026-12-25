"""8.0.282: Grafik-Tablets gelten nicht als Controller (eingabe.ist_controller).

XP-Pen/Huion (hid-uclogic) melden ab der 11. Taste ihrer Tastenleiste BTN_A = BTN_SOUTH; ohne diese Regel hätte
eingabe.py das Tablet als Joypad gelesen (Stiftbewegungen als Pfeiltasten). Das Tablet bleibt Zeiger der Oberfläche.

Historie: entstanden mit 8.0.282.
"""
import os
import sys
import unittest
from types import SimpleNamespace

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "eingabe"))

import eingabe  # noqa: E402

# Linux-Eingabecodes (linux/input-event-codes.h)
EC = SimpleNamespace(EV_KEY=1, EV_ABS=3, BTN_SOUTH=0x130, BTN_GAMEPAD=0x130, BTN_TOOL_PEN=0x140, BTN_STYLUS=0x14B,
                     BTN_0=0x100, ABS_X=0, ABS_Y=1, ABS_PRESSURE=0x18)


class Geraet:
    def __init__(self, name, tasten, achsen=()):
        self.name, self.tasten, self.achsen = name, tasten, achsen

    def capabilities(self):
        return {EC.EV_KEY: list(self.tasten), EC.EV_ABS: [(a, None) for a in self.achsen]}


class Tablet(unittest.TestCase):
    def test_joypad_bleibt_controller(self):
        self.assertTrue(eingabe.ist_controller(Geraet("8BitDo Ultimate 2C", [EC.BTN_SOUTH, 0x131]), EC))

    def test_tablets_nicht(self):
        for g in (Geraet("Wacom Intuos S Pen", [EC.BTN_TOOL_PEN, EC.BTN_STYLUS], [EC.ABS_X, EC.ABS_Y, EC.ABS_PRESSURE]),
                  Geraet("UGTABLET 10 inch PenTablet Pad", [EC.BTN_0, 0x101, 0x109, EC.BTN_SOUTH]),          # Tastenleiste
                  Geraet("XP-Pen Deco 01 Pen", [EC.BTN_SOUTH], [EC.ABS_X, EC.ABS_Y, EC.ABS_PRESSURE]),
                  Geraet("HUION Tablet_H640P Pad", [EC.BTN_SOUTH])):
            self.assertFalse(eingabe.ist_controller(g, EC), g.name)

    def test_eigene_geraete_nie(self):
        self.assertFalse(eingabe.ist_controller(Geraet("FernsehFranzi Eingabe", [EC.BTN_SOUTH]), EC))


if __name__ == "__main__":
    unittest.main()
