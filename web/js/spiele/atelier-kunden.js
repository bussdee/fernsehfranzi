/* FernsehFranzi 9.3 - Franzis Modeatelier: Anprobe. Vorher lag das genähte Stück in Franzis Fernseher-Form neben dem Kunden, jetzt trägt er es.
 * Köpfe (Hase, Bär …) bekommen einen Plüschkörper, ganze Tiere (Eule, Igel …) werden in ihrer eigenen Form eingekleidet: Der Stoff füllt genau den Bauch.
 * Pulli und Kleid werden aus dem Stoff für die Figur neu zugeschnitten, Hut, Umhang und Flügel sind das genähte Stück selbst. */
import { zeichen, motiveDa } from "./spielgrafik.js";
import { TINTE, teil, beifarbe, stoffMuster } from "./atelier-schnitt.js";

const B = 640, OBEN = 90, H = 760 + OBEN, HUT = ["bommel", "kappe", "zipfel", "krone", "pirat"];
/* Maße in Hundertsteln des Motivs. koerper: [Fell, Bauch, Arme]; hut: [x, y der Krempe, Breite, Winkel]; hutAb: so viel oben verdeckt der neue Hut (eigener Hut, Antenne).
 * Ganze Tiere: pulli = Fläche des Stoffs, rock: [x, oben, halbe Breite oben, halbe Breite unten, unten], hals: [x, y, halbe Breite, Größe des Umhangs] */
