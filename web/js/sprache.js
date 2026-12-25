/* FernsehFranzi 8.0.286 - Sprachsteuerung am Fernseher.
 *
 * Sprechtaste (Controller BACK allein, Tastatur F8, Fernbedienung 0 (8.0.302), 🎤-Kachel) -> höchstens wenige Sekunden aufnehmen (endet bei Stille),
 * als PCM (16 kHz, mono, 16 bit) an POST /api/hoeren schicken. Der Server erkennt nur feste Sätze (Befehle, Kachelnamen,
 * Ja/Nein - siehe server/fernsehfranzi/hoeren.py) und gibt die Aktion zurück. Nichts wird gespeichert, nichts geht ins
 * Netz, ohne Tastendruck hört niemand zu. Eine Sprechblase zeigt, was passiert (Pegel, „Ich überlege“, das Ergebnis). */
import { el, hole, anfrageKopf } from "./gemeinsam.js";

const RATE = 16000;
const STILLE_ENDE_MS = 900;          /* so lange still nach dem Sprechen = fertig */
const NICHTS_GESAGT_MS = 4000;       /* so lange warten, bis überhaupt etwas kommt */
const VORLAUF_S = 0.3;               /* vor dem ersten Laut mitnehmen (sonst fehlt der Wortanfang) */

let stand = null, standZeit = 0, aktiv = null;

/** Ist die Sprachsteuerung an und eingerichtet? (kurz zwischengespeichert) */
export async function sprachBereit(neu = false) {
  if (!neu && stand && Date.now() - standZeit < 30000) return Boolean(stand.an && stand.bereit);
  try { stand = await hole("/api/hoeren"); standZeit = Date.now(); } catch (_) { stand = null; }
  return Boolean(stand?.an && stand?.bereit);
}
export const sprachHilfe = () => stand?.hilfe || "";

/* ------------------------------------------------------------ Sprechblase */
function blase() {
  let b = document.getElementById("sprach-blase");
  if (!b) {
    b = el("div", { id: "sprach-blase", class: "sprach-blase", role: "status", "aria-live": "polite" },
      el("span", { class: "sprach-symbol", text: "🎤" }), el("span", { class: "sprach-text" }),
      el("span", { class: "sprach-pegel" }, el("i")));
    document.body.append(b);
  }
  return b;
}
let blaseTimer = 0;
export function sprachBlase(text, art = "hoert", ms = 0) {
  const b = blase();
  clearTimeout(blaseTimer);
  b.className = "sprach-blase zeigen " + art;
  document.getElementById("hinweis")?.classList.remove("zeigen");                 /* 8.1: höchstens eine Blase */
  document.querySelector("#franzi-kopf .kopf-blase")?.remove();
  b.querySelector(".sprach-symbol").textContent = { hoert: "🎤", denkt: "🤔", ok: "✅", nichts: "🙉", fehler: "⚠️" }[art] || "🎤";
  b.querySelector(".sprach-text").textContent = text;
  if (ms) blaseTimer = setTimeout(() => b.classList.remove("zeigen"), ms);
}
function pegel(wert) {
  const i = document.querySelector("#sprach-blase .sprach-pegel i");
  if (i) i.style.transform = `scaleX(${Math.max(0.04, Math.min(1, wert))})`;
}

