/* FernsehFranzi 8.0.124 - neue Mikro-Spiele (Stimm-Spiele-Menü). Alle mit derselben Schnittstelle wie stimmspiele.js:
 *   spiel(box, inhalt, punkte, hilfe, mik, fertig) → { taste(t, losgelassen), stopp() }
 *
 *   🥁 Klatsch-Trommel  Franzi gibt den Takt vor (Punkt pulsiert), jeder Klatscher schlägt die Trommel. Im Takt = Stern.
 *                       Klatscher kommen aus dem Audio-Faden (einsatzHoerer) - schnell und genau, auch am Pi 3.
 *   🌼 Pusteblume       Pusten (gleichmäßiges Rauschen) lässt die Schirmchen fliegen; drei Blumen so schnell wie möglich.
 *   🦇 Echo-Höhle       Etwas rufen (2,5 s), die Höhle antwortet mit der eigenen Stimme: Echo, Mäuschen, Riese, Roboter.
 *                       Die Aufnahme bleibt nur im Speicher des Fernsehers und ist beim Verlassen weg.
 *
 * Ohne Mikro geht alles mit den Tasten (Grundsatz 3): OK = klatschen, OK halten = pusten; die Echo-Höhle braucht das Mikro.
 * DOM statt Daueranimation auf dem Canvas: kurze CSS-Übergänge, ein Takt mit 10–20 Schritten je Sekunde (Pi 3).
 */
import { el, franzi } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { ctx } from "./bass.js";
import { einsatzHoerer } from "./mikro.js";

/* kurzer synthetischer Trommelschlag (Bauch/Rand im Wechsel) - nur Web-Audio, keine Dateien */
function trommel(a, tief) {
  const t = a.currentTime, o = a.createOscillator(), g = a.createGain();
  o.type = "sine";
  o.frequency.setValueAtTime(tief ? 150 : 320, t);
  o.frequency.exponentialRampToValueAtTime(tief ? 50 : 120, t + 0.15);
  g.gain.setValueAtTime(0.5, t);
  g.gain.exponentialRampToValueAtTime(0.001, t + 0.2);
  o.connect(g).connect(a.destination);
  o.start(t); o.stop(t + 0.22);
}

/* ------------------------------------------------------------ 🥁 Klatsch-Trommel */
const TROMMEL_S = 40;
export function klatschTrommel(box, inhalt, punkte, hilfe, mik, fertig) {
  const a = ctx();
  const z = { schlaege: 0, imTakt: 0, serie: 0, beste: 0, aus: false, start: performance.now(), tempo: 600, hoerer: null, tief: false };
  hilfe.textContent = (mik ? "Klatsch im Takt mit dem Punkt · " : "") + "OK = klatschen · STOP Ende";
  const punkt = el("div", { class: "kt-punkt" });
  const figur = el("div", { class: "kt-franzi" }, franzi("froh", "kt-figur"));
  const fell = el("div", { class: "kt-trommel" }, el("span", { text: "🥁" }));
  const funken = el("div", { class: "kt-funken" });
  const zeile = el("div", { class: "kt-zeile" });
  inhalt.replaceChildren(el("div", { class: "kt-wurzel" }, el("div", { class: "kt-oben" }, punkt, zeile), el("div", { class: "kt-buehne" }, figur, fell, funken)));
  const zeit = () => (z.hoerer ? z.hoerer.zeitJetzt() : performance.now());
  const schlagNr = (t) => (t - z.takt0) / z.tempo;
  z.takt0 = zeit() + 1200;                                  /* kurzer Anlauf: 1,2 s, dann zählt der Takt */
  const zeige = () => {
    const rest = Math.max(0, Math.ceil(TROMMEL_S - (performance.now() - z.start) / 1000));
    punkte.textContent = `⭐ ${z.imTakt} im Takt · 🥁 ${z.schlaege} · 🔥 ${z.beste} · ⏱ ${rest}`;
  };
  function klatscher(t) {
    if (z.aus) return;
    z.schlaege++;
    trommel(a, z.tief = !z.tief);
    const nr = schlagNr(t), abstand = Math.abs(nr - Math.round(nr)) * z.tempo;
    const passt = nr > -0.3 && abstand <= Math.max(90, z.tempo * 0.18);
    if (passt) { z.imTakt++; z.serie++; z.beste = Math.max(z.beste, z.serie); } else z.serie = 0;
    fell.classList.remove("schlag"); fell.getBoundingClientRect(); fell.classList.add("schlag");
    figur.classList.remove("hops"); figur.getBoundingClientRect(); figur.classList.add("hops");
    const f = el("span", { class: "kt-funke" + (passt ? " gut" : ""), text: passt ? (z.serie >= 8 ? "🌟" : "⭐") : "·",
                           style: `left:${20 + Math.random() * 60}%;top:${10 + Math.random() * 50}%` });
    funken.append(f); setTimeout(() => f.remove(), 700);
    zeile.textContent = passt ? (z.serie >= 8 ? "Super-Serie! 🔥" : "Im Takt!") : "Hör auf den Punkt …";
    /* Wer gut im Takt ist, bekommt ein schnelleres Tempo (höchstens 400 ms je Schlag) */
    if (passt && z.serie > 0 && z.serie % 10 === 0 && z.tempo > 400) { z.tempo -= 50; z.takt0 = t; zeile.textContent = "Schneller! 🚀"; }
    zeige();
  }
  if (mik?.ac && mik.knoten) einsatzHoerer(mik.ac, mik.knoten, { aufEinsatz: (e) => klatscher(e.t) })
    .then((h) => { if (z.aus) h?.stopp(); else { z.hoerer = h; z.takt0 = zeit() + 1200; } });
  let letzterSchlag = -1;
  const uhr = setInterval(() => {
    const nr = Math.floor(schlagNr(zeit()));
    if (nr >= 0 && nr !== letzterSchlag) {                  /* Takt-Punkt blinkt, leiser Klick nur in den ersten 4 Schlägen */
      letzterSchlag = nr;
      punkt.classList.remove("puls"); punkt.getBoundingClientRect(); punkt.classList.add("puls");
      if (nr < 4) ton("bewegen", { laut: 0.04 });
    }
    zeige();
    if (performance.now() - z.start >= TROMMEL_S * 1000) ende();
  }, 50);
  function ende() {
    if (z.aus) return;
    z.aus = true; clearInterval(uhr); z.hoerer?.stopp();
    fertig(`🥁 ${z.imTakt} von ${z.schlaege} Schlägen im Takt, längste Serie ${z.beste}!`, z.imTakt);
  }
  zeige();
  return {
    taste(t, losgelassen) {
      if (losgelassen) return false;
      if (t === "Enter" || t === " ") { klatscher(zeit()); return true; }
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight" || t === "ArrowUp";
    },
    stopp() { z.aus = true; clearInterval(uhr); z.hoerer?.stopp(); },
  };
}

