"""8.0.66: Malen neu - eigene Ausmalbilder (Eltern laden hoch), Füllen hält an den Linien, Sticker (nur freigeschaltete),
Speichern in die Galerie."""
import base64
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None


def ausmalbild_png():
    """Ein Kreis und ein Quadrat als schwarze Linien auf Weiß (800 × 600)."""
    b = Image.new("RGB", (800, 600), "white")
    d = ImageDraw.Draw(b)
    d.ellipse((150, 100, 450, 500), outline="black", width=8)       # die Bildmitte (400, 300) liegt im Kreis
    d.rectangle((520, 150, 760, 450), outline="black", width=8)
    puffer = io.BytesIO()
    b.save(puffer, "PNG")
    return puffer.getvalue()


def kopf_png(breite, hoehe):
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + breite.to_bytes(4, "big") + hoehe.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00"


class AusmalbilderServer(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8066-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))

    def test_pruefen(self):
        self.assertEqual(bilder.pruefe_ausmalbild(kopf_png(800, 600)), "png")
        with self.assertRaises(ValueError):
            bilder.pruefe_ausmalbild(kopf_png(100, 100))
        with self.assertRaises(ValueError):
            bilder.pruefe_ausmalbild(kopf_png(4000, 4000))
        with self.assertRaises(ValueError):
            bilder.pruefe_ausmalbild(b"GIF89a" + b"\x00" * 20)

    def test_speichern_liste_loeschen(self):
        name = self.hub.ausmalbild_speichern(kopf_png(800, 600))
        self.assertRegex(name, r"^am-[0-9a-f]{12}\.png$")
        self.assertEqual(self.hub.ausmalbilder(), [name])
        self.assertEqual(self.hub.ausmalbild_speichern(kopf_png(800, 600)), name, "dasselbe Bild nur einmal")
        with self.assertRaises(ValueError):
            self.hub.ausmalbild_datei("../franzi.json")
        self.hub.ausmalbild_loeschen(name)
        self.assertEqual(self.hub.ausmalbilder(), [])

    def test_sticker_nur_freigeschaltete(self):
        self.assertEqual(self.hub.malen_sticker()["franzi"], [], "ohne Franzi keine Franzi-Sticker")
        self.hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.hub.franzi_stand()
        st = self.hub.malen_sticker()
        self.assertEqual(st["franzi"], ["froh", "hallo", "jubel"])
        self.assertEqual(st["naechste_runden"], 5)
        besitz = self.hub.franzi_zustand.get("besitz", [])
        self.assertEqual([d["id"] for d in st["dinge"]], [b for b in besitz if b.startswith(("moebel-", "spielzeug-", "fisch-"))])
        for _ in range(6):
            self.hub.lernstand.runde("1x1:7", "7er-Reihe", 8, 10, MITTWOCH)
        st = self.hub.malen_sticker()
        self.assertEqual(st["franzi"][3], "staunen", "5 Lernrunden: ein Franzi-Sticker mehr")
        self.assertEqual(st["naechste_runden"], 4)


@unittest.skipIf(Image is None, "Pillow fehlt – make venv")
class AusmalbilderWeb(unittest.TestCase):
    @unittest.skipUnless(port_frei(PORT), "Port belegt")
    def test_hochladen_nur_mit_pin_und_liste(self):
        ordner = tempfile.mkdtemp(prefix="ff-8066w-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        daten = json.dumps({"daten": "data:image/png;base64," + base64.b64encode(ausmalbild_png()).decode()}).encode()
        anfrage = urllib.request.Request(URL + "/api/eltern/ausmalbild", data=daten, headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(anfrage, timeout=5)
        hub.ausmalbild_speichern(ausmalbild_png())
        with urllib.request.urlopen(URL + "/api/ausmalbilder", timeout=5) as a:
            liste = json.load(a)["bilder"]
        self.assertTrue(liste[0]["eigen"])
        with urllib.request.urlopen(URL + liste[0]["url"], timeout=5) as a:
            self.assertEqual(a.headers["Content-Type"], "image/png")


@unittest.skipIf(sync_playwright is None or Image is None, "Playwright/Pillow fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class MalenImBrowser(unittest.TestCase):
    def test_ausmalen_fuellen_sticker_speichern(self):
        ordner = tempfile.mkdtemp(prefix="ff-8066b-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.einstellungen_aendern({"franzi": {"aktiv": True}})
        hub.franzi_stand()
        hub.ausmalbild_speichern(ausmalbild_png())
        zeichnungen = os.path.join(ordner, "zeichnungen")
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), zeichnungen, ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")
            seite.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-malen')")
            seite.click(".kachel[data-id=spiel-malen]")
            seite.wait_for_selector(".ml-kachel.ml-vorlage")
            mitgeliefert = len(bilder.ausmal_liste(os.path.join(REPO, "web", "bilder", "ausmalbilder"), bilder.AUSMAL_MITGELIEFERT))
            self.assertEqual(seite.locator(".ml-kachel").count(), 3 + mitgeliefert, "Frei malen, 1 Ausmalbild, mitgelieferte, Meine Bilder")
            seite.keyboard.press("ArrowRight")
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".ml-buehne canvas.ml-ebene")
            f = seite.evaluate("document.querySelector('.ml-farbe').width") / 800
            seite.keyboard.press("0")                                   # Leiste
            seite.wait_for_selector(".ml-leiste.fokus")
            seite.keyboard.press("ArrowRight")                          # Füllen
            seite.keyboard.press("Enter")
            seite.keyboard.press("2")                                   # Rot (der Zeiger steht in der Bildmitte = im Kreis)
            seite.keyboard.press("Enter")                               # füllen
            seite.wait_for_timeout(300)
            px = lambda x, y: seite.evaluate("""([x, y]) => Array.from(document.querySelector('.ml-farbe').getContext('2d')
                .getImageData(x, y, 1, 1).data)""", [round(x), round(y)])
            self.assertEqual(px(300 * f, 300 * f)[:3], [255, 77, 77], "Kreis innen rot")
            self.assertEqual(px(640 * f, 300 * f)[:3], [255, 255, 255], "Quadrat bleibt weiß (Linie hält)")
            self.assertEqual(px(50 * f, 50 * f)[:3], [255, 255, 255], "außen bleibt weiß")
            # Sticker: Leiste (4 Spalten) → Werkzeug Sticker → Auswahl
            seite.keyboard.press("0")
            seite.keyboard.press("ArrowDown")                           # von Füllen runter zu Rechteck
            seite.keyboard.press("ArrowRight")                          # Sticker
            seite.keyboard.press("Enter")
            seite.wait_for_selector(".ml-st.gewaehlt")
            self.assertGreaterEqual(seite.locator(".ml-st").count(), 3, "drei Franzi-Posen")
            seite.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "malen-sticker.png"))
            seite.keyboard.press("Enter")
            seite.keyboard.press("Enter")                               # aufkleben
            seite.wait_for_timeout(200)
            seite.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "malen-ausmalbild.png"))
            seite.keyboard.press("Escape")                              # fragt nach Speichern
            seite.wait_for_selector(".ml-frage")
            seite.keyboard.press("Enter")                               # 💾 Speichern
            seite.wait_for_selector(".ml-kachel")
            for _ in range(30):
                if os.path.isdir(zeichnungen) and os.listdir(zeichnungen):
                    break
                seite.wait_for_timeout(100)
            self.assertEqual(len(os.listdir(zeichnungen)), 1)
            self.assertEqual(fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
