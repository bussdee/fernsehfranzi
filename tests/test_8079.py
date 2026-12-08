"""8.0.79: Einrichtung am Fernseher nach der ersten PIN (ohne dritte Eingabe) und QR-Code der Eltern-Seite."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
SAMSTAG = datetime(2026, 12, 5, 15, 0)
FOTOS = os.path.join(REPO, ".local", "bildschirm", "8079")


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8079-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_neues_geraet_offen_vorhandenes_fertig(self):
        hub = neuer_hub(self.ordner, Uhr(SAMSTAG))
        self.assertTrue(hub.eltern_daten()["einrichtung_offen"])
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        hub.einstellungen_aendern({"einrichtung": {"fertig": True}})
        self.assertFalse(hub.eltern_daten()["einrichtung_offen"])
        with self.assertRaises(ValueError):
            hub.einstellungen_aendern({"einrichtung": {"fertig": "ja"}})

    def test_altes_geraet_mit_pin_gilt_als_eingerichtet(self):
        hub = neuer_hub(self.ordner, Uhr(SAMSTAG))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        hub.einstellungen.pop("einrichtung", None)
        with open(os.path.join(self.ordner, "einstellungen.json"), "w") as f:
            json.dump(hub.einstellungen, f)
        self.assertFalse(neuer_hub(self.ordner, Uhr(SAMSTAG)).einrichtung_offen())

    def test_qr_nur_mit_eltern_seite(self):
        hub = neuer_hub(self.ordner, Uhr(SAMSTAG))
        with self.assertRaises(ValueError):
            hub.eltern_qr()
        hub.einstellungen["eltern_lan"] = {"aktiv": True, "port": 8766}
        svg = hub.eltern_qr()
        self.assertTrue(svg.startswith("<svg"))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8079b-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(SAMSTAG))
        self.hub.einstellungen["eltern_lan"] = {"aktiv": False, "port": 18766}      # Testport, nicht der echte
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def tasten(self, seite, folge, warten=250):
        for t in folge.split():
            seite.keyboard.press(t)
            seite.wait_for_timeout(60)
        seite.wait_for_timeout(warten)

    def foto(self, seite, name):
        os.makedirs(FOTOS, exist_ok=True)
        seite.screenshot(path=os.path.join(FOTOS, name))

    def test_ganzer_durchlauf(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/#eltern")
            seite.wait_for_selector("text=Neue Eltern-PIN festlegen")
            self.tasten(seite, " ".join(PIN) + " Enter", 400)
            self.tasten(seite, " ".join(PIN) + " Enter", 800)
            seite.wait_for_selector("text=Einrichtung · Name")             # keine dritte PIN
            self.foto(seite, "1-name.png")
            self.tasten(seite, "m i a ArrowRight ArrowRight Enter", 600)
            seite.wait_for_selector("text=Einrichtung · Franzi")
            self.foto(seite, "2-franzi.png")
            self.tasten(seite, "ArrowRight Enter", 600)                      # ohne Franzi
            seite.wait_for_selector("text=Einrichtung · Ferien")
            self.foto(seite, "3-ferien.png")
            self.tasten(seite, "ArrowRight Enter", 800)                      # Bayern
            seite.wait_for_selector("text=Einrichtung · Zeit")
            self.foto(seite, "4-zeit.png")
            self.tasten(seite, "ArrowRight Enter ArrowRight ArrowRight Enter", 700)   # ändern: Schultag +30
            seite.wait_for_selector("text=Einrichtung · Eltern-Seite")
            self.tasten(seite, "Enter", 1200)                                # einschalten
            seite.wait_for_selector(".einrichtung-qr img")
            self.foto(seite, "5-eltern-seite.png")
            self.tasten(seite, "Enter", 600)
            seite.wait_for_selector("text=Einrichtung · Fertig")
            self.foto(seite, "6-fertig.png")
            self.tasten(seite, "Enter", 1200)
            seite.wait_for_function("() => !document.querySelector('#overlay-wurzel .overlay')")
            seite.wait_for_function("() => document.getElementById('gruss').textContent.includes('Mia')", timeout=8000)
            self.assertEqual(fehler, [])
            b.close()
        e = self.hub.einstellungen
        self.assertEqual(e["name"], "Mia")
        self.assertFalse(e["franzi"]["aktiv"])
        self.assertEqual(e["zeit"]["bundesland"], "BY")
        self.assertEqual(e["zeit"]["budget_min"]["schultag"], 120)
        self.assertTrue(e["eltern_lan"]["aktiv"])
        self.assertTrue(e["einrichtung"]["fertig"])

    def test_spaeter_behaelt_vorgaben(self):
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1920, "height": 1080})
            seite.goto(URL + "/#eltern")
            seite.wait_for_selector("text=Neue Eltern-PIN festlegen")
            self.tasten(seite, " ".join(PIN) + " Enter", 400)
            self.tasten(seite, " ".join(PIN) + " Enter", 800)
            seite.wait_for_selector("text=Einrichtung · Name")
            self.tasten(seite, "Escape", 1000)                               # STOP im ersten Schritt = später
            seite.wait_for_selector("text=Elternbereich")
            b.close()
        self.assertTrue(self.hub.einstellungen["einrichtung"]["fertig"])
        self.assertEqual((self.hub.einstellungen["zeit"].get("budget_min") or {}).get("schultag", 90), 90)
        self.assertNotIn("name", self.hub.einstellungen)


if __name__ == "__main__":
    unittest.main()
