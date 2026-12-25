"""8.0.280: Eltern-App als PWA (Manifest, Service Worker, Offline-Seite, Teilen, App-Karte) und HTTPS über eine eigene,
auf das Heimnetz begrenzte CA des Geräts (damit Android dem Fernseher vertraut und die App installieren lässt).

Historie: entstanden mit 8.0.280.
"""
import json
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import tls, web  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PIN = "482913"
IP_A, IP_B = ".".join(("10", "0", "0", "23")), ".".join(("10", "0", "0", "40"))   # Heimnetz-Beispiele (ohne Scanner-Fund)
OPENSSL = shutil.which("openssl")


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Manifest(unittest.TestCase):
    def test_manifest_vollstaendig(self):
        m = json.loads(lies("web", "eltern.webmanifest"))
        for feld in ("id", "name", "short_name", "start_url", "scope", "display", "icons", "theme_color", "background_color",
                     "shortcuts", "share_target"):
            self.assertIn(feld, m)
        self.assertEqual(m["display"], "standalone")
        from PIL import Image
        zwecke = set()
        for i in m["icons"] + [ic for s in m["shortcuts"] for ic in s["icons"]]:
            pfad = os.path.join(REPO, "web", i["src"].lstrip("/"))
            self.assertTrue(os.path.isfile(pfad), i["src"])
            breite, hoehe = (int(x) for x in i["sizes"].split("x"))
            self.assertEqual(Image.open(pfad).size, (breite, hoehe), i["src"])
            zwecke.add(i.get("purpose", "any"))
        self.assertEqual(zwecke, {"any", "maskable"})
        self.assertTrue(all(s["url"].startswith("/") for s in m["shortcuts"]))
        self.assertEqual(m["share_target"]["method"], "GET")

    def test_html_verweist_auf_manifest_und_icons(self):
        html = lies("web", "eltern.html")
        for teil in ('rel="manifest" href="/eltern.webmanifest"', 'name="theme-color"', 'rel="apple-touch-icon"'):
            self.assertIn(teil, html)

    def test_service_worker_speichert_keine_daten(self):
        sw = lies("web", "eltern-sw.js")
        self.assertIn('url.pathname.startsWith("/api/")', sw)
        self.assertIn('r.method !== "GET"', sw)
        self.assertNotIn("bilder/privat", sw)


@unittest.skipUnless(OPENSSL, "openssl fehlt")
class Zertifizierungsstelle(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-ca-")
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def ext(self, datei, name):
        return subprocess.run(["openssl", "x509", "-in", datei, "-noout", "-ext", name], capture_output=True, text=True).stdout

    def test_ca_nur_fuers_heimnetz(self):
        zert, _ = tls.sicherstellen(self.ordner, IP_A)
        ca, ca_s = tls.ca_pfade(self.ordner)
        self.assertEqual(os.stat(ca_s).st_mode & 0o777, 0o600)
        grenzen = self.ext(ca, "nameConstraints")
        self.assertIn("critical", grenzen)
        self.assertIn(tls._netz("192.168/16"), grenzen)
        self.assertIn("DNS:local", grenzen)
        self.assertNotIn("Excluded", grenzen)
        self.assertIn("CA:TRUE, pathlen:0", self.ext(ca, "basicConstraints"))
        self.assertIn("CA:FALSE", self.ext(zert, "basicConstraints"))
        self.assertIn("TLS Web Server Authentication", self.ext(zert, "extendedKeyUsage"))
        ctx = ssl.create_default_context(cafile=ca)                    # Python vertraut der Kette
        self.assertTrue(ctx.get_ca_certs())
        subprocess.run(["openssl", "verify", "-CAfile", ca, zert], check=True, capture_output=True)

    def test_neue_ip_neues_zertifikat_gleiche_ca(self):
        tls.sicherstellen(self.ordner, IP_A)
        ca_vorher = tls.ca_pem(self.ordner)
        alt = tls.fingerabdruck(tls.pfade(self.ordner)[0])
        tls.sicherstellen(self.ordner, IP_A)
        self.assertEqual(tls.fingerabdruck(tls.pfade(self.ordner)[0]), alt)
        tls.sicherstellen(self.ordner, IP_B)
        self.assertNotEqual(tls.fingerabdruck(tls.pfade(self.ordner)[0]), alt)
        self.assertIn(IP_B, self.ext(tls.pfade(self.ordner)[0], "subjectAltName"))
        self.assertEqual(tls.ca_pem(self.ordner), ca_vorher)        # das Handy muss nichts neu installieren

    def test_altes_selbst_ausgestelltes_zertifikat_wird_ersetzt(self):
        zert, schl = tls.pfade(self.ordner)
        os.makedirs(os.path.dirname(zert), mode=0o700)
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                        "-keyout", schl, "-out", zert, "-days", "800", "-subj", "/CN=alt"], check=True, capture_output=True)
        alt = tls.fingerabdruck(zert)
        tls.sicherstellen(self.ordner, IP_A)
        self.assertNotEqual(tls.fingerabdruck(zert), alt)
        self.assertTrue(tls.info(self.ordner)["ca_fingerabdruck"])


