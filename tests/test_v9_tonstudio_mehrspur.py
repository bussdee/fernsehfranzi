"""v9 (P9): Mehrspur mit künstlichem Tonsignal - ein Lied von der Idee bis zum Auftritt, nur mit Tasten, dazu Randfälle und der
Download der Eltern. Statt Mikro hört der Browser seine eigene Ton-Ausgabe, um 120 ms verzögert (wie Fernseher und USB-Mikro)."""
import array
import os
import shutil
import tempfile
import threading
import types
import unittest
import wave

from playwright.sync_api import sync_playwright

from test_81_musikstudio import studio_hub
from test_v3_server import REPO, web

VERZUG_MS = 120
SCHLEIFE = """(() => {
  const alt = AudioNode.prototype.connect, ziele = new Map();
  AudioNode.prototype.connect = function (z, ...r) {
    if (z instanceof AudioDestinationNode && this instanceof AudioWorkletNode) {
      const ac = this.context;
      if (!ziele.has(ac)) {
        const d = ac.createDelay(1), g = ac.createGain(), o = ac.createMediaStreamDestination(), t = ac.createOscillator(), tg = ac.createGain();
        d.delayTime.value = %f; g.gain.value = .6; tg.gain.value = .05;
        alt.call(d, g); alt.call(g, o); alt.call(t, tg); alt.call(tg, o); t.start();
        ziele.set(ac, { d, o });
      }
      alt.call(this, ziele.get(ac).d);
    }
    return alt.call(this, z, ...r);
  };
  if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async () => {
    if (window.__ohneMikro) throw new DOMException("keins", "NotFoundError");
    const l = [...ziele.values()];
    return l[l.length - 1].o.stream.clone();
  };
})()""" % (VERZUG_MS / 1000)


