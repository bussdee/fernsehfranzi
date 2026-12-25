"""Medien-Scanner: Kategorie-Ordner werden nicht mehr als Film/Serie gesucht, sondern jeder Film darin einzeln.
Dazu Treffer-Sicherheit, eigenes Cover, „ohne Cover“, Kategorie-Namen und die Liste für die Eltern."""
import json
import urllib.parse
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import hoerbuch, medienscan, metadaten  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

JETZT = datetime(2026, 12, 21, 15, 0)

# Wie Eltern Ordner anlegen (nachgestellt): Kategorien, Film-Ordner, lose Filme, Serien mit Staffeln/Folgen
FILME = [
    "Disney/König der Löwen (1994)/König.der.Löwen.1994.1080p.mkv",
    "Disney/König der Löwen (1994)/Extras/Making of.mp4",
    "Disney/Die Eiskönigin (2013).mp4",
    "Disney/Pixar/Findet Nemo (2003)/film.mp4",
    "Disney/Pixar/Oben (2009)/Oben.mp4",
    "Disney/Pixar/Oben (2009)/Oben-sample.mp4",
    "Weihnachten/Kevin allein zu Haus.mp4",
    "Weihnachten/Der Grinch (2018).mp4",
    "Bluey/Staffel 1/Bluey S01E01.mp4",
    "Bluey/Staffel 2/Bluey S02E01.mp4",
    "Peppa Wutz/Peppa Wutz - Folge 1.mp4",
    "Peppa Wutz/Peppa Wutz - Folge 2.mp4",
    "Peppa Wutz/Peppa Wutz - Folge 3.mp4",
    "Ronja Räubertochter (1984)/Ronja.mp4",
    "Paddington.mp4",
]
MUSIK = [
    "Rolf Zuckowski/Weihnachtsbäckerei/01 Lied.mp3",
    "Rolf Zuckowski/Weihnachtsbäckerei/cover.jpg",
    "Kinderlieder/Simone Sommerland/Die 30 besten Kinderlieder/CD1/01.mp3",
    "Kinderlieder/Simone Sommerland/Die 30 besten Kinderlieder/CD2/01.mp3",
    "Kinderlieder/Lose Lieder/a.mp3",
    "Bibi Blocksberg/01.mp3",
]


def baum(dateien, endungen):
    """liste(pfad) wie hoerbuch.liste aus einer Liste von Dateipfaden."""
    def liste(pfad):
        pfad = pfad.strip("/")
        ordner, titel, gesehen = [], [], set()
        for d in dateien:
            if pfad and not d.startswith(pfad + "/"):
                continue
            rest = d[len(pfad) + 1:] if pfad else d
            kopf, _, unten = rest.partition("/")
            weg = "/".join(t for t in (pfad, kopf) if t)
            if unten and weg not in gesehen:
                gesehen.add(weg)
                ordner.append({"name": kopf, "pfad": weg})
            elif not unten and kopf.lower().endswith(endungen):
                titel.append({"name": kopf, "pfad": weg})
        if pfad and not ordner and not titel and not any(d.startswith(pfad + "/") for d in dateien):
            raise hoerbuch.HoerbuchFehler("gibt es nicht")
        return {"ordner": sorted(ordner, key=lambda e: e["name"]), "titel": sorted(titel, key=lambda e: e["name"]), "cover": None}
    return liste


def oberste(dateien):
    return sorted({d.split("/")[0] for d in dateien})


