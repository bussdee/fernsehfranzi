"""9.0.2: Scan mit Unterordnern, umsortierte Filme, genauere Film- und Album-Suche und Film-Pakete für besondere Tage."""
import os
import shutil
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

import test_v9_videothek as vt
import test_v9_videothek_browser as vb
from fernsehfranzi import hoerbuch, medienscan, metadaten, videothek_regeln as regeln, web
from test_medienscan import baum
from test_v9_videothek import A, B, C, D, STD
from test_v9_videothek_browser import PIN, sync_playwright

BILDER = os.environ.get("FF_BILDER")


class Scan(unittest.TestCase):
    def test_umsortierte_dateien_sind_keine_geister(self):
        dateien = ["Disney/Cinderella (1950).mp4", "Disney/Soul (2020).mp4", "Neu/x.mp4"]
        scan = medienscan.filme_scannen(baum(dateien, hoerbuch.VIDEO), ["Cinderella (1950).mp4", "Weg.mp4", "Disney"])
        self.assertEqual({e["pfad"] for e in scan["eintraege"]}, set(dateien[:2]))
        self.assertEqual((scan["weg"], scan["neu"]), (["Cinderella (1950).mp4", "Weg.mp4"], ["Neu"]))
        alt = [{"pfad": p} for p in ("Cinderella (1950).mp4", "Weg.mp4", "Disney/Soul (2020).mp4")]
        self.assertEqual(medienscan.umgezogen(alt, scan["eintraege"]), {"Cinderella (1950).mp4": "Disney/Cinderella (1950).mp4"})

    def test_nicht_eindeutig_zieht_nichts_um(self):
        neu = [{"pfad": "A/Film.mp4"}, {"pfad": "B/Film.mp4"}]
        self.assertEqual(medienscan.umgezogen([{"pfad": "Film.mp4"}], neu), {})
        self.assertEqual(medienscan.umgezogen([{"pfad": "X/Greatest Hits", "kuenstler": "X"}], [{"pfad": "Y/Greatest Hits", "kuenstler": "Y"}]), {})

    def test_server_weg_laesst_alles_stehen(self):
        def liste(pfad):
            raise hoerbuch.HoerbuchFehler("aus")
        scan = medienscan.filme_scannen(liste, ["Disney", "Film.mp4"])
        self.assertEqual((scan["weg"], scan["nicht_lesbar"]), ([], ["Disney"]))
        alt = {"eintraege": [{"pfad": "Disney/A.mp4"}, {"pfad": "Weg/B.mp4"}], "kategorien": [{"pfad": "Disney"}]}
        medienscan.alten_stand_uebernehmen(scan, alt)
        self.assertEqual([e["pfad"] for e in scan["eintraege"]], ["Film.mp4", "Disney/A.mp4"])
        self.assertEqual(scan["kategorien"], [{"pfad": "Disney"}])

    def test_eine_quelle_von_zweien_weg(self):
        def liste(pfad):
            return {"ordner": [{"name": "Kino", "pfad": "Kino"}], "titel": []} if not pfad else {"ordner": [], "titel": [{"name": "A.mp4", "pfad": pfad + "/A.mp4"}]}
        self.assertEqual(medienscan.filme_scannen(liste, ["Kino", "Fort", "@2/Oma"])["weg"], ["Fort"])

    def test_tief_und_viele_ordner(self):
        dateien = ["a/b/c/d/e/f/Film %d.mp4" % n for n in range(3)] + ["Musik/K%04d/Album/1.mp3" % n for n in range(700)]
        self.assertEqual(len(medienscan.filme_scannen(baum(dateien, hoerbuch.VIDEO), ["a"])["eintraege"]), 3)
        scan = medienscan.musik_scannen(baum(dateien, hoerbuch.AUDIO), ["Musik"])
        self.assertEqual((len(scan["eintraege"]), scan["unvollstaendig"]), (700, False))
        with mock.patch.object(medienscan, "ORDNER_MAX", 50):
            self.assertTrue(medienscan.musik_scannen(baum(dateien, hoerbuch.AUDIO), ["Musik"])["unvollstaendig"])

    def test_musik_cds_und_muell(self):
        d = ["Band/Box (1990)/CD1 - Anfang/1.mp3", "Band/Box (1990)/CD2 - Ende/1.mp3", "Band/Album/1.mp3", "Band/album1_dateien/body_data/x.txt", "Leer/nix/x.txt"]
        scan = medienscan.musik_scannen(baum(d, hoerbuch.AUDIO), ["Band", "Leer"])
        self.assertEqual({e["pfad"] for e in scan["eintraege"]}, {"Band/Box (1990)", "Band/Album"})
        self.assertEqual([k["pfad"] for k in scan["kategorien"]], ["Band"])


