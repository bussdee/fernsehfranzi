/* FernsehFranzi 9.0.6 - „Zahnputz-Helden“: Zähne putzen mit Franzi, frei mit der Bürste.
 *   Drei Runden nach der KAI-Regel, wie beim Zahnarzt: Kauflächen, Außen, Innen (höchstens 40 Sekunden je Runde, zusammen zwei Minuten).
 *   Bürste: TouchPad oder Maus bewegen (ohne Klick) · Joystick oder Pfeile halten · OK/A putzt einen kleinen Kreis.
 *   Belag geht weg, wo die Bürste sich bewegt. Zahnteufelchen machen wieder schmutzig, bis man sie wegputzt. Wer wild schrubbt, putzt
 *   nicht schneller (die Strecke je Takt ist begrenzt). Danach eine Quizfrage. Neue Bürsten gibt es nach und nach fürs gründliche Putzen.
 * Alles selbst gezeichnet (Canvas). Für den Pi 3: das Bild steht fertig im Speicher, erneuert werden nur die Stellen, an denen sich etwas tut. */
import { el, franzi, persoenlich } from "../gemeinsam.js";
import { ton, liedSpielen, hafter, gehalten, canvasScharf, konfetti } from "./kern.js";
import { gemalt, szene, sparGrund } from "./spielgrafik.js";
import { sage, stimmeAn } from "../sprache.js";

const B = 1200, H = 675, MX = 700, MY = 350;
const RUNDE_S = 40, TAKT_MS = 1000 / 30, STRECKE_MAX = 46, JE_FLECK = 720, REICHWEITE = 64;
const KONTUR = "#4a1808";
const RUNDEN = [
  { id: "kau", buchstabe: "K", name: "Kauflächen", satz: "K wie Kauflächen: Oben auf den Zähnen hin und her putzen!", teufel: 2 },
  { id: "aussen", buchstabe: "A", name: "Außen", satz: "A wie Außen: Zähne zusammen und kleine Kreise malen!", teufel: 3 },
  { id: "innen", buchstabe: "I", name: "Innen", satz: "I wie Innen: Von Rot nach Weiß – vom Zahnfleisch zum Zahn wischen!", teufel: 3 }];
/* [Name, Griff, zweite Farbe, Borsten, ab so oft gründlich geputzt] */
export const BUERSTEN = [["Rote Bürste", "#e2513c", "#ffb39f", "#ffffff", 0], ["Meeres-Bürste", "#2f8fd0", "#a8e4ff", "#d8f6ff", 2], ["Dschungel-Bürste", "#3f9d48", "#c5ef8a", "#f2ffd8", 5],
  ["Sternen-Bürste", "#6a4bc4", "#ffd65c", "#fff3b8", 10], ["Regenbogen-Bürste", "regenbogen", "#ffffff", "#ffe3f4", 18], ["Gold-Bürste", "#e0a020", "#fff1a8", "#fffbe6", 30]];
/* [Frage, Antworten (die erste stimmt), Erklärung] */
export const FRAGEN = [
  ["Wie lange putzt man seine Zähne?", ["2 Minuten", "10 Sekunden", "1 Stunde"], "Zwei Minuten, morgens und abends."],
  ["Was macht Löcher in die Zähne?", ["Säure von Bakterien", "Kaltes Wasser", "Lautes Lachen"], "Bakterien fressen Zucker und machen daraus Säure."],
  ["Wie viele Milchzähne hat ein Kind?", ["20", "8", "50"], "Es sind 20: zehn oben und zehn unten."],
  ["Wie viele Zähne haben Erwachsene höchstens?", ["32", "20", "100"], "Bis zu 32, mit den vier Weisheitszähnen."],
  ["Was ist das Härteste an deinem Körper?", ["Zahnschmelz", "Knochen", "Fingernägel"], "Zahnschmelz ist sogar härter als Knochen."],
  ["Was ist gut für deine Zähne?", ["Wasser", "Limonade", "Eistee"], "Wasser spült, und es ist kein Zucker darin."],
  ["Wofür steht das K in KAI?", ["Kauflächen", "Kitzeln", "Kuchen"], "Kauflächen, Außen, Innen – so vergisst du nichts."],
  ["Wann putzt du abends?", ["Nach dem letzten Essen", "Vor der Schokolade", "Gar nicht"], "Nach dem Putzen nur noch Wasser."],
  ["Womit kaust du harte Sachen?", ["Mit den Backenzähnen", "Mit den Schneidezähnen", "Mit der Zunge"], "Backenzähne zermahlen, Schneidezähne beißen ab."],
  ["Wie oft soll man die Zahnbürste wechseln?", ["Alle 3 Monate", "Jeden Tag", "Nie"], "Etwa alle drei Monate, früher bei krummen Borsten."],
  ["Wie viele Zähne hat eine Schnecke?", ["Tausende", "Keine", "Zwei"], "Viele Tausend winzige, auf ihrer Zunge!"],
  ["Was putzt zwischen den Zähnen?", ["Zahnseide", "Ein Kamm", "Ein Strohhalm"], "Dorthin kommt die Bürste nicht."]];

