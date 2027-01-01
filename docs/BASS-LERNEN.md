# Bass lernen mit Lieblingssongs – Technik und Aufbau

Stand: FernsehFranzi 8.1 · Grundlage für eine eigene App („Lieblingssong importieren, auf Bass/Gitarre lernen“)

Dieses Dokument beschreibt das Bass-Projekt von FernsehFranzi als Ganzes: wie ein Song hineinkommt (Tabs, Notenplan,
fertige KI-Aufnahme), wie daraus spielbare Linien in drei Schwierigkeitsstufen werden, wie das Mikrofon das Spiel
erkennt und bewertet und wie Kinder Schritt für Schritt weiterkommen. Am Ende steht, was sich für eine Android-App
übernehmen lässt und was neu gebaut werden muss.

---

## 1 · Die Idee in einem Satz

Das Kind spielt auf einem echten Bass **zur echten Aufnahme seines Lieblingssongs**. Das Mikrofon hört zu, der
Bildschirm zeigt die nächsten Töne wie Noten auf einer Laufbahn, und am Ende gibt es Sterne. Jeder Song hat **drei
Linien**: 🌱 Grundton → 🎸 Groove → 🔥 Profi-Linie. Die nächste Stufe geht erst auf, wenn die vorige sitzt
(⭐⭐). So wird man mit denselben Songs immer besser.

Zwei Achsen machen das Üben fein abgestuft:

| | 🟢 Leicht (nur Takt) | 🟡 Mittel (leere Saite) | 🔴 Profi (Ton mit Griff) |
|---|---|---|---|
| **🌱 Grundton** – ein Ton je Takt | Einstieg | | |
| **🎸 Groove** – Viertel auf dem Grundton | | ← üblicher Weg → | |
| **🔥 Profi-Linie** – Achtel, Quinte, Oktave, Durchgänge | | | Meisterschaft |

* **Linien-Stufe** (Zeilen) = *was* gespielt wird. Eigene Linie je Stufe, aus der Aufnahme abgeleitet.
* **Bewertungs-Stufe** (Spalten) = *wie streng* gezählt wird. Dieselbe Linie, unterschiedliche Toleranz.

---

## 2 · Bausteine im Überblick

```
          Eltern / Werkzeug (Entwicklungsrechner)                          Fernseher (Pi 3, Chromium)
 ┌──────────────────────────────────────────────┐            ┌───────────────────────────────────────────────┐
 │ Tabs einfügen ─► bass-tab.js ─► Linie         │            │ bass-abenteuer.js  (Menüs, Bühne, Missionen)  │
 │ Linie ─► band_song_yue.py ─► ABC ─► YuE2 ─►   │  ZIP-Paket │   ├─ bass-audio.js     Mikro (getUserMedia)    │
 │          Aufnahme + song.json                 │ ─────────► │   ├─ bass-erkennung.js Tonhöhe (YIN), Anschläge│
 │ YuE2-Ausgabe ─► yue_bass.py ─► 3 Linien +     │  Upload im │   ├─ bass-rhythmus.js  Soll-Zeiten, Bewertung  │
 │          Einsätze + Karaoke-Text              │ Elternteil │   └─ bass-klang.js     Vorspiel-Töne           │
 └──────────────────────────────────────────────┘            │ karaoke.js  (gleiche Songs, Text im Takt)     │
                         Server (Python, auf dem Pi)          └───────────────────────────────────────────────┘
        bass_linien.py · band_songs.py · bass_lernen.py · kern.py (Hub) · web.py (Routen)
```

