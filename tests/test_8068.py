"""8.0.68: Texturen für „Franzi hüpft“ - eigenes Bild der Eltern vor mitgeliefertem Beispiel (8.0.139: ohne privaten Ordner)."""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import MITTWOCH, Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None


def png(farbe, groesse=48):
    puffer = io.BytesIO()
    Image.new("RGB", (groesse, groesse), farbe).save(puffer, "PNG")
    return puffer.getvalue()


class Texturen(unittest.TestCase):
    def test_alle_beispiele_mitgeliefert(self):
        for name, _, _, alpha in bilder.HUEPFEN_TEXTUREN:
            pfad = os.path.join(REPO, "web", "bilder", "spiele", "huepfen", name + ".png")
            self.assertTrue(os.path.isfile(pfad), name)
            with open(pfad, "rb") as f:
                daten = f.read()
            bilder.pruefe_bildplatz("spiele/huepfen/%s.png" % name, daten)     # Beispiele erfüllen die eigenen Regeln

    def test_keine_fremden_grafiken_im_repository(self):
        with open(os.path.join(REPO, ".gitignore"), encoding="utf-8") as f:
            self.assertIn("/web/bilder/privat/", f.read())

    @unittest.skipIf(Image is None, "Pillow fehlt – make venv")
    @unittest.skipUnless(port_frei(PORT), "Port belegt")
    def test_reihenfolge(self):
        ordner = tempfile.mkdtemp(prefix="ff-8068-")
        self.addCleanup(shutil.rmtree, ordner, True)
        webdir = os.path.join(ordner, "web")
        for teil, farbe in (("spiele", "green"), ("privat", "blue")):
            os.makedirs(os.path.join(webdir, "bilder", teil, "huepfen"))
            with open(os.path.join(webdir, "bilder", teil, "huepfen", "gras.png"), "wb") as f:
                f.write(png(farbe))
        hub = neuer_hub(os.path.join(ordner, "daten"), Uhr(MITTWOCH))
        server = web.baue_server(web.KioskHandler, hub, webdir, os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def farbe():
            with urllib.request.urlopen(URL + "/bilder/spiele/huepfen/gras.png", timeout=5) as a:
                return Image.open(io.BytesIO(a.read())).convert("RGB").getpixel((1, 1))
        self.assertEqual(farbe(), (0, 128, 0), "8.0.139: privater Ordner zählt nicht mehr - das selbst gezeichnete Beispiel")
        hub.bildplatz_speichern("spiele/huepfen/gras.png", png("red"))
        self.assertEqual(farbe(), (255, 0, 0), "eigenes Bild der Eltern zuerst")


if __name__ == "__main__":
    unittest.main()
