/* FernsehFranzi 9.3 - die große Franzi mit beweglichen Gelenken auf einer Leinwand (Teile und Drehpunkte aus franzi-gross.js).
 * Der Rumpf mit Gesicht und Kleidung wird einmal vorgezeichnet; je Bild werden nur noch Rumpf, Arme und Beine gedreht kopiert. */
import { franziEbenen, franziKleidEbenen, FRANZI_MUND_MITTE_Y } from "../gemeinsam.js";
import { TEIL, PUNKT } from "../franzi-gross.js";
import { bildLaden } from "./abenteuer.js";

const RUHE = { al: [4, -8, -4], ar: [-4, 8, 4], bl: [0, 0, 0], br: [0, 0, 0], kopf: 0, neig: 0, x: 0, zehen: 0 };
const BODEN = 757, G = Math.PI / 180;
const dreh = ([x, y], [px, py], grad) => { const c = Math.cos(grad * G), s = Math.sin(grad * G), dx = x - px, dy = y - py; return [px + dx * c - dy * s, py + dx * s + dy * c]; };
/** Wie tief liegt der Knöchel bei dieser Beinstellung? */
function knoechel(seite, [a, b]) { const h = PUNKT[`oberschenkel-${seite}`], k = PUNKT[`unterschenkel-${seite}`]; return dreh(dreh(PUNKT[`fuss-${seite}`], k, b), h, a)[1]; }
/** Wo liegt die Hand bei dieser Armstellung? */
function handOrt(seite, [a, b, c]) { const o = PUNKT[`oberarm-${seite}`], u = PUNKT[`unterarm-${seite}`], h = PUNKT[`hand-${seite}`]; return dreh(dreh(dreh([h[0], h[1] + 60], h, c), u, b), o, a); }
const weich = (t) => (t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2);
const misch = (a, b, t) => (Array.isArray(a) ? a.map((x, i) => x + ((b?.[i] ?? 0) - x) * t) : a + (b - a) * t);
const ganz = (p) => Object.fromEntries(Object.entries(RUHE).map(([k, v]) => [k, p[k] ?? v]));

/** haltungen: Liste aus fit-daten.js; ms: Zeit seit Beginn -> eine Haltung samt hoch und vorn */
export function haltungBei(haltungen, ms, gleiten = true) {
  const n = haltungen.length, summe = haltungen.reduce((s, p) => s + p.ms, 0);
  let t = ms % summe, i = 0;
  while (t >= haltungen[i].ms) t -= haltungen[i++].ms;
  const ziel = haltungen[i], von = haltungen[(i + n - 1) % n], q = gleiten ? t / ziel.ms : 1, w = weich(Math.min(1, q)), a = ganz(von), b = ganz(ziel);
  const aus = Object.fromEntries(Object.keys(RUHE).map((k) => [k, misch(a[k], b[k], w)]));
  aus.hoch = gleiten && ziel.sprung ? ziel.sprung * 4 * q * (1 - q) : ziel.sprung && !gleiten ? ziel.sprung * .6 : 0;
  aus.vorn = (w < .5 ? von.vorn : ziel.vorn) || ""; aus.seil = haltungen[0].seil && gleiten ? (ms % summe) / summe - haltungen[0].seil + .5 : null;
  return aus;
}