const merker = () => { try { return JSON.parse(localStorage.getItem(persoenlich("ff-zahnputz"))) || {}; } catch (_) { return {}; } };
const merke = (m) => { try { localStorage.setItem(persoenlich("ff-zahnputz"), JSON.stringify(m)); } catch (_) { /* dann ohne */ } };
const leinwand = (b, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(b)); c.height = Math.max(1, Math.ceil(h)); return c; };

/* ---------------------------------------------------------------- Zähne je Runde */
export function zaehneFuer(runde) {
  const aus = [];
  for (let reihe = 0; reihe < 2; reihe++) for (let i = 0; i < 6; i++) {
    const q = i - 2.5, oben = reihe === 0;
    if (runde === "kau") {                                                         /* Blick auf die Kauflächen: zwei Bögen */
      const w = (oben ? Math.PI : 0) + (oben ? 1 : -1) * (0.13 + i * 0.148) * Math.PI + (oben ? 0 : Math.PI);
      aus.push({ x: MX + Math.cos(w) * 335, y: MY + (oben ? -18 : 18) + Math.sin(w) * 196, b: 104, h: 92, oben });
    } else {
      const innen = runde === "innen", bogen = q * q * (innen ? 5 : 4);
      aus.push({ x: MX + q * 112, y: innen ? (oben ? 208 + bogen : 498 - bogen) : oben ? 272 + bogen * 0.5 : 420 - bogen * 0.5, b: 106, h: innen ? 118 : 136 - bogen * 0.4, oben });
    }
  }
  return aus.map((z) => ({ ...z, flecken: [[-0.24, -0.24], [0.24, -0.2], [0, 0.04], [-0.24, 0.27], [0.25, 0.26]].map(([dx, dy], n) => (
    { x: z.x + dx * z.b, y: z.y + dy * z.h, r: 17 + (n * 7) % 9, rest: 1, art: n % 3 })) }));
}

/* ---------------------------------------------------------------- Zeichnen */
function mund(g, runde) {
  g.save();
  g.lineWidth = 8; g.strokeStyle = KONTUR;
  g.beginPath(); g.ellipse(MX, MY, 452, 276, 0, 0, Math.PI * 2);                    /* Lippen */
  const l = g.createLinearGradient(0, MY - 276, 0, MY + 276);
  l.addColorStop(0, "#ff9a92"); l.addColorStop(0.5, "#ec6a6c"); l.addColorStop(1, "#d24a58"); g.fillStyle = l; g.fill(); g.stroke();
  g.beginPath(); g.ellipse(MX, MY, 414, 238, 0, 0, Math.PI * 2);
  const i = g.createRadialGradient(MX, MY, 40, MX, MY, 400);
  i.addColorStop(0, "#5a1226"); i.addColorStop(1, "#96283c"); g.fillStyle = i; g.fill(); g.lineWidth = 6; g.stroke();
  g.clip();
  if (runde !== "aussen") {                                                        /* Zunge */
    g.beginPath(); g.ellipse(MX, runde === "kau" ? MY + 22 : MY + 6, runde === "kau" ? 190 : 230, runde === "kau" ? 92 : 58, 0, 0, Math.PI * 2);
    g.fillStyle = "#f2808c"; g.fill(); g.lineWidth = 5; g.stroke();
    g.beginPath(); g.moveTo(MX - 110, MY + 14); g.quadraticCurveTo(MX, MY + 34, MX + 110, MY + 14); g.strokeStyle = "rgba(120, 20, 40, .45)"; g.stroke();
  }
  g.strokeStyle = KONTUR; g.lineWidth = 6; g.fillStyle = "#f58d96";                  /* Zahnfleisch */
  if (runde === "kau") {
    g.beginPath(); g.ellipse(MX, MY - 18, 402, 250, 0, Math.PI, 0); g.ellipse(MX, MY - 18, 262, 138, 0, 0, Math.PI, true); g.closePath(); g.fill(); g.stroke();
    g.beginPath(); g.ellipse(MX, MY + 18, 402, 250, 0, 0, Math.PI); g.ellipse(MX, MY + 18, 262, 138, 0, Math.PI, 0, true); g.closePath(); g.fill(); g.stroke();
  } else {
    const o = runde === "innen" ? 172 : 226, u = runde === "innen" ? 534 : 466;
    g.beginPath(); g.moveTo(MX - 460, 60); g.lineTo(MX - 460, o + 40); g.quadraticCurveTo(MX, o - 34, MX + 460, o + 40); g.lineTo(MX + 460, 60); g.closePath(); g.fill(); g.stroke();
    g.beginPath(); g.moveTo(MX - 460, 660); g.lineTo(MX - 460, u - 40); g.quadraticCurveTo(MX, u + 34, MX + 460, u - 40); g.lineTo(MX + 460, 660); g.closePath(); g.fill(); g.stroke();
  }
  g.restore();
}

