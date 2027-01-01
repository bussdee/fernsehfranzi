"""9.3.2: Jede Seite im Elternbereich mit allen Reitern - am Handy und am PC, hell und dunkel: nichts abgeschnitten, nichts zu breit, alles lesbar."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "server"))
import test_911_hoerbuchshop as hb  # noqa: E402
import test_hoerbuch  # noqa: E402
from test_81_retro import baue_retropie  # noqa: E402
from test_91_musikshop import KATALOG, TAG, einrichten  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

from fernsehfranzi import kern, retro, web  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HIER = os.path.dirname(os.path.abspath(__file__))
PASSFORM = open(os.path.join(HIER, "passform.js"), encoding="utf-8").read().split("*/", 1)[1].strip()
KONTRAST = open(os.path.join(HIER, "kontrast.js"), encoding="utf-8").read().split("*/", 1)[1].strip()
PIN = "482913"
STERN = "snes/Sternenflitzer (Europe).sfc"
TEILE = 4


@unittest.skipIf(sync_playwright is None, "playwright fehlt")
class Sauber(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = tempfile.mkdtemp(prefix="ff-932e-")
        roms, listen, es = baue_retropie(os.path.join(cls.w, "rp"))
        cls.flicken = [mock.patch.object(z, n, w) for z, n, w in ((kern, "ROMS", roms), (kern, "GAMELISTS", [listen] if isinstance(listen, str) else listen),
                                                                 (retro, "ES_SYSTEME", [es] if isinstance(es, str) else es))]
        for f in cls.flicken:
            f.start()
        test_hoerbuch.BAUM.update(hb.MUSIK, _B=hb.BUECHER)
        cls.att, link = test_hoerbuch.starte_attrappe()
        os.makedirs(os.path.join(cls.w, "d"))
        cls.hub = h = neuer_hub(os.path.join(cls.w, "d"), Uhr(TAG))
        h.pin_festlegen(PIN, erster_start_am_tv=True)
        einrichten(h, link)
        apps = h.eltern_daten()["apps"]
        for x in apps:
            if x["id"] == hb.GN:
                x.update(start=link + "/_B", aktiv=True)
        h.katalog_aendern(apps)
        h.musikshop.einstellen({"hoerbuch_an": True})
        h.retroshop.eltern_aktion({"was": "einstellen", "an": True, "preis": 40})
        h.retroshop.eltern_aktion({"was": "stufe", "spiele": [STERN], "stufe": "gratis"})
        cls.server = web.baue_server(web.LanHandler, h, os.path.join(REPO, "web"), os.path.join(cls.w, "z"), ("127.0.0.1", 0))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/eltern.html" % cls.server.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.att.shutdown()
        for k in list(hb.MUSIK) + ["_B"]:
            test_hoerbuch.BAUM.pop(k, None)
        for f in cls.flicken:
            f.stop()
        shutil.rmtree(cls.w, True)

    def anmelden(self, breite, hoehe, dunkel=False):
        s = self.browser.new_page(viewport={"width": breite, "height": hoehe}, color_scheme="dark" if dunkel else "light")
        self.addCleanup(s.close)
        self.fehler = []
        s.on("pageerror", lambda f: self.fehler.append(str(f)))
        s.goto(self.url)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        return s

    def pruefe(self, s, wo, breite, name):
        funde = ["passt nicht: " + x for x in s.evaluate(PASSFORM, ".eh-inhalt")] + ["schlecht lesbar: " + x for x in s.evaluate(KONTRAST)]
        funde += ["Leiste gekürzt: " + x for x in s.evaluate("[...document.querySelectorAll('.eh-leiste small')].filter((e) => e.getClientRects().length && e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent)")]
        breit = s.evaluate("document.documentElement.scrollWidth - innerWidth")
        if breit > 1:
            funde.append("Seite ist %d px zu breit" % breit)
        if os.environ.get("FF_FOTOS"):
            s.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "es-%s-%s.png" % (wo.replace("/", "_"), name)), full_page=True)
        self.schlecht += ["%s (%s): %s" % (wo, name, x) for x in funde]

    def rundgang(self, teil, breite, hoehe, name, dunkel=False):
        """Ein Viertel aller Menüeinträge, jeder mit allen Reitern und aufgeklappten Gruppen."""
        s = self.anmelden(breite, hoehe, dunkel)
        self.schlecht = []
        s.evaluate("location.hash = '#menue'")
        s.wait_for_selector("a.eh-menue-punkt", state="attached")
        ziele = sorted(set(s.evaluate("[...document.querySelectorAll('a.eh-menue-punkt')].map((a) => a.getAttribute('href').slice(1))")) | {"heute", "menue", "apps", "apps/games"})
        self.assertGreater(len(ziele), 30)
        for z in ziele[teil::TEILE]:
            s.evaluate("(z) => { location.hash = '#' + z; }", z)
            s.wait_for_timeout(450)
            reiter = s.locator(".eh-abschnitt.offen .eh-tabs button, .eh-inhalt > .eh-tabs button").count()
            for r in range(max(1, reiter)):
                if reiter:
                    s.evaluate("(n) => [...document.querySelectorAll('.eh-abschnitt.offen .eh-tabs button, .eh-inhalt > .eh-tabs button')][n]?.click()", r)
                    s.wait_for_timeout(300)
                s.evaluate("() => document.querySelectorAll('.eh-inhalt details:not(.eh-info)').forEach((d) => { d.open = true; })")
                s.wait_for_timeout(350)
                self.pruefe(s, z + ("-%d" % r if r else ""), breite, name)
        self.assertEqual(self.fehler, [])
        self.assertEqual(self.schlecht, [], "\n" + "\n".join(self.schlecht))


for _t in range(TEILE):
    for _name, _mass, _dunkel in (("handy", (375, 800), False), ("pc", (1280, 900), False), ("dunkel", (375, 800), True)):
        setattr(Sauber, "test_%s_%d" % (_name, _t), lambda self, t=_t, m=_mass, n=_name, d=_dunkel: self.rundgang(t, *m, n, d))


if __name__ == "__main__":
    unittest.main()
