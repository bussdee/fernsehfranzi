"""8.0.168: „Ausprobieren“ - TV-Apps im Elternbereich (Probe-Cookie, nichts zählt fürs Kind, Werke werden gespeichert),
einstellbare Höchstzahl der Mikro-Aufnahmen, neu sortiertes Menü."""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fernsehfranzi import lieder as lm, web  # noqa: E402
from test_80129 import wav  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

PIN = "482913"


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Probe(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8168-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = "http://localhost:%d" % server.server_address[1]
        self.token = self.anfrage("/api/eltern/anmelden", {"pin": PIN})[1]["token"]

    def anfrage(self, pfad, daten=None, kopf=None):
        k = {"Content-Type": "application/json", **(kopf or {})}
        req = urllib.request.Request(self.url + pfad, data=None if daten is None else json.dumps(daten).encode(), headers=k)
        try:
            with urllib.request.urlopen(req, timeout=10) as a:
                roh = a.read()
                return a.status, (json.loads(roh) if roh[:1] in (b"{", b"[") else roh), a.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), e.headers

    def cookie(self):
        code, _, kopf = self.anfrage("/api/eltern/probe-start", {}, {"X-FF-Eltern": self.token})
        self.assertEqual(code, 200)
        wert = kopf["Set-Cookie"]
        self.assertIn("HttpOnly", wert)
        self.assertIn("SameSite=Strict", wert)
        return {"Cookie": wert.split(";")[0]}

    def test_ohne_cookie_keine_tv_schnittstelle(self):
        self.assertEqual(self.anfrage("/api/lieder")[0], 404)
        self.assertEqual(self.anfrage("/api/lieder", kopf={"Cookie": "ff_probe=falsch"})[0], 404)
        self.assertEqual(self.anfrage("/bilder/privat/memory/1.jpg")[0], 404)
        self.assertEqual(self.anfrage("/api/eltern/probe-start", {})[0], 401)

    def test_ansehen_geht_auch_in_der_sperrzeit(self):
        """9.0.14: Am Handy der Eltern sind die Kacheln offen, für das Kind bleiben sie zu."""
        zeit = dict(self.hub.einstellungen["zeit"], sperrzeiten=[{"id": "s1", "name": "Pause", "von": "14:00", "bis": "16:00", "tage": list(range(7)), "nacht": False}])
        self.hub.einstellungen_aendern({"zeit": zeit})
        malen = lambda apps: next(k["frei"] for k in apps if k["id"] == "spiel-malen")  # noqa: E731
        self.assertFalse(malen(self.hub.kacheln()))
        code, d, _ = self.anfrage("/api/apps", kopf=self.cookie())
        self.assertEqual((code, malen(d["apps"])), (200, True))
        self.assertFalse(malen(self.hub.kacheln()))

    def test_probelauf_zaehlt_nicht_werke_bleiben(self):
        c = self.cookie()
        self.assertEqual(self.anfrage("/api/lieder", kopf=c)[0], 200)
        self.assertEqual(self.anfrage("/api/status/strom", kopf=c)[0], 404)
        code, d, _ = self.anfrage("/api/start", {"id": "spiel-keks"}, c)              # Spielzeit/Ort: nur bestätigt
        self.assertEqual((code, d.get("probe")), (200, True))
        self.assertIsNone(self.hub.aktuell)
        code, d, _ = self.anfrage("/api/hilfe", {}, c)                                   # keine Nachricht an die Eltern
        self.assertEqual(d["gesendet"], ["Probelauf"])
        code, d, _ = self.anfrage("/api/franzi/tun", {"aktion": "streicheln"}, c)       # Franzi: unveränderter Stand
        self.assertEqual(code, 200)
        self.assertNotIn("probe", d)
        code, d, _ = self.anfrage("/api/lieder/lied", {"name": "Probe", "tempo": 100, "spuren": [{"klang": "ein:trommel", "schritte": "x...x...x...x..."}]}, c)
        self.assertEqual(code, 200, d)
        self.assertEqual([l["name"] for l in lm.lieder(self.hub.lieder_ordner())], ["Probe"])   # Werk gespeichert
        self.assertEqual(self.anfrage("/api/eltern/probe-ende", {})[0], 200)

    def test_aufnahmen_grenze(self):
        self.assertEqual(self.hub.aufnahmen_grenze(), lm.AUFNAHMEN_MAX)
        for _ in range(8):
            self.hub.lied_aufnahme_speichern(wav(0.2))
        self.hub.aufnahmen_grenze_setzen(5)
        self.hub.lied_aufnahme_speichern(wav(0.2))                                       # verkleinert: älteste gehen
        self.assertEqual(len(lm.aufnahmen(self.hub.lieder_ordner())), 5)
        stand = self.hub.lieder_stand_eltern()
        self.assertEqual(stand["aufnahmen_grenze"], 5)
        self.assertGreater(stand["aufnahmen_bytes"], 0)
        with self.assertRaises(ValueError):
            self.hub.aufnahmen_grenze_setzen(2)
        with self.assertRaises(ValueError):
            self.hub.aufnahmen_grenze_setzen("viele")
        for a in lm.aufnahmen(self.hub.lieder_ordner()):
            self.hub.lied_aufnahme_aendern(a["id"], fest=True)
        with self.assertRaisesRegex(ValueError, "geschützt"):
            self.hub.lied_aufnahme_speichern(wav(0.2))


class Oberflaeche(unittest.TestCase):
    def test_apps_wie_am_fernseher(self):
        tv = dict(re.findall(r'"(spiel-[a-z]+)": \["[^"]+", "([a-z]+)"\]', lies("web", "js", "start.js")))
        probe = re.findall(r'\["(spiel-[a-z]+)", "[^"]+", "([a-z]+)", "[^"]+", "[a-z]+"\]', lies("web", "js", "eltern-ausprobieren.js"))
        self.assertGreaterEqual(len(probe), 24)                       # 8.1: weniger Kacheln
        for aid, modul in probe:
            self.assertEqual(tv.get(aid), modul, aid)
        self.assertIn("spiel-lieder", dict(probe))

    def test_menue(self):
        h = lies("web", "js", "eltern-handy.js")
        # 8.0.212: Ausprobieren gehört zum Gerät. 8.1 (C1/C2): ein Bereich „Ausprobieren“ (nur Erweitert), Bilder unter Aussehen. v9 (P15): Eure Daten, Über und Lizenzen
        self.assertIn('mehr: { titel: "Gerät & Aussehen", bereiche: ["geraet", "design", "klaenge", "sprache", "ausprobieren", "hilfe", "danke", "daten", "ordner", "bildplaetze"] }', h)
        self.assertIn('franzi: { titel: "Franzi & Belohnungen", bereiche: ["belohnungen", "shop", "schatzkiste", "andenken", "gutscheine_sticker", "franzi", "witze"] }', h)
        self.assertIn('aussehen: "mehr"', h)                       # 9.1.1: Aussehen steht beim Gerät
        self.assertIn('probe_apps: "mehr/ausprobieren"', h)
        self.assertIn("▶ Hier ausprobieren", lies("web", "js", "eltern-apps.js"))
        self.assertIn("aufnahmen-grenze", lies("web", "js", "eltern-inhalte.js"))


if __name__ == "__main__":
    unittest.main()
