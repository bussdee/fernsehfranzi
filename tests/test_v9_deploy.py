"""v9: Ausliefern und Rückweg (werkzeuge/deploy_v3.sh, install/rollback.sh) - im Trockenen: „Gerät“ ist ein Ordner, ssh führt dort aus,
sudo schreibt nur mit. Der Rückweg muss wieder ein laufendes 8.0.317 ergeben: alter Code, Dienste an, Daten unberührt."""
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUB = {
    # ssh [-o …] ziel befehl …: führt den Befehl im Heimordner des „Geräts“ aus, /var/backups liegt ebenfalls dort.
    # NETZ_WEG: Enthält der Befehl diesen Text, bricht die Verbindung ab (NETZ_BYTES: erst nach so vielen Bytes); alle Befehle danach
    # scheitern auch, solange die Datei „netz-weg“ da ist.
    "ssh": '''#!/bin/bash
while [ "${1:0:1}" = - ]; do if [ "$1" = -o ] || [ "$1" = -l ]; then shift 2; else shift; fi; done
shift; export HOME="$GERAET"; cd "$HOME"
[ ! -e "$GERAET/netz-weg" ] || exit 255
befehl="$*"; echo "$befehl" | head -n 1 >> "$GERAET/ssh.log"
if [ -n "$NETZ_WEG" ] && [[ "$befehl" == *"$NETZ_WEG"* ]]; then
  touch "$GERAET/netz-weg"
  [ -z "$NETZ_BYTES" ] || "$PYTHON" "$GERAET/../stub/abschneiden" "$NETZ_BYTES" "$befehl"
  exit 255
fi
exec bash -c "${befehl//\\/var\\/backups/$GERAET/var/backups}"
''',
    "sudo": '''#!/bin/bash
[ "$1" = -n ] && shift
echo "$*" >> "$GERAET/root.log"
case "$*" in *install.sh*) n=$(ls "$GERAET/var/backups/fernsehfranzi" 2>/dev/null | wc -l); s="$GERAET/var/backups/fernsehfranzi/v3-20261224-00000$n"
  mkdir -p "$s"; printf '%b' "$DIENSTE" > "$s/dienste.txt"; exit ${INSTALL_ENDE:-0};; esac
''',
    "df": '''#!/bin/bash
echo kopf; echo "/dev/x 1 1 ${FREI_KB:-40000000} 1% /"
''',
    # reicht so viele Bytes zum Gerät durch, dann ist die Leitung tot
    "abschneiden": '''import os, subprocess, sys
p = subprocess.Popen(["bash", "-c", sys.argv[2]], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
rest = int(sys.argv[1])
while rest > 0:
    b = os.read(0, min(rest, 65536))
    if not b:
        break
    os.write(p.stdin.fileno(), b)
    rest -= len(b)
p.kill()
''',
    "pgrep": "#!/bin/bash\nexit ${EINRICHTUNG_LAEUFT:-1}\n",
    "python3": "#!/bin/bash\necho pi-check ok\n",
    # jeder Aufruf eine Sekunde später: Die Sicherungen heißen nach der Uhrzeit
    "date": '''#!/bin/bash
[ "$1" = +%Y%m%d-%H%M%S ] || exec /bin/date "$@"
echo x >> "$GERAET/uhr"; printf '20261224-09%04d\\n' "$(wc -l < "$GERAET/uhr")"
''',
    "sleep": "#!/bin/bash\n",
    "git": "#!/bin/bash\necho abc1234\n",
}


def schreibe(pfad, inhalt, modus=0o644):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as f:
        f.write(inhalt)
    os.chmod(pfad, modus)


def lies(*teile):
    with open(os.path.join(*teile), encoding="utf-8") as f:
        return f.read()


