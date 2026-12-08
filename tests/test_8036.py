"""8.0.36: Franzi - Tagesrhythmus (morgens verschlafen, abends kuschelig), Langeweile nach langer Pause, Wünsche."""
import os
import sys
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import franzi  # noqa: E402

EINST = franzi.einstellungen({"aktiv": True})


def frisch(jetzt):
    z = franzi._vollstaendig(None, jetzt)
    z["werte"] = {w: 90.0 for w in franzi.WERTE}
    return z


class Rhythmus(unittest.TestCase):
    def test_tageszeiten(self):
        z = frisch(datetime(2026, 12, 1, 8, 0))
        self.assertEqual(franzi.stimmung(z, datetime(2026, 12, 1, 8, 0)), "verschlafen")
        self.assertEqual(franzi.stimmung(z, datetime(2026, 12, 1, 14, 0)), "froehlich")
        self.assertEqual(franzi.stimmung(z, datetime(2026, 12, 1, 20, 0)), "kuschelig")
        z["werte"]["hunger"] = 10                                 # Bedürfnisse gehen vor
        self.assertEqual(franzi.stimmung(z, datetime(2026, 12, 1, 8, 0)), "hungrig")
        for s in ("verschlafen", "kuschelig"):
            self.assertIn(s, franzi.SAETZE)

    def test_langeweile(self):
        jetzt = datetime(2026, 12, 1, 15, 0)
        z = frisch(jetzt)
        z["letzter_besuch"] = (jetzt - timedelta(hours=9)).isoformat()
        z["ereignis"] = {"tag": jetzt.date().isoformat()}
        z["wunsch"] = {"tag": jetzt.date().isoformat()}
        _, satz = franzi.besuch(EINST, z, jetzt)
        self.assertIn("langweilig", satz)
        z["letzter_besuch"] = (jetzt - timedelta(hours=2)).isoformat()
        _, satz = franzi.besuch(EINST, z, jetzt)
        self.assertIsNone(satz)


class Wunsch(unittest.TestCase):
    def test_wunsch_kaufen(self):
        jetzt = datetime(2026, 12, 1, 15, 0)
        z = frisch(jetzt)
        satz = franzi.wunsch_waehlen(EINST, z, jetzt)
        self.assertIn("wünsche", satz)
        info = franzi.wunsch_info(z)
        self.assertNotIn(info["id"], z["besitz"])
        self.assertNotIn(info["id"], franzi.NUR_LEVEL)
        self.assertIsNone(franzi.wunsch_waehlen(EINST, z, jetzt), "höchstens einer am Tag")
        self.assertIsNone(franzi.wunsch_waehlen(EINST, z, jetzt + timedelta(days=2)), "bleibt eine Woche")
        tv = franzi.fuer_tv(EINST, z, jetzt, 999)
        self.assertEqual(tv["wunsch"]["id"], info["id"])
        glueck = z["werte"]["glueck"]
        z, _ = franzi.kaufen(EINST, z, 999, jetzt, info["id"])
        self.assertGreater(z["werte"]["glueck"], glueck)
        self.assertEqual(z["tagebuch"][-1]["art"], "wunsch")
        tv = franzi.fuer_tv(EINST, z, jetzt + timedelta(minutes=1), 999)
        self.assertIsNone(tv["wunsch"])
        self.assertIn("gewünscht", tv["satz"])
        self.assertEqual(tv["stimmung"], "stolz")
        self.assertIsNone(franzi.wunsch_waehlen(EINST, z, jetzt), "nach dem Erfüllen erst morgen ein neuer")
        self.assertIsNotNone(franzi.wunsch_waehlen(EINST, z, jetzt + timedelta(days=1)))

    def test_wechselt_nach_einer_woche_und_geschenk(self):
        jetzt = datetime(2026, 12, 1, 15, 0)
        z = frisch(jetzt)
        franzi.wunsch_waehlen(EINST, z, jetzt)
        erst = franzi.wunsch_info(z)["id"]
        franzi.wunsch_waehlen(EINST, z, jetzt + timedelta(days=franzi.WUNSCH_TAGE))
        zweit = franzi.wunsch_info(z)["id"]
        self.assertNotEqual(erst, zweit)
        z, _ = franzi.schenken(z, jetzt + timedelta(days=8), zweit)
        self.assertEqual(z["tagebuch"][-1]["art"], "wunsch")

    def test_ausgeblendete_dinge_nie(self):
        jetzt = datetime(2026, 12, 1, 15, 0)
        alle = [k[0] for k in franzi.KATALOG if k[1] in ("spielzeug", "moebel", "kleidung")]
        einst = dict(EINST, aus=alle)
        z = frisch(jetzt)
        self.assertIsNone(franzi.wunsch_waehlen(einst, z, jetzt))
        self.assertIsNone(franzi.wunsch_info(z))


if __name__ == "__main__":
    unittest.main()