export async function turner(stimmung = "froh") {
  const kleid = franziKleidEbenen(), bunt = kleid.farbe === "grau" ? "" : `-${kleid.farbe}`;
  const teile = Object.fromEntries(await Promise.all(Object.keys(TEIL).map(async (n) => [n, await bildLaden(`/bilder/franzi-v2/${n}${bunt}.png`)])));
  const rumpf = document.createElement("canvas"), hinten = kleid.hinten.length ? document.createElement("canvas") : null;
  rumpf.width = rumpf.height = 640; if (hinten) hinten.width = hinten.height = 640;
  const male = async (c, liste) => { const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; for (const { src, umdrehen } of liste) { const b = await bildLaden(src); if (!b) continue; g.save(); g.scale(640 / 512, 640 / 512); if (umdrehen) { g.translate(0, FRANZI_MUND_MITTE_Y * 2); g.scale(1, -1); } g.drawImage(b, 0, 0, 512, 512); g.restore(); } };
  await male(rumpf, [...franziEbenen(stimmung).filter((e) => !/\/arm-/.test(e.src) && !(kleid.ohneAntenne && /\/antenne-/.test(e.src))), ...kleid.vorn.map((src) => ({ src }))]);
  if (hinten) await male(hinten, kleid.hinten.map((src) => ({ src })));
  /** Zeichnet mit den Füßen auf (x, y); gross = Höhe der stehenden Figur in Einheiten von g */
  function zeichne(g, p, x, y, gross) {
    const f = gross / 700, teil = (n) => { const b = teile[n], [tx, ty, w, h] = TEIL[n]; if (b) g.drawImage(b, tx, ty, w, h); };
    const um = (n, grad, tun) => { const [px, py] = PUNKT[n]; g.save(); g.translate(px, py); g.rotate(grad * G); g.translate(-px, -py); tun(); g.restore(); };
    /* Liegt der Arm vor dem Bauch, bleibt der Oberarm hinter dem Gehäuse: nur Unterarm und Hand kommen nach vorn */
    const arm = (s, [a, b, c], oben, unten) => um(`oberarm-${s}`, a, () => { if (oben) teil(`oberarm-${s}`); if (unten) um(`unterarm-${s}`, b, () => { teil(`unterarm-${s}`); um(`hand-${s}`, c, () => teil(`hand-${s}`)); }); });
    const fuss = 16 * p.zehen, bein = (s, [a, b, c]) => um(`oberschenkel-${s}`, a, () => { um(`unterschenkel-${s}`, b, () => { teil(`unterschenkel-${s}`); um(`fuss-${s}`, c, () => teil(`fuss-${s}`)); }); teil(`oberschenkel-${s}`); });
    const tief = 695 - Math.max(knoechel("links", p.bl), knoechel("rechts", p.br)), arme = { l: (...t) => arm("links", p.al, ...t), r: (...t) => arm("rechts", p.ar, ...t) };
    const sch = Math.max(.45, 1 - p.hoch / 320);
    g.save(); g.translate(x + p.x * f, y); g.scale(f, f);
    g.fillStyle = "rgba(43,20,12,.22)"; g.beginPath(); g.ellipse(0, -6, 190 * sch, 26 * sch, 0, 0, 7); g.fill();
    g.translate(-256, -BODEN - p.hoch - fuss); if (p.neig) { g.translate(256, BODEN); g.rotate(p.neig * G); g.translate(-256, -BODEN); }
    g.translate(0, tief);
    const seil = (vorn) => {
      if (p.seil === null || p.seil === undefined) return;
      const w = p.seil * 2 * Math.PI, unten = -Math.cos(w), [x1, y1] = handOrt("links", p.al), [x2, y2] = handOrt("rechts", p.ar);
      if (Math.sin(w) > 0 !== vorn) return;                    /* vorn herunter, unter den Füßen durch, hinten wieder hoch */
      const my = (y1 + y2) / 2, zy = my + (unten > 0 ? 2 * (BODEN + p.hoch + 4 - tief - my) : 2 * (my + 90)) * unten;
      g.strokeStyle = "#4a1808"; g.lineCap = "round"; g.lineWidth = 15; g.beginPath(); g.moveTo(x1, y1); g.bezierCurveTo(x1 - 60, zy * .67 + y1 * .33, x2 + 60, zy * .67 + y2 * .33, x2, y2); g.stroke(); g.strokeStyle = "#ff6a5a"; g.lineWidth = 8; g.stroke();
    };
    seil(false);
    bein("links", p.bl); bein("rechts", p.br);
    g.translate(256, 425); g.rotate(p.kopf * G); g.translate(-256, -425);
    if (hinten) g.drawImage(hinten, 0, 0, 512, 512);
    for (const s of "lr") arme[s](true, !p.vorn.includes(s));
    g.drawImage(rumpf, 0, 0, 512, 512);
    for (const s of "lr") if (p.vorn.includes(s)) arme[s](false, true);
    seil(true);
    g.restore();
  }
  return { zeichne, frei() { rumpf.width = rumpf.height = 0; if (hinten) hinten.width = hinten.height = 0; } };
}
