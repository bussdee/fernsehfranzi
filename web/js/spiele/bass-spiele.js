/* FernsehFranzi 8.0.189 - Bass-Spiele: kleine Spiele, die man mit dem echten Bass steuert (Teil des Bass-Abenteuers).
 *
 *   flitzer(flaeche, optionen) → { taste(t), stopp(), beiTon(name) }
 *     Vier Bahnen übereinander, Franzi flitzt links. Von rechts kommen ⭐ (einsammeln) und 🪨 (ausweichen).
 *     Wer einen Ton spielt, springt in dessen Bahn. Die Bahnen sind
 *       • im „Saiten-Flitzer“ die leeren Saiten E A D G (tief unten, hoch oben - wie auf dem Bass),
 *       • im „Ton-Flitzer“ Töne auf der E-Saite (E, F, F#, G = Bund 0 1 2 3).
 *     Ohne Mikro (oder zum Ausprobieren) gehen ↑ ↓ (Grundsatz 3). 60 Sekunden oder drei Herzen.
 *   Das Mikro öffnet das Bass-Abenteuer (bass-audio.js); hier kommen nur Tonnamen an.
 *   Sparsam für den Pi 3: DOM mit transform, Takt 20 Schritte je Sekunde, höchstens ~8 Dinge gleichzeitig.
 *
 * 8.0.193: drei neue Spiele, alle mit den vier leeren Saiten (E rot · A gelb · D grün · G blau):
 *   saitenEcho(flaeche, o)  Merkspiel: der Fernseher spielt eine Folge von Saiten vor, Franzi spielt sie nach (wird länger).
 *   ballons(flaeche, o)     Ballons steigen in vier Spalten auf - die richtige Saite lässt den obersten platzen.
 *   bassSteine(flaeche, o)  Fallende Steine stapeln: E links · A rechts · D drehen · G fallen lassen.
 *   Alle: { beiTon(name), taste(t), stopp(), zustand() }; ende({ punkte, art, … }). Bilder: web/bilder/spiele/bass/ (Bild-Plätze
 *   „Bass-Spiele“ - die Eltern ersetzen sie), Vorgaben selbst gezeichnet (werkzeuge/bass_spiele_bilder.py).
 */
import { el, franzi } from "../gemeinsam.js";

export const BASS_SAITEN = ["E", "A", "D", "G"];

/* 8.0.260: Schwierigkeitsgrade (Wunsch Sebastian 17.12.: „nur die 4 leeren Saiten macht auf Dauer keinen Spaß“).
 * Jede Spalte/Bahn bleibt einer Saite zugeordnet (Farbe und Bild wie bisher), aber auf höheren Levels zählt nur der
 * GEGRIFFENE Ton auf dieser Saite. Kein Ton heißt wie eine leere Saite (E A D G) - das Mikro unterscheidet die Oktave
 * nicht sicher, sonst zählte die leere Saite mit. Level 5 würfelt die Griffe bei jedem Start neu. */
const TOENE_12 = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "H"];
export const tonAuf = (saite, bund) => TOENE_12[(TOENE_12.indexOf(BASS_SAITEN[saite]) + bund) % 12];
export const BASS_LEVEL = [
  { nr: 1, name: "Leere Saiten", unter: "E A D G – ohne Greifen", buende: [0, 0, 0, 0] },
  { nr: 2, name: "Erster Bund", unter: "Auf jeder Saite der 1. Bund", buende: [1, 1, 1, 1] },
  { nr: 3, name: "Zweiter und dritter Bund", unter: "Finger weiter rutschen", buende: [2, 2, 3, 3] },
  { nr: 4, name: "Dritter und vierter Bund", unter: "Große Spreizung", buende: [4, 3, 4, 4] },
  { nr: 5, name: "Kreuz und quer", unter: "Jedes Mal andere Griffe", buende: null },
];
/** Bünde eines Levels (Level 5: gewürfelt, 1.–4. Bund, nie wie eine leere Saite, keine Namen doppelt). */
export function levelBuende(nr, zufall = Math.random) {
  const l = BASS_LEVEL[Math.max(1, Math.min(5, nr)) - 1];
  if (l.buende) return [...l.buende];
  for (let versuch = 0; versuch < 200; versuch++) {
    const b = [0, 1, 2, 3].map(() => 1 + Math.floor(zufall() * 4));
    const t = b.map((x, i) => tonAuf(i, x));
    if (new Set(t).size === 4 && !t.some((x) => BASS_SAITEN.includes(x))) return b;
  }
  return [1, 1, 1, 1];
}
export const levelToene = (buende) => buende.map((b, i) => tonAuf(i, b));
export const griffText = (i, bund) => `${BASS_SAITEN[i]}-Saite · ${bund ? bund + ". Bund" : "leer"}`;
for (const l of BASS_LEVEL) if (l.buende) {
  const t = levelToene(l.buende);
  console.assert(new Set(t).size === 4 && (l.nr === 1 || !t.some((x) => BASS_SAITEN.includes(x))), "Bass-Level " + l.nr);
}

/** Ein Saiten-Spiel auf ein Level heben: Beschriftungen E A D G → Level-Töne, gespielter Ton → Saite des Spiels. */
export function mitLevel(spiel, flaeche, toene) {
  if (toene.every((t, i) => t === BASS_SAITEN[i])) return spiel;
  for (const b of flaeche.querySelectorAll("b")) {
    const i = BASS_SAITEN.indexOf(b.textContent.trim());
    if (i >= 0) b.textContent = toene[i];
  }
  return { ...spiel, beiTon: (n) => { const i = toene.indexOf(n); return i >= 0 ? spiel.beiTon(BASS_SAITEN[i]) : false; } };
}
export const bassBild = (name, ordner = "bass") => `/bilder/spiele/${ordner}/${name}.png`;
const bild = (name, cls = "", ordner = "bass") => el("img", { class: cls, src: bassBild(name, ordner), alt: "", draggable: "false" });

export const FLITZER = {
  saiten: { titel: "Saiten-Flitzer", symbol: "🏃", bahnen: [["E", "E"], ["A", "A"], ["D", "D"], ["G", "G"]],
            erklaerung: "Zupf eine Saite – Franzi springt in ihre Bahn. Sammle ⭐ und weich den 🪨 aus!" },
  toene: { titel: "Ton-Flitzer", symbol: "🎯", bahnen: [["E", "E · leer"], ["F", "F · 1. Bund"], ["F#", "F# · 2. Bund"], ["G", "G · 3. Bund"]],
           erklaerung: "Alles auf der E-Saite: leer, 1., 2. oder 3. Bund – jeder Ton ist eine Bahn." },
};

