"""FernsehFranzi 6.9.61 (8.0.255 mehr Sätze) - Was Franzi auf der Startseite sagt.

Grund-Sprüche kommen immer aus der Lage (Wetter, Aufgaben, Routinen, geschafft oder nicht geschafft) - freundlich, nie
beschämend. Weitere Arten (Witze, Ordnungs-Tipps, Schule und Kleidung) schalten die Eltern einzeln ein, dazu eigene Texte.
Keine fremden Quellen. Einstellung im Feld "franzi" → "sprueche":
    {"witze": false, "ordnung": false, "schule": false, "eigene": [{"text": "...", "anlass": "immer"}]}
"""
import collections
import random

from . import neuigkeiten

ARTEN = ("witze", "ordnung", "schule")
ANLAESSE = {"immer": "immer", "morgens": "morgens", "abends": "abends", "schule": "vor einem Schultag",
            "wochenende": "am Wochenende", "geschafft": "wenn etwas geschafft ist", "witz": "als Witz"}
EIGENE_MAX, TEXT_MAX = 40, 120
BASS_ZIEL_MIN = 5            # wie die Tagesaufgabe „Bass üben“ (motivation.BASS_MIN)
VORGABE = {"witze": False, "ordnung": False, "schule": False, "eigene": []}

WETTER = {
    "sonne": ["Die Sonne scheint! Gehst du heute raus?", "So ein schönes Wetter – perfekt zum Spielen draußen!", 'Die Sonne kitzelt mich an der Nase! ☀️', 'Heute ist Eis-Wetter, oder?', 'Sonnencreme nicht vergessen!'],
    "regen": ["Es regnet … gut, dass wir es hier gemütlich haben.", "Pitsch, patsch! Vergiss die Regenjacke nicht.", 'Regentropfen klingen wie Musik.', 'Perfektes Wetter für Pfützen-Springen! 🌧️', 'Bei Regen ist Basteln am schönsten.'],
    "schnee": ["Schnee! Baust du einen Schneemann für mich?", "Brrr, alles weiß draußen – zieh dich warm an!", 'Schneeballschlacht? Ich bin dabei! ❄️', 'Jede Schneeflocke sieht anders aus – wusstest du das?'],
    "kalt": ["Ganz schön kalt heute – Mütze auf!", "Kalt draußen! Ein warmer Kakao wäre jetzt was.", 'Handschuhe an, sonst frieren die Finger!', 'Ich kuschel mich in meinen Schal. 🧣'],
}
ZEIT = {
    "morgens": ["Guten Morgen! Hast du gut geschlafen?", "Ein neuer Tag – ich freu mich drauf!", 'Frühstück schon gehabt? 🥣', 'Guten Morgen, Sonnenschein!', 'Heute wird bestimmt ein toller Tag.', "Zähne geputzt? Dann kann's losgehen!"],
    "mittags": ["Na, wie war dein Tag bis jetzt?", "Zeit für eine kleine Pause!", 'Hunger aufs Mittagessen?', "Halbzeit für heute – wie läuft's?", 'Was war das Lustigste heute?', 'Ein bisschen frische Luft wäre jetzt gut.'],
    "abends": ["Bald ist Schlafenszeit … aber erst noch ein bisschen Zeit für uns.", "Was war heute das Schönste?", "Der Tag war lang – jetzt wird's gemütlich.", 'Hast du heute was Neues gelernt?', 'Bald gehen die Sterne an. ✨', 'Schlafanzug schon bereit?'],
}
ROUTINE_JETZT = ["Jetzt ist {name}-Zeit! Noch {offen} – wir schaffen das!", "Los geht's mit {name}! Ich mach mit.",
                 "{name}: nur noch {offen}, dann haben wir es!"]
ROUTINE_GESCHAFFT = ["{name} geschafft – super gemacht! 💛", "Juhu, {name} ist fertig! Ich bin stolz auf dich.",
                     "{name} erledigt – High five! ✋", "Wow, {name} ist geschafft! Das feiern wir!"]
