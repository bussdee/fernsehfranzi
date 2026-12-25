"""9.0.6: Musik per Sprache („Spiel <Künstler>“, auch englische Namen), „Meintest du …?“ mit Merken, Antworten auf Fragen."""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import hoeren, sprachantwort, sprachmusik, web  # noqa: E402
from test_80286 import ATTRAPPE, pcm, sprech_wav  # noqa: E402
from test_bass_mikro import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ORDNER = ["Alanis Morissette", "Asking Alexandria", "CRO", "Casper", "Die Schlümpfe - Megaparty (Volume 2)_(1995)_(192 kbps)",
          "Rolf Zuckowski - Rolfs Top 100 (5 CD's)_(2007)", "Simone Sommerland - Die 30 besten Kinder-Balladen (2020)_(320 kbits)",
          "Simone Sommerland - Schlaflieder 2"]


def liste(app, pfad=""):
    if pfad:
        return {"ordner": [], "titel": [{"name": "Lied %d.mp3" % i, "pfad": "%s/Lied %d.mp3" % (pfad, i)} for i in (1, 2)], "stand": None}
    return {"ordner": [{"name": n, "pfad": "@2/" + n} for n in ORDNER], "titel": [], "stand": None}


def hub_mit_musik(ordner):
    hub = neuer_hub(ordner, Uhr(MITTWOCH))
    hub.HOEREN_BEFEHL = ATTRAPPE
    hub.einstellungen_aendern({"sprache": {"aktiv": True}})
    kacheln = hub.kacheln
    hub.kacheln = lambda *a, **k: kacheln(*a, **k) + [{"id": "archiv-musik", "name": "Musik", "typ": "hoerbuch", "symbol": "musik"}]
    hub.hoerbuch_liste = liste
    hub._hoerbuch_app = lambda app: {"id": app, "start": "https://musik.beispiel/share/x", "typ": "hoerbuch"}
    return hub


class Namen(unittest.TestCase):
    def test_ordnernamen(self):
        self.assertEqual(sprachmusik.namen_aus(ORDNER[5]), ["rolf zuckowski", "rolfs top"])
        self.assertEqual(sprachmusik.namen_aus(ORDNER[4]), ["die schlümpfe", "megaparty"])
        self.assertEqual(sprachmusik.namen_aus("2 (2020)"), [])

    def test_kern(self):
        for satz, erwartet in (("spiel bitte musik von cro", ("cro", True)), ("spiel mir was von casper", ("casper", True)), ("cro", ("cro", False)),
                               ("ich will rolf zuckowski hören", ("rolf zuckowski", True)), ("spiel", ("", True))):
            self.assertEqual(sprachmusik.kern_von(satz), erwartet, satz)

    def test_klang(self):
        self.assertEqual(sprachmusik.koelner("Meier"), sprachmusik.koelner("Mayr"))
        self.assertGreater(sprachmusik.aehnlich("es king alexandra", "asking alexandria"), 0.8)
        self.assertGreater(sprachmusik.aehnlich("rolf zukowski", "rolf zuckowski"), 0.9)
        self.assertLess(sprachmusik.aehnlich("keks wache", "alanis morissette"), sprachmusik.FRAGEN)


