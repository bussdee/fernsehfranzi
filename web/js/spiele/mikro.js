/* FernsehFranzi 8.0.102 - ein gemeinsames Mikrofon für alle Stimm-Spiele, Vorlesen und Nachsprechen.
 *
 *   mikroOeffnen()  USB-Mikro öffnen (×4 verstärkt, ohne Filter) → { lies(), stopp(), bereich, hoehe(hz) } oder null
 *   lies()          { laut: 0..1 über dem Zimmer-Rauschen, roh: RMS, hz: Tonhöhe oder null, spricht: true/false,
 *                     db / grundDb: Pegel und Zimmer in dB (8.0.153) }
 * 8.0.153: Pegel in dB mit Tiefen-Filter (85 Hz), ruhiger Anzeige (schnell hoch, sanft runter) und fester Skala bis zur
 * eingemessenen Sprechlautstärke - vorher passte sich die Skala laufend an und schlug schon bei Zimmergeräuschen voll aus.
 *   einmessen(m, schritt)  2 s Stille, dann 3 s sprechen → speichert {grund, sprechen} am Server (/api/mikro)
 * Die gespeicherte Messung ist der Startwert; danach passt sich der Grundpegel weiter an (Zimmer wird lauter/leiser).
 * Es wird nichts aufgenommen - nur Pegel und Tonhöhe werden gerechnet. Höchstens ~12 Tonhöhen je Sekunde (Pi 3, 8.0.80).
 */
import { stimmHz } from "./stimme.js";
import { hole, sende } from "../gemeinsam.js";

export const VERSTAERKUNG = 4;
/* 8.0.153: Pegel in dB (nach ×4). Unter BODEN_DB gilt als „kein Signal“ (Mikro läuft noch an / liefert Nullen). */
const BODEN_DB = -80, ABSTAND_DB = 8, SPANNE_MIN_DB = 18, SPANNE_VORGABE_DB = 28;
/* 8.0.154: Luft nach oben - normales Sprechen (eingemessen) liegt bei gut 60 %, erst Rufen füllt die Skala */
const LUFT_DB = 8;
export const zuDb = (rms) => 20 * Math.log10(Math.max(rms, 1e-5));
const gueltig = (m) => m && m.grund > 0.0002 && m.sprechen > m.grund * 2;   /* alte Einmessung mit Stille = 0 zählt nicht */
let messung = null;
export async function messungLaden() {
  if (messung) return messung;
  try { messung = await hole("/api/mikro"); } catch (_) { messung = { grund: 0.02, sprechen: 0.15 }; }
  return messung;
}

/** reine Rechnung (auch für Tests): ein Messwert → neuer Zustand. z = {pegel, grund, spanne} in dB, dt in Sekunden.
 *  - pegel: schnell hoch (30 ms), sanft runter (250 ms) - wie eine Aussteuerungsanzeige, kein Zappeln
 *  - grund (Zimmer-Rauschen): fällt in ~1,5 s auf leisere Stellen, steigt höchstens 0,5 dB je Sekunde - Singen und Sprechen heben ihn kaum,
 *    kurze leise Lücken ziehen ihn nicht nach unten (Zimmer-Rauschen schwankt gut 10 dB)
 *  - laut 0..1: erst 8 dB über dem Zimmer geht es los; normales Sprechen (eingemessen) ≈ 60 %, voll erst 8 dB lauter (Rufen) */
export function pegelSchritt(z, db, dt) {
  const k = (tau) => 1 - Math.exp(-dt / tau);
  if (db > BODEN_DB) {
    z.pegel += (db - z.pegel) * k(db > z.pegel ? 0.03 : 0.25);
    if (db < z.grund) z.grund += (db - z.grund) * k(1.5);
    else z.grund = Math.min(db, z.grund + 0.5 * dt);
    z.grund = Math.max(z.grund, -72);
  } else z.pegel += (BODEN_DB - z.pegel) * k(0.25);
  const laut = Math.max(0, Math.min(1, (z.pegel - z.grund - ABSTAND_DB) / Math.max(6, z.spanne - ABSTAND_DB)));
  return laut;
}

/** ohneAusgabe (8.0.215, Nachtwache): das Audio läuft ohne Lautsprecher weiter - nachts ist der Fernseher aus, mit ihm
 *  verschwindet der HDMI-Ausgang und ein normaler AudioContext steht still (das Mikro las nur noch Nullen). */