ROUTINE_NICHT = ["{name} hat heute nicht ganz geklappt – morgen schaffen wir das zusammen!",
                 "Nicht schlimm wegen {name} – morgen ist ein neuer Tag."]
AUFGABE = ["Ich würde heute auch gern helfen: {text}!", "Hast du schon an „{text}“ gedacht? Ich helfe mit!",
           "Kleine Erinnerung: {text}. Du schaffst das!"]
STERN = ["Ein Diamant! Du bist toll! 💎", "Wow, schon wieder ein Diamant – ich platze vor Freude!", "Funkel, funkel – der ist für dich! 💎",
        "Noch ein Diamant! Du bist ja ein Schatzsucher!", "Klasse gemacht – das glitzert richtig!"]
WITZE = [
    "Was macht ein Pirat am Computer? Er drückt die Enter-Taste! ⚓",
    "Warum können Geister so schlecht lügen? Weil man durch sie hindurchsieht! 👻",
    "Was ist grün und klopft an die Tür? Ein Klopfsalat! 🥬",
    "Wie nennt man einen Bumerang, der nicht zurückkommt? Stock! 🪵",
    "Was sitzt auf dem Baum und schreit „Aha“? Ein Uhu mit Sprachfehler! 🦉",
    "Was ist braun, klebrig und läuft durch die Wüste? Ein Karamel! 🐪",
    "Warum gehen Ameisen nicht in die Kirche? Weil sie Insekten sind! 🐜",
    "Was liegt am Strand und spricht undeutlich? Eine Nuschel! 🐚",
    "Welcher Fernseher ist der lustigste? Na ich! 📺",
    "Was macht eine Wolke, wenn es juckt? Sie sucht einen Wolkenkratzer! ☁️",
    'Was ist rot und schlecht für die Zähne? Ein Ziegelstein! 🧱',
    'Warum schwimmen Fische nicht im Salzwasser? Weil Pfeffer sie zum Niesen bringt! 🐟',
    'Was macht ein Clown im Büro? Faxen! 🤡',
    'Welches Tier kann am besten springen? Der Hochstapler! 🦘',
    'Was ist weiß und stört beim Essen? Eine Lawine! ❄️',
    'Was sagt die große Briefmarke zur kleinen? Bist du schon frankiert? ✉️',
    'Wie heißt ein Schneemann mit Sonnenbrand? Pfütze! ☀️',
    'Was ist orange und wandert durch die Berge? Eine Wanderine! 🍊',
    'Warum ist die Banane krumm? Weil niemand in den Urwald zog und sie gerade bog! 🍌',
    'Was machen zwei wütende Schafe? Sie kriegen sich in die Wolle! 🐑',
    'Was ist das Lieblingsessen von Gespenstern? Buh-letten! 👻',
    'Wie nennt man eine Kuh, die Gras frisst? Rasenmäher! 🐄',
    'Treffen sich zwei Kerzen. Sagt die eine: „Ist Wasser eigentlich gefährlich?“ – „Davon kannst du ausgehen!“ 🕯️',
    'Was ist grün und hüpft von Grashalm zu Grashalm? Ein Grashüpfer – was sonst? 🦗',
    'Warum nimmt der Lehrer eine Leiter mit in die Schule? Weil die Schüler in die nächste Klasse kommen! 🪜',
    'Wie nennt man ein Schaf ohne Beine? Eine Wolke! ☁️',
    'Was steht im Wald und winkt? Eine Winktanne! 🌲',
    'Was ist gelb und kann nicht schwimmen? Ein Bagger! Warum? Weil er nur einen Arm hat! 🚜',
    'Wie heißt der Bruder von Elvis? Zwölvis! 🎸'
]
ORDNUNG = ["Tipp: Erst die Spielsachen in die Kiste, dann das nächste Spiel – dann bleibt's gemütlich!",
           "Weißt du was? Wenn jedes Spielzeug einen festen Platz hat, findest du alles sofort.",
           "Zehn Sachen wegräumen dauert nur zwei Minuten – wetten?", "Ein aufgeräumter Schreibtisch macht Hausaufgaben leichter!",
    'Bücher zurück ins Regal – dann finden sie morgen wieder zu dir!',
    'Schuhe ordentlich hinstellen, dann stolpert keiner. 👟',
    'Ein Wettrennen: Wer räumt schneller fünf Sachen weg – du oder ich?',
    'Malsachen zurück in die Dose, sonst trocknen die Stifte aus! 🖍️',
    'Kleidung auf den Stuhl statt auf den Boden – dein Zimmer sagt Danke!',
    'Vor dem Schlafen kurz aufräumen, dann ist der Morgen schöner.']
