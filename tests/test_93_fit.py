"""9.3: Fit mit Franzi - Kurse zum Mitturnen und Regenbogen-Teller: Server und Fernseher."""
import os
import re
import unittest
from datetime import timedelta

import test_92_spiele as basis
from fernsehfranzi import franzi as basis_franzi
from fernsehfranzi import fit, rechte

DATEN = os.path.join(basis.REPO, "web", "js", "spiele", "fit-daten.js")


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)
        self.f = self.hub.fit

    def test_kurse_gehen_nach_und_nach_auf(self):
        self.assertEqual([k["id"] for k in self.f.stand()["kurse"] if k["frei"]], ["munter", "tiere"])
        with self.assertRaises(ValueError):
            self.f.geschafft("meister")
        vorher, neue, dinge = self.hub.diamanten.verfuegbar, [], []
        for tag in range(25):
            a = self.f.geschafft("munter")
            b = self.f.geschafft("tiere")
            self.assertEqual((a["diamanten"], b["diamanten"], b["trainingstage"]), (fit.KURS_DIAMANTEN, 0, tag + 1))
            neue += [a["neuer_kurs"]] if a["neuer_kurs"] else []
            dinge += [n["ding"]["id"] for n in a["neu"] + b["neu"] if n["ding"]]
            self.hub.uhr.jetzt += timedelta(days=1)
        self.assertEqual(len(neue), 8)
        self.assertEqual(dinge, ["spielzeug-huepfball", "moebel-trampolin", "moebel-fitpokal"])
        self.assertTrue(all(k["frei"] for k in self.f.stand()["kurse"]))
        self.assertGreaterEqual(self.hub.diamanten.verfuegbar - vorher, 50)

    def test_regenbogen(self):
        a = self.f.essen("apfel")
        self.assertEqual((a["erstes_mal"], a["voll"], a["teller"]), (True, False, ["apfel"]))
        a = self.f.essen("apfel")
        self.assertEqual((a["teller"], a["probiert"]), ([], ["apfel"]), "wieder herunter, probiert bleibt")
        for s in ("tomate", "mais", "gurke", "pflaume"):
            a = self.f.essen(s)
        self.assertFalse(a["voll"])
        a = self.f.essen("kartoffel")
        self.assertEqual((a["voll"], a["diamanten"], a["regenbogen"]), (True, 3, 1))
        self.assertFalse(self.f.essen("nuss")["voll"], "einmal in der Woche")
        self.hub.uhr.jetzt += timedelta(days=7)
        self.assertEqual((self.f.stand()["teller"], self.f.stand()["regenbogen_woche"]), ([], False))
        with self.assertRaises(ValueError):
            self.f.essen("pommes")

    def test_inhalte_passen_zusammen(self):
        with open(DATEN, encoding="utf-8") as f:
            text = f.read()
        bewegung, rest = text.split("export const UEBUNGEN = {")
        uebungen, rest = rest.split("export const LIED")
        da = set(re.findall(r"^  (\w+): (?:\[|beide)", bewegung, re.M))
        kurse = dict(re.findall(r"^  (\w+): (\[\[.*\]\]),$", uebungen, re.M))
        self.assertEqual(set(kurse), set(fit.KURSE))
        benutzt = set()
        for k, zeile in kurse.items():
            u = re.findall(r'\["(\w+)", "[^"]+", "[^"]+", (\d+)\]', zeile)
            self.assertEqual(len(u), 5, k)
            self.assertLessEqual({b for b, _ in u}, da, k)
            benutzt |= {b for b, _ in u}
        self.assertGreaterEqual(len(benutzt), 38)
        self.assertEqual(set(re.findall(r'^  (\w+): \["', rest, re.M)), set(fit.SPEISEN))

    def test_rechte(self):
        self.assertEqual(rechte.ROUTEN[("POST", "/api/fit/geschafft")], "spielen")


