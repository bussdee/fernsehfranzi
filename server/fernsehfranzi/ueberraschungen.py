"""9.3: Franzis Überraschungspost - der Inhalt der Päckchen. Zu jeder Kalenderwoche eins, damit es zur Jahreszeit passt, dazu Feste.

Eintrag: (Zeichen, Fundstück, Brief, Aufgabe, Art, Dazu, Stimmt wirklich). Art "tun": etwas machen · "frage": Dazu = drei Antworten, die erste
stimmt · "app": Dazu = (Kachel, Beschriftung). Wer etwas ändert, prüft den letzten Satz nach: Dort steht nur, was wirklich stimmt."""
from datetime import date, timedelta

from . import ferien

# Jedes Päckchen bringt einen Buchstaben. Sind alle 52 da, steht der Satz da.
GEHEIM = "DU BIST SO MUTIG STARK UND LUSTIG ICH HAB DICH LIEB DEINE FRANZI"
BUCHSTABEN = GEHEIM.replace(" ", "")
WOCHEN = (
    ("❄", "Eiskristall", "Brrr, mein Schneeball ist unterwegs geschmolzen. Nur dieser eine Kristall ist übrig!",
     "Hauch an eine kalte Fensterscheibe und mal schnell einen Stern hinein, bevor er verschwindet.", "tun", None, "Eiskristalle sind sechseckig gebaut. Deshalb haben Schneesterne meistens sechs Strahlen."),
    ("🐧", "Pinguinfeder", "Ich habe versucht zu watscheln wie ein Pinguin. Mein Kabel fand das nicht so gut.",
     "Wo brütet ein Kaiserpinguin-Papa das Ei aus?", "frage", ("Auf seinen Füßen", "In einer Schneehöhle", "Auf einem Baum"), "Der Papa hält das Ei auf seinen Füßen warm, ungefähr zwei Monate lang und mitten im Eis."),
    ("🌙", "Mondstein", "Heute Nacht habe ich dem Mond gewinkt. Ich glaube, er hat zurückgeblinzelt.",
     "Such heute Abend den Mond. Ist er rund, halb oder eine Sichel?", "tun", None, "Auf dem Mond könntest du ungefähr sechsmal so hoch springen wie hier."),
    ("🦉", "Eulenfeder", "Eine Eule saß auf meiner Antenne. Sie hat mich angeschaut, ohne sich umzudrehen!",
     "Setz dich ganz still hin und zähl eine Minute lang alle Geräusche, die du hörst.", "tun", None, "Eulen können ihren Kopf so weit drehen, dass sie über die eigene Schulter bis auf die andere Seite schauen."),
    ("🦔", "Igelbett", "Pssst. In diesem Päckchen hat jemand geschlafen. Es ist noch ganz warm.",
     "Bau dir aus Kissen und Decken ein Igelnest und lies darin ein paar Seiten.", "tun", None, "Im Winterschlaf schlägt das Herz eines Igels nur noch ein paar Mal in der Minute."),
    ("🎪", "Clownsnase", "Hihi! Ich habe vor dem Spiegel Grimassen geübt. Der Spiegel hat gewonnen.",
     "Bring heute jemanden zum Lachen. Eine Grimasse reicht!", "tun", None, "Lachen steckt an: Hörst du jemanden lachen, macht sich dein eigenes Gesicht schon zum Mitlachen bereit."),
    ("❤", "Herzstein", "Den habe ich am Wegrand gefunden und sofort an dich gedacht.",
     "Schreib jemandem eine kleine, liebe Nachricht.", "app", ("spiel-nachrichten", "Nachrichten öffnen"), "Dein Herz schlägt ungefähr hunderttausendmal am Tag, ganz von allein."),
    ("🦕", "Dino-Ei", "Es wackelt nicht, ich habe stundenlang gewartet. Aber hübsch ist es!",
     "Welches Tier ist mit den Dinosauriern am engsten verwandt?", "frage", ("Das Huhn", "Der Frosch", "Der Hai"), "Vögel stammen von Dinosauriern ab. In jedem Huhn steckt also ein kleiner Dino."),
    ("🧲", "Magnet", "Vorsicht, der klebt an meinem Bauch! Drei Löffel hängen schon dran.",
     "Was ist auch ein riesiger Magnet?", "frage", ("Die Erde", "Der Regenbogen", "Eine Wolke"), "Die ganze Erde ist ein Magnet. Zugvögel spüren das und finden so ihren Weg."),
    ("🐝", "Bienenpost", "Summ, summ! Dieser Brief riecht nach Honig. Ich habe NICHT daran geleckt. Nur einmal.",
     "Schau heute draußen nach der ersten Blüte des Jahres.", "tun", None, "Für ein Glas Honig fliegen die Bienen eines Volkes zusammen weiter als einmal um die ganze Erde."),
    ("🌱", "Keimling", "Ich habe eine Bohne in die Erde gesteckt und dann alle zehn Minuten nachgeschaut.",
     "Streu Kresse auf nasse Watte. In einer Woche kannst du sie aufs Brot essen.", "tun", None, "Manche Bambus-Arten wachsen an einem einzigen Tag fast einen Meter."),
    ("🌷", "Tulpenzwiebel", "Der Frühling hat geklingelt. Ich habe ihn gleich reingelassen.",
     "Pflanz im Garten etwas Neues an.", "app", ("spiel-garten", "Zu Franzis Garten"), "Tulpen wachsen sogar in der Vase noch weiter und drehen sich zum Licht."),
    ("🐰", "Hasenspur", "Hopp, hopp! Er war schneller als ich. Ich habe ja auch keine Hinterpfoten.",
     "Hüpf wie ein Hase einmal durch die ganze Wohnung.", "tun", None, "Feldhasen-Babys kommen mit Fell und offenen Augen zur Welt."),
    ("🐣", "Eierschale", "Piep! Das war nicht ich. Oder doch?",
     "Was macht ein Küken schon, bevor es schlüpft?", "frage", ("Es piepst im Ei", "Es baut ein Nest", "Es legt ein Ei"), "Küken piepsen schon im Ei, und die Henne antwortet ihnen."),
    ("☔", "Regentropfen", "Ich habe einen Regentropfen gefangen. Er ist mir gleich wieder weggelaufen.",
     "Zieh bei Regen Gummistiefel an und spring in eine richtig gute Pfütze.", "tun", None, "Große Regentropfen sehen nicht aus wie Tränen, sondern unten platt, eher wie kleine Brötchen."),
    ("🦋", "Schmetterlingsflügel", "Er ist auf meiner Nase gelandet! Ich habe eine ganze Minute die Luft angehalten.",
     "Womit schmecken Schmetterlinge?", "frage", ("Mit den Füßen", "Mit den Flügeln", "Mit den Augen"), "Schmetterlinge schmecken mit den Füßen. Sie laufen also auf ihrem Essen herum."),
    ("🐸", "Seerose", "Quak! Ein Frosch hat mir ein Lied beigebracht. Es hat nur eine Strophe.",
     "Spring wie ein Frosch. Schaffst du zehn Sprünge?", "tun", None, "Frösche trinken nicht mit dem Mund. Sie nehmen Wasser über die Haut auf."),
    ("🐞", "Glückspunkt", "Einer hat einen Punkt verloren. Ich hebe ihn für ihn auf.",
     "Was verraten die Punkte eines Marienkäfers?", "frage", ("Zu welcher Art er gehört", "Wie alt er ist", "Wie viele Geschwister er hat"), "Ein Marienkäfer kann an einem Tag etwa fünfzig Blattläuse fressen."),
    ("🌸", "Gänseblümchen", "Ich habe dir eine ganze Wiese gepflückt. Dann passte sie nicht ins Päckchen.",
     "Sag heute jemandem, warum du ihn oder sie lieb hast.", "tun", None, "Gänseblümchen machen abends ihre Blüten zu und morgens wieder auf."),
    ("🐢", "Schildkrötenkarte", "Diese Karte hat eine Schildkröte gebracht. Losgeschickt habe ich sie letztes Jahr.",
     "Mach heute eine Sache ganz, ganz langsam. Zum Beispiel ein Stück Schokolade essen.", "tun", None, "Viele Meeresschildkröten legen ihre Eier an dem Strand ab, an dem sie selbst geschlüpft sind."),
    ("🎸", "Goldene Basssaite", "Drrrmmm! Hast du das im Bauch gespürt? So klingt Freude.",
     "Spiel heute einen Song auf dem Bass.", "app", ("spiel-bassabenteuer", "Zum Bass-Abenteuer"), "Die dickste Saite am Bass schwingt nur etwa 41-mal in der Sekunde. Deshalb klingt sie so tief."),
    ("🍓", "Riesenerdbeere", "Eigentlich waren es zwei. Frag nicht.",
     "Mach die Augen zu und lass dir etwas zum Probieren geben. Errätst du es?", "tun", None, "Die gelben Punkte außen auf der Erdbeere sind in Wirklichkeit winzige Nüsschen."),
    ("🐌", "Schneckenhaus", "Die Schnecke war gerade nicht zu Hause. Ich habe höflich angeklopft.",
     "Was hat eine Schnecke im Mund?", "frage", ("Tausende winzige Zähnchen", "Gar nichts", "Einen Schnabel"), "Viele Schnecken haben tausende winzige Zähnchen auf ihrer Zunge."),
    ("☀", "Sonnenstrahl", "Den habe ich heute früh eingefangen, in einem Marmeladenglas.",
     "Mal mit Kreide oder am Fernseher das größte Sonnenbild, das du kannst.", "app", ("spiel-malen", "Malen öffnen"), "Das Licht der Sonne braucht ungefähr acht Minuten, bis es bei dir ankommt."),
    ("🌻", "Sonnenblumenkern", "Aus diesem winzigen Ding wird etwas, das größer ist als du. Verrückt, oder?",
     "Steck einen Sonnenblumenkern in die Erde und gib ihm einen Namen.", "tun", None, "In einer einzigen Sonnenblume können mehr als tausend Kerne stecken."),
    ("🐬", "Delfinpfiff", "Fiiiep! Das heißt auf Delfinisch: Schön, dass du da bist.",
     "Wie schlafen Delfine?", "frage", ("Mit einer Hälfte des Gehirns", "Auf dem Strand", "Gar nicht"), "Beim Delfin schläft immer nur eine Gehirnhälfte. Die andere passt auf und denkt ans Atmen."),
    ("🐚", "Rauschmuschel", "Halt sie ans Ohr. Hörst du es? Ich habe eine Stunde lang gelauscht.",
     "Halt ein leeres Glas ans Ohr. Rauscht es auch?", "tun", None, "In der Muschel rauscht nicht das Meer. Sie macht die leisen Geräusche um dich herum lauter."),
    ("🍦", "Eisgutschein für Franzi", "Ich habe Eis bestellt. Bitte mit Schrauben und Streuseln.",
     "Erfinde eine Eissorte, die es noch nie gab, und erzähl beim Essen davon.", "tun", None, "Isst man Eis zu schnell, tut manchmal kurz die Stirn weh. Das kommt vom kalten Gaumen und geht schnell vorbei."),
    ("🐙", "Krakenbrief", "Acht Seiten lang, mit acht Stiften gleichzeitig geschrieben. Angeber!",
     "Wie viele Herzen hat ein Krake?", "frage", ("Drei", "Eins", "Acht"), "Kraken haben drei Herzen und blaues Blut."),
    ("🏖", "Sandburgfahne", "Meine Burg hatte vier Türme. Dann kam die Welle.",
     "Bau heute etwas Hohes: aus Sand, Bechern oder Bausteinen.", "tun", None, "Nur nasser Sand hält zusammen. Das Wasser zwischen den Körnern wirkt wie Kleber."),
    ("🌊", "Flaschenpost", "Diese Flasche ist einmal um die Welt geschwommen. Oder einmal um die Badewanne.",
     "Fahr auf der Seekarte ein Stück weiter.", "app", ("spiel-insel", "Zur Inselreise"), "Fast drei Viertel der Erde sind mit Wasser bedeckt."),
    ("🐋", "Walgesang", "Uuuuh-uuuh! Das Lied war so tief, dass meine Schrauben gewackelt haben.",
     "Welches Tier ist das größte, das je gelebt hat?", "frage", ("Der Blauwal", "Der Dino T-Rex", "Der Elefant"), "Blauwale sind schwerer als jeder Dinosaurier, den man bisher gefunden hat."),
    ("🌟", "Sternschnuppe", "Ich habe mir etwas gewünscht. Verraten darf ich es nicht. Es hat mit dir zu tun.",
     "Im August fallen besonders viele Sternschnuppen. Frag, ob ihr abends zusammen schauen könnt.", "tun", None, "Die meisten Sternschnuppen sind nicht größer als ein Sandkorn."),
    ("🐜", "Ameisenmedaille", "Für die kleinste Gewichtheberin der Welt. Die Medaille trägt sie selbst nach Hause.",
     "Hilf heute bei einer Sache, ohne dass dich jemand fragt.", "tun", None, "Ameisen können ein Vielfaches von dem tragen, was sie selbst wiegen."),
    ("🧠", "Gedankenblitz", "Zack! Mir ist etwas eingefallen. Jetzt ist es wieder weg.",
     "Wann übt dein Gehirn heimlich weiter?", "frage", ("Wenn du schläfst", "Wenn du isst", "Nie"), "Im Schlaf sortiert dein Gehirn, was du am Tag gelernt hast. Danach kannst du es besser."),
    ("🦝", "Waschbärpfote", "Er hat mir geholfen, das Päckchen zu packen. Seitdem fehlt ein Keks.",
     "Mach die Augen zu und errate fünf Dinge nur mit den Händen.", "tun", None, "Waschbären erkennen ihr Futter mit den Pfoten, sogar im Dunkeln."),
    ("🍎", "Glücksapfel", "Rot, rund und frisch vom Baum. Der Wurm hat gesagt, er zieht gern um.",
     "Leg einen Apfel ins Wasser. Schwimmt er oder geht er unter?", "tun", None, "Äpfel schwimmen, weil in ihnen viel Luft steckt."),
    ("🍄", "Zwergenhut", "Der Zwerg hat ihn mir geliehen. Er steht mir besser, finde ich.",
     "Eines der größten Lebewesen der Welt ist ein …", "frage", ("Pilz", "Bär", "Vogel"), "In Amerika wächst ein Pilz unter einem ganzen Wald. Er ist größer als tausend Fußballfelder."),
    ("🌰", "Eichhörnchen-Schatz", "Pssst! Verrate dem Eichhörnchen nicht, dass ich das Versteck kenne.",
     "Versteck etwas Kleines und mal eine Schatzkarte dazu.", "tun", None, "Eichhörnchen finden nicht alle Nüsse wieder. Aus manchen vergessenen wächst ein Baum."),
    ("🍂", "Buntes Blatt", "Ich habe tausend Blätter gesammelt. Das hier ist das schönste.",
     "Such draußen drei Blätter in drei verschiedenen Farben.", "tun", None, "Das Gelb war schon den ganzen Sommer im Blatt. Man sieht es erst, wenn das Grün verschwindet."),
    ("🪁", "Drachenschnur", "Huiii! Fast wäre ich mitgeflogen. Ich bin schwerer, als ich aussehe.",
     "Falte einen Papierflieger. Wie weit fliegt er?", "tun", None, "In China haben Menschen schon vor mehr als zweitausend Jahren Drachen steigen lassen."),
    ("🎵", "Ohrwurm", "Er wohnt jetzt in meinem Lautsprecher und singt den ganzen Tag.",
     "Sing ein Lied mit.", "app", ("spiel-karaoke", "Karaoke öffnen"), "Wenn Menschen zusammen im Chor singen, schlagen ihre Herzen oft im gleichen Takt."),
    ("🦇", "Nachtflügel", "Meine Freundin die Fledermaus hängt beim Lesen immer verkehrt herum.",
     "Wie findet eine Fledermaus im Dunkeln ihren Weg?", "frage", ("Mit den Ohren", "Mit einer Taschenlampe", "Mit einer Landkarte"), "Fledermäuse rufen so hoch, dass wir es nicht hören. Am Echo merken sie, wo etwas ist."),
    ("🎃", "Kürbiskern", "Buh! Hast du dich erschreckt? Ich mich auch.",
     "Was ist ein Kürbis eigentlich?", "frage", ("Eine Beere", "Eine Wurzel", "Ein Pilz"), "Für Pflanzenforscher ist der Kürbis eine Beere, und zwar eine riesige."),
    ("🦊", "Fuchsschwanz-Pinsel", "Damit malt der Fuchs die Blätter rot an. Ich habe es genau gesehen.",
     "Kümmere dich heute um ein Tier.", "app", ("spiel-tierrettung", "Zur Tierrettung"), "Ein Fuchs hört eine Maus sogar, wenn sie unter dem Schnee läuft."),
    ("🕯", "Laternenlicht", "Rabimmel, rabammel, rabumm! Ich kann nur diese drei Wörter, aber die richtig gut.",
     "Macht heute Abend für ein paar Minuten alle Lampen aus und erzählt euch bei Kerzenschein etwas.", "tun", None, "Eine Kerzenflamme sieht man in einer ganz dunklen, klaren Nacht über einen Kilometer weit."),
    ("🧸", "Teddyknopf", "Mein Teddy hat ihn verloren. Bitte pass gut darauf auf.",
     "Lies deinem Kuscheltier etwas vor. Es hört immer zu.", "tun", None, "Der Teddybär heißt nach einem Präsidenten der USA. Sein Spitzname war Teddy."),
    ("🪐", "Saturnring", "Er ist mir ein bisschen zu groß. Vielleicht als Hula-Hoop-Reifen?",
     "Welcher Planet ist der größte in unserem Sonnensystem?", "frage", ("Jupiter", "Mars", "Die Erde"), "Die Ringe des Saturn bestehen aus Eis und Gestein, vom Staubkorn bis zum haushohen Brocken."),
    ("🍪", "Zimtstern", "Es waren zwölf. Der Postbote behauptet, es war nur noch einer drin.",
     "Woraus wird Zimt gemacht?", "frage", ("Aus Baumrinde", "Aus braunem Zucker", "Aus Nüssen"), "Zimt ist die getrocknete Rinde des Zimtbaums. Beim Trocknen rollt sie sich zusammen."),
    ("🌲", "Tannenzapfen", "Pikst ein bisschen, riecht aber nach Wald. Tief einatmen!",
     "Bastle heute einen Stern aus Papier und häng ihn ans Fenster.", "tun", None, "Echte Tannenzapfen fallen nie ganz vom Baum. Was am Boden liegt, stammt meist von einer Fichte."),
    ("🦌", "Rentierglöckchen", "Kling! Es klingelt nur, wenn jemand etwas Nettes getan hat. Bei dir hört es gar nicht auf.",
     "Mach heute heimlich jemandem eine Freude.", "tun", None, "Die Augen der Rentiere ändern ihre Farbe: Im Sommer glänzen sie golden, im Winter blau."),
    ("🚀", "Jahresrakete", "Zehn, neun, acht … Ich zähle schon mal. Ich kann es kaum erwarten!",
     "Was war dein schönster Tag in diesem Jahr? Erzähl ihn jemandem.", "tun", None, "In einem Jahr fliegt die Erde einmal um die ganze Sonne. Du bist die ganze Zeit mitgeflogen."),
)

