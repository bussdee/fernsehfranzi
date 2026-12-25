"""Umzug des Lernstands von 8.x: Den alten Stand schreibt der echte Code von 8.0.317 (erfundenes Kind „Mia“), v9 übernimmt ihn, lernt weiter,
startet neu, und 8.0.317 liest danach dieselbe Datei wieder. Nichts darf dabei kleiner werden."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from test_lernen import richtig  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

ALT = "156c3cd"                                   # 8.0.317, der Stand vor v9
JETZT = datetime(2026, 12, 21, 15, 30)
SCHREIBEN = r"""
import json, sys
from datetime import datetime, timedelta
sys.path.insert(0, sys.argv[1] + "/server")
from fernsehfranzi import lernstand
l, jetzt = lernstand.Lernstand(sys.argv[2]), datetime(2026, 12, 20, 16, 0)
for i, s in enumerate(json.load(open(sys.argv[3], encoding="utf-8"))):
    for r in (4, 6 + i % 5):
        l.runde(s, s.split(":")[-1], r, 10, jetzt - timedelta(days=i % 12))
l.runde("fremd:thema", "Was es nicht mehr gibt", 9, 10, jetzt)
for en, de, folge in (("dog", "Hund", "f"), ("cat", "Katze", "ffr"), ("school bag", "Schulranzen", "f"), ("xylophone zoo", "Fantasiewort", "f"), ("fish", "Fisch", "frrrr")):
    for n, c in enumerate(folge):
        l.kartei_melden(en, de, c == "r", jetzt - timedelta(days=8 - n))
"""
LESEN = r"""
import json, sys
from datetime import datetime
sys.path.insert(0, sys.argv[1] + "/server")
from fernsehfranzi import lernstand
l, jetzt = lernstand.Lernstand(sys.argv[2]), datetime(2026, 12, 21, 18, 0)
print(json.dumps({"d": l.daten, "w": l.woche(jetzt), "t": l.wochen_text(jetzt), "k": l.kennzahlen(jetzt)}))
"""


class Umzug(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alt = tempfile.mkdtemp(prefix="ff-8x-")
        cls.addClassCleanup(shutil.rmtree, cls.alt, True)
        a = subprocess.run(["git", "-C", REPO, "archive", ALT, "server"], capture_output=True)
        if a.returncode:
            raise unittest.SkipTest("Stand 8.0.317 (%s) ist in diesem Klon nicht da" % ALT)
        subprocess.run(["tar", "-x", "-C", cls.alt], input=a.stdout, check=True)

    def alter_code(self, was, *mehr):
        p = subprocess.run([sys.executable, "-c", was, self.alt, self.pfad, *mehr], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-umzug-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.pfad = os.path.join(self.ordner, "lernstand.json")
        self.alter_code(SCHREIBEN, os.path.join(REPO, "tests", "daten", "lernschluessel_8.json"))
        with open(self.pfad, encoding="utf-8") as f:
            self.vorher = json.load(f)

    def summe(self):
        with open(self.pfad, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    def hub(self, tage=0):
        h = neuer_hub(self.ordner, Uhr(JETZT + timedelta(days=tage)))
        h.einstellungen_aendern({"inhalte": {"klasse": 3, "witze": [], "quiz": [], "englisch": [
            {"en": "school bag", "de": "Schulranzen"}, {"en": "ruler", "de": "Lineal"}, {"en": "glue", "de": "Kleber"}, {"en": "chalk", "de": "Kreide"}]}})
        return h

    def test_alles_kommt_an_und_der_rueckweg_bleibt_offen(self):
        self.assertGreater(len(self.vorher["themen"]), 100)
        vor_dem_oeffnen = self.summe()
        h = self.hub()
        u = h.lernort.uebersicht()
        self.assertEqual(self.summe(), vor_dem_oeffnen, "Öffnen ändert die alte Datei nicht")
        self.assertEqual(u["sterne"], sum(t["sterne"] for t in self.vorher["themen"].values()), "alle gesammelten Sterne")

        # Jede Station mit einem alten Thema hat das beste alte Ergebnis als Vorwissen
        d, q, geprueft = h.lernort.stand().d, h.lernort.quelle(), set()
        for p in q.alle():
            for s in p["stationen"]:
                alt = [self.vorher["themen"][k] for k in s["alt"] if k in self.vorher["themen"]]
                geprueft.update(k for k in s["alt"] if k in self.vorher["themen"])
                if alt:
                    self.assertEqual(d["stationen"]["%s/%s" % (p["id"], s["id"])]["vor"], max(t["sterne"] for t in alt), s["id"])
        self.assertEqual(set(self.vorher["themen"]) - geprueft - {"fremd:thema", "en:schule", "wissen:eigene"}, set())

        # Offene Wörter warten mit ihrem Stand, auch das eigene aus der Schule; gelernte kommen nicht wieder
        karten = {t.split("/w:")[1]: k for t, k in d["karten"].items()}
        self.assertEqual(set(karten), {"dog", "cat", "school bag"} | ({"fish"} if not self.vorher["kartei"]["fish"].get("gelernt") else set()))
        self.assertEqual(karten["cat"]["n"], self.vorher["kartei"]["cat"]["falsch"])

        # Weiterlernen, neu starten: nichts doppelt, nichts weniger
        o = h.lernort
        st = o.starte({"art": "station", "sid": "mathe-3-rechnen/rest"})
        while st["aufgabe"]:
            st = o.antwort({"runde": st["runde"], "pos": st["pos"], "antwort": richtig(o.stand()._aktuelle(o.quelle())), "sekunden": 9})["weiter"]
        ende = o.ende({"runde": st["runde"]})
        neu = self.hub(1).lernort
        self.assertEqual(neu.uebersicht()["sterne"], u["sterne"] + ende["sterne"])
        self.assertEqual(set(neu.stand().d["stationen"]), set(d["stationen"]))

        # 8.0.317 liest die Datei wieder
        r = json.loads(self.alter_code(LESEN))
        for k, t in self.vorher["themen"].items():
            for feld in ("sterne", "best", "runden"):
                self.assertGreaterEqual(r["d"]["themen"][k][feld], t[feld], k)
        for tag, themen in self.vorher["tage"].items():
            for k, zahlen in themen.items():
                self.assertEqual(r["d"]["tage"][tag][k][:2], zahlen[:2])
        self.assertEqual(set(self.vorher["kartei"]) - set(r["d"]["kartei"]), set())
        self.assertGreater(r["k"]["lernrunden"], 0)


if __name__ == "__main__":
    unittest.main()
