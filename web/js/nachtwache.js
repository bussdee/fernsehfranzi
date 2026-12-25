/* 8.0.123: Lärm-Wache, während Franzi schläft. Fragt alle 5 Minuten den Server, ob gemessen werden soll (Eltern-Schalter an
 * und Franzi schläft). Dann 5 Messwerte je Sekunde am USB-Mikro (nichts wird aufgenommen) und einmal je Minute an den
 * Server: mittlerer Pegel und Anteil über der eingemessenen Sprech-Schwelle. Feste Schwelle aus dem Einmessen - der
 * gleitende Grundpegel aus mikro.js würde sich an Dauerlärm gewöhnen. Pi 3: ein setInterval mit 200 ms, sonst nichts. */
import { hole, sende } from "./gemeinsam.js";
import { mikroOeffnen } from "./spiele/mikro.js";

/* 8.0.215: Das Mikro lieferte manche Nacht nur Nullen (Audio angehalten, Spur stumm) - das zählte als „ruhig“. Jetzt:
 * eine Minute ohne jedes Signal wird als „stumm“ gemeldet (zählt nicht als ruhig), das Mikro wird geschlossen und nach
 * einer Minute neu geöffnet; ein angehaltenes Audio wird jede Minute wieder angestoßen. */
const FRAGEN_MS = 5 * 60 * 1000, NEU_MS = 60 * 1000, MESSEN_MS = 200, MELDEN_MS = 60 * 1000, STILLE = 1e-6;
let mik = null, messung = null, fragen = null, summe = 0, ueber = 0, n = 0, start = 0, oeffnet = false, hoechst = 0;

function aus() {
  clearInterval(messung); messung = null;
  mik?.stopp(); mik = null;
}

async function an() {
  if (mik || oeffnet) return;
  oeffnet = true;
  try { mik = await mikroOeffnen({ ohneAusgabe: true }); } finally { oeffnet = false; }   /* 8.0.215: läuft auch bei TV aus */
  if (!mik) return;
  const m = mik.messung || {};
  const grund = m.grund || 0.02, sprechen = m.sprechen || 0.15;
  const schwelle = Math.max(grund * 2.5, grund + (sprechen - grund) * 0.35);
  summe = 0; ueber = 0; n = 0; hoechst = 0; start = Date.now();
  messung = setInterval(() => {
    const { roh } = mik.lies();
    summe += Math.min(1, roh); n++; hoechst = Math.max(hoechst, roh);
    if (roh > schwelle) ueber++;
    if (Date.now() - start >= MELDEN_MS && n) {
      const pegel = summe / n, anteil = ueber / n;
      const tot = hoechst < STILLE || mik.spur?.readyState === "ended";   /* kein Signal: Mikro neu öffnen */
      const stumm = tot || mik.ac?.state !== "running";
      summe = 0; ueber = 0; n = 0; hoechst = 0; start = Date.now();
      sende("/api/franzi/laerm", stumm ? { stumm: true } : { pegel: +pegel.toFixed(3), anteil: +anteil.toFixed(3) })
        .then((r) => { if (r && r.an === false) aus(); }).catch(() => {});
      if (stumm) mik.ac?.resume?.().catch(() => {});
      if (tot) { aus(); setTimeout(pruefen, NEU_MS); }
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
