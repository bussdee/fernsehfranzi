"""8.0.303: Ersatzwörter für Kachelnamen, die das kleine Vosk-Modell nicht kennt; Franzis Stimme kindlich/cartoonartig.

Historie: entstanden mit 8.0.303 (am Pi geprüft: klassenkiste, sticker, gcompris, lmms, kinderwelten, franzis unbekannt).
"""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

sys.path.insert(0, os.path.join(REPO, "tests"))
import shutil  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402
import wave  # noqa: E402
from datetime import datetime  # noqa: E402

from fernsehfranzi import hoeren, stimme, web  # noqa: E402
from test_80292 import gesagt, piper_einrichten  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

KACHELN = [{"id": "spiel-garten", "name": "Franzis Garten"}, {"id": "klassenkiste", "name": "Klassenkiste"},
           {"id": "spiel-labyrinth", "name": "3D-Labyrinth"}, {"id": "spiel-konto", "name": "Mein Konto"},
           {"id": "spiel-kinderwelten", "name": "Geschichten & Rätsel"}, {"id": "spiel-aufgaben", "name": "Franzis Aufgaben"},
           {"id": "lmms", "name": "LMMS"}, {"id": "gcompris", "name": "GCompris"}]


class Ersatzwoerter(unittest.TestCase):
    def test_ersatz_oeffnet_die_kachel(self):
        for gesagt, kid in (("garten", "spiel-garten"), ("franzi garten", "spiel-garten"), ("öffne schule", "klassenkiste"),
                            ("starte labyrinth", "spiel-labyrinth"), ("irrgarten", "spiel-labyrinth"),
                            ("aufkleber", "spiel-konto"), ("kinder welten", None), ("rätsel", "spiel-kinderwelten"),
                            ("aufgaben", "spiel-aufgaben"), ("musik studio", "lmms"), ("lernspiele", "gcompris")):
            a = hoeren.deuten(gesagt, "befehl", KACHELN)
            if kid:
                self.assertEqual(a, {"aktion": "oeffne", "app": kid}, gesagt)

    def test_echter_name_geht_vor(self):
        k = KACHELN + [{"id": "eigener-garten", "name": "Garten"}]
        self.assertEqual(hoeren.deuten("garten", "befehl", k)["app"], "eigener-garten")
        self.assertEqual(hoeren.deuten("franzi garten", "befehl", k)["app"], "spiel-garten")

    def test_ersatz_steht_in_der_grammatik(self):
        g = hoeren.grammatik("befehl", KACHELN)
        for s in ("aufkleber", "öffne aufkleber", "schule", "labyrinth", "franzi garten", "spule vor"):
            self.assertIn(s, g)
        self.assertNotIn("spul vor", g)



def dauer(pfad):
    with wave.open(pfad) as w:
        return w.getnframes() / w.getframerate(), w.getframerate()


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class Klang(unittest.TestCase):
    def setUp(self):
        self.daten = tempfile.mkdtemp(prefix="ff-klang-")
        self.addCleanup(shutil.rmtree, self.daten, True)
        piper_einrichten(self.daten)

    def test_jeder_klang_eigene_datei_und_tempo_bleibt(self):
        klang = ["kindlich"]
        s = stimme.Stimme(self.daten, klang=lambda: klang[0])
        a = s.datei("Hallo du!")
        self.assertTrue(a.endswith("-kindlich.wav"))
        klang[0] = "natuerlich"
        b = s.datei("Hallo du!")
        self.assertNotEqual(a, b)
        self.assertEqual(len(gesagt(self.daten)), 2)            # je Klang einmal erzeugt, dann gemerkt
        s.datei("Hallo du!")
        self.assertEqual(len(gesagt(self.daten)), 2)
        (da, ra), (db, rb) = dauer(a), dauer(b)
        self.assertEqual((ra, rb), (16000, 16000))
        self.assertAlmostEqual(da, db, delta=db * 0.2)   # Tonhöhe hoch, Länge bleibt (0,3 s Stille: Filter-Rand kostet etwas)

    def test_unbekannter_klang_gilt_als_vorgabe(self):
        s = stimme.Stimme(self.daten, klang=lambda: "quatsch")
        self.assertTrue(s.datei("Hallo").endswith("-%s.wav" % stimme.KLANG))

    def test_ohne_ffmpeg_bleibt_natuerlich(self):
        import subprocess

        def ausfuehren(befehl, **k):
            if "ffmpeg" in befehl:
                raise FileNotFoundError("ffmpeg")
            return subprocess.run(befehl, **k)
        s = stimme.Stimme(self.daten, ausfuehren=ausfuehren, klang=lambda: "cartoon")
        p = s.datei("Hallo")
        self.assertTrue(p and os.path.getsize(p) > 500)

    def test_einstellung_und_eltern_probe(self):
        hub = neuer_hub(self.daten, Uhr(datetime(2026, 12, 22, 16)))
        hub.einstellungen_aendern({"sprache": {"aktiv": True, "franzi_stimme": True, "klang": "cartoon"}})
        self.assertEqual(hub.hoeren_stand()["klang"], "cartoon")
        self.assertTrue(hub.stimme_datei("Hallo").endswith("-cartoon.wav"))
        with self.assertRaises(Exception):
            hub.einstellungen_aendern({"sprache": {"klang": "roboter"}})
        server = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(self.daten, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/api/eltern/stimme-probe" % server.server_address[1]
        with self.assertRaises(urllib.error.HTTPError) as f:            # ohne Anmeldung nicht
            urllib.request.urlopen(url, timeout=10)
        self.assertIn(f.exception.code, (401, 403))


if __name__ == "__main__":
    unittest.main()
