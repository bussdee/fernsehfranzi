# Eigene Band-Songs für die Bass-Bühne

So wird aus einem Lied ein Band-Song, zu dem euer Kind Bass spielt: mit echter Aufnahme, drei Schwierigkeitsstufen und Karaoke-Text.
Wie das Werkzeug innen arbeitet, steht in [BASS-LERNEN.md](BASS-LERNEN.md#43-fertige-yue2-songs--drei-stufen-yue_basspy-neu-in-81).

## Was ihr braucht

- einen Linux-PC mit dem FernsehFranzi-Ordner
- `ffmpeg` und die Python-Pakete `numpy` und `scipy`, unter Ubuntu oder Mint:

```bash
sudo apt install ffmpeg python3-numpy python3-scipy
```

- YuE2, ein KI-Programm, das aus Stil und Text ein ganzes Lied macht. Es gehört nicht zu FernsehFranzi und braucht eine starke Grafikkarte.

## 1. Lied erfinden

- **Stil** beschreiben, zum Beispiel: „fröhlicher Kinder-Rock, klares Schlagzeug, gleichmäßiges Tempo“.
- **Text** mit `[Verse]` und `[Chorus]` gliedern. Der Refrain ist wichtig: Aus ihm entstehen die Basslinien.
- **Takt:** 4/4 oder 2/4. Andere Taktarten gehen nicht.
- **Tempo:** Zum Lernen passen 70 bis 100 Schläge in der Minute.

Ein kurzer Text zum Ausprobieren, frei verwendbar:

```
[Verse]
Die Sonne klettert übers Dach,
der Regen macht noch keinen Krach.

[Chorus]
Wir spielen laut, wir spielen leis,
wir drehen uns mit dir im Kreis.
```

## 2. Dateien einsammeln

Je Lied ein Ordner, sein Name wird der Titel. Aus der Ausgabe von YuE2 gehören drei Dateien hinein:

| Datei | Wofür |
|---|---|
| `audio.flac` | Die Aufnahme. Sie spielt auf der Bühne. |
| `score.abc` | Die Partitur: Takt, Tempo, Tonart und die Teile des Liedes |
| `request.json` | Liedtext und Stil, für Karaoke und die Anzeige |

```
Meine Lieder/
├── Sonne überm Dach/
│   ├── audio.flac
│   ├── score.abc
│   └── request.json
└── Im Kreis/
    ├── Rock/      (audio.flac, score.abc, request.json)
    └── Reggae/    (audio.flac, score.abc, request.json)
```

Mehrere Fassungen eines Liedes kommen in Unterordner. Die Hauptfassung bekommt alle drei Stufen, die anderen erscheinen als Fassungen „zum Spaß“.

## 3. Packen

Im FernsehFranzi-Ordner:

```bash
bash werkzeuge/songs_packen.sh "/Pfad/zu/Meine Lieder"
```

Danach liegt in `Meine Lieder/Fertig/` je Lied eine ZIP-Datei und unter `Hörproben/` der Refrain mit der Basslinie darüber. Hört kurz hinein. Passt die
Linie nicht, hilft meist ein neuer Durchgang in YuE2 mit klarerem Schlagzeug.

## 4. Hochladen

Eltern-Seite am PC öffnen: **Musik & Hörbücher → Bass-Abenteuer → Band-Songs**, ZIP-Datei auswählen. Der Song steht sofort auf der Bass-Bühne:

| Stufe | Was das Kind spielt |
|---|---|
| 🌱 Grundton | Ein Ton je Takt |
| 🎸 Groove | Vier gleichmäßige Viertel |
| 🔥 Profi | Achtel mit Quinte, Oktave und Übergängen |

## Ohne YuE2

Eine eigene Aufnahme (MP3, FLAC oder WAV) unter „Band-Songs“ hochladen und eine Linie aus „Meine Songs“ zuordnen. Die Linie kann ein eingefügter Tab sein.

## Fremde Lieder

Texte und Melodien anderer Leute gehören ihnen. Solche Lieder bleiben bei euch zu Hause und werden nicht weitergegeben, auch nicht als ZIP-Datei. Frei sind eigene Texte
und alte Volkslieder.
