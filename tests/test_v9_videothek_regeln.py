"""v9: Videothek - die reinen Regeln (Preis, Alter, Woche, Premium, Serien, Vorschlag) und die Filmlänge aus dem Dateikopf."""
import os
import struct
import sys
import unittest
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import videolaenge, videothek_regeln as r, zeitkonto  # noqa: E402

NACHT = {"id": "s1", "name": "Nachtruhe", "von": "19:00", "bis": "06:30", "tage": [0, 1, 2, 3, 4, 5, 6], "nacht": True}


def zeit(**k):
    return zeitkonto.neue_regeln(dict({"bundesland": "NI", "sperrzeiten": [NACHT], "ferien": []}, **k))


class Einstellungen(unittest.TestCase):
    def test_ab_werk(self):
        for stufe in ("klein", "kind"):
            e = r.einstellungen(None, stufe)
            self.assertFalse(e["archiv"])
            self.assertEqual((e["woche_max"], e["tag_max"], r.preis(e, "A"), r.preis(e, "A", True)), (2, 1, 20, 30))
            self.assertFalse(e["autoplay"])
            self.assertEqual(r.modus(e, "A", "film"), "paket")
        self.assertTrue(r.einstellungen(None, "jugend")["archiv"])
        self.assertFalse(r.einstellungen(None, "unbekannt")["archiv"], "Unbekannte Stufe: das Strengere")

    def test_erwachsen_ohne_diamanten_und_grenzen(self):
        e = r.einstellungen({"titel": {"A": {"modus": "paket", "preis": 50}}, "archiv": False}, "erwachsen")
        self.assertEqual((r.modus(e, "A", "film"), r.preis(e, "A"), e["archiv_min"]["schultag"]), ("archiv", 0, None))

    def test_gemischt_je_titel_und_ordner(self):
        e = r.einstellungen({"archiv": True, "vorgabe": {"serie": "paket"}, "titel": {"Kino": {"modus": "paket"}, "Kino/Alt": {"modus": "archiv"}}})
        self.assertEqual([r.modus(e, *x) for x in (("X", "film"), ("Y", "serie"), ("Kino/B", "film"), ("Kino/Alt/C", "film"), ("Z", ""))],
                         ["archiv", "paket", "paket", "archiv", "paket"])

    def test_premium_wird_aufgerundet(self):
        e = r.einstellungen({"preis": 15, "titel": {"B": {"preis": 0}, "C": {"preis": 1}}})
        self.assertEqual([r.preis(e, p, True) for p in "ABC"], [23, 0, 2])

    def test_alter_vererbt_sich(self):
        e = r.einstellungen({"titel": {"K": {"alter": 12}, "K/F": {"alter": 6}}})
        self.assertEqual([r.alter_passt(e, p) for p in ("K/X", "K/F", "Neu")], [False, True, None])

    def test_falsche_angaben(self):
        for e in ({"x": 1}, {"preis": -1}, {"preis": True}, {"woche_max": 99}, {"tag_max": 0}, {"vorgabe": {"film": "x"}}, {"alter": 7},
                  {"archiv_min": {"schultag": 2000}}, {"premium": {"ab": "25:00"}}, {"premium": {"ende": "07:00"}}, {"paket": {"tag": 7}},
                  {"titel": {"../x": {}}}, {"titel": {"A": {"y": 1}}}, {"autoplay": 1}, []):
            with self.assertRaises(ValueError, msg=repr(e)):
                r.pruefe(e)
        r.pruefe({"archiv_min": {"schultag": None, "frei": 60}, "titel": {"A/B": {"alter": 0}}})


class Woche(unittest.TestCase):
    def test_wechsel_auf_die_minute_und_ueber_jahr(self):
        e = r.einstellungen(None)
        self.assertEqual(r.woche_beginn(e, datetime(2027, 1, 1, 13, 59)), datetime(2026, 12, 25, 14))
        self.assertEqual(r.woche_beginn(e, datetime(2027, 1, 1, 14, 0)), datetime(2027, 1, 1, 14))
        self.assertEqual(r.naechste_woche(e, datetime(2026, 12, 31, 23, 59)), datetime(2027, 1, 1, 14))

    def test_film_nach_mitternacht_gehoert_zum_abend(self):
        self.assertEqual(r.videotag(datetime(2027, 1, 1, 0, 30)), date(2026, 12, 31))
        self.assertEqual(r.videotag(datetime(2027, 1, 1, 4, 0)), date(2027, 1, 1))


