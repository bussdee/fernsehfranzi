"""YouTube-Bereich (3.5): Links lesen, Kategorien prüfen, Whitelist. v9: Abspielen im eigenen Fenster - Freigabe, Schlüssel,
Profile, Start und Ende über kiosk.py, und die Abspielseite im Browser mit YouTube-Attrappe (keine Verbindung zu YouTube)."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import kiosk  # noqa: E402
from fernsehfranzi import web, youtube  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

NACHMITTAG = datetime(2026, 11, 18, 15, 0)

# Nachgebaute IFrame-API: legt ein iframe an, meldet Zustände, merkt sich Befehle
YT_ATTRAPPE = """
window.__yt = { befehle: [], videos: [], t: 20, dauer: 2400, auto: true };
window.YT = { Player: function (ziel, opt) {
    const f = document.createElement('iframe'); f.src = 'about:blank'; ziel.replaceWith(f);
    const self = this; let zustand = -1; const y = window.__yt; y.spieler = self; y.opt = opt; y.videos.push(opt.videoId);
    if (opt.playerVars.start) y.t = opt.playerVars.start;
    const melde = (s) => { zustand = s; opt.events.onStateChange({ data: s, target: self }); };
    this.getIframe = () => f; this.getPlayerState = () => zustand; this.getCurrentTime = () => y.t; this.getDuration = () => y.dauer;
    this.playVideo = () => { y.befehle.push('play'); y.sichtbar = getComputedStyle(f).visibility; if (y.auto) melde(1); };
    this.pauseVideo = () => { y.befehle.push('pause'); melde(2); };
    this.seekTo = (s) => { y.befehle.push('seek ' + s); y.t = s; };
    this.destroy = () => { y.befehle.push('destroy'); f.remove(); };
    this.unloadModule = (m) => y.befehle.push('aus ' + m); this.loadModule = (m) => y.befehle.push('an ' + m); this.setOption = () => {};
    this.ende = () => melde(0); this.fehler = (n) => opt.events.onError({ data: n, target: self });
    setTimeout(() => opt.events.onReady({ target: self }), 10);
  } };
