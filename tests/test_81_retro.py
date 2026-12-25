"""8.1: Retro-Spiele als eigener Bereich - Katalog mit Cache, Spielzeit je Spiel (Start/Ende-Erkennung), Weiter spielen,
Rekorde, Franzi reagiert, Auswahl der Eltern, Bereich am Fernseher (per Fernbedienung), ohne RetroPie aus.

Alles mit nachgebauten Spielelisten und ROM-Ordnern (``baue_retropie``), ohne echtes RetroPie.
Historie: entstanden mit dem Retro-Bereich (vor 8.1).
"""
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from datetime import datetime, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import kern, retro, sprueche, system as system_mod, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Attrappe, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ABEND = datetime(2026, 12, 22, 16, 0)
PIN = "482913"


def png(breite, hoehe, farbe, farbe2):
    """Kleines PNG ohne Bibliothek: Verlauf von farbe zu farbe2 mit Streifen (sieht aus wie ein Cover)."""
    zeilen = b""
    for y in range(hoehe):
        t = y / max(1, hoehe - 1)
        zeile = bytearray([0])
        for x in range(breite):
            streifen = 0.78 if (x // 16 + y // 16) % 2 else 1.0
            zeile += bytes(int((a + (b - a) * t) * streifen) for a, b in zip(farbe, farbe2))
        zeilen += bytes(zeile)
    kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0)
    stueck = lambda art, d: struct.pack(">I", len(d)) + art + d + struct.pack(">I", zlib.crc32(art + d) & 0xffffffff)   # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", kopf) + stueck(b"IDAT", zlib.compress(zeilen)) + stueck(b"IEND", b"")


SPIELE = {
    "snes": [("Sternenflitzer (Europe).sfc", "Sternenflitzer", (40, 90, 200), (220, 60, 140), True),
             ("Pixel-Ritter (Germany).sfc", "Pixel-Ritter", (30, 140, 80), (240, 200, 60), True),
             ("Kartoffel-Rallye (E) [!].smc", "Kartoffel-Rallye", (200, 80, 30), (250, 220, 120), True),
             ("Wolkenhuepfer.zip", "Wolkenhüpfer", (90, 170, 240), (255, 255, 255), True),
             ("Unbekannt ohne Bild.sfc", "Ohne Bild", None, None, True)],
    "nes": [("Burg der Raetsel (Germany).zip", "Burg der Rätsel", (90, 40, 120), (200, 150, 230), True),
            ("Turbo Igel.nes", "Turbo-Igel", (20, 60, 160), (60, 200, 255), True)],
    "gba": [("Zauberwald (Europe).gba", "Zauberwald", (20, 110, 60), (160, 240, 120), True)],
    "megadrive": [("Wasserschloss.md", None, None, None, False)],          # ohne Eintrag in der Spieleliste
}


def baue_retropie(wurzel, mit_es=True):
    """Nachgebautes RetroPie: roms/<system>/, gamelists/<system>/gamelist.xml, Bilder, es_systems.cfg."""
    roms, listen, bilder = (os.path.join(wurzel, x) for x in ("roms", "gamelists", "bilder"))
    for system, spiele in SPIELE.items():
        os.makedirs(os.path.join(roms, system), exist_ok=True)
        eintraege = []
        for i, (datei, name, f1, f2, in_liste) in enumerate(spiele):
            with open(os.path.join(roms, system, datei), "wb") as f:
                f.write(b"ROM")
            if not in_liste:
                continue
            bild = ""
            if f1:
                os.makedirs(os.path.join(bilder, system), exist_ok=True)
                bild = os.path.join(bilder, system, os.path.splitext(datei)[0] + "-image.png")
                with open(bild, "wb") as f:
                    f.write(png(96, 96, f1, f2))
            eintraege.append("<game><path>./%s</path><name>%s</name>%s%s<genre>Abenteuer</genre><releasedate>199%d0101T000000</releasedate>"
                             "<players>%d</players></game>" % (datei, name, "<image>%s</image>" % bild if bild else "",
                                                                "<favorite>true</favorite>" if name == "Turbo-Igel" else "", i, 1 + i % 2))
        if eintraege:
            os.makedirs(os.path.join(listen, system), exist_ok=True)
            with open(os.path.join(listen, system, "gamelist.xml"), "w", encoding="utf-8") as f:
                f.write('<?xml version="1.0"?>\n<gameList>%s\n<game><path>../../../etc/passwd</path><name>Böse</name></game></gameList>' % "".join(eintraege))
    with open(os.path.join(roms, "snes", "Sternenflitzer (Europe).srm"), "wb") as f:     # Batterie-Speicher: kein Spiel
        f.write(b"x")
    os.symlink(os.path.join(roms, "megadrive"), os.path.join(roms, "genesis"))             # wie RetroPie: genesis -> megadrive
    os.makedirs(os.path.join(roms, "retropie"))                                            # Menü, kein Spiel
    with open(os.path.join(roms, "retropie", "audiosettings.rp"), "w") as f:
        f.write("x")
    es = os.path.join(wurzel, "es_systems.cfg")
    if mit_es:
        with open(es, "w", encoding="utf-8") as f:
            f.write("<systemList>" + "".join(
                "<system><name>%s</name><fullname>%s</fullname><extension>%s</extension></system>" % x for x in (
                    ("snes", "Super Nintendo", ".sfc .smc .zip"), ("nes", "Nintendo Entertainment System", ".nes .zip"),
                    ("gba", "Game Boy Advance", ".gba .zip"), ("megadrive", "Sega Mega Drive", ".md .zip"),
                    ("genesis", "Sega Genesis", ".md .zip"), ("retropie", "RetroPie", ".rp .sh"))) + "</systemList>")
    return roms, listen, es


