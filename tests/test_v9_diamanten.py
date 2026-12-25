"""v9 (P3): Diamanten-Konto - Übernahme aus 8.x und zurück, keine doppelte Buchung, volle Karte, Stromausfall, Reservieren und
Erstatten, erwachsene Profile. Alle Daten sind erfunden."""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_v3_server import MITTWOCH, neuer_hub  # noqa: E402
from test_profile import Fall  # noqa: E402

from fernsehfranzi import daten, diamanten, motivation  # noqa: E402

TAG = MITTWOCH.date().isoformat()
ALT = {"datum": TAG, "sterne": 34, "verdient": 41, "sammeltage": 9, "sterne_tage": {"2026-11-17": 3}, "letzter_stern": "2026-11-17T17:00:00",
       "protokoll": [{"nr": 1, "zeit": "2026-11-16T17:00:00", "anzahl": 2, "grund": "Liste"},
                     {"nr": 2, "zeit": "2026-11-17T17:00:00", "anzahl": 3, "grund": "Ranzen", "zurueck": "2026-11-17T18:00:00"},
                     {"nr": 3, "zeit": "2026-11-17T17:30:00", "anzahl": -5, "grund": "Shop"}]}


def voll(*_, **__):
    raise OSError(28, "No space left on device")


class Basis(Fall):
    def konto(self, erlaubt=True):
        return diamanten.Konto(os.path.join(self.ordner, "diamanten.json"), lambda: erlaubt)

    def rechnung(self, k):
        self.assertEqual(k.stand, k.d["vortrag"] + sum(b["betrag"] for b in k.d["buchungen"]))
        self.assertGreaterEqual(k.stand, 0)