class Fall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9-spur-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, _ = studio_hub(self.ordner)

    def server(self, art):
        s = web.baue_server(art, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d/" % s.server_address[1]

    def seite(self, anker):
        k = self.browser.new_context(viewport={"width": 1280, "height": 720})
        self.addCleanup(k.close)
        k.add_init_script(SCHLEIFE)
        self.s = k.new_page()
        self.fehler = []
        self.s.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.s.goto(self.server(web.KioskHandler) + anker)
        self.s.wait_for_selector(".tn .gewaehlt")

    def t(self, *tasten):
        for x in tasten:
            self.s.keyboard.press(x)
            self.s.wait_for_timeout(30)

    def da(self, wahl, zeit=15000):
        self.s.wait_for_selector(wahl, timeout=zeit)

    def gewaehlt(self):
        return self.s.evaluate("() => [...document.querySelectorAll('.tn .gewaehlt')].pop()?.textContent || ''")

    def zu(self, text, *tasten):
        """Mit den Pfeilen weiter, bis text gewählt ist"""
        for i in range(16):
            if text in self.gewaehlt():
                return
            self.t(tasten[i % len(tasten)])
        self.fail("„%s“ nicht erreichbar, gewählt ist „%s“" % (text, self.gewaehlt()))

    def wort(self, text):
        self.da(".tn-tastatur")
        self.s.wait_for_timeout(750)                                    # die Tastatur nimmt erst dann Tasten
        self.t(*["Space" if z == " " else z for z in text])
        for _ in range(12):
            wo = self.s.evaluate("""() => { const g = document.querySelector('.hsc-taste.gewaehlt');
              return g?.classList.contains('ok') ? 2 : g?.parentElement.querySelector('.ok') ? 1 : 0; }""")
            if wo == 2:
                break
            self.t("ArrowRight" if wo else "ArrowDown")
        self.t("Enter")

    def nimmt(self):
        self.s.wait_for_function("() => /von/.test(document.querySelector('.tn-uhr').textContent)", timeout=15000)

    def aufnahme(self, sekunden):
        self.zu("Aufnehmen", "ArrowUp", "ArrowLeft", "ArrowDown", "ArrowDown")
        self.t("Enter")
        self.s.wait_for_timeout(400)
        if self.s.locator(".tn-dialog").count():                        # Hast du Kopfhörer auf?
            self.t("Enter")
        self.nimmt()
        self.s.wait_for_timeout(int(sekunden * 1000))
        self.t("Enter")
        self.s.wait_for_function("() => !document.querySelector('.tn.nimmt') && !/speichere/.test(document.querySelector('.tn-uhr').textContent)", timeout=15000)
        self.s.wait_for_timeout(200)

    def in_die_mehrspur(self, lied):
        self.da(".tn-tueren .gewaehlt")
        self.t("Enter")
        self.da(".tn-dialog")
        self.zu(lied, "ArrowDown")
        self.t("Enter")
        self.da(".tn-spuren")

    def projekt(self, titel):
        return self.hub.tonstudio.projekt(next(p["id"] for p in self.hub.tonstudio.liste()["projekte"] if p["titel"] == titel))

    def proben(self, p, spur):
        with wave.open(self.hub.tonstudio.ton_pfad(p["id"], spur["id"])) as w:
            return array.array("h", w.readframes(w.getnframes()))


class VonDerIdeeBisZumAuftritt(Fall):
    def test_ganzes_lied(self):
        self.seite("#spiel-musikstudio/aufnehmen")
        s = self.s
        # Einmessen
        self.t("ArrowRight", "ArrowDown")
        self.zu("Mikro einstellen", "ArrowDown")
        self.t("Enter")
        self.da(".tn-pult")
        self.t("Enter")
        s.wait_for_function("() => /Geschafft|nicht gut/.test(document.querySelector('.tn-erklaerung').textContent)", timeout=20000)
        ms = self.hub.tonstudio.einmessung()["ms"]
        self.assertTrue(VERZUG_MS - 5 <= ms <= VERZUG_MS + 60, ms)
        self.t("Escape")
        # neues Lied, Begleitung aus einem eigenen Takt
        self.da(".tn-tueren")
        self.zu("Stimme", "ArrowUp", "ArrowLeft")
        self.t("Enter")
        self.da(".tn-dialog")
        self.zu("Neues Lied", "ArrowUp")
        self.t("Enter")
        self.wort("Am See")
        self.da(".tn-spuren")
        self.zu("Begleitung", "ArrowDown", "ArrowLeft")
        self.t("Enter")
        self.da(".tn-dialog")
        self.zu("Eigener Takt", "ArrowDown")
        self.t("Enter")
        s.wait_for_timeout(200)
        self.zu("Party-Takt", "ArrowDown")
        self.t("Enter")
        self.da(".tn-spur")
        # zwei Spuren übereinander
        self.aufnahme(4)
        self.aufnahme(1.5)
        p = self.projekt(s.locator(".tn-ort").inner_text())
        self.assertEqual([(x["name"], x["art"]) for x in p["spuren"]], [("Party-Takt", "begleitung"), ("Stimme", "mikro"), ("Stimme 2", "mikro")])
        band, stimme = (self.proben(p, x) for x in p["spuren"][:2])
        ab, n = int(-p["spuren"][1]["versatz_ms"] * 32), 32000 * 2
        ref = [abs(band[i]) for i in range(0, n, 8)]
        rest = max(range(-1600, 1601, 32), key=lambda d: sum(a * abs(stimme[ab + d + i * 8]) for i, a in enumerate(ref)))
        self.assertLessEqual(abs(rest / 32), 30, "die Aufnahme liegt genau auf der Begleitung")
        # mischen
        self.zu("Mischen", "ArrowDown", "ArrowRight", "ArrowRight", "ArrowRight")
        self.t("Enter")
        s.wait_for_function("() => /ist gemischt/.test(document.querySelector('.tn-dialog h1')?.textContent)", timeout=30000)
        self.t("Enter")
        # Text schreiben
        self.da(".tn-projekt")
        self.zu("Text", "ArrowDown")
        self.t("Enter")
        self.da(".tn-textseite")
        self.t("Enter")
        self.wort("Wir fahren los")
        s.wait_for_timeout(400)
        self.assertEqual(self.projekt(p["titel"])["text"].strip().lower(), "wir fahren los")
        # auftreten und behalten - Karaoke verlangt Kopfhörer, sobald das Mikro mithört
        self.hub.ton["ziel"] = "klinke"
        self.t("Escape")
        self.da(".tn-projekt")
        for _ in range(5):
            if s.locator(".tn-raum").count():
                break
            self.t("Escape")
            s.wait_for_timeout(400)
        self.zu("Singen", "ArrowRight")
        self.t("Enter")
        self.da(".tn-tueren")
        self.zu("Eigene Lieder", "ArrowDown")
        self.t("Enter")
        self.da(".tn-regal")
        self.t("Enter")
        self.da(".ka-buehne")
        s.wait_for_timeout(1500)
        for _ in range(10):                                             # ▶▶ bis kurz vor Schluss
            s.evaluate("document.dispatchEvent(new KeyboardEvent('keydown', { key: 'MediaFastForward', bubbles: true }))")
            s.wait_for_timeout(100)
        self.da(".ka-fertig", 25000)
        self.t("ArrowRight", "Enter")
        self.da(".tn-regal")
        self.assertEqual([x["art"] for x in self.projekt(p["titel"])["teile"]], ["auftritt"])
        self.assertEqual(self.fehler, [])


class Randfaelle(Fall):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_band_song_als_begleitung(self):
        """9.0.13: Der Server rechnet um - im Browser ging dem Pi 3 dabei der Speicher aus."""
        pfad, _ = self.hub.band_song_datei(self.hub.band_songs()["songs"][0]["id"])
        with wave.open(pfad, "wb") as w:                               # ffmpeg erkennt den Inhalt, nicht die Endung
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x10\x00\x10" * 44100 * 5)
        self.hub.tonstudio.neu({"titel": "Mit Band"})
        self.seite("#spiel-musikstudio/aufnehmen")
        self.in_die_mehrspur("Mit Band")
        for _ in range(3):                                              # mehrmals nacheinander, wie am 26.12.
            self.zu("Begleitung", "ArrowDown", "ArrowLeft")
            self.t("Enter")
            self.da(".tn-dialog")
            self.zu("Band-Song", "ArrowDown")
            self.t("Enter")
            self.s.wait_for_timeout(200)
            self.zu("Entchen", "ArrowDown")
            with self.s.expect_response(lambda r: "/api/projekte/spur?" in r.url and r.ok):
                self.t("Enter")
            self.da(".tn-spur")
            self.s.wait_for_timeout(300)
        spuren = self.projekt("Mit Band")["spuren"]
        self.assertEqual([(x["name"], x["art"]) for x in spuren], [("Entchen", "begleitung")])
        self.assertAlmostEqual(spuren[0]["sekunden"], 5, delta=0.1)
        self.assertEqual(self.fehler, [])

    def test_volle_karte_und_kein_mikro(self):
        from fernsehfranzi import projekte
        self.seite("#spiel-musikstudio/aufnehmen")
        self.in_die_mehrspur("Mein großes Lied")
        self.t("Enter")
        self.nimmt()
        self.s.wait_for_timeout(1000)
        echt = projekte.shutil.disk_usage
        self.addCleanup(setattr, projekte.shutil, "disk_usage", echt)
        projekte.shutil.disk_usage = lambda *_: types.SimpleNamespace(total=1, used=1, free=1000)
        self.t("Enter")
        self.da(".tn-dialog")
        self.assertIn("Noch nicht gespeichert", self.s.inner_text(".tn-dialog"))
        self.assertEqual(self.projekt("Mein großes Lied")["spuren"], [])
        projekte.shutil.disk_usage = echt                               # jetzt ist wieder Platz: dieselbe Aufnahme kommt an
        self.t("Enter")
        self.da(".tn-spur")
        self.assertEqual(len(self.projekt("Mein großes Lied")["spuren"]), 1)
        self.s.evaluate("window.__ohneMikro = true")
        self.zu("Aufnehmen", "ArrowLeft")
        self.t("Enter")
        for _ in range(4):
            self.s.wait_for_timeout(300)
            d = self.s.inner_text(".tn-dialog") if self.s.locator(".tn-dialog").count() else ""
            if "Kein Mikrofon" in d:
                break
            self.t(*(["ArrowRight", "Enter"] if "einstellen?" in d else ["Enter"]))
        self.assertIn("Kein Mikrofon", self.s.inner_text(".tn-dialog"))
        self.assertEqual(self.fehler, [])

    def test_schliessen_mitten_in_der_aufnahme(self):
        """Schlafenszeit oder Startseite: Was schon aufgenommen ist, bleibt."""
        self.seite("#spiel-musikstudio/aufnehmen")
        self.in_die_mehrspur("Mein großes Lied")
        self.t("Enter")
        self.nimmt()
        self.s.wait_for_timeout(1800)
        self.s.evaluate("FernsehFranzi.zustand.overlay.schliesse()")
        for _ in range(40):
            if self.projekt("Mein großes Lied")["spuren"]:
                break
            self.s.wait_for_timeout(100)
        spuren = self.projekt("Mein großes Lied")["spuren"]
        self.assertEqual(len(spuren), 1)
        self.assertGreater(spuren[0]["sekunden"], 1)

    def test_soundboard_hinter_langsamem_server(self):
        self.seite("#spiel-musikstudio/bauen")
        self.s.route("**/api/lieder", lambda r: (self.s.wait_for_timeout(300), r.continue_()))
        self.zu("Eigener Text", "ArrowDown")
        self.zu("Klang-Tasten", "ArrowRight")
        self.t("Enter")
        self.da(".ts-feld")
        self.assertEqual(self.s.locator(".overlay-kopf h2").inner_text(), "Klang-Tasten")
        self.assertEqual(self.fehler, [])


class ElternLaden(Fall):
    def test_aufnahme_als_datei(self):
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        k = self.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, accept_downloads=True)
        self.addCleanup(k.close)
        s, fehler = k.new_page(), []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        url = self.server(web.LanHandler)
        s.goto(url)
        s.fill(".eh-pin", "482913")
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.goto(url + "#bass/kreativ")
        lied = s.locator("details.eh-eintrag", has_text="Entchen")
        lied.locator("summary").click()
        with s.expect_download() as d:
            lied.locator("text=Original laden").first.click()
        self.assertTrue(d.value.suggested_filename.startswith("Entchen"), d.value.suggested_filename)
        self.assertGreater(os.path.getsize(d.value.path()), 0)
        rechts = s.evaluate("Math.max(...[...document.querySelectorAll('.eh-karte *')].map((x) => x.getBoundingClientRect().right))")
        self.assertLessEqual(rechts, 390)
        if os.environ.get("FF_FOTO"):
            s.screenshot(path=os.environ["FF_FOTO"], full_page=True)
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
