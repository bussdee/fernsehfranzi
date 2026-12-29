"""FernsehFranzi 9.1.1 - Kategorien für den Musik-Shop: Aus den vielen Stilnamen von MusicBrainz werden ein paar, die ein Kind versteht.

Stile stehen je Album in den Infos (metadaten: "stile"). Fehlen sie, zählen die anderen Alben desselben Künstlers und der Ordnername.
"""
import collections
import re

# (Kürzel, Symbol, Name, Muster) - das erste passende Muster zählt, darum stehen die genaueren oben
KATEGORIEN = (
    ("kinder", "🧸", "Kinderlieder", r"child|kinder|lullab|schlaflied"),
    ("film", "🎬", "Filmmusik & Musicals", r"soundtrack|score|musical|filmmusik|\bost\b|disney"),
    ("metal", "🤘", "Metal", r"metal|djent|screamo|post-hardcore"),
    ("schlager", "💃", "Schlager & Volksmusik", r"schlager|volksm|volkst|austropop"),
    ("hiphop", "🎤", "Hip-Hop & Rap", r"hip[ -]?hop|\brap\b|\btrap\b|grime|drill"),
    ("pop", "✨", "Pop", r"dance-pop|synth-?pop|electropop|teen pop|boy band|k-pop"),
    ("tanz", "🎹", "Elektro & Tanzmusik", r"electro|techno|house|trance|\bdance|edm|eurodance|drum and bass|big beat|dubstep|breakbeat|breaks|hardstyle|ambient|\bidm\b|downtempo"),
    ("folk", "🏰", "Folk & Mittelalter", r"folk|medieval|mittelalter|celtic|country|bluegrass|singer-songwriter|a cappella|americana"),
    ("klassik", "🎻", "Klassik", r"classical|klassik|opera|baroque|orchestral"),
    ("soul", "🎷", "Soul, Reggae & Jazz", r"soul|r&b|funk|reggae|jazz|blues|\bska\b|dancehall|swing|gospel"),
    ("rock", "🎸", "Rock & Punk", r"rock|punk|grunge|indie|alternative|new wave|deutschrock|gothic|industrial|hardcore"),
    ("pop2", "✨", "Pop", r"pop|disco|neue deutsche welle|\bndw\b|ballad|chanson|easy listening"),
)
REST = ("rest", "🎵", "Noch mehr Musik")
_MUSTER = [(k.rstrip("2"), re.compile(m, re.I)) for k, _, _, m in KATEGORIEN]
NAMEN = dict({k: (s, n) for k, s, n, _ in KATEGORIEN if not k.endswith("2")}, rest=REST[1:])
REIHENFOLGE = ("kinder", "pop", "rock", "hiphop", "tanz", "film", "metal", "schlager", "folk", "soul", "klassik", "rest")
_ORDNER = re.compile(r"kinderlied|schlaflied|kinder-|\bfür kinder|rolf zuckowski|schlümpfe|giraffenaffen", re.I)


def kategorie(stile):
    """Kürzel oder None. Vorne stehende Stile (die meistgenannten) wiegen mehr; „Kinder“ und „Film“ gewinnen immer."""
    punkte = collections.Counter()
    for i, s in enumerate(stile or []):
        k = next((k for k, m in _MUSTER if m.search(str(s))), None)
        if k in ("kinder", "film"):
            return k
        if k:
            punkte[k] += max(1, 8 - i)
    return punkte.most_common(1)[0][0] if punkte else None


def zuordnen(eintraege):
    """[(pfad, künstler, stile)] -> {pfad: Kürzel}. Alben ohne Stil bekommen den häufigsten ihres Künstlers."""
    eigene = {}
    je_wer = collections.defaultdict(collections.Counter)
    for pfad, wer, stile in eintraege:
        k = kategorie(stile) or ("kinder" if _ORDNER.search(pfad) else None)
        if k:
            eigene[pfad] = k
            je_wer[wer.lower()][k] += 1
    je_wer.pop("verschiedene", None)
    return {p: eigene.get(p) or (je_wer[w.lower()].most_common(1)[0][0] if je_wer.get(w.lower()) else "rest") for p, w, _ in eintraege}