| Datei | Aufgabe |
|---|---|
| `server/fernsehfranzi/bass_linien.py` | Format und Prüfung einer Linie, eingebaute Kinderlieder, Ausgabe fürs TV |
| `server/fernsehfranzi/band_songs.py` | Band-Songs: Aufnahme + Linie(n) + Einsätze + Liedtext; ZIP-Import; Karaoke-Zeitmarken |
| `server/fernsehfranzi/bass_lernen.py` | Lernpfad: Missionen, Regionen, Fähigkeiten, Freischaltung (serverseitig geprüft) |
| `web/js/spiele/bass-tab.js` | Tabulatur-Text → Linie (reine Rechnung, in Node testbar) |
| `web/js/spiele/bass-erkennung.js` | Tonhöhe und Anschläge aus Mikrofon-Puffern (reine Rechnung) |
| `web/js/spiele/bass-rhythmus.js` | Soll-Zeiten, Zuordnung der Anschläge, Bewertung (reine Rechnung) |
| `web/js/spiele/bass-audio.js` | einzige Stelle mit `getUserMedia`; liefert nur Ereignisse |
| `web/js/spiele/bass-abenteuer.js` | Oberfläche: Weiterlernen, Bühne, Freies Spielen, Stimmen, Bass-Spiele |
| `werkzeuge/band_song_yue.py` | Linie → Notenplan → YuE2-Aufnahme → nachmessen → Paket |
| `werkzeuge/yue_bass.py` | fertige YuE2-Ausgabe → drei Linien, Einsätze, Karaoke → Paket |

---

### Takt sehen (ab 9.1)

* **Zupf-Tor:** Je Saite ein Knopf. Er bekommt einen Ring, wenn sein Ton gleich kommt, und leuchtet genau auf dem Schlag.
  Beim Greifen steht der Bund darin.
* **Taktstriche und Zähllampen** („1 und 2 und …“) laufen mit, auch beim Vorzählen und wenn der Klick Pause macht.
* **Sofort-Rückmeldung** nach jedem Zupfen: „Genau“, „zu früh“, „zu spät“ (`mitzaehler` in `bass-rhythmus.js`).
* `tonUhr` in `noten-bahn.js` richtet die Anzeige nach dem **gehörten** Ton: glatt mit `performance.now()`, abzüglich
  der Verzögerung der Tonausgabe.
* Übungen in Kurzschrift: `_uebung(…, "E . E3 A2", band=True, leise=[2], takt=3)` in `bass_lernen.py`.

---

## 3 · Datenformate

### 3.1 Linie (`bass_linien.pruefe`)

```json
{ "id": "l12", "titel": "Mein Riff", "tempo": 96, "teilung": 2,
  "schritte": [["E", 3], null, ["A", 5], ["A", 5], null, ["D", 0], ["E", 3], null] }
```

* `tempo` 40–160 Schläge/min, `teilung` = Schritte je Schlag (1 Viertel, 2 Achtel, 4 Sechzehntel).
* `schritte`: je Schritt `null` (Pause) oder `[Saite, Bund]`, Saiten `E A D G`, Bund 0–12, höchstens 128 Schritte
  (= 8 Takte in Sechzehnteln). Pausen am Ende werden abgeschnitten.
* Fürs TV wird daraus `muster` (`x`/`.`), `toene` (Tonnamen, H statt B) und `griffe` (Ton → Saite/Bund).

### 3.2 Band-Song (`band_songs.pruefe`)

```json
{ "titel": "Lieblingssong", "tempo": 122.0, "start": 2.27, "einsaetze": [18, 22, 26, 30],
  "gruppe": "Lieblingssong", "spass": false, "text": "Zeile 1\nZeile 2\n\nZeile 3 …",
  "stufen": [ { "name": "🌱 Grundton",    "linie": { "tempo": 122, "teilung": 1, "schritte": [...] } },
              { "name": "🎸 Groove",      "linie": { "tempo": 122, "teilung": 1, "schritte": [...] } },
              { "name": "🔥 Profi-Linie", "linie": { "tempo": 122, "teilung": 2, "schritte": [...] } } ] }
```

* `start` = Sekunde, in der **Takt 0** der Aufnahme beginnt; `einsaetze` = Takte, in denen die Linie einsetzt (Viertel
  erlaubt: `16.5`). Zwischen den Einsätzen hört das Kind zu.
