/* FernsehFranzi 9.2 - Franzis Inselreise: Seekarte und Regeln (ohne Bild und Ton, auch in Node prüfbar).
 *
 * Zwölf Inseln in einem Meer von 6400 × 4200. Jede Insel hat eine Ware und jemanden, der etwas von einer anderen Insel braucht. Vier Inseln liegen in
 * schwierigem Wasser, dafür muss das Boot erst ausgebaut werden. Sechs Flaschenposten führen zu sechs Schätzen.
 * 9.3: Hinter dem Horizont liegt das Ferne Meer mit zwölf weiteren Inseln, jeden Tag treibt etwas fürs Museum an, und neue Inseln gibt es nur ein paar am Tag. */
import { rest, zaehle, tagNummer, tag } from "./tagesmass.js";
export const B = 6400, H = 4200, NAH = 330;
const NAHE = [
  { id: "hafen", name: "Heimathafen", in: "im Heimathafen", x: 3200, y: 2100, tier: "🐢", wer: "Kapitänin Schilda", ware: null },
  { id: "affe", name: "Kokosinsel", in: "auf der Kokosinsel", x: 4100, y: 1480, tier: "🐵", wer: "Äffchen Momo", ware: ["🍌", "Bananen"] },
  { id: "hase", name: "Hasenwiese", in: "auf der Hasenwiese", x: 2400, y: 1500, tier: "🐰", wer: "Hase Hoppel", ware: ["🥕", "Karotten"] },
  { id: "krabbe", name: "Muschelbucht", in: "in der Muschelbucht", x: 3950, y: 2850, tier: "🦀", wer: "Krabbe Klara", ware: ["🐚", "Muscheln"] },
  { id: "eule", name: "Leuchtturmfels", in: "auf dem Leuchtturmfels", x: 2250, y: 2800, tier: "🦉", wer: "Eule Ella", ware: ["🕯", "Kerzen"] },
  { id: "biene", name: "Blumeninsel", in: "auf der Blumeninsel", x: 3250, y: 820, tier: "🐝", wer: "Biene Summ", ware: ["🌻", "Sonnenblumen"] },
  { id: "fuchs", name: "Pilzwald", in: "im Pilzwald", x: 1050, y: 2100, tier: "🦊", wer: "Fuchs Ferdi", ware: ["🍄", "Pilze"] },
  { id: "frosch", name: "Musikinsel", in: "auf der Musikinsel", x: 5350, y: 2250, tier: "🐸", wer: "Frosch Quaki", ware: ["🎺", "Trompeten"] },
  { id: "drache", name: "Vulkaninsel", in: "auf der Vulkaninsel", x: 5650, y: 3560, tier: "🐲", wer: "Drache Funki", ware: ["🌶", "Chilis"], zone: "klippen" },
  { id: "gespenst", name: "Nebelinsel", in: "auf der Nebelinsel", x: 850, y: 3560, tier: "👻", wer: "Gespenst Huibuh", ware: ["🎃", "Kürbisse"], zone: "nebel" },
  { id: "pinguin", name: "Eisinsel", in: "auf der Eisinsel", x: 950, y: 640, tier: "🐧", wer: "Pinguin Pit", ware: ["🍦", "Eis"], zone: "eis" },
  { id: "einhorn", name: "Regenbogeninsel", in: "auf der Regenbogeninsel", x: 5600, y: 680, tier: "🦄", wer: "Einhorn Stella", ware: ["⭐", "Sterne"], zone: "sturm" },
];
const FERNE = [
  { id: "fernhafen", name: "Krakenhafen", in: "im Krakenhafen", x: 3150, y: 2250, tier: "🐙", wer: "Krake Kuno", ware: null },
  { id: "panda", name: "Bambusinsel", in: "auf der Bambusinsel", x: 2150, y: 1450, tier: "🐼", wer: "Panda Pao", ware: ["🌿", "Bambus"] },
  { id: "katze", name: "Fischmarkt", in: "auf dem Fischmarkt", x: 4250, y: 1650, tier: "🐱", wer: "Katze Mimi", ware: ["🐟", "Fische"] },
  { id: "schwein", name: "Seifeninsel", in: "auf der Seifeninsel", x: 2300, y: 3150, tier: "🐷", wer: "Schwein Wutz", ware: ["🫧", "Seifenblasen"] },
  { id: "baer", name: "Keksinsel", in: "auf der Keksinsel", x: 4200, y: 3150, tier: "🐻", wer: "Bär Bruno", ware: ["🍪", "Kekse"] },
  { id: "maus", name: "Tortenberg", in: "auf dem Tortenberg", x: 3300, y: 780, tier: "🐭", wer: "Maus Trudi", ware: ["🎂", "Torten"] },
  { id: "papagei", name: "Geschenkeinsel", in: "auf der Geschenkeinsel", x: 5450, y: 2500, tier: "🦜", wer: "Papagei Polly", ware: ["🎁", "Geschenke"] },
  { id: "loewe", name: "Ballonwiese", in: "auf der Ballonwiese", x: 950, y: 2300, tier: "🦁", wer: "Löwe Leo", ware: ["🎈", "Luftballons"] },
  { id: "fee", name: "Glitzerinsel", in: "auf der Glitzerinsel", x: 5550, y: 3580, tier: "🧚", wer: "Fee Flora", ware: ["✨", "Feenstaub"], zone: "nebel" },
  { id: "robbe", name: "Polarinsel", in: "auf der Polarinsel", x: 5500, y: 700, tier: "🦭", wer: "Robbe Rosi", ware: ["❄", "Schneeflocken"], zone: "eis", stufe: 3 },
  { id: "trex", name: "Dinoinsel", in: "auf der Dinoinsel", x: 850, y: 3560, tier: "🦖", wer: "Dino Rex", ware: ["🦕", "Dino-Figuren"], zone: "klippen", stufe: 3 },
  { id: "roboter", name: "Zahnradinsel", in: "auf der Zahnradinsel", x: 900, y: 700, tier: "🤖", wer: "Roboter Blip", ware: ["⚙", "Zahnräder"], zone: "sturm", stufe: 3 },
].map((i) => ({ ...i, datei: i.id === "fernhafen" ? i.id : "f-" + i.id }));
/** Die Inseln des Meeres, in dem das Boot gerade fährt (meerSetzen wechselt sie) */
export let INSELN = NAHE;
export const insel = (id) => NAHE.find((i) => i.id === id) || FERNE.find((i) => i.id === id);
export const istFern = (id) => FERNE.some((i) => i.id === id);
/* schwieriges Wasser: welcher Ausbau, welche Stufe (im Fernen Meer steht bei der Insel, wenn es mehr braucht) */
export const ZONEN = {
  klippen: { teil: "rumpf", stufe: 1, wort: "Hier sind viele Klippen. Dafür brauchst du einen stärkeren Rumpf (Stufe 1)." },
  nebel: { teil: "laterne", stufe: 1, wort: "Im Nebel siehst du nichts. Dafür brauchst du eine Laterne (Stufe 1)." },
  eis: { teil: "rumpf", stufe: 2, wort: "Das Eis ist zu dick. Dafür brauchst du den Eisrumpf (Rumpf, Stufe 2)." },
  sturm: { teil: "segel", stufe: 2, wort: "Der Wind bläst dich zurück. Dafür brauchst du starke Segel (Stufe 2)." },
};
export const ZONE_R = 760;
export const AUSBAU = {
  segel: { name: "Segel", symbol: "⛵", texte: ["Dein Boot wird schneller.", "So stark, dass du durch den Sturm kommst.", "Das schnellste Boot auf dem Meer."] },
  rumpf: { name: "Rumpf", symbol: "🛡️", texte: ["Ein Herz mehr, und du kommst durch die Klippen.", "Noch ein Herz, und du kommst durchs Eis.", "Noch ein Herz: das stärkste Boot weit und breit."] },
  laterne: { name: "Laterne", symbol: "💡", texte: ["Du kommst durch den Nebel.", "Münzen leuchten auf der Karte.", "Flaschenpost leuchtet auf der Karte."] },
  lager: { name: "Laderaum", symbol: "📦", texte: ["Drei Aufträge auf einmal.", "Vier Aufträge auf einmal.", "Fünf Aufträge auf einmal."] },
};
export const PREISE = [30, 80, 160];
export const SEGELFARBEN = [["#ffffff", "Weiß"], ["#ff8a80", "Rot"], ["#ffd95a", "Gelb"], ["#9be07a", "Grün"], ["#8ccbff", "Blau"], ["#d0a4ff", "Lila"], ["#ffb0d4", "Rosa"]];
/* Flaschenpost und der Ort, zu dem sie führt */
const NAHE_SCHAETZE = [
  { id: 1, flasche: [2850, 2550], ort: [3150, 3300], tipp: "Südlich vom Heimathafen liegt etwas auf dem Grund." },
  { id: 2, flasche: [3700, 1950], ort: [4750, 1050], tipp: "Rechts oben von der Kokosinsel funkelt es." },
  { id: 3, flasche: [1750, 2250], ort: [1650, 1350], tipp: "Zwischen Pilzwald und Hasenwiese." },
  { id: 4, flasche: [4750, 2700], ort: [4600, 3700], tipp: "Tief im Süden, bevor die Klippen anfangen." },
  { id: 5, flasche: [2500, 600], ort: [350, 1500], tipp: "Ganz am linken Rand der Karte, über dem Pilzwald." },
  { id: 6, flasche: [2700, 3700], ort: [6100, 1600], tipp: "Ganz weit rechts, unter der Regenbogeninsel." },
];
const FERNE_SCHAETZE = [
  { id: 7, flasche: [2700, 1900], ort: [3900, 2350], tipp: "Rechts vom Krakenhafen, gar nicht weit." },
  { id: 8, flasche: [3700, 1200], ort: [4650, 750], tipp: "Zwischen Tortenberg und Polarinsel." },
  { id: 9, flasche: [1550, 1850], ort: [1650, 2750], tipp: "Zwischen Ballonwiese und Seifeninsel." },
  { id: 10, flasche: [4850, 2900], ort: [3250, 3850], tipp: "Ganz unten in der Mitte der Karte." },
  { id: 11, flasche: [2700, 3700], ort: [6050, 1650], tipp: "Ganz weit rechts, über der Geschenkeinsel." },
  { id: 12, flasche: [4900, 1300], ort: [2250, 500], tipp: "Ganz oben, links vom Tortenberg." },
];
export let SCHAETZE = NAHE_SCHAETZE;
export const HEIM = { nah: "hafen", fern: "fernhafen" };
/** In welchem Meer fahren wir? Danach zeigen INSELN und SCHAETZE dieses Meer. */
export function meerSetzen(d, meer = d.meer) { d.meer = meer === "fern" ? "fern" : "nah"; INSELN = d.meer === "fern" ? FERNE : NAHE; SCHAETZE = d.meer === "fern" ? FERNE_SCHAETZE : NAHE_SCHAETZE; return d.meer; }
export const entdecktHier = (d, meer = d.meer) => d.entdeckt.filter((i) => istFern(i) === (meer === "fern")).length;
export const schaetzeHier = (d) => d.schaetze.filter((i) => i > 6 === (d.meer === "fern")).length;
/** Kapitänin Schilda zeigt den Weg ins Ferne Meer erst einer erfahrenen Mannschaft */
export const FERN_AB = { inseln: 9, auftraege: 12 };
export const fernOffen = (d) => d.entdeckt.includes("fernhafen") || (entdecktHier(d, "nah") >= FERN_AB.inseln && d.fertig >= FERN_AB.auftraege);
/** Neue Inseln und Flaschenposten gibt es jeden Tag nur ein paar, fahren und liefern geht immer */
export const NEU_AM_TAG = 2, FLASCHEN_AM_TAG = 1, FUNDE_AM_TAG = 2;
export const darfEntdecken = (d, id) => d.entdeckt.includes(id) || rest(d, "inseln", NEU_AM_TAG) > 0;
/* Treibgut: jeden Tag zwei Fundstücke fürs Museum, jeden Tag woanders */
export const FUNDE = [["👑", "Krone des Meereskönigs"], ["🗝", "Rostiger Schlüssel"], ["🧸", "Teddy auf Weltreise"], ["🧦", "Piratensocke"], ["👟", "Schuh vom Taucher"], ["🎲", "Glückswürfel"], ["📷", "Kamera mit Fischfotos"], ["💾", "Uralte Diskette"],
  ["⏰", "Wecker, der noch tickt"], ["🪀", "Jo-Jo der Krake"], ["🫖", "Teekanne der Meerjungfrau"], ["🪙", "Münze von früher"], ["💡", "Birne vom Leuchtturm"], ["🔔", "Schiffsglocke"], ["🗺", "Halbe Schatzkarte"], ["📖", "Logbuch"],
  ["🦷", "Haifischzahn"], ["🪨", "Stein, der singt"], ["🧲", "Magnet für Meerjungfrauen"], ["🎻", "Geige vom Kapitän"], ["🛸", "Kleines Ufo"], ["🧞", "Flaschengeist, schläft"], ["🦕", "Dinofigur"], ["🚀", "Rakete ohne Sprit"]];
