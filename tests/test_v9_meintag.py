"""FernsehFranzi 9 - Mein Tag: Umstieg von 8.0.317 ohne Verlust, Morgen- und Abend-Blick, Ferien-Listen, Bedienung ohne Franzi."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))
from fernsehfranzi import meintag, meintag_blick, web  # noqa: E402
from test_50 import open_meteo  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ALT = "156c3cd"                                   # 8.0.317, der Stand vor v9
DIENSTAG = datetime(2026, 12, 15, 6, 50)
ABEND = datetime(2026, 12, 15, 19, 5)
LISTE = {"aktiv": True, "routinen": [
    {"nr": 1, "name": "Morgen", "symbol": "☀️", "zeit": "06:45", "fertig": "07:30", "tage": [0, 1, 2, 3, 4], "wann": "schule",
     "erinnern": True, "oeffnen": False, "schritte": [{"text": "Anziehen", "symbol": "👕"}, {"text": "Zähne putzen", "symbol": "🦷", "timer": 120}]},
    {"nr": 2, "name": "Abend", "symbol": "🌙", "zeit": "19:00", "fertig": "19:45", "tage": [0, 1, 2, 3, 4, 5, 6], "oeffnen": False,
     "schritte": [{"text": "Zimmer aufräumen"}, {"text": "Schlafanzug an"}]}],
    "ranzen": {"aktiv": True, "immer": ["Brotdose"], "faecher": [{"fach": "Sport", "sachen": ["Turnbeutel"]}]},
    "aufgaben": [{"nr": 4, "text": "Tisch decken", "symbol": "🍽️", "tage": [0, 1, 2, 3, 4, 5, 6], "sterne": 2}],
    "tausch": {"aktiv": True, "minuten": 5, "max_tag": 30}, "lesen": {"aktiv": True, "ziel_min": 10}}


def stunden(*faecher):
    return [{"fach": f, "faellt_aus": False} for f in faecher]


def schule(hub, heute, morgen, heute_f=("Deutsch", "Sport"), morgen_f=("Kunst", "Sport"), frei=()):
    hub.schule.bereit = lambda: True
    hub.schule.fuer_tv = lambda: {"aktiv": True, "stand": {
        "heute": heute, "stunden": stunden(*heute_f), "frei": list(frei), "termine": [],
        "morgen": {"datum": morgen, "name": "morgen", "stunden": stunden(*morgen_f), "frei": []}}}


class Fall(unittest.TestCase):
    JETZT = DIENSTAG

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-v9mt-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(self.JETZT)
        self.hub = neuer_hub(self.ordner, self.uhr)
        self.hub.einstellungen_aendern({"meintag": copy.deepcopy(LISTE), "name": "Mia"})

    def termin(self, titel, tag, zeit=""):
        self.hub.kalender_eltern_speichern({"titel": titel, "datum": tag, "zeit": zeit, "symbol": "📌"})


# Läuft einmal mit 8.0.317 und legt an, was die Familie über zwei Tage erlebt hat (erfunden); gibt danach den Stand aus.
LEBEN = r"""
import json, os, sys
from datetime import datetime
repo, ordner, liste, tun = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4]
sys.path[:0] = [os.path.join(repo, "server"), os.path.join(repo, "tests")]
from test_v3_server import Uhr, neuer_hub
morgen = {"datum": "2026-12-16", "name": "morgen", "frei": [], "stunden": [{"fach": "Sport", "faellt_aus": False}]}
uhr = Uhr(datetime(2026, 12, 14, 6, 50) if tun == "leben" else datetime(2026, 12, 15, 19, 10))
h = neuer_hub(ordner, uhr)
h._schulmorgen = lambda: morgen
if tun == "leben":
    h.einstellungen_aendern({"meintag": liste, "name": "Mia", "franzi": {"aktiv": True}})
    h.kalender_eltern_speichern({"titel": "Zahnarzt", "datum": "2026-12-16", "zeit": "15:30", "symbol": "X"})
    h.meintag_abhaken(1, 0); h.meintag_abhaken(1, 1)
    uhr.weiter(24 * 3600)
    h.meintag_abhaken(1, 0); h.meintag_abhaken(1, 1)
    h.aufgabe_melden(4); h.aufgabe_bestaetigen(4, True)
    h.ranzen_abhaken(0, True); h.ranzen_abhaken(1, True)
    h.lesen_melden(600)
    h.sterne_tauschen()
    uhr.weiter(12 * 3600 + 900)
    h.meintag_abhaken(2, 0)
