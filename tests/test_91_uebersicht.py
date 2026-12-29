"""9.1: „Mein Tag“ und „Mein Konto“ beginnen mit einer Übersicht; die Kacheln sagen, wie es steht; STOP geht eine Ebene zurück."""
import copy
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import meintag  # noqa: E402
from test_v3_server import Uhr  # noqa: E402
from test_v9_jugend import hub_fuer, oeffne_tv, sync_playwright  # noqa: E402

EINST = {"aktiv": True, "routinen": [
    {"nr": 1, "name": "Morgen", "zeit": "07:00", "fertig": "07:30", "symbol": "☀️", "tage": list(range(7)), "schritte": [{"text": "Anziehen"}, {"text": "Frühstück"}]},
    {"nr": 2, "name": "Abend", "zeit": "19:00", "fertig": "19:45", "symbol": "🌙", "tage": list(range(7)), "schritte": [{"text": "Zimmer aufräumen"}]}],
    "aufgaben": [{"nr": 1, "text": "Tisch decken", "symbol": "🍽️", "sterne": 1, "tage": list(range(7))}]}


class Kurz(unittest.TestCase):
    def satz(self, z, uhr, einst=None):
        jetzt = datetime(2026, 11, 18, *uhr)
        return meintag.kurz(meintag.heute(meintag.pruefe(copy.deepcopy(einst or EINST)), jetzt, False, z), jetzt)

    def test_ein_satz_fuer_die_kachel(self):
        ohne = dict(EINST, aufgaben=[])
        self.assertEqual(self.satz({}, (7, 10)), "Jetzt: Morgen · 0 von 2")
        self.assertEqual(self.satz({}, (15, 0)), "1 Aufgabe wartet")
        self.assertEqual(self.satz({}, (15, 0), ohne), "Abend ab 19:00 Uhr")
        self.assertEqual(self.satz({}, (23, 0), ohne), "", "verpasst: kein Vorwurf auf der Kachel")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        self.h = hub_fuer(self, "kind", uhr=Uhr(datetime(2026, 11, 18, 15, 30)))
        self.h.einstellungen_aendern({"meintag": copy.deepcopy(EINST), "motivation": dict(self.h.motivation_einst(), aktiv=True)})
        self.h.familie.offene_meldungen = lambda: []
        self.h.diamanten_geben(12, "Test", "test", "t")
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        self.s = oeffne_tv(self, b, self.h)
        self.s.set_default_timeout(8000)

    def tasten(self, *tasten):
        for t in tasten:
            self.s.keyboard.press(t)

    def test_kacheln_sagen_wie_es_steht(self):
        s = self.s
        s.locator('[data-id="ordner-tag"]').click()
        s.wait_for_selector('.kachel[data-id="spiel-meintag"]')
        ids = s.evaluate("() => [...document.querySelectorAll('#reihen .kachel')].map((k) => k.dataset.id)")
        self.assertEqual(ids[:2], ["spiel-meintag", "spiel-konto"], "das Wichtigste vorn")
        self.assertNotIn("spiel-aufgaben", ids, "steht als Karte in Mein Tag")
        self.assertIn("1 Aufgabe wartet", s.inner_text('.kachel[data-id="spiel-meintag"]'))
        self.assertIn("12 Diamanten", s.inner_text('.kachel[data-id="spiel-konto"]'))

    def test_mein_tag_stop_geht_eine_ebene_zurueck(self):
        s = self.s
        s.evaluate("() => { location.hash = '#spiel-meintag'; }")
        s.wait_for_selector(".ue-karte")
        self.assertEqual(s.locator(".ue-name").all_inner_texts(), ["Morgen", "Abend", "Aufgaben", "Franzis Aufgaben"])
        self.assertIn("Abend", s.inner_text(".ue-karte.gewaehlt"), "Verpasstes ist nicht vorgewählt")
        self.tasten("ArrowDown", "Enter")
        s.wait_for_selector(".mt-gast .af-wurzel")
        self.tasten("Escape")
        s.wait_for_selector(".mt-gast", state="detached")
        self.assertIn("Franzis Aufgaben", s.inner_text(".ue-karte.gewaehlt"))
        self.tasten("ArrowUp", "ArrowRight", "ArrowRight", "Enter")
        s.wait_for_selector(".mt-ort:has-text('Aufgaben')")
        self.tasten("Enter")
        s.wait_for_selector(".mt-schritt.wartet")
        self.tasten("Escape")
        s.wait_for_selector(".ue-karte.gewaehlt:has-text('Wird nachgeschaut')")
        self.tasten("Escape")
        s.wait_for_selector(".mt", state="detached")
        self.assertEqual(self.fehler, [])

    def test_mein_konto_jede_karte_oeffnet_und_kommt_zurueck(self):
        s = self.s
        s.evaluate("() => { location.hash = '#spiel-konto'; }")
        s.wait_for_selector(".ue-karte")
        namen = s.locator(".ue-name").all_inner_texts()
        self.assertEqual(namen, ["Meine Zeit", "Meine Diamanten", "Diamanten holen", "Meine Woche", "Meine Sticker", "Gutschein"])
        for name in namen:
            self.assertIn(name, s.inner_text(".ue-karte.gewaehlt"))
            self.tasten("Enter")
            s.wait_for_selector(".ue-karte", state="detached")
            self.assertIn(name, s.inner_text(".kt-pfad"))
            self.tasten("ArrowUp", "ArrowDown", "Escape")
            s.wait_for_selector(".ue-karte")
            self.tasten("ArrowRight")
        self.tasten("4")
        s.wait_for_selector(".gutschein-feld:has-text('4')")
        self.tasten("Backspace", "Escape", "Escape")
        s.wait_for_selector(".konto", state="detached")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