/* ------------------------------------------------------------ 🌼 Pusteblume */
const SCHIRMCHEN = 24, BLUMEN = 3;
export function pusteblume(box, inhalt, punkte, hilfe, mik, fertig) {
  const z = { blume: 0, rest: SCHIRMCHEN, start: performance.now(), aus: false, halten: 0, pusten: 0 };
  hilfe.textContent = (mik ? "Kräftig pusten! · " : "") + "OK gedrückt halten = pusten · STOP Ende";
  const kopf = el("div", { class: "pb-kopf" });
  const blume = el("div", { class: "pb-blume" }, kopf, el("div", { class: "pb-stiel" }));
  const wind = el("div", { class: "pb-wind" });
  const satz = el("div", { class: "pb-satz", text: "Puste die Pusteblume aus!" });
  const reihe = el("div", { class: "pb-reihe" });
  inhalt.replaceChildren(el("div", { class: "pb-wurzel" }, el("div", { class: "pb-sonne", text: "☀️" }), blume, wind, el("div", { class: "pb-unten" }, satz, reihe)));
  function neueBlume() {
    z.rest = SCHIRMCHEN;
    kopf.replaceChildren(...Array.from({ length: SCHIRMCHEN }, (_, i) => {
      const w = (i / SCHIRMCHEN) * Math.PI * 2;
      return el("i", { class: "pb-schirm", style: `--w:${Math.round(w * 180 / Math.PI)}deg;--d:${(i % 5) * 0.06}s` });
    }));
    reihe.replaceChildren(...Array.from({ length: BLUMEN }, (_, i) => el("span", { text: i < z.blume ? "✔️" : i === z.blume ? "🌼" : "⚪" })));
  }
  function wegpusten(n) {
    const frei = [...kopf.querySelectorAll(".pb-schirm:not(.weg)")];
    for (let i = 0; i < n && frei.length; i++) {
      const s = frei.splice(Math.floor(Math.random() * frei.length), 1)[0];
      s.style.setProperty("--wx", `${30 + Math.random() * 60}vw`); s.style.setProperty("--wy", `${-20 - Math.random() * 30}vh`);
      s.classList.add("weg");
      z.rest--;
    }
    if (z.rest <= 0) {
      z.blume++;
      ton("ok");
      if (z.blume >= BLUMEN) {
        z.aus = true; clearInterval(uhr);
        const s = ((performance.now() - z.start) / 1000).toFixed(1);
        satz.textContent = "Alle weggepustet! 🌬️";
        setTimeout(() => fertig(`🌼 Drei Pusteblumen in ${s} Sekunden!`, 1), 900);
      } else { satz.textContent = "Super! Noch eine …"; setTimeout(() => { if (!z.aus) neueBlume(); }, 700); }
    }
  }
  /* Pusten = gleichmäßig laut über mehrere Messungen (ein kurzer Knall bläst nichts weg) */
  const uhr = setInterval(() => {
    if (z.aus) return;
    let staerke = 0;
    if (mik) { const { laut } = mik.lies(); z.pusten = laut > 0.3 ? z.pusten + 1 : Math.max(0, z.pusten - 2); if (z.pusten >= 3) staerke = laut; }
    if (z.halten > 0) { staerke = Math.max(staerke, 0.6); z.halten--; }
    wind.style.opacity = staerke ? Math.min(1, staerke + 0.2).toFixed(2) : "0";
    blume.classList.toggle("wackelt", staerke > 0);
    if (staerke > 0 && z.rest > 0) wegpusten(staerke > 0.7 ? 2 : 1);
    punkte.textContent = `🌼 ${Math.min(z.blume + 1, BLUMEN)} / ${BLUMEN} · ⏱ ${((performance.now() - z.start) / 1000).toFixed(0)} s`;
  }, 100);
  neueBlume();
  return {
    taste(t, losgelassen) {
      if (losgelassen) return t === "Enter" || t === " ";
      if (t === "Enter" || t === " ") { z.halten = 3; return true; }   /* Tastenwiederholung hält das Pusten am Laufen */
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight" || t === "ArrowUp";
    },
    stopp() { z.aus = true; clearInterval(uhr); },
  };
}