export const FIGUREN = {
  "🐰": { koerper: ["#f3e3d0", "#fffaf0"], hut: [49, 19, 50] }, "🦊": { koerper: ["#ef8230", "#fff0d8"], hut: [50, 15, 50] }, "🐻": { koerper: ["#9a6038", "#e6bf8a"], hut: [50, 11, 58] },
  "🐸": { koerper: ["#58bd4a", "#d4f0a0"], hut: [50, 20, 42] }, "🐼": { koerper: ["#fbf0dc", "#fffaf0", "#3f3c4a"], hut: [50, 11, 58] }, "🦁": { koerper: ["#f3b548", "#ffe8b8"], hut: [50, 13, 62] },
  "🐵": { koerper: ["#87512f", "#f0c898"], hut: [50, 12, 68] }, "🐱": { koerper: ["#f0a23c", "#fff2dc"], hut: [50, 17, 50] }, "🐶": { koerper: ["#dfa765", "#fff2dc"], hut: [50, 13, 60] },
  "🦄": { koerper: ["#f7e4da", "#fff8f2"], hut: [57, 17, 44, 14] }, "🐭": { koerper: ["#c4bac4", "#efe8ee"], hut: [50, 20, 54] }, "🐷": { koerper: ["#ff9ab2", "#ffc9d5"], hut: [50, 14, 56] },
  "🐲": { koerper: ["#e6503a", "#ffc476"], hut: [50, 15, 50] }, "🤖": { koerper: ["#8c9fc4", "#c4d2ea"], hut: [50, 11, 74], hutAb: 5 }, "🦝": { koerper: ["#8b8796", "#dcd8e2"], hut: [50, 16, 52] },
  "👽": { koerper: ["#7ad25a", "#c0f0a0"], hut: [50, 11, 70] },
  "🧙": { koerper: ["#6a44c0", "#7d58d2"], hut: [50, 37, 80], hutAb: 38, kopf: [[-10, -20], [110, -20], [110, 37], [73, 37], [74, 68], [66, 84], [50, 97], [34, 84], [26, 68], [27, 37], [-10, 37]] },
  "🦉": { pulli: (p) => { p.moveTo(17, 56); p.quadraticCurveTo(50, 73, 83, 56); p.lineTo(85, 88); p.quadraticCurveTo(50, 97, 15, 88); p.closePath(); }, rock: [50, 74, 32, 46, 98], hut: [50, 9, 56], hals: [50, 55, 34, 1.15] },
  "🐧": { pulli: (p) => { p.moveTo(12, 56); p.quadraticCurveTo(50, 72, 88, 56); p.lineTo(86, 82); p.quadraticCurveTo(50, 91, 14, 82); p.closePath(); }, rock: [50, 70, 36, 48, 92], hut: [50, 8, 70], hals: [50, 55, 37, 1.15] },
  "🐢": { pulli: (p) => { p.moveTo(-4, 0); p.lineTo(87, 0); p.lineTo(87, 61); p.quadraticCurveTo(45, 74, -4, 61); p.closePath(); }, hut: [95, 43, 26, 10], nur: true },
  "🐙": { pulli: (p) => { p.moveTo(13, 59); p.quadraticCurveTo(50, 70, 87, 59); p.lineTo(86, 78); p.quadraticCurveTo(50, 84, 14, 78); p.closePath(); }, rock: [50, 68, 36, 50, 88], hut: [50, 10, 72], hals: [50, 58, 36, 1.15] },
  "👻": { pulli: (p) => { p.moveTo(0, 62); p.quadraticCurveTo(50, 82, 100, 62); p.lineTo(104, 86); p.quadraticCurveTo(50, 95, -4, 86); p.closePath(); }, rock: [50, 78, 45, 58, 100], hut: [50, 8, 72], hals: [50, 64, 43, 1.2] },
  "🧚": { pulli: (p) => { p.moveTo(37, 37); p.quadraticCurveTo(50, 44, 62, 37); p.lineTo(77, 76); p.quadraticCurveTo(50, 84, 22, 76); p.closePath(); }, rock: [50, 56, 13, 36, 82], hut: [51, 5, 42], hals: [50, 38, 12, 0.95], ohne: ["fluegel"] },
  "🦖": { pulli: (p) => { p.moveTo(47, 32); p.quadraticCurveTo(62, 46, 79, 37); p.lineTo(80, 72); p.quadraticCurveTo(55, 80, 30, 72); p.lineTo(40, 50); p.closePath(); }, rock: [54, 60, 24, 36, 84], hut: [77, 3, 48, 4], hals: [62, 37, 15, 0.85] },
  "🦜": { pulli: (p) => { p.moveTo(22, 34); p.quadraticCurveTo(42, 48, 58, 34); p.lineTo(55, 76); p.quadraticCurveTo(40, 80, 28, 72); p.closePath(); }, rock: [41, 62, 17, 28, 86], hut: [45, 4, 48, -4], hals: [42, 34, 17, 0.85] },
  "🦔": { pulli: (p) => { p.moveTo(18, -4); p.lineTo(112, -4); p.lineTo(112, 81); p.lineTo(46, 81); p.quadraticCurveTo(52, 48, 18, 42); p.closePath(); }, hut: [23, 48, 34, -14], nur: true },
};
/** Was dieser Kunde tragen kann (Schildkröte und Igel stecken schon in etwas drin, die Fee hat eigene Flügel) */
export const passtZu = (tier, id) => !(FIGUREN[tier]?.nur && id !== "shirt" && !HUT.includes(id)) && !FIGUREN[tier]?.ohne?.includes(id);

const leinwand = () => { const c = document.createElement("canvas"); c.width = B; c.height = H; return c; };
const spiegelt = (tun) => { for (const s of [1, -1]) tun((v) => 320 - s * v, s); };

