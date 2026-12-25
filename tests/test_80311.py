"""8.0.311: Joypad und Tastatur sind in RetroPie und fremden Apps frei von FernsehFranzi.

Die Sondertasten einer Tastatur (Zurück, Home, Suche, Menü) legt eingabe.py nur um, solange Franzis Startseite vorn ist -
im Kernel per EVIOCSKEYCODE_V2, ohne feste hwdb-Datei. In Spielen und Apps bekommen sie ihre eigene Belegung zurück."""
import os
import struct
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "eingabe"))

import eingabe  # noqa: E402

KEY = {"ESC": 1, "ENTER": 28, "A": 30, "BACK": 158, "HOMEPAGE": 172, "SEARCH": 217, "COMPOSE": 127,
       "F20": 190, "F21": 191, "F22": 192}
E = type("E", (), {"KEY_" + k: v for k, v in KEY.items()})


class Geraet:
    """Attrappe einer HID-Tastatur mit Kernel-Tastenbelegung (scancode -> keycode), bedient über ioctl."""
    def __init__(self, belegung):
        self.belegung = dict(belegung)
        self.reihenfolge = list(belegung)

    def ioctl(self, fd, nr, puffer, veraendern):
        flags, laenge, index, keycode, scancode = eingabe._KEYMAP.unpack(puffer)
        if nr == eingabe._EVIOCGKEYCODE_V2:
            if index >= len(self.reihenfolge):
                raise OSError(22, "Invalid argument")
            sc = self.reihenfolge[index]
            puffer[:] = eingabe._KEYMAP.pack(flags, len(sc), index, self.belegung[sc], sc)
        elif nr == eingabe._EVIOCSKEYCODE_V2:
            self.belegung[bytes(scancode[:laenge])] = keycode
        else:
            raise AssertionError(nr)


def sc(wert):
    return struct.pack("<I", wert)


IPAZZPORT = {sc(0x70029): KEY["ESC"], sc(0x70028): KEY["ENTER"], sc(0x70004): KEY["A"], sc(0xc0224): KEY["BACK"],
             sc(0xc0223): KEY["HOMEPAGE"], sc(0xc0221): KEY["SEARCH"], sc(0x70065): KEY["COMPOSE"]}


class Umleger(unittest.TestCase):
    def test_umlegen_und_zurueckgeben(self):
        g = Geraet(IPAZZPORT)
        u = eingabe.TastenUmleger(E, ioctl=g.ioctl)
        u.neu(3)
        u.stellen(True)                                       # Startseite vorn
        self.assertEqual(g.belegung[sc(0xc0224)], KEY["ESC"])
        self.assertEqual(g.belegung[sc(0xc0223)], KEY["F20"])
        self.assertEqual(g.belegung[sc(0xc0221)], KEY["F21"])
        self.assertEqual(g.belegung[sc(0x70065)], KEY["F22"])
        self.assertEqual(g.belegung[sc(0x70029)], KEY["ESC"])  # die echte Esc-Taste bleibt Esc
        u.stellen(False)                                      # Spiel / App: eigene Belegung
        self.assertEqual(g.belegung, IPAZZPORT)

    def test_alte_hwdb_umlegung_wird_erkannt(self):
        """Lief vorher die hwdb-Datei (oder ein früherer Lauf), ist Zurück schon Esc - im Spiel wird es wieder Zurück,
        die echte Esc-Taste aber nicht."""
        alt = dict(IPAZZPORT, **{})
        alt[sc(0xc0224)], alt[sc(0xc0223)], alt[sc(0xc0221)], alt[sc(0x70065)] = KEY["ESC"], KEY["F20"], KEY["F21"], KEY["F22"]
        g = Geraet(alt)
        u = eingabe.TastenUmleger(E, ioctl=g.ioctl)
        u.neu(3)
        u.stellen(False)
        self.assertEqual(g.belegung, IPAZZPORT)

    def test_neue_tastatur_bekommt_den_aktuellen_stand(self):
        g = Geraet(IPAZZPORT)
        u = eingabe.TastenUmleger(E, ioctl=g.ioctl)
        u.stellen(True)
        u.neu(4)                                              # Bluetooth-Tastatur wacht auf, während die Startseite vorn ist
        self.assertEqual(g.belegung[sc(0xc0224)], KEY["ESC"])

    def test_geraet_ohne_tastenbelegung_stoert_nicht(self):
        def ioctl(*_):
            raise OSError(22, "Invalid argument")
        u = eingabe.TastenUmleger(E, ioctl=ioctl)
        u.neu(5)
        u.stellen(True)
        u.stellen(False)
        u.weg(5)


class Frei(unittest.TestCase):
    def setUp(self):
        self.aus = []
        self.logik = eingabe.Logik(self.aus.append)

    def test_frei_in_retropie_und_apps(self):
        self.assertFalse(self.logik.frei())
        self.logik.neuer_status({"running": True, "aktuell": "games"})
        self.assertTrue(self.logik.frei())
        self.logik.neuer_status({"running": False, "aktuell": "prog-lmms", "app_extern": True})
        self.assertTrue(self.logik.frei())
        self.logik.neuer_status({"running": False, "aktuell": "plex", "aktuell_typ": "web"})
        self.assertFalse(self.logik.frei())                  # Webseiten laufen in Franzis Kiosk - Joypad bleibt Navigation

    def test_im_spiel_kein_controller_und_keine_tastatur(self):
        self.logik.neuer_status({"running": True, "aktuell": "games", "retroarch": True})
        for knopf in ("A", "B", "X", "Y", "START", "BACK", "GUIDE", "LB", "RB"):
            self.logik.pad_knopf(knopf, True, {knopf})
            self.logik.pad_knopf(knopf, False, set())
        for r in ("UP", "DOWN", "LEFT", "RIGHT"):
            self.logik.pad_richtung(r, gehalten={"BACK"}, neu=True)
            self.logik.pad_rechts(r)
            self.logik.pad_los(r)
        for taste in ("VOLUMEUP", "VOLUMEDOWN", "MUTE", "HOMEPAGE", "SEARCH", "COMPOSE", "F20", "F21", "F22"):
            self.logik.tastatur(taste)
        self.assertEqual(self.aus, [])

    def test_fernbedienung_beendet_das_spiel_weiter(self):
        self.logik.neuer_status({"running": True, "aktuell": "games", "retroarch": True})
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.logik.cec_los()
        self.assertEqual(self.aus, [("retroarch_beenden",)])

    def test_keine_controller_maus_mehr(self):
        quelle = open(os.path.join(REPO, "eingabe", "eingabe.py"), encoding="utf-8").read()
        self.assertNotIn('name="FernsehFranzi Maus"', quelle)
        self.assertFalse(hasattr(eingabe, "maus_schritt"))

    def test_nur_usb_und_bluetooth_tastaturen(self):
        ec = type("EC", (), {"BUS_USB": 3, "BUS_BLUETOOTH": 5, "EV_KEY": 1, "KEY_ENTER": 28, "KEY_VOLUMEUP": 115})

        class G:
            def __init__(self, name, bus):
                self.name, self.info = name, type("I", (), {"bustype": bus})

            def capabilities(self):
                return {1: [28]}
        self.assertTrue(eingabe.ist_tastatur(G("iPazzPort Bluetooth", 5), ec))
        self.assertFalse(eingabe.ist_tastatur(G("vc4-hdmi", 0x1e), ec))     # CEC des Kernels
        self.assertFalse(eingabe.ist_tastatur(G("FernsehFranzi Eingabe", 3), ec))


if __name__ == "__main__":
    unittest.main()
