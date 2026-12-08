/* FernsehFranzi 8.0.22 - Grundschule Klasse 1 bis 4 (eigene Aufgaben, angelehnt an die Lehrpläne der Grundschule).
 *
 * Je Klasse vier Fächer (Mathe, Deutsch, Englisch, Sachkunde) mit mehreren Themen. Jedes Thema liefert mit naechste()
 * eine Aufgabe {frage, richtig, antworten, bild?} - Mathe wird jedes Mal neu erzeugt, die anderen Fächer mischen ihre
 * Listen. Gespielt wird im gemeinsamen Ablauf der Lernspiele (vier Antworten, ← → wählen, OK).
 */

const zufall = (n) => Math.floor(Math.random() * n);
const zwischen = (a, b) => a + zufall(b - a + 1);
const mische = (l) => { const k = l.slice(); for (let i = k.length - 1; i > 0; i--) { const j = zufall(i + 1); [k[i], k[j]] = [k[j], k[i]]; } return k; };
function vier(richtig, falsche) {
  const f = mische([...new Set(falsche.map(String).filter((x) => x !== String(richtig)))]).slice(0, 3);
  return mische([richtig, ...f]);
}
const zahlNahe = (r, schritt = 1, min = 0) => [r + schritt, r - schritt, r + 2 * schritt, r - 2 * schritt, r + 10 * schritt, r - 10 * schritt].filter((x) => x >= min);
/** aus einer Liste [frage, richtig, [falsch…]] ein Thema, das jede Frage einmal bringt */
function liste(eintraege) {
  let stapel = [];
  return () => {
    if (!stapel.length) stapel = mische(eintraege);
    const [frage, richtig, falsch, bild] = stapel.pop();
    return { frage, richtig, antworten: vier(richtig, falsch), bild };
  };
}
const fmt = (n) => n.toLocaleString("de-DE");

