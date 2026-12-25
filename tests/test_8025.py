"""8.0.25: Cover, Beschreibungen, Titellisten per Knopf - MusicBrainz/Cover Art Archive und TMDB (Attrappen, kein Netz)."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
from fernsehfranzi import metadaten  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
SCHLUESSEL = "0123456789abcdef0123456789abcdef"


class Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Netz:
    def __init__(self):
        self.anfragen = []

    def __call__(self, anfrage, timeout=0):
        url = anfrage.full_url
        self.anfragen.append((url, anfrage.get_header("User-agent")))
        teile = urlsplit(url)
        q = parse_qs(teile.query)
        if "musicbrainz.org/ws/2/release/?" in url or (teile.path == "/ws/2/release/" and "query" in q):
            return Antwort(json.dumps({"releases": [{"id": "abc", "score": 100, "title": "Bunte Welt", "date": "2004-05-01",
                                                     "artist-credit": [{"name": "Die Band"}]}]}).encode())
        if teile.path == "/ws/2/release/abc":
            return Antwort(json.dumps({"media": [{"tracks": [{"title": "Eins"}, {"title": "Zwei"}]}]}).encode())
        if "coverartarchive.org" in url or "image.tmdb.org" in url:
            return Antwort(JPEG)
        if "api.themoviedb.org" in url:
            if "/search/" not in teile.path:
                raise OSError("kein FSK")                    # darf den Treffer nicht kosten
            self.tmdb_q = q
            return Antwort(json.dumps({"results": [{"id": 5, "media_type": "movie", "title": "Der kleine Drache", "release_date": "2014-10-02",
                                                    "overview": "Ein Drache lernt fliegen.", "poster_path": "/p.jpg"}]}).encode())
        raise OSError("unbekannt " + url)


class Metadaten(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-meta-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.netz = Netz()
        self.m = metadaten.Metadaten(self.ordner, oeffne=self.netz, schlaf=lambda s: None)

    def test_musik(self):
        e = self.m.musik_holen("Die Band/01 - Bunte Welt (2004)", "Die Band", "01 - Bunte Welt (2004)")
        self.assertEqual((e["titel"], e["jahr"], e["titelliste"]), ("Bunte Welt", "2004", ["Eins", "Zwei"]))
        self.assertTrue(self.m.bild_pfad(e["cover"]))
        suche = parse_qs(urlsplit(self.netz.anfragen[0][0]).query)["query"][0]
        self.assertIn('release:"Bunte Welt"', suche, "Nummer und Jahr aus dem Ordnernamen entfernt")
        self.assertNotIn("bussdee", self.netz.anfragen[0][1].lower())
        self.assertEqual(metadaten.Metadaten(self.ordner).eintrag("musik", "Die Band/01 - Bunte Welt (2004)")["titel"], "Bunte Welt")

    def test_film_braucht_schluessel(self):
        with self.assertRaises(metadaten.MetadatenFehler):
            self.m.film_holen("Drache", "Drache", "")
        e = self.m.film_holen("Der kleine Drache (2014)", "Der kleine Drache (2014)", SCHLUESSEL)
        self.assertEqual((e["titel"], e["jahr"]), ("Der kleine Drache", "2014"))
        self.assertIn("fliegen", e["beschreibung"])
        self.assertEqual(self.netz.tmdb_q["year"], ["2014"])
        self.assertEqual(self.netz.tmdb_q["language"], ["de-DE"])
        self.m.loeschen("filme", "Der kleine Drache (2014)")
        self.assertIsNone(self.m.eintrag("filme", "Der kleine Drache (2014)"))

    def test_bildnamen_sicher(self):
        self.assertIsNone(self.m.bild_pfad("../metadaten.json"))
        self.assertEqual(metadaten.sauberer_name("03_Mein_Album [mp3]"), "Mein Album")


if __name__ == "__main__":
    unittest.main()
