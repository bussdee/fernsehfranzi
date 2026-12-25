"""8.1: Band-Songs mit drei Stufen (🌱 Grundton → 🎸 Groove → 🔥 Profi-Linie) - eingebettete Linien im Paket, eine Aufnahme;
am Fernseher je Stufe eine Karte, die nächste Stufe ab ⭐⭐ in der vorigen, der nächste Song ab ⭐⭐ in der ersten Stufe.

Historie: entstanden mit 8.1.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import band_songs, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

G, D, E = ["E", 3], ["A", 5], ["E", 0]
STUFEN = [{"name": "🌱 Grundton", "linie": {"tempo": 120, "teilung": 1, "schritte": [G, None, None, None, D, None, None, None]}},
          {"name": "🎸 Groove", "linie": {"tempo": 120, "teilung": 1, "schritte": [G, G, G, G, D, D, D, D]}},
          {"name": "🔥 Profi-Linie", "linie": {"tempo": 120, "teilung": 2, "schritte": [G, G, ["D", 0], G, G, None, ["E", 2], G] * 2}}]


def paket(songs):
    """songs: [(ordner, song.json-Daten)] mit derselben kleinen Aufnahme."""
    with tempfile.TemporaryDirectory() as t:
        ogg = os.path.join(t, "a.ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=98:duration=3", "-c:a", "libopus", ogg], check=True)
        with open(ogg, "rb") as f:
            roh = f.read()
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for ordner, daten in songs:
            z.writestr(ordner + "/song.json", json.dumps(daten))
            z.writestr(ordner + "/aufnahme.ogg", roh)
    return puffer.getvalue()


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-81-bs-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 22, 16)))

    def lade_hoch(self, songs):
        pfad = os.path.join(self.ordner, "p.zip")
        with open(pfad, "wb") as f:
            f.write(paket(songs))
        return self.hub.band_songs_anlegen({}, pfad)

    def test_paket_mit_stufen(self):
        neu = self.lade_hoch([("dbgg", {"titel": "Du bist gut genug", "tempo": 122, "start": 1.5, "einsaetze": [8, 24],
                                        "stufen": STUFEN, "gruppe": "Du bist gut genug", "text": "Du bist gut genug\n\nDu bist gut genug"})])
        sid = neu[0]["id"]
        tv = band_songs.fuer_tv(self.ordner)
        self.assertEqual([x["id"] for x in tv], [sid, sid + "s1", sid + "s2"])
        self.assertEqual([x["stufe_name"] for x in tv], ["🌱 Grundton", "🎸 Groove", "🔥 Profi-Linie"])
        self.assertEqual({x["url"] for x in tv}, {tv[0]["url"]})                              # eine Aufnahme
        linien = {l["id"]: l for l in self.hub.bass_linien()["linien"]}
        self.assertTrue(all(linien[x["linie"]]["band"] for x in tv))
        self.assertEqual(linien[tv[2]["linie"]]["teilung"], 2)
        self.assertEqual(len([k for k in self.hub.band_karaoke() if k["band"] == sid]), 1)    # Karaoke: einmal, nicht je Stufe
        eltern = self.hub.band_songs_eltern()["songs"]
        self.assertEqual(eltern[0]["stufen"], ["🌱 Grundton", "🎸 Groove", "🔥 Profi-Linie"])
        self.hub.band_song_aendern(sid, {"titel": "Gut genug", "linie": "", "tempo": 122, "start": 1.5, "einsaetze": "8, 24"})
        self.assertEqual(len(band_songs.lade(self.ordner)[0]["stufen"]), 3)                   # Eltern-Änderung behält die Stufen
        self.assertEqual(self.hub.band_song_datei(sid)[1], "audio/ogg")

    def test_falsche_stufen(self):
        for stufen in ([STUFEN[0]] * 4, [{"name": "x", "linie": {"tempo": 300, "schritte": [G]}}],
                       [{"name": "x", "linie": {"tempo": 120, "schritte": [["H", 0]]}}]):
            with self.assertRaises(ValueError):
                self.lade_hoch([("x", {"titel": "X", "tempo": 120, "start": 0, "einsaetze": [1], "stufen": stufen})])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Buehne(unittest.TestCase):
    def test_stufen_nacheinander_frei(self):
        ordner = tempfile.mkdtemp(prefix="ff-81-bs-tv-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 22, 16)))
        pfad = os.path.join(ordner, "p.zip")
        with open(pfad, "wb") as f:
            f.write(paket([("a", {"titel": "Gut genug", "tempo": 120, "start": 0.2, "einsaetze": [1], "stufen": STUFEN}),
                           ("b", {"titel": "Rhabarber", "tempo": 120, "start": 0.2, "einsaetze": [1], "stufen": STUFEN[:2]}),
                           ("c", {"titel": "Rhabarber Shanty", "tempo": 120, "start": 0.2, "einsaetze": [1], "stufen": STUFEN[1:2],
                                  "spass": True, "gruppe": "Rhabarber"})]))
        neu = hub.band_songs_anlegen({}, pfad)
        a = neu[0]["id"]
        srv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))

            def buehne():
                s.goto("about:blank")
                hub.zurueck()
                s.goto(URL + "/#spiel-bassabenteuer")
                s.wait_for_selector(".ba-seite .knopfreihe")
                s.evaluate("""() => { const k = [...document.querySelectorAll('.ba-seite .knopfreihe .knopf')].find((x) => x.textContent.includes('Bühne'));
                                      k.scrollIntoView(); }""")
                knoepfe = s.locator(".ba-seite .knopfreihe .knopf")
                texte = knoepfe.all_text_contents()
                for _ in range(next(i for i, t in enumerate(texte) if "Bühne" in t)):
                    s.keyboard.press("ArrowRight")
                s.keyboard.press("Enter")
                s.wait_for_selector(".bb-reihe")
                # 8.0.309: Setlist - je Song eine Zeile, Knöpfe mit Kennung, Zustand und Info-Text
                return s.evaluate("""() => [...document.querySelectorAll('.bb-reihe')].map((r) => ({
                    titel: r.querySelector('.bb-titel b').textContent,
                    knoepfe: [...r.querySelectorAll('.bb-knopf')].map((k) => ({ id: k.dataset.id, info: k.dataset.info,
                      zu: k.classList.contains('bb-zu'), name: k.querySelector('b').textContent })) }))""")

            reihen = buehne()
            band = [r for r in reihen if r["knoepfe"][0]["id"].startswith("band-")]
            self.assertEqual([r["titel"] for r in band], ["Gut genug", "Rhabarber"])            # Spaß-Fassung in der Rhabarber-Zeile
            gut, rha = band[0]["knoepfe"], band[1]["knoepfe"]
            self.assertEqual([k["name"] for k in gut], ["Grundton", "Groove", "Profi-Linie"])
            self.assertEqual([k["zu"] for k in gut], [False, True, True])
            self.assertIn("mit echter Band", gut[0]["info"])
            self.assertIn("erst ⭐⭐ bei „Gut genug · 🌱 Grundton“", gut[1]["info"])
            self.assertIn("erst ⭐⭐ bei „Gut genug · 🌱 Grundton“", rha[0]["info"])           # nächster Song hängt an Stufe 1
            self.assertEqual(rha[-1]["name"], "Rhabarber Shanty")
            self.assertFalse(rha[-1]["zu"])                                                      # 8.0.314: Spaß-Fassungen sofort frei
            self.assertEqual(s.inner_text(".bb-info").count("Grundton"), 1)                      # Info-Zeile zum gewählten Knopf
            s.evaluate("id => localStorage.setItem('ff-bass-buehne', JSON.stringify({['band-' + id + '@leicht']: 2}))", a)
            reihen = buehne()
            gut, rha = reihen[0]["knoepfe"], reihen[1]["knoepfe"]
            self.assertFalse(gut[1]["zu"])                                                       # Stufe 2 offen
            self.assertIn("erst ⭐⭐ bei „Gut genug · 🎸 Groove“", gut[2]["info"])              # Stufe 3 wartet auf Stufe 2
            self.assertFalse(rha[0]["zu"])                                                       # Rhabarber ist auf
            self.assertIn("zum Spaß", rha[-1]["info"])                                          # 8.0.314: sofort frei
            self.assertIn("Groove", s.inner_text(".bb-info"))                                    # weiter geht es bei der nächsten offenen Stufe
            b.close()
        self.assertEqual(fehler, [])
        self.assertNotIn("Profi", json.dumps([l["titel"] for l in hub.bass_linien()["linien"] if not l.get("band")]))


if __name__ == "__main__":
    unittest.main()
