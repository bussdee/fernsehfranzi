"""8.0.202: Tab-Leser - Wiederholungszeichen („*“, „:“) und der Füllstrich vorne (Takt = 1 + 16 Zeichen, so schreiben es
die meisten Tab-Seiten) verschieben den Rhythmus nicht mehr. Eigenes Riff, kein fremdes Lied."""
import json
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RIFF = "\n".join([
    "G||------------------|-----------------||",
    "D||*-5-------5-----3-|-------------5---*||",
    "A||*-----3-------3---|-3-----3---------*||",
    "E||------------------|-----------------||",
])
ZWEI_BLOECKE = RIFF + "\n \n" + "\n".join([
    "G|-----------------|",
    "D|-----------------|",
    "A|-0---0---0---0---|",
    "E|-----------------|",
])
def takt(toene):
    """Füllstrich + 16 Sechzehntel; toene = {Sechzehntel: Bund}"""
    return "-" + "".join(str(toene[i]) if i in toene else "-" for i in range(16))


DOPPELPUNKT = "\n".join("%s|:%s:|" % (s, takt(t)) for s, t in
                        (("G", {}), ("D", {}), ("A", {0: 2, 8: 2}), ("E", {4: 0, 12: 0})))

NODE = r"""
const m = await import(process.argv[1]);
const t = JSON.parse(process.argv[2]);
console.log(JSON.stringify(t.map((x) => m.tabLesen(x))));
"""


def kurz(schritte):
    return " ".join(("%s%d" % tuple(s)) if s else "." for s in schritte)


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class FuellstrichUndWiederholung(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tab = "file://" + os.path.join(REPO, "web", "js", "spiele", "bass-tab.js")
        cls.r = json.loads(subprocess.run(["node", "--input-type=module", "-e", NODE, tab,
                                           json.dumps([RIFF, ZWEI_BLOECKE, DOPPELPUNKT])],
                                          capture_output=True, text=True, check=True).stdout)

    def test_riff_auf_dem_schlag(self):
        r = self.r[0]
        self.assertEqual(r["teilung"], 2)
        self.assertEqual(kurz(r["schritte"]), "D5 . A3 . D5 . A3 D3 A3 . . A3 . . D5 .")

    def test_zweiter_block_haengt_an(self):
        r = self.r[1]
        self.assertEqual(r["teilung"], 2)
        self.assertEqual(kurz(r["schritte"][16:]), "A0 . A0 . A0 . A0 .")

    def test_doppelpunkt_wiederholung(self):
        r = self.r[2]
        self.assertEqual(r["teilung"], 1)                          # Töne auf 1, 2, 3, 4 → Viertel
        self.assertEqual(kurz(r["schritte"]), "A2 E0 A2 E0")


if __name__ == "__main__":
    unittest.main()
