/* FernsehFranzi 6.8.2 - 3D-Labyrinth (eigener Entwurf, Raycasting wie in alten Labyrinth-Spielen).
 *
 * Bewegung Feld für Feld, damit es auch mit kurzen Tastendrücken der Fernbedienung gut geht:
 * ↑ ein Feld vor · ↓ ein Feld zurück · ← → drehen · OK Karte an/aus · STOP zurück.
 * Ziel: den Schatz finden; unterwegs liegen Sterne. Jedes Labyrinth wird neu gebaut (drei Größen).
 * Gezeichnet wird in kleiner Auflösung (320 × 180) und vom Browser hochskaliert - so bleibt der Pi 3 flüssig.
 * 8.0.20: Gezeichnete Steinwände (web/bilder/spiele/labyrinth/): Ausgang hinter dem Start, Schatz-Wand am Ziel, Franzi lugt
 * aus einer Wand (ihr Versteck), Fackeln und Schilde als Deko; private Wandbilder (web/bilder/privat/labyrinth/) wenn da.
 * 8.0.28: „🗝️ Abenteuer“ - auf dem Weg zum Schatz eine verschlossene Tür (Schlüssel liegt in einer Sackgasse) und eine
 * Rätsel-Tür (Grundschul-Aufgabe passend zur Klasse lösen). Plan für mehr: .local/intern/docs/LABYRINTH-ABENTEUER.md.
 */
import { el, stufe } from "../gemeinsam.js";
import { kopf, ton, konfetti, menue } from "./kern.js";
import { themen } from "./grundschule.js";
import { TUER_FARBE, STOCKWERKE, stockwerk, zufallsAbenteuer, tippZiel, richtungsWort, taktSchloss, fackelSchloss } from "./labyrinth-abenteuer.js";   /* 8.0.56 */
const BURG_SPEICHER = "ff-lab-burg";
const burgStand = () => { try { return Math.max(0, Math.min(STOCKWERKE.length, +(localStorage.getItem(BURG_SPEICHER) || 0))); } catch (_) { return 0; } };
const burgMerken = (n) => { try { localStorage.setItem(BURG_SPEICHER, String(n)); } catch (_) { /* ohne */ } };
const DING_ZEICHEN = { schluessel: "🗝️", hebel: "🕹️", platte: "🔘", truhe: "🧰", karte: "🗺️", stern: "⭐", brief: "✉️" };
const FARB_RGB = { rot: [210, 60, 60], blau: [70, 110, 220], gelb: [230, 190, 50] };

const GROESSEN = [{ name: "🌱 Klein", n: 7 }, { name: "🌳 Mittel", n: 11 }, { name: "🏰 Groß", n: 15 }, { name: "🐉 Riesig", n: 21 }];   /* 8.0.20: Riesig */
/* 6.9.19: Auflösung je Stufe - sparsam 320×180 (Pi 3), hoch 480×270 */
let RB = 320, RH = 180;
const RICHTUNG = [[1, 0], [0, 1], [-1, 0], [0, -1]];     /* Osten, Süden, Westen, Norden */
/* 8.0.20: Wand-Bilder (256 × 256), einmal geladen */
const WAND = {};
function wandLaden() {
  const lade = (name, pfad) => { if (WAND[name]) return; const i = new Image(); i.onload = () => { WAND[name] = i; }; i.src = pfad; };
  for (const n of ["wand", "ausgang", "franzi", "fackel", "schild", "schatz", "tuer", "tuer-raetsel"]) lade(n, `/bilder/spiele/labyrinth/${n}.jpg`);
  for (const n of ["bild-1", "bild-2"]) lade(n, `/bilder/privat/labyrinth/${n}.jpg`);
}
/* Seite einer Wand, von der aus man schaut (Blickrichtung dx, dy): W = von Westen her (Blick nach Osten) … */
const SEITE = (dx, dy) => (dx > 0 ? "W" : dx < 0 ? "O" : dy > 0 ? "N" : "S");

/** Labyrinth (ungerade Größe n): 1 = Wand, 0 = Gang. Tiefensuche mit Rücksprung. */
export function baue(n, zufall = Math.random) {
  const k = Array.from({ length: n }, () => Array(n).fill(1));
  const stapel = [[1, 1]];
  k[1][1] = 0;
  while (stapel.length) {
    const [x, y] = stapel[stapel.length - 1];
    const frei = [[2, 0], [-2, 0], [0, 2], [0, -2]].filter(([dx, dy]) => {
      const nx = x + dx, ny = y + dy;
      return nx > 0 && ny > 0 && nx < n - 1 && ny < n - 1 && k[ny][nx] === 1;
    });
    if (!frei.length) { stapel.pop(); continue; }
    const [dx, dy] = frei[Math.floor(zufall() * frei.length)];
    k[y + dy / 2][x + dx / 2] = 0; k[y + dy][x + dx] = 0;
    stapel.push([x + dx, y + dy]);
  }
  return k;
}

