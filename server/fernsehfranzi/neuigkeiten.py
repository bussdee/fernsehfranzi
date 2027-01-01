"""FernsehFranzi 8.0.270 - Franzi erzählt, was es Neues gibt (Teil ihres Sprach-Archivs).

Regel (Sebastian, 17.12.2026):
  * Jedes kleine Update (8.0.x → 8.0.x+1) ERWEITERT diesen Bereich: zur neuen Version kommen 1–3 Sätze in NEUES.
  * Jede größere Version (z. B. 8.0 → 8.1) TAUSCHT den Bereich aus: die Einträge der alten Reihe werden gelöscht,
    die neue Reihe beginnt mit den Sätzen zu ihren großen Neuerungen.
Franzi sagt nur Sätze der Reihe, die gerade läuft (gleiche erste zwei Stellen wie VERSION). Die neuesten Versionen
kommen öfter dran, ältere seltener. Sätze sind für das Kind geschrieben: was es Neues gibt und wo es das findet.
Nie technische Dinge (Fehlerbehebungen, Elternbereich, Server) - nur, was das Kind sehen oder spielen kann.
"""
import re

# Version -> Sätze (neueste unten anfügen)
NEUES = {
    "10.0.0": ["Oben auf der Startseite hängt jetzt ein Zettel: „Heute für dich“. Da steht alles, was du heute machen kannst! 📋",
               "Du willst wissen, was es hier alles gibt? Öffne „Heute für dich“ und geh auf „Alles entdecken“. 🧭",
               "Im Jam-Keller spielst du Bass, wie du willst. Die Band macht einfach mit! 🎷",
               "In der Konzerthalle warten berühmte Melodien auf deinen Bass. 🎻",
               "Musik an und dann malen: Mein Player spielt jetzt weiter, wenn du etwas anderes machst. 🎵",
               "Bau dein eigenes Rätsel! Die Werkstatt findest du beim Zauberstift. 🛠️",
               "Achtung, fertig, los! Am Hafen der Inselreise starten jetzt Regatten. ⛵",
               "In der Tierrettung gibt es eine Savanne und einen Bambuswald. Ob dort ein Panda wohnt? 🐼",
               "Beim Einschlafen siehst du jetzt mein Zimmer. Schau mal, was im Fenster funkelt! 🌙",
               "Wenn du kurz weg bist, bauen viele bunte Franzis eine Uhr. Hast du sie schon gesehen? 👷",
               "Bei den Handy-Spielen lenkst du jetzt mit dem Daumen. Das klappt viel genauer! 📱"],
}
NEUESTE = 5                      # so viele Versionen gelten als „ganz neu“ (öfter gesagt)


def _teile(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) + (0, 0, 0)[len(re.findall(r"\d+", str(v))[:3]):]


def reihe(v):
    return _teile(v)[:2]


def aktuell(version):
    """[(gewicht, text)] für die laufende Reihe bis einschließlich `version` - ganz neue öfter."""
    jetzt = _teile(version)
    passend = sorted((v for v in NEUES if reihe(v) == jetzt[:2] and _teile(v) <= jetzt), key=_teile)
    neu = set(passend[-NEUESTE:])
    return [(1.5 if v in neu else 0.4, t) for v in passend for t in NEUES[v]]
