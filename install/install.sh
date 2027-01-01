#!/bin/bash
# FernsehFranzi - Systemteil einrichten. Läuft als root auf dem Gerät, bei jedem Deploy und bei der ersten Installation.
# Wiederholbar: Ein zweiter Lauf ändert nichts mehr.
#
#   install.sh <benutzer>     z. B. install.sh family   (Code liegt in ~<benutzer>/fernsehfranzi)
#
# Vorher wird alles gesichert, was ersetzt oder geändert wird: /var/backups/fernsehfranzi/v3-<zeit>/
# Zurück: install/rollback.sh <sicherungsordner>
#
# Schritte:
#   1  Sicherung
#   2  Dienste, Helfer, sudo-Regel, Wächter
#   3  Browser-Regeln (Chromium-Richtlinie)
#   4  Kiosk: labwc startet kiosk.py statt Desktop und Taskleiste; Startbildschirm; Ton-Puffer; WLAN ohne Energiesparen
#   5  Retro-Spiele: EmulationStation und RetroArch im Kiosk-Modus, N64 für den Pi 3
#   6  Dienste einschalten
# Alles gilt nach dem Neustart, den der Deploy selbst auslöst.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "install.sh muss als root laufen." >&2; exit 1; }
BENUTZER="${1:?Aufruf: install.sh <benutzer>}"
HOME_B="$(getent passwd "$BENUTZER" | cut -d: -f6)"
[ -n "$HOME_B" ] && [ -d "$HOME_B" ] || { echo "Benutzer $BENUTZER unbekannt." >&2; exit 2; }
CODE="$HOME_B/fernsehfranzi"
DATEN="$HOME_B/fernsehfranzi-daten"
[ -f "$CODE/VERSION" ] || { echo "$CODE/VERSION fehlt - erst den Code übertragen." >&2; exit 2; }
LABWC_SYS=/etc/xdg/labwc/autostart
LABWC_BEN="$HOME_B/.config/labwc/autostart"
ES_INPUT=/opt/retropie/configs/all/emulationstation/es_input.cfg
ES_SETTINGS=/opt/retropie/configs/all/emulationstation/es_settings.cfg
RA_CFG=/opt/retropie/configs/all/retroarch.cfg
RICHTLINIEN=/etc/chromium/policies/managed
MARKE="#FernsehFranzi3:"                          # steht so schon in den Dateien auf dem Gerät, nicht umbenennen
NM_WLAN=/etc/NetworkManager/conf.d/90-fernsehfranzi-wlan.conf
RA_KERN=/opt/retropie/configs/all/retroarch-core-options.cfg
LABWC_RC="$HOME_B/.config/labwc/rc.xml"
LABWC_MENU="$HOME_B/.config/labwc/menu.xml"
PW_CONF="$HOME_B/.config/pipewire/pipewire.conf.d/50-fernsehfranzi.conf"
PW_PULSE="$HOME_B/.config/pipewire/pipewire-pulse.conf.d/50-fernsehfranzi.conf"
WAECHTER=/etc/systemd/system.conf.d/50-fernsehfranzi.conf
JOURNAL=/etc/systemd/journald.conf.d/50-fernsehfranzi.conf
PLY_CONF=/etc/plymouth/plymouthd.conf
PLY_THEMA=/usr/share/plymouth/themes/fernsehfranzi

ohne_nullbytes() {  # Reste eines Stromausfalls (Dateiende voller \0) entfernen
  if [ -f "$1" ] && [ "$(tr -cd '\000' < "$1" | wc -c)" != 0 ]; then
    tr -d '\000' < "$1" > "$1.ff-neu" && cat "$1.ff-neu" > "$1" && rm -f "$1.ff-neu"
    echo "   Nullbytes entfernt: $1"
  fi
}

ersetze() {  # Platzhalter in Vorlagen füllen
  sed -e "s|@BENUTZER@|$BENUTZER|g" -e "s|@HOME@|$HOME_B|g" "$1"
}

