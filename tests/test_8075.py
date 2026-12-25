"""8.0.75: Falsche PINs melden, Fernseher und Heimnetz getrennt sperren, Hash außerhalb des Locks."""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kern, pin  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

PIN = "482913"


class Pin(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8075-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 5, 19, 40))
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.meldungen = []
        self.hub.telegram.melde_eltern = lambda art, text, ausser=None, **_: self.meldungen.append((art, text)) or []

    def test_tv_sperrt_heimnetz_nicht(self):
        for _ in range(5):
            self.assertIsNone(self.hub.eltern_anmelden("000000", quelle="tv")[0])
        self.assertIsNone(self.hub.eltern_anmelden(PIN, quelle="tv")[0])            # TV gesperrt
        self.assertIsNotNone(self.hub.eltern_anmelden(PIN, quelle="lan")[0])        # Handy geht
        self.assertEqual(self.hub.pin_fehler_heute(), {"tv": 5, "lan": 0})

    def test_meldung_ab_drittem_versuch_hoechstens_alle_zehn_minuten(self):
        self.hub.eltern_anmelden("000000")
        self.hub.eltern_anmelden("000000")
        self.assertEqual(self.meldungen, [])
        self.hub.eltern_anmelden("000000")
        self.assertEqual(len(self.meldungen), 1)
        art, text = self.meldungen[0]
        self.assertEqual(art, "pin")
        self.assertIn("Am Fernseher", text)
        self.assertIn("3×", text)
        self.assertIn("19:40", text)
        self.hub.eltern_anmelden("000000")
        self.hub.eltern_anmelden("000000")                                           # jetzt gesperrt, aber < 10 min
        self.assertEqual(len(self.meldungen), 1)
        self.uhr.weiter(11 * 60)
        self.hub.pin_sperren["tv"].zustand["gesperrt_bis"] = 0
        self.hub.eltern_anmelden("000000")                                           # neue Sperre, Pause vorbei
        self.assertEqual(len(self.meldungen), 2)
        self.assertIn("gesperrt", self.meldungen[1][1])

    def test_heimnetz_meldung_nennt_geraet(self):
        for _ in range(3):
            self.hub.eltern_anmelden("000000", quelle="lan", von="192.0.2.7")
        self.assertIn("Eltern-Seite", self.meldungen[0][1])
        self.assertIn("192.0.2.7", self.meldungen[0][1])

    def test_neue_pin_gibt_beide_frei(self):
        for q in ("tv", "lan"):
            for _ in range(5):
                self.hub.eltern_anmelden("000000", quelle=q)
        self.assertTrue(self.hub.pin_festlegen("135790", alt=PIN)[0])
        self.assertIsNotNone(self.hub.eltern_anmelden("135790", quelle="tv")[0])
        self.assertIsNotNone(self.hub.eltern_anmelden("135790", quelle="lan")[0])

    def test_migration_alte_sperre(self):
        pfad = os.path.join(self.ordner, "pin.json")
        with open(pfad) as f:
            d = json.load(f)
        d.pop("sperre_tv"), d.pop("sperre_lan")
        d["sperre"] = {"fehler": 2, "gesperrt_bis": 0}
        with open(pfad, "w") as f:
            json.dump(d, f)
        for _ in range(2):                                                           # zweimal starten: idempotent
            hub = neuer_hub(self.ordner, self.uhr)
            with open(pfad) as f:
                d = json.load(f)
            self.assertNotIn("sperre", d)
            self.assertEqual(d["sperre_tv"]["fehler"], 2)
            self.assertEqual(d["sperre_lan"]["fehler"], 0)
        self.assertIsNotNone(hub.eltern_anmelden(PIN)[0])

    def test_tageszaehler_neuer_tag(self):
        self.hub.eltern_anmelden("000000")
        self.uhr.weiter(24 * 3600)
        self.assertEqual(self.hub.pin_fehler_heute(), {"tv": 0, "lan": 0})
        self.assertIn("pin_fehler_heute", self.hub.eltern_daten())

    def test_hash_blockiert_den_lock_nicht(self):
        echt = pin.pin_stimmt
        laeuft = threading.Event()

        def langsam(p, e):
            laeuft.set()
            time.sleep(0.6)
            return echt(p, e)
        with mock.patch.object(pin, "pin_stimmt", langsam), mock.patch.object(kern.pin_mod, "pin_stimmt", langsam):
            t = threading.Thread(target=self.hub.eltern_anmelden, args=(PIN,))
            t.start()
            laeuft.wait(2)
            beginn = time.monotonic()
            self.hub.status()                                                        # braucht den Lock
            dauer = time.monotonic() - beginn
            t.join()
        self.assertLess(dauer, 0.3)


if __name__ == "__main__":
    unittest.main()
