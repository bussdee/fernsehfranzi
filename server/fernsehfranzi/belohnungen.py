"""FernsehFranzi 9.0.6 - Belohnungen: Alles bringt Diamanten, wie viele stellen die Eltern ein.

Bildschirmzeit gibt es nicht als Belohnung. Zeit schenken die Eltern (Elternbereich, Telegram, Gutscheine); erlauben sie es, tauscht das Kind
seit 9.3 Diamanten im Shop gegen Zeit (zeittausch.py).

Einstellung der Person „belohnungen“: {id: Anzahl}, 0 = keine Diamanten dafür. Fehlt etwas, gilt die Vorgabe aus TABELLE.
Eigene Felder behalten: Schatztruhe und Serie (motivation), Lernzeit (familie.lernbonus), Ämter (meintag.aufgaben[].sterne) und
die Höchstzahl je Tag beim Lernen (lernen.diamanten_tag).
Gebucht wird dort, wo etwas geschafft wird - immer über ``Hub.diamanten_geben`` mit einem Schlüssel gegen doppelte Buchungen.
"""
HOECHSTENS = 20
# (id, Symbol, Text für die Eltern, Vorgabe, Gruppe)
TABELLE = (
    ("tagesaufgabe", "⭐", "Eine Tagesaufgabe geschafft", 1, "Jeden Tag"),
    ("alle_aufgaben", "🔥", "Alle Tagesaufgaben geschafft", 1, "Jeden Tag"),
    ("liste", "📋", "Eine Liste in „Mein Tag“ pünktlich", 2, "Jeden Tag"),
    ("ranzen", "🎒", "Ranzen gepackt", 1, "Jeden Tag"),
    ("ranzen_frueh", "⏰", "Ranzen vor 18 Uhr gepackt (dazu)", 1, "Jeden Tag"),
    ("lesen", "📖", "Lesepass: Tagesziel erreicht", 1, "Jeden Tag"),
    ("zaehne", "🦷", "Zahnputz-Spiel gründlich geschafft (1× am Tag)", 1, "Jeden Tag"),
    ("bewegung", "🤸", "Bewegungspause mitgemacht (bis 3× am Tag)", 1, "Jeden Tag"),
    ("tagesrunde", "📚", "Tagesrunde im Lernort gut geschafft", 1, "Lernen"),
    ("sitzt", "🎯", "Eine Lern-Station sitzt", 1, "Lernen"),
    ("gekonnt", "🏅", "Eine Lern-Station ist gekonnt", 1, "Lernen"),
    ("bass_tag", "🎸", "5 Minuten Bass geübt (1× am Tag)", 2, "Bass"),
    ("bass_mission", "🌟", "Eine Bass-Mission zum ersten Mal geschafft", 1, "Bass"),
    ("bass_quest", "🎯", "Bass-Mission des Tages geschafft", 1, "Bass"),
    ("ueben", "📝", "Übungsplan im Musikstudio geschafft", 1, "Bass"),
    ("duo", "🤝", "Am selben Tag gelernt und Bass geübt", 1, "Bass"),
    ("stolz", "🤩", "Franzi ist stolz (die Laune stellt ihr selbst ein)", 3, "Extra"),
    ("retro_abzeichen", "🏅", "Ein Abzeichen in einem Retro-Spiel geschafft (bis 5× am Tag)", 1, "Extra"),
    ("versteck", "🙈", "Franzi im Labyrinth gefunden (1× am Tag)", 0, "Extra"),
)
VORGABE = {k: n for k, _, _, n, _ in TABELLE}
BEWEGUNG_TAG = 3


def einstellungen(roh):
    roh = roh if isinstance(roh, dict) else {}
    return {k: roh[k] if _gut(roh.get(k)) else n for k, n in VORGABE.items()}


def _gut(n):
    return isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= HOECHSTENS


def pruefe(roh):
    if not isinstance(roh, dict) or set(roh) - set(VORGABE) or not all(_gut(n) for n in roh.values()):
        raise ValueError("Belohnungen: je Punkt 0 bis %d Diamanten." % HOECHSTENS)
    return einstellungen(roh)


def fuer_eltern(roh):
    e = einstellungen(roh)
    return [{"id": k, "symbol": s, "text": t, "anzahl": e[k], "vorgabe": n, "gruppe": g} for k, s, t, n, g in TABELLE]


def aus_minuten(minuten):
    """Alte Einstellung in Minuten: je 5 Minuten ein Diamant, mindestens einer."""
    return max(1, minuten // 5) if _ganz(minuten) and minuten > 0 else 0


def _ganz(n):
    return isinstance(n, int) and not isinstance(n, bool)


def text(n):
    return "%d %s" % (n, "Diamant" if n == 1 else "Diamanten")