/* ------------------------------------------------------------------ Mathe */
const plusMinus = (bis, mitUebergang = true) => () => {
  let a, b, r, z;
  if (Math.random() < 0.5) { a = zufall(bis + 1); b = zufall(bis - a + 1); r = a + b; z = "+"; if (!mitUebergang && (a % 10) + (b % 10) >= 10) return plusMinus(bis, false)(); }
  else { a = zufall(bis + 1); b = zufall(a + 1); r = a - b; z = "−"; }
  return { frage: `${fmt(a)} ${z} ${fmt(b)} = ?`, richtig: fmt(r), antworten: vier(fmt(r), zahlNahe(r, bis > 200 ? 10 : 1).map(fmt)) };
};
const einmaleins = (reihen) => () => {
  const a = reihen[zufall(reihen.length)], b = zwischen(1, 10), r = a * b;
  return { frage: `${b} · ${a} = ?`, richtig: r, antworten: vier(r, [r + a, r - a, r + 1, r - 1, (b + 1) * (a + 1)].filter((x) => x > 0)) };
};
const MATHE = {
  1: [
    { name: "🔢 Zählen bis 20", naechste: () => { const n = zwischen(3, 20), t = ["🍎", "⭐", "🐟", "🎈", "🌸"][zufall(5)];
      return { frage: `Wie viele ${t} sind es?`, richtig: n, antworten: vier(n, zahlNahe(n, 1, 1)), bildText: t.repeat(n) }; } },
    { name: "➕ Plus bis 10", naechste: () => { const a = zufall(11), b = zufall(11 - a); return { frage: `${a} + ${b} = ?`, richtig: a + b, antworten: vier(a + b, zahlNahe(a + b)) }; } },
    { name: "➖ Minus bis 10", naechste: () => { const a = zufall(11), b = zufall(a + 1); return { frage: `${a} − ${b} = ?`, richtig: a - b, antworten: vier(a - b, zahlNahe(a - b)) }; } },
    { name: "➕➖ Rechnen bis 20", naechste: plusMinus(20) },
    { name: "👫 Nachbarzahlen", naechste: () => { const n = zwischen(1, 19), vor = Math.random() < 0.5;
      return { frage: `Welche Zahl kommt ${vor ? "vor" : "nach"} der ${n}?`, richtig: vor ? n - 1 : n + 1, antworten: vier(vor ? n - 1 : n + 1, [n, n + 2, n - 2, n + 1, n - 1]) }; } },
    { name: "⚖️ Größer, kleiner, gleich", naechste: () => { const a = zufall(21), b = Math.random() < 0.2 ? a : zufall(21), r = a > b ? ">" : a < b ? "<" : "=";
      return { frage: `${a}  ?  ${b}`, richtig: r, antworten: [">", "<", "="] }; } },
    { name: "✌️ Verdoppeln und Halbieren", naechste: () => { const n = zwischen(1, 10);
      return Math.random() < 0.5 ? { frage: `Das Doppelte von ${n}?`, richtig: 2 * n, antworten: vier(2 * n, zahlNahe(2 * n)) }
        : { frage: `Die Hälfte von ${2 * n}?`, richtig: n, antworten: vier(n, zahlNahe(n, 1, 1)) }; } },
  ],
  2: [
    { name: "➕➖ Rechnen bis 100", naechste: plusMinus(100) },
    { name: "✖️ Einmaleins 2, 5, 10", naechste: einmaleins([2, 5, 10]) },
    { name: "✖️ Einmaleins (alle)", naechste: einmaleins([2, 3, 4, 5, 6, 7, 8, 9, 10]) },
    { name: "➗ Geteilt", naechste: () => { const b = zwischen(2, 10), r = zwischen(1, 10); return { frage: `${b * r} : ${b} = ?`, richtig: r, antworten: vier(r, zahlNahe(r, 1, 1)) }; } },
    { name: "🔟 Zehner und Einer", naechste: () => { const z = zwischen(1, 9), e = zufall(10);
      return { frage: `${z} Zehner und ${e} Einer sind …`, richtig: z * 10 + e, antworten: vier(z * 10 + e, [e * 10 + z, z + e, z * 10, z * 10 + e + 10]) }; } },
    { name: "💯 Ergänzen bis 100", naechste: () => { const a = zwischen(1, 9) * 10 + zufall(10); return { frage: `${a} + ? = 100`, richtig: 100 - a, antworten: vier(100 - a, zahlNahe(100 - a)) }; } },
    { name: "💶 Geld", naechste: () => { const e = zwischen(1, 9), c = zwischen(1, 9) * 10;
      return { frage: `${e} € und ${c} ct – wie viel Cent sind das?`, richtig: `${e * 100 + c} ct`, antworten: vier(`${e * 100 + c} ct`, [`${e * 10 + c} ct`, `${e + c} ct`, `${e * 100 + c + 10} ct`, `${(e + 1) * 100 + c} ct`]) }; } },
  ],
  3: [
    { name: "➕➖ Rechnen bis 1000", naechste: plusMinus(1000) },
    { name: "✖️ Einmaleins schnell", naechste: einmaleins([3, 4, 6, 7, 8, 9]) },
    { name: "✖️ Mal Zehner", naechste: () => { const a = zwischen(2, 9), b = zwischen(2, 9) * 10; return { frage: `${a} · ${b} = ?`, richtig: a * b, antworten: vier(a * b, zahlNahe(a * b, 10)) }; } },
    { name: "➗ Geteilt mit Rest", naechste: () => { const b = zwischen(3, 9), q = zwischen(2, 9), rest = zwischen(1, b - 1), a = b * q + rest;
      return { frage: `${a} : ${b} = ?`, richtig: `${q} Rest ${rest}`, antworten: vier(`${q} Rest ${rest}`, [`${q} Rest ${rest + 1}`, `${q + 1} Rest ${rest}`, `${q - 1} Rest ${rest}`, `${q} Rest ${Math.max(0, rest - 1)}`]) }; } },
    { name: "🏛️ Hunderter, Zehner, Einer", naechste: () => { const h = zwischen(1, 9), z = zufall(10), e = zufall(10);
      return { frage: `${h} H  ${z} Z  ${e} E = ?`, richtig: h * 100 + z * 10 + e, antworten: vier(h * 100 + z * 10 + e, [h * 100 + e * 10 + z, z * 100 + h * 10 + e, h * 10 + z + e, h * 100 + z * 10 + e + 100]) }; } },
    { name: "📏 Größen umrechnen", naechste: liste([
      ["1 m = ? cm", "100 cm", ["10 cm", "1000 cm", "50 cm"]], ["1 km = ? m", "1000 m", ["100 m", "10 m", "10000 m"]],
      ["1 kg = ? g", "1000 g", ["100 g", "10 g", "500 g"]], ["1 Stunde = ? Minuten", "60", ["100", "30", "24"]],
      ["1 Minute = ? Sekunden", "60", ["100", "10", "30"]], ["1 Tag = ? Stunden", "24", ["12", "60", "48"]],
      ["2 m 50 cm = ? cm", "250 cm", ["205 cm", "2050 cm", "25 cm"]], ["1 cm = ? mm", "10 mm", ["100 mm", "1 mm", "5 mm"]],
      ["1 Liter = ? ml", "1000 ml", ["100 ml", "10 ml", "500 ml"]], ["Eine halbe Stunde = ? Minuten", "30", ["50", "15", "45"]]]) },
    { name: "🔁 Zahlenfolgen", naechste: () => { const s = zwischen(2, 25), a = zwischen(1, 50), f = [a, a + s, a + 2 * s, a + 3 * s];
      return { frage: `${f.join(", ")}, … ?`, richtig: a + 4 * s, antworten: vier(a + 4 * s, [a + 5 * s, a + 4 * s + 1, a + 3 * s + 1, a + 4 * s - s / 2 | 0]) }; } },
  ],
  4: [
    { name: "➕➖ Große Zahlen", naechste: () => { const a = zwischen(1000, 90000), b = zwischen(100, 9000), plus = Math.random() < 0.5, r = plus ? a + b : a - b;
      return { frage: `${fmt(a)} ${plus ? "+" : "−"} ${fmt(b)} = ?`, richtig: fmt(r), antworten: vier(fmt(r), [r + 100, r - 100, r + 1000, r - 10, r + 10].map(fmt)) }; } },
    { name: "✖️ Malnehmen", naechste: () => { const a = zwischen(11, 99), b = zwischen(2, 9); return { frage: `${a} · ${b} = ?`, richtig: a * b, antworten: vier(a * b, zahlNahe(a * b, b).concat([a * b + 10])) }; } },
    { name: "➗ Teilen", naechste: () => { const b = zwischen(2, 9), r = zwischen(11, 120); return { frage: `${fmt(b * r)} : ${b} = ?`, richtig: r, antworten: vier(r, zahlNahe(r, 1, 1).concat([r + 10])) }; } },
    { name: "🎯 Runden", naechste: () => { const n = zwischen(1000, 99999), auf = [10, 100, 1000][zufall(3)], r = Math.round(n / auf) * auf;
      return { frage: `${fmt(n)} gerundet auf ${fmt(auf)}er?`, richtig: fmt(r), antworten: vier(fmt(r), [r + auf, r - auf, Math.floor(n / auf) * auf === r ? r + auf : Math.floor(n / auf) * auf, n].map(fmt)) }; } },
    { name: "🍕 Brüche", naechste: () => { const teile = [[2, "die Hälfte"], [4, "ein Viertel"], [3, "ein Drittel"], [10, "ein Zehntel"]][zufall(4)], n = teile[0] * zwischen(2, 10), r = n / teile[0];
      return { frage: `Was ist ${teile[1]} von ${n}?`, richtig: r, antworten: vier(r, [n / 2, n / 4, n / 3, n / 5, n - r, r + 1, r - 1, r * 2].filter((x) => Number.isInteger(x) && x > 0)) }; } },
    { name: "▭ Fläche und Umfang", naechste: () => { const a = zwischen(2, 12), b = zwischen(2, 12), flaeche = Math.random() < 0.5;
      return flaeche ? { frage: `Rechteck ${a} cm × ${b} cm – Fläche?`, richtig: `${a * b} cm²`, antworten: vier(`${a * b} cm²`, [`${2 * (a + b)} cm²`, `${a + b} cm²`, `${a * b + a} cm²`]) }
        : { frage: `Rechteck ${a} cm × ${b} cm – Umfang?`, richtig: `${2 * (a + b)} cm`, antworten: vier(`${2 * (a + b)} cm`, [`${a * b} cm`, `${a + b} cm`, `${2 * a + b} cm`]) }; } },
    { name: "⏱️ Zeitspannen", naechste: () => { const h = zwischen(7, 16), m = zwischen(0, 11) * 5, d = zwischen(2, 18) * 5, ende = h * 60 + m + d;
      const t = (x) => `${Math.floor(x / 60)}:${String(x % 60).padStart(2, "0")}`;
      return { frage: `Start ${t(h * 60 + m)} Uhr, ${d} Minuten später?`, richtig: t(ende) + " Uhr", antworten: vier(t(ende) + " Uhr", [t(ende + 5), t(ende - 5), t(ende + 60), t(ende - 10)].map((x) => x + " Uhr")) }; } },
  ],
};

