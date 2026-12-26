#!/bin/bash
# FernsehFranzi 3.0 – Umstellung und Ausliefern auf den Fernseh-Pi. Aufruf nur über make.
#
#   werkzeuge/deploy_v3.sh plan              Trockenlauf (ändert nichts)
#   werkzeuge/deploy_v3.sh los               Ausliefern mit ZWEI Rückfragen am Terminal (die Eltern antworten)
#   werkzeuge/deploy_v3.sh zurueck <stand>   Systemteil und Code vom Stand vor dem Deploy zurück (ZWEI Rückfragen)
#
# Code nach ~/fernsehfranzi (V3_PATH), Daten bleiben in ~/fernsehfranzi-daten (nie übertragen, nie gelöscht). Einzige Ausnahme
# seit 9.0.13: fertig umgewandelte Band-Songs in begleitung-cache/ (vorarbeit.py), damit der Pi sie nicht selbst rechnen muss.
# Die 2.x-Installation ~/familyhub bleibt liegen (Rückweg), ihre Dienste werden abgeschaltet.
# v9: Direkt vor dem Übertragen kopiert das Gerät Code und Daten nach ~/fernsehfranzi-sicherungen/<version>-<zeit>/ (ohne
# Browser-Profil, Zwischenspeicher, Sprachmodelle, Programme, Protokolle). Ohne diese Sicherung wird nicht übertragen.
# Übertragen wird in einen Ordner daneben (<V3_PATH>-neu); erst wenn alles da ist, tauscht das Gerät den Code selbst aus.
# Reißt die Verbindung vorher ab, läuft am Fernseher unverändert die alte Version. Der Name der Sicherung ist zugleich der
# Rückweg (make v3-rollback SICHERUNG=<name>) und steht schon vor dem Austausch am Bildschirm und in .local/RUECKWEG.
# Nach einem abgebrochenen Austausch gilt beim nächsten Versuch weiter die Sicherung von davor (<V3_PATH>/.umstellung).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
: "${PI_HOST:?PI_HOST fehlt – config/pi.mk}"
V3_PATH="${V3_PATH:-~/fernsehfranzi}"
BENUTZER="${PI_HOST%%@*}"
VERSION="$(tr -d '[:space:]' < VERSION)"
case "$VERSION" in
  3.*|4.*|5.*|6.*|8.*|9.*) ;;     # 4.0, 5.0, 6.0, 8.0 und 9.0 nutzen denselben Weg (gleicher Aufbau, gleiche Daten, keine neuen Pakete)
  *) echo "❌ VERSION ist $VERSION – dieses Werkzeug liefert 3.x bis 9.x aus."; exit 2 ;;
esac
LEBT=(-o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)      # tote Verbindung nach 1 Minute erkannt
SSH=(ssh -o BatchMode=yes "${LEBT[@]}")
# Root-Schritte: über das Admin-Konto (sudo mit Passwort, seit make admin-einrichten), sonst wie bisher
# über den Kiosk-Benutzer (sudo -n, nur solange er noch volles sudo hat).
ADMIN_HOST="${ADMIN_HOST:-}"
als_root() {   # $1 = Befehl (Pfade absolut, ~ wäre beim Admin dessen Home)
  if [ -n "$ADMIN_HOST" ]; then
    echo "    (als root über $ADMIN_HOST – bitte dessen Passwort eingeben)"
    ssh -tt "${LEBT[@]}" "$ADMIN_HOST" "sudo $1"
  else
    "${SSH[@]}" "$PI_HOST" "sudo -n $1"
  fi
}
TEILE=(VERSION server web kiosk eingabe fernbedienung system install)
# 5.3: Wartungsmodus - eine Datei im Datenordner (nur diese, nichts sonst). Der Server zeigt dann einen Warnbildschirm und
# nimmt keine Taste an; make v3-pruefen löscht sie, wenn alles grün ist. Spätestens nach 45 Minuten endet er von selbst.
WARTUNG_MIN=45
WARTUNG_VORWARNUNG_S=10            # so lange läuft vorher ein Countdown in der Ecke (schnell speichern)
wartung_an() {
  if "${SSH[@]}" "$PI_HOST" "d=\$HOME/fernsehfranzi-daten; t=\$(date +%s); mkdir -p \"\$d\" && printf '{\"ab\": %s, \"bis\": %s, \"grund\": \"deploy\"}\\n' \"\$(( t + $WARTUNG_VORWARNUNG_S ))\" \"\$(( t + $WARTUNG_VORWARNUNG_S + $WARTUNG_MIN * 60 ))\" > \"\$d/wartung.json.neu\" && mv \"\$d/wartung.json.neu\" \"\$d/wartung.json\""; then
    echo "⏳ Am Fernseher läuft jetzt $WARTUNG_VORWARNUNG_S Sekunden ein Countdown (schnell speichern), dann der Wartungsmodus."
    for ((i = WARTUNG_VORWARNUNG_S; i > 0; i--)); do printf '\r   noch %2d s ' "$i"; sleep 1; done
    printf '\r'
    echo "🛠️  Wartungsmodus am Fernseher an (Warnbildschirm, keine Taste; endet mit make v3-pruefen, spätestens nach $WARTUNG_MIN min)."
  else
    echo "⚠️  Wartungsmodus ließ sich nicht einschalten – weiter ohne."
  fi
}

