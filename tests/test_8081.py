"""8.0.81: Bild in 720p ausgeben (Pi 3 zeichnet 2,25-mal weniger Pixel), Schalter unter Erweiterte Einstellungen."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import kiosk  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

RANDR = """HDMI-A-1 "Samsung Electric Company SAMSUNG 0x00000001 (HDMI-A-1)"
  Physical size: 700x390 mm
  Enabled: yes
  Modes:
    720x400 px, 70.082001 Hz
    1280x720 px, 50.000000 Hz
    1280x720 px, 60.000000 Hz
    1920x1080 px, 30.000000 Hz
    1920x1080 px, 60.000000 Hz (preferred, current)
  Position: 0,0
"""


class Lauf:
    def __init__(self, ausgabe):
        self.ausgabe, self.befehle = ausgabe, []

    def __call__(self, befehl, **_):
        self.befehle.append(befehl)
        return subprocess.CompletedProcess(befehl, 0, self.ausgabe if befehl == ["wlr-randr"] else "", "")


class Aufloesung(unittest.TestCase):
    def setUp(self):
        self.daten = tempfile.mkdtemp(prefix="ff-8081-")
        self.addCleanup(shutil.rmtree, self.daten, True)
        self.k = kiosk.Kiosk(self.daten)

    def schreibe(self, chromium):
        with open(os.path.join(self.daten, "einstellungen.json"), "w") as f:
            json.dump({"chromium": chromium}, f)

    def test_lesen(self):
        ausgang, aktuell, modi = kiosk.randr_lesen(RANDR)
        self.assertEqual((ausgang, aktuell), ("HDMI-A-1", "1920x1080"))
        self.assertIn("1280x720", modi)

    def test_vorgabe_720p(self):
        lauf = Lauf(RANDR)
        self.assertTrue(self.k.bildschirm_einstellen(lauf))
        self.assertEqual(lauf.befehle[-1], ["wlr-randr", "--output", "HDMI-A-1", "--mode", "1280x720@60"])

    def test_schon_richtig_nichts_tun(self):
        lauf = Lauf(RANDR.replace("60.000000 Hz (preferred, current)", "60.000000 Hz (preferred)")
                    .replace("1280x720 px, 60.000000 Hz", "1280x720 px, 60.000000 Hz (current)"))
        self.assertFalse(self.k.bildschirm_einstellen(lauf))
        self.assertEqual(len(lauf.befehle), 1)

    def test_1080p_gewaehlt(self):
        self.schreibe({"aufloesung": "1080p"})
        self.assertFalse(self.k.bildschirm_einstellen(Lauf(RANDR)))                 # ist schon 1080p
        lauf = Lauf(RANDR.replace("60.000000 Hz (preferred, current)", "60.000000 Hz (preferred)")
                    .replace("1280x720 px, 60.000000 Hz", "1280x720 px, 60.000000 Hz (current)"))
        self.assertTrue(self.k.bildschirm_einstellen(lauf))
        self.assertEqual(lauf.befehle[-1], ["wlr-randr", "--output", "HDMI-A-1", "--preferred"])

    def test_fernseher_ohne_720p(self):
        lauf = Lauf(RANDR.replace("1280x720", "1024x768"))
        self.assertFalse(self.k.bildschirm_einstellen(lauf))
        self.assertEqual(len(lauf.befehle), 1)

    def test_ohne_wlr_randr(self):
        def kaputt(befehl, **_):
            raise FileNotFoundError("wlr-randr")
        self.assertFalse(self.k.bildschirm_einstellen(kaputt))


class Einstellung(unittest.TestCase):
    def test_pruefung(self):
        ordner = tempfile.mkdtemp(prefix="ff-8081s-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 5, 15)))
        hub.einstellungen_aendern({"chromium": {"barrierefreiheit_aus": True, "aufloesung": "1080p"}})
        self.assertEqual(hub.auftraege[-1]["art"], "neu_starten")
        with self.assertRaises(ValueError):
            hub.einstellungen_aendern({"chromium": {"aufloesung": "4k"}})


if __name__ == "__main__":
    unittest.main()