class MitRetroPie(unittest.TestCase):
    """Basis: Hub mit nachgebautem RetroPie (Pfade in kern/retro umgestellt)."""
    mit_es = True

    def setUp(self):
        self.wurzel = tempfile.mkdtemp(prefix="ff-retro81-")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.roms, self.listen, self.es = baue_retropie(self.wurzel, self.mit_es)
        alt = (kern.ROMS, kern.GAMELISTS, retro.ES_SYSTEME)
        kern.ROMS, kern.GAMELISTS, retro.ES_SYSTEME = self.roms, [self.listen], (self.es,)
        self.addCleanup(lambda: setattr(kern, "ROMS", alt[0]) or setattr(kern, "GAMELISTS", alt[1]) or setattr(retro, "ES_SYSTEME", alt[2]))
        self.uhr = Uhr(ABEND)
        self.ordner = os.path.join(self.wurzel, "daten")
        os.makedirs(self.ordner)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.laufend = None
        self.hub.system.retro_laufend = lambda roms: self.laufend

    def spielen(self, system, rom, minuten):
        """RetroPie läuft mit diesem Spiel - der Takt zählt alle 5 s."""
        self.hub.system.laeuft = True
        self.laufend = (system, rom)
        for _ in range(minuten * 12):
            self.uhr.weiter(5)
            self.hub.tick(5)

    def aufhoeren(self):
        self.hub.system.laeuft = False
        self.laufend = None
        self.uhr.weiter(5)
        self.hub.tick(5)