class Uebernahme(Basis):
    def test_stand_kommt_verlustfrei_und_nur_einmal(self):
        for _ in range(3):
            k = self.konto()
            k.abgleichen(MITTWOCH, ALT)
            self.assertEqual((k.stand, k.verdient, k.sammeltage, k.tage, len(k.buchungen())), (34, 41, 9, {"2026-11-17": 3}, 3))
            self.rechnung(k)

    def test_spiegel_ist_wieder_genau_das_alte_format(self):
        k = self.konto()
        k.abgleichen(MITTWOCH, ALT)
        self.assertEqual(k.spiegeln({"datum": TAG}), ALT)

    def test_uralter_stand_ohne_liste(self):
        k = self.konto()
        k.abgleichen(MITTWOCH, {"sterne": 4})
        self.assertEqual((k.stand, k.verdient), (4, 4))

    def test_neues_profil_schreibt_nichts(self):
        self.assertFalse(self.konto().abgleichen(MITTWOCH, {}))
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "diamanten.json")))

    def test_ausflug_zu_8x_nur_das_neue_kommt_dazu(self):
        k = self.konto()
        k.abgleichen(MITTWOCH, ALT)
        k.geben(MITTWOCH, 4, "v9", "test", "a")
        z = k.spiegeln({"datum": TAG})
        neu = (MITTWOCH + timedelta(minutes=5)).isoformat()                  # so bucht 8.x: Liste, Stand, Level, Tag
        z["protokoll"] += [{"nr": 9, "zeit": neu, "anzahl": 2, "grund": "in 8.x"}, {"nr": 10, "zeit": neu, "anzahl": -1, "grund": "Tausch"}]
        z["protokoll"][-3]["zurueck"] = neu                                  # und dort nehmen die Eltern die 4 zurück
        z.update(sterne=38 + 2 - 1 - 4, verdient=45 + 2 - 4)
        for _ in range(2):
            k = self.konto()
            k.abgleichen(MITTWOCH, z)
            self.assertEqual((k.stand, k.verdient, k.tage[TAG]), (34 + 4 + 2 - 1 - 4, 41 + 2, 2))
            self.rechnung(k)

    def test_langer_ausflug_verliert_nichts(self):
        """8.x führt seine Liste nur 60 Tage. Was davor dazukam, steht nur im Endstand."""
        k = self.konto()
        k.abgleichen(MITTWOCH, ALT)
        z = k.spiegeln({"datum": TAG})
        for i in range(1, 91):
            tag = MITTWOCH + timedelta(days=i)
            z["sterne"], z["verdient"], z["sammeltage"] = z["sterne"] + 1, z["verdient"] + 1, z["sammeltage"] + 1
            grenze = (tag - timedelta(days=60)).date().isoformat()
            z["protokoll"] = [e for e in z["protokoll"] + [{"nr": 100 + i, "zeit": tag.isoformat(), "anzahl": 1, "grund": "in 8.x"}]
                              if e["zeit"][:10] >= grenze]
        for _ in range(2):
            k = self.konto()
            k.abgleichen(MITTWOCH + timedelta(days=90), z)
            self.assertEqual((k.stand, k.verdient, k.sammeltage), (34 + 90, 41 + 90, 9 + 90))
            self.rechnung(k)

    def test_ausflug_nach_stromausfall_behaelt_die_letzte_buchung(self):
        k = self.konto()
        k.abgleichen(MITTWOCH, ALT)
        z = k.spiegeln({"datum": TAG})
        k.geben(MITTWOCH, 4, "kam nicht mehr in den Spiegel", "test", "a")
        z["protokoll"].append({"nr": 9, "zeit": (MITTWOCH + timedelta(minutes=5)).isoformat(), "anzahl": 2, "grund": "in 8.x"})
        z.update(sterne=36, verdient=43)
        k = self.konto()
        k.abgleichen(MITTWOCH, z)
        self.assertEqual((k.stand, k.verdient), (40, 47))

    def test_offener_kauf_und_in_8x_alles_ausgegeben(self):
        k = self.konto()
        k.geben(MITTWOCH, 5, "a", "t")
        z = k.spiegeln({})
        k.reservieren(MITTWOCH, 4, "Film", "shop", "s1")
        z["protokoll"].append({"nr": 9, "zeit": (MITTWOCH + timedelta(hours=1)).isoformat(), "anzahl": -5, "grund": "8.x Shop"})
        z["sterne"] = 0
        k = self.konto()
        k.abgleichen(MITTWOCH + timedelta(hours=2), z)
        k.abbuchen(MITTWOCH + timedelta(hours=2), "s1")
        self.assertEqual((k.stand, k.reserviert), (0, []))
        self.assertEqual(len(k.spiegeln({})["protokoll"]), 2, "keine Zeile mit 0 für 8.x")

    def test_aelterer_spiegel_nach_stromausfall_aendert_nichts(self):
        k = self.konto()
        k.abgleichen(MITTWOCH, ALT)
        k.geben(MITTWOCH, 4, "neu", "test", "a")
        k = self.konto()
        self.assertFalse(k.abgleichen(MITTWOCH, ALT))
        self.assertEqual(k.stand, 38)

    def test_beschaedigtes_konto_kommt_aus_dem_spiegel(self):
        for inhalt in ("{kaputt", '{"schema": 1, "vortrag": "x"}', "[]"):
            with open(os.path.join(self.ordner, "diamanten.json"), "w") as f:
                f.write(inhalt)
            k = self.konto()
            k.abgleichen(MITTWOCH, ALT)
            self.assertEqual(k.stand, 34, inhalt)


