"""9.0.11: Lärm-Wache ohne Browser, Franzis Bitte um Nachtruhe, Nachricht an die Eltern - und lesbare Namen für Folgen."""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fernsehfranzi import archiv, folgennamen, metadaten, nachtmikro, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


def ton(laut, hz=300, stuecke=1):
    n = nachtmikro.STUECK * stuecke
    return struct.pack("<%dh" % n, *(int(laut * 32767 * math.sin(2 * math.pi * hz * i / nachtmikro.RATE)) for i in range(n)))


class Basis(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-9011-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 20, 2, 0)))
        self.hub.einstellungen_aendern({"franzi": {"aktiv": True, "laerm": True, "laerm_stufe": "hoch"}})
        self.hub.franzi_stand(besuch=True)
        self.cec, self.auftraege, self.post = [], [], []
        self.hub.cec_befehl = self.cec.append
        self.hub.auftrag = lambda art, **w: self.auftraege.append((art, w.get("anker")))
        self.hub.telegram.melde_eltern = lambda art, text, **w: self.post.append((art, text))

    def laute_minuten(self, n=5, anteil=.6):
        for _ in range(n):
            self.hub.franzi_laerm_melden(.2, anteil)
            self.hub.uhr.jetzt += timedelta(minutes=1)


class Mikro(Basis):
    def lauf(self, daten, befehl=None):
        pfad = os.path.join(self.ordner, "ton.raw")
        with open(pfad, "wb") as f:
            f.write(daten)
        return nachtmikro.Nachtmikro(self.hub, starten=lambda: subprocess.Popen(befehl or ["cat", pfad], stdout=subprocess.PIPE))

    def test_lautheit_wie_im_browser(self):
        self.assertAlmostEqual(nachtmikro.lautheit(ton(.1)), 4 * .1 / math.sqrt(2), delta=.02)
        self.assertLess(nachtmikro.lautheit(ton(.1, hz=20)), .1, "Brummen zählt kaum")
        self.assertEqual(nachtmikro.lautheit(bytes(6400)), 0)
        m = {"grund": .0055, "sprechen": .5359}
        self.assertLess(nachtmikro.schwelle(m, "hoch"), nachtmikro.schwelle(m, "mittel"))
        self.assertLess(nachtmikro.schwelle(m, "mittel"), nachtmikro.schwelle(m, "niedrig"))

    def test_misst_minute_fuer_minute(self):
        gemeldet = []
        self.hub.franzi_laerm_melden = lambda *a: gemeldet.append(a)
        n = self.lauf(ton(.001, stuecke=150) + ton(.2, stuecke=450))
        self.assertFalse(n.messen(), "Strom zu Ende: später neu öffnen")
        self.assertEqual(len(gemeldet), 2)
        self.assertAlmostEqual(gemeldet[0][1], .5, delta=.01)
        self.assertEqual(gemeldet[1][1], 1)
        self.assertFalse(n.misst)

    def test_ohne_signal_und_ohne_mikro(self):
        gemeldet = []
        self.hub.franzi_laerm_melden = lambda *a: gemeldet.append(a)
        self.assertFalse(self.lauf(bytes(nachtmikro.STUECK * 2 * 300)).messen())
        self.assertEqual(gemeldet, [(None, None, True)])
        self.assertFalse(nachtmikro.Nachtmikro(self.hub, starten=lambda: None).messen())

    def test_haengendes_mikro_blockiert_nicht(self):
        alt, nachtmikro.WARTEN_S = nachtmikro.WARTEN_S, .2
        self.addCleanup(setattr, nachtmikro, "WARTEN_S", alt)
        self.assertFalse(self.lauf(b"", ["sleep", "30"]).messen())


