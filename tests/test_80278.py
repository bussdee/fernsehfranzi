"""8.0.278: Start-Pause in weiteren Spielen (auch die Handy-Spiele Murmel und Wettrennen), rechter Stick und LT/RT.

Historie: entstanden mit 8.0.278.
"""
import os
import sys
import unittest
from types import SimpleNamespace

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "eingabe"))
sys.path.insert(0, os.path.join(REPO, "server"))

import eingabe  # noqa: E402
from fernsehfranzi import raum as raum_mod  # noqa: E402


def lies(*teile):
    with open(os.path.join(REPO, "web", "js", *teile), encoding="utf-8") as f:
        return f.read()


class PauseAufDemServer(unittest.TestCase):
    """Die Runden-Uhr der Handy-Spiele steht still, solange der Fernseher pausiert."""

    def setUp(self):
        self.t = 0.0
        self.r = raum_mod.Raum(monoton=lambda: self.t)
        self.a = self.r.beitreten("Mia")[0]
        self.r.beitreten("Ben")

    def weiter(self, s):
        self.t += s
        self.r.tick()

    def test_murmel_rest_bleibt_in_der_pause_stehen(self):
        self.r.starte("murmel", stufe=1)
        s = self.r.spiel
        self.weiter(s.ZEIGEN_S + 0.1)
        self.assertEqual(s.phase, "rollen")
        self.weiter(10)
        rest = s.fuer_tv()["rest"]
        self.r.tv_aktion({"art": "pause", "an": True})
        self.assertTrue(self.r.tv_zustand()["pausiert"])
        self.weiter(s.ROLLEN_S * 3)                              # lange Pause: die Runde endet nicht
        self.assertEqual((s.phase, s.fuer_tv()["rest"]), ("rollen", rest))
        self.r.tv_aktion({"art": "pause", "an": False})
        self.assertFalse(self.r.tv_zustand()["pausiert"])
        self.assertEqual(s.fuer_tv()["rest"], rest)              # weiter, wo es aufgehört hat
        self.weiter(rest + 1)
        self.assertEqual(s.phase, "auswerten")

    def test_rennen_sieger_uhr_haelt_mit_an(self):
        self.r.starte("rennen", stufe=1)
        s = self.r.spiel
        self.weiter(s.ZEIGEN_S + 0.1)
        self.assertEqual(s.phase, "fahren")
        s.sieger_seit = s.jetzt()                                # ein Auto ist im Ziel
        rest = s.fuer_tv()["rest"]
        self.r.tv_aktion({"art": "pause", "an": True})
        self.weiter(s.NACH_SIEGER_S * 3)
        self.assertEqual((s.phase, s.fuer_tv()["rest"]), ("fahren", rest))
        self.r.tv_aktion({"art": "pause", "an": False})
        self.assertEqual(s.fuer_tv()["rest"], rest)

    def test_doppelt_pausieren_schadet_nicht(self):
        self.r.starte("murmel", stufe=1)
        s = self.r.spiel
        self.r.tv_aktion({"art": "pause", "an": False})          # ohne Pause: nichts
        self.r.tv_aktion({"art": "pause", "an": True})
        self.weiter(5)
        self.r.tv_aktion({"art": "pause", "an": True})           # zweimal an: die erste Pause zählt
        self.weiter(5)
        self.r.tv_aktion({"art": "pause", "an": False})
        self.assertEqual(s.fuer_tv()["rest"], s.ZEIGEN_S)