class Katalog(MitRetroPie):
    def test_systeme_spiele_und_namen(self):
        k = self.hub.retro_welt.katalog()
        self.assertEqual(sorted(k["systeme"]), ["gba", "megadrive", "nes", "snes"])   # genesis (Verweis) und retropie fehlen
        self.assertEqual(k["systeme"]["snes"]["name"], "Super Nintendo")
        self.assertEqual(k["systeme"]["snes"]["anzahl"], 5)
        self.assertNotIn("snes/Sternenflitzer (Europe).srm", k["spiele"])              # Batterie-Speicher ist kein Spiel
        self.assertEqual(k["spiele"]["megadrive/Wasserschloss.md"]["name"], "Wasserschloss")   # ohne Spieleliste: Name aus der Datei
        self.assertTrue(k["spiele"]["snes/Pixel-Ritter (Germany).sfc"]["bild"].endswith("-image.png"))
        self.assertFalse(any("passwd" in x for x in k["spiele"]))
        self.assertTrue(k["spiele"]["nes/Turbo Igel.nes"]["favorit"])

    def test_cache_liest_nur_bei_aenderung(self):
        gelesen = []
        echt = retro.lese_katalog
        retro.lese_katalog = lambda *a, **k: gelesen.append(1) or echt(*a, **k)
        self.addCleanup(setattr, retro, "lese_katalog", echt)
        rw = self.hub.retro_welt
        rw.katalog_cache.PRUEF_S = 0
        rw.katalog()
        rw.katalog()
        rw.bereich()
        self.assertEqual(len(gelesen), 1, "ohne Änderung nicht neu parsen")
        with open(os.path.join(self.roms, "gba", "Neu.gba"), "wb") as f:
            f.write(b"x")
        os.utime(os.path.join(self.roms, "gba"), (1, 1))                                 # Änderungszeit sicher anders
        self.assertIn("gba/Neu.gba", rw.katalog()["spiele"])
        self.assertEqual(len(gelesen), 2)

    def test_bild_nur_aus_der_spieleliste(self):
        rw = self.hub.retro_welt
        pfad, typ = rw.bild("snes/Pixel-Ritter (Germany).sfc")
        self.assertEqual(typ, "image/png")
        self.assertIsNone(rw.bild("snes/../../etc/passwd"))
        self.assertIsNone(rw.bild("snes/Unbekannt ohne Bild.sfc"))

    def test_start_nur_sichtbare_spiele_und_regeln(self):
        ok, _ = self.hub.retro_starten("nes", "../../../etc/passwd")
        self.assertFalse(ok)
        self.hub.retro_welt.eltern_speichern({"systeme_aus": ["gba"], "spiele_aus": ["nes/Turbo Igel.nes"], "lieblinge": []})
        ok, meldung = self.hub.retro_starten("nes", "Turbo Igel.nes")
        self.assertFalse(ok)
        self.assertIn("ausgeblendet", meldung)
        self.assertFalse(self.hub.retro_starten("gba", "Zauberwald (Europe).gba")[0])
        self.assertTrue(self.hub.retro_starten("snes", "Pixel-Ritter (Germany).sfc")[0])
        self.assertIn(("spiel", "start"), self.hub.system.aufrufe)
        self.assertEqual(self.hub.aktuell, "games")

    def test_start_ohne_zeit_geht_nicht(self):
        self.hub.gesperrt = {"text": "Pause!"}
        self.assertEqual(self.hub.retro_starten("snes", "Pixel-Ritter (Germany).sfc"), (False, "Pause!"))


class Spielzeit(MitRetroPie):
    def test_zaehlt_je_spiel_und_runde(self):
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 20)
        self.spielen("nes", "Turbo Igel.nes", 5)                       # Spiel gewechselt: neue Runde
        self.aufhoeren()
        stat = self.hub.retro_welt.spielzeit.schnappschuss()
        e = stat["spiele"]["snes/Sternenflitzer (Europe).sfc"]
        self.assertEqual(e["s"], 20 * 60)
        self.assertEqual(e["starts"], 1)
        self.assertEqual(e["laengste"], 20 * 60)
        self.assertEqual(stat["spiele"]["nes/Turbo Igel.nes"]["s"], 5 * 60)
        self.assertIsNone(stat["laufend"])
        self.assertEqual(stat["letzte"]["id"], "nes/Turbo Igel.nes")
        neu = neuer_hub(self.ordner, self.uhr)                           # überlebt einen Neustart
        self.assertEqual(neu.retro_welt.spielzeit.schnappschuss()["spiele"]["nes/Turbo Igel.nes"]["s"], 300)

    def test_symlink_system_zaehlt_beim_echten(self):
        self.spielen("genesis", "Wasserschloss.md", 1)
        self.assertIn("megadrive/Wasserschloss.md", self.hub.retro_welt.spielzeit.schnappschuss()["spiele"])

    def test_rekorde_und_bereich(self):
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 30)
        self.aufhoeren()
        self.uhr.weiter(3600)
        self.spielen("snes", "Pixel-Ritter (Germany).sfc", 10)
        self.aufhoeren()
        b = self.hub.retro_welt.bereich()
        self.assertTrue(b["da"])
        self.assertEqual(b["weiter"]["name"], "Pixel-Ritter")
        self.assertIn("Sternenflitzer", [x["name"] for x in b["zuletzt"]])
        self.assertEqual([x["name"] for x in b["lieblinge"]], ["Turbo-Igel"])            # Favorit aus EmulationStation
        rk = b["rekorde"]
        self.assertEqual(rk["heute_s"], 40 * 60)
        self.assertEqual(rk["liebling"]["name"], "Sternenflitzer")
        self.assertEqual(rk["laengste"]["s"], 30 * 60)
        self.assertEqual(rk["entdeckt"], 2)
        self.assertEqual(b["systeme"][0]["id"], "snes")                                  # meiste Spiele zuerst
        self.assertEqual(b["systeme"][0]["cover"], "snes/Sternenflitzer (Europe).sfc")   # Cover des meistgespielten

    def test_alte_tage_fallen_weg(self):
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 1)
        self.aufhoeren()
        self.uhr.weiter(70 * 86400)
        self.spielen("nes", "Turbo Igel.nes", 1)
        tage = self.hub.retro_welt.spielzeit.schnappschuss()["spiele"]["snes/Sternenflitzer (Europe).sfc"]["tage"]
        self.assertEqual(tage, {})

    def test_eltern_statistik(self):
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 15)
        self.aufhoeren()
        e = self.hub.retro_welt.eltern()
        st = e["statistik"]
        self.assertEqual(st["spiele"][0]["name"], "Sternenflitzer")
        self.assertEqual(st["spiele"][0]["heute_s"], 900)
        self.assertEqual(st["systeme"][0]["name"], "Super Nintendo")
        self.assertEqual(list(st["tage"].values())[-1], 900)
        self.assertEqual(len(e["spiele"]), 9)