class FilmeScannen(unittest.TestCase):
    def setUp(self):
        self.scan = medienscan.filme_scannen(baum(FILME, hoerbuch.VIDEO), oberste(FILME))
        self.typ = {e["pfad"]: e["typ"] for e in self.scan["eintraege"]}

    def test_kategorie_ordner_wird_nicht_gesucht(self):
        """Der Fehler: „Disney“ (mit Unterordnern) wurde als Serie „Disney“ gesucht."""
        self.assertNotIn("Disney", self.typ)
        self.assertNotIn("Disney/Pixar", self.typ)
        self.assertNotIn("Weihnachten", self.typ)
        self.assertEqual({k["pfad"] for k in self.scan["kategorien"]}, {"Disney", "Disney/Pixar", "Weihnachten"})

    def test_filme_einzeln(self):
        self.assertEqual(self.typ["Disney/König der Löwen (1994)"], "film")        # Film-Ordner (Extras zählen nicht)
        self.assertEqual(self.typ["Disney/Die Eiskönigin (2013).mp4"], "film")
        self.assertEqual(self.typ["Disney/Pixar/Findet Nemo (2003)"], "film")
        self.assertEqual(self.typ["Disney/Pixar/Oben (2009)"], "film")             # Sample zählt nicht
        self.assertEqual(self.typ["Weihnachten/Kevin allein zu Haus.mp4"], "film")
        self.assertEqual(self.typ["Ronja Räubertochter (1984)"], "film")
        self.assertEqual(self.typ["Paddington.mp4"], "film")
        suche = {e["pfad"]: e["suche"] for e in self.scan["eintraege"]}
        self.assertEqual(suche["Disney/König der Löwen (1994)"], "König der Löwen")
        self.assertEqual(suche["Disney/Pixar/Findet Nemo (2003)"], "Findet Nemo")   # Ordnername, nicht „film“
        gruppe = {e["pfad"]: e["gruppe"] for e in self.scan["eintraege"]}
        self.assertEqual(gruppe["Disney/Pixar/Oben (2009)"], "Disney/Pixar")
        self.assertEqual(gruppe["Paddington.mp4"], "")

    def test_serien_als_ganzes(self):
        self.assertEqual(self.typ["Bluey"], "serie")
        self.assertEqual(self.typ["Peppa Wutz"], "serie")
        self.assertFalse(any(p.startswith("Bluey/") or p.startswith("Peppa Wutz/") for p in self.typ))

    def test_nur_freigegebene(self):
        scan = medienscan.filme_scannen(baum(FILME, hoerbuch.VIDEO), ["Weihnachten"])
        self.assertEqual(len(scan["eintraege"]), 2)

    def test_unerreichbar_und_grenze(self):
        scan = medienscan.filme_scannen(baum(FILME, hoerbuch.VIDEO), ["Gibtsnicht"])
        self.assertEqual((scan["eintraege"], scan["weg"]), ([], ["Gibtsnicht"]))           # umbenannt oder gelöscht: kein Geist im Katalog
        with mock.patch.object(medienscan, "ORDNER_MAX", 2):
            scan = medienscan.filme_scannen(baum(FILME, hoerbuch.VIDEO), oberste(FILME))
        self.assertEqual(scan["gelesen"], 2)


class MusikScannen(unittest.TestCase):
    def test_alben_kuenstler_kategorien(self):
        scan = medienscan.musik_scannen(baum(MUSIK, hoerbuch.AUDIO), oberste(MUSIK))
        alben = {e["pfad"]: e for e in scan["eintraege"]}
        self.assertEqual(alben["Rolf Zuckowski/Weihnachtsbäckerei"]["kuenstler"], "Rolf Zuckowski")
        self.assertEqual(alben["Kinderlieder/Simone Sommerland/Die 30 besten Kinderlieder"]["kuenstler"], "Simone Sommerland")
        self.assertNotIn("Kinderlieder/Simone Sommerland/Die 30 besten Kinderlieder/CD1", alben)   # CDs gehören zum Album
        self.assertEqual(alben["Bibi Blocksberg"]["kuenstler"], "")
        self.assertIn("Kinderlieder", {k["pfad"] for k in scan["kategorien"]})


class Sicherheit(unittest.TestCase):
    def test_werte(self):
        s = medienscan.sicherheit
        self.assertGreaterEqual(s("König der Löwen", "Der König der Löwen", "1994", "1994"), 95)
        self.assertLess(s("Disney", "Disney Junior Mickey Mouse Clubhouse"), medienscan.UNSICHER)
        self.assertLess(s("Film", "Ein ganz anderer Titel", "2001", "1950"), medienscan.UNSICHER)
        self.assertGreaterEqual(s("Findet Nemo", "Nemo", weitere_titel=("Finding Nemo", "Findet Nemo")), 95)
        self.assertLess(s("Paddington", "Paddington 2"), medienscan.UNSICHER)            # Fortsetzung statt Film
        self.assertLess(s("König der Löwen", "Der König der Löwen 2"), medienscan.UNSICHER)


class Antwort:
    def __init__(self, daten):
        self.roh = daten if isinstance(daten, bytes) else json.dumps(daten).encode()

    def read(self, n=-1):
        return self.roh

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


