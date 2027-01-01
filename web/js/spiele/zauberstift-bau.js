/* FernsehFranzi 10.0 - Zauberstift-Werkstatt, der rechnende Teil: aus einem gebauten Feld (16 × 9 Kästchen als Text) wird ein Rätsel.
 * Ohne Bild und Ton, auch in Node prüfbar. */
import { R, WELTEN } from "./zauberstift-welt.js";

export const BREIT = 16, HOCH = 9, K = 100, MAX = 12;
/* Zeichen im Feld: [Zeichen, Name, wie viele davon höchstens] */
export const TEILE = [["#", "Boden", 99], ["e", "Eis", 99], ["x", "Stacheln", 24], ["*", "Stern", 3], ["k", "Schlüssel", 1], ["w", "Wirbel", 2], ["t", "Schalter", 1], ["T", "Tor", 9], ["s", "Start", 1], ["z", "Tür", 1], [".", "Löschen", 999]];
export const TINTEN = [[500, "wenig"], [1100, "normal"], [2400, "ganz viel"]];
const LEER = ".".repeat(BREIT), BODEN = "#####......#####";
export const neuesFeld = () => [LEER, LEER, LEER, LEER, LEER, LEER, ".s............z.", BODEN, BODEN].join("");
export const zelle = (f, x, y) => (x < 0 || y < 0 || x >= BREIT || y >= HOCH ? "" : f[y * BREIT + x]);
const WOERTER = [["Wackel", "Turbo", "Geheim", "Glitzer", "Monster", "Blitz", "Pudding", "Räuber", "Sternen", "Gummi", "Drachen", "Zirkus"], ["brücke", "schlucht", "sprung", "bahn", "höhle", "rutsche", "turm", "falle", "reise", "pfad", "burg", "sause"]];
export const nameFinden = (zufall = Math.random) => WOERTER.map((l) => l[Math.floor(zufall() * l.length)]).join("");

/** Ein Kästchen setzen. Start und Tür gibt es immer genau einmal; bei Einzelstücken wandert das alte. */
export function setzen(f, x, y, was) {
  const i = y * BREIT + x, alt = f[i], max = TEILE.find((t) => t[0] === was)?.[2] ?? 0;
  if (alt === was || "sz".includes(alt)) return f;
  const z = [...f], da = z.reduce((l, c, n) => (c === was ? [...l, n] : l), []);
  if (was !== "." && da.length >= max) z[da[0]] = ".";
  z[i] = was; return z.join("");
}
/** Gleiche Kästchen zu großen Rechtecken zusammenfassen: erst nebeneinander, dann gleiche Streifen untereinander */
export function flaechenAus(f, passt) {
  const offen = [], fertig = [];
  for (let y = 0; y < HOCH; y++) {
    const streifen = [];
    for (let x = 0; x < BREIT; x++) { if (!passt(zelle(f, x, y))) continue; const a = x; while (x + 1 < BREIT && passt(zelle(f, x + 1, y))) x++; streifen.push([a, x - a + 1]); }
    for (const o of offen.splice(0)) { const i = streifen.findIndex(([a, n]) => a === o[0] && n === o[2]); if (i >= 0 && o[1] + o[3] === y) { streifen.splice(i, 1); o[3]++; offen.push(o); } else fertig.push(o); }
    for (const [a, n] of streifen) offen.push([a, y, n, 1]);
  }
  return [...fertig, ...offen].map((r) => r.map((v) => v * K)).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}
/** Was fehlt noch? Leerer Text = man kann es ausprobieren */
export function fehlt(f) {
  const zahl = (c) => [...f].filter((x) => x === c).length;
  if (zahl("w") === 1) return "Ein Wirbel braucht immer einen zweiten.";
  if (zahl("T") && !zahl("t")) return "Zu einem Tor gehört ein Schalter.";
  if (zahl("t") && !zahl("T")) return "Der Schalter braucht noch ein Tor.";
  return "";
}
/** Rätsel für das Spiel. d = {name, welt, feld, tinte, loesung?} */
export function raetselAus(d) {
  const f = d.feld, orte = (c) => [...f].reduce((l, z, i) => (z === c ? [...l, [(i % BREIT) * K + 50, Math.floor(i / BREIT) * K + 50]] : l), []);
  const steht = ([x, y]) => [x, y + 50 - R], fest = (c) => c === "#" || c === "e", w = orte("w"), stern = orte("*"), t = orte("t")[0], key = orte("k")[0];
  const r = { welt: Math.max(0, Math.min(WELTEN.length - 1, d.welt || 0)), name: d.name, satz: d.satz || "Dieses Rätsel hast du selbst gebaut.", start: steht(orte("s")[0]), ziel: steht(orte("z")[0]), block: flaechenAus(f, fest), sterne: stern, tinte: d.tinte || TINTEN[1][0], stifte: ["holz", "gummi", "seil"], loesung: d.loesung || [] };
  const eis = flaechenAus(f, (c) => c === "e").filter(([x, y]) => !fest(zelle(f, x / K, y / K - 1))); if (eis.length) r.eis = eis.map(([x, y, b]) => [x, y, b]);
  const pieks = orte("x"); if (pieks.length) r.stachel = pieks.map(([x, y]) => [x - 44, y + 12, 88, 38]);
  if (key) r.schluessel = key;
  if (w.length === 2) r.portal = [[...w[0], ...w[1]]];
  if (t) { r.schalter = t; r.tor = flaechenAus(f, (c) => c === "T").map(([x, y, b, h]) => [x + 24, y, b - 48, h]); }
  return r;
}
/** Gemalte Lösung für den Tipp merken: wenige, runde Punkte */
export const merkbar = (striche) => striche.slice(0, 12).map((s) => { const schritt = Math.max(1, Math.ceil(s.p.length / 24)); return [s.stift, ...s.p.filter((_, i) => i % schritt === 0 || i === s.p.length - 1).map(([x, y]) => [Math.round(x), Math.round(y)])]; });
