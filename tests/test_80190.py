"""8.0.190: Eltern-Sitzung ab Werk 60 min, einstellbar; Deploy startet den Pi selbst neu."""
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

PIN = "482913"


class Sitzung(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)
        self.uhr = Uhr(MITTWOCH)
        self.hub = neuer_hub(self.ordner.name, self.uhr)
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)

    def anmelden(self):
        token, fehler = self.hub.eltern_anmelden(PIN)
        self.assertTrue(token, fehler)
        return token

    def test_ab_werk_eine_stunde(self):
        t = self.anmelden()
        self.uhr.mono += 50 * 60
        self.assertTrue(self.hub.sitzung_gueltig(t))          # früher nach 15 min weg
        self.uhr.mono += 61 * 60
        self.assertFalse(self.hub.sitzung_gueltig(t))

    def test_einstellbar(self):
        self.hub.einstellungen_aendern({"eltern_ansicht": {"sitzung_min": 240}})
        t = self.anmelden()
        self.uhr.mono += 200 * 60
        self.assertTrue(self.hub.sitzung_gueltig(t))
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"eltern_ansicht": {"sitzung_min": 45}})


class Deploy(unittest.TestCase):
    def test_neustart_im_deploy(self):
        s = open(os.path.join(REPO, "werkzeuge", "deploy_v3.sh"), encoding="utf-8").read()
        los = s.split("  los)")[1].split("  zurueck)")[0]
        self.assertLess(los.index("BESTÄTIGUNG 2/2"), los.index('als_root "systemctl reboot"'))   # erst nach beiden „ja“
        self.assertIn("make v3-pruefen", los.split('als_root "systemctl reboot"')[1])
        self.assertLess(los.index('if [ "$INSTALL_OK" != 1 ]'), los.index("systemctl reboot"))     # nur wenn grün


if __name__ == "__main__":
    unittest.main()