const TAKT_MS = 50;
const DAUER_S = 60;
const HERZEN = 3;

export function flitzer(flaeche, { art = "saiten", tempo = 1, ende = () => {}, zufall = Math.random, bahnen: eigene = null } = {}) {
  const a = FLITZER[art];
  const bahnen = eigene || a.bahnen;                                     /* 8.0.260: Level-Töne */
  const feld = el("div", { class: "bs-feld" });
  const zeilen = bahnen.map(([name, text], i) => el("div", { class: "bs-bahn", style: `--i:${bahnen.length - 1 - i}`, "data-ton": name },
    el("span", { class: "bs-name", text })));
  const figur = el("div", { class: "bs-figur" }, franzi("froh", "bs-franzi"));
  const anzeige = el("div", { class: "bs-anzeige" });
  feld.append(...zeilen, figur);
  flaeche.replaceChildren(anzeige, feld);

  const z = { bahn: 0, sterne: 0, herzen: HERZEN, dinge: [], zeit: 0, naechstes: 1.2, laeuft: true, getroffen: 0 };
  const zeigeAnzeige = () => {
    anzeige.textContent = `⭐ ${z.sterne}   ${"❤️".repeat(z.herzen)}${"🤍".repeat(HERZEN - z.herzen)}   ⏱ ${Math.max(0, Math.ceil(DAUER_S - z.zeit))}`;
  };
  const setzeFigur = () => {
    figur.style.setProperty("--i", String(bahnen.length - 1 - z.bahn));
    zeilen.forEach((k, i) => k.classList.toggle("an", i === z.bahn));
  };
  setzeFigur(); zeigeAnzeige();

  function neuesDing() {
    const stern = zufall() < 0.6;
    const bahn = Math.floor(zufall() * bahnen.length);
    const k = el("div", { class: "bs-ding " + (stern ? "stern" : "stein") }, bild(stern ? "stern" : "stein"));   /* 8.0.193: Bild-Plätze */
    k.style.setProperty("--i", String(bahnen.length - 1 - bahn));
    feld.append(k);
    z.dinge.push({ k, bahn, stern, x: 100 });
  }

  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    const tempoJetzt = tempo * (1 + z.zeit / 90);                 /* langsam schneller */
    z.naechstes -= dt;
    if (z.naechstes <= 0) { neuesDing(); z.naechstes = Math.max(0.9, 2.2 - z.zeit / 40) / tempo; }
    for (const d of z.dinge) {
      d.x -= 14 * tempoJetzt * dt;                                   /* ~7 s über den Bildschirm: Zeit zum Greifen */
      d.k.style.left = `${d.x}%`;
      if (!d.weg && d.x <= 14 && d.x >= 6 && d.bahn === z.bahn) {
        d.weg = true;
        d.k.classList.add("weg");
        if (d.stern) z.sterne++;
        else { z.herzen--; z.getroffen++; figur.classList.remove("aua"); void figur.offsetWidth; figur.classList.add("aua"); }
        zeigeAnzeige();
      }
    }
    for (const d of z.dinge.filter((x) => x.x < -6 || (x.weg && x.x < 4))) d.k.remove();
    z.dinge = z.dinge.filter((x) => x.x >= -6 && !(x.weg && x.x < 4));
    if (Math.floor(z.zeit / 1) !== Math.floor((z.zeit - dt) / 1)) zeigeAnzeige();
    if (z.herzen <= 0 || z.zeit >= DAUER_S) { fertig(); return; }
  }
  const uhr = setInterval(schritt, TAKT_MS);

  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false;
    clearInterval(uhr);
    ende({ sterne: z.sterne, geschafft: z.herzen > 0, getroffen: z.getroffen, art });
  }

  return {
    beiTon(name) {
      const i = bahnen.findIndex(([n]) => n === name);
      if (i < 0 || !z.laeuft) return false;
      z.bahn = i; setzeFigur();
      return true;
    },
    taste(t) {
      if (t === "ArrowUp") { z.bahn = Math.min(bahnen.length - 1, z.bahn + 1); setzeFigur(); return true; }
      if (t === "ArrowDown") { z.bahn = Math.max(0, z.bahn - 1); setzeFigur(); return true; }
      return false;
    },
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ bahn: z.bahn, sterne: z.sterne, herzen: z.herzen, dinge: z.dinge.length }),
  };
}

/* ============================================================ 8.0.193: weitere Bass-Spiele */
export const SPIELE = {
  echo: { titel: "Saiten-Echo", symbol: "🎧", erklaerung: "Hör und schau genau: Ich spiele dir Saiten vor – dann spielst du sie nach!",
          hilfe: "🎸 Nachspielen · Pfeile ← ↓ ↑ → = E A D G · STOP zurück" },
  ballons: { titel: "Ballon-Platzer", symbol: "🎈", erklaerung: "Jeder Ballon gehört zu einer Saite. Spiel die Saite – dann platzt der Ballon!",
             hilfe: "🎸 Saite spielen = Ballon platzt · ← → OK · STOP zurück" },
  ampel: { titel: "Enten-Ampel", symbol: "🦆", erklaerung: "Die Enten wollen über die Straße! Spiel die Saite der Ampel – dann wird sie grün.",
           hilfe: "🎸 Saite = Ampel grün · ← → OK · STOP zurück" },                                       /* 8.0.195 */
  zauber: { titel: "Bass-Zauberin", symbol: "🧙", erklaerung: "Die Schleimis kommen! Jeder mag nur einen Zauber – spiel die Saite in seiner Farbe.",
            hilfe: "🎸 E 🔥 · A ⭐ · D 🌱 · G ❄️ · ← → OK · STOP zurück" },                                  /* 8.0.196 */
  frosch: { titel: "Hüpf-Frosch", symbol: "🐸", erklaerung: "Zupf irgendeine Saite – der Frosch springt! Zweimal schnell = doppelt hoch.",
            hilfe: "🎸 Zupfen = springen · zweimal = doppelt · OK ↑ · STOP zurück" },                         /* 8.0.197 */
  huhn: { titel: "Hühner-Hof", symbol: "🐣", erklaerung: "Ein Küken piepst? Spiel die Saite unter seinem Nest. Aber psst – Mama-Huhn schläft, nicht wecken!",
          hilfe: "🎸 Saite = Nest füttern · ← → OK · STOP zurück" },                                        /* 8.0.198 */
  steine: { titel: "Bass-Steine", symbol: "🧱", erklaerung: "E schiebt nach links, A nach rechts, D dreht, G lässt fallen. Mach volle Reihen!",
            hilfe: "🎸 E ⬅️ · A ➡️ · D 🔄 · G ⬇️ · Pfeile gehen auch · STOP zurück" },
};
const kleinS = (s) => s.toLowerCase();

