"""8.0.295: Meine Auftritte - Karaoke mit Band aufnehmen, anhören, behalten; Kalender und Liederbuch in der Sicherung.

Historie: entstanden mit 8.0.295.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import auftritte, sicherung, web  # noqa: E402
from test_80286 import sprech_wav  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 22, 16)
WEBM = b"\x1aE\xdf\xa3" + bytes(2000)
OGG = b"OggS" + bytes(2000)


class Modul(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80295-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_speichern_voll_loeschen(self):
        with self.assertRaises(ValueError):
            auftritte.speichern(self.ordner, b"MZ" + bytes(100), "x", 3, JETZT)
        e = auftritte.speichern(self.ordner, OGG, "  Entchen  ", "61.7", JETZT)
        self.assertEqual((e["titel"], e["sekunden"]), ("Entchen", 61))
        self.assertEqual(auftritte.datei(self.ordner, e["id"])[1], "audio/ogg")
        alt, auftritte.AUFTRITTE_MAX = auftritte.AUFTRITTE_MAX, 2
        self.addCleanup(setattr, auftritte, "AUFTRITTE_MAX", alt)
        auftritte.speichern(self.ordner, WEBM, "B", 1, JETZT.replace(hour=17))
        auftritte.speichern(self.ordner, WEBM, "C", 1, JETZT.replace(hour=18))
        self.assertEqual([x["titel"] for x in auftritte.liste(self.ordner)], ["B", "C"])
        self.assertEqual([x["titel"] for x in auftritte.aeltere(self.ordner)], ["Entchen"])       # v9: der älteste zieht um
        self.assertIsNotNone(auftritte.datei(self.ordner, e["id"]))
        self.assertTrue(auftritte.loeschen(self.ordner, auftritte.liste(self.ordner)[0]["id"]))

    def test_sicherung_mit_kalender_und_liederbuch(self):
        hub = neuer_hub(self.ordner, Uhr(JETZT))
        hub.kalender_eltern_speichern({"titel": "Oma", "datum": "1956-12-30", "art": "geburtstag"})
        with open(os.path.join(self.ordner, "liederbuch.json"), "w") as f:
            f.write('{"lieder": []}')
        namen = zipfile.ZipFile(io.BytesIO(sicherung.erstellen(self.ordner, "8.0.295", "2026-12-22T16:00:00"))).namelist()
        self.assertIn("kalender.json", namen)
        self.assertIn("liederbuch.json", namen)


class ImHub(unittest.TestCase):
    def test_speichern_und_eltern_bekommen_es(self):
        ordner = tempfile.mkdtemp(prefix="ff-80295-hub-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        gesendet = []
        hub.telegram.sende_eltern_ton = lambda art, ogg, text: gesendet.append((art, ogg is not None, text))
        hub.system.als_ogg = lambda roh: OGG                                    # ffmpeg-Umpacken (am Gerät echt)
        e = hub.auftritt_speichern(WEBM, "Weihnachtsmann", 95)
        self.assertTrue(e["datei"].endswith(".ogg"))
        self.assertEqual(gesendet, [("kreativ", True, "🎤 Dein Kind hat gesungen: „Weihnachtsmann“")])
        self.assertEqual(hub.auftritte()["auftritte"][0]["id"], e["id"])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_aufnehmen_und_behalten(self):
        ordner = tempfile.mkdtemp(prefix="ff-80295-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        wav = os.path.join(ordner, "mikro.wav")
        sprech_wav(wav)
        ogg = os.path.join(ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=5", "-c:a", "libopus", ogg], check=True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 200, "start": 0.2, "einsaetze": "0",
                               "text": "Alle meine Entchen\nschwimmen auf dem See"}, ogg)
        hub.telegram.sende_eltern_ton = lambda *a: []
        hub.ton = {"ziel": "klinke", "nr": 1}          # 8.0.313/314: Ton über Kopfhörer (Klinke) - keine Kopfhörer-Bitte
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream",
                                         "--use-fake-device-for-media-stream", "--use-file-for-fake-audio-capture=%s" % wav])
            k = b.new_context(viewport={"width": 1600, "height": 900}, permissions=["microphone"])
            seite = k.new_page()
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#spiel-karaoke")                                  # 8.1: im Musikstudio - Deep-Link öffnet direkt
            seite.wait_for_selector(".ka-eintrag")
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".ka-fertig", timeout=20000)                   # Lied zu Ende -> Auftritt
            self.assertIn("Dein Auftritt: Entchen", seite.inner_text(".ka-fertig"))
            seite.keyboard.press("ArrowRight")                                    # 💾 Behalten
            seite.keyboard.press("Enter")
            seite.wait_for_function("() => [...document.querySelectorAll('.ka-eintrag')].some((e) => e.innerText.includes('🎬 Entchen'))", timeout=10000)
            b.close()
        self.assertEqual(fehler, [])
        a = hub.auftritte()["auftritte"]
        self.assertEqual(len(a), 1)
        self.assertGreater(os.path.getsize(hub.auftritt_datei(a[0]["id"])[0]), 1000)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternKreativ(unittest.TestCase):
    def test_lesen_anhoeren_loeschen(self):
        """8.0.296: Liederbuch & Auftritte im Elternbereich (Handy-Breite)."""
        ordner = tempfile.mkdtemp(prefix="ff-80296-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        hub.telegram.melde_eltern = lambda *a, **k: []
        hub.telegram.sende_eltern_ton = lambda *a: []
        ogg = os.path.join(ordner, "a.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=2", "-c:a", "libopus", ogg], check=True)
        s = hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 90, "einsaetze": "4", "text": "A\nB"}, ogg)
        hub.liederbuch_speichern({"band": s["id"], "titel": "Alle meine Katzen", "text": "Alle meine Katzen\nschlafen auf dem Sofa"})
        with open(ogg, "rb") as f:
            hub.auftritt_speichern(f.read(), "Katzen-Konzert", 2)
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(url)
            seite.fill(".eh-pin", "482913")
            seite.click("text=Anmelden")
            seite.wait_for_selector(".eh-leiste")
            seite.goto(url + "#bass/kreativ")
            seite.wait_for_selector("text=schlafen auf dem Sofa")
            self.assertIn("Melodie: Entchen", seite.inner_text("body"))
            seite.click("text=🎧 Anhören")
            seite.wait_for_selector(".eh-karte audio")
            rechts = seite.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-karte *')].map((x) => x.getBoundingClientRect().right))")
            self.assertLessEqual(rechts, 390)
            seite.on("dialog", lambda d: d.accept())
            seite.locator(".eh-karte:has-text('Liederbuch & ') .eh-eintrag:has-text('Katzen-Konzert') >> text=Löschen").click()
            seite.wait_for_selector("text=Noch keine Auftritte")
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(hub.auftritte()["auftritte"], [])


if __name__ == "__main__":
    unittest.main()