export async function mikroOeffnen({ ohneAusgabe = false } = {}) {
  let strom;
  try { strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
  catch (_) { return null; }
  const m = await messungLaden();
  let ac = null;
  if (ohneAusgabe) { try { ac = new AudioContext({ sinkId: { type: "none" } }); } catch (_) { ac = null; } }
  ac = ac || new AudioContext();
  const analyse = ac.createAnalyser(), lauter = ac.createGain(), tiefen = ac.createBiquadFilter();
  analyse.fftSize = 2048;
  lauter.gain.value = VERSTAERKUNG;
  tiefen.type = "highpass"; tiefen.frequency.value = 85; tiefen.Q.value = 0.7;   /* 8.0.153: Trittschall, Brummen, Wind weg */
  ac.createMediaStreamSource(strom).connect(tiefen).connect(lauter).connect(analyse);
  if (ac.state === "suspended") ac.resume().catch(() => {});
  const puffer = new Float32Array(analyse.fftSize);
  const ok = gueltig(m);
  const sprechSpanne = ok ? Math.max(SPANNE_MIN_DB, zuDb(m.sprechen) - zuDb(m.grund)) : SPANNE_VORGABE_DB;
  const z = { pegel: BODEN_DB, grund: ok ? zuDb(m.grund) : zuDb(0.02), spanne: sprechSpanne + LUFT_DB };
  let letzteHz = 0, hz = null, zuletzt = performance.now();
  const bereich = { tief: 200, hoch: 420 };
  const ton = tonGlaetter(bereich);
  return {
    bereich, messung: m, ac, knoten: lauter, spur: strom.getAudioTracks()[0] || null,   /* 8.0.215: Nachtwache prüft, ob das Mikro lebt */                   /* 8.0.122: für einsatzHoerer (Klatscher im Audio-Faden) */
    lies() {
      analyse.getFloatTimeDomainData(puffer);
      let summe = 0, mittel = 0;
      for (const w of puffer) mittel += w;
      mittel /= puffer.length;
      for (const w of puffer) summe += (w - mittel) * (w - mittel);
      const rms = Math.sqrt(summe / puffer.length), db = rms > 0 ? zuDb(rms) : BODEN_DB - 1;
      const jetzt = performance.now(), dt = Math.min(0.5, Math.max(0.005, (jetzt - zuletzt) / 1000));
      zuletzt = jetzt;
      const laut = pegelSchritt(z, db, dt);
      if (jetzt - letzteHz > 70) { letzteHz = jetzt; hz = ton.neu(laut > 0.06 ? stimmHz(puffer, ac.sampleRate) : null, stimmHz.klarheit); }
      /* „spricht“: deutlich über dem Zimmer (mind. 10 dB oder 40 % der Spanne bis zur Sprechlautstärke) */
      const spricht = z.pegel > z.grund + Math.max(10, sprechSpanne * 0.4);
      return { laut, hz: laut > 0.06 ? hz : null, roh: rms, spricht, db: z.pegel, grundDb: z.grund, signal: db > BODEN_DB };
    },
    hoehe(f) { return Math.max(0, Math.min(1, Math.log(f / bereich.tief) / Math.log(bereich.hoch / bereich.tief))); },
    stopp() { strom.getTracks().forEach((t) => t.stop()); ac.close().catch(() => {}); },
  };
}

/** 8.0.154: Tonhöhe glätten (auch für Tests): Median der letzten 3 Messungen, einzelne Oktavsprünge (×2 / ÷2) werden
 *  zurückgeholt, erst drei gleiche hintereinander gelten als neue Lage. Der Tonbereich (für hoehe()) ist das 10.–90. Perzentil
 *  der letzten ~20 s Stimme, mindestens 8 Halbtöne - ein einzelner Ausreißer macht ihn nicht mehr dauerhaft zu groß. */
export function tonGlaetter(bereich) {
  const letzte = [], verlauf = [];
  let lage = null, abweichend = 0;
  const halbtoene = (a, b) => 12 * Math.log2(a / b);
  return {
    neu(hz, klarheit = 1) {
      if (!hz || klarheit < 0.55) { letzte.length = 0; abweichend = 0; return null; }
      if (lage) {
        const d = halbtoene(hz, lage);
        if (Math.abs(Math.abs(d) - 12) < 1.5 && abweichend < 2) { abweichend++; hz = d > 0 ? hz / 2 : hz * 2; }   /* Oktavsprung? */
        else if (Math.abs(d) < 10) abweichend = 0;
      }
      letzte.push(hz); if (letzte.length > 3) letzte.shift();
      const mitte = [...letzte].sort((a, b) => a - b)[Math.floor(letzte.length / 2)];
      lage = mitte;
      verlauf.push(mitte); if (verlauf.length > 240) verlauf.shift();
      if (verlauf.length >= 20 && bereich) {
        const sortiert = [...verlauf].sort((a, b) => a - b);
        let tief = sortiert[Math.floor(sortiert.length * 0.1)], hoch = sortiert[Math.floor(sortiert.length * 0.9)];
        const fehlt = 8 - halbtoene(hoch, tief);
        if (fehlt > 0) { tief /= 2 ** (fehlt / 24); hoch *= 2 ** (fehlt / 24); }
        bereich.tief = Math.max(80, tief); bereich.hoch = Math.min(1100, hoch);
      }
      return mitte;
    },
  };
}

/** Einmessen: schritt(text, anteil) zeigt den Fortschritt. Rückgabe: gespeicherte Messung oder wirft Fehler.
 *  8.0.153: erst 0,8 s anlaufen lassen (USB-Mikros liefern am Anfang Nullen), Nullen zählen nicht mit. */
export async function einmessen(mik, schritt) {
  const sammle = async (ms, text) => {
    const werte = [], start = performance.now();
    let leer = 0;
    while (performance.now() - start < ms) {
      const r = mik.lies();
      if (r.roh > 1e-5) werte.push(r.roh); else leer++;
      schritt(text, (performance.now() - start) / ms);
      await new Promise((res) => setTimeout(res, 50));
    }
    if (werte.length < (werte.length + leer) * 0.6) throw new Error("Das Mikro liefert noch kein Signal – kurz warten und nochmal OK.");
    return werte.sort((a, b) => a - b);
  };
  const anlauf = performance.now();
  while (performance.now() - anlauf < 800) { mik.lies(); schritt("🎤 Mikro startet …", 0); await new Promise((res) => setTimeout(res, 50)); }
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
export async function einsatzHoerer(ac, quelle, { aufEinsatz, aufPegel, totzeit_ms = 80, faktor = 5, mindest = 0.1, hochpass_hz = 0, tiefpass_hz = 0, kurz_faktor = 0 } = {}) {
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
  knoten.port.postMessage({ totzeit_ms, faktor, mindest, ...(hochpass_hz ? { hochpass_hz } : {}), ...(tiefpass_hz ? { tiefpass_hz } : {}), ...(kurz_faktor ? { kurz_faktor } : {}) });   /* 8.0.175: Bass */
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