SCHULE = ["Morgen ist Schule! Mein Outfit: {kleid}. Und was ziehst du an?", "Hast du deinen Ranzen schon gepackt?",
          "Morgen Schule! Früh ins Bett, dann sind wir fit.", "Ich bin gespannt, was du morgen in der Schule erlebst!",
    'Sind alle Hausaufgaben fertig? Ich drück dir die Daumen!',
    'Morgen Schule – hast du dein Pausenbrot geplant? 🥪',
    'Sport morgen? Denk an die Turnschuhe!',
    "Morgen lernst du bestimmt was Spannendes. Erzählst du's mir?"]
# 8.0.255: Jahreszeiten (Monat) - mehr Abwechslung im Alltag
JAHRESZEIT = {
    "winter": ["Im Winter schmeckt Kakao am besten. ☕", "Die Tage sind kurz – Zeit für Lichterketten!", "Ob es bald schneit?"],
    "fruehling": ["Die ersten Blumen kommen raus! 🌷", "Hörst du die Vögel? Frühling!", "Alles wird grün – schön, oder?"],
    "sommer": ["Sommer! Zeit für Eis und Planschbecken. 🍦", "Barfuß laufen ist im Sommer das Beste!", "Lange hell draußen – toll!"],
    "herbst": ["Bunte Blätter überall! 🍂", "Kastanien sammeln? Ich bin dabei!", "Im Herbst ist Drachen-Steigen-Zeit! 🪁"],
}
ADVENT = ["Bald ist Weihnachten! Bist du schon aufgeregt? 🎄", "Hast du heute schon ein Türchen aufgemacht?", "Plätzchen backen wäre jetzt toll! 🍪"]
# 8.1: Retro-Spiele - das Spiel, bei dem das Kind heute am längsten war (ab 5 min); {dauer} z. B. „20 Minuten“
RETRO = ["Du warst heute {dauer} bei {name}! 🎮", "{dauer} {name} heute – bist du schon ein Profi? 🕹️",
         "Ich hab's gesehen: {dauer} bei {name}! Zeigst du mir das mal? 👾"]
# 8.0.314: Franzi ermuntert zum Lernen und Bass-Spielen (freundlich, nie drängelnd) und freut sich, wenn es geschafft ist
BASS_LOCKEN = ["Spielst du mir heute was auf dem Bass vor? Ich hör so gern zu! 🎸", "Mein Lieblingsgeräusch? Dein Bass! Spielst du was? 🎸",
               "Fünf Minuten Bass – und ich tanze dazu! 💃", "Die Band wartet schon auf dich auf der Bühne! 🤘",
               "Wollen wir zusammen ein bisschen Bass üben? 🎸", "Ich wette, heute klappt der nächste Song noch besser! 🎶"]
BASS_SERIE = ["Schon {serie} Tage Bass am Stück! Machst du heute den nächsten? 🔥", "{serie} Tage geübt – lässt du die Serie heute weiterwachsen? 🔥"]
BASS_LOB = ["Dein Bass klang heute richtig gut! 🎸", "Heute schon Bass geübt – wie eine echte Musikerin! 🤘",
            "Ich hab heute noch deinen Bass im Ohr! 🎶"]
LERNEN_LOCKEN = ["Eine kleine Lernrunde? Ich rate mit! 🎓", "Mein Kopf will heute was Neues lernen – deiner auch? 🧠",
                 "Eine Lernrunde, und die Schatztruhe wird voller! 🧰"]
