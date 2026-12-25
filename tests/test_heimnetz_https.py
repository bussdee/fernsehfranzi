"""HTTPS im Heimnetz: Zertifikat, Einstellung, Adressen, TLS-Server; Handy-Mikro bei der Lautstärke-Rakete.

Historie: entstanden mit 8.0.141 (Code-Analyse Dezember 2026, Block 2).
"""
import datetime
import http.client
import json
import os
import shutil
import ssl
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import raum as raum_mod, tls, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402

OPENSSL = shutil.which("openssl")


@unittest.skipUnless(OPENSSL, "openssl fehlt")
class Zertifikat(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-tls-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_anlegen_rechte_info(self):
        self.assertEqual(tls.info(self.ordner), {})
        zert, schl = tls.sicherstellen(self.ordner, "192.0.2.5")
        self.assertEqual(os.stat(schl).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(os.path.dirname(schl)).st_mode & 0o777, 0o700)
        i = tls.info(self.ordner)
        self.assertRegex(i["fingerabdruck"], r"^([0-9A-F]{2}:){31}[0-9A-F]{2}$")
        bis = datetime.date.fromisoformat(i["bis"])
        self.assertGreater(bis, datetime.date.today() + datetime.timedelta(days=800))

    def test_bleibt_bis_kurz_vor_ablauf(self):
        tls.sicherstellen(self.ordner)
        alt = tls.info(self.ordner)["fingerabdruck"]
        tls.sicherstellen(self.ordner)
        self.assertEqual(tls.info(self.ordner)["fingerabdruck"], alt)
        spaeter = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=tls.GUELTIG_TAGE - 5)
        tls.sicherstellen(self.ordner, jetzt=spaeter)
        self.assertNotEqual(tls.info(self.ordner)["fingerabdruck"], alt)


class Einstellung(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-tls-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))

    def test_standard_aus_und_http(self):
        self.assertFalse(self.hub.heimnetz_tls())
        self.assertIsNone(self.hub.tls_kontext())
        self.assertEqual(self.hub.tls_info(), {"an": False})
        self.assertTrue(self.hub.raum_adresse().startswith("http://"))

    def test_pruefung(self):
        for falsch in ({"aktiv": True, "tls": "ja"}, {"aktiv": True, "geheim": 1}):
            with self.assertRaises(ValueError):
                self.hub.einstellungen_aendern({"eltern_lan": falsch})

    @unittest.skipUnless(OPENSSL, "openssl fehlt")
    def test_an_https_adressen(self):
        self.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        self.assertTrue(all(a.startswith("https://") for a in self.hub.lan_adressen()))
        self.assertTrue(self.hub.raum_adresse().startswith("https://"))
        self.assertIsInstance(self.hub.tls_kontext(), ssl.SSLContext)
        self.assertTrue(self.hub.tls_info()["an"])
        self.assertIn("fingerabdruck", self.hub.tls_info())


@unittest.skipUnless(OPENSSL, "openssl fehlt")
class TlsServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-tls-")
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.pin_festlegen("482913", erster_start_am_tv=True)
        cls.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        cls.server = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"),
                                     ("127.0.0.1", 0), tls=cls.hub.tls_kontext())
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def verbindung(self):
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(tls.ca_pfade(self.ordner)[0])          # 8.0.280: Vertrauen über die CA des Geräts
        ctx.check_hostname = False
        return http.client.HTTPSConnection("127.0.0.1", self.port, timeout=10, context=ctx)

    def test_https_geht_mit_eigenem_zertifikat(self):
        c = self.verbindung()
        c.request("GET", "/", headers={"Host": "127.0.0.1:%d" % self.port})
        self.assertEqual(c.getresponse().status, 200)
        c.close()

    def test_https_ursprung_beim_post(self):
        for origin, fremd in (("https://127.0.0.1:%d" % self.port, False), ("http://127.0.0.1:%d" % self.port, True)):
            c = self.verbindung()
            c.request("POST", "/api/eltern/anmelden", body=json.dumps({"pin": "000000"}),
                      headers={"Host": "127.0.0.1:%d" % self.port, "Origin": origin, "Content-Type": "application/json"})
            antwort = json.loads(c.getresponse().read() or b"{}")
            c.close()
            self.assertEqual(antwort.get("fehler") == "Nicht erlaubt.", fremd, antwort)

    def test_klartext_stoert_nicht(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request("GET", "/")
            c.getresponse()
        except (OSError, http.client.HTTPException):
            pass
        c.close()
        self.test_https_geht_mit_eigenem_zertifikat()


class PiCheckAblauf(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
        import pi_check
        self.pc = pi_check

    def test_ohne_zertifikat_still(self):
        self.assertEqual(self.pc.tls_punkte({}), [])

    def test_warnung_vor_ablauf(self):
        jetzt = datetime.datetime(2027, 1, 1)
        self.assertEqual(self.pc.tls_punkte({"tls_bis": "Jan 20 12:00:00 2027 GMT"}, jetzt)[0][0], "warn")
        self.assertEqual(self.pc.tls_punkte({"tls_bis": "Jun 20 12:00:00 2028 GMT"}, jetzt)[0][0], "ok")
        self.assertEqual(self.pc.tls_punkte({"tls_bis": "kaputt"}, jetzt)[0][0], "warn")


class HandyMikro(unittest.TestCase):
    def raum(self, handy_mikro):
        r = raum_mod.Raum(handy_mikro=handy_mikro, monoton=lambda: self.t)
        self.t = 0.0
        sid = r.beitreten("Mia")[0]
        r.starte("rakete")
        spiel = r.spiel
        while spiel.dran != sid:
            spiel.naechster()
        return r, spiel, sid

    def test_ohne_https_misst_der_fernseher(self):
        self.t = 0.0
        r, spiel, sid = self.raum(False)
        self.assertEqual(spiel.fuer_spieler(sid)["ansicht"], "warten")
        spiel.aktion(sid, {"art": "mikro_an"})
        self.assertFalse(spiel.mit_handy)

    def test_mit_https_misst_das_handy(self):
        self.t = 0.0
        r, spiel, sid = self.raum(True)
        self.assertEqual(spiel.fuer_spieler(sid)["ansicht"], "mikro")
        spiel.aktion(sid, {"art": "mikro_an"})
        self.assertTrue(spiel.fuer_tv()["handy_mikro"])
        spiel.wechsel("messen")
        spiel.tv_aktion({"art": "ergebnis", "hoehe": 999})          # der Fernseher zählt jetzt nicht
        self.assertEqual(spiel.phase, "messen")
        spiel.aktion(sid, {"art": "ergebnis", "hoehe": 420})
        self.assertEqual(spiel.phase, "daumen")
        self.assertEqual(spiel.ergebnis["hoehe"], 420)

    def test_fernseher_spieler_bekommt_keine_handy_ansicht(self):
        self.t = 0.0
        r, spiel, sid = self.raum(True)
        while spiel.dran != "tv":
            spiel.naechster()
        self.assertEqual(spiel.fuer_spieler("tv")["ansicht"], "warten")
        spiel.aktion("tv", {"art": "mikro_an"})
        self.assertFalse(spiel.mit_handy)

    def test_andere_handys_duerfen_nicht_melden(self):
        self.t = 0.0
        r, spiel, sid = self.raum(True)
        b = r.beitreten("Ben")[0]
        spiel.aktion(sid, {"art": "mikro_an"})
        spiel.wechsel("messen")
        spiel.aktion(b, {"art": "ergebnis", "hoehe": 1000})
        self.assertEqual(spiel.phase, "messen")


if __name__ == "__main__":
    unittest.main()
