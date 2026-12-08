/* FernsehFranzi 8.0.98 - Englisch professionell (eigene Inhalte): Wortschatz mit Bildern in Themen und Stufen,
 * Sätze und Grammatik mit Erklärkarten. Alle Aufgaben laufen im gemeinsamen Quiz der Lernspiele (vier Antworten).
 *
 * Wortschatz: THEMEN[i] = { id, name, symbol, woerter: [[bild, englisch, deutsch], …] }
 *   Stufe 1 ⭐   Bild → Wort, Wort → Deutsch
 *   Stufe 2 ⭐⭐  Deutsch → Wort, Lückenwort (fehlender Buchstabe)
 *   Stufe 3 ⭐⭐⭐ Richtig geschrieben?, alles gemischt
 * Jede Wort-Aufgabe trägt {wort: {en, de}} - die Lernkartei merkt sich falsche Wörter (Server, /api/lernen/kartei).
 */

export const THEMEN = [
  { id: "tiere", name: "Tiere", symbol: "🐶", woerter: [
    ["🐶", "dog", "Hund"], ["🐱", "cat", "Katze"], ["🐭", "mouse", "Maus"], ["🐴", "horse", "Pferd"], ["🐮", "cow", "Kuh"],
    ["🐷", "pig", "Schwein"], ["🐸", "frog", "Frosch"], ["🐟", "fish", "Fisch"], ["🐦", "bird", "Vogel"], ["🐝", "bee", "Biene"],
    ["🦁", "lion", "Löwe"], ["🐘", "elephant", "Elefant"], ["🐵", "monkey", "Affe"], ["🐰", "rabbit", "Hase"], ["🐻", "bear", "Bär"],
    ["🦊", "fox", "Fuchs"], ["🐢", "turtle", "Schildkröte"], ["🦋", "butterfly", "Schmetterling"], ["🐧", "penguin", "Pinguin"],
    ["🦉", "owl", "Eule"], ["🐑", "sheep", "Schaf"], ["🐔", "chicken", "Huhn"]] },
  { id: "farben", name: "Farben", symbol: "🎨", woerter: [
    ["🟥", "red", "rot"], ["🟦", "blue", "blau"], ["🟨", "yellow", "gelb"], ["🟩", "green", "grün"], ["⬛", "black", "schwarz"],
    ["⬜", "white", "weiß"], ["🟧", "orange", "orange"], ["🟪", "purple", "lila"], ["🟫", "brown", "braun"], ["🩷", "pink", "rosa"],
    ["🩶", "grey", "grau"], ["🌈", "colourful", "bunt"], ["🥇", "gold", "golden"], ["🥈", "silver", "silbern"], ["🌑", "dark", "dunkel"]] },
  { id: "zahlen", name: "Zahlen", symbol: "🔢", woerter: [
    ["0️⃣", "zero", "null"], ["1️⃣", "one", "eins"], ["2️⃣", "two", "zwei"], ["3️⃣", "three", "drei"], ["4️⃣", "four", "vier"],
    ["5️⃣", "five", "fünf"], ["6️⃣", "six", "sechs"], ["7️⃣", "seven", "sieben"], ["8️⃣", "eight", "acht"], ["9️⃣", "nine", "neun"],
    ["🔟", "ten", "zehn"], ["1️⃣1️⃣", "eleven", "elf"], ["1️⃣2️⃣", "twelve", "zwölf"], ["1️⃣3️⃣", "thirteen", "dreizehn"],
    ["1️⃣5️⃣", "fifteen", "fünfzehn"], ["2️⃣0️⃣", "twenty", "zwanzig"], ["5️⃣0️⃣", "fifty", "fünfzig"], ["💯", "one hundred", "hundert"]] },
  { id: "schule", name: "Schule", symbol: "🏫", woerter: [
    ["🏫", "school", "Schule"], ["✏️", "pencil", "Bleistift"], ["🖊️", "pen", "Kuli"], ["📏", "ruler", "Lineal"], ["📖", "book", "Buch"],
    ["🎒", "school bag", "Schulranzen"], ["📓", "exercise book", "Heft"], ["✂️", "scissors", "Schere"], ["🖍️", "crayon", "Wachsmalstift"],
    ["🧑‍🏫", "teacher", "Lehrer/in"], ["🪑", "chair", "Stuhl"], ["🗑️", "bin", "Mülleimer"], ["🧮", "maths", "Mathe"],
    ["🎨", "art", "Kunst"], ["⚽", "PE", "Sport"], ["🔔", "break", "Pause"], ["🧽", "sponge", "Schwamm"], ["📐", "set square", "Geodreieck"]] },
  { id: "familie", name: "Familie", symbol: "👨‍👩‍👧", woerter: [
    ["👩", "mother", "Mutter"], ["👨", "father", "Vater"], ["👧", "sister", "Schwester"], ["👦", "brother", "Bruder"],
    ["👵", "grandma", "Oma"], ["👴", "grandpa", "Opa"], ["👶", "baby", "Baby"], ["🧑‍🤝‍🧑", "friend", "Freund/in"],
    ["👩‍🦰", "aunt", "Tante"], ["🧔", "uncle", "Onkel"], ["🧒", "cousin", "Cousin/e"], ["👪", "family", "Familie"],
    ["👫", "parents", "Eltern"], ["🧑", "child", "Kind"], ["🐕", "pet", "Haustier"]] },
  { id: "essen", name: "Essen & Trinken", symbol: "🍎", woerter: [
    ["🍎", "apple", "Apfel"], ["🍌", "banana", "Banane"], ["🍞", "bread", "Brot"], ["🧀", "cheese", "Käse"], ["🥛", "milk", "Milch"],
    ["🍓", "strawberry", "Erdbeere"], ["🍇", "grapes", "Weintrauben"], ["🍊", "orange", "Orange"], ["🥕", "carrot", "Karotte"],
    ["🍦", "ice cream", "Eis"], ["🥚", "egg", "Ei"], ["🍪", "biscuit", "Keks"], ["🍕", "pizza", "Pizza"], ["🎂", "cake", "Kuchen"],
    ["💧", "water", "Wasser"], ["🧃", "juice", "Saft"], ["🍝", "noodles", "Nudeln"], ["🥔", "potato", "Kartoffel"], ["🍅", "tomato", "Tomate"],
    ["🧈", "butter", "Butter"]] },
  { id: "kleidung", name: "Kleidung", symbol: "👕", woerter: [
    ["👕", "T-shirt", "T-Shirt"], ["👖", "trousers", "Hose"], ["👗", "dress", "Kleid"], ["🧦", "socks", "Socken"], ["👟", "shoes", "Schuhe"],
    ["🧥", "jacket", "Jacke"], ["🧣", "scarf", "Schal"], ["🧤", "gloves", "Handschuhe"], ["🎩", "hat", "Hut"], ["🧢", "cap", "Kappe"],
    ["🥾", "boots", "Stiefel"], ["🩳", "shorts", "kurze Hose"], ["👚", "blouse", "Bluse"], ["🩱", "swimsuit", "Badeanzug"],
    ["👓", "glasses", "Brille"], ["🥼", "coat", "Mantel"]] },
  { id: "koerper", name: "Körper", symbol: "🖐️", woerter: [
    ["👁️", "eye", "Auge"], ["👂", "ear", "Ohr"], ["👃", "nose", "Nase"], ["👄", "mouth", "Mund"], ["🦷", "tooth", "Zahn"],
    ["🖐️", "hand", "Hand"], ["🦶", "foot", "Fuß"], ["🦵", "leg", "Bein"], ["💪", "arm", "Arm"], ["🧠", "head", "Kopf"],
    ["💇", "hair", "Haare"], ["👅", "tongue", "Zunge"], ["☝️", "finger", "Finger"], ["🫀", "heart", "Herz"], ["🙂", "face", "Gesicht"],
    ["🦴", "bone", "Knochen"]] },
  { id: "wetter", name: "Wetter & Jahreszeiten", symbol: "🌦️", woerter: [
    ["☀️", "sunny", "sonnig"], ["🌧️", "rainy", "regnerisch"], ["❄️", "snowy", "verschneit"], ["☁️", "cloudy", "bewölkt"],
    ["💨", "windy", "windig"], ["🌫️", "foggy", "neblig"], ["⛈️", "stormy", "stürmisch"], ["🥵", "hot", "heiß"], ["🥶", "cold", "kalt"],
    ["🌈", "rainbow", "Regenbogen"], ["🌸", "spring", "Frühling"], ["🏖️", "summer", "Sommer"], ["🍂", "autumn", "Herbst"],
    ["⛄", "winter", "Winter"], ["☔", "umbrella", "Regenschirm"], ["⚡", "lightning", "Blitz"]] },
  { id: "zuhause", name: "Zuhause", symbol: "🏠", woerter: [
    ["🏠", "house", "Haus"], ["🚪", "door", "Tür"], ["🪟", "window", "Fenster"], ["🛏️", "bed", "Bett"], ["🪑", "chair", "Stuhl"],
    ["🛋️", "sofa", "Sofa"], ["🛁", "bath", "Badewanne"], ["🚿", "shower", "Dusche"], ["🍽️", "kitchen", "Küche"], ["🪴", "garden", "Garten"],
    ["💡", "lamp", "Lampe"], ["📺", "TV", "Fernseher"], ["⏰", "clock", "Uhr"], ["🔑", "key", "Schlüssel"], ["🪜", "stairs", "Treppe"],
    ["🧸", "teddy", "Teddy"], ["🪞", "mirror", "Spiegel"]] },
  { id: "hobbys", name: "Hobbys", symbol: "⚽", woerter: [
    ["⚽", "football", "Fußball"], ["🏊", "swimming", "Schwimmen"], ["🚲", "cycling", "Radfahren"], ["🎸", "guitar", "Gitarre"],
    ["🎹", "piano", "Klavier"], ["🎨", "painting", "Malen"], ["📚", "reading", "Lesen"], ["💃", "dancing", "Tanzen"], ["🎤", "singing", "Singen"],
    ["🎮", "computer games", "Videospiele"], ["🏀", "basketball", "Basketball"], ["🛼", "skating", "Rollschuhlaufen"],
    ["🧗", "climbing", "Klettern"], ["🐴", "riding", "Reiten"], ["🧩", "puzzle", "Puzzle"], ["🍳", "cooking", "Kochen"]] },
  { id: "gefuehle", name: "Gefühle", symbol: "😊", woerter: [
    ["😊", "happy", "fröhlich"], ["😢", "sad", "traurig"], ["😠", "angry", "wütend"], ["😨", "scared", "ängstlich"], ["😴", "tired", "müde"],
    ["🤩", "excited", "aufgeregt"], ["😮", "surprised", "überrascht"], ["🥱", "bored", "gelangweilt"], ["😋", "hungry", "hungrig"],
    ["🥰", "in love", "verliebt"], ["😎", "cool", "cool"], ["🤒", "ill", "krank"], ["😌", "calm", "ruhig"], ["😳", "shy", "schüchtern"],
    ["🤗", "friendly", "freundlich"], ["😄", "funny", "lustig"]] },
];

