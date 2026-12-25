"""Sicherheit im Heimnetz: Raum-Beitritt mit Bremse, PIN-Sperre je Gerät mit Notbremse.

Historie: entstanden mit 8.0.140 (Code-Analyse Dezember 2026, Block 1).
"""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import raum as raum_mod  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402

PIN = "482913"


class RaumBeitritt(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-sicher-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.einstellungen_aendern({"handyspiele": {"aktiv": True}})
        self.hub.raum_oeffnen()

    def test_code_hat_sechs_zeichen(self):
        self.assertEqual(len(self.hub.raum.code), 6)
        self.assertEqual(raum_mod.CODE_LAENGE, 6)

    def test_bremse_je_absender(self):
        for _ in range(self.hub.RAUM_VERSUCHE):
            with self.assertRaisesRegex(ValueError, "gibt es nicht"):
                self.hub.raum_beitreten("FALSCH", "x", "", False, absender="192.0.2.9")
        with self.assertRaisesRegex(ValueError, "Zu viele"):                     # auch der richtige Code wartet jetzt
            self.hub.raum_beitreten(self.hub.raum.code, "x", "", False, absender="192.0.2.9")
        r = self.hub.raum_beitreten(self.hub.raum.code.lower(), "Mia", "", False, absender="192.0.2.10")   # anderes Handy geht
        self.assertIn("geheim", r)

    def test_bremse_loest_nach_einer_minute(self):
        jetzt = [1000.0]
        self.hub.monoton = lambda: jetzt[0]
        for _ in range(self.hub.RAUM_VERSUCHE):
            with self.assertRaises(ValueError):
                self.hub.raum_beitreten("FALSCH", "x", "", False, absender="a")
        jetzt[0] += self.hub.RAUM_VERSUCHE_FENSTER + 1
        self.assertIn("geheim", self.hub.raum_beitreten(self.hub.raum.token, "x", "", False, absender="a"))


class PinJeGeraet(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-sicher-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 8, 19, 0)))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: []

    def test_ein_handy_sperrt_nicht_alle(self):
        for _ in range(6):
            self.assertIsNone(self.hub.eltern_anmelden("000000", quelle="lan", von="192.0.2.7")[0])
        self.assertIsNone(self.hub.eltern_anmelden(PIN, quelle="lan", von="192.0.2.7")[0])        # dieses Handy wartet
        self.assertIsNotNone(self.hub.eltern_anmelden(PIN, quelle="lan", von="192.0.2.8")[0])     # das andere nicht
        self.assertIn("192.0.2.7", self.hub.pin_daten["sperre_lan_geraete"])

    def test_notbremse_bei_vielen_geraeten(self):
        for i in range(self.hub.LAN_NOTBREMSE):
            self.hub.eltern_anmelden("000000", quelle="lan", von="198.51.100.%d" % i)
        _, meldung = self.hub.eltern_anmelden(PIN, quelle="lan", von="203.0.113.9")
        self.assertIn("Zu viele Versuche", meldung)
        self.assertIsNotNone(self.hub.eltern_anmelden(PIN, quelle="tv")[0])                      # Fernseher bleibt frei

    def test_neue_pin_gibt_geraete_frei(self):
        for _ in range(6):
            self.hub.eltern_anmelden("000000", quelle="lan", von="192.0.2.7")
        self.assertTrue(self.hub.pin_festlegen("135790", alt=PIN)[0])
        self.assertIsNotNone(self.hub.eltern_anmelden("135790", quelle="lan", von="192.0.2.7")[0])

    def test_hoechstens_fuenfzig_geraete(self):
        for i in range(60):
            self.hub._pin_sperre("lan", "192.0.2.%d" % i)
        self.assertLessEqual(len(self.hub.pin_daten["sperre_lan_geraete"]), 50)


if __name__ == "__main__":
    unittest.main()