class WeiterSpielen(MitRetroPie):
    def test_spielstand_nur_von_der_letzten_runde(self):
        rom = "Sternenflitzer (Europe).sfc"
        self.spielen("snes", rom, 5)
        self.aufhoeren()
        stand = os.path.join(self.roms, "snes", "Sternenflitzer (Europe).state")
        with open(stand, "wb") as f:
            f.write(b"S")
        ende = self.hub.retro_welt.spielzeit.ende_der_letzten_runde("snes/" + rom)
        os.utime(stand, (ende.timestamp(), ende.timestamp()))
        self.assertTrue(self.hub.retro_welt.bereich()["weiter"]["stand"])
        alt = ende - timedelta(days=2)                                     # Stand von früher: würde Fortschritt überschreiben
        os.utime(stand, (alt.timestamp(), alt.timestamp()))
        self.assertFalse(self.hub.retro_welt.bereich()["weiter"]["stand"])

    def test_stand_laden_wartet_auf_das_spiel(self):
        antworten = iter(["", "GET_STATUS CONTENTLESS", "GET_STATUS PLAYING snes,Sternenflitzer,crc32=1"])
        befehle = []
        self.assertTrue(retro.stand_laden(lambda: next(antworten), befehle.append, schlaf=lambda s: None))
        self.assertEqual(befehle[0], "LOAD_STATE")
        self.assertFalse(retro.stand_laden(lambda: "", befehle.append, versuche=3, schlaf=lambda s: None))

    def test_zurueck_sichert_den_spielstand(self):
        self.hub.system.laeuft = True
        self.hub.system.retroarch_an = True
        self.hub.zurueck()
        self.assertIn(("retroarch", "SAVE_STATE"), self.hub.system.aufrufe)
        self.assertIn(("retroarch", "QUIT"), self.hub.system.aufrufe)


class Franzi(MitRetroPie):
    def test_satz_und_gespraech(self):
        self.assertIsNone(self.hub.retro_welt.franzi_lage(self.uhr()))
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 20)
        self.aufhoeren()
        lage = self.hub.retro_welt.franzi_lage(self.uhr())
        self.assertEqual((lage["name"], lage["min"], lage["gerade"]), ("Sternenflitzer", 20, True))
        saetze = [t for _, t, _ in sprueche.kandidaten({}, self.uhr(), {"retro_heute": lage})]
        self.assertIn("Du warst heute 20 Minuten bei Sternenflitzer! 🎮", saetze)
        self.assertEqual(self.hub.franzi_welt._gespraech_lage_neu(self.uhr())["retro_heute"], {"name": "Sternenflitzer", "min": 20})
        self.hub.retro_welt.eltern_speichern({"franzi": False})
        self.assertIsNone(self.hub.retro_welt.franzi_lage(self.uhr()))

    def test_dauer_text(self):
        self.assertEqual(sprueche.dauer_text(1), "1 Minute")
        self.assertEqual(sprueche.dauer_text(60), "1 Stunde")
        self.assertEqual(sprueche.dauer_text(135), "2 Stunden und 15 Minuten")


