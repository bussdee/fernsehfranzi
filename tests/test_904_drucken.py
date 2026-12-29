"""9.0.4: Drucken mit Freigabe - gegen einen nachgebauten IPP-Drucker, nie gegen einen echten."""
import http.server
import os
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_904  # noqa: E402
from fernsehfranzi import drucken  # noqa: E402

PIN = "482913"
BLATT = b"\xff\xd8\xff\xe0" + b"blatt" * 50


class Drucker:
    """Versteht Print-Job, Get-Job-Attributes und Get-Printer-Attributes und merkt sich, was kam."""

    def __init__(self, tls=None):
        self.klartext = 0
        self.blaetter, self.zustand, self.gruende, self.status, self.formate = [], 9, ["none"], 0, ["image/jpeg", "image/pwg-raster"]
        aussen = self

        class Griff(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                roh = self.rfile.read(int(self.headers["Content-Length"]))
                if tls and not isinstance(self.connection, ssl.SSLSocket):      # wie ein Epson: ohne TLS nur „Upgrade Required“
                    aussen.klartext += 1
                    self.send_response(426)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                was = struct.unpack(">H", roh[2:4])[0]
                w = b""
                if was == drucken.DRUCKEN:
                    if not aussen.status:
                        aussen.blaetter.append(roh)
                    w = drucken._attribut(drucken._GANZ, "job-id", 7)
                elif was == drucken.STAND_AUFTRAG:
                    w = drucken._attribut(drucken._AUFZAEHLUNG, "job-state", aussen.zustand)
                else:
                    w = drucken._attribut(drucken._TEXT, "printer-make-and-model", "Testdrucker 1") + drucken._attribut(
                        drucken._MIME, "document-format-supported", *aussen.formate) + drucken._attribut(
                        drucken._WORT, "printer-state-reasons", *aussen.gruende) + drucken._attribut(
                        drucken._WORT, "pwg-raster-document-type-supported", "sgray_8", "srgb_8") + b"\x32" + struct.pack(
                        ">H", 40) + b"pwg-raster-document-resolution-supported" + struct.pack(">HiiB", 9, 360, 360, 3)
                antwort = struct.pack(">BBHI", 2, 0, aussen.status if was == drucken.DRUCKEN else 0, 1) + b"\x01" + w + b"\x03"
                self.send_response(200)
                self.send_header("Content-Length", str(len(antwort)))
                self.end_headers()
                self.wfile.write(antwort)

            def log_message(self, *a):
                pass
        class Dienst(http.server.ThreadingHTTPServer):
            def finish_request(self, verbindung, von):
                if tls and verbindung.recv(1, socket.MSG_PEEK) == b"\x16":
                    verbindung = tls.wrap_socket(verbindung, server_side=True)
                self.RequestHandlerClass(verbindung, von, self)
                if isinstance(verbindung, ssl.SSLSocket):
                    verbindung.close()
        self.server = Dienst(("127.0.0.1", 0), Griff)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.adresse = "ipp://127.0.0.1:%d/ipp/print" % self.server.server_port

    def zu(self):
        self.server.shutdown()
        self.server.server_close()


class Protokoll(unittest.TestCase):
    def test_adresse(self):
        self.assertEqual(drucken.adresse("drucker.example"), "ipp://drucker.example/ipp/print")
        self.assertEqual(drucken.adresse("ipp://d.example:631/ipp/print"), "ipp://d.example/ipp/print")
        self.assertEqual(drucken.adresse("http://192.0.2.5:8631/x"), "ipp://192.0.2.5:8631/x")
        for schlecht in ("", "file:///etc/passwd", "ipp://a@b/ipp", "a b", "ipp://x:abc/"):
            with self.assertRaises(ValueError):
                drucken.adresse(schlecht)

    def test_einstellung(self):
        self.assertFalse(drucken.einstellungen(None)["aktiv"])
        self.assertEqual(drucken.pruefe({"aktiv": True, "adresse": "d.example"})["adresse"], "ipp://d.example/ipp/print")
        for schlecht in ({"aktiv": True}, {"aktiv": 1}, {"fremd": 1}, {"name": 3}):
            with self.assertRaises(ValueError):
                drucken.pruefe(schlecht)

    def test_drucker_kennt_uns(self):
        d = Drucker()
        self.addCleanup(d.zu)
        info = drucken.drucker_info(d.adresse)
        self.assertEqual((info["modell"], info["passt"], info["grund"]), ("Testdrucker 1", True, ""))
        d.gruende = ["media-empty-error"]
        self.assertEqual(drucken.drucker_info(d.adresse)["grund"], "das Papier ist leer")
        self.assertEqual(drucken.drucke(d.adresse, BLATT, "Katze"), 7)
        self.assertTrue(d.blaetter[0].endswith(b"\x03" + BLATT))
        self.assertIn(b"image/jpeg", d.blaetter[0])

    @unittest.skipUnless(shutil.which("openssl") and shutil.which("ffmpeg"), "openssl und ffmpeg nötig")
    def test_wie_ein_epson_nur_verschluesselt_und_nur_raster(self):
        with tempfile.TemporaryDirectory() as o:
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=drucker", "-days", "2", "-keyout", o + "/k", "-out", o + "/c"],
                           check=True, capture_output=True)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(o + "/c", o + "/k")
            jpeg = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=827x1169:duration=1:rate=1", "-frames:v", "1", "-f", "mjpeg", "-"],
                                  check=True, capture_output=True).stdout
        d = Drucker(tls)
        self.addCleanup(d.zu)
        d.formate = ["application/octet-stream", "image/pwg-raster"]
        info = drucken.drucker_info(d.adresse)
        self.assertEqual((info["passt"], info["format"], info["dpi"]), (True, "raster", 360))
        self.assertEqual(drucken.drucke(d.adresse, jpeg, "Katze"), 7)
        self.assertEqual(d.klartext, 1, "nur die erste kleine Frage geht unverschlüsselt hinaus")
        self.assertIn(b"image/pwg-raster", d.blaetter[0][:900])
        seite = d.blaetter[0][d.blaetter[0].index(b"RaS2") + 4:]
        self.assertEqual(struct.unpack(">II", seite[372:380]), (2976, 4209))
        self.assertEqual(self.zeilen(seite[1796:], 2976, 3), 4209)
        d.formate = ["application/pdf"]
        self.assertFalse(drucken.drucker_info(d.adresse)["passt"])

    def zeilen(self, roh, breite, je):
        """Raster nach der Norm auspacken: Jede Zeile muss genau so breit sein wie das Blatt. Rückgabe: Zahl der Zeilen"""
        i = zeilen = 0
        while i < len(roh):
            zeilen += roh[i] + 1
            i, n = i + 1, 0
            while n < breite:
                k = roh[i]
                n, i = (n + k + 1, i + 1 + je) if k < 128 else (n + 257 - k, i + 1 + (257 - k) * je)
            self.assertEqual(n, breite)
        return zeilen

    def test_raster_zeile(self):
        """Packen und wieder auspacken ergibt genau die Zeile, auch wenn gleiche Strecken mitten im Bildpunkt beginnen."""
        import random
        zufall = random.Random(4)
        for je in (1, 3):
            for _ in range(300):
                z = b"".join(bytes(zufall.choices((1, 2, 255), k=je)) * zufall.choice((1, 1, 2, 7, 8, 9, 127, 128, 129, 300)) for _ in range(9))
                roh, i, aus = drucken.raster_zeile(z, je), 0, b""
                while i < len(roh):
                    k = roh[i]
                    self.assertNotEqual(k, 128)
                    laenge = je if k < 128 else (257 - k) * je
                    aus += roh[i + 1:i + 1 + laenge] * (k + 1 if k < 128 else 1)
                    i += 1 + laenge
                self.assertEqual(aus, z)
        self.assertLess(len(drucken.raster_zeile(b"\xff" * 3000 + b"\1\2\3" * 1000, 3)), 100)

    def test_drucker_aus(self):
        with self.assertRaisesRegex(drucken.DruckFehler, "nicht erreichbar"):
            drucken.drucke("ipp://127.0.0.1:9/ipp/print", BLATT, "Katze")

    def test_unsinn_als_antwort(self):
        for roh in (b"", b"<html>nein</html>", b"\2\0\0\0\0\0\0\1\1\x47\xff\xff"):
            try:
                drucken.lies_antwort(roh)
            except drucken.DruckFehler:
                pass

    def test_suche(self):
        class Aus:
            stdout = "ipp://drucker.example:631/ipp/print\nipp://drucker.example:631/ipp/print\nmüll müll\n"
        self.assertEqual(drucken.suche(lambda *a, **k: Aus), ["ipp://drucker.example/ipp/print"])