class Namen(unittest.TestCase):
    def test_filme(self):
        v = metadaten.film_varianten
        self.assertEqual(v("Pixar's.Ratatouille.2007.mp4")[0], "Ratatouille")
        self.assertIn("Aladdin", v("Aladdin.1.1992.mp4"))
        self.assertEqual(v("101.Dalmatiner.1961.mp4")[0], "101 Dalmatiner")
        self.assertIn("7 Zwerge", v("7.Zwerge.mp4"))
        self.assertIn("Der Super Mario Bros. Film", v("Der Super Mario Brothers Film (2023).mp4"))
        self.assertEqual(v("U\u0308berflieger (2017).mp4")[0], "Überflieger")

    def test_alben(self):
        a = metadaten.album_angaben
        for ordner, name, soll in (
                ("Beginner", "1996 -- Absolute Beginner - Flashnizm", ("Beginner", "Flashnizm", "1996")),
                ("Curse", " Sinnflut [99652122] [2006]", ("Curse", "Sinnflut", "2006")),
                ("Fiddlers Green", "Fiddlers_Green-Wall_Of_Folk-(2011)", ("Fiddlers Green", "Wall Of Folk", "2011")),
                ("Disturbed", "05 - Asylum", ("Disturbed", "Asylum", "")),
                ("Gentleman", "Gentleman - Intoxication -- 2005", ("Gentleman", "Intoxication", "2005")),
                ("Various Artists", " Melodic Rock [401812461] [2009]", ("", "Melodic Rock", "2009")),
                ("", "Die Band - Megaparty (Volume 2)_(1995)_(192 kbps)", ("Die Band", "Megaparty Volume 2", "1995")),
                ("Leo", "Leo - Metal Covers (Volume 10) (2016)", ("Leo", "Metal Covers Volume 10", "2016"))):
            self.assertEqual(a(ordner, name), soll)


class FilmSuche(unittest.TestCase):
    TREFFER = {"Momo": [{"id": 1, "title": "Momo", "release_date": "2025-10-02", "vote_count": 900}, {"id": 2, "title": "Momo", "release_date": "1986-07-17", "vote_count": 90}],
               "Soul": [{"id": 3, "title": "Soul Eater", "release_date": "2020-01-01"}, {"id": 4, "title": "Soul", "release_date": "2020-12-25", "vote_count": 10}],
               "Maske": [{"id": 5, "title": "Maske", "release_date": "1985-01-01", "vote_count": 500}, {"id": 6, "title": "Maske", "release_date": "1994-01-01", "vote_count": 900}]}

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-902-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.m = metadaten.Metadaten(self.ordner, schlaf=lambda s: None)

        def json_(adresse, kopf=None):
            if "/search/" in adresse:
                return {"results": next((t for n, t in self.TREFFER.items() if "query=" + n in adresse), []) if "/search/movie" in adresse else []}
            return {"results": [{"iso_3166_1": "DE", "release_dates": [{"certification": ""}, {"certification": "6"}]}]}
        self.m._json = json_

    def holen(self, name):
        return self.m.film_holen(name, name, "0" * 32, "film")

    def test_jahr_und_name_entscheiden(self):
        e = self.holen("Momo (1986).mp4")
        self.assertEqual((e["tmdb"], e["fsk"], e["sicherheit"]), (2, 6, 100))
        self.assertEqual([x["id"] for x in e["alternativen"]], [1])
        self.assertEqual(self.holen("Soul (2020) .mp4")["tmdb"], 4)

    def test_gleicher_name_ohne_jahr_ist_unsicher_und_bleibt(self):
        e = self.holen("Maske.mp4")
        self.assertEqual(e["tmdb"], 6)
        self.assertLess(e["sicherheit"], medienscan.UNSICHER)
        self.m.daten["filme"]["Maske.mp4"]["tmdb"] = 5
        self.assertEqual(self.holen("Maske.mp4")["tmdb"], 5)

    def test_nichts_gefunden_wird_gemerkt_und_raeumt_falsches_weg(self):
        self.m.daten["filme"]["Unbekannt.mp4"] = {"titel": "Falsch", "quelle": "tmdb"}
        self.assertTrue(self.m.offen("filme", "Unbekannt.mp4"))
        self.assertIsNone(self.holen("Unbekannt.mp4"))
        self.assertIsNone(self.m.eintrag("filme", "Unbekannt.mp4"))
        self.assertFalse(self.m.offen("filme", "Unbekannt.mp4"))
        self.assertTrue(self.m.offen("filme", "Unbekannt.mp4", neu=True))
        self.m.daten["filme"]["Hand.mp4"] = {"titel": "Wahl", "quelle": "tmdb", "von_hand": True}
        self.assertFalse(self.m.offen("filme", "Hand.mp4", neu=True))

    def test_umziehen_nimmt_die_wahl_der_eltern_mit(self):
        self.m.daten["filme"].update({"a.mp4": {"titel": "Wahl", "von_hand": True}, "X/a.mp4": {"titel": "geraten"}, "b.mp4": {"titel": "alt"}, "X/b.mp4": {"titel": "neu"}})
        self.m.umziehen("filme", {"a.mp4": "X/a.mp4", "b.mp4": "X/b.mp4"})
        self.assertEqual({p: e["titel"] for p, e in self.m.daten["filme"].items()}, {"X/a.mp4": "Wahl", "X/b.mp4": "neu"})