* Statt `stufen` geht auch `"linie": "<id>"` – eine Linie aus „Meine Songs“ (ältere Pakete).
* `spass: true` = Spaß-Fassung (anderer Stil, ohne Sterne); `gruppe` verbindet sie mit dem Song.
* `text` = Karaoke: je Einsatz eine Strophe (Leerzeile trennt), die Zeilen verteilen sich über die Länge der Linie.
* Paket: ZIP, je Song ein Ordner mit `song.json` und der Aufnahme (ogg/opus/mp3/flac/wav), höchstens 30 Songs,
  40 MB. Der Server legt alles an oder – bei einem Fehler – nichts.

Am Fernseher wird jede Stufe zu einer eigenen Linie mit der Kennung `bs-<song>-<nr>` und zu einer eigenen Karte; die
Aufnahme liegt nur einmal auf dem Gerät.

---

## 4 · Wie ein Song hineinkommt – drei Wege

### 4.1 Tabs einfügen (`bass-tab.js`)

Die Eltern kopieren eine Bass-Tabulatur als Text (aus einem Liederbuch oder einer Tab-Seite) in „Meine Songs“. Es wird
nie etwas aus dem Netz abgerufen.

```
G|----------------|----------------|
D|----------------|-------5---5----|
A|-----3---3------|---3------------|
E|-0-------0---0--|-0--------------|
```

* Blöcke mit den Saitennamen werden erkannt (Groß/klein egal, `|` oder `:`), mehrere Blöcke werden aneinandergehängt;
  stehen in einer Spalte mehrere Töne, zählt der tiefste.
* **Rhythmus aus den Taktstrichen:** Jeder Takt ist vier Schläge lang, egal wie breit er im Text ist. Die Stelle im Takt
  wird auf Sechzehntel gerundet, dann wird die gröbste Teilung gewählt, die alle Töne trifft.
* Wiederholungszeichen und der übliche Füllstrich vorne werden herausgerechnet; Text hinter dem letzten Taktstrich
  („x2“) ist kein Ton. Hinweise („Tempo fehlt“, „zu lang, gekürzt“) zeigt die Seite an.

### 4.2 Eigene Linie → Notenplan → KI-Band (`band_song_yue.py`)

Für eine Linie aus „Meine Songs“ baut das Werkzeug einen **ABC-Notenplan** (Intro, die Melodie mehrmals, Zwischenspiele,
Outro – Tempo und Tonart wie die Linie) und lässt YuE2 die Band dazu spielen. Danach misst es die Aufnahme nach (Tempo,
Takt 0, wo die Melodie wirklich einsetzt, Stimmung in Cent) und packt `song.json` + Aufnahme.

### 4.3 Fertige YuE2-Songs → drei Stufen (`yue_bass.py`, neu in 8.1)

Anleitung zum Nachmachen: [BAND-SONGS.md](BAND-SONGS.md). `songs_packen.sh` ruft dieses Werkzeug mit `--fertig` auf (je Lied ein ZIP in `Fertig/`), 2/4-Takt geht seit 10.0.

Der Weg für Lieblingssongs: YuE2 hat aus Liedtext + Stil + Notenplan einen Song erzeugt. Je Fassung liegt ein Ordner mit
`audio.flac`, `score.abc` und `request.json` vor.

```
python3 werkzeuge/yue_bass.py "<Ordner mit Songs>" [--haupt <Fassung>] [--ziel <ZIP>] [--proben <Ordner>]
```

**Was im `score.abc` steht (und was nicht):** Takt, Tempo (`Q:`), Tonart (`K:`, kann wechseln), Liedteile als
Kommentar (`% intro`, `% verse`, `% chorus` …), die Gesangsmelodie (Stimme `Vocal`), oft Akkordsymbole (`"Gm"`, `"Gb/Db"`)
und manchmal eine Instrumentenstimme (`Ins`). **Eine Basslinie steht nicht darin** – YuE2 spielt den Bass frei dazu, und
ohne Akkordsymbole spielt jede Fassung eine andere Harmonie. Die Linie muss deshalb **aus der Aufnahme** kommen.

