"""9.0.1: Texte passen an ihren Platz und bleiben lesbar - gemessen am Fernseher (1280×720) in jeder Größe der eigenen Ansicht."""
import os
import re
import sys
import unittest
from datetime import date

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kalender  # noqa: E402
import test_v9_oberflaeche as ob  # noqa: E402

# Namen, die gekürzt sind, und Texte, die unten aus ihrer Kachel ragen
ZU_GROSS = """() => [...document.querySelectorAll('.b-wurzel .kachel')].filter((k) => k.offsetParent).flatMap((k) => {
  const kr = k.getBoundingClientRect(), n = k.querySelector('.name'), aus = [];
  if (n && (n.scrollWidth > n.clientWidth + 1 || n.scrollHeight > n.clientHeight + 4)) aus.push('gekürzt: ' + n.textContent);
  for (const t of k.querySelectorAll('.name, .zusatz, .grund')) { const r = t.getBoundingClientRect();
    if (r.height && (r.bottom > kr.bottom + 1 || r.top < kr.top - 1)) aus.push('ragt heraus: ' + t.textContent); }
  return aus; })"""
HELL = """(wahl) => { const e = document.querySelector(wahl), c = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const l = (f) => { c.clearRect(0, 0, 1, 1); c.fillStyle = f; c.fillRect(0, 0, 1, 1);
    const [r, g, b] = [...c.getImageData(0, 0, 1, 1).data].map((x) => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
    return .2126 * r + .7152 * g + .0722 * b; };
  const s = getComputedStyle(e), a = l(s.color), b = l(s.backgroundColor); return (Math.max(a, b) + .05) / (Math.min(a, b) + .05); }"""


def leuchten(hexfarbe):
    teile = [int(hexfarbe[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in teile)
    return .2126 * r + .7152 * g + .0722 * b


def kontrast(a, b):
    a, b = leuchten(a), leuchten(b)
    return (max(a, b) + .05) / (min(a, b) + .05)


class Vorfreude(unittest.TestCase):
    def test_heiligabend_zaehlt_nicht_schon_das_naechste_jahr(self):
        fest = lambda t: [{"art": "fest", "titel": t, "symbol": "🎄"}]                                   # noqa: E731
        tage = {"2026-12-24": fest("Weihnachten"), "2026-12-31": fest("Silvester"), "2027-12-24": fest("Weihnachten")}
        self.assertEqual([x["titel"] for x in kalender.countdowns(tage, date(2026, 12, 24))], ["Silvester"])
        self.assertIn("Weihnachten", [x["titel"] for x in kalender.countdowns(tage, date(2027, 6, 1))])


class ElternFarben(unittest.TestCase):
    def test_hell_ist_lesbar(self):
        with open(os.path.join(REPO, "web", "css", "eltern.css"), encoding="utf-8") as d:
            css = d.read()
        werte = dict(re.findall(r"--([a-z0-9-]+): (#[0-9a-f]{6})", re.search(r":root \{ --bg: #f2f4f8.*?\}", css, re.S).group(0)))
        for name in ("text", "leise", "akzent", "warn-text", "schlecht"):
            for grund in ("bg", "flaeche", "flaeche-2"):
                self.assertGreaterEqual(kontrast(werte[name], werte[grund]), 4.5, (name, grund))


@unittest.skipIf(ob.sync_playwright is None, "Playwright fehlt – make venv")
class AmBildschirm(ob.AmFernseher):
    """Nutzt nur die Helfer der Oberflächen-Tests (deren eigene Tests laufen dort)."""

    def eigen(self, **mehr):
        def vorher(hub):
            hub.einstellungen["startseite"] = {
                "ansicht": "eigen", "thema": "rockband",
                "lieblinge": ["spiel-malen", "spiel-nachrichten", "spiel-konto", "spiel-vier", "spiel-musikstudio", "spiel-memory"],
                "eigen": dict({"farbe": "lila", "form": "eckig", "groesse": "mittel", "spalte": "links", "szene": "mittel",
                               "infos": ["bass", "kalender", "vorfreude"]}, **mehr)}
        return self.seite("eigen", vorher=vorher)

    def test_kein_name_wird_gekuerzt(self):
        for groesse in ("klein", "mittel", "gross"):
            for spalte in ("links", "aus"):
                with self.subTest(groesse=groesse, spalte=spalte):
                    s = self.eigen(groesse=groesse, spalte=spalte)
                    s.wait_for_selector(".b-wurzel .kachel")
                    s.wait_for_timeout(300)
                    self.assertEqual(s.evaluate("() => document.body.dataset.groesse"), groesse)
                    self.assertEqual(s.evaluate(ZU_GROSS), [])

    def test_eigene_farbe_gilt_auch_auf_aelteren_seiten(self):
        s = self.eigen()
        s.wait_for_selector(".b-wurzel .kachel")
        self.assertEqual(*s.evaluate("""() => { const o = document.createElement('div'); o.style.color = 'var(--akzent)';
            const p = document.createElement('div'); p.style.color = 'var(--eigen)'; document.body.append(o, p);
            return [getComputedStyle(o).color, getComputedStyle(p).color]; }"""))

    def test_gewaehltes_fach_im_postfach_ist_lesbar(self):
        s = self.eigen()
        s.wait_for_selector(".b-wurzel .kachel")
        s.evaluate("() => document.querySelector('[data-id=\"spiel-nachrichten\"]').click()")
        s.wait_for_selector(".postfach .pf-fach")
        s.keyboard.press("ArrowDown")
        s.wait_for_selector(".postfach .pf-fach.gewaehlt")
        s.wait_for_timeout(400)
        self.assertGreaterEqual(s.evaluate(HELL, ".postfach .pf-fach.gewaehlt"), 4.5)


for _name in [n for n in dir(ob.AmFernseher) if n.startswith("test")]:
    setattr(AmBildschirm, _name, None)                       # geerbte Tests nicht doppelt laufen lassen

if __name__ == "__main__":
    unittest.main()