@unittest.skipUnless(basis.sync_playwright, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten"))
    P = "FernsehFranzi.zustand.overlay.pruefen()"

    def test_mitturnen(self):
        s = self.seite
        self.oeffne("spiel-fit", ".fit-kurs")
        s.wait_for_timeout(500)
        self.foto("fit-start")
        self.assertEqual(s.locator(".fit-kurs.zu").count(), 8)
        self.tasten("Enter")
        s.wait_for_selector(".fit-ring")
        s.wait_for_function("(() => { const c = document.querySelector('.fit-buehne canvas'); return c.getContext('2d').getImageData(550, 500, 1, 1).data[3] > 0; })()")
        s.wait_for_timeout(700)
        self.foto("fit-bereit")
        s.evaluate(self.P + ".spring(4)")
        for i in range(3):
            s.wait_for_timeout(310)
            self.foto("fit-hampeln-%d" % i)
        self.tasten("Enter")
        s.wait_for_selector(".fit-pause", state="visible")
        self.foto("fit-pause")
        rest = s.evaluate(self.P + ".stand().rest")
        s.wait_for_timeout(1300)
        self.tasten("Enter")
        self.assertGreaterEqual(s.evaluate(self.P + ".stand().rest"), rest - 1, "in der Pause läuft keine Zeit")
        s.evaluate(self.P + ".ende()")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(900)
        self.foto("fit-fertig")
        self.assertEqual(self.hub.fit.stand()["trainingstage"], 1)
        self.tasten("Enter")
        s.wait_for_selector(".fit-kurs.heute")
        self.assertEqual(s.locator(".fit-kurs.zu").count(), 7, "Ruhig werden ist offen")
        self.assertEqual(s.locator(".fit-woche .da").count(), 1)
        self.tasten("Enter")
        s.wait_for_selector(".fit-ring")
        self.tasten("Escape")
        s.wait_for_selector(".fit-kurs")
        self.tasten("Escape")
        s.wait_for_selector(".fit", state="detached")

    def test_kleidung_und_stufen(self):
        """Franzi turnt in ihrer Kleidung, in jeder Animationsstufe; nach dem Schließen ist keine Leinwand mehr belegt"""
        s, h = self.seite, self.hub
        h.franzi_zustand = basis_franzi.neu(h.uhr())
        z = h.franzi_zustand
        for stufe, kleid in (("aus", ["kleid-gold", "kleid-krone", "kleid-brille", "kleid-schal"]), ("sparsam", ["kleid-blau", "kleid-zauberhut", "kleid-taucher", "kleid-blume"]),
                             ("hoch", ["kleid-lila", "kleid-muetze", "kleid-rundbrille", "kleid-schleife"])):
            with self.subTest(stufe):
                z["besitz"] = list(dict.fromkeys(z["besitz"] + kleid))
                z["angezogen"] = kleid
                s.goto(basis.URL + "/")
                s.reload()
                s.wait_for_selector(".kachel")
                s.evaluate("(a) => { document.documentElement.dataset.animation = a; window.alleC ??= []; const e = document.createElement.bind(document); document.createElement = (n, x) => { const r = e(n, x); if (n === 'canvas') window.alleC.push(r); return r; }; }", stufe)
                self.oeffne("spiel-fit", ".fit-kurs")
                self.tasten("Enter")
                s.wait_for_selector(".fit-ring")
                s.wait_for_timeout(900)
                s.evaluate(self.P + ".spring(4)")
                s.wait_for_timeout(700)
                self.foto("fit-kleid-" + stufe)
                self.tasten("Escape")
                s.wait_for_selector(".fit-kurs")
                self.tasten("Escape")
                s.wait_for_selector(".fit", state="detached")
                s.wait_for_timeout(300)
                self.assertEqual(s.evaluate("window.alleC.filter((c) => !c.isConnected && c.width * c.height > 90000).map((c) => [c.width, c.height])"), [])

    def test_teller(self):
        s = self.seite
        for x in ("mais", "gurke", "pflaume", "kartoffel"):
            self.hub.fit.essen(x)
        self.oeffne("spiel-fit", ".fit-teller-tuer")
        s.click(".fit-teller-tuer")
        s.wait_for_selector(".fit-speise")
        s.wait_for_timeout(500)
        self.foto("fit-teller")
        zu = s.evaluate("""() => [...document.querySelectorAll('.fit-speise span, .fit-reihe h3')].filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent)""")
        self.assertEqual(zu, [])
        s.click("text=Kürbis")
        s.wait_for_selector("text=mehr als eine Tonne")
        self.tasten("ArrowUp", "Enter")
        s.wait_for_selector("text=Regenbogen voll!")
        s.wait_for_timeout(900)
        self.foto("fit-voll")
        self.tasten("Enter")
        s.wait_for_selector(".ab-karte", state="detached")
        self.foto("fit-teller-voll")
        self.tasten("Escape", "Escape")
        s.wait_for_selector(".fit", state="detached")