class Eltern(MitRetroPie):
    def test_pruefung(self):
        for falsch in ({"systeme_aus": "snes"}, {"systeme_aus": ["../x"]}, {"lieblinge": ["x"] * 30}, {"rekorde": "ja"}, []):
            with self.assertRaises(ValueError, msg=falsch):
                self.hub.retro_welt.eltern_speichern(falsch)
        e = self.hub.retro_welt.eltern_speichern({"lieblinge": ["gba/Zauberwald (Europe).gba"], "rekorde": False})
        self.assertEqual(self.hub.einstellungen["retro"], e)
        b = self.hub.retro_welt.bereich()
        self.assertEqual([x["name"] for x in b["lieblinge"]], ["Zauberwald", "Turbo-Igel"])
        self.assertIsNone(b["rekorde"])


class OhneRetroPie(unittest.TestCase):
    def test_bereich_aus(self):
        wurzel = tempfile.mkdtemp(prefix="ff-retro81-ohne-")
        self.addCleanup(shutil.rmtree, wurzel, True)
        alt = (kern.ROMS, kern.GAMELISTS, retro.ES_SYSTEME)
        kern.ROMS, kern.GAMELISTS, retro.ES_SYSTEME = os.path.join(wurzel, "fehlt"), [os.path.join(wurzel, "auch")], (os.path.join(wurzel, "es"),)
        self.addCleanup(lambda: setattr(kern, "ROMS", alt[0]) or setattr(kern, "GAMELISTS", alt[1]) or setattr(retro, "ES_SYSTEME", alt[2]))
        hub = neuer_hub(wurzel, Uhr(ABEND))
        self.assertEqual(hub.retro_welt.bereich(), {"da": False})
        self.assertEqual(hub.retro_spiele(), [])
        hub.tick(5)                                                         # Takt läuft ohne Fehler


