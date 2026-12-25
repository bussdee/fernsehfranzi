"""8.0.156: Tonstudio - Aufnahmen beschriften/schützen/sortieren/löschen, große Lieder aus Takten, Sound-Archiv der Eltern,
Soundboard (Server, Fernseher-Oberfläche, Eltern-Seite).

Historie: entstanden mit 8.0.156.
"""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import lieder as lm, web  # noqa: E402
from test_80129 import JETZT, wav  # noqa: E402
from test_huepfen_8152 import lies  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TAKT = {"name": "Bum", "tempo": 120, "spuren": [{"klang": "ein:trommel", "schritte": "x...x...x...x..."}]}


class Server(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.o = self.tmp.name

    def test_aufnahmen_beschriften_schuetzen_ordnen(self):
        for n in ("Zebra", "Apfel", "Mama"):
            lm.aufnahme_speichern(self.o, wav(0.5), n, JETZT)
        a = lm.aufnahme_aendern(self.o, "a1", name="  Lustiges   Lachen ", bild="😂", fest=True)
        self.assertEqual((a["name"], a["bild"], a["fest"]), ("Lustiges Lachen", "😂", True))
        with self.assertRaises(ValueError):
            lm.aufnahme_aendern(self.o, "a1", bild="<b>")
        self.assertEqual([x["id"] for x in lm.aufnahmen_ordnen(self.o, ["a3", "a1", "a3", "gibts"])], ["a3", "a1", "a2"])
        self.assertEqual([x["id"] for x in lm.aufnahmen(self.o)], ["a3", "a1", "a2"])
        self.assertEqual(lm.aufnahme_speichern(self.o, wav(10), "Lang", JETZT)["sekunden"], 10.0)   # bis 10 s

    def test_geschuetzte_werden_nicht_ersetzt(self):
        for _ in range(lm.AUFNAHMEN_MAX):
            lm.aufnahme_speichern(self.o, wav(0.05), "", JETZT)
        lm.aufnahme_aendern(self.o, "a1", fest=True)
        lm.aufnahme_speichern(self.o, wav(0.05), "", JETZT)
        ids = [x["id"] for x in lm.aufnahmen(self.o)]
        self.assertIn("a1", ids)
        self.assertNotIn("a2", ids)                                     # die älteste ungeschützte ging
        for x in lm.aufnahmen(self.o):
            lm.aufnahme_aendern(self.o, x["id"], fest=True)
        with self.assertRaises(ValueError):
            lm.aufnahme_speichern(self.o, wav(0.05), "", JETZT)

    def test_songs(self):
        lm.lied_speichern(self.o, TAKT, JETZT)
        lm.lied_speichern(self.o, dict(TAKT, name="Klatsch"), JETZT)
        s = lm.song_speichern(self.o, {"name": "Party", "folge": ["l1", "l1", "l2"]}, JETZT)
        self.assertEqual((s["id"], s["folge"]), ("s1", ["l1", "l1", "l2"]))
        s = lm.song_speichern(self.o, {"id": "s1", "name": "Party 2", "folge": ["l2"]}, JETZT)
        self.assertEqual(lm.songs(self.o)[0]["name"], "Party 2")
        for falsch in ({"folge": []}, {"folge": ["l9"]}, {"folge": ["l1"] * (lm.FOLGE_MAX + 1)}, {"id": "s7", "folge": ["l1"]}):
            with self.assertRaises(ValueError):
                lm.song_speichern(self.o, falsch, JETZT)
        self.assertEqual(lm.takt_in_songs(self.o, "l2"), ["Party 2"])
        lm.song_loeschen(self.o, "s1")
        self.assertEqual(lm.songs(self.o), [])

    def test_archiv(self):
        e = lm.archiv_speichern(self.o, wav(0.2), "Kuh.wav", " Tiere ", JETZT)
        self.assertEqual((e["id"], e["name"], e["kategorie"], e["endung"]), ("k1", "Kuh", "Tiere", "wav"))
        self.assertEqual(lm.archiv_speichern(self.o, b"ID3" + b"\x00" * 100, "lied.mp3", "", JETZT)["endung"], "mp3")
        self.assertEqual(lm.archiv_speichern(self.o, b"OggS" + b"\x00" * 100, "", "", JETZT)["name"], "Klang 3")
        with self.assertRaises(ValueError):
            lm.archiv_speichern(self.o, b"<html>" + b"x" * 100, "boese.mp3", "", JETZT)
        lm.archiv_aendern(self.o, "k2", an=False, name="Lied")
        self.assertEqual([x["id"] for x in lm.archiv(self.o, nur_an=True)], ["k1", "k3"])
        self.assertEqual(lm.archiv_pfad(self.o, "k2"), (None, None))              # aus = am Fernseher nicht abrufbar
        self.assertTrue(lm.archiv_pfad(self.o, "k2", False)[0].endswith("k2.mp3"))
        self.assertEqual(lm.archiv_pfad(self.o, "../k1"), (None, None))
        lm.archiv_loeschen(self.o, "k1")
        self.assertEqual([x["id"] for x in lm.archiv(self.o)], ["k2", "k3"])
        self.assertTrue(lm.KLANG.match("arc:k3"))

    def test_soundboard(self):
        self.assertEqual(lm.soundboard(self.o), [None] * 12)
        felder = [None] * 12
        felder[0] = {"klang": "auf:a1", "bild": "😂"}
        felder[1] = {"klang": "song:s2"}
        felder[2] = {"klang": "arc:k4", "bild": "🎧"}
        gesp = lm.soundboard_speichern(self.o, felder)
        self.assertEqual(gesp[1], {"klang": "song:s2", "bild": "🔊"})
        self.assertEqual(lm.soundboard(self.o)[2]["klang"], "arc:k4")
        for falsch in ([None] * 11, [{"klang": "smp:../x"}] + [None] * 11, [{"klang": "javascript:x"}] + [None] * 11):
            with self.assertRaises(ValueError):
                lm.soundboard_speichern(self.o, falsch)

    def test_hub_takt_in_lied_nicht_loeschen(self):
        with tempfile.TemporaryDirectory() as ordner:
            h = neuer_hub(ordner, Uhr(JETZT))
            h.lied_speichern(TAKT)
            h.lied_song_speichern({"name": "Groß", "folge": ["l1"]})
            with self.assertRaises(ValueError):
                h.lied_loeschen("l1")
            st = h.lieder_stand()
            for k in ("songs", "archiv", "soundboard", "bilder"):
                self.assertIn(k, st)


class ElternWeb(unittest.TestCase):
    """Sound-Archiv über die Eltern-Seite (roh hochladen, ändern, anhören) und am Fernseher abrufen."""
    def test_hochladen_und_fernseher(self):
        import json
        import urllib.request
        from test_eltern_handy import PIN
        ordner = tempfile.mkdtemp(prefix="ff-8156w-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(JETZT))
        hub.pin_festlegen(PIN, erster_start_am_tv=True)
        srv = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:%d" % srv.server_address[1]

        def frage(pfad, daten=None, token="", roh=None):
            kopf = {"X-FF-Eltern": token, "Content-Type": "application/octet-stream" if roh is not None else "application/json"}
            r = urllib.request.Request(url + pfad, data=roh if roh is not None else (json.dumps(daten).encode() if daten is not None else None), headers=kopf)
            try:
                with urllib.request.urlopen(r) as a:
                    inhalt = a.read()
                    return a.status, json.loads(inhalt) if a.headers.get_content_type() == "application/json" else inhalt
            except urllib.error.HTTPError as f:
                return f.code, json.loads(f.read())
        self.assertEqual(frage("/api/eltern/klang-archiv?name=Kuh.wav&kategorie=Tiere", roh=wav(0.3))[0], 401)   # ohne PIN nicht
        token = frage("/api/eltern/anmelden", {"pin": PIN})[1]["token"]
        code, a = frage("/api/eltern/klang-archiv?name=Kuh.wav&kategorie=Tiere", roh=wav(0.3), token=token)
        self.assertEqual((code, a["klang"]["name"], a["klang"]["kategorie"]), (200, "Kuh", "Tiere"))
        self.assertEqual(frage("/api/eltern/klang-archiv?name=x", roh=b"<html>" * 20, token=token)[0], 400)
        self.assertEqual(hub.lieder_stand()["archiv"][0]["id"], "k1")          # der Fernseher (eigener Handler) sieht ihn
        self.assertTrue(hub.klang_archiv_pfad("k1")[0].endswith("k1.wav"))
        frage("/api/eltern/klang-archiv-aendern", {"id": "k1", "an": False}, token)
        self.assertEqual(hub.lieder_stand()["archiv"], [])
        self.assertIsNone(hub.klang_archiv_pfad("k1")[0])
        self.assertEqual(frage("/api/eltern/klang-archiv?id=k1", token=token)[0], 200)           # Eltern hören auch ausgeblendete
        self.assertEqual(len(frage("/api/eltern/lieder", token=token)[1]["archiv"]), 1)


class Oberflaeche(unittest.TestCase):
    def test_tv_und_eltern(self):
        lb, ts = lies("web", "js", "spiele", "liedbastler.js"), lies("web", "js", "spiele", "tonstudio.js")
        self.assertIn('kopf(box, "🎹 Tonstudio"', lb)
        self.assertIn("export function folgeAbspielen(", lb)
        self.assertIn('/api/lieder/archiv?id=', lb)
        for wort in ('"🎼 Lied bauen"', '"🎙 Kurze Geräusche"', '"🔊 Klang-Tasten"', "/api/lieder/aufnahmen-ordnen", "/api/lieder/aufnahme-loeschen",
                     "/api/lieder/song", "/api/lieder/soundboard", "⭐ Schützen", "⏱ 10 Sekunden"):
            self.assertIn(wort, ts)
        el = lies("web", "js", "eltern-inhalte.js")
        self.assertIn("/api/eltern/klang-archiv?name=", el)
        self.assertIn("🎧 Sound-Archiv", el)
        self.assertIn('"name": "Takte bauen"', lies("server", "fernsehfranzi", "kern.py"))          # v9: „Tonstudio“ meint das ganze Studio


ABLAUF = r"""
async () => {
  const g = await import("/js/gemeinsam.js");
  const m = await import("/js/spiele/liedbastler.js?t=" + Date.now());
  const w = (ms) => new Promise(r => setTimeout(r, ms));
  await g.sende("/api/lieder/lied", { name: "Bum", tempo: 120, spuren: [{ klang: "ein:trommel", schritte: "x...x...x...x..." }] });
  const box = document.createElement("div"); box.className = "overlay";
  box.style.cssText = "position:fixed;inset:0;z-index:999;display:flex;flex-direction:column"; document.body.append(box);
  const sp = m.default.oeffne(box, { hole: g.hole, sende: g.sende }); await w(600);
  const k = (t) => sp.taste(t), erg = {};
  k("ArrowUp"); k("ArrowRight"); await w(300);                 // 🎼 Großes Lied
  k("ArrowDown"); k("Enter"); await w(200); k("Enter"); await w(200);   // ＋ Takt → Bum
  k("ArrowLeft"); k("Enter"); await w(200); k("ArrowDown"); k("ArrowDown"); k("Enter"); await w(200);   // 🔁 noch mal
  erg.takte = box.querySelectorAll(".ts-takt:not(.plus)").length;
  k("ArrowDown"); k("ArrowRight"); k("Enter"); await w(200); k("Enter"); await w(900); k("Enter"); await w(100); k("Enter"); await w(600);
  erg.songs = (await g.hole("/api/lieder")).songs.map((s) => s.folge.length);
  k("ArrowUp"); k("ArrowUp"); k("ArrowRight"); k("ArrowRight"); await w(500);   // 🔊 Soundboard
  k("ArrowDown"); k("Enter"); await w(300);                    // leeres Feld → belegen
  erg.menue = box.querySelector(".lb-ebene h3")?.textContent;
  for (let i = 0; i < 3; i++) k("ArrowDown"); k("Enter"); await w(200); k("Enter"); await w(600);   // 🎼 große Lieder → erstes
  erg.board = (await g.hole("/api/lieder")).soundboard[0];
  k("Enter"); await w(400);
  erg.spielt = !!box.querySelector(".ts-feld.spielt");
  sp.schliesse();
  return erg;
}
"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImBrowser(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8156-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 9, 15, 0)))
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_lied_und_soundboard(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            seite = browser.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            seite.goto(URL + "/")                                       # Startseite: bringt das Fernseher-Token mit
            e = seite.evaluate(ABLAUF)
            browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["takte"], 2)
        self.assertEqual(e["songs"], [2])
        self.assertIn("Feld 1", e["menue"])
        self.assertEqual(e["board"]["klang"], "song:s1")
        self.assertTrue(e["spielt"])


if __name__ == "__main__":
    unittest.main()
