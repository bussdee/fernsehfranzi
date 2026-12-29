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
    "9.1.0": ["In Malen gibt es jetzt Sprühdose, Glitzer und Regenbogen – und deine Sticker kannst du aufkleben! 🎨",
              "Der Bass zeigt dir jetzt den Takt: Zupf genau dann, wenn der Knopf aufleuchtet! 🎸",
              "Im Bass-Abenteuer warten viele neue Übungen und Lieder auf dich. Welches spielst du mir vor? 🎵",
              "Malen, Fotos und Gestalten haben jetzt einen eigenen Bereich: Kreativ! 🖍️",
              "Schau mal in „Mein Tag“: Auf den Karten siehst du sofort, was noch auf dich wartet. ☀️",
              "In „Mein Konto“ siehst du auf einen Blick deine Zeit, deine Diamanten und deine Sticker. 💎",
              "Eine Urkunde geschafft? Du kannst sie jetzt gleich ausdrucken und aufhängen! 🖨️"],
    "9.1.1": ["In der Musik-Kachel findest du jetzt auch deine Hörbücher – und Gute Nacht gleich daneben! 🎧",
              "Hörbücher kannst du jetzt auch am Tag hören. Schau in der Musik oben auf „Hörbücher“! 📖",
              "Im Musik-Shop kannst du jetzt richtig stöbern: Pop, Rock, Kinderlieder und viel mehr! 🛍️"],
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