function koerper(g, [fell, bauch, arme = fell]) {
  const voll = (f) => () => f, gr = [B, H];
  spiegelt((x) => teil(g, (p) => { p.ellipse(x(58), 706, 52, 30, 0, 0, 7); }, voll(arme), 11, gr));
  spiegelt((x) => teil(g, (p) => { p.moveTo(x(70), 404); p.bezierCurveTo(x(128), 430, x(176), 500, x(184), 556); p.bezierCurveTo(x(186), 600, x(124), 600, x(116), 562); p.bezierCurveTo(x(108), 530, x(92), 510, x(70), 500); p.closePath(); }, voll(arme), 11, gr));
  teil(g, (p) => { p.moveTo(252, 384); p.bezierCurveTo(206, 430, 194, 520, 200, 590); p.bezierCurveTo(206, 672, 264, 698, 320, 698); p.bezierCurveTo(376, 698, 434, 672, 440, 590); p.bezierCurveTo(446, 520, 434, 430, 388, 384); p.closePath(); }, voll(fell), 11, gr);
  g.save(); g.fillStyle = bauch; g.globalAlpha = .9; g.beginPath(); g.ellipse(320, 578, 78, 92, 0, 0, 7); g.fill(); g.restore();
}
const falte = (g, d) => { g.save(); g.lineCap = "round"; g.lineWidth = 6; g.strokeStyle = "rgba(60,14,30,.30)"; g.stroke(new Path2D(d)); g.restore(); };
const naht = (g, d) => { g.save(); g.lineCap = "round"; g.setLineDash([12, 10]); g.lineWidth = 4; g.strokeStyle = "rgba(255,250,230,.9)"; g.stroke(new Path2D(d)); g.restore(); };
const wellen = (p, links, rechts, y, n = 6) => { const b = (rechts - links) / n; for (let i = n; i > 0; i--) p.quadraticCurveTo(links + (i - .5) * b, y + 26, links + (i - 1) * b, y); };

/** Pulli oder Kleid für den Plüschkörper */
function oberteil(g, id, stoff) {
  const m = stoffMuster(stoff), gr = [B, H];
  spiegelt((x) => teil(g, (p) => { p.moveTo(x(70), 392); p.bezierCurveTo(x(132), 412, x(182), 480, x(198), 534); p.quadraticCurveTo(x(160), 570, x(106), 562); p.quadraticCurveTo(x(100), 520, x(70), 500); p.closePath(); }, m, 11, gr));
  const kleid = id === "kleid";
  teil(g, (p) => {
    p.moveTo(246, 382); p.quadraticCurveTo(320, 436, 394, 382); p.bezierCurveTo(432, 408, 444, 470, 446, 520);
    if (kleid) { p.quadraticCurveTo(470, 590, 520, 648); wellen(p, 120, 520, 648); p.quadraticCurveTo(170, 590, 194, 520); } else { p.lineTo(450, 616); p.quadraticCurveTo(320, 652, 190, 616); p.lineTo(194, 520); }
    p.bezierCurveTo(196, 470, 208, 408, 246, 382); p.closePath();
  }, m, 11, gr);
  if (kleid) { falte(g, "M244 566Q220 610 208 646M320 570V650M396 566Q420 610 432 646"); teil(g, (p) => p.roundRect(194, 524, 252, 30, 14), () => beifarbe(stoff), 7, gr); } else { falte(g, "M212 520Q222 556 212 596M428 520Q418 556 428 596M320 600V624"); naht(g, "M204 604Q320 636 436 604"); }
}

/** Ganzes Tier: Stoff nur innerhalb seines Umrisses, die gezeichnete Kontur bleibt stehen */
function inForm(g, f, tier, stoff, id) {
  const u = 5.6, s = leinwand(), t = s.getContext("2d"), gr = [B, H];
  const feld = (p, form) => { const q = new Path2D(); form(q); p.addPath(q, new DOMMatrix([u, 0, 0, u, 40, 100])); };
  const zeichneTeil = (ziel, form) => { const q = new Path2D(); feld(q, form); teil(ziel, q, stoffMuster(stoff), 9, gr); };
  zeichneTeil(t, f.pulli);
  t.globalCompositeOperation = "destination-in";
  for (let i = 0; i < 8; i++) zeichen(t, tier, 320 + Math.cos(i * Math.PI / 4) * 14, 380 + Math.sin(i * Math.PI / 4) * 14, 100 * u);
  g.drawImage(s, 0, 0); s.width = s.height = 0;
  if (id === "kleid" && f.rock) {
    const [x, oben, a, b, unten] = f.rock;
    zeichneTeil(g, (p) => { p.moveTo(x - a, oben); p.quadraticCurveTo(x, oben + 5, x + a, oben); p.quadraticCurveTo(x + (a + b) / 2, (oben + unten) / 2, x + b, unten); const br = 2 * b / 6; for (let i = 6; i > 0; i--) p.quadraticCurveTo(x - b + (i - .5) * br, unten + 5, x - b + (i - 1) * br, unten); p.quadraticCurveTo(x - (a + b) / 2, (oben + unten) / 2, x - a, oben); p.closePath(); });
  }
}

