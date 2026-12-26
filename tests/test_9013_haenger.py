"""9.0.13: Begleitung rechnet der Server um; eine hängende Seite startet von allein neu (kiosk.py)."""
import json
import os
import shutil
import signal
import sys
import tempfile
import time
import types
import unittest
import wave

from test_kiosk_py import CHROMIUM, TestKiosk, kiosk
from test_v3_server import REPO

from fernsehfranzi import projekte, rechte, tonstudio


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class Begleitung(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.mkdtemp(prefix="ff-9013-")
        self.addCleanup(shutil.rmtree, self.o, True)
        self.pfad = os.path.join(self.o, "lied.wav")
        self.ts = tonstudio.Tonstudio(types.SimpleNamespace(
            ordner=self.o, leistungsmodus=lambda: self.spielt, band_song_datei=lambda sid: (self.pfad, "audio/wav") if sid == "a" else None))
        self.spielt = False

    def lied(self, sekunden):
        with wave.open(self.pfad, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x10\x00\x10" * int(8000 * sekunden))

    def test_mono_in_der_rate_des_mischpults(self):
        self.lied(3)
        roh = self.ts.begleitung("a")
        self.assertAlmostEqual(len(roh) / 2 / projekte.RATE, 3, delta=0.05)
        self.assertAlmostEqual(int.from_bytes(roh[64000:64002], "little", signed=True), 4096, delta=60)

    def test_hoechstens_so_lang_wie_eine_spur(self):
        self.lied(projekte.SEKUNDEN_MAX + 20)
        self.assertLessEqual(len(self.ts.begleitung("a")), projekte.SEKUNDEN_MAX * projekte.RATE * 2)

    def test_fehler_sind_lesbar(self):
        with self.assertRaisesRegex(ValueError, "nicht mehr"):
            self.ts.begleitung("weg")
        with open(self.pfad, "wb") as f:
            f.write(b"kein Ton")
        with self.assertLogs("fernsehfranzi.tonstudio"), self.assertRaisesRegex(ValueError, "umrechnen"):
            self.ts.begleitung("a")

    def test_vorab_umgerechnet(self):
        self.lied(2)
        os.makedirs(os.path.join(self.o, "band-songs"))
        with open(os.path.join(self.o, "band-songs", "songs.json"), "w", encoding="utf-8") as f:
            json.dump({"songs": [{"id": "a", "titel": "A"}, {"id": "weg", "titel": "Datei fehlt"}]}, f)
        fertig = lambda: sorted(os.listdir(os.path.join(self.o, tonstudio.BEGLEITUNGEN)))
        gerechnet = []

        def rechnen(*a):
            gerechnet.append(a)
            return b"12"
        self.spielt = True
        self.assertEqual(self.ts.begleitungen_vorbereiten(rechnen), 1, "ruht, solange jemand spielt")
        self.assertEqual(gerechnet, [])
        self.spielt = False
        self.assertEqual(self.ts.begleitungen_vorbereiten(rechnen), 0)
        self.assertEqual((self.ts.begleitung("a", rechnen), len(gerechnet)), (b"12", 1), "das Studio nimmt die fertige Datei")
        alt = fertig()
        self.lied(3)                                    # Eltern tauschen die Aufnahme aus
        self.ts.begleitungen_vorbereiten(rechnen)
        self.assertEqual((len(gerechnet), len(fertig())), (2, 1))
        self.assertNotEqual(fertig(), alt)
        with open(os.path.join(REPO, "werkzeuge", "deploy_v3.sh"), encoding="utf-8") as f:
            self.assertIn("--exclude=/%s/" % tonstudio.BEGLEITUNGEN, f.read(), "gehört nicht in die Sicherung vor dem Deploy")

    def test_pc_nimmt_dem_geraet_die_arbeit_ab(self):
        """Was der PC beim Deploy umwandelt, findet das Gerät unter genau demselben Namen und rechnet nicht noch einmal."""
        sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
        import vorarbeit
        pc = os.path.join(self.o, "pc")
        self.lied(2)
        os.makedirs(os.path.join(pc, "band-songs"))
        shutil.copy2(self.pfad, os.path.join(pc, "band-songs", "lied.wav"))          # wie rsync -a: Zeit bleibt
        self.assertEqual(vorarbeit.rechnen(pc), (1, 1))
        self.assertEqual(vorarbeit.rechnen(pc), (0, 1), "beim nächsten Deploy nichts doppelt")
        shutil.copytree(os.path.join(pc, tonstudio.BEGLEITUNGEN), os.path.join(self.o, tonstudio.BEGLEITUNGEN))

        def nie(*_a):
            raise AssertionError("das Gerät rechnet, obwohl es fertig ist")
        self.assertAlmostEqual(len(self.ts.begleitung("a", nie)) / 2 / projekte.RATE, 2, delta=0.05)

    def test_recht_und_seite(self):
        self.assertEqual(rechte.aktion_fuer("GET", "/api/projekte/begleitung"), rechte.aktion_fuer("GET", "/api/projekte/ton"))
        with open(os.path.join(REPO, "web", "js", "spiele", "tonstudio-mehrspur.js"), encoding="utf-8") as f:
            self.assertNotIn("decodeAudioData", f.read(), "ganze Lieder im Browser auspacken sprengt am Pi 3 den Speicher")


@unittest.skipUnless(CHROMIUM and os.path.exists(CHROMIUM), "Chromium aus Playwright fehlt")
class Haenger(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.mkdtemp(prefix="ff-9013-")
        self.addCleanup(shutil.rmtree, self.o, True)
        self.k = TestKiosk(self.o)
        self.k.HAENGT_NACH_S = 6
        self.k.gesendet = []
        self.k.server = lambda pfad, daten=None, timeout=5: self.k.gesendet.append((pfad, daten)) or {}
        self.k.starte_chromium()
        self.addCleanup(self.k.chromium.wait)
        self.addCleanup(self.k.chromium.kill)
        time.sleep(1)

    def test_gesunde_seite_bleibt(self):
        self.assertFalse(self.k.haengt())

    def test_endlos_rechnende_seite_wird_beendet(self):
        self.k.pipe.senden("Runtime.evaluate", {"expression": "for (;;) {}"}, sitzung=self.k.sitzung, warten=0)
        self.assertTrue(self.k.haengt(takt=0.5))
        kinder = kiosk.prozess_kinder(self.k.chromium.pid)
        self.assertGreater(len(kinder), 1)
        with self.assertLogs(level="ERROR"):
            self.k.neu_nach_haenger()
        self.k.chromium.wait(timeout=10)
        ende = time.time() + 10
        lebt = lambda: [p for p in kinder if os.path.exists("/proc/%d" % p) and open("/proc/%d/stat" % p).read().rsplit(")", 1)[1].split()[0] != "Z"]
        while lebt() and time.time() < ende:
            time.sleep(0.2)
        self.assertEqual(lebt(), [])
        self.assertIn(("/api/ort", {"app": None}), self.k.gesendet)

    def test_nur_wartende_seite_zaehlt_nicht(self):
        r = [p for p in kiosk.prozess_kinder(self.k.chromium.pid) if b"--type=renderer" in open("/proc/%d/cmdline" % p, "rb").read()]
        for p in r:
            os.kill(p, signal.SIGSTOP)
        try:
            self.assertFalse(self.k.seite_lebt(1))
            self.assertFalse(self.k.haengt(takt=0.5))
        finally:
            for p in r:
                os.kill(p, signal.SIGCONT)


if __name__ == "__main__":
    unittest.main()