/** Saiten-Echo: Folge vorspielen (spiele(name) macht den Ton), dann nachspielen. Zwei Leben. */
export function saitenEcho(flaeche, { ende = () => {}, spiele = () => {}, info = () => {}, zufall = Math.random, abstand_ms = 900 } = {}) {
  const pads = BASS_SAITEN.map((n) => el("div", { class: `bs-pad s-${kleinS(n)}`, "data-ton": n }, el("b", { text: n })));
  const anzeige = el("div", { class: "bs-anzeige" });
  flaeche.replaceChildren(anzeige, el("div", { class: "bs-echo" }, ...pads));
  const z = { folge: [], pos: 0, phase: "pause", leben: 2, punkte: 0, laeuft: true };
  const timer = [];
  const spaeter = (ms, f) => timer.push(setTimeout(() => { if (z.laeuft) f(); }, ms));
  const zeige = () => { anzeige.textContent = `🎧 ${z.punkte}   ${"❤️".repeat(z.leben)}${"🤍".repeat(2 - z.leben)}`; };
  const leuchte = (n, ms = abstand_ms * 0.6) => {
    const p = pads[BASS_SAITEN.indexOf(n)];
    p.classList.add("an");
    spaeter(ms, () => p.classList.remove("an"));
  };
  function vorspielen() {
    z.phase = "zeigen"; z.pos = 0;
    info("Schau und hör zu …");
    z.folge.forEach((n, i) => spaeter(400 + i * abstand_ms, () => { leuchte(n); spiele(n); }));
    spaeter(400 + z.folge.length * abstand_ms + 500, () => { z.phase = "du"; info("Jetzt du! Spiel die Saiten nach."); });   /* Nachhall abwarten */
  }
  function neueRunde() {
    z.folge.push(BASS_SAITEN[Math.floor(zufall() * 4)]);
    vorspielen();
  }
  function eingabe(n) {
    if (!z.laeuft || z.phase !== "du") return true;
    leuchte(n, 300);
    if (n === z.folge[z.pos]) {
      z.pos++;
      if (z.pos === z.folge.length) {
        z.punkte = z.folge.length; zeige(); z.phase = "pause";
        info(`Super! ${z.punkte} ${z.punkte === 1 ? "Saite" : "Saiten"} gemerkt.`);
        spaeter(1100, neueRunde);
      }
      return true;
    }
    z.leben--; zeige(); z.phase = "pause";
    pads[BASS_SAITEN.indexOf(n)].classList.add("falsch");
    spaeter(600, () => pads.forEach((p) => p.classList.remove("falsch")));
    if (z.leben <= 0) { spaeter(900, fertig); info(`Das war ${n} – gesucht war ${z.folge[z.pos]}.`); return true; }
    info(`Hoppla – das war ${n}, gesucht war ${z.folge[z.pos]}. Ich zeig es dir nochmal.`);
    spaeter(1600, vorspielen);
    return true;
  }
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; timer.forEach(clearTimeout);
    ende({ art: "echo", punkte: z.punkte });
  }
  zeige();
  spaeter(300, neueRunde);
  const PFEIL = { ArrowLeft: "E", ArrowDown: "A", ArrowUp: "D", ArrowRight: "G" };
  return {
    beiTon: (n) => (BASS_SAITEN.includes(n) ? eingabe(n) : false),
    taste: (t) => (PFEIL[t] ? eingabe(PFEIL[t]) : false),
    stopp() { z.laeuft = false; timer.forEach(clearTimeout); },
    zustand: () => ({ folge: [...z.folge], phase: z.phase, pos: z.pos, leben: z.leben, punkte: z.punkte }),
  };
}

/** Ballon-Platzer: 60 s, Ballons steigen in den Spalten E A D G auf; die Saite lässt den obersten ihrer Spalte platzen. */
export function ballons(flaeche, { ende = () => {}, zufall = Math.random, dauer_s = 60 } = {}) {
  const spalten = BASS_SAITEN.map((n) => el("div", { class: `bs-spalte s-${kleinS(n)}`, "data-ton": n }, el("b", { class: "bs-fuss", text: n })));
  const anzeige = el("div", { class: "bs-anzeige" });
  const feld = el("div", { class: "bs-feld bs-ballonfeld" }, ...spalten);
  flaeche.replaceChildren(anzeige, feld);
  const z = { dinge: [], punkte: 0, weg: 0, zeit: 0, naechstes: 0.5, wahl: 0, laeuft: true };
  const zeige = () => { anzeige.textContent = `🎈 ${z.punkte}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`; };
  const markiere = () => spalten.forEach((s, i) => s.classList.toggle("wahl", i === z.wahl));
  function neu() {
    const i = Math.floor(zufall() * 4);
    const k = bild(`ballon-${kleinS(BASS_SAITEN[i])}`, "bs-ballon");
    spalten[i].append(k);
    z.dinge.push({ i, k, y: -12 });
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    z.naechstes -= dt;
    if (z.naechstes <= 0) { neu(); z.naechstes = Math.max(1.3, 2.6 - z.zeit / 40); }
    const tempo = 9 + z.zeit / 10;                                 /* % je Sekunde - anfangs ~11 s bis oben */
    for (const d of z.dinge) {
      d.y += tempo * dt;
      d.k.style.bottom = `${d.y}%`;
      if (d.y > 100) { d.k.remove(); d.aus = true; z.weg++; }
    }
    z.dinge = z.dinge.filter((d) => !d.aus);
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.zeit >= dauer_s) fertig();
  }
  function platzen(i) {
    if (!z.laeuft) return false;
    const d = z.dinge.filter((x) => x.i === i).sort((a, b) => b.y - a.y)[0];
    if (!d) { spalten[i].classList.remove("leer"); void spalten[i].offsetWidth; spalten[i].classList.add("leer"); return true; }
    d.aus = true; z.dinge = z.dinge.filter((x) => x !== d);
    d.k.classList.add("platzt");
    setTimeout(() => d.k.remove(), 300);
    z.punkte++; zeige();
    return true;
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "ballons", punkte: z.punkte, verpasst: z.weg });
  }
  zeige(); markiere();
  return {
    beiTon: (n) => (BASS_SAITEN.includes(n) ? platzen(BASS_SAITEN.indexOf(n)) : false),
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 3 : 1)) % 4; markiere(); return true; }
      if (t === "Enter" || t === " ") return platzen(z.wahl);
      return false;
    },
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ ballons: z.dinge.map((d) => BASS_SAITEN[d.i]), punkte: z.punkte, verpasst: z.weg }),
  };
}

