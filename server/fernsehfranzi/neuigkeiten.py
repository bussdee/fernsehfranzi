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
    "9.0.0": ["Juhu, bei uns ist alles neu! Schau dich um – jeder Bereich sieht jetzt schöner aus! ✨",
              "Die Videothek ist offen! Mit deinen Diamanten leihst du dir einen Film aus – such dir einen richtig guten aus. 🎬",
              "Du hast jetzt ein richtiges Postfach! Schreib Oma, Mama oder Papa eine Nachricht. ✉️",
              "Im Musikstudio kannst du jetzt mehrere Spuren aufnehmen: erst den Bass, dann singst du dazu! 🎸",
              "Schreib dein eigenes Lied! Drück OK auf einer Zeile, dann kommt eine Tastatur – oder du sprichst einfach. 📝",
              "Im Lernort wartet jeden Tag eine kleine Runde auf dich. Schaffst du alle Stationen? 🏅",
              "In „Mein Tag“ siehst du morgens gleich, wie das Wetter wird und was heute ansteht! ☀️",
              "Alle meine Spiele sind neu gemalt! Welches gefällt dir am besten? 🎨"],
    "9.0.2": ["Bei „Detektiv & Abenteuer“ kannst du echte Fälle lösen! Findest du heraus, wer es war? 🔎",
              "An besonderen Tagen gibt es in der Videothek Film-Pakete: mehrere Filme zusammen, das ist günstiger! 🎁",
              "Im Musikstudio steht jetzt überall, was du dort machen kannst. Bau doch mal einen Takt! 🎵"],
    "9.0.3": ["Fertig gemalt in Tux Paint? Halte STOP auf der Fernbedienung, dann bist du wieder bei mir! 🎨"],
    "9.0.4": ["Dein Zeichenstift hat zwei Tasten! Was sie machen, suchst du dir bei Gestalten in „Mein Zeichentablett“ aus. 🖊️",
              "Du willst noch Diamanten holen? In „Mein Konto“ zeigt dir „Verdienen“, wo noch welche warten! 💎",
              "Hast du ein schönes Bild gemalt? Frag Mama und Papa, ob es aus dem Drucker kommen darf! 🖨️"],
    "9.0.5": ["Deine Bilder kommen jetzt schneller aus dem Drucker! Welches druckst du als Nächstes? 🖨️",
              "Hausaufgabe geschafft? Hak sie in der Klassenkiste ab, dann können Mama und Papa sie gleich bestätigen! 📚"],
    "9.0.6": ["Meine Zähne sind ganz schmutzig! Putzt du sie mir mit deiner neuen Zahnbürste? Pass auf die Zahnteufelchen auf! 🦷",
              "Drück die 0 und sag „Spiel“ und deine Lieblingsband – dann suche ich dir die Musik heraus! 🎵",
              "Schau mal nach oben: Da stehen jetzt deine Diamanten. Such dir in „Mein Konto“ etwas aus, auf das du sparst! 💎",
              "Jeden Tag wartet eine Bass-Mission auf dich. Lernst du am selben Tag auch noch, gibt es extra Diamanten! 🎸"],
    "9.0.7": ["Über mich gibt es jetzt ein richtiges Buch! Frag Mama oder Papa, dann schaut ihr es euch zusammen an. 📖"],
    "9.0.8": ["Mein Buch gibt es jetzt auch aus Papier, mit vielen Bildern zum Blättern! 📖",
              "In der Videothek gibt es oben jetzt „Filme“ und „Serien“. Schau mal, was Mama und Papa für dich freigegeben haben! 🎬"],
    "9.0.9": ["In der Videothek haben die Serien jetzt eigene Reihen. Bei jeder Folge siehst du, wie lang sie ist und was sie kostet! 📺"],
    "9.0.10": ["Wenn ich krank bin, kannst du mit mir Doktor spielen! Danach geht es mir gleich viel besser. 🩺",
               "Bin ich mal traurig, dann drück auf „Franzi trösten“. Das hilft immer! 🤗"],
    "9.0.14": ["Abends macht die Videothek jetzt auch Feierabend. Dann hören wir zusammen eine Gute-Nacht-Geschichte! 🌙"],
    "9.0.13": ["Im Musikstudio kannst du wieder zu deinen Band-Songs singen und spielen. Welchen nimmst du zuerst? 🎤"],
    "9.0.12": ["Bleibt der Fernseher mal hängen? Dann wartest du kurz, und ich wache von allein wieder auf! 💤"],
    "9.0.11": ["Die Videothek sieht ganz neu aus! Es gibt viel mehr Reihen, und jeden Tag schlage ich dir etwas anderes vor. 🍿",
               "Manche Serien kannst du jetzt einmal kaufen und für immer behalten. 💎"],
    "9.0.1": ["Deine Lieblingsfarbe leuchtet jetzt auf noch mehr Seiten – schau mal in den Kalender! 🎨"],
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
