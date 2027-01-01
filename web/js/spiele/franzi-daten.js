/* FernsehFranzi 8.0.107 - Franzis feste Tabellen (Reiter, Aktionen, Werte, Gesichter, Räume, Dinge, Beschreibungen) aus franzi.js gelöst. */
export const REITER = [["zimmer", "🏠 Zimmer"], ["spielen", "🎮 Spielen"], ["shop", "🛍️ Shop"], ["schrank", "👗 Schrank & Zimmer"], ["tagebuch", "📔 Tagebuch"]];
export const AKTIONEN = [["fuettern", "🍎", "Füttern"], ["waschen", "🛁", "Waschen"], ["zaehne", "🪥", "Zähne putzen"], ["streicheln", "🤗", "Streicheln"],
                  ["schlafen", "🛏️", "Schlafen legen"], ["ball", "⚽", "Ball spielen"],
                  ["schlaflied", "🎶", "Schlaflied singen"]];   /* 8.0.53: Minispiele */
export const WERTE = [["hunger", "🍎", "Satt"], ["sauber", "🫧", "Sauber"], ["energie", "⚡", "Energie"], ["glueck", "💛", "Glück"], ["ruhe", "😌", "Ruhe"]];   /* 8.0.27: Ruhe */
export const GESICHT = { froehlich: "froh", anhaenglich: "verliebt", muede: "muede", schlaefrig: "schlaf", vertraeumt: "schlaf",
                  hungrig: "traurig", schmutzig: "traurig", gelangweilt: "traurig", trotzig: "grummelig", unterwegs: "froh",   /* 8.0.38 */
                  genervt: "genervt", grummelig: "grummelig",   /* 6.9.45: neue Gesichter */
                  stolz: "jubel", neugierig: "froh", gestresst: "schwindelig", krank: "muede", aufgedreht: "frech",   /* 8.0.27 */
                  verschlafen: "muede", kuschelig: "verliebt",   /* 8.0.36: Tagesrhythmus */
                  bockig: "grummelig", traurig: "traurig" };   /* 8.0.205: Laune der Eltern */
/* 6.9.45: Gesicht nach einer Pflege (statt immer Jubel) */
export const PFLEGE_GESICHT = { fuettern: "jubel", waschen: "jubel", streicheln: "verliebt", schlafen: "muede", ball: "frech" };
/* 8.0.112: mehrere Antworten je Aktion - reaktion() nimmt reihum die nächste */
export const REAKTION = { fuettern: ["Mmmh, lecker! 😋", "Danke, das war gut!", "Mampf, mampf … 😊"],
                   waschen: ["Plitsch, platsch – schön sauber!", "Hui, das blubbert! 🫧", "Jetzt glänze ich wieder!"],
                   streicheln: ["Hihi, das kitzelt! 💛", "Mehr, mehr! 🥰", "Ahh, das tut gut …", "Du bist so lieb zu mir!", "Schnurr … ach nee, ich bin ja kein Kätzchen! 😄"],
                   schlafen: ["Kurz die Augen zu … ahh, besser!", "Gute Nacht … nur ein kleines bisschen … 😴", "Zzz … weck mich nicht gleich, ja?"],
                   ball: ["Fang! Nochmal, nochmal!", "Toooor! ⚽", "Hoppla – der war hoch!", "Ich fang ihn! … fast."] };
let reaktionNr = 0;
export const reaktion = (aktion) => { const l = REAKTION[aktion] || [""]; return l[reaktionNr++ % l.length]; };
export const RAUM_NAME = { "raum-zimmer": "Kinderzimmer", "raum-hell": "Sonnenzimmer", "raum-probe": "Proberaum", "raum-garten": "Garten", "raum-kueche": "Küche", "raum-spiel": "Spielzimmer", "raum-bad": "Badezimmer" };
/* 6.9.9: feste Deko je Raum (steht immer da, gehört nicht zum Shop) - [Symbol, Klasse für die Lage] */
export const RAUM_DEKO = { "raum-garten": [], "raum-probe": [], "raum-kueche": [], "raum-spiel": [],   /* gezeichnete Räume bringen ihre Deko mit */
                    "raum-bad": [["🛁", "fz-d-wanne"], ["🪞", "fz-d-spiegel"], ["🧼", "fz-d-seife"]],
                    "raum-zimmer": [], "raum-hell": [] };
