/* FernsehFranzi 8.0.259–8.0.261 - die letzten drei Spiele aus dem Konzept „Bass-Control Arcade“ (Teil des Bass-Abenteuers).
 *
 *   sternenFaenger(flaeche, o)   Sterne fallen in vier Spalten (E A D G). Die Saite fängt den untersten Stern ihrer
 *                                Spalte, wenn er unten im Fangbereich ist. Daneben gefangen = nichts passiert. 60 s.
 *   maeuseFlucht(flaeche, o)     Die Maus sitzt in der Mitte, vier Löcher (E A D G). Ein Loch bekommt Käse, die Katze
 *                                schleicht heran: die Saite des Käse-Lochs spielen, bevor sie da ist. Drei Herzen.
 *   raketenBadewanne(flaeche, o) Die Rakete in der Badewanne braucht Treibstoff: die gezeigte Saiten-Folge spielen. Voll =
 *                                Start, dann wird die Folge länger. 90 s.
 *   Alle: { beiTon(name), taste(t), stopp(), zustand() }; ende({ art, punkte, … }). Motive aus „FF Spiel“ (v9),
 *   DOM mit transform, Takt 20 je Sekunde - sparsam für den Pi 3. Pfeile ← ↓ ↑ → = E A D G, OK = gewählte Spalte.
 */
import { el, schreibe } from "../gemeinsam.js";

const SAITEN = ["E", "A", "D", "G"];
const TAKT_MS = 50;
const HERZEN = 3;
const PFEIL = { ArrowLeft: "E", ArrowDown: "A", ArrowUp: "D", ArrowRight: "G" };
const klein = (s) => s.toLowerCase();
const herzen = (n, max = HERZEN) => "❤️".repeat(Math.max(0, n)) + "🤍".repeat(Math.max(0, max - n));
const blink = (k, cls) => { k.classList.remove(cls); void k.offsetWidth; k.classList.add(cls); };

export const ARCADE = {
  sterne: { titel: "Sternen-Fänger", symbol: "🌟", erklaerung: "Sterne fallen vom Himmel! Wenn einer unten im Netz ist, spiel seine Saite – dann fängst du ihn.",
            hilfe: "🎸 Saite = fangen · ← ↓ ↑ → = E A D G · STOP zurück", ende: (p) => `🌟 ${p} ${p === 1 ? "Stern" : "Sterne"} gefangen!` },
  maus: { titel: "Mäuse-Flucht", symbol: "🐭", erklaerung: "Die Katze kommt! Spiel die Saite vom Loch mit dem Käse – dann flitzt die Maus hinein.",
          hilfe: "🎸 Saite = ins Loch flitzen · ← ↓ ↑ → = E A D G · STOP zurück", ende: (p) => `🐭 ${p}-mal entwischt!` },
  rakete: { titel: "Raketen-Badewanne", symbol: "🚀", erklaerung: "Die Rakete braucht Treibstoff: Spiel die Saiten der Reihe nach – dann hebt sie ab!",
            hilfe: "🎸 Saiten der Reihe nach · ← ↓ ↑ → = E A D G · STOP zurück", ende: (p) => `🚀 ${p} ${p === 1 ? "Rakete" : "Raketen"} gestartet!` },
};

/** Gemeinsamer Rahmen: Anzeige, Feld, Takt, Ende. */
function rahmen(flaeche, klasse) {
  const anzeige = el("div", { class: "bs-anzeige" });
  const feld = el("div", { class: `bs-feld ${klasse}` });
  flaeche.replaceChildren(anzeige, feld);
  return { anzeige, feld };
}

/* ------------------------------------------------------------------ 8.0.259 Sternen-Fänger */
const FANG_OBEN = 72, FANG_UNTEN = 94;            /* Fangbereich in % der Feldhöhe */

