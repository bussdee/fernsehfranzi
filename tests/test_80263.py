"""8.0.262/8.0.263: Hydrogen als Programm-Kachel; eigene Englisch-Wörter mit Piper auf dem Gerät vorsprechen."""
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import programme, sprechen, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

# Ein „Piper“, der nur eine WAV-Attrappe schreibt (der echte läuft nur am Gerät)
FAKE = """#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = "--output_file" ] && ziel="$2"; shift; done
cat > /dev/null
head -c 4000 /dev/zero > "$ziel"
"""


def piper_einrichten(ordner):
    os.makedirs(os.path.join(ordner, "piper", "piper"), exist_ok=True)
    p = os.path.join(ordner, "piper", "piper", "piper")
    with open(p, "w") as f:
        f.write(FAKE)
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    open(os.path.join(ordner, "piper", "en_GB-test.onnx"), "w").close()


class Hydrogen(unittest.TestCase):
    def test_eintrag(self):
        h = programme.PROGRAMME["hydrogen"]
        self.assertEqual(h["argv"], ["pw-jack", "hydrogen"])
        self.assertIn("hydrogen", h["paket"])
        self.assertTrue(h["jack_ausgaenge"].startswith("Hydrogen:"))


class Piper(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)

    def test_ohne_piper_nichts(self):
        s = sprechen.Sprecher(self.ordner.name)
        self.assertFalse(s.starte(["dog"]))
        self.assertFalse(s.stand(["dog"])["piper"])

    def test_erzeugt_und_liefert(self):
        piper_einrichten(self.ordner.name)
        hub = neuer_hub(self.ordner.name, Uhr(MITTWOCH))
        hub.einstellungen_aendern({"inhalte": {"witze": [], "quiz": [], "englisch": [{"en": "school bag", "de": "Schulranzen"}, {"en": "dog", "de": "Hund"}]}})
        for t in threading.enumerate():
            if t.name == "piper":
                t.join(10)
        self.assertEqual(hub.englisch_ton_liste(), {"school bag": "school-bag", "dog": "dog"})
        st = hub.eltern_daten()["englisch_ton"]
        self.assertEqual((st["piper"], st["fertig"], st["gesamt"]), (True, 2, 2))
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), self.ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        url = "http://127.0.0.1:%d" % srv.server_address[1]
        self.assertEqual(json.load(urllib.request.urlopen(url + "/api/englisch-ton-liste"))["dog"], "dog")
        r = urllib.request.urlopen(url + "/api/englisch-ton?name=school-bag")
        self.assertEqual((r.status, r.headers["Content-Type"], len(r.read())), (200, "audio/wav", 4000))
        for schlecht in ("../einstellungen", "x.wav", "nichtda"):
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(url + "/api/englisch-ton?name=" + schlecht)

    def test_fehler_wird_gemeldet(self):
        piper_einrichten(self.ordner.name)

        class R:
            returncode, stderr = 1, b"Stimme kaputt"
        s = sprechen.Sprecher(self.ordner.name, ausfuehren=lambda *a, **k: R())
        s.starte(["cat"], warten=True)
        self.assertEqual(s.stand(["cat"])["fertig"], 0)
        self.assertIn("Stimme kaputt", s.stand(["cat"])["fehler"])


class EnglischWoerterEingabe(unittest.TestCase):
    """8.0.265: Zeile ohne „=“ - nichts speichern, Text bleibt stehen, klarer Hinweis (vorher verschwand das Wort)."""
    def test_zeile_ohne_gleich(self):
        from playwright.sync_api import sync_playwright
        ordner = tempfile.TemporaryDirectory(); self.addCleanup(ordner.cleanup)
        piper_einrichten(ordner.name)
        hub = neuer_hub(ordner.name, Uhr(MITTWOCH))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), ordner.name + "/z", ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        pw = sync_playwright().start(); self.addCleanup(pw.stop)
        b = pw.chromium.launch(); self.addCleanup(b.close)
        s = b.new_page(viewport={"width": 1280, "height": 900})
        s.goto("http://127.0.0.1:%d/" % srv.server_address[1]); s.fill(".eh-pin", "482913"); s.click("text=Anmelden"); s.wait_for_selector(".eh-leiste")
        s.evaluate("location.hash = '#lernen/lernquiz'")   # 8.0.271: eigener Menüeintrag
        karte = s.locator(".eh-karte", has_text="Englisch-Wörter aus der Schule").first
        karte.wait_for()
        karte.locator("textarea").fill("dog = Hund\ncat")
        karte.get_by_text("Speichern").click()
        s.wait_for_timeout(600)
        self.assertEqual(karte.locator("textarea").input_value(), "dog = Hund\ncat")
        self.assertIn("Zeile 2", s.inner_text("body"))
        self.assertEqual((hub.einstellungen.get("inhalte") or {}).get("englisch", []), [])
        karte.locator("textarea").fill("dog = Hund\ncat = Katze")
        karte.get_by_text("Speichern").click()
        s.wait_for_timeout(800)
        self.assertEqual([w["en"] for w in hub.einstellungen["inhalte"]["englisch"]], ["dog", "cat"])
        # 8.0.266: die Ton-Anzeige frischt sich nach dem Speichern selbst auf (vorher blieb „0 von 0“ stehen)
        s.wait_for_function("() => [...document.querySelectorAll('.eh-karte')].some((k) => k.textContent.includes('2 von 2 Wörtern haben Ton'))", timeout=8000)

        # 8.0.267: Änderung von außen (z. B. am Fernseher/Telegram) erscheint ohne neues Anmelden
        hub.einstellungen_aendern({"inhalte": {"witze": [], "quiz": [], "englisch": [{"en": "bird", "de": "Vogel"}]}})
        s.evaluate("() => { document.activeElement?.blur(); document.dispatchEvent(new Event('visibilitychange')); }")
        s.wait_for_function("() => [...document.querySelectorAll('textarea')].some((t) => t.value === 'bird = Vogel')", timeout=8000)


if __name__ == "__main__":
    unittest.main()