class HubBasis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-medien-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(JETZT))
        self.hub.einstellungen_aendern({"archiv": {"video": {"ordner": "http://nas:8080/share/abcd1234",
                                                             "freigaben": {o: {} for o in oberste(FILME)}}},
                                        "metadaten": {"tmdb": "0" * 32}})

    def tmdb(self, anfrage, timeout=0):
        url = anfrage.full_url
        if "image.tmdb.org" in url:
            return Antwort(JPEG)
        if "/search/movie" in url or "/search/tv" in url or "/search/multi" in url:
            q = urllib.parse.unquote_plus(url.split("query=")[1].split("&")[0])
            return Antwort({"results": [{"id": 1, "media_type": "movie", "title": q,
                                         "poster_path": "/p.jpg"},
                                        {"id": 2, "media_type": "movie", "title": q + " und noch viel mehr", "poster_path": None}]})
        if "/release_dates" in url or "/content_ratings" in url:
            return Antwort({"results": [{"iso_3166_1": "US", "rating": "PG-13"}, {"iso_3166_1": "DE", "rating": "6", "release_dates": [{"certification": "6"}]}]})
        return Antwort({"id": 7, "title": "Von Hand", "release_date": "1994-06-01", "overview": "x", "poster_path": "/q.jpg"})

    def scannen(self):
        self.hub.metadaten.oeffne = self.tmdb
        self.hub.metadaten.daten["filme"]["Disney"] = {"titel": "Falsche Serie Disney", "quelle": "tmdb"}
        with mock.patch.object(hoerbuch, "liste", side_effect=lambda u, p, endungen=None: baum(FILME, endungen)(p)), \
             mock.patch("threading.Thread", side_effect=lambda target, **k: mock.Mock(start=target)):
            self.hub.metadaten_holen("video")
        return self.hub.medienarchiv.medien_liste("video")



class HubMedien(HubBasis):
    def test_holen_und_eltern_liste(self):
        liste = self.scannen()
        self.assertFalse(self.hub._meta_stand["laeuft"])
        pfade = {e["pfad"]: e for e in liste["eintraege"]}
        self.assertNotIn("Disney", pfade)
        self.assertIsNone(self.hub.metadaten.eintrag("filme", "Disney"), "falscher Kategorie-Eintrag entfernt")
        e = pfade["Disney/König der Löwen (1994)"]
        self.assertTrue(e["cover"] and e["gefunden"])
        self.assertEqual(e["gruppe"], "Disney")
        self.assertIsInstance(e["sicherheit"], int)
        self.assertEqual(e["alternativen"][0]["titel"], "König der Löwen und noch viel mehr")
        kats = {k["pfad"]: k for k in liste["kategorien"]}
        self.assertEqual(kats["Disney"]["anzahl"], 2)
        self.assertEqual(kats["Disney/Pixar"]["anzahl"], 2)
        tv = self.hub.medienarchiv.katalog_fuer_tv("video")
        self.assertEqual(tv["typen"]["Disney"], "kategorie")
        self.assertEqual(tv["typen"]["Bluey"], "serie")

    def test_cover_hochladen_ohne_cover_und_wahl(self):
        self.scannen()
        m = self.hub.medienarchiv
        pfad = "Disney/Pixar/Oben (2009)"
        m.medien_cover("video", pfad, JPEG + b"eigen")
        e = self.hub.metadaten.eintrag("filme", pfad)
        self.assertTrue(e["cover_eigen"])
        with open(m.medien_bild("video", pfad), "rb") as f:
            self.assertTrue(f.read().endswith(b"eigen"))
        with self.assertRaises(ValueError):
            m.medien_cover("video", pfad, b"GIF89a")
        with self.assertRaises(ValueError):
            m.medien_cover("video", "Nicht freigegeben/x", JPEG)
        # „Alles neu holen“ behält das eigene Cover
        self.hub.metadaten.oeffne = self.tmdb
        self.hub.metadaten.film_holen(pfad, "Oben (2009)", "0" * 32)
        self.assertTrue(self.hub.metadaten.eintrag("filme", pfad)["cover_eigen"])
        # ohne Cover: kein Bild, auch keins aus dem Ordner
        m.medien_ohne_cover("video", pfad, True)
        self.assertIsNone(m.medien_bild("video", pfad))
        self.assertTrue(m.ohne_cover_gewuenscht("archiv-video", pfad))
        # einen Treffer von Hand wählen: dessen Cover kommt
        m.medien_waehlen("video", pfad, 7, "movie")
        e = self.hub.metadaten.eintrag("filme", pfad)
        self.assertEqual((e["titel"], e["sicherheit"], e.get("kein_cover")), ("Von Hand", 100, None))
        self.assertTrue(e["cover"])

    def test_kategorie_name_symbol(self):
        self.scannen()
        m = self.hub.medienarchiv
        m.medien_kategorie("video", "Disney", "Prinzessinnen", "👑")
        self.assertEqual(m.katalog_fuer_tv("video")["kategorien"]["Disney"], {"name": "Prinzessinnen", "symbol": "👑"})
        with self.assertRaises(ValueError):
            m.medien_kategorie("video", "Disney", "x", "abc")
        with open(os.path.join(REPO, "web", "js", "eltern-medien.js"), encoding="utf-8") as f:
            js = f.read()
        liste = js.split("const SYMBOLE = [", 1)[1].split("]", 1)[0]
        self.assertEqual(tuple(x.strip(' "') for x in liste.split(",") if x.strip(' "')), m.KATEGORIE_SYMBOLE)
        m.medien_kategorie("video", "Disney", "", "")
        self.assertEqual(m.katalog_fuer_tv("video")["kategorien"]["Disney"]["name"], "Disney")


