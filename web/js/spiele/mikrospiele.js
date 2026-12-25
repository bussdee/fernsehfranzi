/* FernsehFranzi 8.0.124 - neue Mikro-Spiele (Stimm-Spiele-Menü). Alle mit derselben Schnittstelle wie stimmspiele.js:
 *   spiel(box, inhalt, punkte, hilfe, mik, fertig) → { taste(t, losgelassen), stopp() }
 *
 *   (8.0.213: Klatsch-Trommel, Pusteblume und Tier-Stimmen aussortiert)
 *   🦇 Echo-Höhle       Etwas rufen (2,5 s), die Höhle antwortet mit der eigenen Stimme: Echo, Mäuschen, Riese, Roboter.
 *                       Die Aufnahme bleibt nur im Speicher des Fernsehers und ist beim Verlassen weg.
 *
 * Ohne Mikro geht die Rakete mit den Tasten (Grundsatz 3); die Echo-Höhle braucht das Mikro.
 * DOM statt Daueranimation auf dem Canvas: kurze CSS-Übergänge, ein Takt mit 10–20 Schritten je Sekunde (Pi 3).
 */
import { el, franzi } from "../gemeinsam.js";
import { ton, hafter } from "./kern.js";
import { gemalt } from "./spielgrafik.js";
import { ctx } from "./bass-klang.js";

/* ------------------------------------------------------------ 🦇 Echo-Höhle */
const STIMMEN = [["🦇", "Echo", { rate: 1, echo: true }], ["🐭", "Mäuschen", { rate: 1.7 }], ["🐻", "Riese", { rate: 0.62 }],
                 ["🤖", "Roboter", { rate: 1, robot: true }], ["🔁", "Rückwärts", { rate: 1, rueck: true }]];
