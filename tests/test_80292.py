"""8.0.292: Franzi spricht - deutsche Piper-Stimme (Attrappe statt Piper), Zwischenspeicher, Route, Gespräch spricht vor
dem Zuhören.

Historie: entstanden mit 8.0.292. 8.0.303: Gespräch wartet auf den gesprochenen Satz (Klang braucht länger).
"""
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import franzi, meintag, stimme, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

# Piper-Attrappe: liest den Text, schreibt 0,3 s Stille als WAV und merkt sich, was gesagt wurde
PIPER = '''#!/usr/bin/env python3
import sys, wave, os
ziel = sys.argv[sys.argv.index("--output_file") + 1]
text = sys.stdin.read()
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))), "gesagt.txt"), "a") as f:
    f.write(text + "\\n")
with wave.open(ziel, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(bytes(16000 * 2 * 3 // 10))
'''


def piper_einrichten(daten):
    os.makedirs(os.path.join(daten, "piper", "piper"))
    os.makedirs(os.path.join(daten, "piper", "de"))
    prog = os.path.join(daten, "piper", "piper", "piper")
    with open(prog, "w") as f:
        f.write(PIPER.replace("#!/usr/bin/env python3", "#!" + sys.executable))
    os.chmod(prog, os.stat(prog).st_mode | stat.S_IEXEC)
    with open(os.path.join(daten, "piper", "de", "de_DE-test-low.onnx"), "wb") as f:
        f.write(b"x")


def gesagt(daten):
    p = os.path.join(daten, "piper", "gesagt.txt")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return f.read().splitlines()


class Modul(unittest.TestCase):
    def setUp(self):
        self.daten = tempfile.mkdtemp(prefix="ff-stimme-")
        self.addCleanup(shutil.rmtree, self.daten, True)

    def test_sprechbar(self):
        self.assertEqual(stimme.sprechbar("Ich auch … *gähn* 🥱 Gleich geht's ins Bett. 💛"), "Ich auch … Gleich geht's ins Bett.")
        self.assertEqual(stimme.sprechbar("🎉🎉"), "")
        self.assertEqual(stimme.name_fuer("Hallo! 🎉"), stimme.name_fuer("Hallo!"))

    def test_ohne_stimme_nichts(self):
        s = stimme.Stimme(self.daten)
        self.assertFalse(s.bereit())
        self.assertIsNone(s.datei("Hallo"))
        self.assertEqual(s.vorab(["Hallo"]), 0)

    def test_erzeugen_merken_vorab(self):
        piper_einrichten(self.daten)
        s = stimme.Stimme(self.daten)
        p = s.datei("Hallo du! 💛")
        self.assertTrue(p and os.path.getsize(p) > 500)
        s.datei("Hallo du!")                                           # gemerkt: kein zweites Mal Piper
        self.assertEqual(gesagt(self.daten), ["Hallo du!"])
        self.assertEqual(s.vorab(["Eins", "Zwei", "Hallo du!", "Eins"]), 2)
        for _ in range(100):
            if len(gesagt(self.daten)) == 3:
                break
            time.sleep(0.05)
        self.assertEqual(sorted(gesagt(self.daten)), ["Eins", "Hallo du!", "Zwei"])


class Route(unittest.TestCase):
    def test_wav_und_schalter(self):
        ordner = tempfile.mkdtemp(prefix="ff-stimme-hub-")
        self.addCleanup(shutil.rmtree, ordner, True)
        piper_einrichten(ordner)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16)))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/api/stimme?text=" % server.server_address[1]
        with urllib.request.urlopen(url + urllib.request.quote("Hallo! 🎉")) as a:
            self.assertEqual((a.status, a.headers["Content-Type"]), (200, "audio/wav"))
            self.assertEqual(a.read()[:4], b"RIFF")
        self.assertTrue(hub.hoeren_stand()["stimme"])
        hub.einstellungen_aendern({"sprache": {"aktiv": False, "franzi_stimme": False}})
        self.assertFalse(hub.hoeren_stand()["stimme"])
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(url + "Hallo")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class ImGespraech(unittest.TestCase):
    def test_franzi_sagt_die_fragen(self):
        ordner = tempfile.mkdtemp(prefix="ff-stimme-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        piper_einrichten(ordner)
        uhr = Uhr(datetime(2026, 12, 22, 16))
        hub = neuer_hub(ordner, uhr)
        hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 4, "preise": {}, "angebote": []}
        z, _ = franzi.besuch(franzi.einstellungen({"aktiv": True}), {}, uhr())
        z = franzi.geschichte_antworten(z, uhr(), True)
        z.pop("reaktion", None)
        hub.franzi_zustand = z
        hub.meintag_zustand = meintag.zustand_fuer(hub.meintag_zustand, uhr().date())
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/#spiel-franzi")
            s.wait_for_selector(".fz-raum .fz-figur")
            s.wait_for_timeout(600)
            for _ in range(30):
                if "Mit Franzi reden" in (s.locator(".seite-eintrag.gewaehlt").first.inner_text() if s.locator(".seite-eintrag.gewaehlt").count() else ""):
                    break
                s.keyboard.press("ArrowUp")
            s.keyboard.press("Enter")
            s.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Geht es dir gut?')", timeout=8000)
            for _ in range(100):
                if "Hallo du! Geht es dir gut?" in gesagt(ordner):
                    break
                s.wait_for_timeout(100)
            s.keyboard.press("Enter")                                           # Ja
            s.wait_for_function("() => document.querySelector('.overlay').innerText.includes('freut mich')", timeout=8000)
            for _ in range(150):                                                # 8.0.303: Klang (ffmpeg) braucht je Satz etwas länger
                if "Das freut mich riesig!" in gesagt(ordner):
                    break
                s.wait_for_timeout(100)
            b.close()
        self.assertEqual(fehler, [])
        self.assertIn("Hallo du! Geht es dir gut?", gesagt(ordner))
        self.assertIn("Das freut mich riesig!", gesagt(ordner))


if __name__ == "__main__":
    unittest.main()