export function sternenFaenger(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 60, toene = SAITEN } = {}) {
  const L = (n) => toene[SAITEN.indexOf(n)] || n, S = (t) => SAITEN[toene.indexOf(t)];      /* 8.0.260: Level-Töne */
  const { anzeige, feld } = rahmen(flaeche, "ba-sternfeld");
  const spalten = SAITEN.map((n, i) => {
    const s = el("div", { class: `ba-spalte s-${klein(n)}`, style: `left:${i * 25}%` }, el("div", { class: "ba-netz" }), el("b", { class: "ba-fuss", text: L(n) }));
    feld.append(s);
    return s;
  });
  const z = { dinge: [], punkte: 0, verpasst: 0, zeit: 0, naechster: 0.6, laeuft: true };
  const zeige = () => { schreibe(anzeige, `🌟 ${z.punkte}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`); };
  function neu() {
    const sp = Math.floor(zufall() * 4);
    const k = el("div", { class: "ba-stern", text: zufall() < 0.15 ? "🌟" : "⭐" });
    k.classList.toggle("doppelt", k.textContent === "🌟");
    spalten[sp].append(k);
    z.dinge.push({ k, sp, y: -8, wert: k.textContent === "🌟" ? 2 : 1 });
  }
  function fangen(n) {
    if (!z.laeuft) return false;
    const sp = SAITEN.indexOf(n);
    if (sp < 0) return false;
    const kandidaten = z.dinge.filter((d) => d.sp === sp && d.y >= FANG_OBEN && d.y <= FANG_UNTEN);
    blink(spalten[sp], "zu");
    if (!kandidaten.length) return true;                 /* zu früh: nichts passiert, kein Abzug */
    const d = kandidaten.reduce((a, b) => (a.y > b.y ? a : b));
    d.k.classList.add("gefangen"); d.weg = true;
    setTimeout(() => d.k.remove(), 350);
    z.punkte += d.wert; zeige();
    return true;
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    if ((z.naechster -= dt) <= 0) { neu(); z.naechster = Math.max(0.8, 2.0 - z.zeit / 45) + zufall() * 0.5; }
    const tempo = 13 + z.zeit / 6;                       /* % je Sekunde: ~7 s Fallzeit am Anfang */
    for (const d of z.dinge) {
      if (d.weg) continue;
      d.y += tempo * dt;
      d.k.style.top = `${d.y}%`;
      if (d.y > 100) { d.weg = true; d.k.remove(); z.verpasst++; }
    }
    z.dinge = z.dinge.filter((d) => !d.weg);
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "sterne", punkte: z.punkte, verpasst: z.verpasst, geschafft: true });
  }
  zeige(); info(ARCADE.sterne.erklaerung);
  return {
    beiTon: (t) => (S(t) ? fangen(S(t)) : false),
    taste: (t) => (PFEIL[t] ? fangen(PFEIL[t]) : false),
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ dinge: z.dinge.map((d) => ({ sp: d.sp, y: d.y })), punkte: z.punkte, verpasst: z.verpasst }),
    _setzeY(i, y) { z.dinge[i].y = y; },                 /* nur für Tests */
    _neu: neu,
  };
}

/* ------------------------------------------------------------------ 8.0.260 Mäuse-Flucht */
const LOCH = [{ x: 14, y: 50 }, { x: 50, y: 84 }, { x: 50, y: 16 }, { x: 86, y: 50 }];      /* E links, A unten, D oben, G rechts (wie die Pfeile) */

export function maeuseFlucht(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90, toene = SAITEN } = {}) {
  const L = (n) => toene[SAITEN.indexOf(n)] || n, S = (t) => SAITEN[toene.indexOf(t)];      /* 8.0.260: Level-Töne */
  const { anzeige, feld } = rahmen(flaeche, "ba-mausfeld");
  const loecher = SAITEN.map((n, i) => {
    const k = el("div", { class: `ba-loch s-${klein(n)}`, style: `left:${LOCH[i].x}%;top:${LOCH[i].y}%` },
      el("span", { class: "ba-kaese" }), el("b", { text: L(n) }));
    feld.append(k);
    return k;
  });
  const maus = el("div", { class: "ba-maus", text: "🐭" });
  const katze = el("div", { class: "ba-katze", text: "🐱", hidden: true });
  feld.append(maus, katze);
  const z = { zeit: 0, punkte: 0, herzen: HERZEN, loch: -1, weg: 0, dauer: 4.5, pause: 1.2, laeuft: true };
  const zeige = () => { schreibe(anzeige, `🐭 ${z.punkte}   ${herzen(z.herzen)}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`); };
  const setzeKatze = () => {
    const l = LOCH[z.loch], t = Math.min(1, z.weg / z.dauer);
    /* die Katze kommt von außen (hinter dem Loch) auf die Mitte zu */
    const ax = 50 + (l.x - 50) * 1.9, ay = 50 + (l.y - 50) * 1.9;
    katze.style.left = `${ax + (50 - ax) * t}%`; katze.style.top = `${ay + (50 - ay) * t}%`;
  };
  function neueRunde() {
    z.loch = Math.floor(zufall() * 4); z.weg = 0;
    loecher.forEach((k, i) => k.classList.toggle("kaese", i === z.loch));
    maus.style.left = "50%"; maus.style.top = "50%"; maus.classList.remove("drin");
    katze.hidden = false; setzeKatze();
  }
  function flitzen(n) {
    if (!z.laeuft || z.loch < 0) return false;
    const i = SAITEN.indexOf(n);
    if (i < 0) return false;
    if (i !== z.loch) { blink(loecher[i], "falsch"); info(`Das war ${L(n)} – der Käse liegt bei ${L(SAITEN[z.loch])}!`); return true; }
    z.punkte++; zeige();
    maus.style.left = `${LOCH[i].x}%`; maus.style.top = `${LOCH[i].y}%`; maus.classList.add("drin");
    blink(loecher[i], "geschafft");
    info(z.punkte % 5 ? "Puh, geschafft!" : `Schon ${z.punkte}-mal entwischt – die Katze wird schneller!`);
    z.loch = -1; katze.hidden = true; z.pause = 1.0;
    z.dauer = Math.max(2.2, 4.5 - z.punkte * 0.12);
    return true;
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    if (z.loch < 0) {
      if ((z.pause -= dt) <= 0) neueRunde();
    } else {
      z.weg += dt; setzeKatze();
      if (z.weg >= z.dauer) {
        z.herzen--; zeige(); blink(maus, "erwischt");
        info("Miau! Die Katze war schneller. Schau auf den Käse!");
        z.loch = -1; katze.hidden = true; z.pause = 1.4;
        loecher.forEach((k) => k.classList.remove("kaese"));
      }
    }
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.herzen <= 0 || z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "maus", punkte: z.punkte, geschafft: z.herzen > 0 });
  }
  zeige(); info(ARCADE.maus.erklaerung);
  return {
    beiTon: (t) => (S(t) ? flitzen(S(t)) : false),
    taste: (t) => (PFEIL[t] ? flitzen(PFEIL[t]) : false),
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ loch: z.loch, punkte: z.punkte, herzen: z.herzen, weg: z.weg, dauer: z.dauer }),
  };
}

