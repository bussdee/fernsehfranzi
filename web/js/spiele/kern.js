/* FernsehFranzi 3.0 - gemeinsamer Spiele-Kern.
 *
 * - takt(): requestAnimationFrame mit festem Logiktakt und Zwischenwert für weiche Bewegung
 * - ton(): kurze Töne über WebAudio (keine Dateien)
 * - kopf(): Überschrift + Hilfezeile für jedes Spiel
 * - canvasScharf(): Canvas in echter Bildschirmauflösung (kein CSS-Skalieren)
 * - hafter(): sammelt Ereignisse/Zeitgeber eines Spiels und baut sie beim Schließen gemeinsam ab (8.0.144)
 * - gehalten()/beimLoslassen(): welche Richtung gerade gedrückt ist - Tastatur, Fernbedienung und Joypad gleich
 * - pauseTaste(): Start-Knopf (Taste P) hält jedes Spiel an, dessen Takt `pausierbar` ist
 */
import { el, mitBild, franzi, franziBlinken, tastenHilfe, padKnopf } from "../gemeinsam.js";
import { anrede } from "../jugend.js";

let audio = null;
/* v9: Der erste Ton öffnete die Ton-Ausgabe für immer - Chromium und PipeWire rechneten danach dauernd Stille (am Pi 3 ein
   spürbarer Teil eines Kerns). Jetzt schläft sie, sobald TON_RUHE_MS nichts mehr klingt, und wacht vor dem nächsten Ton auf. */
