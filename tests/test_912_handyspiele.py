"""9.1.2: Handyspiele mit Bewegung - Sensor-Freigabe, Rückmeldung ans Handy, „Franzi guckt!“ und „Wackel-Floß“."""
import http.client
import json
import os
import random
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import raum as raum_mod, web  # noqa: E402
from test_raum_web import anfrage  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Zeit:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Regeln(unittest.TestCase):
    def setUp(self):
        self.zeit = Zeit()
        self.raum = raum_mod.Raum("Kind", monoton=self.zeit, zufall=random.Random(3))
        self.a = self.raum.beitreten("Mia", "🦊")[0]
        self.b = self.raum.beitreten("Papa", "🐼")[0]

    def weiter(self, s):
        for _ in range(int(s * 2)):
            self.zeit.t += 0.5
            for h in self.raum.handys():
                h["zuletzt"] = self.zeit.t
            if self.raum.spiel:
                self.raum.spiel.tick()

    def test_guckt_erwischt_und_ziel(self):
        self.raum.tv_aktion({"art": "start", "spiel": "guckt", "stufe": 2})
        sp = self.raum.spiel
        self.assertEqual(sp.fuer_spieler(self.a)["ansicht"], "lenken")
        self.weiter(7)
        self.assertEqual(sp.phase, "rollen")
        self.assertEqual(self.raum.signal_fuer(self.a)[1], "start")
        sp.tv_aktion({"art": "erwischt", "sid": self.a})
        sp.tv_aktion({"art": "erwischt", "sid": "gibtsnicht"})
        self.assertEqual(sp.fuer_tv()["erwischt"], {self.a: 1})
        self.assertEqual(self.raum.signal_fuer(self.a)[1], "schlecht")
        self.assertEqual(self.raum.signal_fuer(self.b)[1], "start", "nur das erwischte Handy brummt")
        sp.tv_aktion({"art": "ziel", "sid": self.b})
        self.assertEqual(sp.im_ziel, [self.b])
        self.assertGreater(self.raum.spieler[self.b]["punkte"], 0)

    def test_floss_ist_teamsache(self):
        self.raum.tv_aktion({"art": "start", "spiel": "floss"})
        sp = self.raum.spiel
        self.weiter(7)
        for _ in range(sp.ziel):
            sp.tv_aktion({"art": "stern"})
        self.assertTrue(sp.geschafft)
        self.assertEqual(self.raum.spieler[self.a]["punkte"], 6 + 2)
        self.assertEqual(self.raum.spieler[self.a]["punkte"], self.raum.spieler[self.b]["punkte"])
        self.assertEqual(self.raum.spieler["tv"]["punkte"], 0, "die Fernbedienung zählt erst, wenn sie mitsteuert")
        self.weiter(14)
        self.assertEqual((sp.fahrt, sp.phase, sp.ziel), (2, "fahren", 8))
        for _ in range(3):
            sp.tv_aktion({"art": "stoss"})
        self.assertIs(sp.geschafft, False)
        self.weiter(7)
        self.assertEqual(sp.fahrt, 3, "nach einer verlorenen Fahrt geht es weiter")
        self.weiter(90)
        self.assertIsNone(self.raum.spiel)

    def test_signal_und_sensor(self):
        version = self.raum.version
        self.raum.tv_aktion({"art": "signal", "sid": self.a, "signal": "stoss"})
        self.raum.tv_aktion({"art": "signal", "sid": self.a, "signal": "quatsch"})
        self.raum.tv_aktion({"art": "signal", "sid": "weg", "signal": "gut"})
        self.assertEqual(self.raum.signal_fuer(self.a), (1, "stoss"))
        self.assertEqual(self.raum.version, version, "eine Rückmeldung ist kein neuer Spielstand")
        self.raum.sensor(self.a, "gesperrt")
        self.assertEqual(self.raum.oeffentlich(self.raum.spieler[self.a])["sensor"], "gesperrt")
        with self.assertRaises(ValueError):
            self.raum.sensor(self.a, "<b>")