/* Bass-Steine: 8 × 14 Felder, Steine aus vier Feldern, je Form eine Saitenfarbe */
const BREITE = 8, HOEHE = 14;
const FORMEN = [
  { s: "G", f: [[0, 1], [1, 1], [2, 1], [3, 1]] },          /* Stange */
  { s: "A", f: [[1, 0], [2, 0], [1, 1], [2, 1]] },          /* Quadrat */
  { s: "D", f: [[0, 1], [1, 1], [2, 1], [1, 0]] },          /* T */
  { s: "E", f: [[0, 0], [0, 1], [1, 1], [2, 1]] },          /* L */
  { s: "G", f: [[2, 0], [0, 1], [1, 1], [2, 1]] },          /* L andersrum */
  { s: "D", f: [[1, 0], [2, 0], [0, 1], [1, 1]] },          /* S */
  { s: "E", f: [[0, 0], [1, 0], [1, 1], [2, 1]] },          /* Z */
];

export function bassSteine(flaeche, { ende = () => {}, zufall = Math.random, info = () => {} } = {}) {
  const zelle = Math.max(24, Math.floor(Math.min(innerHeight * 0.6, 640) / HOEHE));
  const canvas = el("canvas", { class: "bs-steine", width: BREITE * zelle, height: HOEHE * zelle });
  const g = canvas.getContext("2d");
  const anzeige = el("div", { class: "bs-anzeige" });
  const legende = el("div", { class: "bs-legende" }, ...[["E", "⬅️ links"], ["A", "➡️ rechts"], ["D", "🔄 drehen"], ["G", "⬇️ fallen"]].map(([n, t]) =>
    el("div", { class: `bs-leg s-${kleinS(n)}`, "data-ton": n }, el("b", { text: n }), el("span", { text: t }))));
  flaeche.replaceChildren(anzeige, el("div", { class: "bs-steine-reihe" }, canvas, legende));
  const bilder = Object.fromEntries(BASS_SAITEN.map((n) => {
    const b = new Image(); b.src = bassBild(`block-${kleinS(n)}`); b.onload = () => zeichne(); return [n, b];
  }));
  const FARBE = { E: "#e5534b", A: "#f2b632", D: "#45b36b", G: "#4a8fe0" };
  const brett = Array.from({ length: HOEHE }, () => Array(BREITE).fill(null));
  const z = { stein: null, reihen: 0, laeuft: true, uhr: 0 };

  const passt = (felder, dx, dy) => felder.every(([x, y]) => {
    const nx = x + dx, ny = y + dy;
    return nx >= 0 && nx < BREITE && ny < HOEHE && (ny < 0 || !brett[ny][nx]);
  });
  function neuerStein() {
    const f = FORMEN[Math.floor(zufall() * FORMEN.length)];
    z.stein = { s: f.s, felder: f.f.map(([x, y]) => [x, y]), x: 2, y: -1 };
    if (!passt(z.stein.felder, z.stein.x, z.stein.y)) { fertig(); return; }
    zeichne();
  }
  function zeichne() {
    g.fillStyle = "#141c2e"; g.fillRect(0, 0, canvas.width, canvas.height);
    g.strokeStyle = "rgba(255,255,255,0.05)";
    for (let x = 1; x < BREITE; x++) { g.beginPath(); g.moveTo(x * zelle, 0); g.lineTo(x * zelle, canvas.height); g.stroke(); }
    const kachel = (x, y, s) => {
      if (y < 0) return;
      const b = bilder[s];
      if (b.complete && b.naturalWidth) g.drawImage(b, x * zelle, y * zelle, zelle, zelle);
      else { g.fillStyle = FARBE[s]; g.fillRect(x * zelle + 1, y * zelle + 1, zelle - 2, zelle - 2); }   /* bis das Bild geladen ist */
    };
    brett.forEach((zeile, y) => zeile.forEach((s, x) => s && kachel(x, y, s)));
    if (z.stein) {
      let tief = 0;                                           /* Schatten: wo der Stein landen würde (hilft beim Zielen) */
      while (passt(z.stein.felder, z.stein.x, z.stein.y + tief + 1)) tief++;
      g.globalAlpha = 0.22;
      for (const [x, y] of z.stein.felder) kachel(x + z.stein.x, y + z.stein.y + tief, z.stein.s);
      g.globalAlpha = 1;
      for (const [x, y] of z.stein.felder) kachel(x + z.stein.x, y + z.stein.y, z.stein.s);
    }
    anzeige.textContent = `${z.reihen} ${z.reihen === 1 ? "Reihe" : "Reihen"}`;
  }
  function festsetzen() {
    for (const [x, y] of z.stein.felder) {
      if (y + z.stein.y < 0) { z.stein = null; fertig(); return; }
      brett[y + z.stein.y][x + z.stein.x] = z.stein.s;
    }
    let voll = 0;
    for (let y = HOEHE - 1; y >= 0; y--) {
      if (brett[y].every(Boolean)) { brett.splice(y, 1); brett.unshift(Array(BREITE).fill(null)); voll++; y++; }
    }
    if (voll) { z.reihen += voll; info(voll > 1 ? `Wow, ${voll} Reihen auf einmal!` : "Eine Reihe voll – super!"); }
    z.stein = null;
    takt();
    neuerStein();
  }
  function fallen() {
    if (!z.laeuft || !z.stein) return;
    if (passt(z.stein.felder, z.stein.x, z.stein.y + 1)) { z.stein.y++; zeichne(); } else festsetzen();
  }
  function takt() {
    clearInterval(z.uhr);
    z.uhr = setInterval(fallen, Math.max(450, 1300 - Math.floor(z.reihen / 3) * 100));   /* langsam - Zeit zum Greifen */
  }
  function aktion(a) {
    if (!z.laeuft || !z.stein) return false;
    const st = z.stein;
    if (a === "links" || a === "rechts") { const dx = a === "links" ? -1 : 1; if (passt(st.felder, st.x + dx, st.y)) st.x += dx; }
    else if (a === "drehen") {
      const gross = Math.max(...st.felder.map(([x, y]) => Math.max(x, y)));
      const neu = st.felder.map(([x, y]) => [gross - y, x]);
      const ruck = [0, -1, 1, -2, 2].find((dx) => passt(neu, st.x + dx, st.y));
      if (ruck !== undefined) { st.felder = neu; st.x += ruck; }
    } else if (a === "fallen") { while (passt(st.felder, st.x, st.y + 1)) st.y++; festsetzen(); return true; }
    zeichne();
    return true;
  }
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(z.uhr); zeichne();
    ende({ art: "steine", punkte: z.reihen });
  }
  const SAITE = { E: "links", A: "rechts", D: "drehen", G: "fallen" };
  const PFEIL = { ArrowLeft: "links", ArrowRight: "rechts", ArrowUp: "drehen", ArrowDown: "fallen" };
  neuerStein(); takt();
  return {
    beiTon(n) {
      if (!SAITE[n]) return false;
      const l = legende.querySelector(`[data-ton="${n}"]`);
      l.classList.remove("an"); void l.offsetWidth; l.classList.add("an");
      return aktion(SAITE[n]);
    },
    taste: (t) => (PFEIL[t] ? aktion(PFEIL[t]) : false),
    stopp() { z.laeuft = false; clearInterval(z.uhr); },
    zustand: () => ({ reihen: z.reihen, stein: z.stein && { s: z.stein.s, x: z.stein.x, y: z.stein.y, felder: z.stein.felder.map((f) => [...f]) },
                      belegt: brett.flat().filter(Boolean).length }),
  };
}