/* ------------------------------------------------------------------ Deutsch */
const ANLAUT = [["🐶", "H", "Hund"], ["🍎", "A", "Apfel"], ["🐟", "F", "Fisch"], ["🌞", "S", "Sonne"], ["🐭", "M", "Maus"], ["🚗", "A", "Auto"],
  ["🏠", "H", "Haus"], ["🦁", "L", "Löwe"], ["🌳", "B", "Baum"], ["🐸", "F", "Frosch"], ["🍌", "B", "Banane"], ["⚽", "B", "Ball"],
  ["🐘", "E", "Elefant"], ["🦉", "E", "Eule"], ["🌙", "M", "Mond"], ["🐝", "B", "Biene"], ["🎈", "L", "Luftballon"], ["🍦", "E", "Eis"],
  ["🐢", "S", "Schildkröte"], ["🥕", "K", "Karotte"], ["🐱", "K", "Katze"], ["🌸", "B", "Blume"], ["⭐", "S", "Stern"], ["🍓", "E", "Erdbeere"]];
const BUCHSTABEN = "ABDEFGHIKLMNOPRSTUW".split("");
const DEUTSCH = {
  1: [
    { name: "🔤 Anlaut – womit fängt es an?", naechste: () => { const [b, r, w] = ANLAUT[zufall(ANLAUT.length)];
      return { frage: `Womit fängt das Wort an? (${w})`, richtig: r, antworten: vier(r, BUCHSTABEN), bildText: b }; } },
    { name: "👏 Silben klatschen", naechste: liste([
      ["Wie viele Silben hat „Ba-na-ne“?", "3", ["1", "2", "4"]], ["Wie viele Silben hat „Haus“?", "1", ["2", "3", "4"]],
      ["Wie viele Silben hat „Ta-sche“?", "2", ["1", "3", "4"]], ["Wie viele Silben hat „E-le-fant“?", "3", ["2", "4", "1"]],
      ["Wie viele Silben hat „Scho-ko-la-de“?", "4", ["3", "2", "5"]], ["Wie viele Silben hat „Ball“?", "1", ["2", "3", "4"]],
      ["Wie viele Silben hat „Blu-me“?", "2", ["1", "3", "4"]], ["Wie viele Silben hat „Kro-ko-dil“?", "3", ["2", "4", "1"]],
      ["Wie viele Silben hat „Fens-ter“?", "2", ["1", "3", "4"]], ["Wie viele Silben hat „Ra-ke-te“?", "3", ["2", "4", "1"]]]) },
    { name: "🎶 Reimwörter", naechste: liste([
      ["Was reimt sich auf „Maus“?", "Haus", ["Hund", "Baum", "Mond"]], ["Was reimt sich auf „Hose“?", "Rose", ["Hase", "Hand", "Tisch"]],
      ["Was reimt sich auf „Kind“?", "Wind", ["Kuh", "Kamm", "Kopf"]], ["Was reimt sich auf „Tanne“?", "Kanne", ["Tante", "Tasse", "Tür"]],
      ["Was reimt sich auf „Bein“?", "Stein", ["Bank", "Bus", "Buch"]], ["Was reimt sich auf „Fisch“?", "Tisch", ["Fuß", "Fass", "Frosch"]],
      ["Was reimt sich auf „Sonne“?", "Tonne", ["Sand", "Suppe", "Seil"]], ["Was reimt sich auf „Nase“?", "Vase", ["Nest", "Nuss", "Note"]]]) },
    { name: "🔡 Welcher Buchstabe fehlt?", naechste: liste([
      ["Hu_d", "n", ["m", "r", "l"]], ["M_us", "a", ["o", "e", "i"]], ["Bal_", "l", ["t", "n", "k"]], ["_aum", "B", ["D", "P", "R"]],
      ["Ap_el", "f", ["p", "t", "b"]], ["So_ne", "n", ["m", "l", "r"]], ["Ti_ch", "s", ["f", "r", "z"]], ["Aut_", "o", ["a", "u", "e"]],
      ["Fis_h", "c", ["s", "k", "z"]], ["Ma_a", "m", ["n", "p", "l"]]]) },
  ],
  2: [
    { name: "🏷️ Der, die oder das?", naechste: liste([
      ["___ Hund", "der", ["die", "das"]], ["___ Katze", "die", ["der", "das"]], ["___ Haus", "das", ["der", "die"]], ["___ Sonne", "die", ["der", "das"]],
      ["___ Mond", "der", ["die", "das"]], ["___ Buch", "das", ["der", "die"]], ["___ Blume", "die", ["der", "das"]], ["___ Tisch", "der", ["die", "das"]],
      ["___ Auto", "das", ["der", "die"]], ["___ Schule", "die", ["der", "das"]], ["___ Apfel", "der", ["die", "das"]], ["___ Fenster", "das", ["der", "die"]]]) },
    { name: "🧩 Nomen, Verb oder Adjektiv?", naechste: liste([
      ["„laufen“ ist ein …", "Verb", ["Nomen", "Adjektiv"]], ["„Baum“ ist ein …", "Nomen", ["Verb", "Adjektiv"]], ["„schnell“ ist ein …", "Adjektiv", ["Nomen", "Verb"]],
      ["„lesen“ ist ein …", "Verb", ["Nomen", "Adjektiv"]], ["„Freund“ ist ein …", "Nomen", ["Verb", "Adjektiv"]], ["„bunt“ ist ein …", "Adjektiv", ["Nomen", "Verb"]],
      ["„singen“ ist ein …", "Verb", ["Nomen", "Adjektiv"]], ["„Tasche“ ist ein …", "Nomen", ["Verb", "Adjektiv"]], ["„müde“ ist ein …", "Adjektiv", ["Nomen", "Verb"]]]) },
    { name: "👥 Einzahl und Mehrzahl", naechste: liste([
      ["Mehrzahl von „Baum“?", "Bäume", ["Baume", "Baums", "Bäumer"]], ["Mehrzahl von „Kind“?", "Kinder", ["Kinde", "Kinds", "Kindern"]],
      ["Mehrzahl von „Maus“?", "Mäuse", ["Mause", "Mäuser", "Mausen"]], ["Mehrzahl von „Buch“?", "Bücher", ["Buche", "Buchs", "Büche"]],
      ["Mehrzahl von „Auto“?", "Autos", ["Autoe", "Auten", "Autor"]], ["Mehrzahl von „Blume“?", "Blumen", ["Blumes", "Blümer", "Blume"]],
      ["Mehrzahl von „Apfel“?", "Äpfel", ["Apfels", "Äpfeln", "Apfeln"]], ["Mehrzahl von „Hand“?", "Hände", ["Hands", "Handen", "Händer"]]]) },
    { name: "🔀 Gegenteile", naechste: liste([
      ["Gegenteil von „groß“?", "klein", ["lang", "dick", "hoch"]], ["Gegenteil von „heiß“?", "kalt", ["warm", "nass", "hell"]],
      ["Gegenteil von „laut“?", "leise", ["still", "schnell", "langsam"]], ["Gegenteil von „hell“?", "dunkel", ["schwarz", "weiß", "grau"]],
      ["Gegenteil von „alt“?", "jung", ["neu", "klein", "groß"]], ["Gegenteil von „schnell“?", "langsam", ["leise", "schwer", "müde"]],
      ["Gegenteil von „voll“?", "leer", ["halb", "viel", "satt"]], ["Gegenteil von „oben“?", "unten", ["vorne", "hinten", "neben"]]]) },
    { name: "🔠 ABC – was kommt zuerst?", naechste: () => { const w = mische(["Apfel", "Birne", "Clown", "Dose", "Esel", "Fuchs", "Gabel", "Hase", "Igel", "Jacke", "Katze", "Löwe", "Maus", "Nase", "Ofen", "Pilz"]).slice(0, 4);
      const r = w.slice().sort((a, b) => a.localeCompare(b, "de"))[0]; return { frage: "Welches Wort steht im ABC ganz vorne?", richtig: r, antworten: w }; } },
  ],
  3: [
    { name: "⏳ Zeitformen", naechste: liste([
      ["Vergangenheit von „ich laufe“?", "ich lief", ["ich laufte", "ich bin laufen", "ich läufte"]], ["Vergangenheit von „ich gehe“?", "ich ging", ["ich gehte", "ich gang", "ich geh"]],
      ["Vergangenheit von „ich spiele“?", "ich spielte", ["ich spiel", "ich spielen", "ich spielete"]], ["Vergangenheit von „wir singen“?", "wir sangen", ["wir singten", "wir sungen", "wir sang"]],
      ["Vergangenheit von „du schreibst“?", "du schriebst", ["du schreibtest", "du schreibst", "du schrubst"]], ["Vergangenheit von „er isst“?", "er aß", ["er isste", "er esste", "er ass"]],
      ["Gegenwart von „sie sprang“?", "sie springt", ["sie sprangt", "sie sprung", "sie springen"]], ["Gegenwart von „ich fand“?", "ich finde", ["ich fande", "ich fand", "ich funde"]]]) },
    { name: "✍️ ie oder i?", naechste: liste([
      ["L_ed", "ie", ["i"]], ["K_nd", "i", ["ie"]], ["T_er", "ie", ["i"]], ["F_sch", "i", ["ie"]], ["B_ne", "ie", ["i"]], ["W_nd", "i", ["ie"]],
      ["Sp_gel", "ie", ["i"]], ["T_sch", "i", ["ie"]], ["Z_ege", "ie", ["i"]], ["M_lch", "i", ["ie"]]]) },
    { name: "🐍 ss oder ß?", naechste: liste([
      ["Fu_ (am Bein)", "ß", ["ss"]], ["Wa_er", "ss", ["ß"]], ["Stra_e", "ß", ["ss"]], ["Ta_e", "ss", ["ß"]], ["gro_", "ß", ["ss"]], ["Schlo_", "ss", ["ß"]],
      ["hei_ (warm)", "ß", ["ss"]], ["Ku_ (Busserl)", "ss", ["ß"]], ["Flu_", "ss", ["ß"]], ["Spa_", "ß", ["ss"]]]) },
    { name: "❗ Welches Satzzeichen?", naechste: liste([
      ["Wie spät ist es_", "?", [".", "!"]], ["Ich gehe in die Schule_", ".", ["?", "!"]], ["Pass auf_", "!", [".", "?"]], ["Hast du Hunger_", "?", [".", "!"]],
      ["Heute scheint die Sonne_", ".", ["?", "!"]], ["Komm sofort her_", "!", [".", "?"]], ["Wo wohnst du_", "?", [".", "!"]]]) },
    { name: "🌳 Wortfamilien", naechste: liste([
      ["Was gehört zur Familie „fahren“?", "Fahrrad", ["Farbe", "Faden", "Fall"]], ["Was gehört zur Familie „spielen“?", "Spielplatz", ["Spiegel", "Spinne", "Spitze"]],
      ["Was gehört zur Familie „lesen“?", "Lesebuch", ["Leiter", "Lampe", "Löffel"]], ["Was gehört zur Familie „Hand“?", "handeln", ["Hund", "Hut", "Honig"]],
      ["Was gehört zur Familie „schreiben“?", "Schreibtisch", ["Schrank", "Schraube", "Schrei"]]]) },
  ],
  4: [
    { name: "🔍 Subjekt finden", naechste: liste([
      ["Wer? „Der Hund bellt laut.“", "Der Hund", ["bellt", "laut", "Hund bellt"]], ["Wer? „Am Morgen frühstückt Lena.“", "Lena", ["Am Morgen", "frühstückt", "Morgen"]],
      ["Wer? „Die Kinder spielen im Garten.“", "Die Kinder", ["spielen", "im Garten", "Garten"]], ["Wer? „Morgen fährt Papa nach Berlin.“", "Papa", ["Morgen", "fährt", "nach Berlin"]],
      ["Wer? „Im Wald wohnt ein Fuchs.“", "ein Fuchs", ["Im Wald", "wohnt", "Wald"]]]) },
    { name: "🧷 das oder dass?", naechste: liste([
      ["Ich weiß, ___ du kommst.", "dass", ["das"]], ["___ Buch ist spannend.", "Das", ["Dass"]], ["Ich hoffe, ___ es schneit.", "dass", ["das"]],
      ["Das Auto, ___ dort steht, ist rot.", "das", ["dass"]], ["Er sagt, ___ er müde ist.", "dass", ["das"]], ["___ Kind lacht.", "Das", ["Dass"]]]) },
    { name: "🕰️ Perfekt", naechste: liste([
      ["Perfekt von „ich laufe“?", "ich bin gelaufen", ["ich habe gelaufen", "ich bin gelauft", "ich lief"]], ["Perfekt von „wir essen“?", "wir haben gegessen", ["wir sind gegessen", "wir haben geesst", "wir aßen"]],
      ["Perfekt von „du schwimmst“?", "du bist geschwommen", ["du hast geschwimmt", "du bist geschwimmt", "du schwammst"]], ["Perfekt von „sie schreibt“?", "sie hat geschrieben", ["sie ist geschrieben", "sie hat geschreibt", "sie schrieb"]]]) },
    { name: "🔗 Zusammengesetzte Nomen", naechste: liste([
      ["Haus + Tür = ?", "die Haustür", ["der Haustür", "das Haustür", "die Türhaus"]], ["Sonne + Schirm = ?", "der Sonnenschirm", ["die Sonnenschirm", "das Sonnenschirm", "der Schirmsonne"]],
      ["Apfel + Baum = ?", "der Apfelbaum", ["die Apfelbaum", "das Apfelbaum", "der Baumapfel"]], ["Schule + Tasche = ?", "die Schultasche", ["der Schultasche", "das Schultasche", "die Schuletasche"]]]) },
  ],
};