/** 8.0.28: Türen auf den Weg zum Schatz setzen (k: 2 = Schlüssel-Tür, 3 = Rätsel-Tür) - Rückgabe: Lage des Schlüssels oder null */
export function abenteuerAufbauen(k, schatz) {
  const weg = (() => {                               /* Weg Start -> Schatz (Breitensuche) */
    const vor = new Map([["1,1", null]]), q = [[1, 1]];
    while (q.length) { const [x, y] = q.shift(); if (x === schatz[0] && y === schatz[1]) break;
      for (const [dx, dy] of RICHTUNG) { const nx = x + dx, ny = y + dy, key = nx + "," + ny;
        if (k[ny][nx] === 0 && !vor.has(key)) { vor.set(key, [x, y]); q.push([nx, ny]); } } }
    const l = []; let p = schatz; while (p) { l.unshift(p); p = vor.get(p[0] + "," + p[1]); } return l; })();
  /* Türen nur auf Verbindungsfeldern (ein Koordinate gerade) - so sitzen sie im Gang zwischen zwei Feldern */
  const tuerAuf = (anteil) => { for (let i = Math.floor(weg.length * anteil); i < weg.length - 1; i++) { const [x, y] = weg[i]; if ((x + y) % 2 === 1) return [x, y]; } return null; };
  const t1 = tuerAuf(0.35), t2 = tuerAuf(0.7);
  if (t1) k[t1[1]][t1[0]] = 2;
  if (t2 && (!t1 || t2[0] !== t1[0] || t2[1] !== t1[1])) k[t2[1]][t2[0]] = 3;
  if (t1) {                                          /* Schlüssel: weiteste Sackgasse, die man ohne die Tür erreicht */
    const weit = new Map([["1,1", 0]]), q = [[1, 1]]; let best = null, weitest = null;
    while (q.length) { const [x, y] = q.shift();
      if ((x !== 1 || y !== 1) && (!weitest || weit.get(x + "," + y) > weit.get(weitest[0] + "," + weitest[1]))) weitest = [x, y];
      const offen = RICHTUNG.filter(([dx, dy]) => k[y + dy][x + dx] !== 1).length;      /* echte Sackgasse (Türen zählen als offen) */
      if (offen === 1 && (x !== 1 || y !== 1) && (!best || weit.get(x + "," + y) > weit.get(best[0] + "," + best[1]))) best = [x, y];
      for (const [dx, dy] of RICHTUNG) { const nx = x + dx, ny = y + dy, key = nx + "," + ny;
        if (k[ny][nx] === 0 && !weit.has(key)) { weit.set(key, weit.get(x + "," + y) + 1); q.push([nx, ny]); } } }
    best = best || weitest;                          /* keine Sackgasse vor der Tür: das weiteste Feld davor */
    const s_ = best ? { x: best[0], y: best[1] } : null;
    if (!s_) k[t1[1]][t1[0]] = 0;
    return s_;          /* kein Platz für den Schlüssel: Tür weg */
  }
  return null;
}

/** weitestes Feld vom Start (Breitensuche) - dort liegt der Schatz */
function weitestes(k) {
  const n = k.length, weit = Array.from({ length: n }, () => Array(n).fill(-1));
  const schlange = [[1, 1]]; weit[1][1] = 0;
  let best = [1, 1];
  while (schlange.length) {
    const [x, y] = schlange.shift();
    if (weit[y][x] > weit[best[1]][best[0]]) best = [x, y];
    for (const [dx, dy] of RICHTUNG) {
      if (k[y + dy][x + dx] === 0 && weit[y + dy][x + dx] < 0) { weit[y + dy][x + dx] = weit[y][x] + 1; schlange.push([x + dx, y + dy]); }
    }
  }
  return best;
}