class Umzug(vt.Basis):
    def test_alles_zieht_mit(self):
        from test_hoerbuch import BAUM
        v = self.v
        v.einstellen({"titel": {A: {"alter": 6, "preis": 33}}})
        v.paket_aendern({"aktion": "ja", "titel": [A, B], "aktiv": True})
        v.leihen(B)
        self.hub.favorit_setzen("archiv-video", A, True)
        self.hub.medienarchiv.stelle_merken("archiv-video", "Kino", A, 600, 5400)
        kino = BAUM["Kino"]
        BAUM["Kino"] = {"Neu": {"Film A.mp4": kino["Film A.mp4"], "Film B.mp4": kino["Film B.mp4"]}, "Film C.mp4": kino["Film C.mp4"], "Film D.mp4": kino["Film D.mp4"]}
        self.weiter(24 * STD)
        v.scannen(warten=True)
        v.aufraeumen(self.uhr())
        a, b = "Kino/Neu/Film A.mp4", "Kino/Neu/Film B.mp4"
        self.assertNotIn(A, v.titel())
        self.assertEqual(set(v.paket_titel()), {a, b})
        self.assertEqual(regeln.preis(v.e(), a), 33)
        self.assertEqual((v.aktive()[0]["pfad"], v.aktive()[0]["teile"][0]["datei"]), (b, b))
        self.assertEqual(self.hub.favoriten("archiv-video"), [a])
        self.assertEqual(v._stelle(a), 600)
        self.assertTrue(v.starten(b)["ok"])