/* ============================================================ 8.0.195: Enten-Ampel
 * Vier Zebrastreifen (E A D G). Enten kommen von unten und warten am Streifen; die Saite schaltet dessen Ampel 3,5 s
 * grün, dann watscheln die Enten nacheinander rüber. Autos halten an grünen Ampeln und solange eine Ente auf dem Streifen
 * ist - es passiert nie ein Unfall. Wer zu lange wartet (14 s), fliegt beleidigt davon. 90 Sekunden.
 * Alle Lagen in Prozent der Fläche, passend zur Vorlage hintergrund.png (Straße 38–68 %, Streifen 20/40/60/80 %). */
const AMPEL_X = [20, 40, 60, 80];
const WARTE_Y = 76, RUEBER_Y = 30, GRUEN_S = 3.5, GEDULD_S = 14;
const SPUREN = [{ y: 47, dir: 1 }, { y: 60, dir: -1 }];

export function entenAmpel(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90 } = {}) {
  const O = "bass-ampel";
  const anzeige = el("div", { class: "bs-anzeige" });
  const feld = el("div", { class: "bs-feld bs-ampelfeld" });
  const ampeln = AMPEL_X.map((x, i) => {
    const k = bild("ampel-rot", "bs-ampel", O);
    k.style.left = `${x + 5}%`;
    feld.append(k, el("b", { class: `bs-ampel-name s-${kleinS(BASS_SAITEN[i])}`, style: `left:${x}%`, "data-ton": BASS_SAITEN[i], text: BASS_SAITEN[i] }));
    return k;
  });
  flaeche.replaceChildren(anzeige, feld);
  const z = { enten: [], autos: [], gruenBis: [0, 0, 0, 0], letzteLos: [-9, -9, -9, -9], zeit: 0, punkte: 0, weg: 0,
              naechsteEnte: 0.8, naechstesAuto: 1, wahl: 0, laeuft: true, gruen: [false, false, false, false] };
  const zeige = () => { anzeige.textContent = `${z.punkte} drüben   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`; };
  const markiere = () => feld.querySelectorAll(".bs-ampel-name").forEach((k, i) => k.classList.toggle("wahl", i === z.wahl));
  const lege = (k, x, y) => { k.style.left = `${x}%`; k.style.top = `${y}%`; };
  const reihe = (i) => z.enten.filter((e) => e.i === i && (e.phase === "kommt" || e.phase === "wartet"));
  const autoAufStreifen = (i) => z.autos.some((a) => Math.abs(a.x - AMPEL_X[i]) < 8);
  const enteAufStreifen = (i) => z.enten.some((e) => e.i === i && e.phase === "geht" && e.y > RUEBER_Y + 4);

  function neueEnte() {
    const frei = [0, 1, 2, 3].filter((i) => reihe(i).length < 4);
    if (!frei.length) return;
    const i = frei[Math.floor(zufall() * frei.length)];
    const k = bild("ente", "bs-ente", O);
    feld.append(k);
    const e = { i, k, x: AMPEL_X[i], y: 104, phase: "kommt", warte: 0 };
    z.enten.push(e); lege(k, e.x, e.y);
  }
  function neuesAuto() {
    const spur = zufall() < 0.5 ? 0 : 1, sp = SPUREN[spur];
    const x = sp.dir > 0 ? -8 : 108;
    if (z.autos.some((a) => a.spur === spur && Math.abs(a.x - x) < 16)) return;
    const k = bild("auto", "bs-auto" + (sp.dir < 0 ? " links" : ""), O);
    feld.append(k);
    z.autos.push({ spur, k, x }); lege(k, x, sp.y);
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    for (let i = 0; i < 4; i++) {
      const gruen = z.gruenBis[i] > z.zeit;
      if (gruen !== z.gruen[i]) { z.gruen[i] = gruen; ampeln[i].src = bassBild(gruen ? "ampel-gruen" : "ampel-rot", O); }
    }
    if ((z.naechsteEnte -= dt) <= 0) { neueEnte(); z.naechsteEnte = Math.max(1.4, 2.8 - z.zeit / 45); }
    if ((z.naechstesAuto -= dt) <= 0) { neuesAuto(); z.naechstesAuto = 1.6 + zufall() * 2.2; }
    /* Enten */
    for (let i = 0; i < 4; i++) {
      reihe(i).forEach((e, rang) => {
        const zielY = WARTE_Y + rang * 7, zielX = AMPEL_X[i] + (rang % 2 ? 2.5 : -2.5) * (rang ? 1 : 0);
        if (e.phase === "kommt") {
          e.y = Math.max(zielY, e.y - 16 * dt); e.x += (zielX - e.x) * 0.2;
          if (e.y <= zielY + 0.1) e.phase = "wartet";
        } else { e.y += (zielY - e.y) * 0.25; e.x += (zielX - e.x) * 0.25; e.warte += dt; }
        if (e.warte > GEDULD_S * 0.6) e.k.classList.add("ungeduldig");
        if (e.warte > GEDULD_S) {
          e.phase = "fliegt"; e.k.classList.add("fliegt"); z.weg++;
          info(`Oh – eine Ente am ${BASS_SAITEN[i]}-Streifen hat zu lange gewartet und ist weggeflogen.`);
          setTimeout(() => e.k.remove(), 700);
        }
        lege(e.k, e.x, e.y);
      });
      const erste = reihe(i).find((e) => e.phase === "wartet");
      if (erste && z.gruen[i] && z.zeit - z.letzteLos[i] > 0.6 && !autoAufStreifen(i)) {
        erste.phase = "geht"; erste.k.classList.remove("ungeduldig"); z.letzteLos[i] = z.zeit;
      }
    }
    for (const e of z.enten.filter((x) => x.phase === "geht")) {
      e.y -= 26 * dt; e.x += (AMPEL_X[e.i] - e.x) * 0.3;
      if (e.y < RUEBER_Y && !e.gezaehlt) { e.gezaehlt = true; z.punkte++; zeige(); }
      if (e.y < 22) { e.phase = "fertig"; e.k.remove(); }
      lege(e.k, e.x, e.y);
    }
    z.enten = z.enten.filter((e) => e.phase !== "fertig" && e.phase !== "fliegt");
    /* Autos: halten vor grünen Streifen und Streifen mit Enten, und hinter dem Vordermann */
    for (const a of z.autos) {
      const dir = SPUREN[a.spur].dir, vorn = a.x + dir * 6;
      /* vor einem Streifen halten: grün, Ente drauf, oder dahinter kein Platz (nie auf dem Streifen stehen bleiben) */
      const hinten = (x) => z.autos.some((b) => b !== a && b.spur === a.spur && (b.x - x) * dir > 0 && Math.abs(b.x - x) < 16);
      const halt = AMPEL_X.some((x, i) => (z.gruen[i] || enteAufStreifen(i) || hinten(x)) && (dir > 0 ? vorn > x - 9 && vorn < x - 6 : vorn < x + 9 && vorn > x + 6))
        || z.autos.some((b) => b !== a && b.spur === a.spur && (b.x - a.x) * dir > 0 && Math.abs(b.x - a.x) < 15);
      if (!halt) a.x += dir * 15 * dt;
      lege(a.k, a.x, SPUREN[a.spur].y);
      if (a.x < -14 || a.x > 114) { a.k.remove(); a.weg = true; }
    }
    z.autos = z.autos.filter((a) => !a.weg);
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.zeit >= dauer_s) fertig();
  }
  function gruen(i) {
    if (!z.laeuft) return false;
    z.gruenBis[i] = z.zeit + GRUEN_S;
    const n = feld.querySelectorAll(".bs-ampel-name")[i];
    n.classList.remove("an"); void n.offsetWidth; n.classList.add("an");
    return true;
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "ampel", punkte: z.punkte, verpasst: z.weg });
  }
  zeige(); markiere();
  return {
    beiTon: (n) => (BASS_SAITEN.includes(n) ? gruen(BASS_SAITEN.indexOf(n)) : false),
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 3 : 1)) % 4; markiere(); return true; }
      if (t === "Enter" || t === " ") return gruen(z.wahl);
      return false;
    },
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ enten: z.enten.map((e) => ({ saite: BASS_SAITEN[e.i], phase: e.phase, x: e.x, y: e.y })), gruen: [...z.gruen],
                      punkte: z.punkte, verpasst: z.weg, autos: z.autos.map((x) => ({ x: x.x, spur: x.spur })) }),
  };
}

