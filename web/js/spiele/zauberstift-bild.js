/* FernsehFranzi 10.0 - Der Zauberstift: wie Boden, Linien, Tür und alles andere aussehen. Benutzt vom Spiel und von der Werkstatt. */
import { zeichen } from "./spielgrafik.js";
import { B, H, R, WELTEN } from "./zauberstift-welt.js";

export const TINTE = "#4a1808";
const MOTIVE = [["🌼", "🌷", "🍄", "🌿"], ["🐚", "🪸", "🐚", "🌿"], ["🍄", "🪨", "🪨", "🍄"], ["🪨", "🪨", "🚩", "🪨"], ["☁", "🌸", "☁", "🌼"], ["🎈", "🥁", "🎪", "🎈"], ["🌿", "🌺", "🍄", "🌴"], ["❄", "⛄", "🌲", "❄"]];
export const WIRBEL = [["#b06af0", "#5a1fa0"], ["#ffb84a", "#c8500a"], ["#4ad0c0", "#0a6a78"]];

/* ------------------------------------------------------------------ Zeichnen */
export function strich(g, stift, p, blass = false) {
  if (p.length < 2) return;
  const weg = () => { g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); };
  g.save(); g.lineCap = g.lineJoin = "round"; g.globalAlpha = blass ? 0.45 : 1;
  const zug = (farbe, breite, dash = []) => { weg(); g.setLineDash(dash); g.strokeStyle = farbe; g.lineWidth = breite; g.stroke(); };
  if (stift === "holz") {
    zug(TINTE, 24); zug("#b87438", 15); g.translate(0, -3); zug("#e0a662", 6); g.translate(0, 3); zug("#8a4f22", 13, [3, 44]);
  } else if (stift === "gummi") {
    zug(TINTE, 24); zug("#f0569a", 15); g.translate(0, -3); zug("#ffb3d4", 5); g.translate(0, 3); zug("#fff", 6, [1, 26]);
  } else {
    zug(TINTE, 15); zug("#d8a54e", 9); zug("#fff0c0", 4, [7, 9]);
    const [ex, ey] = p[p.length - 1], [vx, vy] = p[Math.max(0, p.length - 4)], w = Math.atan2(ey - vy, ex - vx);
    g.setLineDash([]); g.save(); g.translate(ex, ey); g.rotate(w); g.beginPath(); g.moveTo(26, 0); g.lineTo(-10, -20); g.lineTo(-10, 20); g.closePath();
    g.fillStyle = "#ffd046"; g.fill(); g.strokeStyle = TINTE; g.lineWidth = 6; g.stroke(); g.restore();
    g.beginPath(); g.arc(p[0][0], p[0][1], 15, 0, 7); g.fillStyle = "#ffd046"; g.fill(); g.lineWidth = 6; g.strokeStyle = TINTE; g.stroke();
  }
  g.restore();
}

