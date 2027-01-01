"""9.3.2: Startbildschirm beim Hochfahren - Plymouth, kiosk/startbild.py und Startseite zeigen dasselbe Bild."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests"), os.path.join(REPO, "kiosk")]

import startbild  # noqa: E402
from test_v9_oberflaeche import AmFernseher as Fernseher, sync_playwright  # noqa: E402

BILDER = os.path.join(REPO, "web", "bilder", "startbild")
FOTOS = os.environ.get("FF_FOTOS")


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Gleich(unittest.TestCase):
    def test_masse_im_plymouth_skript(self):
        m, skript = json.loads(lies("web", "bilder", "startbild", "masse.json")), lies("system", "plymouth", "fernsehfranzi.script")
        self.assertIn("setze(franzi, %d, %d, 5)" % tuple(m["franzi"]), skript)
        x, y = [[int(n) for n in re.findall(r"stern_%s\[\d\] = (\d+);" % a, skript)] for a in "xy"]
        self.assertEqual([list(p) for p in zip(x, y)], m["sterne"])
        self.assertIn("setze(punkte[i], %d + 68 * i, %d, 5)" % tuple(m["punkte"][0]), skript)
        self.assertEqual(tuple(int(n) for n in re.findall(r"folge\[\d+\] = (\d);", skript)), startbild.FOLGE)
        for name in re.findall(r'"([\w-]+\.png)"', skript):
            self.assertTrue(os.path.exists(os.path.join(BILDER, name)), name)

    def test_kiosk_meldet_die_richtige_datei(self):
        import kiosk
        self.assertEqual(kiosk.STARTBILD_FERTIG, startbild.fertig())

    def test_ein_fehler_haelt_den_start_nicht_auf(self):
        r = subprocess.run([sys.executable, os.path.join(REPO, "kiosk", "startbild.py")], capture_output=True, text=True, timeout=20,
                           env=dict(os.environ, DISPLAY="", WAYLAND_DISPLAY="", XDG_RUNTIME_DIR=tempfile.gettempdir()))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_nur_einmal_nach_dem_hochfahren(self):
        from test_v3_server import Uhr, neuer_hub
        for sekunden, soll in ((40, True), (4000, False)):
            ordner = tempfile.mkdtemp(prefix="ff-sb-")
            self.addCleanup(shutil.rmtree, ordner, True)
            datei = os.path.join(ordner, "uptime")
            with open(datei, "w") as f:
                f.write("%s.12 99.9\n" % sekunden)
            hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 31, 15, 0)))
            self.assertEqual([hub.startbild_zeigen(datei), hub.startbild_zeigen(datei)], [soll, False])


class Einbau(unittest.TestCase):
    """startbild_einrichten aus install.sh mit nachgestelltem Gerät: Gelingt der Neubau des Startabbilds nicht, bleibt das alte."""
    def lauf(self, neubau, kopie=True):
        o = tempfile.mkdtemp(prefix="ff-ply-")
        self.addCleanup(shutil.rmtree, o, True)
        for d in ("boot/firmware", "etc", "themes", "sich"):
            os.makedirs(os.path.join(o, d))
        for p, inhalt in (("boot/initrd.img-k", "alt"), ("boot/firmware/initramfs7", "alt"), ("boot/firmware/initramfs8", "anderer"), ("etc/plymouthd.conf", "[Daemon]\nTheme=pix\n")):
            with open(os.path.join(o, p), "w") as f:
                f.write(inhalt)
        text = lies("install", "install.sh")
        teil = re.search(r"(?ms)^startbild_einrichten\(\) \{.*?^\}$", text).group(0)
        teil = teil.replace("/boot/", o + "/boot/").replace("df -Pk /boot ", "df -Pk %s/boot " % o).replace("[ ! -x /usr/sbin/plymouthd ]", "false").replace("command -v update-initramfs > /dev/null", "true")
        kopf = """set -euo pipefail
