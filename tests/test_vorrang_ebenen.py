"""8.0.144 (F3): Vorrang der Ebenen am Fernseher als Tabelle (web/js/vorrang.js) - wer wen ersetzt, was über der Sperre liegt."""
import json
import os
import re
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRUEFUNG = r"""
const v = await import("%s/web/js/vorrang.js");
const ids = [null, "wecker-klingelt", "sonne", "eltern", "pause", "nacht", "spiel-keks", "hoerbuch"];
const tabelle = {};
for (const neu of ids.slice(1)) for (const offen of ids) tabelle[neu + "<" + offen] = v.ersetzt(neu, offen);
console.log(JSON.stringify({ tabelle, sperre: ids.slice(1).filter(v.ueberSperre), meldungen: ids.slice(1).filter(v.verdecktMeldungen) }));
process.exit(0);
"""


@unittest.skipIf(shutil.which("node") is None, "node fehlt")
class Vorrang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG % REPO], capture_output=True, text=True, timeout=60, cwd=REPO)
        assert r.returncode == 0, r.stderr
        cls.e = json.loads(r.stdout.strip().splitlines()[-1])

    def t(self, neu, offen):
        return self.e["tabelle"]["%s<%s" % (neu, "null" if offen is None else offen)]

    def test_wecker_geht_vor(self):
        for offen in (None, "sonne", "eltern", "pause", "nacht", "spiel-keks"):
            self.assertTrue(self.t("wecker-klingelt", offen), offen)
        self.assertFalse(self.t("wecker-klingelt", "wecker-klingelt"), "klingelt nicht doppelt")

    def test_nichts_verdraengt_den_wecker(self):
        for neu in ("sonne", "eltern", "pause", "nacht", "spiel-keks"):
            self.assertFalse(self.t(neu, "wecker-klingelt"), neu)

    def test_apps_ersetzen_sich_gegenseitig(self):
        self.assertTrue(self.t("spiel-keks", "hoerbuch"))
        self.assertTrue(self.t("hoerbuch", "spiel-keks"))
        self.assertFalse(self.t("spiel-keks", "nacht"), "die Nacht-Frage bleibt stehen")
        self.assertTrue(self.t("nacht", "spiel-keks"))

    def test_sperre_und_meldungen(self):
        self.assertEqual(self.e["sperre"], ["eltern"])
        self.assertEqual(sorted(self.e["meldungen"]), ["sonne", "wecker-klingelt"])

    def test_start_fragt_die_tabelle(self):
        with open(os.path.join(REPO, "web", "js", "start.js"), encoding="utf-8") as f:
            s = f.read()
        self.assertIn('from "./vorrang.js"', s)
        self.assertEqual(re.findall(r'overlay\??\.id === "(?:wecker-klingelt|sonne|eltern)"', s), [], "keine verstreuten Vergleiche mehr")


if __name__ == "__main__":
    unittest.main()
