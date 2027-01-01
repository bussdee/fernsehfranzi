"""9.1.2: system/retro-vorher - Startdateien für kopierte ScummVM-Ordner und Abzeichen in retroarch.cfg."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import retro  # noqa: E402

ZAK = "Zak McKracken [CD-FM_TOWNS-German_Patched_v1.2-1988]"
MANIAC = "Maniac Mansion (Enhanced Version) [Floppy-DOS-German-1987]"


class Vorher(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="ff-vorher-")
        self.addCleanup(shutil.rmtree, self.w, True)
        self.sv = os.path.join(self.w, "roms", "scummvm")
        for o in (ZAK, MANIAC, "Leer", "media"):
            os.makedirs(os.path.join(self.sv, o))
        for o in (ZAK, MANIAC, "media"):
            open(os.path.join(self.sv, o, "00.LFL"), "wb").close()
        self.cfg = os.path.join(self.w, "retroarch.cfg")
        with open(self.cfg, "w") as f:
            f.write('video_driver = "sdl2"\n# cheevos_enable = false\ncheevos_username = "alt"\n')
        os.chmod(self.cfg, 0o600)

    def lauf(self):
        e = subprocess.run([sys.executable, "-I", os.path.join(REPO, "system", "retro-vorher")], capture_output=True, text=True,
                           env=dict(os.environ, FERNSEHFRANZI_DATEN=self.w, FF_SCUMMVM=self.sv, FF_RA_CFG=self.cfg))
        self.assertEqual(e.returncode, 0, e.stderr)
        return e.stdout

    def lies(self):
        with open(self.cfg) as f:
            return f.read()

    def katalog(self):
        es = os.path.join(self.w, "es.cfg")
        with open(es, "w") as f:
            f.write("<systemList><system><name>scummvm</name><fullname>ScummVM</fullname><extension>.sh .svm</extension></system></systemList>")
        return {s["rom"]: s["name"] for s in retro.lese_katalog(os.path.dirname(self.sv), [], [es])["spiele"].values()}

    def test_kopierter_ordner_erscheint_und_bekommt_die_startdatei(self):
        vorher = self.katalog()
        self.assertEqual(vorher, {ZAK + "/Zak McKracken.svm": "Zak McKracken", MANIAC + "/Maniac Mansion.svm": "Maniac Mansion"})
        self.lauf()
        for rom in vorher:
            self.assertTrue(os.path.isfile(os.path.join(self.sv, rom)), rom)
        self.assertEqual(self.katalog(), vorher, "gleiche Spiele nach dem Anlegen (Spielzeit und Lieblinge bleiben)")
        self.assertEqual(os.listdir(os.path.join(self.sv, "Leer")), [])
        self.assertEqual(self.lauf(), "", "zweiter Lauf ändert nichts")

    def test_ohne_auswahl_bleibt_retroarch_unberuehrt(self):
        alt = self.lies()
        self.lauf()
        self.assertEqual(self.lies(), alt)

    def test_abzeichen_an_und_aus(self):
        wahl = os.path.join(self.w, "retro-abzeichen.json")
        with open(wahl, "w") as f:
            json.dump({"aktiv": True, "name": "Testkind", "token": "abcDEF1234567890"}, f)
        self.assertNotIn("abcDEF", self.lauf(), "der Schlüssel steht in keinem Protokoll")
        cfg = self.lies()
        for zeile in ('cheevos_enable = "true"', 'cheevos_username = "Testkind"', 'cheevos_token = "abcDEF1234567890"',
                      'cheevos_hardcore_mode_enable = "false"', 'cheevos_password = ""', 'video_driver = "sdl2"', "# cheevos_enable = false"):
            self.assertEqual(cfg.count(zeile), 1, zeile)
        self.assertNotIn('"alt"', cfg)
        self.assertEqual(stat.S_IMODE(os.stat(self.cfg).st_mode), 0o600)
        self.assertEqual(self.lauf(), "")
        with open(wahl, "w") as f:
            json.dump({"aktiv": False, "name": "Testkind", "token": 'x"\nböse'}, f)
        self.lauf()
        self.assertIn('cheevos_enable = "false"', self.lies())
        self.assertNotIn("abcDEF", self.lies())

    def test_dienste_und_installer(self):
        for datei in ("system/fernsehfranzi-spiel.service", "system/fernsehfranzi-retropie.service"):
            with open(os.path.join(REPO, datei), encoding="utf-8") as f:
                t = f.read()
            self.assertIn("ExecStartPre=-/usr/local/lib/fernsehfranzi/retro-vorher", t)
            self.assertIn("FERNSEHFRANZI_DATEN=@HOME@/fernsehfranzi-daten", t)
        with open(os.path.join(REPO, "install", "install.sh"), encoding="utf-8") as f:
            self.assertIn('"$CODE/system/retro-vorher" /usr/local/lib/fernsehfranzi/retro-vorher', f.read())


if __name__ == "__main__":
    unittest.main()
