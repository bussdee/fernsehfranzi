"""8.0.294: Mein Liederbuch (eigene Texte zu Band-Melodien, im Karaoke), Kalender-Fragen im Gespräch, Musik per Sprache.

Historie: entstanden mit 8.0.294.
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
from fernsehfranzi import liederbuch, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TEXT = "Alle meine Entchen\nschwimmen auf dem See"
JETZT = datetime(2026, 12, 22, 16)


def hub_mit_song(ordner, ogg=None):
    hub = neuer_hub(ordner, Uhr(JETZT))
    if ogg is None:
        ogg = os.path.join(ordner, "a.ogg")
        with open(ogg, "wb") as f:
            f.write(b"OggS" + bytes(500))
    s = hub.band_song_anlegen({"titel": "Entchen (zum Singen)", "linie": "k1", "tempo": 200, "start": 0.2, "einsaetze": "0, 1", "text": TEXT}, ogg)
    return hub, s


class Modul(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80294-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_pruefen_speichern_aendern(self):
        with self.assertRaises(ValueError):
            liederbuch.pruefe({"band": "x", "text": "a"}, {"b1"})
        with self.assertRaises(ValueError):
            liederbuch.pruefe({"band": "b1", "text": "\n \n"}, {"b1"})
        with self.assertRaises(ValueError):                                         # v9: nur Ziffern der Fernbedienung
            liederbuch.pruefe({"band": "b1", "text": "\n\n\n561"}, {"b1"})
        self.assertEqual(liederbuch.lesbar("…\nA\n…\nC"), "A\nC")
        l, neu = liederbuch.speichern(self.ordner, {"band": "b1", "titel": "", "text": "Alle meine Katzen\n\n"}, {"b1"}, JETZT)
        self.assertTrue(neu)
        self.assertEqual((l["titel"], l["text"]), ("Mein Lied", "Alle meine Katzen"))
        l2, neu = liederbuch.speichern(self.ordner, {"id": l["id"], "band": "b1", "titel": "Katzen", "text": "A\n\nC"}, {"b1"}, JETZT)
        self.assertFalse(neu)
        self.assertEqual(l2["text"], "A\n…\nC")                                    # leere Zeile in der Mitte bleibt sichtbar
        self.assertTrue(liederbuch.loeschen(self.ordner, l["id"]))
        self.assertEqual(liederbuch.lade(self.ordner), [])


class ImHub(unittest.TestCase):
    def test_karaoke_und_meldung(self):
        ordner = tempfile.mkdtemp(prefix="ff-80294-hub-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, s = hub_mit_song(ordner)
        gemeldet = []
        hub.telegram.melde_eltern = lambda art, text, **k: gemeldet.append((art, text))
        lied = hub.liederbuch_speichern({"band": s["id"], "titel": "Alle meine Katzen", "text": "Alle meine Katzen\nschlafen auf dem Sofa"})
        self.assertEqual(gemeldet[0][0], "kreativ")
        self.assertIn("„Alle meine Katzen“ (Melodie: Entchen (zum Singen))", gemeldet[0][1])
        self.assertIn("schlafen auf dem Sofa", gemeldet[0][1])
        l = hub.band_karaoke()
        self.assertEqual([x["liste"] for x in l], ["📝 Mein Liederbuch", "🤘 Band-Songs"])
        self.assertEqual(l[0]["id"], "lb-" + lied["id"])
        self.assertEqual(l[0]["text"], "Alle meine Katzen\nschlafen auf dem Sofa\n\nAlle meine Katzen\nschlafen auf dem Sofa")
        self.assertEqual(len(l[0]["marken"]), 4)
        hub.liederbuch_speichern({"id": lied["id"], "band": s["id"], "titel": "Katzen", "text": "x"})
        self.assertEqual(len(gemeldet), 1, "Ändern meldet nicht noch einmal")
        hub.band_song_loeschen(s["id"])
        self.assertEqual(hub.band_karaoke(), [], "ohne Melodie kein Liederbuch-Lied")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_schreiben_und_singen(self):
        ordner = tempfile.mkdtemp(prefix="ff-80294-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        ogg = os.path.join(ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=12", "-c:a", "libopus", ogg], check=True)
        hub, s = hub_mit_song(ordner, ogg)
        hub.telegram.melde_eltern = lambda *a, **k: []
        hub.ton = {"ziel": "klinke", "nr": 1}          # 8.0.313/314: Ton über Kopfhörer (Klinke) - keine Kopfhörer-Bitte
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            seite = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#spiel-karaoke")                                  # 8.1: im Musikstudio - Deep-Link öffnet direkt
            seite.wait_for_selector(".ka-eintrag")
            seite.keyboard.press("ArrowRight")                                   # Schreibmodus
            seite.wait_for_selector(".ka-schreiben")
            self.assertIn("Original: Alle meine Entchen", seite.inner_text(".ka-schreiben"))
            seite.keyboard.type("Katzen 2")
            seite.keyboard.press("Enter")
            seite.keyboard.type("Alle meine Katzen")
            seite.keyboard.press("Backspace")
            seite.keyboard.type("n")
            seite.keyboard.press("Enter")
            seite.keyboard.type("schlafen auf dem Sofa")
            seite.keyboard.press("Enter")                                        # -> Speichern
            seite.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "liederbuch-schreiben.png"))
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".ka-text.mit-marken p.dran", timeout=10000)
            self.assertIn("Alle meine Katzen", seite.inner_text(".ka-text"))
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual([(l["titel"], l["text"]) for l in liederbuch.lade(ordner)], [("Katzen 2", "Alle meine Katzen\nschlafen auf dem Sofa")])

    def test_lied_aus_8_0_317_mit_leeren_zeilen(self):
        """Umstieg: Lieder von früher haben „…“ für leere Zeilen, eins sogar nur eine Ziffer. Sie bleiben, die Eltern sehen nur den Text."""
        ordner = tempfile.mkdtemp(prefix="ff-80294-alt-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, s = hub_mit_song(ordner)
        liederbuch._schreibe(hub.person_ordner, [{"id": "l0123456789", "band": s["id"], "titel": "Mein Lied", "text": "1\n…\n…", "zeit": "2026-12-10T10:00:00"}])
        self.assertEqual(hub.kreativ_eltern()["lieder"][0]["text"], "1")
        self.assertEqual(hub.band_karaoke()[0]["eigen"], "1\n…\n…")
        self.assertEqual(liederbuch.lade(hub.person_ordner)[0]["text"], "1\n…\n…")

    def test_v9_nur_mit_der_fernbedienung(self):
        """Ohne echte Tastatur: OK öffnet die Bildschirmtastatur, mit Pfeilen und OK entsteht ein Lied."""
        ordner = tempfile.mkdtemp(prefix="ff-80294-fb-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, s = hub_mit_song(ordner)
        gemeldet = []
        hub.telegram.melde_eltern = lambda art, text, **k: gemeldet.append(text)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#spiel-karaoke")
            seite.wait_for_selector(".ka-eintrag")
            seite.keyboard.press("ArrowRight")
            seite.wait_for_selector(".ka-schreiben")
            seite.keyboard.press("ArrowDown")
            seite.keyboard.press("5")                                            # eine Zifferntaste ist noch kein Tippen
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".ka-tippt .pf-taste.gewaehlt")
            for t in ("Enter", "ArrowRight", "ArrowRight", "Enter"):              # q und e
                seite.keyboard.press(t)
            self.assertEqual(seite.inner_text(".ka-tippt .ka-schreib-eingabe").replace("▏", "").strip().lower(), "5qe")
            kasten = seite.eval_on_selector(".ka-tippt .pf-tasten", "k => { const r = k.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }")
            self.assertTrue(kasten[0] >= 0 and kasten[1] >= 0 and kasten[2] <= 1280 and kasten[3] <= 720, kasten)
            if os.environ.get("FF_FOTO"):
                seite.screenshot(path=os.environ["FF_FOTO"])
            seite.keyboard.press("Escape")                                       # fertig -> nächste Zeile
            seite.wait_for_selector(".ka-schreiben:not(.ka-tippt)")
            seite.keyboard.press("ArrowDown")                                    # -> Speichern
            seite.keyboard.press("Enter")
            seite.wait_for_function("() => !document.querySelector('.ka-schreiben')")
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual([l["text"].lower() for l in liederbuch.lade(ordner)], ["5qe"])
        self.assertNotIn("…", gemeldet[0])


if __name__ == "__main__":
    unittest.main()
