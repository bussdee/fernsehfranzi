"""8.1-Aufräumen (Entscheidungen vom 22.12.2026): entfernte Kacheln, „Mein Konto“ mit Reitern, Zu-zweit-Spiele als
Handy-Spiele, Stimm-Spiele nur bei Franzi, Witze bei Franzi, Netz-Kacheln ab Werk aus, Migration ohne Leerlauf."""
import json
import os
import random
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import aufraeumen, familie, franzi, hoeren, kern, raum, witze  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

ENTFERNTE_MODULE = ("snake", "drei", "steine", "rallye", "echo", "duell", "witz", "sticker", "gutschein")
MONTAG = datetime(2026, 12, 21, 15)


def lies(pfad):
    with open(os.path.join(REPO, pfad), encoding="utf-8") as f:
        return f.read()


class Ordner(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def schreibe(self, name, daten):
        with open(os.path.join(self.ordner, name), "w", encoding="utf-8") as f:
            json.dump(daten, f)

    def hub(self):
        return neuer_hub(self.ordner, Uhr(MONTAG))


class KachelnWeg(Ordner):
    def test_nicht_mehr_im_spielzimmer_und_keine_module(self):
        ids = {e["id"] for e in kern.SPIELZIMMER}
        for alt in list(aufraeumen.ENTFERNT) + list(aufraeumen.ZUSAMMEN):
            self.assertNotIn(alt, ids)
        for m in ENTFERNTE_MODULE:
            self.assertFalse(os.path.exists(os.path.join(REPO, "web/js/spiele/%s.js" % m)), m)
        start, probe = lies("web/js/start.js"), lies("web/js/eltern-ausprobieren.js")
        for alt in list(aufraeumen.ENTFERNT) + list(aufraeumen.ZUSAMMEN) + ["spiel-stimme"]:
            self.assertNotIn('"%s"' % alt, start)
            self.assertNotIn('"%s"' % alt, probe)

    def test_nichts_zeigt_ins_leere(self):
        """Kein Modul importiert ein gelöschtes Spiel, kein Werkzeug lädt die Rallye."""
        for wurzel, _, dateien in os.walk(os.path.join(REPO, "web")):
            for d in dateien:
                if d.endswith((".js", ".html")):
                    text = lies(os.path.join(wurzel, d))
                    for m in ENTFERNTE_MODULE:
                        self.assertNotRegex(text, r"""["'/]spiele/%s\.js|\./%s\.js["']""" % (m, m), "%s lädt %s.js" % (d, m))
        self.assertNotIn("rallye", lies("werkzeuge/spielbilder_vorgaben.py"))
        self.assertNotIn('"rallye"', lies("server/fernsehfranzi/bilder.py"))
        self.assertNotIn("spiel-echo", lies("eingabe/eingabe.py"))

    def test_stimmspiele_nie_als_kachel(self):
        h = self.hub()
        self.assertIsNotNone(h.app("spiel-stimme"))                  # zählt weiter wie eine Kachel (Zeitkonto, Statistik)
        self.assertNotIn("spiel-stimme", [k["id"] for k in h.kacheln()])
        h.einstellungen_aendern({"franzi": {"aktiv": True}})
        self.assertNotIn("spiel-stimme", [k["id"] for k in h.kacheln()])
        self.assertIn("spiel-stimme", franzi.UMGEZOGEN)
        self.assertEqual(set(franzi.UMGEZOGEN), {"spiel-memory", "spiel-stimme", "spiel-huepfen"})
        self.assertNotIn("spiel-snake", [k[0] for k in franzi.KATALOG])

    def test_konto_ist_da_und_spricht_aufkleber(self):
        h = self.hub()
        ids = [k["id"] for k in h.kacheln()]
        self.assertIn("spiel-konto", ids)
        self.assertEqual(hoeren.deuten("aufkleber", "befehl", h.kacheln())["app"], "spiel-konto")
        self.assertEqual(hoeren.deuten("öffne gutschein", "befehl", h.kacheln())["app"], "spiel-konto")

    def test_statistik_kennt_alte_namen(self):
        namen = self.hub().statistik()["apps"]
        self.assertEqual(namen["spiel-snake"]["name"], "Snake")
        self.assertTrue(namen["spiel-snake"]["entfernt"])
        self.assertEqual(namen["spiel-gutschein"]["name"], "Gutschein")


class AbWerkAus(Ordner):
    def test_netz_kacheln_ab_werk_aus(self):
        ids = [k["id"] for k in self.hub().kacheln()]
        for a in aufraeumen.AB_WERK_AUS:
            self.assertNotIn(a, ids)

    def test_eingeschaltet_bleibt_eingeschaltet(self):
        self.schreibe("einstellungen.json", {"schema": 1, "kinderwelten": {"aktiv": True}, "browser": {"aktiv": True},
                                             "radar": {"aktiv": True}, "news": {"feeds": ["https://example.org/rss"]}})
        ids = [k["id"] for k in self.hub().kacheln()]
        for a in aufraeumen.AB_WERK_AUS:
            self.assertIn(a, ids)


class Migration(Ordner):
    def test_lieblinge_reihenfolge_und_schalter(self):
        self.schreibe("einstellungen.json", {
            "schema": 1, "startseite": {"lieblinge": ["spiel-snake", "spiel-sticker", "spiel-memory", "spiel-gutschein"]},
            "kachel_reihenfolge": {"spiele": ["spiel-drei", "spiel-memory", "spiel-witz"], "start": ["spiel-gutschein", "spiel-konto"]},
            "spielzimmer": {"spiel-gutschein": {"aktiv": True}, "spiel-konto": {"aktiv": False}, "spiel-snake": {"aktiv": False}}})
        h = self.hub()
        e = h.einstellungen
        self.assertEqual(e["startseite"]["lieblinge"], ["spiel-konto", "spiel-memory"])
        self.assertEqual(e["kachel_reihenfolge"], {"spiele": ["spiel-memory"], "start": ["spiel-konto"]})
        self.assertEqual(e["spielzimmer"], {"spiel-konto": {"aktiv": True}})
        with open(os.path.join(self.ordner, "einstellungen.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["startseite"]["lieblinge"], ["spiel-konto", "spiel-memory"])
        self.assertEqual(aufraeumen.migriere(e), [])                    # idempotent

    def test_konto_bleibt_aus_wenn_alles_aus_war(self):
        e = {"spielzimmer": {"spiel-gutschein": {"aktiv": False}, "spiel-sticker": {"aktiv": False}, "spiel-konto": {"aktiv": False}}}
        aufraeumen.migriere(e)
        self.assertEqual(e["spielzimmer"], {"spiel-konto": {"aktiv": False}})

    def test_zuletzt_zeigt_auf_konto(self):
        self.schreibe("zuletzt.json", ["spiel-gutschein", "spiel-snake", "spiel-memory", "spiel-sticker", "spiel-stimme"])
        self.assertEqual(self.hub().zuletzt(), ["spiel-konto", "spiel-memory"])

    def test_franzi_spiele_werden_einmal_erstattet(self):
        self.schreibe("franzi.json", {"besitz": ["spiel-snake", "spiel-memory", "spiel-dreigewinnt"]})
        self.schreibe("meintag.json", {"datum": "2026-12-21", "sterne": 5, "verdient": 40})
        h = self.hub()
        self.assertEqual(h.franzi_zustand["besitz"], ["spiel-memory"])
        self.assertEqual(h.meintag_zustand["sterne"], 23)                # 5 + Snake 8 + Drei gewinnt 10
        self.assertEqual(h.meintag_zustand["verdient"], 40)              # Level bleibt
        self.assertIn("gibt es nicht mehr", h.meintag_zustand["protokoll"][-1]["grund"])
        self.assertIn("Diamanten zurück", " ".join(e["text"] for e in h.postfaecher.von().eintraege))
        self.assertEqual(self.hub().meintag_zustand["sterne"], 23)       # zweiter Start: nichts doppelt


class Sticker(unittest.TestCase):
    def test_bedingungen_nur_fuer_vorhandene_spiele(self):
        ids = {s[0] for s in familie.STICKER}
        for art, liste in familie.ERFOLGE.items():
            for _, sid in liste:
                self.assertIn(sid, ids)
        for alt in ("snake", "drei-schwer", "echo", "rallye"):
            self.assertNotIn(alt, familie.ERFOLGE)
        text = " ".join(s[3] for s in familie.STICKER)
        for weg in ("Snake", "Farben-Echo", "Rallye", "Drei gewinnt", "Steine"):
            self.assertNotIn(weg, text)
        for alt in ("snake-10", "snake-30", "drei-schwer", "echo-8", "rallye", "rallye-nacht", "duell"):
            self.assertIn(alt, ids)                                     # gesammelte Sticker behalten ihr Datum

    def test_jede_bedingung_erreichbar(self):
        """Jeder Sticker-Erfolg wird von einem vorhandenen Spiel gemeldet (art im Quelltext oder vom Server)."""
        quellen = ""
        for wurzel, _, dateien in os.walk(os.path.join(REPO, "web", "js")):
            quellen += "".join(lies(os.path.join(wurzel, d)) for d in dateien if d.endswith(".js"))
        quellen += lies("server/fernsehfranzi/spielraum.py") + lies("server/fernsehfranzi/fit.py") + lies("server/fernsehfranzi/lernen_anschluss.py") + 'self.erfolg("pause", 1)' * ('self.erfolg("pause", 1)' in lies("server/fernsehfranzi/familie.py"))
        for art in familie.ERFOLGE:
            self.assertTrue('"%s"' % art in quellen, "kein Spiel meldet den Erfolg „%s“" % art)


class Witze(Ordner):
    def test_eigene_zuerst_alte_form_geht(self):
        d = witze.fuer_tv({"witze": [{"zeilen": ["Frage?", "", "Pointe!"]}, {"frage": "Alt?", "pointe": "Ja."}, "kaputt"]})
        self.assertEqual(d["witze"][0], {"zeilen": ["Frage?", "Pointe!"], "eigen": True})
        self.assertEqual(d["witze"][1]["zeilen"], ["Alt?", "Ja."])
        self.assertGreaterEqual(len(d["witze"]), 50)
        self.assertTrue(all(len(w["zeilen"]) >= 2 for w in d["witze"][2:]))

    def test_franzi_erzaehlt(self):
        js = lies("web/js/spiele/franzi.js")
        self.assertIn('"/api/witze"', js)
        self.assertIn("witzWeiter", js)
        self.assertIn('("GET", "/api/witze")', lies("server/fernsehfranzi/web.py"))


class MeinKonto(Ordner):
    def test_daten_fuer_die_reiter(self):
        h = self.hub()
        h.familie.erfolg("korb", 35)
        k = h.mein_konto()
        self.assertEqual(set(k["diamanten"]) >= {"stand", "verdient", "level", "im_level", "je_level", "verlauf", "sparziel", "moeglich"}, True)
        self.assertEqual(k["sticker"]["gesammelt"], 1)
        self.assertEqual(k["sticker"]["neu"][0]["name"], "Fang-Künstlerin")
        self.assertEqual(set(k["woche"][-1]), {"tag", "min", "diamanten", "lernen"})

    def test_oberflaeche(self):
        js = lies("web/js/spiele/konto.js")
        for teil in ('"heute"', '"woche"', '"diamanten"', '"sticker"', '"gutschein"', '"/api/gutschein"', '"/api/sticker"',
                     '"/api/sparziel"', '"/api/zeitbitte"'):
            self.assertIn(teil, js)
        self.assertNotRegex(js, r"catch\(\(\) => \{\}\)")
        self.assertIn('"spiel-konto": ["📊", "konto"]', lies("web/js/start.js"))


class HandySpiele(unittest.TestCase):
    def raum(self, handys=2):
        uhr = Uhr(MONTAG)
        r = raum.Raum("Kind", monoton=uhr.monoton, zufall=random.Random(3))
        sids = [r.beitreten("Spieler%d" % i)[0] for i in range(handys)]
        return r, uhr, sids

    def test_neu_in_der_liste(self):
        self.assertEqual(raum.SPIELE["ball"], "Ball-Duell")
        self.assertEqual(raum.SPIELE["abwehr"], "Sternen-Abwehr")
        js = lies("web/js/spiele/handys.js")
        self.assertIn("ball: ballTafel, abwehr: abwehrTafel", js)

    def test_ball_gewinner_bleibt(self):
        r, uhr, (a, b) = self.raum(2)
        r.tv_aktion({"art": "start", "spiel": "ball", "stufe": 1})     # Fernseher + 2 Handys: 2 Matches, einer wartet
        s = r.spiel
        self.assertEqual(s.paar, ["tv", a])
        self.assertEqual(s.schlange, [b])
        r.tv_aktion({"art": "tor", "sid": a})                           # zu früh: noch „zeigen“
        self.assertEqual(s.stand[a], 0)
        uhr.weiter(s.ZEIGEN_S); r.tick()
        for _ in range(s.ZIEL):
            r.tv_aktion({"art": "tor", "sid": a})
        self.assertEqual(s.sieger, a)
        r.tv_aktion({"art": "tor", "sid": b})                           # wartet nur - zählt nicht
        uhr.weiter(s.AUSWERTEN_S); r.tick()
        self.assertEqual(s.paar, [a, b])                                # Gewinner bleibt, der Nächste kommt
        self.assertEqual(s.schlange, ["tv"])
        uhr.weiter(s.ZEIGEN_S); r.tick()
        for _ in range(s.ZIEL):
            r.tv_aktion({"art": "tor", "sid": b})
        uhr.weiter(s.AUSWERTEN_S); r.tick()
        self.assertIsNone(r.spiel)
        punkte = {x["id"]: x["punkte"] for x in r.letztes["rangliste"]}
        self.assertEqual(punkte[a], s.ZIEL + 3)
        self.assertEqual(punkte[b], s.ZIEL + 3)
        self.assertEqual(r.zustand_fuer(a)["ansicht"], "ergebnis")

    def test_ball_nur_handys_braucht_zwei(self):
        r, _, _ = self.raum(1)
        with self.assertRaisesRegex(ValueError, "zwei Handys"):
            r.tv_aktion({"art": "start", "spiel": "ball", "stufe": 2})
        r2, _, (a, b) = self.raum(2)
        r2.tv_aktion({"art": "start", "spiel": "ball", "stufe": 2})
        self.assertEqual(r2.spiel.paar, [a, b])
        self.assertEqual(r2.zustand_fuer(a)["steuerung"], "neigen")

    def test_abwehr_wellen(self):
        r, uhr, (a, b) = self.raum(2)
        r.tv_aktion({"art": "start", "spiel": "abwehr", "stufe": 1})
        s = r.spiel
        self.assertEqual(s.wellen, 3)
        for welle in range(1, 4):
            uhr.weiter(s.ZEIGEN_S); r.tick()
            r.tv_aktion({"art": "treffer", "sid": a})
            r.tv_aktion({"art": "welle", "welle": welle + 5})           # falsche Welle zählt nicht
            self.assertEqual(s.phase, "kampf")
            r.tv_aktion({"art": "welle", "welle": welle})
            uhr.weiter(s.AUSWERTEN_S); r.tick()
        self.assertIsNone(r.spiel)
        self.assertIn("Alle 3 Wellen", r.letztes["text"])
        punkte = {x["id"]: x["punkte"] for x in r.letztes["rangliste"]}
        self.assertEqual(punkte[a], 3 + 6)
        self.assertEqual(punkte["tv"], 0)                                # hat nie mitgelenkt

    def test_abwehr_gelandet(self):
        r, uhr, _ = self.raum(1)
        r.tv_aktion({"art": "start", "spiel": "abwehr", "stufe": 2})
        uhr.weiter(r.spiel.ZEIGEN_S); r.tick()
        r.tv_aktion({"art": "gelandet"})
        uhr.weiter(r.spiel.AUSWERTEN_S); r.tick()
        self.assertIn("Welle 1", r.letztes["text"])


class DuellSticker(Ordner):
    def test_sieg_am_fernseher_bringt_sticker(self):
        h = self.hub()
        h.einstellungen_aendern({"handyspiele": {"aktiv": True}})
        h.raum_oeffnen()
        r = h.raum
        sid, _ = r.beitreten("Gast")
        r.tv_aktion({"art": "start", "spiel": "abwehr", "stufe": 1})
        r.spiel.punkte("tv", 5)
        r.beenden()
        h.raum_tv()
        self.assertIn("duell", h.familie.zustand["sticker"])


if __name__ == "__main__":
    unittest.main()
