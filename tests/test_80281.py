"""8.0.281: Band-Songs für die Bass-Bühne (echte Aufnahme + Bass-Linie): Speichern, Paket (ZIP mit song.json), Prüfung,
Ausliefern mit Range, Löschen, Eltern-Routen. Der Ablauf am Fernseher steht in test_bassabenteuer (MitMikro).

Historie: entstanden mit 8.0.281.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import band_songs, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
OGG = b"OggS" + bytes(range(256)) * 40                      # nur der Dateikopf zählt


class Songs(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-band-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))

    def datei(self, inhalt, name="x.bin"):
        pfad = os.path.join(self.ordner, name)
        with open(pfad, "wb") as f:
            f.write(inhalt)
        return pfad

    def test_anlegen_aendern_loeschen(self):
        s = self.hub.band_song_anlegen({"titel": " Weihnachts  Rock ", "linie": "k3", "tempo": "90", "start": "0.257", "einsaetze": "36, 4 20"},
                                       self.datei(OGG))
        self.assertEqual((s["titel"], s["tempo"], s["start"], s["einsaetze"]), ("Weihnachts Rock", 90.0, 0.257, [4, 20, 36]))
        self.assertTrue(s["datei"].endswith(".ogg"))
        tv = self.hub.band_songs()["songs"][0]
        self.assertTrue(tv["url"].startswith("/api/band-song-audio?id=" + s["id"]))
        self.assertEqual(self.hub.band_song_datei(s["id"])[1], "audio/ogg")
        self.hub.band_song_aendern(s["id"], {"start": 1.5, "einsaetze": [8]})
        self.assertEqual(band_songs.lade(self.ordner)[0]["einsaetze"], [8])
        self.assertTrue(self.hub.band_song_loeschen(s["id"]))
        self.assertEqual(self.hub.band_songs()["songs"], [])
        self.assertEqual([n for n in os.listdir(os.path.join(self.ordner, "band-songs")) if n != "songs.json"], [])

    def test_pruefung(self):
        gut = {"titel": "A", "linie": "k3", "tempo": 90, "start": 0, "einsaetze": [4]}
        for falsch in ({"titel": ""}, {"linie": "gibtsnicht"}, {"tempo": 20}, {"tempo": "schnell"}, {"start": 99},
                       {"einsaetze": ""}, {"einsaetze": "a, b"}, {"einsaetze": list(range(20))}):
            with self.assertRaises(ValueError, msg=falsch):
                self.hub.band_song_anlegen({**gut, **falsch}, self.datei(OGG))
        with self.assertRaises(ValueError):
            self.hub.band_song_anlegen(gut, self.datei(b"MZ\x90\x00 kein Ton"))
        self.assertEqual(os.listdir(os.path.join(self.ordner, "band-songs")), [])   # nichts halb Geschriebenes

    def test_einsaetze_auf_viertel_genau(self):
        """8.0.284: KI-Bands spielen Zwischenspiele nicht immer taktgenau - Einsätze dürfen auf Viertel liegen."""
        s = band_songs.pruefe({"titel": "A", "linie": "k1", "tempo": 90, "einsaetze": "29.25 3 16.5 16.6"}, {"k1"})
        self.assertEqual(s["einsaetze"], [3, 16.5, 29.25])
        self.assertIsInstance(s["einsaetze"][0], int)

    def test_spass_feld(self):
        """8.0.284: Spaß-Fassung (ohne Sterne) - als Häkchen, Text oder bool; ändern behält es."""
        gut = {"titel": "A", "linie": "k1", "tempo": 90, "einsaetze": "4"}
        self.assertFalse(band_songs.pruefe(gut, {"k1"})["spass"])
        for an in (True, "1", "true", "ja"):
            self.assertTrue(band_songs.pruefe({**gut, "spass": an}, {"k1"})["spass"], an)
        for aus in (False, "", "0", None):
            self.assertFalse(band_songs.pruefe({**gut, "spass": aus}, {"k1"})["spass"], aus)
        s = self.hub.band_song_anlegen({**gut, "linie": "k3", "spass": "1"}, self.datei(OGG))
        self.assertTrue(self.hub.band_song_aendern(s["id"], {"titel": "B"})["spass"])
        self.assertFalse(self.hub.band_song_aendern(s["id"], {"spass": False})["spass"])

    def test_paket(self):
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w") as z:
            z.writestr("paket/song.json", json.dumps({"titel": "Aus dem Paket", "linie": "k3", "tempo": 90, "start": 0.257, "einsaetze": [4, 20, 36]}))
            z.writestr("paket/aufnahme.ogg", OGG)
        s = self.hub.band_song_anlegen({"titel": "", "linie": "", "tempo": "", "start": "", "einsaetze": ""}, self.datei(puffer.getvalue(), "p.zip"))
        self.assertEqual((s["titel"], s["einsaetze"]), ("Aus dem Paket", [4, 20, 36]))
        with open(os.path.join(self.ordner, "band-songs", s["datei"]), "rb") as f:
            self.assertEqual(f.read(), OGG)
        kaputt = io.BytesIO()
        with zipfile.ZipFile(kaputt, "w") as z:
            z.writestr("aufnahme.ogg", OGG)
        with self.assertRaises(ValueError):
            self.hub.band_song_anlegen({}, self.datei(kaputt.getvalue(), "k.zip"))

    def test_extras_paket_mit_vielen_songs(self):
        """8.0.283: FernsehFranzi-Bandsongs.zip - je Ordner song.json + Aufnahme, alle auf einmal; ein Fehler legt keinen an."""
        def paket(mit_fehler=False):
            puffer = io.BytesIO()
            with zipfile.ZipFile(puffer, "w") as z:
                z.writestr("LIESMICH.txt", "x")
                for k in ("k1-gesang", "k3-band"):
                    z.writestr(k + "/song.json", json.dumps({"titel": k, "linie": k[:2], "tempo": 90, "start": 0.1, "einsaetze": [4]}))
                    z.writestr(k + "/aufnahme.ogg", OGG)
                if mit_fehler:
                    z.writestr("k99-kaputt/song.json", json.dumps({"titel": "x", "linie": "k99", "tempo": 90, "start": 0, "einsaetze": [4]}))
                    z.writestr("k99-kaputt/aufnahme.ogg", OGG)
            return puffer.getvalue()
        with self.assertRaises(ValueError):
            self.hub.band_songs_anlegen({}, self.datei(paket(True), "f.zip"))
        self.assertEqual(self.hub.band_songs()["songs"], [])
        self.assertEqual([n for n in os.listdir(os.path.join(self.ordner, "band-songs")) if n != "songs.json"], [])
        neu = self.hub.band_songs_anlegen({"titel": "", "linie": "", "tempo": "", "start": "", "einsaetze": ""}, self.datei(paket(), "p.zip"))
        self.assertEqual([s["titel"] for s in neu], ["k1-gesang", "k3-band"])
        self.assertEqual(len(self.hub.band_songs()["songs"]), 2)

    def test_eltern_sehen_alle_linien(self):
        d = self.hub.band_songs_eltern()
        k3 = next(x for x in d["linien"] if x["id"] == "k3")
        self.assertEqual((k3["tempo"], k3["takte"]), (90, 12))


class Http(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-band-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"),
                                      os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.token, _ = self.hub.eltern_anmelden(PIN)

    def anfrage(self, pfad, daten=None, kopf=None, eltern=True):
        k = {"Origin": self.url, **(kopf or {})}
        if eltern:
            k["X-FF-Eltern"] = self.token
        return urllib.request.urlopen(urllib.request.Request(self.url + pfad, daten, k))

    def test_hochladen_und_abspielen(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.anfrage("/api/eltern/band-song?titel=X&linie=k3&tempo=90&start=0&einsaetze=4", OGG, eltern=False)
        with self.anfrage("/api/eltern/band-song?titel=X&linie=k3&tempo=90&start=0&einsaetze=4", OGG,
                          {"Content-Type": "application/octet-stream"}) as a:
            song = json.loads(a.read())["song"]
        with self.anfrage("/api/band-song-audio?id=" + song["id"], eltern=False) as a:
            self.assertEqual((a.status, a.headers["Content-Type"], a.headers["Accept-Ranges"]), (200, "audio/ogg", "bytes"))
            self.assertEqual(a.read(), OGG)
        with self.anfrage("/api/band-song-audio?id=" + song["id"], kopf={"Range": "bytes=4-9"}, eltern=False) as a:
            self.assertEqual((a.status, a.headers["Content-Range"], a.read()), (206, "bytes 4-9/%d" % len(OGG), OGG[4:10]))
        with self.anfrage("/api/eltern/band-songs") as a:
            self.assertEqual(json.loads(a.read())["songs"][0]["titel"], "X")
        self.anfrage("/api/eltern/band-song-loeschen", json.dumps({"id": song["id"]}).encode(), {"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError):
            self.anfrage("/api/band-song-audio?id=" + song["id"], eltern=False)



@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternSeite(unittest.TestCase):
    def test_karte_mit_song_und_formular(self):
        ordner = tempfile.mkdtemp(prefix="ff-band-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        pfad = os.path.join(ordner, "a.ogg")
        with open(pfad, "wb") as f:
            f.write(OGG)
        hub.band_song_anlegen({"titel": "Weihnachts-Rock", "linie": "k3", "tempo": 90, "start": 0.257, "einsaetze": "4,20,36"}, pfad)
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url)
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#bass/band_songs")
            s.wait_for_selector(".eh-band-song")
            self.assertIn("Weihnachts-Rock", s.inner_text(".eh-band-song"))
            self.assertIn("Morgen kommt der Weihnachtsmann", s.inner_text("body"))           # Linien-Auswahl
            self.assertEqual(s.locator(".eh-band-song input[type=text]").nth(1).input_value(), "4, 20, 36")
            rechts = s.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-karte *')].map((x) => x.getBoundingClientRect().right))")
            self.assertLessEqual(rechts, 390, "nichts ragt am Handy hinaus")
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "eltern-band-songs.png"), full_page=True)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
