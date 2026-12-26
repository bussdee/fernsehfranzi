<p align="center"><img src="docs/bilder/titel.png" alt="FernsehFranzi: der Fernseher für Kinder auf dem Raspberry Pi"></p>

# FernsehFranzi

**Ein Raspberry Pi am Fernseher wird zum Smart-TV für Kinder.** Filme, Musik, Lernen, Spiele und Franzi, ein Haustier zum Pflegen.
Es läuft nur, was die Eltern freigeben, und gespeichert wird auf dem eigenen Gerät. Bedient wird alles mit der normalen
Fernbedienung, einem Controller oder einer Tastatur, eingestellt wird es am Handy.

[![Version](https://img.shields.io/github/v/release/bussdee/fernsehfranzi?label=Version)](https://github.com/bussdee/fernsehfranzi/releases/latest)
[![Lizenz: nur privat](https://img.shields.io/badge/Lizenz-nur%20privat-orange.svg)](LICENSE)
![Raspberry Pi 3B+](https://img.shields.io/badge/Raspberry%20Pi-3B%2B-c51a4a?logo=raspberrypi)
![Python](https://img.shields.io/badge/Python-nur%20Standardbibliothek-3776ab?logo=python&logoColor=white)

**[▶️ Demo im Browser](https://fernsehfranzi.familienfabrik.at/)** · **[⬇️ Download](https://github.com/bussdee/fernsehfranzi/releases/latest)** ·
**[🧰 Installation](docs/INSTALLATION.md)** · **[📝 Änderungen](CHANGELOG.md)**

| Anleitung | Für wen |
|---|---|
| [📕 Handbuch (PDF)](web/handbuch.pdf) | Alles von A bis Z: Einrichtung, Regeln für jedes Alter, Datenschutz, häufige Fragen |
| [📖 Anleitung für Eltern (PDF)](web/anleitung.pdf) | Der schnelle Einstieg |
| [🧒 Anleitung für Kinder (PDF)](web/kinder-anleitung.pdf) | Zum Selberlesen |
| [🗒️ Kurzanleitung (PDF)](web/kurzanleitung.pdf) | Eine Seite zum Ausdrucken neben den Fernseher |
| [🛒 Das Handbuch als Buch bei Amazon](https://link.amazon/B0b8f0np1) (Werbelink) | Zum Blättern |

## Neu in 9

- 📺 **Serien:** mehrere Ordner, zum Beispiel TV-Serien und YouTube-Serien. Preise und Tagesgrenzen stellt ihr je Serie ein, auch nach
  Länge der Folgen.
- 🎬 **Videothek:** ein Film-Archiv nach Kategorien, das Wochenpaket und Film-Pakete für besondere Tage, ausgeliehen mit selbst
  verdienten Diamanten.
- 👨‍👩‍👧 **Profile für die ganze Familie**, auch mit einer sachlichen Oberfläche für Jugendliche.
- 📱 **Fernseher ansehen:** Eltern öffnen auf dem Handy genau das, was das Kind am Fernseher sieht.
- 🎓 **Lernort** mit Tagesrunde und Lernpfad, 🎛️ **Musikstudio** mit eigenen Aufnahmen, 🗣️ **Musik per Sprache**, 🦷 **Zahnputz-Helden**,
  🖨️ **Drucken** nach Freigabe.

## Ein Rundgang

| | |
|---|---|
| ![Startseite](docs/bilder/startseite.png) **Startseite** mit Lieblingen, Weitermachen und Bereichen. Die Restzeit steht immer oben. | ![Franzis Welt](docs/bilder/buch/franzis-welt.png) **Franzis Welt**, eine von mehreren Ansichten. Eine eigene lässt sich auch bauen. |
| ![Videothek](docs/bilder/buch/videothek.png) **Videothek** mit Filmen und Serien aus dem Heimnetz (hier erfundene). | ![Eine Serie](docs/bilder/buch/videothek-serie.png) **Serien:** eine Folge leihen oder alles auf einmal holen. |
| ![Lernort](docs/bilder/buch/lernen.png) **Lernort** für Klasse 1 bis 4: Mathe, Deutsch, Englisch, Sachkunde. | ![Mein Tag](docs/bilder/buch/meintag-morgen.png) **Mein Tag:** Wetter, Termine und was in den Ranzen muss. |
| ![Musikstudio](docs/bilder/buch/musikstudio.png) **Musikstudio:** üben, aufnehmen, Musik bauen, singen. | ![Bass-Abenteuer](docs/bilder/buch/bass-anhoeren.png) **Bass-Abenteuer** mit dem echten Bass am USB-Mikrofon. |
| ![Franzis Zimmer](docs/bilder/franzi.png) **Franzi:** füttern, waschen, einrichten, spielen. | ![Spiele](docs/bilder/startseite-spiele.png) **Spiele:** eigene kleine Spiele und Retro-Klassiker. |

## Für Eltern

<p align="center">
  <img src="docs/bilder/buch/eltern-menue.png" width="23%" alt="Eltern-Seite: Heute">
  <img src="docs/bilder/buch/eltern-zeit.png" width="23%" alt="Eltern-Seite: Zeit und Regeln">
  <img src="docs/bilder/buch/eltern-serien.png" width="23%" alt="Eltern-Seite: Serien">
  <img src="docs/bilder/buch/eltern-personen.png" width="23%" alt="Eltern-Seite: Personen">
</p>

Die Eltern-Seite öffnet ihr im Heimnetz mit PIN, am Handy wie eine App oder am Computer. Dort schenkt ihr Zeit, sperrt den Fernseher,
schickt eine Nachricht auf den Bildschirm und legt alle Regeln fest.

| Sorge | Was FernsehFranzi tut |
|---|---|
| „Mein Kind landet auf ungeeigneten Seiten.“ | Es öffnen sich nur erlaubte Adressen. Eine freie Internetsuche gibt es nicht. |
| „YouTube schlägt immer weiter vor.“ | Zu sehen sind nur die Videos und Playlisten, die ihr ausgesucht habt, ohne Suche und ohne Kommentare. |
| „Fremde schreiben mein Kind an.“ | Nachrichten kommen nur von Kontakten an, die ihr erlaubt habt. |
| „Es schaut zu lange.“ | Bildschirmzeit, Spielzeit und Sperrzeiten gelten für Schultage und freie Tage. Auf Wunsch gilt: erst lernen, dann spielen. |
| „Wo landen unsere Daten?“ | Auf eurem Raspberry Pi, ohne Konto bei uns. Dienste wie Telegram, YouTube oder Wetter sind freiwillig, und „Eure Daten“ zeigt, was sie erfahren. |

FernsehFranzi regelt nur seinen eigenen HDMI-Eingang und beurteilt keine Inhalte. Die Kindersicherung des Fernsehers und ein Blick auf das,
was ihr freigebt, bleiben wichtig.

## Was drinsteckt

**Alltag**

- 📋 **Mein Tag:** Morgen- und Abendlisten mit Zeit-Scheibe, Ranzen-Check aus dem Stundenplan, Aufgaben, Kalender und Vorlesezeit.
- 💎 **Diamanten:** für geschaffte Listen, Lernen und Üben. Das Kind spart auf ein Ziel, ihr bestimmt, wie viel es wofür gibt.
- ⏰ **Zeitkonto:** Limits je App, Ferien des Bundeslandes, Gutschein-Codes zum Ausdrucken, Wecker und Bewegungspausen.
- 💬 **Familie:** Nachrichten, Fotos und Sprachnachrichten am Fernseher, auch über Telegram und E-Mail. Drucken nach eurer Freigabe.

**Sehen und hören**

- 🎬 **Videothek, YouTube, Plex:** Weiterschauen, Merkliste, Altersgrenze je Profil.
- 📚 **Bücher und Hörbücher:** Kavita für Bücher und Comics, „Gute Nacht“ mit Einschlaf-Timer, Geschichten und Rätsel.
- 🎵 **Musik:** Alben und Playlisten aus euren Ordnern, Karaoke, Ton über Fernseher, Klinke oder Bluetooth-Kopfhörer.
- 🗣️ **Sprachsteuerung:** „Spiel …“ und der Name der Band, „Wie wird das Wetter?“. Verarbeitet wird das nur im Gerät.

**Lernen und machen**

- 🎓 **Lernort:** Tagesrunde, Lernpfad je Fach, Wiederholung, Wissens-Quiz und eine Lernwoche für die Eltern.
- 🎸 **Bass-Abenteuer:** Missionen in fünf Welten, Stimmgerät, Noten-Bahn mit Griffbrett und eigene Songs aus einem Bass-Tab.
- 🎨 **Malen:** Werkzeuge, Ausmalbilder und Zeichentablett. Texturen vieler Spiele lassen sich durch selbst gemalte Bilder ersetzen.
- 🏫 **Schule:** Stundenplan, Hausaufgaben und Schulpost aus der Klassenkiste, dazu Wetter mit „Wann können wir raus?“.

**Spielen**

- 🐾 **Franzi:** lebt in einer eigenen Wohnung, wächst mit den Leveln, schickt Postkarten und taucht überall wieder auf.
- 🧱 **Franzi hüpft:** Jump'n'Run für den Controller mit Level-Editor für eigene Welten.
- 🎮 **Spielzimmer:** Memory, Vier in einer Reihe, Schiebe-Puzzle mit eigenen Fotos, Garten, 3D-Labyrinth, Detektivfälle, Stimm-Spiele.
- 📱 **Mit Handys spielen:** QR-Code scannen und mitmachen, zum Beispiel bei Buzzer-Runde, Quizrennen oder Raumschiff-Rettung.
- 🕹️ **Retro:** RetroPie mit C64, Amiga, N64 und mehr. ROMs sind nicht dabei.

![Mit Handys spielen: QR-Code, Quizrennen, Raumschiff-Rettung und Ton-Treffer](docs/bilder/handyspiele.png)

Vieles ist ab Werk aus. Ihr schaltet nur ein, was zu eurem Kind passt.

## Bedienung

| Fernbedienung | Wirkung |
|---|---|
| ← → ↑ ↓, OK | Auswählen und öffnen |
| STOP | Zurück; in Programmen und Retro-Spielen 2 Sekunden halten |
| EXIT | Von überall zurück zur Startseite |
| 0 | Sprechen |
| ROT / GRÜN | Ton über den Fernseher (HDMI) / über die Klinke |
| GELB, dann ↑ ↓ | Lauter, leiser |
| BLAU | Foto vom Bildschirm |

Den Elternbereich am Fernseher öffnet eine Tastenfolge, die im Handbuch steht, danach kommt die PIN. Alle Tasten für Controller, Tastatur
und Retro-Spiele stehen im [Handbuch](web/handbuch.pdf).

## Was man braucht

- Raspberry Pi 3B+ (1 GB) mit Kühlkörper, besser mit Lüfter
- microSD-Karte ab 16 GB, besser 32 GB
- Fernseher mit HDMI-CEC, damit die normale Fernbedienung funktioniert
- Linux-PC zum Einrichten
- Auf Wunsch: Controller, Bluetooth-Tastatur, USB-Mikrofon, Zeichentablett, Drucker
- Auf Wunsch im Heimnetz: FileBrowser für Filme, Serien und Musik, dazu Plex, Kavita oder ein Telegram-Bot

> **Einrichten:** Die [Installationsanleitung](docs/INSTALLATION.md) führt von der leeren SD-Karte bis zum fertigen Kinder-Fernseher,
> Zeitbedarf etwa zwei Stunden. Auf einem ganz frischen Gerät ist sie noch nicht vollständig durchgespielt. Wenn etwas hakt, hilft ein
> [Issue](https://github.com/bussdee/fernsehfranzi/issues).

## Ausprobieren am PC

Die Startseite läuft auch ohne Raspberry Pi, mit Python 3 und einem Browser:

```bash
git clone https://github.com/bussdee/fernsehfranzi.git
cd fernsehfranzi
make v3-lokal
```

Dann `http://127.0.0.1:8765/` öffnen und mit Pfeilen, Enter, Ziffern und Esc bedienen.

## Aufbau

| Ordner | Inhalt |
|---|---|
| [`server/`](server/) | Das Gehirn: Startseite, Kiosk-API, Zeitkonto, Elternbereich (Python, nur Standardbibliothek) |
| [`web/`](web/) | Startseite, Spiele, Elternbereich, Eltern-Seite (JavaScript ohne Framework und ohne Build-Schritt) |
| [`kiosk/`](kiosk/) | Steuert Chromium über die DevTools-Pipe |
| [`eingabe/`](eingabe/) | Fernbedienung (CEC), Controller und Tastatur |
| [`system/`](system/), [`install/`](install/) | systemd-Units, Kiosk-Härtung, Installation und Rückweg |
| [`werkzeuge/`](werkzeuge/) | Ausliefern, Geräteprüfung, RetroPie-Erweiterung, Anleitungen und Bildschirmfotos erzeugen |
| [`tests/`](tests/) | Unittests und Oberflächentests mit Playwright |

Rund 2600 automatische Tests prüfen Server, Oberfläche und Navigation vor jeder Auslieferung. Mehr dazu in der [Entwickler-Dokumentation](docs/ENTWICKLUNG.md): Grundsätze, Architektur, Schnittstellen,
Datenablage, Sicherheit, Tests, Ausliefern und die Lehren aus der Entwicklung.

## Entwickeln

```bash
make venv          # einmalig: Playwright und shellcheck in .venv
cp config/beispiel/einstellungen.js config/einstellungen.js   # persönliche Werte (nicht versioniert)
cp config/beispiel/pi.mk config/pi.mk                         # Zielgerät (nicht versioniert)
make check         # statische Prüfungen
make test          # alle Tests
make bildschirmfotos   # die Bilder in docs/bilder neu erzeugen
python3 werkzeuge/titelbild_github.py   # das Titelbild dieser Seite
```

## Lizenz

Nur private Nutzung im eigenen Haushalt ([LICENSE](LICENSE)); Versionen bis 8.0.0 erschienen unter MIT. Die Emoji-Schrift in `web/fonts/` ist ein Ausschnitt aus Noto Color Emoji (SIL Open Font License 1.1,
siehe [Lizenztext](web/fonts/LIZENZ-Noto-Color-Emoji.txt)). Die 3D-Bilder in `web/icons/` stammen aus
[Fluent Emoji](https://github.com/microsoft/fluentui-emoji) von Microsoft (MIT, [Lizenztext](web/icons/LIZENZ-fluentui-emoji.txt)). Spielbilder lädt der Scraper zur Laufzeit aus den freien
[libretro-thumbnails](https://github.com/libretro-thumbnails); sie sind nicht Teil dieses Repositorys. ROMs,
Kickstart-Dateien und Filme liegen nicht bei.