class PauseAmFernseher(unittest.TestCase):
    def test_spiele_sind_pausierbar(self):
        self.assertEqual(lies("spiele", "handy-duelle.js").count("steuer.pausierbar = true"), 2)   # 8.1: Ball-Duell, Sternen-Abwehr
        for datei in ("murmel.js", "rennen.js", "handy-duelle.js"):
            js = lies("spiele", datei)
            self.assertIn("steuer.pausierbar = true", js)
            self.assertIn('melde({ art: "pause", an })', js)
        self.assertIn("steuer.pausierbar = true", lies("spiele", "mikrospiele.js"))      # Franzi-Rakete
        self.assertIn("steuer.pausierbar = true", lies("spiele", "franzi-mini.js"))      # Pst
        stimm = lies("spiele", "stimmspiele.js")
        self.assertEqual(stimm.count("steuer.pausierbar = true"), 2)                    # Möwenflug, Lauter-Leiser
        self.assertNotIn("performance.now() + 45000", stimm)                             # Uhr läuft in Takten

    def test_start_knopf_vor_dem_spiel(self):
        js = lies("start.js")
        self.assertLess(js.index('(taste === "p" || taste === "P") && pauseTaste()'), js.index("if (zustand.overlay.taste(taste)) return;"))
        self.assertIn("beiPause?.(true)", lies("spiele", "kern.js"))
        self.assertIn("beiPause?.(false)", lies("spiele", "kern.js"))
        self.assertIn('case "PageUp": case "PageDown":', js)


class Uhr:
    t = 100.0

    def __call__(self):
        return self.t


class Joypad(unittest.TestCase):
    def setUp(self):
        self.aktionen = []
        self.logik = eingabe.Logik(self.aktionen.append, uhr=Uhr())
        self.logik.status = {"running": False, "aktuell": None}

    def test_lt_rt_blaettern(self):
        self.logik.pad_knopf("LT", True, {"LT"})
        self.logik.pad_knopf("LT", False, set())
        self.logik.pad_knopf("RT", True, {"RT"})
        self.assertEqual(self.aktionen, [("taste", "PAGEUP"), ("taste", "PAGEDOWN")])

    def test_rechter_stick_spult_und_stellt_lautstaerke(self):
        for r in ("LEFT", "RIGHT", "UP", "DOWN"):
            self.logik.pad_rechts(r)
        self.assertEqual(self.aktionen, [("taste", "REWIND"), ("taste", "FASTFORWARD"),
                                         ("server", "/api/lautstaerke", {"richtung": "lauter"}),
                                         ("server", "/api/lautstaerke", {"richtung": "leiser"})])

    def test_rechter_stick_ruht_im_programm(self):
        self.logik.status["app_extern"] = True                 # 8.0.311: in fremden Apps gehört der Controller der App
        self.logik.pad_rechts("UP")
        self.logik.pad_rechts("DOWN")
        self.logik.pad_rechts("LEFT")
        self.assertEqual(self.aktionen, [])

    def test_rechter_stick_ruht_in_retropie_und_fuer_spieler_zwei(self):
        self.logik.pad_rechts("UP", spieler=2)
        self.logik.status["running"] = True
        self.logik.pad_rechts("UP")
        self.assertEqual(self.aktionen, [])

    def test_achsen_xinput_und_dinput(self):
        ec = SimpleNamespace(EV_ABS=3, ABS_X=0, ABS_Y=1, ABS_Z=2, ABS_RX=3, ABS_RY=4, ABS_RZ=5, ABS_GAS=9, ABS_BRAKE=10)

        class Pad:
            def __init__(self, achsen):
                self.achsen = achsen

            def capabilities(self):
                return {ec.EV_ABS: [(a, None) for a in self.achsen]}

            def absinfo(self, c):
                return SimpleNamespace(min=0, max=255)

        x = eingabe.rechte_achsen(Pad([0, 1, 2, 3, 4, 5]), ec)            # XInput: RX/RY Stick, Z/RZ Schultertasten
        self.assertEqual((x["r_name"], x["t_name"]), ({3: "x", 4: "y"}, {2: "LT", 5: "RT"}))
        d = eingabe.rechte_achsen(Pad([0, 1, 2, 5]), ec)                  # DInput: Z/RZ rechter Stick
        self.assertEqual((d["r_name"], d["t_name"]), ({2: "x", 5: "y"}, {}))


if __name__ == "__main__":
    unittest.main()
