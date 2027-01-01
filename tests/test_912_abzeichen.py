"""9.1.2: Abzeichen in Retro-Spielen (RetroAchievements) - gegen eine nachgestellte Gegenstelle, nie gegen das echte Netz."""
import io
import json
import os
import stat
import sys
import threading
import unittest
import urllib.error
import urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import abzeichen, sicherung, web  # noqa: E402
from test_81_retro import PIN, MitRetroPie, png  # noqa: E402
from test_raum_web import anfrage  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

GEHEIM, TOKEN, WEBKEY = "pass wort&=ä", "TOKENtoken123456", "W" * 32


class Gegenstelle:
    """Antwortet wie retroachievements.org (Felder laut api-docs.retroachievements.org und rcheevos)."""
    def __init__(self):
        self.rufe, self.aus = [], False

    def __call__(self, a, timeout=0):
        self.rufe.append(a)
        if self.aus:
            raise urllib.error.URLError("weg " + a.full_url)
        teile = urllib.parse.urlsplit(a.full_url)
        q = dict(urllib.parse.parse_qsl(teile.query))
        if teile.path == "/dorequest.php":
            d = dict(urllib.parse.parse_qsl(a.data.decode()))
            if d != {"r": "login2", "u": "sternenfuchs", "p": GEHEIM}:
                raise urllib.error.HTTPError(a.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))
            return self._j({"Success": True, "User": "SternenFuchs", "Token": TOKEN, "Score": 5})
        if teile.netloc == "media.retroachievements.org":
            return io.BytesIO(png(64, 64, (250, 190, 40), (220, 60, 140)))
        if q.get("y") != WEBKEY:
            raise urllib.error.HTTPError(a.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))
        if teile.path.endswith("RecentAchievements.php"):
            return self._j([{"Date": "2026-12-2%d 15:00:00" % (i % 10), "AchievementID": 100 + i, "Title": "Star Catcher %d" % i, "Description": "Collect %d stars in one level without losing a life" % (i * 10),
                             "BadgeURL": "/Badge/%d.png" % (5000 + i) if i else "/../etc/passwd", "Points": 5, "GameTitle": "Sternenflitzer", "ConsoleName": "SNES"} for i in range(8)])
        return self._j({"Count": 1, "Total": 1, "Results": [{"GameID": 1, "Title": "Sternenflitzer", "ConsoleName": "SNES", "MaxPossible": 40, "NumAwarded": 8}, {"Title": "Leer", "NumAwarded": 0, "MaxPossible": 9}]})

    @staticmethod
    def _j(d):
        return io.BytesIO(json.dumps(d).encode())


class MitAbzeichen(MitRetroPie):
    def setUp(self):
        super().setUp()
        self.netz = Gegenstelle()
        self.a = self.hub.retro_welt.abzeichen
        self.a.oeffne = self.netz

    def anmelden(self, webkey=True):
        self.a.aendern({"art": "anmelden", "name": "sternenfuchs", "passwort": GEHEIM})
        if webkey:
            self.a.aendern({"art": "schluessel", "schluessel": WEBKEY})


class Regeln(MitAbzeichen):
    def test_ab_werk_aus_und_kein_netz(self):
        self.assertIsNone(self.hub.retro_welt.bereich()["abzeichen"])
        with self.assertRaises(ValueError):
            self.a.fuer_tv()
        self.assertEqual(self.netz.rufe, [])
        self.assertFalse(os.path.exists(os.path.join(self.ordner, abzeichen.DATEI)))

    def test_passwort_nie_gespeichert_schluessel_nie_heraus(self):
        with self.assertLogs("fernsehfranzi", "INFO") as protokoll:
            self.anmelden()
            self.a.holen()
            self.netz.aus = True
            self.a.holen()
        pfad = os.path.join(self.ordner, abzeichen.DATEI)
        self.assertEqual(stat.S_IMODE(os.stat(pfad).st_mode), 0o600)
        with open(pfad, encoding="utf-8") as f:
            wahl = json.load(f)
        self.assertEqual(wahl, {"aktiv": True, "name": "SternenFuchs", "token": TOKEN, "webkey": WEBKEY})
        heraus = json.dumps([self.a.eltern(), self.a.fuer_tv(), self.hub.retro_welt.bereich(), protokoll.output])
        for geheim in (GEHEIM, TOKEN, WEBKEY):
            self.assertNotIn(geheim, heraus)
        self.assertNotIn(GEHEIM, "".join(r.full_url for r in self.netz.rufe))
        self.assertFalse(any("retro-abzeichen" in d for d in sicherung.DATEIEN), "nicht in der Sicherung")

    def test_falsches_passwort_und_schluessel(self):
        for d in ({"art": "anmelden", "name": "sternenfuchs", "passwort": "falsch"}, {"art": "anmelden", "name": "a b", "passwort": "x"},
                  {"art": "anmelden", "name": "sternenfuchs", "passwort": ""}, {"art": "schluessel", "schluessel": WEBKEY}, {"art": "an", "an": True}, {"art": "?"}):
            with self.assertRaises(ValueError):
                self.a.aendern(d)
        self.anmelden(webkey=False)
        with self.assertRaises(ValueError):
            self.a.aendern({"art": "schluessel", "schluessel": "X" * 32})
        self.assertFalse(self.a.eltern()["schluessel"])

    def test_holen_und_abmelden(self):
        self.anmelden()
        self.a.versucht = self.a.jetzt()                   # kein Abruf im Hintergrund, der dazwischenfunkt
        self.a.holen()
        d = self.a.fuer_tv()
        self.assertEqual(len(d["abzeichen"]), 8)
        self.assertEqual(d["spiele"], [{"name": "Sternenflitzer", "konsole": "SNES", "hat": 8, "von": 40}])
        self.assertEqual({a["bild"] for a in d["abzeichen"] if a["id"] == 100}, {""}, "nur echte Bild-Adressen")
        self.assertTrue(self.a.bild("5001"))
        self.assertIsNone(self.a.bild("../retro-abzeichen"))
        n = len(self.netz.rufe)
        self.assertFalse(self.a.anstossen(), "nicht öfter als alle zehn Minuten")
        self.a.holen()
        self.assertEqual(len(self.netz.rufe) - n, 2, "Bilder nur einmal")
        self.a.aendern({"art": "abmelden"})
        self.assertEqual(self.a.wahl(), {"aktiv": False, "name": "", "token": "", "webkey": ""})
        self.assertFalse(os.path.exists(os.path.join(self.ordner, abzeichen.ORDNER)))