class Erkennung(unittest.TestCase):
    """system.retro_laufend: runcommand.info + laufender Emulator (aus /proc), ohne Prozessstart."""

    def test_aus_runcommand_info(self):
        wurzel = tempfile.mkdtemp(prefix="ff-retro81-proc-")
        self.addCleanup(shutil.rmtree, wurzel, True)
        proc, roms = os.path.join(wurzel, "proc"), os.path.join(wurzel, "roms")
        os.makedirs(os.path.join(proc, "123"))
        with open(os.path.join(proc, "123", "comm"), "w") as f:
            f.write("bash\n")
        info = os.path.join(wurzel, "runcommand.info")
        with open(info, "w") as f:
            f.write("snes\nlr-snes9x\n%s/snes/Spiel (E).sfc\n/opt/retroarch ...\n" % roms)
        s = system_mod.System()
        s.PROC, s.RUNCOMMAND_INFO = proc, info
        self.assertIsNone(s.retro_laufend(roms), "ohne Emulator läuft kein Spiel (Datei bleibt nach dem Spiel liegen)")
        os.makedirs(os.path.join(proc, "456"))
        with open(os.path.join(proc, "456", "comm"), "w") as f:
            f.write("retroarch\n")
        self.assertEqual(s.retro_laufend(roms), ("snes", "Spiel (E).sfc"))
        with open(info, "w") as f:
            f.write("snes\nlr\n/etc/passwd\nx\n")
        self.assertIsNone(s.retro_laufend(roms))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(MitRetroPie):
    def setUp(self):
        super().setUp()
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 25)
        self.aufhoeren()
        self.spielen("nes", "Burg der Raetsel (Germany).zip", 12)
        self.aufhoeren()
        self.hub.system.laeuft = False
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_bereich_mit_fernbedienung(self):
        bilder = os.path.join(REPO, ".local", "bildschirm")
        os.makedirs(bilder, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/")
            s.wait_for_selector(".kachel")
            s.locator("[data-id=ordner-spiele]").click()                      # v9: Retro steht im Bereich Spiele
            s.wait_for_selector("[data-id=ordner-retro]")
            s.wait_for_timeout(1500)
            s.screenshot(path=os.path.join(bilder, "retro-zuhause.png"))
            s.locator("[data-id=ordner-retro]").click()
            s.wait_for_selector(".zeile-kacheln.retro-oben")
            titel = s.locator(".reihe-titel").all_inner_texts()
            self.assertEqual([t.upper() for t in titel][:4], [x.upper() for x in ("Weiter spielen", "Lieblingsspiele", "Zuletzt gespielt", "Konsolen")])
            self.assertIn("Burg der Rätsel", s.inner_text(".retro-oben"))
            s.wait_for_function("() => [...document.querySelectorAll('.retro-cover img.cover')].some((i) => i.complete && i.naturalWidth > 0)")
            s.wait_for_timeout(1500)                                         # Kacheln gleiten herein
            s.screenshot(path=os.path.join(bilder, "retro-bereich.png"))
            # Pfeile = Navigation: runter bis „Konsolen“, OK öffnet Super Nintendo, STOP zurück
            for _ in range(3):
                s.keyboard.press("ArrowDown")
            self.assertEqual(s.inner_text("#held-name"), "Super Nintendo")
            s.keyboard.press("Enter")
            s.wait_for_function("() => document.querySelectorAll('[data-id^=\"retro:snes/\"]').length === 5")
            self.assertIn("Super Nintendo", s.inner_text("#pfad"))
            s.wait_for_timeout(1500)
            s.screenshot(path=os.path.join(bilder, "retro-konsole.png"))
            s.keyboard.press("Escape")
            s.wait_for_selector(".zeile-kacheln.retro-oben")
            self.assertEqual(s.inner_text("#held-name"), "Super Nintendo", "Fokus wieder auf der Konsole")
            # Rekorde
            for _ in range(3):
                s.keyboard.press("ArrowUp")
            s.keyboard.press("ArrowRight")
            self.assertEqual(s.inner_text("#held-name"), "Meine Rekorde")
            s.keyboard.press("Enter")
            s.wait_for_selector(".rr-raster")
            self.assertIn("Sternenflitzer", s.inner_text(".rr-raster"))
            s.wait_for_timeout(300)
            s.screenshot(path=os.path.join(bilder, "retro-rekorde.png"))
            s.keyboard.press("Escape")
            s.wait_for_selector(".rr-raster", state="detached")
            # Weiter spielen startet das Spiel direkt
            s.keyboard.press("ArrowLeft")
            s.keyboard.press("Enter")
            s.wait_for_function("() => document.getElementById('hinweis').textContent.includes('geht')")
            self.assertIn(("spiel", "start"), self.hub.system.aufrufe)
            self.assertEqual(fehler, [])
            b.close()


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class ElternSeite(MitRetroPie):
    def test_auswahl_und_statistik(self):
        self.spielen("snes", "Sternenflitzer (Europe).sfc", 25)
        self.aufhoeren()
        self.spielen("gba", "Zauberwald (Europe).gba", 8)
        self.aufhoeren()
        self.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        bilder = os.path.join(REPO, ".local", "bildschirm")
        os.makedirs(bilder, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page(viewport={"width": 1600, "height": 900})
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto("http://127.0.0.1:%d/" % server.server_address[1])
            s.fill(".eh-pin", PIN)
            s.click("text=Anmelden")
            s.wait_for_selector(".eh-leiste")
            s.evaluate("location.hash = '#spiele/retro'")
            s.wait_for_selector("text=Je Spiel (meiste Zeit in 30 Tagen zuerst)")
            self.assertIn("Sternenflitzer", s.inner_text("main"))
            # Konsole ausblenden: gespeichert und am Fernseher weg
            gba = s.locator("details.eh-mehr", has_text="Game Boy Advance").first
            gba.locator("summary").click()
            gba.locator(".eh-zeile input.eh-schalter").first.click()
            s.wait_for_function("() => document.querySelector('.eh-meldung')?.textContent.includes('Gespeichert')")
            self.assertEqual(self.hub.einstellungen["retro"]["systeme_aus"], ["gba"])
            self.assertNotIn("gba", [x["id"] for x in self.hub.retro_welt.bereich()["systeme"]])
            s.locator("text=Spielzeit je Spiel").first.scroll_into_view_if_needed()
            s.wait_for_timeout(300)
            s.screenshot(path=os.path.join(bilder, "retro-eltern.png"))
            s.locator("text=Je Spiel (meiste Zeit in 30 Tagen zuerst)").first.scroll_into_view_if_needed()
            s.mouse.wheel(0, 250)
            s.wait_for_timeout(300)
            s.screenshot(path=os.path.join(bilder, "retro-eltern-statistik.png"))
            s.evaluate("location.hash = '#statistik'")
            s.wait_for_selector("text=Minuten je Tag (14 Tage)")
            self.assertEqual(fehler, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
