"""8.0.186: Hardware-Infos - liest nur /proc und /sys, fehlende Angaben bleiben leer."""
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import hardware  # noqa: E402


def schreibe(wurzel, pfad, text):
    p = os.path.join(wurzel, pfad)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


class Abfrage(unittest.TestCase):
    def test_wie_am_pi(self):
        with tempfile.TemporaryDirectory() as w:
            proc, sys_ = os.path.join(w, "proc"), os.path.join(w, "sys")
            schreibe(proc, "stat", "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 1 1 1\n")
            schreibe(proc, "meminfo", "MemTotal:  948304 kB\nMemAvailable:  400000 kB\nSwapTotal: 102396 kB\nSwapFree: 102396 kB\n")
            schreibe(proc, "loadavg", "0.52 0.48 0.40 1/150 999\n")
            schreibe(proc, "uptime", "93784.12 300000.0\n")
            schreibe(proc, "device-tree/model", "Raspberry Pi 3 Model B Plus Rev 1.3\x00")
            schreibe(proc, "42/statm", "5000 2500 0 0 0 0 0\n")
            schreibe(proc, "42/comm", "chromium\n")
            schreibe(proc, "43/statm", "1000 500 0 0 0 0 0\n")
            schreibe(proc, "43/comm", "chromium\n")
            schreibe(sys_, "class/thermal/thermal_zone0/temp", "48312\n")
            schreibe(sys_, "devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", "1400000\n")
            h = hardware.abfragen(w, proc=proc, sys_=sys_, pause=0, drossel=lambda: "✔ Strom und Takt in Ordnung")
        self.assertEqual(h["modell"], "Raspberry Pi 3 Model B Plus Rev 1.3")
        self.assertIsNone(h["cpu_prozent"])                         # gleicher Blick zweimal: keine Auslastung erfindbar
        self.assertEqual((h["ram_gesamt"], h["ram_frei"]), (948304 * 1024, 400000 * 1024))
        self.assertEqual((h["temperatur"], h["takt_mhz"], h["laufzeit_s"]), (48.3, 1400, 93784))
        self.assertEqual(h["last"], [0.52, 0.48, 0.40])
        self.assertEqual(h["prozesse"][0]["name"], "chromium")       # gleiche Programme zusammengezählt
        self.assertEqual(h["prozesse"][0]["bytes"], 3000 * os.sysconf("SC_PAGE_SIZE"))
        self.assertTrue(h["platz"])

    def test_leerer_rechner(self):
        with tempfile.TemporaryDirectory() as w:
            h = hardware.abfragen(w, proc=os.path.join(w, "nichts"), sys_=w, pause=0, drossel=lambda: None)
        self.assertEqual((h["cpu_prozent"], h["temperatur"], h["ram_gesamt"], h["prozesse"], h["last"]), (None, None, None, [], []))

    def test_echt_kurz(self):
        h = hardware.abfragen(tempfile.gettempdir(), pause=0.1, drossel=lambda: None)
        self.assertGreater(h["kerne"], 0)


if __name__ == "__main__":
    unittest.main()
