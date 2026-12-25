/* FernsehFranzi 8.0.149 – Strecken für das RC-Wettrennen (ohne DOM, damit der Test sie unter node prüfen kann).
 *
 * Spielfeld 16 × 9 Einheiten (passt auf 16:9). Jede Strecke ist ein geschlossener Catmull-Rom-Bogen durch ein paar
 * Stützpunkte, gleichmäßig abgetastet. Vier Kontrollpunkte müssen der Reihe nach durchfahren werden, sonst zählt die
 * Runde nicht (Abkürzen über die Wiese bringt nichts). Deko (Bäume, Reifenstapel) steht immer neben der Straße.
 */
export const FELD_B = 16, FELD_H = 9, BREITE = 1.25, VMAX = 3.8, AUTO_R = 0.27;

export const STRECKEN = [
  { name: "Bohne", punkte: [[3, 2], [8, 1.6], [13, 2], [14.6, 4.5], [13, 7], [8, 7.4], [3, 7], [1.4, 4.5]] },
  { name: "Schlange", punkte: [[2, 1.8], [6, 1.6], [8, 3.6], [10, 1.6], [14, 1.8], [14.5, 5], [12.5, 7.4], [9.5, 6.4], [6.5, 7.4], [2.5, 7.3], [1.5, 4.5]] },
  { name: "Haken", punkte: [[2, 2], [7, 1.5], [9.5, 3.2], [12, 1.5], [14.5, 2.5], [14.2, 6], [11, 7.5], [10, 5.6], [7, 5.4], [5.5, 7.5], [2, 7], [3.4, 4.5]] },
];

function zufall(saat) {
  let a = saat >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function catmull(p0, p1, p2, p3, t) {
  const t2 = t * t, t3 = t2 * t;
  return [0, 1].map((k) => 0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3));
}

/** Abstand Punkt–Strecke (für Deko und „auf der Straße?“) */
function abstandZurLinie(px, py, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], l2 = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l2));
  return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy);
}

export function baueStrecke(nr) {
  const s = STRECKEN[((nr % STRECKEN.length) + STRECKEN.length) % STRECKEN.length];
  const P = s.punkte, n = P.length, roh = [];
  for (let i = 0; i < n; i++) {
    for (let k = 0; k < 24; k++) roh.push(catmull(P[(i - 1 + n) % n], P[i], P[(i + 1) % n], P[(i + 2) % n], k / 24));
  }
  /* gleichmäßig abtasten (alle 0,2 Einheiten) - so ist der Index ein Maß für den Fortschritt */
  const summe = [0];
  for (let i = 1; i <= roh.length; i++) {
    const a = roh[i - 1], b = roh[i % roh.length];
    summe.push(summe[i - 1] + Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  const gesamt = summe[roh.length], anzahl = Math.round(gesamt / 0.2), punkte = [];
  for (let k = 0, i = 0; k < anzahl; k++) {
    const ziel = (k * gesamt) / anzahl;
    while (summe[i + 1] < ziel) i++;
    const a = roh[i], b = roh[(i + 1) % roh.length], t = (ziel - summe[i]) / ((summe[i + 1] - summe[i]) || 1);
    punkte.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]);
  }
  const N = punkte.length;
  const richtung = punkte.map((p, i) => {
    const v = punkte[(i + 1) % N], h = punkte[(i - 1 + N) % N];
    return Math.atan2(v[1] - h[1], v[0] - h[0]);
  });
  const kontrolle = [0, 1, 2, 3].map((k) => Math.floor((k * N) / 4));

  /* Deko aus einer festen Saat je Strecke: neben der Straße, nicht am Rand */
  const z = zufall(1000 + nr), deko = [];
  for (let versuch = 0; versuch < 600 && deko.length < 16; versuch++) {
    const x = 0.6 + z() * (FELD_B - 1.2), y = 0.6 + z() * (FELD_H - 1.2);
    const nah = naechster({ punkte, N }, x, y).abstand;
    if (nah < BREITE * 0.95 || deko.some((d) => Math.hypot(d.x - x, d.y - y) < 0.9)) continue;
    deko.push({ x, y, art: nah < BREITE * 1.4 && z() < 0.7 ? "reifen" : "baum", groesse: 0.55 + z() * 0.3 });
  }
  return { nr, name: s.name, punkte, N, richtung, kontrolle, deko, laenge: gesamt };
}

/** Nächster Punkt der Mittellinie: {index, abstand}. `um` (Index) sucht nur in der Nähe - schnell und eindeutig, wenn sich
 *  zwei Streckenteile nahe kommen. */