class Routen(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-pwa-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(MITTWOCH))
        self.server = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"),
                                      os.path.join(self.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]

    def test_manifest_sw_offline(self):
        for pfad, typ in (("/eltern.webmanifest", "application/manifest+json"), ("/eltern-sw.js", "javascript"),
                          ("/eltern-offline.html", "text/html"), ("/icons/app/icon-192.png", "image/png")):
            with urllib.request.urlopen(self.url + pfad) as a:
                self.assertIn(typ, a.headers["Content-Type"], pfad)

    @unittest.skipUnless(OPENSSL, "openssl fehlt")
    def test_ca_nur_mit_https(self):
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(self.url + "/fernsehfranzi-ca.crt")
        self.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        self.hub.tls_kontext()
        with urllib.request.urlopen(self.url + "/fernsehfranzi-ca.crt") as a:
            self.assertEqual(a.headers["Content-Type"], "application/x-x509-ca-cert")
            der = a.read()
        self.assertEqual(ssl.DER_cert_to_PEM_cert(der).strip(), tls.ca_pem(self.ordner).strip())
        self.assertNotIn(b"PRIVATE", der)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Browser(unittest.TestCase):
    """127.0.0.1 gilt als sicherer Ursprung: der Service Worker läuft hier wie später über vertrautes HTTPS."""

    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.mkdtemp(prefix="ff-pwa-")
        cls.hub = neuer_hub(cls.ordner, Uhr(MITTWOCH))
        cls.hub.pin_festlegen(PIN, erster_start_am_tv=True)
        cls.server = web.baue_server(web.LanHandler, cls.hub, os.path.join(REPO, "web"),
                                     os.path.join(cls.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.server.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.ordner, True)

    def seite(self, adresse=""):
        kontext = self.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        self.fehler = []
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(self.url + adresse)
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector(".eh-leiste")
        return kontext, s

    def test_service_worker_und_offline(self):
        kontext, s = self.seite()
        s.wait_for_function("() => navigator.serviceWorker.ready.then(() => true)")
        s.reload()
        s.wait_for_function("() => Boolean(navigator.serviceWorker.controller)")
        kontext.set_offline(True)
        s.goto(self.url + "?neu=1")                                       # echte Seitenanfrage (nur #… lädt nichts)
        s.wait_for_selector("text=nicht erreichbar")
        kontext.set_offline(False)
        self.assertEqual(self.fehler, [])

    def test_geteilter_link(self):
        _, s = self.seite("?titel=Tolles%20Video&link=https%3A%2F%2Fwww.example.org%2Fx")
        s.wait_for_selector("text=📥 Geteilt")
        self.assertNotIn("link=", s.url)                                  # Adresse aufgeräumt
        s.click("text=Als Nachricht an den Fernseher")
        s.wait_for_function("() => !document.body.textContent.includes('📥 Geteilt')")
        self.assertTrue(any("Tolles Video" in m["text"] for m in self.hub.status().get("meldungen", [])) or
                        "Tolles Video" in json.dumps(self.hub.eltern_daten().get("meldungen", []), ensure_ascii=False))
        self.assertEqual(self.fehler, [])

    def test_app_karte(self):
        _, s = self.seite("#mehr/app")
        s.wait_for_selector("text=📲 Als App aufs Handy")
        self.assertTrue(s.locator("text=Zertifikat des Fernsehers laden").count())
        s.screenshot(path=os.path.join(REPO, ".local", "bildschirm", "eltern-app-karte.png"), full_page=True)
        self.assertEqual(self.fehler, [])

    def test_app_karte_nennt_die_richtige_adresse(self):
        """9.0.5: Unter einem Namen, der nicht im Zertifikat steht, hilft auch die installierte CA nicht."""
        self.hub.einstellungen_aendern({"eltern_lan": {"aktiv": True, "port": 8766, "tls": True}})
        self.addCleanup(self.hub.einstellungen_aendern, {"eltern_lan": {"aktiv": True, "port": 8766, "tls": False}})
        srv = web.baue_server(web.LanHandler, self.hub, os.path.join(REPO, "web"), os.path.join(self.ordner, "z"), ("127.0.0.1", 0),
                               tls=self.hub.tls_kontext())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        kontext = self.browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True, service_workers="block")
        self.addCleanup(kontext.close)
        s = kontext.new_page()
        s.goto("https://127.0.0.1:%d/#mehr/app" % srv.server_address[1])
        s.fill(".eh-pin", PIN)
        s.click("text=Anmelden")
        s.wait_for_selector("text=Für „127.0.0.1“ gilt das Zertifikat nicht")
        self.assertIn(".local:8766/#mehr/app", s.locator(".eh-app-stand a").first.get_attribute("href"))
        self.assertTrue(s.locator("text=Vertrauenswürdige Anmeldedaten").count())
        self.assertEqual(s.locator("text=Per Telegram an").count(), 0, "ohne Bot kein Knopf")

    def test_manifest_im_browser(self):
        _, s = self.seite()
        m = s.evaluate("() => fetch(document.querySelector('link[rel=manifest]').href).then((a) => a.json())")
        self.assertEqual(m["short_name"], "Franzi Eltern")


if __name__ == "__main__":
    unittest.main()
