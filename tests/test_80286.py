"""8.0.286: Sprachsteuerung - Wortschatz, Deutung, Erkennungs-Prozess (Attrappe statt Vosk), Hub und Routen.

Historie: entstanden mit 8.0.286. 8.0.302: die 0 der Fernbedienung ist auch Sprechtaste (test_null_*).
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import hoeren, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from test_bass_mikro import port_frei  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ATTRAPPE = [sys.executable, os.path.join(REPO, "tests", "hoeren_attrappe.py")]
KACHELN = [{"id": "spiel-bassabenteuer", "name": "Bass-Abenteuer 🎸"}, {"id": "musik", "name": "Musik"},
           {"id": "spiel-franzi", "name": "Franzi"}, {"id": "x", "name": "7"}]


def pcm(text):
    return b"TEXT:" + text.encode("utf-8") + b"\0" * 64


class Wortschatz(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(hoeren.normal("  Bass-Abenteuer 🎸! "), "bass abenteuer")
        self.assertEqual(hoeren.normal("Öffne MUSIK"), "öffne musik")

    def test_grammatik(self):
        g = hoeren.grammatik("befehl", KACHELN)
        for satz in ("bass abenteuer", "öffne musik", "ich will franzi", "zurück", "wie spät ist es"):
            self.assertIn(satz, g)
        self.assertNotIn("7", g)                                     # Ziffern-Namen sind nicht sprechbar
        self.assertIn("nein", hoeren.grammatik("janein"))
        self.assertNotIn("musik", hoeren.grammatik("janein", KACHELN))

    def test_deuten(self):
        d = lambda t, art="befehl": hoeren.deuten(t, art, KACHELN)   # noqa: E731
        self.assertEqual(d("öffne bass abenteuer"), {"aktion": "oeffne", "app": "spiel-bassabenteuer"})
        self.assertEqual(d("Musik"), {"aktion": "oeffne", "app": "musik"})
        self.assertEqual(d("zurück"), {"aktion": "taste", "taste": "Escape"})
        self.assertEqual(d("lauter")["richtung"], "lauter")
        self.assertIn("Musik", d("hilfe")["hilfe"])
        self.assertEqual(d("nächstes lied"), {"aktion": "taste", "taste": "MediaTrackNext"})       # 8.0.294
        self.assertEqual(d("erledigt"), {"aktion": "taste", "taste": "Enter"})                    # 8.0.295: Mein Tag
        self.assertEqual(d("quatsch"), {"aktion": "nichts"})
        self.assertEqual(d("nö", "janein"), {"aktion": "antwort", "wert": "nein"})
        self.assertEqual(d("na klar", "janein"), {"aktion": "antwort", "wert": "ja"})
        self.assertEqual(d("keine ahnung", "janein")["wert"], "weiss-nicht")
        self.assertEqual(d("musik", "janein"), {"aktion": "nichts"})
        self.assertEqual(d(""), {"aktion": "nichts"})


class Prozess(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-hoeren-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_ohne_einrichtung(self):
        h = hoeren.Hoeren(self.ordner)
        s = h.stand()
        self.assertFalse(s["bereit"])
        self.assertEqual(len(s["fehlt"]), 2)
        with self.assertRaises(ValueError):
            h.erkenne(pcm("ja"), ["ja"])

    def test_eingerichtet_erkennt_man_am_ordner(self):
        py, modell = hoeren.pfade(self.ordner)
        os.makedirs(os.path.dirname(py))
        os.makedirs(os.path.join(modell, "am"))
        with open(py, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(py, 0o755)
        self.assertTrue(hoeren.stand(self.ordner)["bereit"])

    def test_erkennen_neustart_und_unbekannte_woerter(self):
        h = hoeren.Hoeren(self.ordner, befehl=ATTRAPPE)
        self.addCleanup(h.schliessen)
        self.assertEqual(h.erkenne(pcm("ja"), ["Ja", "nein"])["text"], "ja")
        self.assertEqual(h.erkenne(pcm("vielleicht"), ["ja", "nein"])["text"], "")     # nicht in der Liste
        with self.assertRaises(ValueError):
            h.erkenne(b"ABSTURZ" + b"\0" * 10, ["ja"])                               # Prozess weg -> sauberer Fehler
        self.assertEqual(h.erkenne(pcm("nein"), ["ja", "nein"])["text"], "nein")       # startet von selbst neu
        h.erkenne(pcm("ja"), ["ja", "xyzzy kachel"])
        self.assertEqual(h.stand()["unbekannt"], ["xyzzy kachel"])                   # für den Elternbereich
        with self.assertRaises(ValueError):
            h.erkenne(b"", ["ja"])
        with self.assertRaises(ValueError):
            h.erkenne(b"\0" * (hoeren.PCM_MAX + 1), ["ja"])


class HubUndRouten(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-hoeren-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.hub.HOEREN_BEFEHL = ATTRAPPE
        self.addCleanup(lambda: self.hub._hoeren and self.hub._hoeren.schliessen())

    def test_aus_bis_die_eltern_einschalten(self):
        self.assertFalse(self.hub.hoeren_stand()["an"])
        with self.assertRaises(ValueError):
            self.hub.hoeren("janein", pcm("ja"))
        self.hub.einstellungen_aendern({"sprache": {"aktiv": True}})
        self.assertEqual(self.hub.hoeren("janein", pcm("ja"))["aktion"], {"aktion": "antwort", "wert": "ja"})
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"sprache": {"aktiv": "ja"}})

    def test_diktat_ist_freier_text_und_steht_nicht_im_protokoll(self):
        """v9: Text für eine Nachricht - keine Befehle, kein Wortlaut im Protokoll."""
        self.hub.einstellungen_aendern({"sprache": {"aktiv": True}})
        erg = {"text": "ich komme morgen zurück", "sicher": 0.9}
        with mock.patch.object(self.hub, "_hoerer") as h, self.assertNoLogs("fernsehfranzi", "INFO") if hasattr(self, "assertNoLogs") else mock.MagicMock():
            h.return_value.erkenne.return_value = dict(erg)
            self.assertEqual(self.hub.hoeren("diktat", b"x")["aktion"], {"aktion": "text"})
            h.return_value.erkenne.assert_called_once_with(b"x", [], frei=True)
            h.return_value.erkenne.return_value = {"text": "", "sicher": 0}
            self.assertEqual(self.hub.hoeren("diktat", b"x")["aktion"], {"aktion": "nichts"})

    def test_kachelnamen_aus_der_startseite(self):
        self.hub.einstellungen_aendern({"sprache": {"aktiv": True}})
        name = next(k for k in self.hub.kacheln() if hoeren.normal(k.get("name")))
        erg = self.hub.hoeren("befehl", pcm(hoeren.normal(name["name"])))
        self.assertEqual(erg["aktion"]["aktion"], "oeffne")
        self.assertEqual(erg["aktion"]["app"], next(k["id"] for k in self.hub.kacheln()
                                                     if hoeren.normal(k.get("name")) == hoeren.normal(name["name"])))

    def test_route_am_fernseher(self):
        self.hub.einstellungen_aendern({"sprache": {"aktiv": True}})
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"),
                                 ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d" % server.server_address[1]

        def frage(pfad, daten=None):
            return json.loads(urllib.request.urlopen(urllib.request.Request(
                url + pfad, daten, {"Content-Type": "application/octet-stream", "X-FF-Token": self.hub.token})).read())
        self.assertTrue(frage("/api/hoeren")["an"])
        self.assertEqual(frage("/api/hoeren?art=befehl", pcm("zurück"))["aktion"]["taste"], "Escape")
        self.assertEqual(frage("/api/hoeren?art=janein", pcm("nein"))["aktion"]["wert"], "nein")
        self.assertIn("bereit", frage("/api/hoeren/wecken", b"{}"))
        with self.assertRaises(urllib.error.HTTPError):
            frage("/api/hoeren?art=befehl", b"")


def sprech_wav(pfad, rate=48000):
    """Test-Mikrofon: kurz leises Zimmer, dann eine gute Sekunde „Stimme“ (Grundton + Obertöne), dann Stille."""
    import math
    import random
    import struct
    import wave
    random.seed(2)
    werte = []
    for i in range(int(rate * 4.0)):
        t = i / rate
        w = random.uniform(-0.004, 0.004)
        if 0.8 <= t < 2.0:
            w += 0.35 * sum(math.sin(2 * math.pi * 210 * k * t) / k for k in (1, 2, 3)) * (0.6 + 0.4 * math.sin(2 * math.pi * 4 * t))
        werte.append(max(-1, min(1, w)))
    with wave.open(pfad, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"".join(struct.pack("<h", int(w * 32000)) for w in werte))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    """Sprechtaste F8 -> Aufnahme mit dem Test-Mikrofon -> Server (Attrappe) -> Aktion auf der Startseite."""

    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-hoeren-tv-")
        cls.wav = os.path.join(cls.ordner, "sprechen.wav")
        sprech_wav(cls.wav)
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.HOEREN_BEFEHL = ATTRAPPE
        cls.hub.einstellungen_aendern({"sprache": {"aktiv": True}})
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            "--use-file-for-fake-audio-capture=%s" % cls.wav, "--autoplay-policy=no-user-gesture-required"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        if cls.hub._hoeren:
            cls.hub._hoeren.schliessen()
        os.environ.pop("HOEREN_ATTRAPPE_TEXT", None)
        shutil.rmtree(cls.ordner, True)

    def seite(self):
        kontext = self.browser.new_context(viewport={"width": 1600, "height": 900}, permissions=["microphone"])
        self.addCleanup(kontext.close)
        seite = kontext.new_page()
        fehler = []
        seite.on("pageerror", lambda e: fehler.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(fehler, []))
        seite.goto(URL + "/")
        seite.wait_for_selector(".kachel")
        return seite

    def sprich(self, seite, text):
        if self.hub._hoeren:
            self.hub._hoeren.schliessen()                 # neuer Prozess liest den neuen Satz aus der Umgebung
        os.environ["HOEREN_ATTRAPPE_TEXT"] = text
        seite.keyboard.press("F8")
        seite.wait_for_selector("#sprach-blase.zeigen.hoert", timeout=5000)
        seite.wait_for_selector("#sprach-blase.zeigen.ok, #sprach-blase.zeigen.nichts", timeout=15000)
        return seite.inner_text("#sprach-blase")

    def test_hilfe_und_kachel_oeffnen(self):
        seite = self.seite()
        self.assertIn("Sag zum Beispiel", self.sprich(seite, "hilfe"))
        kachel = next(k for k in self.hub.kacheln() if k["id"] == "spiel-memory")      # auch Kacheln in Ordnern gehen
        self.sprich(seite, "öffne " + hoeren.normal(kachel["name"]))
        seite.wait_for_function("id => FernsehFranzi.zustand.overlay && FernsehFranzi.zustand.overlay.id === id", arg=kachel["id"],
                                timeout=10000)
        self.sprich(seite, "zurück")
        seite.wait_for_function("() => !FernsehFranzi.zustand.overlay", timeout=10000)

    def test_sprechtaste_in_der_tastenhilfe(self):
        seite = self.seite()
        seite.wait_for_selector("#sprech-hinweis", timeout=10000)
        self.assertIn("Sprechen", seite.inner_text("#hilfe"))

    def test_unverstanden(self):
        seite = self.seite()
        self.assertIn("nicht verstanden", self.sprich(seite, "blubb"))

    def test_null_ist_sprechtaste(self):
        """8.0.302: Auf der Startseite haben Kacheln nur 1 … 9 - die 0 der Fernbedienung startet das Zuhören."""
        seite = self.seite()
        if self.hub._hoeren:
            self.hub._hoeren.schliessen()
        os.environ["HOEREN_ATTRAPPE_TEXT"] = "hilfe"
        seite.keyboard.press("0")
        seite.wait_for_selector("#sprach-blase.zeigen.hoert", timeout=5000)
        seite.wait_for_selector("#sprach-blase.zeigen.ok", timeout=15000)
        self.assertIn("Sag zum Beispiel", seite.inner_text("#sprach-blase"))
        seite.wait_for_selector("#sprech-hinweis", timeout=10000)
        self.assertIn("0", seite.inner_text("#sprech-hinweis"))

    def test_null_bleibt_im_spiel_das_ziffern_braucht(self):
        """PIN, Gutschein, Tonstudio nehmen die 0 selbst; ein Spiel, das sie nicht braucht, gibt sie als Sprechtaste weiter;
        hört das Spiel selbst zu (Franzi fragt), geht die 0 zuerst dorthin."""
        seite = self.seite()
        seite.evaluate("""() => { window.__t = []; window.__s = 0;
            FernsehFranzi.zustand.overlay = { id: "probe", taste: (t) => { window.__t.push(t); return t === "0"; } }; }""")
        seite.keyboard.press("0")
        seite.wait_for_timeout(400)
        self.assertEqual(seite.evaluate("window.__t"), ["0"])
        self.assertFalse(seite.is_visible("#sprach-blase.zeigen"))
        seite.evaluate("""() => { FernsehFranzi.zustand.overlay = { id: "probe2", taste: () => false,
            sprechTaste: () => { window.__s++; return true; } }; }""")
        seite.keyboard.press("0")
        seite.wait_for_timeout(300)
        self.assertEqual(seite.evaluate("window.__s"), 1)
        self.assertFalse(seite.is_visible("#sprach-blase.zeigen"))
        seite.evaluate("""() => { FernsehFranzi.zustand.overlay = { id: "probe3", taste: () => false }; }""")
        if self.hub._hoeren:
            self.hub._hoeren.schliessen()
        os.environ["HOEREN_ATTRAPPE_TEXT"] = "hilfe"
        seite.keyboard.press("0")
        seite.wait_for_selector("#sprach-blase.zeigen.hoert", timeout=5000)
        seite.evaluate("() => { FernsehFranzi.zustand.overlay = null; }")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternKarte(unittest.TestCase):
    def test_schalter_stand_und_handy_breite(self):
        ordner = tempfile.mkdtemp(prefix="ff-hoeren-eltern-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(url)
            s.fill(".eh-pin", "482913")
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.goto(url + "#mehr/sprache")
            s.wait_for_selector("text=Noch nicht eingerichtet")
            self.assertIn("F8", s.inner_text("body"))
            s.locator(".eh-karte:has-text('Sprachsteuerung') input.eh-schalter").first.check()
            for _ in range(50):
                if (hub.einstellungen.get("sprache") or {}).get("aktiv"):
                    break
                s.wait_for_timeout(100)
            self.assertTrue(hub.einstellungen["sprache"]["aktiv"])
            rechts = s.evaluate("() => Math.max(...[...document.querySelectorAll('.eh-karte *')].map((x) => x.getBoundingClientRect().right))")
            self.assertLessEqual(rechts, 390)
            b.close()
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
