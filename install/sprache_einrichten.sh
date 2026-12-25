#!/usr/bin/env bash
# FernsehFranzi 8.0.286 - Sprachsteuerung einrichten (einmal, auf dem Fernseher; Sebastian führt es selbst aus).
#
# Legt im Datenordner an:
#   sprache/venv/     eigene Python-Umgebung mit vosk (berührt das System-Python nicht)
#   sprache/modell/   kleines deutsches Sprachmodell von alphacephei.com (etwa 45 MB)
# Danach im Elternbereich unter Gerät & Hilfe → 🎤 Sprachsteuerung einschalten. Nichts davon läuft dauerhaft:
# der Erkennungs-Prozess startet nur nach dem Drücken der Sprechtaste und schläft nach 10 Minuten wieder ein.
#
# Aufruf:  bash install/sprache_einrichten.sh [DATENORDNER]
#          (ohne Angabe: $FERNSEHFRANZI_DATEN oder /home/family/fernsehfranzi-daten)
# Rückgängig: rm -r <DATENORDNER>/sprache
set -euo pipefail

DATEN="${1:-${FERNSEHFRANZI_DATEN:-/home/family/fernsehfranzi-daten}}"
ZIEL="$DATEN/sprache"
MODELL_NAME="vosk-model-small-de-0.15"
MODELL_URL="https://alphacephei.com/vosk/models/$MODELL_NAME.zip"   # geprüft 22.12.2026: 45 MB, Apache 2.0, „für RPi“
VOSK_VERSION="0.3.45"   # geprüft 22.12.2026: Paket für linux_armv7l (Pi 3, 32 Bit) vorhanden

[ -d "$DATEN" ] || { echo "Datenordner $DATEN gibt es nicht – bitte als Argument angeben." >&2; exit 1; }
mkdir -p "$ZIEL"
echo "▶ Sprachsteuerung nach $ZIEL"

if [ ! -x "$ZIEL/venv/bin/python" ]; then
  echo "▶ Python-Umgebung anlegen …"
  python3 -m venv "$ZIEL/venv"
fi
echo "▶ vosk $VOSK_VERSION installieren …"
"$ZIEL/venv/bin/python" -m pip install --quiet --upgrade pip
"$ZIEL/venv/bin/python" -m pip install --quiet "vosk==$VOSK_VERSION"
"$ZIEL/venv/bin/python" -c "import vosk; print('  ✓ vosk', vosk.__file__)"

if [ ! -d "$ZIEL/modell/am" ] && [ ! -d "$ZIEL/modell/conf" ]; then
  echo "▶ Sprachmodell laden ($MODELL_URL) …"
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  if command -v curl >/dev/null; then curl -fL --retry 3 -o "$TMP/modell.zip" "$MODELL_URL"
  else wget -O "$TMP/modell.zip" "$MODELL_URL"; fi
  python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$TMP/modell.zip" "$TMP"
  [ -d "$TMP/$MODELL_NAME" ] || { echo "Im Modell-Paket fehlt der Ordner $MODELL_NAME." >&2; exit 1; }
  rm -rf "$ZIEL/modell"
  mv "$TMP/$MODELL_NAME" "$ZIEL/modell"
fi
echo "  ✓ Modell: $(du -sh "$ZIEL/modell" | cut -f1)"

echo "▶ Probelauf (lädt das Modell einmal) …"
HIER="$(cd "$(dirname "$0")/.." && pwd)"
printf '{"saetze": ["ja", "nein"], "laenge": 32000}\n' > "$ZIEL/probe.kopf"
python3 -c "import sys; sys.stdout.buffer.write(open(sys.argv[1],'rb').read() + bytes(32000))" "$ZIEL/probe.kopf" \
  | timeout 120 "$ZIEL/venv/bin/python" "$HIER/server/fernsehfranzi/hoeren_dienst.py" "$ZIEL/modell"
rm -f "$ZIEL/probe.kopf"
echo "✅ Fertig. Jetzt im Elternbereich: Gerät & Hilfe → 🎤 Sprachsteuerung einschalten."
