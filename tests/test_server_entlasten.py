"""Server entlasten: Sperre nur für den Zustand, Routen einmal gebaut, Upload-Helfer, Einstellungs-Tabelle, ETag/304.

Historie: entstanden mit 8.0.142 (Code-Analyse Dezember 2026, Block 3).
"""
import http.client
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kern, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402


class Basis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-entl-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))


class SperreNurFuerZustand(Basis):
    def test_dateiarbeit_ohne_sperre(self):
        frei = []

        def versuch(ergebnis):
            bekommen = self.hub.lock.acquire(timeout=1)
            ergebnis.append(bekommen)
            if bekommen:
                self.hub.lock.release()

        def album():
            ergebnis = []
            t = threading.Thread(target=versuch, args=(ergebnis,))
            t.start()
            t.join()
            frei.append(ergebnis[0])
            return []
        self.hub.album_liste = album
        d = self.hub.eltern_daten()
        self.assertEqual(frei, [True])                 # ein anderer Faden kam an die Sperre, während das Album lief
        for schluessel in ("speicher", "album", "klaenge", "hintergruende", "bildplaetze", "woche", "domains", "adressen",
                           "tls", "heute", "einstellungen", "wecker"):
            self.assertIn(schluessel, d)


class RoutenEinmal(Basis):
    def klasse(self, handler):
        return type(handler.__name__, (handler,), {"hub": self.hub, "web_ordner": "", "zeichnungen": ""})

    def test_einmal_je_klasse(self):
        k = self.klasse(web.KioskHandler)
        t = k.routen_tabelle()
        self.assertIs(k.routen_tabelle(), t)
        self.assertGreater(len(t), 150)
        self.assertIn(("GET", "/api/eltern/daten"), t)                  # Eltern-Routen sind dabei
        lan = self.klasse(web.LanHandler).routen_tabelle()
        self.assertIn(("GET", "/api/eltern/daten"), lan)
        self.assertNotIn(("GET", "/api/status"), lan)                    # die Kiosk-API nie im Heimnetz
        raum = self.klasse(web.RaumHandler).routen_tabelle()
        self.assertEqual({p for _, p in raum}, {"/api/raum/beitreten", "/api/raum/zustand", "/api/raum/aktion",
                                               "/api/raum/neigung",         # 8.0.148: Lenkwerte der Handys
                                               "/api/raum/sensor",          # 9.1.2: kann das Handy neigen?
                                               "/api/musik/abholen"})      # v9: Musik mit Code vom Fernseher aufs Handy holen

    def test_doppelte_route_faellt_auf(self):
        alt = web.Basis.eltern_routen

        def mit_doppel(h):
            r = alt(h)
            r[("GET", "/api/status")] = lambda s, q: None
            return r
        web.Basis.eltern_routen = staticmethod(mit_doppel)
        try:
            with self.assertRaisesRegex(RuntimeError, "Doppelte Routen"):
                self.klasse(web.KioskHandler).routen_tabelle()
        finally:
            web.Basis.eltern_routen = staticmethod(alt)


class UploadHelfer(unittest.TestCase):
    def handler(self, koerper, laenge=None):
        h = web.Basis.__new__(web.Basis)
        h.headers = {"Content-Length": str(len(koerper) if laenge is None else laenge)}
        h.rfile = io.BytesIO(koerper)
        return h

    def test_data_url(self):
        d, roh = self.handler(b'{"daten": "data:image/png;base64,aGFsbG8=", "x": 1}').lies_data_url(100)
        self.assertEqual((roh, d["x"]), (b"hallo", 1))

    def test_kaputt_und_zu_gross(self):
        with self.assertRaisesRegex(ValueError, "nicht vollständig"):
            self.handler(b'{"daten": "data:image/png;base64,%%%"}').lies_data_url(100)
        with self.assertRaisesRegex(ValueError, "Farbkarte"):
            self.handler(b'{"daten": "!!"}').lies_data_url(100, fehler="Die Farbkarte kam nicht vollständig an.")
        with self.assertRaises(web.Antwort) as f:
            self.handler(b"{}", laenge=10_000_000).lies_data_url(1000)
        self.assertEqual(f.exception.code, 413)

    def test_optional(self):
        self.assertEqual(self.handler(b'{"name": "a"}').lies_data_url(100, pflicht=False), ({"name": "a"}, None))

    def test_roher_koerper(self):
        self.assertEqual(self.handler(b"abc").lies_roh(10, "zu groß"), b"abc")
        for koerper, laenge in ((b"", 0), (b"x" * 20, 20)):
            with self.assertRaises(web.Antwort) as f:
                self.handler(koerper, laenge).lies_roh(10, "zu groß")
            self.assertEqual((f.exception.code, f.exception.daten["fehler"]), (413, "zu groß"))


