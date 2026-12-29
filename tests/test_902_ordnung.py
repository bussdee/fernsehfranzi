"""9.0.2: Kacheln liegen im passenden Bereich, Eltern können jeden Bereich wählen."""
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import daten, katalog  # noqa: E402
from test_v9_videothek import Basis  # noqa: E402


class Ordnung(Basis):
    def test_malen_zieht_einmal_nach_kreativ(self):
        self.hub.einstellungen.pop("bereiche_91")
        self.hub.einstellungen["spielzimmer"] = {"spiel-malen": {"bereich": "ruhe", "zeit": "frei"}}
        self.hub._lade_katalog()
        self.assertEqual(self.hub.einstellungen["spielzimmer"], {"spiel-malen": {"zeit": "frei"}})
        self.hub.einstellungen["spielzimmer"]["spiel-malen"]["bereich"] = "lernen"
        self.hub._lade_katalog()
        self.assertEqual(self.hub.einstellungen["spielzimmer"]["spiel-malen"]["bereich"], "lernen", "danach gilt die Wahl der Eltern")

    def test_alte_wahl_einmal_loesen(self):
        pfad = self.hub._pfad("apps.json")
        apps = [dict(e, bereich="musik") if e["id"] in ("gute-nacht", "youtube") else e for e in daten.lies_json(pfad)]
        self.hub.einstellungen.pop("bereiche_902")
        self.hub.einstellungen["spielzimmer"] = {"spiel-wetter": {"bereich": "internet", "zeit": "frei"}, "spiel-malen": {"bereich": "lernen"}}
        with open(pfad, "w", encoding="utf-8") as d:
            json.dump(apps, d)
        nach = {e["id"]: e.get("bereich", "") for e in self.hub._lade_katalog()}
        self.assertEqual((nach["gute-nacht"], nach["youtube"]), ("", "musik"))
        self.assertEqual(self.hub.einstellungen["spielzimmer"], {"spiel-wetter": {"zeit": "frei"}, "spiel-malen": {"bereich": "lernen"}})
        apps = [dict(e, bereich="musik") if e["id"] == "gute-nacht" else e for e in daten.lies_json(pfad)]
        with open(pfad, "w", encoding="utf-8") as d:
            json.dump(apps, d)
        self.assertEqual({e["id"]: e.get("bereich") for e in self.hub._lade_katalog()}["gute-nacht"], "musik", "danach gilt die Wahl der Eltern")

    def test_server_nimmt_jeden_waehlbaren_bereich(self):
        with open(os.path.join(REPO, "web", "js", "gemeinsam.js"), encoding="utf-8") as d:
            text = d.read()
        waehlbar = re.findall(r'\{ id: "(\w+)", name: "[^"]+", .*speicherbar: true', text)
        self.assertLessEqual({"musik", "ruhe", "tag", "familie", "filme"}, set(waehlbar))
        self.assertLessEqual(set(waehlbar), set(katalog.BEREICHE))
        ort = text[text.index("const ORT"):text.index("export const NETZWERK_IDS")]
        for name in ("tag", "familie", "ruhe"):
            self.assertLessEqual(set(re.findall(r'"([\w-]+)"', re.search(name + r": \[([^\]]*)\]", ort).group(1))), set(katalog.NEUER_ORT))


if __name__ == "__main__":
    unittest.main()