/* 8.0.116: Sebastians Zeichnungen statt Emoji (Bad, Feste, Doktor) */
export const ZEICHNUNG = { "🛁": "deko-wanne", "🪞": "deko-spiegel", "🧼": "deko-seife", "🎄": "deko-tannenbaum", "🕯️": "deko-adventskranz",
                           "🌡️": "deko-thermometer", "🍵": "deko-teekanne", "🫖": "deko-teekanne" };
export const RAUM_TIPP = { "raum-kueche": "In der Küche schmeckt's am besten!", "raum-bad": "Im Bad wird man besonders sauber!",
                    "raum-garten": "Im Garten macht Ballspielen doppelt Spaß!", "raum-zimmer": "Im eigenen Bett schläft es sich am besten.",
                    "raum-hell": "Hier scheint die Sonne so schön herein!", "raum-probe": "Auf die Bühne – hier wird Musik gemacht!",
                    "raum-spiel": "Im Spielzimmer macht Streicheln besonders glücklich!" };
/* 6.9.36: Jeder Gegenstand weiß, wohin er gehört und wie groß er ist (Höhe in % der Zimmerhöhe).
   gross = hinten auf dem Boden, klein = vorne neben Franzi, wand = an die Wand, fenster = aufs Fensterbrett (sonst vorne). */
