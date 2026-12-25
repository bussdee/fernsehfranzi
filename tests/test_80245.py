"""8.0.245: Freie Programme (Tux Paint, KolourPaint, GCompris, Sonic Pi, LMMS …) als Kacheln - ab Werk aus, nur bekannte
Programme, Start in der bubblewrap-Sandbox (8.0.311: keine Controller-Maus mehr, Controller und Tastatur gehören der App), Rückkehr und Zeitkonto wie bei jeder Desktop-App."""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "eingabe"))
sys.path.insert(0, os.path.join(REPO, "kiosk"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import eingabe  # noqa: E402
import kiosk  # noqa: E402
from fernsehfranzi import katalog, programme  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402


class Katalog(unittest.TestCase):
    def test_vorgabe_aus_und_gueltig(self):
        eintraege = programme.katalog_eintraege()
        self.assertEqual({e["id"] for e in eintraege}, {"prog-" + p for p in programme.PROGRAMME})
        self.assertTrue(all(e["aktiv"] is False and e["eingabe"] == "maus" and e["zeit"] == "zaehlt" for e in eintraege))
        katalog.pruefe_katalog(katalog.VORGABE)
        for e in eintraege:
            self.assertIn(e["id"], katalog.NACHTRAEGLICH)

    def test_unbekanntes_programm_abgelehnt(self):
        falsch = dict(programme.katalog_eintraege()[0], start="programm:bash")
        with self.assertRaises(katalog.KatalogFehler):
            katalog.pruefe_katalog([falsch])


class Starten(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-prog-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        app = self.hub.app("prog-tuxpaint")
        self.assertIsNotNone(app, "Kachel wird beim ersten Start ergänzt")
        self.assertFalse(app["aktiv"])

    def test_aus_nicht_installiert_installiert(self):
        ok, text = self.hub.starte("prog-tuxpaint")
        self.assertFalse(ok)
        self.assertIn("ausgeschaltet", text)
        self.hub.app("prog-tuxpaint")["aktiv"] = True
        self.hub.programm_which = lambda name: None
        ok, text = self.hub.starte("prog-tuxpaint")
        self.assertFalse(ok)
        self.assertIn("nicht installiert", text)
        self.hub.programm_which = lambda name: "/usr/bin/" + name
        ok, _ = self.hub.starte("prog-tuxpaint")
        self.assertTrue(ok)
        auftrag = self.hub.auftraege[-1]
        self.assertEqual(auftrag["art"], "desktop")
        prog = auftrag["programm"]
        self.assertEqual(prog["argv"][0], "tuxpaint")
        self.assertTrue(os.path.isdir(os.path.join(prog["home"], "bilder")))
        self.assertIn(os.path.join(prog["home"], "bilder"), prog["argv"])
        self.assertTrue(self.hub.status()["app_extern"])        # 8.0.311: Controller und Tastatur gehören dem Programm
        self.hub.zurueck()
        self.assertFalse(self.hub.status()["app_extern"])
        self.assertEqual(self.hub.auftraege[-1]["art"], "startseite")

    def test_eltern_uebersicht(self):
        liste = programme.uebersicht(lambda name: "/usr/bin/x" if name == "lmms" else None)
        lmms = next(p for p in liste if p["id"] == "prog-lmms")
        self.assertTrue(lmms["installiert"])
        sonic = next(p for p in liste if p["id"] == "prog-sonicpi")
        self.assertFalse(sonic["installiert"])
        self.assertIn("pipewire-jack", sonic["befehl"])


class Suchpfad(unittest.TestCase):
    def test_usr_games(self):
        """8.0.246: systemd gibt dem Server kein /usr/games - GCompris & Co. liegen dort."""
        self.assertIn("/usr/games", programme.SUCHPFAD.split(":"))
        alt = os.environ.get("PATH")
        os.environ["PATH"] = "/usr/bin"
        try:
            self.assertEqual(programme.finde("sh"), "/usr/bin/sh")
        finally:
            os.environ["PATH"] = alt


class Sandbox(unittest.TestCase):
    def test_befehl(self):
        prog = programme.auftrag("tuxpaint", "/home/kind/fernsehfranzi-daten/programme/tuxpaint")
        b = kiosk.sandbox_befehl(prog, {"XDG_RUNTIME_DIR": "/run/user/1000", "WAYLAND_DISPLAY": "wayland-0"},
                                 gibt_es=lambda p: True)
        self.assertEqual(b[0], "bwrap")
        text = " ".join(b)
        for teil in ("--ro-bind / /", "--unshare-net", "--tmpfs /home", "--unsetenv DBUS_SESSION_BUS_ADDRESS",
                     "--bind /run/user/1000/wayland-0 /run/user/1000/wayland-0"):
            self.assertIn(teil, text)
        self.assertLess(b.index("--tmpfs"), b.index(prog["home"]), "eigener Ordner nach dem Verstecken von /home")
        self.assertEqual(b[b.index("--") + 1:], prog["argv"])

    @unittest.skipUnless(shutil.which("bwrap"), "bwrap fehlt")
    def test_echt_abgeschirmt(self):
        import subprocess
        home = tempfile.mkdtemp(prefix="ff-sb-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, home, True)
        prog = {"home": home, "argv": ["sh", "-c", "touch /usr/ff-test 2>/dev/null && echo SCHREIBT; "
                                       "touch $HOME/ok && echo HOME; ls -A /home | wc -l"], "kennungen": ["t"]}
        r = subprocess.run(kiosk.sandbox_befehl(prog, os.environ), capture_output=True, text=True, timeout=20)
        self.assertNotIn("SCHREIBT", r.stdout)
        self.assertIn("HOME", r.stdout)
        self.assertEqual(r.stdout.split()[-1], "1", "unter /home nur der eigene Ordner")


class Ton(unittest.TestCase):
    """8.0.248: Sonic Pi bekommt seinen Ton über pw-link an den aktuellen Ausgang."""
    def test_verbindungen(self):
        ziel = "alsa_output.platform-3f902000.hdmi.hdmi-stereo"
        ein = {ziel + ":playback_FL", ziel + ":playback_FR", "SuperCollider:in_1"}
        paare = kiosk.jack_verbindungen(["SuperCollider:out_2", "SuperCollider:out_1", "x:out_1"], ein, "SuperCollider:out_", ziel)
        self.assertEqual(paare, [("SuperCollider:out_1", ziel + ":playback_FL"), ("SuperCollider:out_2", ziel + ":playback_FR")])
        self.assertEqual(kiosk.jack_verbindungen(["SuperCollider:out_1"], ein, "SuperCollider:out_", "fehlt"), [])

    def test_standard_ausgang(self):
        class R:
            stdout = 'id 71, type PipeWire:Interface:Node\n  * node.name = "alsa_output.hdmi"\n    node.nick = "x"\n'
        self.assertEqual(kiosk.standard_ausgang(lambda *a, **k: R()), "alsa_output.hdmi")
        self.assertEqual(programme.auftrag("sonicpi", "/h")["jack_ausgaenge"], "SuperCollider:out_")


class AppFrei(unittest.TestCase):
    """8.0.311: läuft eine fremde App, wertet eingabe.py Controller und Tastatur nicht aus (keine Maus, keine Tasten)."""
    def test_controller_und_tastatur_gehoeren_der_app(self):
        aus = []
        logik = eingabe.Logik(aus.append)
        logik.neuer_status({"running": False, "aktuell": "prog-tuxpaint", "app_extern": True})
        logik.pad_knopf("A", True, {"A"})
        logik.pad_knopf("A", False, set())
        logik.pad_knopf("GUIDE", True, {"GUIDE"})
        logik.pad_richtung("UP", gehalten={"BACK"})
        logik.pad_richtung("LEFT", neu=True)
        logik.pad_rechts("UP")
        for taste in ("VOLUMEUP", "MUTE", "F20", "HOMEPAGE", "F22", "F22", "F22"):
            logik.tastatur(taste)
        self.assertEqual(aus, [])
        self.assertFalse(hasattr(eingabe, "maus_schritt"))
        logik.neuer_status({"running": False, "aktuell": None})
        logik.pad_knopf("A", True, {"A"})
        self.assertEqual(aus, [("taste", "ENTER")])

    def test_fernbedienung_bleibt_bei_franzi(self):
        aus = []
        logik = eingabe.Logik(aus.append)
        logik.neuer_status({"running": False, "aktuell": "prog-tuxpaint", "app_extern": True})
        logik.cec_druck(eingabe.CEC_EXIT)
        logik.cec_los()
        self.assertEqual(aus, [("server", "/api/zurueck", {})])


if __name__ == "__main__":
    unittest.main()


class YoutubePruefung(unittest.TestCase):
    """8.0.251: Mit YouTube dürfen das Prüfskript (nur www.google.com/js/th) und accounts.google.com durch die Sperre."""
    def lauf(self, domains):
        import json
        ordner = tempfile.mkdtemp(prefix="ff-rl-")
        self.addCleanup(shutil.rmtree, ordner, True)
        os.makedirs(os.path.join(ordner, "fernsehfranzi-daten"))
        with open(os.path.join(ordner, "fernsehfranzi-daten", "whitelist-richtlinie.json"), "w") as f:
            json.dump({"aktiv": True, "domains": domains}, f)
        quelle = open(os.path.join(REPO, "system", "richtlinie"), encoding="utf-8").read().replace("@HOME@", ordner)
        quelle = quelle.replace('"/etc/chromium/policies/managed/fernsehfranzi-whitelist.json"', repr(os.path.join(ordner, "r.json")))
        umgebung = {"__name__": "richtlinie_test"}
        exec(compile(quelle, "richtlinie", "exec"), umgebung)
        self.assertEqual(umgebung["main"](), 0)
        return json.load(open(os.path.join(ordner, "r.json")))["URLAllowlist"]

    def test_mit_und_ohne_youtube(self):
        mit = self.lauf(["www.youtube.com", "googlevideo.com", "www.google.com/search"])
        self.assertIn("www.google.com/js/th", mit)
        self.assertIn("accounts.google.com", mit)
        self.assertNotIn("www.google.com", mit)
        self.assertNotIn("www.google.com/search", mit, "Pfade aus der Wunschliste bleiben verboten")
        ohne = self.lauf(["klassenkiste.eu"])
        self.assertFalse([e for e in ohne if "google" in e])


class Beenden(unittest.TestCase):
    """8.0.252: Ein Programm, das SIGTERM abfängt, wird nach der Frist hart beendet (sonst schwarzer Bildschirm)."""
    def test_hart(self):
        import subprocess
        import time
        k = kiosk.Kiosk.__new__(kiosk.Kiosk)
        k.desktop_app = subprocess.Popen(["sh", "-c", "trap '' TERM; sleep 30"], start_new_session=True)
        k.desktop_modus, k.regel_aktiv = [], False
        time.sleep(0.3)
        t = time.monotonic()
        k.beende_desktop(frist_s=0.5)
        self.assertLess(time.monotonic() - t, 4)
        self.assertIsNone(k.desktop_app)


class MikroSchleife(unittest.TestCase):
    """8.0.272: Rückkopplung nach LMMS - Mikro->Lautsprecher-Verbindungen erkennen; LMMS fest auf PulseAudio."""
    def test_schleifen(self):
        text = ("alsa_input.usb-Jieli:capture_MONO\n  |-> alsa_output.platform-3f902000.hdmi.hdmi-stereo:playback_FL\n"
                "  |-> alsa_output.platform-3f902000.hdmi.hdmi-stereo:playback_FR\n  |-> Chromium input:input_MONO\n"
                "SuperCollider:out_1\n  |-> alsa_output.hdmi:playback_FL\n")
        self.assertEqual(kiosk.mikro_schleifen(text), [
            ("alsa_input.usb-Jieli:capture_MONO", "alsa_output.platform-3f902000.hdmi.hdmi-stereo:playback_FL"),
            ("alsa_input.usb-Jieli:capture_MONO", "alsa_output.platform-3f902000.hdmi.hdmi-stereo:playback_FR")])

    def test_lmms_einstellung(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            e = programme.auftrag("lmms", d)["einstellung"]
            self.assertFalse(kiosk.einstellung_setzen(d, e))                       # Datei fehlt: nichts tun
            with open(os.path.join(d, ".lmmsrc.xml"), "w") as f:
                f.write('<mixer hqaudio="0" audiodev="SDL (Simple DirectMedia Layer)" framesperaudiobuffer="256"/>')
            self.assertTrue(kiosk.einstellung_setzen(d, e))
            self.assertIn('audiodev="PulseAudio"', open(os.path.join(d, ".lmmsrc.xml")).read())
            self.assertFalse(kiosk.einstellung_setzen(d, e))                       # idempotent