const TON_RUHE_MS = 2500;
let tonUhr = 0, tonEnde = 0, tonSchlaeft = false;
function tonWach() {
  audio = audio || new AudioContext();
  if (tonSchlaeft) { tonSchlaeft = false; audio.resume?.()?.catch?.(() => {}); }
  return audio;
}
/** bis = Ende des letzten geplanten Tons in Audio-Zeit; das Echo klingt innerhalb der Ruhezeit aus */
function tonRuhe(bis) {
  tonEnde = Math.max(tonEnde, bis);
  clearTimeout(tonUhr);
  tonUhr = setTimeout(() => { tonSchlaeft = true; audio.suspend?.()?.catch?.(() => {}); }, Math.max(0, tonEnde - audio.currentTime) * 1000 + TON_RUHE_MS);
}
const TOENE = {
  bewegen: [[520, 0.03]], ok: [[660, 0.07], [880, 0.09]], fehler: [[220, 0.15]],
  anschlag: [[140, 0.06]], punkt: [[880, 0.06]], sieg: [[523, 0.1], [659, 0.1], [784, 0.1], [1046, 0.2]],
  verloren: [[392, 0.15], [330, 0.15], [262, 0.3]],
  /* Farben-Echo: A-Dur-Dreiklang mit Oktave - gut nach Gehör zu unterscheiden */
  /* 6.2: Zahnputz-Lied (Mein Tag) - vier kurze, fröhliche Takte in C-Dur, im Wechsel gespielt */
  lied1: [[523, 0.22], [659, 0.22], [784, 0.22], [659, 0.3]], lied2: [[587, 0.22], [698, 0.22], [880, 0.22], [698, 0.3]],
  lied3: [[659, 0.22], [784, 0.22], [1046, 0.3], [784, 0.22]], lied4: [[784, 0.22], [659, 0.22], [587, 0.22], [523, 0.35]],
  rot: [[220, 0.45]], gruen: [[277.2, 0.45]], gelb: [[329.6, 0.45]], blau: [[440, 0.45]],
  /* 6.9.21: Nachtruhe - leise und weich */
  leise: [[392, 0.18]], glocke: [[784, 0.5], [1176, 0.4]],
  knall: [[130, 0.22, 45]],                                              /* 9.3.2: Feuerwerk an Silvester, dumpf */
};
/* 6.8.3: Klänge je Welt - [Frequenz, Dauer, Zielfrequenz?]; ersetzen nur die Bedien-Töne, nicht die Spiel-Töne */
const WELT_TOENE = {     /* 8.0.31: Themes statt Welten (Rockband rockig, Ostsee wässrig, Cyber elektronisch) */
  rockband: { typ: "sawtooth", laut: 0.45, bewegen: [[196, 0.05]], ok: [[196, 0.07], [294, 0.12]], fehler: [[110, 0.2]],
          sieg: [[196, 0.1], [247, 0.1], [294, 0.1], [392, 0.3]] },
  ostsee: { typ: "sine", laut: 1.1, bewegen: [[700, 0.06, 350]], ok: [[500, 0.08, 900], [700, 0.1, 1200]], fehler: [[300, 0.2, 150]],
                 sieg: [[400, 0.1, 800], [500, 0.1, 1000], [600, 0.25, 1400]] },
  cyber: { typ: "square", laut: 0.35, bewegen: [[1320, 0.03]], ok: [[880, 0.05], [1760, 0.08]], fehler: [[220, 0.18, 110]],
                 sieg: [[523, 0.07], [784, 0.07], [1046, 0.07], [1568, 0.25]] },
};
/* 8.0.4: Lieder für den Timer in Mein Tag (je 4 Takte, im Wechsel) - statt immer nur das Zahnputz-Lied */
export const LIEDER = {
  zaehne: { name: "🦷 Zahnputz-Lied", takte: ["lied1", "lied2", "lied3", "lied4"], tempo: 1100 },
  aufraeumen: { name: "🧹 Aufräum-Lied", tempo: 900, noten: [
    [[392, 0.15], [392, 0.15], [523, 0.15], [659, 0.3]], [[587, 0.15], [523, 0.15], [494, 0.15], [440, 0.3]],
    [[440, 0.15], [494, 0.15], [523, 0.15], [587, 0.3]], [[659, 0.15], [587, 0.15], [523, 0.3], [392, 0.25]]] },
  anziehen: { name: "👕 Anzieh-Lied", tempo: 1000, noten: [
    [[523, 0.2], [587, 0.2], [659, 0.2], [523, 0.25]], [[659, 0.2], [698, 0.2], [784, 0.35]],
    [[784, 0.15], [880, 0.15], [784, 0.15], [698, 0.15], [659, 0.25]], [[587, 0.2], [523, 0.2], [523, 0.35]]] },
  waschen: { name: "🫧 Wasch-Lied", tempo: 1200, noten: [
    [[659, 0.25], [784, 0.25], [880, 0.3]], [[784, 0.25], [659, 0.25], [587, 0.3]],
    [[523, 0.25], [587, 0.25], [659, 0.3]], [[587, 0.25], [523, 0.25], [440, 0.35]]] },
  ruhig: { name: "🌙 Ruhiges Lied", tempo: 1600, noten: [
    [[392, 0.4], [440, 0.4], [392, 0.5]], [[330, 0.4], [349, 0.4], [392, 0.6]],
    [[440, 0.4], [392, 0.4], [349, 0.5]], [[330, 0.4], [294, 0.4], [262, 0.7]]] },
  /* 8.0.32: mehr Lieder - jeder Timer einer Liste bekommt sein eigenes */
  huepfen: { name: "🐰 Hüpf-Lied", tempo: 850, noten: [
    [[523, 0.12], [659, 0.12], [523, 0.12], [784, 0.3]], [[698, 0.12], [659, 0.12], [587, 0.12], [523, 0.3]],
    [[587, 0.12], [698, 0.12], [587, 0.12], [880, 0.3]], [[784, 0.12], [698, 0.12], [659, 0.12], [587, 0.3]]] },
  marsch: { name: "🥁 Marsch-Lied", tempo: 1000, noten: [
    [[392, 0.2], [392, 0.1], [392, 0.1], [523, 0.4]], [[523, 0.2], [494, 0.1], [440, 0.1], [392, 0.4]],
    [[440, 0.2], [440, 0.1], [494, 0.1], [523, 0.4]], [[587, 0.2], [523, 0.2], [494, 0.2], [523, 0.35]]] },
  eisenbahn: { name: "🚂 Eisenbahn-Lied", tempo: 950, noten: [
    [[330, 0.12], [392, 0.12], [330, 0.12], [392, 0.12], [523, 0.3]], [[494, 0.12], [440, 0.12], [392, 0.12], [440, 0.12], [494, 0.3]],
    [[523, 0.12], [587, 0.12], [523, 0.12], [587, 0.12], [659, 0.3]], [[587, 0.15], [523, 0.15], [494, 0.15], [523, 0.35]]] },
  tropfen: { name: "💧 Tropfen-Lied", tempo: 1100, noten: [
    [[880, 0.15], [784, 0.15], [659, 0.3]], [[698, 0.15], [659, 0.15], [587, 0.3]],
    [[659, 0.15], [587, 0.15], [523, 0.3]], [[587, 0.15], [659, 0.15], [523, 0.45]]] },
  sterne: { name: "⭐ Sternen-Lied", tempo: 1300, noten: [
    [[523, 0.3], [784, 0.3], [659, 0.4]], [[698, 0.3], [659, 0.3], [587, 0.4]],
    [[587, 0.3], [698, 0.3], [659, 0.4]], [[587, 0.3], [494, 0.3], [523, 0.5]]] },
  tanz: { name: "💃 Tanz-Lied", tempo: 900, noten: [
    [[440, 0.15], [523, 0.15], [659, 0.15], [523, 0.25]], [[494, 0.15], [587, 0.15], [698, 0.15], [587, 0.25]],
    [[523, 0.15], [659, 0.15], [784, 0.15], [659, 0.25]], [[587, 0.15], [494, 0.15], [440, 0.35]]] },
};
/* 8.0.32: Lied für einen Timer-Schritt ohne eigene Wahl - passend zum Text, sonst jedes Mal ein anderes in der Liste.
 * schritte = alle Schritte der Liste, nr = Index des Schritts. Gibt eine Lied-id zurück. */