/* ============================================================ 8.0.196: Bass-Zauberin
 * Schleimis kriechen von rechts auf die Zauberin zu. Jeder hat eine Farbe = Saite (E Feuer, A Stern, D Blatt, G Eis);
 * die Saite schickt den Zauber zum vordersten Schleimi - passt die Farbe, macht es „puff“. Ab 30 s tragen manche zwei
 * Farben hintereinander (erst die vordere, dann die nächste - kleine Tonfolgen). Drei Herzen, 90 Sekunden. */
const ZAUBER_SPUR_Y = 80;

export function bassZauberin(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90 } = {}) {
  const O = "bass-zauber";
  const anzeige = el("div", { class: "bs-anzeige" });
  const figur = bild("zauberin", "bs-zauberin", O);
  const feld = el("div", { class: "bs-feld bs-zauberfeld" }, figur);
  flaeche.replaceChildren(anzeige, feld);
  const z = { gegner: [], zauber: [], zeit: 0, punkte: 0, herzen: HERZEN, naechster: 1, wahl: 0, laeuft: true };
  const zeige = () => {
    anzeige.textContent = `✨ ${z.punkte}   ${"❤️".repeat(z.herzen)}${"🤍".repeat(HERZEN - z.herzen)}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`;
  };
  const lege = (k, x, y) => { k.style.left = `${x}%`; k.style.top = `${y}%`; };
  const zeichneGegner = (g) => {
    g.k.src = bassBild(`schleimi-${kleinS(g.farben[0])}`, O);
    g.punkte.replaceChildren(...g.farben.slice(1).map((f) => el("i", { class: `s-${kleinS(f)}` })));
  };
  function neuerGegner() {
    const n = z.zeit > 30 && zufall() < 0.35 ? 2 : 1;
    const farben = Array.from({ length: n }, () => BASS_SAITEN[Math.floor(zufall() * 4)]);
    const k = bild(`schleimi-${kleinS(farben[0])}`, "bs-schleimi", O);
    const punkte = el("span", { class: "bs-schleimi-mehr" });
    const box = el("div", { class: "bs-gegner" }, k, punkte);
    feld.append(box);
    const g = { farben, box, k, punkte, x: 106 };
    zeichneGegner(g); lege(box, g.x, ZAUBER_SPUR_Y);
    z.gegner.push(g);
  }
  function zaubern(n) {
    if (!z.laeuft) return false;
    const ziel = z.gegner.filter((g) => !g.weg).sort((a, b) => a.x - b.x)[0] || null;
    const k = bild(`zauber-${kleinS(n)}`, "bs-zauber", O);
    feld.append(k);
    z.zauber.push({ n, k, x: 16, ziel });
    figur.classList.remove("zaubert"); void figur.offsetWidth; figur.classList.add("zaubert");
    return true;
  }
  function treffer(zb) {
    const g = zb.ziel;
    if (!g || g.weg) return;
    if (g.farben[0] === zb.n) {
      g.farben.shift();
      if (!g.farben.length) {
        g.weg = true; z.punkte++; zeige();
        g.box.classList.add("puff"); setTimeout(() => g.box.remove(), 400);
      } else zeichneGegner(g);
    } else {
      g.box.classList.remove("wackelt"); void g.box.offsetWidth; g.box.classList.add("wackelt");
      const name = { E: "Feuer (E)", A: "Stern (A)", D: "Blatt (D)", G: "Eis (G)" }[g.farben[0]];
      info(`Der Schleimi mag nur ${name}!`);
    }
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    if ((z.naechster -= dt) <= 0) { neuerGegner(); z.naechster = Math.max(2.4, 4.5 - z.zeit / 30); }
    const tempo = 4.2 + z.zeit / 40;                                   /* % je Sekunde - anfangs gut 20 s bis zur Zauberin */
    for (const g of z.gegner.filter((x) => !x.weg)) {
      g.x -= tempo * dt; lege(g.box, g.x, ZAUBER_SPUR_Y);
      if (g.x < 16) {
        g.weg = true; z.herzen--; zeige();
        g.box.classList.add("puff"); setTimeout(() => g.box.remove(), 400);
        figur.classList.remove("aua"); void figur.offsetWidth; figur.classList.add("aua");
      }
    }
    for (const zb of z.zauber) {
      const zielX = zb.ziel && !zb.ziel.weg ? zb.ziel.x : 110;
      zb.x += 70 * dt;
      lege(zb.k, zb.x, ZAUBER_SPUR_Y - 4);
      if (zb.x >= zielX - 2) { zb.fertig = true; zb.k.remove(); if (zielX < 110) treffer(zb); }
    }
    z.zauber = z.zauber.filter((zb) => !zb.fertig);
    z.gegner = z.gegner.filter((g) => !g.weg || g.box.isConnected);
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.herzen <= 0 || z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "zauber", punkte: z.punkte, geschafft: z.herzen > 0 });
  }
  zeige(); lege(figur, 9, ZAUBER_SPUR_Y - 6);
  const auswahl = el("div", { class: "bs-zauberwahl" }, ...BASS_SAITEN.map((n) => el("b", { class: `s-${kleinS(n)}`, "data-ton": n, text: n })));
  flaeche.append(auswahl);
  const markiere = () => [...auswahl.children].forEach((k, i) => k.classList.toggle("wahl", i === z.wahl));
  markiere();
  return {
    beiTon: (n) => (BASS_SAITEN.includes(n) ? zaubern(n) : false),
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 3 : 1)) % 4; markiere(); return true; }
      if (t === "Enter" || t === " ") return zaubern(BASS_SAITEN[z.wahl]);
      return false;
    },
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ gegner: z.gegner.filter((g) => !g.weg).map((g) => ({ farben: [...g.farben], x: g.x })), punkte: z.punkte, herzen: z.herzen }),
  };
}

