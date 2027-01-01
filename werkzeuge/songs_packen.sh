#!/usr/bin/env bash
# 9.3.2: Band-Songs aus YuE2 per Doppelklick packen. Aufruf aus der Start-Datei im Song-Ordner:
#   bash werkzeuge/songs_packen.sh "<Ordner mit Songs>"      Ergebnis: <Ordner>/Fertig/*.zip und Fertig/Hörproben/
ordner="$1"
hier="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ende() { echo; read -r -p "Fertig. Zum Schließen Enter drücken " _ || true; exit "$1"; }
echo "FernsehFranzi - Band-Songs packen"
[ -d "$ordner" ] || { echo "Der Ordner wurde nicht gefunden: $ordner"; ende 1; }
command -v ffmpeg >/dev/null || { echo "Es fehlt das Programm ffmpeg."; ende 1; }
python3 -c "import numpy, scipy" 2>/dev/null || { echo "Es fehlen die Python-Pakete numpy und scipy."; ende 1; }
python3 "$hier/yue_bass.py" "$ordner" --fertig; r=$?
if [ -d "$ordner/Fertig" ] && [ -z "$OHNE_FENSTER" ]; then xdg-open "$ordner/Fertig" >/dev/null 2>&1 & fi
ende $r
