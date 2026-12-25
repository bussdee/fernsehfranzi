"""8.0.234: Franzi geht zur Schule - gewachsen, an Schultagen 8–12 Uhr weg, danach Erzählen und Hausaufgaben."""
import itertools
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import franzi, franzi_schule as schule, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402
from diamanten_hilfe import setze  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                          # pragma: no cover
    sync_playwright = None

MITTWOCH = datetime(2026, 12, 16, 10, 0)


def hub_mit_franzi(ordner, jetzt, gewachsen=True):
    uhr = Uhr(jetzt)
    hub = neuer_hub(ordner, uhr)
    hub.einstellungen_aendern({"franzi": {"aktiv": True}})
    hub.franzi_zustand = franzi.neu(uhr.jetzt)
    if gewachsen:
        setze(hub, 0, verdient=240)                                    # 8.0.240: Level 25 (alle 10 Sterne ein Level)
    return hub, uhr


class Inhalte(unittest.TestCase):
    def test_fragen_sind_gueltig(self):
        for (nr, (fach, symbol, gelernt, _)), klasse in itertools.product(enumerate(schule.FAECHER), (0, 1, 2, 3, 4)):
            fragen = schule.fragen(nr, klasse)
            self.assertGreaterEqual(len(fragen), 3, fach)
            self.assertTrue(gelernt.endswith(("!", ".")), fach)
            for frage, antworten, richtig in fragen:
                self.assertEqual(len(antworten), 3, frage)
                self.assertEqual(len(set(antworten)), 3, frage)
                self.assertIn(richtig, (0, 1, 2), frage)

    def test_jede_position_mal_richtig(self):
        """Die richtige Antwort steht nicht immer an derselben Stelle."""
        stellen = {r for nr in range(len(schule.FAECHER)) for _, _, r in schule.fragen(nr)}
        self.assertEqual(stellen, {0, 1, 2})