export function kasten(g, [x, y, b, h], welt, rnd, nr, frei) {
  const [erde, decke] = welt.boden, unten = y + h >= H, links = x <= 0, rechts = x + b >= B, e = 20;
  const X = links ? -30 : x, X2 = rechts ? B + 30 : x + b, Y2 = unten ? H + 30 : y + h;
  const umriss = () => { g.beginPath(); g.roundRect(X, y, X2 - X, Y2 - y, e); };
  g.save(); umriss(); g.save(); g.clip();
  const v = g.createLinearGradient(0, y, 0, Math.max(y + 260, Y2)); v.addColorStop(0, erde); v.addColorStop(1, "#2c1610");
  g.fillStyle = v; g.fillRect(X, y, X2 - X, Y2 - y);
  for (let i = 0; i < (X2 - X) * (Y2 - y) / 9000; i++) {                                 /* Steinchen in der Erde */
    const sx = X + rnd() * (X2 - X), sy = y + 46 + rnd() * (Y2 - y), r = 4 + rnd() * 9;
    g.fillStyle = "rgba(255,240,210,.14)"; g.beginPath(); g.ellipse(sx, sy, r * 1.4, r, 0, 0, 7); g.fill();
    g.fillStyle = "rgba(30,10,10,.16)"; g.beginPath(); g.ellipse(sx + 3, sy + 4, r * 1.3, r * 0.8, 0, 0, 7); g.fill();
  }
  if (h > 34) {                                                                           /* Rasen, Sand, Kristallstaub: gewellte Kante */
    const kante = (tiefe) => { g.beginPath(); g.moveTo(X, y - 5); g.lineTo(X, y + tiefe); for (let q = X; q < X2; q += 34) g.quadraticCurveTo(q + 17, y + tiefe + 20, q + 34, y + tiefe); g.lineTo(X2, y - 5); g.closePath(); };
    kante(26); g.fillStyle = "rgba(20,8,8,.35)"; g.fill(); kante(18); g.fillStyle = decke; g.fill();
    g.fillStyle = "rgba(255,255,235,.42)"; g.fillRect(X, y, X2 - X, 7);
  }
  g.restore(); umriss(); g.strokeStyle = TINTE; g.lineWidth = 7; g.stroke(); g.restore();
  if (b > 150 && y < 860 && y > 60) {
    const motive = MOTIVE[WELTEN.indexOf(welt)], stellen = Math.min(3, Math.floor(b / 190));
    for (let i = 0; i < stellen; i++) { const px = 46 + rnd() * 26, mx = x + (i + 0.35 + rnd() * 0.4) * b / stellen; if (frei(mx, y)) zeichen(g, motive[(nr + i) % motive.length], mx, y - px * 0.4, px); }
  }
}
export function stacheln(g, [x, y, b, h], welt) {
  const farben = [["#3f8a4a", "#8fd07a"], ["#6a3a8a", "#c08ae0"], ["#3a8ab0", "#a8ecff"], ["#8a4a3a", "#ffb08a"], ["#5a7ad0", "#dce8ff"], ["#8a2030", "#ff9a8a"], ["#2f6e34", "#b4e86a"], ["#4a8ac8", "#eaf8ff"]][WELTEN.indexOf(welt)];
  const hoch = h > b, n = Math.max(1, Math.round((hoch ? h : b) / 44)), s = (hoch ? h : b) / n;      /* gezeichnet etwas größer als die Stelle, die piekst */
  g.save(); g.lineJoin = "round"; g.lineWidth = 5; g.strokeStyle = TINTE;
  for (let i = 0; i < n; i++) {
    const m = (i + 0.5) * s, lang = i % 2 ? 8 : 18;
    g.beginPath();
    if (hoch) { g.moveTo(x + b, y + m - s / 2); g.lineTo(x - lang, y + m); g.lineTo(x + b, y + m + s / 2); } else { g.moveTo(x + m - s / 2, y + h); g.lineTo(x + m, y - lang); g.lineTo(x + m + s / 2, y + h); }
    g.closePath(); const v = g.createLinearGradient(x, y, hoch ? x + b : x, hoch ? y : y + h); v.addColorStop(0, farben[1]); v.addColorStop(1, farben[0]); g.fillStyle = v; g.fill(); g.stroke();
  }
  g.restore();
}
export function nebel(g, f, rnd) {
  g.save(); g.beginPath(); g.roundRect(f[0], f[1], f[2], f[3], 60); g.fillStyle = "rgba(196,178,240,.30)"; g.fill(); g.setLineDash([4, 26]); g.lineCap = "round"; g.lineWidth = 7; g.strokeStyle = "rgba(240,232,255,.8)"; g.stroke();
  g.globalAlpha = 0.42; for (let i = 0; i < f[2] * f[3] / 26000; i++) zeichen(g, "☁", f[0] + 60 + rnd() * (f[2] - 120), f[1] + 60 + rnd() * (f[3] - 120), 90 + rnd() * 50);
  g.restore();
}
/** Wirbel-Portal: zwei Enden in derselben Farbe */
export function wirbel(g, x, y, [hell, dunkel]) {
  g.save(); g.translate(x, y); g.scale(0.82, 1.08);
  const v = g.createRadialGradient(0, 0, 4, 0, 0, 62); v.addColorStop(0, "#ffffff"); v.addColorStop(0.3, hell); v.addColorStop(1, dunkel);
  g.beginPath(); g.arc(0, 0, 60, 0, 7); g.fillStyle = v; g.fill(); g.lineWidth = 8; g.strokeStyle = TINTE; g.stroke();
  g.lineCap = "round"; g.lineWidth = 7; g.strokeStyle = "rgba(255,255,255,.75)";
  for (const w of [0, 2.09, 4.19]) { g.beginPath(); for (let i = 0; i <= 14; i++) { const a = w + i * 0.17, r = 12 + i * 2.9; g.lineTo(Math.cos(a) * r, Math.sin(a) * r); } g.stroke(); }
  g.beginPath(); g.arc(0, 0, 49, -2.6, -1.7); g.lineWidth = 6; g.strokeStyle = "rgba(255,255,255,.9)"; g.stroke(); g.restore();
}
/** Zirkuskanone: zeigt dorthin, wohin sie schießt */
export function kanone(g, [x, y, vx, vy]) {
  const w = Math.atan2(vy, vx);
  g.save(); g.translate(x, y); g.lineJoin = "round"; g.strokeStyle = TINTE; g.lineWidth = 7;
  g.save(); g.setLineDash([3, 20]); g.lineCap = "round"; g.lineWidth = 8; g.strokeStyle = "rgba(255,240,170,.9)"; g.beginPath(); for (let t = 0.12; t < 0.5; t += 0.04) g.lineTo(vx * t, vy * t + 900 * t * t); g.stroke(); g.restore();
  g.save(); g.rotate(w); g.beginPath(); g.moveTo(-50, -34); g.quadraticCurveTo(-74, 0, -50, 34); g.lineTo(66, 44); g.lineTo(66, -44); g.closePath();
  const v = g.createLinearGradient(0, -44, 0, 44); v.addColorStop(0, "#ff8a7a"); v.addColorStop(0.5, "#e23b2e"); v.addColorStop(1, "#8a1a20"); g.fillStyle = v; g.fill(); g.stroke();
  g.fillStyle = "#ffd046"; for (const [a, b] of [[-26, 12], [52, 18]]) { g.beginPath(); g.roundRect(a, -46, b, 92, 5); g.fill(); g.stroke(); } g.restore();
  g.beginPath(); g.arc(-6, 40, 32, 0, 7); g.fillStyle = "#ffd046"; g.fill(); g.stroke(); g.beginPath(); g.arc(-6, 40, 11, 0, 7); g.fillStyle = "#c8841a"; g.fill(); g.lineWidth = 5; g.stroke();
  g.restore();
}
export function tuer(g, [x, y], offen) {
  g.save(); g.translate(x, y + R); const s = 1.05; g.scale(s, s);
  const w = g.createRadialGradient(0, -60, 10, 0, -60, 120); w.addColorStop(0, offen ? "rgba(255,240,150,.95)" : "rgba(255,255,255,.25)"); w.addColorStop(1, "rgba(255,240,150,0)"); g.fillStyle = w; g.fillRect(-130, -190, 260, 230);
  const bogen = (b, h) => { g.beginPath(); g.moveTo(-b, 0); g.lineTo(-b, -h + b); g.arc(0, -h + b, b, Math.PI, 0); g.lineTo(b, 0); g.closePath(); };
  g.lineWidth = 6; g.strokeStyle = TINTE; g.lineJoin = "round"; bogen(50, 132); g.fillStyle = "#d9b27c"; g.fill(); g.stroke();
  bogen(36, 116); const v = g.createLinearGradient(-36, 0, 36, 0); if (offen) { v.addColorStop(0, "#fff6c0"); v.addColorStop(1, "#ffd046"); } else { v.addColorStop(0, "#c0503a"); v.addColorStop(1, "#8a2f28"); } g.fillStyle = v; g.fill(); g.stroke();
  if (!offen) { g.beginPath(); g.arc(20, -50, 6, 0, 7); g.fillStyle = "#ffd046"; g.fill(); g.lineWidth = 3; g.stroke(); zeichen(g, "🔒", 0, -78, 46); } else zeichen(g, "⭐", 0, -62, 46);
  g.restore();
}
/** Eisfläche oben auf einem Block: Hier wird Franzi schnell */
export function eis(g, [x, y, b]) {
  g.save(); g.beginPath(); g.roundRect(x, y - 4, b, 30, 10); const v = g.createLinearGradient(0, y - 4, 0, y + 26); v.addColorStop(0, "#f4fdff"); v.addColorStop(1, "#7ec8f4"); g.fillStyle = v; g.fill();
  for (let q = x + 14; q < x + b - 20; q += 38) { const l = 14 + (q * 7 % 17); g.beginPath(); g.moveTo(q, y + 22); g.lineTo(q + 9, y + 24 + l); g.lineTo(q + 18, y + 22); g.closePath(); g.fillStyle = "#a8dcfa"; g.fill(); g.strokeStyle = TINTE; g.lineWidth = 4; g.stroke(); }
  g.beginPath(); g.roundRect(x, y - 4, b, 28, 10); g.fillStyle = v; g.fill(); g.strokeStyle = TINTE; g.lineWidth = 6; g.stroke();
  g.strokeStyle = "#fff"; g.lineWidth = 5; g.lineCap = "round"; g.beginPath(); for (let q = x + 26; q < x + b - 50; q += 110) { g.moveTo(q, y + 7); g.lineTo(q + 42, y + 7); } g.stroke(); g.restore();
}
/** Schalter: großer Knopf, rot = Tor zu, grün = Tor offen */
export function schalter(g, [x, y], an) {
  g.save(); g.translate(x, y); g.lineWidth = 6; g.strokeStyle = TINTE;
  g.beginPath(); g.arc(0, 0, 42, 0, 7); g.fillStyle = "#8a93ac"; g.fill(); g.stroke();
  const v = g.createRadialGradient(-10, -12, 3, 0, 0, 32); v.addColorStop(0, an ? "#e2ffc8" : "#ffc8b8"); v.addColorStop(0.5, an ? "#6cc83c" : "#f0483a"); v.addColorStop(1, an ? "#2f7a1e" : "#a01a20");
  g.beginPath(); g.arc(0, an ? 2 : -3, 29, 0, 7); g.fillStyle = v; g.fill(); g.stroke();
  g.strokeStyle = "#fff"; g.lineWidth = 6; g.lineCap = g.lineJoin = "round"; g.beginPath(); if (an) { g.moveTo(-11, 3); g.lineTo(-3, 11); g.lineTo(12, -7); } else { g.moveTo(0, -14); g.lineTo(0, 2); g.moveTo(0, 9); g.lineTo(0, 10); } g.stroke(); g.restore();
}
/** Gittertor: verschwindet im Boden, sobald der Schalter gedrückt ist */
export function tor(g, [x, y, b, h], offen) {
  g.save(); g.lineWidth = 6; g.strokeStyle = TINTE; g.lineJoin = "round";
  if (offen) { g.beginPath(); g.roundRect(x - 4, y + h - 12, b + 8, 14, 5); g.fillStyle = "#8a93ac"; g.fill(); g.stroke(); g.restore(); return; }
  const n = Math.max(2, Math.round(b / 26)), s = b / n;
  for (let i = 0; i < n; i++) { g.beginPath(); g.roundRect(x + i * s + 2, y, s - 4, h, 6); const v = g.createLinearGradient(x + i * s, 0, x + (i + 1) * s, 0); v.addColorStop(0, "#ffe08a"); v.addColorStop(1, "#d08a1e"); g.fillStyle = v; g.fill(); g.stroke(); }
  for (let q = y + 20; q < y + h - 20; q += 90) { g.beginPath(); g.roundRect(x - 6, q, b + 12, 18, 6); g.fillStyle = "#f0483a"; g.fill(); g.stroke(); }
  g.restore();
}