function zahn(g, z, runde) {
  const x = z.x - z.b / 2, y = z.y - z.h / 2, eck = runde === "kau" ? 30 : 0;
  g.save();
  g.beginPath();
  if (eck) g.roundRect(x, y, z.b, z.h, eck);
  else g.roundRect(x, y, z.b, z.h, z.oben ? [20, 20, 34, 34] : [34, 34, 20, 20]);
  const v = g.createLinearGradient(x, y, x + z.b * 0.7, y + z.h);
  v.addColorStop(0, "#ffffff"); v.addColorStop(0.6, "#f8fbff"); v.addColorStop(1, "#d3e2f0");
  g.fillStyle = v; g.fill(); g.strokeStyle = KONTUR; g.lineWidth = 5; g.stroke();
  if (eck) {                                                                       /* Kaufläche mit Höckern */
    g.strokeStyle = "rgba(110, 140, 170, .55)"; g.lineWidth = 5; g.lineCap = "round";
    g.beginPath(); g.moveTo(z.x - 26, z.y + 2); g.quadraticCurveTo(z.x, z.y - 10, z.x + 26, z.y + 2); g.moveTo(z.x - 2, z.y - 24); g.quadraticCurveTo(z.x + 7, z.y, z.x - 2, z.y + 24); g.stroke();
  }
  g.fillStyle = "rgba(255, 255, 255, .95)"; g.beginPath(); g.ellipse(x + z.b * 0.26, y + z.h * 0.22, 9, 16, 0.4, 0, Math.PI * 2); g.fill();
  g.restore();
}

function fleck(g, f) {
  if (f.rest <= 0.02) return;
  g.save();
  g.globalAlpha = Math.min(1, 0.25 + f.rest * 0.75);
  g.fillStyle = ["#d9b43c", "#b98a34", "#c7c04a"][f.art];
  const r = f.r * (0.55 + f.rest * 0.45);
  g.beginPath();                                                                   /* klebriger Klecks aus runden Tropfen */
  for (const [w, d, q] of [[0, 0, 1], [0.5, 0.8, 0.5], [2.3, 0.75, 0.58], [3.9, 0.8, 0.46], [5.2, 0.7, 0.55]]) {
    const a = w + f.art * 1.3, x = f.x + Math.cos(a) * r * d, y = f.y + Math.sin(a) * r * d;
    g.moveTo(x + r * q, y); g.arc(x, y, r * q, 0, Math.PI * 2);
  }
  g.fill();
  g.fillStyle = "rgba(90, 56, 10, .35)"; g.beginPath(); g.arc(f.x + r * 0.25, f.y + r * 0.2, r * 0.3, 0, Math.PI * 2); g.arc(f.x - r * 0.4, f.y - r * 0.2, r * 0.18, 0, Math.PI * 2); g.fill();
  g.restore();
}