class EinstellungsTabelle(Basis):
    def test_jede_gruppe_lehnt_unbekannt_ab(self):
        for feld in kern.EINFACHE_EINSTELLUNGEN:
            with self.assertRaises(ValueError, msg=feld):
                self.hub.einstellungen_aendern({feld: {"gibtsnicht": True}})

    def test_typen_und_auswahl(self):
        for feld, falsch in (("browser", {"aktiv": "ja"}), ("erst_dann", {"lernen_min": True}),
                             ("bildschirm", {"schoner_min": 7}), ("speicher", {"limit_mb": 5}),
                             ("chromium", {"aufloesung": "4k"}), ("handyspiele", {"port": 80}),
                             ("fotoalbum", {"auswahl": "x"})):
            with self.assertRaises(ValueError, msg=feld):
                self.hub.einstellungen_aendern({feld: falsch})

    def test_gueltiges_geht(self):
        self.hub.einstellungen_aendern({"browser": {"aktiv": True}, "speicher": {"limit_mb": 300},
                                        "bildschirm": {"schoner_min": kern.Hub.SCHONER_WAHL[0]},
                                        "chromium": {"aufloesung": "1080p"}, "handyspiele": {"aktiv": True, "port": 8767}})
        self.assertEqual(self.hub.einstellungen["speicher"], {"limit_mb": 300})


class NichtGeaendert(Basis):
    def setUp(self):
        super().setUp()
        self.server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"),
                                      ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def hole(self, pfad, kopf=None):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        c.request("GET", pfad, headers=kopf or {})
        a = c.getresponse()
        inhalt = a.read()
        c.close()
        return a.status, dict(a.getheaders()), inhalt

    def test_etag_und_304(self):
        code, kopf, inhalt = self.hole("/js/gemeinsam.js")
        self.assertEqual(code, 200)
        self.assertTrue(inhalt)
        self.assertIn("ETag", kopf)
        self.assertIn("Last-Modified", kopf)
        code, kopf2, inhalt = self.hole("/js/gemeinsam.js", {"If-None-Match": kopf["ETag"]})
        self.assertEqual((code, inhalt, kopf2["ETag"]), (304, b"", kopf["ETag"]))
        self.assertEqual(self.hole("/js/gemeinsam.js", {"If-Modified-Since": kopf["Last-Modified"]})[0], 304)
        self.assertEqual(self.hole("/js/gemeinsam.js", {"If-None-Match": '"anders"'})[0], 200)

    def test_startseite_mit_token(self):
        code, kopf, inhalt = self.hole("/")
        self.assertEqual(code, 200)
        self.assertNotIn("Last-Modified", kopf)                        # Token kann sich bei gleicher Datei ändern
        self.assertIn(self.hub.token.encode(), inhalt)
        self.assertEqual(self.hole("/", {"If-None-Match": kopf["ETag"]})[0], 304)
        self.hub.token = "neu-nach-neustart"
        self.assertEqual(self.hole("/", {"If-None-Match": kopf["ETag"]})[0], 200)


if __name__ == "__main__":
    unittest.main()