/** Kunde mit seinem neuen Stück. id = Schnitt, bild = genähtes Stück (512 × 512), stoff = Stoff dazu. Rückgabe: Leinwand 640 × 850 */
export async function anziehen(tier, id, bild, stoff) {
  await motiveDa(tier);
  const c = leinwand(), g = c.getContext("2d"), f = FIGUREN[tier] || FIGUREN["🐻"], ganz = !f.koerper, u = ganz ? 5.6 : 3.7, ox = ganz ? 40 : 135, oy = ganz ? 100 : 48, hut = HUT.includes(id);
  g.translate(0, OBEN);                                             /* Platz für hohe Hüte */
  const punkt = (x, y) => [ox + x * u, oy + y * u];
  g.lineJoin = g.lineCap = "round";
  const [hx, hy, hw, hg] = f.hals || [50, 0, 0, 0], hals = ganz ? punkt(hx, hy) : [320, 398], gross = ganz ? hg : 1.02;
  if (id === "umhang") { const h = ganz ? (665 - hals[1]) / 320 : gross, w = ganz ? gross * 1.08 : gross; g.drawImage(bild, hals[0] - 256 * w, hals[1] - 176 * h, 512 * w, 512 * h); }     /* reicht bis zu den Füßen */
  if (id === "fluegel") { const w = ganz ? gross * 1.12 : 1.18; g.drawImage(bild, hals[0] - 256 * w, hals[1] + (ganz ? 40 : 60) - 262 * w, 512 * w, 512 * w); }
  if (!ganz) { koerper(g, f.koerper); if (id === "shirt" || id === "kleid") oberteil(g, id, stoff); }
  if (id === "umhang" && !ganz) kragen(g, hals, 72, bild);
  g.save();
  if (f.kopf || (hut && f.hutAb)) { g.beginPath(); (f.kopf || [[-20, -20], [120, -20], [120, 120], [-20, 120]]).forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](...punkt(x, hut && f.hutAb ? Math.max(y, f.hutAb) : y))); g.closePath(); g.clip(); }
  zeichen(g, tier, ...punkt(50, 50), 100 * u);
  g.restore();
  if (ganz && (id === "shirt" || id === "kleid")) inForm(g, f, tier, stoff, id);
  if (id === "umhang" && ganz) kragen(g, hals, hw * u, bild);
  if (hut) { const [x, y, breit, winkel = 0] = f.hut, w = breit * u / 324; g.save(); g.translate(...punkt(x, y)); g.rotate(winkel * Math.PI / 180); g.drawImage(bild, -256 * w, -178 * w, 512 * w, 512 * w); g.restore(); }
  return c;
}
/** Band des Umhangs vor dem Hals, mit goldener Spange */
function kragen(g, [x, y], w, bild) {
  const farbe = beifarbe(bild), tief = Math.min(34, w * .4);
  for (const [b, f] of [[30, TINTE], [16, farbe]]) { g.lineWidth = b; g.strokeStyle = f; g.beginPath(); g.moveTo(x - w, y); g.quadraticCurveTo(x, y + tief * 2, x + w, y); g.stroke(); }
  g.beginPath(); g.arc(x, y + tief, 17, 0, 7); g.fillStyle = "#ffd046"; g.fill(); g.lineWidth = 7; g.strokeStyle = TINTE; g.stroke();
}
