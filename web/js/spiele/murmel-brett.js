/* FernsehFranzi 8.0.148 – Labyrinthbau für das Murmel-Labyrinth: aus der Saat des Servers entsteht auf jedem Gerät dasselbe
 * Brett. Ohne DOM, damit der Test es unter node prüfen kann (tests/test_murmel_labyrinth.py). */
export const ZELLEN_B = 12, ZELLEN_H = 7;            // Zellen → Gitter 25 × 15 (passt gut auf 16:9)
const RICHTUNGEN = [[1, 0], [-1, 0], [0, 1], [0, -1]];

/** Zufallszahlen aus einer Saat (mulberry32) - Fernseher und Test bekommen dasselbe Labyrinth. */
export function zufall(saat) {
  let a = saat >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function wegSuchen(g, start, ziel) {
  const H = g.length, W = g[0].length, vor = new Map([[start.join(","), null]]), schlange = [start];
  while (schlange.length) {
    const [x, y] = schlange.shift();
    if (x === ziel[0] && y === ziel[1]) break;
    for (const [dx, dy] of RICHTUNGEN) {
      const nx = x + dx, ny = y + dy, k = nx + "," + ny;
      if (nx >= 0 && ny >= 0 && nx < W && ny < H && g[ny][nx] === 0 && !vor.has(k)) { vor.set(k, [x, y]); schlange.push([nx, ny]); }
    }
  }
  const weg = new Set();
  for (let p = ziel; p; p = vor.get(p.join(","))) weg.add(p.join(","));
  return vor.has(ziel.join(",")) ? weg : null;
}

/** Labyrinth aus der Saat: g[y][x] 1 = Wand, 0 = Gang. Start oben links, Ziel unten rechts. Ein paar zusätzliche Durchgänge
 *  machen es weniger frustrierend. Löcher (Stufe 2) und Sterne liegen nie auf dem kürzesten Weg - das Ziel ist immer ohne
 *  Loch erreichbar. */
export function baueBrett(saat, stufe_ = 1, sterneAnzahl = 3) {
  const z = zufall(saat), W = ZELLEN_B * 2 + 1, H = ZELLEN_H * 2 + 1;
  const g = Array.from({ length: H }, () => Array(W).fill(1));
  const besucht = new Set(["0,0"]), stapel = [[0, 0]];
  g[1][1] = 0;
  while (stapel.length) {
    const [cx, cy] = stapel[stapel.length - 1];
    const frei = RICHTUNGEN.map(([dx, dy]) => [cx + dx, cy + dy])
      .filter(([x, y]) => x >= 0 && y >= 0 && x < ZELLEN_B && y < ZELLEN_H && !besucht.has(x + "," + y));
    if (!frei.length) { stapel.pop(); continue; }
    const [nx, ny] = frei[Math.floor(z() * frei.length)];
    g[cy + ny + 1][cx + nx + 1] = 0;                   /* Wand zwischen (cx,cy) und (nx,ny) */
    g[ny * 2 + 1][nx * 2 + 1] = 0;
    besucht.add(nx + "," + ny);
    stapel.push([nx, ny]);
  }
  const extra = Math.round(ZELLEN_B * ZELLEN_H * 0.08);
  for (let i = 0, offen = 0; i < 400 && offen < extra; i++) {
    const x = 1 + Math.floor(z() * (W - 2)), y = 1 + Math.floor(z() * (H - 2));
    if (g[y][x] !== 1 || (x % 2) === (y % 2)) continue;   /* nur Wände zwischen zwei Zellen */
    const waag = x % 2 === 0;
    if (waag ? g[y][x - 1] === 0 && g[y][x + 1] === 0 : g[y - 1][x] === 0 && g[y + 1][x] === 0) { g[y][x] = 0; offen++; }
  }
  const start = [1, 1], ziel = [W - 2, H - 2];
  const weg = wegSuchen(g, start, ziel);
  const nah = (x, y, p, n) => Math.abs(x - p[0]) + Math.abs(y - p[1]) < n;
  const plaetze = [];
  for (let y = 1; y < H - 1; y += 2) for (let x = 1; x < W - 1; x += 2) {
    if (g[y][x] === 0 && !weg.has(x + "," + y) && !nah(x, y, start, 4) && !nah(x, y, ziel, 3)) plaetze.push([x, y]);
  }
  for (let i = plaetze.length - 1; i > 0; i--) { const j = Math.floor(z() * (i + 1)); [plaetze[i], plaetze[j]] = [plaetze[j], plaetze[i]]; }
  const sterne = plaetze.splice(0, Math.min(sterneAnzahl, plaetze.length));
  const loecher = stufe_ === 2 ? plaetze.splice(0, Math.min(7, plaetze.length)) : [];
  return { g, W, H, start, ziel, weg, sterne, loecher };
}
