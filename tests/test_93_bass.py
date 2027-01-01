"""9.3: Bass-Bühne - Songs laufen bis zum Ende, Takt-Abgleich für Funk-Kopfhörer, leichte Songs vorn, Songs ausschalten."""
import json
import os
import subprocess
import unittest

import test_bassabenteuer as basis
from fernsehfranzi import band_songs

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Rechnen(unittest.TestCase):
    def node(self, text):
        r = subprocess.run(["node", "--input-type=module", "-e", 'import * as R from "%s/web/js/spiele/bass-rhythmus.js";console.log(JSON.stringify(%s))' % (REPO, text)],
                           capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    def test_spaete_kopfhoerer_zaehlen_nicht_als_daneben(self):
        spiel = """(() => { const s = R.sollZeiten(1000, %d, "%s".repeat(8)), wackelt = [0, 45, -50, 30, -20, 55, -35, 10];
          const a = s.filter((x) => x.spielen).map((x, i) => x.t + %d + wackelt[i %% 8]); return [R.auswerten(s, a).treffer, a.length]; })()"""
        for tempo, muster in ((115, "xxxx"), (80, "x...")):
            for spaet in (0, 60, 160, 220, 280):
                treffer, alle = self.node(spiel % (tempo, muster, spaet))
                self.assertGreaterEqual(treffer, alle * 0.9, (tempo, muster, spaet))

    def test_durcheinander_wird_nicht_schoengerechnet(self):
        n = self.node("""(() => { let z = 5; const r = () => (z = z * 16807 % 2147483647) / 2147483647, s = R.sollZeiten(0, 80, "xxxx".repeat(8));
          return R.auswerten(s, Array.from({ length: 32 }, () => r() * 24000)).treffer; })()""")
        self.assertLess(n, 20)

    def test_abgleich(self):
        k = "Array.from({ length: 10 }, (_, i) => i * 700)"
        self.assertEqual(self.node("R.abgleichWert(%s, %s.map((t) => t + 240))" % (k, k)), 240)
        self.assertIsNone(self.node("R.abgleichWert(%s, [10, 720])" % k))


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
class Buehne(unittest.TestCase):
    """nutzt den Aufbau von test_bassabenteuer.MitMikro (Mikro = eine WAV-Datei)"""
    setUpClass, tearDownClass = classmethod(basis.MitMikro.setUpClass.__func__), classmethod(basis.MitMikro.tearDownClass.__func__)
    oeffne, menue, warte_text = basis.MitMikro.oeffne, basis.MitMikro.menue, basis.MitMikro.warte_text

    def song(self, titel, dauer=6, einsaetze="1", **mehr):
        self.hub.bass_abenteuer_mikro({"grund": 0.0002, "anschlag": 0.05})
        lid = self.hub.bass_linie_speichern({"linie": {"titel": "Linie", "tempo": 120, "schritte": [["A", 0]] * 4}})
        pfad = os.path.join(self.ordner, "band.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=%d" % dauer, "-c:a", "libopus", pfad], check=True)
        s = self.hub.band_song_anlegen(dict({"titel": titel, "linie": lid, "tempo": 120, "start": 0.5, "einsaetze": einsaetze}, **mehr), pfad)
        self.addCleanup(self.hub.band_song_loeschen, s["id"])
        return s

    def test_band_spielt_zu_ende(self):
        self.song("Langer Song", dauer=25)
        s = self.oeffne()
        self.menue(s, "Bass-Bühne")
        self.warte_text(s, "Langer Song")
        s.keyboard.press("Enter")
        self.warte_text(s, "wie schwer")
        s.keyboard.press("Enter")
        self.warte_text(s, "Finale", 20000)
        self.assertEqual(s.locator(".ba-sterne").count(), 0, "Die Band spielt noch")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ba-sterne")

    def test_kopfhoerer_erst_ausmessen(self):
        self.song("Funk-Song")
        self.hub.ton = {"ziel": "kopfhoerer", "nr": 2}
        self.addCleanup(lambda: setattr(self.hub, "ton", {"ziel": "klinke", "nr": 1}))
        s = self.oeffne()
        self.menue(s, "Bass-Bühne")
        self.warte_text(s, "Funk-Song")
        s.keyboard.press("Enter")
        self.warte_text(s, "wie schwer")
        s.keyboard.press("Enter")
        self.warte_text(s, "ausmessen")
        s.keyboard.press("Enter")
        self.warte_text(s, "Zupf genau mit dem Klick")
        s.wait_for_function("/Perfekt|noch nicht gleichmäßig/.test(document.querySelector('.overlay-inhalt').innerText)", timeout=20000)
        s.evaluate("localStorage.setItem('ff-bass-versatz', JSON.stringify({ kopfhoerer: 230 }))")
        self.menue(s, "Weiter" if "Perfekt" in s.inner_text(".overlay-inhalt") else "Später")
        s.wait_for_selector(".nb-feld .nb-note")
        s.wait_for_selector(".ba-sterne", timeout=30000)

    def test_leichte_songs_vorn_mit_eigener_reihe(self):
        self.song("Schwer")
        self.song("Leicht", leicht=True)
        aus = self.song("Versteckt")
        self.hub.band_songs_schalten({"ids": [aus["id"]], "an": False})
        s = self.oeffne()
        self.menue(s, "Bass-Bühne")
        self.warte_text(s, "Leicht")
        titel = s.locator(".bb-titel b").all_text_contents()
        self.assertEqual(titel[:2], ["Leicht", "Schwer"])
        self.assertNotIn("Versteckt", titel)
        self.assertEqual(s.locator(".bb-reihe:nth-of-type(-n+4) .bb-zu").count(), 0, "beide Reihen beginnen offen")


class Server(unittest.TestCase):
    def test_schalten(self):
        import shutil
        import tempfile
        from test_v3_server import MITTWOCH, Uhr, neuer_hub
        ordner = tempfile.mkdtemp(prefix="ff-93b-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        pfad = os.path.join(ordner, "a.ogg")
        with open(pfad, "wb") as f:
            f.write(b"OggS" + b"0" * 400)
        a, b = (hub.band_song_anlegen({"titel": t, "linie": "k3", "tempo": 90, "start": 0, "einsaetze": "4"}, pfad)["id"] for t in "AB")
        hub.band_songs_schalten({"ids": [a, b], "an": False})
        self.assertEqual(hub.band_songs()["songs"], [])
        self.assertEqual(len(hub.band_songs_eltern()["songs"]), 2)
        hub.band_song_aendern(a, {"tempo": 91})
        self.assertTrue(band_songs.lade(ordner)[0]["aus"], "Ändern schaltet nicht wieder ein")
        hub.band_songs_schalten({"ids": [a], "an": True})
        self.assertEqual([s["titel"] for s in hub.band_songs()["songs"]], ["A"])
        for falsch in ({"ids": "x", "an": True}, {"ids": [a]}, {"ids": ["gibtsnicht"], "an": True}):
            with self.assertRaises(ValueError):
                hub.band_songs_schalten(falsch)


if __name__ == "__main__":
    unittest.main()