LERNEN_LOB = ["Du hast heute schon gelernt – mein Gehirn kribbelt vor Stolz! 🧠", "Lernrunde geschafft – super! 🎓"]
RETRO_GERADE = ["Na, wie war {name}? {dauer} warst du heute schon dabei! 🎮", "Willkommen zurück! {dauer} {name} – ganz schön lange! 🕹️"]


def dauer_text(minuten):
    """20 -> „20 Minuten“, 60 -> „1 Stunde“, 75 -> „1 Stunde und 15 Minuten“."""
    m = max(1, int(minuten))
    if m < 60:
        return "%d Minute%s" % (m, "" if m == 1 else "n")
    h, rest = divmod(m, 60)
    text = "%d Stunde%s" % (h, "" if h == 1 else "n")
    return text + (" und %d Minute%s" % (rest, "" if rest == 1 else "n") if rest else "")


WOCHENENDE = ["Wochenende! Was machen wir Schönes?", "Kein Wecker morgen – hurra!", "Ausschlafen, spielen, faulenzen – Wochenende! 🎉",
              "Wollen wir heute einen Ausflug planen?", "Wochenende heißt: ganz viel Zeit für dich!", "Pfannkuchen-Frühstück am Wochenende? Mmh!"]


def einstellungen(roh):
    d = dict(VORGABE, **{k: v for k, v in (roh or {}).items() if k in VORGABE})
    d["eigene"] = [dict(e) for e in d.get("eigene") or [] if isinstance(e, dict) and str(e.get("text") or "").strip()]
    return d


def pruefe(roh):
    if roh is None:
        return
    if not isinstance(roh, dict) or set(roh) - set(VORGABE):
        raise ValueError("Franzis Sprüche: unbekannte Felder.")
    for a in ARTEN:
        if not isinstance(roh.get(a, False), bool):
            raise ValueError("Franzis Sprüche: an oder aus.")
    eigene = roh.get("eigene", [])
    if not isinstance(eigene, list) or len(eigene) > EIGENE_MAX:
        raise ValueError("Franzis Sprüche: höchstens %d eigene Texte." % EIGENE_MAX)
    for e in eigene:
        if not isinstance(e, dict) or set(e) - {"text", "anlass"} or e.get("anlass", "immer") not in ANLAESSE:
            raise ValueError("Franzis Sprüche: eigener Text unvollständig.")
        if not isinstance(e.get("text"), str) or len(e["text"].strip()) > TEXT_MAX:      # leer = gerade angelegt
            raise ValueError("Franzis Sprüche: eigener Text 1 bis %d Zeichen." % TEXT_MAX)


def _tageszeit(jetzt):
    return "morgens" if jetzt.hour < 11 else "mittags" if jetzt.hour < 17 else "abends"