Ablauf je Fassung:

1. **Partitur lesen** – Takte, Liedteile, Gesangston je Viertel, Akkorde und Slash-Basstöne je Takt, Tonart je Takt.
2. **Tempo und Schlagraster** aus den Anschlägen (spektraler Fluss), ±3 BPM um das Partitur-Tempo.
3. **Takt 0 finden.** YuE2 setzt oft einige Takte Vorspiel vor Takt 0 (gemessen: 1–8 Takte). Gesucht wird bis 16 Takte weit:
   * mit Akkorden: Anteil der Takte, deren gemessener Basston zum Akkord passt (Grundton oder Slash-Bass) – trägt
     auch bei Rap ohne Gesangsmelodie;
   * ohne: Gesangsmelodie gegen das Klangbild über 150 Hz.
4. **Bass messen:** Spektrogramm (8192er-Fenster) → **Schlagzeug entfernen** (harmonisch/perkussiv über Medianfilter
   quer und längs) → je Schlag ein Gewicht für jeden Bass-Ton E1–G3 aus Grundton + 2. + 3. Oberton → Tonklassen.
   Ergebnis: gemessener Basston je Takt.
5. **Schleife suchen:** das häufigste wiederkehrende Stück (8, sonst 4 Takte) innerhalb der Aufnahme; gleich heißt
   „höchstens ein Takt anders“. Gewertet wird die Abdeckung, Phrasenanfänge (alle 4 Takte ab Teilbeginn) und der
   Refrain zählen mehr. Jede Wiederholung wird ein Einsatz (höchstens 16).
6. **Grundtöne festlegen:** das Bass-Gewicht aller Wiederholungen summieren, je Takthälfte den stärksten Leiterton
   der Tonart nehmen (leiterfremd nur, wenn er klar vorn liegt). Wechselt der Ton in der Taktmitte deutlich, zählt die
   zweite Hälfte extra.
7. **Drei Linien bauen** (Griffe tief am Hals, leere Saiten bevorzugt, Quinte/Oktave nahe am Grundton-Bund):
   * 🌱 Grundton – ein Ton je Takt (bzw. je Hälfte bei Wechsel), Viertel-Raster,
   * 🎸 Groove – vier Viertel auf dem Grundton,
   * 🔥 Profi – Achtel: Grundton, Grundton, Quinte, Oktave, Quinte, Durchgangston (Halbton) zum nächsten Grundton.
     Passt die `Ins`-Stimme der Partitur zu den gemessenen Grundtönen, wird ihr Riff in die Bass-Lage gelegt.
   Jede Linie läuft durch `bass_linien.pruefe` – dieselben Regeln wie am Fernseher.
8. **Karaoke-Text:** Die Textteile aus `request.json` (`[Verse]`, `[Chorus]` …) werden der Reihe nach den gleichnamigen
   Liedteilen der Partitur zugeordnet und ihre Zeilen gleichmäßig über die Takte verteilt; je Einsatz kommen genau die
   Zeilen hinein, die in diesen Takten gesungen werden.
9. **Paket + Bericht + Hörprobe:** Die Hauptfassung (`--haupt`, sonst die Grundfassung ohne Zusatz im Namen bzw. die
   am sichersten gemessene) bekommt alle drei Stufen; die anderen Fassungen werden Spaß-Fassungen mit eigener
   Groove-Linie (Stil aus `request.json`, z. B. „Funk & Soul“). Zu jeder Fassung gibt es eine Hörprobe: der erste
   Einsatz der Aufnahme mit der Groove-Linie als Sinus-Bass darüber – zum Nachhören vor dem Hochladen.

**Wie gut ist das?** Prüfstein waren Songs mit Akkordsymbolen (bekannte Harmonie) in sieben Fassungen:

