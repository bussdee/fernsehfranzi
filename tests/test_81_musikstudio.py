"""8.1: Mein Musikstudio - eine Kachel für Bass-Abenteuer, Singen, Takte, Liederbuch und Auftritte; „Meine Musik“ mit
Löschen-Bitten an die Eltern; das Songbuch (früher Song-Archiv der Musik-Akademie) im Bass-Abenteuer; die Musik-Akademie
(spiel-bass) ist entfernt und ihre Spuren werden umgezogen.

Historie: entstanden mit 8.1.
"""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
import wave
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
from fernsehfranzi import auftritte, daten, franzi, hoeren, musikstudio, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

JETZT = datetime(2026, 12, 22, 16)
BILDER = os.path.join(REPO, ".local", "bildschirm")


def wav_bytes(sekunden=0.5, rate=22050):
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(int(sekunden * rate) * 2))
    return puffer.getvalue()


def studio_hub(ordner):
    """Hub mit allem, was in „Meine Musik“ liegen kann, und zwei Songs im Songbuch."""
    hub = neuer_hub(ordner, Uhr(JETZT))
    hub.telegram.melde_eltern = lambda *a, **k: []
    hub.telegram.sende_eltern_ton = lambda *a, **k: None
    ogg = os.path.join(ordner, "band.ogg")
    with open(ogg, "wb") as f:
        f.write(b"OggS" + bytes(500))
    s = hub.band_song_anlegen({"titel": "Entchen", "linie": "k1", "tempo": 200, "start": 0.2, "einsaetze": "0, 1",
                               "text": "Alle meine Entchen\nschwimmen auf dem See"}, ogg)
    hub.liederbuch_speichern({"band": s["id"], "titel": "Alle meine Katzen", "text": "Alle meine Katzen\nschlafen auf dem Sofa"})
    takt = hub.lied_speichern({"name": "Party-Takt", "tempo": 110, "spuren": [{"klang": "ein:trommel", "schritte": "x...x...x...x..."},
                                                                            {"klang": "ein:klatschen", "schritte": "....x.......x..."}]})
    hub.lied_song_speichern({"name": "Mein großes Lied", "folge": [takt["id"], takt["id"]]})
    hub.lied_aufnahme_speichern(wav_bytes(), "Lachen", "😂")
    auftritte.speichern(ordner, b"OggS" + bytes(800), "Entchen", 74, JETZT)
    hub.einstellungen_aendern({"bass": [{"titel": "Seven Nation Army", "tab": "https://tabs.ultimate-guitar.com/tab/1", "video": "https://www.youtube.com/watch?v=0J2QdDbelmY"},
                                        {"titel": "Smoke on the Water", "tab": "https://tabs.ultimate-guitar.com/tab/2"}]})
    return hub, takt