export function naechster(strecke, x, y, um = null) {
  const { punkte, N } = strecke;
  let best = 0, bestD = Infinity;
  const pruefe = (i) => {
    const a = punkte[i], b = punkte[(i + 1) % N], d = abstandZurLinie(x, y, a, b);
    if (d < bestD) { bestD = d; best = i; }
  };
  if (um === null) for (let i = 0; i < N; i++) pruefe(i);
  else for (let k = -25; k <= 25; k++) pruefe((um + k + N) % N);
  return { index: best, abstand: bestD };
}

/** Startaufstellung: zwei nebeneinander, Reihen nach hinten versetzt, alle hinter der Linie in Fahrtrichtung. */
export function startplaetze(strecke, anzahl) {
  const plaetze = [];
  for (let i = 0; i < anzahl; i++) {
    const reihe = Math.floor(i / 2), seite = i % 2 ? 1 : -1;
    const idx = (strecke.N - 3 - reihe * 4 + strecke.N) % strecke.N;
    const [x, y] = strecke.punkte[idx], w = strecke.richtung[idx];
    plaetze.push({ x: x + Math.cos(w + Math.PI / 2) * seite * BREITE * 0.22, y: y + Math.sin(w + Math.PI / 2) * seite * BREITE * 0.22, w, index: idx });
  }
  return plaetze;
}

const winkelDiff = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

/** Ein Takt Fahrphysik für Auto `a` ({x, y, w, v, index}). lenkung = [x, y] je -1..1 oder null (darf nicht fahren).
 *  stufe 1 „Einfach“: fährt dahin, wohin man neigt (Neigung = Gas). stufe 2 „Profi“: x lenkt, Gas automatisch, y > 0,4
 *  (nach hinten gekippt) bremst. Wiese halbiert, Rand und Deko bremsen. Rückgabe {dreh, stoss}. */
export function fahrSchritt(a, lenkung, stufe, strecke, dt) {
  const [lx, ly] = lenkung || [0, 0];
  let vZiel = 0, dreh = 0, stoss = false;
  if (stufe === 1) {
    const staerke = Math.min(1, Math.hypot(lx, ly) * 1.3);
    if (staerke > 0.2) {
      const d = winkelDiff(a.w, Math.atan2(ly, lx));
      dreh = Math.max(-3.4 * dt, Math.min(3.4 * dt, d));
      vZiel = VMAX * staerke * (Math.abs(d) > 2.2 ? 0.35 : 1);
    }
  } else if (lenkung) {
    dreh = lx * 2.7 * dt * Math.min(1, 0.35 + a.v / 2.5);
    vZiel = VMAX * (ly > 0.4 ? 0.3 : 1);
  }
  a.w += dreh;
  let nah = naechster(strecke, a.x, a.y, a.index ?? null);
  if (nah.abstand > BREITE * 1.5) nah = naechster(strecke, a.x, a.y);           /* weit über die Wiese: ganz suchen */
  a.index = nah.index;
  a.wiese = nah.abstand > BREITE / 2;
  if (a.wiese) vZiel *= 0.45;
  a.v += (vZiel - a.v) * Math.min(1, dt * (vZiel > a.v ? 1.5 : 3.2));
  a.x += Math.cos(a.w) * a.v * dt;
  a.y += Math.sin(a.w) * a.v * dt;
  const R = AUTO_R;
  if (a.x < R || a.x > FELD_B - R || a.y < R || a.y > FELD_H - R) {
    a.x = Math.max(R, Math.min(FELD_B - R, a.x)); a.y = Math.max(R, Math.min(FELD_H - R, a.y)); a.v *= 0.4; stoss = true;
  }
  for (const d of strecke.deko) {
    const r = d.groesse * 0.42 + R, dx = a.x - d.x, dy = a.y - d.y, ab = Math.hypot(dx, dy);
    if (ab < r && ab > 1e-6) { a.x = d.x + (dx / ab) * r; a.y = d.y + (dy / ab) * r; a.v *= 0.5; stoss = true; }
  }
  return { dreh, stoss };
}

/** Kontrollpunkte der Reihe nach (Punkt 0 = Ziellinie). Auto braucht {index, runde, naechsteKontrolle}.
 *  Rückgabe "runde" (neue Runde begonnen), "ziel" (letzte Runde fertig) oder null. */
export function kontrollpunkt(a, strecke, runden) {
  const ziel = strecke.kontrolle[a.naechsteKontrolle % 4];
  const abstand = Math.min(Math.abs(a.index - ziel), strecke.N - Math.abs(a.index - ziel));
  if (abstand >= 4) return null;
  a.naechsteKontrolle += 1;
  if ((a.naechsteKontrolle - 1) % 4 !== 0) return null;
  a.runde += 1;
  return a.runde > runden ? "ziel" : "runde";
}