* Die alte Messung (Tonklassen 35–260 Hz ohne Schlagzeug-Trennung, Takt 0 nur ±1 Takt gesucht) traf die Akkorde in
  1–34 % der Takte und lag beim Takt 0 bis zu drei Takte daneben.
* Die neue Messung liefert in allen sieben Fassungen dieselbe Bassfolge. Wo sie von den Akkord-Grundtönen abweicht,
  spielt die Band tatsächlich den Slash-Bass (z. B. Db bei „Gb/Db“). Die Wiederholungen einer gefundenen Schleife
  stimmen zu 91–100 % überein.
* Der Bericht (`…-bericht.json`) nennt je Fassung: Tonart, Tempo, Takt 0, Einsätze, wie gleich die Wiederholungen
  sind, den Anteil des Bass-Gewichts auf den gewählten Tönen und die Grundtöne.

Der Test `tests/test_81_yue_bass.py` baut eine künstliche YuE2-Ausgabe (Bass-Schleife mit Obertönen, Bassdrum, Rauschen,
Gesang, zwei Takte Vorspiel) und prüft Takt 0, Schleife, Einsätze, Stufen, Spaß-Fassung, Karaoke und Hörprobe.

---

## 5 · Zuhören: Ton und Anschlag erkennen

`bass-audio.js` öffnet das Mikrofon **ohne** Echo-Unterdrückung, Rauschfilter und automatische Lautstärke (die
verfälschen tiefe Töne) und liefert ~12-mal je Sekunde Ereignisse; aufgenommen wird nichts.

`bass-erkennung.js` (reine Rechnung, in Node getestet):

* **Tonhöhe:** YIN-Verfahren für 30–420 Hz. Vorher Tiefpass ~1 kHz und Verkleinern auf ~5,5 kHz – so schafft der
  Raspberry Pi 3 eine Messung mit rund 60 000 Rechenschritten.
* **Ton passt** = gleicher Tonname, Oktave egal (über ein Raum-Mikro klingt ein tiefer Bass oft eine Oktave höher).
  Gegriffene Ziele heißen deshalb nie wie eine leere Saite.
* **Tonfolger:** macht aus Messungen Ereignisse – `anschlag` (Pegel springt), `ton` (mehrere gleiche Messungen),
  `unsicher` (laut, aber kein klarer Ton). Ein Ton wird erst nach neuem Anschlag oder Pause wieder gemeldet, damit
  „dreimal E“ dreimal zählt.
* **Einmessen:** Grundrauschen und Anschlagsschwelle je Raum (`bass_lernen.mikro_einmessen`).
* **Stimmen:** Abstand zur Ziel-Saite in Cent, geglättet (Median der letzten sieben klaren Messungen).

## 6 · Bewerten: Takt und Ton

`bass-rhythmus.js`: Für jeden Schritt der Linie gibt es eine Soll-Zeit (AudioContext-Uhr). Jeder Anschlag wird dem
nächsten Schlag zugeordnet:

| Abweichung | Wertung |
|---|---|
| ≤ 80 ms | sehr gut 🟢 |
| ≤ 150 ms | gut 🟡 |
| ≤ 250 ms | fast 🟠 |
| darüber | noch einmal ⚪ |

Eine **gleichbleibende Verzögerung** (Lautsprecher, Mikro, Reaktion) wird herausgerechnet: der Median der Abweichungen,
zwischen 40 ms zu früh und 150 ms zu spät. Gezählt wird also, wie *gleichmäßig* im Takt gespielt wird. Töne in Pausen
ziehen ab.

Auf der Bühne zählt je Bewertungs-Stufe: Leicht nur der Anschlag im Takt, Mittel zusätzlich die richtige leere Saite
(jeder Griff wird zur leeren Saite derselben Saite), Profi der richtige Ton mit Griff.

**Sterne:** ≥ 90 % Treffer ⭐⭐⭐, ≥ 70 % ⭐⭐, ≥ 40 % ⭐. Langsamer geübt gibt es höchstens ⭐. Die Bestwerte liegen
im Browser (`localStorage` `ff-bass-buehne`, Schlüssel `band-<id>@<leicht|mittel|profi>`).

