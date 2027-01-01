"""10.0.0: Entlastung des Pi 3 - nichts rechnet, was niemand sieht."""
import http.client
import json
import os
import shutil
import ssl
import subprocess
import sys
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import zertifikate  # noqa: E402
from test_1000_heute import einrichten, oeffne_tv, sync_playwright  # noqa: E402


class Zertifikate(unittest.TestCase):
    def setUp(self):
        alt = ssl._create_default_https_context
        self.addCleanup(setattr, ssl, "_create_default_https_context", alt)
        zertifikate._stand.update(kontext=None, ab=0.0)
        zertifikate.einrichten()

    def test_eine_liste_fuer_alle_und_weiter_streng(self):
        a, b = http.client.HTTPSConnection("a.test"), http.client.HTTPSConnection("b.test")
        self.assertIs(a._context, b._context)
        self.assertEqual(a._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(a._context.check_hostname)

    def test_einmal_am_tag_frisch(self):
        a = zertifikate.kontext()
        with mock.patch.object(zertifikate.time, "monotonic", return_value=zertifikate._stand["ab"] + 86401):
            self.assertIsNot(zertifikate.kontext(), a)


TAKT = r"""
import fs from "node:fs";
const q = fs.readFileSync(%s, "utf8"), a = q.indexOf("export function bildtakt"), b = q.indexOf("/** Fester Logiktakt");
const { bildtakt } = await import("data:text/javascript," + encodeURIComponent(q.slice(a, b)));
const lauf = (b, n, delta, arbeit = 5) => { let z = 0; for (let i = 0; i < n; i++) z += b.dran(typeof delta === "function" ? delta(i) : delta, arbeit); return z; };
const aus = [];
let x = bildtakt(); aus.push(lauf(x, 600, 16.7));                                        // flott: jedes Bild
x = bildtakt(); lauf(x, 200, (i) => (i %% 3 ? 16.7 : 33)); aus.push(x.jedes);              // ruckelt: halbiert
x = bildtakt(); lauf(x, 300, (i) => (i === 100 ? 180 : 16.7)); aus.push(x.jedes);         // ein einzelner Haenger zaehlt nicht
x = bildtakt(); lauf(x, 200, 33); lauf(x, 1000, 16.7); aus.push(x.jedes);                 // erholt sich: wieder jedes Bild
x = bildtakt(); for (let i = 0; i < 9; i++) { lauf(x, 200, 33); lauf(x, 1100, 16.7); } lauf(x, 200, 33); lauf(x, 3000, 16.7); aus.push(x.jedes);   // pendelt nicht ewig
console.log(JSON.stringify(aus));
"""


@unittest.skipUnless(shutil.which("node"), "ohne Node")
class Spieltakt(unittest.TestCase):
    def test_halbiert_nur_wenn_es_dauernd_ruckelt(self):
        r = subprocess.run(["node", "--input-type=module", "-e", TAKT % json.dumps(os.path.join(REPO, "web", "js", "spiele", "kern.js"))],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertEqual(json.loads(r.stdout), [600, 2, 1, 1, 2])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Startseite(unittest.TestCase):
    def test_lebendig_nur_in_der_hohen_stufe(self):
        h = einrichten(self)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        s = oeffne_tv(self, b, h)
        geladen = "() => performance.getEntriesByType('resource').some(e => e.name.includes('lebendig.js'))"
        self.assertFalse(s.evaluate(geladen), "der Pi 3 lädt die Datei nicht")
        self.assertEqual(s.locator("#lebendig").count(), 0)
        h.einstellungen_aendern({"design": {"animation": "hoch"}})
        s.reload()
        s.wait_for_selector("#lebendig", state="attached")
        s.wait_for_timeout(1900)
        summe = "() => { const c = document.querySelector('#lebendig'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) n += d[i] > 0; return n; }"
        self.assertGreater(s.evaluate(summe), 500)
        self.assertEqual(s.locator(".kachel.neu-da").count(), 0, "die Klasse verschwindet wieder")
        if os.environ.get("FF_FOTOS"):
            s.screenshot(path=os.environ["FF_FOTOS"] + "/lebendig.png")
        s.evaluate("() => { location.hash = '#spiel-vier'; }")
        s.wait_for_function("() => FernsehFranzi.zustand.overlay")
        s.wait_for_timeout(300)
        self.assertEqual(s.evaluate(summe), 0, "unter einer Seite wird nicht gezeichnet")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