export const STUFEN = [[1, "⭐ Bild und Wort"], [2, "⭐⭐ Übersetzen und Lücken"], [3, "⭐⭐⭐ Richtig schreiben"]];

const zufall = (n) => Math.floor(Math.random() * n);
const mische = (l) => { const k = l.slice(); for (let i = k.length - 1; i > 0; i--) { const j = zufall(i + 1); [k[i], k[j]] = [k[j], k[i]]; } return k; };
export function vier(richtig, falsche) {
  const f = mische([...new Set(falsche.map(String).filter((x) => x !== String(richtig)))]).slice(0, 3);
  return mische([richtig, ...f]);
}

/** Lückenwort: ein Buchstabe fehlt (nur echte Buchstaben, keine Leerzeichen) */
export function luecke(wort) {
  const stellen = [...wort].map((c, i) => (/[a-z]/i.test(c) ? i : -1)).filter((i) => i >= 0);
  const i = stellen[zufall(stellen.length)];
  const richtig = wort[i].toLowerCase();
  const andere = mische("aeioustrnlmdcbgkp".split("").filter((c) => c !== richtig)).slice(0, 3);
  return { text: wort.slice(0, i) + "_" + wort.slice(i + 1), richtig, antworten: mische([richtig, ...andere]) };
}

/** Falsch geschriebene Varianten (zwei Buchstaben getauscht, einer verdoppelt, einer fehlt) - nie das richtige Wort */
export function verschrieben(wort) {
  const out = new Set();
  const b = [...wort];
  for (let n = 0; n < 40 && out.size < 3; n++) {
    const k = b.slice(), i = 1 + zufall(Math.max(1, k.length - 2)), art = n % 3;
    if (!/[a-z]/i.test(k[i] || "")) continue;
    if (art === 0 && i + 1 < k.length && k[i] !== k[i + 1] && /[a-z]/i.test(k[i + 1])) [k[i], k[i + 1]] = [k[i + 1], k[i]];
    else if (art === 1) k.splice(i, 0, k[i]);
    else if (k.length > 3) k.splice(i, 1);
    const w = k.join("");
    if (w !== wort) out.add(w);
  }
  return [...out];
}