const LIED_PASST = [[/zahn|zähne/i, "zaehne"], [/aufräum|aufraeum|zimmer/i, "aufraeumen"], [/anzieh|anzug|kleid/i, "anziehen"],
                    [/wasch|dusch|bad/i, "waschen"], [/schlaf|bett|lesen|ruhe/i, "ruhig"]];
export function liedFuerSchritt(schritte, nr) {
  const ids = Object.keys(LIEDER);
  const zahl = schritte.map((s) => !!s.timer);
  const wahl = schritte.map((s) => s.timer && String(s.lied || "").startsWith("lied:") ? s.lied.slice(5) : "");
  /* 1. von Hand gewählte Lieder, 2. passend zum Text (erster Schritt bekommt es), 3. Rest der Reihe nach ohne Doppelte */
  const vergeben = new Set(wahl.filter(Boolean));
  schritte.forEach((s, i) => {
    if (!zahl[i] || s.lied) return;
    const id = (LIED_PASST.find(([re]) => re.test(s.text || "")) || [])[1];
    if (id && !vergeben.has(id)) { wahl[i] = id; vergeben.add(id); }
  });
  schritte.forEach((s, i) => {
    if (!zahl[i] || s.lied || wahl[i]) return;
    wahl[i] = ids.find((k) => !vergeben.has(k) && k !== "ruhig") || ids[i % ids.length];
    vergeben.add(wahl[i]);
  });
  return wahl[nr] || "zaehne";
}
/** spielt ein Lied im Takt, bis stopp() - id aus LIEDER oder "zufall" */
export function liedSpielen(id, laut = 0.18) {
  const namen = Object.keys(LIEDER);
  const lied = LIEDER[id === "zufall" ? namen[Math.floor(Math.random() * namen.length)] : id] || LIEDER.zaehne;
  let takt = 0;
  const melden = (an) => window.dispatchEvent(new CustomEvent("ff-lied", { detail: an }));            /* v10: der Player macht solange Pause */
  const spiele = () => {
    if (lied.takte) ton(lied.takte[takt % lied.takte.length], { laut });
    else melodie(lied.noten[takt % lied.noten.length], laut);
    takt++;
  };
  melden(true);
  spiele();
  const uhr = setInterval(spiele, lied.tempo);
  return () => { clearInterval(uhr); melden(false); };
}
function melodie(noten, laut) {
  try {
    tonWach();
    let t = audio.currentTime + 0.02;
    for (const [f, d] of noten) {
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = "triangle"; o.frequency.value = f;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(laut, t + 0.02); g.gain.exponentialRampToValueAtTime(0.001, t + d);
      o.connect(g).connect(audio.destination); o.start(t); o.stop(t + d + 0.02);
      t += d;
    }
    tonRuhe(t);
  } catch (_) { /* ohne Ton */ }
}

const LAUT = 0.28;          /* vorher 0.12 - am Fernseher/über die Klinke war es zu leise */