class Erkennen(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-906-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = hub_mit_musik(self.ordner)
        self.addCleanup(lambda: self.hub._hoeren and self.hub._hoeren.schliessen())

    def sag(self, text):
        return self.hub.hoeren("befehl", pcm(text))["aktion"]

    def test_kuenstler_direkt_mit_allen_alben(self):
        a = self.sag("spiel simone sommerland")
        self.assertEqual((a["aktion"], a["art"], a["name"]), ("musik", "ordner", "Simone Sommerland"))
        self.assertEqual(a["pfade"], ["@2/" + ORDNER[6], "@2/" + ORDNER[7]])

    def test_englischer_name_nach_klang(self):
        a = self.sag("spiel es king alexandra")
        self.assertEqual((a["aktion"], a["name"]), ("musik", "Asking Alexandria"))

    def test_unsicher_fragt_und_merkt_sich_die_antwort(self):
        a = self.sag("spiel alle nichts moritz")
        self.assertEqual(a["aktion"], "musik_wahl")
        self.assertIn("Alanis Morissette", [w["name"] for w in a["wahl"]])
        ziel = next(w for w in a["wahl"] if w["name"] == "Alanis Morissette")
        self.assertEqual(self.hub.sprachmusik.gemeint({"gehoert": a["gehoert"], "art": ziel["art"], "pfade": ziel["pfade"]}), {"ok": True})
        self.assertEqual(self.sag("spiel alle nichts moritz")["name"], "Alanis Morissette")
        for falsch in ({}, {"gehoert": "x y", "art": "ordner", "pfade": ["../etc"]}, None):
            with self.assertRaises(ValueError):
                self.hub.sprachmusik.gemeint(falsch)

    def test_befehle_und_unbekanntes(self):
        self.assertEqual(self.sag("spiel musik"), {"aktion": "musik", "art": "zufall"})
        self.assertEqual(self.sag("meine lieblingslieder")["art"], "lieblinge")
        self.assertEqual(self.sag("was läuft"), {"aktion": "was_laeuft"})
        self.assertEqual(self.sag("musik"), {"aktion": "oeffne", "app": "archiv-musik"})
        self.assertEqual(self.sag("zurück")["taste"], "Escape")
        self.assertEqual(self.sag("spiel pumuckl")["aktion"], "musik_unbekannt")
        self.assertEqual(self.sag("blubb"), {"aktion": "nichts"}, "ohne „spiel“ wird nichts geraten")

    def test_ohne_musik_wie_bisher(self):
        self.hub.kacheln = type(self.hub).kacheln.__get__(self.hub)
        with mock.patch.object(self.hub, "hoerbuch_liste", side_effect=AssertionError("nicht fragen")):
            self.assertEqual(self.sag("spiel musik"), {"aktion": "nichts"})

    def test_musik_quelle_weg(self):
        self.hub.hoerbuch_liste = mock.Mock(side_effect=ValueError("weg"))
        self.assertEqual(self.sag("spiel musik")["art"], "zufall")
        self.assertEqual(self.sag("hilfe")["aktion"], "hilfe")

    def test_fragen(self):
        self.assertIn("Mittwoch", self.sag("welcher tag ist heute")["text"])
        for saetze, art in sprachantwort.FRAGEN:
            for s in saetze:
                self.assertEqual(hoeren.normal(s), s, "so schreibt es die Erkennung")
            with self.assertNoLogs("fernsehfranzi.sprachantwort", "ERROR") if hasattr(self, "assertNoLogs") else mock.MagicMock():
                a = self.sag(saetze[0])
            self.assertEqual(a["aktion"], "sagen")
            self.assertGreater(len(a["text"]), 10)
            self.assertNotIn("weiß ich gerade nicht", a["text"] if art != "wetter" else "", art)
        self.assertIn("💎", self.sag("wie viele diamanten habe ich")["text"] + "💎" * (not self.hub.diamanten_status(self.hub.uhr())))

    def test_antwort_wetter_und_hausaufgaben(self):
        w = {"aktiv": True, "daten": {"symbol": "🌧️", "text": "Regen", "temp": 7, "tage": [{"name": "Heute", "max": 9}],
                                      "regen": {"text": "Regen ab 15 Uhr"}, "anziehen": "Warme Jacke · Mütze"}}
        with mock.patch.object(self.hub.wetter, "fuer_tv", return_value=w):
            self.assertEqual(sprachantwort.antwort(self.hub, "wetter"), "🌧️ Regen, gerade 7 Grad, heute bis 9 Grad. Regen ab 15 Uhr. Warme Jacke, Mütze.")
        stand = {"stand": {"hausaufgaben": [{"fach": "Mathe", "titel": "S. 12", "faellig_text": "morgen"}] * 4}}
        with mock.patch.object(self.hub.schule, "bereit", return_value=True), mock.patch.object(self.hub.schule, "fuer_tv", return_value=stand):
            self.assertIn("Mathe: S. 12 (morgen)", sprachantwort.antwort(self.hub, "hausaufgaben"))

    def test_liste_wird_nicht_zu_lang(self):
        with mock.patch.object(self.hub, "hoerbuch_liste", return_value={"ordner": [{"name": "Band %s%s" % (a, b), "pfad": a + b} for a in "abcdefghijklmnop" for b in "abcdefghijklmnop"]}):
            g = hoeren.grammatik("befehl", self.hub.kacheln(), self.hub.sprachmusik.saetze())
        self.assertLessEqual(len(g), hoeren.SAETZE_MAX)
        self.assertIn("zurück", g)
        self.assertIn("öffne musik", g)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-906-tv-")
        cls.wav = os.path.join(cls.ordner, "sprechen.wav")
        sprech_wav(cls.wav)
        cls.hub = hub_mit_musik(cls.ordner)
        cls.hub.starte = lambda app, **k: (True, "")
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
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

    def sprich(self, seite, text):
        if self.hub._hoeren:
            self.hub._hoeren.schliessen()
        os.environ["HOEREN_ATTRAPPE_TEXT"] = text
        seite.keyboard.press("F8")
        seite.wait_for_selector("#sprach-blase.zeigen.hoert", timeout=5000)

    def test_spielen_fragen_und_waehlen(self):
        seite = self.browser.new_context(viewport={"width": 1920, "height": 1080}, permissions=["microphone"]).new_page()
        self.addCleanup(seite.context.close)
        fehler = []
        seite.on("pageerror", lambda e: fehler.append(str(e)))
        seite.goto(URL + "/")
        seite.wait_for_selector(".kachel")
        self.sprich(seite, "welcher tag ist heute")
        seite.wait_for_function("() => /Mittwoch/.test(document.querySelector('#sprach-blase').textContent)", timeout=15000)
        self.sprich(seite, "spiel casper")
        seite.wait_for_function("() => /Lied \\d/.test(document.querySelector('.mu-leiste')?.textContent || '')", timeout=15000)
        self.assertIn("Casper", seite.inner_text(".mu-leiste"))
        self.sprich(seite, "spiel alle nichts moritz")
        seite.wait_for_selector(".sprach-wahl .b-knopf.gewaehlt", timeout=15000)
        seite.wait_for_timeout(300)
        if os.environ.get("FF_BILD"):
            seite.screenshot(path=os.environ["FF_BILD"])
        self.assertIn("Alanis Morissette", seite.inner_text(".sprach-wahl"))
        for _ in range(5):
            if "Alanis" in seite.inner_text(".sprach-wahl .gewaehlt"):
                break
            seite.keyboard.press("ArrowDown")
        seite.keyboard.press("Enter")
        seite.wait_for_function("() => /Lied \\d/.test(document.querySelector('.mu-leiste')?.textContent || '')", timeout=15000)
        self.assertIn("Alanis", seite.inner_text(".mu-leiste"))
        ende = time.monotonic() + 5
        while not self.hub.sprachmusik._gelernt() and time.monotonic() < ende:
            time.sleep(0.05)
        self.assertEqual(list(self.hub.sprachmusik._gelernt()), ["alle nichts moritz"])
        self.sprich(seite, "musik aus")
        seite.wait_for_function("() => !FernsehFranzi.zustand.overlay", timeout=15000)
        self.assertEqual(fehler, [])


if __name__ == "__main__":
    unittest.main()
