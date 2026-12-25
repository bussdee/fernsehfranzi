"""v9 (P1): Rechte-Matrix - jede Schutzstufe gegen jede Aktion, jede Route des Servers, Profilwechsel."""
import itertools
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import rechte, web  # noqa: E402

FREI = rechte.Zeit(True, "", "")
# Von Hand geschrieben, nicht aus rechte.py abgeleitet: wer dort eine Stufe öffnet, muss es hier bewusst nachtragen.
# Spalten: klein, kind, jugend, erwachsen (j = erlaubt, n = nein) - mit Postfach, freier Zeit, ohne Eltern-Sitzung.
MATRIX = {
    "ansehen": "jjjj", "bedienen": "jjjj", "geraet_dienst": "jjjj", "bitten": "jjjj",
    "start_anfragen": "jjjj", "app_starten": "jjjj", "abspielen": "jjjj", "ausleihen": "jjjj",
    "lernen": "jjjj", "spielen": "jjjj", "mein_tag": "jjjj", "mein_plan": "nnjn", "franzi": "jjjj", "gestalten": "jjjj", "kreativ": "jjjj",
    "gutschein": "jjjj", "handy_mitspielen": "jjjj", "nachrichten_lesen": "jjjj",
    "familie_antworten": "jjjj",
    "eingang_lesen": "jjjj", "post_lesen": "jjjj", "post_schreiben": "njjj",
    "werke_loeschen": "njjj", "wecker_stellen": "njjj", "kalender_eintragen": "njjj", "fernbedienung": "njjj",
    "handyspiele": "njjj", "internet": "njjj", "internet_fragen": "njjj", "nachrichten_schreiben": "njjj",
    "profil_ansehen": "jjjj", "profil_wechseln": "jjjj", "profil_anzeige": "jjjj", "eltern_anmelden": "jjjj",
    "eltern_verwalten": "nnnn", "musik_teilen": "nnjj", "einblick": "nnjn", "vereinbarung": "nnjn", "musik_abholen": "jjjj",
    "drucken": "jjjj",                                    # 9.0.4: nur ein Vorschlag, gedruckt wird erst nach dem Ja der Eltern
}


def profil(stufe, **mehr):
    return dict({"id": "p1", "stufe": stufe, "postfach": True}, **mehr)


class Matrix(unittest.TestCase):
    def test_jede_stufe_gegen_jede_aktion(self):
        self.assertEqual(set(MATRIX), set(rechte.AKTIONEN), "Aktion fehlt in der Matrix")
        for (aktion, soll), (nr, stufe) in itertools.product(MATRIX.items(), enumerate(rechte.STUFEN)):
            with self.subTest(aktion=aktion, stufe=stufe):
                e = rechte.pruefe(profil(stufe), aktion, zeit=FREI)
                self.assertEqual(e.erlaubt, soll[nr] == "j")
                self.assertEqual(bool(e.grund), not e.erlaubt, "verboten heißt: mit Grund")

    def test_unbekanntes_ist_verboten(self):
        for stufe, aktion in itertools.product(rechte.STUFEN, ("", None, "Ansehen", "alles", "eltern", 7)):
            self.assertFalse(rechte.pruefe(profil(stufe), aktion, zeit=FREI, eltern=True).erlaubt)
        for p in (None, {}, [], "erwachsen", {"stufe": "admin"}, {"stufe": None}, {"stufe": "Erwachsen"}):
            for aktion in set(rechte.AKTIONEN) - {"eltern_verwalten"}:
                self.assertFalse(rechte.pruefe(p, aktion, zeit=FREI, eltern=True).erlaubt, (p, aktion))

    def test_eltern_nur_mit_sitzung(self):
        for stufe in rechte.STUFEN:
            for wert in (False, None, 1, "ja"):
                self.assertFalse(rechte.pruefe(profil(stufe), "eltern_verwalten", eltern=wert).erlaubt)
            self.assertTrue(rechte.pruefe(profil(stufe), "eltern_verwalten", eltern=True).erlaubt)
        # die Eltern-Sitzung hebt die Schutzstufe des Profils nicht auf
        self.assertFalse(rechte.pruefe(profil("klein"), "internet", eltern=True).erlaubt)

    def test_zeit_gilt_fuer_jede_stufe(self):
        zu = rechte.Zeit(False, "Nacht – wieder ab 08:00 Uhr.", "nacht")
        for stufe in rechte.STUFEN:
            self.assertEqual(rechte.pruefe(profil(stufe), "app_starten", zeit=zu), (False, zu.grund, "nacht"))
            self.assertFalse(rechte.pruefe(profil(stufe), "app_starten").erlaubt, "ohne Zeitangabe verboten")

    def test_postfach(self):
        for stufe, aktion in itertools.product(rechte.STUFEN, ("post_lesen", "post_schreiben")):
            for wert in (False, None, "ja"):
                self.assertFalse(rechte.pruefe(profil(stufe, postfach=wert), aktion).erlaubt)

    def test_ohne_auswahl_oder_beschaedigt_startet_nichts(self):
        """Von Hand: was trotzdem geht. Alles andere ist zu, auch eine neue Aktion, die hier niemand nachträgt."""
        immer = {"ansehen", "bedienen", "geraet_dienst", "bitten", "handy_mitspielen", "profil_ansehen", "profil_wechseln",
                 "eltern_anmelden", "eltern_verwalten"}
        for zu, offen in (("auswahl", immer | {"abspielen", "lernen", "spielen", "kreativ"}), ("defekt", immer), ("neu", immer)):
            for aktion in rechte.AKTIONEN:
                with self.subTest(zu=zu, aktion=aktion):
                    e = rechte.pruefe(profil("erwachsen", zu=zu), aktion, zeit=FREI, eltern=True)
                    self.assertEqual(e.erlaubt, aktion in offen)
                    self.assertEqual(bool(e.grund), not e.erlaubt)

    def test_apps(self):
        self.assertFalse(rechte.pruefe_app(profil("klein"), {"id": "spiel-browser"}, FREI).erlaubt)
        self.assertTrue(rechte.pruefe_app(profil("klein"), {"id": "spiel-memory"}, FREI).erlaubt)
        self.assertTrue(rechte.pruefe_app(profil("kind"), {"id": "spiel-browser"}, FREI).erlaubt)
        zu = rechte.Zeit(False, "Zeit um", "zeit")
        self.assertEqual(rechte.pruefe_app(profil("kind"), {"id": "spiel-browser"}, zu).grund, "Zeit um")