@unittest.skipIf(shutil.which("rsync") is None, "rsync fehlt")
class Ausliefern(unittest.TestCase):
    def setUp(self):
        self.wurzel = tempfile.mkdtemp(prefix="ff-deploy-")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.repo, self.geraet, stub = (os.path.join(self.wurzel, n) for n in ("repo", "geraet", "stub"))
        for name, inhalt in STUB.items():
            schreibe(os.path.join(stub, name), inhalt, 0o755)
        schreibe(os.path.join(self.repo, "VERSION"), "9.0.0\n")
        for teil in ("server", "web", "kiosk", "eingabe", "fernbedienung", "system"):
            schreibe(os.path.join(self.repo, teil, "neu.txt"), "v9")
        with open(os.path.join(self.repo, "web", "gross.bin"), "wb") as f:
            f.write(os.urandom(3000000))
        shutil.copytree(os.path.join(REPO, "install"), os.path.join(self.repo, "install"))
        shutil.copytree(os.path.join(REPO, "werkzeuge"), os.path.join(self.repo, "werkzeuge"), ignore=lambda o, n: [x for x in n if x != "deploy_v3.sh"])
        self.code, self.daten = os.path.join(self.geraet, "fernsehfranzi"), os.path.join(self.geraet, "fernsehfranzi-daten")
        schreibe(os.path.join(self.code, "VERSION"), "8.0.317\n")
        schreibe(os.path.join(self.code, "server", "alt.txt"), "8.0.317")
        schreibe(os.path.join(self.daten, "meintag.json"), '{"sterne": 10}')
        schreibe(os.path.join(self.daten, "piper", "stimme.onnx"), "groß")
        schreibe(os.path.join(self.daten, "chromium-profil", "Cookies"), "geheim")
        self.umgebung = dict(os.environ, PATH=stub + ":" + os.environ["PATH"], GERAET=self.geraet, PYTHON=sys.executable, PI_HOST="probe@geraet.test", ADMIN_HOST="",
                             V3_PATH="~/fernsehfranzi", LC_ALL="C.UTF-8",
                             DIENSTE="fernsehfranzi-server enabled\\nfernsehfranzi-eingabe enabled\\n")

    def lauf(self, *was, antworten=("ja", "ja"), **umgebung):
        """Wie am Terminal: Rückfragen bekommen der Reihe nach diese Antworten. Rückgabe: Ende, Ausgabe, Zahl der Rückfragen."""
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe("bash", ["bash", os.path.join(self.repo, "werkzeuge", "deploy_v3.sh"), *was], dict(self.umgebung, **umgebung))
        aus, gefragt, ende = b"", 0, time.time() + 20
        while time.time() < ende:
            if not select.select([fd], [], [], 1)[0]:
                continue
            try:
                stueck = os.read(fd, 4096)
            except OSError:
                break
            if not stueck:
                break
            aus += stueck
            while aus.count(b"[ja/NEIN]") > gefragt:
                os.write(fd, antworten[gefragt].encode() + b"\n")
                gefragt += 1
        else:
            os.kill(pid, 9)
            self.fail("hängt:\n" + aus.decode("utf-8", "replace"))
        os.close(fd)
        netz = os.path.join(self.geraet, "netz-weg")
        if os.path.exists(netz):
            os.remove(netz)                                      # beim nächsten Aufruf ist das Netz wieder da
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), aus.decode("utf-8", "replace"), gefragt

    def version(self):
        return lies(self.code, "VERSION").strip()

    def alter_code(self):
        """Der Code am Gerät ist vollständig und genau der alte."""
        dateien = sorted(os.path.relpath(os.path.join(o, x), self.code) for o, _, f in os.walk(self.code) for x in f)
        self.assertEqual(dateien, ["VERSION", "server/alt.txt"])
        self.assertEqual(self.version(), "8.0.317")

    def stand(self, aus):
        namen = set(re.findall(r"make v3-rollback SICHERUNG=(\S*)", aus))
        self.assertEqual(len(namen), 1, "genau ein Rückweg muss dastehen\n" + aus)
        name = namen.pop()
        self.assertTrue(name.startswith("8.0.317-"), aus)
        return name

    def zurueck(self, name, **umgebung):
        code, aus, gefragt = self.lauf("zurueck", name, **umgebung)
        self.assertEqual((code, gefragt), (0, 2), aus)
        self.alter_code()
        self.assertEqual(lies(self.geraet, "root.log").splitlines()[-1], "systemctl reboot")
        return aus

    def test_hin_sichert_und_zurueck_holt_den_alten_code(self):
        code, aus, gefragt = self.lauf("los")
        self.assertEqual((code, gefragt), (0, 2), aus)
        self.assertEqual(self.version(), "9.0.0")
        self.assertFalse(os.path.exists(os.path.join(self.code, "server", "alt.txt")))
        self.assertEqual(os.listdir(self.code).count(".umstellung"), 0)
        self.assertFalse(os.path.exists(self.code + "-neu"))
        name = self.stand(aus)
        self.assertIn(name, lies(self.repo, ".local", "RUECKWEG"))
        eigene = os.path.join(self.geraet, "fernsehfranzi-sicherungen")
        self.assertEqual(os.listdir(eigene), [name])
        self.assertEqual(lies(eigene, name, "daten", "meintag.json"), '{"sterne": 10}')
        self.assertEqual(os.stat(eigene).st_mode & 0o077, 0)                       # private Daten
        for weg in ("piper", "chromium-profil", "wartung.json"):
            self.assertFalse(os.path.exists(os.path.join(eigene, name, "daten", weg)), weg)
        schreibe(os.path.join(self.daten, "meintag.json"), '{"sterne": 12}')       # danach verdient
        self.zurueck(name)
        self.assertEqual(lies(self.daten, "meintag.json"), '{"sterne": 12}')
        self.assertIn("rollback.sh", lies(self.geraet, "root.log").splitlines()[-2])
        # der Pfad des Systemteils (steht in der Ausgabe von install.sh) führt zum selben Stand
        code, aus, _ = self.lauf("zurueck", "/var/backups/fernsehfranzi/v3-20261224-000000", antworten=("nein",))
        self.assertIn("Zurück auf 8.0.317", aus)

    def test_ohne_beide_ja_passiert_nichts(self):
        for antworten in (("nein",), ("ja", "nein"), ("ja", "")):
            with self.subTest(antworten=antworten):
                code, aus, gefragt = self.lauf("los", antworten=antworten)
                self.assertEqual((code, gefragt), (1, len(antworten)), aus)
                self.alter_code()
                self.assertFalse(os.path.exists(os.path.join(self.geraet, "fernsehfranzi-sicherungen")))
                self.assertFalse(os.path.exists(os.path.join(self.daten, "wartung.json")))
        self.assertFalse(os.path.exists(os.path.join(self.geraet, "root.log")))
        ohne = subprocess.run(["setsid", "bash", os.path.join(self.repo, "werkzeuge", "deploy_v3.sh"), "los"], env=self.umgebung, input="ja\nja\n",
                              capture_output=True, text=True)                      # ohne Terminal zählt ein durchgereichtes „ja“ nicht
        self.assertEqual(ohne.returncode, 1)
        self.assertIn("Kein Terminal", ohne.stdout)
        self.alter_code()

    def test_plan_sagt_was_sich_aendert(self):
        code, aus, gefragt = self.lauf("plan")
        self.assertEqual((code, gefragt), (0, 0), aus)
        self.assertIn("8.0.317 → 9.0.0", aus)
        self.assertRegex(aus, r"Dateien: \d+ neu, 1 geändert, 1 entfernt")
        self.assertRegex(aus, r"entfernt +server/alt.txt")
        self.alter_code()
        self.assertIn("Keine Verbindung", self.lauf("plan", NETZ_WEG="cat ~")[1])

    def test_auch_zurueck_braucht_beide_ja(self):
        name = self.stand(self.lauf("los")[1])
        for antworten in (("nein",), ("ja", "nein")):
            self.assertEqual(self.lauf("zurueck", name, antworten=antworten)[0], 1)
            self.assertEqual(self.version(), "9.0.0")

    def test_zu_wenig_platz(self):
        code, aus, _ = self.lauf("los", FREI_KB="900000")
        self.assertEqual(code, 1, aus)
        self.assertIn("Zu wenig Platz", aus)
        self.alter_code()
        self.assertEqual(os.listdir(os.path.join(self.geraet, "fernsehfranzi-sicherungen")), [])
        self.assertFalse(os.path.exists(os.path.join(self.daten, "wartung.json")))

    def test_netz_weg_vor_dem_austausch_laesst_alles_beim_alten(self):
        for stelle, nach in (("set -eu; umask", ""), ("mkdir -p ~/fernsehfranzi ", ""), ("fernsehfranzi-neu/", "400000")):
            with self.subTest(stelle=stelle):
                code, aus, _ = self.lauf("los", NETZ_WEG=stelle, NETZ_BYTES=nach)
                self.assertNotEqual(code, 0, aus)
                self.assertIn("läuft unverändert die alte Version", aus)
                self.alter_code()
        self.assertTrue(os.listdir(self.code + "-neu"))                            # ein Teil war schon da, aber nur daneben
        self.assertFalse(os.path.exists(os.path.join(self.geraet, "root.log")))
        code, aus, _ = self.lauf("los")                                            # zweiter Versuch geht durch
        self.assertEqual((code, self.version()), (0, "9.0.0"), aus)

    def test_netz_weg_danach_nennt_den_rueckweg(self):
        for stelle in ("code=$(cd", "sudo -n bash", "rm -f ~/fernsehfranzi/.umstellung"):
            with self.subTest(stelle=stelle):
                code, aus, _ = self.lauf("los", NETZ_WEG=stelle)
                self.assertNotEqual(code, 0, aus)
                self.zurueck(self.stand(aus))

    def test_halb_ausgetauscht_und_nochmal_ausgeliefert(self):
        """Nach einem Fehlschlag führt auch das nächste Deploy zum letzten heilen Stand zurück, nicht zum halben."""
        code, aus, _ = self.lauf("los", INSTALL_ENDE="1")
        self.assertEqual(code, 1, aus)
        name = self.stand(aus)
        os.remove(os.path.join(self.code, "install", "rollback.sh"))
        code, aus, _ = self.lauf("los")
        self.assertEqual((code, self.stand(aus)), (0, name), aus)
        self.zurueck(name)
        self.assertIn("v3-20261224-000000", lies(self.geraet, "root.log").splitlines()[-2])      # Systemteil von vor dem ersten Versuch

    def test_zurueck_ist_eindeutig(self):
        name = self.stand(self.lauf("los")[1])
        code, aus, gefragt = self.lauf("zurueck", name, NETZ_WEG="sich=")
        self.assertEqual((code, gefragt), (1, 0), aus)
        self.assertIn("Keine Verbindung", aus)
        code, aus, _ = self.lauf("zurueck", name, EINRICHTUNG_LAEUFT="0")
        self.assertIn("läuft die Einrichtung noch", aus)
        self.assertEqual((code, self.version()), (1, "9.0.0"))
        for stelle in ("rsync -a --delete", "sudo -n bash"):                       # mittendrin weg: derselbe Befehl macht es fertig
            code, aus, _ = self.lauf("zurueck", name, NETZ_WEG=stelle)
            self.assertNotEqual(code, 0, aus)
            self.assertIn("Derselbe Befehl noch einmal", aus)
        self.zurueck(name)
        code, aus, gefragt = self.lauf("zurueck", "8.0.1-gibtsnicht")
        self.assertEqual((code, gefragt), (2, 0))
        self.assertIn(name, aus)                                                   # nennt, was da ist
        for falsch in ("", "/etc", "8.0'; rm -rf x", "../x"):
            self.assertEqual(self.lauf("zurueck", falsch)[0], 2, falsch)

    def test_alte_sicherung_ohne_code_wird_abgelehnt(self):
        schreibe(os.path.join(self.geraet, "var", "backups", "fernsehfranzi", "v3-alt", "dienste.txt"), "fernsehfranzi-server enabled\n")
        code, aus, _ = self.lauf("zurueck", "/var/backups/fernsehfranzi/v3-alt")
        self.assertEqual(code, 2, aus)
        self.assertIn("keinen gesicherten Code", aus)
        self.assertFalse(os.path.exists(os.path.join(self.geraet, "root.log")))


class Rollback(unittest.TestCase):
    def test_schaltet_die_dienste_wieder_ein(self):
        schleife = re.search(r"(?ms)^while read -r dienst zustand; do.*?^done < [^\n]*", lies(REPO, "install", "rollback.sh")).group(0)
        with tempfile.TemporaryDirectory() as o:
            schreibe(os.path.join(o, "dienste.txt"), "fernsehfranzi-server enabled\nfernsehfranzi-eingabe enabled\n")
            aus = subprocess.run(["bash", "-c", 'set -euo pipefail\nsystemctl() { echo "$*"; }\nSICHERUNG=%s\n%s' % (o, schleife)],
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual(aus.split("\n")[:2], ["enable fernsehfranzi-server.service", "enable fernsehfranzi-eingabe.service"])


if __name__ == "__main__":
    unittest.main()
