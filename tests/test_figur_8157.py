"""8.0.157: eigene Spielfigur aus fertigen Paketen - mehrere Figuren je ZIP (ein Ordner je Figur, gleiche Dateinamen),
die passendste Datei je Pose (Run.png vor Run+Attack.png), Bildfolgen nur aus nummerierten Einzelbildern; im Spiel wird
nur der sichtbare Teil gezeichnet und der Sprung nach der Flughöhe abgespielt.

Historie: entstanden mit 8.0.157.
"""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import huepfen_figuren as hf  # noqa: E402
from test_80127 import zip_mit  # noqa: E402
from test_huepfen_8152 import lies  # noqa: E402

PAKET = {}
for farbe in ("Blue_Slime", "Green_Slime", "Red_Slime"):
    PAKET.update({f"{farbe}/Idle.png": (1024, 128), f"{farbe}/Run.png": (896, 128), f"{farbe}/Run+Attack.png": (1280, 128),
                  f"{farbe}/Walk.png": (1024, 128), f"{farbe}/Jump.png": (1664, 128), f"{farbe}/Attack_1.png": (512, 128),
                  f"{farbe}/Hurt.png": (768, 128), f"{farbe}/Dead.png": (384, 128)})


class Pakete(unittest.TestCase):
    def setUp(self):
        self.wurzel = tempfile.mkdtemp(prefix="ff-8157-")
        self.addCleanup(shutil.rmtree, self.wurzel, True)

    def anlegen(self, bilder, name=""):
        p = os.path.join(self.wurzel, "x.zip")
        with open(p, "wb") as f:
            f.write(zip_mit(bilder))
        return hf.anlegen_alle(self.wurzel, name, p)

    def test_drei_figuren_in_einem_paket(self):
        alle = self.anlegen(PAKET)
        self.assertEqual([f["name"] for f in alle], ["Blue Slime", "Green Slime", "Red Slime"])
        for f in alle:
            farbe = f["name"].replace(" ", "_")
            pose = {p: (f["dateien"][v["dateien"][0]], v["bilder"], len(v["dateien"])) for p, v in f["posen"].items()}
            self.assertEqual(pose["stehen"], (farbe + "/Idle.png", 8, 1))
            self.assertEqual(pose["laufen"], (farbe + "/Run.png", 7, 1))           # nicht Run+Attack, nicht alle zusammen
            self.assertEqual(pose["springen"], (farbe + "/Jump.png", 13, 1))
            self.assertEqual(len(f["dateien"]), 8)                                 # nur die Bilder dieser Figur
        self.assertEqual(self.anlegen({"A/Idle.png": (64, 32), "B/Idle.png": (64, 32)}, "Paar")[1]["name"], "Paar – B")

    def test_nur_so_viele_wie_platz(self):
        for _ in range(hf.FIGUREN_MAX - 2):
            self.anlegen({"Held/Idle.png": (64, 32)})
        self.assertEqual(len(self.anlegen(PAKET)), 2)
        self.assertEqual(len(hf.liste(self.wurzel)), hf.FIGUREN_MAX)

    def test_einzelbilder_und_eine_figur(self):
        f = self.anlegen({"h/run10.png": (40, 50), "h/run2.png": (40, 50), "h/run1.png": (40, 50), "h/stand.png": (40, 50),
                          "h/run_attack1.png": (40, 50), "h/jump.png": (40, 50), "h/jump_attack.png": (40, 50)})
        self.assertEqual(len(f), 1)
        f = f[0]
        self.assertEqual([f["dateien"][d] for d in f["posen"]["laufen"]["dateien"]], ["h/run1.png", "h/run2.png", "h/run10.png"])
        self.assertEqual([f["dateien"][d] for d in f["posen"]["springen"]["dateien"]], ["h/jump.png"])
        # Ordner ohne Figur (z. B. Effekte) machen aus einem Paket keine zweite Figur
        self.assertEqual(len(self.anlegen({"Held/Idle.png": (64, 32), "Held/Run.png": (64, 32), "Effekte/Blitz.png": (64, 32)})), 1)

    def test_spiel_zeichnet_sichtbaren_teil(self):
        js = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn("function figurRahmen(bild, url, von)", js)
        self.assertIn("g.drawImage(bild, nr * sb + r.x, r.y, r.b, r.h,", js)
        self.assertIn("(z.vy + SPRUNG) / (2 * SPRUNG)", js)
        self.assertIn("d_.figuren || [d_.figur]", lies("web", "js", "eltern-inhalte.js"))


if __name__ == "__main__":
    unittest.main()
