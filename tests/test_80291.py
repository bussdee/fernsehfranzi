"""8.0.291: Karaoke mit den Band-Songs - Liedtext je Strophe, Zeitmarken aus Tempo/Takt 0/Einsätzen, Karaoke-Kachel auch
ohne Klassenkiste, die gesungene Zeile leuchtet mit.

Historie: entstanden mit 8.0.291.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
from fernsehfranzi import band_songs, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TEXT = "Alle meine Entchen\nschwimmen auf dem See\n\nKöpfchen in das Wasser\nSchwänzchen in die Höh"


class Marken(unittest.TestCase):
    def test_strophen_je_einsatz(self):
        song = {"tempo": 60, "start": 1.0, "einsaetze": [1, 3, 5], "text": TEXT}
        text, marken = band_songs.karaoke_marken(song, 2)            # Linie 2 Takte = 8 s bei 60/min
        self.assertEqual(text.split("\n\n")[2], "Köpfchen in das Wasser\nSchwänzchen in die Höh")   # letzte Strophe wiederholt
        self.assertEqual(marken, [5.0, 9.0, 13.0, 17.0, 21.0, 25.0])
        self.assertEqual(band_songs.karaoke_marken({"tempo": 90, "einsaetze": [1], "text": ""}, 4), ("", None))

    def test_text_bereinigt(self):
        s = band_songs.pruefe({"titel": "A", "linie": "k1", "tempo": 90, "einsaetze": "4", "text": "  a \r\n\r\n\r\n\r\nb  \n"}, {"k1"})
        self.assertEqual(s["text"], "a\n\nb")
        self.assertLessEqual(len(band_songs.pruefe({"titel": "A", "linie": "k1", "tempo": 90, "einsaetze": "4", "text": "x" * 9000}, {"k1"})["text"]),
                             band_songs.TEXT_MAX)

    def test_werkzeug_strophen(self):
        try:
            import band_song_yue as b
        except ImportError:
            self.skipTest("Werkzeug braucht numpy/scipy (nur am Entwicklungsrechner)")
        lyrics = "[Intro - Spoken]\nAlle meine Entchen\n\n[Verse]\nA\nB\n\n[Instrumental Solo]\n\n[Chorus]\n...C\n\"D\""
        self.assertEqual(b.strophen_aus_lyrics(lyrics), ["A\nB", "C\nD"])


class ImHub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80291-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 22, 16)))
        self.ogg = os.path.join(self.ordner, "a.ogg")
        with open(self.ogg, "wb") as f:
            f.write(b"OggS" + bytes(500))

    def test_kachel_und_liste_ohne_klassenkiste(self):
        self.assertFalse(self.hub._band_karaoke_da())
        self.hub.band_song_anlegen({"titel": "Ohne Text", "linie": "k1", "tempo": 90, "einsaetze": "4"}, self.ogg)
        self.assertFalse(self.hub._band_karaoke_da())
        s = self.hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 90, "start": 2, "einsaetze": "4, 18", "text": TEXT}, self.ogg)
        self.assertTrue(self.hub._band_karaoke_da())
        self.assertTrue(any(k["id"] == "spiel-karaoke" for k in self.hub.kacheln()))
        l = self.hub.band_karaoke()
        self.assertEqual([x["titel"] for x in l], ["Entchen"])
        self.assertEqual((l[0]["id"], l[0]["liste"], l[0]["url"].split("?")[0]), ("band-" + s["id"], "🤘 Band-Songs", "/api/band-song-audio"))
        self.assertEqual(len(l[0]["marken"]), len([z for z in l[0]["text"].split("\n") if z]))
        self.assertAlmostEqual(l[0]["marken"][0], 2 + 4 * 4 * 60 / 90, places=1)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_zeile_leuchtet_mit(self):
        ordner = tempfile.mkdtemp(prefix="ff-80291-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16)))
        ogg = os.path.join(ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=12", "-c:a", "libopus", ogg], check=True)
        hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 200, "start": 0.2, "einsaetze": "0, 1", "text": TEXT}, ogg)
        hub.ton = {"ziel": "klinke", "nr": 1}          # 8.0.313/314: Ton über Kopfhörer (Klinke) - keine Kopfhörer-Bitte
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-karaoke")                                      # 8.1: im Musikstudio - Deep-Link
            s.wait_for_selector(".ka-eintrag")
            self.assertIn("🤘 Band-Songs", s.inner_text(".ka-liste"))
            s.keyboard.press("Enter")
            s.wait_for_selector(".ka-text.mit-marken p.dran", timeout=10000)
            s.wait_for_function("() => [...document.querySelectorAll('.ka-text p.vorbei')].length >= 1", timeout=10000)
            s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "karaoke-band.png"))
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
