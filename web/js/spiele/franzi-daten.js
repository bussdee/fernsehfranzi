/* FernsehFranzi 8.0.107 - Franzis feste Tabellen (Reiter, Aktionen, Werte, Gesichter, Räume, Dinge, Beschreibungen) aus franzi.js gelöst. */
export const REITER = [["zimmer", "🏠 Zimmer"], ["spielen", "🎮 Spielen"], ["shop", "🛍️ Shop"], ["schrank", "👗 Schrank & Zimmer"], ["tagebuch", "📔 Tagebuch"]];
export const AKTIONEN = [["fuettern", "🍎", "Füttern"], ["waschen", "🛁", "Waschen"], ["streicheln", "🤗", "Streicheln"],
                  ["schlafen", "🛏️", "Schlafen legen"], ["ball", "⚽", "Ball spielen"],
                  ["zaehne", "🪥", "Zähne putzen"], ["schlaflied", "🎶", "Schlaflied singen"]];   /* 8.0.53: Minispiele */
export const WERTE = [["hunger", "🍎", "Satt"], ["sauber", "🫧", "Sauber"], ["energie", "⚡", "Energie"], ["glueck", "💛", "Glück"], ["ruhe", "😌", "Ruhe"]];   /* 8.0.27: Ruhe */
export const GESICHT = { froehlich: "froh", anhaenglich: "verliebt", muede: "muede", schlaefrig: "schlaf", vertraeumt: "schlaf",
                  hungrig: "traurig", schmutzig: "traurig", gelangweilt: "traurig", trotzig: "grummelig", unterwegs: "froh",   /* 8.0.38 */
                  genervt: "genervt", grummelig: "grummelig",   /* 6.9.45: neue Gesichter */
                  stolz: "jubel", neugierig: "froh", gestresst: "schwindelig", krank: "muede", aufgedreht: "frech",   /* 8.0.27 */
                  verschlafen: "muede", kuschelig: "verliebt" };   /* 8.0.36: Tagesrhythmus */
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
};
export const BESCHREIBUNG = {
  "spielzeug-liederbox": "Lieder für Zähneputzen, Aufräumen, Essen & Co. – je öfter du hörst, desto mehr Lieder schaltet sie frei! 🎵",
  "spielzeug-musikbox": "Spielt Musik aus deinem Musik-Archiv – und Franzi tanzt dazu mit Discolicht! 💃",
  "spielzeug-ball": "Damit kannst du mit Franzi Ball spielen.", "moebel-bett": "Hier schläft Franzi am besten.",
  "spiel-memory": "Merkspiel: Finde die Paare.", "spiel-dreigewinnt": "Drei in eine Reihe – gegen Franzi.",
  "spiel-simon": "Farben-Echo: Merk dir die Reihenfolge der Farben.", "spiel-snake": "Sammle Futter, werde immer länger.",
  "spiel-stimme": "Spiele mit deiner Stimme (Mikrofon): Möwenflug, Drache und Ton-Kanone.", "spiel-huepfen": "Laufen, springen, Sterne sammeln mit Franzi.",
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
};
/* 6.9.59/6.9.60: Gegenstände im Zimmer starten passende Spiele und Seiten (zusätzlich zu den Kacheln) */
export const DING_AKTIONEN = [
  { ding: "moebel-mikrofon", spiel: "spiel-stimme", symbol: "🎤", titel: "Ins Mikrofon singen" },
  { ding: "spielzeug-gitarre", spiel: "spiel-bass", symbol: "🎸", titel: "Gitarre spielen" },
  { ding: "spielzeug-keyboard", spiel: "spiel-bass", symbol: "🎹", titel: "Keyboard spielen" },
  { ding: "moebel-gitarrenwand", spiel: "spiel-bass", symbol: "🎸", titel: "Gitarre von der Wand nehmen" },
  { ding: "spielzeug-trommel", spiel: "spiel-simon", symbol: "🥁", titel: "Trommel-Echo (Töne nachspielen)" },
  { ding: "spielzeug-puzzle", spiel: "spiel-memory", symbol: "🧩", titel: "Bilder-Memory" },
  { ding: "moebel-rahmen", spiel: "spiel-fotoalbum", symbol: "🖼️", titel: "Fotos ansehen" },
];
export const OHNE_FREUDE = new Set(["spiel-fotoalbum"]);          /* Seiten, keine Spiele: Franzi zählt sie nicht als gespielt */
export const ART_NAME = { spiel: "Spiel", raum: "Raum", kleidung: "Kleidung", spielzeug: "Spielzeug", moebel: "Möbel" };
