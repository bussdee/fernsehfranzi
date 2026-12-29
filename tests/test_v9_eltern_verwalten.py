"""v9 P13: Eltern-Seite - Suche springt zur einzelnen Einstellung, Personen verwalten, eigene Grafiken nur im erweiterten Modus."""
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Verwalten(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        o = tempfile.mkdtemp(prefix="ff-ev-")
        self.addCleanup(shutil.rmtree, o, True)
        self.hub = neuer_hub(o, Uhr(MITTWOCH))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.hub.einstellungen_aendern({"name": "Mia"})
        s = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(o, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        k = self.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        self.addCleanup(k.close)
        self.s, self.fehler, self.abrufe = k.new_page(), [], []
        self.s.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.s.on("console", lambda m: self.fehler.append(m.text) if m.type in ("error", "warning") else None)
        self.s.on("request", lambda r: self.abrufe.append(r.url))
        self.s.on("dialog", lambda d: d.accept())
        self.s.goto("http://127.0.0.1:%d/" % s.server_address[1])
        self.s.fill(".eh-pin", PIN)
        self.s.click("text=Anmelden")
        self.s.wait_for_selector(".eh-leiste")

    def tearDown(self):
        self.assertEqual(self.fehler, [])

    def seite(self, bereich):
        self.s.evaluate("b => { location.hash = '#' + b; }", bereich)
        self.s.wait_for_selector(".eh-abschnitt.offen[data-bereich=%s]" % bereich.split("/")[1])

    def suche(self, wort):
        self.s.evaluate("location.hash = '#menue'")
        self.s.locator(".eh-menue-suche:visible").fill(wort)
        return self.s.locator(".eh-such-treffer:visible a")

    def test_infos_holen_fragt_nicht_immer_oefter(self):
        """9.0.3: Jede neu gebaute Karte fragte ewig weiter nach dem Stand - am Ende über 2000-mal in der Minute."""
        s, laeuft = self.s, {"laeuft": True, "fertig": 1, "gesamt": 9, "gefunden": 1, "filme": 0, "musik": 0}
        s.route("**/api/eltern/metadaten", lambda r: r.fulfill(json=laeuft))
        self.seite("medien/videothek/infos")
        s.locator("button:has-text('Infos holen')").first.click()
        for _ in range(8):
            self.seite("medien/serien")
            self.seite("medien/videothek/infos")
        s.wait_for_timeout(2600)
        vorher = len(self.abrufe)
        s.wait_for_timeout(5200)
        zahl = len([a for a in self.abrufe[vorher:] if a.endswith("/api/eltern/metadaten")])
        self.assertGreater(zahl, 0, "der Stand läuft mit")
        self.assertLess(zahl, 14, "alte Karten fragen nicht weiter")

    def test_suche_springt_zur_einstellung(self):
        treffer = self.suche("pin wieder abfragen")
        self.assertIn("PIN wieder abfragen nach", treffer.first.inner_text())
        treffer.first.click()
        self.s.wait_for_selector(".eh-abschnitt.offen[data-bereich=geraet]")
        self.s.wait_for_selector(".eh-gefunden:has-text('PIN wieder abfragen nach')")
        self.assertTrue(self.s.evaluate("""() => { const r = [...document.querySelectorAll('.eh-zeile')].find((z) =>
            z.textContent.includes('PIN wieder abfragen nach')).getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }"""))

    def test_suche_ohne_netz_und_ohne_nebenwirkung(self):
        self.s.evaluate("location.hash = '#menue'")
        self.s.wait_for_timeout(500)
        self.abrufe.clear()
        vorher = self.s.evaluate("[window.fetch, window.setTimeout, document.createElement].map(String).join()")
        self.assertGreater(self.suche("zeit").count(), 3)
        self.assertEqual([a for a in self.abrufe if "/js/" not in a and "/api/eltern/daten" not in a and "/api/status" not in a], [])
        self.assertEqual(self.s.evaluate("[window.fetch, window.setTimeout, document.createElement].map(String).join()"), vorher)

    def test_suche_kennt_umgangssprache(self):
        for wort, ziel in (("backup", "geraet"), ("whatsapp", "telegram"), ("geschwister", "profile"), ("bastler", "geraet"), ("bildschirmzeit", "zeit")):
            with self.subTest(wort):
                self.assertIn(ziel, self.suche(wort).first.get_attribute("href"))

    def test_suche_kennt_jede_einstellung(self):
        """Jede Seite einmal wirklich öffnen: Was dort steht, muss die Suche finden (auch, was erst nachgeladen wird)."""
        self.hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": True}})
        self.s.reload()
        self.s.fill(".eh-pin", PIN)
        self.s.click("text=Anmelden")
        self.s.wait_for_selector(".eh-leiste")
        self.s.evaluate("location.hash = '#menue'")
        self.s.wait_for_selector(".eh-menue-gruppe")
        seiten = self.s.evaluate("""[...document.querySelectorAll('.eh-menue-gruppe a[href*="/"]')].map((a) => a.getAttribute('href').slice(1))""")
        self.assertGreater(len(seiten), 30)
        da = {}
        for s in seiten:
            self.seite(s)
            self.s.wait_for_timeout(350)
            da[s] = self.s.evaluate("""async () => (await import('/js/eltern-suche.js')).seiteDurchsehen(document.querySelector('main'))
                .filter((x) => !x.knopf).map((x) => x.titel)""")
        self.s.evaluate("location.hash = '#menue'")
        self.s.wait_for_selector("main .eh-menue-suche")
        fehlt = self.s.evaluate("""(da) => { const feld = document.querySelector('main .eh-menue-suche'), aus = [];
            for (const [seite, liste] of Object.entries(da)) for (const t of liste) {
              feld.value = t.replace(/ \\(\\d.*\\)$/, ''); feld.dispatchEvent(new Event('input'));
              document.querySelector('main .eh-such-mehr')?.click();
              if (![...document.querySelectorAll('main .eh-such-treffer a')].some((a) => a.getAttribute('href') === '#' + seite)) aus.push(seite + ': ' + t);
            } return aus; }""", da)
        # Namen und Wahlmöglichkeiten sind keine Einstellungen: Wochentage, „Konsole“, „Aus“, Lernpakete …
        erlaubt = re.compile(r": (\w\w–|Titel|ZIP-Datei.*|Was Mia .*|Franzis Welt|Klar \(schlicht\)|Konsole|Studio|Kino|Bühne|Meine eigene|(Klasse \d|Jugend|Alle Klassen) · \d+ Pakete?|Begleiterin|Im Hintergrund|Aus)$")
        self.assertEqual([f for f in fehlt if not erlaubt.search(f)], [])

    def test_ein_kind_sieht_nichts_verwirrendes(self):
        self.seite("familie/profile")
        self.s.wait_for_selector(".ew-person")
        self.assertEqual(self.s.locator(".ew-person").count(), 1)
        text = self.s.locator(".ew").inner_text().lower()
        for wort in ("profil", "ohne pin", "wechseln", "entfernen", "pause", "schaut gerade", "für alle"):
            self.assertNotIn(wort, text)
        self.assertEqual(self.s.locator(".eh-wer").count(), 0)

    def test_name_aendern(self):
        self.seite("familie/profile")
        feld = self.s.locator(".ew-person input[aria-label=Name]")
        feld.fill("Lena")
        feld.blur()
        self.s.wait_for_function("() => document.querySelector('main') && true")
        for _ in range(60):
            if self.hub.einstellungen["name"] == "Lena":
                break
            self.s.wait_for_timeout(100)
        self.assertEqual(self.hub.einstellungen["name"], "Lena")

    def test_person_anlegen_wechseln_entfernen(self):
        self.seite("familie/profile")
        self.s.click("text=+ Person hinzufügen")
        self.s.locator(".ew-neu input[type=text]").fill("Tom")
        self.s.locator(".ew-neu .eh-segment button", has_text="Jugend").click()
        self.s.locator(".ew-neu button", has_text="Anlegen").click()
        tom = self.s.locator(".ew-person", has_text="Tom")
        tom.locator("button", has_text="Zu dieser Person wechseln").click()
        tom.locator("text=schaut gerade").wait_for()
        self.s.locator(".eh-wer:has-text('Tom')").wait_for()
        self.assertEqual(self.hub.einstellungen["name"], "Tom")
        mia = self.s.locator(".ew-person", has_text="Mia")
        mia.locator("button", has_text="Zu dieser Person wechseln").click()
        mia.locator("text=schaut gerade").wait_for()
        self.assertEqual(self.hub.einstellungen["name"], "Mia")
        tom.locator("button", has_text="Entfernen").click()
        self.s.wait_for_function("() => document.querySelectorAll('.ew-person').length === 1")

    def test_eigene_grafiken_nur_fuer_bastler(self):
        self.s.evaluate("location.hash = '#menue'")
        self.s.wait_for_selector(".eh-menue-gruppe")
        self.assertEqual(self.s.locator("a[href='#aussehen/bildplaetze']").count(), 0)
        self.seite("aussehen/bildplaetze")                              # altes Lesezeichen: erklärt den Schalter
        self.assertEqual(self.s.locator(".eh-bp, .eg-satz").count(), 0)
        schalter = self.s.locator(".eh-zeile:has-text('Erweiterter Modus') input[type=checkbox]")
        schalter.evaluate("e => e.click()")
        self.s.wait_for_selector(".eg-satz")
        self.s.locator(".eg-satz", has_text="Verwenden").first.click()
        self.s.locator(".eg-satz.an:not(:has-text('alle Bilder von'))").wait_for()
        self.assertNotEqual(self.hub.bildersatz.wahl(), "")
        self.hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": False}})
        self.assertNotEqual(self.hub.bildersatz.wahl(), "")             # Schalter aus ändert am Fernseher nichts

    def test_telegram_erklaert_fremden_server(self):
        self.hub.telegram.stoerungen = lambda: {"eltern": {"grund": "webhook", "server": "bots.example.org"}}
        self.s.reload()
        self.s.fill(".eh-pin", PIN)
        self.s.click("text=Anmelden")
        self.s.wait_for_selector(".eh-leiste")
        self.seite("familie/telegram")
        box = self.s.locator(".eh-stoerung").first
        box.wait_for()
        for wort in ("bots.example.org", "@BotFather", "Eltern-Bot"):
            self.assertIn(wort, box.inner_text())


if __name__ == "__main__":
    unittest.main()