/* 6.9.24: gemeinsamer Ausgang für alle Töne - Kompressor (nichts übersteuert, auch wenn viele Töne zusammenkommen)
   und ein leichtes Echo für etwas Raum. Wird einmal gebaut. */
let ausgang = null;
function bus() {
  if (ausgang) return ausgang;
  const komp = audio.createDynamicsCompressor();
  komp.threshold.value = -18; komp.knee.value = 12; komp.ratio.value = 4; komp.attack.value = 0.004; komp.release.value = 0.2;
  const sanft = audio.createBiquadFilter();                    /* nimmt die harte Spitze aus Dreieck/Rechteck */
  sanft.type = "lowpass"; sanft.frequency.value = 5200;
  const echo = audio.createDelay(0.5), rueck = audio.createGain(), nass = audio.createGain();
  echo.delayTime.value = 0.13; rueck.gain.value = 0.22; nass.gain.value = 0.16;
  sanft.connect(komp);
  sanft.connect(echo); echo.connect(rueck).connect(echo); echo.connect(nass).connect(komp);
  komp.connect(audio.destination);
  ausgang = sanft;
  return ausgang;
}

/* 6.9.40: Klang je Ereignis (Eltern-Seite → Aussehen → Klänge). Leer = eingebauter Ton, "stumm" = still, sonst eine
   Datei vom Server (Archiv-Klang oder eigener Klang aus einem Klang-Ordner). Bedienung kann leiser gestellt werden. */
let klangWahl = { ereignisse: {}, bedienung_laut: 100 };
const BEDIENUNG = { bewegen: "tasten", anschlag: "tasten", ok: "ok", fehler: "fehler" };
const klangDateien = new Map();
export function setzeKlaenge(k) {
  klangWahl = { ereignisse: (k && k.ereignisse) || {}, bedienung_laut: k && Number.isInteger(k.bedienung_laut) ? k.bedienung_laut : 100 };
}
function spieleDatei(id, laut) {
  let a = klangDateien.get(id);
  if (!a) { a = new Audio("/api/klang?id=" + encodeURIComponent(id)); a.preload = "auto"; klangDateien.set(id, a); }
  a.volume = Math.max(0, Math.min(1, laut));
  try { a.currentTime = 0; } catch (_) { /* noch nicht geladen */ }
  a.play().catch(() => { /* ohne Ton weiter */ });
}
/** Ereignis-Klang (stern, geschafft, franzi, kauf): Wahl der Eltern, sonst der eingebaute Ton `ersatz`. */
/* 6.9.57: Franzis Antennen zeigen richtig (grün) / falsch (rot) */
const BLINK = { stern: "gruen", geschafft: "gruen", franzi: "gruen", kauf: "gruen", fehler: "rot", sieg: "gruen", punkt: "gruen", verloren: "rot" };

export function ereignis(id, ersatz) {
  franziBlinken(BLINK[id]);
  const k = klangWahl.ereignisse[id];
  if (k === "stumm") return;
  if (k) { spieleDatei(k, 1); return; }
  ton(ersatz);
}

/* 8.0.179: Solange ein Mikro-Spiel genau hinhört (Bass-Abenteuer), bleiben die Systemgeräusche still - das Mikro
   hörte sie sonst als eigenen Ton (falsche Fehlversuche, ein Fehler-Klang löste den nächsten aus). */
let systemStill = false, effektAnteil = 1;
/* v10: Läuft Musik im Hintergrund, sind die Spieltöne nur halb so laut */
export function effekteLeiser(an) { effektAnteil = an ? .5 : 1; }
export const musikDaneben = () => effektAnteil < 1;
export function systemgeraeuscheStill(an) { systemStill = Boolean(an); }
export const systemgeraeuscheSindStill = () => systemStill;

