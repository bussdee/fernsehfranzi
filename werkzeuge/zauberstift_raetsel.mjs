/* Rätsel für den Zauberstift bauen: Wolkenschloss, Zirkus und die Rätsel des Tages (web/js/spiele/zauberstift-tage.js).
 *   node werkzeuge/zauberstift_raetsel.mjs
 * Ein Rätsel ist eine Kette von Podesten. Zwischen zwei Podesten steht eine Aufgabe (Brücke, Sprung, Seil, Portal, Kanone). Jedes Rätsel wird mit seiner
 * Musterlösung in der echten Spielwelt gefahren und nur genommen, wenn sie ans Ziel führt, jeder Strich nötig ist und auch leicht verrutschte Striche noch
 * klappen. Die Sterne liegen auf dem Weg der Musterlösung. Gleicher Startwert = gleiche Rätsel. */
import fs from "node:fs";
const ZIEL = new URL("../web/js/spiele/zauberstift-tage.js", import.meta.url);
if (!process.argv.includes("--fertig")) fs.writeFileSync(ZIEL, "export const NEUE = [];\nexport const TAGE = [];\nexport const NEUE10 = [];\n");
const W = await import("../web/js/spiele/zauberstift-welt.js");
const { B, H, R } = W;
let saat = 4711;
const rnd = () => { saat = (saat + 0x6D2B79F5) | 0; let t = Math.imul(saat ^ (saat >>> 15), 1 | saat); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const zw = (a, b) => Math.round((a + rnd() * (b - a)) / 10) * 10, eins = (l) => l[Math.floor(rnd() * l.length)];

/* Aufgabe zwischen Podest-Ende (b, y) und nächstem Podest: gibt Lücke, neue Höhe und was gebaut wird */
const ARTEN = {
  holz: (b, y) => { const g = zw(190, 380), y2 = klemm(y + zw(-0.55, 0.5) * 0 + Math.round(g * (rnd() * 1.1 - 0.6) / 10) * 10); return { g, y2, striche: [["holz", [b - 30, y + 1], [b + g + 30, y2 - 1]]] }; },
  gummi: (b, y, w) => { const g = w === 3 ? zw(330, 620) : zw(160, 330), y2 = klemm(y - zw(-60, 300)); return { g, y2, striche: [["gummi", [b - 80, y - 10], [b - 12, y - 10]]] }; },
  seil: (b, y) => { const g = zw(320, 560), y2 = klemm(y + zw(-320, 240)), m = b + g / 2; return { g, y2, striche: [["seil", [b - 20, y - 40], [m, Math.round((y + y2) / 2 - zw(40, 130))], [b + g + 70, y2 - 60]]] }; },
  portal: (b, y) => { const g = zw(260, 430), y2 = klemm(y + zw(-420, 380)), hoch = zw(110, 200); return { g, y2, portal: [b + 110, y - hoch, b + g + 90, y2 - 130], striche: [["holz", [b - 110, y + 1], [b + 90, y - hoch + 45]]] }; },
  /* 10.0: Schalter hoch über der Kante (nur mit Gummi zu erreichen), das Tor steht auf dem nächsten Podest */
  schalter: (b, y) => { const g = zw(170, 300), y2 = klemm(y + zw(-60, 160)); return { g, y2, schalter: [b - 46 + zw(60, 130), y - zw(330, 410)], tor: [b + g + zw(150, 190), y2 - 620, 52, 620], striche: [["gummi", [b - 80, y - 10], [b - 12, y - 10]]] }; },
  /* 10.0: Anlauf auf Eis, kurze Schanze am Rand */
  eis: (b, y, w, breit) => { const g = zw(260, 480), y2 = klemm(y + zw(-60, 200)); return { g, y2, eis: [b - breit, y, breit], striche: [["holz", [b - zw(140, 180), y + 1], [b + 20, y - zw(80, 150)]]] }; },
  kanone: (b, y) => { const g = zw(480, 640), y2 = klemm(y + zw(-260, 180)), kx = b + 150; return { g, y2, kanone: [kx, y - 44, 560, -zw(820, 1080)], striche: [["holz", [b - 30, y + 1], [kx + 10, y - 2]]] }; },
};
const klemm = (y) => Math.max(260, Math.min(800, y));

function bauen(welt, arten) {
  const start = [zw(110, 150), 0], r = { welt, start, ziel: null, block: [], sterne: [], loesung: [] };
  let y = zw(420, 780), x = 0, breit = arten.length === 1 ? zw(480, 700) : zw(260, 420);
  start[1] = y - R; r.block.push([0, y, breit, H - y]);
  for (const [n, art] of arten.entries()) {
    const b = x + breit, a = ARTEN[art](b, y, welt, breit), letzte = n === arten.length - 1;
    if (a.portal) (r.portal ||= []).push(a.portal);
    if (a.kanone) (r.kanone ||= []).push(a.kanone);
    if (a.schalter) { if (r.schalter) return null; r.schalter = a.schalter; r.tor = [a.tor]; }
    if (a.eis) (r.eis ||= []).push(a.eis);
    if (rnd() < 0.45 && a.g > 200) (r.stachel ||= []).push([b + 10, 860, a.g - 20, 40]);
    x = b + a.g; y = a.y2; breit = letzte ? B - x : zw(180, 320); r.loesung.push(...a.striche);
    if (x + (letzte ? 220 : breit) > B) return null;
    r.block.push([x, y, breit, H - y]);
  }
  r.ziel = [Math.min(B - 110, x + (arten.length === 1 ? zw(420, 700) : zw(200, 420))), y - R];
  if (r.ziel[0] - x < 130) return null;
  return r;
}
const fahr = (r, l) => { const f = W.fahrt(r, W.alsStriche(l)), weg = []; while (!f.ende) { f.schritt(); weg.push([f.x, f.y, f.boden]); } return { f, weg }; };
const warum = {}; const nein = (w) => { warum[w] = (warum[w] || 0) + 1; return false; };
function gut(r) {
  const { f, weg } = fahr(r, r.loesung);
  if (f.ende !== "ziel" || f.zeit > 22 || weg.some(([, y]) => y < 60)) return nein(f.ende !== "ziel" ? "Lösung: " + f.grund : "zu hoch");
  for (let i = 0; i < r.loesung.length; i++) if (fahr(r, r.loesung.filter((_, k) => k !== i)).f.ende === "ziel") return nein("Strich unnötig");
  let klappt = 0;
  for (let i = 0; i < 10; i++) if (fahr(r, r.loesung.map(([s, ...p]) => [s, ...p.map(([x, y]) => [x + rnd() * 20 - 10, y + rnd() * 12 - 6])])).f.ende === "ziel") klappt++;
  if (klappt < 8) return nein("wackelig");
  /* Sterne: auf dem Weg, gern in der Luft, weit genug voneinander, von Tür, Start, Portalen und Kanonen */
  const meiden = [r.start, r.ziel, ...(r.portal || []).flatMap((p) => [[p[0], p[1]], [p[2], p[3]]]), ...(r.kanone || []), ...(r.schalter ? [r.schalter] : [])];
  const plaetze = weg.filter(([x, y], i) => i > 40 && meiden.every(([a, b]) => Math.hypot(a - x, b - y) > 112));
  for (let v = 0; v < 60 && r.sterne.length < 3; v++) { const luft = plaetze.filter((p) => !p[2]), [x, y] = eins(rnd() < 0.7 && luft.length ? luft : plaetze) || []; if (x && r.sterne.every(([a, b]) => Math.hypot(a - x, b - y) > (r.block.length > 3 ? 150 : 210))) r.sterne.push([Math.round(x), Math.round(y - 4)]); }
  if (r.sterne.length < 3) return nein("Sterne");
  r.sterne.sort((a, b) => a[0] - b[0]);
  r.tinte = Math.ceil(W.verbraucht(W.alsStriche(r.loesung)) / 0.7 / 20) * 20;
  r.stifte = ["holz", "gummi", "seil"].filter((s) => r.loesung.some((l) => l[0] === s));
  const ende = fahr(r, r.loesung).f;
  return W.wertung(r, ende, W.alsStriche(r.loesung)) === 3;
}
function suche(welt, arten) { for (let v = 0; v < 90000; v++) { const r = bauen(welt, arten); if (r && gut(r)) return r; } throw new Error(`nichts gefunden: ${welt} ${arten} ${JSON.stringify(warum)}`); }

const NEUE = [
  [4, ["portal"], "Hier rein, da raus", "Franzi kommt beim anderen Portal wieder heraus. Bau ihr eine Rampe!"],
  [4, ["holz", "portal"], "Brücke und Portal", "Erst über die Lücke, dann in den Wirbel."],
  [4, ["portal", "gummi"], "Wolkenhüpfer", "Nach dem Portal wird gehopst!"],
  [4, ["seil", "portal"], "Über den Wolken", "Von hier oben saust es sich am besten."],
  [4, ["portal", "portal"], "Doppelt verwirbelt", "Zwei Paar Wirbel! Gleiche Farbe gehört zusammen."],
  [4, ["gummi", "portal", "holz"], "Das Schlosstor", "Hopsen, wirbeln, rollen. Du schaffst das!"],
  [5, ["kanone"], "Manege frei!", "Bring Franzi zur Kanone. Den Rest macht sie allein!"],
  [5, ["holz", "kanone"], "Trommelwirbel", "Erst eine Brücke, dann: Bumm!"],
  [5, ["gummi", "kanone"], "Trampolin", "Hops auf das Podest und ab in die Kanone."],
  [5, ["kanone", "gummi"], "Salto", "Nach der Landung gleich weiterhopsen!"],
  [5, ["seil", "kanone"], "Hochseil", "Balancieren? Nein, sausen!"],
  [5, ["portal", "kanone"], "Die große Schau", "Wirbel, Kanone, Applaus!"],
].map(([welt, arten, name, satz]) => ({ ...suche(welt, arten), name, satz }));

const WORT = { holz: ["Brücken", "Rampen"], gummi: ["Hopser", "Sprung"], seil: ["Seil", "Sause"], portal: ["Wirbel", "Portal"], kanone: ["Kanonen", "Bumm"] };
const ENDE = ["Rätsel", "Trick", "Spaß", "Zauber", "Abenteuer", "Kunststück", "Rekord", "Geheimnis", "Marathon", "Fest"];
const SATZ = { holz: "Eine Linie wird zur Brücke oder zur Rampe.", gummi: "Mal Gummi kurz vor den Rand, dann hopst Franzi.", seil: "Mal das Seil dort los, wo Franzi ankommt.", portal: "Bau eine Rampe in den Wirbel.", kanone: "Eine kleine Brücke bis zur Kanone reicht." };
const TAGE = [], namen = new Set(), leicht = ["holz", "gummi", "seil"], alle = ["holz", "gummi", "seil", "portal", "kanone"];
for (let i = 0; i < 100; i++) {
  const zahl = i < 6 ? 1 : i % 5 === 4 ? 3 : 2;
  for (let v = 0; ; v++) {
    const arten = Array.from({ length: zahl }, () => eins(i < 4 ? leicht : alle)); if (zahl > 1 && new Set(arten).size < 2) continue;
    if (arten.filter((a) => a === "kanone").length > 1) continue;
    let r = null; const welt = [0, 1, 2, 3, 4, 5][i % 6];
    for (let q = 0; q < 4000 && !r; q++) { const k = bauen(welt, arten); if (k && gut(k)) r = k; }
    if (!r) { if (v > 200) throw new Error("Tag " + i); continue; }
    const a = arten.at(-1); let name; do name = eins(WORT[a]) + "-" + eins(ENDE); while ([...namen].slice(-12).includes(name)); namen.delete(name); namen.add(name);
    TAGE.push({ ...r, name, satz: SATZ[a] }); if (process.env.LAUT) console.log(i, arten.join()); break;
  }
}
/* 10.0: zuletzt gebaut, damit die Rätsel von 9.3 genau so bleiben, wie sie sind */
saat = 1010;
const NEUE10 = [
  [6, ["schalter"], "Sesam, öffne dich!", "Der rote Knopf öffnet das Tor. Hops ihm entgegen!"],
  [6, ["holz", "schalter"], "Lianenbrücke", "Erst über die Lücke, dann hoch zum Knopf."],
  [6, ["schalter", "seil"], "Affenschaukel", "Ist das Tor offen, geht es am Seil weiter."],
  [6, ["portal", "schalter"], "Tempel der Wirbel", "Durch den Wirbel, auf den Knopf, durch das Tor!"],
  [6, ["schalter", "kanone"], "Kokosnuss-Express", "Tor auf und dann: Bumm!"],
  [6, ["gummi", "schalter", "holz"], "Der geheime Tempel", "Hopsen, drücken, bauen. Das schaffst du!"],
  [7, ["eis"], "Schanze frei!", "Auf Eis wird Franzi schnell. Mal ihr eine Schanze!"],
  [7, ["eis", "holz"], "Rutschpartie", "Nach dem Sprung brauchst du noch eine Brücke."],
  [7, ["gummi", "eis"], "Pinguinhüpfer", "Erst hopsen, dann rutschen, dann fliegen!"],
  [7, ["eis", "eis"], "Doppelsprung", "Zwei Schanzen hintereinander!"],
  [7, ["eis", "portal"], "Eiswirbel", "Mit Schwung über das Loch und dann in den Wirbel."],
  [7, ["schalter", "eis"], "Der Gletscherkönig", "Knopf, Tor, Schanze. Das große Finale!"],
].map(([welt, arten, name, satz]) => ({ ...suche(welt, arten), name, satz }));
const zeile = (r) => "  " + JSON.stringify(r).replace(/"([a-z]+)":/g, "$1: ").replace(/,(?=\S)/g, ", ");
fs.writeFileSync(ZIEL, `/* FernsehFranzi 9.3 - Zauberstift: Wolkenschloss, Zirkus und 100 Rätsel des Tages. Gebaut und durchgespielt von werkzeuge/zauberstift_raetsel.mjs - nicht von Hand ändern. */
export const NEUE = [\n${NEUE.map(zeile).join(",\n")},\n];
export const TAGE = [\n${TAGE.map(zeile).join(",\n")},\n];
/* 10.0: Dschungel und Eisberge */
export const NEUE10 = [\n${NEUE10.map(zeile).join(",\n")},\n];\n`);
console.log(NEUE.length, "neue,", TAGE.length, "Tagesrätsel,", Math.round(fs.statSync(ZIEL).size / 1024), "KB");
