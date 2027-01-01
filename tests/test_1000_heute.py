"""10.0.0: „Heute für dich“ - was heute geht, nach Bereichen; OK öffnet es an der richtigen Stelle, STOP führt zur Liste zurück."""
import copy
import os
import sys
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import verdienen  # noqa: E402
from test_91_uebersicht import EINST  # noqa: E402
from test_v3_server import Uhr  # noqa: E402
from test_v9_jugend import hub_fuer, oeffne_tv, sync_playwright  # noqa: E402

HIER = os.path.dirname(os.path.abspath(__file__))
PASSFORM = open(os.path.join(HIER, "passform.js"), encoding="utf-8").read().split("*/", 1)[1].strip()


def einrichten(test, ansicht="klar"):
    h = hub_fuer(test, "kind", uhr=Uhr(datetime(2026, 11, 18, 15, 30)))
    h.einstellungen_aendern({"meintag": copy.deepcopy(EINST), "motivation": dict(h.motivation_einst(), aktiv=True), "franzi": {"aktiv": True}})
    h.profile.aendern({"id": "p1", "oberflaeche": ansicht, "franzi": "begleiterin"})
    h.familie.offene_meldungen = lambda: []
    return h


class Liste(unittest.TestCase):
    def test_bereiche_ohne_doppelte(self):
        h = einrichten(self)
        h.motivation.z.update(tag="2026-11-18", aufgaben=["lernen", "bass", "liste"], erledigt={})
        d = h.heute_fuer_dich()
        self.assertEqual([b["id"] for b in d["bereiche"]], ["tag", "lernen", "bass", "franzi"])
        ids = [e["id"] for b in d["bereiche"] for e in b["eintraege"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("bass_tag", ids)
        self.assertNotIn("tag-bass", ids, "steht schon als „5 Minuten Bass üben“ da")
        einzeln = next(e for b in d["bereiche"] for e in b["eintraege"] if e["id"] == "bass_tag")["dia"]
        self.assertEqual(einzeln, h.belohnungen()["bass_tag"] + h.belohnungen()["tagesaufgabe"], "beide Belohnungen zählen zusammen")
        self.assertEqual([n["ziel"] for n in d["naechstes"][:2]], ["spiel-lernen", "spiel-bassabenteuer"])
        self.assertEqual((d["geschafft"], d["gesamt"] > 3), (0, True))

    def test_angebote_nennen_alles_zum_lernen_und_bass(self):
        g = {x["name"]: x["eintraege"] for x in einrichten(self).heute_fuer_dich()["angebote"]}
        self.assertEqual(list(g), ["Lernen", "Bass", "Musik"])
        self.assertGreater(len(g["Lernen"]), 3)
        self.assertEqual([e["start"] for e in g["Bass"]], [x[3] for x in verdienen.BASS_ANGEBOTE])

    def test_ohne_diamanten_bleibt_die_liste(self):
        h = einrichten(self)
        h.diamanten.erlaubt = lambda: False
        d = h.heute_fuer_dich()
        self.assertEqual(d["diamanten"], 0)
        self.assertGreater(d["gesamt"], 3)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        self.h = einrichten(self)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        self.s = oeffne_tv(self, b, self.h)
        self.s.set_default_timeout(8000)

    def foto(self, name):
        if os.environ.get("FF_FOTOS"):
            self.s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "heute-%s.png" % name))

    def test_oeffnen_und_zurueck(self):
        s = self.s
        s.wait_for_selector("#heute-marke:not([hidden])")
        self.assertRegex(s.inner_text("#heute-marke"), r"0 von \d+")
        self.assertEqual(s.locator(".plan").count(), 4)
        s.click("#heute-marke")
        s.wait_for_selector(".hf-zeile.gewaehlt")
        self.assertEqual(s.evaluate(PASSFORM, ".hf"), [])
        # Bass-Mission: Ziel ist die Mission selbst, nicht das Menü; STOP zurück zur Liste, dieselbe Zeile ist gewählt
        for kennung, da in (("bass_quest", ".ba-seite:not(.ba-start)"), ("liste-2", ".mt"), ("tagesrunde", ".lernort .lo-seite:not(.lo-start)")):
            s.click('.hf-zeile[data-id="%s"]' % kennung)
            s.wait_for_selector(da)
            s.wait_for_timeout(300)
            for _ in range(4):
                if s.locator(".hf-zeile").count():
                    break
                s.keyboard.press("Escape")
                s.wait_for_timeout(400)
                if s.locator(".lr-frage, .b-dialog").count():
                    s.keyboard.press("Enter")
                    s.wait_for_timeout(300)
            s.wait_for_selector('.hf-zeile.gewaehlt[data-id="%s"]' % kennung)
        s.keyboard.press("Escape")
        s.wait_for_selector(".hf", state="detached")
        self.assertEqual(self.fehler, [])

    def test_reiter_mit_pfeilen(self):
        s = self.s
        s.evaluate("() => { location.hash = '#spiel-aufgaben'; }")
        s.wait_for_selector(".hf-zeile.gewaehlt")
        self.foto("liste")
        for _ in range(6):
            if s.locator(".hf-reiter-knopf.gewaehlt").count():
                break
            s.keyboard.press("ArrowUp")
        for name, wahl in (("Alles entdecken", ".hf-entdecken .hf-zeile"), ("Truhe und Sticker", ".hf-truhe .hf-st")):
            s.keyboard.press("ArrowRight")
            self.assertIn(name, s.inner_text(".hf-reiter-knopf.gewaehlt"))
            s.wait_for_selector(wahl)
            self.assertEqual(s.evaluate(PASSFORM, ".hf"), [])
            self.foto(name.split()[0])
        s.keyboard.press("ArrowDown")
        for _ in range(8):
            s.keyboard.press("ArrowDown")
        r = s.evaluate("() => { const a = document.querySelector('.hf .gewaehlt').getBoundingClientRect(), b = document.querySelector('.hf-flaeche').getBoundingClientRect(); return [a.top >= b.top - 1, a.bottom <= b.bottom + 1]; }")
        self.assertEqual(r, [True, True], "die Wahl ist immer zu sehen")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
