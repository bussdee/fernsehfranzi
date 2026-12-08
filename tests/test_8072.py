"""8.0.72: SD-Karte schonen - Chromium-Cache begrenzen und aufräumen, regelmäßige Abfragen nicht loggen."""
import logging
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "server"))

import kiosk  # noqa: E402
from fernsehfranzi import web  # noqa: E402


def datei(pfad, groesse):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "wb") as f:
        f.write(b"x" * groesse)


class Cache(unittest.TestCase):
    def setUp(self):
        self.profil = tempfile.mkdtemp(prefix="ff-profil-")
        self.addCleanup(shutil.rmtree, self.profil, True)

    def test_schalter_setzt_grenze(self):
        befehl = kiosk.Kiosk(self.profil).chromium_befehl()
        self.assertIn("--disk-cache-size=%d" % kiosk.CACHE_MAX, befehl)

    def test_grosser_cache_wird_geleert_profil_bleibt(self):
        datei(os.path.join(self.profil, "Default", "Cache", "Cache_Data", "f_000001"), 3000)
        datei(os.path.join(self.profil, "Default", "Cookies"), 10)
        datei(os.path.join(self.profil, "Default", "Local Storage", "leveldb", "000003.log"), 10)
        datei(os.path.join(self.profil, "Default", "Code Cache", "js", "a"), 3000)
        self.assertTrue(kiosk.cache_aufraeumen(self.profil, grenze=1000))
        self.assertFalse(os.path.exists(os.path.join(self.profil, "Default", "Cache")))
        for rest in ("Cookies", "Local Storage", "Code Cache"):
            self.assertTrue(os.path.exists(os.path.join(self.profil, "Default", rest)), rest)

    def test_kleiner_cache_bleibt(self):
        datei(os.path.join(self.profil, "Default", "Cache", "Cache_Data", "f_000001"), 100)
        self.assertFalse(kiosk.cache_aufraeumen(self.profil, grenze=1000))
        self.assertTrue(os.path.exists(os.path.join(self.profil, "Default", "Cache")))

    def test_ohne_profil(self):
        self.assertFalse(kiosk.cache_aufraeumen(os.path.join(self.profil, "gibt-es-nicht")))


class Handler(web.Basis):
    def __init__(self, pfad):          # ohne Socket: nur log_message prüfen
        self.path = pfad
        self.client_address = ("127.0.0.1", 0)


class Log(unittest.TestCase):
    def schreibt(self, pfad, code):
        logger = logging.getLogger("fernsehfranzi.web")
        with self.assertLogs(logger, level="INFO") as cm:
            logger.info("Marke")
            Handler(pfad).log_message('"%s" %s %s', "GET %s HTTP/1.1" % pfad, code, "-")
        return len(cm.records) > 1

    def test_abfragen_still(self):
        for pfad in ("/api/franzi", "/api/startseite", "/api/retro", "/api/wetter", "/api/status",
                     "/bilder/franzi/augen-offen.png", "/icons/2b50.png", "/js/start.js"):
            self.assertFalse(self.schreibt(pfad, "200"), pfad)

    def test_fehler_weiter_im_log(self):
        self.assertTrue(self.schreibt("/api/franzi", "500"))
        self.assertTrue(self.schreibt("/bilder/spiele/labyrinth/tuer.jpg", "404"))

    def test_aktionen_im_log(self):
        self.assertTrue(self.schreibt("/api/start", "200"))

    def test_favicon_still(self):
        self.assertFalse(self.schreibt("/favicon.ico", "404"))


if __name__ == "__main__":
    unittest.main()
