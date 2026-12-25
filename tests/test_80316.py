"""8.0.316: zwei neue Ansichten der Startseite - „🎬 Kino“ (große ruhige Bild-Kacheln im Dunkeln, wenig Text) und
„🎸 Bühne“ (Bandbühne mit Scheinwerfern, Kacheln wie Verstärker). Wählbar unter Gestalten → „Ansicht“, im Elternbereich
(Farben & Themes → Ansichten) ein- und ausschaltbar; einmalige Übernahme für gespeicherte Auswahlen.

Historie: entstanden nach dem Wunsch vom 23.12.2026 (mehr Ansichten wie Studio).
"""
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
from fernsehfranzi import design, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 23, 16)


class Server(unittest.TestCase):
    def test_angeboten_und_gewaehlt(self):
        st = design.fuer_startseite({}, {"ansicht": "kino"}, JETZT)
        self.assertEqual([a["id"] for a in st["ansichten"]], ["konsole", "studio", "kino", "buehne", "eigen"])
        self.assertEqual(st["ansicht"], "kino")
        self.assertEqual(design.fuer_startseite({}, {"ansicht": "buehne"}, JETZT)["ansicht"], "buehne")
        nur_studio = {"ansichten": ["konsole", "studio"]}
        self.assertEqual(design.fuer_startseite(nur_studio, {"ansicht": "kino"}, JETZT)["ansicht"], "konsole")   # Eltern: aus
        self.assertEqual(design.pruefe({"ansichten": ["kino"]})["ansichten"], ["kino"])
        with self.assertRaises(ValueError):
            design.pruefe({"ansichten": ["kino", "kino"]})

    def test_uebernahme_einmal(self):
        einst = {"design": {"ansichten": ["konsole", "seitenleiste", "karussell", "studio"]}, "migration_8031": True, "migration_80290": True}
        self.assertTrue(design.migriere(einst))
        self.assertEqual(einst["design"]["ansichten"], ["konsole", "seitenleiste", "karussell", "studio", "kino", "buehne", "eigen"])
        einst["design"]["ansichten"] = ["konsole", "studio"]                              # Eltern nehmen sie wieder weg
        self.assertFalse(design.migriere(einst))
        self.assertEqual(einst["design"]["ansichten"], ["konsole", "studio"])
        bewusst = {"design": {"ansichten": ["konsole"]}, "migration_8031": True, "migration_80290": True}
        design.migriere(bewusst)
        self.assertEqual(bewusst["design"]["ansichten"], ["konsole"])                       # bewusste Auswahl bleibt
        frisch = {"migration_8031": True, "migration_80290": True}                         # nie gespeichert: Vorgabe = alle
        design.migriere(frisch)
        self.assertEqual(design.einstellungen(frisch.get("design"))["ansichten"], list(design.ANSICHT_IDS))

    def test_hub_speichert_und_sperrt(self):
        ordner = tempfile.mkdtemp(prefix="ff-ansichten-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.startseite_setzen({"lieblinge": [], "thema": "huegel", "ansicht": "buehne"})
        self.assertEqual(hub.startseite_anzeige()["design"]["ansicht"], "buehne")
        self.assertIn({"id": "kino", "name": "🎬 Kino"}, hub.eltern_daten()["design"]["alle_ansichten"])
        hub.einstellungen_aendern({"design": {"ansichten": ["konsole", "studio", "kino"]}})
        self.assertEqual(hub.startseite_anzeige()["design"]["ansicht"], "konsole", "Bühne aus: zurück zur ersten erlaubten")
        hub.startseite_setzen({"lieblinge": [], "thema": "huegel", "ansicht": "kino"})
        with self.assertRaises(ValueError):                                                  # ausgeschaltet: nicht wählbar
            hub.startseite_setzen({"lieblinge": [], "thema": "huegel", "ansicht": "buehne"})


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def test_waehlen_aussehen_und_bedienen(self):
        ordner = tempfile.mkdtemp(prefix="ff-kino-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        bilder = os.path.join(REPO, ".local", "bildschirm")
        os.makedirs(bilder, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-gestalten')")
            s.locator("[data-id=spiel-gestalten]").click()
            s.wait_for_selector(".gestalten-zeile")
            s.keyboard.press("ArrowDown")                                       # Zeile „Ansicht“
            for _ in range(2):
                s.keyboard.press("ArrowRight")                                  # Konsole -> Studio -> Kino
            s.wait_for_function("document.body.dataset.ansicht === 'kino'")
            self.assertIn("Kino", s.inner_text(".gestalten"))
            s.keyboard.press("Escape")
            s.wait_for_selector("#reihen .kachel")
            s.wait_for_timeout(400)
            # Kino: Titel des Gewählten steht oben (vor den Kacheln), Kacheln ohne Zusatztext, Szene abgedunkelt
            oben = s.evaluate("""() => ({held: document.getElementById('held').getBoundingClientRect().top,
                                        reihen: document.getElementById('reihen-fenster').getBoundingClientRect().top,
                                        nach: getComputedStyle(document.querySelector('main')).backgroundImage,
                                        zusatz: [...document.querySelectorAll('.zeile-kacheln .kachel .zusatz')]
                                                  .every((z) => getComputedStyle(z).display === 'none')})""")
            self.assertLess(oben["held"], oben["reihen"])
            self.assertIn("gradient", oben["nach"])
            self.assertTrue(oben["zusatz"])
            self.assertNotIn("animation", s.evaluate("getComputedStyle(document.querySelector('main')).animationName") or "")
            s.keyboard.press("ArrowDown")                                       # Bedienung wie überall: Pfeile wählen
            vorher = s.inner_text("#held-name")
            s.keyboard.press("ArrowLeft")                                       # v9: große Kacheln zu dritt, Gestalten steht rechts
            s.wait_for_function("(v) => document.getElementById('held-name').textContent !== v", arg=vorher)
            s.wait_for_timeout(300)                                             # Rahmen fertig gewechselt
            s.screenshot(path=os.path.join(bilder, "ansicht-kino-test.png"))
            # zurück in Gestalten, weiter zur Bühne
            s.wait_for_function("FernsehFranzi.zeige('spiel-gestalten')")
            s.keyboard.press("Enter")
            s.wait_for_selector(".gestalten-zeile")
            s.keyboard.press("ArrowDown")
            s.keyboard.press("ArrowRight")                                      # Kino -> Bühne
            s.wait_for_function("document.body.dataset.ansicht === 'buehne'")
            s.keyboard.press("Escape")
            s.wait_for_selector("#reihen .kachel")
            s.wait_for_timeout(400)
            kante = s.evaluate("getComputedStyle(document.querySelector('.zeile-kacheln .kachel:not(.mit-cover) .bg')).height")
            self.assertLessEqual(float(kante.rstrip("px")), 12)                  # farbige Kante oben statt ganzer Fläche
            self.assertEqual(s.evaluate("getComputedStyle(document.querySelector('h1')).textTransform"), "uppercase")
            s.screenshot(path=os.path.join(bilder, "ansicht-buehne-test.png"))
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(hub.einstellungen["startseite"]["ansicht"], "buehne")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImElternbereich(unittest.TestCase):
    def test_ansicht_ausschalten(self):
        ordner = tempfile.mkdtemp(prefix="ff-ansichten-eltern-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1280, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto("http://127.0.0.1:%d/" % srv.server_address[1])
            s.fill(".eh-pin", "482913")
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.evaluate("location.hash = '#aussehen/design'")
            karte = s.locator(".eh-karte", has_text="Themes der Startseite").first
            karte.wait_for()
            namen = karte.locator(".eh-zeile").all_inner_texts()
            for n in ("Konsole", "Studio", "Kino", "Bühne"):
                self.assertTrue(any(n in x for x in namen), n)
            karte.locator(".eh-zeile", has_text="Bühne").locator("input").uncheck()
            for _ in range(40):
                if "buehne" not in (hub.einstellungen.get("design") or {}).get("ansichten", ["buehne"]):
                    break
                s.wait_for_timeout(100)
            self.assertEqual(hub.einstellungen["design"]["ansichten"], ["konsole", "studio", "kino", "eigen"])
            for n in ("Konsole", "Studio", "Meine eigene", "Kino"):                             # die letzte darf nicht aus
                karte.locator(".eh-zeile", has_text=n).locator("input").click()
                s.wait_for_timeout(300)
            self.assertTrue(karte.locator(".eh-zeile", has_text="Kino").locator("input").is_checked())
            self.assertEqual(hub.einstellungen["design"]["ansichten"], ["kino"])
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
