"""8.0.140: Robustheit an den Geräte-Grenzen - CEC-Format-Selbsttest (eingabe) und Seitenwahl im Kiosk (Erweiterungen)."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "eingabe"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))

import eingabe  # noqa: E402
import kiosk  # noqa: E402


class CecErkennung(unittest.TestCase):
    def test_bekanntes_format(self):
        self.assertEqual(eingabe.cec_zeile("TRAFFIC: [  12]\t>> 04:44:01"), ("druck", 1, False))
        self.assertEqual(eingabe.cec_zeile("TRAFFIC: [  12]\t>> 04:45"), ("los", None, False))
        self.assertEqual(eingabe.cec_zeile("power status: standby"), ("strom", "standby", False))

    def test_unbekannte_zeile(self):
        self.assertEqual(eingabe.cec_zeile("DEBUG: [ 1]\t<< 40:04"), (None, None, False))
        self.assertEqual(eingabe.cec_zeile("irgendwas 12:34"), (None, None, False))

    def test_geaendertes_format_wird_weit_erkannt(self):
        self.assertEqual(eingabe.cec_zeile("TRAFFIC: [ 9] >> 0f:04:44:2b"), ("druck", 0x2B, True))
        self.assertEqual(eingabe.cec_zeile("TRAFFIC: [ 9] >> [04:44:03]"), ("druck", 3, True))
        self.assertEqual(eingabe.cec_zeile("TRAFFIC: [ 9] >> |14:45|"), ("los", None, True))

    def test_selbsttest_gruen(self):
        self.assertEqual(eingabe.cec_selbsttest(), [])

    def test_selbsttest_meldet_kaputtes_muster(self):
        alt = eingabe.DRUCK, eingabe.WEIT_DRUCK
        try:
            eingabe.DRUCK = eingabe.WEIT_DRUCK = eingabe.re.compile(r"NIE")
            fehler = eingabe.cec_selbsttest()
        finally:
            eingabe.DRUCK, eingabe.WEIT_DRUCK = alt
        self.assertEqual(len(fehler), 1)
        self.assertIn("04:44:01", fehler[0])


class SeitenWahl(unittest.TestCase):
    def test_erweiterung_wird_uebergangen(self):
        ziele = [{"type": "page", "url": "chrome-extension://abc/hinweis.html", "targetId": "e"},
                 {"type": "page", "url": "about:blank", "targetId": "b"}]
        self.assertEqual(kiosk.Kiosk.waehle_seite(ziele)["targetId"], "b")

    def test_eigene_seite_bevorzugt(self):
        ziele = [{"type": "page", "url": "about:blank", "targetId": "b"},
                 {"type": "background_page", "url": kiosk.SERVER + "/x", "targetId": "h"},
                 {"type": "page", "url": "devtools://devtools/x", "targetId": "d"},
                 {"type": "page", "url": kiosk.SERVER + "/", "targetId": "k"}]
        self.assertEqual(kiosk.Kiosk.waehle_seite(ziele)["targetId"], "k")

    def test_keine_seite(self):
        self.assertIsNone(kiosk.Kiosk.waehle_seite([{"type": "service_worker", "url": "x"}]))


if __name__ == "__main__":
    unittest.main()