echo "1/6 Sicherung ..."
SICHERUNG="/var/backups/fernsehfranzi/v3-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$SICHERUNG"
for datei in /etc/systemd/system/fernsehfranzi-server.service /etc/systemd/system/fernsehfranzi-eingabe.service \
             /etc/systemd/system/fernsehfranzi-retropie.service /etc/sudoers.d/fernsehfranzi \
             /usr/local/lib/fernsehfranzi/vt.sh /usr/local/lib/fernsehfranzi/richtlinie \
             /etc/systemd/system/fernsehfranzi-spiel.service /usr/local/lib/fernsehfranzi/spiel-start \
             /usr/local/lib/fernsehfranzi/retro-vorher \
             /usr/local/lib/fernsehfranzi/bt-helfer /etc/systemd/system/fernsehfranzi-scraper.service \
             "$LABWC_SYS" "$LABWC_BEN" "$ES_INPUT" "$ES_SETTINGS" "$RA_CFG" \
             "$RICHTLINIEN/fernsehfranzi.json" "$RICHTLINIEN/fernsehfranzi-whitelist.json" \
             "$LABWC_RC" "$LABWC_MENU" "$NM_WLAN" "$RA_KERN" "$PW_CONF" "$PW_PULSE" "$PLY_CONF" "$WAECHTER" "$JOURNAL"; do
  if [ -e "$datei" ]; then
    mkdir -p "$SICHERUNG$(dirname "$datei")"
    cp -a "$datei" "$SICHERUNG$datei"
  else
    echo "$datei" >> "$SICHERUNG/neu.txt"     # gab es vorher nicht -> rollback.sh entfernt sie wieder
  fi
done
for dienst in fernsehfranzi-server fernsehfranzi-eingabe; do
  echo "$dienst $(systemctl is-enabled "$dienst" 2>/dev/null || echo fehlt)" >> "$SICHERUNG/dienste.txt"
done
echo "   $SICHERUNG"

echo "2/6 Dienste, Helfer, sudo-Regel ..."
install -d -m 0700 -o "$BENUTZER" -g "$BENUTZER" "$DATEN"
install -d -m 0755 /usr/local/lib/fernsehfranzi
install -m 0755 -o root -g root "$CODE/system/fernsehfranzi-vt.sh" /usr/local/lib/fernsehfranzi/vt.sh
install -m 0755 -o root -g root "$CODE/system/spiel-start" /usr/local/lib/fernsehfranzi/spiel-start
install -m 0755 -o root -g root "$CODE/system/retro-vorher" /usr/local/lib/fernsehfranzi/retro-vorher
install -m 0755 -o root -g root "$CODE/system/bt-helfer" /usr/local/lib/fernsehfranzi/bt-helfer
ersetze "$CODE/system/richtlinie" > /usr/local/lib/fernsehfranzi/richtlinie
chown root:root /usr/local/lib/fernsehfranzi/richtlinie
chmod 0755 /usr/local/lib/fernsehfranzi/richtlinie
# Browser-Regeln aus der vorhandenen Wunschliste neu schreiben (neue feste Einträge wirken sofort)
if [ -f "$HOME_B/fernsehfranzi-daten/whitelist-richtlinie.json" ]; then
  /usr/local/lib/fernsehfranzi/richtlinie || echo "  Hinweis: Browser-Regeln nicht neu geschrieben (wirkt bei der nächsten Änderung)"
fi
for unit in fernsehfranzi-server fernsehfranzi-eingabe fernsehfranzi-retropie fernsehfranzi-spiel fernsehfranzi-scraper; do
  ersetze "$CODE/system/$unit.service" > "/etc/systemd/system/$unit.service"
  chmod 0644 "/etc/systemd/system/$unit.service"
done
# Neustart nach einem Stillstand (Wächter-Baustein) und ein Systemprotokoll, das ihn übersteht; wirkt nach dem Neustart
install -d -m 0755 "$(dirname "$WAECHTER")" "$(dirname "$JOURNAL")"
install -m 0644 -o root -g root "$CODE/system/systemd/50-fernsehfranzi-waechter.conf" "$WAECHTER"
install -m 0644 -o root -g root "$CODE/system/systemd/50-fernsehfranzi-journal.conf" "$JOURNAL"
REGEL="$(mktemp)"
ersetze "$CODE/system/sudoers.d/fernsehfranzi" > "$REGEL"
visudo -c -f "$REGEL" > /dev/null
install -m 0440 -o root -g root "$REGEL" /etc/sudoers.d/fernsehfranzi
rm -f "$REGEL"
visudo -c > /dev/null
systemctl daemon-reload
for unit in fernsehfranzi-server fernsehfranzi-eingabe fernsehfranzi-retropie fernsehfranzi-spiel fernsehfranzi-scraper; do
  systemd-analyze verify "/etc/systemd/system/$unit.service" || echo "   Warnung: verify meldet etwas für $unit" >&2