class Bitte(Basis):
    def test_franzi_bittet_und_fernseher_geht_wieder_aus(self):
        self.hub.schlafen = True
        self.laute_minuten()
        self.assertEqual((self.cec, self.auftraege, self.hub.schlafen), (["an"], [], True), "9.2: erst der Fernseher, das Bild bleibt dunkel")
        self.hub.franzi_welt.nachtbitte_takt()
        self.assertEqual(self.auftraege, [])
        self.hub.franzi_welt.tv_gemeldet(True)
        self.hub.franzi_welt.tv_gemeldet(True)
        self.assertEqual((self.cec, self.auftraege, self.hub.schlafen), (["an"], [("anker", "#nachtbitte")], False), "dann Franzi, einmal")
        self.assertEqual(self.post, [], "Telegram ist ab Werk aus")
        self.hub.franzi_welt.nachtbitte_ende()
        self.assertEqual((self.cec[-1], self.hub.schlafen), ("standby", True))
        self.hub.franzi_welt.nachtbitte_ende()
        self.assertEqual(len(self.cec), 2, "nur einmal")

    def test_fernseher_antwortet_nicht(self):
        self.laute_minuten()
        self.hub.franzi_welt._bitte["wartet"] = self.hub.monoton() - 1
        self.hub.franzi_welt.nachtbitte_takt()
        self.assertEqual(self.auftraege, [("anker", "#nachtbitte")], "nach der Wartezeit kommt sie trotzdem")

    def test_inzwischen_laeuft_etwas(self):
        self.laute_minuten()
        self.hub.hoerbuch_laeuft = lambda: True
        self.hub.franzi_welt.tv_gemeldet(True)
        self.assertEqual((self.auftraege, self.hub.franzi_welt._bitte), ([], None))

    def test_seite_meldet_sich_nicht(self):
        self.laute_minuten()
        self.hub.franzi_welt.tv_gemeldet(True)
        self.hub.franzi_welt._bitte["bis"] = self.hub.monoton() - 1
        self.hub.franzi_welt.nachtbitte_takt()
        self.assertEqual(self.cec, ["an", "standby"])

    def test_taste_laesst_ihn_an(self):
        self.laute_minuten()
        self.hub.franzi_welt.tv_gemeldet(True)
        self.hub.franzi_welt.nachtbitte_ende(wach=True)
        self.assertEqual(self.cec, ["an"])

    def test_hoechstens_dreimal_und_nachricht(self):
        self.hub.einstellungen_aendern({"franzi": dict(self.hub.franzi(), laerm_telegram=True)})
        for _ in range(5):
            self.laute_minuten()
            self.hub.franzi_welt.tv_gemeldet(True)
            self.hub.franzi_welt.nachtbitte_ende()
            self.hub.uhr.jetzt += timedelta(minutes=15)
        self.assertEqual(self.cec.count("an"), 3)
        self.assertEqual(len(self.post), 5)
        self.assertIn("02:04 Uhr", self.post[0][1])
        self.assertIn("Franzi bittet", self.post[0][1])
        self.assertIn("zum 5. Mal", self.post[4][1])
        self.assertNotIn("Franzi bittet", self.post[4][1])

    def test_laufendes_hoerbuch_zaehlt_nicht(self):
        self.hub.hoerbuch_laeuft = lambda: True
        self.laute_minuten(10)
        self.assertEqual((self.cec, self.hub.franzi_laerm_liste()[0]["stoerungen"]), ([], []))

    def test_ausgeschaltet(self):
        self.hub.einstellungen_aendern({"franzi": dict(self.hub.franzi(), laerm_tv=False)})
        self.laute_minuten()
        self.assertEqual(self.cec, [])
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"franzi": dict(self.hub.franzi(), laerm_telegram="ja")})


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Bild(Basis):
    def test_seite_auch_in_der_sperrzeit(self):
        gemeldet = []
        self.hub.franzi_welt.nachtbitte_ende = lambda wach=False: gemeldet.append(wach)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1920, "height": 1080})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto("http://127.0.0.1:%d/#nachtbitte" % server.server_address[1])
            s.wait_for_selector(".nachtbitte .franzi")
            s.wait_for_timeout(2500)
            self.assertTrue(s.is_visible(".nachtbitte h2"))
            self.assertEqual(s.evaluate("() => document.elementFromPoint(960, 540).closest('.nachtbitte') !== null"), True, "nichts liegt darüber")
            if os.environ.get("FF_BILDER"):
                s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "nachtbitte.png"))
            s.keyboard.press("Enter")
            s.wait_for_selector(".nachtbitte", state="detached")
            s.wait_for_timeout(300)
            b.close()
        self.assertEqual((gemeldet, fehler), ([True], []))