export default {
  symbol: "🏰",
  oeffne(box, api) {
    /* 6.9.64: Ist Franzi da, versteckt sie sich ab und zu in einer Sackgasse - einmal am Tag gibt's dafür einen Stern */
    let versteck = { aktiv: false, stern: false };
    (api.hole ? api.hole("/api/franzi/versteck") : Promise.reject()).then((v) => { versteck = v || versteck; }).catch(() => {});
    const franziBild = new Image(); franziBild.src = "/bilder/franzi/versteck.png";
    wandLaden();
    const { inhalt, punkte, hilfe } = kopf(box, "🏰 3D-Labyrinth", "↑ vor · ↓ zurück · ← → drehen · OK Karte · STOP zurück");
    let spiel = null, auswahl = null, klasse = 2;
    api.hole?.("/api/inhalte").then((d) => { if (d.klasse) klasse = d.klasse; }).catch(() => {});

    function menueZeigen(text = "Wie groß?") {
      spiel?.stopp(); spiel = null;
      hilfe.textContent = "↑ ↓ wählen · OK starten · STOP zurück";
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text }));
      inhalt.replaceChildren(spalte);
      auswahl = menue(spalte, GROESSEN.map((gr) => ({ text: gr.name, aktion: () => starte(gr.n) }))
        .concat([{ text: burgStand() >= STOCKWERKE.length ? "🏰 Franzis Burg (alle geschafft – nochmal?)" : `🏰 Franzis Burg · Stockwerk ${burgStand() + 1}: ${STOCKWERKE[burgStand()].titel}`,
                   aktion: () => burgStarten(burgStand() >= STOCKWERKE.length ? 0 : burgStand()) },
                 { text: "🗝️ Abenteuer (Zufall: Türen, Hebel, Geheimgänge)", aktion: () => starte(15, false, true) },
                 { text: "🔦 Im Dunkeln (Mittel)", aktion: () => starte(11, true) }, { text: "🔦 Im Dunkeln (Groß)", aktion: () => starte(15, true) }]));
    }

    /* 8.0.56: Stufe 4 - Franzis Burg: erst die Geschichte (OK), dann das Stockwerk */
    function burgStarten(nr) {
      const w = stockwerk(nr);
      const karte_ = el("div", { class: "lab-raetsel lab-intro" }, el("p", { class: "punkte", text: `🏰 Stockwerk ${nr + 1} von ${STOCKWERKE.length}: ${w.titel}` }),
        el("div", { class: "witz", text: w.intro }), el("p", { class: "leise", text: "OK: los geht's · STOP: zurück" }));
      inhalt.replaceChildren(el("div", { class: "labyrinth" }, karte_));
      auswahl = { taste(t) { if (t === "Enter" || t === " ") { starte(0, false, true, nr); } return true; } };
    }

    function starte(n, dunkel = false, abenteuer = false, burg = null) {   /* 8.0.20: dunkel · 8.0.28/8.0.56: abenteuer · burg = Stockwerk */
      auswahl = null;
      [RB, RH] = stufe() === "hoch" ? [480, 270] : [320, 180];
      let k, schatz, start = [1, 1], dinge = [];
      if (burg !== null) { const w = stockwerk(burg); ({ k, schatz, start } = w); dinge = w.gegenstaende; }
      else { k = baue(n); schatz = weitestes(k); if (abenteuer) dinge = zufallsAbenteuer(k, schatz).gegenstaende; }
      const H = k.length, B = k[0].length;
      hilfe.textContent = abenteuer ? "↑ vor · ↓ zurück · ← → drehen · OK Menü (Karte, Wand, Tipp) · STOP zurück" : "↑ vor · ↓ zurück · ← → drehen · OK Karte · STOP zurück";
      n = Math.max(H, B);
      const sterne = [];
      for (let i = 0; i < (burg !== null ? 0 : Math.floor(n / 2)); i++) {
        const x = 1 + 2 * Math.floor(Math.random() * ((n - 1) / 2)), y = 1 + 2 * Math.floor(Math.random() * ((n - 1) / 2));
        if ((x !== 1 || y !== 1) && (x !== schatz[0] || y !== schatz[1]) && !sterne.some((s) => s.x === x && s.y === y)) sterne.push({ x, y });
      }
      /* 8.0.56: Rucksack - Schlüssel (normal und farbig), Kartenteile; Sterne nicht auf Gegenständen */
      const rucksack = { schluessel: 0, rot: false, blau: false, gelb: false, karten: 0, kartenAlle: dinge.filter((d) => d.art === "karte").length };
      sterne.splice(0, sterne.length, ...sterne.filter((s_) => k[s_.y][s_.x] === 0 && !dinge.some((d) => d.x === s_.x && d.y === s_.y)));
      /* Sackgassen: freies Feld mit genau einem offenen Nachbarn (nicht Start, nicht Schatz, kein Stern) */
      let franzi = null;
      if (versteck.aktiv && burg === null && Math.random() < 0.6) {
        const gassen = [];
        for (let y = 1; y < n - 1; y += 2) for (let x = 1; x < n - 1; x += 2) {
          if (k[y][x] !== 0 || (x === 1 && y === 1) || (x === schatz[0] && y === schatz[1]) || sterne.some((s_) => s_.x === x && s_.y === y) || dinge.some((d) => d.x === x && d.y === y)) continue;
          if (RICHTUNG.filter(([dx, dy]) => k[y + dy][x + dx] === 0).length === 1) gassen.push({ x, y });
        }
        if (gassen.length) franzi = gassen[Math.floor(Math.random() * gassen.length)];
      }
      /* 8.0.20: besondere Wände - die Wand gegenüber dem einzigen Zugang eines Feldes (Sackgasse) */
      const besonders = new Map();
      const endWand = (fx, fy, bild) => {
        const offen = RICHTUNG.filter(([dx, dy]) => k[fy + dy][fx + dx] === 0);
        const zu = RICHTUNG.filter(([dx, dy]) => k[fy + dy][fx + dx] !== 0);
        const [dx, dy] = (offen.length === 1 && zu.find(([a, b]) => a === -offen[0][0] && b === -offen[0][1])) || zu[0] || [];
        if (dx !== undefined) besonders.set(`${fx + dx},${fy + dy},${SEITE(dx, dy)}`, bild);
      };
      endWand(start[0], start[1], "ausgang");
      endWand(schatz[0], schatz[1], "schatz");
      if (franzi) endWand(franzi.x, franzi.y, "franzi");
      const deko = (mx, my, seite) => {                           /* feste Zufalls-Deko je Wandseite */
        const f_ = k[my]?.[mx];
        if (f_ === 2) return "tuer";                                /* 8.0.28: Türen */
        if (f_ === 3) return "tuer-raetsel";
        if (f_ >= 4 && f_ <= 7 || f_ === 9) return "tuer-" + f_;      /* 8.0.56: Farb-Türen, Gitter, Schloss-Tür */
        if (f_ === 8) return "riss";
        const b = besonders.get(`${mx},${my},${seite}`);
        if (b) return b;
        const h = ((mx * 73856093) ^ (my * 19349663) ^ (seite.charCodeAt(0) * 83492791)) >>> 0;
        const w = (h % 1000) / 1000;
        return w < 0.07 ? "fackel" : w < 0.11 ? "schild" : w < 0.13 ? "bild-1" : w < 0.15 ? "bild-2" : "wand";
      };
      const canvas = el("canvas", { class: "spielfeld labyrinth-bild", width: RB, height: RH });
      const karte = el("canvas", { class: "labyrinth-karte", width: B * 8, height: H * 8 });
      inhalt.replaceChildren(el("div", { class: "labyrinth" }, canvas, karte));
      const g = canvas.getContext("2d"), gk = karte.getContext("2d");
      /* Himmel und Boden einmal vorzeichnen (Wolken, Nebel zum Horizont) */
      const grund = document.createElement("canvas"); grund.width = RB; grund.height = RH;
      const gewoelbe = Boolean(WAND.wand);                        /* 8.0.20: Steinwände -> Gewölbe statt Himmel und Wiese */
      { const h = grund.getContext("2d");
        if (gewoelbe) {
          const de = h.createLinearGradient(0, 0, 0, RH / 2); de.addColorStop(0, "#111319"); de.addColorStop(1, "#3a3a44");
          h.fillStyle = de; h.fillRect(0, 0, RB, RH / 2);
          const bo = h.createLinearGradient(0, RH / 2, 0, RH); bo.addColorStop(0, "#3d3730"); bo.addColorStop(1, "#6b5c49");
          h.fillStyle = bo; h.fillRect(0, RH / 2, RB, RH / 2);
          h.fillStyle = "rgba(0,0,0,.18)";
          for (let y = RH / 2 + 3; y < RH; y += Math.max(2, (y - RH / 2) * 0.3)) h.fillRect(0, y, RB, 1);
        } else {
        const hi = h.createLinearGradient(0, 0, 0, RH / 2); hi.addColorStop(0, "#2a3d6b"); hi.addColorStop(1, "#8aa6d8");
        h.fillStyle = hi; h.fillRect(0, 0, RB, RH / 2);
        h.fillStyle = "rgba(255,255,255,.35)";
        for (let i = 0; i < 5; i++) { const x = (i * 0.23 + 0.05) * RB, y = RH * (0.08 + (i % 3) * 0.08);
          h.beginPath(); h.ellipse(x, y, RB * 0.06, RH * 0.025, 0, 0, Math.PI * 2); h.ellipse(x + RB * 0.03, y - RH * 0.015, RB * 0.04, RH * 0.025, 0, 0, Math.PI * 2); h.fill(); }
        const bo = h.createLinearGradient(0, RH / 2, 0, RH); bo.addColorStop(0, "#6f8f6a"); bo.addColorStop(0.25, "#4c7a4a"); bo.addColorStop(1, "#2f5a33");
        h.fillStyle = bo; h.fillRect(0, RH / 2, RB, RH / 2);
        h.fillStyle = "rgba(0,0,0,.08)";
        for (let y = RH / 2 + 4; y < RH; y += Math.max(2, (y - RH / 2) * 0.25)) h.fillRect(0, y, RB, 1); } }
      const z = { x: start[0] + 0.5, y: start[1] + 0.5, w: 0, ziel: null, sterne: 0, schritte: 0, karteAn: true, gesehen: new Set([start.join(",")]) };
      /* ersten Blick in einen Gang richten */
      z.richtung = Math.max(0, RICHTUNG.findIndex(([dx, dy]) => k[start[1] + dy][start[0] + dx] === 0));
      z.w = z.richtung * Math.PI / 2;
      const zeigePunkte = () => {
        const sack = [rucksack.schluessel ? `🗝️×${rucksack.schluessel}` : "", rucksack.rot ? "🔴" : "", rucksack.blau ? "🔵" : "", rucksack.gelb ? "🟡" : "",
                      rucksack.kartenAlle ? `🗺️ ${rucksack.karten}/${rucksack.kartenAlle}` : ""].filter(Boolean).join(" ");
        punkte.textContent = (burg !== null ? `🏰 ${burg + 1}/${STOCKWERKE.length} · ` : "") + `⭐ ${z.sterne}` + (burg === null ? ` / ${sterne.length + z.sterne}` : "") +
          ` · 👣 ${z.schritte}` + (sack ? ` · ${sack}` : "") + (abenteuer ? " · OK: Menü" : "");
      };
      zeigePunkte();

      function zeichne() {
        if (dunkel) { g.fillStyle = "#000"; g.fillRect(0, 0, RB, RH); } else g.drawImage(grund, 0, 0);
        const tiefe = new Float32Array(RB);
        for (let sx = 0; sx < RB; sx++) {
          const winkel = z.w + Math.atan((sx / RB - 0.5) * 1.2);
          const dx = Math.cos(winkel), dy = Math.sin(winkel);
          let mx = Math.floor(z.x), my = Math.floor(z.y);
          const schrittX = dx < 0 ? -1 : 1, schrittY = dy < 0 ? -1 : 1;
          const ddx = Math.abs(1 / dx), ddy = Math.abs(1 / dy);
          let seiteX = (dx < 0 ? z.x - mx : mx + 1 - z.x) * ddx, seiteY = (dy < 0 ? z.y - my : my + 1 - z.y) * ddy, seite = 0;
          for (let i = 0; i < 64; i++) {
            if (seiteX < seiteY) { seiteX += ddx; mx += schrittX; seite = 0; } else { seiteY += ddy; my += schrittY; seite = 1; }
            if (k[my]?.[mx] !== 0) break;
          }
          const abstand = (seite === 0 ? seiteX - ddx : seiteY - ddy) * Math.cos(winkel - z.w);
          tiefe[sx] = abstand;
          const h = Math.min(RH * 3, RH / Math.max(0.05, abstand));
          const hell = (dunkel ? Math.max(0, 1 - abstand / 3.2) : Math.max(0.25, 1 - abstand / 9)) * (seite ? 0.8 : 1);
          /* Ziegel: wo die Wand getroffen wurde (0..1 entlang der Wand) - Fugen waagrecht und versetzt senkrecht */
          const roh = seite === 0 ? z.y + (seiteX - ddx) * dy : z.x + (seiteY - ddy) * dx;
          const stelle = roh - Math.floor(roh);
          const oben = (RH - h) / 2;
          /* 8.0.20: gezeichnete Wand - eine Spalte aus dem Bild, dunkler mit dem Abstand */
          const seiteW = seite === 0 ? SEITE(schrittX, 0) : SEITE(0, schrittY);
          const art_ = deko(mx, my, seiteW);
          if (/^tuer-[4-79]$/.test(art_)) {                                  /* 8.0.56: Farb-Tür, Gitter, Schloss-Tür */
            const u = seiteW === "W" || seiteW === "S" ? stelle : 1 - stelle, f_ = +art_.slice(5);
            const rand = u < 0.08 || u > 0.92;
            if (f_ === 7) {                                                       /* Gitter: Stäbe vor dunklem Gang */
              const stab = (u * 8) % 1 < 0.28 || rand;
              g.fillStyle = stab ? `rgb(${Math.round(150 * hell)},${Math.round(150 * hell)},${Math.round(160 * hell)})` : `rgba(10,10,14,${(0.9).toFixed(2)})`;
              g.fillRect(sx, oben, 1, h);
              if (stab) { g.fillStyle = "rgba(0,0,0,.25)"; for (let q_ = 1; q_ < 4; q_++) g.fillRect(sx, oben + h * q_ / 4, 1, Math.max(1, h / 40)); }
              continue;
            }
            const [cr, cg, cb] = f_ === 9 ? [110, 110, 120] : FARB_RGB[TUER_FARBE[f_]];
            g.fillStyle = rand ? `rgb(${Math.round(60 * hell)},${Math.round(60 * hell)},${Math.round(70 * hell)})` : `rgb(${Math.round(cr * hell)},${Math.round(cg * hell)},${Math.round(cb * hell)})`;
            g.fillRect(sx, oben, 1, h);
            if (!rand && Math.abs(u - 0.5) < 0.04) { g.fillStyle = "rgba(0,0,0,.3)"; g.fillRect(sx, oben, 1, h); }
            if (!rand && f_ === 9 && Math.abs(u - 0.5) < 0.12) { g.fillStyle = "#ffd34d"; g.fillRect(sx, oben + h * 0.42, 1, h * 0.16); }   /* großes Schloss */
            if (!rand && f_ !== 9 && u > 0.7 && u < 0.76) { g.fillStyle = "#fff"; g.fillRect(sx, oben + h * 0.48, 1, h * 0.06); }
            continue;
          }
          if (art_ === "riss") {                                               /* 8.0.56: Wand mit Riss (Geheimgang) */
            const bild_ = WAND.wand;
            const u = seiteW === "W" || seiteW === "S" ? stelle : 1 - stelle;
            if (bild_) g.drawImage(bild_, Math.min(255, Math.floor(u * 256)), 0, 1, 256, sx, oben, 1, h);
            else { g.fillStyle = `rgb(${Math.round(200 * hell)},${Math.round(150 * hell)},${Math.round(110 * hell)})`; g.fillRect(sx, oben, 1, h); }
            g.fillStyle = `rgba(0,0,0,${((1 - hell) * (dunkel ? 1 : 0.75)).toFixed(2)})`; g.fillRect(sx, oben, 1, h);
            const zick = Math.abs(u - 0.5) < 0.05;                                /* Riss: Zickzack-Linie in der Mitte */
            if (zick || Math.abs(u - 0.5 - 0.03 * Math.sin(u * 60)) < 0.012) { g.fillStyle = "rgba(10,8,6,.85)"; g.fillRect(sx, oben + h * (0.15 + (u * 7 % 1) * 0.1), 1, h * 0.6); }
            continue;
          }
          if ((art_ === "tuer" || art_ === "tuer-raetsel") && !WAND[art_]) {          /* 8.0.28: gezeichnete Tür, bis es ein Bild gibt */
            const u = seiteW === "W" || seiteW === "S" ? stelle : 1 - stelle;
            const rand = u < 0.08 || u > 0.92;
            g.fillStyle = rand ? `rgb(${Math.round(70 * hell)},${Math.round(70 * hell)},${Math.round(80 * hell)})`
              : art_ === "tuer" ? `rgb(${Math.round(150 * hell)},${Math.round(95 * hell)},${Math.round(45 * hell)})` : `rgb(${Math.round(70 * hell)},${Math.round(90 * hell)},${Math.round(170 * hell)})`;
            g.fillRect(sx, oben, 1, h);
            if (!rand && Math.abs(u - 0.5) < 0.04) { g.fillStyle = "rgba(0,0,0,.35)"; g.fillRect(sx, oben, 1, h); }
            if (!rand && u > 0.7 && u < 0.76) { g.fillStyle = art_ === "tuer" ? "#ffd34d" : "#fff"; g.fillRect(sx, oben + h * 0.48, 1, h * 0.06); }
            continue;
          }
          const bild = WAND[art_] || WAND.wand;
          if (bild) {
            const u = seiteW === "W" || seiteW === "S" ? stelle : 1 - stelle;
            g.drawImage(bild, Math.min(255, Math.floor(u * 256)), 0, 1, 256, sx, oben, 1, h);
            g.fillStyle = `rgba(0,0,0,${((1 - hell) * (dunkel ? 1 : 0.75)).toFixed(2)})`;
            g.fillRect(sx, oben, 1, h);
            continue;
          }
          g.fillStyle = `rgb(${Math.round(200 * hell)},${Math.round(150 * hell)},${Math.round(110 * hell)})`;
          g.fillRect(sx, oben, 1, h);
          if (h > 12) {
            g.fillStyle = `rgba(60,35,20,${(0.45 * hell).toFixed(2)})`;
            for (let r = 1; r < 6; r++) g.fillRect(sx, oben + h * r / 6, 1, Math.max(1, h / 60));
            for (let r = 0; r < 6; r++) {
              const versatz = (stelle + (r % 2) * 0.25) % 0.5;
              if (versatz < 0.02) g.fillRect(sx, oben + h * r / 6, 1, h / 6);
            }
            if (stelle < 0.015 || stelle > 0.985) { g.fillStyle = "rgba(0,0,0,.25)"; g.fillRect(sx, oben, 1, h); }
          }
        }
        /* Sterne und Schatz als Bildchen, wenn sichtbar (vor der Wand) */
        const sichtbar = sterne.map((s) => ({ ...s, art: "⭐" })).concat([{ x: schatz[0], y: schatz[1], art: "💰" }]);
        for (const d of dinge) if (!d.weg) sichtbar.push({ x: d.x, y: d.y, art: DING_ZEICHEN[d.art] || "❔", farbe: d.farbe });   /* 8.0.56 */
        if (franzi) sichtbar.push({ ...franzi, art: "franzi" });
        for (const d of sichtbar) {
          const vx = d.x + 0.5 - z.x, vy = d.y + 0.5 - z.y;
          const ab = Math.hypot(vx, vy);
          let rel = Math.atan2(vy, vx) - z.w;
          rel = Math.atan2(Math.sin(rel), Math.cos(rel));
          if (Math.abs(rel) > 0.65 || ab < 0.3) continue;
          const sx = Math.round((Math.tan(rel) / 1.2 + 0.5) * RB);
          if (sx < 0 || sx >= RB || tiefe[sx] < ab * Math.cos(rel) - 0.3) continue;
          const groesse = Math.min(90, RH * 0.45 / ab);
          g.font = `${Math.round(groesse)}px "FF Emoji", sans-serif`;   /* das Gerät hat nur die eigene Emoji-Schrift */ g.textAlign = "center"; g.textBaseline = "middle";
          if (d.art === "franzi") {                                       /* 6.9.64: Franzi lugt aus der Sackgasse */
            if (WAND.franzi) continue;                                    /* 8.0.20: sie steckt jetzt in der Wand */
            if (franziBild.complete && franziBild.naturalWidth) g.drawImage(franziBild, sx - groesse * 0.9, RH / 2 - groesse * 0.75, groesse * 1.8, groesse * 1.8);
            continue;
          }
          if (d.farbe) { const [cr, cg, cb] = FARB_RGB[d.farbe]; g.fillStyle = `rgb(${cr},${cg},${cb})`; g.beginPath(); g.arc(sx, RH / 2 + groesse * 0.4, groesse * 0.45, 0, Math.PI * 2); g.fill(); }
          g.fillText(d.art, sx, RH / 2 + groesse * 0.4);
        }
        /* Karte: nur was schon gesehen wurde */
        karte.hidden = !z.karteAn;
        if (z.karteAn) {
          gk.clearRect(0, 0, karte.width, karte.height);
          for (const f of z.gesehen) {
            const [x, y] = f.split(",").map(Number);
            for (const [dx, dy] of [[0, 0], ...RICHTUNG]) {
              const feld = k[y + dy]?.[x + dx];
              gk.fillStyle = feld === 0 ? "rgba(255,255,255,.55)" : feld === 2 ? "#e0a040" : feld === 3 ? "#5f8cff" : feld === 4 ? "#d23c3c" : feld === 5 ? "#466edc"
                : feld === 6 ? "#e6be32" : feld === 7 ? "#9a9aa8" : feld === 9 ? "#6e6e78" : "rgba(120,80,50,.9)";
              gk.fillRect((x + dx) * 8, (y + dy) * 8, 8, 8);
            }
          }
          if (rucksack.kartenAlle && rucksack.karten >= rucksack.kartenAlle) {      /* 8.0.56: alle Kartenteile -> Schatz auf der Karte */
            gk.fillStyle = "#ffd34d"; gk.font = "10px sans-serif"; gk.fillText("✖", schatz[0] * 8 + 1, schatz[1] * 8 + 7);
          }
          gk.fillStyle = "#ffd34d"; gk.beginPath(); gk.arc(z.x * 8, z.y * 8, 3.5, 0, Math.PI * 2); gk.fill();
          gk.strokeStyle = "#ffd34d"; gk.lineWidth = 2;
          gk.beginPath(); gk.moveTo(z.x * 8, z.y * 8); gk.lineTo(z.x * 8 + Math.cos(z.w) * 8, z.y * 8 + Math.sin(z.w) * 8); gk.stroke();
        }
      }

      /* weich gleiten (wenige Bilder, nur während der Bewegung) */
      let anim = 0;
      function gleite(ziel) {
        cancelAnimationFrame(anim);
        const start = { x: z.x, y: z.y, w: z.w }, t0 = performance.now(), dauer = 220;
        const schritt = (jetzt) => {
          const p = Math.min(1, (jetzt - t0) / dauer);
          z.x = start.x + (ziel.x - start.x) * p; z.y = start.y + (ziel.y - start.y) * p; z.w = start.w + (ziel.w - start.w) * p;
          zeichne();
          if (p < 1) anim = requestAnimationFrame(schritt); else { z.w = ((ziel.w % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI); angekommen(); }
        };
        anim = requestAnimationFrame(schritt);
      }
      function angekommen() {
        const fx = Math.floor(z.x), fy = Math.floor(z.y);
        z.gesehen.add(`${fx},${fy}`);
        const i = sterne.findIndex((s) => s.x === fx && s.y === fy);
        if (i >= 0) { sterne.splice(i, 1); z.sterne++; ton("punkt"); }
        for (const d of dinge) if (!d.weg && d.x === fx && d.y === fy) aufheben(d);       /* 8.0.56 */
        if (franzi && fx === franzi.x && fy === franzi.y) {
          franzi = null;
          ton("sieg"); konfetti(box);
          api.sende("/api/franzi/versteck", {}).then((r) => api.hinweis?.(r?.stern ? "🎉 Du hast Franzi gefunden – ein Bonusstern für dich! ⭐" : "🎉 Du hast Franzi gefunden!"))
            .catch(() => api.hinweis?.("🎉 Du hast Franzi gefunden!"));
        }
        zeigePunkte();
        zeichne();
        if (fx === schatz[0] && fy === schatz[1]) {
          ton("sieg"); konfetti(box);
          if (burg !== null) {                                           /* 8.0.56: Stockwerk geschafft - merken, Geschichte weiter */
            if (burg + 1 > burgStand()) burgMerken(burg + 1);
            const w = stockwerk(burg);
            setTimeout(() => menueZeigen(`💰 ${w.ende}` + (burg + 1 < STOCKWERKE.length ? " Nächstes Stockwerk im Menü!" : "")), 900);
          } else setTimeout(() => menueZeigen(`💰 Schatz gefunden – in ${z.schritte} Schritten mit ${z.sterne} Sternen! Noch eins?`), 900);
          spiel = null;
        }
      }
      /* 8.0.56: Gegenstände aufheben */
      function aufheben(d) {
        d.weg = true;
        const sag = (t) => api.hinweis?.(t);
        if (d.art === "schluessel") {
          if (d.farbe) { rucksack[d.farbe] = true; sag(`🗝️ Ein ${d.farbe === "rot" ? "roter" : d.farbe === "blau" ? "blauer" : "gelber"} Schlüssel! Er passt zur ${d.farbe === "rot" ? "roten" : d.farbe === "blau" ? "blauen" : "gelben"} Tür.`); }
          else { rucksack.schluessel++; sag("🗝️ Du hast einen Schlüssel gefunden! Irgendwo ist eine verschlossene Tür …"); }
          ton("sieg");
        } else if (d.art === "hebel" || d.art === "platte") {
          let offen = 0;
          for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) if (k[y][x] === 7) { k[y][x] = 0; offen++; }
          ton("sieg"); sag(d.art === "hebel" ? `🕹️ Krrk – du legst den Hebel um! ${offen ? "Irgendwo hebt sich ein Gitter." : ""}` : `🔘 Klick – eine Druckplatte! ${offen ? "Ein Gitter öffnet sich." : ""}`);
        } else if (d.art === "truhe") {
          ton("sieg"); konfetti(box);
          api.sende("/api/labyrinth/truhe", {}).then((r_) => sag(r_?.stern ? "🧰 Eine Schatztruhe – ein Stern für dich! ⭐" : "🧰 Eine Truhe voller Goldmünzen! (Heute gab es schon genug Sterne.)"))
            .catch(() => sag("🧰 Eine Truhe voller Goldmünzen!"));
          if (versteck.aktiv) setTimeout(() => sag("Franzi: „Wow, du hast einen Schatz entdeckt!“ 💛"), 2600);
        } else if (d.art === "karte") {
          rucksack.karten++; ton("punkt");
          sag(rucksack.karten >= rucksack.kartenAlle ? "🗺️ Alle Kartenteile! Auf der Karte siehst du jetzt, wo der Schatz liegt (✖)." : `🗺️ Ein Kartenteil (${rucksack.karten} von ${rucksack.kartenAlle})!`);
        } else if (d.art === "stern") { z.sterne++; ton("punkt"); }
        else if (d.art === "brief") { ton("ok"); sag("✉️ " + (d.text || "Ein Brief von Franzi!")); }
      }
      const vorne = () => { const [dx, dy] = RICHTUNG[z.richtung]; return [Math.floor(z.x) + dx, Math.floor(z.y) + dy]; };
      function gehen(r) {
        const [dx, dy] = RICHTUNG[(z.richtung + (r < 0 ? 2 : 0)) % 4];
        const fx = Math.floor(z.x) + dx, fy = Math.floor(z.y) + dy;
        const f_ = k[fy]?.[fx];
        if (f_ === 2) {                                              /* 8.0.28: Schlüssel-Tür */
          if (rucksack.schluessel > 0) { rucksack.schluessel--; k[fy][fx] = 0; ton("sieg"); api.hinweis?.("🔓 Die Tür ist offen!"); zeigePunkte(); zeichne(); }
          else { ton("anschlag"); api.hinweis?.("🔒 Verschlossen – irgendwo liegt ein Schlüssel 🗝️."); }
          return;
        }
        if (TUER_FARBE[f_]) {                                        /* 8.0.56: Farb-Türen */
          const farbe = TUER_FARBE[f_];
          if (rucksack[farbe]) { k[fy][fx] = 0; ton("sieg"); api.hinweis?.(`🔓 Der ${farbe === "rot" ? "rote" : farbe === "blau" ? "blaue" : "gelbe"} Schlüssel passt!`); zeichne(); }
          else { ton("anschlag"); api.hinweis?.(`🔒 Eine ${farbe === "rot" ? "rote" : farbe === "blau" ? "blaue" : "gelbe"} Tür – dafür brauchst du den passenden Schlüssel.`); }
          return;
        }
        if (f_ === 7) { ton("anschlag"); api.hinweis?.("⛓️ Ein Gitter! Irgendwo gibt es einen Hebel 🕹️ oder eine Druckplatte 🔘."); return; }
        if (f_ === 8) { ton("anschlag"); api.hinweis?.("Diese Wand hat einen Riss … drück OK → „Wand abtasten“."); return; }
        if (f_ === 9) { schloss(fx, fy); return; }                   /* 8.0.56: Schloss-Tür (Geschicklichkeit) */
        if (f_ === 3) { raetsel(fx, fy); return; }                   /* 8.0.28: Rätsel-Tür */
        if (f_ !== 0) { ton("anschlag"); return; }
        z.schritte++;
        gleite({ x: fx + 0.5, y: fy + 0.5, w: z.w });
      }
      /* 8.0.28: Rätsel-Tür - eine Aufgabe aus „Grundschule“ (Mathe/Deutsch der eingestellten Klasse) */
      function raetsel(fx, fy, nurMathe = false) {
        const liste = nurMathe ? themen("mathe", klasse) : themen(Math.random() < 0.6 ? "mathe" : "deutsch", klasse).concat(themen("sachkunde", klasse));
        const a = liste[Math.floor(Math.random() * liste.length)].naechste();
        let pos = 0;
        const box_ = el("div", { class: "lab-raetsel" });
        const zeige_ = () => box_.replaceChildren(el("p", { class: "punkte", text: "🧩 Die Tür fragt:" }), el("div", { class: "witz", text: a.frage }),
          ...(a.bildText ? [el("div", { class: "lern-bildtext", text: a.bildText })] : []),
          el("div", { class: "knopfreihe" }, ...a.antworten.map((x, i) => el("span", { class: "knopf" + (i === pos ? " gewaehlt" : ""), text: String(x) }))));
        zeige_();
        if (nurMathe) box_.firstChild.textContent = "🔢 Ein Zahlenschloss! Die richtige Zahl öffnet es:";
        inhalt.querySelector(".labyrinth").append(box_);
        const vorher = spiel.taste;
        spiel.taste = (t) => {
          if (t === "ArrowLeft" || t === "ArrowUp") { pos = (pos + a.antworten.length - 1) % a.antworten.length; zeige_(); ton("bewegen"); }
          else if (t === "ArrowRight" || t === "ArrowDown") { pos = (pos + 1) % a.antworten.length; zeige_(); ton("bewegen"); }
          else if (t === "Enter" || t === " ") {
            spiel.taste = vorher; box_.remove();
            if (String(a.antworten[pos]) === String(a.richtig)) { k[fy][fx] = 0; ton("sieg"); api.hinweis?.("✨ Richtig – die Tür gleitet auf!"); }
            else { ton("fehler"); api.hinweis?.(`Leider nicht (richtig: ${a.richtig}) – versuch es gleich nochmal!`); }
            zeichne();
          }
          else if (t === "Escape" || t === "Backspace") { spiel.taste = vorher; box_.remove(); }      /* 8.0.56: STOP schließt die Frage */
          return true;
        };
      }
      /* 8.0.56: Schloss-Tür - ein kurzes Geschicklichkeitsspiel: Takt-Schloss, Fackel-Merkspiel oder Zahlenschloss */
      function schloss(fx, fy) {
        const art = ["takt", "fackeln", "zahl"][(fx * 7 + fy * 3 + z.schritte) % 3];
        if (art === "zahl") { raetsel(fx, fy, true); return; }
        const ort = inhalt.querySelector(".labyrinth");
        const vorher = spiel.taste;
        const fertig = (ok) => {
          spiel.taste = vorher; spiel.unter = null;
          if (ok) { k[fy][fx] = 0; ton("sieg"); api.hinweis?.("🔓 Geschafft – das Schloss springt auf!"); }
          else api.hinweis?.("Das Schloss bleibt zu – versuch es gleich nochmal!");
          zeichne();
        };
        spiel.unter = art === "takt" ? taktSchloss(el, ton, ort, fertig) : fackelSchloss(el, ton, ort, fertig, Math.min(6, 3 + Math.floor(klasse / 2)));
        spiel.taste = (t) => spiel.unter.taste(t);
      }
      /* 8.0.56: OK-Menü im Abenteuer: Karte, Wand abtasten, Franzi um einen Tipp bitten (Stufe 5) */
      function okMenue() {
        const eintraege = [{ text: z.karteAn ? "🗺️ Karte ausblenden" : "🗺️ Karte zeigen", tun: () => { z.karteAn = !z.karteAn; } },
          { text: "✋ Wand abtasten", tun: () => {
            const [vx, vy] = vorne();
            if (k[vy]?.[vx] === 8) {
              k[vy][vx] = 0; ton("sieg");
              api.hinweis?.(versteck.aktiv ? "✨ Die Wand gibt nach – ein Geheimgang! Franzi: „Wie aufregend!“" : "✨ Die Wand gibt nach – ein Geheimgang!");
            } else { ton("anschlag"); api.hinweis?.("Hier ist nur feste Wand."); }
          } }];
        if (versteck.aktiv) eintraege.push({ text: "💡 Franzi um einen Tipp bitten (1 ⭐)", tun: () => {
          api.sende("/api/labyrinth/tipp", {}).then(() => {
            const ziel = tippZiel(k, [Math.floor(z.x), Math.floor(z.y)], dinge, schatz);
            if (!ziel) { api.hinweis?.("Franzi: „Hmm, ich weiß es auch nicht …“"); return; }
            api.hinweis?.(`Franzi: „Ich glaube, ${ziel.was} ist ${richtungsWort(k, [Math.floor(z.x), Math.floor(z.y)], ziel, z.richtung) === "hier" ? "ganz nah" : richtungsWort(k, [Math.floor(z.x), Math.floor(z.y)], ziel, z.richtung) + " lang"}!“ 💡`);
          }).catch((f) => api.hinweis?.(f.message || "Gerade kein Tipp."));
        } });
        let pos = 0;
        const kasten = el("div", { class: "lab-raetsel lab-menue" });
        const zeige_ = () => kasten.replaceChildren(el("p", { class: "punkte", text: "🎒 Was möchtest du tun?" }),
          ...eintraege.map((e, i) => el("div", { class: "knopf" + (i === pos ? " gewaehlt" : ""), text: e.text })), el("p", { class: "leise", text: "↑ ↓ wählen · OK · STOP zurück" }));
        zeige_();
        inhalt.querySelector(".labyrinth").append(kasten);
        const vorher = spiel.taste;
        spiel.taste = (t) => {
          if (t === "ArrowUp" || t === "ArrowDown") { pos = (pos + (t === "ArrowUp" ? eintraege.length - 1 : 1)) % eintraege.length; zeige_(); ton("bewegen"); return true; }
          if (t === "Enter" || t === " ") { spiel.taste = vorher; kasten.remove(); eintraege[pos].tun(); zeigePunkte(); zeichne(); return true; }
          if (t === "Escape" || t === "Backspace") { spiel.taste = vorher; kasten.remove(); return true; }
          return true;
        };
      }
      function drehen(r) {
        z.richtung = (z.richtung + r + 4) % 4;
        gleite({ x: z.x, y: z.y, w: z.w + r * Math.PI / 2 });
      }
      zeichne();
      spiel = {
        stopp() { cancelAnimationFrame(anim); spiel?.unter?.stopp?.(); },
        taste(t) {
          if (t === "ArrowUp") gehen(1);
          else if (t === "ArrowDown") gehen(-1);
          else if (t === "ArrowLeft") drehen(-1);
          else if (t === "ArrowRight") drehen(1);
          else if (t === "Enter" || t === " ") { if (abenteuer) okMenue(); else { z.karteAn = !z.karteAn; zeichne(); } }
          return true;
        },
      };
    }

    menueZeigen();
    return {
      taste(t) {
        if ((t === "Escape" || t === "Backspace") && spiel && (spiel.unter || inhalt.querySelector(".lab-menue, .lab-raetsel"))) return spiel.taste(t);   /* 8.0.56: erst das Fenster */
        if (t === "Escape" || t === "Backspace") { if (spiel) { menueZeigen(); return true; } if (auswahl && inhalt.querySelector(".lab-intro")) { menueZeigen(); return true; } return false; }
        if (spiel) return spiel.taste(t);
        return auswahl ? auswahl.taste(t) : true;
      },
      schliesse() { spiel?.stopp(); },
    };
  },
};