/* ------------------------------------------------------------ 🦇 Echo-Höhle */
const STIMMEN = [["🦇", "Echo", { rate: 1, echo: true }], ["🐭", "Mäuschen", { rate: 1.7 }], ["🐻", "Riese", { rate: 0.62 }],
                 ["🤖", "Roboter", { rate: 1, robot: true }], ["🔁", "Rückwärts", { rate: 1, rueck: true }]];
const AUFNAHME_MS = 2500;
export function echoHoehle(box, inhalt, punkte, hilfe, mik, fertig) {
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
    await new Promise((f) => setTimeout(f, AUFNAHME_MS + 120));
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
    stopp() { z.aus = true; z.quelle?.stop?.(); z.puffer = null; },
  };
}

/* ------------------------------------------------------------ 🚀 Franzi-Rakete (8.0.132)
 * Lauter = die Rakete steigt, leise = sie sinkt (Pegel, nicht Tonhöhe). Sterne einsammeln, Wolken ausweichen; 45 s.
 * Ohne Mikro: ↑ / OK halten = Schub. 20 Schritte je Sekunde, nur transform/left - schont den Pi 3. */
const RAKETE_S = 45;
export function franziRakete(box, inhalt, punkte, hilfe, mik, fertig) {
  const z = { h: 0.15, schub: 0, sterne: 0, treffer: 0, dinge: [], aus: false, start: performance.now(), schritt: 0, wackel: 0 };
  hilfe.textContent = (mik ? "Laut = hoch, leise = runter · " : "") + "↑ oder OK halten = Schub · STOP Ende";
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
  const uhr = setInterval(() => {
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
    const rest = Math.max(0, Math.ceil(RAKETE_S - (performance.now() - z.start) / 1000));
    punkte.textContent = `⭐ ${z.sterne} · ☁️ ${z.treffer} · ⏱ ${rest}`;
    if (rest <= 0) {
      z.aus = true; clearInterval(uhr);
      fertig(`🚀 ${z.sterne} Sterne gesammelt${z.treffer ? `, ${z.treffer}× in eine Wolke geflogen` : " – ohne eine Wolke!"}`, z.sterne);
    }
  }, 50);
  return {
    taste(t, losgelassen) {
      if (losgelassen) return t === "Enter" || t === " " || t === "ArrowUp";
      if (t === "Enter" || t === " " || t === "ArrowUp") { z.schub = 4; return true; }
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight";
    },
    stopp() { z.aus = true; clearInterval(uhr); },
  };
}

/* ------------------------------------------------------------ 🐮 Tier-Stimmen-Quiz (8.0.132)
 * Ein Tier erscheint, das Kind macht sein Geräusch nach. Gezählt wird nur „etwas Lautes, gut eine halbe Sekunde lang“ –
 * keine Spracherkennung, nichts wird aufgenommen. 8 Tiere; nach 8 s macht Franzi es vor und das nächste kommt. */