class Buchen(Basis):
    def test_schluessel_bucht_nur_einmal(self):
        k = self.konto()
        self.assertEqual(k.geben(MITTWOCH, 2, "Liste", "meintag", "liste:1")["betrag"], 2)
        self.assertIsNone(k.geben(MITTWOCH, 2, "Liste", "meintag", "liste:1"))
        self.assertIsNone(self.konto().geben(MITTWOCH, 2, "Liste", "meintag", "liste:1"), "auch nach einem Neustart")
        self.assertEqual(k.stand, 2)

    def test_nie_negativ(self):
        k = self.konto()
        k.geben(MITTWOCH, 2, "a", "t")
        for tun in (lambda: k.ausgeben(MITTWOCH, 3, "b", "t"), lambda: k.reservieren(MITTWOCH, 3, "b", "t", "s"),
                    lambda: k.geben(MITTWOCH, 0, "b", "t"), lambda: k.geben(MITTWOCH, True, "b", "t"), lambda: k.geben(MITTWOCH, -1, "b", "t")):
            with self.assertRaises(ValueError):
                tun()
        self.assertEqual(k.stand, 2)

    def test_liste_bleibt_kurz_und_die_rechnung_stimmt(self):
        k = self.konto()
        with mock.patch.object(diamanten.daten, "schreibe_json"):
            for i in range(diamanten.LISTE_MAX + 40):
                k.geben(MITTWOCH + timedelta(minutes=i), 1, "n%d" % i, "t")
        self.assertEqual((len(k.buchungen()), k.stand, k.verdient), (diamanten.LISTE_MAX, 540, 540))
        k.geben(MITTWOCH + timedelta(days=70), 1, "spät", "t")
        self.assertEqual((len(k.buchungen()), k.stand), (1, 541))
        self.rechnung(k)

    def test_volle_karte_aendert_nichts(self):
        k = self.konto()
        k.geben(MITTWOCH, 5, "a", "t")
        k.reservieren(MITTWOCH, 2, "r", "t", "r1")
        vorher = json.dumps(k.d)
        with mock.patch.object(diamanten.daten, "schreibe_json", voll):
            for tun in (lambda: k.geben(MITTWOCH, 1, "b", "t"), lambda: k.ausgeben(MITTWOCH, 1, "b", "t"), lambda: k.abbuchen(MITTWOCH, "r1"),
                        lambda: k.freigeben("r1"), lambda: k.zuruecknehmen(MITTWOCH, 1)):
                with self.assertRaises(diamanten.SpeicherFehler):
                    tun()
        self.assertEqual(json.dumps(k.d), vorher)
        self.assertEqual(self.konto().d, k.d)

    def test_reservieren_abbuchen_erstatten(self):
        k = self.konto()
        k.geben(MITTWOCH, 5, "a", "t")
        self.assertTrue(k.reservieren(MITTWOCH, 3, "Film", "ausleihe", "film:1"))
        self.assertFalse(k.reservieren(MITTWOCH, 3, "Film", "ausleihe", "film:1"), "zweite Anfrage")
        self.assertEqual((k.stand, k.verfuegbar), (5, 2))
        with self.assertRaises(ValueError):
            k.ausgeben(MITTWOCH, 3, "b", "t")
        k = self.konto()                                                     # Neustart
        self.assertEqual(k.verfuegbar, 2)
        nr = k.abbuchen(MITTWOCH, "film:1")["nr"]
        self.assertEqual(k.abbuchen(MITTWOCH, "film:1")["nr"], nr)
        self.assertEqual((k.stand, k.verfuegbar), (2, 2))
        with self.assertRaises(ValueError):
            k.erstatten(MITTWOCH, "film:1", "zu viel", 4)
        self.assertEqual(k.erstatten(MITTWOCH, "film:1", "Film kaputt")["betrag"], 3)
        self.assertIsNone(k.erstatten(MITTWOCH, "film:1", "Film kaputt"))
        self.assertEqual((k.stand, k.verdient), (5, 5), "Erstattetes zählt nicht als verdient")
        self.assertTrue(k.reservieren(MITTWOCH, 1, "x", "ausleihe", "film:2"))
        self.assertTrue(k.freigeben("film:2"))
        self.assertFalse(k.freigeben("film:2"))
        self.rechnung(k)

    def test_zuruecknehmen_laesst_reserviertes_gedeckt(self):
        k = self.konto()
        k.geben(MITTWOCH, 5, "a", "t")
        k.reservieren(MITTWOCH, 3, "Film", "ausleihe", "f")
        k.zuruecknehmen(MITTWOCH, 1)
        k.abbuchen(MITTWOCH, "f")
        self.assertEqual(k.stand, 0)

    def test_erwachsen_hat_keine(self):
        k = self.konto()
        k.geben(MITTWOCH, 5, "a", "t")
        k = self.konto(erlaubt=False)
        self.assertIsNone(k.geben(MITTWOCH, 5, "a", "t"))
        self.assertEqual((k.verfuegbar, k.stand), (0, 5), "Altes bleibt liegen")
        for tun in (lambda: k.ausgeben(MITTWOCH, 1, "b", "t"), lambda: k.reservieren(MITTWOCH, 1, "b", "t", "s")):
            with self.assertRaisesRegex(ValueError, "keine Diamanten"):
                tun()


