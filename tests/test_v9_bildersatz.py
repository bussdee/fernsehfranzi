"""v9 P13: Bildersätze - Reihenfolge der Bilder, eigene Sätze aus ZIP, Vorlage; eigene Bilder gelten auch ohne erweiterten Modus."""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests")]

from fernsehfranzi import bilder, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

SAETZE = os.path.join(REPO, "web", "bilder", "saetze")


def png(platz):
    """Irgendein passendes Bild: die mitgelieferte Datei des Platzes."""
    with open(os.path.join(REPO, "web", "bilder", *platz.split("/")), "rb") as f:
        return f.read()


class Bildersatz(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-satz-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.satz = self.hub.bildersatz
        self.mit = next(s for s in self.satz.liste() if s["id"] and not s["eigen"])
        self.platz = next(p for p in self.mit["beispiele"] if os.path.isfile(os.path.join(REPO, "web", "bilder", *p.split("/"))))

    def zip(self, eintraege):
        pfad = os.path.join(self.ordner, "x.zip")
        with zipfile.ZipFile(pfad, "w") as z:
            for name, inhalt in eintraege.items():
                z.writestr(name, inhalt)
        return pfad

    def test_ab_werk_mitgeliefert(self):
        self.assertEqual(self.satz.wahl(), "")
        self.assertIsNone(self.hub.bild_datei(self.platz))

    def test_reihenfolge_und_modus_aus(self):
        self.satz.waehlen(self.mit["id"])
        self.assertEqual(self.hub.bild_datei(self.platz), os.path.join(self.satz.web_wurzel, self.mit["id"], *self.platz.split("/")))
        self.hub.bildplatz_speichern(self.platz, png(self.platz))
        eigenes = self.hub.bild_datei(self.platz)
        self.assertTrue(os.path.realpath(eigenes).startswith(os.path.realpath(self.ordner)), eigenes)
        self.hub.einstellungen_aendern({"eltern_ansicht": {"erweitert": False}})
        self.assertEqual(self.hub.bild_datei(self.platz), eigenes)       # Schalter aus: das Bild bleibt
        self.hub.bildplatz_zuruecksetzen(self.platz)
        self.assertIn(self.mit["id"], self.hub.bild_datei(self.platz))   # zurück zum Satz

    def test_wahl_ueberlebt_neustart_und_verschwundenen_satz(self):
        self.satz.waehlen(self.mit["id"])
        neu = type(self.satz)(os.path.dirname(self.satz.eigene_wurzel))
        self.assertEqual(neu.wahl(), self.mit["id"])
        with open(self.satz._merker, "w", encoding="utf-8") as f:
            json.dump({"satz": "gibt-es-nicht"}, f)
        self.assertEqual(type(self.satz)(os.path.dirname(self.satz.eigene_wurzel)).wahl(), "")
        for falsch in ("../x", None, 7, "eigen-9"):
            with self.assertRaises(ValueError):
                self.satz.waehlen(falsch)

    def test_eigener_satz_aus_zip(self):
        e = self.satz.anlegen("Unser  Satz", self.zip({"mein/" + self.platz: png(self.platz), "mein/fremd.png": b"x", "../../boese.png": b"x"}))
        self.assertEqual((e["id"], e["anzahl"], e["nicht_anzahl"]), ("eigen-1", 1, 2))
        self.assertEqual(next(s for s in e["saetze"] if s["eigen"])["name"], "Unser Satz")
        self.satz.waehlen("eigen-1")
        self.assertIn("eigen-1", self.hub.bild_datei(self.platz))
        self.satz.loeschen("eigen-1")
        self.assertEqual(self.satz.wahl(), "")
        self.assertIsNone(self.hub.bild_datei(self.platz))
        self.assertTrue(os.path.isdir(os.path.join(SAETZE, self.mit["id"])))
        with self.assertRaises(ValueError):
            self.satz.loeschen(self.mit["id"])

    def test_kaputtes_zip_hinterlaesst_nichts(self):
        for pfad in (self.zip({self.platz: b"kein Bild"}), self.zip({"a.txt": b"x"}), __file__):
            with self.assertRaises(ValueError):
                self.satz.anlegen("X", pfad)
        self.assertEqual([n for n in os.listdir(self.satz.eigene_wurzel)], [])

    def test_vorlage_laesst_sich_wieder_hochladen(self):
        f = io.BytesIO()
        self.satz.vorlage(f)
        with zipfile.ZipFile(f) as z:
            namen = z.namelist()
        self.assertGreater(len(namen), 100)
        self.assertTrue(all(n[len("bildersatz/"):] in bilder.BILDPLAETZE for n in namen))

    def test_wege_im_netz(self):
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        self.satz.anlegen("Unser", self.zip({self.platz: png(self.platz)}))
        s = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        url = "http://127.0.0.1:%d" % s.server_address[1]
        for weg in ("/api/eltern/bildersatz", "/api/eltern/bildersatz-vorlage.zip"):      # ohne Anmeldung: nichts
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url + weg)
            self.assertIn(e.exception.code, (401, 403))
            e.exception.close()
        with urllib.request.urlopen(url + "/bilder/saetze/eigen-1/" + self.platz) as r:
            self.assertEqual(r.read(), png(self.platz))
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url + "/bilder/saetze/eigen-1/satz.json")
        e.exception.close()


if __name__ == "__main__":
    unittest.main()