done

echo "3/6 Browser-Regeln ..."
install -d -m 0755 "$RICHTLINIEN"
install -m 0644 -o root -g root "$CODE/system/chromium/fernsehfranzi.json" "$RICHTLINIEN/fernsehfranzi.json"

echo "4/6 Kiosk, Ton und WLAN ..."
if [ -f "$LABWC_SYS" ]; then
  # Desktop und Taskleiste nicht mehr automatisch (der Elternbereich startet sie für den Linux-Desktop)
  sed -i -E "/^$MARKE/! s~^(/usr/bin/lwrespawn /usr/bin/(pcmanfm --desktop|wf-panel-pi).*)$~$MARKE \1~" "$LABWC_SYS"
fi
install -d -m 0755 -o "$BENUTZER" -g "$BENUTZER" "$(dirname "$LABWC_BEN")"
touch "$LABWC_BEN"
ohne_nullbytes "$LABWC_BEN"
[ -z "$(tail -c 1 "$LABWC_BEN")" ] || echo >> "$LABWC_BEN"   # letzte Zeile abschließen
# kiosk.py einmalig eintragen
if ! grep -q "fernsehfranzi/kiosk/kiosk.py" "$LABWC_BEN"; then
  printf '\n# FernsehFranzi - Kiosk\nFERNSEHFRANZI_DATEN=%s /usr/bin/python3 %s/kiosk/kiosk.py &\n' "$DATEN" "$CODE" >> "$LABWC_BEN"
fi
# Startbildschirm als allererstes (kiosk/startbild.py, endet von selbst, sobald Chromium da ist)
if ! grep -q "kiosk/startbild.py" "$LABWC_BEN"; then
  sed -i "1i # FernsehFranzi - Startbildschirm\\n/usr/bin/python3 $CODE/kiosk/startbild.py \&" "$LABWC_BEN"
fi
chown "$BENUTZER:$BENUTZER" "$LABWC_BEN"
# keine Tastenkürzel der Arbeitsfläche (sonst Terminal mit Strg+Alt+T / Super+Enter), leere Menüs
install -m 0644 -o "$BENUTZER" -g "$BENUTZER" "$CODE/system/labwc/rc.xml" "$LABWC_RC"
install -m 0644 -o "$BENUTZER" -g "$BENUTZER" "$CODE/system/labwc/menu.xml" "$LABWC_MENU"
# PipeWire mit größeren Mindest-Puffern (Ton stotterte über Bluetooth und bei Karaoke); wirkt nach dem Neustart
install -d -m 0755 -o "$BENUTZER" -g "$BENUTZER" "$HOME_B/.config/pipewire" "$(dirname "$PW_CONF")" "$(dirname "$PW_PULSE")"
install -m 0644 -o "$BENUTZER" -g "$BENUTZER" "$CODE/system/pipewire/50-fernsehfranzi.conf" "$PW_CONF"
install -m 0644 -o "$BENUTZER" -g "$BENUTZER" "$CODE/system/pipewire/50-fernsehfranzi-pulse.conf" "$PW_PULSE"
# WLAN-Energiesparen aus (wirkt nach dem Neustart; NetworkManager wird hier NICHT neu gestartet - SSH bliebe sonst hängen)
if [ -d /etc/NetworkManager/conf.d ]; then
  install -m 0644 -o root -g root "$CODE/system/networkmanager/90-fernsehfranzi-wlan.conf" "$NM_WLAN"
fi