/* ============================================================ 8.0.197: Hüpf-Frosch
 * Endlos-Läufer: jeder Anschlag (egal welche Saite) = Sprung, ein zweiter in der Luft = Doppelsprung. Baumstämme
 * überspringen, hohe Büsche (ab 25 s) nur mit Doppelsprung, Fliegen in der Luft fangen. Alle 30 s „Mond-Hüpfer“:
 * 6 s lang weniger Schwerkraft. Drei Herzen, 90 Sekunden. Einheiten in % der Fläche, Boden bei 80 %. */
const BODEN = 80, FROSCH_X = 18;

export function huepfFrosch(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90, toene = null } = {}) {
  /* 8.0.260: ab Level 2 springt der Frosch nur beim angezeigten Sprung-Ton (wechselt nach jedem Sprung) */
  const O = "bass-frosch";
  const anzeige = el("div", { class: "bs-anzeige" });
  const welt = el("div", { class: "bs-froschwelt" });
  const frosch = bild("frosch", "bs-frosch", O);
  const feld = el("div", { class: "bs-feld bs-froschfeld" }, welt, frosch);
  flaeche.replaceChildren(anzeige, feld);
  const z = { y: BODEN, vy: 0, sprung: 0, dinge: [], zeit: 0, weg: 0, punkte: 0, herzen: HERZEN, naechstes: 2, mond: 0,
              naechsterMond: 30, unverwundbar: 0, laeuft: true, ziel: toene ? toene[Math.floor(zufall() * toene.length)] : null };
  const neuesZiel = () => { if (toene) { const a = toene.filter((t) => t !== z.ziel); z.ziel = a[Math.floor(zufall() * a.length)]; zeige(); } };
  const zeige = () => {
    anzeige.textContent = `🐝 ${z.punkte}   ${"❤️".repeat(z.herzen)}${"🤍".repeat(HERZEN - z.herzen)}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}` + (z.mond > 0 ? "   🌙" : "") +
      (z.ziel ? `   🎯 Sprung-Ton: ${z.ziel}` : "");
  };
  const lege = (k, x, y) => { k.style.left = `${x}%`; k.style.top = `${y}%`; };
  function neu() {
    const r = zufall();
    const art = z.zeit > 25 && r < 0.25 ? "busch" : r < 0.65 ? "stamm" : "fliege";
    const k = bild(art, `bs-${art}`, O);
    feld.append(k);
    const d = { art, k, x: 108, y: art === "fliege" ? BODEN - 16 - zufall() * 8 : BODEN };
    z.dinge.push(d); lege(k, d.x, d.y);
  }
  function springen() {
    if (!z.laeuft) return false;
    if (z.y >= BODEN - 0.01) { z.vy = -95; z.sprung = 1; }
    else if (z.sprung === 1) { z.vy = -88; z.sprung = 2; frosch.classList.remove("dreht"); void frosch.offsetWidth; frosch.classList.add("dreht"); }
    return true;
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    if (z.zeit >= z.naechsterMond) { z.mond = 6; z.naechsterMond += 30; info("🌙 Mond-Hüpfer! Jetzt springt der Frosch ganz leicht."); }
    if (z.mond > 0 && (z.mond -= dt) <= 0) info("Die Schwerkraft ist wieder normal.");
    const g = z.mond > 0 ? 130 : 260;
    z.vy += g * dt; z.y = Math.min(BODEN, z.y + z.vy * dt);
    if (z.y >= BODEN) { z.vy = 0; z.sprung = 0; }
    lege(frosch, FROSCH_X, z.y);
    const tempo = 26 + z.zeit / 6;                                        /* % je Sekunde */
    z.weg = (z.weg + tempo * dt * 0.5) % 50;
    welt.style.transform = `translateX(-${z.weg}%)`;
    if ((z.naechstes -= dt) <= 0) { neu(); z.naechstes = Math.max(1.2, 2.4 - z.zeit / 60) + zufall() * 0.8; }
    if (z.unverwundbar > 0) z.unverwundbar -= dt;
    for (const d of z.dinge) {
      d.x -= tempo * dt; lege(d.k, d.x, d.y);
      const nah = Math.abs(d.x - FROSCH_X) < (d.art === "busch" ? 4.5 : 4);
      if (!d.erledigt && nah) {
        if (d.art === "fliege") {
          if (Math.abs((z.y - 5) - d.y) < 7) { d.erledigt = true; z.punkte++; zeige(); d.k.classList.add("gefangen"); }
        } else if (z.y > BODEN - (d.art === "busch" ? 21 : 7) && z.unverwundbar <= 0) {
          d.erledigt = true; z.herzen--; z.unverwundbar = 1.2; zeige();
          frosch.classList.remove("aua"); void frosch.offsetWidth; frosch.classList.add("aua");
          info(d.art === "busch" ? "Der Busch ist hoch – zweimal schnell zupfen!" : "Autsch! Zupf etwas früher.");
        }
      }
      if (d.x < -8) { d.k.remove(); d.aus = true; }
    }
    z.dinge = z.dinge.filter((d) => !d.aus);
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.herzen <= 0 || z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "frosch", punkte: z.punkte, geschafft: z.herzen > 0 });
  }
  zeige(); lege(frosch, FROSCH_X, BODEN);
  return {
    beiAnschlag: () => (toene ? false : springen()),
    beiTon: (n) => {                                        /* Level 1: Tonhöhe egal - gesprungen wird schon beim Anschlag */
      if (!toene) return true;
      if (n !== z.ziel) return false;
      const ok = springen(); neuesZiel(); return ok;
    },
    taste: (t) => (t === "Enter" || t === " " || t === "ArrowUp" ? springen() : false),
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ ziel: z.ziel, y: z.y, sprung: z.sprung, herzen: z.herzen, punkte: z.punkte, dinge: z.dinge.map((d) => ({ art: d.art, x: d.x })) }),
  };
}

