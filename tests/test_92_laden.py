"""9.2: Der gemeinsame Shop und „Meine Sachen“ - Filme, Serien, Musik, Hörbücher und Spiele an einem Ort, am Fernseher durchgespielt."""
import copy
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock
from urllib.parse import quote

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v9_videothek as vt  # noqa: E402
import test_911_hoerbuchshop as hb  # noqa: E402
from test_81_retro import baue_retropie  # noqa: E402
from test_91_musikshop import EINS, KATALOG, MUSIK  # noqa: E402
from test_hoerbuch import BAUM  # noqa: E402
from fernsehfranzi import kern, medienscan, retro, web  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

RITTER = "snes/Pixel-Ritter (Germany).sfc"
FARBEN = ("#c2413a", "#2f6db5", "#3f9a4f", "#e0a020", "#8a4fc2", "#1f7f8f", "#d0782a")


def titelblatt(route):
    """Ein gemaltes Titelblatt statt fremder Bilder"""
    u = route.request.url
    n = sum(map(ord, u.split("pfad=")[-1].split("id=")[-1]))
    f, g = FARBEN[n % 7], FARBEN[(n // 7 + 3) % 7]
    b, h = (300, 440) if "archiv-video" in u else (300, 300)
    route.fulfill(content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d"><rect width="300" height="%d" fill="%s"/><circle cx="%d" cy="%d" r="90" fill="%s"/>'
                  '<path d="M0 %d Q90 %d 160 %d T300 %d V%d H0Z" fill="#fff4" /></svg>' % (b, h, h, f, 80 + n % 140, 90 + n % 60, g, h - 90, h - 150, h - 80, h - 110, h))


class Haus(vt.Basis):
    """Ein Fernseher, auf dem es alles gibt"""
    VIDEOTHEK = {"film_archiv": {"an": True, "preis": 25}}
    ALLES = True

    @classmethod
    def setUpClass(cls):
        cls.grenze, medienscan.FOLGE_AB_BYTES = medienscan.FOLGE_AB_BYTES, 1000
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        medienscan.FOLGE_AB_BYTES = cls.grenze
        super().tearDownClass()

    def setUp(self):
        w = tempfile.mkdtemp(prefix="ff-92l-")
        self.addCleanup(shutil.rmtree, w, True)
        roms, listen, es = baue_retropie(os.path.join(w, "rp"))
        for ziel, name, wert in ((kern, "ROMS", roms), (kern, "GAMELISTS", [listen] if isinstance(listen, str) else listen), (retro, "ES_SYSTEME", [es] if isinstance(es, str) else es)):
            p = mock.patch.object(ziel, name, wert)
            p.start()
            self.addCleanup(p.stop)
        super().setUp()
        BAUM.update(copy.deepcopy(MUSIK), _B=copy.deepcopy(hb.BUECHER))
        h = self.hub
        h.profile.aendern({"id": "p1", "name": "Mia", "stufe": "kind", "franzi": "begleiterin"})
        archiv = copy.deepcopy(h.einstellungen["archiv"])
        archiv["musik"] = {"ordner": self.link, "freigaben": {"Kinderlieder": {"gratis": True}, "Bandname": {}, "Andere": {}}}
        h.einstellungen_aendern({"archiv": archiv, "musikshop": {"an": self.ALLES}})
        h.metadaten.daten["katalog"]["musik"] = {"eintraege": copy.deepcopy(KATALOG), "kategorien": [], "zeit": "2026-12-29T10:00:00"}
        apps = h.eltern_daten()["apps"]
        for x in apps:
            if x["id"] == hb.GN:
                x.update(start=self.link + "/_B", aktiv=True)
        h.katalog_aendern(apps)
        h.medienarchiv.hoerbuecher_scannen(warten=True)
        if self.ALLES:
            h.hoerbuchshop.eltern_aktion({"was": "stufe", "pfade": ["Wald"], "stufe": "gratis"})
            h.hoerbuchshop.einstellen({"hoerbuch_an": True})
            h.retroshop.eltern_aktion({"was": "einstellen", "an": True, "preis": 40})
            h.retroshop.eltern_aktion({"was": "stufe", "spiele": ["snes/Sternenflitzer (Europe).sfc"], "stufe": "gratis"})


class Daten(Haus):
    def test_regale(self):
        d = self.hub.laden.uebersicht()
        self.assertEqual([r["id"] for r in d["regale"]], ["filme", "serien", "musik", "hoerbuch", "spiele"])
        self.assertEqual(d["diamanten"], 100)
        filme, _, musik, _, spiele = d["regale"]
        self.assertTrue(all(isinstance(k["preis"], int) and k["preis"] for k in filme["karten"]))
        self.assertNotIn("Kinderlieder", [k["id"] for k in musik["karten"]], "Gratis steht nicht im Shop")
        self.assertIn(RITTER, [k["id"] for k in spiele["karten"]])
        self.assertIn("spiel-shop", [k["id"] for k in self.hub.kacheln()])

    def test_gekauftes_wandert_zu_meinen_sachen(self):
        fach = lambda n: next(f for f in self.hub.laden.meine()["faecher"] if f["id"] == n)  # noqa: E731
        self.assertEqual([k["id"] for k in fach("musik")["karten"]], ["Kinderlieder"])
        self.hub.musikshop.kaufen(EINS, self.hub.musikshop.preis(EINS, "album"), "a-12345678")
        self.hub.retroshop.kaufen(RITTER, 40, "b-12345678")
        self.assertEqual([k["id"] for k in fach("musik")["karten"]], [EINS, "Kinderlieder"], "Neues zuerst")
        self.assertIn(RITTER, [k["id"] for k in fach("spiele")["karten"]])
        regale = {r["id"]: [k["id"] for k in r["karten"]] for r in self.hub.laden.uebersicht()["regale"]}
        self.assertNotIn(EINS, regale["musik"])
        self.assertNotIn(RITTER, regale.get("spiele", []))

    def test_ohne_shop_keine_kachel(self):
        h = self.hub
        h.einstellungen_aendern({"musikshop": {"an": False, "hoerbuch_an": False}, "videothek": {"archiv": True}})
        h.retroshop.eltern_aktion({"was": "einstellen", "an": False})
        if not h.laden.offen():
            self.assertNotIn("spiel-shop", [k["id"] for k in h.kacheln()])
        self.assertNotIn("musik", h.laden.regale_da())
        self.assertNotIn("spiele", h.laden.regale_da())


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(Haus):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        kontext = self.browser.new_context(viewport={"width": 1920, "height": 1080}, bypass_csp=True)
        self.addCleanup(kontext.close)
        self.s = s = kontext.new_page()
        s.set_default_timeout(9000)
        self.addCleanup(s.unroute_all, behavior="ignoreErrors")
        s.route("**/api/hoerbuch/cover*", titelblatt)
        s.route("**/api/retro/bild*", titelblatt)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        self.addCleanup(lambda: self.assertEqual(self.fehler, []))

    def foto(self, name):
        """FF_FOTOS=Ordner: jede Station als Bild, zum Ansehen beim Bauen"""
        if os.environ.get("FF_FOTOS"):
            self.s.wait_for_timeout(500)
            self.s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], name + ".png"))

    def shop(self):
        self.s.evaluate("() => { location.hash = '#spiel-shop'; }")
        self.s.wait_for_selector(".sh .rg-regal")

    def karte(self, kennung):
        k = self.s.locator('.sh .rg-karte[data-id="%s"]' % kennung).first
        k.click()

    def test_runter_heisst_runter(self):
        """9.2.1: Die gewählte Karte ist angehoben. „Runter“ muss trotzdem in die nächste Reihe führen und nie zur Nachbarkarte daneben."""
        s = self.s
        self.shop()
        for stufe in ("aus", "hoch"):
            lauf = s.evaluate("""async (stufe) => {
                document.documentElement.dataset.animation = stufe;
                const { seitenFokus } = await import('/js/bausteine.js'), { regal, regalKarte } = await import('/js/regal.js');
                document.querySelector('#probe')?.remove();
                const box = Object.assign(document.createElement('div'), { id: 'probe', className: 'overlay b-wurzel b-seite b-papier sh' }), rollt = document.createElement('div');
                rollt.className = 'sh-flaeche'; rollt.dataset.rollt = ''; box.append(rollt); document.body.append(box);
                for (let r = 0; r < 5; r++) rollt.append(regal('🎵', 'Regal ' + r, '', [...Array(r % 2 ? 7 : 4)].map((_, i) => regalKarte({ art: r === 2 ? 'spiel' : 'album', id: r + '-' + i, name: 'K', preis: 5 }, () => {})), 'p' + r));
                const f = seitenFokus(box), warte = () => new Promise((ok) => setTimeout(ok, 220)), wege = [];
                for (const spalte of [0, 2, 3]) {
                    f.waehle(rollt.querySelector(`[data-id="0-${spalte}"]`)); await warte();
                    const weg = [f.jetzt().dataset.id];
                    for (const t of [...Array(5).fill('ArrowDown'), ...Array(5).fill('ArrowUp')]) { f.taste(t); await warte(); weg.push(f.jetzt().dataset.id); }
                    wege.push(weg.join(' '));
                }
                box.remove(); return wege; }""", stufe)
            for spalte, weg in zip((0, 2, 3), lauf):
                self.assertEqual(weg, " ".join("%d-%d" % (r, spalte) for r in (0, 1, 2, 3, 4, 4, 3, 2, 1, 0, 0)), stufe)

    def test_spiel_kaufen(self):
        s = self.s
        self.shop()
        self.assertEqual(s.locator(".sh-abteilung").all_inner_texts()[0].strip(), "Alles")
        self.foto("shop-alles")
        self.karte(RITTER)
        s.wait_for_selector(".sh-ware")
        self.foto("shop-spiel")
        s.keyboard.press("Enter")
        s.wait_for_selector(".sh-dialog")
        self.foto("shop-frage")
        s.keyboard.press("Enter")                                            # „Lieber nicht“ ist vorgewählt
        s.wait_for_selector(".sh-dialog", state="detached")
        self.assertEqual(self.hub.diamanten.verfuegbar, 100)
        s.keyboard.press("Enter")
        s.wait_for_selector(".sh-dialog")
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_function("() => /Jetzt spielen/.test(document.querySelector('.sh-ware')?.innerText)")
        self.assertEqual(self.hub.diamanten.verfuegbar, 60)
        s.keyboard.press("Escape")
        s.wait_for_function("(id) => document.querySelector('.sh .rg-karte') && ![...document.querySelectorAll('.sh .rg-karte')].some((k) => k.dataset.id === id)", arg=RITTER)

    def test_album_und_film(self):
        s = self.s
        self.shop()
        s.locator('.sh-abteilung[data-id="abt-musik"]').click()
        s.wait_for_selector(".sh-knoepfe")
        self.foto("shop-musik")
        s.locator(".sh-knoepfe >> text=Alle Alben").click()
        s.wait_for_selector(".sh-raster")
        self.foto("shop-stoebern")
        self.karte(EINS)
        s.wait_for_selector(".sh-lied")
        self.foto("shop-album")
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh-raster")
        self.assertEqual(s.locator(".sh .rg-karte.gewaehlt").get_attribute("data-id"), EINS)
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh-knoepfe >> text=Alle Alben")
        s.keyboard.press("Escape")
        s.locator(".sh .rg-regal .rg-film").first.click()
        s.wait_for_selector(".vt-detail")
        self.foto("shop-film")
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh .rg-regal")
        self.assertEqual(s.locator(".sh .rg-karte.gewaehlt.rg-film").count(), 1, "zurück auf derselben Karte")

    def test_alle_filme_bleiben_im_shop(self):
        """9.3.1: „Alle Filme ansehen“ stöbert im Shop, auch nach Fächern; die Seite eines Films führt genau dorthin zurück."""
        s, alle = self.s, self.hub.laden.videothek("filme")["karten"]
        self.assertGreater(len(alle), 1)
        self.assertEqual([k["name"] for k in alle], sorted((k["name"] for k in alle), key=str.casefold))
        with self.assertRaises(ValueError):
            self.hub.laden.videothek("quatsch")
        self.shop()
        s.locator('.sh-abteilung[data-id="abt-filme"]').click()
        s.locator(".sh-knoepfe >> text=Alle Filme").click()
        s.wait_for_selector(".sh .sh-raster .rg-film")
        self.assertEqual(s.locator(".vt-kopf").count(), 0, "nicht in der Videothek")
        self.assertEqual(s.locator(".sh .sh-raster .rg-film").count(), len(alle))
        self.foto("shop-alle-filme")
        self.karte(alle[1]["id"])
        s.wait_for_selector(".vt-detail")
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh .sh-raster .rg-film.gewaehlt")
        self.assertEqual(s.locator(".sh .rg-karte.gewaehlt").get_attribute("data-id"), alle[1]["id"])
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh-knoepfe >> text=Alle Filme")
        self.assertIn("Alle Filme", s.locator(".sh .gewaehlt").inner_text())
        s.locator('.sh-abteilung[data-id="abt-serien"]').click()
        s.locator(".sh-knoepfe >> text=Alle Serien").click()
        s.wait_for_selector(".sh .sh-raster .rg-serie")
        self.foto("shop-alle-serien")
        # „Meine Sachen“ mit mehr Filmen, als ins Regal passen
        frei = [dict(k, preis=None, marke="ausgeliehen", id="F%d" % i, name="Film %d" % i) for i in range(12) for k in alle[:1]]
        echt = self.hub.laden.meine
        with mock.patch.object(self.hub.laden, "meine", lambda alle=False: dict(echt(), faecher=[{"id": "filme", "symbol": "🎬", "name": "Filme", "karten": frei, "anzahl": 12, "leer": ""}])):
            s.keyboard.press("Escape")
            s.locator('.sh-abteilung[data-id="abt-meine"]').click()
            s.locator('.sh [data-id="alle-filme"]').click()
            s.wait_for_selector(".sh-titel >> text=Meine Filme")
            self.assertEqual(s.locator(".sh-raster .rg-film").count(), 12)
            s.keyboard.press("Escape")
            s.wait_for_selector('.sh .gewaehlt[data-id="alle-filme"]')

    def test_film_paket(self):
        """9.3.1: Film-Pakete der Eltern stehen im Shop ganz oben, mit eigener Seite, und werden dort ausgeliehen."""
        s, h, tag = self.s, self.hub, self.hub.uhr().date().isoformat()
        filme = [k["id"] for k in h.laden.videothek("filme")["karten"]][:4]
        h.videothek.aktion_aendern({"aktion": {"name": "Helden - Paket", "symbol": "🎉", "titel": filme, "preis": 60, "von": tag, "bis": tag, "tag": 2}})
        h.videothek.aktion_aendern({"aktion": {"name": "Kommt noch", "titel": filme[:2], "preis": 5, "von": "2099-01-01", "bis": "2099-01-02", "tag": 2}})
        echt = h.laden._film                                              # mit gemalten Titelblättern
        p = mock.patch.object(h.laden, "_film", lambda t, preis: dict(echt(t, preis), bild="/api/hoerbuch/cover?app=archiv-video&pfad=" + quote(t["pfad"], safe="")))
        p.start()
        self.addCleanup(p.stop)
        regale = h.laden.uebersicht()["regale"]
        self.assertEqual((regale[0]["id"], [k["name"] for k in regale[0]["karten"]]), ("pakete", ["Helden - Paket"]))
        self.shop()
        self.assertEqual(s.locator(".sh .rg-regal").first.get_attribute("data-regal"), "pakete")
        self.assertNotIn("Filmpakete", s.locator(".sh-reiter").inner_text())
        s.wait_for_function("() => document.querySelectorAll('.rg-paket .rg-stapel img').length === 4 && document.querySelector('.rg-paket .rg-bild.da')")
        s.wait_for_timeout(600)
        self.foto("shop-paket-alles")
        s.locator('.sh-abteilung[data-id="abt-filme"]').click()
        s.wait_for_selector(".sh-knoepfe >> text=Alle Filme")
        self.assertEqual(s.locator(".sh .rg-regal").first.get_attribute("data-regal"), "pakete")
        self.foto("shop-paket-filme")
        self.karte("aktion:a1")
        s.wait_for_selector(".sh-name >> text=Helden - Paket")
        s.wait_for_timeout(600)
        self.foto("shop-paket")
        self.karte(filme[2])                                              # ein Film daraus und zurück ins Paket
        s.wait_for_selector(".vt-detail")
        s.keyboard.press("Escape")
        s.wait_for_selector(".sh-name >> text=Helden - Paket")
        self.assertEqual(s.locator(".sh .gewaehlt").get_attribute("data-id"), filme[2])
        s.keyboard.press("Escape")
        s.wait_for_selector('.sh .rg-paket.gewaehlt')
        s.keyboard.press("Enter")
        s.wait_for_selector(".sh-ware")
        s.keyboard.press("Enter")
        s.wait_for_selector(".sh-dialog >> text=ausleihen")
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.querySelectorAll('.sh [data-regal=filme] .rg-film').length >= 4 && document.querySelector('.sh-abteilung.an')?.dataset.id === 'abt-meine'")
        s.wait_for_timeout(500)
        # 9.3.2: Das Paket bleibt mit Schild im Regal, sonst sucht man es vergeblich
        k = h.laden.uebersicht()["regale"][0]["karten"][0]
        self.assertEqual((k["name"], k["geliehen"], k["preis"], k["marke"]), ("Helden - Paket", True, None, "ausgeliehen"))
        s.locator('.sh-abteilung[data-id="abt-filme"]').click()
        s.wait_for_selector(".rg-paket .rg-marke >> text=ausgeliehen")
        s.wait_for_timeout(500)
        self.foto("shop-paket-geliehen")
        self.karte("aktion:a1")
        s.wait_for_selector("text=Dieses Paket hast du schon ausgeliehen")
        s.wait_for_timeout(500)
        self.foto("shop-paket-geliehen-seite")
        s.keyboard.press("Enter")
        s.wait_for_function("() => document.querySelector('.sh-abteilung.an')?.dataset.id === 'abt-meine'")
        s.wait_for_timeout(500)
        self.foto("shop-paket-danach")
        self.assertEqual(h.diamanten.verfuegbar, 40)
        self.assertEqual(sorted(x["pfad"] for x in h.videothek.uebersicht()["leihen"]), sorted(filme))

    def test_meine_sachen(self):
        s = self.s
        self.shop()
        s.locator('.sh-abteilung[data-id="abt-meine"]').click()
        s.wait_for_selector('.sh .rg-karte[data-id="Kinderlieder"]')
        self.foto("meine-sachen")
        self.karte("Kinderlieder")
        s.wait_for_selector(".overlay.musik")
        s.wait_for_function("() => /Alle meine Entchen/.test(document.querySelector('.overlay.musik')?.innerText)")

    def test_elternseite(self):
        """Spiele-Shop einschalten, Preis, eine ganze Konsole und ein einzelnes Spiel einstellen, schenken."""
        self.hub.pin_festlegen("4711", erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.hub.retroshop.eltern_aktion({"was": "einstellen", "an": False})
        k = self.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        self.addCleanup(k.close)
        s = k.new_page()
        s.set_default_timeout(9000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        s.fill(".eh-pin", "4711")
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.evaluate("() => { location.hash = '#retro'; }")
        s.wait_for_selector("text=Spiele-Shop einschalten")
        s.locator(".eh-retroshop .eh-schalter, .eh-retroshop input[type=checkbox]").first.click()
        s.wait_for_selector("text=Preis je Spiel")
        self.assertTrue(self.hub.retroshop.an())
        konsole = s.locator(".eh-quelle").first
        konsole.locator(".eh-quelle-alle >> text=Gratis").click()
        s.wait_for_function("() => document.querySelector('.eh-quelle-alle .an')?.textContent === 'Gratis'")
        s.locator(".eh-quelle details summary").first.click()
        s.locator(".eh-wahl >> text=Im Shop").first.click()
        s.wait_for_function("() => document.querySelector('.eh-wahl .an')?.textContent === 'Im Shop'")
        self.assertTrue(self.hub.retroshop.fuer_eltern()["einstellungen"]["gratis"])
        if os.environ.get("FF_FOTOS"):
            s.wait_for_timeout(600)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "eltern-retro.png"), full_page=True)
            s.set_viewport_size({"width": 1200, "height": 900})
            s.wait_for_timeout(300)
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "eltern-retro-breit.png"), full_page=True)
        stern = s.locator(".eh-stern").first
        stern.click()
        s.wait_for_timeout(400)
        self.assertEqual(len(self.hub.einstellungen["retro"]["lieblinge"]), 1)
        self.assertTrue(self.hub.retroshop.an(), "Sterne lassen den Shop, wie er ist")

    def test_gute_nacht(self):
        s = self.s
        s.goto(s.url.split("#")[0] + "?a#gute-nacht")
        s.wait_for_selector(".gn .rg-karte")
        s.wait_for_timeout(700)
        self.foto("nacht-auswahl")
        s.locator('.gn .rg-karte[data-id="Wald"]').click()
        s.wait_for_selector(".gn-folge")
        self.foto("nacht-folgen")
        s.keyboard.press("Enter")
        s.wait_for_selector(".hb-wahl:not([hidden]) .gn-zeit.gewaehlt")
        self.foto("nacht-zeit")
        s.keyboard.press("Enter")
        s.wait_for_selector(".gn.lampe-aus .hb-titel")
        s.wait_for_timeout(2200)
        self.foto("nacht-hoeren")
        s.keyboard.press("Escape")
        s.wait_for_selector(".gn .rg-karte")
        s.locator('.gn .rg-karte[data-id="m:Kinderlieder"]').click()
        s.wait_for_selector(".hb-wahl:not([hidden]) .hb-weiter-text >> text=Kinderlieder")
        s.keyboard.press("Enter")
        s.wait_for_selector(".hb-titel")
        self.assertIn("Alle meine Entchen", s.inner_text(".hb-titel"))
        self.assertTrue(self.hub.medienarchiv._archiv_jetzt_erlaubt(self.hub.app("archiv-musik"), "Kinderlieder", self.hub.uhr()))

    def test_musik_buehne_und_album(self):
        s = self.s
        s.evaluate("() => window.FernsehFranzi.zeige('archiv-musik')")
        s.click(".kachel[data-id=archiv-musik]")
        s.wait_for_selector('.musik .rg-karte[data-id="Kinderlieder"]')
        self.foto("musik-leer")
        s.locator('.musik .rg-karte[data-id="Kinderlieder"]').click()
        s.wait_for_selector(".mb-lied")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")                                            # Stern: Lieblingslied
        s.wait_for_selector(".mb-lied-reihe .mb-rund.an")
        s.keyboard.press("ArrowLeft")
        s.keyboard.press("Enter")
        s.wait_for_selector(".mb-leiste:not([hidden])")
        self.foto("musik-album")
        s.keyboard.press("Escape")
        s.wait_for_selector('.musik .rg-karte[data-id="lieblinge"]')
        self.assertEqual(s.locator(".musik .gewaehlt").get_attribute("data-id"), "Kinderlieder", "zurück auf dem Album")
        self.foto("musik-laeuft")
        s.locator('.musik .rg-karte[data-id="Wald"]').click()
        s.wait_for_selector(".mb-knoepfe >> text=Zum Einschlafen")
        self.foto("musik-buch")
        s.keyboard.press("Escape")
        s.locator('.mb-weg[data-id="shop"]').click()
        s.wait_for_selector('.sh-abteilung.an[data-id="abt-musik"]')

    def test_shop_in_den_bereichen_und_kein_retropie(self):
        s = self.s
        s.locator('[data-id="ordner-spiele"]').click()
        s.wait_for_selector('.kachel[data-id="shop-spiele"]')
        self.foto("bereich-spiele")
        s.locator('.kachel[data-id="ordner-retro"]').click()
        s.wait_for_selector('.kachel[data-id="retro-shop"]')
        self.assertEqual(s.locator('.kachel[data-id="games"]').count(), 0)
        self.foto("bereich-retro")
        s.locator('.kachel[data-id="retro-shop"]').click()
        s.wait_for_selector('.sh-abteilung.an[data-id="abt-spiele"]')
        self.foto("shop-spiele")


if __name__ == "__main__":
    unittest.main()