export const fundeRest = (d) => (d.funde.length >= FUNDE.length ? 0 : Math.min(rest(d, "funde", FUNDE_AM_TAG), FUNDE.length - d.funde.length));
export function treibgut(d, heute = tag()) {
  const n = tagNummer(heute), noch = fundeRest(d), aus = [];
  for (let k = FUNDE_AM_TAG - noch; k < FUNDE_AM_TAG && aus.length < noch; k++) {
    for (let v = 0; v < 60; v++) {
      const a = Math.sin((n * 7 + k * 131 + v * 17 + (d.meer === "fern" ? 500 : 0)) * 12.9898) * 43758.5453, b = Math.sin((n * 11 + k * 57 + v * 29) * 78.233) * 24634.6345;
      const x = Math.round(500 + (a - Math.floor(a)) * (B - 1000)), y = Math.round(500 + (b - Math.floor(b)) * (H - 900));
      if (!INSELN.every((i) => Math.hypot(i.x - x, i.y - y) > (i.zone ? ZONE_R + 60 : 480))) continue;
      aus.push({ x, y, k }); break;
    }
  }
  return aus;
}
export function finden(d, zufall = Math.random) {
  const offen = FUNDE.map((_, i) => i).filter((i) => !d.funde.includes(i));
  if (!offen.length) return null;
  const i = offen[Math.floor(zufall() * offen.length)]; d.funde.push(i); zaehle(d, "funde"); d.muenzen += 5;
  return i;
}
export const neuerStand = () => ({ x: 3200, y: 2380, entdeckt: ["hafen"], muenzen: 0, ausbau: { segel: 0, rumpf: 0, laterne: 0, lager: 0 }, auftraege: [], angebot: {}, fertig: 0, freund: {}, flaschen: [], schaetze: [], farbe: 0, farben: [0], meer: "nah", funde: [] });