**Mit der Aufnahme:** Die Linie wird an jeden Einsatz gelegt (`mitAufnahme`), die Aufnahme startet so, dass Takt 0 auf
der Soll-Zeit liegt; der erste Einsatz bekommt einen Vorzähler. Zwischen den Einsätzen hört das Kind zu.

## 7 · Weiterkommen: Freischalten

* **Stufen eines Songs:** 🌱 ist frei, 🎸 ab ⭐⭐ in 🌱, 🔥 ab ⭐⭐ in 🎸 (gleich welche Bewertungs-Stufe).
* **Nächster Song:** ab ⭐⭐ in der ersten Stufe des vorigen Songs – die neuen Songs kommen also schnell, die schweren
  Linien bleiben das Ziel.
* **Spaß-Fassungen** (anderer Stil): seit 8.0.314 sofort frei (vorher ab ⭐⭐ beim Song der Familie `gruppe`); ohne Sterne und Wertung.
* Am Ende einer Runde sagt die Bühne, was neu aufgegangen ist („🔓 Neue Stufe frei“, „🔓 Neuer Band-Song frei“).
* **Darstellung (8.0.309):** eine Setlist – je Song eine Zeile mit den Stufen und Spaß-Fassungen als Knöpfen, darunter
  eine Info-Zeile, die beim gewählten Knopf sagt, was ihn aufschließt. Für eine App ist das die Startseite eines Songs.

Daneben gibt es den **Lernpfad** (`bass_lernen.py`, 34 Missionen in Regionen: Instrument, Saiten, Rhythmus, Griffe …)
mit Voraussetzungen, Fähigkeiten und Wiederholung unsicherer Ziele. Der Server prüft jedes Ergebnis selbst.

## 8 · Karaoke mit denselben Songs

`band_songs.karaoke_marken`: je Einsatz eine Strophe, die Zeilen gleichmäßig über die Länge der Linie verteilt →
Text + Zeitmarke je Zeile. Ein Song mit Stufen erscheint in Karaoke nur einmal (die Länge kommt aus der ersten Stufe).

---

## 9 · Rechte und Privates

* Aufnahmen und Liedtexte gehören der Familie bzw. den Urhebern: Pakete liegen nur in `.local/` und auf dem Gerät, nie
  im Repository. Liedtexte echter Künstler werden nicht veröffentlicht.
* Tabs werden nur von Hand eingefügt, nie abgerufen. Keine Video-Downloads.
* Das Mikrofon wird nur ausgewertet (Pegel, Tonhöhe), nicht aufgenommen.

---

## 10 · Von hier zur eigenen Android-App

Ziel: „Lieblingssong importieren und auf Bass oder Gitarre lernen – wie bei FernsehFranzi.“

### 10.1 Was sich direkt übernehmen lässt

| Teil | Zustand | In der App |
|---|---|---|
| `bass-erkennung.js` (YIN, Tonfolger, Stimmen) | reine Rechnung, Node-Tests | 1:1 in einer WebView-App; für nativ (Kotlin) nach Kotlin übertragen, die Tests als Vorlage |
| `bass-rhythmus.js` (Soll-Zeiten, Bewertung, Versatz) | reine Rechnung | 1:1 bzw. übertragen |
| `bass-tab.js` (Tabs → Linie) | reine Rechnung | 1:1; für Gitarre 6 Saiten (E A D G H E) und Akkord-Spalten ergänzen |
| Formate Linie / Band-Song / Stufen | JSON, geprüft | als Datenmodell übernehmen (Room/SQLite statt JSON-Dateien) |
| Freischalt-Logik, Sterne | wenige Zeilen | übernehmen |
| `yue_bass.py`-Verfahren | numpy/scipy | siehe 10.3 |

### 10.2 Was neu gebaut werden muss