class Basis912(unittest.TestCase):
    def aufbau(self, kiosk=False):
        self.ordner = tempfile.mkdtemp(prefix="ff-912-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.einstellungen_aendern({"handyspiele": {"aktiv": True}})
        arten = [(web.RaumHandler, 0)] + ([(web.KioskHandler, PORT)] if kiosk else [])
        server = []
        for klasse, port in arten:
            s = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", port))
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
            server.append(s)
        self.port = server[0].server_address[1]
        self.url = "http://127.0.0.1:%d" % self.port


class Leitung(Basis912):
    def test_offene_leitung_und_rueckmeldung(self):
        """Lenkwerte gehen über eine offene Verbindung; nach einem Fehler schließt der Server sie."""
        self.aufbau()
        self.hub.raum_oeffnen()
        _, d = anfrage(self.url + "/api/raum/beitreten", {"schluessel": self.hub.raum.token, "name": "Mia"})
        kopf = {"X-FF-Spieler": d["geheim"], "Content-Type": "application/json"}
        sid = self.hub.raum.handys()[0]["id"]
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)

        def post(pfad, daten):
            c.request("POST", pfad, json.dumps(daten), kopf)
            a = c.getresponse()
            return a.status, json.loads(a.read())
        self.assertEqual(post("/api/raum/neigung", {"x": 0.5, "y": 0}), (200, {"ok": True}))
        leitung = c.sock
        self.assertIsNotNone(leitung)
        self.hub.raum_tv_aktion({"art": "signal", "sid": "alle", "signal": "gut"})
        self.assertEqual(post("/api/raum/neigung", {"x": 0.6, "y": 0})[1], {"ok": True, "signal": [1, "gut"]})
        self.assertIs(c.sock, leitung, "dieselbe Verbindung")
        self.assertEqual(self.hub.raum.neigungen()[sid][0], 0.6)
        self.assertEqual(post("/api/raum/sensor", {"stand": "ok", "grund": "x"})[0], 200)
        self.assertEqual(post("/api/raum/sensor", {"stand": "quatsch"})[0], 400)
        self.assertIsNone(c.sock, "nach einem Fehler ist die Verbindung zu")