/** eine Aufgabe zu einem Wort in der gewünschten Stufe; `alle` = Wörter für falsche Antworten */
export function wortAufgabe(w, alle, stufe) {
  const [b, en, de] = w;
  const arten = stufe === 1 ? (b ? ["bild", "ende"] : ["ende"]) : stufe === 2 ? ["deen", "luecke"] : ["schreiben", "deen", "bild", "luecke"];
  let art = arten[zufall(arten.length)];
  if (art === "bild" && !b) art = "ende";
  const wort = { en, de };
  const ens = alle.map((x) => x[1]), des = alle.map((x) => x[2]);
  if (art === "bild" && b) return { frage: "What is it?", bildText: b, richtig: en, antworten: vier(en, ens), wort };
  if (art === "ende") return { frage: `„${en}“ heißt auf Deutsch …`, bildText: b, richtig: de, antworten: vier(de, des), wort };
  if (art === "luecke") { const l = luecke(en); return { frage: `Welcher Buchstabe fehlt? (${de})`, bildText: l.text, richtig: l.richtig, antworten: l.antworten, wort }; }
  if (art === "schreiben") {
    const f = verschrieben(en);
    if (f.length >= 3) return { frage: `Wie schreibt man „${de}“ richtig?`, bildText: b, richtig: en, antworten: mische([en, ...f.slice(0, 3)]), wort };
  }
  return { frage: `„${de}“ auf Englisch?`, bildText: stufe < 3 ? b : "", richtig: en, antworten: vier(en, ens), wort };
}