class Premium(unittest.TestCase):
    def setUp(self):
        self.e, self.z = r.einstellungen(None), zeit()

    def bis(self, *t):
        return r.premium_bis(self.e, datetime(*t), self.z)

    def test_wochenende(self):
        self.assertIsNone(self.bis(2026, 11, 20, 16, 59))                            # Freitag
        self.assertEqual(self.bis(2026, 11, 20, 17, 0), datetime(2026, 11, 20, 22))
        self.assertIsNone(self.bis(2026, 11, 20, 22, 0), "späteste Endzeit")
        self.assertIsNone(self.bis(2026, 11, 21, 6, 59))
        self.assertEqual(self.bis(2026, 11, 21, 7, 0), datetime(2026, 11, 21, 22))
        self.assertEqual(self.bis(2026, 11, 22, 12, 59), datetime(2026, 11, 22, 13))
        self.assertIsNone(self.bis(2026, 11, 22, 13, 0), "Sonntagabend nicht, wenn Montag Schule ist")
        self.assertIsNone(self.bis(2026, 11, 18, 18, 0))                             # Mittwoch

    def test_sonntagabend_wenn_montag_frei(self):
        self.z = zeit(ferien=[["2026-11-23", "2026-11-23"]])
        self.assertEqual(self.bis(2026, 11, 22, 19, 0), datetime(2026, 11, 22, 22))

    def test_feiertag_ohne_eintrag_und_vor_schultag(self):
        # Christi Himmelfahrt, Donnerstag 6. Mai 2027: Freitag ist Schule, also Schluss mit der Nachtruhe
        self.assertEqual(self.bis(2027, 5, 6, 10, 0), datetime(2027, 5, 6, 19))
        self.assertIsNone(self.bis(2027, 5, 6, 19, 30))

    def test_ferien_ueber_silvester_und_mitternacht(self):
        self.z = zeit(ferien=[["2026-12-23", "2027-01-08"]])
        self.assertEqual(self.bis(2026, 12, 30, 21, 0), datetime(2026, 12, 30, 22))
        self.e["premium"]["ende"] = "00:30"
        self.assertEqual(self.bis(2027, 1, 1, 0, 10), datetime(2027, 1, 1, 0, 30))
        self.assertIsNone(self.bis(2027, 1, 1, 0, 30))

    def test_grenzen_der_eltern_und_aus(self):
        self.e["premium"].update(ab="19:30", bis="11:00")
        self.assertIsNone(self.bis(2026, 11, 20, 19, 0))
        self.assertIsNone(self.bis(2026, 11, 22, 11, 0))
        self.e["premium"]["an"] = False
        self.assertIsNone(self.bis(2026, 11, 21, 12, 0))
        self.assertIsNone(r.premium_naechstes(self.e, datetime(2026, 11, 18, 12), self.z))

    def test_naechste_premiumzeit(self):
        self.assertEqual(r.premium_naechstes(self.e, datetime(2026, 11, 18, 12), self.z), datetime(2026, 11, 20, 17))


class Serien(unittest.TestCase):
    F = ["S/%02d.mp4" % n for n in range(1, 13)]

    def test_etwa_ein_film(self):
        self.assertEqual(r.folgen_paket(self.F, self.F[2], {f: 25 * 60 for f in self.F}, 90), self.F[2:5])
        self.assertEqual(r.folgen_paket(self.F, self.F[0], {f: 20 * 60 for f in self.F}, 90), self.F[:4])
        self.assertEqual(r.folgen_paket(self.F, self.F[10], {}, 90), self.F[10:], "am Ende einer Staffel weniger")
        self.assertEqual(r.folgen_paket(self.F, self.F[0], {self.F[0]: 3 * 3600}, 90), self.F[:1], "eine lange Folge geht immer")
        self.assertEqual(len(r.folgen_paket(self.F, self.F[0], {f: 60 for f in self.F}, 90)), r.FOLGEN_MAX)
        self.assertEqual(r.folgen_paket(self.F, "fremd", {}, 90), [])


class Vorschlag(unittest.TestCase):
    def setUp(self):
        self.t = [{"pfad": "%s%d" % (g, n), "typ": "film", "gruppe": g} for g in "AB" for n in range(6)]
        self.e = r.einstellungen({"titel": {"A0": {"alter": 16}, "A1": {"alter": 6}, "B1": {"alter": 0}}})

    def test_mischt_kategorien_und_laesst_zu_altes_weg(self):
        v = r.vorschlag(self.e, self.t, {}, set(), "2026-11-20")
        self.assertEqual(len(v), 6)
        self.assertEqual(sorted(x[0] for x in v), list("AAABBB"))
        self.assertNotIn("A0", v)
        self.assertEqual(v, r.vorschlag(self.e, self.t, {}, set(), "2026-11-20"))

    def test_lange_nicht_gezeigtes_zuerst(self):
        v = r.vorschlag(self.e, self.t, {}, set(), "2026-11-20")
        neu = r.vorschlag(self.e, self.t, {p: "2026-11-20" for p in v}, set(), "2026-11-27")
        self.assertGreaterEqual(len(set(neu) - set(v)), 5)

    def test_automatik_nie_ohne_altersangabe(self):
        self.assertEqual(set(r.vorschlag(self.e, self.t, {}, set(), "w", automatik=True)), {"A1", "B1"})


class Laenge(unittest.TestCase):
    @staticmethod
    def lies(roh):
        return lambda ab, anzahl: roh[ab:ab + anzahl]

    def test_mp4_kopf_vorn_und_hinten(self):
        mvhd = struct.pack(">I4sIIIII", 28, b"mvhd", 0, 0, 0, 1000, 90 * 60 * 1000)
        moov = struct.pack(">I4s", 8 + len(mvhd), b"moov") + mvhd
        ftyp, mdat = struct.pack(">I4s4sI", 16, b"ftyp", b"isom", 0), struct.pack(">I4s", 100008, b"mdat") + b"x" * 100000
        for roh in (ftyp + moov + mdat, ftyp + mdat + moov):
            self.assertEqual(videolaenge.laenge(self.lies(roh), "a.mp4"), 5400)

    def test_unbekanntes_ist_none(self):
        self.assertIsNone(videolaenge.laenge(self.lies(b"\x00" * 500), "a.mp4"))
        self.assertIsNone(videolaenge.laenge(self.lies(b"quatsch" * 90), "a.mkv"))
        self.assertIsNone(videolaenge.laenge(self.lies(b""), "a.avi"))


if __name__ == "__main__":
    unittest.main()
