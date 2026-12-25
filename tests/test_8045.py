"""8.0.45: Film-Cover - bessere Namen, mehrere Suchversuche, Suche und Auswahl von Hand."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import metadaten  # noqa: E402
from test_8025 import JPEG, SCHLUESSEL, Antwort  # noqa: E402

FILM = {"id": 77, "media_type": "movie", "title": "Die Eiskönigin", "original_title": "Frozen", "release_date": "2013-11-28", "overview": "Schnee.", "poster_path": "/e.jpg"}


class TmdbAttrappe:
    """Findet nur englisch und ohne Jahr etwas - so sieht man die Versuche."""
    def __init__(self):
        self.suchen = []

    def __call__(self, anfrage, timeout=0):
        url = anfrage.full_url
        if "image.tmdb.org" in url:
            return Antwort(JPEG)
        q = parse_qs(urlsplit(url).query)
        if "/search/" in url:
            self.suchen.append((urlsplit(url).path.rsplit("/", 1)[1], q["query"][0], (q.get("year") or q.get("first_air_date_year") or [""])[0], q["language"][0]))
            ok = q["language"][0] == "en-US"
            return Antwort(json.dumps({"results": [FILM] if ok else []}).encode())
        if urlsplit(url).path.endswith("/movie/77"):
            return Antwort(json.dumps(dict(FILM, media_type=None)).encode())
        raise OSError(url)


class Namen(unittest.TestCase):
    def test_saubere_namen(self):
        s = metadaten.sauberer_name
        self.assertEqual(s("Frozen.2013.1080p.German.DL.x264.mkv"), "Frozen")
        self.assertEqual(s("Der Grüffelo.mp4"), "Der Grüffelo")
        self.assertEqual(s("Paw_Patrol_S01E02.mp4"), "Paw Patrol")
        self.assertEqual(s("Peppa Wutz - Staffel 3"), "Peppa Wutz")
        self.assertEqual(s("Der kleine Drache Kokosnuss 2 - Auf in den Dschungel (2018).mp4"),
                         "Der kleine Drache Kokosnuss 2 - Auf in den Dschungel")
        self.assertEqual(metadaten.jahr_aus("Frozen.2013.1080p.mkv"), "2013")


class Suche(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8045-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.netz = TmdbAttrappe()
        self.m = metadaten.Metadaten(self.ordner, oeffne=self.netz, schlaf=lambda s: None)

    def test_versuche(self):
        e = self.m.film_holen("Frozen.2013.mkv", "Frozen.2013.mkv", SCHLUESSEL)
        self.assertEqual(e["titel"], "Die Eiskönigin")
        self.assertEqual(self.netz.suchen, [("movie", "Frozen", "2013", "de-DE"), ("movie", "Frozen", "", "de-DE"), ("tv", "Frozen", "2013", "de-DE"),
                                             ("tv", "Frozen", "", "de-DE"), ("movie", "Frozen", "", "en-US")])
        self.assertTrue(self.m.bild_pfad(e["cover"]))

    def test_von_hand(self):
        treffer = self.m.film_suchen("Frozen", SCHLUESSEL)
        self.assertEqual(treffer, [])                     # deutsch: nichts (Attrappe)
        e = self.m.film_waehlen("Frozen.mkv", 77, "movie", SCHLUESSEL)
        self.assertEqual((e["titel"], e["jahr"], e["von_hand"]), ("Die Eiskönigin", "2013", True))
        self.assertEqual(self.m.eintrag("filme", "Frozen.mkv")["art"], "movie")
        for falsch in ((0, "movie"), (5, "person"), (True, "movie")):
            with self.assertRaises(metadaten.MetadatenFehler):
                self.m.film_waehlen("Frozen.mkv", falsch[0], falsch[1], SCHLUESSEL)
        with self.assertRaises(metadaten.MetadatenFehler):
            self.m.film_suchen("  ", SCHLUESSEL)


if __name__ == "__main__":
    unittest.main()