class NeueSpiele(MitRetroPie):
    def test_findet_auch_in_unterordnern(self):
        w = self.hub.retro_welt
        with self.assertRaises(ValueError):
            self.hub.scraper_starten = lambda: (_ for _ in ()).throw(ValueError("läuft schon"))
            self.hub.scraper_starten()
        a = w.neu_suchen()
        self.assertEqual((a["neu"], a["bilder"]), ([], False))
        os.makedirs(os.path.join(self.roms, "snes", "Neue"))
        w.katalog()
        open(os.path.join(self.roms, "snes", "Neue", "Mondkatze (Europe).sfc"), "wb").close()
        self.hub.scraper_starten = lambda: True
        b = w.neu_suchen()
        self.assertEqual((b["anzahl"], len(b["neu"]), b["bilder"]), (a["anzahl"] + 1, 1, True))
        self.assertIn("Mondkatze", b["meldung"])
        self.assertEqual(w.neu_suchen()["neu"], [], "nur einmal neu")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class ImBrowser(MitAbzeichen):
    def test_eltern_und_kinderseite(self):
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        self.hub.system.laeuft = False
        urls = []
        for klasse, port in ((web.KioskHandler, PORT), (web.LanHandler, 0)):
            s = web.baue_server(klasse, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", port))
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
            urls.append("http://127.0.0.1:%d" % s.server_address[1])
        self.assertIn(anfrage(urls[1] + "/api/eltern/retro/abzeichen")[0], (401, 403), "nur mit Eltern-Anmeldung")
        ziel, fehler = os.environ.get("FF_BILDER"), []
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            e = b.new_page(viewport={"width": 420, "height": 1100})
            e.on("pageerror", lambda f: fehler.append(str(f)))
            e.goto(urls[1] + "/")
            e.fill(".eh-pin", PIN)
            e.click("text=Anmelden")
            e.wait_for_selector(".eh-leiste")
            e.evaluate("location.hash = '#spiele/retro'")
            k = e.locator(".eh-karte", has_text="Retro-Spiele: Abzeichen")
            k.locator("input[type=text]").fill("sternenfuchs")
            if ziel:
                k.scroll_into_view_if_needed(); e.wait_for_timeout(400); k.screenshot(path=os.path.join(ziel, "eltern-anmelden.png"))
            k.locator("input[type=password]").fill(GEHEIM)
            k.locator("button", has_text="Anmelden").click()
            k.locator("text=Angemeldet als SternenFuchs").wait_for()
            k.locator("input[type=password]").fill(WEBKEY)
            k.locator("button", has_text="Schlüssel speichern").click()
            k.locator("input[placeholder='ist eingetragen']").wait_for()
            if ziel:
                k.screenshot(path=os.path.join(ziel, "eltern-angemeldet.png"))
            e.locator("button", has_text="Neue Spiele suchen").wait_for()
            self.a.holen()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            s.on("pageerror", lambda f: fehler.append(str(f)))
            s.goto(URL + "/")
            s.locator("[data-id=ordner-spiele]").click()
            s.locator("[data-id=ordner-retro]").click()
            s.locator("[data-id=retro-neu]").click()
            s.wait_for_function("() => document.getElementById('hinweis').textContent.includes('Alles eingelesen')")
            if ziel:
                s.wait_for_timeout(1500); s.screenshot(path=os.path.join(ziel, "tv-retro.png"))
            s.locator("[data-id=retro-abzeichen]").click()
            s.wait_for_selector(".ra-karte")
            self.assertIn("8 von 40", s.inner_text(".ra-spiele"))
            s.wait_for_function("() => document.querySelector('.ra-karte img')?.naturalWidth > 0")
            s.keyboard.press("ArrowDown")
            s.wait_for_timeout(400)
            if ziel:
                s.screenshot(path=os.path.join(ziel, "tv-abzeichen.png"))
            s.keyboard.press("Escape")
            s.wait_for_selector(".ra-karte", state="detached")
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