class Http(HubBasis):
    """Die neuen Routen am Heimnetz-Server (Eltern) und am Fernseher."""
    def server(self, klasse):
        import threading
        from fernsehfranzi import web
        srv = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return "http://127.0.0.1:%d" % srv.server_address[1]

    def test_routen(self):
        import base64
        import urllib.error
        import urllib.request
        from fernsehfranzi import web
        self.scannen()
        lan, tv = self.server(web.LanHandler), self.server(web.KioskHandler)
        kopf = {"X-FF-Eltern": self.hub.sitzung_neu(), "Content-Type": "application/json"}

        def los(url, daten=None, k=kopf):
            anfrage = urllib.request.Request(url, data=json.dumps(daten).encode() if daten is not None else None, headers=k)
            return urllib.request.urlopen(anfrage)
        with self.assertRaises(urllib.error.HTTPError):
            los(lan + "/api/eltern/medien?art=video", k={})
        liste = json.load(los(lan + "/api/eltern/medien?art=video"))
        self.assertIn("Disney/Pixar/Oben (2009)", [e["pfad"] for e in liste["eintraege"]])
        pfad = "Disney/Pixar/Oben (2009)"
        q = "art=video&pfad=" + urllib.parse.quote(pfad)
        self.assertEqual(los(lan + "/api/eltern/medien-bild?" + q).read(), JPEG)
        bild = "data:image/jpeg;base64," + base64.b64encode(JPEG + b"neu").decode()
        self.assertTrue(json.load(los(lan + "/api/eltern/medien-cover", {"art": "video", "pfad": pfad, "bild": bild}))["cover"])
        self.assertTrue(los(lan + "/api/eltern/medien-bild?" + q).read().endswith(b"neu"))
        self.assertTrue(json.load(los(lan + "/api/eltern/medien-kategorie", {"art": "video", "pfad": "Disney", "anzeige": "Disney", "symbol": "🏰"}))["ok"])
        los(lan + "/api/eltern/medien-ohne-cover", {"art": "video", "pfad": pfad, "an": True})
        k = json.load(urllib.request.urlopen(tv + "/api/katalog?art=video"))
        self.assertEqual(k["kategorien"]["Disney"]["symbol"], "🏰")
        with self.assertRaises(urllib.error.HTTPError) as f:
            urllib.request.urlopen(tv + "/api/hoerbuch/cover?app=archiv-video&pfad=" + urllib.parse.quote(pfad))
        self.assertEqual(f.exception.code, 404)


class MusikVonHand(unittest.TestCase):
    def test_suche_und_ohne_kuenstler(self):
        ordner = tempfile.mkdtemp(prefix="ff-medien-")
        self.addCleanup(shutil.rmtree, ordner, True)
        anfragen = []

        def mb(anfrage, timeout=0):
            url = anfrage.full_url
            anfragen.append(url)
            if "coverartarchive" in url:
                return Antwort(JPEG)
            if "/release/?" in url:
                if "artist" in url.split("query=")[1]:
                    return Antwort({"releases": []})
                return Antwort({"releases": [{"id": "11111111-2222-3333-4444-555555555555", "score": 95, "title": "Album X",
                                              "artist-credit": [{"name": "Band"}]}]})
            return Antwort({"id": "11111111-2222-3333-4444-555555555555", "title": "Album X", "date": "2001",
                            "artist-credit": [{"name": "Band"}], "media": [{"tracks": [{"title": "Eins"}]}]})
        m = metadaten.Metadaten(ordner, oeffne=mb, schlaf=lambda s: None)
        self.assertIsNone(m.musik_holen("Kinderlieder/Album X", "Kinderlieder", "Album X"))
        e = m.musik_holen("Kinderlieder/Album X", "Kinderlieder", "Album X", True)
        self.assertEqual((e["titel"], e["kuenstler"]), ("Album X", "Band"))
        self.assertLessEqual(e["sicherheit"], 60)                                  # ohne Künstler: eher unsicher
        self.assertTrue(m.bild_pfad(e["cover"]))
        self.assertEqual(m.musik_suchen("Band – Album X"), [])                    # Attrappe: mit Künstler nichts
        t = m.musik_suchen("Album X")
        self.assertEqual(t[0]["titel"], "Album X")
        self.assertIn("coverartarchive", t[0]["poster"])
        e = m.musik_waehlen("Kinderlieder/Album X", "11111111-2222-3333-4444-555555555555")
        self.assertTrue(e["von_hand"])
        with self.assertRaises(metadaten.MetadatenFehler):
            m.musik_waehlen("x", "kein-mbid")


if __name__ == "__main__":
    unittest.main()
