"""8.0.185: Tonstudio - Samples Ordner für Ordner wie auf dem Server (Unterordner = Kategorie), Klänge nach Art gruppiert."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from urllib.parse import parse_qs, urlparse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import web  # noqa: E402
from test_80129 import wav  # noqa: E402
from test_huepfen_8152 import lies  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ORDNER = {                                            # so antwortet der Server für den Samples-Freigabeordner
    "": {"ordner": [{"name": "Tiere", "pfad": "Tiere"}, {"name": "Trommeln", "pfad": "Trommeln"}], "titel": []},
    "Tiere": {"ordner": [{"name": "Bauernhof", "pfad": "Tiere/Bauernhof"}], "titel": [{"name": "katze.wav", "pfad": "Tiere/katze.wav"}]},
    "Tiere/Bauernhof": {"ordner": [], "titel": [{"name": "kuh.wav", "pfad": "Tiere/Bauernhof/kuh.wav"}]},
    "Trommeln": {"ordner": [], "titel": []},
}

ABLAUF = r"""
async () => {
  const g = await import("/js/gemeinsam.js");
  const m = await import("/js/spiele/liedbastler.js?t=" + Date.now());
  const w = (ms) => new Promise(r => setTimeout(r, ms));
  const box = document.createElement("div"); box.className = "overlay";
  box.style.cssText = "position:fixed;inset:0;z-index:999;display:flex;flex-direction:column"; document.body.append(box);
  const sp = m.default.oeffne(box, { hole: g.hole, sende: g.sende }); await w(600);
  const k = (t) => sp.taste(t), titel = () => box.querySelector(".lb-ebene h3")?.textContent || "";
  const knoepfe = () => [...box.querySelectorAll(".lb-ebene .knopf")].map((b) => b.textContent);
  const erg = {};
  k("ArrowLeft"); k("Enter"); await w(200);                      // Klang der ersten Spur
  erg.arten = knoepfe();
  k("ArrowDown"); k("Enter"); await w(400);                      // 📁 Samples
  erg.oben = [titel(), ...knoepfe()];
  k("Enter"); await w(400);                                      // 📁 Tiere
  erg.tiere = [titel(), ...knoepfe()];
  k("Enter"); await w(400);                                      // 📁 Bauernhof
  erg.hof = [titel(), ...knoepfe()];
  k("ArrowDown"); k("Enter"); await w(400);                      // ↩ Zurück → Tiere
  erg.zurueck = titel();
  k("ArrowDown"); k("Enter"); await w(500);                      // 🥁 katze
  erg.zu = box.querySelector(".lb-ebene").hidden;
  erg.text = box.innerText.includes("katze");
  sp.schliesse();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class SampleOrdner(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80185-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 11, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_ordner_durchgehen(self):
        abgefragt = []

        def lieder(route):
            antwort = route.fetch()
            d = antwort.json()
            d["samples"] = True
            route.fulfill(response=antwort, body=json.dumps(d))

        def liste(route):
            q = parse_qs(urlparse(route.request.url).query)
            if q.get("app") != ["lied-samples"]:
                route.continue_()
                return
            pfad = q.get("pfad", [""])[0]
            abgefragt.append(pfad)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(dict(ORDNER[pfad], ok=True)))

        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.route("**/api/lieder", lieder)
            seite.route("**/api/hoerbuch/liste?*", liste)
            seite.route("**/api/hoerbuch/datei?*", lambda r: r.fulfill(status=200, content_type="audio/wav", body=wav(0.2)))
            seite.goto(URL + "/")
            e = seite.evaluate(ABLAUF)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["arten"], ["🥁 Eingebaute Klänge", "📁 Samples", "↩ Zurück"])
        self.assertEqual(e["oben"], ["📁 Samples", "📁 Tiere", "📁 Trommeln", "↩ Zurück"])
        self.assertEqual(e["tiere"], ["📁 Tiere", "📁 Bauernhof", "🥁 katze", "↩ Zurück"])
        self.assertEqual(e["hof"], ["📁 Bauernhof", "🥁 kuh", "↩ Zurück"])
        self.assertEqual(e["zurueck"], "📁 Tiere")
        self.assertTrue(e["zu"] and e["text"], e)
        self.assertEqual(abgefragt[:3], ["", "Tiere", "Tiere/Bauernhof"])   # erst beim Öffnen geladen, nichts vorab

    def test_quelltext(self):
        lb = lies("web", "js", "spiele", "liedbastler.js")
        self.assertNotIn("titelTief", lb)                                  # keine 200 Klänge mehr vorab laden
        self.assertIn("ctx.samplesZeigen", lies("web", "js", "spiele", "tonstudio.js"))


if __name__ == "__main__":
    unittest.main()