const TEUFEL = ["#8bc34a", "#b06ad0", "#f0883c"];
function teufelBild(farbe, f, zu) {                                               /* Zahnteufelchen, 92 × 92 */
  const c = leinwand(92 * f, 92 * f), g = c.getContext("2d");
  g.scale(f, f); g.translate(46, 50); g.strokeStyle = KONTUR; g.lineWidth = 4; g.lineJoin = "round";
  g.fillStyle = "#ffe08a";
  for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * 12, -24); g.lineTo(s * 26, -42); g.lineTo(s * 27, -18); g.closePath(); g.fill(); g.stroke(); }
  g.fillStyle = farbe; g.beginPath(); g.moveTo(-32, 6); g.bezierCurveTo(-36, -36, 36, -36, 32, 6); g.bezierCurveTo(34, 24, 26, 34, 18, 26); g.quadraticCurveTo(9, 18, 0, 28); g.quadraticCurveTo(-9, 18, -18, 26); g.bezierCurveTo(-26, 34, -34, 24, -32, 6); g.fill(); g.stroke();
  for (const s of [-1, 1]) {
    if (zu) { g.beginPath(); g.moveTo(s * 12 - 7, -10); g.lineTo(s * 12 + 7, -4); g.moveTo(s * 12 - 7, -4); g.lineTo(s * 12 + 7, -10); g.stroke(); continue; }
    g.fillStyle = "#fff"; g.beginPath(); g.arc(s * 12, -8, 9, 0, Math.PI * 2); g.fill(); g.lineWidth = 3; g.stroke();
    g.fillStyle = KONTUR; g.beginPath(); g.arc(s * 10, -6, 4, 0, Math.PI * 2); g.fill();
  }
  g.fillStyle = "#5a1226"; g.beginPath(); g.moveTo(-13, 6); g.quadraticCurveTo(0, zu ? 2 : 24, 13, 6); g.closePath(); g.fill(); g.lineWidth = 3; g.stroke();
  if (!zu) { g.fillStyle = "#fff"; g.beginPath(); g.moveTo(-6, 7); g.lineTo(-2, 13); g.lineTo(1, 7); g.fill(); }
  return c;
}

/* Bürste 250 × 250: der Bürstenkopf sitzt bei (70, 60), der Griff geht nach rechts unten */
function buersteBild([, griff, zweite, borsten], f) {
  const c = leinwand(250 * f, 250 * f), g = c.getContext("2d");
  g.scale(f, f); g.translate(70, 60); g.rotate(0.72); g.strokeStyle = KONTUR; g.lineWidth = 5; g.lineJoin = "round";
  let farbe = griff;
  if (griff === "regenbogen") { farbe = g.createLinearGradient(-40, 0, 200, 0); ["#e2513c", "#f0a030", "#f4dc4a", "#57b85c", "#3f8fd0", "#8a5bd0"].forEach((x, i) => farbe.addColorStop(i / 5, x)); }
  g.fillStyle = farbe; g.beginPath(); g.roundRect(-44, -16, 96, 28, 13); g.fill(); g.stroke();
  g.beginPath(); g.moveTo(48, -8); g.lineTo(92, -11); g.lineTo(196, -14); g.quadraticCurveTo(210, 0, 196, 13); g.lineTo(92, 9); g.lineTo(48, 6); g.closePath(); g.fill(); g.stroke();
  g.fillStyle = zweite; g.beginPath(); g.roundRect(112, -7, 66, 13, 6); g.fill();
  g.fillStyle = borsten; g.lineWidth = 4;
  for (let i = 0; i < 5; i++) { g.beginPath(); g.roundRect(-41 + i * 18, 9, 16, 24, 4); g.fill(); g.stroke(); }
  return c;
}

