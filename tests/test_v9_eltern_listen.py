"""9.0: Listen der Eltern-Seite - jeder Eintrag ist ein eigener Block (gemeinsame Regeln am Ende von eltern.css).

Geprüft am Handy (375 px), hell und dunkel: Karten mit Rand und Abstand, Kopfband, schwächere Linien im Eintrag, eingerückte
Unterlisten, das × immer rechts an derselben Stelle, nichts ragt aus seinem Block.

Historie: entstanden mit 9.0.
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
from fernsehfranzi import web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
TAGE = [0, 1, 2, 3, 4]
SCHRITTE = [{"text": "Zähne putzen", "symbol": "🦷", "timer": 120}, {"text": "Anziehen", "symbol": "👕", "timer": 300},
            {"text": "Ranzen packen", "symbol": "🎒"}]
MEINTAG = {"aktiv": True,
           "routinen": [{"nr": n, "name": name, "symbol": "☀️", "zeit": "0%d:00" % (5 + n), "fertig": "0%d:30" % (5 + n), "tage": TAGE,
                         "wann": "immer", "erinnern": True, "schritte": SCHRITTE} for n, name in ((1, "Morgen"), (2, "Hausaufgaben"))],
           "aufgaben": [{"nr": n, "text": t, "symbol": "🧹", "tage": TAGE, "sterne": 1}
                        for n, t in ((1, "Tisch decken"), (2, "Blumen gießen"), (3, "Zimmer aufräumen"))]}
MESSEN = """() => {
  const alle = [...document.querySelectorAll('.eh-inhalt .eh-eintrag.spalte')].filter((x) => x.getClientRects().length);
  const st = (x) => getComputedStyle(x), kasten = (x) => x.getBoundingClientRect();
  const karten = alle.filter((x) => !x.matches('.eh-mt-gruppe > *'));
  return {
    zahl: karten.length,
    ohneRand: karten.filter((x) => ['Top', 'Right', 'Bottom', 'Left'].some((s) => parseFloat(st(x)['border' + s + 'Width']) < 1)).length,
    abstaende: karten.filter((x) => x.previousElementSibling?.matches('.eh-eintrag.spalte'))
      .map((x) => kasten(x).top - kasten(x.previousElementSibling).bottom),
    kopfGleichFlaeche: karten.filter((x) => st(x.firstElementChild).backgroundColor === st(x).backgroundColor).length,
    linienGleich: karten.filter((x) => [...x.querySelectorAll('.eh-zeile + .eh-zeile')]
      .some((z) => st(z).borderTopColor === st(x).borderTopColor)).length,
    raus: alle.flatMap((x) => [...x.querySelectorAll('input, select, button, .eh-rechts')].filter((f) => f.getClientRects().length)
      .filter((f) => kasten(f).right > kasten(x).right + 1 || kasten(f).left < kasten(x).left - 1)).map((f) => f.className || f.tagName),
    kreuze: karten.map((x) => x.querySelector(':scope > .eh-reihe > .eh-knopf.rund:last-child')).filter(Boolean)
      .map((k) => Math.round(kasten(k.closest('.eh-eintrag')).right - kasten(k).right)),
    quer: document.documentElement.scrollWidth - innerWidth };
}"""


@unittest.skipUnless(sync_playwright, "Playwright fehlt")
class ElternListen(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.mkdtemp(prefix="ff-v9-listen-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 11, 18, 15, 30)))
        hub.einstellungen_aendern({"meintag": MEINTAG})
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        p = sync_playwright().start()
        self.addCleanup(p.stop)
        self.browser = p.chromium.launch()
        self.addCleanup(self.browser.close)

    def seite(self, schema):
        s = self.browser.new_context(viewport={"width": 375, "height": 820}, bypass_csp=True, color_scheme=schema).new_page()
        s.goto(URL + "/eltern.html")
        s.fill("input", PIN)
        s.keyboard.press("Enter")
        s.wait_for_selector(".eh-inhalt")
        return s

    def pruefe(self, m, mindestens):
        self.assertGreaterEqual(m["zahl"], mindestens)
        self.assertEqual(m["ohneRand"], 0)
        self.assertTrue(m["abstaende"])
        self.assertGreaterEqual(min(m["abstaende"]), 8)
        self.assertEqual(m["kopfGleichFlaeche"], 0)
        self.assertEqual(m["linienGleich"], 0)
        self.assertEqual(m["raus"], [])
        self.assertEqual(len(set(m["kreuze"])), 1, m["kreuze"])
        self.assertLessEqual(m["quer"], 0)

    def test_jeder_eintrag_ist_ein_block(self):
        for schema in ("light", "dark"):
            with self.subTest(schema):
                s = self.seite(schema)
                s.evaluate("location.hash = '#meintag/aufgaben'")
                s.wait_for_selector(".eh-eintrag.spalte")
                self.pruefe(s.evaluate(MESSEN), 3)
                s.evaluate("location.hash = '#meintag/meintag'")
                s.wait_for_selector(".eh-mt-gruppe")
                s.evaluate("document.querySelectorAll('.eh-mt-gruppe').forEach((x) => { x.open = true; })")
                self.pruefe(s.evaluate(MESSEN), 6)
                einzug = s.evaluate("""() => { const l = document.querySelector('.eh-meintag > .eh-liste'), k = l.closest('.eh-mt-gruppe');
                    return [l.getBoundingClientRect().left - k.getBoundingClientRect().left, parseFloat(getComputedStyle(l).borderLeftWidth),
                            getComputedStyle(l.firstElementChild).backgroundColor !== getComputedStyle(k).backgroundColor]; }""")
                self.assertGreater(einzug[0], 5)
                self.assertGreaterEqual(einzug[1], 2)
                self.assertTrue(einzug[2])


if __name__ == "__main__":
    unittest.main()