/* ============================================================ 8.0.198: Hühner-Hof
 * Vier Nester = vier Saiten. Hungrige Küken gucken heraus - die Saite unter dem Nest wirft Körner. Manchmal schläft
 * Mama-Huhn in einem Nest: diese Saite NICHT spielen (übt Abwarten). Ein Küken, das zu lange wartet, piepst traurig
 * weg (kein Herz), Mama wecken kostet ein Herz. Drei Herzen, 90 Sekunden. */
const NEST_X = [20, 40, 60, 80], NEST_Y = 78;

export function huehnerHof(flaeche, { ende = () => {}, zufall = Math.random, info = () => {}, dauer_s = 90 } = {}) {
  const O = "bass-huhn";
  const anzeige = el("div", { class: "bs-anzeige" });
  const feld = el("div", { class: "bs-feld bs-huhnfeld" });
  const nester = BASS_SAITEN.map((n, i) => {
    const gast = bild("kueken", "bs-gast", O);
    const box = el("div", { class: "bs-nest" }, gast, bild("nest", "bs-nestbild", O), el("b", { class: `bs-nestname s-${kleinS(n)}`, text: n }));
    box.style.left = `${NEST_X[i]}%`; box.style.top = `${NEST_Y}%`;
    feld.append(box);
    return { n, box, gast, wer: null, zeit: 0 };
  });
  flaeche.replaceChildren(anzeige, feld);
  const z = { zeit: 0, punkte: 0, verpasst: 0, herzen: HERZEN, naechster: 1.5, mamaPause: 12, wahl: 0, laeuft: true };
  const zeige = () => {
    anzeige.textContent = `🐣 ${z.punkte}   ${"❤️".repeat(z.herzen)}${"🤍".repeat(HERZEN - z.herzen)}   ⏱ ${Math.max(0, Math.ceil(dauer_s - z.zeit))}`;
  };
  const setze = (nest, wer, dauer = 0) => {
    nest.wer = wer; nest.zeit = dauer;
    nest.box.classList.toggle("kueken", wer === "kueken");
    nest.box.classList.toggle("mama", wer === "mama");
    if (wer) nest.gast.src = bassBild(wer, O);
  };
  function fuettern(n) {
    if (!z.laeuft) return false;
    const nest = nester.find((x) => x.n === n);
    if (!nest) return false;
    const korn = bild("korn", "bs-korn", O);
    nest.box.append(korn); setTimeout(() => korn.remove(), 500);
    if (nest.wer === "kueken") {
      z.punkte++; setze(nest, null); zeige();
      nest.box.classList.remove("satt"); void nest.box.offsetWidth; nest.box.classList.add("satt");
    } else if (nest.wer === "mama") {
      z.herzen--; zeige(); setze(nest, null);
      nest.box.classList.remove("geweckt"); void nest.box.offsetWidth; nest.box.classList.add("geweckt");
      info("Bock bock! Mama-Huhn ist aufgewacht. Bei Mama lieber warten.");
    }
    return true;
  }
  function schritt() {
    if (!z.laeuft) return;
    const dt = TAKT_MS / 1000;
    z.zeit += dt;
    for (const nest of nester) {
      if (!nest.wer) continue;
      if ((nest.zeit -= dt) <= 0) {
        if (nest.wer === "kueken") { z.verpasst++; info("Piep … das Küken hatte Hunger."); }
        setze(nest, null);
      }
    }
    const frei = () => nester.filter((x) => !x.wer);
    if ((z.naechster -= dt) <= 0 && frei().length) {
      const f = frei(); const nest = f[Math.floor(zufall() * f.length)];
      setze(nest, "kueken", Math.max(3.2, 6 - z.zeit / 25));
      z.naechster = Math.max(0.9, 2.2 - z.zeit / 50) + zufall() * 0.6;
    }
    if ((z.mamaPause -= dt) <= 0 && frei().length) {
      const f = frei(); setze(f[Math.floor(zufall() * f.length)], "mama", 5);
      z.mamaPause = 9 + zufall() * 6;
    }
    if (Math.floor(z.zeit) !== Math.floor(z.zeit - dt)) zeige();
    if (z.herzen <= 0 || z.zeit >= dauer_s) fertig();
  }
  const uhr = setInterval(schritt, TAKT_MS);
  function fertig() {
    if (!z.laeuft) return;
    z.laeuft = false; clearInterval(uhr);
    ende({ art: "huhn", punkte: z.punkte, verpasst: z.verpasst, geschafft: z.herzen > 0 });
  }
  const markiere = () => nester.forEach((x, i) => x.box.classList.toggle("wahl", i === z.wahl));
  zeige(); markiere();
  return {
    beiTon: (n) => (BASS_SAITEN.includes(n) ? fuettern(n) : false),
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 3 : 1)) % 4; markiere(); return true; }
      if (t === "Enter" || t === " ") return fuettern(BASS_SAITEN[z.wahl]);
      return false;
    },
    stopp() { z.laeuft = false; clearInterval(uhr); },
    zustand: () => ({ nester: nester.map((x) => x.wer), punkte: z.punkte, verpasst: z.verpasst, herzen: z.herzen }),
  };
}