/* ------------------------------------------------------------------ 8.0.261 Raketen-Badewanne */
export function raketenBadewanne(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90, toene = SAITEN } = {}) {
  const L = (n) => toene[SAITEN.indexOf(n)] || n, S = (t) => SAITEN[toene.indexOf(t)];      /* 8.0.260: Level-Töne */
  const { anzeige, feld } = rahmen(flaeche, "ba-raketenfeld");
  const folgeBox = el("div", { class: "ba-folge" });
  const tank = el("div", { class: "ba-tank" }, el("span"));
  const rakete = el("div", { class: "ba-rakete", text: "🚀" });
  const wanne = el("div", { class: "ba-wanne" }, rakete, el("div", { class: "ba-wasser", text: "🛁" }));
  feld.append(folgeBox, wanne, tank);
  const z = { zeit: 0, punkte: 0, folge: [], pos: 0, laenge: 3, startet: false, laeuft: true };
  const zeige = () => { schreibe(anzeige, `🚀 ${z.punkte}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`); };
  const zeichneFolge = () => {
    folgeBox.replaceChildren(...z.folge.map((n, i) => el("b", { class: `ba-tropfen s-${klein(n)}${i < z.pos ? " voll" : i === z.pos ? " jetzt" : ""}`, text: L(n) })));
    tank.firstChild.style.transform = `scaleY(${z.folge.length ? z.pos / z.folge.length : 0})`;
  };
  function neueFolge() {
    z.folge = Array.from({ length: z.laenge }, () => SAITEN[Math.floor(zufall() * 4)]);
    z.pos = 0; z.startet = false;
    rakete.classList.remove("fliegt");
    zeichneFolge();
  }
  function tanken(n) {
    if (!z.laeuft || z.startet) return z.laeuft;
    if (!SAITEN.includes(n)) return false;
    if (n !== z.folge[z.pos]) { blink(wanne, "platsch"); info(`Platsch! Das war ${L(n)} – jetzt kommt ${L(z.folge[z.pos])}.`); return true; }
    z.pos++; zeichneFolge();
    if (z.pos < z.folge.length) return true;
    z.startet = true; z.punkte++; zeige();
    rakete.classList.add("fliegt");
    info(z.punkte % 3 ? "3 … 2 … 1 … Start! 🚀" : "Wahnsinn! Die nächste Rakete braucht mehr Treibstoff.");
    if (z.punkte % 3 === 0 && z.laenge < 8) z.laenge++;
    setTimeout(() => { if (z.laeuft) neueFolge(); }, 1600);
    return true;
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "rakete", punkte: z.punkte, geschafft: true });
  }
  neueFolge(); zeige(); info(ARCADE.rakete.erklaerung);
  return {
    beiTon: (t) => (S(t) ? tanken(S(t)) : false),
    taste: (t) => (PFEIL[t] ? tanken(PFEIL[t]) : false),
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ folge: [...z.folge], pos: z.pos, punkte: z.punkte, laenge: z.laenge, startet: z.startet }),
  };
}