export const DING = {
  "spielzeug-musikbox": ["klein", 14],                     /* 6.9.50 */
  "spielzeug-liederbox": ["klein", 13],                    /* 8.0.119 */
  /* 6.9.55: Gegenstände je Raum */
  "moebel-mikrofon": ["gross", 30], "spielzeug-keyboard": ["gross", 22], "moebel-verstaerker": ["klein", 16], "moebel-discokugel": ["wand", 14],
  "moebel-gartenzwerg": ["klein", 14], "spielzeug-planschbecken": ["gross", 20], "moebel-blumenbeet": ["klein", 16], "spielzeug-sandkasten": ["gross", 20],
  "moebel-sessel": ["gross", 24], "moebel-stehlampe": ["gross", 36], "moebel-teppich": ["klein", 22], "moebel-spielkiste": ["klein", 14],
  "moebel-nachttisch": ["klein", 16],
  "moebel-backofen": ["gross", 20], "moebel-dekobaum": ["gross", 22], "moebel-rose": ["klein", 14],   /* 8.0.116 */
  "moebel-esstisch": ["gross", 20], "moebel-obstkorb": ["klein", 11], "spielzeug-kuchen": ["klein", 12],
  "spielzeug-trommel": ["klein", 12], "spielzeug-hase": ["klein", 12], "spielzeug-kreisel": ["klein", 8], "spielzeug-zug": ["klein", 9],
  "spielzeug-buch": ["klein", 7], "moebel-girlande": ["wand", 12], "moebel-rahmen": ["wand", 14], "moebel-kissen": ["klein", 9],
  "moebel-hochbeet": ["gross", 22], "moebel-gitarrenwand": ["wand", 26], "moebel-tvbild": ["wand", 14],
  "spielzeug-geschenk": ["klein", 10], "moebel-napf": ["klein", 6],
  "spielzeug-schaukelpferd": ["klein", 20], "spielzeug-zelt": ["gross", 30], "spielzeug-rutsche": ["gross", 28],
  "moebel-bett": ["gross", 30], "moebel-lampe": ["gross", 24], "spielzeug-schaukel": ["gross", 28], "spielzeug-gitarre": ["gross", 24],
  "moebel-aquarium": ["gross", 18], "moebel-pflanze": ["fenster", 13], "moebel-bild": ["wand", 15], "spielzeug-drachen": ["wand", 17],
  "spielzeug-ball": ["klein", 11], "spielzeug-teddy": ["klein", 13], "spielzeug-rakete": ["klein", 14], "spielzeug-ballon": ["klein", 15],
  "spielzeug-puzzle": ["klein", 9], "moebel-regal": ["gross", 30], "moebel-badeente": ["klein", 9],
  /* 9.2: zu jedem Teil von Franzis Welt, dazu Mitbringsel aus den großen Spielen */
  "moebel-arztkoffer": ["klein", 13], "moebel-zahnputzbecher": ["klein", 10], "moebel-schreibtisch": ["gross", 24], "moebel-staffelei": ["gross", 32], "spielzeug-giesskanne": ["klein", 11],
  "moebel-keksdose": ["klein", 13], "moebel-wecker": ["klein", 13], "moebel-wetterhaus": ["wand", 17], "moebel-briefkasten": ["gross", 28], "spielzeug-spielautomat": ["gross", 38],
  "moebel-popcorn": ["gross", 34], "moebel-naehmaschine": ["klein", 14], "spielzeug-zaubertafel": ["gross", 30], "moebel-globus": ["klein", 18], "moebel-tierkorb": ["klein", 13],
  "moebel-poster": ["wand", 24], "moebel-kleiderstange": ["gross", 34], "moebel-modepokal": ["klein", 15], "moebel-zauberpokal": ["klein", 15], "moebel-kristall": ["klein", 15],
  "moebel-buddelschiff": ["klein", 11], "moebel-leuchtturm": ["gross", 30], "moebel-papagei": ["gross", 30], "moebel-schatztruhe": ["klein", 16], "spielzeug-fuchs": ["klein", 15],
  "moebel-tierbild": ["wand", 19],
  /* 9.3: Andenken aus allen Spielen */
  "moebel-eule": ["klein", 14], "moebel-kartenhaus": ["klein", 15], "moebel-viererspiel": ["klein", 16], "moebel-drachenei": ["klein", 14], "moebel-zauberwuerfel": ["klein", 11], "spielzeug-roboter": ["klein", 15],
  "moebel-sonnenblume": ["klein", 16], "moebel-schubkarre": ["klein", 20], "moebel-lebkuchenhaus": ["klein", 18], "moebel-bonbonmaschine": ["gross", 26], "moebel-ritter": ["gross", 34], "spielzeug-drache": ["klein", 18],
  "moebel-sternenglas": ["klein", 12], "moebel-regenbogen": ["wand", 24], "moebel-lupe": ["klein", 14], "moebel-detektivkoffer": ["klein", 16], "moebel-goldmikro": ["klein", 13], "moebel-megafon": ["klein", 15],
  "moebel-medaillen": ["wand", 20], "moebel-pinselglas": ["klein", 11], "moebel-konsole": ["klein", 18], "moebel-pixelpokal": ["klein", 14], "moebel-pixelherz": ["klein", 14], "moebel-tourkoffer": ["klein", 17],
  "moebel-bandposter": ["wand", 20], "moebel-goldplatte": ["wand", 18], "moebel-tourbus": ["klein", 22],
  "moebel-zeitkapsel": ["klein", 17], "moebel-schneekugel": ["klein", 13], "moebel-geschenkturm": ["gross", 20], "spielzeug-huepfball": ["gross", 15], "moebel-trampolin": ["gross", 30],
  "moebel-fitpokal": ["klein", 12], "moebel-regenbogenkorb": ["klein", 17],
  "moebel-zauberhut": ["klein", 17], "moebel-werkzeugkasten": ["klein", 18], "moebel-siegerboot": ["klein", 19], "spielzeug-panda": ["klein", 17],
  "moebel-kuschelkorb": ["klein", 20], "spielzeug-einhorn": ["klein", 18], "moebel-zauberbuch": ["klein", 18], "moebel-wolkenlampe": ["klein", 19], "moebel-schneiderpuppe": ["gross", 32], "moebel-modekrone": ["klein", 16], "moebel-schatzvitrine": ["gross", 32], "moebel-wal": ["klein", 20],
};
export const BESCHREIBUNG = {
  "spielzeug-liederbox": "Lieder für Zähneputzen, Aufräumen, Essen & Co. – je öfter du hörst, desto mehr Lieder schaltet sie frei! 🎵",
  "spielzeug-musikbox": "Spielt Musik aus deinem Musik-Archiv – und Franzi tanzt dazu mit Discolicht! 💃",
  "spielzeug-ball": "Damit kannst du mit Franzi Ball spielen.", "moebel-bett": "Hier schläft Franzi am besten.",
  "spiel-memory": "Merkspiel: Finde die Paare.",
  "spiel-stimme": "Spiele mit deiner Stimme (Mikrofon): Möwenflug, Rakete und Echo-Höhle.", "spiel-huepfen": "Laufen, springen, Sterne sammeln mit Franzi.",
  "raum-hell": "Ein heller Raum mit zwei großen Fenstern.", "raum-probe": "Eine Bühne mit Schlagzeug und Boxen – hier wird Musik gemacht!",
  "raum-garten": "Draußen auf der Terrasse, mit Blick aufs Meer.", "raum-bad": "Im Bad wird Franzi besonders sauber.",
  "raum-kueche": "Eine gemütliche Küche mit Herd – hier schmeckt das Essen am besten.",
  "raum-spiel": "Ein grünes Spielzimmer mit Bauklötzen und Eisenbahn – hier kuschelt Franzi am liebsten.",
  "spielzeug-trommel": "Bumm, bumm – zum Krachmachen.", "spielzeug-hase": "Ein weicher Hase zum Kuscheln.",
  "spielzeug-kreisel": "Dreht sich und dreht sich …", "spielzeug-zug": "Eine kleine Eisenbahn aus Holz.",
  "spielzeug-buch": "Ein Buch mit vielen Bildern.", "moebel-girlande": "Bunte Fähnchen für die Wand – wie bei einer Party.",
  "moebel-rahmen": "Ein Bilderrahmen für die Wand.", "moebel-kissen": "Ein weiches Kissen – gern aufs Bett legen.",
  "moebel-hochbeet": "Hier wächst Gemüse für Franzi – jeden Tag ein bisschen mehr.",
  "moebel-gitarrenwand": "Eine E-Gitarre zum Aufhängen – anfassen und losrocken!", "moebel-tvbild": "Ein Bild von einem Fernseher – wie Franzi!",
  "spielzeug-geschenk": "Ein Geschenk! Was da wohl drin ist?", "moebel-napf": "Frisches Wasser – Franzi trinkt gern daraus.",
  "moebel-esstisch": "Ein Tisch zum gemeinsamen Essen.", "moebel-obstkorb": "Frisches Obst – gesund und lecker.",
  "spielzeug-kuchen": "Ein Kuchen mit Kerzen – für Geburtstage und Feste.", "spielzeug-schaukelpferd": "Hü-hott! Zum Schaukeln.",
  "spielzeug-zelt": "Ein kleines Zelt zum Verstecken und Kuscheln.", "spielzeug-rutsche": "Eine kleine Rutsche – wieeeh!",
  "moebel-discokugel": "Glitzert an der Decke – passt super zur Musikbox.", "spielzeug-planschbecken": "Zum Planschen an warmen Tagen.",
  "moebel-stehlampe": "Macht es gemütlich hell.", "moebel-teppich": "Weich unter den Füßen – kommt auf den Boden.",
  /* 9.2 */
  "moebel-arztkoffer": "Mit Hörrohr und Pflaster. Anfassen, und du untersuchst Franzi.", "moebel-zahnputzbecher": "Anfassen, und Franzi putzt die Zähne.",
  "moebel-schreibtisch": "Mit Lampe und Stiften. Anfassen, und ihr lernt zusammen.", "moebel-staffelei": "Anfassen, und du darfst malen.",
  "spielzeug-giesskanne": "Anfassen, und ihr geht in den Garten.", "moebel-keksdose": "Anfassen, und die Keksjagd beginnt.", "moebel-wecker": "Rrrring! Anfassen, und du stellst den Wecker.",
  "moebel-wetterhaus": "Sonne oder Regen? Anfassen, und du siehst das Wetter.", "moebel-briefkasten": "Anfassen, und du schaust nach neuer Post.",
  "spielzeug-spielautomat": "Ein echter Automat! Anfassen, und du kommst zu den alten Spielen.", "moebel-popcorn": "Frisches Popcorn! Anfassen, und das Kino fängt an.",
  "moebel-naehmaschine": "Anfassen, und du kommst in Franzis Modeatelier.", "spielzeug-zaubertafel": "Anfassen, und deine Linien werden echt.",
  "moebel-globus": "Anfassen, und ihr segelt auf Inselreise.", "moebel-tierkorb": "Anfassen, und ihr rettet Tiere im Wald.",
  "moebel-poster": "Hier hängt dein eigenes Poster aus dem Modeatelier.", "moebel-kleiderstange": "Für alle deine selbst genähten Sachen.", "moebel-modepokal": "Der große Preis der Modenschau.",
  "moebel-zauberpokal": "Für echte Zauberstift-Profis.", "moebel-kristall": "Er leuchtet geheimnisvoll.", "moebel-buddelschiff": "Ein kleines Schiff, das in eine Flasche passt.",
  "moebel-leuchtturm": "Er zeigt allen Booten den Weg nach Hause.", "moebel-papagei": "Pepe redet gern mit.", "moebel-schatztruhe": "Voll mit Gold von sechs Schätzen.",
  "spielzeug-fuchs": "Zum Kuscheln, so weich wie der echte.", "moebel-tierbild": "Alle deine Freunde aus dem Wald.",
  /* 9.3: Andenken aus allen Spielen */
  "moebel-eule": "Sie merkt sich einfach alles.", "moebel-kartenhaus": "Bitte nicht pusten!", "moebel-viererspiel": "Vier in einer Reihe, sogar gegen den Fuchs.",
  "moebel-drachenei": "Es knackt schon in der Schale.", "moebel-zauberwuerfel": "Drehen, drehen, noch einmal drehen.", "spielzeug-roboter": "Er hilft beim Knobeln.",
  "moebel-sonnenblume": "Sie lacht den ganzen Tag.", "moebel-schubkarre": "Alles selbst geerntet.", "moebel-lebkuchenhaus": "Knusper, knusper, knäuschen.",
  "moebel-bonbonmaschine": "Drehen, und ein Bonbon kullert heraus.", "moebel-ritter": "Er bewacht das ganze Zimmer.", "spielzeug-drache": "Er sieht wild aus und ist ganz lieb.",
  "moebel-sternenglas": "Alle Sterne, die ihr gefunden habt.", "moebel-regenbogen": "Er scheint auch, wenn es draußen regnet.", "moebel-lupe": "Damit entgeht dir keine Spur.",
  "moebel-detektivkoffer": "Voll mit Beweisen aus drei Fällen.", "moebel-goldmikro": "Für echte Gesangsstars.", "moebel-megafon": "Damit hört dich wirklich jeder.",
  "moebel-medaillen": "Zusammen gewonnen.", "moebel-pinselglas": "Von zehn Bildern ist das Wasser lila.", "moebel-konsole": "Ein echtes Sammlerstück.",
  "moebel-pixelpokal": "Für zehn Abzeichen.", "moebel-pixelherz": "Ein Leben extra, für 25 Abzeichen.", "moebel-tourkoffer": "Mit Aufklebern von unterwegs.",
  "moebel-bandposter": "Das Plakat von eurer Tournee.", "moebel-goldplatte": "Die bekommen nur die ganz Großen.", "moebel-tourbus": "Damit seid ihr bis ins Stadion gefahren.",
  "moebel-zeitkapsel": "Drinnen wartet etwas von dir auf dich.", "moebel-schneekugel": "Einmal schütteln, und es schneit.", "moebel-geschenkturm": "Ein ganzes Jahr voller Überraschungen.",
  "spielzeug-huepfball": "Boing! Festhalten nicht vergessen.", "moebel-trampolin": "Höher! Noch höher!", "moebel-fitpokal": "Für 25 Tage Bewegung.", "moebel-regenbogenkorb": "Alles, was du schon probiert hast.",
  "moebel-zauberhut": "Für 120 Sterne beim Zauberstift.", "moebel-werkzeugkasten": "Für echte Rätselbauer.", "moebel-siegerboot": "Das schnellste Boot der Regatta.", "spielzeug-panda": "Für das volle Tierbuch mit 30 Tieren.",
  "moebel-kuschelkorb": "Da passen gleich zwei Freunde hinein.", "spielzeug-einhorn": "Für das volle Tierbuch.", "moebel-zauberbuch": "Hier stehen alle Rätsel des Tages drin.", "moebel-wolkenlampe": "Direkt aus dem Wolkenschloss.",
  "moebel-schneiderpuppe": "Für echte Modeprofis.", "moebel-modekrone": "Für 15 Modenschauen.", "moebel-schatzvitrine": "Darin steht alles, was du aus dem Meer geholt hast.", "moebel-wal": "Er kennt das Ferne Meer wie kein anderer.",
};
/* 6.9.59/6.9.60: Gegenstände im Zimmer starten passende Spiele und Seiten (zusätzlich zu den Kacheln) */
export const DING_AKTIONEN = [
  { ding: "moebel-mikrofon", spiel: "spiel-stimme", symbol: "🎤", titel: "Ins Mikrofon singen" },
  { ding: "spielzeug-gitarre", spiel: "spiel-bassabenteuer", symbol: "🎸", titel: "Bass spielen" },              /* 8.1: statt Musik-Akademie */
  { ding: "spielzeug-keyboard", spiel: "spiel-lieder", symbol: "🎹", titel: "Musik machen im Musikstudio" },
  { ding: "moebel-gitarrenwand", spiel: "spiel-bassabenteuer", symbol: "🎸", titel: "Bass von der Wand nehmen" },
  { ding: "spielzeug-puzzle", spiel: "spiel-memory", symbol: "🧩", titel: "Bilder-Memory" },
  { ding: "moebel-rahmen", spiel: "spiel-fotoalbum", symbol: "🖼️", titel: "Fotos ansehen" },
];
/* 9.2: Diese Sachen öffnen beim Anfassen ihre App (nur dort, damit die Liste im Zimmer kurz bleibt). Ist die App ausgeblendet, sagt Franzi nur einen Satz. */
export const DING_APP = { "moebel-schreibtisch": "spiel-lernen", "moebel-staffelei": "spiel-malen", "spielzeug-giesskanne": "spiel-garten", "moebel-keksdose": "spiel-keks", "moebel-wecker": "spiel-wecker",
  "moebel-wetterhaus": "spiel-wetter", "moebel-briefkasten": "spiel-nachrichten", "spielzeug-spielautomat": "retro", "moebel-popcorn": "archiv-video", "moebel-naehmaschine": "spiel-atelier", "moebel-poster": "spiel-atelier",
  "moebel-kleiderstange": "spiel-atelier", "spielzeug-zaubertafel": "spiel-zauberstift", "moebel-globus": "spiel-insel", "moebel-leuchtturm": "spiel-insel", "moebel-tierkorb": "spiel-tierrettung", "moebel-tierbild": "spiel-tierrettung",
  /* 9.3: Andenken aus allen Spielen */
  "moebel-eule": "spiel-memory", "moebel-kartenhaus": "spiel-memory", "moebel-viererspiel": "spiel-vier", "moebel-drachenei": "spiel-vier", "moebel-zauberwuerfel": "spiel-puzzle",
  "spielzeug-roboter": "spiel-puzzle", "moebel-sonnenblume": "spiel-garten", "moebel-schubkarre": "spiel-garten", "moebel-lebkuchenhaus": "spiel-keks", "moebel-bonbonmaschine": "spiel-keks",
  "moebel-ritter": "spiel-labyrinth", "spielzeug-drache": "spiel-labyrinth", "moebel-sternenglas": "spiel-huepfen", "moebel-regenbogen": "spiel-huepfen", "moebel-lupe": "spiel-detektiv",
  "moebel-detektivkoffer": "spiel-detektiv", "moebel-goldmikro": "spiel-karaoke", "moebel-megafon": "spiel-stimme", "moebel-medaillen": "spiel-handys", "moebel-pinselglas": "spiel-malen",
  "moebel-konsole": "retro", "moebel-pixelpokal": "retro", "moebel-pixelherz": "retro", "moebel-tourkoffer": "spiel-bassabenteuer", "moebel-bandposter": "spiel-bassabenteuer",
  "moebel-goldplatte": "spiel-bassabenteuer", "moebel-tourbus": "spiel-bassabenteuer",
  "moebel-zeitkapsel": "spiel-schatzkiste", "moebel-schneekugel": "spiel-schatzkiste", "moebel-geschenkturm": "spiel-schatzkiste", "spielzeug-huepfball": "spiel-fit", "moebel-trampolin": "spiel-fit", "moebel-fitpokal": "spiel-fit", "moebel-regenbogenkorb": "spiel-fit",
  "moebel-zauberhut": "spiel-zauberstift", "moebel-werkzeugkasten": "spiel-zauberstift", "moebel-siegerboot": "spiel-insel", "spielzeug-panda": "spiel-tierrettung",
  "moebel-kuschelkorb": "spiel-tierrettung", "spielzeug-einhorn": "spiel-tierrettung", "moebel-zauberbuch": "spiel-zauberstift", "moebel-wolkenlampe": "spiel-zauberstift", "moebel-schneiderpuppe": "spiel-atelier", "moebel-modekrone": "spiel-atelier", "moebel-schatzvitrine": "spiel-insel", "moebel-wal": "spiel-insel" };