class MitFreigabe(test_904.MitHub):
    def setUp(self):
        super().setUp()
        self.drucker = Drucker()
        self.addCleanup(self.drucker.zu)
        self.st = self.hub.druckstelle
        self.st.schlafen = lambda s: time.sleep(0.01)
        self.gemeldet, self.beendet = [], []
        self.hub.telegram.melde_eltern = lambda art, text, **m: self.gemeldet.append((art, text, m))
        self.hub.telegram.abschliessen = lambda s, text: self.beendet.append((s, text))

    def an(self, **mehr):
        self.hub.einstellungen_aendern({"drucken": dict({"aktiv": True, "adresse": self.drucker.adresse}, **mehr)})

    def warte(self, nr, *staende):
        ende = time.time() + 5
        while time.time() < ende:
            b = next(b for b in self.st.d["bitten"] if b["nr"] == nr)
            if b["stand"] in staende:
                return b
            time.sleep(0.02)
        self.fail("Stand bleibt %s" % b["stand"])

    def test_ab_werk_aus(self):
        self.assertFalse(self.st.fuer_kind()["aktiv"])
        with self.assertRaises(ValueError):
            self.st.bitte("Katze", "malen", BLATT)

    def test_nichts_ohne_freigabe_dann_gedruckt(self):
        self.an()
        b = self.st.bitte("Katze", "malen", BLATT)
        time.sleep(0.1)
        self.assertEqual(self.drucker.blaetter, [])
        art, text, mehr = self.gemeldet[0]
        self.assertEqual((art, mehr["bild"], mehr["knoepfe"][0][0][1]), ("drucken", BLATT, "d:%d:j" % b["nr"]))
        self.assertEqual(self.st.wartend(), 1)
        self.st.entscheiden(b["nr"], True, von={"name": "Mama"})
        self.warte(b["nr"], "gedruckt")
        self.assertEqual(len(self.drucker.blaetter), 1)
        self.assertIn("Mama", self.beendet[0][1])
        self.assertFalse(os.path.exists(self.st._bild(b["nr"])))
        with self.assertRaises(ValueError):                       # zweites Tippen (anderer Elternteil) druckt nicht doppelt
            self.st.entscheiden(b["nr"], True)

    def test_nein(self):
        self.an()
        b = self.st.bitte("Katze", "malen", BLATT)
        self.st.entscheiden(b["nr"], False)
        self.assertEqual(self.st.fuer_kind()["bitten"][0]["stand"], "nein")
        self.assertEqual((self.drucker.blaetter, self.st.wartend()), ([], 0))

    def test_fehler_und_noch_einmal(self):
        self.an()
        b = self.st.bitte("Katze", "malen", BLATT)
        self.drucker.status = 0x0507
        self.st.entscheiden(b["nr"], True)
        self.assertIn("nimmt das Blatt nicht an", self.warte(b["nr"], "fehler")["grund"])
        self.assertTrue(os.path.exists(self.st._bild(b["nr"])))
        self.drucker.status = 0
        self.st.entscheiden(b["nr"], True)
        self.warte(b["nr"], "gedruckt")

    def test_abgebrochen(self):
        self.an()
        self.drucker.zustand = 8
        b = self.st.bitte("Katze", "malen", BLATT)
        self.st.entscheiden(b["nr"], True)
        self.assertIn("abgebrochen", self.warte(b["nr"], "fehler")["grund"])

    def test_gleiches_blatt_nur_einmal_und_viele(self):
        self.an()
        a = self.st.bitte("Katze", "malen", BLATT)
        self.assertEqual(self.st.bitte("Katze", "malen", BLATT)["nr"], a["nr"])
        self.assertEqual(len(self.gemeldet), 1)
        for i in range(drucken.OFFEN_MAX - 1):
            self.st.bitte("Bild", "foto", BLATT + bytes([i]))
        with self.assertRaisesRegex(ValueError, "warten schon"):
            self.st.bitte("Bild", "foto", BLATT + b"zu viel")

    def test_kein_bild(self):
        self.an()
        for roh in (b"", b"\x89PNG", b"<svg>"):
            with self.assertRaises(ValueError):
                self.st.bitte("x", "malen", roh)
        with self.assertRaises(ValueError):
            self.st.bitte("x", "fremd", BLATT)

    def test_neustart_druckt_nicht_von_selbst(self):
        self.an()
        b = self.st.bitte("Katze", "malen", BLATT)
        self.st._setze(b["nr"], "druckt")
        neu = drucken.Druckstelle(self.hub)
        self.assertEqual(neu.d["bitten"][0]["stand"], "fehler")

    def test_telegram_knopf(self):
        self.an()
        b = self.st.bitte("Katze", "malen", BLATT)
        self.assertIn("nicht gedruckt", self.hub.telegram.knopf_ausfuehren({"id": 1, "name": "Papa", "eltern": True}, "d:%d:n" % b["nr"]))

    def test_tux_bilder(self):
        os.makedirs(self.st._tux())
        for n in ("20261224101010.png", "20261224111111.png", "20261224111111-back.png", "x.dat"):
            with open(os.path.join(self.st._tux(), n), "wb") as f:
                f.write(b"\x89PNG")
        self.assertEqual([x["datei"] for x in self.st.tux_bilder()], ["20261224111111.png", "20261224101010.png"])
        with self.assertRaises(ValueError):
            self.st.tux_bild("../../einstellungen.json")

    def test_tux_bilder_ziehen_einmal_nach_malen_um(self):
        ziel = os.path.join(self.hub.ordner, "zeichnungen")
        os.makedirs(self.st._tux())
        for n in ("20261224101010.png", "20261224111111.png"):
            with open(os.path.join(self.st._tux(), n), "wb") as f:
                f.write(b"\x89PNG" + n.encode())
        self.assertEqual(self.st.tux_uebernehmen(ziel), 2)
        self.assertEqual(sorted(os.listdir(ziel)), ["zeichnung-20261224-101010.png", "zeichnung-20261224-111111.png"])
        self.assertEqual(self.st.tux_bilder(), [], "sonst stünde jedes Bild zweimal da")
        self.assertEqual(len([n for n in os.listdir(self.st._tux()) if n.endswith(".png")]), 2, "die Originale bleiben")
        os.remove(os.path.join(ziel, "zeichnung-20261224-101010.png"))
        self.assertEqual(self.st.tux_uebernehmen(ziel), 0, "gelöscht bleibt gelöscht")