DIAMANTEN, FEST_DIAMANTEN = 2, 5
FEST_TAGE = 14                           # so lange lässt sich ein Fest-Päckchen noch öffnen
# id -> (Zeichen, Titel, [Briefe - jedes Jahr der nächste])
FESTE = {
    "neujahr": ("🍀", "Glücksklee zum neuen Jahr", ("Frohes neues Jahr! Ich habe vier Blätter gezählt, das bringt Glück. Und falls nicht, habe ich ja dich.", "Ein ganz neues Jahr, noch ohne einen einzigen Kratzer! Was machen wir zuerst?")),
    "valentin": ("💖", "Ein Herz für dich", ("Heute ist Valentinstag. Ich wollte dir Blumen malen, aber es wurden lauter Herzen.", "Ich hab dich lieb. So. Jetzt ist es raus.")),
    "ostern": ("🐣", "Osterei", ("Ich habe elf Eier versteckt und zwölf wiedergefunden. Das verstehe, wer will. Frohe Ostern!", "Der Osterhase hat meine Antennen für Ohren gehalten. Wir sind jetzt Freunde. Frohe Ostern!")),
    "kindertag": ("🎈", "Luftballon zum Kindertag", ("Heute ist Kindertag! Der Tag gehört dir. Eigentlich gehören dir alle, aber dieser besonders.", "Zum Kindertag schicke ich dir einen Ballon voller Quatsch. Vorsicht beim Aufmachen!")),
    "sommer": ("🌞", "Sommeranfang", ("Heute beginnt der Sommer, es ist der längste Tag im Jahr. Ich will ihn ganz auskosten!", "Sommer! Ich habe schon die Sonnenbrille auf dem Bildschirm.")),
    "halloween": ("👻", "Gruselpäckchen", ("Buuuh! Süßes oder Saures? Ich nehme beides, bitte mit Ketchup.", "In diesem Päckchen wohnt ein Gespenst. Es hat Angst vor dir, sei also nett zu ihm.")),
    "nikolaus": ("🧦", "Nikolaus-Socke", ("Ich habe meinen Stiefel vor die Tür gestellt. Dann fiel mir ein, dass ich gar keine Stiefel habe. Zum Glück gab es diese Socke!", "Der Nikolaus hat nach dir gefragt. Ich habe nur Gutes erzählt. Es hat eine Stunde gedauert.")),
    "heiligabend": ("🎄", "Weihnachtspäckchen", ("Frohe Weihnachten! Das schönste Geschenk ist, dass ich bei dir wohnen darf.", "Es duftet nach Tanne und Keksen, und du bist da. Mehr brauche ich nicht. Frohe Weihnachten!")),
    "silvester": ("🎉", "Silvester-Knaller", ("Peng! Das war nur Konfetti. Danke für ein ganzes Jahr mit dir.", "Drei, zwei, eins … Ich freue mich schon auf alles, was wir nächstes Jahr zusammen machen!")),
    "geburtstag": ("🎂", "Geburtstagspäckchen", ("Alles, alles Gute zum Geburtstag! Ich habe die ganze Nacht Kerzen gezählt, damit keine fehlt.", "Heute ist der beste Tag des Jahres, denn vor ein paar Jahren kamst du auf die Welt. Herzlichen Glückwunsch!")),
}