# 8.0.261: „Wusstest du …?“ - kindgerechte Fakten (immer dabei, selten gewählt) und ein Satz je Wochentag
WISSEN = [
    "Wusstest du? Ein Oktopus hat drei Herzen! 🐙",
    "Wusstest du? Schnecken können bis zu drei Jahre lang schlafen. 🐌",
    "Wusstest du? Bienen tanzen, um anderen Bienen den Weg zu Blumen zu zeigen. 🐝",
    "Wusstest du? Ein Blitz ist heißer als die Oberfläche der Sonne! ⚡",
    "Wusstest du? Kängurus können nicht rückwärts hüpfen. 🦘",
    "Wusstest du? Koalas schlafen bis zu 20 Stunden am Tag. 🐨",
    "Wusstest du? Der Mond ist jedes Jahr ein kleines Stück weiter von der Erde weg. 🌙",
    "Wusstest du? Giraffen haben genauso viele Halswirbel wie wir: sieben! 🦒",
    "Wusstest du? Eisbären haben unter dem weißen Fell schwarze Haut. 🐻",
    "Wusstest du? Delfine geben sich gegenseitig Namen – mit Pfeiftönen. 🐬",
    "Wusstest du? Ein Erdbeerkern sitzt außen – über 200 davon auf einer Erdbeere! 🍓",
    "Wusstest du? Schmetterlinge schmecken mit den Füßen. 🦋",
    "Wusstest du? Ein Herz schlägt etwa 100.000-mal am Tag. 💓",
    "Wusstest du? Pinguine können nicht fliegen, aber super schwimmen. 🐧",
    "Wusstest du? Auf dem Mars gibt es den höchsten Berg im ganzen Sonnensystem. 🪐",
    "Wusstest du? Elefanten können mit dem Rüssel riechen, trinken und sogar umarmen. 🐘",
    "Wusstest du? Ameisen können ein Vielfaches ihres eigenen Gewichts tragen. 🐜",
    "Wusstest du? Ein Regenbogen ist eigentlich ein ganzer Kreis – wir sehen nur einen Teil. 🌈",
    "Wusstest du? Faultiere bewegen sich so langsam, dass auf ihrem Fell Algen wachsen. 🦥",
    "Wusstest du? Kühe haben beste Freundinnen. 🐄",
    "Wusstest du? Der Bass hat die tiefsten Töne in einer Band. 🎸",
    "Wusstest du? Seesterne haben kein Gehirn – und kommen trotzdem gut zurecht. ⭐",
    "Wusstest du? Eulen können ihren Kopf sehr weit drehen. 🦉",
    "Wusstest du? Ein Tag auf der Venus dauert länger als ein Jahr auf der Venus. 🌍",
    "Wusstest du? Katzen schlafen etwa zwei Drittel ihres Lebens. 🐈",
    "Wusstest du? Wale singen Lieder, die man kilometerweit unter Wasser hört. 🐋",
    "Wusstest du? Bananen sind eigentlich Beeren – Erdbeeren aber nicht! 🍌",
    "Wusstest du? Frösche trinken nicht mit dem Mund, sondern über die Haut. 🐸",
    "Wusstest du? Jede Schneeflocke hat sechs Arme. ❄️",
    "Wusstest du? Ein Kolibri kann sogar rückwärts fliegen. 🐦",
]
WOCHENTAG = [
    "Montag! Eine neue Woche voller Abenteuer.", "Dienstag – die Woche ist noch jung!", "Mittwoch: Bergfest! Die Hälfte ist geschafft. ⛰️",
    "Donnerstag – bald ist Wochenende!", "Freitag! Juhu, gleich ist Wochenende! 🎉", "Samstag – Zeit für Spaß!", "Sonntag: Faulenzen erlaubt. 🛋️",
]


def _jahreszeit(jetzt):
    return {12: "winter", 1: "winter", 2: "winter", 3: "fruehling", 4: "fruehling", 5: "fruehling",
            6: "sommer", 7: "sommer", 8: "sommer"}.get(jetzt.month, "herbst")