class AmHub(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-80234-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def test_vormittags_in_der_schule(self):
        hub, uhr = hub_mit_franzi(self.ordner, MITTWOCH)
        self.assertFalse(hub.franzi_sichtbar())
        stand = hub.franzi_stand()
        self.assertTrue(stand["schule"]["jetzt"])
        self.assertEqual(stand["schule"]["bis"], "12:00")
        self.assertIsNone(stand["geschichte"])
        self.assertIsNone(stand["wunsch"])
        self.assertIn("in der Schule", stand["satz"])
        with self.assertRaises(ValueError) as f:
            hub.franzi_tun("streicheln")
        self.assertIn("Schule", str(f.exception))

    def test_nach_der_schule_erzaehlen_und_hausaufgaben(self):
        hub, uhr = hub_mit_franzi(self.ordner, MITTWOCH)
        uhr.jetzt = datetime(2026, 12, 16, 13, 5)
        self.assertTrue(hub.franzi_sichtbar())
        stand = hub.franzi_stand(besuch=True)
        self.assertIn("aus der Schule zurück", stand["satz"])
        self.assertEqual(len(stand["schule"]["hausaufgabe"]), 3)
        self.assertFalse(stand["schule"]["jetzt"])
        stand = hub.franzi_stand(besuch=True)                # zweiter Besuch: erzählt nicht noch einmal
        self.assertNotIn("aus der Schule zurück", stand["satz"] or "")
        glueck = hub.franzi_zustand["werte"]["glueck"]
        stand = hub.franzi_tun("hausaufgabe", richtig=3)
        self.assertIn("Alles richtig", stand["reaktion"]["text"])
        self.assertIsNone(stand["schule"]["hausaufgabe"])
        self.assertTrue(stand["schule"]["fertig"])
        self.assertGreater(hub.franzi_zustand["werte"]["glueck"], glueck)
        self.assertTrue(any("Hausaufgaben" in e["text"] for e in hub.franzi_zustand["tagebuch"]))
        with self.assertRaises(ValueError):
            hub.franzi_tun("hausaufgabe", richtig=3)

    def test_falsche_zahl_abgelehnt(self):
        hub, uhr = hub_mit_franzi(self.ordner, datetime(2026, 12, 16, 13, 0))
        hub.franzi_stand(besuch=True)
        for falsch in (4, -1, "3", True, None):
            with self.assertRaises(ValueError):
                hub.franzi_tun("hausaufgabe", richtig=falsch)

    def test_wochenende_klein_aus_oder_krank(self):
        hub, uhr = hub_mit_franzi(self.ordner, datetime(2026, 12, 19, 10, 0))    # Samstag
        self.assertTrue(hub.franzi_sichtbar())
        self.assertIsNone(hub.franzi_stand()["schule"])
        uhr.jetzt = MITTWOCH
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "schule": False}})
        self.assertTrue(hub.franzi_sichtbar())
        hub.einstellungen_aendern({"franzi": {"aktiv": True, "schule": True}})
        franzi.krank_werden(hub.franzi_zustand, uhr.jetzt, "schnupfen")
        self.assertTrue(hub.franzi_sichtbar(), "krank bleibt sie zu Hause")
        klein, _ = hub_mit_franzi(tempfile.mkdtemp(dir=self.ordner), MITTWOCH, gewachsen=False)
        self.assertTrue(klein.franzi_sichtbar())
        self.assertIsNone(klein.franzi_stand()["schule"], "unter Level 25: noch keine Schule")
        klein.meintag_zustand["verdient"] = 239
        self.assertTrue(klein.franzi_sichtbar())

    def test_zeugnis_nach_zehn_hausaufgaben(self):
        z = franzi.neu(MITTWOCH)
        texte = []
        for tag in range(14):
            jetzt = datetime.fromordinal(MITTWOCH.toordinal() + tag).replace(hour=14)
            if jetzt.weekday() >= 5:
                continue
            self.assertTrue(schule.zurueck({"_level": 25}, z, jetzt, False))
            texte.append(schule.hausaufgabe_fertig(z, jetzt, 2)[0])
        self.assertEqual(z["schule"]["hefte"], 10)
        self.assertIn("Zeugnis", texte[-1])

    def test_einstellung_wird_geprueft(self):
        hub, _ = hub_mit_franzi(self.ordner, MITTWOCH)
        with self.assertRaises(ValueError):
            hub.einstellungen_aendern({"franzi": {"aktiv": True, "schule": "ja"}})


MINI = """async (info) => {
  const m = await import("/js/spiele/franzi-mini.js?t=" + Date.now());
  const f = document.createElement("div"); document.body.append(f);
  let erg = null;
  const s = m.hausaufgabeMachen(f, info, (e) => { erg = e; });
  const warte = (ms) => new Promise((r) => setTimeout(r, ms));
  const texte = [];
  for (let i = 0; i < 3; i++) {
    texte.push(f.querySelector(".ha-frage").textContent);
    const r = info.hausaufgabe[i].richtig;
    for (let k = 0; k < r; k++) s.taste("ArrowRight");
    if (i === 1) s.taste("ArrowRight");           // zweite Frage absichtlich falsch
    s.taste("Enter");
    await warte(2400);
  }
  await warte(1900);
  return { erg, texte, satz: f.querySelector(".dk-satz").textContent };
}"""


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class MiniSpiel(unittest.TestCase):
    def test_drei_fragen_zwei_richtig(self):
        ordner = tempfile.mkdtemp(prefix="ff-80234w-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub, _ = hub_mit_franzi(ordner, datetime(2026, 12, 16, 13, 0))
        hub.franzi_stand(besuch=True)
        info = hub.franzi_stand()["schule"]
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            s = b.new_page()
            fehler = []
            s.on("pageerror", lambda e: fehler.append(str(e)))
            s.goto(URL + "/level-anleitung.html")
            e = s.evaluate(MINI, info)
            b.close()
        self.assertEqual(fehler, [])
        self.assertEqual(e["erg"], {"richtig": 2, "fertig": True})
        self.assertEqual(e["texte"], [x["frage"] for x in info["hausaufgabe"]])
        self.assertIn("2 von 3", e["satz"])


if __name__ == "__main__":
    unittest.main()