setTimeout(() => window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady(), 0);
"""
AUSWAHL = {"youtube": {"kategorien": [{"name": "Musik", "eintraege": [
    {"art": "video", "id": "aaaaaaaaaaa", "titel": "Erstes Lied"},
    {"art": "playlist", "id": "PLabcdefghijk", "titel": "Liste", "videos": ["ccccccccccc", "ddddddddddd"]},
    {"art": "playlist", "id": "PLleerleerlee", "titel": "Leer", "videos": []},
    {"art": "video", "id": "bbbbbbbbbbb", "titel": "Letztes Lied"}]},
    {"name": "Aus", "aktiv": False, "eintraege": [{"art": "video", "id": "zzzzzzzzzzz", "titel": "Versteckt"}]}]}}


class Links(unittest.TestCase):
    def test_link_lesen(self):
        for link, erwartet in (
                ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", ("video", "dQw4w9WgXcQ")),
                ("https://youtu.be/dQw4w9WgXcQ?t=10", ("video", "dQw4w9WgXcQ")),
                ("https://www.youtube.com/shorts/dQw4w9WgXcQ", ("video", "dQw4w9WgXcQ")),
                ("https://www.youtube.com/playlist?list=PLabcdefghijk", ("playlist", "PLabcdefghijk")),
                ("https://m.youtube.com/watch?v=dQw4w9WgXcQ&list=PLabcdefghijk", ("video", "dQw4w9WgXcQ"))):
            self.assertEqual(youtube.link_lesen(link), erwartet, link)
        for falsch in ("https://vimeo.com/123", "https://www.youtube.com/@kanal", "javascript:alert(1)"):
            with self.assertRaises(ValueError):
                youtube.link_lesen(falsch)

    def test_playlist_auslesen(self):
        import io
        html = ('{"playlistVideoRenderer":{"videoId":"aaaaaaaaaaa","x":1} ... {"playlistVideoRenderer":{"videoId":"bbbbbbbbbbb"}'
                ' {"playlistVideoRenderer":{"videoId":"aaaaaaaaaaa"} "videoId":"zzzzzzzzzzz"')
        gesehen = []
        def oeffne(anfrage, timeout):
            gesehen.append(anfrage.full_url)
            return io.BytesIO(html.encode())
        self.assertEqual(youtube.playlist_videos("PLabcdefghijk", oeffne), ["aaaaaaaaaaa", "bbbbbbbbbbb"])
        self.assertTrue(gesehen[0].startswith("https://www.youtube.com/playlist?list=PLabcdefghijk"))

    def test_kategorien_pruefen(self):
        youtube.pruefe({"kategorien": [{"name": "Musik", "eintraege": [{"art": "video", "id": "dQw4w9WgXcQ", "titel": "x"}]}]})
        for falsch in ({"kategorien": [{"name": "", "eintraege": []}]},
                       {"kategorien": [{"name": "A", "eintraege": [{"art": "video", "id": "zu-kurz", "titel": "x"}]}]},
                       {"kategorien": [{"name": "A", "eintraege": [{"art": "video", "id": "dQw4w9WgXcQ", "bild": "https://boese.example/x.jpg"}]}]}):
            with self.assertRaises(ValueError):
                youtube.pruefe(falsch)


class Hub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-yt-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(NACHMITTAG))
        alt, youtube.titel_holen = youtube.titel_holen, lambda art, k: ("Titel " + k, "https://i.ytimg.com/vi/%s/hqdefault.jpg" % k)
        self.addCleanup(setattr, youtube, "titel_holen", alt)
        alt2, youtube.playlist_videos = youtube.playlist_videos, lambda k: ["aaaaaaaaaaa", "bbbbbbbbbbb"]
        self.addCleanup(setattr, youtube, "playlist_videos", alt2)

    def test_eintrag_mit_titel_in_neuer_kategorie(self):
        e = self.hub.youtube_eintrag("Musik", "https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual((e["art"], e["titel"]), ("video", "Titel dQw4w9WgXcQ"))
        self.assertEqual(self.hub.youtube()["kategorien"][0]["name"], "Musik")
        with self.assertRaisesRegex(ValueError, "schon"):
            self.hub.youtube_eintrag("Musik", "https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    def test_playlist_bekommt_ihre_videos_auch_nachtraeglich(self):
        e = self.hub.youtube_eintrag("Bass", "https://www.youtube.com/playlist?list=PLabcdefghijk")
        self.assertEqual(e["videos"], ["aaaaaaaaaaa", "bbbbbbbbbbb"])
        y = self.hub.youtube()                                    # wie vor 4.0.1 gespeichert: ohne Videoliste
        del y["kategorien"][0]["eintraege"][0]["videos"]
        self.hub.einstellungen_aendern({"youtube": y})
        self.assertEqual(self.hub.youtube_fuer_tv()["kategorien"][0]["eintraege"][0]["videos"], ["aaaaaaaaaaa", "bbbbbbbbbbb"])
        self.assertIn("videos", self.hub.youtube()["kategorien"][0]["eintraege"][0], "gespeichert")

    def test_kachel_und_whitelist(self):
        kachel = next(k for k in self.hub.kacheln() if k["id"] == "youtube")
        self.assertTrue(kachel["eingerichtet"])
        self.assertTrue(self.hub.starte("youtube")[0])
        self.assertFalse([a for a in self.hub.auftraege if a["art"] == "oeffne"], "kein Browser-Wechsel")
        self.hub.richtlinie_aktualisieren()
        with open(os.path.join(self.ordner, "whitelist-richtlinie.json")) as f:
            domains = json.load(f)["domains"]
        self.assertIn("www.youtube-nocookie.com", domains)


class Fenster(unittest.TestCase):
    """v9: Was im eigenen Fenster läuft, bestimmt der Server."""
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-ytf-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        alt, youtube.playlist_videos = youtube.playlist_videos, lambda k: []
        self.addCleanup(setattr, youtube, "playlist_videos", alt)
        self.hub = neuer_hub(self.ordner, Uhr(NACHMITTAG))
        self.mono = 1000.0
        self.hub.monoton = lambda: self.mono
        self.hub.einstellungen_aendern(AUSWAHL)
        self.f = self.hub.yt_fenster

    def starten(self, eintrag="aaaaaaaaaaa", kategorie="Musik", app="youtube"):
        return self.f.starten(app, kategorie, eintrag)

    def arten(self):
        return [a["art"] for a in self.hub.auftraege]

    def test_nur_freigegebenes_in_der_reihenfolge_der_eltern(self):
        for kategorie, eintrag in (("Musik", "zzzzzzzzzzz"), ("Aus", "zzzzzzzzzzz"), ("Musik", None), (None, "aaaaaaaaaaa"), ({}, [])):
            self.assertFalse(self.starten(eintrag, kategorie)[0], (kategorie, eintrag))
        self.assertFalse(self.starten(app="plex")[0])
        self.assertIn("keine Videos", self.starten("PLleerleerlee")[1])
        self.assertNotIn("youtube", self.arten())
        self.assertTrue(self.starten("PLabcdefghijk")[0])
        auftrag = self.hub.auftraege[-1]
        self.assertEqual(auftrag["art"], "youtube")
        self.assertTrue(auftrag["url"].startswith(kiosk.YT_SEITE + "#f="))
        s = self.f.fuer_fenster(alles=True)
        self.assertEqual([v["id"] for v in s["liste"]], ["aaaaaaaaaaa", "ccccccccccc", "ddddddddddd", "bbbbbbbbbbb"])
        self.assertEqual((s["stelle"], s["liste"][2]["titel"], s["profil"]), (1, "Liste (2/2)", self.hub.profile.ablage.aktiv_id))

    def test_sperre_zeit_und_schalter_gelten(self):
        self.hub.gesperrt = {"text": "Gesperrt."}
        self.assertEqual(self.starten(), (False, "Gesperrt."))
        self.hub.gesperrt = None
        alt = self.hub._start_app
        self.hub._start_app = lambda *a: (False, "Die Zeit ist um.", "zeit")
        self.assertEqual(self.starten(), (False, "Die Zeit ist um."))
        self.hub._start_app = alt
        self.hub.leistung = lambda: "pi3"                          # Pi 3: nur, wenn die Eltern es dort erlauben
        self.assertFalse(self.starten()[0])
        self.hub.einstellungen_aendern({"youtube": dict(self.hub.youtube(), auf_pi3=True)})
        self.assertTrue(self.starten()[0])
        self.assertTrue(self.f.fuer_fenster(alles=True)["klein"])

    def test_zeitende_profil_und_anderes_schliessen(self):
        self.starten()
        self.hub._beende_wegen_zeit(False)
        self.assertIsNone(self.f.lauf)
        self.assertEqual(self.arten()[-1], "startseite")
        self.starten()
        self.hub.ort("youtube")
        self.assertIsNotNone(self.f.lauf, "dieselbe Kachel stört nicht")
        self.hub.ort(None)
        self.assertEqual((self.f.lauf, self.arten()[-1]), (None, "youtube_zu"))
        self.starten()
        self.assertTrue(self.hub.starte("spiel-vier")[0])
        self.assertIsNone(self.f.lauf)
        self.starten()
        self.hub.profile._beenden()                                  # so beginnt jeder Profilwechsel
        self.assertIsNone(self.f.lauf)

    def test_stelle_je_profil_gemerkt(self):
        self.starten()
        self.assertTrue(self.f.melden({"art": "stand", "stelle": 0, "zeit": 700.4, "dauer": 2400, "spielt": False}))
        self.f.melden({"art": "stand", "stelle": 3, "zeit": 100, "dauer": 200, "spielt": False})        # kurz: nicht merken
        self.f.melden({"art": "stand", "stelle": 99, "zeit": 100, "dauer": 900, "spielt": False})
        self.f.melden({"art": "stand", "stelle": True, "zeit": "x", "dauer": None})
        self.f.melden({"art": "zu", "stelle": 3, "zeit": 0, "dauer": 0})
        self.assertEqual(self.arten()[-1], "youtube_zu")
        self.assertEqual(self.f.fuer_startseite(), {"offen": False, "eintrag": 3})
        self.assertTrue(os.path.exists(self.hub._pfad("youtube-stand.json")))
        self.starten()
        self.assertEqual(self.f.fuer_fenster(alles=True)["staende"], {"aaaaaaaaaaa": 700})
        self.f.melden({"art": "stand", "stelle": 0, "zeit": 2390, "dauer": 2400, "spielt": False})        # fertig gesehen
        self.f.schliessen("Test")
        self.starten()
        self.assertEqual(self.f.fuer_fenster(alles=True)["staende"], {})

    def test_laufendes_video_zaehlt_und_sd_karte_wird_geschont(self):
        self.starten()
        self.mono += 20
        self.f.melden({"art": "stand", "stelle": 0, "zeit": 100, "dauer": 2400, "spielt": True})
        self.assertEqual(self.hub.letzte_eingabe, self.mono)
        self.assertFalse(os.path.exists(self.hub._pfad("youtube-stand.json")))
        self.mono += 45
        self.f.melden({"art": "stand", "stelle": 0, "zeit": 145, "dauer": 2400, "spielt": True})
        self.assertTrue(os.path.exists(self.hub._pfad("youtube-stand.json")))

    def test_hinweise_und_pause_kommen_an(self):
        self.hub.auftrag("hinweis", text="alt")
        self.starten()
        self.assertIsNone(self.f.fuer_fenster()["hinweis"])
        self.hub._warne("Noch 5 Minuten!")
        self.assertEqual(self.f.fuer_fenster()["hinweis"]["text"], "Noch 5 Minuten!")

    def test_fenster_haengt_oder_stirbt(self):
        self.starten()
        self.mono += 60
        self.assertTrue(self.f.fuer_startseite()["offen"], "der Pi 3 darf zum Öffnen brauchen")
        self.f.fuer_fenster()
        self.mono += 50
        self.assertFalse(self.f.fuer_startseite()["offen"])
        self.assertEqual(self.arten()[-1], "youtube_zu")
        self.starten()
        nr = self.f.lauf["nr"]
        self.assertFalse(self.f.kiosk_zu(nr - 1), "Meldung zum vorigen Fenster")
        self.assertTrue(self.f.kiosk_zu(nr))
        self.assertIn("zugegangen", self.hub.meldung["text"])

    def test_kein_firefox_mehr(self):
        for ordner in ("server", "kiosk", "eingabe", "web", "system"):
            r = subprocess.run(["grep", "-rliE", "youtube_?firefox|imFirefox|video_extern|youtube_auftrag", os.path.join(REPO, ordner),
                                "--include=*.py", "--include=*.js", "--include=*.json"], capture_output=True, text=True)
            self.assertEqual(r.stdout, "")


class KioskFenster(unittest.TestCase):
    """kiosk.py startet und beendet das Fenster - mit einem Ersatz-Programm statt Chromium."""
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-ytk-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        os.makedirs(os.path.join(self.ordner, "logs"))
        self.programm = os.path.join(self.ordner, "chromium")
        self.schreibe("exec python3 -c 'import time; time.sleep(60)' \"$@\"")
        alt, kiosk.chromium_programm = kiosk.chromium_programm, lambda: self.programm
        self.addCleanup(setattr, kiosk, "chromium_programm", alt)
        self.k = kiosk.Kiosk(self.ordner)
        self.k.regel_aktiv = False
        self.gemeldet = []
        self.k.server = lambda pfad, daten=None, timeout=5: self.gemeldet.append((pfad, daten)) or {}
        self.addCleanup(self.k.youtube_reste)

    def schreibe(self, zeile):
        with open(self.programm, "w") as f:
            f.write("#!/bin/sh\n%s\n" % zeile)
        os.chmod(self.programm, stat.S_IRWXU)

    def test_schalter_wie_in_der_probe(self):
        b = kiosk.youtube_befehl("/d/profil", kiosk.YT_SEITE + "#f=x")
        self.assertEqual(b[1:], ["--user-data-dir=/d/profil", "--no-first-run", "--kiosk", "--noerrdialogs",
                                 "--autoplay-policy=no-user-gesture-required", "--enable-logging=stderr", "--v=0",
                                 "--password-store=basic", kiosk.YT_SEITE + "#f=x"])

    def test_oeffnen_und_nur_das_gemeinte_schliessen(self):
        self.k.auftrag({"nr": 1, "art": "youtube", "url": kiosk.YT_SEITE + "#f=x", "fenster": 4})
        prozess = self.k.desktop_app
        self.assertIsNone(prozess.poll())
        self.k.auftrag({"nr": 2, "art": "youtube_zu", "fenster": 3})
        self.assertIsNone(prozess.poll())
        os.makedirs(self.k.yt_profil(), exist_ok=True)
        self.k.auftrag({"nr": 3, "art": "youtube_zu", "fenster": 4})
        self.assertIsNotNone(prozess.poll())
        self.assertFalse(os.path.exists(self.k.yt_profil()))
        self.assertEqual(self.gemeldet, [("/api/kiosk/youtube", {"fenster": 4, "von_selbst": False})])

    def test_fremde_adresse_wird_nie_geoeffnet(self):
        for url in ("https://www.youtube.com/", kiosk.YT_SEITE + ".boese", ""):
            self.k.auftrag({"nr": 1, "art": "youtube", "url": url, "fenster": 1})
            self.assertIsNone(self.k.desktop_app)
        self.assertEqual(len(self.gemeldet), 3)

    def test_absturz_wird_gemeldet_und_aufgeraeumt(self):
        self.schreibe("exit 7")
        self.k.starte_youtube(kiosk.YT_SEITE + "#f=x", 5)
        self.k.desktop_app.wait(5)
        self.k.youtube_aufpassen()
        self.assertEqual(self.gemeldet, [("/api/kiosk/youtube", {"fenster": 5, "von_selbst": True})])
        self.assertIsNone(self.k.desktop_app)

    def test_rest_nach_kiosk_absturz_auch_wenn_er_sich_wehrt(self):
        p = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print(1, flush=True); time.sleep(60)",
                              "--user-data-dir=" + self.k.yt_profil()], stdout=subprocess.PIPE)
        fremd = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "--user-data-dir=" + self.k.yt_profil() + "-anders"])
        self.addCleanup(p.stdout.close)
        self.addCleanup(fremd.wait)
        self.addCleanup(fremd.kill)
        p.stdout.readline()
        threading.Thread(target=p.wait, daemon=True).start()
        self.k.youtube_reste()
        self.assertEqual(kiosk.prozesse_mit_profil(self.k.yt_profil()), [])
        self.assertIsNone(fremd.poll(), "andere Profile bleiben unberührt")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port 8765 belegt (läuft make v3-lokal?)")
class ImBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-yt-")
        cls.hub = neuer_hub(cls.ordner, Uhr(NACHMITTAG))
        cls.hub.einstellungen_aendern(AUSWAHL)
        cls.server = web.baue_server(web.KioskHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "zeichnungen"), ("127.0.0.1", PORT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def setUp(self):
        self.hub.yt_fenster.beenden("neuer Test")
        try:
            os.remove(self.hub._pfad("youtube-stand.json"))
        except OSError:
            pass
        self.fehler = []

    def seite(self, adresse, skript=YT_ATTRAPPE, vorher=""):
        kontext = self.browser.new_context(viewport={"width": 1280, "height": 720})
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        if vorher:
            s.add_init_script(vorher)
        s.route("https://www.youtube.com/**", lambda r: r.fulfill(body=skript, content_type="text/javascript") if skript else r.abort())
        s.goto(adresse)
        return s

    def fenster(self, eintrag="aaaaaaaaaaa", **kw):
        self.assertTrue(self.hub.yt_fenster.starten("youtube", "Musik", eintrag)[0])
        f = self.hub.auftraege[-1]["url"].split("#", 1)[1]
        return self.seite("http://localhost:%d/yt-rahmen.html#%s" % (PORT, f), **kw)

    def spielt(self, s, video):
        s.wait_for_function("(v) => window.__yt && __yt.opt?.videoId === v && __yt.spieler.getPlayerState() === 1", arg=video)

    def medientaste(self, s, name):                                  # Playwright kennt diese Tasten nicht
        s.evaluate("(key) => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))", name)

    def warte(self, was, frist=6):
        ende = time.monotonic() + frist
        while time.monotonic() < ende:
            if was():
                return
            time.sleep(0.05)
        self.fail("kam nicht an")

    def post(self, kopf, pfad="/api/youtube/fenster"):
        a = urllib.request.Request(URL + pfad, data=json.dumps({"art": "stand"}).encode(), method="POST",
                                   headers=dict({"Content-Type": "application/json"}, **kopf))
        try:
            with urllib.request.urlopen(a) as r:
                return r.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_schluessel_gilt_nur_hier(self):
        self.hub.yt_fenster.starten("youtube", "Musik", "aaaaaaaaaaa")
        key, lokal = self.hub.yt_fenster.lauf["schluessel"], "http://localhost:%d" % PORT
        self.assertEqual(self.post({"X-FF-Token": key, "Origin": lokal}), 200)
        self.assertEqual(self.post({"X-FF-Token": key, "Origin": lokal, "X-FF-Profil": "p9"}), 409)
        self.assertEqual(self.post({"X-FF-Token": "falsch", "Origin": lokal}), 403)
        self.assertEqual(self.post({"X-FF-Token": key, "Origin": "https://www.youtube.com"}), 403)
        self.assertEqual(self.post({"X-FF-Token": key, "Origin": lokal}, "/api/zurueck"), 403)
        self.assertEqual(self.post({"X-FF-Token": self.hub.token, "Origin": lokal}), 403)
        self.hub.yt_fenster.schliessen("Test")
        self.assertEqual(self.post({"X-FF-Token": key, "Origin": lokal}), 403)
        with urllib.request.urlopen(URL + "/yt-rahmen.html") as a:
            seite = a.read().decode()
            self.assertIn("frame-ancestors 'none'", a.headers["Content-Security-Policy"])
            self.assertEqual(a.headers["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertNotIn(self.hub.token, seite)
        with urllib.request.urlopen(URL + "/") as a:
            self.assertNotIn("youtube", a.headers["Content-Security-Policy"])

    def test_liste_startet_das_fenster_und_kommt_wieder(self):
        s = self.seite(URL + "/")
        s.wait_for_selector(".kachel")
        s.evaluate("FernsehFranzi.zeige('youtube')")
        s.click(".kachel[data-id=youtube]")
        s.wait_for_selector(".yt-kategorie")
        s.keyboard.press("Enter")
        s.wait_for_selector(".yt-video")
        s.keyboard.press("Enter")
        s.wait_for_selector(".yt-deckel")
        self.warte(lambda: self.hub.yt_fenster.lauf)
        self.assertEqual(s.locator("iframe").count(), 0, "auf der Startseite läuft kein Player mehr")
        self.hub.yt_fenster.melden({"art": "zu", "stelle": 3})
        s.wait_for_selector(".yt-video.gewaehlt")
        self.assertIn("Letztes Lied", s.inner_text(".yt-video.gewaehlt"))
        s.keyboard.press("Enter")                                       # STOP, bevor das Fenster da ist
        self.warte(lambda: self.hub.yt_fenster.lauf)
        s.wait_for_timeout(300)
        s.keyboard.press("Escape")
        self.warte(lambda: not self.hub.yt_fenster.lauf)
        s.wait_for_selector(".yt-video")
        self.hub.yt_fenster.starten("youtube", "Musik", "aaaaaaaaaaa")
        s.evaluate("FernsehFranzi.zeige('youtube')")
        s.keyboard.press("Escape")                                      # Kategorien
        s.keyboard.press("Escape")                                      # Bereich zu -> „ort“ -> Fenster zu
        self.warte(lambda: not self.hub.yt_fenster.lauf)
        self.assertEqual(self.fehler, [])

    def test_ablauf_tasten_und_schutz(self):
        s = self.fenster()
        self.spielt(s, "aaaaaaaaaaa")
        self.assertEqual(s.evaluate("location.hash"), "", "der Schlüssel steht nicht mehr in der Adresse")
        self.assertEqual(s.evaluate("__yt.sichtbar"), "visible", "erst sichtbar, dann abspielen")
        v = s.evaluate("__yt.opt.playerVars")
        self.assertEqual([v[k] for k in ("controls", "disablekb", "rel", "fs")], [0, 1, 0, 0])
        self.assertNotIn("list", v)
        self.assertTrue(s.is_hidden("#karte"))
        # Schutz: überall liegt die Schicht, Fokus kommt zurück, keine Taste verlässt die Seite
        self.assertTrue(s.evaluate("[[5,5],[640,360],[1275,715],[60,690]].every(([x,y]) => document.elementFromPoint(x,y).id === 'schutz')"))
        self.assertEqual(s.evaluate("getComputedStyle(document.querySelector('iframe')).pointerEvents"), "none")
        s.evaluate("""() => { window.__durch = []; for (const a of ['contextmenu', 'click', 'mousedown', 'keydown', 'auxclick', 'wheel'])
            window.addEventListener(a, (e) => { if (!e.defaultPrevented) __durch.push(a + (e.key || '')); }, true);
            const alt = Event.prototype.preventDefault; window.__verhindert = [];
            Event.prototype.preventDefault = function () { __verhindert.push(this.type + (this.key || '')); return alt.call(this); }; }""")
        s.mouse.click(640, 360)
        s.mouse.click(640, 360, button="right")
        s.mouse.click(640, 360, button="middle")
        s.mouse.wheel(0, 100)
        for t in ("F12", "Control+l", "Control+t", "Control+n", "Control+Shift+I", "F6", "Tab", "ContextMenu", "ArrowUp"):
            s.keyboard.press(t)
        s.wait_for_timeout(100)
        verhindert = s.evaluate("__verhindert")
        for was in ("contextmenu", "pointerdown", "auxclick", "wheel", "keydownF12", "keydownl", "keydownt", "keydownn", "keydownI", "keydownF6", "keydownTab"):
            self.assertIn(was, verhindert)
        self.assertEqual(len(s.context.pages), 1)
        s.evaluate("document.querySelector('iframe').focus()")
        s.wait_for_function("() => document.activeElement.tagName !== 'IFRAME'", timeout=3000)
        self.assertEqual(s.evaluate("__yt.spieler.getPlayerState()"), 1, "Klicks tun nichts")
        # Pause: Player ausgeblendet statt überdeckt, eigene Karte; OK spielt weiter
        s.keyboard.press("Enter")
        s.wait_for_selector("#karte:not([hidden])")
        self.assertEqual(s.evaluate("getComputedStyle(document.querySelector('iframe')).visibility"), "hidden")
        self.assertIn("Erstes Lied", s.inner_text("#karte"))
        self.medientaste(s, "MediaPlay")
        s.wait_for_selector("#karte", state="hidden")
        # Spulen: zwei Drücke, ein Sprung; der Streifen liegt unter dem Bild, nicht darauf
        self.medientaste(s, "MediaFastForward")
        self.medientaste(s, "MediaFastForward")
        s.wait_for_function("() => __yt.befehle.includes('seek 40')")
        self.assertTrue(s.evaluate("""() => document.querySelector('iframe').getBoundingClientRect().bottom <=
            document.getElementById('leiste').getBoundingClientRect().top + 1"""))
        s.keyboard.press("0")
        s.wait_for_function("() => __yt.befehle.includes('seek 0')")
        # Zeitwarnung
        self.hub._warne("Noch 5 Minuten!")
        s.wait_for_function("() => document.getElementById('leiste').textContent.includes('Noch 5 Minuten!')")
        # Pfeil = nächstes Video, Ende = weiter in der Playlist, am Schluss zurück zur Liste
        s.keyboard.press("ArrowRight")
        self.spielt(s, "ccccccccccc")
        s.evaluate("__yt.spieler.ende()")
        self.spielt(s, "ddddddddddd")
        s.evaluate("__yt.spieler.ende()")
        self.spielt(s, "bbbbbbbbbbb")
        s.evaluate("__yt.spieler.ende()")
        self.warte(lambda: not self.hub.yt_fenster.lauf)
        self.assertEqual(self.hub.auftraege[-1]["art"], "youtube_zu")
        self.assertEqual(self.fehler, [])

    def test_stelle_merken_und_zurueck(self):
        s = self.fenster()
        self.spielt(s, "aaaaaaaaaaa")
        s.evaluate("__yt.t = 1500")
        s.keyboard.press("Escape")
        self.warte(lambda: not self.hub.yt_fenster.lauf)
        s = self.fenster()
        self.spielt(s, "aaaaaaaaaaa")
        self.assertEqual(s.evaluate("__yt.opt.playerVars.start"), 1500)
        self.assertIn("25:00", s.inner_text("#leiste"))

    def test_bewegungspause_haelt_an_und_macht_weiter(self):
        from datetime import timedelta
        s = self.fenster()
        self.spielt(s, "aaaaaaaaaaa")
        self.addCleanup(setattr, self.hub.familie, "pause_bis", None)
        self.hub.familie.pause_bis = self.hub.uhr() + timedelta(seconds=60)
        s.wait_for_function("() => document.getElementById('karte').textContent.includes('Bewegungspause') && __yt.spieler.getPlayerState() === 2")
        s.keyboard.press("Enter")
        self.assertEqual(s.evaluate("__yt.spieler.getPlayerState()"), 2)
        self.hub.familie.pause_bis = None
        s.wait_for_function("() => __yt.spieler.getPlayerState() === 1")
        self.assertTrue(s.is_hidden("#karte"))
        self.assertNotIn("destroy", s.evaluate("__yt.befehle"))

    def test_fehler_kindgerecht(self):
        s = self.fenster("PLabcdefghijk", vorher="window.__ffYtZeit = { weiter: 1500 };")
        self.spielt(s, "ccccccccccc")
        s.evaluate("__yt.spieler.fehler(150)")
        s.wait_for_selector("#karte:not([hidden])")
        self.assertIn("Gleich kommt das nächste", s.inner_text("#karte"))
        self.spielt(s, "ddddddddddd")                                    # von selbst weiter in der Playlist
        s.evaluate("__yt.t = 90")
        s.wait_for_timeout(1200)
        s.evaluate("__yt.spieler.fehler(5)")
        s.wait_for_function("() => document.getElementById('karte').textContent.includes('gerade nicht abspielen')")
        s.keyboard.press("Enter")                                       # nochmal, ab derselben Stelle
        self.spielt(s, "ddddddddddd")
        self.assertEqual(s.evaluate("__yt.opt.playerVars.start"), 90)

    def test_ohne_internet(self):
        s = self.fenster(skript=None)
        s.wait_for_function("() => document.getElementById('karte').textContent.includes('WLAN')")
        self.assertFalse(s.is_hidden("#karte"))
        s = self.fenster(vorher="window.__ffYtZeit = { puffern: 1000, aufgeben: 3000 };")
        self.spielt(s, "aaaaaaaaaaa")
        s.evaluate("__yt.spieler.getPlayerState = () => 3")
        s.evaluate("__yt.opt.events.onStateChange({ data: 3 })")
        s.wait_for_function("() => document.getElementById('leiste').textContent.includes('langsam')")
        s.wait_for_function("() => document.getElementById('karte').textContent.includes('WLAN') && !document.getElementById('karte').hidden")

    def test_pi3_kleiner_player_und_fenster_ohne_auftrag(self):
        self.hub.leistung = lambda: "pi3"
        self.addCleanup(delattr, self.hub, "leistung")
        alt = self.hub.youtube()
        self.addCleanup(self.hub.einstellungen_aendern, {"youtube": alt})
        self.hub.einstellungen_aendern({"youtube": dict(alt, auf_pi3=True)})
        s = self.fenster()
        self.spielt(s, "aaaaaaaaaaa")
        self.assertEqual(s.evaluate("(() => { const f = document.querySelector('iframe'), r = f.getBoundingClientRect(); return [f.clientWidth, f.clientHeight, r.width, r.height]; })()"),
                         [640, 360, 1280, 720])
        self.hub.yt_fenster.beenden("Test")                           # Server kennt es nicht mehr: Player weg, Fenster zu
        s.wait_for_function("() => document.getElementById('karte').textContent.includes('Bis gleich')")
        self.assertEqual(s.locator("iframe").count(), 0)

    def test_songbuch_einzelnes_video(self):
        s = self.seite("http://localhost:%d/yt-rahmen.html?v=eeeeeeeeeee" % PORT)
        self.spielt(s, "eeeeeeeeeee")
        s.keyboard.press("Enter")
        s.wait_for_selector("#karte:not([hidden])")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
