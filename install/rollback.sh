#!/bin/bash
# FernsehFranzi - Systemteil zurück auf den Stand vor einem Lauf von install.sh. Läuft als root.
#
#   rollback.sh <sicherungsordner>      z. B. /var/backups/fernsehfranzi/v3-20261224-090000
#
# Stellt die gesicherten Dateien wieder her und entfernt, was es vorher nicht gab. Die Dienste starten erst beim nächsten
# Neustart: Den alten Code holt werkzeuge/deploy_v3.sh zurueck. Der Datenordner ~/fernsehfranzi-daten bleibt, wie er ist
# (Daten überleben, Grundsatz 14, docs/ENTWICKLUNG.md). Danach: Gerät neu starten.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "rollback.sh muss als root laufen." >&2; exit 1; }
SICHERUNG="${1:?Aufruf: rollback.sh <sicherungsordner>}"
[ -f "$SICHERUNG/dienste.txt" ] || { echo "$SICHERUNG ist keine Sicherung von install.sh." >&2; exit 2; }

eigene() {   # Dateien, die nur install.sh anlegt: zurückholen, oder entfernen, wenn es sie vorher nicht gab
  case "$1" in
    /etc/systemd/system/fernsehfranzi-*.service|/etc/sudoers.d/fernsehfranzi|/usr/local/lib/fernsehfranzi/*|\
    /etc/systemd/system.conf.d/50-fernsehfranzi.conf|/etc/systemd/journald.conf.d/50-fernsehfranzi.conf|\
    /etc/chromium/policies/managed/fernsehfranzi*.json|/etc/NetworkManager/conf.d/90-fernsehfranzi-*|\
    */.config/labwc/rc.xml|*/.config/labwc/menu.xml|\
    */.config/pipewire/pipewire.conf.d/50-fernsehfranzi.conf|*/.config/pipewire/pipewire-pulse.conf.d/50-fernsehfranzi.conf) return 0 ;;
  esac
  return 1
}
geaenderte() {   # Dateien anderer Programme, die install.sh nur ändert: zurückholen, nie entfernen
  case "$1" in
    /etc/xdg/labwc/autostart|*/.config/labwc/autostart|*/es_input.cfg|*/es_settings.cfg|*/retroarch.cfg|*/retroarch-core-options.cfg|\
    /etc/plymouth/plymouthd.conf) return 0 ;;
  esac
  return 1
}

systemctl disable --now fernsehfranzi-eingabe.service fernsehfranzi-server.service 2>/dev/null || true

while IFS= read -r -d '' gesichert; do
  ziel="${gesichert#"$SICHERUNG"}"
  if eigene "$ziel" || geaenderte "$ziel"; then cp -a "$gesichert" "$ziel"; fi
done < <(find "$SICHERUNG" -type f -print0)
if [ -f "$SICHERUNG/neu.txt" ]; then
  while IFS= read -r datei; do
    if eigene "$datei"; then rm -f "$datei"; fi
  done < "$SICHERUNG/neu.txt"
fi

visudo -c > /dev/null
systemctl daemon-reload
while read -r dienst zustand; do
  case "$dienst:$zustand" in
    fernsehfranzi-*:enabled) systemctl enable "$dienst.service" ;;
  esac
done < "$SICHERUNG/dienste.txt"
echo "Systemteil zurück aus $SICHERUNG."
