#!/bin/bash
# FernsehFranzi – ScummVM (Abenteuer wie „Day of the Tentacle“) auf dem Fernseh-Pi einrichten. Aufruf nur über make.
#
#   werkzeuge/scummvm_einrichten.sh plan   zeigt, was passieren würde (ändert nichts)
#   werkzeuge/scummvm_einrichten.sh los    installiert und richtet ein – ZWEI Rückfragen, die Eltern antworten
#
# Gemessen am 23.12.2026 (nur gelesen): ~/RetroPie/roms/scummvm/Day of the Tentacle [CD-DOS-German-1993]/ liegt da,
# aber kein ScummVM (weder lr-scummvm noch scummvm) und kein Eintrag „scummvm“ in EmulationStation.
#
# Weg: lr-scummvm über RetroPie-Setup – derselbe Weg wie C64/Amiga (retro_erweitern.sh). Für Raspberry Pi OS 12 auf dem
# Pi 3 gibt es ein fertiges Paket (files.retropie.org.uk …/bookworm/rpi3/kms/libretrocores/lr-scummvm.tar.gz), also
# wenige Minuten statt Bauen aus dem Quelltext. Läuft in RetroArch: Controller, Hotkeys, runcommand und die Spielzeit-
# Zählung des Fernsehers (retro.py) gelten wie bei allen anderen Retro-Spielen.
#
# Startdatei: EmulationStation zeigt für „scummvm“ nur Dateien mit .svm/.sh. Je Spielordner legt das Skript darin
# „<Spielname>.svm“ an (Name ohne [..]/(..)-Zusätze). Der Kern nimmt eine Datei, die nicht auf .scummvm endet, als
# „Datei im Spielordner“ und erkennt das Spiel aus dem Ordner selbst (libretro/scummvm, libretro-core.cpp). Der Ordner
# wird NICHT umbenannt – der Retro-Bereich des Fernsehers listet Dateien, so zeigen beide dasselbe Spiel mit demselben
# Pfad (Spielzeit, „Weiter spielen“).
#
# Tasten: 8.0.311 – keine eigene Belegung. Controller und Tastatur gehören im Spiel ganz dem Emulator (so, wie er es
# von Haus aus vorgibt). Die zwei Zeilen, die 8.0.310 in retroarch-core-options.cfg geschrieben hat (A/B = Klicks),
# entfernt das Skript wieder – nur genau diese Zeilen, andere Einstellungen bleiben.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=10)
PAKET=lr-scummvm

frage() {
  local antwort
  if ! { exec 3</dev/tty; } 2>/dev/null; then
    echo "❌ Kein Terminal – die Bestätigung muss ein Mensch eintippen. Abgebrochen."
    exit 1
  fi
  read -r -u 3 -p "$1 [ja/NEIN] " antwort
  exec 3<&-
  [ "$antwort" = "ja" ] || { echo "❌ Abgebrochen."; exit 1; }
}

# Läuft als Kiosk-Benutzer auf dem Pi (im Test in einem Schein-HOME). Jeder Schritt nur, wenn nötig.
EINRICHTEN_REMOTE='
set -eu
modus="$1"
tu() { if [ "$modus" = los ]; then "$@"; fi; }
roms="${ROMS:-$HOME/RetroPie/roms/scummvm}"
opt="${RA_OPT:-/opt/retropie/configs/all/retroarch-core-options.cfg}"
q="$(printf "\042")"
schreibe() { printf "%s\n" "$2" > "$1"; }
if [ ! -d "$roms" ]; then echo "  - Kein Ordner $roms – keine Spiele, nichts einzurichten."; exit 0; fi
n=0
for d in "$roms"/*; do
  [ -d "$d" ] || continue
  ordner="${d##*/}"
  case "$ordner" in .*|media|images|downloaded_images) continue ;; esac
  n=$((n + 1))
  da="$(find "$d" -maxdepth 1 -type f -iname "*.svm" | head -n 1)"
  if [ -n "$da" ]; then echo "  = $ordner: Startdatei ${da##*/} schon da"; continue; fi
  name="$(printf "%s" "${ordner%.svm}" | sed -E "s/[[:space:]]*\[[^]]*\]//g; s/[[:space:]]*\([^)]*\)//g; s/[[:space:]]+$//")"
  [ -n "$name" ] || name="${ordner%.svm}"
  echo "  + $ordner: Startdatei $q$name.svm$q anlegen"
  tu schreibe "$d/$name.svm" "FernsehFranzi: Startdatei fuer ScummVM - das Spiel wird aus diesem Ordner erkannt."