export function ton(art, { dauer = null, laut = LAUT, faktor = 1 } = {}) {   /* 6.9.16: faktor = Tonhöhe (Combo) */
  if (art === "fehler" || art === "sieg" || art === "verloren") franziBlinken(BLINK[art]);
  if (systemStill) return;
  laut *= effektAnteil;
  const bed = BEDIENUNG[art];
  if (bed) {
    const k = klangWahl.ereignisse[bed], anteil = klangWahl.bedienung_laut / 100;
    if (k === "stumm" || anteil <= 0) return;
    if (k) { spieleDatei(k, anteil); return; }
    laut *= anteil;
  }
  try {
    tonWach();
    let t = audio.currentTime;
    const welt = WELT_TOENE[document.body?.dataset.thema];
    const eigen = welt && welt[art];
    if (eigen) laut *= welt.laut;
    const ziel_ = bus();
    for (const [frequenz, laenge, ziel] of eigen || TOENE[art] || []) {
      const dauerHier = dauer ?? laenge;
      const pegel = audio.createGain();
      /* Grundton + (ohne Welt-Klang) ein leiser Oberton eine Oktave höher - klingt runder, fast wie eine kleine Glocke */
      const teile = eigen ? [[1, 1, welt.typ]] : [[1, 1, "triangle"], [2, 0.18, "sine"]];
      for (const [mal, anteil, typ] of teile) {
        const osz = audio.createOscillator(), teilPegel = audio.createGain();
        osz.type = typ;
        osz.frequency.setValueAtTime(frequenz * faktor * mal, t);
        if (ziel) osz.frequency.exponentialRampToValueAtTime(ziel * faktor * mal, t + dauerHier);
        teilPegel.gain.value = anteil;
        osz.connect(teilPegel).connect(pegel);
        osz.start(t);
        osz.stop(t + dauerHier + 0.08);
      }
      pegel.gain.setValueAtTime(0.0001, t);
      pegel.gain.exponentialRampToValueAtTime(laut, t + 0.012);
      pegel.gain.setValueAtTime(laut, t + dauerHier * 0.45);
      pegel.gain.exponentialRampToValueAtTime(0.0001, t + dauerHier + 0.06);       /* weich ausklingen */
      pegel.connect(ziel_);
      t += dauerHier * 0.9;
    }
    tonRuhe(t + 0.5);
  } catch (_) { /* ohne Ton weiter */ }
}

/* ------------------------------------------------------------ Halten (Tastatur, Fernbedienung, Joypad)
   Tastatur und Fernbedienung halten eine Pfeiltaste wirklich gedrückt (keydown … keyup). Der Joypad kommt über eingabe.py
   als einzelne Tastendrücke mit Wiederholung an; damit Spiele trotzdem wissen, ob eine Richtung noch gehalten wird, meldet
   eingabe.py in Spielen F16 („die nächste Richtung hält der Joypad“) und F15 („losgelassen“). Spiele fragen nur
   gehalten(t) und beimLoslassen(fn) - welches Gerät es war, ist ihnen egal. */
const PFEILE = new Set(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]);
const halt = { tasten: new Set(), pad: null, padNaechste: false, wiederholt: false, hoerer: new Set() };
function losMelden(t) { for (const fn of [...halt.hoerer]) { try { fn(t); } catch (e) { console.warn("[loslassen]", e); } } }
/** Nur für eingabe.py-Marken und Tests: Tastendruck (unten) oder Loslassen verarbeiten. */
export function eingabeVerfolgen(taste, unten, wiederholt = false) {
  if (taste === "F16") { if (unten) halt.padNaechste = true; return; }
  if (taste === "F15") {
    if (!unten) return;
    const alt = halt.pad;
    halt.pad = null; halt.padNaechste = false;
    if (alt && !halt.tasten.has(alt)) losMelden(alt);
    return;
  }
  if (!PFEILE.has(taste)) return;
  if (unten) {
    halt.wiederholt = wiederholt || halt.tasten.has(taste) || (halt.pad === taste && !halt.padNaechste);
    if (halt.padNaechste) { halt.pad = taste; halt.padNaechste = false; }
    halt.tasten.add(taste);
  } else {
    halt.tasten.delete(taste);
    if (halt.pad !== taste) losMelden(taste);
  }
}
/** Wird diese Richtung gerade gehalten (Tastatur, Fernbedienung oder Joypad)? */
export function gehalten(taste) { return halt.tasten.has(taste) || halt.pad === taste; }
/** War der letzte Pfeil-Druck nur die Wiederholung einer gehaltenen Richtung? (Spiele mit Schritt + Gleiten) */
export function wiederholt() { return halt.wiederholt; }
/** fn(taste), sobald eine Richtung wirklich losgelassen wird - nicht bei den Einzeldrücken des Joypads. Rückgabe: abmelden */
export function beimLoslassen(fn) { halt.hoerer.add(fn); return () => halt.hoerer.delete(fn); }
function haltLeeren() {
  const alle = new Set([...halt.tasten, halt.pad].filter(Boolean));
  halt.tasten.clear(); halt.pad = null; halt.padNaechste = false;
  for (const t of alle) losMelden(t);
}
if (typeof window !== "undefined" && window.addEventListener) {
  /* Fenster-Ebene, Einfangphase: läuft vor der Startseite (document) und vor jedem Spiel */
  const code = (e) => (/^F1[56]$/.test(e.code) ? e.code : e.key);
  window.addEventListener("keydown", (e) => eingabeVerfolgen(code(e), true, e.repeat), true);
  window.addEventListener("keyup", (e) => eingabeVerfolgen(code(e), false), true);
  window.addEventListener("blur", haltLeeren);
}