const TIERE = [["🐮", "Kuh", "Muuuh!"], ["🐶", "Hund", "Wau wau!"], ["🐱", "Katze", "Miau!"], ["🐷", "Schwein", "Oink oink!"],
               ["🐸", "Frosch", "Quak quak!"], ["🦁", "Löwe", "Roaaar!"], ["🐔", "Huhn", "Gack gack!"], ["🐑", "Schaf", "Mähäh!"],
               ["🦆", "Ente", "Quak!"], ["🐴", "Pferd", "Wiiiehiii!"], ["🐝", "Biene", "Summ summ!"], ["🦉", "Eule", "Huu huu!"]];
const TIER_RUNDEN = 8, TIER_WARTEN_S = 8;
export function tierQuiz(box, inhalt, punkte, hilfe, mik, fertig) {
  const reihe = [...TIERE].sort(() => Math.random() - 0.5).slice(0, TIER_RUNDEN);
  const z = { nr: -1, geschafft: 0, laut: 0, seit: 0, aus: false, pause: false };
  hilfe.textContent = (mik ? "Mach das Tier nach – laut! · " : "") + "OK = Geräusch machen · STOP Ende";
  const tier = el("div", { class: "tq-tier" });
  const frage = el("div", { class: "tq-frage" });
  const blase = el("div", { class: "tq-blase", hidden: true });
  const balken = el("div", { class: "tq-balken" }, el("i"));
  const reiheBox = el("div", { class: "tq-reihe" });
  const figur = el("div", { class: "tq-franzi" }, franzi("froh", "kt-figur"));
  inhalt.replaceChildren(el("div", { class: "tq-wurzel" }, el("div", { class: "tq-buehne" }, figur, tier, blase), frage, balken, reiheBox));
  const zeigeReihe = () => reiheBox.replaceChildren(...reihe.map((t, i) => el("span", { class: i < z.nr ? "fertig" : i === z.nr ? "jetzt" : "", text: i < z.nr ? t[0] : i === z.nr ? "❓" : "⚪" })));
  function naechstes() {
    z.nr++;
    if (z.nr >= reihe.length) {
      z.aus = true; clearInterval(uhr);
      fertig(`🐮 ${z.geschafft} von ${reihe.length} Tieren nachgemacht!`, z.geschafft);
      return;
    }
    const [sym, name] = reihe[z.nr];
    tier.textContent = sym; tier.className = "tq-tier neu";
    frage.textContent = `Wie macht ${["Kuh", "Katze", "Ente", "Biene", "Eule"].includes(name) ? "die" : name === "Schaf" || name === "Huhn" || name === "Schwein" || name === "Pferd" ? "das" : "der"} ${name}?`;
    blase.hidden = true; z.laut = 0; z.seit = performance.now(); z.pause = false;
    zeigeReihe();
  }
  function geschafft(vonKind) {
    z.pause = true;
    const [, , ruf] = reihe[z.nr];
    if (vonKind) { z.geschafft++; ton("ok"); tier.className = "tq-tier freut"; blase.textContent = `${ruf} Super! ⭐`; }
    else { tier.className = "tq-tier"; blase.textContent = `Franzi: „${ruf}“`; ton("bewegen"); }
    blase.hidden = false;
    setTimeout(() => { if (!z.aus) naechstes(); }, 1800);
  }
  /* „Laut genug“ = 6 von 10 Messungen (je 80 ms) über der Schwelle - ein Klatscher allein reicht nicht */
  const UEBER = 0.18;
  const uhr = setInterval(() => {
    if (z.aus || z.pause) return;
    const laut = mik ? mik.lies().laut : 0;
    z.laut = laut > UEBER ? Math.min(10, z.laut + 1) : Math.max(0, z.laut - 0.5);
    balken.firstChild.style.width = `${z.laut * 10}%`;
    tier.classList.toggle("hoert", laut > UEBER);
    if (z.laut >= 6) { geschafft(true); return; }
    if (performance.now() - z.seit > TIER_WARTEN_S * 1000) geschafft(false);
    punkte.textContent = `⭐ ${z.geschafft} · Tier ${z.nr + 1} / ${reihe.length}`;
  }, 80);
  naechstes();
  return {
    taste(t, losgelassen) {
      if (losgelassen) return false;
      if ((t === "Enter" || t === " ") && !z.pause && !z.aus) { z.laut = Math.min(10, z.laut + 2.5); return true; }
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight" || t === "ArrowUp";
    },
    stopp() { z.aus = true; clearInterval(uhr); },
  };
}