/* 9.2: … und was Franzi zu den Mitbringseln und neuen Sachen sagt */
export const DING_SATZ_NEU = { "moebel-schreibtisch": "Hier mache ich meine Hausaufgaben!", "moebel-staffelei": "Malst du mich?", "spielzeug-giesskanne": "Plitsch, platsch! Haben die Blumen Durst?", "moebel-keksdose": "Nur ein Keks. Oder zwei. Oder drei!",
  "moebel-wecker": "Rrrrring! Aufstehen!", "moebel-wetterhaus": "Kommt heute die Sonne raus?", "moebel-briefkasten": "Ist Post für mich da?", "spielzeug-spielautomat": "Piu, piu, piu! Highscore!", "moebel-popcorn": "Plopp, plopp, plopp! Mmmh!",
  "moebel-naehmaschine": "Ratter, ratter, ratter!", "spielzeug-zaubertafel": "Simsalabim!", "moebel-globus": "Wohin reisen wir?", "moebel-tierkorb": "Hier darf sich ein Tier ausruhen.", "moebel-arztkoffer": "Mir geht es gut! Willst du mal mein Herz hören? Bumm, bumm!",
  "moebel-poster": "Das hast du gemalt! Ich liebe es!", "moebel-kleiderstange": "Was ziehe ich heute an?", "moebel-modepokal": "Den haben wir zusammen gewonnen!", "moebel-zauberpokal": "Wir sind das beste Zauberteam der Welt!",
  "moebel-kristall": "Uiii, der leuchtet ja!", "moebel-buddelschiff": "Wie ist das Schiff da reingekommen?", "moebel-leuchtturm": "Blink, blink! Hier geht's nach Hause!", "moebel-papagei": "Pepe sagt: Franzi ist die Beste! Krah!",
  "moebel-schatztruhe": "Wir sind reich! Alles voller Gold!", "moebel-tierbild": "Schau, da sind alle unsere Waldfreunde!",
  /* 9.3: Andenken aus allen Spielen */
  "moebel-eule": "Schuhu! Die Eule weiß, wo jede Karte liegt.", "moebel-kartenhaus": "Psst! Nicht wackeln, sonst fällt es um!", "moebel-viererspiel": "Rot oder Gelb? Ich nehme Rot!",
  "moebel-drachenei": "Knack! Hallo, kleiner Drache!", "moebel-zauberwuerfel": "Wie herum gehört das nur?", "spielzeug-roboter": "Piep, piep! Robbi sagt: Hallo, Mensch!",
  "moebel-sonnenblume": "Susi, du strahlst ja wieder!", "moebel-schubkarre": "So viel Gemüse! Das haben wir geschafft!", "moebel-lebkuchenhaus": "Darf ich ein Stück vom Dach?",
  "moebel-bonbonmaschine": "Klick, klack, kuller! Ein rotes!", "moebel-ritter": "Rudi passt auf uns auf!", "spielzeug-drache": "Dodo kann Feuer spucken. Aber nur ganz kleines!",
  "moebel-sternenglas": "Schau, sie leuchten sogar im Dunkeln!", "moebel-regenbogen": "Ein Regenbogen im Zimmer! Nur für uns!", "moebel-lupe": "Huch! Bin ich da drin aber groß!",
  "moebel-detektivkoffer": "Pssst! Streng geheim!", "moebel-goldmikro": "La, la, laaa! Test, eins, zwei!", "moebel-megafon": "HALLO! Oh. Das war laut.",
  "moebel-medaillen": "Gold, Silber und Bronze! Alles unseres!", "moebel-pinselglas": "Lila Wasser! Nicht trinken!", "moebel-konsole": "Pusten, einstecken, los!",
  "moebel-pixelpokal": "Der ist ja ganz eckig!", "moebel-pixelherz": "Plus ein Leben!", "moebel-tourkoffer": "Alles eingepackt? Dann ab auf Tour!",
  "moebel-bandposter": "Das bin ja ich! Mit Gitarre!", "moebel-goldplatte": "Gold! Für unseren Bass!", "moebel-tourbus": "Tuut, tuut! Alle einsteigen!",
  "moebel-zeitkapsel": "Nicht reingucken! Erst wenn der Tag da ist!", "moebel-schneekugel": "Schau, es schneit! Mitten im Zimmer!", "moebel-geschenkturm": "So viele Päckchen haben wir aufgemacht!",
  "spielzeug-huepfball": "Boing, boing, boing!", "moebel-trampolin": "Ich springe bis an die Decke!", "moebel-fitpokal": "Fühl mal, meine Muskeln!", "moebel-regenbogenkorb": "Mmh, ein ganzer Regenbogen!",
  "moebel-zauberhut": "Simsalabim! Ist da etwa ein Hase drin?", "moebel-werkzeugkasten": "Hammer, Säge, Schraubenzieher. Was bauen wir?", "moebel-siegerboot": "Volle Fahrt voraus!", "spielzeug-panda": "Pao mampft schon wieder Bambus.",
  "moebel-kuschelkorb": "Psst! Die beiden schlafen gerade ein.", "spielzeug-einhorn": "Emmi sagt: Glitzer hilft fast immer!", "moebel-zauberbuch": "Hokuspokus! Was steht wohl auf der nächsten Seite?", "moebel-wolkenlampe": "Sie macht ganz weiches Licht. Gähn!",
  "moebel-schneiderpuppe": "Halt still, ich nähe noch schnell den Saum!", "moebel-modekrone": "Verneigt euch! Hier kommt Königin Franzi!", "moebel-schatzvitrine": "Bitte nicht anfassen, das ist mein Museum! Na gut, einmal.", "moebel-wal": "Pffffft! Jetzt sind wir alle nass!" };
export const OHNE_FREUDE = new Set(["spiel-fotoalbum"]);          /* Seiten, keine Spiele: Franzi zählt sie nicht als gespielt */
export const ART_NAME = { spiel: "Spiel", raum: "Raum", kleidung: "Kleidung", spielzeug: "Spielzeug", moebel: "Möbel" };
