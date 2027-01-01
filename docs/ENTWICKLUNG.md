# FernsehFranzi – Entwickler-Dokumentation

Stand: Version 10.0.0 (Januar 2027). Diese Datei beschreibt, wie FernsehFranzi aufgebaut ist, nach welchen Grundsätzen
es gebaut wurde und wie man es weiterentwickelt, testet und ausliefert. Die Bedienung für Eltern und Kinder steht in den
Anleitungen (`docs/anleitung/`, als PDF in `web/`), die Änderungen je Version im [CHANGELOG](../CHANGELOG.md).

## Inhalt

1. [Was FernsehFranzi ist](#1--was-fernsehfranzi-ist)
2. [Grundsätze](#2--grundsätze)
3. [Gerät und Voraussetzungen](#3--gerät-und-voraussetzungen)
4. [Architektur](#4--architektur)
5. [Wer besitzt was](#5--wer-besitzt-was)
6. [Ordner im Repository](#6--ordner-im-repository)
7. [Server im Detail](#7--server-im-detail)
8. [Weboberfläche](#8--weboberfläche)
9. [Kiosk, Eingabe und RetroPie](#9--kiosk-eingabe-und-retropie)
10. [Datenablage](#10--datenablage)
11. [Sicherheit und Kinderschutz](#11--sicherheit-und-kinderschutz)
12. [Entwicklungsumgebung, Prüfungen und Tests](#12--entwicklungsumgebung-prüfungen-und-tests)
13. [Ausliefern auf das Gerät](#13--ausliefern-auf-das-gerät)
14. [Konventionen](#14--konventionen)
15. [Lehren aus der Entwicklung](#15--lehren-aus-der-entwicklung)
16. [Bekannte Grenzen und Ideen](#16--bekannte-grenzen-und-ideen)

---

## 1 · Was FernsehFranzi ist

Ein Raspberry Pi 3B+ am Fernseher wird zu einem **Smart-TV für Kinder und Jugendliche**: eine schnelle Startseite mit Kacheln für Video
(Plex, YouTube-Auswahl der Eltern, eigene Video-Ordner), Bücher (Kavita), Hörbücher, Retro-Spiele (RetroPie), Lern-Apps
und ein eigenes Spielzimmer mit kleinen Spielen. Dazu kommen ein **Zeitkonto** mit Regeln der Eltern, ein
**Elternbereich** am Fernseher (PIN) und eine **Eltern-Seite** fürs Handy im Heimnetz.

Bedient wird alles mit der **TV-Fernbedienung** (HDMI-CEC), einem **Controller** oder einer **Tastatur**.

Abgrenzung: FernsehFranzi ist der **Familien-Fernseher** und ersetzt kein Haushalts-System. Einkaufslisten,
Smart-Home-Zentrale und Server-Verwaltung gehören nicht hinein.

## 2 · Grundsätze

Diese Grundsätze gelten für jede Änderung. Im Code wird auf sie als „Grundsatz N“ verwiesen.

**Produkt**

1. **Familien-Fernseher:** starten, ansehen, lernen, spielen, den Tag im Blick. Kein Ersatz für ein Haushalts-System.
2. **Flüssig auf dem Pi 3, macht Spaß, kein Schnickschnack.** Eine neue Funktion muss etwas starten, spielen,
   schützen oder Zeit sparen. Leistung wird am Gerät gemessen, nicht geschätzt.
3. **Fernbedienung, Controller und Tastatur funktionieren überall.** Eine Funktion, die nur mit einem der drei geht, ist
   nicht fertig. Die Pfeiltasten sind immer Navigation.
4. **Kindgerecht:** deutsche, freundliche Texte, nie ein schwarzer Bildschirm ohne Erklärung.
5. **Eigene Spiele sind eigene Entwürfe** in bekannten Genres, keine Nachbauten bestimmter Spiele.

**Kinderschutz**

6. **Sicher von Grund auf.** Neue Schalter starten im strengsten Zustand. Aus dem Kiosk (Desktop, Terminal,
   Einstellungen) geht es nur mit Eltern-PIN.
7. **Die Eltern konfigurieren alles** (Zeit, Apps, Freigaben). Das Kind kann nichts davon ändern.
8. **Apps können „zählt nie“ sein** (z. B. Plex): Sie verbrauchen keine Zeit vom Zeitkonto.
9. Die PIN wird nur als **gesalzener Hash** gespeichert, nie im Code und nie im Klartext.
10. Die **Eltern-Seite ist nur fürs Heimnetz.** Die Kiosk-API horcht nur auf `127.0.0.1`.

**Technik**

11. **RetroPie läuft nur auf der Konsole** (eigenes VT, echtes Terminal). Kein X11/Wayland-Zwang, keine
    Display-Variablen, kein `SDL_VIDEODRIVER`.
12. **Ein Besitzer pro Aufgabe** (siehe [Abschnitt 5](#5--wer-besitzt-was)). Niemand außer dem Besitzer startet oder
    beendet dessen Prozess.
13. **Leicht für den Pi 3:** Python nur mit Standardbibliothek, JavaScript ohne Framework und ohne Build-Schritt, keine
    Node-Laufzeit auf dem Pi. Zusätzliche Pakete auf dem Gerät nur, wenn es nicht anders geht.
14. **Code und Daten getrennt:** Daten liegen außerhalb des Code-Ordners und überleben jedes Update. Migrationen sind
    idempotent und protokolliert.
15. **Fehler werden nie still verschluckt:** Ein gescheiterter Systemaufruf (sudo, systemctl, wpctl …) wird geprüft,
    geloggt und dem Nutzer verständlich gezeigt.

**Ausliefern und Repository**

16. **Das Gerät ist ein Live-System.** Lesen ist jederzeit erlaubt, Schreiben nur über die Werkzeuge im Repository
    (`make v3-deploy` usw.), die vorher sichern und zweimal nachfragen.
17. **Erst vollständig lokal prüfen, dann ausliefern.** Das Gerät ist kein Testserver. Bei Rot: zurückrollen, Zustand
    sichern, Ursache suchen.
18. **Namen, Pfade, URLs, Ports und Konten werden nie geraten.** Sie werden am Gerät nachgesehen.
19. **Keine privaten Daten in versionierten Dateien:** keine Adressen, Hostnamen, Namen von Familienmitgliedern, PINs
    oder Schlüssel. Sie gehören in `config/` oder `.local/` (beide nicht versioniert). `make check` sucht danach.
20. **Eine Versionsquelle:** die Datei `VERSION`. Was eine Version anzeigt oder meldet, liest sie von dort.

## 3 · Gerät und Voraussetzungen

Entwickelt und betrieben auf:

| Teil | Stand |
|---|---|
| Rechner | Raspberry Pi 3B+ (1 GB RAM), Kühlkörper; bei 60 °C drosselt der Pi auf 1,2 GHz |
| System | Raspberry Pi OS (Bookworm), labwc (Wayland), lightdm-Autologin des Kiosk-Benutzers |
| Browser | Chromium aus Raspberry Pi OS, gesteuert über die DevTools-Pipe |
| Retro | RetroPie (EmulationStation, RetroArch, lr-vice für C64, Amiberry für Amiga) |
| Eingabe | TV-Fernbedienung über HDMI-CEC (`cec-client`), Xbox-360-Controller (Kabel), Bluetooth-Tastatur mit Touchpad |
| Ton | HDMI (Vorgabe) oder Klinke; ein USB-Mikrofon für die Bass-Ecke ist nie Ausgang |
| Netz | WLAN oder LAN |

Optional im Heimnetz: Plex, Kavita, FileBrowser (für Hörbücher, Video-Ordner und Wecktöne), ein Telegram-Bot.

**Konten auf dem Gerät:** Der **Kiosk-Benutzer** (Autologin, Chromium, Server) hat nur eine enge sudo-Regel
(`system/sudoers.d/fernsehfranzi`). Ein eigenes **Admin-Konto** mit Passwort übernimmt Deploys und Installationen
(`make admin-einrichten`, siehe [Abschnitt 13](#13--ausliefern-auf-das-gerät)).

> **Hinweis:** Die Werkzeuge sind für genau diesen Aufbau geschrieben. Die Installation auf einem frisch
> aufgesetzten Gerät beschreibt [INSTALLATION.md](INSTALLATION.md).

## 4 · Architektur

```
 Fernbedienung (CEC) ─┐
 Controller ──────────┼──► eingabe.py (root)  ── virtuelle Tastatur (uinput) ──► Chromium / EmulationStation / Apps
 Tastatur ────────────┘        │  meldet Tasten und „Zur Startseite“
                               ▼
 server (python3 -m fernsehfranzi, Kiosk-Benutzer) – das Gehirn
   127.0.0.1:8765  Startseite, Kiosk-API, Elternbereich am TV
   LAN-Port 8766   nur Eltern-Seite (einschaltbar im Elternbereich)
   LAN-Port 8767   nur Mitspiel-Seite der Handy-Spiele, solange ein Spielraum offen ist (4.3)
   Zeitkonto · PIN · App-Katalog · Whitelist · Familie · Telegram · Statistik
        │ Aufträge (lange Abfrage)            │ systemctl über die enge sudo-Regel
        ▼                                     ▼
 kiosk.py (labwc-Sitzung)               fernsehfranzi-retropie.service (tty8)
   Chromium im Kiosk-Modus                EmulationStation → runcommand → RetroArch (KMS)
   über --remote-debugging-pipe          fernsehfranzi-spiel.service (tty8)
   Desktop-Apps, Bildschirmfoto            ein Spiel direkt aus „Zuletzt gespielt“
                                         fernsehfranzi-scraper.service (oneshot)
                                           Spielbilder für EmulationStation
```

Ablauf beim Start einer Kachel: Die Startseite schickt `POST /api/start` (mit Token). Der Server prüft Freigabe und
Zeitkonto und entscheidet: Eine Web-App wird als Auftrag an `kiosk.py` gegeben (Chromium öffnet die Adresse), RetroPie
wird über `systemctl start --no-block fernsehfranzi-retropie.service` gestartet. Während eines Retro-Spiels ist Chromium
ganz beendet (spart 400–600 MiB RAM). Danach startet `kiosk.py` die Startseite neu mit `#zurueck`.

„Zur Startseite“ geht von überall mit EXIT auf der Fernbedienung; auf Franzis eigenen Seiten auch mit der Xbox-Taste
oder Home auf der Tastatur. `eingabe.py` meldet das dem Server, der beendet RetroPie bzw. lässt `kiosk.py` zurück zur
Startseite wechseln.

**Oberflächen der Startseite (v9):** Alle Werte (Farben, Rundung, Schrift, Fokus) stehen je Oberfläche als Variablen in
`css/bausteine.css`, der Aufbau in `css/startseite.css`; `start.css` und `tv-final.css` gelten nur noch für die App-Seiten.
Maß: 1rem = 10 px bei 1920 px Breite (`html{font-size}` in bausteine.css, nur am Fernseher), kleinste Schrift 2.4rem.
`body[data-ansicht]` = konsole, studio, kino, buehne, eigen, klar, franzis-welt: aus `status.profil.oberflaeche` (Profile),
sonst `design.ansicht`. `startseite.js` baut Reihen und führt den Fokus (Kopf, Spalte, Reihen), `bausteine.js` liefert
Kacheln, Zeilen, Knöpfe und `seitenFokus` für eigene Seiten, `welt.js` Franzis Welt und Wohnung, `wer-schaut.js` die
Profilwahl. Neue Seite: `.b-wurzel`, anwählbare Teile mit `waehlbar()`, Fokus nur über `.gewaehlt` (Ring per `::after`).
„Klar“ ist hell oder dunkel (`body[data-licht]`, `lichtStellen`, Wahl in `startseite.eigen.licht`).

**Bereiche (v9):** `BEREICHE`/`bereichVon` in gemeinsam.js. Nur `speicherbar`e Namen kennt der Server (`katalog.BEREICHE`), alte
Namen (start, zimmer, netzwerk) gelten als „automatisch“. Retro steht als Kachel im Bereich Spiele.

**Franzi und Meldungen (v9):** `status.profil.franzi` = begleiterin (Sprechblase), hintergrund (schlichte Karte), aus (nur
Eltern-Nachrichten und -Antworten, Fragen, Erinnerungen, Termine; der Rest zählt im Eingang). Das filtert der Server
(`eingang.darstellung`), start.js zeigt alles aus `status.meldungen`. „Später“/STOP lässt eine Meldung neu.

**Seitenspalte und eigene Ansicht (8.0.317, v9 bedienbar):** `designZeigen` (gestalten.js) setzt am body `data-ansicht`,
`data-spalte` (links/rechts) und nur für „eigen“ `data-groesse/-form/-szene/-infos` und `--eigen`. studio.js füllt die
Spalte, lädt nur gewünschte Karten (`data-infos`, fehlt = alle) und lässt weg, was nicht ganz passt (`einpassen`).
Einstellung `startseite.eigen`, erlaubte Werte `design.EIGEN` und `design.INFOS`; Bau-Seite `ansicht-bauen.js`.

**Bis 9.0.5, seit 9.0.6 ohne Wirkung (Bonuszeit gibt es nur noch von den Eltern) – Belohnung selbst wählen (8.0.315):** `hub.verdienen_topf()` – Einstellung `bonus_wahl` (Kind, `zeitkonto.KIND_TOEPFE`),
wenn die Zeitregel `verdienen_kind` an ist (ab Werk), sonst `verdienen_topf` der Eltern; `bonus_minuten` nimmt das.
`GET/POST /api/bonus-wahl`, Gestalten Zeile 4. `_verfall_takt`: sonntags um `VERFALL_WARNEN` (14, 17 Uhr) einmal eine
Nachricht, wenn `konto._uebrig` noch Zusatzzeit zeigt (verfällt beim Wochenwechsel, `_gleiche_woche`).

**Bass im Mittelpunkt (8.0.314):** `bass-audio.js` meldet Anschläge gesammelt als Eingabe `BASS` an `/api/eingabe`
(höchstens alle 5 s). `familie.tasten` zählt sie für „aktiv genug“ (Lernbonus) und merkt `bass_zuletzt`; ein laufender
Lern-Check gilt damit als bestanden, und während Bass (letzte 60 s) startet keiner (`_check_bestanden(still=True)`).
Tagesaufgabe `bass` (motivation.py, `BASS_MIN` = 5 Minuten aus dem Übungs-Tagebuch `bass_tage`, Kontext `bass_min` nur
bei eingeschalteter Kachel, `hub.bass_an()`), Erinnerung 15 Uhr. Franzi: `lage["ueben"]` (franzi_welt) → `BASS_LOCKEN`,
`BASS_SERIE`, `BASS_LOB`, `LERNEN_LOCKEN`, `LERNEN_LOB` in sprueche.py. Spaß-Fassungen der Bühne: `spassFrei` immer wahr.
Karaoke: `kopfhoererDa` – nur mit Ton `klinke`/`kopfhoerer`, sonst wartet die Bitte und startet von selbst.

**Kopfhörer vor dem Mikro (8.0.313):** `web/js/spiele/kopfhoerer.js` – `kopfhoererFragen(api)` (nicht, wenn vor
weniger als 30 min bestätigt oder Status `kopfhoerer`/`ton = kopfhoerer`), `kopfhoererBitte()`. Karaoke fragt vor
Liedern mit Musik (`singenMitFrage`), die Bass-Bühne in `rhythmusUeben`, wenn `m.aufnahme` (Band aus dem Fernseher).
Browser-Tests, die das nicht prüfen, setzen `hub.kopfhoerer = ["test"]`.

**Meine Fernbedienung (8.0.312):** `fernbedienung.py` hält die eigene Belegung (`einstellungen.fernbedienung =
{"tasten": {funktion: cec_code}}`, nur Abweichungen). `zuweisen` tauscht mit der Funktion auf der Zieltaste, `tabelle`
liefert für eingabe.py {gedrückter Code: gemeinte Vorgabe-Taste | None} (None = Taste, deren Funktion weggewandert
ist), der Status trägt sie als `fb_tabelle`. Lernmodus: `POST /api/fernbedienung/lernen` → Status `fb_lernen` →
eingabe.py meldet die nächste Taste (außer Pfeilen, OK, EXIT = `FB_FEST`) an `POST /api/fernbedienung/gelernt`,
statt sie auszuführen; die Seite (`web/js/spiele/fernbedienung.js`, aus Gestalten) fragt alle 400 ms nach.

**Grundsatz Eingabe (8.0.311):** FernsehFranzi kümmert sich nur um die Fernbedienung – fast überall, außer in den
Mikrofonspielen. Controller und Tastatur bedienen Franzis eigene Seiten (Startseite, Spiele der Startseite, Webseiten
im Kiosk). In RetroPie (Spieleliste und Spiele) und in fremden Programmen (Status `app_extern`) wertet `eingabe.py` sie
gar nicht aus: keine umgelegten Tasten, keine Controller-Maus, keine Xbox-/Home-Taste, keine Lautstärke-Tasten. Dort
gilt, was das Programm selbst vorgibt; FernsehFranzi schreibt keine eigenen Tastenbelegungen in Emulatoren.

## 5 · Wer besitzt was

| Aufgabe | Besitzer |
|---|---|
| Chromium starten, steuern, beenden (Seite wechseln, Hinweis einblenden, Adresse fürs Zeitkonto, Bildschirmfoto) | `kiosk/kiosk.py` über die DevTools-**Pipe** (kein offener Port, keine Erweiterung) |
| Desktop-Apps starten und beenden | `kiosk.py`, im Auftrag des Servers |
| RetroPie, Spiel direkt starten, Scraper | systemd-Units, gestartet nur vom Server |
| Zeit, PIN, Katalog, Whitelist, Einstellungen, Familie, Telegram | Server (`server/fernsehfranzi/`) |
| Fernbedienung und Controller | `eingabe/eingabe.py` (genau ein `cec-client`) |
| Chromium-Whitelist als Richtlinie | `system/richtlinie` (root, über sudo, ohne Argumente) |
| Bluetooth | `system/bt-helfer` (root, über sudo, geprüfte MAC-Adresse) |
| Oberfläche, Spielzimmer | `web/` (ES-Module, ohne Build-Schritt) |

## 6 · Ordner im Repository

| Ordner | Inhalt |
|---|---|
| `server/fernsehfranzi/` | Server: Logik (`kern.py`), HTTP (`web.py`), Systemaufrufe (`system.py`) und Bausteine |
| `web/` | Startseite (`index.html`), Elternbereich am TV, Eltern-Seite fürs Handy, Spiele, Schrift, Anleitungen als PDF |
| `kiosk/` | `kiosk.py`: Chromium und Desktop-Apps |
| `eingabe/` | `eingabe.py`: CEC, Controller, Tastatur-Sondertasten → virtuelle Tastatur |
| `fernbedienung/` | Chromium-Erweiterung: Pfeiltasten in Plex, immer 100 % Zoom. 8.0.254: **kein Eingriff in YouTube** – das frühere `youtube.js` (H.264 erzwingen) ließ YouTube nach ~60 s abbrechen (Fehler 5) |
| `system/` | systemd-Units, sudo-Regel, Chromium-Richtlinie, labwc-Kiosk-Konfiguration, NetworkManager, RetroArch, Helfer |
| `install/` | `install.sh` und `rollback.sh` (laufen als root auf dem Gerät), ES-Tastatur, Sprachsteuerung |
| `werkzeuge/` | Deploy, Gerätprüfung, RetroPie-Erweiterung, Admin-Konto, PDF- und Emoji-Erzeugung, paralleler Testlauf, Spielgrafik (`spielgrafik.py`: Motive, Szenen, Einzelbilder und die Farbschrift „FF Spiel“ aus den Textdateien in `werkzeuge/spielgrafik/`; `spielbilder_vorgaben.py`: Vorgaben der Bild-Plätze) (laufen am PC) |
| `config/beispiel/` | Vorlagen für die nicht versionierte Konfiguration (`config/pi.mk`, `config/einstellungen.js`) |
| `tests/` | Unittests, Oberflächentests (Playwright), Prüfung auf private Daten |
| `docs/` | Diese Dokumentation, Anleitungen als HTML (Quellen der PDFs) |
| `familyhub/` | Version 2.x zum Nachlesen; wird nicht mehr weiterentwickelt und nicht mehr ausgeliefert |

Nicht versioniert (`.gitignore`): `config/*` außer den Vorlagen, `.local/` (Gerätedaten, Protokolle, private Notizen),
`.venv/`, Laufzeitdaten.

## 7 · Server im Detail

Start: `python3 -m fernsehfranzi` (Arbeitsordner `server/`). `__main__.py` lädt die Daten, baut den `Hub`, startet den
Kiosk-Server auf `127.0.0.1:8765`, bei Bedarf den LAN-Server für die Eltern-Seite und einen Takt (`tick` alle 5 s).

| Modul | Aufgabe |
|---|---|
| `kern.py` | `Hub`: hält Einstellungen, Katalog, Zeitkonto, PIN und Eltern-Sitzungen, entscheidet über Starts, verteilt Aufträge an `kiosk.py`, Bildschirmfoto, Sicherung, Bluetooth, Scraper-Start. Kennt kein HTTP und ruft das Gerät nur über `system` auf. |
| `web.py` | HTTP-Schicht: Routen für Kiosk und Eltern-Seite, Token- und Herkunftsprüfung, Sicherheits-Header (CSP), Durchreichen von Hörbüchern und Wecktönen |
| `system.py` | Alle Systemaufrufe: RetroPie, Ton (`wpctl`), Lautstärke, RetroArch-Netzwerkbefehle, Neustart, Bluetooth, Scraper. In Tests eine Attrappe. |
| `daten.py` | Datenordner, atomares Schreiben, Schema-Version und Migration |
| `profile.py` (v9) | Personen-Profile: Verzeichnis `profile.json`, Umstieg von 8.x, wo welche Datei und Einstellung liegt (`Ablage`), Wechsel, Leerlauf, Rückweg (`python3 -m fernsehfranzi.profile status\|wiederherstellen <datenordner>`) |
| `rechte.py` (v9) | Was eine Schutzstufe darf: reine Funktionen `pruefe`, `pruefe_app`, `darf_wechseln`, Tabelle `ROUTEN` (Route → Aktion). Was dort fehlt, ist verboten |
| `diamanten.py` (v9) | Diamanten-Konto einer Person: Buchungen, reservieren/abbuchen/freigeben, erstatten, Spiegel für 8.x. Kennt weder Franzi noch Mein Tag |
| `eingang.py` (v9) | Nachrichten-Eingang: `Eingang` (Datei einer Person), `Postfaecher` (zustellen, zeigen oder nicht, lesen, antworten), Regel `darstellung` |
| `briefkasten.py` (v9) | Postfach je Person: Unterhaltungen aus E-Mail, Telegram, Familie und Umfragen, Entwürfe, Vereinbarung und Einsicht der Eltern |
| `sichten.py` (v9) | Ruhende Profile: Mein Tag und Erinnerungen laufen weiter, Antworten der Eltern treffen, wer gefragt hat |
| `katalog.py` | App-Katalog `apps.json`: Prüfung mit verständlichen Fehlern, Vorgabe-Kacheln ohne Adressen |
| `programme.py` | 8.0.245: freie Programme (Tux Paint, GCompris, Sonic Pi, LMMS …): feste Liste, Kacheln ab Werk aus (`start = programm:<id>`), Installations-Prüfung, apt-Befehl für die Eltern |
| `zeitkonto.py` | Tages-Timer (Bildschirmzeit), 4.6: Gaming-Zeit als Teil davon (`zeit: "gaming"`, `gaming_min`) und „nur eigenes Limit“ (`zeit: "frei"` + `limit_min`), App-Limits, Sperrzeiten, Warnungen, Kulanz, Bonus, Leerlauf, Lernzeit verdient Spielzeit; v8: „Erst-dann“ sitzt davor in `Hub._start_app` (`erst_dann()`, `_erst_dann_offen()`: Gaming erst nach Lernminuten oder geschaffter Mein-Tag-Liste) |
| `ferien.py` (4.6) | Ferien des Bundeslandes aus `ferien_daten.json` (KMK-Tabellen, mit `werkzeuge/ferien_uebernehmen.py` aus der Ferienliste der Klassenkiste erzeugt – nur lesen), gesetzliche Feiertage (Osterformel), Zusammenführen mit eigenen Einträgen; jährlich nach dem Ferien-Import der Klassenkiste neu erzeugen |
| `design.py` (5.0) | Farben (`DESIGNS`, hell/dunkel) und Ansichten (`ANSICHTEN`: Konsole, Seitenleiste, Karussell) der Startseite, Erlaubtes und Abend-Automatik der Eltern; `fuer_startseite()` liefert das gerade gültige Design |
| `wetter.py` (5.0) | Open-Meteo (ohne Schlüssel) im Hintergrund höchstens alle 30 min; Regen-Satz aus Viertelstunden, Trockenfenster (≥ 1,5 h bei Tageslicht, 0,1 mm / 55 %) wie im Familien Dashboard, Anzieh-Tipp; Ortssuche für die Eltern-Seite |
| `schule.py` (5.0) | Klassenkiste nur lesen (`/api/overview`, `/api/homework/mine`, `/api/messages`, `/api/timetable`) mit der Anmeldung des Kindes (`Hub.klassenkiste_json`); alle 15 min, Neues einmal melden (Merkliste in `schule.json`), Morgen-Check am Abend vor einem Schultag |
| `klassenkiste.py` (9.0.2) | Eltern-Konto der Klassenkiste (gehört der Familie, Kind je Profil): Anmeldung mit zweitem Faktor, Sitzung in `klassenkiste-konto.json` (0600, nie in Sicherung oder API), Hausaufgaben bestätigen, persönliche Nachrichten nur für `LanHandler`; liefert `schule.py` die Rohdaten über die Eltern-Wege |
| `schulpost.py` (9.0.5) | Schulpost der Eltern lesen und beantworten: Mitteilungen, Gespräche, Elternbriefe, Krankmeldung, Sprechtag, Stundenplan. Speichert nichts. Schreiben liest vorher neu; bleibt die Antwort aus, sieht `_einmal` nach, statt noch einmal zu senden. `eltern_seite(hub, d)` ist der Weg der Eltern-Seite (`POST /api/eltern/schule/post`, nur `LanHandler`) |
| `schulbot.py` (9.0.5) | Dieselben Wege im Telegram-Chat: Befehle (`BEFEHLE`), Knöpfe `s:<art>:<Kennung>` (gelten auch nach Neustart, höchstens 64 Byte), Bitte um Text mit `STIFT` und `force_reply`, Entwurf mit „Senden“ (geht höchstens einmal hinaus). Im Familien-Bot zählt nur eine echte Antwort auf die Bitte, damit nichts an der falschen Stelle landet. Tests: `test_905_schulbot.py` |
| `belohnungen.py` (9.0.6) | Wofür es wie viele Diamanten gibt (`TABELLE`, je 0 bis 20). Gebucht wird über `hub.belohnen(art, grund, quelle, schluessel)`; der Schlüssel verhindert Doppeltes. |
| `sparziel.py` (9.0.6) | Worauf das Kind spart (Shop und Angebote der Eltern), gemerkt in `motivation.json`. |
| `kk_waechter.py` (9.0.6) | Klassenkiste am Fernseher: Rolle der Anmeldung prüfen, alles außer dem Kinderkonto abmelden. |
| `sprachmusik.py`, `sprachantwort.py` (9.0.6) | Musik per Sprache (Kölner Phonetik gegen die freigegebenen Namen, Rückfrage, Gelerntes in `musik-gesprochen.json`) und Antworten auf Fragen. |
| `kinderwelten.py` (5.0) | Öffentliche Schnittstelle der Familienfabrik (`familienfabrik.at/api`, nur lesen, 30 min Zwischenspeicher); HTML wird zu schlichten Absätzen, Bilder nur von `familienfabrik.at/bilder/` über `/api/kinderwelten/bild` |
| `fabrikspiele.py` (9.0.2) | Detektivfälle, Abenteuer und Quiz der Familienfabrik als eigene Seiten: holt `app.familienfabrik.at/fernseher/spiele.json` höchstens alle 6 h (ETag, 15 min Pause nach Fehlern), prüft streng und legt Daten und Bilder in `<daten>/fabrikspiele/` ab – danach ohne Internet spielbar; 404 ohne gespeicherten Stand: „Spiele“ öffnet wie bisher die Webseite. Stand je Person in `fabrikspiele-stand.json`. Routen `/api/kinderwelten/fabrik…`, Oberfläche `web/js/spiele/fabrikspiele.js` mit `fabrik-teile.js`, `fabrik-detektiv.js`, `fabrik-raetsel.js`, `web/css/fabrik.css`. Inhalte der Familienfabrik nie ins Repository, auch nicht in Tests; neue Symbole in `werkzeuge/emoji_schrift.py` (`NACHGELADEN`) ergänzen |
| `news.py` (5.0, 6.0) | Kinder-News: nur RSS-Adressen, die die Eltern selbst eintragen (höchstens 10, ab Werk keine), reiner Text |
| `neuigkeiten.py` (8.0.270) | Franzis Neuigkeiten-Sätze je Version (`NEUES`). **Regel:** jedes kleine Update ergänzt 1–3 kindgerechte Sätze zur neuen Version; jede größere Version (8.0 → 8.1) tauscht den Bereich aus (alte Reihe löschen). Gesagt werden nur Sätze der laufenden Reihe, die neuesten 5 Versionen öfter; Test `test_80268` verlangt mindestens einen Satz zur laufenden Reihe |
| `sprechen.py` (8.0.263) | Eigene Englisch-Wörter der Eltern mit Piper auf dem Gerät vorsprechen: Programm + Stimme in `<daten>/piper/`, Hintergrund-Thread mit `nice`, Dateien `<daten>/englisch-ton/<name>.wav`, `/api/englisch-ton-liste` und `/api/englisch-ton?name=`; ohne Piper bleibt alles stumm |
| `klaenge.py` (5.2) | Klang-Archiv: Rezepte aus Tönen mit Klangfarbe und Hüllkurve, daraus WAV (22 kHz, mono, deterministisch), beim Start im Hintergrund vorgerechnet; `system.gong(klang)` spielt sie mit pw-play, `/api/klang?id=` liefert sie zum Probehören; 6.9.40: Klang-Ordner je Art (`ARTEN`, Klang-ID `eigen@<art>:<pfad>`), Klang je Ereignis (`EREIGNISSE`, im Browser `kern.js` `ereignis()`/`setzeKlaenge()`), Pakete, Hintergrundmusik (`start.js` `musikPruefen()`) |
| `meintag.py` (6.2) | Mein Tag: Routinen-Listen der Eltern (Prüfung, welche heute gelten, Ferien), Abhaken, Erinnerung zur Uhrzeit (v8: alle `WIEDER_MIN` Minuten bis geschafft, `nicht_geschafft` → Telegram, `laufende_liste` im Status → Startseite öffnet Mein Tag von selbst), Zeit-Scheibe (`rest_s`/`dauer_s`); 6.3: Packliste aus dem Stundenplan (`packliste`), Aufgaben mit Bestätigung und Sternen; 6.4: Level (`LEVEL_STERNE`), Franzi-Sachen (`SACHEN`, gezeichnet in `gemeinsam.js` `franzi()`/`setzeFranzi()`), Tausch gegen Spielzeit, Wochenrückblick; 6.5: Lesepass (`lesen_melden`, die Startseite misst nur den Mikro-Pegel); 8.0.69: Listen bringen nur bis „fertig um“ Sterne (danach keine Belohnung, zählen auch nicht für Erst-dann/Tagesaufgaben); 8.0.70: Sterne-Protokoll (`sterne_geben(…, grund)`, `sterne_ausgeben`, `sterne_zuruecknehmen`, 60 Tage); Tagesstand in `meintag.json` |
| `meintag_blick.py` (v9) | Morgen- und Abend-Blick, Termine und Wetter für die Seite „Mein Tag“ (`GET /api/meintag/tag`). Einstellung im eigenen Feld `meintag_blick`, weil 8.0.317 unbekannte Felder in `meintag` beim Speichern ablehnt |
| `mein_plan.py` (v9) | Reiter „Meins“ ab Stufe „Jugend“: Aufgaben, Gewohnheiten, Prüfungen, Lernzeit und Freigabe für die Eltern (`mein-plan.json` je Person, `/api/meintag/plan`, `GET /api/eltern/mein-plan` liefert nur Freigegebenes). Anzeige in `spiele/mein-plan.js`. Keine Diamanten |
| `franzi.py` (6.9) | Franzi als Haustier: Werte (`ABBAU_STUNDE`, ~1 Tag bis leer; `fernsehzeit()` für aktive TV-Zeit), Stimmung inkl. genervt/grummelig (`_genug`), Wesenszüge/Typ, Tagebuch, Abenteuerreise mit Postkarten, Räume, frei platzierte Gegenstände (`zimmer[raum] = {item: [x, y, rang]}`, `setzen`/`wegraeumen`, `NUR_IN`), Sterne-Shop (`KATALOG`, Preise, Angebote), Geschenke; v8: `LEVEL_BELOHNUNG` nur Räume (Level 2–7, plus `MIN_TAGE` Sternentage) und goldene Franzi (10, wächst 10/20 – `franzi-wachsen-*`); `SPIEL_DURCH` (Gegenstand startet Spiel), `DING_BONUS` (Gegenstand im Raum verstärkt Pflege); Zustand in `franzi.json`, Sterne bleiben in `meintag.json` |
| `sprueche.py` (v8) | Was Franzi auf der Startseite sagt: `kandidaten(einst, jetzt, lage)` aus Routine, Lob, geschafft/nicht geschafft, Aufgaben, Wetter, Tageszeit; Arten Witze/Ordnung/Schule und eigene Sätze der Eltern (`franzi.sprueche`); `Hub._franzi_spruch` baut die Lage, `/api/franzi` liefert `spruch` und `lob` |
| `archiv.py` (6.9.41) | Archiv-Ordner der Eltern für Filme und Musik: Freigaben je Eintrag der obersten Ebene, Belohnungs-Filme (`frei` = kein Limit, `sperre` = auch in Sperrzeiten, `als_belohnung`); Kacheln `archiv-video`/`archiv-musik` (Spielzimmer mit `typ` video/hoerbuch, Player `video.js`/`hoerbuch.js`), Filter in `Hub.hoerbuch_liste`/`hoerbuch_datei`, Belohnung im Takt über `hoerbuch_stand` |
| `videothek.py`, `videothek_regeln.py`, `videolaenge.py` (9.0) | Videothek (Kachel `archiv-video`): Archiv und Wochenpaket, Ausleihe mit Diamanten, Premium, Tagesgrenze des Archivs, Wochenübersicht. `videothek_regeln.py` rechnet nur (Wochen, Fristen, Premium-Zeiten, Preise) und kennt den Hub nicht; `videothek.py` hält den Stand je Person (`videothek.json`); `videolaenge.py` liest die Länge aus dem Kopf von MP4/MKV. Ans Diamanten-Konto geht nur die Klasse `Kasse`. Jeder Weg zu einer Filmdatei fragt `abruf_erlaubt`, jeder zum Archiv `archiv_frei` |
| `medienscan.py` | Medien-Scanner (Filme & Musik): Ordner bis 4 Ebenen tief einordnen – Film (Datei oder Film-Ordner mit einem Video), Serie (Staffel-Ordner, nummerierte Folgen), Album (Ordner mit Liedern, CD1/CD2 gehören dazu) oder Kategorie (alles andere; wird nicht selbst gesucht). Ergebnis als Katalog in `metadaten.json` (`katalog`, Name/Symbol je Kategorie in `kategorien`), Treffer-Sicherheit `sicherheit()`. Eltern: `eltern-medien.js` (Cover prüfen, anderer Treffer, eigenes Cover, ohne Cover, Kategorie-Name/Symbol; Routen `/api/eltern/medien*`), TV: `/api/katalog` (Reihen je Kategorie in `video.js`/`musik.js`) |
| `bilder.py` (6.9.42) | Eigene Bilder der Eltern: Format und Größe aus dem Dateikopf (PNG/JPEG/WebP, nur Standardbibliothek), Prüfung der Hintergründe; Ablage `bilder/hintergruende/` in den Gerätedaten, Zuordnung je Farbe in `design.hintergruende`, Startseite setzt `--motiv`; 6.9.52: Bild-Plätze (`BILDPLAETZE`), 8.0.66: Ausmalbilder (`pruefe_ausmalbild`, `AUSMAL_*`), 8.0.68: Texturen für „Franzi hüpft“ (`HUEPFEN_TEXTUREN` als Bild-Plätze `spiele/huepfen/*`) |
| `lernstand.py` (8.0.54) | Lern-Fortschritt: Runde = 10 Aufgaben eines Themas, Sterne je Thema (bestes Ergebnis), Runden je Tag (28 Tage), `woche()`/`wochen_text()` für Eltern und Sonntagsbericht, `kennzahlen()` für Tagesaufgaben und Lern-Sticker (8.0.65); Datei `lernstand.json` |
| `motivation.py` (8.0.65) | Franzis Tagesaufgaben (bis zu drei je Tag aus dem Datum, erledigt der Server selbst aus Lernstand/Mein Tag/Franzi), Serie, Schatztruhe der Woche (Punkte, sonntags Diamanten), frühere Erinnerungen, Lern-Sticker (`STICKER`, auch im Album); reine Logik, Kontext und Ereignisse in `Hub._motivation_kontext`/`motivation_takt`; Einstellung `motivation` (ab Werk aus), Datei `motivation.json` |
| `pin.py` | PBKDF2-SHA256 mit Salz, Vergleich in konstanter Zeit, wachsende Sperre nach Fehlversuchen |
| `familie.py` | Nachrichten ans TV, Erinnerungen, Schlafenszeit, Sticker, Bass-Tagebuch |
| `gutschein.py` | Gutschein-Codes (normal: +Minuten, besonders: alles frei), Schutz gegen Raten |
| `wecker.py` | Wecker mit Grenzen der Eltern (frühestens, höchste Lautstärke) |
| `youtube.py` | YouTube-Kategorien der Eltern, Videos und Playlisten |
| `youtube_fenster.py` | v9: was im eigenen YouTube-Fenster läuft (Freigabe, Liste, Stelle, Schlüssel) |
| `hoerbuch.py` | Hörbücher aus einem FileBrowser-Freigabelink (nur lesen, Range-Anfragen) |
| `telegram.py` | Telegram-Bot per Long-Polling: Nachrichten erlaubter Chats ans TV, Antworten des Kindes; 4.3: Kontakte mit Grenzen (Eltern, schreiben, eigene Texte, nur Freizeit), Verlauf für die Eltern; 4.4: Fotos/Sprache/Musik/Videos (getFile, ≤ 20 MB, 7 Tage), Befehle für Eltern, Meldungen an Eltern, Tagesbericht, Bilder senden (sendPhoto, multipart) |
| `nutzung.py` | Nutzungsstatistik je Tag, App und Stunde (62 Tage); 8.0.67: `Hub.statistik()` liefert 62 Tage (Vergleich mit dem Zeitraum davor), Bereich je App (`STAT_BEREICHE`/`_stat_bereich`), Lernen und Sterne je Tag |
| `sicherung.py` | Sicherung als ZIP erstellen, prüfen, einspielen (ohne PIN und ohne Telegram-Token) |
| `scraper.py` | Spielbilder aus den freien libretro-thumbnails für EmulationStation (läuft als eigener Dienst) |
| `whitelist.py` | Domainliste aus dem Katalog, Export für Fritzbox und Pi-hole |
| `raum.py` | 4.3: Spielraum für Handy-Spiele – Raum, Spieler, die Spiele (`SPIELE`/`KLASSEN`: Buzzer, Quizrennen, Malen & Raten, Raumschiff-Rettung, Mikro-Spiele, Lenkspiele Murmel, Rennen, 8.1: Ball-Duell und Sternen-Abwehr, 9.1.2: Franzi guckt! und Wackel-Floß), Rückmeldungen ans Handy (`signal`), Sensor-Stand; Handys bekommen fertige Ansichten, der Fernseher je Spiel eine eigene |
| `qr.py` | 4.3: QR-Codes (Byte-Modus, Fehlerkorrektur M, Versionen 1–10) als SVG, nur Standardbibliothek |
| `kern.py` (6.8.5/6.8.6) | dazu: Hilfe-Knopf (`hilfe_rufen`, Telegram an Eltern, höchstens alle 2 min) und „Mama/Papa fragen“ (`seite_gesperrt`, `frage_stellen`, `frage_beantworten` → `domains_erlauben`); Status-Feld `fragen_host` für eingabe.py |
| `kern.py` (4.4) | dazu: Speicherplatz des Kindes, Album, Fotoalbum (Auswahl, 6.8.7: Diashow nur von Hand), Bilder teilen, Karaoke (Anmeldung der Klassenkiste über kiosk.py, nur GET auf `/api/playlists/karaoke` und den Musik-Stream) |

**Schnittstellen.** Alle Routen stehen als Tabellen in `web.py` (`KioskHandler.routen`, `Basis.eltern_routen`; der
LAN-Server `LanHandler` liefert nur die Eltern-Routen).

- Kiosk (`127.0.0.1:8765`): `GET /api/status`, `GET /api/apps`, `POST /api/start`, `POST /api/zurueck`,
  `POST /api/eingabe`, `GET /api/kiosk/auftraege` (lange Abfrage für `kiosk.py`), `/api/retro*`, `/api/hoerbuch/*`,
  `/api/youtube`, `/api/wecker*`, `/api/telegram*`, `/api/zeichnung*` und weitere.
- Eltern (`/api/eltern/*`, am TV und im Heimnetz): `anmelden`, `daten`, `einstellungen`, `apps`, `gutscheine`,
  `statistik`, `bildschirm`, `sicherung`, `sicherung-einspielen`, `bluetooth`, `scraper`, `whitelist` und weitere.

- Spielraum (4.3): am Fernseher `POST /api/raum/oeffnen`, `GET /api/raum/tv`, `POST /api/raum/tv-aktion`,
  `POST /api/raum/schliessen`; für die Handys ein eigener Server (`web.RaumHandler`, Port 8767), der nur
  `/mitspielen`, `/js/mitspielen.js`, `/css/mitspielen.css` und `/api/raum/beitreten|zustand|aktion` kennt. Beitreten
  braucht den Schlüssel aus dem QR-Code oder den Raumcode, danach weist sich jedes Handy mit seinem Geheimnis aus
  (`X-FF-Spieler`). `__main__.py` startet ihn nur, solange ein Raum offen ist und die Eltern Handy-Spiele erlaubt haben.

- Profile (v9): am Fernseher `GET /api/profile`, `POST /api/profil/wechseln {id, pin?}`, `POST /api/profil/anzeige`; für die
  Eltern `GET /api/eltern/profile`, `POST /api/eltern/profil-anlegen|-aendern|-loeschen|-wechseln|-geraet`.

**Profile und Rechte (v9).** Schutzstufe (klein, kind, jugend, erwachsen), Oberfläche und Franzi sind drei unabhängige
Einstellungen. Jede Anfrage geht in `Basis.recht_pruefen` durch `rechte.pruefe`, jeder App-Start in `Hub._start_app` durch
`rechte.pruefe_app`. Mit mehreren Profilen nennt jede Änderung in `X-FF-Profil` das Profil, für das die Seite geladen wurde
(`rechte.profil_passt`), sonst 409 mit `anderes_profil`. Nach Start und Rückfall gilt `auswahl_noetig`, bis jemand gewählt hat.
Im Browser (`gemeinsam.js`): `profilMerken` hält die ID einmal je Laden fest, `kopf()` schickt sie mit; bei anderem Profil, 409
oder Rückfall beendet `neuLaden` (start.js) das Laufende und lädt neu. Letzte Stände gehen mit `keepalive` hinaus, nie mit
`sendBeacon`. Browser-Stände einer Person: `localStorage` immer über `persoenlich("ff-…")`. Test: `test_v9_profile_browser.py`.
Herkunft der Startbilder: `web/bilder/start/HERKUNFT.txt`, neue Bilder dort eintragen.
**Neue Route = Eintrag in `rechte.ROUTEN`**, sonst antwortet sie mit 403 (`tests/test_rechte.py` meldet
es). Neue Datei oder Einstellung einer Person = Eintrag in `profile.PERSON_DATEIEN` bzw. `PERSON_FELDER`, Zugriff über
`Hub._pfad` bzw. `Hub.einstellungen_schreiben`; neuer Zustand einer Person im Hub entsteht in `Hub._person_laden` und steht in
`PERSON_ATTRIBUTE`. Nach Start, Leerlauf und Schlafen gilt das strengste Profil. „Kindergerät“ ist ab Werk an und lässt
keine Erwachsenen-Profile zu.

**Diamanten (v9).** Stand = Vortrag + Summe der Buchungen, nie negativ. Jede Buchung hat Zeit, Betrag, Grund, Quelle und einen
Schlüssel; derselbe Schlüssel bucht nie zweimal. Belohnen über `Hub.diamanten_geben`, kaufen über `Hub.diamanten_bezahlen`
(reservieren, liefern, abbuchen; misslingt das Liefern, wird freigegeben). `meintag.json` trägt für 8.x einen Spiegel. Erwachsene
Profile haben keine Diamanten (`Konto.erlaubt`).

**Nachrichten-Eingang (v9).** Jede Meldung geht über `Hub.postfaecher.zustellen` (oder den dünnen Weg `familie.nachricht`) und
liegt zuerst in `eingang.json` der gemeinten Person, dann wird sie gezeigt oder nicht. Die Regel steht nur in
`eingang.darstellung`: War Franzi noch nie an („nie“, ab Werk), erscheint alles wie in 8.0.317; haben die Eltern sie ausgeschaltet („aus“,
gemerkt als `franzi_aus` in `profile.json`), nur `eingang.AUCH_OHNE_FRANZI`; „hintergrund“ zeigt eine schlichte Karte mit dem sachlichen Text; bei „begleiterin“ spricht
Franzi. **Neue Meldung = Art aus `eingang.ARTEN` und bei Franzi-Sätzen `sachlich=`**, nie nur `hub.melde`. `melde` ist für
Rückmeldungen auf Tastendrücke. Wer nicht am Fernseher sitzt, wird dort höchstens ohne Inhalt angekündigt. Routen:
`GET /api/eingang`, `POST /api/eingang {nummern, zustand}`, `POST /api/umfrage {nr, wahl}`; `status.eingang.neu` ist der Zähler
(kurze Hinweise, die bei wachem Fernseher erschienen, gelten als gelesen),
`status.meldungen` enthält nur, was auf dem Bildschirm stehen soll. Bleibende Meldungen des ersten Profils stehen für 8.x auch in
`familie.json`. Telegram hat je Person ein Fach (`telegram.Fach`, `Telegram.fuer(pid)`); wem ein Freund schreibt, steht in
`einstellungen["postfach"]`. E-Mail gibt es nur im ersten Profil.

Aktionen gehen nur per `POST`. Kiosk-Aufrufe brauchen den Token `X-FF-Token`, den der Server beim Ausliefern in die
Startseite schreibt (`__FF_TOKEN__`). Eltern-Aufrufe brauchen eine PIN-Sitzung (`X-FF-Eltern`).

**8.0.82–8.0.84:** mitgelieferte Ausmalbilder ohne Doppelte (`web.ausmal_pruefsumme()`), Schnell-Schalter „erst lernen“/„Pause“ in der
App-Liste (`eltern-handy.js` `schnellSchalter()`, Klassen `eh-app-chip`), Schatztruhe mit Sternen/Überraschung/eigener Belohnung und
Serien-Belohnung (`motivation.truhen_inhalt()`/`serie_belohnt()`, `franzi.truhen_geschenk()`, `Hub._truhe_oeffnen()`/`_serie_belohnen()`).

**8.0.81:** Bildausgabe in 1280×720 (`kiosk.py` `bildschirm_einstellen()` über `wlr-randr`, `randr_lesen()`, Wache alle 60 s
gegen kanshi; Einstellung `chromium.aufloesung` 720p/1080p, Vorgabe 720p).

**8.0.80 (Hotfix Leistung):** `system.retropie_zustand()` liest die cgroups (`/sys/fs/cgroup/system.slice/<unit>`) statt `systemctl`
(Fallback mit 2 s Merkzeit), `eingabe.emulator_laeuft()` liest `/proc/*/comm` und nur bei laufendem RetroPie, Kopfhörer-Suche alle 15 s,
Ton-Wache alle 60/180 s; `stimmHz()` rechnet auf halber Abtastrate; Karaoke prüft die Stimme 8×/s und zeichnet ≤ 30 Bilder/s;
PipeWire-Mindestpuffer (`system/pipewire/*.conf` → `~/.config/pipewire/…`, `install.sh`/`rollback.sh`); Chromium-Barrierefreiheit
ab Werk aus. Grundsatz daraus: **Abfragen, die oft laufen, starten keine Prozesse.**

**Neu in 8.0.72–8.0.79 (Block 5):** Chromium-Cache begrenzt (`kiosk.py` `CACHE_MAX`, `cache_aufraeumen()` vor dem Start, nur
`Default/Cache`), stille Log-Routen (`web.py` `STILLE_ROUTEN`/`STILLE_PRAEFIXE`) · Spiele und Player werden erst beim Öffnen geladen
(`start.js` `SPIEL_INFO`, `lade()`, `oeffneSpiel()` mit Platzhalter und Tastenpuffer, Vorladen der Lieblinge im Leerlauf; Test vergleicht
die Symbole mit den Modulen) · Leistung messen (Test-Seite „leistung“ → Kiosk-Auftrag, `kiosk.py` `leistung_messen()` mit
`Performance.getMetrics` und `prozess_ticks()` aus `/proc`, `POST /api/kiosk/leistung`, `leistung.json`, `GET /api/eltern/leistung`),
Einstellung `chromium.barrierefreiheit_aus` → `--disable-renderer-accessibility` + Auftrag `neu_starten`; die Startseite schreibt Text
nur bei Änderung (`setzeText`) · PIN: getrennte Sperren `sperre_tv`/`sperre_lan` (`Hub.pin_sperren`, Migration `_pin_migrieren`),
Hash außerhalb des Locks (`pin.Sperre.eintragen`), Telegram-Meldungsart `pin` ab dem 3. Fehlversuch, `pin_fehler_heute` ·
Heimnetz-Server antworten nur unter eigenen Namen/IPs (`web.py` `eigene_hostnamen()`, `host_erlaubt()`, sonst 421) ·
Neuinstallation (`Hub.neu_installiert`) ohne „Neu in 3.4“ · Franzi-Kachel vorne in den Lieblingen (`franziZusatz()`, ohne Ziffer) ·
Einrichtung am Fernseher (`web/js/einrichtung.js`, Einstellung `einrichtung.fertig`, `Hub.einrichtung_offen()`, Sitzung direkt nach
der ersten PIN `Hub.sitzung_neu()`) und QR-Code der Eltern-Seite (`GET /api/eltern/qr`).

**Neu in 8.0.52–8.0.71 (Server):** Familienfabrik-Spiele im Kiosk (`kinderwelten_spiel`, `ANKER_ZURUECK`), Labyrinth-Truhen und
-Tipps (`labyrinth_truhe`/`labyrinth_tipp`), Telegram-Gruppen und Sticker (`gruppen`, `senden_sticker`), Freigaben mit
Bestätigung (`melde_eltern(…, ausser)`, `frage_beantworten(…, von)`), Nachrichten-Grenze mit Warnung und Franzi-Bild
(`_grenze_melden`), Fernseher aus dem Standby wecken (`familie.nachricht(…, wecken=True)`), Erst-dann je App (`erst_lernen`),
Wecker-Test, `franzi_jetzt`, Ausmalbilder (`ausmalbild_*`, `/api/ausmalbilder`, `/api/ausmalbild`, `/api/eltern/ausmalbild*`),
Malen-Sticker (`malen_sticker`, `/api/malen/sticker`: Franzi-Posen – drei sofort, alle 5 Lernrunden eine mehr –, Gegenstände
nur, wenn Franzi sie besitzt), Texturen für „Franzi hüpft“ (`/bilder/spiele/huepfen/*`: eigenes Bild → privater Ordner →
Beispiel, in `Basis.eigenes_bild`), Sterne-Liste (`sterne_liste`, `sterne_zuruecknehmen`, `/api/eltern/sterne*`), `medium`
in der Basis (Eltern-Seite spielt Telegram-Medien). Siehe CHANGELOG.

**Neu in 8.0.35–8.0.51 (Server):** „Bitte um Zeit“ (`zeitbitte_*` in `kern.py`, Telegram `/keinezeit`), Franzi-Wünsche,
Geschichte des Tages und Rekorde (`franzi.py`: `wunsch_*`, `GESCHICHTEN`, `geschichte_*`, `ding_info`), `franzi_sichtbar()`
(`/api/franzi/sichtbar`: aus, Kachel aus oder auf Reise = überall unsichtbar), Test-Seite der Eltern (`TESTS`/`test_starten`,
Kiosk-Auftrag `anker` nur für `ANKER_TEST` in `kiosk.py`), Browser für Kinder (`spiel-browser`, `browser_oeffnen` – nur Domains
der Eltern-Liste, sonst Frage an die Eltern), Film-Infos von Hand (`metadaten.film_suchen/film_waehlen`, Kategorie-Ordner →
Filme einzeln), Logs mit Wechsel (`RotatingFileHandler`). Siehe CHANGELOG.

## 8 · Weboberfläche

- `web/index.html` + `web/js/start.js`: Startseite, Navigation, Kacheln, Restzeit, Meldungen, Spielzimmer.
- `web/js/spiele/*.js`: je Spiel ein ES-Modul (Memory, Vier, Malen, Musik, Bass, Mein Tag (6.2), Lernen, Mein Konto, Wecker,
  Nachrichten …). Gemeinsames in `spiele/kern.js`. 8.1: Snake, Drei gewinnt, Steine-Brecher, Rallye, Farben-Echo, Zu zweit, Witz,
  Sticker und Gutschein sind entfernt (siehe `server/fernsehfranzi/aufraeumen.py`).
  6.0: `spiele/stimme.js` (Stimmlinie, Stimmgerät, Pegel) für Singen, Ton-Treffer, Rakete und Stimmgerät; 6.8.1: `stimmHz()` erkennt
  Stimmen von 80 bis 1000 Hz (alle Stimm-Spiele), `bass.tonhoehe()` bleibt für Bass und Stimmgerät. `spiele/stimmspiele.js` (6.8): Möwenflug, Drache, Klatsch-Läufer, Ton-Kanone.
  Gesamtbild des Bass-Projekts (Importwege Tabs/ABC/YuE2, drei Stufen, Erkennung, Bewertung, Weg zur Android-App): `docs/BASS-LERNEN.md`.
  8.0.171–8.0.183 Bass-Abenteuer (`spiel-bassabenteuer`), in Schichten getrennt:
  - `bass-abenteuer.js`: Oberfläche, Menüs, Missionsablauf.
  - `bass-audio.js`: einzige Stelle mit `getUserMedia`; es ist immer nur ein Mikro offen, die Quelle ist austauschbar (später ein Audio-Interface).
  - `bass-erkennung.js`: YIN-Erkennung 30–420 Hz auf ~5,5 kHz verkleinert, Ereignisse `anschlag`/`ton`/`unsicher`. Ohne Browser-Teile, in Node getestet.
  - `bass-rhythmus.js`: Soll-Zeiten, Zuordnung, Versatz herausrechnen.
  - Die Anschläge kommen aus dem gemeinsamen AudioWorklet (`mikro-worklet.js`, Bass-Filter über `hochpass_hz`/`tiefpass_hz`/`kurz_faktor`).
  - Missionen, Fähigkeiten und Freischaltungen stehen nur in `server/fernsehfranzi/bass_lernen.py`. Der Server prüft jedes Ergebnis selbst. Gespeichert wird in `bass_lernen.json` im Datenordner.
  - Neue Missionen sind ein Eintrag in `MISSIONEN` (Typen: kennenlernen, ton, mix, rhythmus, griff; ein Rhythmus mit `toene` ist eine Basslinie: Ton je Schlag, "-" in Pausen). Gegriffene Töne stehen in `GRIFFE` (Saite, Bund); da die Erkennung nur den Tonnamen vergleicht, heißt ein gegriffenes Ziel nie wie eine leere Saite.
  8.0.220–8.0.230 neue Spiele und Inhalte (alles eigener Code, keine fremden Grafiken):
  - `vier.js` (`spiel-vier`): 7×6, Minimax mit Alpha-Beta in Tiefe 1/3/5; `freieReihe`, `sieger`, `computerZug` sind exportiert und in Node getestet.
  - `puzzle.js` (`spiel-puzzle`, „Schiebe-Puzzle“): Bilder aus Album, Zeichnungen, Familienfotos und drei eingebauten Emoji-Bildern; `mische` mischt nur lösbar.
  - `fangen.js` (Korb-Fangen; seit 8.1 ohne eigene Kachel, nur noch als Franzis Füttern über `korbRunde()`), Rekord in `localStorage`.
  - `memory.js`: Variante „Im Dunkeln“ (`.memory-dunkel`, Licht nur um die gewählte Karte).
  - Lernen: seit v9 im Lernort (siehe „Lernort (v9)“ am Ende dieses Kapitels); `grundschule*.js`, `lesetexte.js` und `quiz-fragen.js` gibt es nicht mehr.
  - `huepfen.js`: Welten `eis` und `burg` zeichnen eigene Kacheln/Hintergründe (`weltKacheln`, `vorzeichnen`); jedes eingebaute Level prüft `tests/test_80207.py` auf Erreichbarkeit.
  - Sticker der neuen Spiele: Eintrag in `STICKER` und Schwelle in `ERFOLGE` (`familie.py`), das Spiel meldet `POST /api/erfolg`.
  - Bass: eingebaute Kinderlieder stehen in `bass_linien.LIEDER` (IDs `k1`…), `fuer_tv()` hängt sie hinter die Linien der Eltern; nicht änderbar, nicht löschbar.
  - Handbuch als Taschenbuch (8.0.231): `make kdp` baut mit `werkzeuge/kdp_buch.py` aus `docs/anleitung/handbuch.html` den Innenteil (8,5 × 11 Zoll für den Standard-Farbdruck, Spiegelränder, Titelei, rechte Seiten für Inhalt/Vorwort/Teile, gerade Seitenzahl) und den Umschlag am Stück (Rückenbreite aus der Seitenzahl). Beide PDFs begrenzen Bilder auf mindestens 300 dpi (`bilder_begrenzen`); die unsichtbaren Kapitel-Marken fallen vor dem letzten KDP-Druck weg. Ausgabe in `dist/kdp/`, dazu `KDP-PRUEFUNG.txt`. Das Impressum steht privat in `config/kdp.json` (Vorlage `config/beispiel/kdp.json`).
  8.0.232–8.0.236:
  - Klassenkiste (`schule.py`): neue Ausfälle/Vertretungen als ein Satz je Tag mit Wochentag und Datum (`ausfall_texte`, `datum_text`) – nie „morgen“, weil die Meldung um 00:01 kommen kann.
  - Lärm-Wache (`laerm.py`): `stumm_warnung_faellig` – eine Stunde nur „stumm“ (≥ 20 Meldungen, keine gemessene Minute) → einmal je Nacht Telegram (Art „bericht“), gemerkt als `mikro_warnung` in der Nacht.
  - Franzi geht zur Schule (`franzi_schule.py`): ab Level 25 (8.0.240: `SCHUL_LEVEL`, Level aus `meintag.level(verdient)`, von `franzi_welt._schul_einst` als `_level` mitgegeben) + Mo–Fr ohne Ferien + nicht krank/verreist → 8–12 Uhr unsichtbar (`franzi_sichtbar`), `franzi_tun` lehnt ab; erster Besuch danach erzählt (`zurueck`), Hausaufgaben `POST /api/franzi/tun {aktion:"hausaufgabe", richtig}` einmal am Tag. Schalter `einstellungen.franzi.schule` (ab Werk an).
  - `garten.js` (`spiel-garten`): Zustand in `localStorage` (`ff-garten`); `fortschreiben` rechnet echte Zeit nach (Wachsen nur mit Wasser und ohne Schnecke), `handeln` ist die einzige Stelle, die Beete ändert.
  - `keks.js` (`spiel-keks`): Simulation ohne DOM (`neueRunde`, `schritt`, `bauen`, `ausbauen`, `verkaufen`), daher in `tests/test_80236.py` mit einem Spieler-Automaten auf Gewinnbarkeit geprüft. Wellen in `welle(n)`, Mut wächst mit `mutFaktor`.
  - Elternbereich: `eltern-ausprobieren.js` (`PROBE_APPS`, `KURZ`) – neue TV-Apps dort eintragen; Aussehen ab 8.0.230 am Ende von `eltern.css` (Kacheln mit `.eh-beschreibung`).
  8.0.237–8.0.242:
  - YouTube-Abspielseite (`web/yt-rahmen.html`, `js/yt-rahmen.js`): Von `http://127.0.0.1` (reine IP) verweigert YouTube viele Videos (Fehler 150), von `http://localhost` nicht. Seit v9 wird sie nirgends mehr eingebettet, siehe „YouTube-Fenster“ in Abschnitt 9. Songbuch: `kern.youtube_player()` öffnet sie direkt im Kiosk (`?v=<id>`).
  - Franzi erschrickt (`spiele/franzi-schreck.js`): `schreckRechner` (reine Rechnung, Schwellen aus der Mikro-Einmessung) auf den `pegel`-Meldungen des Audio-Worklets (`einsatzHoerer`); nur bei offener Franzi-App, Schalter `einstellungen.franzi.schreck`.
  - Zeichenbögen: `werkzeuge/zeichenboegen.py` (`BOEGEN` je Spiel; `--schneiden <spiel>` zerlegt eine Abgabe nach `<spiel>-felder.json`). Ausgabe nur in `.local/bilder/` (nicht versioniert).
  - Währung (8.0.244: am Bildschirm „💎 Diamanten“, intern weiter `sterne`, `verdient`, `/api/eltern/sterne` – keine Datenumstellung) gibt es nie in Spielen (8.0.242): `meintag.sterne_geben` nur für Mein Tag, Aufgaben, Lern-Tagesaufgaben, Lesepass, Bewegung, Schatztruhe der Woche. Abgeschaffte Franzi-Dinge stehen in `franzi.ENTFERNT` und werden von `aufraeumen_migration` beim Start entfernt.
  `gemeinsam.js`: `bild(emoji)` liefert das 3D-Bild aus `web/icons/` (Fluent Emoji, MIT), sonst das Emoji als Text;
  `franzi(stimmung)` zeichnet das Maskottchen (froh, jubel, staunen, schlaf) als festes SVG. Die Hintergrund-Motive
  `web/hintergrund/*.svg` erzeugt `werkzeuge/hintergruende.py`. Bewegung nur mit transform/opacity (Pi 3).
  5.0: Seiten mit Inhalten von außen (`wetter.js`, `schule.js`, `kinderwelten.js`, `news.js`) nutzen die Bausteine aus
  `spiele/seite.js` (Reiter, Liste, Lesefenster); Texte immer als Text, nie als HTML. Farben und Ansichten der Startseite
  setzt `designZeigen()` (`gestalten.js`) als `body[data-thema]`, Klasse `hell` und `body[data-ansicht]`; die hellen
  Designs überschreiben nur die Farb-Variablen von `main`, die Ansichten nur das Layout (Navigation in `markiere()`).
- `web/js/eltern.js`: Elternbereich am TV (PIN). `web/eltern.html` + `eltern-seite.js` + `eltern-handy.js`:
  Eltern-Seite fürs Handy. 6.0: fünf Reiter (`LEISTE`, `REITER`: Heute · Zeit · Inhalte · Familie · Gerät); jeder
  Reiter zeigt seine Bereiche aus `bereiche()` (Symbol, Titel, Status-Chip, Karten) als aufklappbare Zeilen. Adresse
  `#reiter/bereich` mit `history.pushState`, damit die Zurück-Taste des Handys zuklappt; ein einzelner Bereichsname und
  `ALTE_SEITEN` und `UMGEZOGEN` führen alte Lesezeichen weiter. `hilfe()` klappt lange Erklärungen hinter „ℹ️“ ein. Neue Einstellungen
  als Karte in den passenden Bereich hängen, nicht als neue Seite.
  Seit 9.3.2: dreizehn Kategorien, dazu „Online-Angebote“ (`online`, `eltern-online.js`); ausgezogen aus „Extras“ sind Wetter (`meintag`) und Kinder-News (`lernen`), `PASST` verlinkt verwandte Seiten, `danke` = Unterstützen & Weitersagen.
  Seit 9.3.1: zwölf Kategorien (`LEISTE`/`REITER`: Heute · Zeit & Regeln · Mein Tag · Franzi & Belohnungen · Apps · Filme & Videos ·
  Musik & Hörbücher · Lernen · Spiele & Malen · Familie & Post · Statistik · Gerät & Aussehen). Ein Thema = eine Seite; lange Seiten haben oben
  Reiter (`unterseiten(seite, [[Kürzel, Text, Karten], …])` in `eltern-helfer.js`, Adresse `#kategorie/seite/reiter`). Alle Reiter werden gebaut
  und nur versteckt, damit die Suche jede Einstellung findet; `hinspringen` öffnet den richtigen (Ereignis `eh-tab`). `aufloesen()` übersetzt
  Adressen und alte Namen (`ALTE_SEITEN`). Ordner trägt man dort ein, wo sie gebraucht werden: `ordnerFeld(id, titel)`.
  **Jede App mit eigenen Inhalten hat einen eigenen Menüeintrag** in `bereiche()`;
  dessen Feld `apps: [...]` nennt die Kacheln, die dazugehören (oben im Eintrag: Schalter + „Zeit & Regeln ›“,
  `eltern-apps.js` `appLeiste()`), und daraus ergibt sich `menueFuerApp(id)`. Die App-Liste (`#apps`, `#apps/<id>`) zeigt
  nur noch die gemeinsamen Schalter (an/aus, Zeit, Sperrzeiten, Lernzeit, Erst-dann, Bewegungspause, Bereich, Reihenfolge)
  und verlinkt mit „Einstellungen ›“ dorthin – keine Inhalte mehr auf App-Seiten. Neue App mit Einstellungen: Eintrag in
  `bereiche()` mit `apps: ["<id>"]` und in eine Kategorie von `REITER`. Suche (`suchFeld()`/`suchTreffer()`): am Handy im Menü,
  am PC oben in der Seitenleiste; findet Einträge, Kategorien und Apps. Symbole im Menü sind eindeutig (`tests/test_eltern_menue.py`).
  `geheZu(reiter, bereich)` springt in die richtige Kategorie, auch wenn der Reiter nicht (mehr) passt.
- 6.2–6.8: `spiele/meintag.js` (Mein Tag: Listen, Zeit-Scheibe, Zahnputz-Timer, Ranzen, Aufgaben, Lesen, Franzi-Sachen),
  `spiele/stimmspiele.js` (Möwenflug, Pst, Rakete, Echo-Höhle, Lauter-Leiser, Mikro-Test; 8.1: nur in Franzis Zimmer), `spiele/labyrinth.js`
  (Raycasting in 320 × 180), `spiele/huepfen.js` (Jump'n'Run, Level als Textbilder), `spiele/hilfe.js`. Franzi (6.9.43: aus gezeichneten Ebenen in `web/bilder/franzi/`, `gemeinsam.js` `franzi()`, erzeugt mit `werkzeuge/franzi_bilder.py`; v8: Kleidung als 512er-Ebenen `kleid-*`, Antennen a/b in grün/rot mit `franziBlinken()`, Gold-Glanz per SVG-Maske, Gitarren-Animation `gitarre-*`, `franziEcke()` für Musik/Filme/Wetter). Franzis Zimmer: `spiele/franzi.js` (Reiter, Einrichten, Anfassen `DING_AKTIONEN`/`dingAnfassen`, Musikbox mit `spiele/tanzen.js`), Räume `spiele/franzi-raum.js` (`RAUM_BILDER`), Gegenstände `spiele/dinge.js` (SVG, gezeichnete PNG in `web/bilder/dinge/` mit `liste.json` haben Vorrang). Franzis Ausstattung
  zeichnet `gemeinsam.js` (`setzeFranzi()`, Welt-Ausstattung je `body[data-thema]`); Welten-Bewegung in `gestalten.js`
  (`#welt-deko`), Welt-Klänge in `spiele/kern.js` (`WELT_TOENE`). Spiele zeichnen höchstens 30-mal je Sekunde und nur, was
  sich bewegt; Emojis auf Leinwänden immer mit der Schrift „FF Emoji“ und deckender Farbe.
- **Spielgrafik (v9 P19):** Spiele rufen `gemalt(box, art)` aus `web/js/spiele/spielgrafik.js` auf (Kategorien brett, natur, action, buehne, pflege,
  burg) und bekommen Hintergrund, Papier-Anzeigen und gezeichnete Motive statt Emojis („FF Spiel“). Bewegte Motive mit `zeichen()`,
  feste Hintergründe mit `sparGrund()` zeichnen (Pi 3). Neue Bilder nur über `werkzeuge/spielgrafik.py`; Herkunft in
  `web/bilder/spiele/HERKUNFT.txt`. Ersetzte Originale liegen als Bildersatz unter `web/bilder/saetze/` mit gleichen Namen und Maßen.
- 6.8.7: Diashow in `start.js` (`schonerPruefen(true)` nur von Hand, `bildFuerSchirm()` verkleinert per `createImageBitmap`,
  zwei Leinwände mit einer Überblendung je 10 s); Fotoalbum mit gemerkten Miniaturen (`miniatur()`) und einmal gebautem Raster.
- 8.0.52–8.0.71: `spiele/lernen.js` (Quiz in Runden mit Sternen, `lesetexte.js`), `spiele/labyrinth-abenteuer.js` (Burg mit
  5 Stockwerken, Zufalls-Abenteuer, Löser-Test), `spiele/franzi-mini.js` (Zähne putzen, Schlaflied), `spiele/aufgaben.js`
  (Franzis Aufgaben, Truhe, Lern-Sticker), `spiele/malen.js` neu (8.0.66: Auswahl frei/Ausmalbild/Galerie, Ebenen Farbe ·
  Linien · Zeiger, Füllen mit Linien-Maske, Formen, Sticker aus `gemeinsam.js` `franziEbenen()`, Leiste mit `naechstes()` für
  Pfeil-Navigation im Raster), `sichtbarMachen()` statt `scrollIntoView` (Listen schieben den Bildschirm nicht). Eltern-Seite:
  Statistik mit Bereichen/Lernen/Sternen/Wochentag × Uhrzeit (`statistikZeichnen`, `ST_BEREICHE`), `karteAusmalbilder`,
  `karteBildplaetze("Franzi hüpft")` (eigener Bereich unter Aussehen), `karteSterneListe`, `karteMotivation`.
- `web/js/videothek.js` (9.0): Startseite, Titelseite und Suche der Videothek, `videothek-spieler.js` Player und Schluss-Seite, Styles
  `videothek.css` (Präfix `vt-`, lädt erst beim Öffnen). Es stehen immer nur die sichtbaren Karten im Dokument (höchstens neun je
  Reihe, zwei Reihen). Vor jedem Film `POST /api/videothek/start`, dann alle 15 s `/stand`, beim Verlassen `/ende`; was gilt,
  entscheidet der Server. Eltern-Seite: `eltern-videothek.js` (Filme & Videos → Videothek). Tests: `test_v9_videothek_regeln.py`,
  `test_v9_videothek.py` (jede Zeile der Regeltabelle), `test_v9_videothek_browser.py`. `video.js` bleibt für andere
  Video-Kacheln und startet die nächste Folge nicht mehr von selbst.
- 9.0.14: `Videothek.nur_diese(jetzt)` ist die eine Stelle für „was darf in der Sperrzeit laufen“ (None = keine Sperrzeit, sonst eine Menge
  von Titeln). `oeffenbar`, `leihen`, `uebersicht`, `einzeln` und `app_im_takt` richten sich danach; `_eng` merkt sich, ob die offene Seite
  schon die kleine Auswahl zeigt.
  `regeln.grenz_gruppe` sagt, womit zusammen die Tagesgrenze einer Serie zählt (Ordner „@s1“ oder die Serie selbst).
- 9.0.13: `/api/projekte/begleitung?id=` liefert einen Band-Song als rohe Proben (ffmpeg, mono, 32 kHz, 16 Bit). Fertiges liegt in
  `begleitung-cache/` (`Tonstudio.begleitungen_vorbereiten()`, nur im Leerlauf, neue Songs nach spätestens 15 Minuten).
  `werkzeuge/vorarbeit.py` rechnet beim Deploy am PC vor und legt es dorthin; ohne diese Hilfe macht es das Gerät allein. Nie ganze Lieder mit
  `decodeAudioData` im Browser auspacken. Geht der Seite am Pi 3 (32 Bit) der Speicher aus, endet ihr Prozess nicht, sondern dreht sich im
  Not-Aus-Befehl; `Kiosk.herzschlag()` erkennt das (keine Antwort und volle Rechenlast) und startet Chromium neu.
- 9.0.12: `system/systemd/` enthält zwei Drop-ins (Wächter `RuntimeWatchdogSec`, Journal auf der Karte), `install.sh` legt sie nach
  `/etc/systemd/`, `rollback.sh` nimmt sie zurück. `flugschreiber.py` schreibt alle 20 s nach `logs/geraet.log` (nur am Pi).
- 9.0.11: `web/js/videothek-reihen.js` stellt die Reihen der Startseite zusammen (jeder Titel höchstens zweimal), Themen, Szenenbild und
  Folgennamen ergänzt `medienarchiv.film_zusatz_ergaenzen()` im Hintergrund. `folgennamen.py` liest Staffel, Folge und Titel aus Dateinamen;
  `<ordner>/@staffel<N>` ist eine gedachte Staffel, wenn alle Folgen in einem Ordner liegen. `nachtmikro.py` misst nachts mit `parec`
  (startet nur `__main__`); misst es, sagt `/api/franzi/laerm` der Seite `an: false`, sonst misst wie früher der Browser. Bei einer Störung
  ruft `franzi_welt._nachts_laut()` die Seite `#nachtbitte` (start.js) und Telegram. Tests: `test_9011_nacht.py`, `test_909_serien_ordner.py`.
- 9.0.2: `medienscan.py` liest bis 8 Ebenen und 5000 Ordner, meldet `nicht_lesbar`/`unvollstaendig` und verwirft Freigaben nur,
  wenn ihre Quelle antwortet; `umgezogen()` + `videothek.umziehen()` nehmen Preise, Leihen und Stellen an den neuen Ort mit.
  Film-Pakete: `aktionen` in `videothek.json`, eine Buchung und je Film eine Leihe mit Anteil (`regeln.aufteilen`).
  `katalog.NEUER_ORT`/`Hub._bereiche_902` ordnen alte Bereichs-Wahlen einmalig neu. Tests: `test_902_videothek.py`, `test_902_ordnung.py`.
- 9.0.8: Film-Archiv und Serien. Eine Leihe trägt `weg`: leer = Wochenpaket, `archiv` = einzelner Film, `folge` = eine Folge, `ganz` = gekaufte
  Serie (keine Frist, keine `teile`; die Stelle steht wie im freien Archiv in `hoerbuch.json`). Folgen am Tag zählt `folgen_heute`. Einstellungen:
  `film_archiv` und `serien` in `videothek_regeln.VORGABE`. Tests: `test_908_serien_archiv.py`, `test_908_videothek_browser.py`.
- 9.0.9: Serien-Ordner. `einstellungen["serien_ordner"] = {"nr", "liste": [{"id": "s1", "name", "link", "tmdb", "sammlung"}]}`. `archiv.mit_serien()`
  hängt sie als benannte Quellen an den Film-Link („@s1 http://…“, `hoerbuch.benannte`), Pfade beginnen mit `@s1/`. Nummern werden nie neu vergeben.
  Regeln erben (`videothek_regeln._serie_werte`): ab Werk, Vorgabe `@s1`, Serie. `preis_art`/`je10`, `ganz_art`/`anteil`, `grenze`/`minuten`, dazu
  `serien_min`. Längen misst `Videothek.messen()` im Hintergrund. Eltern-Seite: `eltern-serien.js`, `POST /api/eltern/serien-ordner`.
  Tests: `test_909_serien_ordner.py`, `test_909_serien_browser.py`.
- 9.0.8: Fernseher-Ansicht. `/fernseher-ansicht` liefert `index.html` ohne Token an Eltern mit Probe-Cookie, `<html data-ansicht="1">` schaltet in
  `start.js` Schoner, Mikrofon, Profilwechsel und Sperren ab. POST wird nur bestätigt, `PROBE_NEIN` lehnt Ausleihen und Starten mit einem Satz ab.
- 9.0.8: `tests/passform.js` findet abgeschnittene und überstehende Texte auf jeder Seite.
- `web/js/youtube.js`, `video.js`, `hoerbuch.js`: eigene Player. 6.9.51: `video.js` ist eine Streaming-Seite (Titelbild,
  Reihen, Meine Liste, Staffeln/Folgen, Fortschritt je Titel, nächste Folge automatisch); 6.9.48: `musik.js` für die Kachel
  Musik (Alben, Lieblingslieder, Zufall/Wiederholen, ohne Schlaf-Timer; `musikQuelle`/`musikSpieler` nutzt auch die
  Musikbox bei Franzi), `spiele/tanzen.js` Schlag-Erkenner für Franzis Tanz (6.9.50).
- `web/js/weckklang.js` (6.6): Geräusche der Weckszenen Ostsee und Wald aus WebAudio (Rauschen, Filter, Oszillatoren), lauter werdend.
- `web/retro.html`: Platzhalter-Seite, falls Chromium während eines Spiels nicht beendet werden konnte.
- `web/fonts/emoji.ttf`: Ausschnitt aus Noto Color Emoji (das Gerät hat keine Emoji-Schrift). Nach neuen Emojis im Code
  `werkzeuge/emoji_schrift.py` ausführen.
- Animiert werden nur `transform` und `opacity`, kein `blur` (Pi 3).

Kein Framework, kein Build-Schritt: Die Dateien werden so ausgeliefert, wie sie im Repository liegen.

### Lernort (v9)

- **Weg einer Aufgabe:** `lernpakete/*.json` → `lernpaket.py` (Format, strenger Prüfer, `GERAET` = eine Bibliothek für alle) → `lernmuster.py`
  (Rechenaufgaben aus Mustern) → `lernen.py` (reine Logik je Person, `lernen.json`) → `lernen_anschluss.py` (`hub.lernort`: Rechte, Belohnung,
  Eltern) → Routen `/api/lernen…` und `/api/eltern/lernen`.
- **Paket:** `format, id, titel, fach, stufe (0–4 oder "jugend"), version, quelle, lizenz, stationen[]`. Station: `id, name, symbol, ziel, tipp`,
  dazu `aufgaben`, `muster`, `woerter` (Bild, englisch, deutsch) oder `texte` (Lesetext mit Fragen). `alt` nennt die Themen-Schlüssel aus 8.x.
  Arten: `wahl, zahl, strahl, uhr, finden, ordnen, legen, paare, sortieren, tippen`. Kennungen nie ändern: Der Lernstand hängt daran.
- **Neues Paket:** Datei ablegen, `test_lernpakete.py` laufen lassen (genau eine richtige Lösung, Rechnungen werden nachgerechnet), dann
  `werkzeuge/englisch_ton.py` für neue englische Wörter und `werkzeuge/emoji_schrift.py` für neue Bilder.
- **Regeln:** Station sitzt ab 4 Aufgaben mit 80 % am Tag, gekonnt nach 3 Tagen; Fehler kommen nach 1, 3, 7 und 16 Tagen wieder.
- **Diamanten** nur in `LernOrt._diamanten` (Konto mit Schlüssel, Tageshöchstwert der Eltern).
- **Umzug und Rückweg:** `lernstand.json` bleibt liegen und wird als Spiegel für 8.x weitergeschrieben (`test_lernstand_umzug.py` prüft beides mit
  dem Code von 8.0.317).
- **Oberfläche:** `spiele/lernen.js` (Übersicht, Karte, Statistik, Abzeichen, Truhe), `lern-runde.js`, `lern-aufgaben.js`, `lern-bilder.js`,
  `lern-sprechen.js`, `css/lernen.css`. Kinder sehen die Aufgaben auf der Tafel (`.szene`, Bilder aus `werkzeuge/lernszene.py`), die Stufen
  Jugend und Erwachsen ohne Szene (`.ruhig`). Eltern: `eltern-lernen.js`, Urkunde: `urkunde.html`.
- Rätsel-Türen im Labyrinth: `GET /api/lernen/raetsel`, ohne passende Pakete Einmaleins.

## 9 · Kiosk, Eingabe und RetroPie

**kiosk.py** läuft in der labwc-Sitzung des Kiosk-Benutzers. Es startet Chromium mit eigenem Profil, Kiosk-Schaltern
und `--remote-debugging-pipe`, holt Aufträge vom Server (Seite öffnen, Hinweis einblenden, Desktop-App, Bildschirmfoto
per `Page.captureScreenshot`) und meldet die aktuelle Adresse fürs Zeitkonto. Während RetroPie läuft, beendet es
Chromium (`Browser.close`) und startet es danach neu.

**labwc** hat eine eigene Kiosk-Konfiguration (`system/labwc/rc.xml`, `menu.xml`): keine Menüs und genau ein harmloses
Kürzel. Ohne jedes Kürzel lädt labwc seine Vorgaben, und dann öffnet Strg+Alt+T ein Terminal.
**Fenster (8.0.253):** Chromium wird beim Start eines Programms oder des Eltern-Desktops nie minimiert, sondern nur
„beiseite“ gelegt (normales kleines Fenster hinter dem maximierten Programm) und danach wieder auf Vollbild gestellt.
Unter Wayland darf sich ein Programm minimieren, aber nicht selbst wieder hervorholen (das darf nur labwc) – Chromium
blieb sonst unsichtbar (schwarzer Bildschirm, per `grim` am Gerät nachgewiesen). Programme werden beim Beenden nach 3 s
hart beendet (Tux Paint fängt SIGTERM ab). Der Versuch mit Firefox (8.0.252) ist seit v9 ganz entfernt.

**YouTube-Fenster (v9):** Im Kiosk-Chromium bricht jedes Video nach etwa 44 s mit Fehler 5 ab, in einem normalen
Chromium-Fenster nicht (am Gerät belegt, der entscheidende Unterschied ist offen). Deshalb:
- `youtube.js` zeigt nur noch die Listen und schickt Kachel, Kategorie und Eintrag an `POST /api/youtube/extern`.
- `youtube_fenster.py` prüft die Freigabe, baut die Abspielliste (Playlisten aufgeklappt, Reihenfolge der Eltern), merkt die Stelle
  je Profil (`youtube-stand.json`) und gibt `kiosk.py` den Auftrag `youtube`.
- `kiosk.youtube_befehl` startet das Fenster mit den Schaltern der bestandenen Probe. **Keine weiteren Schalter ergänzen**, ohne die
  Probe am Gerät zu wiederholen. Profil jedes Mal frisch in `youtube-fenster/`, Ausgaben in `logs/youtube-fenster.log`.
- Tasten: `eingabe.py` ist eine normale Tastatur, ihre Tasten landen im vordersten Fenster. Nichts steuert das Fenster fern.
- Die Seite fragt alle 2 s `GET /api/youtube/fenster` (Hinweise, Bewegungspause) und meldet Stand, Fehler und „zu“ per `POST` mit
  `X-FF-Profil`. Ihr Schlüssel gilt nur für diese Route und endet mit dem Fenster; der Kiosk-Token steht nie in der Seite.
- Geschlossen wird mit jedem Auftrag, der auch Programme beendet (Zeitende, Profilwechsel, Home, Wecker), mit `youtube_zu`, nach einem
  Absturz und beim Start des Kiosks (`youtube_reste` sucht das Profil in `/proc`).
- Der Player wird nie überdeckt. Hinweise stehen in einem Streifen darunter, in Pause und am Ende ist er ausgeblendet. Die durchsichtige
  Schicht gegen Klicks widerspricht den YouTube-Regeln (Links im Player dürfen nicht unbrauchbar werden); der Kinderschutz geht hier vor.

Seit 8.0.34 setzt `kiosk.py` beim Start eines Kiosk-Programms (App-Art „Programm“) zwischen den Markierungen
`KIOSK-PROGRAMM` eine Fensterregel für genau dieses Programm (Kennung = Programmname bzw. Flatpak-Kennung; maximiert,
ohne Titelleiste) und lädt labwc neu (`SIGHUP` an `LABWC_PID`). Endet das Programm, wird die Regel wieder entfernt –
der Eltern-Desktop bleibt unberührt.

**Freie Programme (8.0.245):** Kacheln mit `start = "programm:<id>"` startet der Server nie als freien Befehl. Er
schlägt das Programm in `programme.py` nach, prüft, ob es installiert ist, legt `programme/<id>/` im Datenordner an und
schickt `kiosk.py` den Auftrag `desktop` mit `programm` (argv, Ordner, Fensterkennungen). `kiosk.sandbox_befehl` baut
daraus einen bubblewrap-Aufruf: `/` nur lesend, `/home`, `/root`, `/media`, `/mnt`, `/boot`, `/tmp` leer, nur der eigene
Ordner beschreibbar (`HOME`), kein Netz (`--unshare-net`), eigener PID-Namensraum, nur Wayland-, X11-, PipeWire- und
Pulse-Socket durchgereicht, kein Sitzungs-D-Bus; Terminals, Dateimanager, Browser, `xdg-open`, `sudo`, `systemctl` sind
mit `/dev/null` überdeckt. Der Status meldet `app_extern: true`, solange ein Desktop-Programm läuft – dann gehören
Controller und Tastatur dem Programm (8.0.311; die Controller-Maus „FernsehFranzi Maus“ von 8.0.245 gibt es nicht mehr,
RetroArch hielt sie für die erste Maus und übersah das Touchpad). Das Feld `eingabe` der Kachel ist nur noch Kennzeichen.

**eingabe.py** läuft als root. Es liest CEC (ein `cec-client`), Controller und Tastatur-Sondertasten und schreibt auf
eine virtuelle Tastatur (uinput). Die Sondertasten einer Tastatur (Zurück → Esc, Home → F20, Suche → F21, Menü → F22)
legt `TastenUmleger` im Kernel um (`EVIOCSKEYCODE_V2`, je Gerät nach dem Auslesen der Belegung), damit Chromium sie nicht
selbst ausführt – aber nur, solange Franzis Seiten vorn sind. In RetroPie und Programmen bekommen sie ihre eigene
Belegung zurück (8.0.311; vorher legte eine hwdb-Datei sie fest und überall um). Nur USB- und
Bluetooth-Tastaturen zählen, nicht das CEC-Gerät „vc4-hdmi“ des Kernels.
CEC-Befehle des Servers (`standby`, `an`, `test`) holt eingabe.py mit dem Status ab. 6.1: Mit `pow 0` fragt es den
Zustand des Fernsehers ab; der Test (aus, 15 s, an) und das Wecken bei ausgeschaltetem Fernseher melden das Ergebnis an
`POST /api/geraet/cec-test` (nur mit Kiosk-Token). Der Server schaltet nachts nur in den Standby (`hub.nachts_aus`),
wenn kein Wecker in den nächsten 18 Stunden ansteht oder das Einschalten per CEC geprüft ist – sonst bleibt der
Nachthimmel. 6.8.6: Meldet der Server `fragen_host` (eine Seite wurde gerade gesperrt und „Mama/Papa fragen“ ist an),
schicken ROT, Controller-Y und die Suche-Taste der Tastatur `POST /api/frage` statt ihrer sonstigen Aufgabe.

**Joypad überall (8.0.273):**

- **Haltemarken:** `eingabe.py` `halte_spiel()` gilt in jedem Spiel der Startseite. Das heißt: `aktuell` beginnt mit `spiel-`, und es ist kein Web-Typ, nicht RetroPie und nicht der Maus-Modus. Dort schickt der Joypad vor einer neuen Richtung F16 und beim Loslassen F15, für alle vier Richtungen. In `HALTE_SPIELE` (Franzi hüpft, Franzi) bleibt es bei ← → plus F17.
- **Gemeinsamer Richtungszustand:** `spiele/kern.js` bietet `gehalten(t)`, `wiederholt()` und `beimLoslassen(fn)`. Der Zustand ist für Tastatur, Fernbedienung und Joypad gleich, sodass Spiele keinen eigenen keyup-Hörer brauchen.
- **Pause:** `takt()` kennt `pausierbar`. `start.js` ruft `pauseTaste()` bzw. `pauseEingabe()` auf, wenn ein Spiel P nicht selbst nimmt.
- **Hilfezeilen:** Ein MutationObserver auf `#overlay-wurzel` versieht neue Hilfezeilen mit Knöpfen (`gemeinsam.js` `tastenHilfe`/`padKnopf`). Die Knöpfe sind leere Spans mit `data-t`, ihr Name kommt per CSS `::before`, sodass `textContent` unverändert bleibt. `joypad.css` wird aus `start.js` eingebunden.
- **Keine Gamepad-API im Browser:** Alles läuft über den einen Besitzer `eingabe.py`.
- **Rechter Stick und LT/RT (8.0.278):** `rechte_achsen(g, ecodes)` erkennt XInput (Stick RX/RY, LT/RT = Z/RZ analog) oder DInput (Stick Z/RZ, LT/RT = BTN_TL2/TR2); ABS_BRAKE/ABS_GAS zählen auch als LT/RT. `Logik.pad_rechts()`: ← → = REWIND/FASTFORWARD, ↑ ↓ = Lautstärke, im Maus-Modus ↑ ↓ = Mausrad. LT/RT = PAGEUP/PAGEDOWN (Startseite: drei Reihen).
- **Pause mit Server-Uhr (8.0.278):** Ein Takt kann `beiPause(an)` setzen. Murmel und Rennen schicken damit `{"art": "pause", "an": …}` an `raum.py`. Dort friert `Spiel.jetzt()` während der Pause ein, und beim Weiterspielen verschieben sich `seit` und `sieger_seit` um die Pausendauer.

**Eltern-App als PWA (8.0.280):**

- **Dateien:** `web/eltern.webmanifest` (Kurzbefehle, `share_target` per GET mit `titel`/`text`/`link`), `web/eltern-sw.js` und `web/eltern-offline.html`. Die Symbole in `web/icons/app/` erzeugt `werkzeuge/app_icons.py` aus Franzis Bildteilen.
- **Service Worker:** Seiten kommen zuerst aus dem Netz, ohne Netz kommt die Offline-Seite. Die Oberfläche kommt ebenfalls zuerst aus dem Netz, damit nach einem Update nie alte und neue Module gemischt werden. `/api/` wird nie gespeichert.
- **`web/js/eltern-app.js`:** Registrierung, `beforeinstallprompt`, `setAppBadge` mit offenen Fragen und unbekannten Telegram-Kontakten, Karte „📲 Als App aufs Handy“ und Karte „Geteilt“.
- **Vertrautes HTTPS:** `tls.py` legt eine eigene CA an (`tls/ca.pem`, 10 Jahre, `nameConstraints` critical: Gerätename, `.local`, `localhost`, private IPv4-Netze). Das Geräte-Zertifikat stellt diese CA aus und erneuert es bei neuer IP (`tls/ip.txt`) oder wenn es noch ein altes, selbst ausgestelltes ist. `GET /fernsehfranzi-ca.crt` (Eltern-Port, nur mit HTTPS an) liefert die CA als DER.

**Band-Songs (8.0.281):**

- **Server:** `band_songs.py` speichert im Datenordner `band-songs/` (`songs.json` plus Aufnahmen, Dateityp nach Dateikopf). Ein Song ist `linie` (eine Kennung aus „Meine Songs“), `tempo`, `start` (Sekunde von Takt 0) und `einsaetze` (Takte).
- **Routen:** `GET /api/band-songs` (Fernseher), `GET /api/band-song-audio?id=` (mit Range), dazu für die Eltern `GET /api/eltern/band-songs` sowie `POST /api/eltern/band-song` (roher Körper, Angaben in der Adresse; ZIP-Paket mit `song.json`), `band-song-aendern` und `band-song-loeschen`.
- **Pakete (8.0.283):** Ein ZIP darf viele Songs enthalten (je Ordner `song.json` und Aufnahme), es gilt alles oder nichts. `werkzeuge/band_song_yue.py` baut Vorlagen für YuE2 und mit `--alle` das Extras-Paket aus `.local/band-songs/eingang/`.
- **Bühne:** `mitAufnahme()` legt die Linie an die Einsätze und füllt den Rest mit Pausen. `bandStarten()` spielt das `<audio>` über `MediaElementSource` mit drei Hochpässen bei 220 Hz. `los` ergibt sich aus der Abspielzeit der Aufnahme; der Ton-Check im Aufnahme-Modus prüft nur `hz < 260`.
- **Freischalten (8.0.284/285):** Normale Band-Songs bilden eine Reihe in Anlage-Reihenfolge: Der erste ist frei, jeder weitere ab ⭐⭐ (`BAND_FREI_STERNE`) beim Song davor. Die Sterne liegen in `localStorage` (`ff-bass-buehne`, Schlüssel `band-<id>@<stufe>`). Einsätze dürfen auf Viertel liegen (`16.5`).
- **Spaß-Fassungen (8.0.285):** `spass: true` (z. B. Stil-Varianten wie NDH oder Metal) steht außerhalb der Reihe und ist frei ab ⭐⭐ beim normalen Song derselben Linie. Sie startet direkt auf „Leicht“, `spassErgebnis()` zeigt keine Sterne und speichert nichts.
- **Liederbox (8.0.285):** In Franzis Zimmer kommen Band-Songs als Kategorie „🤘 Band-Songs“ dazu, aber erst auf Stufe 5 (alle Routine-Lieder frei), dann einer je `LIEDERBOX_BAND_JE` (5) gezählte Lieder: `liederbox_info(z, band)` → `band_frei`. Sie spielen über ihre Audio-Adresse (`pfad` „band:<url>“, `merken: false`).
- **Werkzeug (8.0.285):** `--alle` erkennt die Melodie selbst (Ordner im falschen Lied werden gemeldet und umgeordnet). Liegen die Strophen nicht auf vollen Takten, sucht es ein Tempo in der Nähe, bei dem sie es tun; den Schlagbeginn bestimmen weiter die Anschläge. Varianten in Klammern werden zu Spaß-Fassungen, `privat.txt` hält einen Ordner aus dem weitergebbaren Paket heraus. Es entstehen `FernsehFranzi-Bandsongs.zip` (zum Weitergeben) und `FernsehFranzi-Bandsongs-Familie.zip`.

**Sprachsteuerung (8.0.286):**

- **Ablauf:** Sprechtaste (eingabe.py: BACK kurz allein → F8; Tastatur F8; 8.0.302: Fernbedienung 0, sofern das offene Spiel die Ziffer nicht selbst nimmt) → `sprache.js` nimmt mit `AudioContext({sampleRate: 16000})` und ScriptProcessor auf (Ende bei 0,9 s Stille, höchstens 6 s) → `POST /api/hoeren?art=befehl|janein` (rohes PCM s16le) → `hoeren.py` baut die Wortliste (Befehle + Kachelnamen aus `kacheln()` bzw. Ja/Nein) und deutet das Ergebnis → Aktion zurück (`taste`, `oeffne`, `startseite`, `lautstaerke`, `uhrzeit`, `restzeit`, `hilfe`, `hallo`, `antwort`). `start.js` führt Tasten als synthetisches `keydown` aus (gleicher Weg wie die Fernbedienung).
- **Erkennung:** `hoeren_dienst.py` läuft im eigenen venv (`<daten>/sprache/venv`, nur vosk) mit dem Modell `<daten>/sprache/modell`; Protokoll: JSON-Zeile plus PCM über stdin, JSON-Zeile zurück. Wörter, die das Modell nicht kennt, werden aus der Wortliste genommen und dem Elternbereich gemeldet. `Hoeren` startet den Prozess bei Bedarf, beendet ihn nach `LEERLAUF_S`, startet nach einem Absturz neu. Tests nutzen `tests/hoeren_attrappe.py` (gleiches Protokoll).
- **Spiele:** bekommen `api.hoere(art)` und `api.janein(frage)`; ein offenes Spiel kann mit `sprechTaste()` die Sprechtaste selbst übernehmen.

**Demo für Besucher (8.0.306):** `werkzeuge/demo_bauen.py` → `.local/demo/fernsehfranzi-demo/` (statisch). Beispiel-Hub (`demo_hub`: Mia, nur `DEMO_KACHELN`, feste Uhrzeit 15:30 gegen die Schul-Sperre), Playwright klickt Kacheln (vor jeder `hub.zurueck()`, sonst 409) und alle Eltern-Bereiche durch, `/api`-Antworten → `demo/demo-daten.json` (Schlüssel „METHODE /api/pfad?abfrage“ ohne `t`/`v`/`_`). `werkzeuge/demo/demo-shim.js` ersetzt `fetch`, `EventSource`, `Audio` und den Service Worker; Eltern-POSTs nur Anmelden und `spielzimmer` (Kacheln aus/an, localStorage `ff-demo-aus`), Mein Tag abhaken lokal (`ff-demo-meintag`). `--basis` schreibt feste Pfade (`/bilder/` …) um, nie die Schlüssel. Neue Kachel in der Demo = `DEMO_KACHELN` ergänzen und neu bauen.

**Telegram: Eltern-Bot, Umfrage, Wochenbild (8.0.305):** Zweiter Token `telegram.eltern_token` → eigener Abruf-Thread `_schleife_eltern` (nur Eltern; Knöpfe und Befehle, sonst Hinweis). Welcher Bot spricht, steht thread-lokal in `Telegram._kanal.eltern` (`_token()` wählt danach) - Hintergrund-Threads für Meldungen/Knöpfe/Ton/Wochenbild laufen über `_ueber_eltern_bot()`. Mit Eltern-Bot setzt der Familien-Bot kein Befehlsmenü. `/umfrage Frage | A | B` → `Hub.umfrage_stellen` (Meldung mit `umfrage`, bleibt stehen) → TV `zeigeUmfrage` → `POST /api/umfrage` → `umfrage_antworten` (abschliessen bei allen Eltern). `bericht_bild.py`: PNG 1080×1350 mit PIL (fehlt PIL: Text).

**E-Mail fürs Kind (8.0.304):** `post.py`. Konto in `<daten>/post-konto.json` (0600, Passwort nie an den Browser, nicht in der Sicherung), Kontakte und Mails in `post.json` (in der Sicherung), Bilder in `<daten>/post/`.
- **Abruf:** `Hub._post_takt` startet alle `ABRUF_S` (5 min) einen Hintergrund-Thread: IMAP über TLS, `select(readonly=True)`, `BODY.PEEK[]`, ab der letzten UID (neu bei geänderter UIDVALIDITY, erstes Mal nur die neuesten `ABRUF_JE`). Mails von Nicht-Kontakten: Status `unbekannt`, nur Elternbereich, Telegram-Knöpfe `p:<id>:j|n` (Absender freigeben / löschen). HTML wird nur als Text gezeigt, Zitate alter Mails fallen für das Kind weg, nur Bild-Anhänge werden gespeichert.
- **Senden:** Das Kind schreibt im Postfach (siehe „Postfach“ unten) oder teilt aus Malen/Fotoalbum (`/api/bild/teilen` mit `chat: "mail:…"`). Jede Mail wartet (`wartet`); Eltern geben im Elternbereich (Familie & Fotos → Postfach: Text/Betreff ändern, Bild entfernen) oder per Telegram `m:<id>:s|n` frei. SMTP 465 = TLS, sonst STARTTLS. Fehler → Status `fehler`, nochmal senden möglich.

**Postfach und Benachrichtigungs-Center (v9, P18):** `briefkasten.py` (`Hub.briefkasten`) setzt E-Mail (`post.py`), Telegram, Familie und Umfragen je Person zu Unterhaltungen zusammen; eigene Daten hat es nur für Entwürfe. Zwei Orte: Was ein Mensch geschrieben hat (`eingang.NACHRICHTEN`), steht im Postfach, alles andere im Center, gruppiert nach `eingang.GRUPPEN`. Neue Art = dort eintragen.
- **Zähler:** `status.eingang.nachrichten` (Marke `#post-marke`) und `status.eingang.benachrichtigungen` (`#glocke`). Wartende Freundes-Nachrichten in der Sperrzeit zählen mit.
- **Fernseher:** `spiele/nachrichten.js` (Fächer, Liste, Lesebereich), `postfach-schreiben.js` (Kopie in `localStorage` bei jeder Änderung, Entwurf auf dem Server nach 1,5 s Pause), `schreibtastatur.js` (Bildschirmtastatur, echte Tastatur, Diktat), `postfach-beigaben.js` (Sticker, Sprache, Foto, Reaktion), `postfach-klein.js` (Stufe „klein“: große Bilder, Vorlesen, kein freies Schreiben). Center: `mitteilungen.js`, geöffnet mit F9, Menü-Taste, Glocke, Fernbedienung (Funktion `meldungen`, vorbelegt 0x35) oder Controller BACK + Y. In Retro und fremden Programmen kommt keine dieser Tasten an.
- **Neue Adresse:** `post.verfassen` prüft Adresse und Betreff gegen eingeschleuste Kopfzeilen. Die Mail wartet immer; `post_freigeben(…, kontakt={name, symbol})` macht die Adresse erst mit dem Ja zum Kontakt. Ohne `kontakt` wird an Unbekannte nie gesendet. Ablehnen kann die Adresse sperren.
- **Vereinbarung:** `regeln {freigabe: jede|neue, einsicht: alles|absender}`. Lockern geht nur bei „jugend“ und „erwachsen“, Vorgabe ist streng. `briefkasten.fuer_eltern` und `faden` lassen weg, was nicht vereinbart ist; am Fernseher steht dasselbe unter „Wer liest mit?“.
- **Eltern-Seite:** `eltern-postfach.js` (`#familie/post`), Konto in `eltern-post.js`. Die Seite lädt `bausteine.js` und `postfach-teile.js` mit; was das Heimnetz bekommt, steht in `LanHandler.statisch`.
- **Ausprobieren:** Im Probelauf der Eltern-Seite antwortet `postfach_beispiel.py` mit erfundenen Nachrichten; echte Nachrichten, Entwürfe und Hinweistexte gehen nie hinaus (`probe()` in `web.py`).
- **Rückfragen „Für wen ist das?“** aus Telegram (`telegram.offene_fragen`) stehen in `fuer_eltern` als `fragen` und oben bei den Freigaben.
- **Fremde Mails:** immer nur Text. Kein HTML, keine Bilder aus dem Netz, keine anklickbaren Links.
- Diktat: `POST /api/hoeren?art=diktat`, freier Text statt Befehle; der Wortlaut steht nicht im Protokoll.

**Mit Franzi reden (8.0.287):** `franzi-gespraech.js` baut den Plan (Stimmung, Lage aus `d.gespraech` = laufende Routine/geschafft/Stunde, Musik, zwei Fragen aus `FRAGEN` ohne Antwort in `d.kennt`). In `franzi.js` steht der Ablauf (`redenStart`, `antworte`, `redenEnde`). Antworten mit `merk` gehen an `/api/franzi/tun` (`aktion: antwort`, `frage`, `wert`) → `franzi.gespraech_antwort` (`kennt`, höchstens 120), das Ende an `aktion: reden` → `franzi.geredet`. Mit Sprachsteuerung hört die App nach jeder Frage von selbst `api.janein()`; die Sprechtaste geht über `sprechTaste()` an das Gespräch.

**Telegram-Knöpfe (8.0.288):** `melde_eltern(art, text, knoepfe=[[(Text, Daten)]], schluessel=…)` schickt InlineKeyboards und merkt sich je Schlüssel die `(chat_id, message_id)` aller Eltern (nur im Speicher, höchstens 40). `abschliessen(schluessel, text)` ändert sie per `editMessageText` (ohne Knöpfe). Klicks kommen als `callback_query` in `_schleife` → `knopf()` (nur Eltern-Kontakte, Absender zählt) → `knopf_ausfuehren()` mit Daten `z:15|30|0`, `f:<nr>:j|n`, `a:<nr>:j|n`, `k:<chat>:l|i`, `j:pause|ende|plus|nacht|frei`; die Antwort geht über `answerCallbackQuery`. Beim Start setzt `menue_setzen()` das Befehlsmenü: leer für alle, voll je Eltern-Chat. `/erinnern` legt `erinnern` im Verlauf ab; `tick()` zeigt fällige als Nachricht am Fernseher.

**Kalender (8.0.289):** `kalender.py` speichert eigene Einträge in `<daten>/kalender.json` (Eltern und Kind, `von`), `tage()` setzt alle Quellen für einen Zeitraum zusammen (Wiederholungen wöchentlich/jährlich, 29.2. → 28.2., Alter bei Geburtstagen, Feiertage über `ferien.feiertage`, Ferien aus `regeln["ferien"]`, Schultermine, `FESTE`). `countdowns()` für die Vorfreude, `faellig()` für Erinnerungen (Hub: `_kalender_takt`, je Schlüssel einmal am Tag). Fernseher: `GET /api/kalender?monat=`, `POST /api/kalender/eintrag|loeschen` (Kind: höchstens `KIND_MAX`, nur eigene löschen); Eltern: `/api/eltern/kalender`, `kalender-loeschen`; Einstellung `kalender` (`kind_eintragen`, `melden`). App: `web/js/spiele/kalender.js`, Eltern: `eltern-kalender.js`.

**Ansichten (8.0.290):** `design.AKTIV = ("konsole", "studio")` - nur diese zeigt die Startseite (`designZeigen(…, ansicht)` in start.js setzt `body[data-ansicht]`). Studio: `web/js/studio.js` beobachtet das Attribut und hängt bei Studio das Cockpit `<aside id="studio">` an `main` (Kalender, Mein Tag, alle 5 min neu; Uhr alle 15 s); Aufbau rein per CSS (`body[data-ansicht="studio"]` in start.css, Raster mit zwei Spalten, ohne Weichzeichner für den Pi 3). `migration_80290` nimmt Studio einmal dazu, wenn eine gespeicherte Auswahl genau die alten drei Ansichten enthielt.

**Karaoke mit Band-Songs (8.0.291):** Band-Songs haben ein Feld `text` (Strophen durch Leerzeile). `band_songs.karaoke_marken(song, takte)` macht daraus Text und Marken (Sekunde je Zeile; Strophe i am Einsatz i, Zeilen gleichmäßig über `takte` der Linie). `Hub.band_karaoke()` liefert sie im Format der Klassenkiste-Lieder (`id` „band-…“, `url` = Audio des Band-Songs); `karaoke_liste()` setzt sie vor die Klassenkiste-Lieder. Die Karaoke-Kachel ist da, wenn die Klassenkiste eingerichtet ist oder ein Band-Song Text hat.

**Franzis Stimme (8.0.292):** `stimme.py` nutzt `<daten>/piper/piper/piper` mit der ersten Stimme in `<daten>/piper/de/*.onnx`. `GET /api/stimme?text=` liefert die WAV (erzeugt bei Bedarf, Zwischenspeicher `<daten>/franzi-stimme/<sha1>.wav`), `POST /api/stimme/vorab` bereitet Sätze im Hintergrund vor (ein Piper-Aufruf nach dem anderen). Schalter `sprache.franzi_stimme` (ab Werk an, wirkt nur mit Stimme). Im Fernseher: `sage(text)` in sprache.js (Versprechen bis Ende), im Gespräch vor `api.janein()`.

**Reaktionen (8.0.293):** Eingehende Telegram-Nachrichten merken ihre `message_id` im Verlauf (`mid`). `POST /api/telegram/reaktion {chat, emoji}` → `Telegram.reagieren()` (nur `REAKTIONEN`, nur schreibbare Kontakte, letzte Nachricht mit `mid`) → `setMessageReaction`; die Reaktion steht im Verlauf (`reaktion`).

**Mein Liederbuch (8.0.294):** `liederbuch.py` speichert eigene Texte des Kindes zu Band-Songs (`<daten>/liederbuch.json`, Feld `band`). `Hub.band_karaoke()` setzt sie als „📝 …“ (id „lb-…“, `eigen`, `eigen_titel`) vor die Band-Songs; Zeitmarken wie bei den Band-Songs (`karaoke_marken` mit dem eigenen Text). `GET /api/karaoke?quelle=band` liefert nur diese (schnell, ohne Klassenkiste). Neues Lied → Telegram-Art `kreativ`.

**Auftritte (8.0.295):** karaoke.js mischt nach dem Mikro-Start die Musik (`createMediaElementSource` am `<audio>`, weiter zu den Lautsprechern) und das Mikro in eine `MediaStreamDestination` und nimmt sie mit `MediaRecorder` (WebM/Opus, 64 kbit/s) auf. `POST /api/auftritt?titel=&sekunden=` (roh) → `Hub.auftritt_speichern` (WebM → OGG per `system.als_ogg`) → `auftritte.py` (`<daten>/auftritte/`, höchstens 12) → `Telegram.sende_eltern_ton("kreativ", …)` (sendVoice). `GET /api/auftritte`, `/api/auftritt-audio?id=`, `POST /api/auftritt/loeschen`. Sicherung: `kalender.json`, `liederbuch.json` dazu.

**RetroPie** läuft als `fernsehfranzi-retropie.service` auf tty8 mit echtem Terminal (`TTYPath`, `StandardInput=tty-force`).
EmulationStation ist im Kiosk-Modus, RetroArch ebenfalls (`kiosk_mode_enable`). Der Server spricht mit RetroArch über
dessen Netzwerkbefehle (`SHOW_MSG`, `SAVE_STATE`, `QUIT`) für Zeitwarnungen und sicheres Beenden.
`system/retroarch/n64-pi3.cfg` enthält sparsame N64-Einstellungen. `werkzeuge/retro_erweitern.sh` installiert C64 und
Amiga nach und richtet Kickstarts, C64-Tasten und CD32-Abbilder ein (`make retro-*`, `make amiga-bibliothek`).
`werkzeuge/scummvm_einrichten.sh` (8.0.310, `make scummvm-*`) installiert lr-scummvm und legt je Spielordner eine
Startdatei `<Spielname>.svm` an: EmulationStation zeigt für scummvm nur `.svm`/`.sh`, der Kern erkennt das Spiel aus
dem Ordner einer Datei, die nicht auf `.scummvm` endet. Der Ordner wird nicht umbenannt, weil `retro.lese_katalog`
Dateien (eine Ebene tief) listet – so haben EmulationStation und der Retro-Bereich denselben Pfad. Eine eigene
Tastenbelegung gibt es nicht (mehr): die zwei Zeilen `scummvm_mapper_a/b` von 8.0.310 entfernt das Skript.

**Scraper:** `fernsehfranzi-scraper.service` (oneshot, Kiosk-Benutzer) ordnet ROM-Dateinamen den Namen der
libretro-thumbnails zu (mit und ohne Artikel, ohne Klammerzusätze), lädt fehlende Bilder und ergänzt die
`gamelist.xml`, ohne Gespielt-Zähler, Favoriten oder eigene Namen anzutasten. Er startet nie, während RetroPie läuft.
Status: `scraper.json` im Datenordner.

### Runde vor 8.1 (8.0.307)

**Weniger Störendes am Fernseher (8.0.307, B1–B4):** Die Geschichte des Tages öffnet sich nicht mehr von selbst; sie ist der erste Eintrag im Zimmer (`franzi.js` `z.geschichteAuf`, ← → wählt, STOP = später). Schreck-Wache ab Werk aus (`franzi.VORGABE["schreck"] = False`). Höchstens eine Blase: `hinweis()` und `sprachBlase()` verdrängen Franzis Kopf-Blase, `spruchFaellig()` wartet, solange eine Meldung/ein Hinweis/die Sprech-Blase steht. Neuigkeiten je Satz nur einmal (`FranziWelt._neues_gesagt`/`_neues_merken`, `<daten>/franzi-neues.json`, `sprueche.kandidaten` filtert `lage["schon_gesagt"]`). Mein Tag öffnet sich nach STOP 15 Minuten nicht von selbst (`zustand.meintagZu`, `MEINTAG_RUHE_MS`).

**Startseite, Franzi, Mein Tag (8.0.307):** Studio-Cockpit: „Als Nächstes“ (nächster Termin, wenn heute/morgen nichts ist) und „Post für dich“ (ungelesene Telegram-/Mail-Gespräche). Kachelnamen in „Zuletzt“ und Bereichen zweizeilig (`tv-final.css`, line-clamp). Franzis Werte als kompakte Zeile (`.fz-werte.kompakt`). `meintag.heute()` liefert `serie` (Tage am Stück mit geschaffter Liste, heute zählt erst, wenn geschafft) und `wochen_tage` (Mo–So) → `serieZeile()` in `meintag.js`. Eltern: „🏖️ Ferien-Variante anlegen“ kopiert eine Liste (`wann: ferien`) und stellt das Original auf `schule`.

**Gute Nacht (v9):** Die Frage nach der Hörzeit zeigt bei „Weiter, wo du warst“ Cover, Buch, Titel und Stelle. Der Player schickt jetzt die Länge mit (`dauer` in `POST /api/hoerbuch/stand`). Ein fertig gehörter Titel (letzte 5 s, im letzten Titel des Ordners die letzte Minute) führt zum nächsten, nach dem letzten zum ersten. Ausblenden: `soll()` in `hoerbuch.js` berechnet die Lautstärke aus der restlichen Hörzeit (letzte 60 s, höchstens ein Fünftel), auch beim Titelwechsel. `schlaf_laenger` in `/api/hoerbuch/liste` = heute gilt die längere Zeit vor freien Tagen.

**Franzis Welt (v9):** `begruessung()` und `vorschlaege()` in `welt.js` sind reine Funktionen (Uhrzeit, Kalender, Routinen, neue Post, zuletzt gespielt). Unter den Türen steht das normale Menü `.wege`: jeder nicht leere Bereich ohne eigene Tür. Neue Bereiche aus `BEREICHE` erscheinen dort von selbst. Der Briefkasten in der Wohnung zeigt die Zahl neuer Nachrichten.

**Spiele-Bibliothek (v9):** `web/js/spielebibliothek.js` macht aus `/api/apps`, `/api/startseite` (`gespielt` = letzte Stunde je Spiel, aus `nutzung.json`) und `/api/retro/bereich` (`zweit` = Retro-Spiele für zwei) die Kacheln, `startseite.js` zeichnet sie (`data-art="bib"`). Was ein eigenes Spiel kann (zu zweit, kurz, Titelbild), steht oben in der Datei. Titelbilder: `web/bilder/start/spiele/<Kennung>.jpg`, 480 × 270. Gestartet wird immer über `oeffne()`.

**Gute Nacht, Kalender, Wecker (8.0.307):** `familie.hoerbuch.schlaf_max_min_frei` = längster Sleep-Timer vor freien Tagen (`Medienarchiv.morgen_frei`: Sa/So oder Ferien morgen; nach Mitternacht zählt der Abend). Einschlaf-Protokoll `<daten>/schlaf.json` (je Nacht `start` = Gute Nacht spielt, `ende` = Sleep-Timer abgelaufen; 17–6 Uhr; 30 Nächte) → `GET /api/eltern/schlaf`. „Weiterhören“ zeigt Hörbuch, Titel und „12:34 von 45:00“. Kalender: `kalender.kind_geburtstag()` aus der Franzi-Einstellung „Geburtstag“ (ohne Alter, keine Kalender-Meldung – Franzi gratuliert), `geschenk_faellig()` 7 und 1 Tag vor Geburtstagen ab 9 Uhr → Telegram-Art „kalender“, gemerkt in `<daten>/kalender-erinnert.json`; Schalter `kalender.geschenk`. Wecker: `wecker.ferien_aus` (in Ferien/an freien Tagen klingelt kein Wecker, auch keiner vom Kind) und `wecker.kind_darf`; `Weckerverwaltung.wecker_liste_setzen` lehnt Änderungen vom Fernseher ab, wenn der Wecker aus ist oder das Kind nicht stellen darf, und behält `wann`/`aus_am` der Eltern.

**Elternbereich neu geordnet (8.0.307, C1–C8):** Belohnungen = „💎 Diamanten, Level & Aufgaben“ + „🎟️ Gutscheine & Sticker“ (Shop bei Franzi); „🧪 Ausprobieren“ (Apps im Browser, am TV auslösen, Franzi ansehen) und „Ordner & Quellen“ nur in „Erweitert“ (`ERWEITERT`); Franzi hüpft in einem Bereich; „🖌️ Eigene Bilder“ (alle Bild-Plätze inkl. Bass) unter „Aussehen & Bilder“ (Reiter „Eigene Bilder“ entfällt); „📡 Extras aus dem Netz“ = Wetter + Kinder-News + Netzwerk/Radar; „Zeiten & Verlauf“ in „Listen (Routinen)“. Alte Adressen leitet `ALTE_SEITEN` weiter.

**Listen der Eltern-Seite (9.0):** ein Satz Regeln am Ende von `eltern.css`, keine Sonderregel je Seite. `.eh-liste` > `.eh-eintrag` = einzeilig mit Trennlinie (`--trenn`), das × als letztes Kind steht rechts. `.eh-eintrag.spalte` = mehrzeilig: eigene Karte, das **erste Kind wird das Kopfband** – dort Name/Nummer und × hinein (`.eh-reihe.eng` oder `<b>`). Aufklappbar: `details.eh-mt-gruppe`, `.eh-shop-gruppe`, `.eh-app` mit `summary` als Kopfband. Im Eintrag gibt es nur die schwache Linie `--trenn-innen`; eine Liste im Eintrag wird eingerückt und wechselt die Fläche (`--block-hier`). Test: `tests/test_v9_eltern_listen.py`.

**Aufräumen 8.1 (Kacheln):** `server/fernsehfranzi/aufraeumen.py` kennt die entfernten Kacheln (`ENTFERNT`, Name bleibt für
die Statistik), die zusammengelegten (`ZUSAMMEN`: Gutschein und Sticker → `spiel-konto`) und die Netz-Kacheln, die ab Werk
aus sind (`AB_WERK_AUS`, je eigener Schalter mit Vorgabe aus). `migriere(einst)` läuft beim Start (idempotent, protokolliert):
Einstellungen entfernter Kacheln weg, Lieblinge/`kachel_reihenfolge` umgeschrieben, „Mein Konto“ bleibt an, wenn Gutschein oder
Sticker an war; `Hub.zuletzt()` bildet alte IDs ab. `franzi.ERSTATTEN` + `Hub._spiele_erstatten()` geben gekaufte, entfernte
Shop-Spiele als Diamanten zurück (nur Kontostand, nicht „verdient“; Nachricht ans Kind; beide Dateien sofort geschrieben).
SPIELZIMMER-Einträge mit `nur_franzi` (Stimm-Spiele) zählen wie Kacheln (Zeitkonto, Statistik), erscheinen aber nie auf der
Startseite. „Mein Konto“ (`web/js/spiele/konto.js`) und „Mein Tag“ beginnen seit 9.1 mit einer Übersicht aus Karten
(`web/js/spiele/uebersicht.js`, STOP = eine Ebene zurück; Text auf den Kacheln: `Hub._kachel_stand`). Musik-Shop: `musikshop.py` (Oberfläche seit 9.2 im gemeinsamen Shop). 9.1.1: Hörbuch-Shop = Unterklasse `Hoerbuchshop` (App `gute-nacht`, eigene Sammlung `hoerbuchshop.json`, Einstellungen `hoerbuch_an`, `hoerbuch`, `hoerbuecher` in `musikshop`); Katalog aus `medienscan.hoerbuecher_scannen` (große Dateien = je eine Folge), höchstens einmal am Tag. Alle Routen `/api/musikshop…` und `/api/eltern/musikshop…` nehmen `art=hoerbuch`. Solange nichts eingelesen ist, bleibt alles frei. Eltern-Seite: `eltern-musikshop.js`. Stöbern: `GET /api/musikshop/alben?kat=&b=`; Kategorien rechnet `musikstile.py` aus `stile` je Album (MusicBrainz-Genres, `medienarchiv.musik_stile_ergaenzen` holt sie im Hintergrund nach). Die Kachel Gute Nacht trägt `in_musik`, solange die Musik-Kachel frei ist; `GET /api/mein-konto`
liefert dazu `diamanten` (`_konto_diamanten`: Stand, Level-Fortschritt, Verlauf aus dem Sterne-Protokoll, Tausch), `sticker`,
`motivation` und je Tag `diamanten`/`lernen`. Witze: `witze.py` (eingebaute + `inhalte.witze` der Eltern), `GET /api/witze`,
Franzis Zimmer `witzWeiter()`. Handy-Spiele: `raum.BallDuell` (Gewinner bleibt, Stufe 1 mit Fernseher, 2 nur Handys) und
`raum.SternenAbwehr` (Wellen aus der Saat), Tafeln in `web/js/spiele/handy-duelle.js` (wie die Murmel-Tafel: rechnet am
Fernseher, meldet `tor`/`treffer`/`welle`/`gelandet`). Gewinnt „tv“ ein Handy-Spiel allein, gibt `Spielraum._sieg_melden` den
Erfolg `duell`. Sticker-IDs entfernter Spiele bleiben (gesammelte behalten ihr Datum) und hängen an anderen `ERFOLGE`.
9.1.2: `raum.FranziGuckt` (auf Murmel aufgebaut, `steuerung` „schuetteln“: x = Kraft 0..1) und `raum.WackelFloss` (alle zusammen),
Tafeln in `web/js/spiele/handy-bewegung.js`. Der Bewegungssensor steckt in `mitspielen.js` (`sensorAn`): Es zählt, ob Werte ankommen, nie
nur die Antwort des Browsers; das Ergebnis geht an `POST /api/raum/sensor` (Lobby und Protokoll). Rückmeldung ans Handy:
Tafel → `tv_aktion {"art": "signal"}` → `Raum.signal` → Antwort auf den nächsten Lenkwert → `spuere()`. `RaumHandler` spricht HTTP/1.1
(offene Verbindung), nach Fehlern schließt er sie.

### Shop und große Spiele (9.2)

`laden.py` sammelt die Regale für `web/js/spiele/shop.js` (Kachel `spiel-shop`) und „Meine Sachen“; Preise, Besitz und Bezahlen bleiben bei `videothek.py`, `musikshop.py`
und `retroshop.py`. Ist der Spiele-Shop an, sperrt der Server den Start des RetroPie-Menüs und jedes Spiels, das dem Kind nicht gehört – verstecken allein genügt nicht.
Gemeinsame Regal-Bausteine: `web/js/regal.js`.

Zauberstift, Modeatelier, Inselreise und Tierrettung teilen sich `abenteuer.py` (Spielstand je Person in `abenteuer.json`, Meilensteine zählen genau einmal, gemalte Mode als PNG in
`atelier/`) und `web/js/spiele/abenteuer.js` (Spielstand, Feier, Malfläche für Stift, Maus und Pfeile). Regeln ohne Bildschirm liegen in `*-welt.js` und werden mit Node geprüft:
`probe()` beweist, dass jedes Zauberstift-Rätsel lösbar ist. Mitbringsel stehen in `franzi.NUR_SPIEL` und sind nie zu kaufen. `DING_APP` in `franzi-daten.js` sagt, welche App ein Gegenstand
beim Anfassen öffnet. Zeichnungen: `werkzeuge/spielgrafik.py bilder` und `werkzeuge/dinge_zeichnen.py`.

### Schatzkiste, Fit, Tournee, Timer (9.3)

- `schatzkiste.py` (Post, Zeitkapseln, Eltern-Briefe), `ueberraschungen.py` (52 Wochen- und zehn Festbriefe), `jahrbuch.py` (sammelt aus den vorhandenen Ständen, sichert das Jahr am Ende);
  Browser: `schatzkiste.js`, `zeitkapsel.js`, `jahrbuch.js`. Eltern sehen von einer Kapsel nur Name und Datum.
- `fit.py`, `fit.js`, `fit-daten.js` (Übungen als Gelenkwinkel), `fit-figur.js` (Franzi mit Kleidung auf einer Leinwand). Regel: keine Kalorien, kein Gewicht, keine Verbote.
- `tournee.py` zählt Fans je zu Ende gespieltem Song. `kurzzeit.py` und `web/js/kurzzeit.js` sind der Timer; er gehört dem Gerät. `zeittausch.py` ist Diamanten gegen Zeit.
- Ziele aller Spiele stehen in `abenteuer.MEILENSTEINE` und `AUS_ERFOLG`; `tagesmass.js` begrenzt Neues je Tag.
- Leinwände gibt `flaechen()` in `abenteuer.js` beim Schließen sofort frei. Ohne das füllt sich der Grafikspeicher des Pi, und Bilder fehlen.

`fangen.js` hat keine Kachel mehr, nur `korbRunde()` für Franzis Füttern; das Bild-Set „korb“ ist weg (Funkeln/Zusammenstoß
jetzt im Set „fuettern“).

**Mein Musikstudio (8.1):** `musikstudio.py` (Teile `TEILE`, `STUDIO_ID`, Sprechnamen, „Meine Musik“ `eintraege()`, Löschen-Bitten
in `<daten>/musik-bitten.json`). Kachel `spiel-musikstudio`; `Hub.kacheln()` markiert Bass-Abenteuer/Karaoke/Tonstudio mit
`im_studio` (nur solange das Studio an ist) und gibt Studio und Teilen `sprachnamen` (→ `hoeren._kachel_namen`). `start.js` zeigt
`im_studio`-Kacheln nicht (Lieblinge/„Zuletzt“ → Studio), behält sie aber in `zustand.alle` (Sprache, Deep-Link). Deep-Links mit
Ziel: `#spiel-<id>/<ziel>` → `api.start` (z. B. `songbuch`, Karaoke `dichten`). `web/js/spiele/musikstudio.js` öffnet die Teile in
seinem Overlay: `POST /api/start {innen: true}` (Zeit je Teil, nicht unter „Zuletzt“), Rückkehr mit `/api/ort`; der Teil bekommt
`api.imStudio` und ein eigenes `api.schliessen` (= zurück ins Studio). „Meine Musik“: `GET /api/meine-musik`,
`POST /api/meine-musik/bitte` (Telegram-Knöpfe `x:<nr>:j|n`), Eltern `GET /api/eltern/meine-musik`, `POST /api/eltern/meine-musik-bitte
{nr, ja}` → `Hub.meine_musik_entscheiden` (Takt in einem großen Lied: Bitte bleibt offen). Abspielen ohne Leerlauf-Takt (`<audio>`
bzw. `liedbastler.folgeAbspielen`, erst bei Bedarf geladen). Gemeinsame Karten: `spiele/musik-karten.js` (`kartenMenue`,
`sagtZeile`), Ton-Baukasten `spiele/bass-klang.js` (`ctx`, `zupfe`; früher `bass.js`). **Songbuch:** `spiele/songbuch.js` im
Bass-Abenteuer (Karte „📖 Songbuch“); Seiten öffnet `Hub._songbuch_oeffnen` (zählt als `spiel-bassabenteuer`), `zurueck()` springt
über `songbuch_anker()` nach `#spiel-musikstudio/songbuch` bzw. `#spiel-bassabenteuer/songbuch` (beide in `kiosk.ANKER_ZURUECK`).
Daten unverändert in `einstellungen.bass` und `familie.bass_bibliotheken`. Die Musik-Akademie (`spiel-bass`, `bass.js`,
`spiele/musik.js`) ist entfernt; `Hub._musikstudio_migrieren` und `franzi.ALTE_SPIELE` ziehen Altlasten um (idempotent).

**Vor jedem Retro-Start (9.1.2):** `system/retro-vorher` (ExecStartPre der beiden Dienste, Kiosk-Benutzer) legt fehlende ScummVM-Startdateien
an und trägt die Abzeichen-Wahl in `retroarch.cfg` ein. `abzeichen.py`: Anmeldung bei RetroAchievements (Passwort nur durchgereicht, Token in
`retro-abzeichen.json`, nicht in der Sicherung), Liste und Bilder für „Meine Abzeichen“ höchstens alle 10 Minuten. Hardcore bleibt aus,
sonst gäbe es keine Spielstände.

**Retro-Bereich (8.1):** `retro.py` (reine Bausteine) + `retro_welt.py` (am Hub, `hub.retro_welt`).
- **Katalog:** `Katalog.lies()` liest `es_systems.cfg` (Name, Endungen), die Spielelisten beider Wurzeln (`realpath`, doppelt
  nur einmal) und die ROM-Ordner (eine Ebene Unterordner, ohne Spielstände/Bilder, `NEBENDATEI`). Verweis-Ordner wie
  `genesis → megadrive` und `retropie`/`ports` sind keine Systeme. Gemerkt nach Änderungszeiten aller Quellen, geprüft
  höchstens alle `PRUEF_S` (15 s) – am Pi wird nicht bei jedem Aufruf geparst. Cover: `<image>` der Spieleliste
  (`~/`, absolut oder relativ), nur Bilddateien ≤ 6 MB; `GET /api/retro/bild?id=&v=<mtime>` mit eigenem
  `Cache-Control: max-age` (nicht über `sende()`, das immer `no-cache` setzt).
- **Spielzeit:** `Hub.tick` → `retro_welt.takt()` → `system.retro_laufend(roms)`: Emulator-Prozess in `/proc/*/comm`
  (`retroarch`, `amiberry`, `scummvm`, gemerkte PID zuerst, kein Prozessstart) **und** `/dev/shm/runcommand.info`
  (runcommand schreibt sie bei jedem Start; sie bleibt nach dem Spiel liegen, deshalb nur mit laufendem Emulator).
  `Spielzeit` in `retro.json` (in der Sicherung): je Spiel `s`, `tage` (62 Tage), `starts`, `laengste`, `zuletzt`;
  `laufend`/`letzte` für Runden (Server weg > 10 min = Runde endete beim letzten Takt). Schreibt höchstens 1×/min.
- **Weiter spielen:** `stand_da()` nur, wenn `<rom ohne Endung>.state` höchstens `STAND_TOLERANZ_S` vor dem Ende der letzten
  Runde liegt (ein älterer Stand würde neueren Batterie-Fortschritt überschreiben). Dann nach dem Start ein Thread
  `stand_laden()`: `GET_STATUS` (UDP, Antwort von RetroArch) bis `PLAYING`, dann `LOAD_STATE` + `SHOW_MSG`.
  `Hub.zurueck()` beendet ein laufendes Spiel jetzt wie das Zeitende über `_retro_beenden()` (SAVE_STATE, QUIT), außer
  es ist gerade schon passiert (`_retro_beendet`, 15 s).
- **Start:** `retro_welt.starten()` nur für sichtbare Spiele aus dem Katalog; Regeln über `hub._start_app(games)` (Zeitkonto,
  Erst-dann, Laune, Sperre, Wartung), dann wie bisher `spiel-start.json` + `fernsehfranzi-spiel.service`; „games“ kommt in
  „Weiter, wo du warst“.
- **Eltern:** `einstellungen["retro"]` = `systeme_aus`, `spiele_aus` („system/rom“), `lieblinge` (≤ 24), `rekorde`, `franzi`
  (`retro.pruefe`); Routen `GET/POST /api/eltern/retro`. Oberfläche `web/js/eltern-retro.js` (`karteRetroAuswahl`,
  `karteRetroStatistik`), eingehängt in `eltern-handy.js` als Menüeintrag `retro` (👾, Kategorie Spiele, `apps: ["games"]`)
  und auf der Statistik-Seite.
- **Fernseher:** `GET /api/retro/bereich` (alles in einer Antwort), `GET /api/retro/system?id=`, `POST /api/retro/start`
  mit `weiter`. `web/js/retro.js` baut die Kachel-Daten (`retroReihen`, `systemReihen`) und „Meine Rekorde“
  (`oeffneRekorde`); `start.js` zeichnet sie mit den normalen Kacheln (`baueKachel` kann `cover`), `zustand.retroSystem`
  = geöffnete Konsole (STOP zurück in den Bereich, Home ganz nach Hause). Bereich `retro` in `gemeinsam.js` `BEREICHE`;
  `bereichVon()` legt `konsole`/`retro` immer dorthin. Ohne RetroPie (`retro_welt.da()`) oder ohne Kachel „Games“
  fehlt die Bereichs-Kachel. Aussehen in `web/css/retro.css` (aus start.js eingebunden); die Bereiche-Reihe bleibt ab
  7 Kacheln einzeilig (`:has(> .kachel:nth-child(7))`).
- **Franzi:** `retro_welt.franzi_lage()` (Spiel mit der meisten Zeit heute, ab 5 min; `gerade` bis 20 min nach der Runde)
  → `sprueche.RETRO`/`RETRO_GERADE` (`dauer_text`) und im Gespräch `lage.retro_heute` (ab 10 min).
- `/api/retro` (Studio, Gespräch) bleibt und kommt jetzt aus dem gemerkten Katalog (ohne Ausgeblendete).

**Die sieben großen Spiele (8.1, A11):** Gemeinsamer Baustein `spiele/spielstand.js`: Rekorde, Freischaltungen und Zähler je Spiel im localStorage (`ff-stand-<spiel>`; `rekord(spiel, name, wert, {kleiner})`, `freischalten`, `istFrei`, `zaehle`, `aendern`), Rückmeldung `schweben()` (schwebender Text) und `banner()` (Neuer Rekord / Neu freigeschaltet), `erfolg(api, art, wert)` für Sticker. Das Aussehen steht in `web/css/spiele-plus.css` (bindet `spielstand.js` selbst ein; start.css bleibt unberührt). Sticker: Einträge in `familie.STICKER`/`ERFOLGE` (`vier` 8, `puzzle` 6, `keks` 6, `memory-franzi`, `memory-sets` 8, `garten-stufe` 5, `labyrinth` 5/10, `huepfen` 1/12). `vier.js`: `STUFEN` (Tiefe, Patzer-Anteil, Zeitgrenze), `computerZug(feld, tiefe, zufall, {patzer, zeit})` mit Negamax auf Int8Array, `patzerFuer()` (Anpassung nach Niederlagen). `memory.js`: `SETS` (16 Karten je Set, Reihenfolge = Freischalten), `franziZug()` (Gegen-Franzi-Modus). `puzzle.js`: `SZENEN` (Emoji-Szenen auf 600er-Fläche, Teile `[emoji, x, y, groesse]`), Teile per `transform`. `garten.js`: `SAISONS`/`saison()`, `gaertnerStufe()`/`SAMEN_STUFE`/`samenFrei()`, `bonus()`, `ereignis()`, `wunsch()` – `handeln()` ist unverändert (Boni rechnet `bonus()` dazu). `keks.js`: sechs `KARTEN`, Helfer mit `flaeche` (Glocke) und `ab` (frei nach Karte), `welle(n, karte)`, `sterneFuer()`. `labyrinth-abenteuer.js`: `KAPITEL` (Burg 0–5, Drachenturm 5–10), Stockwerke mit `dunkel`. `huepfen.js`: eingebaute Level mit `neu: true` bilden die Gruppe „Neue Welten“ und werden nacheinander frei. Prüfung: `tests/test_81_spiele.py`; neue Hüpf-Level prüft `tests/test_80207.py` (jetzt 12 Level).

### Band-Songs mit Stufen (8.0.308)

`band_songs.pruefe` nimmt `stufen` (bis 3 × `{name, linie}`, jede Linie durch `bass_linien.pruefe`) statt `linie`, dazu
`gruppe`. `band_songs.stufen_linien()` liefert die eingebetteten Linien mit der Kennung `bs-<song>-<nr>` und `band: true`;
`Hub.bass_linien`, `band_karaoke` (Takte) und `band_songs_eltern` hängen sie an. `fuer_tv` gibt je Stufe einen Eintrag
(`id` Stufe 0 = Song-Kennung, sonst `<id>s<nr>`; `song`, `stufe`, `stufe_name`, `stufen`, `gruppe`), Karaoke nimmt nur
Stufe 0. Bühne (`bass-abenteuer.js`): `bandVorher(nr)` = wessen ⭐⭐ eine Karte öffnet (vorige Stufe desselben Songs bzw.
Stufe 0 des vorigen Songs), Spaß-Fassungen über `familie(b)` (= `gruppe`); Linien mit `band` erscheinen nicht unter
„Meine Songs“. Werkzeug und Verfahren: `docs/BASS-LERNEN.md` · Tests `test_81_bandstufen`, `test_81_yue_bass`.

8.0.309: Die Bühne ist eine Setlist (`.bb-*` in `start.css`): `buehne()` baut Reihen je Song-Familie (Band-Songs nach
`familie(b)`, sonst je Linie) mit Knöpfen `{id, symbol, name, zustand: "" | "fertig" | "zu" | "spass", info, aktion}`;
↑↓ wechselt die Reihe, ←→ den Knopf, die Info-Zeile zeigt `info` des gewählten Knopfs (auch als `data-info` am Knopf,
die Tests lesen es dort). `gewaehlt` ist die Kennung des zuletzt gespielten Knopfs (`band-<id>` bzw. Linien-Kennung),
ohne sie der erste offene Band-Song ohne ⭐⭐. Die Freischalt-Regeln (`bandVorher`, `spassFrei`) sind unverändert.

### Startbild, Silvester, Online-Welt (9.3.2)

- **Startbild in drei Stufen**, alle aus `werkzeuge/startbild.py` gezeichnet (Bilder in `web/bilder/startbild/`): Plymouth beim Hochfahren (`system/plymouth/`), dann ein
  GTK-Fenster des Kiosks bis Chromium da ist (`kiosk/startbild.py`), dann dieselbe Ansicht in der Seite (`web/css/startbild.css`), bis `start.js` fertig ist.
  `install.sh` baut das Plymouth-Thema in das Startabbild ein, prüft den Inhalt und stellt bei jedem Fehler das gesicherte Abbild zurück; `rollback.sh` macht es rückgängig.
- **Silvester** (`web/js/silvester.js`): reine Anzeige aus der Uhrzeit des Browsers, `silvesterStand(jetzt)` ist ohne DOM testbar.
- **Eigene Preise**: `einstellungen["retro"]["shop"]["preise"]` und je Ordner in `musikshop.py`; im Elternbereich überall `preisFeld()` aus `eltern-helfer.js` (leer = gemeinsamer Preis).
- **Geliehene Film-Pakete** bleiben in `laden.py` in der Liste, Feld `geliehen`.
- **Eigene Quizfragen** (`lernen.py`): verstecktes Paket je Fach, höchstens eine fällige Frage je Runde, Pausen 1/7/14/30 Tage; keine Station, keine Karte, keine Diamanten.
- **Online-Welt**: `NETZWERK_IDS` in `gemeinsam.js` liegen immer im Bereich `netzwerk`, ein gespeicherter anderer Bereich gilt für sie nicht. Steckbriefe und Kosten stehen in
  `eltern-online.js` (`ONLINE`), gut sichtbar und nie hinter ⓘ. Ändert ein Projekt seine Preise, muss der Text dort nachgezogen werden.
- **Sauberkeits-Prüfung** `tests/test_932_eltern_sauber.py`: öffnet jede Eltern-Seite mit allen Reitern (Handy, PC, dunkel) und meldet abgeschnittene Texte, zu breite Seiten und schwache Kontraste.

### Version 10 (10.0.0)

- **Heute für dich** (`verdienen.py` → `/api/heute`, `web/js/spiele/aufgaben.js`): eine Liste aus allen Quellen, jede Aufgabe genau einmal; doppelte Belohnungen werden zusammengezählt. Die Startseite zeigt daraus
  Marke und Karte. Neue Angebote gehören hier hinein, sonst findet das Kind sie nicht.
- **Franzis Player** (`web/js/hintergrundmusik.js`): genau ein `<audio>` für den ganzen Fernseher. `LEISE` nennt die Seiten, auf denen er weiterläuft; alles andere hat Vorrang. Neue Spiele stehen also zuerst nicht darin.
- **Bautrupp** (`bautrupp-plan.js` rechnet ohne DOM, `bautrupp.js` zeichnet nur, was sich bewegt): Der Test baut alle 1440 Minuten um und vergleicht das Ergebnis mit einem frischen Bild.
- **Nachtzimmer** (`nachtzimmer.js`, `/api/nachtzimmer`): steht das Zimmer, wird nur das Fenster neu gezeichnet. Mittlere Helligkeit unter 16 von 255, der Test misst sie.
- **Kinder-News** (`news.py`): `/api/eltern/news-pruefen` sucht den Feed auf der Seite und liest RSS, Atom und RDF. Filter und Bilder stehen je Quelle in `einstellungen["news"]["optionen"]`.
- **Handyspiele**: Der Daumen-Stick sendet Werte von -1 bis 1, Mitte gedämpft. Bewegungssensoren werden erst nach Zustimmung auf dem Handy gelesen und nur, wenn die Eltern sie erlauben.
- **Große Spiele**: Strecken der Regatta in `insel-regatta.js`, eigene Rätsel der Werkstatt im Spielstand `zauberstift`. Neue Rätsel, Strecken und Tiere sind reine Daten, Tests prüfen Lösbarkeit und Erreichbarkeit.
- **Rundgang**: `web/js`-Seiten in allen fünf Ansichten öffnen und auf Fehler und Überlauf prüfen, bevor etwas ausgeliefert wird.

## 10 · Datenablage

Code liegt auf dem Gerät in `~/fernsehfranzi/`, Daten in `~/fernsehfranzi-daten/` (änderbar über
`FERNSEHFRANZI_DATEN`). Jede Datei wird atomar geschrieben (temporäre Datei + `os.replace`).

| Datei | Inhalt |
|---|---|
| `einstellungen.json` | Alle Einstellungen der Eltern (mit `schema`-Version), auch Telegram, Wecker, YouTube, Eltern-Seite |
| `apps.json` | App-Katalog (Kacheln) |
| `zeitkonto.json`, `woche.json` | Zustand des Zeitkontos, Wochenübersicht |
| `pin.json` | PIN-Hash und Sperre |
| `familie.json` | Nachrichten, Erinnerungen, Sticker, Bass-Tagebuch |
| `gutscheine.json`, `hoerbuch.json`, `nutzung.json`, `domains.json` | Gutscheine, Hörbuch-Stände (6.9.48/51: dazu `<app>#favoriten`, `<app>#fortschritt`), Statistik, gesehene Domains |
| `bilder/hintergruende/`, `bilder/plaetze/`, `bilder/ausmalbilder/` | 6.9.42/6.9.52/8.0.66: eigene Hintergründe, Bilder für Bild-Plätze (haben Vorrang vor `web/bilder/`, auch die Hüpf-Texturen) und Ausmalbilder der Eltern (seit 8.0.167 die einzigen, keine mitgelieferten mehr) |
| `geraet.json` (6.1) | Ergebnis des CEC-Tests: lässt sich der Fernseher aus- und einschalten, wann geprüft |
| `meintag.json` (6.2) | Mein Tag: heute abgehakte Schritte und wann eine Liste geschafft war (neuer Tag = leer); Sterne, Level, 8.0.70: `protokoll` (Sterne mit Grund, 60 Tage) |
| `lernstand.json` (8.0.54), `motivation.json` (8.0.65) | Lern-Sterne je Thema und Runden je Tag; Tagesaufgaben, Serie, Schatztruhe, Lern-Sticker |
| `diamanten.json` (v9) | Diamanten-Konto der Person: Buchungen (60 Tage, höchstens 500), Vortrag, Reservierungen |
| `postfach.json`, `postfach/` (v9) | Entwürfe (höchstens 20) und ihre Bilder, Antworten an die Eltern; die Bilder sind nicht in der Sicherung |
| `eingang.json` (v9) | Nachrichten-Eingang der Person (100 Einträge; Ungelesenes von Menschen bleibt auch darüber hinaus) |
| `zuletzt.json` (6.0) | „Weiter, wo du warst“ auf der Startseite |
| `scraper.json`, `spiel-start.json`, `whitelist-richtlinie.json` | Übergabedateien an Dienste und Helfer |
| `telegram-verlauf.json` | v9: je Person eine Datei. 4.3: Nachrichten je Telegram-Kontakt (die letzten 50, 30 Tage) und wartende Nachrichten; nicht in der Sicherung |
| `medien/` | 4.4: Fotos, Sprachnachrichten, Musik und Videos von Telegram (7 Tage, höchstens 200 MB) |
| `album/` | 4.4: vom Kind übernommene Fotos (zählen zum Speicherplatz, sind in der Sicherung) |
| `zeichnungen/` | Gemalte Bilder |
| `profile.json`, `profile.sicher.json` (v9) | Verzeichnis der Profile, Schalter „Kindergerät“, Leerlauf; dazu die Kopie für den Fall einer beschädigten Datei |
| `profile/<id>/` (v9) | Dateien und `einstellungen.json` jedes weiteren Profils. Das erste Profil liegt direkt im Datenordner – so findet auch 8.x alles |
| `sicherungen/` | Automatische Sicherungen vor dem Einspielen (die letzten drei), `vor-v9/` (Stand vor dem Umstieg), gelöschte Profile |
| `logs/` | `server.log`, `kiosk.log` |

Neue Felder bekommen einen Vorgabewert im Code. Ändert sich der Aufbau, wird `SCHEMA_VERSION` in `daten.py` erhöht und
`migriere` ergänzt (idempotent, protokolliert).

## 11 · Sicherheit und Kinderschutz

- Kiosk-API nur auf `127.0.0.1`, Aktionen nur per POST mit Token und ohne fremde Herkunft.
- v9: Der Server prüft jede Route und jeden Start gegen die Schutzstufe des aktiven Profils (`rechte.py`); Unbekanntes ist
  verboten. Ohne PIN geht der Wechsel nur zum strengsten Profil und zu Profilen, die die Eltern dafür freigegeben haben.
- Eltern-Seite nur, wenn im Elternbereich eingeschaltet und eine PIN gesetzt ist; jede Eltern-Aktion braucht eine Sitzung.
- Chromium-Richtlinien (`system/chromium/fernsehfranzi.json`): keine Downloads, keine Dateiauswahl, kein Drucken,
  kein Gast- oder Inkognito-Modus, SafeSearch und eingeschränkter YouTube-Modus erzwungen, Mikrofon nur für die Startseite.
  Die Whitelist der Eltern wird als `URLBlocklist ["*"]` + `URLAllowlist` geschrieben.
- Die sudo-Regel erlaubt dem Kiosk-Benutzer nur feste Befehle ohne frei wählbare Argumente.
- Der Telegram-Token wird nie an einen Browser zurückgegeben und ist nicht in Sicherungen enthalten.
- Handy-Spiele: Vorgabe aus; der Zugang fürs Heimnetz läuft nur, solange ein Raum offen ist, liefert nichts außer dem
  Spiel und weist fremde Herkunft bei Aktionen ab. Über Mitspieler wird nichts gespeichert.
- Telegram: Kinder können nur freigegebenen Kontakten schreiben; neue Kontakte starten streng (Grundsatz 6). Befehle
  nimmt der Bot nur von Eltern-Kontakten an. Medien nur mit Recht je Kontakt.
- Karaoke: Das Anmelde-Cookie der Klassenkiste liest kiosk.py über DevTools (`Storage.getCookies`) und gibt es nur an
  den eigenen Server; der Server hält es im Speicher (10 Minuten), nutzt es nur für zwei GET-Anfragen und gibt es nie an
  einen Browser.
- Mikrofon (Lesen üben, Stimm-Spiele, Singen): nur Pegel und Tonhöhe im Browser, nie aufgenommen, gespeichert oder versendet.
- 6.8.5/6.8.6: Hilfe-Knopf und „Mama/Papa fragen“ ab Werk aus, nur mit Telegram-Eltern-Kontakt; eine erlaubte Seite landet
  in `whitelist.zusatz` (für die Eltern sichtbar und löschbar). ROT/Y/Suche fragen nur in den 3 Minuten nach einer Sperre.
- Strenge Content-Security-Policy auf allen Seiten. Bilder aus `blob:` sind erlaubt (Bildschirmfoto, Zeichnungen).

## 12 · Entwicklungsumgebung, Prüfungen und Tests

Voraussetzungen am PC: Linux, Python 3, Node.js (nur für `node --check`), `systemd-analyze`, `visudo`, `rsync`, `ssh`.

```bash
make venv          # einmalig: Playwright, shellcheck, fonttools in .venv
cp config/beispiel/pi.mk config/pi.mk                         # Zielgerät (nicht versioniert)
cp config/beispiel/einstellungen.js config/einstellungen.js   # persönliche Werte (nicht versioniert)
make v3-lokal      # Server lokal: http://127.0.0.1:8765/ (Daten in /tmp/fernsehfranzi-lokal)
make check         # statische Prüfungen
make test          # Unittests und Oberflächentests
```

Lokal bedient man die Startseite mit Pfeilen, Enter, Ziffern und Esc.

**`make check`:** Python kompilieren, JavaScript (`node --check`, ES-Module), shellcheck ab Warnung, systemd-Units
(`systemd-analyze verify`), sudoers (`visudo -c`), JSON, Suche nach privaten Daten (`tests/pruefe_privat.py`:
private IP-Adressen, mDNS-Namen, E-Mail-Adressen, Werte aus `config/` und Wörter aus `.local/private-woerter.txt`).

**`make test`:** alle `tests/test_*.py`. Server- und Logiktests laufen mit Testuhr und Attrappen für das System.
Oberflächentests starten einen echten Chromium (Playwright), auch in Handy-Größe und ohne Emoji-Schrift wie am Gerät.
Die Handy-Spiele werden mit Fernseher und Handys in echten Browsern durchgespielt (`tests/test_raum_web.py`, Ton-Treffer
mit dem Test-Mikrofon von Chromium); die Lesbarkeit der QR-Codes prüft OpenCV, falls vorhanden (`tests/test_raum.py`).
Bildschirmfotos der Tests landen in `.local/bildschirm/`.

Seit 8.0.51 läuft `make test` **parallel** (`werkzeuge/tests_laufen.py`): je Testdatei ein Prozess, mehrere Arbeiter
gleichzeitig (Vorgabe: halbe Kernzahl, höchstens 6; `FF_ARBEITER=1` wie früher), die längsten Dateien zuerst (Zeiten in
`.local/test-zeiten.json`). Jeder Arbeiter hat einen eigenen Server-Port (`FF_TESTPORT`, 8801, 8811 …; Tests holen ihn aus
`tests/testport.py`, ohne Angabe 8765). Der Kiosk-Server prüft die Herkunft gegen seinen eigenen Port – am Gerät immer
8765. Fehlschläge laufen danach einzeln ohne Last noch einmal; ein wegen „Port belegt“ übersprungener Test zählt als Fehler.

Tests rufen nie Endpunkte mit echter Wirkung auf das System auf (siehe Lehre 13).

**Anleitungen:** Quellen in `docs/anleitung/*.html` (Anleitung, Kinder-Anleitung, Handbuch mit Umschlag,
Kurzanleitung), PDFs mit `make anleitung` (braucht `pdftotext`, `pdfunite` und `pdfinfo` aus poppler-utils: Das
Handbuch wird zweimal gedruckt, damit das Inhaltsverzeichnis die echten Seitenzahlen bekommt; die Kurzanleitung muss auf
eine Seite passen, sonst bricht das Werkzeug ab). Ein Test prüft, dass das PDF zur
aktuellen HTML-Fassung passt.

**Bildschirmfotos:** `werkzeuge/ansichten_github.py` nimmt dieselbe Startseite je Altersstufe und Oberfläche auf (`docs/bilder/ansicht-*.png`, README und
Handbuch), danach baut `werkzeuge/titelbild_github.py` das Titelbild. `make bildschirmfotos` erzeugt die Bilder in `docs/bilder/` (README, Handbuch) mit Beispieldaten in
einem temporären Ordner, ohne persönliche Werte (die Spielraum-Adresse ist ein Beispiel). Port 8765 muss frei sein.

## 13 · Ausliefern auf das Gerät

Alle Befehle laufen am PC im Projektordner. `config/pi.mk` enthält `PI_HOST` (Kiosk-Benutzer@Gerät) und `ADMIN_HOST`.

| Befehl | Wirkung |
|---|---|
| `make v3-plan` | Trockenlauf: was übertragen würde (ändert nichts) |
| `make v3-deploy` | `check` + `test`, zwei Rückfragen, Sicherung, Code per rsync, `install/install.sh` als root über das Admin-Konto, Protokoll in `.local/` |
| `make v3-pruefen` | Nachprüfung nach dem Neustart: Dienste, Ports, Version, Kiosk-Härtung; grün = Wartungsmodus aus (löscht nur `wartung.json`) |
| `make v3-wartung-aus` | Wartungsmodus am Fernseher von Hand beenden |
| `make v3-rollback SICHERUNG=<version>-<zeit>` | Zurück auf den Stand vor einem Deploy (Name steht in `.local/RUECKWEG`) |
| `make pi-check-vor` / `pi-check-nach` | Zustand lesen und vergleichen (ändert nichts) |
| `make admin-plan` / `admin-einrichten` / `admin-zurueck` | Admin-Konto anlegen, volles sudo des Kiosk-Benutzers entfernen bzw. zurückgeben |
| `make retro-plan` / `retro-erweitern` | C64 und Amiga in RetroPie nachinstallieren |
| `make scummvm-plan` / `scummvm-einrichten` | ScummVM (lr-scummvm) installieren, Startdateien für die Abenteuer-Spiele |
| `make retro-einrichten-plan` / `retro-einrichten` | Kickstarts, C64-Tasten und Schnelllauf, CD32 |
| `make amiga-bibliothek-plan` / `amiga-bibliothek` | Fehlende Bibliothek für Amiberry (apt) |

Ablauf: `make v3-deploy` (startet das Gerät am Ende selbst sauber neu, seit 8.0.190) →
`make v3-pruefen` → am Fernseher kurz durchklicken. Während des Deploys kein Retro-Spiel laufen lassen. Seit 5.3 setzt der Deploy nach der zweiten Bestätigung `wartung.json` in den Datenordner (`ab` = jetzt + 10 s Vorwarnung, `bis` = + 45 min): Countdown in der Ecke, danach Warnbildschirm ohne Tasten; `make v3-pruefen` löscht die Datei, wenn es grün ist.

`install/install.sh` ist wiederholbar und sichert alles, was es ersetzt, nach `/var/backups/fernsehfranzi/v3-<zeit>/`.
`install/rollback.sh` stellt das wieder her. Die Daten in `~/fernsehfranzi-daten` werden nie übertragen und nie gelöscht.
Seit v9 kopiert das Gerät vor dem Übertragen Code und Daten nach `~/fernsehfranzi-sicherungen/<version>-<zeit>/` (ohne Browser-Profil,
Zwischenspeicher, Sprachmodelle, Programme und Protokolle) und bricht ab, wenn danach kein Gigabyte frei bliebe. Der Code kommt erst in
`~/fernsehfranzi-neu`; das Gerät tauscht ihn aus, wenn alles da ist. Bricht das Netz vorher ab, läuft die alte Version unverändert weiter.
Bricht es danach ab, nennt der Deploy den Rückweg, und die Sicherung bleibt auch für den nächsten Versuch gültig (`.umstellung`).
`make v3-rollback` holt den Code zurück und darf beliebig oft wiederholt werden. Die Sicherungen löscht niemand von selbst. Ältere
Sicherungen ohne Code lehnt es ab, dann die alte Version auschecken und ausliefern. **Immer aus dem Hauptordner ausliefern:** Nur dort liegt
`web/bilder/privat/`, ein anderer Arbeitsordner würde es am Gerät löschen.

**Release:** `VERSION` erhöhen, `CHANGELOG.md` ergänzen, Anleitungen und PDFs nachziehen (`make anleitung`),
`make check` und `make test` grün, ausliefern, am Gerät prüfen, erst dann taggen (`v<VERSION>`).

## 14 · Konventionen

- **Sprache:** Code-Bezeichner, Kommentare, Texte und Commit-Nachrichten auf Deutsch. Kindertexte freundlich und kurz.
- **Python:** nur Standardbibliothek, reine Bausteine mit einsetzbarer Uhr, Systemzugriffe nur über `system.py`.
- **JavaScript:** ES-Module ohne Framework, kein Build-Schritt.
- **Shell:** `set -euo pipefail`, shellcheck-sauber, gefährliche Schritte mit zwei Rückfragen.
- **Units:** nicht ausführbar markiert, Platzhalter `@BENUTZER@` und `@HOME@` setzt `install.sh` ein.
- **Commits:** eine Version oder eine abgeschlossene Änderung je Commit, Nachricht beginnt mit der Version
  (z. B. `4.2.0: …`).

## 15 · Lehren aus der Entwicklung

Jede dieser Lehren hat einmal einen Fehlschlag gekostet.

| # | Lehre |
|---|---|
| 1 | RetroArch (RetroPie, Pi 3) zeichnet über KMS und braucht ein echtes Terminal. Ein X11/XWayland-Fenster bei laufendem Desktop startet ES, aber keine Spiele. Nie `SDL_VIDEODRIVER` erzwingen. |
| 2 | ES als Kindprozess eines Dienstes hat kein Terminal (`runcommand.sh: /dev/tty`). Konsolen-Apps brauchen `TTYPath` + `StandardInput=tty-force`. |
| 3 | `pkill chromium-browser` trifft nie: Prozessnamen sind auf 15 Zeichen begrenzt. Den eigenen Prozess verwalten. |
| 4 | `amixer cset numid=3 1` stellte nicht die Klinke ein, sondern die Lautstärke auf fast null. Systembefehle nie blind übernehmen, Wirkung am Gerät prüfen. |
| 5 | Der `chromium-browser`-Wrapper leitet neue Fenster an eine alte Sitzung weiter. Eigenes `--user-data-dir`. |
| 6 | Zwei `cec-client` gleichzeitig blockieren den Adapter. Genau ein Besitzer für CEC. |
| 7 | `sudo -n` ohne passende Regel scheitert still. Rückgabewerte prüfen und sichtbar melden. |
| 8 | Marken-Dateien in `/tmp` brauchen einen Ablauf-Schutz, sonst bedeutet ein Absturz einen schwarzen Bildschirm bis zum Neustart. |
| 9 | Handänderungen am Gerät ohne Versionierung ergeben einen unbekannten Stand. Eine Quelle der Wahrheit: Git + `VERSION`, ausliefern nur über `make`. |
| 10 | Eine alte Doku beschrieb X11/Openbox, das Gerät lief mit labwc/Wayland. Fakten am Gerät nachsehen. |
| 11 | GET-Endpunkte mit Wirkung plus CORS `*`: Jede geöffnete Webseite kann sie auslösen. Aktionen nur per POST mit Token. |
| 12 | Ein Desktop mit Taskleiste hinter dem Kiosk blitzt bei jedem Wechsel auf und ist ein Ausweg für das Kind. Die Kiosk-Sitzung startet nur, was sie braucht. |
| 13 | Ein Server-Test, der einen Endpunkt mit Systemwirkung aufrief, beendete jeden Chromium des Entwicklungsrechners. Tests nie gegen echte Systemaufrufe laufen lassen. |
| 14 | Systemdateien waren am Gerät von Hand geändert. Vor jedem Eingriff den Ist-Zustand sichern und vergleichen. |
| 15 | labwc nimmt ohne eigene `rc.xml` seine Vorgaben: Strg+Alt+T öffnete ein Terminal im Kiosk. Eigene `rc.xml` mit mindestens einem harmlosen Kürzel. |
| 16 | Chromium mit Startseite im Hintergrund kostete während eines N64-Spiels rund 600 MiB RAM und Swap auf der SD-Karte. Erst messen (`free`, `ps`, `vcgencmd get_throttled`), dann ändern. Seit 4.2 ist Chromium während Retro-Spielen ganz aus. |
| 17 | „Die LAN-Verbindung“ war WLAN mit Energiesparen. Netzprobleme am Gerät messen (`ip`, `iw`, Download-Test). |
| 18 | Sondertasten einer Tastatur führt Chromium selbst aus (Verlauf zurück, leere Seite, Kontextmenü). Im Kernel umlegen, nicht im Browser abfangen – aber nur, solange Franzis Seiten vorn sind (8.0.311: die feste hwdb-Umlegung verdarb die Tastatur in Spielen und Programmen). |
| 19 | Den Strom zu ziehen statt sauber neu zu starten, ließ frisch geschriebene Dateien verloren gehen. `install.sh` schreibt mit `sync` und repariert Reste. |
| 20 | Amiberry startet CD-Abbilder nur als `.cue`, nicht aus einem ZIP, und braucht `libserialport0`. |
| 21 | `replaceChildren(null)` und `append(null)` schreiben das Wort „null“ auf die Seite. Leere Teile vorher herausfiltern. |
| 22 | Eine Klasse wie `ansicht buzzer` am Rahmen färbt ihn wie den Buzzer-Knopf. Ansichts-Klassen eindeutig benennen (`ansicht-buzzer`). |
| 23 | Handy-Browser geben Mikrofon (und Kamera) nur über HTTPS frei. Mikrofon-Spiele laufen deshalb über das USB-Mikro am Fernseher. |
| 24 | `.overlay-inhalt` legt Teile nebeneinander und zentriert sie. Höhere Inhalte (Karaoke) ragen sonst über den Kopf; für Spalten-Ansichten `flex-direction: column`. |

## 16 · Bekannte Grenzen und Ideen

**Grenzen von 6.8 (am Gerät noch zu messen)**

- Neue Spiele (Steine-Brecher, Labyrinth, Franzi hüpft, Stimm-Spiele) und Welten-Bewegung: am Pi 3 bisher nur lokal getestet.
- Die Diashow hat den Pi 3 auf 60 °C mit Drosselung gebracht (6.8.1); 6.8.7 ist sparsamer, aber noch nicht gemessen.
- „Mama/Papa fragen“: ob der Hinweis auf Chromiums eigener Sperrseite erscheint, zeigt erst das Gerät (lokal keine Richtlinie).
- Stimmen-Erkennung (`stimmHz`) mit echten Kinderstimmen und dem USB-Mikro noch nicht abgeglichen (Schwellen 0.04–0.06).

**Grenzen von 5.0.0**

- Videos puffern über WLAN gelegentlich. Abhilfe: LAN-Kabel oder Powerline, eventuell feste 720p.
- Anspruchsvolle N64-Spiele laufen auf dem Pi 3 nur knapp flüssig. Nächster Schritt wäre zram statt Swap auf der SD-Karte.
- Amiga CD32 braucht die CD32-Kickstart-ROMs, sie liegen dem Projekt nicht bei.
- Die Installationsanleitung (`docs/INSTALLATION.md`) ist auf einem ganz frischen Gerät noch nicht durchgespielt.
- Handy-Spiele: Handy-Mikrofone gehen im Heimnetz ohne HTTPS nicht; bei vielen Handys auf dem Pi 3 noch ungemessen.
- Wetter, Schule, Kinderwelten und Kinder-News brauchen Internet am Pi. Ohne Netz bleibt der letzte Stand stehen; die
  Schul-Seite braucht zusätzlich die Anmeldung in der Klassenkiste-Kachel (Cookie aus dem Kiosk-Profil, nur im Speicher).
- Die Kinder-News bringen keine eigenen Quellen mit, nur die RSS-Adressen der Eltern (http/https, höchstens 10).

**Ideen für später**

- Web-Benachrichtigungen von Lernseiten in die Nachrichten übernehmen (erst prüfen, ob Web-Push im Pi-Chromium ankommt).
- Temperaturgrenze erst nach Einbau eines Lüfters und nur im offiziell erlaubten Rahmen anpassen.
- Pi-Kamera (z. B. für Videotelefonie mit der Familie).
- Kinder-Smartwatch (Xplora): nur Nachrichten an die Uhr, über die inoffizielle Schnittstelle – erst als Versuch.
- Lesen üben mit dem Mikrofon auf Basis von „Geschichten & Rätsel“, Countdown bis Ferien und Geburtstag.
- Prüfungen bei jedem Push (CI).