/* ------------------------------------------------------------ Pause (Start-Knopf am Joypad, Taste P)
   Spiele mit eigenem Takt setzen steuer.pausierbar = true. Fängt das Spiel P nicht selbst ab, hält die Startseite den
   Takt an und zeigt ein Pause-Schild; Start, OK oder P geht weiter, STOP wie immer zurück. */
const TAKTE = new Set();
let pauseSchild = null;
function pauseWeg() {
  if (!pauseSchild) return;
  pauseSchild.takt.pausiert = false;
  pauseSchild.takt.beiPause?.(false);
  pauseSchild.knoten.remove();
  pauseSchild = null;
}
/** Ist gerade ein Spiel über den Start-Knopf angehalten? */
export function pausiert() { return Boolean(pauseSchild); }
/** Start/P: laufendes Spiel anhalten oder weiter. true, wenn es ein pausierbares Spiel gab. */
export function pauseTaste() {
  if (pauseSchild) { pauseWeg(); ton("ok"); return true; }
  const t = [...TAKTE].reverse().find((s) => s.pausierbar && !s.pausiert);
  if (!t) return false;
  t.pausiert = true;
  t.beiPause?.(true);                  /* 8.0.278: z. B. Handy-Spiele halten die Runden-Uhr auf dem Server an */
  const knoten = el("div", { class: "pause-schild", role: "status" },
    el("div", { class: "pause-gross", text: "⏸ Pause" }),
    el("div", { class: "pause-klein" }, padKnopf("start"), " oder ", padKnopf("a"), " weiter · ", padKnopf("b"), " zurück"));
  (document.querySelector("#overlay-wurzel .overlay") || document.body).append(knoten);
  pauseSchild = { takt: t, knoten };
  ton("bewegen");
  return true;
}
export const spielPausiert = () => Boolean(pauseSchild);
/** Während der Pause: Start/OK/P geht weiter, STOP beendet die Pause und geht an das Spiel (zurück), alles andere ruht. */
export function pauseEingabe(taste) {
  if (!pauseSchild) return false;
  if (taste === "p" || taste === "P" || taste === "Enter" || taste === " ") { pauseTaste(); return true; }
  if (taste === "Escape" || taste === "Backspace") { pauseWeg(); return false; }
  return true;
}

/** v10: Entscheidet, ob jedes oder nur jedes zweite Bild gezeichnet wird. Kommt ein Gerät bei 60 Bildern dauernd zu spät, sind
 *  30 gleichmäßige Bilder ruhiger fürs Auge als 40 bis 50 unregelmäßige. Nachgerechnet wird je 90 Bilder; läuft es mit 30 lange
 *  leicht, gibt es einen neuen Versuch mit 60 (höchstens drei im selben Spiel, sonst pendelt es). */
export function bildtakt() {
  let jedes = 1, zaehler = 0, spaet = 0, warm = 45, ruhig = 0, versuche = 0, nr = 0;
  return {
    get jedes() { return jedes; },
    /** delta: Abstand zum vorigen Bild, arbeit: Rechenzeit des letzten gezeichneten Bildes (ms). true: jetzt zeichnen */
    dran(delta, arbeit) {
      nr++;
      if (warm > 0) { warm--; return true; }
      if (delta < 200) { zaehler++; if (delta > 25) spaet++; }
      if (zaehler >= 90) {
        if (jedes === 1 && spaet > 22) { jedes = 2; ruhig = 0; }
        else if (jedes === 2) { ruhig = spaet < 4 && arbeit < 7 ? ruhig + 1 : 0; if (ruhig >= 10 && versuche < 3) { jedes = 1; versuche++; warm = 20; } }
        zaehler = spaet = 0;
      }
      return nr % jedes === 0;
    },
  };
}

