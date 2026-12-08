"""8.0.11: Installierte Linux-Programme aus .desktop-Dateien finden (für „🖥️ Programm“ im Elternbereich)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from fernsehfranzi import katalog, system  # noqa: E402


class Programme(unittest.TestCase):
    def test_desktop_dateien(self):
        o = tempfile.mkdtemp(prefix="ff-8011-")
        self.addCleanup(shutil.rmtree, o, True)
        dateien = {
            "audacity.desktop": "[Desktop Entry]\nType=Application\nName=Audacity\nExec=env UBUNTU_MENUPROXY=0 audacity %F\nCategories=AudioVideo;Audio;\n",
            "htop.desktop": "[Desktop Entry]\nType=Application\nName=Htop\nExec=htop\nTerminal=true\n",
            "versteckt.desktop": "[Desktop Entry]\nType=Application\nName=Weg\nExec=weg\nNoDisplay=true\n",
            "einst.desktop": "[Desktop Entry]\nType=Application\nName=Bildschirm\nExec=arandr\nCategories=Settings;\n",
            "tux.desktop": "[Desktop Entry]\nType=Application\nName=TuxPaint\nName[de]=Tux Paint\nExec=tuxpaint\n[Desktop Action X]\nExec=falsch\n",
        }
        for n, t in dateien.items():
            with open(os.path.join(o, n), "w") as f:
                f.write(t)
        s = system.System()
        s.PROGRAMM_ORDNER = (o,)
        p = s.programme()
        self.assertEqual([x["name"] for x in p], ["Audacity", "Tux Paint"])
        self.assertEqual(p[0]["befehl"], "env UBUNTU_MENUPROXY=0 audacity")
        self.assertEqual(p[1]["befehl"], "tuxpaint")
        self.assertIn("desktop", katalog.TYPEN)


if __name__ == "__main__":
    unittest.main()
