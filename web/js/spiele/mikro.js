/* FernsehFranzi 8.0.102 - ein gemeinsames Mikrofon für alle Stimm-Spiele, Vorlesen und Nachsprechen.
 *
 *   mikroOeffnen()  USB-Mikro öffnen (×4 verstärkt, ohne Filter) → { lies(), stopp(), bereich, hoehe(hz) } oder null
 *   lies()          { laut: 0..1 über dem Zimmer-Rauschen, roh: RMS, hz: Tonhöhe oder null, spricht: true/false }
 *   einmessen(m, schritt)  2 s Stille, dann 3 s sprechen → speichert {grund, sprechen} am Server (/api/mikro)
 * Die gespeicherte Messung ist der Startwert; danach passt sich der Grundpegel weiter an (Zimmer wird lauter/leiser).
 * Es wird nichts aufgenommen - nur Pegel und Tonhöhe werden gerechnet. Höchstens ~12 Tonhöhen je Sekunde (Pi 3, 8.0.80).
 */
import { stimmHz } from "./stimme.js";
import { hole, sende } from "../gemeinsam.js";

export const VERSTAERKUNG = 4;
let messung = null;
export async function messungLaden() {
  if (messung) return messung;
  try { messung = await hole("/api/mikro"); } catch (_) { messung = { grund: 0.02, sprechen: 0.15 }; }
  return messung;
}

export async function mikroOeffnen() {
  let strom;
  try { strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
  catch (_) { return null; }
  const m = await messungLaden();
  const ac = new AudioContext(), analyse = ac.createAnalyser(), lauter = ac.createGain();
  analyse.fftSize = 2048;
  lauter.gain.value = VERSTAERKUNG;
  ac.createMediaStreamSource(strom).connect(lauter).connect(analyse);
  if (ac.state === "suspended") ac.resume().catch(() => {});
  const puffer = new Float32Array(analyse.fftSize);
  let grund = m.grund || 0.02, spitze = Math.max(m.sprechen || 0.15, grund * 4), letzteHz = 0, hz = null;
  const bereich = { tief: 200, hoch: 420 };
  return {
    bereich, messung: m, ac, knoten: lauter,                   /* 8.0.122: für einsatzHoerer (Klatscher im Audio-Faden) */
    lies() {
      analyse.getFloatTimeDomainData(puffer);
      let summe = 0;
      for (const w of puffer) summe += w * w;
      const rms = Math.sqrt(summe / puffer.length);
      grund = rms < grund ? grund * 0.7 + rms * 0.3 : grund * 0.998 + rms * 0.002;
      spitze = Math.max(rms, spitze * 0.995, grund * 4, 0.05);
      const laut = Math.max(0, Math.min(1, (rms - grund * 1.6) / Math.max(0.02, spitze - grund * 1.6)));
      const jetzt = performance.now();
      if (jetzt - letzteHz > 80) { letzteHz = jetzt; hz = laut > 0.08 ? stimmHz(puffer, ac.sampleRate) : null; }
      if (hz && hz > 90 && hz < 1100) { bereich.tief = Math.min(bereich.tief, Math.max(90, hz)); bereich.hoch = Math.max(bereich.hoch, Math.min(1100, hz)); }
      /* „spricht“: deutlich über dem eingemessenen Rauschen (Hälfte des Wegs zum Sprechpegel) */
      const schwelle = (m.grund || 0.02) + ((m.sprechen || 0.15) - (m.grund || 0.02)) * 0.35;
      return { laut, hz: laut > 0.08 ? hz : null, roh: rms, spricht: rms > Math.max(schwelle, grund * 2.2) };
    },
    hoehe(f) { return Math.max(0, Math.min(1, Math.log(f / bereich.tief) / Math.log(bereich.hoch / bereich.tief))); },
    stopp() { strom.getTracks().forEach((t) => t.stop()); ac.close().catch(() => {}); },
  };
}

/** Einmessen: schritt(text, anteil) zeigt den Fortschritt. Rückgabe: gespeicherte Messung oder wirft Fehler. */
export async function einmessen(mik, schritt) {
  const sammle = async (ms, text) => {
    const werte = [], start = performance.now();
    while (performance.now() - start < ms) {
      werte.push(mik.lies().roh);
      schritt(text, (performance.now() - start) / ms);
      await new Promise((r) => setTimeout(r, 50));
    }
    return werte.sort((a, b) => a - b);
  };
  const still = await sammle(2000, "🤫 Ganz still sein …");
  const sprechen = await sammle(3000, "🗣️ Jetzt laut zählen: eins, zwei, drei …");
  const grund = still[Math.floor(still.length * 0.5)];
  const laut = sprechen[Math.floor(sprechen.length * 0.8)];
  const d = await sende("/api/mikro", { grund, sprechen: laut });      /* wirft mit der Meldung des Servers */
  messung = d;
  return d;
}

/* 8.0.121: Einsatz-Erkennung im Audio-Faden (mikro-worklet.js). quelle = Mikro-Knoten im AudioContext ac.
 * aufEinsatz({t, spitze}) - t in ms (AudioContext-Zeit, auf die Probe genau); aufPegel({rms, spitze, grund}) ~20×/s.
 * Rückgabe {stopp, zeitJetzt} oder null, wenn der Browser kein AudioWorklet kann (dann alter Weg). */
const WORKLET_GELADEN = new WeakMap();
export async function einsatzHoerer(ac, quelle, { aufEinsatz, aufPegel, totzeit_ms = 80, faktor = 5, mindest = 0.1 } = {}) {
  if (!ac.audioWorklet || typeof AudioWorkletNode === "undefined") return null;
  try {
    if (!WORKLET_GELADEN.get(ac)) WORKLET_GELADEN.set(ac, ac.audioWorklet.addModule(new URL("./mikro-worklet.js", import.meta.url)));
    await WORKLET_GELADEN.get(ac);
  } catch (_) { WORKLET_GELADEN.delete(ac); return null; }
  const knoten = new AudioWorkletNode(ac, "ff-einsatz", { numberOfInputs: 1, numberOfOutputs: 1 });
  const still = ac.createGain();
  still.gain.value = 0;                                   /* nur damit der Knoten sicher läuft - nichts wird hörbar */
  quelle.connect(knoten);
  knoten.connect(still).connect(ac.destination);
  knoten.port.postMessage({ totzeit_ms, faktor, mindest });
  knoten.port.onmessage = (e) => {
    const d = e.data || {};
    if (d.art === "einsatz") aufEinsatz?.({ t: d.t * 1000, spitze: d.spitze });
    else if (d.art === "pegel") aufPegel?.(d);
  };
  return {
    zeitJetzt: () => ac.currentTime * 1000,
    stopp() { knoten.port.onmessage = null; try { quelle.disconnect(knoten); } catch (_) { /* schon getrennt */ } knoten.disconnect(); still.disconnect(); },
  };
}