# Startbildschirm beim Hochfahren (Plymouth). Er liegt im Startabbild (initramfs) des laufenden Kernels. Neu gebaut wird es nur,
# wenn sich die Bilder geändert haben. Danach muss das neue Abbild lesbar sein, das Bild enthalten und Byte für Byte auch bei
# der Firmware liegen - sonst kommt das alte sofort zurück. Ein Fehler hier hält den Deploy nie auf.
startbild_einrichten() {
  local kern abbild firmware="" x neu sich
  kern="$(uname -r)"; abbild="/boot/initrd.img-$kern"
  if [ ! -x /usr/sbin/plymouthd ] || ! command -v update-initramfs > /dev/null || [ ! -f "$PLY_CONF" ] || [ ! -f "$abbild" ]; then
    echo "   Startbildschirm: Plymouth oder Startabbild fehlt - übersprungen."; return 0
  fi
  neu="$(mktemp -d)"
  cp "$CODE"/system/plymouth/* "$CODE"/web/bilder/startbild/*.png "$neu/"
  if diff -rq "$neu" "$PLY_THEMA" > /dev/null 2>&1 && grep -qx "Theme=fernsehfranzi" "$PLY_CONF"; then rm -rf "$neu"; return 0; fi
  for x in /boot/firmware/initramfs*; do
    if cmp -s "$abbild" "$x"; then firmware="$x"; break; fi
  done
  if [ -z "$firmware" ]; then echo "   Startbildschirm: Startabbild bei der Firmware nicht gefunden - übersprungen."; rm -rf "$neu"; return 0; fi
  if [ "$(df -Pk "$(dirname "$firmware")" | awk 'NR==2 {print $4}')" -lt 60000 ] || [ "$(df -Pk /boot | awk 'NR==2 {print $4}')" -lt 60000 ]; then
    echo "   Startbildschirm: zu wenig Platz auf der Startpartition - übersprungen."; rm -rf "$neu"; return 0
  fi
  echo "   Startbildschirm wird eingebaut (dauert am Pi 3 ein bis zwei Minuten, bitte warten) ..."
  sich="$SICHERUNG/startabbild"; mkdir -p "$sich"
  cp -p "$abbild" "$sich/initrd" && cp -p "$PLY_CONF" "$sich/plymouthd.conf" && cmp -s "$abbild" "$sich/initrd" || { echo "   Startbildschirm: Sicherung ging nicht - übersprungen."; rm -rf "$neu"; return 0; }
  rm -rf "$PLY_THEMA"; install -d -m 0755 "$PLY_THEMA"; install -m 0644 "$neu"/* "$PLY_THEMA/"; rm -rf "$neu"
  if grep -q '^Theme=' "$PLY_CONF"; then sed -i 's/^Theme=.*/Theme=fernsehfranzi/' "$PLY_CONF"; else printf '[Daemon]\nTheme=fernsehfranzi\n' >> "$PLY_CONF"; fi
  if update-initramfs -u -k "$kern" > "$sich/protokoll.txt" 2>&1 && lsinitramfs "$abbild" > "$sich/inhalt.txt" 2>&1 \
     && grep -q "themes/fernsehfranzi/hintergrund.png" "$sich/inhalt.txt" && grep -q "plymouth/script.so" "$sich/inhalt.txt" \
     && sync && cmp -s "$abbild" "$firmware"; then
    echo "   Startbildschirm ist eingebaut."
  else
    cp -p "$sich/plymouthd.conf" "$PLY_CONF" || true; cp -p "$sich/initrd" "$abbild" || true; cp "$sich/initrd" "$firmware" || true; sync
    if cmp -s "$sich/initrd" "$firmware"; then echo "   Startbildschirm ging nicht (siehe $sich/protokoll.txt) - alles zurück wie vorher." >&2
    else echo "   ACHTUNG: Startabbild nicht wiederhergestellt. Vor dem Neustart: cp $sich/initrd $firmware" >&2; return 1; fi
  fi
}
startbild_einrichten

echo "5/6 Retro-Spiele ..."
[ -f "$ES_SETTINGS" ] || [ -f "$RA_CFG" ] || echo "   RetroPie ist nicht installiert - übersprungen."
if [ -f "$ES_INPUT" ]; then
  runuser -u "$BENUTZER" -- python3 "$CODE/install/es_tastatur.py" "$ES_INPUT" | sed 's/^/   /'
