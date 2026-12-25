"""8.0.310/8.0.311: werkzeuge/scummvm_einrichten.sh - der Teil, der auf dem Pi läuft, hier in einem Schein-Ordner ausgeführt.

Je Spielordner unter roms/scummvm eine Startdatei „<Spielname>.svm“ (EmulationStation zeigt für scummvm nur .svm/.sh;
der Kern erkennt das Spiel aus dem Ordner der Datei), der Ordner bleibt wie er ist. 8.0.311: keine eigene
Tastenbelegung mehr - die zwei Zeilen von 8.0.310 fliegen raus, eigene Einstellungen der Eltern bleiben. Zweiter Lauf ändert nichts, „plan“ ändert gar nichts.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import retro  # noqa: E402

SKRIPT = os.path.join(REPO, "werkzeuge", "scummvm_einrichten.sh")
DOTT = "Day of the Tentacle [CD-DOS-German-1993]"


def remote_skript():
    with open(SKRIPT, encoding="utf-8") as f:
        return re.search(r"EINRICHTEN_REMOTE='(.*?)\n'\n", f.read(), re.S).group(1)


class Einrichten(unittest.TestCase):
    def setUp(self):
        self.wurzel = tempfile.mkdtemp(prefix="ff-scumm-")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.roms = os.path.join(self.wurzel, "roms", "scummvm")
        os.makedirs(os.path.join(self.roms, DOTT))
        os.makedirs(os.path.join(self.roms, "Monkey Island 2 (Disk)"))
        os.makedirs(os.path.join(self.roms, "media"))
        for datei in ("TENTACLE.000", "TENTACLE.001", "MONSTER.SOU"):
            open(os.path.join(self.roms, DOTT, datei), "wb").close()
        self.opt = os.path.join(self.wurzel, "core-options.cfg")
        with open(self.opt, "w") as f:
            f.write('scummvm_mapper_b = "RETROK_RETURN"\nscummvm_mapper_a = "RETROKE_LEFT_BUTTON"\n'
                    'scummvm_mapper_b = "RETROKE_RIGHT_BUTTON"\nanderes = "1"\n')     # Eltern-Zeile, zwei von 8.0.310

    def lauf(self, modus):
        return subprocess.run(["bash", "-c", remote_skript(), "-", modus], capture_output=True, text=True,
                              env=dict(os.environ, HOME=self.wurzel, ROMS=self.roms, RA_OPT=self.opt))

    def test_plan_aendert_nichts(self):
        e = self.lauf("plan")
        self.assertEqual(e.returncode, 0, e.stderr)
        self.assertIn('Startdatei "Day of the Tentacle.svm" anlegen', e.stdout)
        self.assertIn("eigene Belegung von 8.0.310 entfernen (scummvm_mapper_a)", e.stdout)
        self.assertEqual(sorted(os.listdir(os.path.join(self.roms, DOTT))), ["MONSTER.SOU", "TENTACLE.000", "TENTACLE.001"])
        with open(self.opt) as f:
            self.assertIn("RETROKE_LEFT_BUTTON", f.read())

    def test_startdateien_und_tasten(self):
        for _ in range(2):                                                    # zweiter Lauf ändert nichts
            e = self.lauf("los")
            self.assertEqual(e.returncode, 0, e.stderr + e.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.roms, DOTT, "Day of the Tentacle.svm")))
        self.assertTrue(os.path.isfile(os.path.join(self.roms, "Monkey Island 2 (Disk)", "Monkey Island 2.svm")))
        self.assertFalse(os.listdir(os.path.join(self.roms, "media")), "media ist kein Spiel")
        self.assertTrue(os.path.isdir(os.path.join(self.roms, DOTT)), "Ordner bleibt wie er ist")
        with open(self.opt) as f:
            self.assertEqual(f.read(), 'scummvm_mapper_b = "RETROK_RETURN"\nanderes = "1"\n')
        self.assertNotIn("anlegen", e.stdout)
        self.assertNotIn("Tasten", e.stdout)

    def test_ohne_ordner(self):
        shutil.rmtree(self.roms)
        e = self.lauf("los")
        self.assertEqual(e.returncode, 0, e.stderr)
        self.assertIn("nichts einzurichten", e.stdout)

    def test_retro_bereich_zeigt_das_spiel(self):
        """Der Retro-Bereich des Fernsehers listet die Startdatei (eine Ordnerebene tief) mit sauberem Namen."""
        self.lauf("los")
        es = os.path.join(self.wurzel, "es_systems.cfg")
        with open(es, "w") as f:                                             # wie RetroPie (platforms.cfg: .sh .svm)
            f.write("<systemList><system><name>scummvm</name><fullname>ScummVM</fullname><path>x</path>"
                    "<extension>.sh .svm</extension></system></systemList>")
        k = retro.lese_katalog(os.path.dirname(self.roms), [], [es])
        spiele = {s["rom"]: s["name"] for s in k["spiele"].values() if s["system"] == "scummvm"}
        self.assertIn(DOTT + "/Day of the Tentacle.svm", spiele)
        self.assertEqual(spiele[DOTT + "/Day of the Tentacle.svm"], "Day of the Tentacle")
        self.assertEqual(len(spiele), 2)

    def test_aufruf_ohne_modus(self):
        e = subprocess.run(["bash", SKRIPT], capture_output=True, text=True)
        self.assertEqual(e.returncode, 2)


if __name__ == "__main__":
    unittest.main()
