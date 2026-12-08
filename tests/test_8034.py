"""8.0.34: Kiosk-Programme im Vollbild - labwc-Fensterregel nur für das laufende Programm."""
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "kiosk"))

import kiosk  # noqa: E402

with open(os.path.join(REPO, "system", "labwc", "rc.xml"), encoding="utf-8") as _f:
    RC = _f.read()


def kiosk_lesen(datei):
    with open(datei, encoding="utf-8") as f:
        return f.read()


class TestKennungen(unittest.TestCase):
    def test_namen(self):
        self.assertEqual(kiosk.programm_kennungen("/usr/bin/supertuxkart --fullscreen"), ["supertuxkart"])
        self.assertEqual(kiosk.programm_kennungen("env LANG=de_DE.UTF-8 gcompris-qt"), ["gcompris-qt"])
        self.assertEqual(kiosk.programm_kennungen("flatpak run --branch=stable org.kde.gcompris"), ["org.kde.gcompris"])
        self.assertEqual(kiosk.programm_kennungen("chromium-browser"), ["chromium-browser", "chromium"])
        self.assertEqual(kiosk.programm_kennungen(""), [])
        self.assertEqual(kiosk.programm_kennungen('"kaputt'), [])


class TestRegel(unittest.TestCase):
    def test_hin_und_zurueck(self):
        mit = kiosk.rc_mit_regeln(RC, ["tuxpaint"])
        baum = ET.fromstring(mit)
        regel = baum.find("{http://openbox.org/3.4/rc}windowRules/{http://openbox.org/3.4/rc}windowRule")
        self.assertEqual(regel.get("identifier"), "tuxpaint")
        self.assertEqual(regel.get("serverDecoration"), "no")
        self.assertEqual(kiosk.rc_mit_regeln(mit, ["tuxpaint"]).count("windowRule "), 1)   # idempotent
        self.assertEqual(kiosk.rc_mit_regeln(mit, []), RC)
        self.assertEqual(kiosk.rc_mit_regeln(RC, []), RC)
        self.assertIn("<keybind", kiosk.rc_mit_regeln(mit, []))

    def test_kiosk_setzt_und_raeumt(self):
        with tempfile.TemporaryDirectory() as ordner:
            datei = os.path.join(ordner, "rc.xml")
            with open(datei, "w", encoding="utf-8") as f:
                f.write(RC)
            k = kiosk.Kiosk.__new__(kiosk.Kiosk)
            k.regel_aktiv = True
            with mock.patch.object(kiosk, "LABWC_RC", datei), mock.patch.dict(os.environ, {"LABWC_PID": "4242"}), \
                    mock.patch.object(kiosk.os, "kill") as kill:
                k.fensterregel([])
                kill.assert_not_called()             # nichts zu tun -> kein Neuladen
                k.fensterregel(["tuxpaint"])
                kill.assert_called_once()
                self.assertIn('identifier="tuxpaint"', kiosk_lesen(datei))
                k.fensterregel([])
                self.assertEqual(kiosk_lesen(datei), RC)
                self.assertFalse(k.regel_aktiv)
                k.fensterregel([])
                self.assertEqual(kill.call_count, 2)

    def test_fehler_wird_geloggt(self):
        k = kiosk.Kiosk.__new__(kiosk.Kiosk)
        k.regel_aktiv = False
        with mock.patch.object(kiosk, "LABWC_RC", "/gibt/es/nicht/rc.xml"), self.assertLogs("kiosk", "WARNING"):
            k.fensterregel(["tuxpaint"])


if __name__ == "__main__":
    unittest.main()

if __name__ == "__main__":
    unittest.main()
