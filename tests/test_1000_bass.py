"""10.0.0: Konzerthalle, Solo-Dach und Jam-Keller im Bass-Abenteuer."""
import json
import os
import shutil
import subprocess
import unittest

import test_bassabenteuer as basis
from fernsehfranzi import bass_lernen as bl

REPO = basis.REPO


class Inhalte(unittest.TestCase):
    def test_neue_gebiete(self):
        for gebiet, n in (("klassik", 9), ("solo", 8)):
            self.assertEqual(sum(m["region"] == gebiet for m in bl.MISSIONEN), n)
        koenig = bl.MISSION["klassik-koenig"]
        self.assertEqual([t for t in koenig["toene"] if t != "-"][:7], ["E", "F#", "G", "A", "H", "G", "H"])
        self.assertTrue(all(s is None or 0 <= s[1] <= 5 for m in bl.MISSIONEN if "schritte" in m for s in m["schritte"]), "bleibt in den ersten fünf Bünden")

    @unittest.skipUnless(shutil.which("node"), "ohne Node")
    def test_akkorde_und_stile(self):
        js = """const { STILE, akkordToene, passt, musikerDa } = await import(%s);
        const aus = { am: akkordToene("Am"), e: akkordToene("E"), h: akkordToene("H"), p: [passt("A", "Am", STILE[1]), passt("C", "Am", STILE[1]), passt("D", "Am", STILE[1]), passt("F#", "Am", STILE[1])],
          m: [0, 7, 8, 80].map(musikerDa), ok: STILE.every((s) => [s.schlag, s.klavier, s.gitarre].every((x) => x.length === 8) && s.melodie.length === 16 && /^[0-4.]+$/.test(s.melodie) && s.akk.every((a) => akkordToene(a)[0] >= 0) && s.leiter.split(" ").length === 5) };
        console.log(JSON.stringify(aus));""" % json.dumps("file://" + os.path.join(REPO, "web/js/spiele/bass-jam-daten.js"))
        r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        d = json.loads(r.stdout)
        self.assertEqual((d["am"], d["e"], d["h"]), ([9, 0, 4], [4, 8, 11], [11, 3, 6]))
        self.assertEqual(d["p"], ["grund", "akkord", "leiter", "frei"])
        self.assertEqual(d["m"], [1, 1, 2, 5])
        self.assertTrue(d["ok"])


class AmFernseher(unittest.TestCase):
    """Mit künstlichem Mikro (eine gezupfte A-Saite)"""
    setUpClass = classmethod(basis.MitMikro.setUpClass.__func__)
    tearDownClass = classmethod(basis.MitMikro.tearDownClass.__func__)
    oeffne, menue = basis.MitMikro.oeffne, basis.MitMikro.menue

    def test_jammen(self):
        s = self.oeffne()
        self.menue(s, "Jam-Keller")
        s.wait_for_function("() => document.body.innerText.includes('Reggae')")
        foto(s, "jam-wahl")
        self.menue(s, "Reggae")
        s.wait_for_selector(".jam-brett")
        s.wait_for_selector(".jam-akkorde .an", timeout=12000)
        self.assertEqual(s.locator(".jam-jetzt").inner_text(), "Am")
        self.assertEqual(s.locator(".jam-saite[data-saite=A] [data-k=grund] b").first.inner_text(), "A")
        s.wait_for_selector(".jam-saite .klingt", timeout=15000)
        s.wait_for_function("() => document.querySelectorAll('.jam-band .da').length >= 2", timeout=25000)
        foto(s, "jam")
        ueber = s.evaluate("() => { const k = document.querySelector('.jam-knoepfe').getBoundingClientRect(), h = document.querySelector('.overlay').getBoundingClientRect(); return k.bottom - h.bottom; }")
        self.assertLess(ueber, 0, "alles passt auf den Schirm")
        s.keyboard.press("Enter")
        self.assertEqual(s.locator(".jam-knoepfe .knopf").first.inner_text(), "Weiter")
        s.keyboard.press("Escape")
        s.wait_for_selector(".jam-ende")
        foto(s, "jam-ende")
        self.assertFalse(s.evaluate("async () => (await import('/js/spiele/bass-audio.js')).mikroOffen()"))
        s.keyboard.press("Escape")
        s.wait_for_function("() => document.body.innerText.includes('Meine Missionen')")


def foto(s, name):
    if os.environ.get("FF_FOTOS"):
        s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], name + ".png"))


if __name__ == "__main__":
    unittest.main()
