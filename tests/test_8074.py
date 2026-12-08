"""8.0.74: Leistung am Gerät messen, Chromium-Schalter „Barrierefreiheit aus“, Startseite zeichnet nur bei Änderung."""
import json
import os
import shutil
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
from fernsehfranzi import web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SAMSTAG = datetime(2026, 12, 5, 15, 0)


def proc_eintrag(wurzel, pid, ppid, utime, stime, befehl):
    os.makedirs(os.path.join(wurzel, str(pid)))
    felder = ["S", str(ppid)] + ["0"] * 9 + [str(utime), str(stime)] + ["0"] * 10
    with open(os.path.join(wurzel, str(pid), "stat"), "w") as f:
        f.write("%d (chromium) %s\n" % (pid, " ".join(felder)))
    with open(os.path.join(wurzel, str(pid), "cmdline"), "wb") as f:
        f.write(befehl.replace(" ", "\0").encode())


class Prozesse(unittest.TestCase):
    def test_ticks_nach_art(self):
        proc = tempfile.mkdtemp(prefix="ff-proc-")
        self.addCleanup(shutil.rmtree, proc, True)
        proc_eintrag(proc, 100, 1, 10, 5, "/usr/lib/chromium/chromium --kiosk")
        proc_eintrag(proc, 101, 100, 40, 4, "/usr/lib/chromium/chromium --type=gpu-process")
        proc_eintrag(proc, 102, 101, 20, 2, "/usr/lib/chromium/chromium --type=renderer")      # Enkel
        proc_eintrag(proc, 103, 100, 1, 1, "/usr/lib/chromium/chromium --type=utility")
        proc_eintrag(proc, 200, 1, 99, 99, "/usr/bin/python3 fremd")                            # nicht unser
        self.assertEqual(kiosk.prozess_ticks(100, proc), {"browser": 15, "gpu": 44, "renderer": 22, "andere": 2})
        self.assertEqual(kiosk.prozess_ticks(0, proc), {})