const AUFNAHME_MS = 2500;
export function echoHoehle(box, inhalt, punkte, hilfe, mik, fertig) {
  gemalt(inhalt, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  const a = ctx();
  const z = { wahl: 0, puffer: null, nimmt: false, aus: false, quelle: null, gespielt: 0 };
  hilfe.textContent = "OK = rufen (aufnehmen) · ← → Stimme · ↓ nochmal abspielen · STOP Ende";
  const karten = STIMMEN.map(([sym, name]) => el("div", { class: "eh2-stimme" }, el("span", { text: sym }), el("b", { text: name })));
  const satz = el("div", { class: "eh2-satz", text: mik ? "Drück OK und ruf etwas in die Höhle!" : "Die Echo-Höhle braucht das USB-Mikro." });
  const ring = el("div", { class: "eh2-ring" }, el("span", { text: "🎤" }));
  inhalt.replaceChildren(el("div", { class: "eh2-wurzel" }, el("div", { class: "eh2-hoehle" }, ring, el("div", { class: "eh2-tropfen", text: "💧" })),
    satz, el("div", { class: "eh2-reihe" }, ...karten)));
  const zeigeWahl = () => karten.forEach((k, i) => k.classList.toggle("gewaehlt", i === z.wahl));
  zeigeWahl();
  punkte.textContent = "";
  function abspielen() {
    if (!z.puffer || z.aus) return;
    z.quelle?.stop?.();
    const [, name, art] = STIMMEN[z.wahl];
    let puffer = z.puffer;
    if (art.rueck) {                                         /* rückwärts: Kopie mit umgedrehten Proben */
      puffer = a.createBuffer(z.puffer.numberOfChannels, z.puffer.length, z.puffer.sampleRate);
      for (let k = 0; k < puffer.numberOfChannels; k++) puffer.getChannelData(k).set(Float32Array.from(z.puffer.getChannelData(k)).reverse());
    }
    const q = a.createBufferSource(); q.buffer = puffer; q.playbackRate.value = art.rate;
    let ende = q;
    if (art.robot) {                                         /* Ringmodulation mit 50 Hz */
      const mod = a.createGain(), osz = a.createOscillator(); osz.frequency.value = 50; mod.gain.value = 0;
      osz.connect(mod.gain); q.connect(mod); ende = mod; osz.start(); q.addEventListener("ended", () => osz.stop());
    }
    const laut = a.createGain(); laut.gain.value = 0.9;
    ende.connect(laut).connect(a.destination);
    if (art.echo) {                                          /* Echo: Verzögerung mit Rückkopplung */
      const d = a.createDelay(1), r = a.createGain(); d.delayTime.value = 0.32; r.gain.value = 0.45;
      laut.connect(d); d.connect(r).connect(d); r.connect(a.destination);
    }
    q.start();
    z.quelle = q;
    z.gespielt++;
    ring.classList.add("spielt"); q.addEventListener("ended", () => ring.classList.remove("spielt"));
    satz.textContent = `${STIMMEN[z.wahl][0]} ${name}: so klingst du! (← → andere Stimme · OK neu rufen)`;
  }
  async function aufnehmen() {
    if (!mik?.ac || z.nimmt) return;
    z.nimmt = true;
    satz.textContent = "🔴 Jetzt rufen!";
    ring.classList.add("nimmt");
    /* Proben direkt aus dem Mikro-Knoten sammeln (AudioWorklet-frei: ScriptProcessor reicht für 2,5 s) */
    const quell = mik.ac, n = Math.round(quell.sampleRate * AUFNAHME_MS / 1000), daten = new Float32Array(n);
    let pos = 0;
    const proc = quell.createScriptProcessor(2048, 1, 1), still = quell.createGain(); still.gain.value = 0;
    proc.onaudioprocess = (e) => {
      const ein = e.inputBuffer.getChannelData(0);
      const k = Math.min(ein.length, n - pos);
      for (let i = 0; i < k; i++) daten[pos + i] = ein[i] / 4;   /* mikro.js verstärkt ×4 - wieder auf normale Lautstärke */
      pos += k;
    };
    mik.knoten.connect(proc); proc.connect(still).connect(quell.destination);
    await new Promise((f) => haft.spaeter(f, AUFNAHME_MS + 120));
    mik.knoten.disconnect(proc); proc.disconnect(); still.disconnect();
    ring.classList.remove("nimmt");
    z.nimmt = false;
    if (z.aus) return;
    let spitze = 0;
    for (let i = 0; i < pos; i++) spitze = Math.max(spitze, Math.abs(daten[i]));
    if (spitze < 0.02) { satz.textContent = "Ich habe nichts gehört – nochmal lauter rufen (OK)!"; ton("fehler"); return; }
    for (let i = 0; i < pos; i++) daten[i] = Math.max(-1, Math.min(1, daten[i] * (0.8 / spitze)));   /* auf gute Lautstärke bringen */
    z.puffer = a.createBuffer(1, pos, quell.sampleRate);
    z.puffer.getChannelData(0).set(daten.subarray(0, pos));
    abspielen();
  }
  return {
    taste(t, losgelassen) {
      if (losgelassen) return false;
      if (t === "Enter" || t === " ") { aufnehmen(); return true; }
      if (t === "ArrowLeft" || t === "ArrowRight") {
        z.wahl = (z.wahl + (t === "ArrowLeft" ? STIMMEN.length - 1 : 1)) % STIMMEN.length;
        zeigeWahl(); ton("bewegen"); abspielen(); return true;
      }
      if (t === "ArrowDown" || t === "ArrowUp") { abspielen(); return true; }
      return true;
    },
    stopp() { haft.alles(); z.aus = true; z.quelle?.stop?.(); z.puffer = null; },
  };
}

/* ------------------------------------------------------------ 🚀 Franzi-Rakete (8.0.132)
 * Lauter = die Rakete steigt, leise = sie sinkt (Pegel, nicht Tonhöhe). Sterne einsammeln, Wolken ausweichen; 45 s.
 * Ohne Mikro: ↑ / OK halten = Schub. 20 Schritte je Sekunde, nur transform/left - schont den Pi 3. */
const RAKETE_S = 45;
export function franziRakete(box, inhalt, punkte, hilfe, mik, fertig) {
  gemalt(inhalt, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  const z = { h: 0.15, schub: 0, sterne: 0, treffer: 0, dinge: [], aus: false, schritt: 0, wackel: 0 };
  hilfe.textContent = (mik ? "Laut = hoch, leise = runter · " : "") + "↑ halten oder OK tippen = Schub · STOP Ende";
  const rakete = el("div", { class: "fr-rakete" }, el("span", { class: "fr-schiff", text: "🚀" }), el("div", { class: "fr-figur" }, franzi("froh", "kt-figur")),
                    el("i", { class: "fr-flamme" }));
  const himmel = el("div", { class: "fr-himmel" });
  const satz = el("div", { class: "fr-satz", text: mik ? "Mach Krach – die Rakete fliegt!" : "Halte ↑ gedrückt – die Rakete fliegt!" });
  inhalt.replaceChildren(el("div", { class: "fr-wurzel" }, el("div", { class: "fr-sterne-hg" }), himmel, rakete, satz));
  const RX = 0.18;                                          /* Rakete steht links, die Welt kommt von rechts */
  function neuesDing() {
    const wolke = Math.random() < 0.35 + Math.min(0.2, z.schritt / 3000);
    const d = { x: 1.08, y: 0.08 + Math.random() * 0.84, wolke, k: el("span", { class: "fr-ding" + (wolke ? " wolke" : ""), text: wolke ? "☁️" : "⭐" }) };
    himmel.append(d.k);
    z.dinge.push(d);
  }
  const steuer = haft.takt(50, () => {                     /* 8.0.278: Takt statt Intervall - der Start-Knopf hält ihn an */
    if (z.aus) return;
    z.schritt++;
    let ziel = z.h - 0.025;                                  /* ohne Schub sinkt sie langsam */
    if (mik) { const { laut } = mik.lies(); if (laut > 0.08) ziel = Math.min(1, laut / 0.55); }
    if (z.schub > 0) { ziel = Math.max(ziel, z.h + 0.06); z.schub--; }
    z.h = Math.max(0, Math.min(1, z.h + (ziel - z.h) * 0.25));
    const tempo = 0.012 + Math.min(0.01, z.schritt / 60000);
    if (z.schritt % 14 === 0) neuesDing();
    for (const d of z.dinge) {
      d.x -= tempo;
      d.k.style.transform = `translate(${(d.x * 100).toFixed(1)}cqw, ${((1 - d.y) * 100).toFixed(1)}cqh)`;
      if (!d.weg && Math.abs(d.x - RX) < 0.05 && Math.abs(d.y - z.h) < 0.1) {
        d.weg = true;
        if (d.wolke) { z.treffer++; z.wackel = 8; ton("fehler", { laut: 0.3 }); satz.textContent = "Uff, eine Wolke! ☁️"; }
        else { z.sterne++; ton("ok", { laut: 0.3 }); d.k.classList.add("hab"); satz.textContent = z.sterne % 5 === 0 ? `${z.sterne} Sterne! 🌟` : "⭐"; }
      }
    }
    z.dinge = z.dinge.filter((d) => { if (d.x < -0.1) { d.k.remove(); return false; } return true; });
    if (z.wackel > 0) z.wackel--;
    rakete.style.transform = `translate(${RX * 100}cqw, ${((1 - z.h) * 100).toFixed(1)}cqh) rotate(${z.wackel ? (z.wackel % 2 ? -14 : 14) : (ziel > z.h ? -8 : 6)}deg)`;
    rakete.classList.toggle("schub", ziel > z.h + 0.01);
    const rest = Math.max(0, Math.ceil(RAKETE_S - z.schritt / 20));
    punkte.textContent = `⭐ ${z.sterne} · ☁️ ${z.treffer} · ⏱ ${rest}`;
    if (rest <= 0) {
      z.aus = true; steuer.stopp();
      fertig(`🚀 ${z.sterne} Sterne gesammelt${z.treffer ? `, ${z.treffer}× in eine Wolke geflogen` : " – ohne eine Wolke!"}`, z.sterne);
    }
  }, () => {});
  steuer.pausierbar = true;
  return {
    taste(t, losgelassen) {
      if (losgelassen) return t === "Enter" || t === " " || t === "ArrowUp";
      if (t === "Enter" || t === " " || t === "ArrowUp") { z.schub = 4; return true; }
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight";
    },
    stopp() { haft.alles(); z.aus = true; },
  };
}