class KindSchreibt(Basis):
    """„An Mama und Papa“ gehört in den Chat mit dem Kind (Familien-Bot), nicht zu den Meldungen (Eltern-Bot)."""
    def setUp(self):
        super().setUp()
        self.hub.einstellungen["telegram"] = {"aktiv": True, "token": "1:" + "a" * 35, "eltern_token": "2:" + "b" * 35, "chats": [
            {"id": 11, "name": "Mama", "eltern": True}, {"id": 12, "name": "Papa", "eltern": True}, {"id": 13, "name": "Lena", "eltern": False}]}
        self.gesendet, self.stumm = [], set()

        def aufruf(methode, daten, timeout=40):
            bot = self.hub.telegram._bot()
            if (bot, daten["chat_id"]) in self.stumm:
                raise OSError("403")
            self.gesendet.append((bot, daten["chat_id"], daten["text"]))
        self.hub.telegram._aufruf = aufruf

    def schreiben(self):
        self.hub.briefkasten.familie_antworten("Hab dich lieb!")
        for t in threading.enumerate():
            if t.name == "telegram-kind":
                t.join(5)
        return [(b, c) for b, c, _ in self.gesendet]

    def test_im_familien_bot(self):
        self.assertEqual(self.schreiben(), [("familie", 11), ("familie", 12)])
        self.assertTrue(self.gesendet[0][2].endswith(": Hab dich lieb!"))
        self.assertEqual(self.post, [], "keine Meldung im Eltern-Bot")

    def test_familien_bot_nie_gestartet(self):
        self.stumm = {("familie", 11)}
        self.assertEqual(self.schreiben(), [("eltern", 11), ("familie", 12)])


class Zusatz(unittest.TestCase):
    """Themen, Szenenbild und Folgennamen für die Startseite der Videothek."""
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-9011-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.m = metadaten.Metadaten(self.ordner, schlaf=lambda s: None)
        self.m._bild = lambda adresse, art, schluessel: None
        self.m.daten["filme"]["A.mp4"] = {"titel": "A", "tmdb": 1, "art": "movie", "quelle": "tmdb"}
        self.m.daten["filme"]["S"] = {"titel": "S", "tmdb": 2, "art": "tv", "quelle": "tmdb"}

    def antworten(self, adresse, kopf=None):
        if "/season/" in adresse:
            return {"episodes": [{"episode_number": 1, "name": "Der Anfang"}, {"episode_number": 2, "name": "Episode 2"}]}
        if "/tv/" in adresse:
            return {"genres": [{"id": 16}], "seasons": [{"season_number": 0}, {"season_number": 1}, {"season_number": 2}]}
        return {"genres": [{"id": 16}, {"id": "x"}], "belongs_to_collection": {"name": "A-Reihe"}}

    def test_film_und_serie(self):
        self.m._json = self.antworten
        self.assertTrue(self.m.zusatz_offen("A.mp4"))
        self.assertTrue(self.m.zusatz_holen("A.mp4", "0" * 32))
        e = self.m.eintrag("filme", "A.mp4")
        self.assertEqual((e["genres"], e["reihe"], e["titel"], self.m.zusatz_offen("A.mp4")), ([16], "A-Reihe", "A", False))
        self.m.zusatz_holen("S", "0" * 32, {1: 2, 2: 9})
        self.assertEqual(self.m.eintrag("filme", "S")["folgen"], {"1": {"1": "Der Anfang"}}, "Staffel 2 zählt im Ordner anders")

    def test_wahl_der_eltern_geht_vor(self):
        def json_(adresse, kopf=None):
            self.m.daten["filme"]["A.mp4"] = {"titel": "Wahl", "tmdb": 9, "art": "movie"}
            return self.antworten(adresse)
        self.m._json = json_
        self.assertFalse(self.m.zusatz_holen("A.mp4", "0" * 32))
        self.assertNotIn("genres", self.m.eintrag("filme", "A.mp4"))

    def test_geloeschter_link_nimmt_seinen_inhalt_mit(self):
        a, b = "https://s/share/AAAA", "https://s/share/BBBB"
        da = lambda ordner: [p for p in ("Film.mp4", "@2/Serie", "@s1/Biene") if archiv._quelle_da(ordner, p)]
        self.assertEqual(da(a + "\n" + b), ["Film.mp4", "@2/Serie", "@s1/Biene"])
        self.assertEqual(da(a), ["Film.mp4", "@s1/Biene"])


