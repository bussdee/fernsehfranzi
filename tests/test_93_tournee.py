"""9.3: Franzis Band-Tournee - jeder Song ein Konzert, zwölf Orte, höchstens ein neuer am Tag."""
import unittest
from datetime import timedelta

import test_92_spiele as basis
from fernsehfranzi import abenteuer, rechte, tournee


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)
        self.t = self.hub.tournee

    def spiel(self, song="band-b1", treffer=80, anzahl=100):
        return self.t.konzert({"song": song, "treffer": treffer, "anzahl": anzahl})

    def test_ein_ort_am_tag_bis_ins_stadion(self):
        a = self.spiel()
        self.assertEqual((a["fans"], a["geschafft"], a["ort"], a["hier"]), (25 + 64, None, 0, 89))
        b = self.spiel("lied-2")
        self.assertEqual((b["geschafft"], b["ort"], b["orte"][0]["da"]["song"]), (0, 1, "lied-2"))
        for i in range(6):
            c = self.spiel("s%d" % i, 100)
        self.assertEqual((c["ort"], c["hier"], c["morgen"]), (1, c["noetig"], True))
        tage, dinge = 1, []
        while self.t.stand()["ort"] < 12:
            self.hub.uhr.jetzt += timedelta(days=1)
            tage += 1
            for i in range(3):                                                # drei ordentliche Songs am Tag
                dinge += [n["ding"]["id"] for n in self.spiel("s%d" % i, 60)["neu"] if n["ding"]]
        self.assertEqual(dinge, ["moebel-tourkoffer", "moebel-bandposter", "moebel-goldplatte", "moebel-tourbus"])
        self.assertTrue(14 <= tage <= 40, tage)
        self.assertEqual(self.hub.familie.zustand["erfolge"]["tournee"], 12)
        ende = self.spiel()
        self.assertEqual((ende["ort"], ende["noetig"], ende["geschafft"], ende["morgen"]), (12, 0, None, False))

    def test_wiederholung_kurzes_lied_und_nur_laufen_lassen(self):
        self.assertEqual([self.spiel("x")["fans"] for _ in range(3)], [89, 89, 45])
        self.assertEqual(self.spiel("kurz", 16, 16)["fans"], 53)
        self.assertEqual(self.spiel("still", 0, 200)["fans"], 5)
        for falsch in ({}, {"song": "a", "treffer": 5, "anzahl": 0}, {"song": "a", "treffer": 9, "anzahl": 3}, {"song": "", "treffer": 1, "anzahl": 3}):
            with self.assertRaises(ValueError):
                self.t.konzert(falsch)

    def test_rechte_und_ziele(self):
        self.assertEqual(rechte.ROUTEN[("POST", "/api/tournee/konzert")], "spielen")
        self.assertEqual(sorted(abenteuer.MEILENSTEINE["tournee"]), ["ort-12", "ort-3", "ort-6", "ort-9"])
        self.assertEqual(len(tournee.ORTE), 12)


@unittest.skipUnless(basis.sync_playwright, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten"))

    def test_karte_und_ergebniszeile(self):
        s, t = self.seite, self.hub.tournee
        s.goto("about:blank")
        s.goto(basis.URL + "/#spiel-bassabenteuer")
        s.wait_for_selector(".ba-karte")
        s.wait_for_selector("text=Kinderzimmer: 0 von 90 Fans")
        self.foto("bass-menue")
        s.locator(".ba-karte", has_text="Band-Tournee").click()
        s.wait_for_selector(".to-ort.jetzt.gewaehlt[data-ort=zimmer]")
        self.foto("tournee-anfang")
        self.assertEqual(s.evaluate("""() => [...document.querySelectorAll('.to-ort')].filter((k) => { const b = k.getBoundingClientRect(); return !k.contains(document.elementFromPoint(b.x + b.width / 2, b.y + b.height * .9)); }).map((k) => k.dataset.ort)"""), [], "Kein Ort liegt unter der Tafel")
        weg = []
        for k in ("ArrowRight", "ArrowRight", "ArrowRight", "ArrowRight", "ArrowUp", "ArrowUp", "ArrowLeft", "ArrowLeft", "ArrowLeft", "ArrowDown", "ArrowDown"):
            self.tasten(k)
            weg.append(s.get_attribute(".to-ort.gewaehlt", "data-ort"))
        self.assertEqual(weg[:4], ["garage", "schulhof", "geburtstag", "strand"], weg)
        self.assertEqual((weg[5], weg[8], weg[10]), ("stadion", "vulkan", "zimmer"), weg)
        self.tasten("Escape")
        s.wait_for_selector(".ba-karte")
        for i in range(7):
            for j in range(3):
                t.konzert({"song": "s%d" % j, "treffer": 95, "anzahl": 100})
            self.hub.uhr.jetzt += timedelta(days=1)
        s.locator(".ba-karte", has_text="Band-Tournee").click()
        s.wait_for_selector(".to-ort.da")
        s.wait_for_function("[...document.querySelectorAll('.to-karte img')].every((b) => b.naturalWidth > 0)")
        self.assertEqual(s.locator(".to-ort.da").count(), t.stand()["ort"])
        self.foto("tournee-unterwegs")
        self.tasten("ArrowRight")
        self.foto("tournee-gerockt")
        self.assertEqual(s.evaluate("""() => { const r = document.querySelector('.to-karte').getBoundingClientRect(); return [...document.querySelectorAll('.to-karte *')].filter((e) => { const b = e.getBoundingClientRect(); return b.width && (b.left < r.left - 2 || b.right > r.right + 2 || b.bottom > r.bottom + 2); }).map((e) => e.className); }"""), [])
        s.evaluate("""async () => { const T = await import('/js/spiele/tournee.js'), G = await import('/js/gemeinsam.js');
          const z = T.konzertZeile({ sende: G.sende }, { linie: 'neu', nr: 'neu' }, { treffer: 50, schlaege: Array(60).fill({ spielen: true }) }); const d = document.createElement('div'); d.className = 'ba-seite'; d.append(z.zeile); document.querySelector('.to-karte').replaceWith(d); }""")
        s.wait_for_selector(".to-zeile:not([hidden])")
        self.foto("tournee-zeile")
        self.assertEqual(self.fehler, [])
        self.tasten("Enter")
        s.wait_for_selector(".bb-seite, .ba-sagt")


if __name__ == "__main__":
    unittest.main()