/* ------------------------------------------------------------------ Englisch */
const EN_WOERTER = [["🐶", "dog"], ["🐱", "cat"], ["🐭", "mouse"], ["🐴", "horse"], ["🐮", "cow"], ["🐷", "pig"], ["🐟", "fish"], ["🐦", "bird"],
  ["🍎", "apple"], ["🍌", "banana"], ["🍞", "bread"], ["🥛", "milk"], ["🏠", "house"], ["🚗", "car"], ["⚽", "ball"], ["📖", "book"],
  ["🌞", "sun"], ["🌙", "moon"], ["🌳", "tree"], ["🌸", "flower"], ["👟", "shoe"], ["🔑", "key"], ["🛏️", "bed"], ["🎂", "cake"]];
const EN_FARBEN = [["rot", "red"], ["blau", "blue"], ["gelb", "yellow"], ["grün", "green"], ["schwarz", "black"], ["weiß", "white"], ["orange", "orange"], ["lila", "purple"], ["braun", "brown"], ["rosa", "pink"]];
const EN_ZAHLEN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const EN_TAGE = [["Montag", "Monday"], ["Dienstag", "Tuesday"], ["Mittwoch", "Wednesday"], ["Donnerstag", "Thursday"], ["Freitag", "Friday"], ["Samstag", "Saturday"], ["Sonntag", "Sunday"]];
const EN_FAMILIE = [["Mutter", "mother"], ["Vater", "father"], ["Schwester", "sister"], ["Bruder", "brother"], ["Oma", "grandma"], ["Opa", "grandpa"], ["Baby", "baby"], ["Freund", "friend"]];
const EN_MONATE = [["Januar", "January"], ["Februar", "February"], ["März", "March"], ["April", "April"], ["Mai", "May"], ["Juni", "June"], ["Juli", "July"], ["August", "August"], ["September", "September"], ["Oktober", "October"], ["November", "November"], ["Dezember", "December"]];
const paarThema = (paare, frageText) => () => { const [de, en] = paare[zufall(paare.length)]; return { frage: frageText(de), richtig: en, antworten: vier(en, paare.map((p) => p[1])) }; };
const ENGLISCH = {
  1: [{ name: "🐶 Tiere und Dinge", naechste: () => { const [b, w] = EN_WOERTER[zufall(EN_WOERTER.length)]; return { frage: "What is it?", richtig: w, antworten: vier(w, EN_WOERTER.map((x) => x[1])), bildText: b }; } },
      { name: "🎨 Farben", naechste: paarThema(EN_FARBEN, (de) => `„${de}“ auf Englisch?`) }],
  2: [{ name: "🔢 Zahlen bis 12", naechste: () => { const n = zufall(13); return { frage: `Die Zahl ${n} auf Englisch?`, richtig: EN_ZAHLEN[n], antworten: vier(EN_ZAHLEN[n], EN_ZAHLEN) }; } },
      { name: "🐶 Tiere und Dinge", naechste: () => { const [b, w] = EN_WOERTER[zufall(EN_WOERTER.length)]; return { frage: "What is it?", richtig: w, antworten: vier(w, EN_WOERTER.map((x) => x[1])), bildText: b }; } },
      { name: "🎨 Farben", naechste: paarThema(EN_FARBEN, (de) => `„${de}“ auf Englisch?`) }],
  3: [{ name: "📅 Wochentage", naechste: paarThema(EN_TAGE, (de) => `„${de}“ auf Englisch?`) },
      { name: "👨‍👩‍👧 Familie", naechste: paarThema(EN_FAMILIE, (de) => `„${de}“ auf Englisch?`) },
      { name: "🔢 Zahlen bis 12", naechste: () => { const n = zufall(13); return { frage: `Die Zahl ${n} auf Englisch?`, richtig: EN_ZAHLEN[n], antworten: vier(EN_ZAHLEN[n], EN_ZAHLEN) }; } }],
  4: [{ name: "🗓️ Monate", naechste: paarThema(EN_MONATE, (de) => `„${de}“ auf Englisch?`) },
      { name: "💬 Kleine Sätze", naechste: liste([
        ["„Ich bin neun Jahre alt.“", "I am nine years old.", ["I have nine years.", "I is nine years old.", "Me am nine years."]],
        ["„Wie heißt du?“", "What is your name?", ["How is your name?", "Who is your name?", "What your name?"]],
        ["„Er hat einen Hund.“", "He has got a dog.", ["He have got a dog.", "He is a dog.", "He has a dogs."]],
        ["„Ich mag Äpfel.“", "I like apples.", ["I likes apples.", "I am like apples.", "Me like apples."]],
        ["„Wo ist die Katze?“", "Where is the cat?", ["Who is the cat?", "What is the cat?", "Where are the cat?"]],
        ["„Wir spielen Fußball.“", "We play football.", ["We plays football.", "We are play football.", "Us play football."]]]) },
      { name: "📅 Wochentage", naechste: paarThema(EN_TAGE, (de) => `„${de}“ auf Englisch?`) }],
};