def kandidaten(einst, jetzt, lage):
    """Alle Sätze, die gerade passen - [(gewicht, text, gesicht)]. lage: wetter, routine (laufend: name/offen),
    geschafft (Name einer heute geschafften Liste), nicht_geschafft, aufgaben (offene Texte), lob (Stern gerade eben),
    schule_morgen, wochenende, kleid (Name eines Kleidungsstücks)."""
    s = einstellungen(einst)
    aus = []
    r = lage.get("routine")
    if r:
        offen = "1 Sache" if r["offen"] == 1 else "%d Sachen" % r["offen"]
        aus += [(6, t.format(name=r["name"], offen=offen), "jubel") for t in ROUTINE_JETZT]
    if lage.get("lob"):
        aus += [(5, t, "verliebt") for t in STERN]
    if lage.get("geschafft"):
        aus += [(4, t.format(name=lage["geschafft"]), "verliebt") for t in ROUTINE_GESCHAFFT]
    if lage.get("nicht_geschafft"):
        aus += [(3, t.format(name=lage["nicht_geschafft"]), "froh") for t in ROUTINE_NICHT]
    for text in (lage.get("aufgaben") or [])[:3]:
        aus += [(2, t.format(text=text), "frech") for t in AUFGABE]
    rh = lage.get("retro_heute")
    if rh and rh.get("name"):                                                         # 8.1: Retro-Bereich
        werte = {"name": rh["name"], "dauer": dauer_text(rh.get("min", 0))}
        if rh.get("gerade"):
            aus += [(6, t.format(**werte), "staunen") for t in RETRO_GERADE]
        aus += [(2, t.format(**werte), "jubel") for t in RETRO]
    ue = lage.get("ueben") or {}
    nachmittag = 13 <= jetzt.hour < 20
    if ue.get("bass_min") is not None:                                                # 8.0.314
        if ue["bass_min"] < BASS_ZIEL_MIN and nachmittag:
            aus += [(2.5, t, "froh") for t in BASS_LOCKEN]
            if ue.get("bass_serie", 0) >= 2:
                aus += [(3, t.format(serie=ue["bass_serie"]), "jubel") for t in BASS_SERIE]
        elif ue["bass_min"] >= BASS_ZIEL_MIN:
            aus += [(2, t, "verliebt") for t in BASS_LOB]
    if "lernrunden" in ue:
        if ue["lernrunden"] == 0 and nachmittag:
            aus += [(2, t, "froh") for t in LERNEN_LOCKEN]
        elif ue["lernrunden"] > 0:
            aus += [(1.5, t, "verliebt") for t in LERNEN_LOB]
    if lage.get("wetter") in WETTER:
        aus += [(2, t, {"sonne": "jubel", "regen": "muede", "schnee": "staunen", "kalt": "grummelig"}[lage["wetter"]])
                for t in WETTER[lage["wetter"]]]
    zeit = _tageszeit(jetzt)
    aus += [(1, t, "froh") for t in ZEIT[zeit]]
    if lage.get("wochenende"):
        aus += [(1, t, "jubel") for t in WOCHENENDE]
    aus += [(1, t, "froh") for t in JAHRESZEIT[_jahreszeit(jetzt)]]                    # 8.0.255
    aus += [(0.25, t, "staunen") for t in WISSEN]                                      # 8.0.261: selten, aber oft verschieden
    aus.append((1, WOCHENTAG[jetzt.weekday()], "froh"))
    if lage.get("version"):                                                            # 8.0.270: „Es gibt was Neues!“
        aus += [(g, t, "jubel") for g, t in neuigkeiten.aktuell(lage["version"])
                if t not in (lage.get("schon_gesagt") or ())]                    # 8.1: jede Neuigkeit nur einmal
    if jetzt.month == 12 and jetzt.day <= 24:
        aus += [(1, t, "jubel") for t in ADVENT]
    if s["witze"]:
        aus += [(1, t, "frech") for t in WITZE]
    if s["ordnung"]:
        aus += [(1, t, "froh") for t in ORDNUNG]
    if s["schule"] and lage.get("schule_morgen"):
        aus += [(2, t.format(kleid=lage.get("kleid") or "Lieblingssachen"), "froh") for t in SCHULE]
    for e in s["eigene"]:
        a = e.get("anlass", "immer")
        passt = a == "immer" or a == zeit or (a == "schule" and lage.get("schule_morgen")) or \
            (a == "wochenende" and lage.get("wochenende")) or (a == "geschafft" and (lage.get("geschafft") or lage.get("lob"))) or \
            (a == "witz" and s["witze"])
        if passt:
            aus.append((3, e["text"].strip(), "frech" if a == "witz" else "froh"))
    return aus


def waehle(einst, jetzt, lage, zufall=None):
    """Ein Satz für jetzt (mit Gewicht gewürfelt) - {"text", "gesicht"} oder None."""
    k = kandidaten(einst, jetzt, lage)
    if not k:
        return None
    z = zufall or random
    frisch = [x for x in k if x[1] not in _ZULETZT] or k          # 8.0.255: die letzten Sätze nicht gleich wieder
    gewicht, text, gesicht = z.choices(frisch, weights=[g for g, *_ in frisch])[0]
    if zufall is None:
        _ZULETZT.append(text)
    return {"text": text, "gesicht": gesicht}


_ZULETZT = collections.deque(maxlen=12)