done
[ "$n" -gt 0 ] || echo "  - Keine Spielordner in $roms."
ohne_zeile() { grep -vxF "$2" "$1" > "$1.ff-neu" || true; cat "$1.ff-neu" > "$1"; rm -f "$1.ff-neu"; }
for zeile in "scummvm_mapper_a = ${q}RETROKE_LEFT_BUTTON${q}" "scummvm_mapper_b = ${q}RETROKE_RIGHT_BUTTON${q}"; do
  if grep -qxF "$zeile" "$opt" 2>/dev/null; then
    echo "  - Tasten: eigene Belegung von 8.0.310 entfernen (${zeile%% =*})"
    tu ohne_zeile "$opt" "$zeile"
  fi
done
tu sync
'

einrichten() {
  "${SSH[@]}" "$PI_HOST" "bash -s -- $1" <<<"$EINRICHTEN_REMOTE"
}

stand() {
  "${SSH[@]}" "$PI_HOST" 'so=/opt/retropie/libretrocores/lr-scummvm/scummvm_libretro.so
    [ -f "$so" ] && echo "  lr-scummvm: installiert" || echo "  lr-scummvm: fehlt"
    grep -q "<name>scummvm</name>" /etc/emulationstation/es_systems.cfg && echo "  scummvm in EmulationStation: ja" \
      || echo "  scummvm in EmulationStation: fehlt"
    printf "  Spielordner: %s\n" "$(find ~/RetroPie/roms/scummvm -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l)"
    printf "  Platz frei: %s\n" "$(df -h / | awk "NR==2{print \$4}")"'
}

retro_laeuft() {
  # wie retro_erweitern.sh: Prozessnamen statt pgrep -f (das fände die eigene SSH-Befehlszeile)
  "${SSH[@]}" "$PI_HOST" 'systemctl is-active --quiet fernsehfranzi-retropie.service fernsehfranzi-spiel.service ||
    pgrep -x retroarch >/dev/null || pgrep -x emulationstatio >/dev/null'
}

case "${1:-}" in
  plan)
    : "${PI_HOST:?PI_HOST fehlt – config/pi.mk}"
    echo "=== ScummVM auf $PI_HOST (Vorschau, ändert nichts) ==="
    stand
    echo "  Installiert würde (RetroPie-Setup, fertiges Paket, sonst Bauen): $PAKET"
    echo "  Danach als Kiosk-Benutzer:"
    einrichten plan
    ;;
  los)
    : "${PI_HOST:?PI_HOST fehlt – config/pi.mk}"
    KIOSK="${PI_HOST%%@*}"
    echo "=== ScummVM auf $PI_HOST ==="
    stand
    einrichten plan
    if retro_laeuft; then
      echo "❌ RetroPie oder ein Spiel läuft gerade. Bitte erst zur Startseite (EXIT), dann noch einmal."
      exit 1
    fi
    frage "❓ BESTÄTIGUNG 1/2: $PAKET auf dem Fernseh-Pi installieren und die Spiele einrichten?"
    frage "❓ BESTÄTIGUNG 2/2: Internet ist da, RetroPie läuft nicht – jetzt starten?"
    if [ -n "${ADMIN_HOST:-}" ]; then
      ziel=(ssh -tt -o ConnectTimeout=10 "$ADMIN_HOST")
      rp="sudo env SUDO_USER=$KIOSK /home/$KIOSK/RetroPie-Setup/retropie_packages.sh"
    else
      ziel=("${SSH[@]}" -tt "$PI_HOST")
      rp="sudo -n /home/$KIOSK/RetroPie-Setup/retropie_packages.sh"
    fi
    # erst das fertige Paket, sonst aus dem Quelltext bauen; configure legt System, BIOS-Daten und Startskript an
    "${ziel[@]}" "$rp $PAKET install_bin || $rp $PAKET" \
      || { echo "❌ $PAKET fehlgeschlagen – Ausgabe oben bitte in den Chat."; exit 1; }
    "${ziel[@]}" "$rp $PAKET configure" || true
    "${SSH[@]}" "$PI_HOST" 'test -f /opt/retropie/libretrocores/lr-scummvm/scummvm_libretro.so' \
      || { echo "❌ lr-scummvm ist danach nicht da – Ausgabe oben bitte in den Chat."; exit 1; }
    einrichten los
    stand
    echo "✅ Fertig. Am Fernseher: Retro → Abenteuer (ScummVM) → Day of the Tentacle."
    echo "   Steuerung: so, wie ScummVM/RetroArch es vorgeben – FernsehFranzi legt im Spiel keine Tasten um."
    ;;
  *) echo "Aufruf: werkzeuge/scummvm_einrichten.sh plan|los (über make scummvm-plan / scummvm-einrichten)"; exit 2 ;;
esac