class Kacheln(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, self.takt = studio_hub(self.ordner)

    def kacheln(self):
        return {k["id"]: k for k in self.hub.kacheln()}

    def test_studio_statt_einzelkacheln(self):
        k = self.kacheln()
        self.assertIn("spiel-musikstudio", k)
        self.assertNotIn("spiel-bass", k, "Musik-Akademie ist entfernt")
        self.assertIsNone(self.hub.app("spiel-bass"))
        for teil in ("spiel-bassabenteuer", "spiel-karaoke", "spiel-lieder"):
            self.assertTrue(k[teil].get("im_studio"), teil)
        self.assertFalse(k["spiel-musikstudio"].get("im_studio"))

    def test_studio_aus_dann_einzeln(self):
        self.hub.einstellungen_aendern({"spielzimmer": {"spiel-musikstudio": {"aktiv": False}}})
        k = self.kacheln()
        self.assertNotIn("spiel-musikstudio", k)
        self.assertFalse(any(x.get("im_studio") for x in k.values()), "ohne Studio gibt es die Teile einzeln")

    def test_studio_startseite(self):
        d = self.hub.musikstudio()
        self.assertEqual([t["teil"] for t in d["teile"]], ["bass", "singen", "takte"])
        self.assertTrue(all(t["frei"] for t in d["teile"]))
        self.assertEqual(d["anzahl"], 5)
        self.assertTrue(d["songbuch"])
        self.assertTrue(d["dichten"])

    def test_zeit_zaehlt_je_teil(self):
        ok, _ = self.hub.starte("spiel-musikstudio")
        self.assertTrue(ok)
        ok, _ = self.hub.starte("spiel-karaoke", merken=False)          # im Studio geöffnet (innen)
        self.assertTrue(ok)
        self.assertEqual(self.hub.aktuell, "spiel-karaoke")
        self.hub.ort("spiel-musikstudio")
        self.assertEqual(self.hub.aktuell, "spiel-musikstudio")
        self.assertEqual(self.hub.zuletzt(), ["spiel-musikstudio"], "Teile im Studio stehen nicht unter „Zuletzt“")
        self.assertEqual(self.hub._stat_bereich({"id": "spiel-musikstudio"}), "musik")


class Sprache(unittest.TestCase):
    def test_befehle(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-sp-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, _ = studio_hub(ordner)
        kacheln = hub.kacheln()
        d = lambda t: hoeren.deuten(t, "befehl", kacheln)            # noqa: E731
        self.assertEqual(d("musik studio"), {"aktion": "oeffne", "app": "spiel-musikstudio"})
        self.assertEqual(d("öffne musikstudio"), {"aktion": "oeffne", "app": "spiel-musikstudio"})
        self.assertEqual(d("tonstudio"), {"aktion": "oeffne", "app": "spiel-musikstudio"})
        self.assertEqual(d("bass"), {"aktion": "oeffne", "app": "spiel-bassabenteuer"})
        self.assertEqual(d("ich will bass"), {"aktion": "oeffne", "app": "spiel-bassabenteuer"})
        self.assertEqual(d("karaoke"), {"aktion": "oeffne", "app": "spiel-karaoke"})
        self.assertEqual(d("singen"), {"aktion": "oeffne", "app": "spiel-karaoke"})
        self.assertEqual(d("takte bauen"), {"aktion": "oeffne", "app": "spiel-lieder"})
        saetze = hoeren.grammatik("befehl", kacheln)
        for s in ("musik studio", "bass", "karaoke", "singen", "öffne memory", "öffne musik studio", "öffne mein musikstudio"):
            self.assertIn(s, saetze)
        self.assertLessEqual(len(saetze), hoeren.SAETZE_MAX)


class MeineMusik(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-mm-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, self.takt = studio_hub(self.ordner)
        self.meldungen = []
        self.hub.telegram.melde_eltern = lambda art, text, **k: self.meldungen.append((art, text, k))
        self.abgeschlossen = []
        self.hub.telegram.abschliessen = lambda s, t: self.abgeschlossen.append((s, t)) or 1

    def eintraege(self):
        return self.hub.meine_musik()["eintraege"]

    def test_alles_drin(self):
        arten = sorted(x["art"] for x in self.eintraege())
        self.assertEqual(arten, ["aufnahme", "auftritt", "lied", "song", "takt"])
        lied = next(x for x in self.eintraege() if x["art"] == "lied")
        self.assertEqual(lied["titel"], "Alle meine Katzen")
        self.assertTrue(lied["url"].startswith("/api/band-song-audio"))
        self.assertTrue(lied["marken"])
        song = next(x for x in self.eintraege() if x["art"] == "song")
        self.assertEqual(song["folge"], [self.takt["id"]] * 2)
        takt = next(x for x in self.eintraege() if x["art"] == "takt")
        self.assertEqual(len(takt["spuren"]), 2)

    def test_bitte_und_loeschen(self):
        a = next(x for x in self.eintraege() if x["art"] == "auftritt")
        b = self.hub.meine_musik_bitte({"art": "auftritt", "id": a["id"]})
        self.assertEqual(self.meldungen[0][0], "kreativ")
        self.assertEqual(self.meldungen[0][2]["knoepfe"][0][0][1], "x:%d:j" % b["nr"])
        self.hub.meine_musik_bitte({"art": "auftritt", "id": a["id"]})
        self.assertEqual(len(self.meldungen), 1, "eine Bitte je Stück")
        self.assertTrue(next(x for x in self.eintraege() if x["art"] == "auftritt")["bitte"])
        self.assertEqual(self.hub.meine_musik_eltern()["bitten"][0]["titel"], "Entchen")
        self.hub.meine_musik_entscheiden(b["nr"], True, von={"name": "Mama"})
        self.assertFalse(any(x["art"] == "auftritt" for x in self.eintraege()))
        self.assertEqual(self.abgeschlossen[0][0], "musik-%d" % b["nr"])
        with self.assertRaises(ValueError):
            self.hub.meine_musik_entscheiden(b["nr"], True)              # schon beantwortet

    def test_behalten(self):
        x = next(x for x in self.eintraege() if x["art"] == "aufnahme")
        b = self.hub.meine_musik_bitte({"art": "aufnahme", "id": x["id"]})
        self.hub.meine_musik_entscheiden(b["nr"], False)
        self.assertTrue(any(e["art"] == "aufnahme" and not e["bitte"] for e in self.eintraege()))

    def test_takt_im_lied_bleibt_bis_das_lied_weg_ist(self):
        b = self.hub.meine_musik_bitte({"art": "takt", "id": self.takt["id"]})
        with self.assertRaises(ValueError):
            self.hub.meine_musik_entscheiden(b["nr"], True)
        self.assertEqual(len(self.hub.meine_musik_eltern()["bitten"]), 1, "Bitte bleibt offen")

    def test_telegram_knopf(self):
        x = next(x for x in self.eintraege() if x["art"] == "lied")
        b = self.hub.meine_musik_bitte({"art": "lied", "id": x["id"]})
        antwort = self.hub.telegram.knopf_ausfuehren({"name": "Papa"}, "x:%d:j" % b["nr"])
        self.assertIn("gelöscht", antwort)
        self.assertFalse(any(e["art"] == "lied" for e in self.eintraege()))

    def test_unsinn_abgewiesen(self):
        for d in ({"art": "auftritt", "id": "../x"}, {"art": "datei", "id": "a1"}, {"art": "takt", "id": "l999"}, None):
            with self.assertRaises(ValueError):
                self.hub.meine_musik_bitte(d)

    def test_bitten_zu_geloeschtem_fallen_weg(self):
        x = next(x for x in self.eintraege() if x["art"] == "aufnahme")
        self.hub.meine_musik_bitte({"art": "aufnahme", "id": x["id"]})
        self.hub.lied_aufnahme_loeschen(x["id"])                       # im Tonstudio selbst gelöscht
        self.hub.meine_musik()
        self.assertEqual(musikstudio.bitten(self.ordner), [])


class Songbuch(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-sb-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub, _ = studio_hub(self.ordner)

    def test_songs_und_zurueck(self):
        songs = self.hub.bass_songs()
        self.assertEqual([s["titel"] for s in songs], ["Seven Nation Army", "Smoke on the Water"])
        ok, _ = self.hub.bass_oeffne(1, "tab")
        self.assertTrue(ok)
        self.assertEqual(self.hub.aktuell, "spiel-bassabenteuer", "Songbuch zählt wie das Bass-Abenteuer")
        auftraege = []
        self.hub.auftrag = lambda art, **k: auftraege.append((art, k))
        self.hub.zurueck()
        self.assertEqual(auftraege[-1], ("startseite", {"eltern": False, "anker": "#spiel-musikstudio/songbuch"}))
        import kiosk
        self.assertIn("#spiel-musikstudio/songbuch", kiosk.ANKER_ZURUECK)
        self.assertIn("#spiel-bassabenteuer/songbuch", kiosk.ANKER_ZURUECK)

    def test_videos_nur_wo_youtube_laeuft(self):
        self.hub.leistung = lambda: "pi3"
        self.assertEqual(self.hub.bass_songs()[0]["arten"], ["tab"])
        ok, meldung = self.hub.bass_oeffne(0, "video")
        self.assertFalse(ok)
        self.assertIn("Tabs", meldung)


class Migration(unittest.TestCase):
    def test_musik_akademie_zieht_um(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-mig-")
        self.addCleanup(shutil.rmtree, ordner, True)
        daten.schreibe_json(os.path.join(ordner, "einstellungen.json"), {
            "schema": daten.SCHEMA_VERSION,
            "startseite": {"lieblinge": ["spiel-snake", "spiel-bass", "spiel-musikstudio"], "thema": "huegel"},
            "kachel_reihenfolge": {"musik": ["spiel-bass", "spiel-karaoke"]},
            "spielzimmer": {"spiel-bass": {"aktiv": False}},
            "bass": [{"titel": "Song", "tab": "https://tabs.ultimate-guitar.com/tab/1"}]})
        daten.schreibe_json(os.path.join(ordner, "zuletzt.json"), ["spiel-bass", "spiel-snake"])
        for _ in range(2):                                              # idempotent
            hub = neuer_hub(ordner, Uhr(JETZT))
            st = hub.einstellungen["startseite"]
            self.assertEqual(st["lieblinge"], ["spiel-musikstudio"])                  # Snake ist ebenfalls entfernt (8.1, A2)
            self.assertEqual(hub.einstellungen["kachel_reihenfolge"]["musik"], ["spiel-karaoke"])
            self.assertNotIn("spiel-bass", hub.einstellungen["spielzimmer"])
            self.assertNotIn("spiel-bass", daten.lies_json(os.path.join(ordner, "zuletzt.json"), []))
            self.assertEqual(hub.bass_songs()[0]["titel"], "Song", "Songs des Songbuchs bleiben")

    def test_franzi_zaehler(self):
        z = {"spiele": {"spiel-bass": 3, "spiel-bassabenteuer": 1}, "rekorde": {"spiel-bass": 5}}
        franzi.aufraeumen_migration(z)
        franzi.aufraeumen_migration(z)
        self.assertEqual(z["spiele"], {"spiel-bassabenteuer": 4})
        self.assertEqual(z["rekorde"], {"spiel-bassabenteuer": 5})
        self.assertIn("spielzeug-gitarre", franzi.SPIEL_DURCH["spiel-bassabenteuer"])
        self.assertIn("spielzeug-keyboard", franzi.SPIEL_DURCH["spiel-lieder"])

    def test_code_weg(self):
        for pfad in ("web/js/spiele/bass.js", "web/js/spiele/musik.js"):
            self.assertFalse(os.path.exists(os.path.join(REPO, pfad)), pfad)
        for wurzel, _, dateien in os.walk(os.path.join(REPO, "web", "js")):          # der Server kennt die ID nur noch zum Umziehen
            for name in dateien:
                if name.endswith(".js"):
                    with open(os.path.join(wurzel, name), encoding="utf-8") as f:
                        self.assertNotIn('"spiel-bass"', f.read(), name)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    """Fernbedienung: Studio → Meine Musik → zurück → Songbuch; Bildschirmfotos 1600×900 in .local/bildschirm/."""

    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-81-ui-")
        cls.hub, _ = studio_hub(cls.ordner)
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"), os.path.join(cls.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        os.makedirs(BILDER, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self, anker=""):
        s = self.browser.new_page(viewport={"width": 1600, "height": 900})
        self.addCleanup(s.close)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(URL + "/" + anker)
        s.wait_for_selector(".kachel")
        return s

    def tasten(self, s, *tasten):
        for t in tasten:
            s.keyboard.press(t)
            s.wait_for_timeout(40)

    def gewaehlt(self, s):
        return s.evaluate("() => [...document.querySelectorAll('.tn .gewaehlt')].pop()?.textContent || ''")

    def raum(self, s, nr):
        """Von der Startseite ins Studio und in Raum nr (0 = Üben)."""
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('spiel-musikstudio')")
        s.keyboard.press("Enter")
        s.wait_for_selector(".tn-raum.gewaehlt")
        self.tasten(s, *["ArrowRight"] * nr, "Enter")

    def test_studio_rundgang(self):
        s = self.seite()
        for teil in ("spiel-karaoke", "spiel-bassabenteuer", "spiel-lieder"):
            self.assertEqual(s.locator(".kachel[data-id=%s]" % teil).count(), 0, teil)
        self.raum(s, 0)
        s.wait_for_selector(".tn-plan")
        self.assertEqual(s.locator(".tn-schritt").count(), 4)
        namen = s.locator(".tn-tuerliste .name").all_text_contents()
        self.assertEqual(namen, ["Bass-Abenteuer", "Bass-Bühne", "Jam-Keller", "Stimmgerät", "Metronom", "Tempo-Trainer", "Songbuch", "Fortschritt"])
        s.keyboard.press("Escape")
        s.wait_for_selector(".tn-raum.gewaehlt")
        self.assertIn("Üben", self.gewaehlt(s))
        tueren = {}
        for nr, name in ((1, "Aufnehmen"), (2, "Musik bauen"), (3, "Singen")):
            self.tasten(s, "ArrowRight", "Enter")
            s.wait_for_function("(n) => document.querySelector('.tn h1')?.textContent === n && document.querySelector('.tn-tueren')", arg=name)
            tueren[name] = s.locator(".tn-tueren .name").all_text_contents()
            s.keyboard.press("Escape")
            s.wait_for_selector(".tn-raum.gewaehlt")
        self.assertEqual(tueren, {"Aufnehmen": ["Meine Stimme", "Mein Instrument", "Kurze Geräusche", "Mikro einstellen"], "Musik bauen": ["Takt bauen", "Lied bauen", "Eigener Text", "Klang-Tasten"],
                                  "Singen": ["Karaoke", "Band-Songs", "Eigene Lieder", "Meine Auftritte"]})
        alle = namen + [x for t in tueren.values() for x in t]
        self.assertEqual(len(alle), len(set(alle)), "jede Funktion hat genau einen Platz")
        s.keyboard.press("Escape")                                      # STOP: zur Startseite
        s.wait_for_function("!document.querySelector('.overlay')")
        self.assertEqual(self.fehler, [])

    def test_teil_im_studio_und_zurueck(self):
        s = self.seite()
        self.raum(s, 0)
        s.wait_for_selector(".tn-plan")
        self.tasten(s, "ArrowRight", "ArrowUp", "ArrowUp", "ArrowUp", "ArrowLeft")
        while "Bass-Abenteuer" not in self.gewaehlt(s) or "Missionen" not in self.gewaehlt(s):
            self.tasten(s, "ArrowRight" if "tn-schritt" in s.evaluate("() => document.querySelector('.tn .gewaehlt').className") else "ArrowUp")
        s.keyboard.press("Enter")
        s.wait_for_selector(".ba-start .ba-karten")
        self.assertEqual(self.hub.aktuell, "spiel-bassabenteuer")
        titel = s.locator(".ba-start .ba-k-titel").all_text_contents()
        for doppelt in ("Bass stimmen", "Bass-Bühne", "Songbuch"):
            self.assertNotIn(doppelt, titel, "hat im Studio eine eigene Tür")
        s.keyboard.press("Escape")
        s.wait_for_selector(".tn-plan")
        self.assertIn("Bass-Abenteuer", self.gewaehlt(s), "der Fokus steht wieder, wo er war")
        self.assertEqual(self.hub.aktuell, "spiel-musikstudio")
        self.assertEqual(self.fehler, [])

    def test_meine_musik_anhoeren_und_bitten(self):
        s = self.seite("#spiel-musikstudio/musik")
        s.wait_for_selector(".tn-regal .gewaehlt")
        namen = s.locator(".tn-regal .name").all_text_contents()
        self.assertEqual(namen[0], "Neues Lied")
        while "Mein großes Lied" not in self.gewaehlt(s):
            self.tasten(s, "ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".tn-projekt .tn-stueck")
        self.tasten(s, "ArrowRight", "Enter")                           # anhören
        s.wait_for_selector(".tn-zeile.laeuft")
        self.tasten(s, "Enter")
        s.wait_for_function("!document.querySelector('.tn-zeile.laeuft')")
        self.tasten(s, "ArrowRight", "Enter")                           # Mehr
        s.wait_for_selector(".tn-dialog")
        self.tasten(s, "Enter")
        s.wait_for_function("/löschen\\?/.test(document.querySelector('.tn-dialog h1')?.textContent)")
        self.assertIn("Behalten", self.gewaehlt(s), "sicher ist vorgewählt")
        self.tasten(s, "ArrowLeft", "Enter")
        s.wait_for_function("/angefragt/.test(document.querySelector('.tn-liste')?.textContent)")
        self.assertEqual(len(musikstudio.bitten(self.hub.person_ordner)), 1)
        self.assertEqual(self.fehler, [])

    def test_dichten(self):
        s = self.seite()
        self.raum(s, 2)
        s.wait_for_selector(".tn-tueren")
        self.tasten(s, "ArrowDown", "Enter")
        s.wait_for_selector(".ka-eintrag")
        self.assertEqual(s.locator(".ka-eintrag").count(), 1)
        s.keyboard.press("Enter")
        s.wait_for_selector(".ka-schreiben")
        s.keyboard.press("Escape")                                      # Schreiben abbrechen
        s.wait_for_selector(".ka-eintrag")
        s.keyboard.press("Escape")                                      # zurück ins Studio
        s.wait_for_selector(".tn-tueren")
        self.assertEqual(self.fehler, [])

    def test_deeplink_songbuch(self):
        s = self.seite("#spiel-musikstudio/songbuch")
        s.wait_for_selector(".ba-songbuch")
        s.keyboard.press("Escape")
        s.wait_for_selector(".tn-plan")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