elif tun == "fertig":
    h.meintag_abhaken(2, 1)
t = h.meintag_heute()
for k in ("ferien", "franzi_an", "diamanten", "tausch"):          # sagt erst v9; der Tausch ist mit 9.0.6 weg
    t.pop(k, None)
z = h.meintag_zustand
print("ERGEBNIS" + json.dumps({"heute": t, "liste": {k: v for k, v in h.meintag().items() if k not in ("tausch", "belohnungen")}, "termine": h.kalender_eltern()["eintraege"],
    "zustand": {k: z.get(k) for k in ("erledigt", "geschafft", "aufgaben", "ranzen", "lesepass", "listen_tage", "sterne_tage", "verlauf",
                                      "getauscht", "sammeltage", "sterne", "verdient", "protokoll", "zeiten")}}, sort_keys=True))
"""


class Umstieg(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.alt = tempfile.mkdtemp(prefix="ff-8x-")
        cls.addClassCleanup(shutil.rmtree, cls.alt, True)
        a = subprocess.run(["git", "-C", REPO, "archive", ALT, "server", "tests/test_v3_server.py"], capture_output=True)
        if a.returncode:
            raise unittest.SkipTest("Stand 8.0.317 (%s) ist in diesem Klon nicht da" % ALT)
        subprocess.run(["tar", "-x", "-C", cls.alt], input=a.stdout, check=True)

    def ablauf(self, repo, ordner, tun):
        p = subprocess.run([sys.executable, "-c", LEBEN, repo, ordner, json.dumps(LISTE), tun], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-3000:])
        return json.loads(p.stdout.split("ERGEBNIS")[1])

    def test_hin_und_zurueck_ohne_verlust(self):
        ordner = tempfile.mkdtemp(prefix="ff-v9mt-")
        self.addCleanup(shutil.rmtree, ordner, True)
        vorher = self.ablauf(self.alt, ordner, "leben")
        self.assertEqual(vorher["zustand"]["verdient"], 8, "2 Listen, Aufgabe, Ranzen, Lesepass")
        self.assertEqual(vorher["zustand"]["sterne"], 7, "einer ist getauscht")
        self.assertEqual(vorher["zustand"]["erledigt"], {"1": [0, 1], "2": [0]})
        # Maßstab ist 8.0.317 selbst zur gleichen Uhrzeit: „noch so viel Zeit“ hängt an der Uhr
        gespeichert, vorher = vorher["zustand"], self.ablauf(self.alt, ordner, "lesen")
        self.assertEqual(vorher["zustand"], gespeichert)
        for lauf in ("Umstieg", "zweiter Start"):
            self.assertEqual(self.ablauf(REPO, ordner, "lesen"), vorher, lauf)
        # in v9 weiter abhaken und dann zurück auf 8.0.317: alles da, nichts doppelt
        neu = self.ablauf(REPO, ordner, "fertig")
        self.assertEqual((neu["zustand"]["sterne"], neu["zustand"]["verdient"]), (9, 10))
        self.assertEqual(self.ablauf(self.alt, ordner, "lesen"), neu)

    def test_8x_speichert_die_listen_auch_mit_dem_neuen_feld(self):
        """Nach einem Rückweg müssen die Eltern Mein Tag weiter ändern können."""
        ordner = tempfile.mkdtemp(prefix="ff-v9mt-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(DIENSTAG))
        hub.einstellungen_aendern({"meintag": copy.deepcopy(LISTE)})
        hub.einstellungen_aendern({"meintag_blick": {"morgen": False, "abend": True}})
        self.assertEqual(set(hub.einstellungen["meintag"]), set(meintag.VORGABE))
        self.ablauf(self.alt, ordner, "leben")
        self.assertEqual(neuer_hub(ordner, Uhr(DIENSTAG)).einstellungen["meintag_blick"], {"morgen": False, "abend": True})


class Morgens(Fall):
    def test_wetter_termin_und_was_mitmuss(self):
        self.hub.einstellungen_aendern({"wetter": {"aktiv": True, "ort": {"name": "Musterstadt", "lat": 50.1, "lon": 8.6}}})
        w = self.hub.wetter
        w.roh, w._ort, w.geholt = open_meteo(self.uhr()), {"name": "Musterstadt", "lat": 50.1, "lon": 8.6}, time.time()
        schule(self.hub, "2026-12-15", "2026-12-16")
        self.termin("Chor", "2026-12-15", "17:00")
        self.termin("Bass", "2026-12-15", "15:00")
        self.termin("Zahnarzt", "2026-12-16")
        t = meintag_blick.tag(self.hub)
        self.assertEqual([x["titel"] for x in t["termine"]], ["Bass", "Chor"], "der erste Termin steht oben")
        self.assertEqual([x["titel"] for x in t["termine_morgen"]], ["Zahnarzt"])
        self.assertIn("temp", t["wetter"])
        self.assertTrue(t["wetter"]["anziehen"])
        self.assertEqual(t["blick"], {"art": "morgen", "name": "Mia", "mit": [{"text": "Brotdose", "gepackt": False}, {"text": "Turnbeutel", "gepackt": False}]})

    def test_gestern_gepackt_steht_als_gepackt_da(self):
        self.uhr.jetzt = datetime(2026, 12, 14, 18, 0)
        schule(self.hub, "2026-12-14", "2026-12-15", morgen_f=("Sport",))
        self.hub.ranzen_abhaken(1, True)
        self.uhr.jetzt = DIENSTAG                                            # die Klassenkiste hat noch den Stand von gestern
        self.assertEqual(meintag_blick.tag(self.hub)["blick"]["mit"], [{"text": "Brotdose", "gepackt": False}, {"text": "Turnbeutel", "gepackt": True}])

    def test_nichts_zu_sagen_oder_ausgeschaltet(self):
        self.assertIsNone(meintag_blick.tag(self.hub)["blick"])
        self.termin("Chor", "2026-12-15", "17:00")
        self.assertEqual(meintag_blick.tag(self.hub)["blick"]["art"], "morgen")
        self.hub.einstellungen_aendern({"meintag_blick": {"morgen": False, "abend": True}})
        t = meintag_blick.tag(self.hub)
        self.assertIsNone(t["blick"])
        self.assertEqual(len(t["termine"]), 1, "die Termine bleiben sichtbar")

    def test_ferien_der_eltern_gelten_auch_wenn_die_klassenkiste_einen_plan_hat(self):
        for jetzt in (DIENSTAG, ABEND):
            self.uhr.jetzt = jetzt
            schule(self.hub, "2026-12-15", "2026-12-16")
            self.termin("Chor", "2026-12-15", "17:00")
            self.termin("Zahnarzt", "2026-12-16")
            self.hub.einstellungen_aendern({"zeit": dict(self.hub.einstellungen["zeit"], ferien=[["2026-12-14", "2026-12-20"]])})
            b = meintag_blick.tag(self.hub)["blick"]
            self.assertFalse(b.get("mit") or b.get("ranzen_offen") or b.get("faecher"), b)

    def test_frei_heisst_nichts_mitnehmen(self):
        schule(self.hub, "2026-12-15", "2026-12-16", frei=["Studientag"])
        self.assertIsNone(meintag_blick.tag(self.hub)["blick"])

    def test_eine_kaputte_quelle_haelt_nichts_auf(self):
        def kaputt(*_a, **_k):
            raise RuntimeError("erfunden")
        self.hub.wetter.fuer_tv = self.hub._kalender_quellen = self.hub.schule.bereit = kaputt
        with self.assertLogs("fernsehfranzi.meintag", "WARNING"):
            t = meintag_blick.tag(self.hub)
        self.assertEqual((t["termine"], t["wetter"], t["blick"]), ([], None, None))

    def test_falsche_angaben(self):
        for falsch in ({"morgen": 1}, {"mittag": True}):
            with self.assertRaises(ValueError):
                self.hub.einstellungen_aendern({"meintag_blick": falsch})
        self.assertEqual(meintag_blick.einstellungen({"morgen": "ja"}), meintag_blick.VORGABE)


class Abends(Fall):
    JETZT = ABEND

    def test_was_gut_war_und_was_morgen_ist(self):
        schule(self.hub, "2026-12-15", "2026-12-16")
        self.termin("Zahnarzt", "2026-12-16", "15:30")
        self.hub.meintag_abhaken(2, 0)
        self.hub.meintag_abhaken(2, 1)
        self.hub.aufgabe_melden(4)
        b = meintag_blick.tag(self.hub)["blick"]
        self.assertEqual([x["text"] for x in b["gut"]], ["Abend geschafft", "Tisch decken"], "die verpasste Morgen-Liste steht nicht da")
        self.assertEqual((b["art"], b["tag"], b["faecher"], b["ferien"], b["ranzen_offen"], b["diamanten"]), ("abend", "Mittwoch", ["Kunst", "Sport"], False, True, 2))
        for i in range(2):
            self.hub.ranzen_abhaken(i, True)
        b = meintag_blick.tag(self.hub)["blick"]
        self.assertFalse(b["ranzen_offen"])
        self.assertIn("Ranzen gepackt", [x["text"] for x in b["gut"]])

    def test_morgen_ferien(self):
        zeit = copy.deepcopy(self.hub.einstellungen.get("zeit") or {})
        self.hub.einstellungen_aendern({"zeit": dict(zeit, ferien=[["2026-12-16", "2027-01-05"]])})
        schule(self.hub, "2026-12-15", "2026-12-16")
        b = meintag_blick.tag(self.hub)["blick"]
        self.assertEqual((b["ferien"], b["faecher"]), (True, []))


class Ferien(unittest.TestCase):
    def liste(self, nr, wann):
        return dict(LISTE["routinen"][1], nr=nr, name="L%d" % nr, wann=wann)

    def test_grenze_gilt_je_tag(self):
        sechs = [self.liste(i, "schule") for i in range(1, 7)]
        m = meintag.pruefe(dict(LISTE, routinen=sechs + [self.liste(i, "ferien") for i in range(7, 13)]))
        tag = date(2026, 12, 22)
        self.assertEqual([sum(meintag.gilt_heute(r, tag, f) for r in m["routinen"]) for f in (False, True)], [6, 6])
        for wann in ("schule", "immer"):
            with self.assertRaises(ValueError):
                meintag.pruefe(dict(LISTE, routinen=sechs + [self.liste(7, wann)]))


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt (läuft make v3-lokal?)")
class AmFernseher(Fall):
    def seite(self, pw, handler=web.KioskHandler, port=PORT, **mehr):
        server = web.baue_server(handler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", port))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        s = pw.chromium.launch().new_page(viewport={"width": 1280, "height": 720}, **mehr)
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.url = "http://127.0.0.1:%d/" % server.server_address[1]
        return s

    def warte(self, s, js):
        """`wait_for_function` scheitert an der Sicherheitsregel der Seite (kein eval), deshalb wird hier nachgefragt."""
        for _ in range(100):
            if s.evaluate("() => !!(%s)" % js):
                return
            s.wait_for_timeout(100)
        self.fail("kam nicht: " + js)

    def oeffnen(self, s):
        s.goto(URL + "/#spiel-meintag")
        s.wait_for_selector(".mt-seite")

    def test_morgen_blick_dann_liste_ohne_franzi(self):
        self.termin("Chor", "2026-12-15", "17:00")
        with sync_playwright() as pw:
            s = self.seite(pw)
            self.oeffnen(s)
            self.assertIn("Guten Morgen, Mia!", s.inner_text(".mt-blick"))
            self.assertIn("17:00 · Chor", s.inner_text(".mt-blick"))
            s.keyboard.press("Enter")                                   # OK führt zur laufenden Liste
            s.wait_for_selector(".mt-held")
            self.assertIn("Anziehen", s.inner_text(".mt-gross"))
            self.assertIn("Noch 40 Minuten", s.inner_text(".mt-oben"))
            self.assertEqual(s.locator(".mt .franzi").count(), 0, "Franzi ist aus")
            self.assertNotIn("Franzi", s.inner_text(".mt"))
            s.keyboard.press("Enter")
            self.warte(s, "document.querySelector('.mt-gross').textContent === 'Zähne putzen'")
            s.keyboard.press("Enter")
            s.wait_for_selector(".mt-timer")
            self.assertEqual(s.locator(".mt .franzi").count(), 0)
            s.keyboard.press("Enter")
            s.wait_for_selector(".mt-held.geschafft")
            self.assertEqual(self.hub.diamanten.verfuegbar, 2)
            s.keyboard.press("Escape")
            s.wait_for_selector(".ue-karte.fertig")
            s.keyboard.press("Escape")
            s.wait_for_selector(".overlay", state="detached")
            s.reload()                                                  # der Blick kommt nur einmal von selbst
            self.oeffnen(s)
            self.assertEqual(s.locator(".mt-blick").count(), 0)
            self.assertEqual(s.locator(".ue-karte:has-text('Morgen-Blick')").count(), 1, "nachlesen geht weiter")
        self.assertEqual(self.fehler, [])

    def test_alte_antwort_nimmt_keinen_haken_zurueck(self):
        """Eine Abfrage, die vor dem Abhaken losging und erst danach ankommt, darf den neuen Stand nicht überschreiben."""
        with sync_playwright() as pw:
            s = self.seite(pw)
            s.add_init_script("""const echt = window.fetch, takt = window.setInterval;
                window.setInterval = (f, ms, ...x) => { if (ms === 30000) window.__auffrischen = f; return takt(f, ms, ...x); };
                window.fetch = async (u, ...x) => { const a = await echt(u, ...x);
                    if (window.__warten && String(u).endsWith('/api/meintag')) { await new Promise((ok) => { window.__los = ok; }); window.__da = true; } return a; };""")
            self.oeffnen(s)
            s.evaluate("window.__warten = true; void window.__auffrischen()")
            self.warte(s, "window.__los")
            s.keyboard.press("Enter")
            s.wait_for_selector(".mt-schritt.erledigt")
            s.evaluate("window.__los()")
            self.warte(s, "window.__da")
            s.wait_for_timeout(300)
            self.assertEqual(s.locator(".mt-schritt.erledigt").count(), 1)
        self.assertEqual(self.fehler, [])

    def test_abend_blick_nach_der_letzten_liste(self):
        self.uhr.jetzt = ABEND
        self.termin("Zahnarzt", "2026-12-16", "15:30")
        with sync_playwright() as pw:
            s = self.seite(pw)
            self.oeffnen(s)
            s.wait_for_selector(".mt-held")                             # erst die Liste, der Blick wartet
            for n in (1, 2):
                s.keyboard.press("Enter")
                self.warte(s, "document.querySelectorAll('.mt-schritt.erledigt').length === %d" % n)
            s.wait_for_selector(".mt-blick", timeout=9000)
            text = s.inner_text(".mt-blick")
            for x in ("Guten Abend, Mia!", "Abend geschafft", "Morgen, Mittwoch", "15:30 · Zahnarzt"):
                self.assertIn(x, text)
        self.assertEqual(self.fehler, [])

    def test_eltern_schalten_ab_und_legen_ferien_liste_an(self):
        self.hub.pin_festlegen("482913", erster_start_am_tv=True)
        with sync_playwright() as pw:
            s = self.seite(pw, web.LanHandler, 0)
            s.goto(self.url)
            s.fill(".eh-pin", "482913")
            s.click("button:has-text('Anmelden')")
            s.wait_for_selector(".eh-leiste")
            s.goto(self.url + "#meintag/meintag")
            s.locator(".eh-zeile:has-text('Morgen-Blick') input").first.evaluate("(k) => k.click()")
            s.locator(".eh-mt-gruppe summary").first.click()             # „nicht in den Ferien“: auch hier geht die Ferien-Variante
            s.locator("button:has-text('Ferien-Variante anlegen')").first.click()
            for _ in range(50):
                if len(self.hub.einstellungen["meintag"]["routinen"]) == 3 and self.hub.einstellungen.get("meintag_blick"):
                    break
                s.wait_for_timeout(100)
            self.assertEqual(self.hub.einstellungen["meintag_blick"], {"morgen": False, "abend": True})
            r = self.hub.einstellungen["meintag"]["routinen"]
            self.assertEqual([(x["name"], x.get("wann", "immer")) for x in r], [("Morgen", "schule"), ("Morgen (Ferien)", "ferien"), ("Abend", "immer")])
            s.wait_for_selector(".eh-warnung:has-text('keine Ferien eingetragen')")
        self.assertEqual(self.fehler, [])


if __name__ == "__main__":
    unittest.main()
