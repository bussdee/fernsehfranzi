"""9.3: Diamanten gegen Zeit, Andenken in allen Spielen, Retro-Abzeichen mit Wirkung."""
import json
import os
import threading
import unittest
import urllib.request
from datetime import datetime
from unittest import mock

import test_92_spiele as basis
from fernsehfranzi import abenteuer, abzeichen, franzi, web, zeittausch

REPO = basis.REPO


class Tausch(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)
        self.hub.diamanten_geben(40, "Test", "test", "t:1")

    def an(self, **mehr):
        self.hub.einstellungen_aendern({"zeittausch": dict(zeittausch.VORGABE, an=True, **mehr)})

    def test_ab_werk_aus(self):
        self.assertFalse(self.hub.zeittausch.an())
        self.assertNotIn("zeit", self.hub.laden.regale_da())
        with self.assertRaises(ValueError):
            self.hub.zeittausch.tauschen("gaming", 5)

    def test_tauschen_bis_zur_tagesgrenze(self):
        self.an()
        t, hub, jetzt = self.hub.zeittausch, self.hub, self.hub.uhr()
        self.assertEqual([k["id"] for k in next(r for r in hub.laden.uebersicht()["regale"] if r["id"] == "zeit")["karten"]], ["gaming", "multimedia"])
        vorher, geld = hub.konto.rest_s(jetzt, {"id": "spiel-memory", "zeit": "gaming"}), hub.diamanten.verfuegbar
        t.tauschen("gaming", 5, "anfrage-1")
        t.tauschen("gaming", 5, "anfrage-1")                                  # dieselbe Anfrage noch einmal
        self.assertEqual(hub.konto.rest_s(jetzt, {"id": "spiel-memory", "zeit": "gaming"}), vorher + 15 * 60)
        self.assertEqual(hub.diamanten.verfuegbar, geld - 5)
        with self.assertRaisesRegex(ValueError, "Preis hat sich"):
            t.tauschen("multimedia", 4)
        t.tauschen("multimedia", 5)
        with self.assertRaisesRegex(ValueError, "Morgen"):
            t.tauschen("gaming", 5)
        self.assertEqual((t.heute(jetzt), hub.diamanten.verfuegbar), (30, geld - 10))
        self.assertTrue(t.karten()[0]["nein"])

    def test_zu_wenig_diamanten_und_ohne_grenze(self):
        self.an(preis=50, max_tag=180)
        rest = self.hub.konto.zustand.get("tausch")
        with self.assertRaises(ValueError):
            self.hub.zeittausch.tauschen("gaming", 50)
        self.assertEqual(self.hub.konto.zustand.get("tausch"), rest)
        self.hub.konto.heute_ohne_limit(self.hub.uhr())
        with self.assertRaisesRegex(ValueError, "keine Grenze"):
            self.hub.zeittausch.tauschen("gaming", 50)

    def test_nicht_in_der_sperrzeit(self):
        self.an()
        with mock.patch.object(self.hub, "_sperre_info", lambda jetzt: {"jetzt": True, "name": "Bettzeit", "uhr": "07:00"}):
            with self.assertRaisesRegex(ValueError, "Bettzeit"):
                self.hub.zeittausch.tauschen("gaming", 5)

    def test_pruefung(self):
        for falsch in ({"an": 1}, {"minuten": 0}, {"arten": ["alle"]}, {"preis": True}, {"x": 1}):
            with self.assertRaises(ValueError):
                zeittausch.pruefe(falsch)


