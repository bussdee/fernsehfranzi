#!/usr/bin/env python3
"""9.0.13: Der PC nimmt dem Fernseh-Pi Rechenarbeit ab. Aufruf nur aus deploy_v3.sh (oder von Hand mit denselben Schritten).

  vorarbeit.py rechnen <host>    Band-Songs vom Gerät holen (nur lesen) und hier als Begleitung umwandeln
  vorarbeit.py bringen <host>    Fertiges, das auf dem Gerät noch fehlt, dorthin legen

Immer nur Hilfe: Ohne diesen Schritt (anderes Gerät, kein ffmpeg am PC, neue Songs) rechnet das Gerät selbst, siehe
``Tonstudio.begleitungen_vorbereiten``. Ein Fehler hier hält deshalb nie ein Deploy auf. Alles liegt in .local/ und wird nie versioniert.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import band_songs, projekte, tonstudio  # noqa: E402

ORT = os.path.join(REPO, ".local", "vorarbeit")
DATEN = "fernsehfranzi-daten"
SSH = "ssh -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4"


def rsync(*was):
    subprocess.run(["rsync", "-a", "--timeout=60", "-e", SSH, *was], check=True)


def rechnen(ort, umrechnen=tonstudio._ffmpeg):
    """Fehlendes umwandeln, Überholtes weg. Gibt (neu, gesamt) zurück."""
    songs, fertig = os.path.join(ort, band_songs.ORDNER), os.path.join(ort, tonstudio.BEGLEITUNGEN)
    os.makedirs(fertig, exist_ok=True)
    pfade = [os.path.join(songs, n) for n in sorted(os.listdir(songs)) if n.rsplit(".", 1)[-1] in band_songs.MIME]
    soll = {tonstudio.Tonstudio._fertig_name(p): p for p in pfade}
    for name in set(os.listdir(fertig)) - set(soll):
        os.remove(os.path.join(fertig, name))

    def einer(name):
        ziel = os.path.join(fertig, name)
        if os.path.exists(ziel):
            return 0
        try:
            roh = umrechnen(soll[name], projekte.RATE, projekte.SEKUNDEN_MAX)
        except ValueError as fehler:
            print("   %s: %s" % (os.path.basename(soll[name]), fehler))
            return 0
        with open(ziel + ".neu", "wb") as f:
            f.write(roh)
        os.replace(ziel + ".neu", ziel)
        return 1
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as gruppe:
        return sum(gruppe.map(einer, soll)), len(soll)


def main(was, host):
    if was == "rechnen":
        os.makedirs(ORT, exist_ok=True)
        rsync("--delete", "%s:%s/%s/" % (host, DATEN, band_songs.ORDNER), os.path.join(ORT, band_songs.ORDNER) + "/")
        neu, gesamt = rechnen(ORT)
        fertig = len(os.listdir(os.path.join(ORT, tonstudio.BEGLEITUNGEN)))
        print("   %d von %d Songs sind fertig umgewandelt (%s)." % (fertig, gesamt, "%d davon neu" % neu if neu else "nichts Neues dabei"))
    elif was == "bringen":
        rsync("--ignore-existing", "--exclude=*.neu", os.path.join(ORT, tonstudio.BEGLEITUNGEN) + "/", "%s:%s/%s/" % (host, DATEN, tonstudio.BEGLEITUNGEN))
        print("   Fertige Begleitungen liegen auf dem Gerät.")
    else:
        raise ValueError(was)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, subprocess.SubprocessError, ValueError, TypeError) as fehler:
        print("   Vorarbeit übersprungen (%s) – das Gerät rechnet dann selbst." % fehler)
        sys.exit(1)