* **Audio:** Mikrofon mit niedriger Latenz (Android: Oboe/AAudio, `VOICE_RECOGNITION`- oder `UNPROCESSED`-Quelle,
  damit keine Rauschunterdrückung den Bass wegfiltert). Die Latenz unterscheidet sich je Gerät stark – deshalb
  unbedingt eine **Einmess-Runde** (Klick abspielen, Anschlag hören) und der Versatz-Ausgleich aus Kapitel 6.
  Kopfhörer per Bluetooth haben 150–300 ms Verzögerung: kabelgebunden empfehlen oder getrennt einmessen.
* **Wiedergabe synchron zur Bewertung:** Aufnahme und Soll-Zeiten auf derselben Uhr (Audio-Zeitstempel des Players).
* **Import des Lieblingssongs:** Datei vom Gerät wählen (Speicherzugriffs-Framework). Nur eigene Dateien – kein
  Herunterladen von Streaming-Plattformen.
* **Bedienung am Handy:** Laufbahn hochkant, große Ziffern für Bünde, Griffbrett-Ansicht, Tempo-Regler, Schleife
  einzelner Takte.

### 10.3 Analyse eines importierten Songs

Bei FernsehFranzi kommt die Analyse dem Notenplan von YuE2 zugute (Tempo, Taktart, Liedteile, oft Akkorde). Bei einem
beliebigen Lieblingssong fehlt der – die App muss alles aus der Aufnahme holen:

1. **Tempo und Schläge** – Anschlagskurve + Tempo-Suche wie hier, aber ohne Vorgabe: Kandidaten 60–180 BPM, Halb- und
   Doppeltempo prüfen. Taktbeginn über die Betonung (Bassdrum, Basston-Wechsel).
2. **Bass-Töne** – das HPSS-Verfahren aus Schritt 4 funktioniert ohne Lernmodell und ist für ein Handy schnell genug
   (eine Analyse einmal je Song, im Hintergrund). Deutlich genauer, aber schwerer, wäre eine Quellentrennung mit
   neuronalem Netz (Bass-Spur isolieren) – nur sinnvoll, wenn sie auf dem Gerät oder einem eigenen Server läuft.
3. **Tonart** – aus dem Tonklassen-Profil des ganzen Songs (Krumhansl-Profile); bestimmt die Leiter in Schritt 6.
4. **Liedteile** – Wiederholungen in der gemessenen Basston-Folge (Schritt 5) liefern Strophe/Refrain auch ohne
   Partitur.
5. **Drei Stufen** – wie in Schritt 7. Für Gitarre: 🌱 Grundton auf tiefer E/A-Saite, 🎸 Powerchords (Grundton +
   Quinte), 🔥 offene Akkorde oder Riff.
6. **Prüfen lassen:** Hörprobe (Linie als Ton über der Aufnahme) und eine einfache Korrektur-Ansicht (Grundton je
   Takt antippen und ändern). Eine automatische Analyse liegt nie bei 100 % – die Nachbesserung gehört zur App.

### 10.4 Gitarre statt Bass

* Tonhöhe: YIN-Bereich auf 80–1200 Hz erweitern; für Einzeltöne und Riffs reicht das.
* Akkorde sind mehrstimmig – YIN erkennt sie nicht. Für Akkord-Stufen eine Tonklassen-Erkennung (Chroma) des
  Mikrofons und Vergleich mit der Akkordvorlage; Anschläge wie beim Bass über den Pegelsprung.
* Tabs mit sechs Saiten und Akkordnamen über der Tabulatur (`Am`, `G/B`).

### 10.5 Reihenfolge für eine erste Version

1. Datenmodell + Bühne mit eingebauten Übungsliedern (ohne Import), Erkennung + Bewertung + Einmessen.
2. Tabs einfügen (Text) → Linie.
3. Import eigener Audiodatei mit Takt-Raster von Hand (Tempo tippen, Takt 0 setzen) + Linie aus Tabs.
4. Automatische Analyse (10.3) mit Hörprobe und Korrektur.
5. Gitarre.