uname() { echo k; }
lsinitramfs() { cat "$1"; }
update-initramfs() { echo bau >> %(o)s/gebaut; %(neubau)s; %(kopie)s; }
CODE=%(repo)s; SICHERUNG=%(o)s/sich; PLY_CONF=%(o)s/etc/plymouthd.conf; PLY_THEMA=%(o)s/themes/fernsehfranzi
""" % {"o": o, "repo": REPO, "neubau": neubau.replace("ABBILD", o + "/boot/initrd.img-k"), "kopie": "cp %s/boot/initrd.img-k %s/boot/firmware/initramfs7" % (o, o) if kopie else "true"}
        r = subprocess.run(["bash", "-c", kopf + teil + "\nstartbild_einrichten\nstartbild_einrichten\necho FERTIG"], capture_output=True, text=True)
        self.assertIn("FERTIG", r.stdout, r.stderr)

        def inhalt(p):
            with open(os.path.join(o, p)) as f:
                return f.read()
        self.assertEqual(inhalt("boot/firmware/initramfs8"), "anderer")
        self.assertEqual(inhalt("boot/initrd.img-k"), inhalt("boot/firmware/initramfs7"))
        return inhalt, r

    def test_gelungen_und_beim_zweiten_mal_nichts_zu_tun(self):
        inhalt, _ = self.lauf("printf 'usr/share/plymouth/themes/fernsehfranzi/hintergrund.png\\nplymouth/script.so\\n' > ABBILD")
        self.assertIn("Theme=fernsehfranzi", inhalt("etc/plymouthd.conf"))
        self.assertEqual(inhalt("gebaut"), "bau\n")

    def test_misslungen_bleibt_das_alte(self):
        for neubau, kopie in (("echo kaputt > ABBILD", True), ("printf 'themes/fernsehfranzi/hintergrund.png plymouth/script.so' > ABBILD", False), ("return 1", False)):
            with self.subTest(neubau=neubau):
                inhalt, r = self.lauf(neubau, kopie)
                self.assertEqual(inhalt("boot/firmware/initramfs7"), "alt")
                self.assertIn("Theme=pix", inhalt("etc/plymouthd.conf"))
                self.assertIn("alles zurück", r.stderr)

    def test_autostart_zuerst_und_nur_einmal(self):
        o = tempfile.mkdtemp(prefix="ff-auto-")
        self.addCleanup(shutil.rmtree, o, True)
        datei = os.path.join(o, "autostart")
        with open(datei, "w") as f:
            f.write("sleep 5\npython3 /x/fernsehfranzi/kiosk/kiosk.py &\n")
        teil = re.search(r'(?ms)^if ! grep -q "kiosk/startbild.py".*?^fi$', lies("install", "install.sh")).group(0)
        subprocess.run(["bash", "-euc", teil + "\n" + teil], check=True, env=dict(os.environ, LABWC_BEN=datei, CODE="/x/fernsehfranzi"))
        with open(datei) as f:
            self.assertEqual(f.read().splitlines(), ["# FernsehFranzi - Startbildschirm", "/usr/bin/python3 /x/fernsehfranzi/kiosk/startbild.py &", "sleep 5", "python3 /x/fernsehfranzi/kiosk/kiosk.py &"])


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class Startseite(Fernseher):
    def test_blendet_aus_sobald_die_kacheln_da_sind(self):
        s = self.seite("konsole")
        s.wait_for_selector(".kachel")
        self.assertEqual(s.locator("#startbild").count(), 0, "ohne Hochfahren kein Startbild")
        self.hub.startbild_zeigen = lambda: True
        sperre = []
        s.route("**/api/apps", lambda r: sperre.append(r))
        s.reload(wait_until="domcontentloaded")
        s.wait_for_selector("#startbild .sb-franzi")
        s.wait_for_timeout(500)
        if FOTOS:
            s.screenshot(path=os.path.join(FOTOS, "sb-web.png"))
        self.assertTrue(s.evaluate("document.elementFromPoint(640, 360).closest('#startbild') !== null"))
        s.unroute("**/api/apps")
        for r in sperre:
            r.continue_()
        s.wait_for_selector("#startbild", state="detached")
        self.assertEqual(self.fehler, [])


del Fernseher


if __name__ == "__main__":
    unittest.main()