/* ------------------------------------------------------------------ Sachkunde */
const SACHKUNDE = {
  1: [
    { name: "🍂 Jahreszeiten", naechste: liste([
      ["Wann fallen die Blätter von den Bäumen?", "im Herbst", ["im Frühling", "im Sommer", "im Winter"]], ["Wann schneit es meistens?", "im Winter", ["im Sommer", "im Herbst", "im Frühling"]],
      ["Wann blühen die ersten Blumen?", "im Frühling", ["im Winter", "im Herbst", "im Sommer"]], ["Wann ist es am wärmsten?", "im Sommer", ["im Winter", "im Frühling", "im Herbst"]],
      ["Wie viele Jahreszeiten gibt es?", "4", ["2", "3", "12"]]]) },
    { name: "🚦 Verkehr", naechste: liste([
      ["Bei welcher Ampelfarbe darfst du gehen?", "Grün", ["Rot", "Gelb", "Blau"]], ["Wo überquerst du die Straße am sichersten?", "am Zebrastreifen", ["zwischen Autos", "in der Kurve", "hinter dem Bus"]],
      ["Was trägst du beim Radfahren auf dem Kopf?", "einen Helm", ["eine Mütze", "eine Krone", "nichts"]], ["Was bedeutet Rot an der Ampel?", "Stehen bleiben", ["Laufen", "Rennen", "Hüpfen"]]]) },
    { name: "🦷 Mein Körper", naechste: liste([
      ["Womit hörst du?", "mit den Ohren", ["mit der Nase", "mit den Augen", "mit dem Mund"]], ["Womit riechst du?", "mit der Nase", ["mit den Ohren", "mit den Händen", "mit den Füßen"]],
      ["Wie oft am Tag putzt du die Zähne?", "2-mal", ["nie", "1-mal in der Woche", "10-mal"]], ["Wie viele Finger hast du an einer Hand?", "5", ["4", "6", "10"]]]) },
  ],
  2: [
    { name: "🐾 Tiere", naechste: liste([
      ["Welches Tier legt Eier?", "das Huhn", ["die Kuh", "der Hund", "das Pferd"]], ["Wie heißt ein Hundebaby?", "Welpe", ["Kalb", "Fohlen", "Ferkel"]],
      ["Wie heißt ein Pferdebaby?", "Fohlen", ["Welpe", "Lamm", "Küken"]], ["Was frisst eine Kuh?", "Gras", ["Fleisch", "Fisch", "Steine"]],
      ["Welches Tier kann fliegen?", "die Fledermaus", ["der Igel", "der Hase", "die Katze"]], ["Wo lebt ein Fisch?", "im Wasser", ["im Baum", "in der Wüste", "im Nest"]]]) },
    { name: "🌱 Pflanzen", naechste: liste([
      ["Was braucht eine Pflanze zum Wachsen?", "Wasser und Licht", ["Saft und Musik", "Dunkelheit", "Sand und Salz"]], ["Woraus wächst eine Pflanze?", "aus einem Samen", ["aus einem Stein", "aus einem Ei", "aus Wasser"]],
      ["Welcher Teil der Pflanze ist in der Erde?", "die Wurzel", ["die Blüte", "das Blatt", "der Stängel"]], ["Woran wachsen Äpfel?", "am Baum", ["am Strauch im Wasser", "in der Erde", "am Gras"]]]) },
    { name: "💧 Wasser und Wetter", naechste: liste([
      ["Was wird aus Wasser, wenn es sehr kalt ist?", "Eis", ["Dampf", "Sand", "Luft"]], ["Was wird aus Wasser, wenn es kocht?", "Dampf", ["Eis", "Schnee", "Stein"]],
      ["Woraus fällt Regen?", "aus Wolken", ["aus der Sonne", "aus Bäumen", "aus dem Mond"]], ["Womit misst man die Temperatur?", "mit dem Thermometer", ["mit der Uhr", "mit dem Lineal", "mit der Waage"]]]) },
  ],
  3: [
    { name: "🇩🇪 Deutschland", naechste: liste([
      ["Hauptstadt von Deutschland?", "Berlin", ["München", "Hamburg", "Köln"]], ["Wie viele Bundesländer hat Deutschland?", "16", ["12", "10", "20"]],
      ["Welche Farben hat die deutsche Flagge?", "Schwarz, Rot, Gold", ["Rot, Weiß, Blau", "Grün, Weiß, Rot", "Blau, Gelb"]], ["Welcher Fluss fließt durch Köln?", "der Rhein", ["die Elbe", "die Donau", "die Spree"]],
      ["Welches Meer liegt im Norden Deutschlands?", "die Nordsee", ["das Mittelmeer", "der Atlantik", "das Schwarze Meer"]]]) },
    { name: "🧭 Himmelsrichtungen", naechste: liste([
      ["Wo geht die Sonne auf?", "im Osten", ["im Westen", "im Norden", "im Süden"]], ["Wo geht die Sonne unter?", "im Westen", ["im Osten", "im Norden", "im Süden"]],
      ["Wohin zeigt die Kompassnadel?", "nach Norden", ["nach Süden", "nach Osten", "nach Westen"]], ["Wie viele Haupt-Himmelsrichtungen gibt es?", "4", ["2", "3", "8"]]]) },
    { name: "🍎 Gesunde Ernährung", naechste: liste([
      ["Was ist am gesündesten?", "Gemüse", ["Gummibärchen", "Chips", "Cola"]], ["Was sollte man viel trinken?", "Wasser", ["Limo", "Kakao", "Saft mit Zucker"]],
      ["Worin steckt viel Vitamin C?", "in Orangen", ["in Schokolade", "in Butter", "in Brot"]], ["Was gibt Kraft für den Tag?", "ein gutes Frühstück", ["kein Frühstück", "nur Süßes", "nur Kaffee"]]]) },
  ],
  4: [
    { name: "🪐 Weltall", naechste: liste([
      ["Wie viele Planeten hat unser Sonnensystem?", "8", ["7", "9", "10"]], ["Welcher Planet ist der größte?", "Jupiter", ["Mars", "Erde", "Venus"]],
      ["Was umkreist die Erde?", "der Mond", ["die Sonne", "der Mars", "ein Stern"]], ["Wie lange braucht die Erde einmal um die Sonne?", "ein Jahr", ["einen Tag", "einen Monat", "eine Woche"]],
      ["Welcher Planet heißt „der rote Planet“?", "Mars", ["Venus", "Jupiter", "Saturn"]]]) },
    { name: "⚡ Strom und Magnete", naechste: liste([
      ["Was leitet Strom gut?", "Metall", ["Holz", "Plastik", "Gummi"]], ["Was zieht ein Magnet an?", "einen Eisennagel", ["ein Blatt Papier", "einen Holzlöffel", "einen Stein"]],
      ["Warum darf man nie an Steckdosen spielen?", "Strom ist gefährlich", ["Sie sind heiß", "Sie gehen kaputt", "Sie sind laut"]], ["Was braucht ein Stromkreis?", "eine Stromquelle", ["Wasser", "Sand", "Wind"]]]) },
    { name: "🌍 Umwelt", naechste: liste([
      ["Wohin gehört ein Joghurtbecher?", "in den Gelben Sack", ["in den Biomüll", "ins Altpapier", "in den Wald"]], ["Wohin gehört eine Bananenschale?", "in den Biomüll", ["in den Gelben Sack", "ins Altglas", "ins Altpapier"]],
      ["Was spart Energie?", "Licht ausschalten", ["Fenster offen lassen", "Fernseher laufen lassen", "lange duschen"]], ["Woraus wird neues Papier gemacht?", "aus Altpapier", ["aus Plastik", "aus Glas", "aus Metall"]]]) },
  ],
};

export const FAECHER = [["mathe", "🔢 Mathe", MATHE], ["deutsch", "📝 Deutsch", DEUTSCH], ["englisch", "🇬🇧 Englisch", ENGLISCH], ["sachkunde", "🔬 Sachkunde", SACHKUNDE]];
/** Themen eines Fachs für eine Klasse (1..4) */
export function themen(fach, klasse) {
  const f = FAECHER.find((x) => x[0] === fach);
  return f ? f[2][Math.max(1, Math.min(4, klasse))] || [] : [];
}