class Andenken(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)

    def test_jedes_spiel_hat_ziele(self):
        spiele = {w[2] for w in abenteuer.WEITERE.values()} | {"spiel-" + s for s in abenteuer.SPIELE}
        from fernsehfranzi import kern
        gaming = {a["id"] for a in kern.SPIELZIMMER if a.get("zeit") == "gaming"}
        self.assertGreater(len(gaming), 8)
        self.assertLessEqual(gaming, spiele)
        kennungen = {k[0] for k in franzi.KATALOG}
        for ziele in abenteuer.MEILENSTEINE.values():
            for n, ding, text in ziele.values():
                self.assertTrue(n > 0 and text and (not ding or ding in kennungen))
                self.assertTrue(not ding or os.path.isfile(os.path.join(REPO, "web", "bilder", "dinge", ding + ".png")), ding)

    def test_erfolg_bringt_andenken_genau_einmal(self):
        h = self.hub
        h.familie.erfolg("vier", 8)
        neu = h.abenteuer.aus_erfolg("vier")
        self.assertEqual([x["ding"]["id"] for x in neu], ["moebel-viererspiel", "moebel-drachenei"])
        self.assertEqual(h.abenteuer.aus_erfolg("vier"), [])
        self.assertIn("moebel-drachenei", h.franzi_zustand["besitz"])
        for _ in range(4):
            h.familie.erfolg("karaoke", 1)
        self.assertEqual(h.abenteuer.aus_erfolg("karaoke"), [])
        h.familie.erfolg("karaoke", 1)
        self.assertEqual(len(h.abenteuer.aus_erfolg("karaoke")), 1)
        s = h.abenteuer.sammlung(alles=True)
        self.assertEqual((s["da"], len(s["spiele"])), (3, len(abenteuer.MEILENSTEINE)))

    def test_retro_abzeichen(self):
        h, a = self.hub, self.hub.retro_welt.abzeichen
        a._schreibe_wahl(aktiv=True, name="Test", token="t" * 16, webkey="w" * 20)
        liste = [{"AchievementID": 1, "Title": "Erster Sprung", "GameTitle": "Kobold", "Date": "2026-12-01 10:00:00"}]
        a._api = lambda name, webkey, **w: list(liste) if "Recent" in name else {"Results": []}
        vorher = h.diamanten.verfuegbar
        a.holen()                                                             # der erste Abruf: Altes bringt keine Diamanten je Abzeichen, aber das Andenken
        self.assertEqual(a.fehler, "")
        self.assertIn("moebel-konsole", h.franzi_zustand["besitz"])
        self.assertEqual(h.diamanten.verfuegbar, vorher + 2)
        liste += [{"AchievementID": i, "Title": "T%d" % i, "GameTitle": "Kobold", "Date": "2026-12-30 10:00:%02d" % i} for i in range(2, 11)]
        a.holen()
        self.assertEqual(h.diamanten.verfuegbar, vorher + 2 + 5 + 4)            # 5 am Tag, dazu der Pokal für zehn
        self.assertIn("moebel-pixelpokal", h.franzi_zustand["besitz"])
        a.holen()
        self.assertEqual(h.diamanten.verfuegbar, vorher + 11)
        self.assertNotIn("w" * 20, json.dumps(a.letzte()))

    def test_keine_abkuerzung_ueber_das_netz(self):
        self.assertIn("abzeichen", abenteuer.AUS_ERFOLG["retro"][0])


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(basis.port_frei(basis.PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten"))

    def test_andenken_karte_und_sammlung(self):
        s = self.seite
        a = s.evaluate("""() => fetch('/api/erfolg', { method: 'POST', headers: { 'Content-Type': 'application/json', ...window.__k }, body: JSON.stringify({ art: 'bilder', wert: 99 }) }).then((r) => r.status)""")
        self.assertGreaterEqual(a, 400, "Bilder zählt der Server")
        s.evaluate("""async () => { const S = await import('/js/spiele/spielstand.js'), G = await import('/js/gemeinsam.js'); S.erfolg({ sende: G.sende }, 'memory-gross', 1); }""")
        s.wait_for_selector(".sp-andenken img")
        s.wait_for_function("document.querySelector('.sp-andenken img').naturalWidth > 0")
        s.wait_for_timeout(700)
        self.foto("andenken-karte")
        self.hub.familie.erfolg("huepfen", 12)
        self.hub.abenteuer.aus_erfolg("huepfen")
        self.oeffne("spiel-konto", ".kt-flaeche .ue-karte, .kt-flaeche.ue")
        s.wait_for_selector("text=Andenken")
        s.locator(":text-is('Andenken')").first.click()
        s.wait_for_selector(".kt-an-karte")
        for _ in range(60):
            if s.inner_text(".kt-an-kopf b") == "Franzi hüpft":
                break
            self.tasten("ArrowDown")
        self.assertEqual(s.locator(".kt-an-karte.da").count(), 2)
        s.wait_for_timeout(500)
        self.foto("andenken-sammlung")
        self.tasten("ArrowUp", "ArrowRight")
        s.wait_for_timeout(300)
        self.foto("andenken-offen")
        self.tasten("Escape")
        s.wait_for_selector(".kt-flaeche.ue")

    def test_jubelkarte_mit_mitbringsel(self):
        """Der Fehler aus 9.2: Mit einem Mitbringsel brach die Jubel-Karte der großen Spiele ab."""
        s = self.seite
        s.evaluate("""async () => { const A = await import('/js/spiele/abenteuer.js');
          A.feier(document.body, { titel: 'Geschafft', neu: [{ text: '6 Tiere gerettet', diamanten: 2, ding: { id: 'spielzeug-fuchs', name: 'Plüschfuchs' } }], knoepfe: [['Weiter', () => {}]] }); }""")
        s.wait_for_function("document.querySelector('.ab-gewinn img')?.naturalWidth > 0")
        self.foto("jubelkarte")

    def test_shop_tauscht_zeit(self):
        s, h = self.seite, self.hub
        h.diamanten_geben(12, "Test", "test", "t:2")
        h.einstellungen_aendern({"zeittausch": dict(zeittausch.VORGABE, an=True)})
        s.goto(basis.URL + "/")
        self.oeffne("spiel-shop", ".rg-karte.rg-zeit")
        s.wait_for_timeout(500)
        self.foto("shop-zeit")
        self.tasten("Enter")
        s.wait_for_selector(".sh-dialog >> text=tauschen?")
        self.foto("shop-zeit-frage")
        vorher = h.diamanten.verfuegbar
        self.tasten("ArrowLeft", "Enter")
        s.wait_for_selector("text=Getauscht!")
        self.assertEqual(h.diamanten.verfuegbar, vorher - 5)
        s.wait_for_timeout(500)
        self.tasten("Enter")
        s.wait_for_selector(".sh-dialog")
        self.tasten("ArrowLeft", "Enter")
        s.wait_for_timeout(1500)
        s.wait_for_function("document.querySelector('.sh-konto').textContent.trim().endsWith(' %d')" % (vorher - 10))
        s.wait_for_timeout(600)
        self.tasten("Enter")
        s.wait_for_selector(".sh-blase >> text=genug getauscht")
        self.foto("shop-zeit-genug")

    def test_elternkarten(self):
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.hub.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        e = self.browser.new_page(viewport={"width": 1100, "height": 1500})
        e.on("pageerror", lambda f: self.fehler.append(str(f)))
        basis_url = "http://127.0.0.1:%d/eltern.html" % srv.server_address[1]
        e.goto(basis_url)
        e.set_content("<link rel=stylesheet href='/css/eltern.css'><div class='eh-eintrag spalte' style='width:900px'><b>Urkunde</b><img class='eh-druckblatt'></div>")
        e.evaluate("""() => new Promise((ok) => { const c = document.createElement('canvas'); c.width = 2339; c.height = 1654; const i = document.querySelector('img'); i.onload = ok; i.src = c.toDataURL(); })""")
        e.wait_for_function("getComputedStyle(document.querySelector('img')).maxHeight === '340px'")
        b = e.locator("img").bounding_box()
        self.assertAlmostEqual(b["width"] / b["height"], 2339 / 1654, delta=0.02, msg="Die Urkunde ist nicht verzerrt")
        self.eltern(e, basis_url)

    def eltern(self, e, adresse):
        e.goto(adresse)
        e.fill("input", "482913")
        e.keyboard.press("Enter")
        e.wait_for_selector(".eh-inhalt")
        e.evaluate("location.hash = '#franzi/shop'")
        e.wait_for_selector("text=Diamanten gegen Zeit tauschen")
        k = e.locator(".eh-karte", has_text="Diamanten gegen Zeit tauschen").last
        k.locator("input[type=checkbox]").first.check()
        e.wait_for_selector("text=Höchstens am Tag")
        k.scroll_into_view_if_needed()
        e.wait_for_timeout(900)
        self.assertTrue(self.hub.zeittausch.e()["an"])
        if os.environ.get("FF_FOTOS"):
            e.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "93-eltern-tausch.png"))
        e.evaluate("location.hash = '#franzi/belohnungen/andenken'")          # alte Adresse führt zur eigenen Seite
        e.wait_for_selector("text=Franzis Band-Tournee")
        e.locator("summary", has_text="Franzi hüpft").click()
        e.wait_for_timeout(300)
        if os.environ.get("FF_FOTOS"):
            e.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "93-eltern-andenken.png"))


if __name__ == "__main__":
    unittest.main()