class Folgen(unittest.TestCase):
    def test_namen(self):
        for datei, serie, soll in (
                ("Alfred.J.Kwak.S01E16.Die.Reise.zum Südpol.mp4", "Alfred J. Kwak (1989)", "Folge 16 – Die Reise zum Südpol"),
                ("Irgendwas.S1.e2.mp4", "Irgendwas", "Folge 2"), ("Benjamin BlümchenS02E14.mp4", "", "Folge 14"),
                ("Die Biene Maja-id-(27588)S01E01-sd mkv.mp4", "", "Folge 1"), ("Glucksbarchis S1E5 DE SerienStream.to.mp4", "", "Folge 5"),
                ("Hexe.Lilli.S01E03.Lilli.in.der.Steinzeit.German.FS.DVDRiP.XViD-DOLLHEAD.mp4", "Hexe Lilli", "Folge 3 – Lilli in der Steinzeit"),
                ("Bande S01E34_-_Wer_zuletzt_lacht__DivX_.mp4", "", "Folge 34 – Wer zuletzt lacht"),
                ("Tim.und.Struppi.S01E02.Das.Geheimnis.der._Einhorn_.mp4", "", "Folge 2 – Das Geheimnis der Einhorn"),
                ("01 - Meine Freundin Conni - Conni zieht um.mp4", "Meine Freundin Conni", "Folge 1 – Conni zieht um"),
                ("001 - Wie male ich in HD eine Katze [dQw4w9WgXcQ].mp4", "", "Folge 1 – Wie male ich in HD eine Katze"),
                ("10 Tipps zum Malen.mp4", "", "10 Tipps zum Malen"), ("Tanz 1920x1080.mp4", "", "Tanz 1920x1080"),
                ("Der Bagger.mp4", "", "Der Bagger")):
            self.assertEqual(folgennamen.name(datei, serie), soll)
        self.assertEqual(folgennamen.name("ALF S01E02.mp4", "ALF", "Der Außerirdische"), "Folge 2 – Der Außerirdische")

    def test_sortiert_und_staffeln(self):
        d = ["B S02E01.mp4", "B S01E10.mp4", "BS01E02.mp4", "Extra.mp4", "a.s00e01.mp4"]
        self.assertEqual(folgennamen.sortiert(d), ["BS01E02.mp4", "B S01E10.mp4", "B S02E01.mp4", "a.s00e01.mp4", "Extra.mp4"])
        self.assertEqual(folgennamen.staffeln(d), [1, 2, 0])
        self.assertEqual(folgennamen.staffeln(["1x01.mp4", "1x02.mp4"]), [])
        self.assertEqual(folgennamen.sortiert(["Z.mp4", "A S01E01.mp4", "C.mp4"]), ["Z.mp4", "A S01E01.mp4", "C.mp4"], "kaum Nummern: so lassen")
        self.assertEqual([folgennamen.staffel_name(x) for x in ("Staffel 01", "Season 2", "Papier")], ["Staffel 1", "Staffel 2", "Papier"])


if __name__ == "__main__":
    unittest.main()