fi
if [ -f "$RA_CFG" ]; then
  ohne_nullbytes "$RA_CFG"
  [ -z "$(tail -c 1 "$RA_CFG")" ] || echo >> "$RA_CFG"
  # Netzwerkbefehle für Zeitwarnung im Spiel (SHOW_MSG), Spielstand sichern und Beenden
  if grep -q '^network_cmd_enable' "$RA_CFG"; then
    sed -i 's/^network_cmd_enable.*/network_cmd_enable = "true"/' "$RA_CFG"
  else
    echo 'network_cmd_enable = "true"' >> "$RA_CFG"
  fi
  # Kiosk-Modus: im Spielmenü nur Weiterspielen/Speichern/Laden/Beenden - keine Einstellungen verstellbar
  if grep -q '^kiosk_mode_enable' "$RA_CFG"; then
    sed -i 's/^kiosk_mode_enable.*/kiosk_mode_enable = "true"/' "$RA_CFG"
  else
    echo 'kiosk_mode_enable = "true"' >> "$RA_CFG"
  fi
fi
if [ -f "$ES_SETTINGS" ]; then
  ohne_nullbytes "$ES_SETTINGS"
  # EmulationStation-Kiosk: kein Neustart/Herunterfahren/Einstellungen im Menü (Zurück: EXIT, Xbox-Taste)
  if grep -q 'name="UIMode"' "$ES_SETTINGS"; then
    sed -i 's|<string name="UIMode" value="[^"]*" />|<string name="UIMode" value="Kiosk" />|' "$ES_SETTINGS"
  else
    sed -i 's|</config>|<string name="UIMode" value="Kiosk" />\n</config>|' "$ES_SETTINGS"
  fi
  # Entsperr-Code: nicht der bekannte Konami-Code, sondern zufällig (u d l r a b), einmal gesetzt
  if grep -q 'name="UIMode_passkey" value="uuddlrlrba"' "$ES_SETTINGS" || ! grep -q 'name="UIMode_passkey"' "$ES_SETTINGS"; then
    # nicht "tr < /dev/urandom | head": unter pipefail bricht das ab (SIGPIPE) - am 21.11. so passiert
    CODE_ES="$(python3 -c "import secrets; print(''.join(secrets.choice('udlrab') for _ in range(10)))")"
    if grep -q 'name="UIMode_passkey"' "$ES_SETTINGS"; then
      sed -i "s|<string name=\"UIMode_passkey\" value=\"[^\"]*\" />|<string name=\"UIMode_passkey\" value=\"$CODE_ES\" />|" "$ES_SETTINGS"
    else
      sed -i "s|</config>|<string name=\"UIMode_passkey\" value=\"$CODE_ES\" />\n</config>|" "$ES_SETTINGS"
    fi
    echo "   EmulationStation-Entsperrcode (Steuerkreuz u/d/l/r + A/B, gut aufheben): $CODE_ES"
  fi
  chown "$BENUTZER:$BENUTZER" "$ES_SETTINGS"
fi

# N64 für den Pi 3 (nur wenn gerade kein Spiel läuft - RetroArch schreibt die Datei beim Beenden zurück)
if [ -f "$RA_KERN" ]; then
  if pgrep -x retroarch > /dev/null; then
    echo "   Warnung: Ein Retro-Spiel läuft - N64-Einstellungen diesmal übersprungen (beim nächsten Deploy)." >&2
  else
    ohne_nullbytes "$RA_KERN"
    [ -z "$(tail -c 1 "$RA_KERN")" ] || echo >> "$RA_KERN"
    grep -E '^mupen64plus-next-' "$CODE/system/retroarch/n64-pi3.cfg" | while IFS= read -r zeile; do
      schluessel="${zeile%% =*}"
      if grep -q "^$schluessel " "$RA_KERN"; then
        sed -i "s|^$schluessel .*|$zeile|" "$RA_KERN"
      else
        echo "$zeile" >> "$RA_KERN"
      fi
    done
    chown "$BENUTZER:$BENUTZER" "$RA_KERN"
  fi
fi

echo "6/6 Dienste einschalten ..."
systemctl enable --now fernsehfranzi-server.service fernsehfranzi-eingabe.service
sync   # alles sicher auf die SD-Karte (Strom aus direkt danach verlor am 21.11. Daten)
echo ""
echo "Fertig. Sicherung: $SICHERUNG"
echo "Die neue Version läuft nach dem Neustart."