class FilmPakete(vt.Basis):
    def anlegen(self, **mehr):
        tag = self.uhr().date()
        a = dict({"name": "Weihnachtskino", "symbol": "🎄", "titel": [A, B, C], "preis": 50, "tag": 2, "von": tag.isoformat(), "bis": (tag + timedelta(days=2)).isoformat()}, **mehr)
        return self.v.aktion_aendern({"aktion": a})["aktionen"][-1]["id"]

    def test_ein_preis_eine_buchung_drei_filme(self):
        aid = self.anlegen()
        self.assertEqual(self.v.uebersicht()["aktionen"][0]["einzeln"], 60)
        erste = self.v.aktion_leihen(aid, 50)
        self.assertEqual([x["preis"] for x in erste], [17, 17, 16])
        self.v.aktion_leihen(aid, 50)                                         # doppelt gedrückt
        self.assertEqual((self.geld, len(self.v.aktive())), (50, 3))
        self.assertEqual(len([b for b in self.hub.diamanten.buchungen() if b["betrag"] < 0]), 1)
        self.assertEqual(self.v.woche_zahl(self.v.e(), self.uhr()), 0, "zählt nicht zur Woche")
        self.assertEqual(self.v.uebersicht()["aktionen"], [])
        self.v.leihen(D)
        self.assertEqual(self.geld, 30)

    def test_ganz_zurueck_und_nur_vorher(self):
        aid = self.anlegen()
        x = self.v.aktion_leihen(aid)[1]
        self.v.zurueckgeben(x["id"])
        self.assertEqual((self.geld, self.v.aktive()), (100, []))
        self.v.zurueckgeben(x["id"])
        self.assertEqual(self.geld, 100)
        x = self.v.aktion_leihen(aid)                                         # danach geht es wieder
        self.assertEqual(self.geld, 50)
        self.v.starten(x[0]["teile"][0]["datei"])
        with self.assertRaisesRegex(ValueError, "angefangen"):
            self.v.zurueckgeben(x[1]["id"])
        self.assertEqual(self.geld, 50)

    def test_zwei_am_tag_dritter_wartet_und_eigener_leihfilm_extra(self):
        x = self.v.aktion_leihen(self.anlegen())
        for n in (0, 1):
            self.assertTrue(self.v.starten(x[n]["teile"][0]["datei"])["ok"])
        with self.assertRaisesRegex(ValueError, "wartet auf morgen"):
            self.v.starten(x[2]["teile"][0]["datei"])
        self.v.leihen(D)
        self.assertTrue(self.v.starten(D)["ok"])
        self.weiter(24 * STD)
        self.assertTrue(self.v.starten(x[2]["teile"][0]["datei"])["ok"])

    def test_ein_film_verschwindet_anteil_zurueck(self):
        from test_hoerbuch import BAUM
        x = self.v.aktion_leihen(self.anlegen())
        del BAUM["Kino"]["Film A.mp4"]
        with self.assertRaisesRegex(ValueError, "nicht mehr da"):
            self.v.starten(A)
        self.v.aufraeumen(self.uhr())
        self.assertEqual(self.geld, 67)
        self.v.zurueckgeben(x[1]["id"])                                       # der Rest geht noch zurück
        self.assertEqual(self.geld, 100)

    def test_strom_weg_beim_abbuchen(self):
        aid = self.anlegen()
        with mock.patch.object(self.hub.diamanten, "abbuchen", side_effect=OSError("Strom weg")):
            try:
                self.v.aktion_leihen(aid)
            except Exception:   # noqa: BLE001
                pass
        self.neustart()
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, len(self.v.aktive())), (50, 3))

    def test_speicher_voll_kostet_nichts(self):
        aid = self.anlegen()
        with mock.patch.object(self.v, "speichern", side_effect=OSError("voll")), self.assertRaises((ValueError, OSError)):
            self.v.aktion_leihen(aid)
        self.v.aufraeumen(self.uhr())
        self.assertEqual((self.geld, self.v.aktive()), (100, []))

    def test_grenzen(self):
        aid = self.anlegen()
        with self.assertRaisesRegex(ValueError, "Preis hat sich"):
            self.v.aktion_leihen(aid, 40)
        self.v.leihen(A)
        with self.assertRaisesRegex(ValueError, "schon ausgeliehen"):
            self.v.aktion_leihen(aid)
        self.weiter(4 * 24 * STD)
        with self.assertRaisesRegex(ValueError, "gerade nicht"):
            self.v.aktion_leihen(aid)
        self.assertEqual(self.geld, 80)

    def test_eltern_eingaben(self):
        for falsch in ({"titel": [A]}, {"titel": [A, "Serie S"]}, {"name": " "}, {"preis": -1}, {"symbol": "x"}, {"von": "2030-01-05", "bis": "2030-01-01"}, {"von": "2020-01-01", "bis": "2020-01-02"},
                       {"titel": [A, "Gibt/es nicht.mp4"]}):
            with self.assertRaises(ValueError, msg=str(falsch)):
                self.anlegen(**falsch)
        aid = self.anlegen()
        self.v.aktion_aendern({"aktion": dict({k: w for k, w in self.v.aktion(aid).items()}, preis=30)})
        self.assertEqual((len(self.v.d["aktionen"]), self.v.aktion(aid)["preis"]), (1, 30))
        self.v.aktion_leihen(aid)
        with self.assertRaisesRegex(ValueError, "schon ausgeliehen"):
            self.v.aktion_aendern({"aktion": dict(self.v.aktion(aid))})
        self.v.aktion_aendern({"loeschen": aid})
        self.assertEqual((self.v.d["aktionen"], len(self.v.aktive())), ([], 3))
        self.assertEqual(self.anlegen(titel=[C, D]), "a2", "eine Nummer kommt nie zweimal")

    def test_aufteilen(self):
        for p in (0, 1, 50, 99):
            for n in (2, 3, 7):
                self.assertEqual(sum(regeln.aufteilen(p, n)), p)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ImBrowser(vb.VideothekImBrowser):
    locals().update({name: None for name in dir(vb.VideothekImBrowser) if name.startswith("test_")})       # nur die eigenen Tests

    def bild(self, s, name):
        if BILDER:
            s.screenshot(path=os.path.join(BILDER, name + ".png"))

    def test_kind_leiht_ein_paket(self):
        FilmPakete.anlegen(self)
        s = self.videothek()
        self.assertEqual(s.inner_text(".vt-reihe h2 >> nth=0"), "🎄 Weihnachtskino")
        self.text(s, "3 Filme zusammen für 50 Diamanten")
        s.wait_for_timeout(500)
        self.bild(s, "paket-start")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-paket-filme .vt-karte")
        self.bild(s, "paket-seite")
        s.keyboard.press("ArrowDown")
        s.keyboard.press("Enter")                                             # ein Film daraus: Seite mit Weg zurück zum Paket
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Paket ansehen')")
        s.keyboard.press("Escape")
        s.wait_for_selector(".vt-paket-filme .vt-karte.gewaehlt")
        s.keyboard.press("ArrowUp")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-dialog:has-text('zusammen 50 Diamanten')")
        s.wait_for_timeout(400)
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-dialog:has-text('Viel Spaß')")
        self.assertEqual((self.geld, len(self.v.aktive())), (50, 3))
        s.wait_for_timeout(600)
        s.keyboard.press("Enter")
        self.assertEqual(s.inner_text(".vt-reihe h2 >> nth=0"), "Weiterschauen")
        self.bild(s, "paket-danach")
        s.keyboard.press("Enter")
        s.wait_for_selector(".vt-detail .b-knopf:has-text('Paket zurückgeben')")
        self.assertEqual(self.fehler, [])

    def test_eltern_legen_ein_paket_an_und_sehen_alle_filme(self):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        kat = self.hub.metadaten.daten["katalog"]["filme"]
        kat["eintraege"] += [{"pfad": "Kino/Viele/Titel %03d.mp4" % n, "name": "Titel %03d.mp4" % n, "typ": "film", "gruppe": "Kino/Viele"} for n in range(90)]
        kat["kategorien"].append({"pfad": "Kino/Viele", "name": "Viele", "eltern": "Kino"})
        self.v._index = (None, {})
        s = self.seite(web.LanHandler, 390, 844)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        s.evaluate("() => { location.hash = '#medien/videothek/pakete'; }")
        s.click("text=＋ Neues Film-Paket")
        s.fill("[aria-label='Name des Pakets']", "Geburtstag")
        karte = s.locator(".eh-karte:has-text('Neues Film-Paket')")
        karte.locator("summary:has-text('Viele')").click()
        karte.locator(".eh-zeile:has-text('Titel 089')").wait_for()
        self.assertEqual(karte.locator(".eh-zeile:has-text('Titel 0')").count(), 90, "kein Ende nach 60 Titeln")
        karte.locator("summary:has-text('Kino')").click()
        for n in ("Film A", "Film C"):
            karte.locator(".eh-zeile:has-text('%s')" % n).locator("input").click()
        self.assertIn("40", karte.inner_text())
        karte.get_by_label("Preis für alle zusammen").fill("25")
        if BILDER:
            karte.screenshot(path=os.path.join(BILDER, "eltern-entwurf.png"))
        karte.locator("text=Speichern").click()
        s.wait_for_selector(".eh-eintrag:has-text('gibt es gerade') b:has-text('Geburtstag')")
        self.assertEqual(([a["titel"] for a in self.v.d["aktionen"]], self.v.d["aktionen"][0]["preis"]), ([[A, C]], 25))
        self.assertLessEqual(s.evaluate("() => document.documentElement.scrollWidth"), 390)
        if BILDER:
            s.locator(".eh-karte:has-text('Film-Pakete für')").screenshot(path=os.path.join(BILDER, "eltern-pakete.png"))
            s.locator(".eh-karte:has-text('Einzelne Filme')").screenshot(path=os.path.join(BILDER, "eltern-titel.png"))
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
