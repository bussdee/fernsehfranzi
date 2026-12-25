"""Murmel-Labyrinth (Handyspiel mit Neige-Steuerung): Runden und Punkte auf dem Server, Labyrinthbau am Fernseher.

Historie: entstanden mit 8.0.148.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder, raum as raum_mod, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class Runden(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.r = raum_mod.Raum(monoton=lambda: self.t)
        self.a = self.r.beitreten("Mia")[0]
        self.b = self.r.beitreten("Ben")[0]
        self.r.starte("murmel", stufe=2)
        self.s = self.r.spiel

    def weiter(self, s):
        self.t += s
        self.r.tick()

    def test_lenkfeld_und_ablauf(self):
        self.assertEqual(self.r.zustand_fuer(self.a)["steuerung"], "neigen")
        self.assertEqual(self.r.zustand_fuer(self.a)["ansicht"], "lenken")
        tv = self.s.fuer_tv()
        self.assertEqual((tv["phase"], tv["stufe"], tv["runde"]), ("zeigen", 2, 1))
        self.assertIn("tv", tv["teilnehmer"])
        self.r.tv_aktion({"art": "ziel", "sid": self.a})          # vor dem Start zählt nichts
        self.assertEqual(self.s.im_ziel, [])
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.assertEqual(self.s.phase, "rollen")

    def test_punkte_fuer_ziel_und_sterne(self):
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.r.tv_aktion({"art": "stern", "sid": self.a, "nr": 1})
        self.r.tv_aktion({"art": "stern", "sid": self.b, "nr": 1})  # derselbe Stern zählt nur einmal
        self.r.tv_aktion({"art": "stern", "sid": self.b, "nr": 9})  # gibt es nicht
        self.r.tv_aktion({"art": "ziel", "sid": self.b})
        self.r.tv_aktion({"art": "ziel", "sid": self.b})            # doppelt gemeldet
        self.r.tv_aktion({"art": "ziel", "sid": self.a})
        p = {s["id"]: s["punkte"] for s in self.r.alle()}
        self.assertEqual((p[self.a], p[self.b]), (1 + 2, 3))
        self.assertIn("Platz 1", self.r.zustand_fuer(self.b)["text"])

    def test_runde_endet_wenn_alle_im_ziel_tv_wartet_nicht(self):
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.r.tv_aktion({"art": "ziel", "sid": self.a})
        self.r.tv_aktion({"art": "ziel", "sid": self.b})
        self.weiter(0.1)
        self.assertEqual(self.s.phase, "auswerten", "der Fernseher hat nicht mitgespielt - er hält nicht auf")

    def test_tv_spielt_mit_wenn_es_lenkt(self):
        self.r.tv_aktion({"art": "tv_mit"})
        self.weiter(self.s.ZEIGEN_S + 0.1)
        self.r.tv_aktion({"art": "ziel", "sid": self.a})
        self.r.tv_aktion({"art": "ziel", "sid": self.b})
        self.weiter(0.1)
        self.assertEqual(self.s.phase, "rollen")

    def test_drei_runden_dann_schluss(self):
        saaten = set()
        for _ in range(3):
            saaten.add(self.s.saat)
            self.weiter(self.s.ZEIGEN_S + 0.1)
            self.weiter(self.s.ROLLEN_S + 0.1)
            self.weiter(self.s.AUSWERTEN_S + 0.1)
        self.assertIsNone(self.r.spiel)
        self.assertEqual(len(saaten), 3, "jede Runde ein neues Labyrinth")


class Bilder(unittest.TestCase):
    def test_bildplaetze_mit_vorgabe(self):
        for gruppe, ordner in (("Murmel-Labyrinth", "murmel"), ("RC-Wettrennen", "rennen")):
            plaetze = [p for p, w in bilder.BILDPLAETZE.items() if w[1] == gruppe]
            self.assertGreaterEqual(len(plaetze), 6, gruppe)
            for p in plaetze:
                self.assertTrue(p.startswith("spiele/%s/" % ordner))
                self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", p)), p)

    def test_vorlagen_als_zip_nur_fuer_eltern(self):
        ordner = tempfile.mkdtemp(prefix="ff-murmel-zip-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.pin_festlegen("482913", erster_start_am_tv=True)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        basis = "http://127.0.0.1:%d" % server.server_address[1]

        def hole(pfad, daten=None, kopf=None):
            r = urllib.request.Request(basis + pfad, data=json.dumps(daten).encode() if daten is not None else None,
                                       headers=dict(kopf or {}, **({"Content-Type": "application/json"} if daten is not None else {})))
            try:
                with urllib.request.urlopen(r, timeout=10) as a:
                    return a.status, a.read()
            except urllib.error.HTTPError as f:
                return f.code, b""
        self.assertEqual(hole("/api/eltern/spiel-vorlagen.zip?spiel=murmel")[0], 401)
        token = json.loads(hole("/api/eltern/anmelden", {"pin": "482913"}, {"X-FF-Token": hub.token})[1])["token"]
        for spiel in ("murmel", "rennen"):
            code, roh = hole("/api/eltern/spiel-vorlagen.zip?spiel=" + spiel, kopf={"X-FF-Eltern": token})
            self.assertEqual(code, 200)
            namen = zipfile.ZipFile(io.BytesIO(roh)).namelist()
            self.assertEqual(len(namen), 6, namen)
            self.assertTrue(all(n.startswith(spiel + "-vorlagen/") and n.endswith(".png") for n in namen))
        self.assertEqual(hole("/api/eltern/spiel-vorlagen.zip?spiel=../../geheim", kopf={"X-FF-Eltern": token})[0], 400)



NODE = r"""
import { baueBrett, ZELLEN_B, ZELLEN_H } from "./web/js/spiele/murmel-brett.js";
const aus = [];
for (const saat of [1, 2, 77, 123456, 2147483000]) {
  for (const stufe of [1, 2]) {
    const b = baueBrett(saat, stufe, 3);
    const nochmal = baueBrett(saat, stufe, 3);
    aus.push({ saat, stufe, W: b.W, H: b.H, gleich: JSON.stringify(b.g) === JSON.stringify(nochmal.g),
      start: b.g[b.start[1]][b.start[0]], ziel: b.g[b.ziel[1]][b.ziel[0]], weg: b.weg ? b.weg.size : 0,
      rand: b.g[0].every((v) => v === 1) && b.g[b.H - 1].every((v) => v === 1) && b.g.every((r) => r[0] === 1 && r[b.W - 1] === 1),
      sterne: b.sterne.length, loecher: b.loecher.length,
      frei: [...b.sterne, ...b.loecher].every(([x, y]) => b.g[y][x] === 0 && !b.weg.has(x + "," + y)) });
  }
}
console.log(JSON.stringify({ aus, ZELLEN_B, ZELLEN_H }));
process.exit(0);
"""


class Labyrinthbau(unittest.TestCase):
    def test_gleich_fuer_alle_loesbar_und_fair(self):
        r = subprocess.run(["node", "--input-type=module", "-e", NODE], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout.strip().splitlines()[-1])
        for b in d["aus"]:
            with self.subTest(saat=b["saat"], stufe=b["stufe"]):
                self.assertEqual((b["W"], b["H"]), (d["ZELLEN_B"] * 2 + 1, d["ZELLEN_H"] * 2 + 1))
                self.assertTrue(b["gleich"], "dieselbe Saat = dasselbe Labyrinth auf jedem Gerät")
                self.assertEqual((b["start"], b["ziel"]), (0, 0))
                self.assertGreater(b["weg"], 10, "das Ziel ist erreichbar")
                self.assertTrue(b["rand"])
                self.assertEqual(b["sterne"], 3)
                self.assertEqual(b["loecher"] > 0, b["stufe"] == 2)
                self.assertTrue(b["frei"], "Sterne und Löcher liegen nie auf dem kürzesten Weg")


if __name__ == "__main__":
    unittest.main()