SENSOR = """(antwort) => {
  for (const K of [DeviceOrientationEvent, DeviceMotionEvent]) K.requestPermission = () => Promise.resolve(antwort);
  window.lage = (g, b) => window.dispatchEvent(new DeviceOrientationEvent('deviceorientation', { alpha: 0, beta: b, gamma: g }));
  window.ruck = (a) => window.dispatchEvent(new DeviceMotionEvent('devicemotion', { acceleration: { x: a, y: 0, z: 0 }, interval: 16 }));
  window.brummen = []; navigator.vibrate = (m) => { window.brummen.push(m); return true; };
}"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImBrowser(Basis912):
    def bild(self, seite, name):
        ziel = os.environ.get("FF_BILDER")
        if ziel:
            seite.screenshot(path=os.path.join(ziel, name + ".png"))

    def handy(self, browser, name, antwort, werte=True, art="bewegung"):
        h = browser.new_page(viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True)
        h.on("pageerror", lambda e: self.fehler.append("Handy: " + str(e)))
        h.add_init_script("(%s)(%s)" % (SENSOR, json.dumps(antwort)))
        h.add_init_script("if (!localStorage.getItem('ff-lenkart')) localStorage.setItem('ff-lenkart', %s);" % json.dumps(art))      # v10: ab Werk Finger
        if werte:
            h.add_init_script("window.g = 0; window.r = 0; setInterval(() => { lage(window.g, 40); ruck(window.r); }, 50);")
        h.goto(self.url + "/mitspielen?r=" + self.hub.raum.token)
        h.fill("input[placeholder='Dein Name']", name)
        h.click("button[type=submit]")
        h.wait_for_selector("text=Du bist dabei!")
        return h

    def test_sensor_und_beide_spiele(self):
        self.aufbau(kiosk=True)
        self.fehler = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            tv = browser.new_page(viewport={"width": 1280, "height": 720})
            tv.on("pageerror", lambda e: self.fehler.append("TV: " + str(e)))
            tv.goto(URL + "/")
            tv.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-handys')")
            tv.click(".kachel[data-id=spiel-handys]")
            tv.wait_for_selector(".hs-qr svg")
            # der gemeldete Fehler: der Browser antwortet „prompt“, die Werte kommen trotzdem - das muss gelten
            mia = self.handy(browser, "Mia", "prompt")
            mia.wait_for_selector(".sensor-karte.gut")
            papa = self.handy(browser, "Papa", "denied", werte=False)
            papa.wait_for_selector("text=Dein Browser sperrt den Bewegungssensor.")
            papa.click("summary")
            self.assertIn("Bewegungssensoren", papa.inner_text(".sensor-karte"))
            tv.wait_for_selector(".hs-zeile:has-text('neigt mit')")
            tv.wait_for_selector(".hs-zeile:has-text('Sensor gesperrt')")
            self.bild(papa, "handy-gesperrt"); self.bild(mia, "handy-bereit"); self.bild(tv, "tv-lobby")

            ids = {s["name"]: s["id"] for s in self.hub.raum.handys()}
            # ---- Franzi guckt!
            self.hub.raum_tv_aktion({"art": "start", "spiel": "guckt"})
            tv.wait_for_selector(".mm-tafel canvas")
            mia.wait_for_selector(".sch-feld")
            self.bild(mia, "handy-guckt")
            self.hub.uhr.weiter(7)
            tv.wait_for_selector(".gk-schild[data-blick=zu]")
            mia.evaluate("window.r = 14")
            papa.wait_for_selector(".sch-feld")
            tv.wait_for_selector(".gk-schild[data-blick=warnt]", timeout=9000)
            self.bild(tv, "tv-guckt-lauf")
            tv.wait_for_selector(".gk-schild[data-blick=auf]", timeout=9000)
            for _ in range(40):
                if self.hub.raum.spiel.erwischt:
                    break
                tv.wait_for_timeout(100)
            self.bild(tv, "tv-guckt-auf")
            self.assertEqual(self.hub.raum.spiel.erwischt, {ids["Mia"]: 1}, "wer weiter schüttelt, wird erwischt; wer still ist, nicht")
            mia.wait_for_function("window.brummen.some((m) => m.length === 3)")
            self.bild(mia, "handy-erwischt")
            mia.evaluate("window.r = 0")
            # ohne Sensor: tippen treibt an
            papa.evaluate("""() => { const f = document.querySelector('.sch-feld'); for (let i = 0; i < 6; i++) f.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); }""")
            for _ in range(20):
                if self.hub.raum.neigungen().get(ids["Papa"], [0])[0] > 0.3:
                    break
                tv.wait_for_timeout(50)
            self.assertGreater(self.hub.raum.neigungen()[ids["Papa"]][0], 0.3)
            self.hub.raum_tv_aktion({"art": "lobby"})
            tv.wait_for_selector(".hs-lobby")
            # ---- Wackel-Floß
            self.hub.raum_tv_aktion({"art": "start", "spiel": "floss", "stufe": 2})
            tv.wait_for_selector(".mm-tafel canvas")
            mia.wait_for_selector(".ng-feld")
            self.hub.uhr.weiter(7)
            tv.wait_for_selector(".mm-gross[hidden]", state="attached")
            mia.evaluate("window.g = 25")
            for _ in range(80):
                if self.hub.raum.neigungen().get(ids["Mia"], [0])[0] > 0.9:
                    break
                tv.wait_for_timeout(50)
            self.assertGreater(self.hub.raum.neigungen()[ids["Mia"]][0], 0.9)
            tv.wait_for_timeout(700)
            self.bild(tv, "tv-floss"); self.bild(mia, "handy-floss")
            tv.keyboard.press("ArrowLeft")
            for _ in range(40):
                if self.hub.raum.spiel.tv_mit:
                    break
                tv.wait_for_timeout(50)
            self.assertTrue(self.hub.raum.spiel.tv_mit)
            # neu laden: Name bleibt, der Sensor läuft ohne neue Frage weiter
            mia.reload()
            mia.wait_for_selector(".ng-feld")
            mia.wait_for_selector("text=Neige dein Handy zum Lenken")
            self.assertEqual(self.fehler, [])
            browser.close()

    def test_daumen_stick(self):
        """10.0.0: Ohne Umstellen lenkt der Daumen; der Sensor mischt sich nie ein. Nah an der Mitte fein, am Rand voll, Loslassen = sofort Ruhe."""
        self.aufbau(kiosk=True)
        self.fehler = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            self.hub.raum_oeffnen()
            mia = self.handy(browser, "Mia", "granted", art="finger")
            sid = self.hub.raum.handys()[0]["id"]
            self.assertEqual(mia.locator(".lw-knopf.an").all_inner_texts(), ["👆 Finger"])
            self.bild(mia, "handy-wahl")
            mia.evaluate("window.g = 25")
            self.hub.raum_tv_aktion({"art": "start", "spiel": "floss", "stufe": 1})
            mia.wait_for_selector(".ng-feld")
            mia.wait_for_timeout(300)
            werte = lambda: tuple(self.hub.raum.neigungen().get(sid, [0, 0]))  # noqa: E731
            self.assertEqual(werte(), (0, 0), "geneigt, aber auf Finger gestellt")
            r = mia.locator(".ng-feld").bounding_box()
            x, y = r["x"] + r["width"] * 0.3, r["y"] + r["height"] * 0.7

            def ziehe(dx, dy=0):
                mia.mouse.move(x + dx, y + dy)
                mia.wait_for_timeout(250)
                return werte()
            mia.mouse.move(x, y)
            mia.mouse.down()
            self.assertEqual(ziehe(3), (0, 0), "kleine Ruhezone")
            fein, voll = ziehe(25)[0], ziehe(80)[0]
            self.assertTrue(0.05 < fein < 0.25, fein)
            self.assertAlmostEqual(voll, 1, 1)
            self.bild(mia, "handy-stick")
            self.assertEqual(ziehe(150)[0], voll)
            self.assertLess(ziehe(40)[0], 0, "der Stick kam mit: die Gegenrichtung greift sofort")
            sx, sy = ziehe(40 + 60, 60)
            self.assertGreater(sy, 0.2)
            mia.mouse.up()
            mia.wait_for_timeout(150)
            self.assertEqual(werte(), (0, 0), "losgelassen")
            # umstellen auf Bewegung, flinker, dann verbieten es die Eltern
            mia.click(".ng-mehr summary")
            self.bild(mia, "handy-einstellen")
            mia.click("text=🐆 Flink")
            mia.click(".ng-mehr summary")
            mia.click("text=📱 Bewegen")
            mia.evaluate("window.g = 0")
            mia.wait_for_selector("text=Neige dein Handy zum Lenken")
            mia.wait_for_timeout(200)
            mia.click("text=Mitte setzen")
            mia.evaluate("window.g = 20")
            mia.wait_for_timeout(900)
            self.assertAlmostEqual(werte()[0], 1, 1)
            self.assertEqual(mia.evaluate("[localStorage.getItem('ff-lenkart'), localStorage.getItem('ff-lenkgefuehl')]"), ["bewegung", "flink"])
            self.hub.einstellungen_aendern({"handyspiele": {"aktiv": True, "bewegung": False}})
            self.assertIs(self.hub.handyspiele()["bewegung"], False)
            mia.wait_for_selector("text=Daumen auflegen und schieben")
            mia.wait_for_timeout(300)
            self.assertEqual(werte(), (0, 0))
            self.assertEqual(mia.locator("text=📱 Bewegen").count(), 0)
            self.assertEqual(self.fehler, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