class Schalter(unittest.TestCase):
    def setUp(self):
        self.daten = tempfile.mkdtemp(prefix="ff-8074-")
        self.addCleanup(shutil.rmtree, self.daten, True)

    def schreibe(self, inhalt):
        with open(os.path.join(self.daten, "einstellungen.json"), "w") as f:
            json.dump(inhalt, f)

    def test_ohne_einstellung_sparsam(self):            # 8.0.80: Barrierefreiheit ab Werk aus
        self.assertIn("--disable-renderer-accessibility", kiosk.Kiosk(self.daten).chromium_befehl())

    def test_ausdruecklich_an(self):
        self.schreibe({"chromium": {"barrierefreiheit_aus": False}})
        self.assertNotIn("--disable-renderer-accessibility", kiosk.Kiosk(self.daten).chromium_befehl())

    def test_schalter_an(self):
        self.schreibe({"chromium": {"barrierefreiheit_aus": True}})
        befehl = kiosk.Kiosk(self.daten).chromium_befehl()
        self.assertIn("--disable-renderer-accessibility", befehl)
        self.assertTrue(befehl[-1].startswith(kiosk.START))           # Startadresse bleibt zuletzt

    def test_kaputte_datei(self):
        with open(os.path.join(self.daten, "einstellungen.json"), "w") as f:
            f.write("{kaputt")
        self.assertIn("--disable-renderer-accessibility", kiosk.Kiosk(self.daten).zusatz_schalter())


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8074s-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(SAMSTAG))

    def test_test_knopf_gibt_auftrag(self):
        self.hub.test_starten("leistung")
        self.assertEqual(self.hub.auftraege[-1]["art"], "leistung")
        self.assertEqual(self.hub.auftraege[-1]["sekunden"], 30)

    def test_schalter_startet_chromium_neu(self):
        self.hub.einstellungen_aendern({"chromium": {"barrierefreiheit_aus": True}})
        self.assertEqual(self.hub.auftraege[-1]["art"], "neu_starten")
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"chromium": {"barrierefreiheit_aus": "ja"}})
        with self.assertRaises(ValueError):
            self.hub.einstellungen_aendern({"chromium": {"anders": True}})

    def test_messungen_speichern_hoechstens_zehn(self):
        for i in range(12):
            self.hub.leistung_melden({"sekunden": 30, "cpu": {"renderer": i}, "seite": {}, "last": [1.0], "temperatur": 44.0,
                                      "start_ms": 900, "adresse": "http://127.0.0.1:8765/", "barrierefreiheit_aus": False})
        liste = self.hub.leistung_liste()
        self.assertEqual(len(liste), 10)
        self.assertEqual(liste[0]["cpu"]["renderer"], 11)               # neueste zuerst
        with self.assertRaises(ValueError):
            self.hub.leistung_melden({"unbekannt": 1})

    def test_routen(self):
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        basis = "http://127.0.0.1:%d" % server.server_address[1]

        def anfrage(pfad, daten=None, kopf=None):
            r = urllib.request.Request(basis + pfad, data=json.dumps(daten).encode() if daten is not None else None,
                                       headers=dict(kopf or {}, **({"Content-Type": "application/json"} if daten is not None else {})))
            try:
                with urllib.request.urlopen(r, timeout=10) as a:
                    return a.status, json.loads(a.read() or b"{}")
            except urllib.error.HTTPError as f:
                return f.code, {}
        messung = {"sekunden": 30, "cpu": {"gpu": 3.0}}
        self.assertEqual(anfrage("/api/kiosk/leistung", messung)[0], 403)                    # ohne Token
        self.assertEqual(anfrage("/api/kiosk/leistung", messung, {"X-FF-Token": self.hub.token})[0], 200)
        self.assertEqual(anfrage("/api/eltern/leistung")[0], 401)
        token = anfrage("/api/eltern/anmelden", {"pin": "482913"}, {"X-FF-Token": self.hub.token})[1]["token"]
        code, d = anfrage("/api/eltern/leistung", kopf={"X-FF-Eltern": token})
        self.assertEqual((code, d["messungen"][0]["cpu"]["gpu"]), (200, 3.0))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class Startseite(unittest.TestCase):
    def test_gleicher_status_aendert_nichts(self):
        ordner = tempfile.mkdtemp(prefix="ff-8074b-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(SAMSTAG))
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            seite = b.new_page(viewport={"width": 1280, "height": 720})
            seite.goto(URL + "/")
            seite.wait_for_selector("#restzeit:not([hidden]) .balken")
            seite.wait_for_timeout(2500)
            seite.evaluate("""() => { window.__aenderungen = 0;
                new MutationObserver((m) => { window.__aenderungen += m.length; })
                  .observe(document.querySelector('#restzeit'), { childList: true, subtree: true, characterData: true });
                new MutationObserver((m) => { window.__aenderungen += m.length; })
                  .observe(document.querySelector('#version'), { childList: true, subtree: true, characterData: true }); }""")
            seite.wait_for_timeout(4500)                             # zwei Status-Abfragen mit gleichem Inhalt
            self.assertEqual(seite.evaluate("window.__aenderungen"), 0)
            b.close()



class EchterChromium(unittest.TestCase):
    """Messung über die echte DevTools-Pipe (Headless-Chromium aus Playwright)."""

    def test_messung(self):
        from test_kiosk_py import CHROMIUM, TestKiosk
        if not (CHROMIUM and os.path.exists(CHROMIUM)):
            self.skipTest("Chromium aus Playwright fehlt")
        daten = tempfile.mkdtemp(prefix="ff-8074k-")
        self.addCleanup(shutil.rmtree, daten, True)
        k = TestKiosk(daten)
        k.starte_chromium()
        self.addCleanup(k.chromium.kill)
        gemeldet = []
        k.server = lambda pfad, d=None, timeout=5: gemeldet.append((pfad, d)) or {}
        k.oeffne("data:text/html,<p id=x>0</p><script>setInterval(()=>x.textContent=Date.now(),50)</script>")
        time.sleep(0.5)
        e = k.leistung_messen(5)
        self.assertEqual(gemeldet[0][0], "/api/kiosk/leistung")
        self.assertNotIn("fehler", e)
        self.assertIn("browser", e["cpu"])
        self.assertGreater(e["seite"]["LayoutCount"], 10)            # die Seite ändert sich ständig


if __name__ == "__main__":
    unittest.main()
