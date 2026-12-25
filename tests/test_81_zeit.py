"""8.1: Zeit & Regeln neu geordnet - Zusatzzeit je Zeit-Art, Sperrzeiten (freie Abende, Gute Nacht bis, aneinanderhängend,
Ferien-Nächte, ganze Sperrzeit), Kulanz je App, Umbenennen per Kennung, Migration."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import zeitkonto, meintag, gutschein  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

# Dezember 2026: Mo 14. (Schule), Fr 18., Sa 19., So 20., Ferien ab Mo 21.12. bis Mi 6.1.2027, Do 7.1. Schule
FERIEN = [["2026-12-21", "2027-01-06"]]
FILM = {"id": "film", "name": "Film", "zeit": "multimedia"}
SPIEL = {"id": "spiel", "name": "Spiel", "zeit": "gaming"}
WEB = {"id": "web", "name": "Web", "zeit": "internet"}
ANDERES = {"id": "malen", "name": "Malen", "zeit": "zaehlt"}
GUTE_NACHT = {"id": "gute-nacht", "name": "Gute Nacht", "zeit": "frei", "sperr_erlaubt": []}


def regeln(**extra):
    r = zeitkonto.neue_regeln({"budget_min": {"schultag": 60, "frei": 60}, "gaming_min": {"schultag": 30, "frei": 30},
                               "internet_min": {"schultag": 20, "frei": 20}, "multimedia_min": {"schultag": 20, "frei": 20},
                               "ferien": FERIEN})
    r.update(extra)
    return r


def nutze(k, jetzt, app, minuten):
    for _ in range(minuten):
        k.tick(jetzt, app, 60)


class ZusatzzeitJeArt(unittest.TestCase):
    T = datetime(2026, 12, 14, 15, 0)

    def test_gezielt_filme_kostet_die_bildschirmzeit_nicht(self):
        k = zeitkonto.Zeitkonto(regeln())
        nutze(k, self.T, FILM, 20)
        self.assertEqual(k.rest_s(self.T, FILM), 0)
        k.zusatz(self.T, 15, "Test", "multimedia")
        self.assertEqual(k.rest_s(self.T, FILM), 15 * 60)
        nutze(k, self.T, FILM, 15)
        self.assertEqual(k.rest_s(self.T, ANDERES), 40 * 60)        # 60 - 20 normale Film-Minuten
        self.assertEqual(k.rest_s(self.T, FILM), 0)

    def test_gezielt_geht_auch_wenn_die_bildschirmzeit_leer_ist(self):
        k = zeitkonto.Zeitkonto(regeln())
        nutze(k, self.T, ANDERES, 60)
        self.assertEqual(k.rest_s(self.T, FILM), 0)
        k.zusatz(self.T, 15, "Test", "multimedia")
        self.assertEqual(k.rest_s(self.T, FILM), 15 * 60)
        self.assertEqual(k.rest_s(self.T, ANDERES), 0)              # nur für Filme
        nutze(k, self.T, FILM, 15)
        self.assertEqual(k.rest_s(self.T, FILM), 0)

    def test_internet_und_spiele_gezielt(self):
        k = zeitkonto.Zeitkonto(regeln())
        nutze(k, self.T, WEB, 20)
        nutze(k, self.T, SPIEL, 30)
        k.zusatz(self.T, 10, "Test", "internet")
        k.zusatz(self.T, 5, "Test", "gaming")
        self.assertEqual(k.rest_s(self.T, WEB), 10 * 60)
        self.assertEqual(k.rest_s(self.T, SPIEL), 5 * 60)

    def test_bildschirm_gilt_fuer_filme_aber_nicht_fuer_spiele(self):
        k = zeitkonto.Zeitkonto(regeln())
        nutze(k, self.T, FILM, 20)
        nutze(k, self.T, SPIEL, 30)
        k.bonus_bildschirm(self.T, 10)
        self.assertEqual(k.rest_s(self.T, FILM), 10 * 60)
        self.assertEqual(k.rest_s(self.T, SPIEL), 0)

    def test_fuer_alles_hebt_auch_app_limits(self):
        k = zeitkonto.Zeitkonto(regeln())
        yt = {"id": "yt", "zeit": "zaehlt", "limit_min": {"schultag": 10, "frei": 10}}
        nutze(k, self.T, yt, 10)
        self.assertEqual(k.rest_s(self.T, yt), 0)
        k.bonus(self.T, 15)
        self.assertEqual(k.rest_s(self.T, yt), 15 * 60)

    def test_uebrig_je_art_bis_sonntag(self):
        k = zeitkonto.Zeitkonto(regeln())
        k.zusatz(self.T, 15, "Test", "multimedia")
        nutze(k, self.T, FILM, 25)                                  # 5 der 15 gezielten Minuten verbraucht
        self.assertEqual(k.extra_rest_min(self.T), {"multimedia": 10})
        dienstag = datetime(2026, 12, 15, 9, 0)
        self.assertEqual(k._tag(dienstag)["extra_min"], {"multimedia": 10})
        self.assertEqual(k.teil_budget_s(dienstag, "multimedia"), 30 * 60)

    def test_toepfe_uebersicht(self):
        k = zeitkonto.Zeitkonto(regeln())
        k.zusatz(self.T, 15, "Test", "multimedia")
        arten = {t["art"]: t for t in k.toepfe(self.T)}
        self.assertEqual(set(arten), {"bildschirm", "gaming", "internet", "multimedia"})
        self.assertEqual(arten["multimedia"]["extra_min"], 15)
        self.assertEqual(arten["multimedia"]["rest_min"], 35)

    def test_kulanz_je_app(self):
        k = zeitkonto.Zeitkonto(regeln(kulanz_min=2))
        ereignisse = []
        for _ in range(31):
            ereignisse += k.tick(self.T, SPIEL, 60)
        self.assertIn(("kulanz", 2), ereignisse)
        spaeter = datetime(2026, 12, 14, 16, 0)
        ereignisse = []
        for _ in range(31):
            ereignisse += k.tick(spaeter, ANDERES, 60)
        self.assertIn(("kulanz", 2), ereignisse)                    # die neue App bekommt ihre eigene Kulanz
        self.assertNotIn(("schluss", "malen"), ereignisse)


class Sperrzeiten(unittest.TestCase):
    NACHT = {"id": "s1", "name": "Bettzeit", "von": "19:30", "bis": "07:00", "von_frei": "20:30", "bis_frei": "09:00",
             "tage": list(range(7)), "ferien_frei": False, "nacht": True, "gute_nacht_bis": "20:15", "gute_nacht_bis_frei": "21:15"}
    SCHULE = {"id": "s2", "name": "Schule", "von": "07:00", "bis": "14:00", "tage": [0, 1, 2, 3, 4], "ferien_frei": True, "nacht": False}

    def k(self, *sperrzeiten):
        return zeitkonto.Zeitkonto(regeln(sperrzeiten=[dict(s) for s in sperrzeiten]))

    def test_freier_abend_beginnt_spaeter(self):
        k = self.k(self.NACHT)
        self.assertFalse(k.darf_starten(ANDERES, datetime(2026, 12, 14, 19, 45))[0])   # Mo → Di Schule
        self.assertTrue(k.darf_starten(ANDERES, datetime(2026, 12, 18, 19, 45))[0])    # Fr → Sa frei
        self.assertFalse(k.darf_starten(ANDERES, datetime(2026, 12, 18, 20, 45))[0])
        self.assertTrue(k.darf_starten(ANDERES, datetime(2026, 12, 20, 19, 45))[0])    # So → Mo Ferien
        self.assertFalse(k.darf_starten(ANDERES, datetime(2027, 1, 6, 19, 45))[0])     # letzter Ferientag → Schule

    def test_freier_morgen_endet_spaeter(self):
        k = self.k(self.NACHT)
        self.assertTrue(k.darf_starten(ANDERES, datetime(2026, 12, 15, 7, 30))[0])     # Di Schule: ab 7
        ok, grund, _ = k.darf_starten(ANDERES, datetime(2026, 12, 19, 7, 30))          # Sa: bis 9
        self.assertFalse(ok)
        self.assertIn("09:00", grund)

    def test_aneinander_haengend_zeigt_das_echte_ende(self):
        k = self.k(self.NACHT, self.SCHULE)
        ok, grund, art = k.darf_starten(ANDERES, datetime(2026, 12, 14, 22, 0))
        self.assertEqual((ok, art), (False, "nacht"))
        self.assertIn("wieder ab 14:00", grund)

    def test_ferien_nacht_nach_dem_naechsten_morgen(self):
        nacht = dict(self.NACHT, ferien_frei=True, von_frei="", bis_frei="")
        k = self.k(nacht)
        self.assertTrue(k.darf_starten(ANDERES, datetime(2026, 12, 20, 22, 0))[0])     # So-Abend vor den Ferien: frei
        self.assertFalse(k.darf_starten(ANDERES, datetime(2027, 1, 6, 22, 0))[0])      # letzter Ferientag: Schulnacht

    def test_gute_nacht_bis(self):
        k = self.k(self.NACHT)
        self.assertTrue(k.darf_starten(GUTE_NACHT, datetime(2026, 12, 14, 20, 0))[0])
        ok, grund, art = k.darf_starten(GUTE_NACHT, datetime(2026, 12, 14, 20, 20))
        self.assertEqual((ok, art), (False, "nacht"))
        self.assertIn("Gute Nacht", grund)
        self.assertTrue(k.darf_starten(GUTE_NACHT, datetime(2026, 12, 18, 21, 0))[0])  # freier Abend: bis 21:15
        self.assertEqual(zeitkonto.gute_nacht_ende(datetime(2026, 12, 14, 20, 0), k.regeln), datetime(2026, 12, 14, 20, 15))

    def test_pruefung_neuer_felder(self):
        r = regeln(sperrzeiten=[dict(self.NACHT, von_frei="25:00")])
        with self.assertRaises(ValueError):
            zeitkonto.pruefe_regeln(r)
        zeitkonto.pruefe_regeln(regeln(sperrzeiten=[dict(self.NACHT), dict(self.SCHULE)]))
        with self.assertRaises(ValueError):
            zeitkonto.pruefe_regeln(regeln(verdienen_topf="gold"))


class Gutscheine(unittest.TestCase):
    def test_gutschein_arten(self):
        for art in ("gaming", "internet", "multimedia"):
            self.assertIn(art, gutschein.ARTEN)
            self.assertEqual(gutschein.ZEIT_ARTEN[art], art)


class HubZeit(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(datetime(2026, 12, 14, 15, 0))

    def hub(self):
        return neuer_hub(self.ordner, self.uhr)

    def test_migration_vergibt_kennungen_idempotent(self):
        h = self.hub()
        ids = [s["id"] for s in h.einstellungen["zeit"]["sperrzeiten"]]
        self.assertTrue(all(ids) and len(set(ids)) == len(ids))
        h2 = self.hub()                                             # Neustart: dieselben Kennungen
        self.assertEqual([s["id"] for s in h2.einstellungen["zeit"]["sperrzeiten"]], ids)

    def test_umbenennen_zieht_ausnahmen_nach_auch_im_spielzimmer(self):
        h = self.hub()
        zeit = json.loads(json.dumps(h.einstellungen["zeit"]))
        alt = zeit["sperrzeiten"][0]["name"]
        h.einstellungen_aendern({"spielzimmer": {"spiel-franzi": {"sperr_erlaubt": [alt]}}})
        katalog = json.loads(json.dumps(h.katalog))
        katalog[0]["sperr_erlaubt"] = [alt]
        h.katalog_aendern(katalog)
        zeit["sperrzeiten"][0]["name"] = "Schlafenszeit"
        h.einstellungen_aendern({"zeit": zeit})
        self.assertEqual(h.einstellungen["spielzimmer"]["spiel-franzi"]["sperr_erlaubt"], ["Schlafenszeit"])
        self.assertEqual(h.katalog[0]["sperr_erlaubt"], ["Schlafenszeit"])
        del zeit["sperrzeiten"][0]                                  # löschen: die Ausnahme fällt weg
        h.einstellungen_aendern({"zeit": zeit})
        self.assertEqual(h.einstellungen["spielzimmer"]["spiel-franzi"]["sperr_erlaubt"], [])

    def test_veraltete_ausnahmen_anzeigen_und_aufraeumen(self):
        h = self.hub()
        h.einstellungen_aendern({"spielzimmer": {"spiel-franzi": {"sperr_erlaubt": ["Gibt es nicht"]}}})
        self.assertIn({"app": h.app("spiel-franzi")["name"], "sperrzeit": "Gibt es nicht"}, h.sperr_ausnahmen()["veraltet"])
        self.assertEqual(h.sperr_ausnahmen_aufraeumen()["entfernt"], 1)
        self.assertEqual(h.sperr_ausnahmen()["veraltet"], [])

    def test_eltern_bonus_je_art_und_mein_konto(self):
        h = self.hub()
        h.bonus("15", "multimedia")
        heute = h.mein_konto()["heute"]
        self.assertEqual(heute["bonus_min"], 15)
        self.assertIn("multimedia", {t["art"] for t in heute["toepfe"]})
        with self.assertRaises(ValueError):
            h.bonus("15", "gold")

    def test_sperrzeit_mitten_in_der_nutzung_beendet_die_app(self):
        h = self.hub()
        h.aktuell = "spiel-memory"
        zeit = json.loads(json.dumps(h.einstellungen["zeit"]))
        zeit["sperrzeiten"].append({"name": "Mittag", "von": "14:00", "bis": "16:00", "tage": list(range(7)),
                                    "ferien_frei": False, "nacht": False})
        h.einstellungen_aendern({"zeit": zeit})                      # begann schon vor einer Stunde
        h.tick(5)
        self.assertIsNone(h.aktuell)
        self.assertIn("Mittag", h.meldung["text"])


if __name__ == "__main__":
    unittest.main()