/** Thema-Runde: jedes Wort einmal (gemischt), dann von vorn */
export function themaRunde(thema, stufe) {
  let stapel = [];
  return () => {
    if (!stapel.length) stapel = mische(thema.woerter);
    return wortAufgabe(stapel.pop(), thema.woerter, stufe);
  };
}

/* ------------------------------------------------------------------ Sätze und Grammatik */
/* GRAMMATIK[i] = { id, name, symbol, erklaerung: [Zeilen], aufgaben: [[frage, richtig, [falsch…]], …] } */
export const GRAMMATIK = [
  { id: "tobe", name: "am · is · are", symbol: "🙋", erklaerung: [
      "„sein“ heißt auf Englisch to be:", "I am · you are · he/she/it is", "we are · you are · they are",
      "Kurz: I'm, you're, he's, she's, it's, we're, they're"], aufgaben: [
      ["I ___ nine years old.", "am", ["is", "are", "be"]], ["She ___ my sister.", "is", ["am", "are", "be"]],
      ["We ___ friends.", "are", ["is", "am", "be"]], ["The cat ___ black.", "is", ["are", "am", "be"]],
      ["You ___ funny!", "are", ["is", "am", "be"]], ["They ___ in the garden.", "are", ["is", "am", "be"]],
      ["It ___ cold today.", "is", ["are", "am", "be"]], ["My parents ___ at home.", "are", ["is", "am", "be"]],
      ["He ___ tired.", "is", ["are", "am", "be"]], ["I ___ happy.", "am", ["is", "are", "be"]]] },
  { id: "havegot", name: "have got · has got", symbol: "🎁", erklaerung: [
      "„haben/besitzen“: have got", "I/you/we/they have got", "he/she/it has got",
      "Kurz: I've got, she's got · verneint: haven't got, hasn't got"], aufgaben: [
      ["I ___ got a dog.", "have", ["has", "is", "am"]], ["She ___ got a red bike.", "has", ["have", "is", "are"]],
      ["We ___ got two cats.", "have", ["has", "are", "is"]], ["My brother ___ got a guitar.", "has", ["have", "is", "are"]],
      ["They ___ got a big garden.", "have", ["has", "is", "am"]], ["It ___ got four legs.", "has", ["have", "is", "are"]],
      ["___ you got a pet?", "Have", ["Has", "Are", "Is"]], ["___ he got a sister?", "Has", ["Have", "Is", "Are"]],
      ["I haven't ___ a pencil.", "got", ["get", "have", "has"]]] },
  { id: "plural", name: "Mehrzahl (Plural)", symbol: "🍎🍎", erklaerung: [
      "Mehrzahl: meistens ein -s: one cat → two cats", "nach s, sh, ch, x: -es: box → boxes",
      "y nach Mitlaut wird -ies: baby → babies", "Ausnahmen: child → children, man → men, mouse → mice, foot → feet"], aufgaben: [
      ["one dog – two ___", "dogs", ["doges", "dog", "dogies"]], ["one box – three ___", "boxes", ["boxs", "box", "boxies"]],
      ["one baby – two ___", "babies", ["babys", "babyes", "baby"]], ["one child – many ___", "children", ["childs", "childes", "child"]],
      ["one mouse – two ___", "mice", ["mouses", "mousies", "mouse"]], ["one bus – two ___", "buses", ["buss", "bus", "busies"]],
      ["one foot – two ___", "feet", ["foots", "footes", "feets"]], ["one apple – five ___", "apples", ["applees", "apple", "applies"]],
      ["one man – two ___", "men", ["mans", "manes", "mens"]], ["one book – ten ___", "books", ["bookes", "book", "bookies"]]] },
  { id: "sform", name: "he · she · it + s", symbol: "🔤", erklaerung: [
      "Bei he, she, it bekommt das Tunwort ein -s:", "I play – she plays · I like – he likes",
      "nach s, sh, ch, o: -es: he goes, she watches", "„Merksatz: He, she, it – das s muss mit!“"], aufgaben: [
      ["She ___ football.", "plays", ["play", "playing", "plaies"]], ["I ___ apples.", "like", ["likes", "liking", "likees"]],
      ["He ___ to school.", "goes", ["go", "gos", "going"]], ["My cat ___ milk.", "drinks", ["drink", "drinkes", "drinking"]],
      ["We ___ in Berlin.", "live", ["lives", "living", "livs"]], ["Tom ___ TV every day.", "watches", ["watch", "watchs", "watching"]],
      ["They ___ songs.", "sing", ["sings", "singes", "singing"]], ["It ___ very fast.", "runs", ["run", "runes", "running"]],
      ["Mum ___ a book.", "reads", ["read", "readies", "reading"]], ["You ___ the piano.", "play", ["plays", "plaies", "playing"]]] },
  { id: "fragen", name: "Fragen stellen", symbol: "❓", erklaerung: [
      "Mit to be: das Verb nach vorn: You are nine. → Are you nine?", "Sonst mit do/does: Do you like cats? Does she like cats?",
      "Fragewörter: what (was), where (wo), who (wer), when (wann), how (wie)"], aufgaben: [
      ["___ you like pizza?", "Do", ["Does", "Are", "Is"]], ["___ she play the piano?", "Does", ["Do", "Is", "Are"]],
      ["___ it a dog?", "Is", ["Do", "Does", "Are"]], ["___ you happy?", "Are", ["Do", "Is", "Does"]],
      ["___ is your name?", "What", ["Where", "Who", "When"]], ["___ is the cat? – Under the bed.", "Where", ["What", "Who", "How"]],
      ["___ old are you?", "How", ["What", "Who", "Where"]], ["___ is your teacher? – Mrs Smith.", "Who", ["What", "Where", "When"]],
      ["___ they live in London?", "Do", ["Does", "Are", "Is"]], ["___ is your birthday? – In May.", "When", ["Where", "Who", "What"]]] },
  { id: "praepositionen", name: "in · on · under", symbol: "📦", erklaerung: [
      "in = in · on = auf · under = unter", "next to = neben · behind = hinter · in front of = vor",
      "Beispiel: The ball is under the table."], aufgaben: [
      ["Der Ball ist UNTER dem Tisch: The ball is ___ the table.", "under", ["on", "in", "behind"]],
      ["Die Katze ist AUF dem Sofa: The cat is ___ the sofa.", "on", ["in", "under", "next to"]],
      ["Der Stift ist IN der Box: The pen is ___ the box.", "in", ["on", "under", "behind"]],
      ["Der Hund ist HINTER dem Haus: The dog is ___ the house.", "behind", ["in front of", "on", "in"]],
      ["Das Auto ist VOR der Schule: The car is ___ the school.", "in front of", ["behind", "under", "in"]],
      ["Die Lampe ist NEBEN dem Bett: The lamp is ___ the bed.", "next to", ["under", "in", "on"]],
      ["Der Fisch ist IM Wasser: The fish is ___ the water.", "in", ["on", "under", "next to"]],
      ["Das Buch liegt AUF dem Tisch: The book is ___ the table.", "on", ["in", "under", "behind"]]] },
  { id: "uhrzeit", name: "Uhrzeit", symbol: "🕒", erklaerung: [
      "Volle Stunde: It's three o'clock. (3:00)", "half past = halb nach: half past three = 3:30 (halb vier!)",
      "quarter past = Viertel nach (3:15) · quarter to = Viertel vor (3:45 = quarter to four)"], aufgaben: [
      ["🕒 3:00", "It's three o'clock.", ["It's half past three.", "It's quarter to three.", "It's three past."]],
      ["🕡 6:30", "It's half past six.", ["It's half past seven.", "It's six o'clock.", "It's quarter past six."]],
      ["🕗 8:15", "It's quarter past eight.", ["It's quarter to eight.", "It's half past eight.", "It's eight o'clock."]],
      ["🕚 10:45", "It's quarter to eleven.", ["It's quarter to ten.", "It's quarter past ten.", "It's half past ten."]],
      ["🕛 12:00", "It's twelve o'clock.", ["It's half past twelve.", "It's two o'clock.", "It's quarter to twelve."]],
      ["🕝 2:30", "It's half past two.", ["It's half past three.", "It's two o'clock.", "It's quarter past two."]],
      ["🕓 4:15", "It's quarter past four.", ["It's quarter to four.", "It's four o'clock.", "It's half past four."]],
      ["🕘 8:45", "It's quarter to nine.", ["It's quarter to eight.", "It's quarter past nine.", "It's half past eight."]]] },
  { id: "saetze", name: "Sätze bauen", symbol: "🧱", erklaerung: [
      "Englische Sätze: Wer? – tut – was? (Subjekt – Verb – Objekt)", "I like apples. · She has got a dog. · We play football.",
      "Ort und Zeit kommen ans Ende: I play football in the garden every day."], aufgaben: [
      ["„Ich mag Äpfel.“", "I like apples.", ["Apples like I.", "I apples like.", "Like I apples."]],
      ["„Sie hat einen Hund.“", "She has got a dog.", ["She have got a dog.", "She got has a dog.", "A dog she has got."]],
      ["„Wir spielen Fußball.“", "We play football.", ["We football play.", "Play we football.", "We plays football."]],
      ["„Wo ist die Katze?“", "Where is the cat?", ["Where the cat is?", "Is where the cat?", "The cat where is?"]],
      ["„Ich bin neun Jahre alt.“", "I am nine years old.", ["I have nine years.", "I nine years old am.", "Am I nine years old."]],
      ["„Er geht zur Schule.“", "He goes to school.", ["He go to school.", "He to school goes.", "Goes he to school."]],
      ["„Magst du Pizza?“", "Do you like pizza?", ["You like pizza do?", "Like you pizza?", "Does you like pizza?"]],
      ["„Mein Lieblingstier ist der Hund.“", "My favourite animal is the dog.", ["My animal favourite is the dog.", "The dog is animal my favourite.", "My favourite is animal the dog."]],
      ["„Ich spiele jeden Tag im Garten.“", "I play in the garden every day.", ["I play every day in the garden.", "Every day I in the garden play.", "I in the garden play every day."]]] },
];

/** Grammatik-Runde: Aufgaben gemischt, jede einmal */
export function grammatikRunde(g) {
  let stapel = [];
  return () => {
    if (!stapel.length) stapel = mische(g.aufgaben);
    const [frage, richtig, falsch] = stapel.pop();
    return { frage, richtig, antworten: mische([richtig, ...falsch]) };
  };
}

/** eigene Wörter der Eltern ({en, de}) als Thema; mit Lernkartei-Wörtern genauso */
export function eigeneRunde(liste) {
  const woerter = liste.map((w) => ["", w.en, w.de]);
  return themaRunde({ woerter }, 2);
}