/* ------------------------------------------------------------ Aufnahme */
/** Nimmt auf, bis nach dem Sprechen Stille ist (oder maxS um sind). Gibt Int16-PCM (16 kHz) zurück oder null (nichts gesagt). */
export async function aufnehmen(maxS = 5, beiPegel = pegel) {
  const strom = await navigator.mediaDevices.getUserMedia({ audio: {
    echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
  const ac = new AudioContext({ sampleRate: RATE });             /* Chromium rechnet das Mikro selbst auf 16 kHz um */
  if (ac.state === "suspended") await ac.resume().catch(() => {});
  const quelle = ac.createMediaStreamSource(strom);
  const proz = ac.createScriptProcessor(2048, 1, 1);
  const teile = [];
  const start = performance.now();
  let grund = 0, n = 0, ersterLaut = -1, stillSeit = 0, gesprochen = false;
  return new Promise((fertig) => {
    let fertigGemacht = false;
    const ende = () => {
      if (fertigGemacht) return;
      fertigGemacht = true;
      proz.onaudioprocess = null;
      try { quelle.disconnect(); proz.disconnect(); } catch (_) { /* schon getrennt */ }
      strom.getTracks().forEach((t) => t.stop());
      ac.close().catch(() => {});
      if (!gesprochen) { fertig(null); return; }
      const laenge = teile.reduce((s, t) => s + t.length, 0);
      const von = Math.max(0, ersterLaut - Math.round(VORLAUF_S * RATE));
      const pcm = new Int16Array(laenge - von);
      let i = 0, pos = 0;
      for (const t of teile) for (const w of t) { if (pos++ >= von) pcm[i++] = Math.max(-32768, Math.min(32767, Math.round(w * 32767))); }
      fertig(pcm.buffer);
    };
    proz.onaudioprocess = (e) => {
      const d = e.inputBuffer.getChannelData(0);
      let summe = 0;
      for (const w of d) summe += w * w;
      const rms = Math.sqrt(summe / d.length);
      const bisher = teile.reduce((s, t) => s + t.length, 0);
      teile.push(new Float32Array(d));
      const ms = performance.now() - start;
      if (n < 4) { grund = n ? Math.min(grund, rms) : rms; n++; }          /* die ersten ~0,5 s: Zimmer-Geräusch */
      const laut = rms > Math.max(0.015, grund * 3.5);
      beiPegel(Math.min(1, rms * 8));
      if (laut) { if (!gesprochen) ersterLaut = bisher; gesprochen = true; stillSeit = 0; }
      else if (gesprochen && !stillSeit) stillSeit = ms;
      if ((gesprochen && stillSeit && ms - stillSeit > STILLE_ENDE_MS) || ms > maxS * 1000 || (!gesprochen && ms > NICHTS_GESAGT_MS)) ende();
    };
    quelle.connect(proz);
    proz.connect(ac.destination);               /* ScriptProcessor läuft nur verbunden; seine Ausgabe bleibt still */
  });
}

/** Zuhören und verstehen. art: "befehl", "janein" oder "diktat" (freier Text, v9). Gibt {text, aktion} zurück oder null (aus, nichts gesagt, Fehler). */
export async function zuhoeren(art = "befehl", { frage = "" } = {}) {
  if (aktiv) return aktiv;
  aktiv = (async () => {
    if (!(await sprachBereit())) {
      sprachBlase(stand && !stand.bereit && stand.an ? "Die Sprachsteuerung ist noch nicht eingerichtet." :
        "Die Sprachsteuerung ist aus – Mama oder Papa können sie einschalten.", "fehler", 3500);
      return null;
    }
    fetch("/api/hoeren/wecken", { method: "POST", headers: anfrageKopf(true), body: "{}" }).catch(() => {});   /* Modell lädt, während du sprichst */
    sprachBlase(frage || (art === "janein" ? "Sag „Ja“ oder „Nein“ …" : "Ich höre zu …"), "hoert");
    let pcm;
    try { pcm = await aufnehmen((stand && stand.max_s) || 5); } catch (_) {
      sprachBlase("Ich finde kein Mikrofon.", "fehler", 3500); return null;
    }
    if (!pcm) { sprachBlase("Ich habe nichts gehört.", "nichts", 2500); return null; }
    sprachBlase("Ich überlege …", "denkt");
    try {
      const antwort = await fetch("/api/hoeren?art=" + encodeURIComponent(art), {
        method: "POST", body: pcm, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
      const d = await antwort.json();
      if (!antwort.ok) throw new Error(d.fehler || "Das ging gerade nicht.");
      if (d.aktion?.aktion === "nichts") sprachBlase(art === "diktat" ? "Das habe ich nicht verstanden. Sprich laut und deutlich." : art === "janein" ? "Hm? Sag einfach „Ja“ oder „Nein“." :
        "Das habe ich nicht verstanden. Sag z. B. „Musik“ oder „zurück“.", "nichts", 3500);
      else sprachBlase(`„${d.text}“`, "ok", 1800);
      return d;
    } catch (fehler) { sprachBlase(fehler.message, "fehler", 3500); return null; }
  })();
  try { return await aktiv; } finally { aktiv = null; }
}

/** Ja/Nein-Antwort (für Franzi und Spiele): "ja" | "nein" | "weiss-nicht" | null */
export async function janein(frage = "") {
  const d = await zuhoeren("janein", { frage });
  return d?.aktion?.aktion === "antwort" ? d.aktion.wert : null;
}

/* ------------------------------------------------------------ 8.0.292: Franzi spricht (Piper auf dem Gerät) */
let sprichtGerade = null;
/** Ist Franzis Stimme da und an? */
export async function stimmeAn() {
  await sprachBereit();
  return Boolean(stand?.stimme);
}
/** Sätze schon einmal vorbereiten lassen (der Pi braucht je Satz ein bis zwei Sekunden). */
export function stimmeVorab(texte) {
  if (!stand?.stimme || !texte?.length) return;
  fetch("/api/stimme/vorab", { method: "POST", headers: anfrageKopf(true), body: JSON.stringify({ texte: texte.slice(0, 40) }) }).catch(() => {});
}
/** Franzi sagt einen Satz. Das Versprechen erfüllt sich, wenn sie fertig ist (oder gleich, wenn es keine Stimme gibt). */
export function sage(text, { hoechstens = 15000 } = {}) {
  verstumme();
  if (!stand?.stimme || !text) return Promise.resolve(false);
  return new Promise((fertig) => {
    const a = new Audio("/api/stimme?text=" + encodeURIComponent(text) + "&k=" + encodeURIComponent(stand.klang || ""));   /* 8.0.303: neuer Klang = neue Adresse */
    let erledigt = false;
    const ende = (ok) => { if (!erledigt) { erledigt = true; clearTimeout(t); if (sprichtGerade === a) sprichtGerade = null; fertig(ok); } };
    const t = setTimeout(() => { a.pause(); ende(false); }, hoechstens);
    a.addEventListener("ended", () => ende(true));
    a.addEventListener("error", () => ende(false));
    sprichtGerade = a;
    a.play().catch(() => ende(false));
  });
}
export function verstumme() { if (sprichtGerade) { sprichtGerade.pause(); sprichtGerade.dispatchEvent(new Event("ended")); sprichtGerade = null; } }