SICHERUNGEN='$HOME/fernsehfranzi-sicherungen'      # auf dem Gerät (erst dort aufgelöst)
SYSTEM=/var/backups/fernsehfranzi
RESERVE_KB=1000000                                 # so viel bleibt neben Sicherung und neuem Code mindestens frei
sichere_geraet() {   # $1 = Zeit. Ausgabe: Name der Sicherung oder „keine“ (erste Installation). Erst fertig, dann sichtbar.
  "${SSH[@]}" "$PI_HOST" "set -eu; umask 077; code=$V3_PATH; daten=\$HOME/fernsehfranzi-daten
    [ -f \$code/VERSION ] || { echo keine; exit 0; }
    if [ -f \$code/.umstellung ] && [ -d $SICHERUNGEN/\$(cat \$code/.umstellung)/code ]; then cat \$code/.umstellung; exit 0; fi
    ohne=(--exclude=/chromium-profil/ --exclude=/klang-cache/ --exclude=/begleitung-cache/ --exclude=/piper/ --exclude=/sprache/ --exclude=/programme/ --exclude=/logs/ --exclude=/wartung.json --exclude='.tmp-*')
    mkdir -p \$daten $SICHERUNGEN
    braucht=\$(( (\$(rsync -an --stats \$code/ /nirgends/ | sed -n 's/^Total file size: \([0-9.,]*\).*/\1/p' | tr -d ,.) + \$(rsync -an --stats \"\${ohne[@]}\" \$daten/ /nirgends/ | sed -n 's/^Total file size: \([0-9.,]*\).*/\1/p' | tr -d ,.)) / 1024 + $RESERVE_KB ))
    frei=\$(df -Pk $SICHERUNGEN | awk 'NR==2 {print \$4}')
    [ \$frei -gt \$braucht ] || { echo \"Zu wenig Platz: \$((frei / 1024)) MB frei, \$((braucht / 1024)) MB nötig.\" >&2; exit 1; }
    name=\$(tr -d '[:space:]' < \$code/VERSION)-$1; neu=$SICHERUNGEN/\$name.unfertig
    [ ! -e $SICHERUNGEN/\$name ] || { echo \"Sicherung \$name gibt es schon.\" >&2; exit 1; }
    trap 'rm -rf \"\$neu\"' EXIT
    mkdir -p \$neu/code \$neu/daten
    rsync -a \$code/ \$neu/code/
    rsync -a \"\${ohne[@]}\" \$daten/ \$neu/daten/
    ls -d $SYSTEM/v3-* > \$neu/system-vorher.txt 2>/dev/null || true
    sync; mv \$neu $SICHERUNGEN/\$name; echo \$name"
}

rsync_v3() {   # $1 = Zielordner auf dem Gerät, dann weitere Schalter
  local ziel="$1"; shift
  rsync -az --delete --relative --timeout=120 --exclude '__pycache__/' --exclude '*.pyc' -e "${SSH[*]}" "$@" \
    "${TEILE[@]}" "$PI_HOST:$ziel/"
}

tausche() {   # Das Gerät legt den vollständig übertragenen Code selbst an seinen Platz (wenige Sekunden, ohne Netz)
  "${SSH[@]}" "$PI_HOST" "set -e; code=\$(cd $V3_PATH && pwd); cd $V3_PATH-neu; [ -z '$STAND' ] || echo '$STAND' > \$code/.umstellung
    rsync -a --delete --relative --exclude '__pycache__/' --exclude '*.pyc' ${TEILE[*]} \$code/; sync; cd; rm -rf $V3_PATH-neu"
}

rueckweg() {
  if [ -n "$STAND" ]; then
    echo "   cd $REPO && make v3-rollback SICHERUNG=$STAND"
  else
    echo "   (erste Installation: kein früherer Stand)"
  fi
}

PHASE=""                           # wie weit „los“ ist - damit auch ein Abbruch klar sagt, was am Fernseher läuft
STAND=""
beim_ende() {
  local code=$?
  case "$PHASE" in
    vorher)
      echo ""; echo "❌ Abgebrochen, bevor am Programm etwas geändert wurde – am Fernseher läuft unverändert die alte Version."
      "${SSH[@]}" "$PI_HOST" 'rm -f "$HOME/fernsehfranzi-daten/wartung.json"' && echo "   Der Fernseher ist wieder frei." \
        || echo "   Keine Verbindung: Der Wartungsbildschirm endet nach $WARTUNG_MIN min von selbst oder mit: make v3-wartung-aus"
      echo "   Einfach später noch einmal: make v3-deploy" ;;
    mittendrin)
      echo ""; echo "❌ Mitten in der Umstellung abgebrochen. Das Gerät nicht benutzen, sondern zurück auf den Stand davor:"
      rueckweg
      echo "   (steht auch in .local/RUECKWEG; oder make v3-deploy noch einmal, die Sicherung von davor bleibt gültig)" ;;
  esac
  [ -z "$PHASE" ] || [ "$code" != 0 ] || code=1
  exit "$code"
}

zeige_plan() {
  echo "=== FernsehFranzi $VERSION → $PI_HOST:$V3_PATH/ ==="
  echo "    Übertragen: ${TEILE[*]}"
  rsync_v3 "$V3_PATH" --dry-run --itemize-changes | grep -v '^\.' | sed 's/^/    /' | tail -n 40 || true
  echo ""
  echo "    Vorher auf dem Gerät: Code und Daten nach ~/fernsehfranzi-sicherungen/<version>-<zeit>/"
  echo "    Danach als root: install/install.sh $BENUTZER"
  echo "      – Sicherung nach /var/backups/fernsehfranzi/v3-<zeit> (Rückweg: make v3-rollback)"
  echo "      – Daten aus ~/familyhub übernehmen (Name, Adressen, Ton, Zeichnungen)"
  echo "      – Units fernsehfranzi-server/-eingabe, sudo-Regel, Chromium-Richtlinie, labwc-Autostart,"
  echo "        ES-Tastatur, RetroArch-Netzwerkbefehle; familyhub-server/-cec werden abgeschaltet"
  echo "      – 4.1: labwc ohne Tastenkürzel (kein Terminal per Tastatur), (8.0.311: keine feste Tasten-Umlegung mehr),"
  echo "        Bluetooth-Helfer + eine Zeile mehr in der sudo-Regel, N64-Einstellungen, WLAN-Energiesparen aus"
  echo "      – 4.2: Dienst fernsehfranzi-scraper (Bilder für Retro-Spiele) + eine Zeile mehr in der sudo-Regel"
  echo "    Danach startet das Gerät von selbst EINMAL sauber neu (8.0.190); am Ende steht nur noch: make v3-pruefen"
}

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

case "${1:-}" in
  plan)
    zeige_plan
    ;;
  los)
    zeige_plan
    echo ""
    echo "╔══════════════════════════════════════════════════════════════════════╗"
    echo "║  ⚠️   UMSTELLUNG AUF FERNSEHFRANZI $VERSION – $PI_HOST"
    echo "║  Der Fernseh-Pi ist das Gerät eines Kindes – kein Testserver.        ║"
    echo "╚══════════════════════════════════════════════════════════════════════╝"
    frage "❓ BESTÄTIGUNG 1/2: Plan gelesen, lokale Version geprüft und freigegeben?"
    ZEIT="$(date +%Y%m%d-%H%M%S)"
    mkdir -p .local
    VOR="$(python3 werkzeuge/pi_check.py vor --host "$PI_HOST" --pfad "$V3_PATH")" || {
      printf '%s\n' "$VOR"; echo "❌ pi-check vor ist rot – nichts übertragen."; exit 1; }
    printf '%s\n' "$VOR"
    SICHERUNG=".local/pi-sicherung/vor-v3-$ZEIT"
    mkdir -p "$SICHERUNG"
    rsync -a --exclude '/.kiosk-profile/' -e "${SSH[*]}" "$PI_HOST:~/familyhub/" "$SICHERUNG/familyhub/" || true
    echo "Sicherung (lokal): $SICHERUNG"
    trap beim_ende EXIT
    trap 'exit 130' INT TERM HUP
    echo "🎵 Dieser Computer nimmt dem Fernseher Rechenarbeit ab (Band-Songs fürs Studio) …"
    VORARBEIT=1
    python3 werkzeuge/vorarbeit.py rechnen "$PI_HOST" || VORARBEIT=0
    frage "❓ BESTÄTIGUNG 2/2: Jetzt übertragen und auf FernsehFranzi $VERSION umstellen?"
    [ "$VORARBEIT" = 0 ] || python3 werkzeuge/vorarbeit.py bringen "$PI_HOST" || true      # Fernseher bleibt dabei benutzbar
    PHASE=vorher
    wartung_an
    echo "💾 Das Gerät sichert Code und Daten …"
    STAND="$(sichere_geraet "$ZEIT")" || { STAND=""; echo "❌ Die Sicherung auf dem Gerät ging nicht (Platz? Verbindung?)."; exit 1; }
    case "$STAND" in
      keine) STAND="" ;;
      [0-9]*) echo "Sicherung (Gerät): ~/fernsehfranzi-sicherungen/$STAND" ;;
      *) STAND=""; echo "❌ Keine brauchbare Antwort vom Gerät zur Sicherung."; exit 1 ;;
    esac
    { echo "Rückweg auf den Stand vor dem Deploy von $VERSION ($ZEIT):"; rueckweg; } | tee .local/RUECKWEG
    echo "📦 Übertragen (der Fernseher läuft solange mit der alten Version weiter) …"
    "${SSH[@]}" "$PI_HOST" "mkdir -p $V3_PATH $V3_PATH-neu"
    rsync_v3 "$V3_PATH-neu" --copy-dest="../${V3_PATH##*/}"      # nur Unterschiede; direkt davor geprüfter Stand aus dem Repository
    CODE_ABS="$("${SSH[@]}" "$PI_HOST" "cd $V3_PATH && pwd")"
    PHASE=mittendrin
    tausche
    INSTALL_OK=1
    als_root "bash $CODE_ABS/install/install.sh $BENUTZER" | tee ".local/INSTALL-$VERSION-$ZEIT.log" || INSTALL_OK=0
    sleep 8
    NACH_CODE=0
    NACH="$(python3 werkzeuge/pi_check.py nach --host "$PI_HOST" --pfad "$V3_PATH" --version "$VERSION" \
            --abgeloest familyhub-server.service --abgeloest familyhub-cec.service)" || NACH_CODE=$?
    printf '%s\n' "$NACH"
    {
      echo "# Umstellung auf $VERSION"; echo ""
      echo "- Zeit: $ZEIT · Ziel: \`$PI_HOST:$V3_PATH\` · Commit: \`$(git rev-parse --short HEAD)\`"
      echo "- Systemteil: $([ "$INSTALL_OK" = 1 ] && echo ja || echo 'NEIN – Fehler') (Log: .local/INSTALL-$VERSION-$ZEIT.log)"
      echo "## pi-check vor"; echo '```'; printf '%s\n' "$VOR"; echo '```'
      echo "## pi-check nach"; echo '```'; printf '%s\n' "$NACH"; echo '```'
    } > ".local/DEPLOY-$VERSION.md"
    if [ "$INSTALL_OK" != 1 ] || [ "$NACH_CODE" != 0 ]; then
      echo "❌ Nicht grün. Nicht herumprobieren – zurück auf den Stand vor diesem Deploy:"
      rueckweg
      echo "   Der Wartungsmodus bleibt an (endet nach $WARTUNG_MIN min von selbst oder mit: make v3-wartung-aus)."
      PHASE=""
      exit 1
    fi
    "${SSH[@]}" "$PI_HOST" "rm -f $V3_PATH/.umstellung"      # fertig: das nächste Deploy sichert wieder neu
    PHASE=""
    echo "✅ Übertragen und eingerichtet: $VERSION"
    # 8.0.190: der saubere Neustart gehört zum Deploy (vorher ein Schritt von Hand). Wartungsmodus bleibt an,
    # bis „make v3-pruefen“ grün ist. Kommt der Pi nicht wieder, steht unten der Rückweg.
    echo "🔄 Gerät wird jetzt sauber neu gestartet (kein Strom ziehen) …"
    als_root "systemctl reboot" || true          # die Verbindung bricht dabei ab - das ist gewollt
    sleep 20
    ZURUECK=0
    for _ in $(seq 1 36); do                     # bis zu 6 Minuten auf den Pi warten
      if "${SSH[@]}" "$PI_HOST" true 2>/dev/null; then ZURUECK=1; break; fi
      sleep 10
    done
    echo ""
    if [ "$ZURUECK" = 1 ]; then
      sleep 30                                   # Kiosk und Dienste fertig starten lassen
      echo "✅ Neu gestartet. Jetzt nur noch prüfen:"
    else
      echo "⚠️  Der Pi meldet sich noch nicht zurück. Ein paar Minuten warten, dann prüfen:"
    fi
    echo ""
    echo "   cd $REPO && make v3-pruefen"
    echo ""
    echo "   Falls etwas nicht stimmt:"
    rueckweg
    ;;
  zurueck)
    WAS="${2:-}"
    # Erlaubt: Name der Sicherung (8.0.317-20261224-090000) oder ein Ordner des Systemteils (…/v3-…, von früher).
    case "$WAS" in
      *[!A-Za-z0-9./-]*|*..*|"") echo "❌ Welcher Stand? make v3-rollback SICHERUNG=<name> (steht in .local/RUECKWEG)"; exit 2 ;;
      "$SYSTEM"/v3-*|[0-9]*) ;;
      *) echo "❌ Keine Sicherung: $WAS"; exit 2 ;;
    esac
    # Zum Namen gehört der erste Systemteil, der nach der Sicherung dazukam. Fehlt er, kam install.sh nicht so weit: nur Code.
    GEFUNDEN="$("${SSH[@]}" "$PI_HOST" "sich=$SICHERUNGEN
      danach() { for x in $SYSTEM/v3-*; do [ -f \"\$x/dienste.txt\" ] || continue; grep -qxF \"\$x\" \"\$1/system-vorher.txt\" || { echo \"\$x\"; return; }; done; }
      case '$WAS' in
        /*) [ -f '$WAS/dienste.txt' ] || { echo fehlt; exit 0; }
            for s in \$sich/*/; do s=\${s%/}; [ -f \"\$s/system-vorher.txt\" ] && [ \"\$(danach \"\$s\")\" = '$WAS' ] && { echo \"stand|\$s|$WAS|\$(cat \"\$s/code/VERSION\")\"; exit 0; }; done
            grep -q '^familyhub-server enabled' '$WAS/dienste.txt' && echo 'alt||$WAS|2.5' || echo ohne-code ;;
        *) s=\$sich/$WAS; [ -f \"\$s/code/VERSION\" ] && [ -f \"\$s/system-vorher.txt\" ] || { echo fehlt; ls \$sich 2>/dev/null | grep -v unfertig; exit 0; }
           echo \"stand|\$s|\$(danach \"\$s\")|\$(cat \"\$s/code/VERSION\")\" ;;
      esac")" || { echo "❌ Keine Verbindung zu $PI_HOST – nichts geändert. Später derselbe Befehl noch einmal."; exit 1; }
    IFS='|' read -r ART STAND ORDNER ZURUECK_AUF <<< "${GEFUNDEN%%$'\n'*}"
    case "$ART" in
      stand)
        echo "=== Zurück auf $ZURUECK_AUF: $PI_HOST, Code $STAND, Systemteil ${ORDNER:-unverändert} ==="
        echo "    Die Daten bleiben, wie sie jetzt sind. Der Stand von vor dem Deploy liegt in $STAND/daten." ;;
      alt) echo "=== Zurück auf 2.5: $PI_HOST, Sicherung $ORDNER ===" ;;
      ohne-code)
        echo "❌ Zu $WAS gibt es keinen gesicherten Code. Damit bliebe der Fernseher ohne passendes Programm."
        echo "   Stattdessen den alten Stand auschecken (Commit aus git log) und dort make v3-deploy starten."
        exit 2 ;;
      *) echo "❌ Diese Sicherung gibt es auf dem Gerät nicht: $WAS. Vorhanden:"; printf '%s\n' "$GEFUNDEN" | sed -n '2,$s/^/   /p'; exit 2 ;;
    esac
    frage "❓ BESTÄTIGUNG 1/2: Zurückrollen auf den Stand vor der Umstellung?"
    frage "❓ BESTÄTIGUNG 2/2: Jetzt auf dem Fernseh-Pi zurückrollen?"
    trap 'echo ""; echo "❌ Zurückrollen unterbrochen. Derselbe Befehl noch einmal macht es fertig: make v3-rollback SICHERUNG=$WAS"' EXIT
    trap 'exit 130' INT TERM HUP
    if "${SSH[@]}" "$PI_HOST" "pgrep -f '[i]nstall/install.sh' > /dev/null"; then
      echo "❌ Auf dem Gerät läuft die Einrichtung noch. Zwei Minuten warten, dann derselbe Befehl noch einmal."; exit 1
    fi
    CODE_ABS="$("${SSH[@]}" "$PI_HOST" "cd $V3_PATH && pwd")"
    if [ "$ART" = stand ]; then      # rollback.sh von hier: Der Code auf dem Gerät kann halb ausgetauscht sein
      "${SSH[@]}" "$PI_HOST" "cat > '$STAND/rollback.sh.neu' && mv '$STAND/rollback.sh.neu' '$STAND/rollback.sh'" < install/rollback.sh
      "${SSH[@]}" "$PI_HOST" "rsync -a --delete '$STAND/code/' '$CODE_ABS/' && rm -rf '$CODE_ABS-neu' && sync"
      [ -z "$ORDNER" ] || als_root "bash $STAND/rollback.sh '$ORDNER'"
      echo "✅ Code und Systemteil sind zurück. Der Neustart fehlt noch:"
      trap - EXIT
      als_root "systemctl reboot" || true
      echo "🔄 Das Gerät startet neu (falls nicht: denselben Befehl noch einmal). Läuft die Startseite wieder: make v3-wartung-aus"
    else
      als_root "bash $CODE_ABS/install/rollback.sh '$ORDNER'"
      trap - EXIT
      echo "Bitte das Gerät neu starten, danach: make pi-check-nach"
    fi
    ;;
  *)
    echo "Aufruf: werkzeuge/deploy_v3.sh plan|los|zurueck <ordner> (über make)"
    exit 2
    ;;
esac