/** Fester Logiktakt (schritt in ms) + zeichne(anteil 0..1). Pausiert bei verstecktem Fenster. */
export function takt(schritt, logik, zeichne) {
  let laeuft = true, rest = 0, zuletzt = performance.now(), id = 0, vorher = zuletzt, arbeit = 0, still = false;
  const bilder = bildtakt();
  const steuerung = {
    schritt,
    pausiert: false,
    pausierbar: false,                 /* true: der Start-Knopf (P) hält dieses Spiel an (pauseTaste) */
    beiPause: null,                    /* 8.0.278: (an) => …, wenn die Pause beginnt oder endet */
    stopp() { laeuft = false; cancelAnimationFrame(id); TAKTE.delete(steuerung); if (pauseSchild?.takt === steuerung) pauseWeg(); },
  };
  TAKTE.add(steuerung);
  function rahmen(jetzt) {
    if (!laeuft) return;
    id = requestAnimationFrame(rahmen);
    const abstand = jetzt - vorher; vorher = jetzt;
    if (steuerung.pausiert) {                                                       /* v10: Pause - einmal zeichnen, dann Ruhe */
      zuletzt = jetzt;
      if (!still) { still = true; zeichne(0); }
      return;
    }
    still = false;
    if (!bilder.dran(abstand, arbeit)) return;
    const delta = Math.min(250, jetzt - zuletzt), t0 = performance.now();
    zuletzt = jetzt;
    if (!document.hidden) {
      rest += delta;
      while (rest >= steuerung.schritt) { rest -= steuerung.schritt; logik(); if (!laeuft) return; }
    }
    zeichne(rest / steuerung.schritt);
    arbeit = performance.now() - t0;
  }
  id = requestAnimationFrame(rahmen);
  return steuerung;
}

/** 8.0.144 (F2): Hafter - sammelt alles, was ein Spiel beim Schließen wieder abbauen muss (Ereignisse, Zeitgeber, Takte,
 *  eigene Aufräumer). Statt in stopp() jedes removeEventListener/clearInterval einzeln zu wiederholen:
 *    const h = hafter(); h.an(window, "resize", groesse); const uhr = h.intervall(tick, 1000);   // uhr() hält nur diese an
 *    const steuer = h.takt(1000 / 30, logik, zeichne); h.spaeter(() => fertig(), 600); ... stopp() { h.alles(); }
 *  alles() ist mehrfach aufrufbar; Fehler eines Aufräumers halten die übrigen nicht auf. */
export function hafter() {
  let liste = [];
  const merke = (weg) => { liste.push(weg); return weg; };
  return {
    an(ziel, typ, fn, opt) { ziel.addEventListener(typ, fn, opt); return merke(() => ziel.removeEventListener(typ, fn, opt)); },
    intervall(fn, ms) { const id = setInterval(fn, ms); return merke(() => clearInterval(id)); },
    spaeter(fn, ms) { const id = setTimeout(fn, ms); return merke(() => clearTimeout(id)); },
    takt(a, logik, zeichne) {                         /* haft.takt(schritt, logik, zeichne) startet und merkt sich einen Takt */
      const t = typeof a === "number" ? takt(a, logik, zeichne) : a;
      merke(() => t.stopp());
      return t;
    },
    weg(fn) { return merke(fn); },
    get anzahl() { return liste.length; },
    alles() {
      const jetzt = liste; liste = [];
      for (const weg of jetzt.reverse()) { try { weg(); } catch (e) { console.warn("Aufräumen:", e); } }
    },
  };
}

export function kopf(box, titel, hilfe) {
  const hilfeKnoten = tastenHilfe(el("div", { class: "hilfe", text: hilfe }));
  const punkte = el("div", { class: "punkte" });
  box.append(el("div", { class: "overlay-kopf" }, el("h2", {}, ...mitBild(anrede(titel), "icon kopf-icon")), punkte, hilfeKnoten));
  const inhalt = el("div", { class: "overlay-inhalt" });
  box.append(inhalt);
  return { inhalt, punkte, hilfe: hilfeKnoten };
}