BILDER_JS = """async () => {
  const c = document.createElement("canvas"); c.width = 900; c.height = 500; const g = c.getContext("2d");
  g.fillStyle = "#bde0fe"; g.fillRect(0, 0, 900, 500); g.fillStyle = "#2a9d5c"; g.fillRect(0, 380, 900, 120);
  g.fillStyle = "#ffd23f"; g.beginPath(); g.arc(150, 110, 70, 0, 7); g.fill(); g.fillStyle = "#e63946"; g.fillRect(500, 220, 200, 170);
  g.fillStyle = "#222"; g.font = "60px sans-serif"; g.fillText("Mein Haus", 420, 180);
  const { sende } = await import("/js/gemeinsam.js"); await sende("/api/zeichnung", { bild: c.toDataURL("image/png") }); }"""


def foto(seite, name):
    if os.environ.get("FF_FOTO"):
        seite.wait_for_timeout(700)                                     # Einblenden abwarten
        seite.screenshot(path=os.path.join(os.environ["FF_FOTO"], name + ".png"))


class AmFernseher(test_904.FernseherBasis):
    """Der ganze Weg im Browser: aussuchen, Vorschau, fragen, Eltern sagen ja, der (nachgebaute) Drucker bekommt das Blatt."""

    def setUp(self):
        super().setUp()
        self.drucker = Drucker()
        self.addCleanup(self.drucker.zu)
        self.hub.druckstelle.schlafen = lambda s: time.sleep(0.01)
        self.hub.einstellungen_aendern({"drucken": {"aktiv": True, "adresse": self.drucker.adresse}})
        self.seite.evaluate(BILDER_JS)

    def bitten(self, n):
        ende = time.time() + 8
        while time.time() < ende and len(self.hub.druckstelle.d["bitten"]) < n:
            self.seite.wait_for_timeout(50)
        self.assertEqual(len(self.hub.druckstelle.d["bitten"]), n)
        return self.hub.druckstelle.d["bitten"][-1]

    def test_malen_ausdrucken_und_freigeben(self):
        s = self.seite
        self.oeffne("spiel-malen", ".ml-kachel")
        s.locator(".ml-kachel", has_text="Ausdrucken").wait_for()
        while "Ausdrucken" not in s.inner_text(".ml-kachel.gewaehlt"):
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".dr-kachel.gewaehlt")
        foto(s, "druck-auswahl")
        s.keyboard.press("Enter")
        s.wait_for_selector(".dr-blatt.quer canvas")
        foto(s, "druck-frage")
        s.keyboard.press("Enter")
        b = self.bitten(1)
        self.assertEqual((b["art"], b["stand"], b["quer"]), ("malen", "offen", True))
        self.assertEqual(self.drucker.blaetter, [])
        s.wait_for_selector(".dr-box", state="detached")
        s.wait_for_selector(".dr-stand b")
        self.eltern(b)

    def eltern(self, b):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        srv = test_904.web.baue_server(test_904.web.LanHandler, self.hub, os.path.join(test_904.REPO, "web"), os.path.join(self.ordner, "zeichnungen"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        e = self.seite.context.browser.new_page(viewport={"width": 420, "height": 1500}, bypass_csp=True)
        e.on("pageerror", lambda f: self.fehler.append(str(f)))
        e.goto("http://127.0.0.1:%d/eltern.html" % srv.server_address[1])
        e.fill("input", PIN)
        e.keyboard.press("Enter")
        e.wait_for_selector(".eh-inhalt .eh-druckblatt")                   # steht schon auf „Heute“
        e.evaluate("location.hash = '#familie/drucken'")
        e.locator("h3", has_text="Drucker").wait_for()
        e.wait_for_function("document.querySelector('.eh-druckblatt')?.naturalWidth > 0")
        self.assertGreater(e.evaluate("(() => { const b = document.querySelector('.eh-druckblatt'); return b.naturalWidth / b.naturalHeight; })()"), 1.3, "quer gemalt, quer gezeigt")
        foto(e, "druck-eltern")
        e.get_by_role("button", name="Drucken", exact=True).click()
        ende = time.time() + 6
        while time.time() < ende and b["stand"] != "gedruckt":
            time.sleep(.05)
        self.assertEqual((b["stand"], len(self.drucker.blaetter)), ("gedruckt", 1))

    def test_galerie_und_stop(self):
        s = self.seite
        self.oeffne("spiel-malen", ".ml-kachel")
        while "Meine Bilder" not in s.inner_text(".ml-kachel.gewaehlt"):
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".galerie-bild")
        s.keyboard.press("Enter")
        s.locator(".knopf.gewaehlt", has_text="Weitermalen").wait_for()      # 9.1
        s.keyboard.press("ArrowDown")
        s.locator(".knopf.gewaehlt", has_text="Ausdrucken").wait_for()
        s.keyboard.press("Enter")
        s.wait_for_selector(".dr-blatt canvas")
        s.keyboard.press("Escape")
        s.wait_for_selector(".dr-box", state="detached")
        self.assertEqual(s.locator(".galerie-bild").count(), 1)
        self.assertEqual(self.hub.druckstelle.d["bitten"], [])

    def test_urkunde_gleich_beim_abzeichen(self):
        """9.1: Am Ende der Runde ist „Urkunde ausdrucken“ der erste, schon gewählte Knopf; bei zwei Abzeichen kommt danach die zweite."""
        s = self.seite
        self.hub.einstellungen_aendern({"inhalte": {"klasse": 3}})
        s.reload()
        s.wait_for_selector(".kachel[data-id=ordner-lernen]")
        self.hub.lernort.urkunde = lambda sid: {"name": "Mia", "station": sid, "symbol": "🦴", "ziel": "", "fach": "Sachkunde", "datum": "2026-12-20", "aelter": False}
        s.evaluate("document.querySelector('.kachel[data-id=ordner-lernen]').click()")
        s.wait_for_selector(".lo-start .lo-held")
        s.evaluate("""async () => { const { runde } = await import('/js/spiele/lern-runde.js'); const { hole, sende } = await import('/js/gemeinsam.js');
          const ende = { art: 'tag', richtig: 9, gesamt: 10, zurueck: 0, sekunden: 240, sterne: 3, sticker: [], serie: { tage: 1, joker: 2 }, truhe: 'zu',
            woche: { fertig: 1, ziel: 4, tage: Array(7).fill({}) }, ereignisse: ['Steinzeit', 'Wald'].map((n) => ({ art: 'gekonnt', sid: n, name: n, diamanten: 1 })) };
          const r = runde({ box: document.querySelector('.lernort'), u: { aelter: false, franzi: true }, zurueck() { window.__zurueck = true; }, nochmal() {},
            api: { hole, sende: (p, d) => (p === '/api/lernen/ende' ? Promise.resolve(ende) : sende(p, d)), hinweis() {} } }, { runde: 1, pos: 1, gesamt: 1, erg: [], aufgabe: null });
          window.FernsehFranzi.zustand.overlay = { ...r, id: 'spiel-lernen' }; }""")
        s.locator(".le-druck.gewaehlt").wait_for()
        foto(s, "druck-ende")
        for n, name in enumerate(("Steinzeit", "Wald"), 1):
            self.assertIn(name, s.inner_text(".le-druck"))
            s.keyboard.press("Enter")
            s.wait_for_selector(".dr-blatt.quer canvas")
            s.keyboard.press("Enter")
            self.assertEqual(self.bitten(n)["titel"], "Urkunde: " + name)
            s.wait_for_selector(".dr-box", state="detached")
        s.wait_for_selector(".le-gefragt")
        s.keyboard.press("Enter")
        self.assertTrue(s.evaluate("window.__zurueck"))

    def test_urkunde(self):
        s = self.seite
        self.hub.einstellungen_aendern({"inhalte": {"klasse": 3}})
        s.reload()
        s.wait_for_selector(".kachel[data-id=ordner-lernen]")
        self.hub.lernort.statistik_echt = self.hub.lernort.statistik
        self.hub.lernort.statistik = lambda: dict(self.hub.lernort.statistik_echt(), abzeichen=[
            {"sid": "sachkunde-3-raum/steinzeit", "name": "Steinzeit", "symbol": "🦴", "fach": "sachkunde", "seit": "2026-12-20"}])
        self.hub.lernort.urkunde = lambda sid: {"name": "Mia", "station": "Steinzeit", "symbol": "🦴", "ziel": "Ich weiß, wie die Menschen in der Steinzeit lebten.",
                                                "fach": "Sachkunde", "datum": "2026-12-20", "aelter": False}
        s.evaluate("document.querySelector('.kachel[data-id=ordner-lernen]').click()")
        s.wait_for_selector(".lo-start")
        s.locator(".lo-unten .b-knopf:nth-child(2)").click()
        s.locator(".lo-medaille").click()
        s.locator(".b-knopf", has_text="Urkunde ausdrucken").wait_for()
        foto(s, "druck-abzeichen")
        s.locator(".b-knopf", has_text="Urkunde ausdrucken").click()
        s.wait_for_selector(".dr-blatt.quer canvas")
        foto(s, "druck-urkunde")
        s.keyboard.press("Enter")
        self.assertEqual(self.bitten(1)["art"], "urkunde")
        s.wait_for_selector(".dr-box", state="detached")
        s.keyboard.press("Escape")
        s.wait_for_selector(".lo-abz")

    def test_fotoalbum(self):
        s = self.seite
        self.hub.einstellungen_aendern({"fotoalbum": {"erlaubt": True}})
        s.reload()
        self.oeffne("spiel-fotoalbum", ".fa-kopf, .overlay .knopf")
        while "Meine Bilder" not in s.inner_text(".overlay .knopf.gewaehlt"):
            s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".fa-foto")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")
        s.locator(".fa-menue .knopf", has_text="Ausdrucken").wait_for()
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".dr-blatt.quer canvas")
        s.keyboard.press("Enter")
        self.bitten(1)

    def test_ohne_drucker_kein_knopf(self):
        self.hub.einstellungen_aendern({"drucken": {"aktiv": False}})
        self.oeffne("spiel-malen", ".ml-kachel")
        self.assertEqual(self.seite.locator(".ml-kachel", has_text="Ausdrucken").count(), 0)


if __name__ == "__main__":
    unittest.main()
