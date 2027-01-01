"""eingabe/eingabe.py: Entscheidungslogik für Fernbedienung und Controller (ohne Geräte, mit Testuhr)."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "eingabe"))

import eingabe  # noqa: E402


class Uhr:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


class Logik(unittest.TestCase):
    def setUp(self):
        self.aktionen, self.uhr = [], Uhr()
        self.logik = eingabe.Logik(self.aktionen.append, uhr=self.uhr)

    def lage(self, **status):
        self.logik.status = dict({"running": False, "aktuell": None}, **status)

    def test_pfeile_und_ok_werden_tasten(self):
        self.logik.cec_druck(0x01)
        self.logik.cec_los()
        self.logik.cec_druck(0x00)
        self.assertEqual(self.aktionen, [("halte", "UP"), ("loslassen",), ("halte", "ENTER")])

    def test_exit_kurz_auf_startseite_ist_escape(self):
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.uhr.t += 0.3
        self.logik.cec_los()
        self.assertEqual(self.aktionen, [("taste", "ESC")])

    def test_exit_kurz_auf_webseite_zum_launcher(self):
        """Wie in 2.x: EXIT in Plex führt zur Startseite (21.11.: „Exit funktioniert in Plex nicht“)."""
        self.lage(aktuell="plex", aktuell_typ="web")
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.logik.cec_los()
        self.assertEqual(self.aktionen, [("server", "/api/zurueck", {})])

    def test_exit_lang_zur_startseite_auch_ohne_loslassen(self):
        self.lage(aktuell="plex", aktuell_typ="web")
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.uhr.t += 1.0
        self.logik.takt()
        self.assertEqual(self.aktionen, [])
        self.uhr.t += 0.6
        self.logik.takt()
        self.assertEqual(self.aktionen, [("server", "/api/zurueck", {})])
        self.logik.cec_los()                       # spätes Loslassen löst nichts zusätzlich aus
        self.assertEqual(len(self.aktionen), 1)

    def test_exit_in_retroarch_beendet_das_spiel(self):
        self.lage(running=True, retroarch=True, aktuell="games")
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.logik.cec_los()
        self.assertEqual(self.aktionen, [("retroarch_beenden",)])

    def test_amiberry_zaehlt_als_laufendes_spiel(self):
        class Ergebnis:
            def __init__(self, code): self.returncode = code
        aufrufe = []
        def lauf(befehl, **_):
            aufrufe.append(befehl)
            return Ergebnis(0 if befehl[-1] == "amiberry" else 1)
        self.assertTrue(eingabe.emulator_laeuft(lauf))
        self.assertIn(["pgrep", "-x", "amiberry"], aufrufe)
        self.assertFalse(eingabe.emulator_laeuft(lambda befehl, **_: Ergebnis(1)))

    def test_exit_in_emulationstation_zur_startseite(self):
        self.lage(running=True, retroarch=False, aktuell="games")
        self.logik.cec_druck(eingabe.CEC_EXIT)
        self.logik.cec_los()
        self.assertEqual(self.aktionen, [("server", "/api/zurueck", {})])

    def test_gelb_und_pfeile_regeln_die_lautstaerke(self):
        self.logik.cec_druck(eingabe.CEC_GELB)
        self.logik.cec_druck(0x01)
        self.logik.cec_druck(0x02)
        self.uhr.t += 5                                    # nach 4 s wieder normale Pfeile
        self.logik.cec_druck(0x01)
        self.assertEqual(self.aktionen, [("server", "/api/lautstaerke", {"richtung": "lauter"}),
                                         ("server", "/api/lautstaerke", {"richtung": "lauter"}),
                                         ("server", "/api/lautstaerke", {"richtung": "leiser"}),
                                         ("halte", "UP")])

    def test_tastatur_sondertasten(self):
        for n in ("VOLUMEUP", "VOLUMEDOWN", "MUTE", "F20", "F22", "F22", "F22"):   # 8.0.217: Menü dreimal = Eltern
            self.logik.tastatur(n)
        self.assertEqual(self.aktionen, [("server", "/api/lautstaerke", {"richtung": "lauter"}),
                                         ("server", "/api/lautstaerke", {"richtung": "leiser"}),
                                         ("server", "/api/lautstaerke", {"richtung": "stumm"}),
                                         ("server", "/api/zurueck", {}),
                                         ("server", "/api/zurueck", {"eltern": True})])

    def test_menue_taste_einmal_tut_nichts(self):
        self.logik.tastatur("F22")
        self.assertEqual(self.aktionen, [])

    def test_tastatur_in_retropie_ganz_frei(self):
        """8.0.311: in RetroPie (Spiel und Spieleliste) gehört die Tastatur dem Programm - auch Home und Lautstärke."""
        for retroarch in (True, False):
            self.lage(running=True, retroarch=retroarch)
            for taste in ("F20", "HOMEPAGE", "VOLUMEUP", "MUTE", "F22", "F22", "F22", "F21"):
                self.logik.tastatur(taste)
        self.assertEqual(self.aktionen, [])

    def test_tastatur_auf_der_startseite_auch_ohne_umlegung(self):
        self.logik.tastatur("HOMEPAGE")
        for _ in range(3):
            self.logik.tastatur("COMPOSE")
        self.assertEqual(self.aktionen, [("server", "/api/zurueck", {}), ("server", "/api/zurueck", {"eltern": True})])

    def test_keine_feste_tasten_umlegung_mehr(self):
        """8.0.311: die hwdb-Datei ist weg, eingabe.py legt nur auf Franzis Seiten um."""
        self.assertFalse(os.path.exists(os.path.join(REPO, "system", "udev", "90-fernsehfranzi-tastatur.hwdb")))
        with open(os.path.join(REPO, "install", "install.sh"), encoding="utf-8") as f:
            self.assertNotIn("hwdb", f.read())

    def test_labwc_kiosk_ohne_tastenkuerzel(self):
        import xml.etree.ElementTree as ET
        ns = {"o": "http://openbox.org/3.4/rc"}
        wurzel = ET.parse(os.path.join(REPO, "system", "labwc", "rc.xml")).getroot()
        tasten = wurzel.findall("o:keyboard/o:keybind", ns)
        self.assertIsNone(wurzel.find("o:keyboard/o:default", ns), "keine eingebauten Kürzel (Terminal!)")
        self.assertEqual([k.get("key") for k in tasten], ["C-A-S-F12"])
        self.assertEqual([a.get("name") for a in tasten[0]], ["Reconfigure"])
        menue = ET.parse(os.path.join(REPO, "system", "labwc", "menu.xml")).getroot()
        self.assertEqual([len(m) for m in menue], [0, 0, 0])

    def test_controller_back_und_pfeile_lautstaerke(self):
        self.logik.pad_richtung("UP", gehalten={"BACK"})
        self.logik.pad_richtung("UP")
        self.assertEqual(self.aktionen, [("server", "/api/lautstaerke", {"richtung": "lauter"}), ("taste", "UP")])

    def test_benachrichtigungen_nur_auf_eigenen_seiten(self):
        """v9: INFO am Fernseher und BACK+Y am Controller öffnen das Center; in Retro und fremden Programmen passiert nichts."""
        self.logik.cec_druck(eingabe.CEC_INFO)
        self.logik.pad_knopf("Y", True, {"BACK", "Y"})
        self.assertEqual(self.aktionen, [("taste", "F9"), ("taste", "F9")])
        self.aktionen.clear()
        self.lage(running=True, retroarch=True, aktuell="games")
        self.logik.cec_druck(eingabe.CEC_INFO)
        self.assertEqual(self.aktionen, [])

    def test_farbtasten(self):
        self.logik.cec_druck(eingabe.CEC_ROT)
        self.logik.cec_druck(eingabe.CEC_GRUEN)
        self.logik.cec_druck(eingabe.CEC_BLAU)
        self.assertEqual(self.aktionen, [("server", "/api/audio", {"ziel": "hdmi"}),
                                         ("server", "/api/audio", {"ziel": "klinke"}),
                                         ("server", "/api/kind-foto", {})])          # 8.0.18: BLAU = Foto

    def test_gelb_dann_blau_ist_kein_elternbereich(self):
        """8.0.217: GELB + BLAU war für das Kind zu leicht zu finden - jetzt nur noch lauter und Foto."""
        self.logik.cec_druck(eingabe.CEC_GELB)
        self.logik.cec_druck(eingabe.CEC_BLAU)
        self.assertNotIn(("server", "/api/zurueck", {"eltern": True}), self.aktionen)

    def test_pfeilfolge_ist_elternbereich(self):
        """8.0.33: ↑ ↓ ↑ ↓ ← → ← → in 5 s = Elternbereich; Pfeile bleiben Navigation; zu langsam/falsch = nichts."""
        eltern = ("server", "/api/zurueck", {"eltern": True})
        for code in eingabe.ELTERN_FOLGE:
            self.logik.cec_druck(code); self.logik.cec_los(); self.uhr.t += 0.4
        self.assertEqual(self.aktionen.count(eltern), 1)
        self.assertEqual(sum(1 for a in self.aktionen if a[0] == "halte"), 8)        # alle Pfeile kamen als Tasten an
        self.aktionen.clear()
        for code in eingabe.ELTERN_FOLGE:                                             # zu langsam
            self.logik.cec_druck(code); self.uhr.t += 1.0
        self.assertNotIn(eltern, self.aktionen)
        for code in (0x01, 0x02, 0x00) + eingabe.ELTERN_FOLGE[2:]:                    # OK dazwischen bricht ab
            self.logik.cec_druck(code)
        self.assertNotIn(eltern, self.aktionen)
        for code in (0x03, 0x03) + eingabe.ELTERN_FOLGE:                              # Vorlauf stört nicht
            self.logik.cec_druck(code)
        self.assertEqual(self.aktionen.count(eltern), 1)

    def test_farbtasten_ohne_farben_echo(self):
        """8.1: Farben-Echo ist weg - ROT/GRÜN haben in Spielen wieder ihre normale Aufgabe (Tonausgang)."""
        self.lage(aktuell="spiel-echo", aktuell_typ="spiel")
        self.logik.cec_druck(eingabe.CEC_ROT)
        self.assertNotIn(("taste", "F9"), self.aktionen)

    def test_controller_im_hub(self):
        self.logik.pad_knopf("A", True, {"A"})
        self.logik.pad_knopf("A", False, set())
        self.logik.pad_knopf("B", True, {"B"})
        self.logik.pad_richtung("LEFT")
        self.logik.pad_knopf("RB", True, {"RB"})
        self.assertEqual(self.aktionen, [("taste", "ENTER"), ("taste", "ESC"), ("taste", "LEFT"),
                                         ("taste", "FASTFORWARD")])

    def test_jump_and_run_controller_haelt_und_laesst_los(self):
        """8.0.151: In „Franzi hüpft“ meldet der Controller Halten (F16) und Loslassen (F15) von ← →, A los = F17."""
        self.lage(aktuell="spiel-huepfen")
        self.logik.pad_richtung("RIGHT", neu=True)
        self.logik.pad_richtung("RIGHT")                  # Wiederholung beim Halten: ohne Marke
        self.logik.pad_los("RIGHT")
        self.logik.pad_richtung("UP", neu=True)           # ↑ ↓ bleiben wie bisher
        self.logik.pad_los("UP")
        self.logik.pad_knopf("A", True, {"A"})
        self.logik.pad_knopf("A", False, set())
        self.assertEqual(self.aktionen, [("taste", "F16"), ("taste", "RIGHT"), ("taste", "RIGHT"), ("taste", "F15"),
                                         ("taste", "UP"), ("taste", "ENTER"), ("taste", "F17")])

    def test_joypad_haelt_in_jedem_spiel_alle_richtungen(self):
        """Joypad überall: In jedem Spiel der Startseite melden F16/F15 Halten und Loslassen - alle vier Richtungen."""
        self.lage(aktuell="spiel-keks")
        self.logik.pad_richtung("LEFT", neu=True)
        self.logik.pad_richtung("LEFT")
        self.logik.pad_los("LEFT")
        self.logik.pad_richtung("UP", neu=True)
        self.logik.pad_los("UP")
        self.logik.pad_knopf("A", False, set())                 # A los: nur im Jump'n'Run eine Marke
        self.assertEqual(self.aktionen, [("taste", "F16"), ("taste", "LEFT"), ("taste", "LEFT"), ("taste", "F15"),
                                         ("taste", "F16"), ("taste", "UP"), ("taste", "F15")])

    def test_joypad_knoepfe_einheitlich(self):
        """A = OK, B = zurück, X = Leertaste, Y = M, Start = P (Pause), LB/RB = spulen."""
        for knopf in ("A", "B", "X", "Y", "START", "LB", "RB"):
            self.logik.pad_knopf(knopf, True, {knopf})
        self.assertEqual([a[1] for a in self.aktionen], ["ENTER", "ESC", "SPACE", "M", "P", "REWIND", "FASTFORWARD"])

    def test_ausserhalb_der_spiele_keine_marken(self):
        for lage in ({"aktuell": None}, {"aktuell": "plex", "aktuell_typ": "web"},
                     {"aktuell": "spiel-keks", "running": True}, {"aktuell": "spiel-huepfen", "running": True}):
            self.aktionen.clear()
            self.lage(**lage)
            self.logik.pad_richtung("LEFT", neu=True)
            self.logik.pad_los("LEFT")
            self.logik.pad_knopf("A", False, set())
            self.assertNotIn(("taste", "F16"), self.aktionen)
            self.assertNotIn(("taste", "F15"), self.aktionen)
        self.aktionen.clear()
        self.lage(aktuell="spiel-huepfen")
        self.logik.pad_richtung("LEFT", spieler=2, neu=True)   # zweiter Controller: nichts Neues
        self.assertEqual(self.aktionen, [("taste", "A")])

    def test_xbox_taste_in_der_spieleliste_bleibt_bei_retropie(self):
        self.lage(running=True, retroarch=False, aktuell="games")       # 8.0.311: zurück nur noch mit EXIT
        self.logik.pad_knopf("GUIDE", True, {"GUIDE"})
        self.logik.pad_richtung("UP", gehalten={"BACK"})
        self.assertEqual(self.aktionen, [])

    def test_controller_in_retropie_bleibt_nativ(self):
        self.lage(running=True, retroarch=True, aktuell="games")
        self.logik.pad_knopf("A", True, {"A"})
        self.logik.pad_richtung("UP")
        self.logik.pad_knopf("GUIDE", True, {"GUIDE"})   # Guide ist dort Hotkey-Taste (Guide+Start)
        self.assertEqual(self.aktionen, [])

    def test_guide_im_hub_zur_startseite(self):
        self.lage(aktuell="plex", aktuell_typ="web")
        self.logik.pad_knopf("GUIDE", True, {"GUIDE"})
        self.assertEqual(self.aktionen, [("server", "/api/zurueck", {})])

    def test_back_allein_tut_nichts(self):
        self.logik.pad_knopf("BACK", True, {"BACK"})
        self.logik.pad_knopf("START", True, {"BACK", "START"})
        self.assertEqual(self.aktionen, [])

    def test_back_kurz_allein_ist_sprechtaste(self):
        """8.0.286: BACK kurz und allein = F8 (Sprachsteuerung); mit START, ↑ ↓ oder zu lang nicht."""
        self.logik.pad_knopf("BACK", True, {"BACK"})
        self.uhr.t += 0.3
        self.logik.pad_knopf("BACK", False, set())
        self.assertEqual(self.aktionen, [("taste", "F8")])
        del self.aktionen[:]
        self.logik.pad_knopf("BACK", True, {"BACK"})
        self.logik.pad_knopf("START", True, {"BACK", "START"})
        self.logik.pad_knopf("START", False, {"BACK"})
        self.logik.pad_knopf("BACK", False, set())
        self.logik.pad_knopf("BACK", True, {"BACK"})
        self.logik.pad_richtung("UP", gehalten={"BACK"})
        self.logik.pad_knopf("BACK", False, set())
        self.logik.pad_knopf("BACK", True, {"BACK"})
        self.uhr.t += 2
        self.logik.pad_knopf("BACK", False, set())
        self.assertNotIn(("taste", "F8"), self.aktionen)

    def test_fernseher_aus_nur_bei_neuem_befehl(self):
        self.logik.neuer_status({"running": False, "cec": {"nr": 3, "befehl": "standby"}})
        self.assertEqual(self.aktionen, [], "alter Befehl beim Start wird nicht wiederholt")
        self.logik.neuer_status({"running": False, "cec": {"nr": 4, "befehl": "standby"}})
        self.logik.neuer_status({"running": False, "cec": {"nr": 4, "befehl": "standby"}})
        self.assertEqual(self.aktionen, [("cec", "standby")])
        self.logik.neuer_status({"running": False, "cec": {"nr": 5, "befehl": "an"}})      # 3.5: Wecker
        self.assertEqual(self.aktionen[-1], ("cec", "an"))

    def test_zweiter_controller(self):
        self.logik.pad_richtung("UP", spieler=2)
        self.logik.pad_knopf("A", True, {"A"}, spieler=2)
        self.logik.pad_knopf("B", True, {"B"}, spieler=2)
        self.logik.pad_knopf("GUIDE", True, {"GUIDE"}, spieler=2)
        self.assertEqual(self.aktionen, [("taste", "W"), ("taste", "F"), ("taste", "G"),
                                         ("server", "/api/zurueck", {})])

    def test_cec_zeilen(self):
        self.assertEqual(eingabe.DRUCK.search("TRAFFIC: [ 1234] >> 04:44:0d").group(1), "0d")
        self.assertTrue(eingabe.LOS.search("TRAFFIC: [ 1300] >> 04:45"))



class CecZustand(unittest.TestCase):
    """6.1: Fernseher aus/an mit Abfrage des Zustands ("pow 0") - ohne echtes CEC."""

    def ausgabe(self, antworten):
        import threading
        a = eingabe.Ausgabe.__new__(eingabe.Ausgabe)
        a.strom, a.strom_neu, a.cec_pruefung = None, threading.Event(), False
        befehle, gemeldet = [], []

        class Stdin:
            def write(self, text):
                befehle.append(text.strip())
                if text.strip() == "pow 0":
                    a.strom_gemeldet(antworten.pop(0))

            def flush(self):
                pass

        a.cec_client = type("C", (), {"stdin": Stdin()})()
        a.server = lambda pfad, daten=None, methode="POST": gemeldet.append((pfad, daten))
        return a, befehle, gemeldet

    def setUp(self):
        self.vorher, eingabe.CEC_WARTEN_S = eingabe.CEC_WARTEN_S, 0
        self.addCleanup(setattr, eingabe, "CEC_WARTEN_S", self.vorher)

    def test_antwort_wird_erkannt(self):
        self.assertEqual(eingabe.STROM.search("power status: standby").group(1), "standby")
        self.assertEqual(eingabe.STROM.search("power status: on\n").group(1), "on")

    def test_test_klappt(self):
        a, befehle, gemeldet = self.ausgabe(["standby", "on"])
        a._cec_test()
        self.assertEqual(befehle, ["standby 0", "pow 0", "on 0", "as", "pow 0"])
        self.assertEqual(gemeldet, [("/api/geraet/cec-test", {"aus": True, "an": True})])

    def test_fernseher_bleibt_aus(self):
        a, _, gemeldet = self.ausgabe(["standby", "standby"])
        a._cec_test()
        self.assertEqual(gemeldet[0][1], {"aus": True, "an": False})

    def test_wecker_lernt_nur_wenn_vorher_aus(self):
        a, befehle, gemeldet = self.ausgabe(["on"])
        a._an_und_lernen()
        self.assertEqual(befehle, ["pow 0", "on 0", "as"])
        self.assertEqual(gemeldet, [("/api/geraet/fernseher", {"an": True})], "war schon an - nichts gelernt, nur Bescheid gesagt")
        a, _, gemeldet = self.ausgabe(["standby", "on"])
        a._an_und_lernen()
        self.assertEqual(gemeldet, [("/api/geraet/cec-test", {"aus": True, "an": True}), ("/api/geraet/fernseher", {"an": True})])
        a, befehle, gemeldet = self.ausgabe(["standby", "standby", "standby", "on"])
        a._an_und_lernen()
        self.assertEqual((befehle.count("on 0"), gemeldet[-1]), (3, ("/api/geraet/fernseher", {"an": True})), "9.2: erst melden, wenn er wirklich an ist")


if __name__ == "__main__":
    unittest.main()
