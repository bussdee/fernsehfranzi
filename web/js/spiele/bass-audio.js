/* FernsehFranzi 8.0.172 - Audio-Eingabe fürs Bass-Abenteuer.
 *
 *   bassHoeren(beiEreignis, {einmessung, geraet})  öffnet das Mikro (später auch ein Audio-Interface: geraet = deviceId)
 *        → {ac, quelle, stopp(), lies()} oder {fehler: "kein-mikro" | "abgelehnt"}
 *   beiEreignis bekommt die Ereignisse aus bass-erkennung.js (anschlag, ton, unsicher) und ~12× je Sekunde
 *        {art: "pegel", laut 0..1, db, grundDb, hz, klarheit}.
 * 8.0.179: Solange das Mikro offen ist, sind die Systemgeräusche (kern.ton) still.
 * Es ist immer höchstens ein Mikro offen: ein neues schließt das alte. stopp() gibt Mikro und AudioContext ganz frei.
 * Nichts wird aufgenommen - gerechnet werden nur Pegel und Tonhöhe.
 * Die Missionen sehen nie getUserMedia oder AudioNodes, nur diese Ereignisse - so bleibt die Quelle austauschbar. */
import { bassHz, tonFolger } from "./bass-erkennung.js";
import { pegelSchritt, zuDb } from "./mikro.js";
import { systemgeraeuscheStill } from "./kern.js";
import { sende, protokoll } from "../gemeinsam.js";

/* 8.0.314: Bass spielt man mit dem Mikro, nicht mit Tasten - jeder Anschlag zählt deshalb als Eingabe („BASS“): für die
   aktiven Lernminuten (Lernbonus), das Übungs-Tagebuch und den Lern-Check. Gesammelt, höchstens alle 5 s gemeldet. */
const MELDEN_MS = 5000;
let anschlaege = 0, gemeldet = 0;
export const anschlagHoerer = new Set();                 /* v9: das Tonstudio misst daran die Übungszeit */
export function anschlagMelden(jetzt = Date.now(), senden = sende) {
  anschlaege++;
  for (const f of anschlagHoerer) f();
  if (jetzt - gemeldet < MELDEN_MS) return null;
  gemeldet = jetzt;
  const tasten = Array(Math.min(anschlaege, 30)).fill("BASS");
  anschlaege = 0;
  return senden("/api/eingabe", { tasten }).catch(protokoll("/api/eingabe"));
}

const TAKT_MS = 80;                     /* ~12 Messungen je Sekunde - so oft wie bei den Stimm-Spielen (Pi 3) */
const BODEN_DB = -80;
let offen = null;

export async function bassHoeren(beiEreignis, { einmessung = null, geraet = null } = {}) {
  offen?.stopp();
  let strom;
  try {
    strom = await navigator.mediaDevices.getUserMedia({ audio: {
      echoCancellation: false, noiseSuppression: false, autoGainControl: false, ...(geraet ? { deviceId: { exact: geraet } } : {}) } });
  } catch (e) {
    return { fehler: e && e.name === "NotAllowedError" ? "abgelehnt" : "kein-mikro" };
  }
  const ac = new AudioContext();
  if (ac.state === "suspended") ac.resume().catch(() => {});
  const quelle = ac.createMediaStreamSource(strom);
  const tief = ac.createBiquadFilter(), hoch = ac.createBiquadFilter(), analyse = ac.createAnalyser();
  hoch.type = "highpass"; hoch.frequency.value = 28; hoch.Q.value = 0.7;      /* Trittschall und Gleichanteil weg */
  tief.type = "lowpass"; tief.frequency.value = 1000; tief.Q.value = 0.7;     /* Zischen, Klicks, Stimmen-Obertöne weg */
  analyse.fftSize = 4096;                                                     /* ~85 ms: reicht für 3 Schwingungen der E-Saite */
  quelle.connect(hoch).connect(tief).connect(analyse);
  const puffer = new Float32Array(analyse.fftSize);
  const gueltig = einmessung && einmessung.grund > 0.00002 && einmessung.anschlag > einmessung.grund * 2;
  const z = { pegel: BODEN_DB, grund: gueltig ? zuDb(einmessung.grund) : zuDb(0.01),
              spanne: gueltig ? Math.max(18, zuDb(einmessung.anschlag) - zuDb(einmessung.grund)) + 6 : 30 };
  const folger = tonFolger();
  let laeuft = true, timer = 0, zuletzt = performance.now(), letzte = null;

  function lies() {
    analyse.getFloatTimeDomainData(puffer);
    let summe = 0;
    for (const w of puffer) summe += w * w;
    const rms = Math.sqrt(summe / puffer.length);
    const jetzt = performance.now(), dt = Math.min(0.5, Math.max(0.005, (jetzt - zuletzt) / 1000));
    zuletzt = jetzt;
    const laut = pegelSchritt(z, rms > 0 ? zuDb(rms) : BODEN_DB - 1, dt);
    const ton = laut > 0.05 ? bassHz(puffer, ac.sampleRate) : null;
    letzte = { art: "pegel", t: ac.currentTime * 1000, laut, roh: rms, db: z.pegel, grundDb: z.grund, hz: ton ? ton.hz : null, klarheit: ton ? ton.klarheit : 0 };
    return letzte;
  }

  const schritt = () => {
    if (!laeuft) return;
    const m = lies();
    try {
      beiEreignis(m);
      for (const e of folger.neu(m)) { beiEreignis(e); if (e.art === "anschlag") anschlagMelden(); }
    } catch (e) { console.error("[bass-audio]", e); }
    timer = setTimeout(schritt, TAKT_MS);
  };
  timer = setTimeout(schritt, TAKT_MS);

  const griff = {
    ac, quelle,
    lies: () => letzte || lies(),
    stopp() {
      if (!laeuft) return;
      laeuft = false;
      clearTimeout(timer);
      try { quelle.disconnect(); } catch (_) { /* schon getrennt */ }
      strom.getTracks().forEach((s) => s.stop());
      ac.close().catch(() => {});
      if (offen === griff) { offen = null; systemgeraeuscheStill(false); }
    },
  };
  offen = griff;
  systemgeraeuscheStill(true);                 /* 8.0.179: solange gehört wird, keine Klick-/Fehler-Klänge */
  return griff;
}

/** Freundlicher Satz zu einem Fehler beim Öffnen. */
export function mikroFehlerText(fehler) {
  return fehler === "abgelehnt" ? "Das Mikrofon ist gesperrt. Bitte Mama oder Papa fragen."
                                : "Ich finde kein Mikrofon. Dafür braucht der Fernseher das USB-Mikrofon.";
}

/** Für Tests und die Fehlersuche: ist gerade ein Mikro offen? */
export function mikroOffen() { return Boolean(offen); }