class Routen(unittest.TestCase):
    def test_jede_route_ist_zugeordnet(self):
        """Eine neue Route ohne Zeile in rechte.ROUTEN wäre am Gerät gesperrt - das soll hier auffallen, nicht beim Kind."""
        alle = set(web.KioskHandler.routen(None)) | set(web.RaumHandler.routen(None)) | set(web.LanHandler.routen(None))
        self.assertGreater(len(alle), 350)
        self.assertEqual(sorted(r for r in alle if rechte.aktion_fuer(*r) is None), [])
        self.assertEqual(sorted(set(rechte.ROUTEN) - alle), [], "Zuordnung ohne Route")
        self.assertEqual(set(rechte.ROUTEN.values()) - set(rechte.AKTIONEN), set())

    def test_eltern_routen_brauchen_immer_eine_sitzung(self):
        offen = {r for r in web.LanHandler.routen(None) if r[1].startswith("/api/eltern/")
                 and rechte.aktion_fuer(*r) != "eltern_verwalten"}
        self.assertEqual(offen, {("POST", "/api/eltern/" + x) for x in ("anmelden", "abmelden", "pin", "probe-ende")})

    def test_kopfzeile_mit_dem_profil(self):
        def passt(pfad, gemeint, mehrere=True, methode="POST"):
            pfad = "/api/" + pfad
            return rechte.profil_passt(methode, pfad, rechte.aktion_fuer(methode, pfad), gemeint, "p2", mehrere)
        for pfad in ("hoerbuch/stand", "zeichnung", "meintag/ranzen", "start", "meldungen/gesehen", "lieder/aufnahme"):
            self.assertEqual([passt(pfad, "p2"), passt(pfad, "p1"), passt(pfad, None), passt(pfad, None, mehrere=False),
                              passt(pfad, "p1", mehrere=False)], [True, False, False, True, False], pfad)
        for pfad in ("hilfe", "zurueck", "lautstaerke", "kiosk/ort", "raum/aktion", "profil/wechseln", "eltern/profil-aendern"):
            self.assertTrue(passt(pfad, "p1") and passt(pfad, None), pfad)
        for pfad in ("ort", "frage", "kind-foto", "eltern/einstellungen"):
            self.assertEqual((passt(pfad, "p1"), passt(pfad, None)), (False, True), pfad)
        self.assertTrue(passt("hoerbuch/liste", "p1", methode="GET"), "Lesen ist immer erlaubt")
        self.assertEqual({p for p in rechte.OHNE_PROFIL_ROUTEN | rechte.OHNE_KOPF_ROUTEN if ("POST", p) not in rechte.ROUTEN}, set())

    def test_unbekannte_routen(self):
        for methode, pfad in (("POST", "/api/neu"), ("GET", "/api/start"), ("DELETE", "/api/apps"), ("POST", "/API/START")):
            self.assertIsNone(rechte.aktion_fuer(methode, pfad))


class Wechsel(unittest.TestCase):
    def setUp(self):
        self.p = {s: {"id": s, "stufe": s} for s in rechte.STUFEN}
        self.alle = list(self.p.values())

    def geht(self, nach, **mehr):
        return rechte.darf_wechseln(self.p[nach], self.alle, **mehr).erlaubt

    def test_ohne_pin_geht_es_nirgends_hin_auch_nicht_zum_strengsten(self):
        self.assertEqual([self.geht(s) for s in rechte.STUFEN], [False] * 4)
        self.assertEqual([self.geht(s, kindergeraet=False) for s in rechte.STUFEN], [False] * 4)

    def test_kindergeraet_kennt_keine_erwachsenen(self):
        self.assertEqual([self.geht(s, eltern=True) for s in rechte.STUFEN], [True, True, True, False])
        self.assertTrue(self.geht("erwachsen", eltern=True, kindergeraet=False))
        self.assertFalse(self.geht("erwachsen", eltern=True, kindergeraet=None), "unklar = Kindergerät")

    def test_freigabe_der_eltern(self):
        for s in self.p.values():
            s["ohne_pin"] = True
        self.assertEqual([self.geht(s, kindergeraet=False) for s in rechte.STUFEN], [True, True, True, False])

    def test_fremdes_profil(self):
        self.assertFalse(rechte.darf_wechseln({"id": "x", "stufe": "klein"}, self.alle, eltern=True).erlaubt)
        self.assertFalse(rechte.darf_wechseln(None, self.alle, eltern=True).erlaubt)

    def test_strengstes(self):
        self.assertEqual(rechte.strengstes(self.alle)["id"], "klein")
        gleich = [{"id": "a", "stufe": "kind"}, {"id": "b", "stufe": "kind"}]
        self.assertEqual(rechte.strengstes(gleich)["id"], "a")
        self.assertIsNone(rechte.strengstes([self.p["erwachsen"]]))
        self.assertEqual(rechte.strengstes([self.p["erwachsen"]], False)["id"], "erwachsen")


if __name__ == "__main__":
    unittest.main()
