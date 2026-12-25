"""8.0.287: Mit Franzi reden - Ja/Nein-Gespräch (Knopf oder Sprache), Franzi merkt sich Antworten.

Historie: entstanden mit 8.0.287.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi, meintag, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TAG = datetime(2026, 12, 22, 16)

PLAN = r"""
const m = await import(process.argv[1]);
let n = 0; const zufall = () => ((n++ * 37) % 100) / 100;
const morgens = m.gespraechPlan({ kennt: {}, gespraech: { stunde: 8 } }, zufall);
const abends = m.gespraechPlan({ kennt: { pizza: true }, gespraech: { stunde: 20, routine: { name: "Abendroutine", offen: 2, rest_min: 15 } } }, zufall);
const alle = Object.fromEntries(m.FRAGEN.map((f) => [f.merk, true]));
const termin = m.gespraechPlan({ kennt: alle, gespraech: { stunde: 12, termin: { titel: "Bass-Unterricht", zeit: "15:00" }, vorfreude: { titel: "Weihnachten", tage: 2, art: "fest" } } }, zufall);
const retro = m.gespraechPlan({ kennt: alle, gespraech: { stunde: 16, retro: "Super Mario World" } }, () => 0.1);
const geb = m.gespraechPlan({ kennt: alle, gespraech: { stunde: 12, vorfreude: { titel: "Oma", tage: 1, art: "geburtstag" } } }, zufall);
console.log(JSON.stringify({
  morgens: morgens.map((s) => s.frage), abends: abends.map((s) => s.frage), merk: abends.filter((s) => s.merk).map((s) => s.merk),
  nein: m.reaktion(morgens[0], "nein"), weiss: m.reaktion(morgens[0], "weiss-nicht").satz, bass: m.reaktion(morgens[1], "ja"),
  erinnerung: m.erinnerung({ pizza: true }), keine: m.erinnerung({}), wiederholt: m.gespraechPlan({ kennt: alle, gespraech: { stunde: 12 } }, zufall).length,
  termin: termin.map((s) => s.frage), geb: geb.map((s) => s.frage), retro: retro.map((s) => s.frage),
  ids: m.FRAGEN.map((f) => f.merk), voll: m.FRAGEN.every((f) => f.frage && f.ja && f.nein && f.merkJa && f.merkNein) }));