export function canvasScharf(canvas, breite, hoehe) {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(breite * dpr);
  canvas.height = Math.round(hoehe * dpr);
  canvas.style.width = breite + "px";
  canvas.style.height = hoehe + "px";
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  return g;
}

/** Auswahl-Menü aus Knöpfen (links/rechts/hoch/runter, OK). Rückgabe {taste, knoepfe}. */
export function menue(box, eintraege, gewaehlt = 0) {
  const reihe = el("div", { class: "knopfreihe gross" });            /* 6.0: Auswahl groß wie Kacheln */
  const knoepfe = eintraege.map((e, i) => {
    const k = el("button", { class: "knopf", type: "button", tabindex: "-1", text: e.text });
    k.addEventListener("click", () => e.aktion());
    if (e.gruppe) reihe.append(el("div", { class: "menue-gruppe", text: e.gruppe }));   /* 8.0.210: Zwischenüberschrift, neue Reihe */
    reihe.append(k);
    return k;
  });
  box.append(reihe);
  let i = gewaehlt;
  const zeige = () => knoepfe.forEach((k, n) => k.classList.toggle("gewaehlt", n === i));
  zeige();
  /* 8.0.208: hoch/runter springt in Karten-Rastern zur Karte darüber/darunter (nächste Spalte), sonst wie bisher der Reihe nach */
  const senkrecht = (richtung) => {
    const r = knoepfe.map((k) => k.getBoundingClientRect());
    const jetzt = r[i];
    if (!jetzt || !jetzt.height) return -1;
    const mx = jetzt.left + jetzt.width / 2, my = jetzt.top + jetzt.height / 2;
    let best = -1, bestWert = Infinity;
    r.forEach((q, n) => {
      if (n === i || !q.height) return;
      const dy = (q.top + q.height / 2 - my) * richtung;
      if (dy < jetzt.height / 2) return;                                  /* nicht in derselben Reihe */
      const wert = dy * 4 + Math.abs(q.left + q.width / 2 - mx);
      if (wert < bestWert) { bestWert = wert; best = n; }
    });
    return best;
  };
  return {
    knoepfe,
    taste(t) {
      if (t === "ArrowUp" || t === "ArrowDown") {
        const n = senkrecht(t === "ArrowDown" ? 1 : -1);
        if (n >= 0) { i = n; zeige(); ton("bewegen"); return true; }
      }
      if (t === "ArrowLeft" || t === "ArrowUp") { i = (i + knoepfe.length - 1) % knoepfe.length; zeige(); ton("bewegen"); return true; }
      if (t === "ArrowRight" || t === "ArrowDown") { i = (i + 1) % knoepfe.length; zeige(); ton("bewegen"); return true; }
      if (t === "Enter" || t === " ") { eintraege[i].aktion(); return true; }
      if (/^[1-9]$/.test(t) && eintraege[+t - 1]) { eintraege[+t - 1].aktion(); return true; }
      return false;
    },
  };
}

export function konfetti(box) {
  const canvas = el("canvas", { style: "position:fixed;inset:0;pointer-events:none;z-index:35" });
  box.append(canvas);
  const g = canvasScharf(canvas, innerWidth, innerHeight);
  const teile = Array.from({ length: 90 }, () => ({
    x: Math.random() * innerWidth, y: -20 - Math.random() * innerHeight * 0.5,
    v: 2 + Math.random() * 4, f: `hsl(${Math.random() * 360} 90% 60%)`, s: 6 + Math.random() * 6,
  }));
  let n = 0;
  const schritt = () => {
    g.clearRect(0, 0, innerWidth, innerHeight);
    for (const t of teile) { t.y += t.v; g.fillStyle = t.f; g.fillRect(t.x, t.y, t.s, t.s * 0.6); }
    if (++n < 150) requestAnimationFrame(schritt); else canvas.remove();
  };
  requestAnimationFrame(schritt);
  /* 6.0: Franzi jubelt mit */
  const f = franzi("jubel", "franzi-konfetti");   /* 6.9.8: eigene Klasse - „franzi-jubel“ trägt jede jubelnde Franzi */
  box.append(f);
  setTimeout(() => f.remove(), 2600);
}