/* ---------------------------------------------------------------- Das Spiel */
export function zaehnePutzen(flaeche, fertig) {
  gemalt(flaeche, "pflege");
  const haft = hafter(), m = merker();
  const z = { phase: "wahl", runde: -1, aus: false, x: MX, y: MY, zx: MX, zy: MY, ziel: false, kreis: 0, kreisMitte: null, zaehne: [], teufel: [], blasen: [], zeit: 0, sauber: [0, 0, 0],
              schrubb: 0, wild: 0, tick: 0, gefangen: 0, karte: null, stimme: false };
  stimmeAn().then((an) => { z.stimme = an; }).catch(() => {});
  const canvas = el("canvas", { class: "zp-leinwand" });
  const figur = el("div", { class: "zp-franzi" }, franzi("froh", "zp-figur"));
  const schritte = RUNDEN.map((r) => el("div", { class: "zp-schritt" }, el("b", { text: r.buchstabe }), el("span", { text: r.name }), el("i", { class: "zp-balken" }, el("b"))));
  const zeit = el("div", { class: "zp-zeit" }), satz = el("div", { class: "zp-satz", text: "Such dir eine Zahnbürste aus!" });
  const wurzel = el("div", { class: "zp-wurzel zp-frei" }, canvas, el("div", { class: "zp-oben" }, ...schritte, zeit), figur, satz);
  flaeche.append(wurzel);
  const breite = wurzel.clientWidth || B, f0 = breite / B;
  const g = canvasScharf(canvas, breite, breite * H / B);
  const f = g.getTransform().a * f0;
  g.setTransform(f, 0, 0, f, 0, 0);
  const grund = sparGrund(canvas), boden = leinwand(canvas.width, canvas.height), rein = leinwand(canvas.width, canvas.height);
  const gB = boden.getContext("2d"), gR = rein.getContext("2d");
  for (const x of [gB, gR]) x.setTransform(f, 0, 0, f, 0, 0);
  let bad = null, buerste = null;
  const teufelBilder = TEUFEL.map((x) => [teufelBild(x, f, false), teufelBild(x, f, true)]);
  const liedStopp = liedSpielen("zaehne", 0.07);
  haft.weg(liedStopp);

  const gesicht = (s) => figur.replaceChildren(franzi(s, "zp-figur"));
  const sagen = (text, laut = false) => { if (satz.textContent !== text) satz.textContent = text; if (laut && z.stimme) sage(text.replace(/[^\p{L}\p{N} .,:!?–-]/gu, "")); };
  const anteil = () => Math.round(z.sauber.reduce((s, x) => s + x, 0) / RUNDEN.length * 100);
  const ergebnis = () => ({ geputzt: z.sauber.some((x) => x > 0.005), anteil: anteil() });
  const ende = () => { if (z.aus) return; z.aus = true; fertig(ergebnis()); };

  function malen() {                                                               /* Bad, Mund und alle Zähne fertig in den Speicher */
    const r = RUNDEN[Math.max(0, z.runde)].id;
    if (bad) gR.drawImage(bad, 0, 0, B, H); else { gR.fillStyle = "#b9e2ee"; gR.fillRect(0, 0, B, H); }
    mund(gR, r);
    for (const x of z.zaehne) zahn(gR, x, r);
    gB.save(); gB.setTransform(1, 0, 0, 1, 0, 0); gB.drawImage(rein, 0, 0); gB.restore();
    for (const x of z.zaehne) for (const q of x.flecken) fleck(gB, q);
    grund.alles();
  }
  function zahnNeu(x) {                                                            /* nur diesen Zahn erneuern */
    const r = 12, l = Math.floor((x.x - x.b / 2 - r) * f), o = Math.floor((x.y - x.h / 2 - r) * f), b = Math.ceil((x.b + 2 * r) * f), h = Math.ceil((x.h + 2 * r) * f);
    gB.save(); gB.setTransform(1, 0, 0, 1, 0, 0); gB.drawImage(rein, l, o, b, h, l, o, b, h); gB.restore();
    gB.save(); gB.setTransform(1, 0, 0, 1, 0, 0); gB.beginPath(); gB.rect(l, o, b, h); gB.clip(); gB.setTransform(f, 0, 0, f, 0, 0);
    for (const n of z.zaehne) if (Math.abs(n.x - x.x) < x.b + 30 && Math.abs(n.y - x.y) < x.h + 30) for (const q of n.flecken) fleck(gB, q);
    gB.restore();
    grund.stelle(x.x - x.b / 2 - r, x.y - x.h / 2 - r, x.b + 2 * r, x.h + 2 * r);
  }
  const rundeSauber = () => { const alle = z.zaehne.flatMap((x) => x.flecken); return alle.length ? 1 - alle.reduce((s, q) => s + q.rest, 0) / alle.length : 0; };

  function anzeige() {
    schritte.forEach((k, i) => {
      k.classList.toggle("jetzt", i === z.runde && z.phase === "putzen"); k.classList.toggle("fertig", z.sauber[i] >= 0.97);
      k.querySelector("i b").style.width = `${Math.round(z.sauber[i] * 100)}%`;
    });
    const rest = Math.max(0, Math.ceil(RUNDE_S - z.zeit));
    const t = z.phase === "putzen" ? `⏱️ ${rest}` : "";
    if (zeit.textContent !== t) zeit.textContent = t;
  }

  function starteRunde(nr) {
    z.runde = nr; z.phase = "putzen"; z.zeit = 0; z.zaehne = zaehneFuer(RUNDEN[nr].id); z.blasen = [];
    z.teufel = Array.from({ length: RUNDEN[nr].teufel }, (_, i) => ({ art: (nr + i) % TEUFEL.length, zahn: (3 + i * 4) % 12, x: MX, y: MY, leben: 2, wehe: 0, wartet: 50 + i * 25, w: i * 2 }));
    z.x = z.zx = MX; z.y = z.zy = MY; z.ziel = false;
    malen(); anzeige(); sagen(RUNDEN[nr].satz, true); gesicht("froh"); ton("ok");
  }
  function rundeFertig(blitzblank) {
    z.phase = "pause"; z.sauber[z.runde] = blitzblank ? 1 : rundeSauber();
    if (blitzblank) { for (const x of z.zaehne) { for (const q of x.flecken) q.rest = 0; x.glanz = 22; } malen(); }
    ton(blitzblank ? "sieg" : "punkt"); gesicht("jubel");
    sagen(blitzblank ? `${RUNDEN[z.runde].name}: blitzblank! ✨` : `Zeit um! ${RUNDEN[z.runde].name}: ${Math.round(z.sauber[z.runde] * 100)} % sauber.`);
    anzeige();
    haft.spaeter(() => { if (!z.aus) { if (z.runde + 1 < RUNDEN.length) starteRunde(z.runde + 1); else schluss(); } }, 1800);
  }
  function blase(x, y, n = 1) {
    for (let i = 0; i < n && z.blasen.length < 36; i++) z.blasen.push({ x: x + (Math.random() - 0.5) * 60, y: y + (Math.random() - 0.5) * 40, r: 5 + Math.random() * 11, vy: -0.6 - Math.random() * 1.6, t: 18 + Math.random() * 16 });
  }

  /* ---- Bürste bewegen und putzen (30× je Sekunde) */
  function logik() {
    if (z.phase !== "putzen") { z.blasen = z.blasen.filter((b) => (b.y += b.vy, --b.t > 0)); return; }
    z.tick++; z.zeit += TAKT_MS / 1000;
    const vx = (gehalten("ArrowRight") ? 1 : 0) - (gehalten("ArrowLeft") ? 1 : 0), vy = (gehalten("ArrowDown") ? 1 : 0) - (gehalten("ArrowUp") ? 1 : 0);
    if (vx || vy) { const s = 17 / Math.hypot(vx, vy); z.zx += vx * s; z.zy += vy * s; }
    z.zx = Math.max(MX - 420, Math.min(MX + 420, z.zx)); z.zy = Math.max(MY - 235, Math.min(MY + 235, z.zy));
    let nx = z.zx, ny = z.zy;
    if (z.kreis > 0) { z.kreis--; const w = z.kreis / 12 * Math.PI * 2; nx += Math.cos(w) * 30 - 30 * (z.kreis === 0); ny += Math.sin(w) * 30; if (!z.kreis) { nx = z.zx; ny = z.zy; } }
    const weg = Math.hypot(nx - z.x, ny - z.y), kreis = z.kreis > 0 ? 2 : 1;                /* kleine Kreise putzen am besten */
    z.x = nx; z.y = ny;
    if (weg > 1.5) putzen(Math.min(weg, STRECKE_MAX) * kreis);
    z.wild = Math.max(0, z.wild + (weg > 130 ? 2 : -1));
    if (z.wild > 24) { z.wild = 0; sagen("Sanft! Kleine Kreise putzen besser als wildes Schrubben."); }
    teufelTakt();
    z.blasen = z.blasen.filter((b) => (b.y += b.vy, --b.t > 0));
    if (z.tick % 10 === 0) {
      z.sauber[z.runde] = rundeSauber(); anzeige();
      if (z.sauber[z.runde] >= 0.97 && !z.teufel.length) return rundeFertig(true);
      if (z.sauber[z.runde] >= 0.97) sagen("Jetzt noch die Zahnteufelchen wegputzen!");
    }
    if (z.zeit >= RUNDE_S) rundeFertig(rundeSauber() >= 0.97);
    return undefined;
  }
  function putzen(weg) {
    let traf = false;
    for (const x of z.zaehne) {
      if (Math.abs(x.x - z.x) > x.b / 2 + REICHWEITE || Math.abs(x.y - z.y) > x.h / 2 + REICHWEITE) continue;
      let neu = false;
      for (const q of x.flecken) if (q.rest > 0 && Math.hypot(q.x - z.x, q.y - z.y) < REICHWEITE) { q.rest = Math.max(0, q.rest - weg / JE_FLECK); if (q.rest < 0.06) q.rest = 0; neu = true; }
      if (neu) {
        traf = true; zahnNeu(x);
        if (x.flecken.every((q) => q.rest === 0)) { ton("punkt", { laut: 0.12 }); x.glanz = 22; blase(x.x, x.y, 4); }
      }
    }
    z.schrubb += weg;
    if (z.schrubb > 90) { z.schrubb = 0; if (traf) { blase(z.x, z.y, 1); ton("bewegen", { laut: 0.05, faktor: 0.8 + Math.random() * 0.3 }); } }
    for (const t of z.teufel) if (!t.wehe && Math.hypot(t.x - z.x, t.y - z.y) < 62 && weg > 5) {
      t.leben--; t.wehe = 14;
      if (t.leben > 0) { ton("anschlag", { faktor: 1.4 }); t.wartet = 6; } else { ton("ok", { faktor: 1.5 }); blase(t.x, t.y, 9); z.gefangen++; sagen(["Weg ist es!", "Erwischt!", "Fort mit dir!"][z.gefangen % 3] + " 🫧"); }
    }
    z.teufel = z.teufel.filter((t) => t.leben > 0);
  }
  function teufelTakt() {
    for (const t of z.teufel) {
      const ziel = z.zaehne[t.zahn];
      t.w += 0.25; if (t.wehe) t.wehe--;
      t.x += (ziel.x - t.x) * 0.14; t.y += (ziel.y - t.y) * 0.14;
      if (--t.wartet > 0) continue;
      const q = ziel.flecken[Math.floor(Math.random() * 5)];                        /* erst krümeln, dann weiterhüpfen */
      if (q.rest < 0.6) { q.rest = 0.6; zahnNeu(ziel); }
      t.zahn = Math.floor(Math.random() * 12); t.wartet = 55 + Math.random() * 45;
    }
  }

  function zeichne() {
    grund.male(g, boden, 0, 0);
    for (const x of z.zaehne) if (x.glanz > 0) {
      x.glanz--;
      const s = Math.sin(x.glanz / 22 * Math.PI) * 26, sx = x.x + x.b * 0.24, sy = x.y - x.h * 0.24;
      g.fillStyle = "#ffe066"; g.strokeStyle = KONTUR; g.lineWidth = 2.5; g.beginPath();
      for (let i = 0; i < 8; i++) { const w = i / 8 * Math.PI * 2, r = i % 2 ? s * 0.3 : s; g.lineTo(sx + Math.cos(w) * r, sy + Math.sin(w) * r); }
      g.closePath(); g.fill(); g.stroke(); grund.stelle(sx - 30, sy - 30, 60, 60);
    }
    for (const t of z.teufel) {
      const y = t.y - Math.abs(Math.sin(t.w)) * 9;
      g.drawImage(teufelBilder[t.art][t.wehe ? 1 : 0], t.x - 46, y - 50, 92, 92); grund.stelle(t.x - 48, y - 52, 96, 96);
    }
    g.lineWidth = 2; g.strokeStyle = "rgba(90, 150, 190, .8)"; g.fillStyle = "rgba(255, 255, 255, .85)";
    for (const b of z.blasen) { g.beginPath(); g.arc(b.x, b.y, b.r, 0, Math.PI * 2); g.fill(); g.stroke(); grund.stelle(b.x - b.r - 3, b.y - b.r - 3, 2 * b.r + 6, 2 * b.r + 6); }
    if (buerste && z.phase === "putzen") { g.drawImage(buerste, z.x - 62, z.y - 72, 250, 250); grund.stelle(z.x - 62, z.y - 72, 250, 250); }
  }

  /* ---- Karte mit Auswahl (Bürste, Quizfrage): ← → und OK, oder anklicken */
  function karte(titel, wahl, nimm, start = 0) {
    const knoepfe = wahl.map((w, i) => { const k = el("button", { class: "zp-wahl" + (w.zu ? " zu" : ""), type: "button", tabindex: "-1" }, w.bild || null, el("span", { text: w.text }), w.klein ? el("small", { text: w.klein }) : null);
      k.addEventListener("click", () => { z.karte.nr = i; markiere(); ok(); }); return k; });
    const knoten = el("div", { class: "zp-karte" }, el("h3", { text: titel }), el("div", { class: "zp-wahlen" }, ...knoepfe));
    const markiere = () => knoepfe.forEach((k, i) => k.classList.toggle("gewaehlt", i === z.karte?.nr));
    const ok = () => { const w = wahl[z.karte.nr]; if (w.zu) { ton("anschlag"); sagen(w.klein); return; } nimm(z.karte.nr, knoepfe); };
    z.karte?.knoten.remove();
    z.karte = { nr: start, knoten, ok, geh: (d) => { z.karte.nr = (z.karte.nr + d + wahl.length) % wahl.length; markiere(); ton("bewegen"); } };
    markiere(); wurzel.append(knoten);
  }
  const karteZu = () => { z.karte?.knoten.remove(); z.karte = null; };

  function buersteWaehlen() {
    const n = m.gruendlich || 0, frei = BUERSTEN.filter((b) => b[4] <= n).length;
    karte("Deine Zahnbürste", BUERSTEN.map((b) => ({ text: b[0], zu: b[4] > n, klein: b[4] > n ? `🔒 noch ${b[4] - n}× gründlich putzen` : "", bild: buersteBild(b, 0.6) })), (nr) => {
      buerste = buersteBild(BUERSTEN[nr], f); merke({ ...merker(), buerste: nr }); karteZu(); starteRunde(0);
    }, Math.min(m.buerste ?? 0, frei - 1));
  }

  function schluss() {
    const p = anteil(), vorher = merker(), nr = (vorher.frage || 0) % FRAGEN.length, [frage, antworten, erklaerung] = FRAGEN[nr];
    const n = (vorher.gruendlich || 0) + (p >= 50 ? 1 : 0), neu = p >= 50 && BUERSTEN.find((b) => b[4] === n);
    merke({ ...vorher, frage: nr + 1, gruendlich: n });
    z.phase = "schluss"; gesicht("jubel"); konfetti(wurzel); ton("sieg"); anzeige();
    const sterne = p >= 95 ? 3 : p >= 75 ? 2 : p >= 40 ? 1 : 0;
    sagen(`${"⭐".repeat(sterne)} ${p} % sauber, ${z.gefangen} Zahnteufelchen weggeputzt.${neu ? ` Neu für dich: ${neu[0]}!` : ""}`);
    haft.spaeter(() => {
      if (z.aus) return;
      const folge = antworten.map((_, i) => (i + nr) % antworten.length);                /* die richtige steht nicht immer vorn */
      karte("Weißt du das? " + frage, folge.map((i) => ({ text: antworten[i] })), (i, knoepfe) => {
        if (z.beantwortet) return;
        z.beantwortet = true;
        const richtig = folge[i] === 0;
        knoepfe[folge.indexOf(0)].classList.add("richtig"); if (!richtig) knoepfe[i].classList.add("falsch");
        ton(richtig ? "sieg" : "anschlag"); sagen((richtig ? "Richtig! " : "Fast! ") + erklaerung, true);
        haft.spaeter(ende, 4200);
      });
    }, 2600);
  }

  const zeiger = (e) => {
    if (z.phase !== "putzen") return;
    const r = canvas.getBoundingClientRect();
    z.zx = (e.clientX - r.left) / r.width * B; z.zy = (e.clientY - r.top) / r.height * H;
  };
  haft.an(wurzel, "pointermove", zeiger); haft.an(wurzel, "pointerdown", zeiger);
  szene("bad", (b) => { bad = b; if (!z.aus) malen(); });
  malen(); anzeige(); buersteWaehlen();
  const lauf = haft.takt(TAKT_MS, logik, zeichne);
  lauf.pausierbar = true;
  return {
    taste(t) {
      if (z.aus) return true;
      const pfeil = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[t], ok = t === "Enter" || t === " ";
      if (z.karte) { if (z.beantwortet) return pfeil || ok; if (pfeil) z.karte.geh(pfeil[0] + pfeil[1]); else if (ok) z.karte.ok(); else return false; return true; }
      if (pfeil) { if (z.phase === "putzen" && !gehalten(t)) { z.zx += pfeil[0] * 34; z.zy += pfeil[1] * 34; } return true; }
      if (ok) { if (z.phase === "putzen" && z.kreis < 4) z.kreis = 13; return true; }
      return false;                                                                /* STOP: das Zimmer beendet das Spiel (ergebnis) */
    },
    ergebnis, zustand: z,
    schliesse() { z.aus = true; haft.alles(); },
  };
}