"""


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "--input-type=module", "-e", PLAN, "file://" + os.path.join(REPO, "web", "js", "spiele", "franzi-gespraech.js")],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        cls.e = json.loads(out)

    def test_ablauf(self):
        self.assertTrue(self.e["morgens"][0].startswith("Guten Morgen"))
        self.assertIn("Musik", self.e["morgens"][1])
        self.assertIn("„Abendroutine“ fehlen noch 2 Schritte", self.e["abends"][1])
        self.assertIn("müde", self.e["abends"][2])
        self.assertEqual(len(self.e["merk"]), 2)
        self.assertNotIn("pizza", self.e["merk"])                         # schon Bekanntes wird nicht wieder gefragt
        self.assertEqual(self.e["wiederholt"], 4)                          # alles bekannt: trotzdem zwei Fragen

    def test_kalender_im_gespraech(self):
        self.assertIn("Heute um 15:00 Uhr ist noch „Bass-Unterricht“. Bist du bereit?", self.e["termin"])
        self.assertFalse(any("Weihnachten" in f for f in self.e["termin"]), "ein Kalender-Thema je Gespräch")
        self.assertIn("Morgen ist der Geburtstag von Oma! Freust du dich?", self.e["geb"])

    def test_retro_frage(self):
        self.assertIn("Hast du heute schon „Super Mario World“ gespielt?", self.e["retro"])

    def test_reaktionen(self):
        self.assertEqual(self.e["nein"]["folge"][0]["frage"], "Soll ich dich ganz fest drücken?")
        self.assertIn("für dich da", self.e["weiss"])
        self.assertEqual(self.e["bass"]["folge"][0]["ja"]["app"], "spiel-bassabenteuer")
        self.assertEqual(self.e["erinnerung"], "Ich weiß noch: Du magst Pizza 🍕!")
        self.assertIsNone(self.e["keine"])

    def test_fragen_vollstaendig_und_eindeutig(self):
        self.assertTrue(self.e["voll"])
        self.assertEqual(len(self.e["ids"]), len(set(self.e["ids"])))
        self.assertTrue(all(franzi.KENNEN_ID.fullmatch(i) for i in self.e["ids"]))


class Server(unittest.TestCase):
    def test_lage_mit_retro_von_gestern(self):
        ordner = tempfile.mkdtemp(prefix="ff-80287-lage-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(TAG))
        hub.retro_spiele = lambda: [{"name": "Alt", "zuletzt": "20261201T100000"}, {"name": "Super Mario World", "zuletzt": "20261221T183012"}]
        self.assertEqual(hub.franzi_welt._gespraech_lage(TAG)["retro"], "Super Mario World")
        hub.retro_spiele = lambda: [{"name": "Alt", "zuletzt": "20261201T100000"}]
        self.assertEqual(hub.franzi_welt._gespraech_lage(TAG)["retro"], "Super Mario World", "10 Minuten gemerkt")
        self.assertIsNone(hub.franzi_welt._gespraech_lage(TAG + timedelta(minutes=11))["retro"])

    def test_antworten_merken(self):
        z, _ = franzi.besuch(franzi.einstellungen({"aktiv": True}), {}, TAG)
        z = franzi.gespraech_antwort(z, TAG, "pizza", "ja")
        z = franzi.gespraech_antwort(z, TAG, "brokkoli", "nein")
        z = franzi.gespraech_antwort(z, TAG, "drachen", "weiss-nicht")
        self.assertEqual(z["kennt"], {"pizza": True, "brokkoli": False})
        for frage, wert in (("Pizza!", "ja"), ("pizza", "vielleicht"), (None, "ja")):
            with self.assertRaises(ValueError):
                franzi.gespraech_antwort(z, TAG, frage, wert)

    def test_reden_macht_gluecklich_hoechstens_dreimal(self):
        z, _ = franzi.besuch(franzi.einstellungen({"aktiv": True}), {}, TAG)
        z["werte"]["glueck"] = 50.0
        for _ in range(5):
            z = franzi.geredet(z, TAG)
        self.assertAlmostEqual(z["werte"]["glueck"], 50.0 + 3 * 6, delta=1)
        self.assertEqual(z["reaktion"]["gesicht"], "verliebt")
        z = franzi.geredet(z, TAG + timedelta(days=1))
        self.assertEqual(z["gespraech"]["heute"], 1)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class ImBrowser(unittest.TestCase):
    def test_gespraech_mit_knoepfen(self):
        ordner = tempfile.mkdtemp(prefix="ff-reden-")
        self.addCleanup(shutil.rmtree, ordner, True)
        uhr = Uhr(TAG)
        hub = neuer_hub(ordner, uhr)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub.einstellungen["franzi"] = {"aktiv": True, "abenteuer_tage": 4, "preise": {}, "angebote": []}
        z, _ = franzi.besuch(franzi.einstellungen({"aktiv": True}), {}, uhr())
        z = franzi.geschichte_antworten(z, uhr(), True)                # Geschichte des Tages ist schon gehört
        z.pop("reaktion", None)
        hub.franzi_zustand = z
        hub.meintag_zustand = meintag.zustand_fuer(hub.meintag_zustand, uhr().date())
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            anfragen = []
            seite.on("request", lambda r: anfragen.append(r.post_data) if "franzi/tun" in r.url else None)
            seite.on("console", lambda m: anfragen.append("KONSOLE " + m.text))
            seite.goto(URL + "/#spiel-franzi")
            seite.wait_for_selector(".fz-raum .fz-figur")
            seite.wait_for_timeout(600)
            for _ in range(30):                                   # bis „Mit Franzi reden“ gewählt ist
                if "Mit Franzi reden" in (seite.locator(".seite-eintrag.gewaehlt").first.inner_text() if seite.locator(".seite-eintrag.gewaehlt").count() else ""):
                    break
                seite.keyboard.press("ArrowUp")
            seite.keyboard.press("Enter")
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Geht es dir gut?')", timeout=8000)
            self.assertIn("Weiß nicht", seite.inner_text("body"))
            seite.keyboard.press("ArrowDown")                       # Nein
            seite.keyboard.press("Enter")
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Soll ich dich ganz fest drücken?')", timeout=8000)
            seite.keyboard.press("Enter")                           # Ja
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Alles wird wieder gut')", timeout=5000)
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('In 2 Tagen ist Weihnachten! Freust du dich?')", timeout=8000)
            seite.keyboard.press("Enter")                           # 8.0.294: Vorfreude aus dem Kalender - Ja
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Lust, mit mir Musik')", timeout=8000)
            seite.keyboard.press("ArrowDown")
            seite.keyboard.press("Enter")                           # Nein, keine Musik
            for _ in range(2):                                     # zwei Kennenlern-Fragen: Ja
                seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Weiß nicht')", timeout=8000)
                seite.wait_for_timeout(300)
                seite.keyboard.press("Enter")
                seite.wait_for_timeout(2900)
            seite.wait_for_function("() => document.querySelector('.overlay').innerText.includes('Schön, dass wir geredet haben')", timeout=8000)
            seite.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "franzi-reden.png"))
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(len(hub.franzi_zustand.get("kennt", {})), 2, anfragen)
        self.assertTrue(all(hub.franzi_zustand["kennt"].values()))
        self.assertEqual(hub.franzi_zustand["gespraech"]["heute"], 1)


if __name__ == "__main__":
    unittest.main()