def woche_nr(tag):
    """Nummer 1..52 der Kalenderwoche; die seltene Woche 53 zählt zur 52."""
    return min(52, tag.isocalendar()[1])


def feste(jahr, geburtstag=None):
    """{Fest-ID: Datum} eines Jahres. geburtstag = (Tag, Monat) oder None"""
    aus = {"neujahr": date(jahr, 1, 1), "valentin": date(jahr, 2, 14), "ostern": ferien.ostersonntag(jahr), "kindertag": date(jahr, 6, 1), "sommer": date(jahr, 6, 21),
           "halloween": date(jahr, 10, 31), "nikolaus": date(jahr, 12, 6), "heiligabend": date(jahr, 12, 24), "silvester": date(jahr, 12, 31)}
    if geburtstag:
        try:
            aus["geburtstag"] = date(jahr, geburtstag[1], geburtstag[0])
        except ValueError:                                                    # 29. Februar
            aus["geburtstag"] = date(jahr, 2, 28)
    return aus


def offene_feste(heute, geburtstag=None):
    """[(Schlüssel, Fest-ID, Datum)] - was gerade dran ist, das Neueste zuerst"""
    aus = [("%s-%d" % (f, tag.year), f, tag) for jahr in (heute.year - 1, heute.year) for f, tag in feste(jahr, geburtstag).items()
           if tag <= heute < tag + timedelta(days=FEST_TAGE)]
    return sorted(aus, key=lambda x: x[2], reverse=True)


def buchstabe(nr):
    """Das wievielte geöffnete Päckchen (0..51) deckt welche Stelle im Geheimsatz auf? Kreuz und quer, damit es lange spannend bleibt."""
    return (nr * 23 + 7) % len(BUCHSTABEN)


def inhalt(k):
    z, fund, brief, aufgabe, art, dazu, fakt = WOCHEN[k]
    aus = {"zeichen": z, "fund": fund, "brief": brief, "aufgabe": aufgabe, "art": art, "fakt": fakt}
    if art == "frage":
        aus["antworten"], aus["richtig"] = [dazu[(i + k) % 3] for i in range(3)], (3 - k % 3) % 3
    elif art == "app":
        aus["app"], aus["knopf"] = dazu
    return aus
