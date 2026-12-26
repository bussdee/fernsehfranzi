# FernsehFranzi – Demo zum Ausprobieren

Dieser Ordner ist eine **reine Webseite**. Er braucht keinen Raspberry Pi, kein Python, kein PHP und keine Datenbank.
Jeder Webspace, der Dateien ausliefert, reicht, auch reines PHP-Webhosting.

## Was Besucher sehen

- **`index.html`** ist der Rahmen:
  - der „Fernseher“ (16:9, passt sich an),
  - eine Fernbedienung zum Anklicken,
  - der Elternbereich im Handy-Rahmen.
- **Beispielkind „Mia“** mit Kacheln zum Ausprobieren: Franzi, Mein Tag, Kalender, Malen, Gestalten, Mein Konto, Musikstudio, Bass-Abenteuer und die eingebauten Spiele.
- **Schau-Kacheln** für alles, was einen echten Pi braucht (Videothek, YouTube, Lernort, Retro, Nachrichten …): OK zeigt Bilder und eine kurze Erklärung.
- **Übersicht** unter dem Fernseher mit denselben Texten, dazu Links zu GitHub und zum Unterstützen (PayPal). Beide öffnen eine fremde Seite, die Demo selbst lädt nichts von dort.
- **Bedienung:**
  - Pfeiltasten, `Enter` = OK, `Esc` = STOP (vorher einmal ins Bild klicken)
  - oder die Knöpfe der Fernbedienung rechts
- **Elternbereich nur zum Ansehen.** Jede PIN geht. Speichern geht nur für eines: Kacheln ein- und ausblenden.
- **Was der Browser sich merkt:** Abgehakte Schritte in „Mein Tag“ und ausgeblendete Kacheln. „↺ Demo zurücksetzen“ löscht beides.
- **Was nicht geht:** Es gibt keinen Server. Nichts wird gespeichert oder verschickt, nichts geht ins Internet.
  - Telegram, E-Mail, YouTube, Retro-Spiele, Filme und Sprachsteuerung zeigt die Demo nur als Bild mit Erklärung.
  - Spiele, die etwas speichern würden (Bestenlisten, Franzis Werte), fangen beim Neuladen wieder von vorn an.

## Hochladen

1. Den **ganzen Ordner** hochladen, mit allen Unterordnern: `css/`, `js/`, `bilder/`, `symbole/`, `fonts/`, `klang/`, `demo/`.
2. Aufrufen: `https://<adresse>/` (oder `…/index.html`).

**Wichtig – der Pfad:** Die Demo ist für eine **eigene Subdomain** gebaut. Sie liegt dort im Wurzelverzeichnis, also z. B. unter `https://demo.beispiel.de/`.

Soll sie in einem **Unterordner** liegen (z. B. `https://beispiel.de/fernsehfranzi-demo/`), muss sie dafür neu gebaut werden:

```bash
.venv/bin/python werkzeuge/demo_bauen.py --basis /fernsehfranzi-demo/
```

Sonst fehlen Bilder und Skripte, weil die Seiten feste Pfade wie `/bilder/…` benutzen.

## Neu bauen (im FernsehFranzi-Repository)

```bash
.venv/bin/python werkzeuge/demo_bauen.py
```

- Das Ergebnis liegt in `.local/demo/fernsehfranzi-demo/`.
- Das Werkzeug startet lokal einen echten FernsehFranzi-Server mit den Beispieldaten von Mia.
- Chromium klickt alle Demo-Kacheln und den Elternbereich durch und zeichnet die Antworten auf (`demo/demo-daten.json`).
- Die Demo-Schicht (`demo/demo-shim.js`) beantwortet daraus alle Anfragen im Browser.
- Texte und Bilder der Schau-Kacheln stehen in `werkzeuge/demo/schau.json`, die Bilder kommen aus `docs/bilder/buch/`.
- Neu bauen lohnt sich bei jeder größeren Version.
- Der Test `tests/test_80306.py` baut die Demo, klickt sie durch und prüft, dass keine privaten Daten drinstehen.

## Größe

Etwa 25 MB, die meisten davon Bilder. Die Handbuch-PDFs sind nicht dabei.
