/* 8.0.123: Lärm-Wache, während Franzi schläft. Fragt alle 5 Minuten den Server, ob gemessen werden soll (Eltern-Schalter an
 * und Franzi schläft). Dann 5 Messwerte je Sekunde am USB-Mikro (nichts wird aufgenommen) und einmal je Minute an den
 * Server: mittlerer Pegel und Anteil über der eingemessenen Sprech-Schwelle. Feste Schwelle aus dem Einmessen - der
 * gleitende Grundpegel aus mikro.js würde sich an Dauerlärm gewöhnen. Pi 3: ein setInterval mit 200 ms, sonst nichts. */
import { hole, sende } from "./gemeinsam.js";
import { mikroOeffnen } from "./spiele/mikro.js";

const FRAGEN_MS = 5 * 60 * 1000, MESSEN_MS = 200, MELDEN_MS = 60 * 1000;
let mik = null, messung = null, fragen = null, summe = 0, ueber = 0, n = 0, start = 0, oeffnet = false;

function aus() {
  clearInterval(messung); messung = null;
  mik?.stopp(); mik = null;
}

async function an() {
  if (mik || oeffnet) return;
  oeffnet = true;
  try { mik = await mikroOeffnen(); } finally { oeffnet = false; }
  if (!mik) return;
  const m = mik.messung || {};
  const grund = m.grund || 0.02, sprechen = m.sprechen || 0.15;
  const schwelle = Math.max(grund * 2.5, grund + (sprechen - grund) * 0.35);
  summe = 0; ueber = 0; n = 0; start = Date.now();
  messung = setInterval(() => {
    const { roh } = mik.lies();
    summe += Math.min(1, roh); n++;
    if (roh > schwelle) ueber++;
    if (Date.now() - start >= MELDEN_MS && n) {
      const pegel = summe / n, anteil = ueber / n;
      summe = 0; ueber = 0; n = 0; start = Date.now();
      sende("/api/franzi/laerm", { pegel: +pegel.toFixed(3), anteil: +anteil.toFixed(3) }).then((r) => { if (r && r.an === false) aus(); }).catch(() => {});
    }
  }, MESSEN_MS);
}

async function pruefen() {
  try {
    const { an: soll } = await hole("/api/franzi/laerm");
    if (soll) await an(); else aus();
  } catch (_) { /* Server kurz weg - beim nächsten Mal */ }
}

export function nachtwacheStarten() {
  if (fragen || typeof navigator === "undefined" || !navigator.mediaDevices) return;
  fragen = setInterval(pruefen, FRAGEN_MS);
  setTimeout(pruefen, 20 * 1000);
}
