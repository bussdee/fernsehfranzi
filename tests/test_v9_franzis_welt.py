"""v9: Franzis Welt - Begrüßung nach Tag und Uhrzeit, passende Vorschläge, normales Menü, Wege aus der Wohnung."""
import json
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))

import test_v9_oberflaeche as basis  # noqa: E402

GEWAEHLT = basis.GEWAEHLT
MODUL = """async ([wann, tag, frei, zuletzt, neu]) => { const m = await import('/js/welt.js'), jetzt = new Date(wann);
  return { ...m.begruessung(jetzt, tag), ziele: m.vorschlaege({ jetzt, tag, frei: (id) => frei.includes(id), zuletzt: zuletzt.map((id) => ({ id, name: id })), neu, symbol: () => '⭐' }).map((v) => v[2]) }; }"""


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
class FranzisWelt(basis.AmFernseher):
    """Nutzt nur den Aufbau der Oberflächen-Tests, nicht deren Fälle."""
    for _name in [n for n in dir(basis.AmFernseher) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def foto(self, s, name):
        if os.environ.get("FF_FOTOS"):
            s.wait_for_timeout(600)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], name + ".png"))

    def test_begruessung_und_vorschlaege(self):
        s = self.seite("franzis-welt")
        alle = ["spiel-meintag", "gute-nacht", "spiel-bassabenteuer", "spiel-vier", "spiel-garten", "spiel-nachrichten"]
        tag = {"kalender": {"heute": "2026-11-18", "bald": [{"datum": "2026-11-18", "ereignisse": [
            {"titel": "Schwimmen", "zeit": "09:00", "art": "termin"}, {"titel": "Oma kommt", "zeit": "17:30", "art": "termin"}]}]},
               "meintag": {"aktiv": True, "routinen": [{"name": "Morgen", "zeit": "07:00", "geschafft": True}, {"name": "Abend", "zeit": "18:30"}]}}
        ruf = lambda wann, t=tag, frei=alle, zuletzt=("spiel-vier",), neu=0: s.evaluate(MODUL, [wann, t, list(frei), list(zuletzt), neu])  # noqa: E731
        m = ruf("2026-11-18T15:00:00")
        self.assertEqual((m["gruss"], m["heute"]), ("Hallo", "Heute um 17:30 Uhr: Oma kommt"), "Vergangenes wird nicht mehr genannt")
        self.assertEqual(m["ziele"], ["spiel-vier", "spiel-bassabenteuer", "spiel-garten"])
        m = ruf("2026-11-18T19:00:00", neu=2)
        self.assertEqual((m["gruss"], m["heute"]), ("Guten Abend", ""))
        self.assertEqual(m["ziele"], ["spiel-nachrichten", "spiel-meintag", "gute-nacht"], "Post und fällige Routine zuerst")
        self.assertEqual(ruf("2026-12-24T09:00:00", None)["gruss"], "Fröhliche Weihnachten")
        self.assertEqual(ruf("2026-11-18T19:00:00", None, frei=["spiel-vier"])["ziele"], ["spiel-vier"], "Gesperrtes wird nie vorgeschlagen")
        geburtstag = {"kalender": {"heute": "2026-11-18", "bald": [{"datum": "2026-11-18", "ereignisse": [{"id": "kind-geburtstag", "titel": "Mein Geburtstag", "art": "geburtstag"}]}]}}
        self.assertEqual(ruf("2026-11-18T09:00:00", geburtstag)["gruss"], "Alles Gute zum Geburtstag")
        self.assertEqual(self.fehler, [])

    def test_normales_menue_mit_pfeilen(self):
        s = self.seite("franzis-welt")
        s.wait_for_selector("#welt .wege")
        self.assertIn("Oma kommt", s.inner_text(".sprech"))
        self.foto(s, "welt")
        wege = s.evaluate("() => [...document.querySelectorAll('.weg')].map((k) => k.dataset.id)")
        for weg in ("weg-tag", "weg-familie", "weg-ruhe"):
            self.assertIn(weg, wege)
        self.tasten(s, "ArrowDown")
        self.assertIn(s.evaluate(GEWAEHLT), wege)
        gesehen = {s.evaluate(GEWAEHLT)}
        for _ in wege[1:]:
            self.tasten(s, "ArrowRight")
            gesehen.add(s.evaluate(GEWAEHLT))
        self.assertEqual(gesehen, set(wege), "alle mit Pfeilen erreichbar")
        ziel = s.evaluate(GEWAEHLT)
        self.tasten(s, "Enter")
        s.wait_for_selector("#welt", state="detached")
        self.assertEqual(s.evaluate("() => FernsehFranzi.zustand.ordner"), ziel[4:])
        self.tasten(s, "Escape")
        self.assertEqual(s.evaluate(GEWAEHLT), ziel, "STOP führt genau dorthin zurück")
        self.assertEqual(self.fehler, [])

    def test_jeder_gegenstand_auch_im_menue(self):
        """Was ein Ding der Wohnung öffnet, geht auch über eine Tür oder das Menü."""
        s = self.seite("franzis-welt", vorher=lambda h: h.familie.nachricht("Essen ist fertig!", bleibt=False))
        menue = set(s.evaluate("() => [...document.querySelectorAll('.weg, .tuer')].map((k) => k.dataset.id.replace(/^(weg|tuer)-/, ''))"))
        menue = {{"spielen": "spiele"}.get(x, x) for x in menue}
        s.wait_for_function("() => FernsehFranzi.zustand.meldungenAnzahl === 1")
        s.locator("[data-id=tuer-wohnung]").click()
        s.wait_for_selector("#welt.wohnung")
        self.assertEqual(s.inner_text("[data-id=ding-post] .ding-neu"), "1")
        self.foto(s, "wohnung")
        dinge = [d for d in s.evaluate("() => [...document.querySelectorAll('.ding')].map((k) => k.dataset.id)") if d != "ding-franzi"]
        self.assertGreaterEqual(len(dinge), 8)
        falsch = []
        for ding in dinge:
            s.locator("[data-id=%s]" % ding).click()
            s.wait_for_function("() => FernsehFranzi.zustand.overlay || FernsehFranzi.zustand.ordner !== 'wohnung' || document.querySelector('#hinweis.zeigen')")
            app = s.evaluate("() => FernsehFranzi.zustand.overlay?.id || ''")
            bereich = s.evaluate("() => FernsehFranzi.zustand.ordner")
            if not app and bereich != "wohnung" and bereich not in menue and s.locator("#reihen .kachel").count():
                falsch.append((ding, bereich))
            for _ in range(5):
                if s.evaluate("() => FernsehFranzi.zustand.ordner === 'wohnung' && !FernsehFranzi.zustand.overlay"):
                    break
                self.tasten(s, "Escape")
            s.wait_for_selector("#welt.wohnung")
        self.assertEqual(falsch, [])
        self.assertEqual(self.fehler, [])

    def test_kein_text_ueberlappt(self):
        s = self.seite("franzis-welt", mehrere=True)
        kaesten = json.loads(s.evaluate("""() => JSON.stringify(['.sprech', '.marken', '.tueren', '.wege', '#welt > .b-hilfe'].map((q) => { const r = document.querySelector(q).getBoundingClientRect(); return [q, r.left, r.top, r.right, r.bottom]; }))"""))
        for i, a in enumerate(kaesten):
            self.assertTrue(a[1] >= 0 and a[2] >= 0 and a[3] <= 1280 and a[4] <= 720, a)
            for b in kaesten[i + 1:]:
                self.assertFalse(a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4], (a[0], b[0]))
        self.assertEqual(s.evaluate("() => [...document.querySelectorAll('.weg span')].filter((k) => k.scrollWidth > k.clientWidth + 1).map((k) => k.textContent)"), [])


if __name__ == "__main__":
    unittest.main()