class ImHub(Basis):
    def setUp(self):
        super().setUp()
        self.h = self.neu()

    def neu(self):
        h = neuer_hub(self.ordner, self.uhr)
        h.telegram.melde_eltern = lambda *a, **k: None
        return h

    def einrichten(self):
        self.h.einstellungen_aendern({"franzi": {"aktiv": True, "angebote": [
            {"nr": 1, "name": "Eis essen", "art": "frei", "preis": 4, "pro_woche": 0}]},
            "meintag": {"aktiv": True,
                        "aufgaben": [{"nr": 1, "text": "Tisch decken", "symbol": "🍽️", "tage": [0, 1, 2, 3, 4, 5, 6], "sterne": 3}]}})
        self.h.diamanten_geben(20, "Start", "test", "start")

    def test_gleiche_anfrage_kauft_nur_einmal(self):
        self.einrichten()
        h = self.h
        for _ in range(3):
            self.assertEqual(h.franzi_kaufen("spiel-memory", "anfrage-0001")["sterne"], 12)
        for _ in range(3):
            self.assertEqual(h.franzi_angebot(1, "anfrage-0002")["sterne"], 8)
        self.assertEqual(h.diamanten.stand, 8)
        with self.assertRaises(ValueError):
            h.franzi_angebot(1, "../x")

    def test_strom_weg_mitten_im_kauf(self):
        """Nach jedem einzelnen Schreibvorgang abbrechen: Bezahlt und bekommen passen danach immer zusammen."""
        class Aus(BaseException):
            pass

        self.einrichten()
        self.h.diamanten_geben(40, "Mehr", "test", "mehr")
        echt = daten.schreibe_json
        eingeloest = lambda h: sum(w.get("1", 0) for w in ((h.franzi_zustand or {}).get("gekauft") or {}).values())       # noqa: E731
        for art, tun in (("angebot", lambda h, n: h.franzi_angebot(1, n)),
                         ("shop", lambda h, n: h.franzi_kaufen("spiel-memory", n))):
            for schritt in range(1, 7):
                h = self.h = self.neu()
                stand, vorher = h.diamanten.stand, eingeloest(h)
                n = [0]

                def zaehlt(pfad, inhalt, *a, **k):
                    n[0] += 1
                    if n[0] >= schritt:
                        raise Aus()
                    return echt(pfad, inhalt, *a, **k)
                with mock.patch.object(daten, "schreibe_json", zaehlt):
                    try:
                        tun(h, "strom-%s-%d" % (art, schritt))
                    except Aus:
                        pass
                h = self.h = self.neu()
                bezahlt = stand - h.diamanten.stand
                self.assertEqual(h.diamanten.reserviert, [], (art, schritt))
                if art == "shop":
                    self.assertEqual(bezahlt, 8 if "spiel-memory" in h.franzi_zustand["besitz"] else 0, schritt)
                    if bezahlt:
                        break
                else:
                    self.assertEqual(bezahlt, 4 * (eingeloest(h) - vorher), (art, schritt))
                self.assertEqual(h.meintag_zustand["sterne"], h.diamanten.stand, "Spiegel")

    def test_volle_karte_beim_kauf(self):
        self.einrichten()
        h = self.h
        echt = daten.schreibe_json
        for datei in ("diamanten.json", "franzi.json"):
            def teil(pfad, inhalt, *a, **k):
                if pfad.endswith(datei):
                    voll()
                return echt(pfad, inhalt, *a, **k)
            with mock.patch.object(daten, "schreibe_json", teil):
                with self.assertRaises(ValueError):
                    h.franzi_angebot(1)
            self.assertEqual((h.diamanten.stand, h.diamanten.verfuegbar, h.konto.zustand.get("bonus_min", 0)), (20, 20, 0), datei)

    def test_aufgabe_bei_voller_karte_bleibt_offen(self):
        self.einrichten()
        h = self.h
        h.aufgabe_melden(1)
        with mock.patch.object(daten, "schreibe_json", voll):
            with self.assertRaises(ValueError):
                h.aufgabe_bestaetigen(1, True)
        self.assertEqual(h.diamanten.stand, 20)
        h.aufgabe_bestaetigen(1, True)
        self.assertEqual((h.diamanten.stand, h.meintag_zustand["sterne"]), (23, 23))

    def test_liste_wieder_aufgemacht_gibt_nicht_noch_einmal(self):
        self.h.einstellungen_aendern({"meintag": {"aktiv": True, "routinen": [
            {"nr": 1, "name": "Abend", "symbol": "🌙", "tage": [0, 1, 2, 3, 4, 5, 6], "zeit": "15:00", "fertig": "23:00",
             "schritte": [{"text": "Zähne", "symbol": "🪥"}]}]}})
        self.h.meintag_abhaken(1, 0)
        self.assertEqual(self.h.diamanten.stand, 2)
        z = self.h.meintag_zustand
        z["geschafft"].clear()
        z["erledigt"].clear()                                                # Strom weg, bevor der Haken auf der Platte war
        self.h.meintag_abhaken(1, 0)
        self.assertEqual(self.h.diamanten.stand, 2)

    def test_unbekannte_quelle_bleibt_reserviert(self):
        self.einrichten()
        self.h.diamanten.reservieren(self.uhr(), 3, "Film", "ausleihe", "film:1")
        self.assertEqual(self.neu().diamanten.verfuegbar, 17)

    def test_tagesaufgabe_ohne_platz_kommt_spaeter(self):
        h = self.h
        h.einstellungen_aendern({"motivation": {"aktiv": True}})
        h.lernstand.kennzahlen = lambda *_: {"runden_heute": 1, "runden_gesamt": 1, "lesen_gesamt": 0, "lerntage_folge": 0,
                                             "themen_stern": 0, "themen_drei": 0}
        with mock.patch.object(h, "_motivation_kontext", lambda jetzt: {"lernrunden": 1}):
            with mock.patch.object(daten, "schreibe_json", voll):
                h.motivation_takt(self.uhr())
            self.assertEqual((h.diamanten.stand, h.motivation.z.get("erledigt") or {}), (0, {}))
            self.uhr.weiter(61)
            h.motivation_takt(self.uhr())
            self.assertGreaterEqual(h.diamanten.stand, 1)
            stand = h.diamanten.stand
            h.motivation = motivation.Motivation(os.path.join(self.ordner, "gibt-es-nicht.json"))
            h.motivation_takt(self.uhr())
        self.assertEqual(h.diamanten.stand, stand, "derselbe Tag, dieselbe Aufgabe")


class Erwachsen(Basis):
    def test_kein_shop_keine_anzeige(self):
        h = self.familie(kindergeraet=False)
        pid = h.profile.anlegen({"name": "Gross", "stufe": "erwachsen"})["id"]
        h.profile.wechseln(pid, eltern=True)
        h.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.assertFalse(h.diamanten_geben(5, "x", "t", "s"))
        k = h.mein_konto()["diamanten"]
        self.assertEqual((k["moeglich"], k["stand"], k["verlauf"]), (False, 0, []))
        self.assertFalse(h.franzi_stand()["diamanten"])
        self.assertFalse(h.sterne_liste()["moeglich"])
        with self.assertRaisesRegex(ValueError, "Diamanten"):
            h.franzi_kaufen("spiel-memory")
        h.profile.wechseln("p1", eltern=True)
        self.assertEqual(h.diamanten.stand, 42)


if __name__ == "__main__":
    unittest.main()
