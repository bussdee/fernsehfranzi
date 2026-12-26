"""9.0.12: Wächter-Baustein, dauerhaftes Protokoll und Flugschreiber."""
import configparser
import os
import shutil
import sys
import tempfile
import types
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import flugschreiber  # noqa: E402


class Stillstand(unittest.TestCase):
    def test_vorlagen_und_installation(self):
        lies = lambda *p: open(os.path.join(REPO, *p), encoding="utf-8").read()
        for name, abschnitt, feld in (("waechter", "Manager", "RuntimeWatchdogSec"), ("journal", "Journal", "Storage")):
            c = configparser.ConfigParser()
            c.optionxform = str
            c.read_string(lies("system", "systemd", "50-fernsehfranzi-%s.conf" % name))
            self.assertIn(feld, c[abschnitt])
            self.assertIn("50-fernsehfranzi-%s.conf" % name, lies("install", "install.sh"))
        self.assertIn('"$WAECHTER" "$JOURNAL"; do', lies("install", "install.sh"), "vorher gesichert")
        for ziel in ("system.conf.d", "journald.conf.d"):
            self.assertEqual(lies("install", "rollback.sh").count("/etc/systemd/%s/50-fernsehfranzi.conf" % ziel), 2)

    def test_flugschreiber(self):
        o = tempfile.mkdtemp(prefix="ff-9012-")
        self.addCleanup(shutil.rmtree, o, True)
        os.makedirs(os.path.join(o, "logs"))
        hub = types.SimpleNamespace(uhr=lambda: datetime(2026, 12, 26, 15, 33, 47), aktuell={"id": "spiel-lernen"}, nachtmikro=None, version="x")
        f = flugschreiber.Flugschreiber(hub, o, strom=lambda: "0x0")
        z = f.zeile()
        self.assertTrue(z.startswith("2026-12-26 15:33:47 strom=0x0 "))
        self.assertIn("app=spiel-lernen", z)
        leer = flugschreiber.Flugschreiber(hub, o, proc=o, sys_=o, strom=lambda: "-")
        self.assertIn("frei=0", leer.zeile())
        with mock.patch.object(flugschreiber, "GROESSE_MAX", 10):
            f.schreiben(z)
            f.schreiben("neu")
        self.assertEqual(open(f.pfad).read(), "neu\n")
        self.assertTrue(os.path.exists(f.pfad + ".1"))


if __name__ == "__main__":
    unittest.main()
