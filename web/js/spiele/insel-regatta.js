/* FernsehFranzi 10.0 - Inselreise: die Regatta. Sechs Strecken je Meer, von Boje zu Boje, gegen die Uhr und gegen das eigene Geisterboot.
 * Ohne Bild und Ton, auch in Node prüfbar. Start und Ziel liegen vor dem Hafen. Drei Sterne sind mit dem ersten Segel zu schaffen; ein besseres Segel hilft. */
export const NAH = 150, GEIST_TAKT = 0.5, MUENZEN = 6;
const S = { nah: [3200, 2480], fern: [3150, 2640] };
const roh = {
  nah: [
    ["Hafenrunde", "Zum Warmfahren einmal um den Hafen.", [[3650, 2330], [3680, 1850], [3200, 1700], [2740, 1850], [2740, 2330]]],
    ["Bananenkurve", "Um die Kokosinsel und zurück.", [[3700, 2050], [3700, 1300], [4200, 1180], [4550, 1560], [4150, 1860]]],
    ["Hasenhaken", "Im Zickzack wie ein Hase auf der Flucht.", [[2720, 2240], [2800, 1620], [2450, 1900], [2050, 1900], [2050, 1250], [2850, 1180], [3050, 1650], [2760, 2100]]],
    ["Die große Acht", "Links herum und rechts herum.", [[3560, 2700], [3920, 2480], [4320, 2820], [3950, 3200], [3520, 3000], [2900, 2640], [2260, 2480], [1860, 2800], [2250, 3140], [2680, 2900]]],
    ["Pilzfahrt", "Weit hinaus bis zum Pilzwald.", [[2700, 2480], [1700, 2350], [1050, 2450], [650, 2100], [1050, 1780], [1700, 1900], [2700, 2050]]],
    ["Kapitänsrunde", "Einmal um alles herum. Nur für Mutige!", [[3900, 2400], [4800, 2450], [5350, 1880], [4700, 1500], [4100, 1050], [3300, 1180], [2500, 1050], [1900, 1500], [1500, 2050], [1800, 2900], [2500, 3250], [3400, 3250], [3500, 2700]]],
  ],
  fern: [
    ["Krakenarm", "Acht Arme, acht Bojen.", [[3650, 2480], [3700, 2000], [3150, 1820], [2620, 2000], [2620, 2480]]],
    ["Fischzug", "Um den Fischmarkt herum.", [[3650, 2200], [3800, 1560], [4250, 1260], [4700, 1650], [4250, 2050]]],
    ["Seifenkiste", "Schlitterpartie um die Seifeninsel.", [[2700, 2750], [1950, 2850], [1850, 3250], [2300, 3560], [2760, 3200]]],
    ["Keksjagd", "Erst Kekse, dann Seife, dann heim.", [[3700, 2800], [4200, 2780], [4620, 3150], [4200, 3560], [3600, 3350], [2780, 3400], [2300, 2760], [2700, 2600]]],
    ["Tortenschlacht", "Hoch hinauf bis zum Tortenberg.", [[3700, 2300], [3560, 1400], [3750, 800], [3300, 1180], [2850, 800], [2700, 1400], [2580, 2150]]],
    ["Ozeankönig", "Die längste Strecke von allen!", [[3900, 2600], [4900, 2700], [5450, 2100], [4800, 1900], [3900, 1250], [3300, 1180], [2600, 1250], [1700, 1450], [950, 1900], [500, 2300], [1000, 2700], [1800, 2800], [2700, 3450], [3500, 3300], [3500, 2750]]],
  ],
};
export const STRECKEN = Object.fromEntries(Object.entries(roh).map(([meer, l]) => [meer, l.map(([name, satz, bojen], i) => ({ id: `${meer}-${i + 1}`, name, satz, start: S[meer], bojen: [...bojen, S[meer]] }))]));
export const ALLE = [...STRECKEN.nah, ...STRECKEN.fern];

/** So schnell fährt ein ruhiger Kapitän mit dem ersten Segel (dieselbe Bewegung wie im Spiel, ohne Hindernisse) */
const zeiten = new Map();
export function richtzeit(k, inseln) {
  if (zeiten.has(k.id)) return zeiten.get(k.id);
  let [x, y] = k.start, vx = 0, vy = 0, n = 0, t = 0; const dt = 1 / 60;
  for (; n < k.bojen.length && t < 400; t += dt) {
    let dx = k.bojen[n][0] - x, dy = k.bojen[n][1] - y; const a = Math.hypot(dx, dy) || 1; dx /= a; dy /= a;
    vx += (dx * 330 - vx) * 3.2 * dt; vy += (dy * 330 - vy) * 3.2 * dt; x += vx * dt; y += vy * dt;
    for (const i of inseln) { const ix = (x - i.x) / 262, iy = (y - i.y - 8) / 158, q = Math.hypot(ix, iy); if (q < 1) { x = i.x + ix / (q || 1) * 262; y = i.y + 8 + (q ? iy / q : 1) * 158; vx *= 0.9; vy *= 0.9; } }
    if (Math.hypot(k.bojen[n][0] - x, k.bojen[n][1] - y) < NAH) n++;
  }
  zeiten.set(k.id, t); return t;
}
/** Grenzen für drei und zwei Sterne; ankommen bringt immer einen */
export const grenzen = (k, inseln) => { const t = richtzeit(k, inseln); return [Math.ceil(t * 1.25), Math.ceil(t * 1.6)]; };
export const sterneFuer = (k, t, inseln) => { const [drei, zwei] = grenzen(k, inseln); return t <= drei ? 3 : t <= zwei ? 2 : 1; };
export const uhr = (t) => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0").replace(".", ",")}`;
export const dauer = (t) => (t < 60 ? `${t.toFixed(1).replace(".", ",")} Sekunden` : `${uhr(t)} Minuten`);
export const offen = (d, meer, i) => i === 0 || !!d.regatta?.[STRECKEN[meer][i - 1].id];
export const sterneAlle = (d) => Object.values(d.regatta || {}).reduce((s, r) => s + (r.s || 0), 0);

/** Ins Ziel gekommen: Bestzeit, Sterne und Münzen (für jeden neuen Stern). Rückgabe {sterne, bestzeit, muenzen} */
export function ankommen(d, k, t, weg, inseln) {
  const s = sterneFuer(k, t, inseln), alt = (d.regatta ||= {})[k.id], neue = Math.max(0, s - (alt?.s || 0)), best = !alt || t < alt.t;
  d.regatta[k.id] = { s: Math.max(s, alt?.s || 0), t: best ? Math.round(t * 10) / 10 : alt.t, w: best ? weg.slice(0, 400) : alt.w };
  d.muenzen += neue * MUENZEN;
  return { sterne: s, bestzeit: best && !!alt, muenzen: neue * MUENZEN };
}
/** Geisterboot: wo war die Bestfahrt zu dieser Zeit? weg = [x, y, x, y …] alle halbe Sekunde */
export function geistBei(weg, t) {
  const i = Math.floor(t / GEIST_TAKT), a = t / GEIST_TAKT - i; if (!weg || i * 2 + 3 >= weg.length) return null;
  return [weg[i * 2] + (weg[i * 2 + 2] - weg[i * 2]) * a, weg[i * 2 + 1] + (weg[i * 2 + 3] - weg[i * 2 + 1]) * a];
}