export const platz = (d) => 2 + d.ausbau.lager;
export const herzenMax = (d) => 3 + d.ausbau.rumpf;
export const tempo = (d) => 330 + 75 * d.ausbau.segel;
export const darf = (d, zone, stufe = 0) => !zone || d.ausbau[ZONEN[zone].teil] >= (stufe || ZONEN[zone].stufe);
export const darfZu = (d, i) => darf(d, i.zone, i.stufe);
export const zonenWort = (i) => (i.stufe ? `Das schwierige Wasser vor der ${i.name}! Dafür brauchst du: ${AUSBAU[ZONEN[i.zone].teil].name}, Stufe ${i.stufe}.` : ZONEN[i.zone].wort);
export const zoneBei = (x, y) => { const i = INSELN.find((k) => k.zone && Math.hypot(k.x - x, k.y - y) < ZONE_R); return i ? { zone: i.zone, insel: i, tiefe: 1 - Math.hypot(i.x - x, i.y - y) / ZONE_R } : null; };
export const inselBei = (x, y) => INSELN.find((i) => Math.hypot((i.x - x) * 0.85, i.y + 40 - y) < NAH);
/** In welcher Richtung liegt b von a aus? */
export function richtung(a, b) {
  const w = Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI;
  return ["rechts", "rechts unten", "unten", "links unten", "links", "links oben", "oben", "rechts oben"][Math.round((w + 360) / 45) % 8];
}
/** Was braucht diese Insel? Gern etwas von einer Insel, die noch niemand gefunden hat - aber nur, was mit dem Boot zu schaffen ist. */
export function angebotFuer(d, id, zufall = Math.random) {
  const hier = insel(id), alle = INSELN.filter((i) => i.ware && i.id !== id && darfZu(d, i));
  const neu = (rest(d, "inseln", NEU_AM_TAG) ? alle : []).filter((i) => !d.entdeckt.includes(i.id)).sort((a, b) => Math.hypot(a.x - hier.x, a.y - hier.y) - Math.hypot(b.x - hier.x, b.y - hier.y));
  const kennt = alle.filter((i) => d.entdeckt.includes(i.id)), wahl = kennt.length > 1 ? kennt : alle;
  const von = neu.length && zufall() < 0.7 ? neu[0] : wahl[Math.floor(zufall() * wahl.length)];
  return { an: id, von: von.id, lohn: 10 + Math.round(Math.hypot(von.x - hier.x, von.y - hier.y) / 180) + (von.zone ? 12 : 0) + (hier.zone ? 12 : 0) };
}
/** Boot legt an: liefert ab, lädt ein, entdeckt. Rückgabe, was passiert ist */
export function anlegen(d, id) {
  const aus = { neu: !d.entdeckt.includes(id), geliefert: [], geladen: [], muenzen: 0 };
  if (aus.neu) { d.entdeckt.push(id); aus.muenzen += 5; if (!Object.values(HEIM).includes(id)) zaehle(d, "inseln"); }
  for (const a of d.auftraege) {
    if (a.an === id && a.hat) { aus.geliefert.push(a); aus.muenzen += a.lohn; d.fertig++; d.freund[id] = (d.freund[id] || 0) + 1; }
    else if (a.von === id && !a.hat) { a.hat = true; aus.geladen.push(a); }
  }
  d.auftraege = d.auftraege.filter((a) => !aus.geliefert.includes(a));
  d.muenzen += aus.muenzen;
  return aus;
}
export function annehmen(d, id) {
  const a = d.angebot[id];
  if (!a || d.auftraege.length >= platz(d)) return null;
  const neu = { ...a, hat: false }; d.auftraege.push(neu); delete d.angebot[id];
  return neu;
}
export function ausbauen(d, teil) {
  const st = d.ausbau[teil], preis = PREISE[st];
  if (preis === undefined || d.muenzen < preis) return false;
  d.muenzen -= preis; d.ausbau[teil]++;
  return true;
}
/** Diese Flaschen schwimmen gerade: die nächsten zwei, die noch niemand gefunden hat - eine am Tag */
export const flaschenDa = (d) => (rest(d, "flaschen", FLASCHEN_AM_TAG) ? SCHAETZE.filter((s) => !d.flaschen.includes(s.id)).slice(0, 2) : []);
export const orteDa = (d) => SCHAETZE.filter((s) => d.flaschen.includes(s.id) && !d.schaetze.includes(s.id));
/** Hindernisse und Münzen: jedes Mal gleich verteilt, nie nah an Inseln, Schätzen und am Start */
export function verteilen(rnd) {
  const aus = { felsen: [], eisberge: [], strudel: [], haie: [], delfine: [], muenzen: [] };
  const frei = (x, y, r) => INSELN.every((i) => Math.hypot(i.x - x, i.y - y) > 380 + r) && SCHAETZE.every((s) => [s.flasche, s.ort].every(([a, b]) => Math.hypot(a - x, b - y) > 170 + r))
    && Object.values(aus).flat().every((k) => Math.hypot(k.x - x, k.y - y) > 90 + r);
  const streu = (liste, zahl, r, mx = B / 2, my = H / 2, breit = B - 300, hoch = H - 300, mehr = () => ({})) => {
    for (let n = 0, v = 0; n < zahl && v < zahl * 40; v++) { const x = mx + (rnd() - 0.5) * breit, y = my + (rnd() - 0.5) * hoch; if (x < 80 || y < 160 || x > B - 80 || y > H - 80 || !frei(x, y, r)) continue; liste.push({ x: Math.round(x), y: Math.round(y), ...mehr() }); n++; }
  };
  const k = INSELN.find((i) => i.zone === "klippen"), e = INSELN.find((i) => i.zone === "eis");
  streu(aus.felsen, 14, 70, k.x, k.y, 1500, 1500); streu(aus.eisberge, 16, 70, e.x, e.y, 1600, 1500);
  streu(aus.felsen, 34, 90); streu(aus.strudel, 6, 190); streu(aus.haie, 5, 200, B / 2, H / 2, B - 900, H - 700, () => ({ art: rnd() * 6 }));
  streu(aus.delfine, 6, 150); streu(aus.muenzen, 60, 10);
  return aus;
}
